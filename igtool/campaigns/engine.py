"""
Campaign processing engine.
Handles: load → deduplicate → suppress → process in batches → checkpoint → retry.
"""
from __future__ import annotations

import time
import random
import signal
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Optional

from sqlalchemy.orm import Session

from igtool.campaigns.manager import (
    get_campaign,
    reset_campaign_counters,
    transition_campaign,
    update_campaign_counters,
)
from igtool.configuration.config import get_config
from igtool.database.models import (
    ActionLog,
    Campaign,
    CampaignStatus,
    FailureCategory,
    LogStatus,
)
from igtool.messaging.templates import get_template, render_template
from igtool.providers.base import ActionResultStatus, InstagramProvider
from igtool.providers.mock import get_provider
from igtool.targeting.manager import get_eligible_targets

# ─────────────────────────── Retry classification ───────────

_RETRYABLE_STATUSES = {
    ActionResultStatus.NETWORK_ERROR,
    ActionResultStatus.SERVICE_UNAVAILABLE,
}

_PERMANENT_STATUSES = {
    ActionResultStatus.PERMISSION_DENIED,
    ActionResultStatus.AUTH_ERROR,
    ActionResultStatus.INVALID_TARGET,
}

_STATUS_TO_LOG_STATUS: dict[ActionResultStatus, str] = {
    ActionResultStatus.SUCCESS: LogStatus.SUCCESS.value,
    ActionResultStatus.FAILED: LogStatus.FAILED.value,
    ActionResultStatus.SKIPPED: LogStatus.SKIPPED.value,
    ActionResultStatus.RATE_LIMITED: LogStatus.NETWORK.value,
    ActionResultStatus.INVALID_TARGET: LogStatus.SKIPPED.value,
    ActionResultStatus.PERMISSION_DENIED: LogStatus.FAILED.value,
    ActionResultStatus.AUTH_ERROR: LogStatus.AUTH.value,
    ActionResultStatus.NETWORK_ERROR: LogStatus.NETWORK.value,
    ActionResultStatus.SERVICE_UNAVAILABLE: LogStatus.NETWORK.value,
}

_STATUS_TO_ERROR_CATEGORY: dict[ActionResultStatus, str] = {
    ActionResultStatus.SUCCESS: FailureCategory.NONE.value,
    ActionResultStatus.FAILED: FailureCategory.PERMANENT.value,
    ActionResultStatus.SKIPPED: FailureCategory.NONE.value,
    ActionResultStatus.RATE_LIMITED: FailureCategory.TEMPORARY.value,
    ActionResultStatus.INVALID_TARGET: FailureCategory.INVALID_TARGET.value,
    ActionResultStatus.PERMISSION_DENIED: FailureCategory.PERMISSION.value,
    ActionResultStatus.AUTH_ERROR: FailureCategory.AUTHENTICATION.value,
    ActionResultStatus.NETWORK_ERROR: FailureCategory.NETWORK.value,
    ActionResultStatus.SERVICE_UNAVAILABLE: FailureCategory.SERVICE_UNAVAILABLE.value,
}


# ─────────────────────────── Engine ─────────────────────────

@dataclass
class EngineStats:
    total: int = 0
    processed: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0
    retried: int = 0
    paused: bool = False
    cancelled: bool = False


class CampaignEngine:
    """
    Main campaign processing engine.
    Runs campaigns using the configured provider.
    """

    def __init__(
        self,
        session: Session,
        provider: Optional[InstagramProvider] = None,
        progress_callback: Optional[Callable[[EngineStats], None]] = None,
    ):
        self.session = session
        self._provider = provider
        self._progress_callback = progress_callback
        self._pause_flag = False
        self._cancel_flag = False

    def _get_provider(self, campaign: Campaign) -> InstagramProvider:
        if self._provider:
            return self._provider
        account = campaign.account
        pname = account.provider if account else "mock"
        return get_provider(pname)

    def request_pause(self) -> None:
        self._pause_flag = True

    def request_cancel(self) -> None:
        self._cancel_flag = True

    def run_dry_run(self, campaign_id: int) -> dict:
        """
        Perform a dry run: load and filter targets, render previews, no external calls.
        """
        cfg = get_config()
        campaign = get_campaign(self.session, campaign_id)
        if not campaign:
            raise ValueError(f"Campaign {campaign_id} not found.")
        if not campaign.target_list_id:
            raise ValueError("Campaign has no target list assigned.")

        eligible, stats = get_eligible_targets(
            self.session, campaign.target_list_id, campaign.limit
        )

        previews: list[str] = []
        if campaign.template_id:
            tmpl = get_template(self.session, campaign.template_id)
            if tmpl:
                for username in eligible[:5]:  # Preview first 5
                    try:
                        rendered = render_template(
                            tmpl,
                            username=username,
                            campaign_name=campaign.name,
                        )
                        previews.append(f"@{username}: {rendered}")
                    except ValueError as e:
                        previews.append(f"@{username}: [Template error: {e}]")

        return {
            "campaign_name": campaign.name,
            "is_dry_run": True,
            **stats,
            "previews": previews,
        }

    def run(self, campaign_id: int, resume: bool = False) -> EngineStats:
        """
        Execute a campaign. If resume=True, skip already processed targets.
        Returns final engine stats.
        """
        cfg = get_config()
        campaign = get_campaign(self.session, campaign_id)
        if not campaign:
            raise ValueError(f"Campaign {campaign_id} not found.")
        if not campaign.target_list_id:
            raise ValueError("Campaign has no target list assigned.")

        # If not resuming, reset counters
        if not resume:
            reset_campaign_counters(self.session, campaign_id)

        # Get eligible targets
        eligible, pipeline_stats = get_eligible_targets(
            self.session, campaign.target_list_id, campaign.limit
        )

        # Skip already-processed if resuming
        start_index = campaign.checkpoint if resume else 0
        remaining = eligible[start_index:]

        stats = EngineStats(
            total=len(eligible),
            processed=campaign.processed_count if resume else 0,
            success=campaign.success_count if resume else 0,
            failed=campaign.failure_count if resume else 0,
            skipped=campaign.skipped_count if resume else 0,
            retried=campaign.retry_count if resume else 0,
        )

        # Transition to RUNNING
        # Auto-advance: DRAFT → QUEUED → RUNNING
        if campaign.status == CampaignStatus.DRAFT.value:
            transition_campaign(self.session, campaign_id, CampaignStatus.QUEUED.value)
            campaign = get_campaign(self.session, campaign_id)
        # For resume: INTERRUPTED / PAUSED → RUNNING
        if campaign.status in (CampaignStatus.INTERRUPTED.value, CampaignStatus.PAUSED.value):
            transition_campaign(self.session, campaign_id, CampaignStatus.RUNNING.value)
            campaign = get_campaign(self.session, campaign_id)
        # For QUEUED: QUEUED → RUNNING
        if campaign.status == CampaignStatus.QUEUED.value:
            transition_campaign(self.session, campaign_id, CampaignStatus.RUNNING.value)
            campaign = get_campaign(self.session, campaign_id)
        provider = self._get_provider(campaign)
        template = get_template(self.session, campaign.template_id) if campaign.template_id else None

        # Process in batches
        batch_size = cfg.batch_size
        for batch_start in range(0, len(remaining), batch_size):
            if self._cancel_flag:
                stats.cancelled = True
                break

            # Handle pause
            while self._pause_flag and not self._cancel_flag:
                campaign = get_campaign(self.session, campaign_id)
                if campaign.status != CampaignStatus.PAUSED.value:
                    transition_campaign(self.session, campaign_id, CampaignStatus.PAUSED.value)
                stats.paused = True
                time.sleep(0.5)

            if self._cancel_flag:
                stats.cancelled = True
                break

            if stats.paused and not self._pause_flag:
                stats.paused = False
                transition_campaign(self.session, campaign_id, CampaignStatus.RUNNING.value)

            batch = remaining[batch_start: batch_start + batch_size]
            batch_processed = batch_success = batch_failed = batch_skipped = batch_retried = 0

            for username in batch:
                if self._cancel_flag:
                    break

                content = None
                if template:
                    try:
                        content = render_template(
                            template, username=username, campaign_name=campaign.name
                        )
                    except ValueError:
                        content = template.content

                result = self._execute_with_retry(
                    provider=provider,
                    username=username,
                    action=campaign.action,
                    content=content,
                    max_retries=cfg.max_retries,
                    base_delay=cfg.retry_base_delay,
                )

                # Tally
                batch_processed += 1
                stats.processed += 1
                if result["retried"]:
                    batch_retried += result["retried"]
                    stats.retried += result["retried"]

                status = result["final_status"]
                if status == ActionResultStatus.SUCCESS:
                    batch_success += 1
                    stats.success += 1
                    log_status = LogStatus.SUCCESS.value
                elif status in _PERMANENT_STATUSES or status == ActionResultStatus.FAILED:
                    batch_failed += 1
                    stats.failed += 1
                    log_status = _STATUS_TO_LOG_STATUS.get(status, LogStatus.FAILED.value)
                else:
                    batch_skipped += 1
                    stats.skipped += 1
                    log_status = LogStatus.SKIPPED.value

                # Write log
                log = ActionLog(
                    campaign_id=campaign_id,
                    action=campaign.action,
                    target_username=username,
                    result=result.get("message", ""),
                    status=log_status,
                    error_category=_STATUS_TO_ERROR_CATEGORY.get(
                        status, FailureCategory.NONE.value
                    ),
                    retry_count=result["retried"],
                    timestamp=datetime.utcnow(),
                )
                self.session.add(log)

                # Action delay (mock is near-instant)
                delay = random.uniform(cfg.action_delay_min, cfg.action_delay_max)
                time.sleep(delay)

            # Flush logs
            self.session.commit()

            # Update checkpoint after each batch
            new_checkpoint = start_index + batch_start + batch_size
            update_campaign_counters(
                self.session,
                campaign_id,
                processed=batch_processed,
                success=batch_success,
                failed=batch_failed,
                skipped=batch_skipped,
                retried=batch_retried,
                checkpoint=min(new_checkpoint, len(eligible)),
            )

            # Progress callback
            if self._progress_callback:
                campaign = get_campaign(self.session, campaign_id)
                self._progress_callback(stats)

        # Determine final state
        if stats.cancelled:
            try:
                transition_campaign(self.session, campaign_id, CampaignStatus.CANCELLED.value)
            except ValueError:
                pass
        elif stats.paused or self._pause_flag:
            try:
                transition_campaign(self.session, campaign_id, CampaignStatus.PAUSED.value)
            except ValueError:
                pass
        else:
            transition_campaign(self.session, campaign_id, CampaignStatus.COMPLETED.value)

        return stats

    def _execute_with_retry(
        self,
        provider: InstagramProvider,
        username: str,
        action: str,
        content: Optional[str],
        max_retries: int,
        base_delay: float,
    ) -> dict:
        """Execute an action with exponential backoff retry."""
        retried = 0
        last_result = None

        for attempt in range(max_retries + 1):
            result = provider.execute_action(username, action, content)
            last_result = result

            if result.status == ActionResultStatus.SUCCESS:
                break
            if result.status in _PERMANENT_STATUSES:
                break  # No retry for permanent failures
            if attempt < max_retries and result.status in _RETRYABLE_STATUSES:
                delay = base_delay * (2 ** attempt)
                time.sleep(delay)
                retried += 1
            else:
                break

        return {
            "final_status": last_result.status if last_result else ActionResultStatus.FAILED,
            "message": last_result.message if last_result else "",
            "retried": retried,
        }

    def interrupt(self, campaign_id: int) -> None:
        """Save campaign as INTERRUPTED (e.g., on Ctrl+C)."""
        try:
            transition_campaign(self.session, campaign_id, CampaignStatus.INTERRUPTED.value)
        except ValueError:
            pass

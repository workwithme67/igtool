"""
Campaign manager: CRUD, state machine, and queue integration.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from igtool.campaigns.models import CampaignCreate
from igtool.database.models import Campaign, CampaignStatus, ExecutionMode

# ─────────────────────────── Valid Transitions ──────────────

_VALID_TRANSITIONS: dict[str, set[str]] = {
    CampaignStatus.DRAFT.value: {
        CampaignStatus.QUEUED.value,
        CampaignStatus.CANCELLED.value,
    },
    CampaignStatus.QUEUED.value: {
        CampaignStatus.RUNNING.value,
        CampaignStatus.CANCELLED.value,
    },
    CampaignStatus.RUNNING.value: {
        CampaignStatus.PAUSED.value,
        CampaignStatus.COMPLETED.value,
        CampaignStatus.FAILED.value,
        CampaignStatus.INTERRUPTED.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.WAITING.value,
    },
    CampaignStatus.PAUSED.value: {
        CampaignStatus.RUNNING.value,
        CampaignStatus.CANCELLED.value,
    },
    CampaignStatus.WAITING.value: {
        CampaignStatus.RUNNING.value,
        CampaignStatus.CANCELLED.value,
    },
    CampaignStatus.INTERRUPTED.value: {
        CampaignStatus.RUNNING.value,  # Resume
        CampaignStatus.QUEUED.value,
        CampaignStatus.CANCELLED.value,
    },
    CampaignStatus.COMPLETED.value: set(),
    CampaignStatus.FAILED.value: {
        CampaignStatus.QUEUED.value,  # Retry
    },
    CampaignStatus.CANCELLED.value: set(),
}


# ─────────────────────────── CRUD ───────────────────────────

def create_campaign(session: Session, data: CampaignCreate) -> Campaign:
    """Create a new campaign in DRAFT state."""
    campaign = Campaign(
        name=data.name.strip(),
        account_id=data.account_id,
        target_list_id=data.target_list_id,
        action=data.action,
        template_id=data.template_id,
        status=CampaignStatus.DRAFT.value,
        execution_mode=data.execution_mode,
        limit=data.limit,
        priority=data.priority,
    )
    session.add(campaign)
    session.commit()
    session.refresh(campaign)
    return campaign


def get_campaign(session: Session, campaign_id: int) -> Optional[Campaign]:
    return session.get(Campaign, campaign_id)


def list_campaigns(
    session: Session, status: Optional[str] = None
) -> list[Campaign]:
    query = session.query(Campaign)
    if status:
        query = query.filter_by(status=status)
    return query.order_by(Campaign.created_at.desc()).all()


def get_interrupted_campaigns(session: Session) -> list[Campaign]:
    return list_campaigns(session, status=CampaignStatus.INTERRUPTED.value)


def delete_campaign(session: Session, campaign_id: int) -> bool:
    c = get_campaign(session, campaign_id)
    if not c:
        return False
    if c.status in (CampaignStatus.RUNNING.value, CampaignStatus.QUEUED.value):
        raise ValueError("Cannot delete a running or queued campaign. Cancel it first.")
    session.delete(c)
    session.commit()
    return True


# ─────────────────────────── State Machine ──────────────────

def transition_campaign(
    session: Session, campaign_id: int, new_status: str
) -> Campaign:
    """
    Apply a validated state transition to a campaign.
    Raises ValueError on invalid transitions.
    """
    c = get_campaign(session, campaign_id)
    if not c:
        raise ValueError(f"Campaign {campaign_id} not found.")

    allowed = _VALID_TRANSITIONS.get(c.status, set())
    if new_status not in allowed:
        raise ValueError(
            f"Cannot transition campaign from {c.status!r} to {new_status!r}. "
            f"Allowed: {allowed or {'(terminal state)'}}"
        )

    c.status = new_status

    if new_status == CampaignStatus.RUNNING.value and c.started_at is None:
        c.started_at = datetime.utcnow()
    if new_status in (
        CampaignStatus.COMPLETED.value,
        CampaignStatus.FAILED.value,
        CampaignStatus.CANCELLED.value,
    ):
        c.completed_at = datetime.utcnow()

    session.commit()
    session.refresh(c)
    return c


def update_campaign_counters(
    session: Session,
    campaign_id: int,
    processed: int = 0,
    success: int = 0,
    failed: int = 0,
    skipped: int = 0,
    retried: int = 0,
    checkpoint: Optional[int] = None,
) -> None:
    """Atomically update campaign counters and checkpoint."""
    c = get_campaign(session, campaign_id)
    if not c:
        return
    c.processed_count += processed
    c.success_count += success
    c.failure_count += failed
    c.skipped_count += skipped
    c.retry_count += retried
    if checkpoint is not None:
        c.checkpoint = checkpoint
    session.commit()


def reset_campaign_counters(session: Session, campaign_id: int) -> None:
    """Reset all counters to 0 (used when re-running a campaign from scratch)."""
    c = get_campaign(session, campaign_id)
    if not c:
        return
    c.processed_count = 0
    c.success_count = 0
    c.failure_count = 0
    c.skipped_count = 0
    c.retry_count = 0
    c.checkpoint = 0
    c.started_at = None
    c.completed_at = None
    session.commit()

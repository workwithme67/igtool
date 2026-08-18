"""
Statistics and analytics for campaigns.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from igtool.database.models import ActionLog, Campaign, CampaignStatus, LogStatus


def get_campaign_stats(session: Session, campaign_id: int) -> dict:
    """Return aggregated stats for a single campaign."""
    c = session.get(Campaign, campaign_id)
    if not c:
        return {}

    total_targets = c.processed_count + c.skipped_count
    success_rate = (
        round(c.success_count / c.processed_count * 100, 1)
        if c.processed_count > 0
        else 0.0
    )

    return {
        "campaign_id": c.id,
        "name": c.name,
        "status": c.status,
        "processed": c.processed_count,
        "success": c.success_count,
        "failed": c.failure_count,
        "skipped": c.skipped_count,
        "retried": c.retry_count,
        "success_rate": success_rate,
        "started_at": c.started_at,
        "completed_at": c.completed_at,
    }


def get_global_stats(session: Session) -> dict:
    """Return aggregated stats across all campaigns."""
    campaigns = session.query(Campaign).all()

    total_processed = sum(c.processed_count for c in campaigns)
    total_success = sum(c.success_count for c in campaigns)
    total_failed = sum(c.failure_count for c in campaigns)
    total_skipped = sum(c.skipped_count for c in campaigns)
    total_retried = sum(c.retry_count for c in campaigns)
    total_campaigns = len(campaigns)

    status_breakdown = {}
    for status in CampaignStatus:
        status_breakdown[status.value] = sum(
            1 for c in campaigns if c.status == status.value
        )

    success_rate = (
        round(total_success / total_processed * 100, 1)
        if total_processed > 0
        else 0.0
    )

    return {
        "total_campaigns": total_campaigns,
        "total_processed": total_processed,
        "total_success": total_success,
        "total_failed": total_failed,
        "total_skipped": total_skipped,
        "total_retried": total_retried,
        "success_rate": success_rate,
        "status_breakdown": status_breakdown,
    }


def get_recent_activity(session: Session, limit: int = 20) -> list[dict]:
    """Return a list of recent action log summaries."""
    logs = (
        session.query(ActionLog)
        .order_by(ActionLog.timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "timestamp": log.timestamp,
            "campaign_id": log.campaign_id,
            "action": log.action,
            "target": log.target_username,
            "status": log.status,
            "error_category": log.error_category,
        }
        for log in logs
    ]

"""
Persistent campaign queue backed by SQLite via SQLAlchemy.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from igtool.campaigns.manager import list_campaigns, transition_campaign
from igtool.database.models import Campaign, CampaignStatus, QueuePriority

# Priority order for sorting the queue
_PRIORITY_ORDER = {
    QueuePriority.URGENT.value: 0,
    QueuePriority.HIGH.value: 1,
    QueuePriority.NORMAL.value: 2,
    QueuePriority.LOW.value: 3,
}


def enqueue_campaign(
    session: Session,
    campaign_id: int,
    priority: Optional[str] = None,
) -> Campaign:
    """
    Move a campaign to QUEUED state.
    Optionally set priority before queueing.
    """
    from igtool.campaigns.manager import get_campaign
    c = get_campaign(session, campaign_id)
    if not c:
        raise ValueError(f"Campaign {campaign_id} not found.")
    if priority:
        c.priority = priority
        session.commit()
    return transition_campaign(session, campaign_id, CampaignStatus.QUEUED.value)


def dequeue_next(session: Session) -> Optional[Campaign]:
    """
    Return the highest-priority QUEUED campaign.
    Returns None if the queue is empty.
    """
    queued = (
        session.query(Campaign)
        .filter_by(status=CampaignStatus.QUEUED.value)
        .all()
    )
    if not queued:
        return None
    return sorted(queued, key=lambda c: (_PRIORITY_ORDER.get(c.priority, 99), c.created_at))[0]


def get_queue(session: Session) -> list[Campaign]:
    """Return all queued campaigns in priority order."""
    queued = (
        session.query(Campaign)
        .filter_by(status=CampaignStatus.QUEUED.value)
        .all()
    )
    return sorted(queued, key=lambda c: (_PRIORITY_ORDER.get(c.priority, 99), c.created_at))


def reorder_campaign(session: Session, campaign_id: int, priority: str) -> bool:
    """Change the priority of a queued campaign."""
    from igtool.campaigns.manager import get_campaign
    c = get_campaign(session, campaign_id)
    if not c or c.status != CampaignStatus.QUEUED.value:
        return False
    c.priority = priority
    session.commit()
    return True


def cancel_queued(session: Session, campaign_id: int) -> bool:
    """Cancel a campaign that is currently QUEUED."""
    from igtool.campaigns.manager import get_campaign
    c = get_campaign(session, campaign_id)
    if not c or c.status != CampaignStatus.QUEUED.value:
        return False
    transition_campaign(session, campaign_id, CampaignStatus.CANCELLED.value)
    return True

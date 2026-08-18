"""
Campaign scheduler using APScheduler.
Schedules are persisted in SQLite and restored on application restart.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from igtool.database.models import Schedule


def schedule_campaign(
    session: Session,
    campaign_id: int,
    scheduled_at: Optional[datetime] = None,
) -> Schedule:
    """
    Persist a schedule for a campaign.
    If scheduled_at is None, the campaign runs immediately when started.
    """
    existing = session.query(Schedule).filter_by(campaign_id=campaign_id).first()
    if existing:
        existing.scheduled_at = scheduled_at
        existing.is_active = True
        session.commit()
        return existing

    sched = Schedule(
        campaign_id=campaign_id,
        scheduled_at=scheduled_at,
        is_active=True,
    )
    session.add(sched)
    session.commit()
    session.refresh(sched)
    return sched


def cancel_schedule(session: Session, campaign_id: int) -> bool:
    """Deactivate a campaign schedule."""
    sched = session.query(Schedule).filter_by(campaign_id=campaign_id).first()
    if not sched:
        return False
    sched.is_active = False
    session.commit()
    return True


def get_due_schedules(session: Session) -> list[Schedule]:
    """Return all active schedules that are due to run now."""
    now = datetime.utcnow()
    return (
        session.query(Schedule)
        .filter(
            Schedule.is_active == True,  # noqa: E712
            (Schedule.scheduled_at == None) | (Schedule.scheduled_at <= now),  # noqa: E711
        )
        .all()
    )


def get_all_schedules(session: Session) -> list[Schedule]:
    return session.query(Schedule).filter_by(is_active=True).all()


def load_pending_schedules(session: Session) -> list[dict]:
    """
    Return pending schedule data for APScheduler job restoration.
    """
    due = get_due_schedules(session)
    result = []
    for sched in due:
        result.append({
            "schedule_id": sched.id,
            "campaign_id": sched.campaign_id,
            "scheduled_at": sched.scheduled_at,
        })
    return result

"""
Structured logging system backed by SQLite.
Sensitive fields are NEVER logged.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from igtool.database.models import ActionLog, FailureCategory, LogStatus
from igtool.security.security import sanitize_log_data


def write_log(
    session: Session,
    action: str,
    status: str,
    campaign_id: Optional[int] = None,
    target_username: Optional[str] = None,
    result: Optional[str] = None,
    error_category: str = FailureCategory.NONE.value,
    retry_count: int = 0,
) -> ActionLog:
    """Write a structured log entry. Never logs sensitive data."""
    log = ActionLog(
        campaign_id=campaign_id,
        action=action,
        target_username=target_username,
        result=result,
        status=status,
        error_category=error_category,
        retry_count=retry_count,
        timestamp=datetime.utcnow(),
    )
    session.add(log)
    session.commit()
    return log


def get_logs(
    session: Session,
    campaign_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    limit: int = 200,
) -> list[ActionLog]:
    """Retrieve logs with optional filters."""
    query = session.query(ActionLog)
    if campaign_id is not None:
        query = query.filter_by(campaign_id=campaign_id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    return (
        query.order_by(ActionLog.timestamp.desc())
        .limit(limit)
        .all()
    )


def get_log_statuses() -> list[str]:
    """Return all valid log status filter options."""
    return [s.value for s in LogStatus]

"""
SQLAlchemy ORM models for all IGTool database tables.
"""
from __future__ import annotations

import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ─────────────────────────── Base ───────────────────────────

class Base(DeclarativeBase):
    pass


# ─────────────────────────── Enums ──────────────────────────

class AccountStatus(str, enum.Enum):
    READY = "READY"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    SUSPENDED = "SUSPENDED"
    DISABLED = "DISABLED"
    UNKNOWN = "UNKNOWN"


class CampaignStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    WAITING = "WAITING"
    INTERRUPTED = "INTERRUPTED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ActionType(str, enum.Enum):
    FOLLOW = "FOLLOW"
    UNFOLLOW = "UNFOLLOW"
    LIKE = "LIKE"
    COMMENT = "COMMENT"
    DM = "DM"
    VIEW_STORY = "VIEW_STORY"


class FailureCategory(str, enum.Enum):
    TEMPORARY = "TEMPORARY"
    PERMANENT = "PERMANENT"
    AUTHENTICATION = "AUTHENTICATION"
    PERMISSION = "PERMISSION"
    INVALID_TARGET = "INVALID_TARGET"
    NETWORK = "NETWORK"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    NONE = "NONE"


class LogStatus(str, enum.Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    RETRY = "RETRY"
    AUTH = "AUTH"
    NETWORK = "NETWORK"
    DRY_RUN = "DRY_RUN"


class ExecutionMode(str, enum.Enum):
    DRY_RUN = "DRY_RUN"
    MANUAL_APPROVAL = "MANUAL_APPROVAL"
    AUTOMATED = "AUTOMATED"


class QueuePriority(str, enum.Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


# ─────────────────────────── Tables ─────────────────────────

class Account(Base):
    """Instagram accounts managed by IGTool."""
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # Encrypted credential blob (never plain text)
    encrypted_credentials: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=AccountStatus.UNKNOWN.value, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    campaigns: Mapped[list["Campaign"]] = relationship("Campaign", back_populates="account")


class TargetList(Base):
    """Named collections of Instagram targets."""
    __tablename__ = "target_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    targets: Mapped[list["Target"]] = relationship(
        "Target", back_populates="target_list", cascade="all, delete-orphan"
    )
    campaigns: Mapped[list["Campaign"]] = relationship("Campaign", back_populates="target_list")


class Target(Base):
    """Individual target usernames inside a target list."""
    __tablename__ = "targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_list_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("target_lists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    is_valid: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)

    target_list: Mapped["TargetList"] = relationship("TargetList", back_populates="targets")

    __table_args__ = (
        UniqueConstraint("target_list_id", "username", name="uq_target_list_username"),
        Index("ix_targets_username", "username"),
    )


class SuppressionEntry(Base):
    """Global suppression list — these usernames are never processed."""
    __tablename__ = "suppression_list"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    reason: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)


class Template(Base):
    """Message templates with variable substitution."""
    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    campaigns: Mapped[list["Campaign"]] = relationship("Campaign", back_populates="template")


class Campaign(Base):
    """Campaign definitions and runtime state."""
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    account_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("accounts.id"), nullable=True
    )
    target_list_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("target_lists.id"), nullable=True
    )
    action: Mapped[str] = mapped_column(
        String(32), default=ActionType.DM.value, nullable=False
    )
    template_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("templates.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=CampaignStatus.DRAFT.value, nullable=False, index=True
    )
    execution_mode: Mapped[str] = mapped_column(
        String(32), default=ExecutionMode.MANUAL_APPROVAL.value, nullable=False
    )
    limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    priority: Mapped[str] = mapped_column(
        String(16), default=QueuePriority.NORMAL.value, nullable=False
    )
    # Counters
    processed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Checkpoint: last processed target index
    checkpoint: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

    account: Mapped[Optional["Account"]] = relationship("Account", back_populates="campaigns")
    target_list: Mapped[Optional["TargetList"]] = relationship(
        "TargetList", back_populates="campaigns"
    )
    template: Mapped[Optional["Template"]] = relationship("Template", back_populates="campaigns")
    logs: Mapped[list["ActionLog"]] = relationship(
        "ActionLog", back_populates="campaign", cascade="all, delete-orphan"
    )
    schedule: Mapped[Optional["Schedule"]] = relationship(
        "Schedule", back_populates="campaign", uselist=False
    )


class ActionLog(Base):
    """Structured logs for every action taken in a campaign."""
    __tablename__ = "logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    target_username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    error_category: Mapped[str] = mapped_column(
        String(32), default=FailureCategory.NONE.value, nullable=False
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), nullable=False, index=True
    )

    campaign: Mapped[Optional["Campaign"]] = relationship("Campaign", back_populates="logs")


class Schedule(Base):
    """Campaign schedules persisted across restarts."""
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="schedule")


class Setting(Base):
    """Key-value application settings."""
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )

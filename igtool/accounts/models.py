"""Pydantic models for account data transfer."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class AccountCreate(BaseModel):
    username: str
    display_name: Optional[str] = None
    provider: str = "mock"


class AccountRead(BaseModel):
    id: int
    username: str
    display_name: Optional[str]
    status: str
    is_active: bool
    provider: str
    last_used_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class AccountStatusUpdate(BaseModel):
    status: str

"""
Pydantic schemas for campaign data transfer and validation.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=128)
    account_id: Optional[int] = None
    target_list_id: Optional[int] = None
    action: str = "DM"
    template_id: Optional[int] = None
    limit: int = Field(default=100, ge=1, le=100_000)
    execution_mode: str = "MANUAL_APPROVAL"
    priority: str = "NORMAL"


class CampaignRead(BaseModel):
    id: int
    name: str
    account_id: Optional[int]
    target_list_id: Optional[int]
    action: str
    template_id: Optional[int]
    status: str
    execution_mode: str
    limit: int
    priority: str
    processed_count: int
    success_count: int
    failure_count: int
    skipped_count: int
    retry_count: int
    checkpoint: int
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class CampaignProgress(BaseModel):
    campaign_id: int
    name: str
    status: str
    total: int
    processed: int
    success: int
    failed: int
    skipped: int
    percentage: float


class DryRunResult(BaseModel):
    campaign_name: str
    total_targets: int
    duplicates_removed: int
    suppressed: int
    eligible: int
    previews: list[str]
    is_dry_run: bool = True

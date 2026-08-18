"""Tests for campaign creation, states, dry run, and engine."""
from __future__ import annotations

import pytest

from igtool.accounts.manager import add_account
from igtool.campaigns.manager import (
    create_campaign,
    delete_campaign,
    get_campaign,
    get_interrupted_campaigns,
    list_campaigns,
    reset_campaign_counters,
    transition_campaign,
    update_campaign_counters,
)
from igtool.campaigns.models import CampaignCreate
from igtool.database.models import CampaignStatus
from igtool.messaging.templates import create_template
from igtool.targeting.manager import (
    create_target_list,
    import_from_usernames,
)


def _make_campaign(session, name="Test Campaign", limit=10, **kwargs) -> object:
    data = CampaignCreate(name=name, limit=limit, **kwargs)
    return create_campaign(session, data)


# ─────────────────────────── Campaign CRUD ──────────────────

def test_create_campaign(session):
    c = _make_campaign(session)
    assert c.id is not None
    assert c.status == CampaignStatus.DRAFT.value


def test_list_campaigns(session):
    _make_campaign(session, "C1")
    _make_campaign(session, "C2")
    assert len(list_campaigns(session)) == 2


def test_list_campaigns_by_status(session):
    _make_campaign(session, "Draft One")
    assert len(list_campaigns(session, status="DRAFT")) == 1
    assert len(list_campaigns(session, status="RUNNING")) == 0


def test_get_campaign(session):
    c = _make_campaign(session)
    found = get_campaign(session, c.id)
    assert found is not None


def test_delete_campaign_draft(session):
    c = _make_campaign(session)
    assert delete_campaign(session, c.id) is True
    assert list_campaigns(session) == []


# ─────────────────────────── State Machine ──────────────────

def test_valid_transition_draft_to_queued(session):
    c = _make_campaign(session)
    updated = transition_campaign(session, c.id, CampaignStatus.QUEUED.value)
    assert updated.status == CampaignStatus.QUEUED.value


def test_valid_transition_queued_to_running(session):
    c = _make_campaign(session)
    transition_campaign(session, c.id, CampaignStatus.QUEUED.value)
    transition_campaign(session, c.id, CampaignStatus.RUNNING.value)
    assert get_campaign(session, c.id).status == CampaignStatus.RUNNING.value


def test_valid_transition_running_to_paused(session):
    c = _make_campaign(session)
    transition_campaign(session, c.id, CampaignStatus.QUEUED.value)
    transition_campaign(session, c.id, CampaignStatus.RUNNING.value)
    transition_campaign(session, c.id, CampaignStatus.PAUSED.value)
    assert get_campaign(session, c.id).status == CampaignStatus.PAUSED.value


def test_invalid_transition_raises(session):
    c = _make_campaign(session)
    with pytest.raises(ValueError, match="Cannot transition"):
        transition_campaign(session, c.id, CampaignStatus.RUNNING.value)


def test_terminal_state_cannot_transition(session):
    c = _make_campaign(session)
    transition_campaign(session, c.id, CampaignStatus.QUEUED.value)
    transition_campaign(session, c.id, CampaignStatus.CANCELLED.value)
    with pytest.raises(ValueError):
        transition_campaign(session, c.id, CampaignStatus.RUNNING.value)


def test_running_to_completed(session):
    c = _make_campaign(session)
    transition_campaign(session, c.id, CampaignStatus.QUEUED.value)
    transition_campaign(session, c.id, CampaignStatus.RUNNING.value)
    transition_campaign(session, c.id, CampaignStatus.COMPLETED.value)
    assert get_campaign(session, c.id).status == CampaignStatus.COMPLETED.value


def test_interrupted_campaign_can_resume(session):
    c = _make_campaign(session)
    transition_campaign(session, c.id, CampaignStatus.QUEUED.value)
    transition_campaign(session, c.id, CampaignStatus.RUNNING.value)
    transition_campaign(session, c.id, CampaignStatus.INTERRUPTED.value)
    interrupted = get_interrupted_campaigns(session)
    assert len(interrupted) == 1
    # Can resume (transition back to RUNNING)
    transition_campaign(session, c.id, CampaignStatus.RUNNING.value)
    assert get_campaign(session, c.id).status == CampaignStatus.RUNNING.value


# ─────────────────────────── Counters ───────────────────────

def test_update_campaign_counters(session):
    c = _make_campaign(session)
    update_campaign_counters(session, c.id, processed=5, success=3, failed=1, skipped=1)
    fresh = get_campaign(session, c.id)
    assert fresh.processed_count == 5
    assert fresh.success_count == 3
    assert fresh.failure_count == 1


def test_reset_campaign_counters(session):
    c = _make_campaign(session)
    update_campaign_counters(session, c.id, processed=10, success=8)
    reset_campaign_counters(session, c.id)
    fresh = get_campaign(session, c.id)
    assert fresh.processed_count == 0
    assert fresh.success_count == 0
    assert fresh.checkpoint == 0


# ─────────────────────────── Dry Run ────────────────────────

def test_dry_run(session, mock_provider):
    tl = create_target_list(session, "DryList")
    import_from_usernames(session, tl.id, [f"user{i}" for i in range(10)])
    tmpl = create_template(session, "DryTmpl", "Hi {username}!")
    c = _make_campaign(session, "Dry Campaign", target_list_id=tl.id, template_id=tmpl.id, limit=10)

    from igtool.campaigns.engine import CampaignEngine
    engine = CampaignEngine(session, provider=mock_provider)
    result = engine.run_dry_run(c.id)

    assert result["is_dry_run"] is True
    assert result["eligible"] <= 10
    # No provider execution history (dry run)
    assert len(mock_provider.get_execution_history()) == 0


# ─────────────────────────── Engine ─────────────────────────

def test_engine_runs_campaign(session, mock_provider):
    tl = create_target_list(session, "RunList")
    import_from_usernames(session, tl.id, [f"user{i}" for i in range(5)])
    c = _make_campaign(session, "Run Campaign", target_list_id=tl.id, limit=5)

    from igtool.campaigns.engine import CampaignEngine
    engine = CampaignEngine(session, provider=mock_provider)
    stats = engine.run(c.id)

    assert stats.processed == 5
    assert stats.success + stats.skipped + stats.failed == 5  # All processed
    assert get_campaign(session, c.id).status == CampaignStatus.COMPLETED.value


def test_engine_respects_limit(session, mock_provider):
    tl = create_target_list(session, "LimitList")
    import_from_usernames(session, tl.id, [f"user{i}" for i in range(20)])
    c = _make_campaign(session, "Limited", target_list_id=tl.id, limit=5)

    from igtool.campaigns.engine import CampaignEngine
    engine = CampaignEngine(session, provider=mock_provider)
    stats = engine.run(c.id)

    assert stats.processed == 5


def test_engine_checkpoint_saved(session, mock_provider):
    tl = create_target_list(session, "CheckList")
    import_from_usernames(session, tl.id, [f"user{i}" for i in range(5)])
    c = _make_campaign(session, "Checkpoint", target_list_id=tl.id, limit=5)

    from igtool.campaigns.engine import CampaignEngine
    engine = CampaignEngine(session, provider=mock_provider)
    engine.run(c.id)

    fresh = get_campaign(session, c.id)
    assert fresh.checkpoint > 0


def test_engine_retry_with_failures(session, mock_provider_with_failures):
    tl = create_target_list(session, "RetryList")
    import_from_usernames(session, tl.id, [f"user{i}" for i in range(5)])
    c = _make_campaign(session, "Retry Campaign", target_list_id=tl.id, limit=5)

    from igtool.campaigns.engine import CampaignEngine
    engine = CampaignEngine(session, provider=mock_provider_with_failures)
    stats = engine.run(c.id)

    # Campaign should complete regardless of failures
    assert get_campaign(session, c.id).status == CampaignStatus.COMPLETED.value
    assert stats.processed == 5

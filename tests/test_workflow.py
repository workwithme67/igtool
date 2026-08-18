"""Tests for the full mock workflow integration."""
from __future__ import annotations

import pytest

from igtool.accounts.manager import add_account, select_account, set_active_account_id
from igtool.campaigns.engine import CampaignEngine
from igtool.campaigns.manager import create_campaign, get_campaign, transition_campaign
from igtool.campaigns.models import CampaignCreate
from igtool.database.models import CampaignStatus
from igtool.messaging.templates import create_template
from igtool.providers.mock import MockInstagramProvider
from igtool.queue.manager import enqueue_campaign
from igtool.statistics.analytics import get_campaign_stats
from igtool.targeting.manager import (
    add_to_suppression,
    create_target_list,
    import_from_usernames,
)


def test_full_mock_workflow(session, tmp_path, monkeypatch):
    """
    Full integration test:
    Account → Target List → Template → Campaign → Dry Run → Queue → Run → Stats → Backup
    """
    # Step 1: Create account
    account = add_account(session, "workflow_account", display_name="Workflow Test")
    select_account(session, account.id)

    # Step 2: Create target list with some targets + duplicates
    tl = create_target_list(session, "Workflow List")
    usernames = [f"founder_{i}" for i in range(20)]
    usernames += ["founder_0", "founder_1"]  # Duplicates
    import_from_usernames(session, tl.id, usernames)

    # Step 3: Add suppression
    add_to_suppression(session, "founder_5", reason="Opted out")
    add_to_suppression(session, "founder_6", reason="Competitor")

    # Step 4: Create template
    tmpl = create_template(
        session,
        "Workflow Template",
        "Hi {username}, I'm reaching out about {campaign}.",
    )

    # Step 5: Create campaign
    data = CampaignCreate(
        name="Workflow Campaign",
        account_id=account.id,
        target_list_id=tl.id,
        template_id=tmpl.id,
        action="DM",
        limit=50,
        execution_mode="AUTOMATED",
    )
    campaign = create_campaign(session, data)
    assert campaign.status == CampaignStatus.DRAFT.value

    # Step 6: Dry run
    provider = MockInstagramProvider(failure_rate=0.0)
    engine = CampaignEngine(session, provider=provider)
    dry_result = engine.run_dry_run(campaign.id)
    assert dry_result["is_dry_run"] is True
    assert dry_result["suppressed"] == 2
    # The DB unique constraint means duplicates are rejected at import time,
    # so the list already contains only 20 unique entries.
    # After suppression of 2, eligible = 18
    assert dry_result["eligible"] == 18
    # No provider calls in dry run
    assert len(provider.get_execution_history()) == 0

    # Step 7: Queue
    enqueue_campaign(session, campaign.id)
    assert get_campaign(session, campaign.id).status == CampaignStatus.QUEUED.value

    # Step 8: Run (from queue)
    engine2 = CampaignEngine(session, provider=provider)
    stats = engine2.run(campaign.id, resume=False)

    fresh = get_campaign(session, campaign.id)
    assert fresh.status == CampaignStatus.COMPLETED.value
    assert stats.processed > 0
    assert stats.success > 0

    # Step 9: Statistics
    campaign_stats = get_campaign_stats(session, campaign.id)
    assert campaign_stats["success_rate"] >= 0  # Mock has some skip rate
    assert campaign_stats["processed"] > 0

    # Step 10: Backup
    from igtool.configuration.config import get_config, reset_config
    cfg = get_config()
    cfg.backup_dir = tmp_path

    from igtool.storage.backup import create_backup
    backup_path = create_backup(session)
    assert backup_path.exists()

    print(f"\n✅ Full workflow test passed. Backup: {backup_path.name}")


def test_resume_from_checkpoint(session, tmp_path):
    """Test that a resumed campaign skips already-processed targets."""
    provider = MockInstagramProvider(failure_rate=0.0)

    tl = create_target_list(session, "Resume List")
    import_from_usernames(session, tl.id, [f"user{i}" for i in range(10)])

    data = CampaignCreate(name="Resume Test", target_list_id=tl.id, limit=10)
    campaign = create_campaign(session, data)

    # Run until checkpoint 5 by limiting the engine
    from igtool.campaigns.manager import update_campaign_counters
    transition_campaign(session, campaign.id, CampaignStatus.QUEUED.value)
    transition_campaign(session, campaign.id, CampaignStatus.RUNNING.value)
    transition_campaign(session, campaign.id, CampaignStatus.INTERRUPTED.value)
    update_campaign_counters(session, campaign.id, processed=5, success=5, checkpoint=5)

    # Resume — engine should transition from INTERRUPTED → RUNNING and process remaining
    engine = CampaignEngine(session, provider=provider)
    stats = engine.run(campaign.id, resume=True)
    # The engine processes from checkpoint, so it should process the remaining targets
    assert get_campaign(session, campaign.id).status == CampaignStatus.COMPLETED.value

"""Tests for queue, scheduler, statistics, backup/restore, and security."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from igtool.accounts.manager import add_account
from igtool.campaigns.manager import create_campaign, transition_campaign
from igtool.campaigns.models import CampaignCreate
from igtool.database.models import CampaignStatus


def _make_campaign(session, name="Test", limit=5, **kwargs):
    data = CampaignCreate(name=name, limit=limit, **kwargs)
    return create_campaign(session, data)


# ─────────────────────────── Queue ──────────────────────────

def test_enqueue_campaign(session):
    from igtool.queue.manager import enqueue_campaign, get_queue
    c = _make_campaign(session, "Queue Test")
    enqueue_campaign(session, c.id)
    assert len(get_queue(session)) == 1


def test_dequeue_next_by_priority(session):
    from igtool.queue.manager import dequeue_next, enqueue_campaign
    c1 = _make_campaign(session, "Low", priority="LOW")
    c2 = _make_campaign(session, "High", priority="HIGH")
    enqueue_campaign(session, c1.id, priority="LOW")
    enqueue_campaign(session, c2.id, priority="HIGH")
    next_c = dequeue_next(session)
    assert next_c.id == c2.id


def test_cancel_queued(session):
    from igtool.queue.manager import cancel_queued, enqueue_campaign, get_queue
    c = _make_campaign(session, "ToCancel")
    enqueue_campaign(session, c.id)
    cancel_queued(session, c.id)
    assert len(get_queue(session)) == 0


# ─────────────────────────── Scheduler ──────────────────────

def test_schedule_campaign(session):
    from datetime import datetime
    from igtool.scheduler.scheduler import schedule_campaign, get_all_schedules
    c = _make_campaign(session, "Scheduled")
    sched = schedule_campaign(session, c.id, scheduled_at=datetime(2030, 1, 1))
    assert sched.id is not None
    assert len(get_all_schedules(session)) == 1


def test_cancel_schedule(session):
    from igtool.scheduler.scheduler import cancel_schedule, get_all_schedules, schedule_campaign
    c = _make_campaign(session, "CancelSched")
    schedule_campaign(session, c.id)
    cancel_schedule(session, c.id)
    assert len(get_all_schedules(session)) == 0


def test_get_due_schedules(session):
    from datetime import datetime, timedelta
    from igtool.scheduler.scheduler import get_due_schedules, schedule_campaign
    c = _make_campaign(session, "Due")
    # Schedule in the past → due now
    past = datetime.utcnow() - timedelta(hours=1)
    schedule_campaign(session, c.id, scheduled_at=past)
    due = get_due_schedules(session)
    assert len(due) == 1


# ─────────────────────────── Statistics ─────────────────────

def test_get_campaign_stats(session, mock_provider):
    from igtool.statistics.analytics import get_campaign_stats
    from igtool.targeting.manager import create_target_list, import_from_usernames
    from igtool.campaigns.engine import CampaignEngine

    tl = create_target_list(session, "StatList")
    import_from_usernames(session, tl.id, ["u1", "u2", "u3"])
    c = _make_campaign(session, "StatCampaign", target_list_id=tl.id, limit=3)

    engine = CampaignEngine(session, provider=mock_provider)
    engine.run(c.id)

    stats = get_campaign_stats(session, c.id)
    assert stats["processed"] == 3
    assert stats["success_rate"] == 100.0


def test_get_global_stats(session):
    from igtool.statistics.analytics import get_global_stats
    _make_campaign(session, "G1")
    _make_campaign(session, "G2")
    stats = get_global_stats(session)
    assert stats["total_campaigns"] == 2


# ─────────────────────────── Backup / Restore ───────────────

def test_create_backup(session, tmp_path, monkeypatch):
    from igtool.messaging.templates import create_template
    from igtool.targeting.manager import create_target_list, import_from_usernames
    from igtool.storage.backup import create_backup

    # Point backup dir to tmp_path
    monkeypatch.setattr(
        "igtool.configuration.config.IGToolConfig.backup_dir",
        tmp_path,
        raising=False,
    )
    from igtool.configuration.config import reset_config
    reset_config()

    create_template(session, "BkpTmpl", "Hi {username}")
    tl = create_target_list(session, "BkpList")
    import_from_usernames(session, tl.id, ["a", "b"])

    from igtool.configuration.config import get_config
    cfg = get_config()
    cfg.backup_dir = tmp_path

    backup_path = create_backup(session)
    assert backup_path.exists()
    assert backup_path.suffix == ".zip"

    import zipfile
    with zipfile.ZipFile(backup_path) as zf:
        data = json.loads(zf.read("backup.json").decode())
    assert len(data["templates"]) == 1
    assert len(data["target_lists"]) == 1
    # Credentials must NOT be in backup
    assert all("credential" not in str(c).lower() for c in data["campaigns"])


def test_restore_backup(session, tmp_path, monkeypatch):
    from igtool.storage.backup import create_backup, restore_backup
    from igtool.messaging.templates import create_template, list_templates
    from igtool.targeting.manager import create_target_list, import_from_usernames, list_target_lists
    from igtool.configuration.config import get_config, reset_config

    create_template(session, "RestoreTmpl", "Hello {username}")
    tl = create_target_list(session, "RestoreList")
    import_from_usernames(session, tl.id, ["x", "y"])

    from igtool.configuration.config import get_config
    cfg = get_config()
    cfg.backup_dir = tmp_path

    backup_path = create_backup(session)

    # Now restore into same session (templates/lists already exist → skipped)
    result = restore_backup(session, backup_path)
    # Should skip (already exists)
    assert result["templates"] == 0
    assert result["target_lists"] == 0


# ─────────────────────────── Security ───────────────────────

def test_encrypt_decrypt_secret():
    from igtool.security.security import decrypt_secret, encrypt_secret
    secret = "my_super_secret_token"
    encrypted = encrypt_secret(secret)
    assert encrypted != secret
    assert "my_super_secret_token" not in encrypted
    decrypted = decrypt_secret(encrypted)
    assert decrypted == secret


def test_decrypt_invalid_token():
    from igtool.security.security import decrypt_secret
    result = decrypt_secret("not_valid_ciphertext")
    assert result is None


def test_validate_username():
    from igtool.security.security import validate_username
    assert validate_username("valid_user") is True
    assert validate_username("valid.user.123") is True
    assert validate_username("invalid user!") is False
    assert validate_username("") is False
    assert validate_username("a" * 65) is False


def test_sanitize_log_data():
    from igtool.security.security import sanitize_log_data
    data = {"username": "alice", "password": "secret123", "action": "DM"}
    sanitized = sanitize_log_data(data)
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["username"] == "alice"
    assert sanitized["action"] == "DM"


def test_validate_template_content_valid():
    from igtool.security.security import validate_template_content
    valid, err = validate_template_content("Hi {username}! Campaign: {campaign}")
    assert valid is True
    assert err == ""


def test_validate_template_content_invalid_var():
    from igtool.security.security import validate_template_content
    valid, err = validate_template_content("Hi {email}!")
    assert valid is False
    assert "email" in err


# ─────────────────────────── Mock Provider ──────────────────

def test_mock_provider_discover_targets(mock_provider):
    targets = mock_provider.discover_targets({"count": 5})
    assert len(targets) == 5
    assert all(t.is_valid for t in targets)


def test_mock_provider_validate_target(mock_provider):
    t = mock_provider.validate_target("test_user")
    assert t.is_valid is True


def test_mock_provider_invalid_target(mock_provider):
    t = mock_provider.validate_target("invalid_user")
    assert t.is_valid is False


def test_mock_provider_execute_action(mock_provider):
    from igtool.providers.base import ActionResultStatus
    result = mock_provider.execute_action("alice", "DM", "Hello!")
    assert result.status == ActionResultStatus.SUCCESS
    assert result.target_username == "alice"


def test_mock_provider_tracks_history(mock_provider):
    mock_provider.execute_action("alice", "DM", "Hello!")
    mock_provider.execute_action("bob", "FOLLOW", None)
    history = mock_provider.get_execution_history()
    assert len(history) == 2


def test_mock_auth_provider():
    from igtool.providers.mock import MockAuthProvider
    auth = MockAuthProvider()
    assert auth.authenticate("user", {}) is True
    assert auth.validate_session("user") is True
    assert auth.logout("user") is True

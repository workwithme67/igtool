"""Tests for the database layer."""
from __future__ import annotations

import pytest
from sqlalchemy import inspect

from igtool.database.database import get_engine, init_db
from igtool.database.models import (
    Account,
    ActionLog,
    Campaign,
    Schedule,
    Setting,
    SuppressionEntry,
    Target,
    TargetList,
    Template,
)


def test_all_tables_created():
    """All expected tables must exist after init_db."""
    init_db()
    engine = get_engine()
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "accounts", "campaigns", "targets", "target_lists",
        "templates", "logs", "schedules", "settings", "suppression_list",
    }
    assert expected.issubset(tables), f"Missing tables: {expected - tables}"


def test_account_model(session):
    """Can create and retrieve an Account."""
    acc = Account(username="test_user", status="READY", provider="mock")
    session.add(acc)
    session.commit()
    found = session.query(Account).filter_by(username="test_user").first()
    assert found is not None
    assert found.status == "READY"


def test_target_list_model(session):
    """Can create TargetList with Targets."""
    tl = TargetList(name="Test List")
    session.add(tl)
    session.commit()
    t = Target(target_list_id=tl.id, username="user123")
    session.add(t)
    session.commit()
    assert session.query(Target).filter_by(target_list_id=tl.id).count() == 1


def test_template_model(session):
    """Can create a Template."""
    tmpl = Template(name="Outreach", content="Hi {username}!")
    session.add(tmpl)
    session.commit()
    found = session.query(Template).first()
    assert found.content == "Hi {username}!"


def test_campaign_model(session):
    """Can create a Campaign with DRAFT status."""
    c = Campaign(name="Test Campaign", status="DRAFT", action="DM", limit=100)
    session.add(c)
    session.commit()
    assert session.query(Campaign).count() == 1


def test_log_model(session):
    """Can create an ActionLog."""
    log = ActionLog(action="DM", status="SUCCESS", target_username="user1")
    session.add(log)
    session.commit()
    assert session.query(ActionLog).count() == 1


def test_suppression_model(session):
    """Can create SuppressionEntry."""
    entry = SuppressionEntry(username="blocked_user")
    session.add(entry)
    session.commit()
    assert session.query(SuppressionEntry).count() == 1

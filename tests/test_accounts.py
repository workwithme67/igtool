"""Tests for account management."""
from __future__ import annotations

import pytest

from igtool.accounts.manager import (
    add_account,
    get_account,
    get_account_by_username,
    list_accounts,
    remove_account,
    select_account,
    get_active_account_id,
    set_active_account_id,
    store_credentials,
    load_credentials,
)


def test_add_account(session):
    acc = add_account(session, "test_user", display_name="Test")
    assert acc.id is not None
    assert acc.username == "test_user"
    assert acc.status == "READY"


def test_add_account_strips_at(session):
    acc = add_account(session, "@myaccount")
    assert acc.username == "myaccount"


def test_add_duplicate_account_raises(session):
    add_account(session, "duplicate_user")
    with pytest.raises(ValueError, match="already exists"):
        add_account(session, "duplicate_user")


def test_add_invalid_username_raises(session):
    with pytest.raises(ValueError):
        add_account(session, "invalid username!")


def test_list_accounts(session):
    add_account(session, "user_one")
    add_account(session, "user_two")
    accs = list_accounts(session)
    assert len(accs) == 2


def test_get_account(session):
    acc = add_account(session, "findme")
    found = get_account(session, acc.id)
    assert found.username == "findme"


def test_get_account_by_username(session):
    add_account(session, "byname")
    found = get_account_by_username(session, "byname")
    assert found is not None


def test_select_account_sets_active(session):
    set_active_account_id(None)
    acc = add_account(session, "selector")
    select_account(session, acc.id)
    assert get_active_account_id() == acc.id


def test_remove_account_soft_deletes(session):
    acc = add_account(session, "todelete")
    remove_account(session, acc.id)
    found = get_account(session, acc.id)
    assert found.is_active is False
    assert found.status == "DISABLED"


def test_store_and_load_credentials(session):
    acc = add_account(session, "creduser")
    credentials = {"access_token": "fake_token"}
    store_credentials(session, acc.id, credentials)
    loaded = load_credentials(session, acc.id)
    # loaded should equal the stored dict
    assert loaded == credentials
    # and the DB should NOT store the raw token
    found = get_account(session, acc.id)
    assert "fake_token" not in (found.encrypted_credentials or "")


def test_remove_nonexistent_account(session):
    result = remove_account(session, 99999)
    assert result is False

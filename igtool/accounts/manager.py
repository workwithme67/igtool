"""
Account manager: CRUD + selection + status for Instagram accounts.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from igtool.database.models import Account, AccountStatus
from igtool.security.security import (
    decrypt_secret,
    encrypt_secret,
    sanitize_username,
    validate_username,
)

# ─────────────────────────── State ──────────────────────────

_active_account_id: Optional[int] = None


def get_active_account_id() -> Optional[int]:
    return _active_account_id


def set_active_account_id(account_id: Optional[int]) -> None:
    global _active_account_id
    _active_account_id = account_id


# ─────────────────────────── CRUD ───────────────────────────

def add_account(
    session: Session,
    username: str,
    display_name: Optional[str] = None,
    provider: str = "mock",
) -> Account:
    """
    Add a new account. Credentials are NOT stored here.
    Use store_credentials() separately to store encrypted creds.
    """
    username = sanitize_username(username)
    if not validate_username(username):
        raise ValueError(f"Invalid Instagram username: '{username}'")

    existing = session.query(Account).filter_by(username=username).first()
    if existing:
        raise ValueError(f"Account @{username} already exists.")

    account = Account(
        username=username,
        display_name=display_name or username,
        status=AccountStatus.READY.value,
        provider=provider,
        is_active=True,
    )
    session.add(account)
    session.commit()
    session.refresh(account)
    return account


def list_accounts(session: Session, active_only: bool = False) -> list[Account]:
    """Return all accounts, optionally filtered to active ones."""
    query = session.query(Account)
    if active_only:
        query = query.filter_by(is_active=True)
    return query.order_by(Account.created_at).all()


def get_account(session: Session, account_id: int) -> Optional[Account]:
    """Return an account by ID, or None."""
    return session.get(Account, account_id)


def get_account_by_username(session: Session, username: str) -> Optional[Account]:
    """Return an account by username, or None."""
    username = sanitize_username(username)
    return session.query(Account).filter_by(username=username).first()


def select_account(session: Session, account_id: int) -> Account:
    """Select the given account as the active account."""
    account = get_account(session, account_id)
    if not account:
        raise ValueError(f"Account ID {account_id} not found.")
    if not account.is_active:
        raise ValueError(f"Account @{account.username} is disabled.")
    set_active_account_id(account_id)
    account.last_used_at = datetime.utcnow()
    session.commit()
    return account


def remove_account(session: Session, account_id: int) -> bool:
    """Soft-delete an account by marking it inactive."""
    account = get_account(session, account_id)
    if not account:
        return False
    account.is_active = False
    account.status = AccountStatus.DISABLED.value
    session.commit()
    if get_active_account_id() == account_id:
        set_active_account_id(None)
    return True


def update_account_status(
    session: Session, account_id: int, status: AccountStatus
) -> bool:
    """Update the status of an account."""
    account = get_account(session, account_id)
    if not account:
        return False
    account.status = status.value
    session.commit()
    return True


def store_credentials(
    session: Session, account_id: int, credential_dict: dict
) -> bool:
    """
    Encrypt and store credentials for an account.
    The plaintext dict is immediately discarded — only encrypted blob is saved.
    """
    import json
    account = get_account(session, account_id)
    if not account:
        return False
    plaintext = json.dumps(credential_dict)
    account.encrypted_credentials = encrypt_secret(plaintext)
    session.commit()
    return True


def load_credentials(session: Session, account_id: int) -> Optional[dict]:
    """
    Decrypt and return credentials for an account.
    Returns None if no credentials stored or decryption fails.
    Never logs the returned value.
    """
    import json
    account = get_account(session, account_id)
    if not account or not account.encrypted_credentials:
        return None
    plaintext = decrypt_secret(account.encrypted_credentials)
    if plaintext is None:
        return None
    try:
        return json.loads(plaintext)
    except (json.JSONDecodeError, Exception):
        return None


def get_active_account(session: Session) -> Optional[Account]:
    """Return the currently selected account, or None."""
    aid = get_active_account_id()
    if aid is None:
        return None
    return get_account(session, aid)

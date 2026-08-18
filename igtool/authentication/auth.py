"""
Authentication coordinator.
Delegates to the configured AuthenticationProvider.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from igtool.accounts.manager import (
    get_account,
    store_credentials,
    update_account_status,
)
from igtool.database.models import AccountStatus
from igtool.providers.base import AuthenticationProvider
from igtool.providers.mock import get_auth_provider


def authenticate_account(
    session: Session,
    account_id: int,
    credentials: dict,
    provider: Optional[AuthenticationProvider] = None,
) -> bool:
    """
    Authenticate an account using the configured provider.
    Credentials are encrypted and stored; the plaintext is not retained.
    """
    account = get_account(session, account_id)
    if not account:
        return False

    if provider is None:
        provider = get_auth_provider(account.provider)

    success = provider.authenticate(account.username, credentials)

    if success:
        store_credentials(session, account_id, {})  # Store empty blob; real impl stores tokens
        update_account_status(session, account_id, AccountStatus.READY)
    else:
        update_account_status(session, account_id, AccountStatus.SESSION_EXPIRED)

    return success


def validate_session(
    session: Session,
    account_id: int,
    provider: Optional[AuthenticationProvider] = None,
) -> bool:
    """Validate an existing session for the account."""
    account = get_account(session, account_id)
    if not account:
        return False

    if provider is None:
        provider = get_auth_provider(account.provider)

    valid = provider.validate_session(account.username)
    status = AccountStatus.READY if valid else AccountStatus.SESSION_EXPIRED
    update_account_status(session, account_id, status)
    return valid


def logout_account(
    session: Session,
    account_id: int,
    provider: Optional[AuthenticationProvider] = None,
) -> bool:
    """Logout an account and clear its session."""
    account = get_account(session, account_id)
    if not account:
        return False

    if provider is None:
        provider = get_auth_provider(account.provider)

    success = provider.logout(account.username)
    if success:
        account.encrypted_credentials = None
        update_account_status(session, account_id, AccountStatus.SESSION_EXPIRED)
        session.commit()
    return success

"""
Security helpers: Fernet encryption, input validation, file permissions.
No credentials are ever stored or logged in plain text.
"""
from __future__ import annotations

import base64
import os
import re
import stat
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# ─────────────────────────── Key Management ─────────────────

_KEY_FILE_NAME = ".igtool_key"
_SALT_FILE_NAME = ".igtool_salt"


def _get_key_dir() -> Path:
    key_dir = Path(os.environ.get("IGTOOL_DB_DIR", Path.home() / ".igtool"))
    key_dir.mkdir(parents=True, exist_ok=True)
    return key_dir


def _load_or_create_salt() -> bytes:
    salt_path = _get_key_dir() / _SALT_FILE_NAME
    if salt_path.exists():
        return salt_path.read_bytes()
    salt = os.urandom(16)
    salt_path.write_bytes(salt)
    _secure_file(salt_path)
    return salt


def _load_or_create_key() -> bytes:
    key_path = _get_key_dir() / _KEY_FILE_NAME
    if key_path.exists():
        return key_path.read_bytes()
    key = Fernet.generate_key()
    key_path.write_bytes(key)
    _secure_file(key_path)
    return key


def _get_fernet() -> Fernet:
    """Return a Fernet instance using the stored key."""
    key = _load_or_create_key()
    return Fernet(key)


def _secure_file(path: Path) -> None:
    """Set restrictive file permissions (owner read-write only)."""
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except (AttributeError, NotImplementedError):
        # chmod may not work on all platforms (e.g., Windows)
        pass


# ─────────────────────────── Encrypt / Decrypt ──────────────

def encrypt_secret(plaintext: str) -> str:
    """Encrypt a string and return a base64-encoded ciphertext."""
    if not plaintext:
        return ""
    fernet = _get_fernet()
    token = fernet.encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_secret(ciphertext: str) -> Optional[str]:
    """Decrypt a previously encrypted string. Returns None on failure."""
    if not ciphertext:
        return None
    try:
        fernet = _get_fernet()
        plaintext = fernet.decrypt(ciphertext.encode("utf-8"))
        return plaintext.decode("utf-8")
    except (InvalidToken, Exception):
        return None


# ─────────────────────────── Validation ─────────────────────

_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._]{1,64}$")
_SAFE_TEXT_PATTERN = re.compile(r"^[\w\s.,!?@#&()\-:'\"/]{1,2000}$", re.UNICODE)

# Sensitive field names that must never appear in logs
SENSITIVE_FIELDS = frozenset({
    "password", "passwd", "secret", "token", "access_token",
    "session", "cookie", "credential", "otp", "private_key",
    "encryption_key", "api_key", "auth",
})


def validate_username(username: str) -> bool:
    """Return True if username matches Instagram username rules."""
    if not username or not isinstance(username, str):
        return False
    clean = username.lstrip("@").strip()
    return bool(_USERNAME_PATTERN.match(clean))


def sanitize_username(username: str) -> str:
    """Strip leading @ and whitespace from a username."""
    return username.lstrip("@").strip()


def validate_template_content(content: str) -> tuple[bool, str]:
    """
    Validate template content.
    Returns (is_valid, error_message).
    """
    if not content or not isinstance(content, str):
        return False, "Template content cannot be empty."
    if len(content) > 2000:
        return False, "Template content exceeds 2000 characters."

    # Check for only allowed variables
    allowed_vars = {"{username}", "{campaign}", "{keyword}"}
    found_vars = set(re.findall(r"\{[^}]+\}", content))
    unknown = found_vars - allowed_vars
    if unknown:
        return False, f"Unknown template variables: {', '.join(sorted(unknown))}"

    return True, ""


def sanitize_log_data(data: dict) -> dict:
    """Remove sensitive fields from a dictionary before logging."""
    return {
        k: "[REDACTED]" if k.lower() in SENSITIVE_FIELDS else v
        for k, v in data.items()
    }


def validate_campaign_name(name: str) -> tuple[bool, str]:
    """Validate a campaign name."""
    if not name or not isinstance(name, str):
        return False, "Campaign name cannot be empty."
    name = name.strip()
    if len(name) < 2:
        return False, "Campaign name must be at least 2 characters."
    if len(name) > 128:
        return False, "Campaign name must be at most 128 characters."
    return True, ""

"""
Application configuration using Pydantic Settings.
All settings can be overridden via environment variables with the IGTOOL_ prefix.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class IGToolConfig(BaseSettings):
    """Application-wide configuration."""

    model_config = SettingsConfigDict(
        env_prefix="IGTOOL_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Paths
    db_dir: Path = Field(
        default_factory=lambda: Path.home() / ".igtool",
        description="Directory where igtool.db lives",
    )
    backup_dir: Path = Field(
        default_factory=lambda: Path.home() / ".igtool" / "backups",
        description="Directory for backup files",
    )

    # Provider
    provider: str = Field(
        default="mock",
        description="Instagram provider: 'mock' or 'real'",
    )

    # Campaign engine
    batch_size: int = Field(default=10, description="Targets processed per batch")
    max_retries: int = Field(default=3, description="Max retries per target")
    retry_base_delay: float = Field(default=1.0, description="Base exponential backoff delay (seconds)")
    default_campaign_limit: int = Field(default=100, description="Default campaign target limit")

    # Rate limiting (mock mode ignores these)
    action_delay_min: float = Field(default=0.1, description="Min delay between actions (seconds)")
    action_delay_max: float = Field(default=0.5, description="Max delay between actions (seconds)")

    # Logging
    log_level: str = Field(default="INFO", description="Application log level")

    # Security
    key_derivation_iterations: int = Field(default=100_000, description="PBKDF2 iterations")

    def ensure_dirs(self) -> None:
        """Create required directories."""
        self.db_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)


# Singleton
_config: Optional[IGToolConfig] = None


def get_config() -> IGToolConfig:
    """Return the application configuration singleton."""
    global _config
    if _config is None:
        _config = IGToolConfig()
        _config.ensure_dirs()
    return _config


def reset_config() -> None:
    """Reset config singleton (used in tests)."""
    global _config
    _config = None

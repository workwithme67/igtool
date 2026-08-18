"""
Abstract base classes for Instagram provider and authentication.
Real API implementations must subclass these.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class ActionResultStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    RATE_LIMITED = "RATE_LIMITED"
    INVALID_TARGET = "INVALID_TARGET"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    AUTH_ERROR = "AUTH_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


@dataclass
class DiscoveredTarget:
    username: str
    is_valid: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ActionResult:
    status: ActionResultStatus
    target_username: str
    action: str
    message: str = ""
    error_detail: str = ""
    raw_response: Optional[dict] = None


class InstagramProvider(ABC):
    """
    Abstract base class for all Instagram data/action providers.

    Implementations must NOT:
    - Scrape without authorization
    - Bypass CAPTCHA or rate limits
    - Steal sessions or credentials

    Implementations MUST:
    - Use officially supported APIs or interfaces
    - Respect platform terms of service
    - Handle errors gracefully
    """

    @abstractmethod
    def discover_targets(self, criteria: dict[str, Any]) -> list[DiscoveredTarget]:
        """
        Discover potential targets based on criteria.
        Must use authorized API discovery mechanisms only.
        """

    @abstractmethod
    def validate_target(self, username: str) -> DiscoveredTarget:
        """Validate that a target username exists and is accessible."""

    @abstractmethod
    def execute_action(
        self, target_username: str, action: str, content: Optional[str] = None
    ) -> ActionResult:
        """
        Execute an action against a target.
        Must use authorized API action endpoints only.
        """

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the provider's identifier string."""


class AuthenticationProvider(ABC):
    """
    Abstract base class for Instagram authentication.

    Do NOT implement:
    - Login scraping
    - Password interception
    - Cookie theft
    - Unofficial authentication bypasses
    """

    @abstractmethod
    def authenticate(self, username: str, credentials: dict[str, Any]) -> bool:
        """
        Authenticate the given account.
        Must use official OAuth or authorized login flows only.
        """

    @abstractmethod
    def validate_session(self, username: str) -> bool:
        """Check if the current session is still valid."""

    @abstractmethod
    def logout(self, username: str) -> bool:
        """Invalidate the current session."""

    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the auth provider's identifier string."""

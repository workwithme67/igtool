"""
Mock Instagram provider and authentication provider.
Used for testing and development without any real Instagram access.
All data is entirely fictional and locally generated.
"""
from __future__ import annotations

import random
from typing import Any, Optional

from igtool.providers.base import (
    ActionResult,
    ActionResultStatus,
    AuthenticationProvider,
    DiscoveredTarget,
    InstagramProvider,
)

# ─────────────────────────── Fake Data ──────────────────────

_MOCK_USERNAMES = [
    "startup_founder_1", "saas_ceo_42", "techpreneur_99", "digital_nomad_7",
    "indie_hacker_pro", "growth_marketer_x", "product_hunter_1", "vc_minded_25",
    "b2b_founder_33", "bootstrapped_ceo", "mrr_chaser_88", "saas_metrics_guru",
    "founder_journey_5", "buildinpublic_fan", "techstartup_99", "indiebrand_22",
    "remote_work_king", "mrr_to_million", "solopreneur_hub", "daily_builder_x",
]

_MOCK_FAILURE_RATE = 0.05   # 5 % of actions fail (network-style)
_MOCK_SKIP_RATE = 0.05      # 5 % of targets are skipped (invalid)


class MockInstagramProvider(InstagramProvider):
    """
    Fully in-memory mock provider.
    No network calls. No Instagram access.
    Suitable for all tests and development runs.
    """

    def __init__(self, failure_rate: float = _MOCK_FAILURE_RATE):
        self._failure_rate = failure_rate
        self._executed: list[dict] = []

    def discover_targets(self, criteria: dict[str, Any]) -> list[DiscoveredTarget]:
        """Return a fixed list of mock targets."""
        count = criteria.get("count", 20)
        usernames = (_MOCK_USERNAMES * ((count // len(_MOCK_USERNAMES)) + 1))[:count]
        return [
            DiscoveredTarget(
                username=u,
                is_valid=True,
                metadata={"source": "mock", "criteria": criteria},
            )
            for u in usernames
        ]

    def validate_target(self, username: str) -> DiscoveredTarget:
        """Validate a mock target — always valid unless username starts with 'invalid_'."""
        is_valid = not username.startswith("invalid_")
        return DiscoveredTarget(username=username, is_valid=is_valid, metadata={"source": "mock"})

    def execute_action(
        self, target_username: str, action: str, content: Optional[str] = None
    ) -> ActionResult:
        """Simulate an action with configurable failure rate."""
        roll = random.random()

        if roll < self._failure_rate:
            result = ActionResult(
                status=ActionResultStatus.NETWORK_ERROR,
                target_username=target_username,
                action=action,
                message="[Mock] Simulated network error",
                error_detail="ConnectionTimeout",
            )
        elif roll < self._failure_rate + _MOCK_SKIP_RATE:
            result = ActionResult(
                status=ActionResultStatus.INVALID_TARGET,
                target_username=target_username,
                action=action,
                message="[Mock] Target account not found",
                error_detail="UserNotFound",
            )
        else:
            result = ActionResult(
                status=ActionResultStatus.SUCCESS,
                target_username=target_username,
                action=action,
                message=f"[Mock] {action} executed successfully on @{target_username}",
            )

        self._executed.append({
            "target": target_username,
            "action": action,
            "status": result.status.value,
        })
        return result

    def get_provider_name(self) -> str:
        return "mock"

    def get_execution_history(self) -> list[dict]:
        """Return all executed actions (for assertions in tests)."""
        return list(self._executed)


class MockAuthProvider(AuthenticationProvider):
    """
    Mock authentication provider.
    Accepts any credentials and always reports session as valid.
    """

    def authenticate(self, username: str, credentials: dict[str, Any]) -> bool:
        """Mock: always succeeds."""
        return True

    def validate_session(self, username: str) -> bool:
        """Mock: always valid."""
        return True

    def logout(self, username: str) -> bool:
        """Mock: always succeeds."""
        return True

    def get_provider_name(self) -> str:
        return "mock"


def get_provider(provider_name: str = "mock") -> InstagramProvider:
    """Factory function to get the appropriate provider."""
    if provider_name == "mock":
        return MockInstagramProvider()
    raise ValueError(
        f"Unknown provider '{provider_name}'. "
        "To use a real provider, implement InstagramProvider from igtool.providers.base "
        "and register it here."
    )


def get_auth_provider(provider_name: str = "mock") -> AuthenticationProvider:
    """Factory function to get the appropriate auth provider."""
    if provider_name == "mock":
        return MockAuthProvider()
    raise ValueError(
        f"Unknown auth provider '{provider_name}'."
    )

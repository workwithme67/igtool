"""
Shared pytest fixtures for IGTool tests.
All tests use an in-memory SQLite database so they never touch disk.
"""
from __future__ import annotations

import os
import pytest

# Force in-memory SQLite BEFORE any igtool imports
os.environ["IGTOOL_DB_URL"] = "sqlite://"
os.environ["IGTOOL_DB_DIR"] = "/tmp/igtool_test"


@pytest.fixture(autouse=True)
def setup_test_db():
    """
    Create a fresh in-memory SQLite database for each test.
    """
    from igtool.database.database import get_engine, reset_engine
    from igtool.database.models import Base

    # Reset singleton so we get a fresh engine
    reset_engine()

    engine = get_engine()
    Base.metadata.create_all(engine)

    yield

    Base.metadata.drop_all(engine)
    reset_engine()


@pytest.fixture
def session():
    """Return a test database session (non-context-manager)."""
    from igtool.database.database import get_raw_session
    s = get_raw_session()
    yield s
    s.close()


@pytest.fixture
def mock_provider():
    from igtool.providers.mock import MockInstagramProvider
    return MockInstagramProvider(failure_rate=0.0)  # No failures in tests


@pytest.fixture
def mock_provider_with_failures():
    from igtool.providers.mock import MockInstagramProvider
    return MockInstagramProvider(failure_rate=0.5)  # 50% failure rate

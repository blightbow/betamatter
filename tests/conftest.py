"""Shared fixtures for betamatter tests."""

import pytest

from betamatter import TipLedger, default_ledger


@pytest.fixture(autouse=True)
def _reset_default_ledger():
    """Clear the module default ledger's fire-once state around each test.

    ``default_ledger`` is process-lifetime by design; under pytest that
    lifetime spans the whole session, so fired state from one test would
    leak into every later one.
    """
    default_ledger.fired.clear()
    yield
    default_ledger.fired.clear()
    default_ledger.registry.clear()


@pytest.fixture
def make_ledger():
    """Factory for isolated TipLedger instances with a seeded registry."""
    def _make(registry: dict[str, str] | None = None, resolver=None) -> TipLedger:
        if registry is None:
            registry = {"demo_tip": "Demo tip text.", "other_tip": "Other tip text."}
        return TipLedger(registry=registry, resolver=resolver)
    return _make

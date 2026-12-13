from datetime import UTC, datetime

import pytest

NOW = datetime(2026, 12, 12, 9, 0, 0, tzinfo=UTC)


@pytest.fixture
def envelope() -> dict:
    """Fields shared by every Document, as they appear in files."""
    return {
        "generated_at": NOW.isoformat(),
        "engine": {"version": "0.1.0"},
        "transition": {"from": "19.0", "to": "20.0"},
        "snapshot_id": "abc123",
    }

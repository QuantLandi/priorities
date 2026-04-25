"""Tests for the JSON storage layer (save/load roundtrip)."""

from __future__ import annotations

from pathlib import Path

from models import ActionItem
from storage import load_actions, save_actions


def test_load_from_nonexistent_file(tmp_path: Path) -> None:
    """Loading from a path that doesn't exist should return an empty list."""
    result = load_actions(tmp_path / "nope.json")
    assert result == []


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    """Items saved to disk should load back identically."""
    path = tmp_path / "actions.json"
    items = [
        ActionItem(
            id="20260221120000",
            domain="Learning",
            text="Finish FE homework",
            horizon="Tomorrow",
            done=False,
            created_at="2026-02-21T12:00:00",
        ),
        ActionItem(
            id="20260221120001",
            domain="Job",
            text="Prepare lecture slides",
            horizon="This Week",
            done=True,
            created_at="2026-02-21T12:00:01",
        ),
    ]
    save_actions(items, path)
    loaded = load_actions(path)

    assert len(loaded) == 2
    assert loaded[0].domain == "Learning"
    assert loaded[0].done is False
    assert loaded[1].done is True
    assert loaded[1].text == "Prepare lecture slides"


def test_save_creates_parent_dirs(tmp_path: Path) -> None:
    """save_actions should create missing parent directories."""
    nested = tmp_path / "deep" / "nested" / "actions.json"
    save_actions([], nested)
    assert nested.exists()

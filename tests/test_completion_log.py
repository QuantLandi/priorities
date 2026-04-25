"""Tests for the completion log (save/load roundtrip, log_completion)."""

from __future__ import annotations

from pathlib import Path

from completion_log import CompletionEntry, load_completions, log_completion, save_completions


def test_load_from_nonexistent_file(tmp_path: Path) -> None:
    """Loading from a missing file should return an empty list."""
    result = load_completions(tmp_path / "nope.json")
    assert result == []


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    """Entries saved to disk should load back identically."""
    path = tmp_path / "completions.json"
    entries = [
        CompletionEntry(
            id="20260222090000",
            task_text="Daily reading at 9am",
            domain="Practice",
            completed_at="2026-02-22T09:00:00",
        ),
        CompletionEntry(
            id="20260222100000",
            task_text="Walk 10k+ steps",
            domain="Health",
            completed_at="2026-02-22T10:00:00",
        ),
    ]
    save_completions(entries, path)
    loaded = load_completions(path)

    assert len(loaded) == 2
    assert loaded[0].task_text == "Daily reading at 9am"
    assert loaded[1].domain == "Health"


def test_log_completion_appends(tmp_path: Path) -> None:
    """log_completion should append entries without overwriting."""
    path = tmp_path / "completions.json"

    log_completion("Money log", "Practice", path)
    log_completion("Money log", "Practice", path)
    log_completion("Walk 10k+ steps", "Health", path)

    loaded = load_completions(path)
    assert len(loaded) == 3
    assert loaded[0].task_text == "Money log"
    assert loaded[2].task_text == "Walk 10k+ steps"

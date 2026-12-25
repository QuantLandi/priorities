"""Tests for the structured command handlers."""

from __future__ import annotations

import json
from pathlib import Path

import command_server


def test_add_task_and_mark_done(tmp_path: Path, monkeypatch) -> None:
    data = tmp_path / "_data"
    data.mkdir()
    (data / "actions.json").write_text("[]\n", encoding="utf-8")
    (data / "completions.json").write_text("[]\n", encoding="utf-8")
    monkeypatch.setattr(command_server, "VAULT_DATA", data)

    added = command_server.add_task(
        {"text": "Buy milk", "domain": "Health", "horizon": "Today"}
    )
    items = json.loads((data / "actions.json").read_text(encoding="utf-8"))
    assert added["ok"] is True
    assert items[0]["text"] == "Buy milk"
    assert items[0]["done"] is False
    assert items[0]["recurring"] is False
    assert items[0]["recurrence_interval"] == "daily"

    done = command_server.mark_done({"id": added["id"]})
    items = json.loads((data / "actions.json").read_text(encoding="utf-8"))
    completions = json.loads((data / "completions.json").read_text(encoding="utf-8"))
    assert done["ok"] is True
    assert items[0]["done"] is True
    assert completions[0]["task_text"] == "Buy milk"


def test_add_task_can_be_daily_recurring(tmp_path: Path, monkeypatch) -> None:
    data = tmp_path / "_data"
    data.mkdir()
    (data / "actions.json").write_text("[]\n", encoding="utf-8")
    monkeypatch.setattr(command_server, "VAULT_DATA", data)

    added = command_server.add_task(
        {
            "text": "Practice visualization",
            "domain": "Dzogchen",
            "horizon": "Today",
            "recurring": True,
        }
    )
    items = json.loads((data / "actions.json").read_text(encoding="utf-8"))
    assert added["ok"] is True
    assert items[0]["text"] == "Practice visualization"
    assert items[0]["recurring"] is True
    assert items[0]["recurrence_interval"] == "daily"


def test_unknown_op_rejected() -> None:
    try:
        command_server.handle_command({"op": "explode"})
    except ValueError as exc:
        assert "unknown op" in str(exc)
    else:
        raise AssertionError("unknown op should fail")

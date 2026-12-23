"""Tests for the always-on command sender."""

from __future__ import annotations

import json
from pathlib import Path

import send_command


def test_parse_payload_requires_op() -> None:
    try:
        send_command.parse_payload('{"text": "Buy milk"}')
    except ValueError as exc:
        assert "op" in str(exc)
    else:
        raise AssertionError("payload without op should fail")


def test_load_secret_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("QL_COMMAND_SECRET", raising=False)
    try:
        send_command.load_secret(tmp_path / "missing")
    except FileNotFoundError:
        return
    raise AssertionError("missing secret should fail")


def test_load_secret_strips(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("QL_COMMAND_SECRET", raising=False)
    path = tmp_path / "command-secret"
    path.write_text("  abc123  \n", encoding="utf-8")
    assert send_command.load_secret(path) == "abc123"


def test_load_secret_from_env(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("QL_COMMAND_SECRET", "  env-secret  ")
    assert send_command.load_secret(tmp_path / "missing") == "env-secret"


def test_main_missing_secret(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.delenv("QL_COMMAND_SECRET", raising=False)
    monkeypatch.setenv("QL_COMMAND_SECRET_FILE", str(tmp_path / "missing"))
    code = send_command.main(['{"op": "nope"}'])
    captured = capsys.readouterr()
    body = json.loads(captured.out)
    assert code == 1
    assert body["ok"] is False
    assert "missing" in body["error"]

"""Send a structured command to the always-on HTTPS endpoint.

Reads the shared secret from QL_COMMAND_SECRET or a local file and never prints it.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_URL = "https://ov-012766.infomaniak.ch/command"
DEFAULT_SECRET_FILE = Path.home() / ".config" / "ql-apps" / "command-secret"


def load_secret(path: Path) -> str:
    env_secret = os.environ.get("QL_COMMAND_SECRET", "").strip()
    if env_secret:
        return env_secret
    if not path.is_file():
        raise FileNotFoundError(f"command secret file missing: {path}")
    secret = path.read_text(encoding="utf-8").strip()
    if not secret:
        raise ValueError("command secret file is empty")
    return secret


def parse_payload(raw: str) -> dict[str, Any]:
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("JSON object required")
    if not str(payload.get("op", "")).strip():
        raise ValueError("payload needs op")
    return payload


def send_command(
    payload: dict[str, Any],
    *,
    url: str,
    secret: str,
    timeout: float = 30,
) -> tuple[int, dict[str, Any]]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {secret}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            status = response.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        status = exc.code
    try:
        parsed = json.loads(raw) if raw else {"ok": False, "error": "empty response"}
    except json.JSONDecodeError:
        parsed = {"ok": False, "error": "non-json response"}
    if not isinstance(parsed, dict):
        parsed = {"ok": False, "error": "non-object response"}
    return status, parsed


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    raw = args[0] if args else sys.stdin.read()
    url = os.environ.get("QL_COMMAND_URL", DEFAULT_URL)
    secret_file = Path(os.environ.get("QL_COMMAND_SECRET_FILE", str(DEFAULT_SECRET_FILE)))
    try:
        payload = parse_payload(raw)
        secret = load_secret(secret_file)
        status, result = send_command(payload, url=url, secret=secret)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), flush=True)
        return 1
    print(json.dumps(result), flush=True)
    return 0 if status < 400 and result.get("ok") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())

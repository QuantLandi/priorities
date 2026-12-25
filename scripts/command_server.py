"""HTTPS command endpoint helper: local HTTP server for structured commands.

Caddy terminates TLS and reverse-proxies to this process on localhost.
The shared secret stays in a file outside the public repo.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HOST = os.environ.get("QL_COMMAND_HOST", "127.0.0.1")
PORT = int(os.environ.get("QL_COMMAND_PORT", "8503"))
SECRET_FILE = Path(
    os.environ.get("QL_COMMAND_SECRET_FILE", str(Path.home() / ".config/ql-apps/command-secret"))
)
VAULT_DATA = Path(
    os.environ.get(
        "QL_VAULT_DATA",
        str(Path(__file__).resolve().parent.parent / "vault" / "_data"),
    )
)
ACCOUNTING_DIR = Path(
    os.environ.get(
        "QL_ACCOUNTING_DIR",
        str(Path(__file__).resolve().parent.parent.parent / "accounting"),
    )
)

HORIZONS = {
    "Today",
    "Tomorrow",
    "Next 3 Days",
    "This Week",
    "Next Week",
    "This Month",
    "Next Month",
    "This Quarter",
    "Next Quarter",
    "This Year",
    "Next 3 Years",
    "Next 10 Years",
    "Someday",
}


def load_secret() -> str:
    return SECRET_FILE.read_text(encoding="utf-8").strip()


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    tmp.replace(path)


def new_id() -> str:
    return datetime.now().strftime("%Y%m%d%H%M%S%f")


def parse_bool(value: Any, *, field: str, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no"}:
        return False
    raise ValueError(f"{field} must be true or false")


def parse_recurrence_interval(value: Any) -> str:
    interval = str(value if value is not None else "daily").strip() or "daily"
    if interval == "daily":
        return interval
    if interval.startswith("weekly:"):
        try:
            weekday = int(interval.split(":", 1)[1])
        except (IndexError, ValueError) as exc:
            raise ValueError("recurrence_interval weekly day must be 0-6") from exc
        if 0 <= weekday <= 6:
            return f"weekly:{weekday}"
    raise ValueError("recurrence_interval must be daily or weekly:0-6")


def add_task(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text", "")).strip()
    domain = str(payload.get("domain", "")).strip()
    horizon = str(payload.get("horizon", "Today")).strip() or "Today"
    recurring = parse_bool(payload.get("recurring"), field="recurring")
    recurrence_interval = parse_recurrence_interval(payload.get("recurrence_interval", "daily"))
    if not text or not domain:
        raise ValueError("add_task needs text and domain")
    if horizon not in HORIZONS:
        raise ValueError(f"unknown horizon: {horizon}")
    now = datetime.now().isoformat()
    item = {
        "id": new_id(),
        "domain": domain,
        "text": text,
        "horizon": horizon,
        "done": False,
        "recurring": recurring,
        "recurrence_interval": recurrence_interval,
        "created_at": now,
        "horizon_set_at": now,
        "skipped_date": "",
        "deadline_date": date.today().isoformat() if horizon == "Today" else "",
        "project": str(payload.get("project", "")).strip(),
    }
    path = VAULT_DATA / "actions.json"
    items = read_json(path, [])
    items.append(item)
    write_json(path, items)
    return {"ok": True, "op": "add_task", "id": item["id"]}


def mark_done(payload: dict[str, Any]) -> dict[str, Any]:
    task_id = str(payload.get("id", "")).strip()
    text = str(payload.get("text", "")).strip()
    if not task_id and not text:
        raise ValueError("mark_done needs id or text")
    path = VAULT_DATA / "actions.json"
    items = read_json(path, [])
    match = None
    for item in items:
        if task_id and item.get("id") == task_id:
            match = item
            break
        if not task_id and item.get("text") == text and not item.get("done"):
            match = item
            break
    if match is None:
        raise ValueError("task not found")
    match["done"] = True
    write_json(path, items)
    completions_path = VAULT_DATA / "completions.json"
    completions = read_json(completions_path, [])
    completions.append(
        {
            "id": new_id(),
            "task_text": match.get("text", ""),
            "domain": match.get("domain", ""),
            "completed_at": datetime.now().isoformat(),
        }
    )
    write_json(completions_path, completions)
    return {"ok": True, "op": "mark_done", "id": match.get("id")}


def record_expense(payload: dict[str, Any]) -> dict[str, Any]:
    category = str(payload.get("category", "")).strip()
    description = str(payload.get("description", "")).strip()
    entry_type = str(payload.get("type", "expense")).strip() or "expense"
    entry_date = str(payload.get("date", date.today().isoformat())).strip()
    try:
        amount = float(payload.get("amount"))
    except (TypeError, ValueError) as exc:
        raise ValueError("record_expense needs a numeric amount") from exc
    if not category:
        raise ValueError("record_expense needs category")
    uv = os.environ.get("QL_UV", str(Path.home() / ".local/bin/uv"))
    add_cmd = [
        uv,
        "run",
        "python",
        "add_expense.py",
        "add",
        "--date",
        entry_date,
        "--category",
        category,
        "--amount",
        str(amount),
        "--type",
        entry_type,
        "--description",
        description,
    ]
    added = subprocess.run(
        add_cmd,
        cwd=ACCOUNTING_DIR,
        check=False,
        capture_output=True,
        text=True,
    )
    if added.returncode != 0:
        raise RuntimeError(added.stderr.strip() or added.stdout.strip() or "add_expense add failed")
    merged = subprocess.run(
        [uv, "run", "python", "add_expense.py", "merge"],
        cwd=ACCOUNTING_DIR,
        check=False,
        capture_output=True,
        text=True,
    )
    if merged.returncode != 0:
        raise RuntimeError(
            merged.stderr.strip() or merged.stdout.strip() or "add_expense merge failed"
        )
    return {"ok": True, "op": "record_expense"}


OPS = {
    "add_task": add_task,
    "mark_done": mark_done,
    "record_expense": record_expense,
}


def handle_command(payload: dict[str, Any]) -> dict[str, Any]:
    op = str(payload.get("op", "")).strip()
    handler = OPS.get(op)
    if handler is None:
        raise ValueError("unknown op")
    return handler(payload)


class CommandHandler(BaseHTTPRequestHandler):
    server_version = "ql-apps-command/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write(f"{self.address_string()} - {format % args}\n")

    def _send(self, status: int, body: dict[str, Any]) -> None:
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _authorized(self) -> bool:
        expected = load_secret()
        header = self.headers.get("Authorization", "")
        token = self.headers.get("X-Command-Secret", "")
        if header.startswith("Bearer "):
            token = header[7:].strip()
        return bool(expected) and token == expected

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, {"ok": True})
            return
        self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path != "/command":
            self._send(404, {"ok": False, "error": "not found"})
            return
        if not self._authorized():
            self._send(401, {"ok": False, "error": "unauthorized"})
            return
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON object required")
            result = handle_command(payload)
        except ValueError as exc:
            self._send(400, {"ok": False, "error": str(exc)})
            return
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"ok": False, "error": str(exc)})
            return
        self._send(200, result)


def main() -> None:
    load_secret()
    server = ThreadingHTTPServer((HOST, PORT), CommandHandler)
    print(f"command server on http://{HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

#!/usr/bin/env bash
# Encrypted restic backup of the always-on vault and accounting copies.
# Credentials stay in ~/.config/ql-apps/restic.env and are never printed.

set -euo pipefail

ENV_FILE="${QL_RESTIC_ENV:-$HOME/.config/ql-apps/restic.env}"
VAULT_DIR="${QL_VAULT_DIR:-$HOME/apps/priorities/vault}"
ACCOUNTING_DIR="${QL_ACCOUNTING_DIR:-$HOME/apps/accounting}"
STATUS_PATH="$VAULT_DIR/_data/backup_status.json"

write_status() {
  local state="$1"
  local message="$2"
  python3 - "$STATUS_PATH" "$state" "$message" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

path = Path(sys.argv[1])
state = sys.argv[2]
message = sys.argv[3]
status = {}
if path.exists():
    status = json.loads(path.read_text(encoding="utf-8-sig"))
status["swiss"] = {
    "state": state,
    "finished_at": datetime.now(timezone.utc).astimezone().isoformat(),
    "message": message,
}
status.setdefault("ssd", {"state": "deferred", "finished_at": None, "message": ""})
status.setdefault("kdrive_mirror", {"state": "deferred", "finished_at": None, "message": ""})
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
PY
}

if [[ ! -f "$ENV_FILE" ]]; then
  write_status "failed" "Missing restic environment file."
  echo "Missing $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

if ! command -v restic >/dev/null 2>&1; then
  write_status "failed" "restic is not installed."
  echo "restic is not installed." >&2
  exit 1
fi

sources=()
[[ -d "$VAULT_DIR" ]] && sources+=("$VAULT_DIR")
[[ -d "$ACCOUNTING_DIR" ]] && sources+=("$ACCOUNTING_DIR")
if [[ ${#sources[@]} -eq 0 ]]; then
  write_status "failed" "No always-on sources found."
  echo "No always-on sources found." >&2
  exit 1
fi

on_error() {
  write_status "failed" "Backup failed."
}
trap on_error ERR

restic unlock
restic backup \
  --exclude .venv \
  --exclude __pycache__ \
  --exclude .pytest_cache \
  --exclude .ruff_cache \
  "${sources[@]}"
restic forget --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
write_status "ok" "Backup completed."
trap - ERR
echo "Backup to swiss completed."

# 🧭 Life Priorities Dashboard

A personal Streamlit dashboard for managing life priorities across time
horizons and visualising domain importance.

## Quick start

```bash
uv run streamlit run src/app.py --server.port 8501
```

Open **http://localhost:8501** in your browser.

On Windows, double-click **`run.bat`** or **`run.vbs`** at the repo root (they call `scripts/launch.ps1`). A desktop shortcut (`Life Priorities.lnk`) can be recreated with:

```powershell
powershell -File scripts/create_shortcut.ps1
```

Personal notes and data live in `vault/`, a local Git repo that this public repository ignores.

---

## Dashboard

The main page, composed of three sections:

#### 📋 Action Items by Time Horizon

Action items are displayed in **12 tabs**, one per time horizon (from
*Today* to *Next 10 Years*).  Each tab shows:

- A **date subtitle** (e.g. "23rd Feb–1st Mar") computed from the
  current date.
- A list of action items, each rendered as a card with:
  - A **checkbox** to mark completion (logs to the completion history).
  - The **task description**.
  - A colour-coded **domain badge**.
  - A **delete button** (🗑️).
- Items are sorted by **domain priority rank** (highest priority first).

**Recurring tasks** (e.g. daily reading, money log) appear on every day.
They are automatically unchecked at the start of each new day via the
`_reset_recurring_items()` function, which compares the latest completion
date against today.

**Overdue detection** applies to one-off (non-recurring) tasks that have
not been completed within their time horizon.  These are displayed in
**bold** with a red **OVERDUE** badge.  The detection uses the
`horizon_set_at` timestamp, which is updated whenever a task is moved
between horizons— this prevents false overdue flags after rescheduling.

**Completed non-recurring tasks** are hidden from the tabs once checked
off.  Recurring tasks remain visible regardless of completion status.

#### ✅ Accomplished Today

A chronological list of all tasks completed today, pulled from
`completions.json`.  Each entry shows:

- The **completion time** (HH:MM).
- The **task description**.
- A colour-coded **domain badge**.

---

## Sidebar

- **🔄 Refresh** button — reruns the dashboard.
- **🚀 Open in Cursor** button — launches the project folder in Cursor.
- **Domain legend** — colour-coded list of all 7 life domains.

---

## Data model

### Domains

Loaded from `vault/_data/life_priorities.xlsx` at startup.  Each domain has a rank,
name, description, bullet points, why-it-matters text, and structural
role.  Domain names are mapped from Excel short names to display names
via `_NAME_MAP` in `src/config.py`.

### Action items (`vault/_data/actions.json`)

Each item has:

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique identifier (timestamp-based) |
| `domain` | string | Parent domain name |
| `text` | string | Task description |
| `horizon` | string | Time horizon label (e.g. "Today") |
| `done` | bool | Whether completed |
| `recurring` | bool | Whether this task resets daily |
| `created_at` | string | ISO creation timestamp |
| `horizon_set_at` | string | ISO timestamp of last horizon assignment |

### Completion log (`vault/_data/completions.json`)

Append-only history.  Each entry records: `id`, `task_text`, `domain`,
and `completed_at` timestamp.

---

## Project structure

```
priorities/
├── src/
│   ├── app.py              # Entry point — page config, global CSS, sidebar
│   ├── dashboard.py        # Action items, horizon accordion, accomplishments
│   ├── config.py           # Paths, constants, colour palettes, Excel loading
│   ├── models.py           # Data models (Domain, ActionItem)
│   ├── storage.py          # JSON persistence for action items
│   └── completion_log.py   # Append-only completion history
├── run.bat                 # Windows launcher (wrapper → scripts/launch.ps1)
├── run.vbs                 # Windows launcher (hidden window, same as run.bat)
├── scripts/
│   ├── launch.ps1          # Start Streamlit + open Edge app window
│   ├── create_shortcut.ps1 # Create Desktop shortcut to run.vbs
│   ├── backup_restic.ps1   # Encrypted restic backup
│   ├── fetch_uber_receipts.py  # Copy Uber receipt emails into kDrive Capture
│   ├── fetch_amazon_receipts.py  # Copy Amazon receipt emails into kDrive Capture
│   ├── restore_test.ps1    # Restore test from the latest restic snapshot
│   ├── check_backup_status.ps1
│   ├── set_backup_credentials.ps1  # Store restic/Swiss Backup secrets
│   └── set_uber_imap_credentials.ps1  # Store Infomaniak IMAP device password
├── docs/                   # Auto-generated API docs (gitignored)
├── vault/                  # Personal vault (own Git repo, gitignored here)
│   └── _data/
│       ├── actions.json        # Task data
│       ├── completions.json    # Completion log
│       ├── life_priorities.xlsx
│       └── life_priorities.md
├── tests/
│   ├── conftest.py         # Pytest path setup
│   ├── test_storage.py     # Action item persistence tests
│   ├── test_completion_log.py  # Completion log tests
│   ├── test_config.py      # Config and Excel loading tests
│   └── test_horizon_cascade.py  # Deadline and display-horizon tests
```

## Port assignments

| App | Port |
|-----|------|
| Life Priorities | 8501 |
| Finance Dashboard | 8502 |

## Running tests

```bash
uv run pytest tests/ -v
```

## Backup

Personal files are backed up with restic. The script encrypts locally and reads credentials from Windows Credential Manager.

Store the restic password and Swiss Backup keys first:

```powershell
powershell -File scripts/set_backup_credentials.ps1
```

Then copy `scripts/backup_config.example.json` to `scripts/backup_config.local.json` and set the endpoint and bucket.

```powershell
powershell -File scripts/backup_restic.ps1 -Target swiss
powershell -File scripts/restore_test.ps1
```

The same Swiss Backup job also runs after each money-log merge in `accounting/`.

## Uber and Amazon receipts

Ride, Uber Eats, and Amazon order, invoice, and refund emails arrive at `a.landi@ik.me`. The daily Swiss Backup also copies new receipt emails into kDrive `Capture/`. Inbox processing then moves those files into the vault inbox.

Store the IMAP device password first:

```powershell
powershell -File scripts/set_uber_imap_credentials.ps1
```

Copy receipts on demand:

```powershell
uv run python scripts/fetch_uber_receipts.py
uv run python scripts/fetch_amazon_receipts.py
```

## API reference

Function-level documentation is auto-generated from docstrings using
[pdoc](https://pdoc.dev/).  Open `docs/index.html` in a browser to
browse the full API.

To regenerate after code changes:

```powershell
uv sync --group docs
$env:PYTHONPATH = "src"; uv run --group docs pdoc models config storage completion_log -o docs
```

## Dependencies

Managed by [uv](https://docs.astral.sh/uv/) via `pyproject.toml`.

Runtime packages: `streamlit`, `openpyxl`. API docs use `pdoc` from the `docs` dependency group.

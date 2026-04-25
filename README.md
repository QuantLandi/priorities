# 🧭 Life Priorities Dashboard

A personal Streamlit dashboard for managing life priorities across time
horizons, tracking habits, and visualising domain importance.

## Quick start

```bash
uv run streamlit run app.py --server.port 8501
```

Open **http://localhost:8501** in your browser.

A desktop shortcut (`Life Priorities.lnk`) is also available.

---

## Pages

### 🗺️ Dashboard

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

### 📊 Habit Tracker

Two sections for analysing completion patterns:

#### Frequency by Week

A grouped **bar chart** showing how many times each task was completed
per ISO week.  Bars are coloured by domain.  Useful for spotting habit
consistency or drop-offs.

#### Completion Log

A scrollable list of **all completions ever recorded**, newest first.
Each entry shows date/time, task name, and domain badge.

---

### 🔍 Domain Detail

A deep dive into a single life domain, selected via dropdown:

- A styled **domain card** with:
  - Domain rank and name.
  - Structural role label.
  - Full description paragraph.
  - Collapsible **key bullet points** (from Excel).
  - Collapsible **why it matters** section.
- **Action items** for that domain, grouped by time horizon.

---

## Sidebar

- **🚀 Open in Antigravity** button — launches the project folder in
  the Antigravity editor.
- **Navigation radio** — switch between Dashboard, Habit Tracker, and
  Domain Detail.
- **Domain legend** — colour-coded list of all 7 life domains.

---

## Data model

### Domains

Loaded from `life_priorities.xlsx` at startup.  Each domain has a rank,
name, description, bullet points, why-it-matters text, and structural
role.  Domain names are mapped from Excel short names to display names
via `_NAME_MAP` in `config.py`.

### Action items (`output/actions.json`)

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

### Completion log (`output/completions.json`)

Append-only history.  Each entry records: `id`, `task_text`, `domain`,
and `completed_at` timestamp.

---

## Project structure

```
priorities/
├── app.py                  # Entry point — page config, global CSS, sidebar, routing
├── config.py               # Paths, constants, colour palettes, Excel loading
├── models.py               # Data models (Domain, ActionItem)
├── storage.py              # JSON persistence for action items
├── completion_log.py       # Append-only completion history
├── seed_actions.py         # One-time script to populate initial tasks
├── run.bat                 # Windows launch script
├── pages/
│   ├── dashboard.py        # Main dashboard page
│   ├── habit_tracker.py    # Habit tracker page
│   └── domain_detail.py    # Domain deep-dive page
├── output/
│   ├── actions.json        # Task data (gitignored)
│   └── completions.json    # Completion log (gitignored)
├── tests/
│   ├── conftest.py         # Pytest path setup
│   ├── test_storage.py     # Action item persistence tests
│   ├── test_completion_log.py  # Completion log tests
│   └── test_config.py      # Config and Excel loading tests
└── life_priorities.xlsx    # Source data for domain definitions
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

## API reference

Function-level documentation is auto-generated from docstrings using
[pdoc](https://pdoc.dev/).  Open `docs/index.html` in a browser to
browse the full API.

To regenerate after code changes:

```bash
uv run pdoc models config storage completion_log -o docs
```

## Dependencies

Managed by [uv](https://docs.astral.sh/uv/) via `pyproject.toml`.

Key packages: `streamlit`, `plotly`, `openpyxl`, `pypandoc`.

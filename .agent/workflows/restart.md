---
description: When and how to restart the Streamlit app after code changes
---

# Streamlit App Restart Rules

## When a restart IS required

Changes to **Python source files** are NOT auto-reloaded by Streamlit in this project.
Always terminate and restart the server after editing any `.py` file, including:

- `app.py` — global styling, sidebar, routing
- `pages/dashboard.py` — action items, tabs, overdue detection
- `pages/habit_tracker.py` — habit tracker page
- `pages/domain_detail.py` — domain detail page
- `models.py` — data models
- `storage.py` — JSON persistence
- `completion_log.py` — completion logging
- `config.py` — constants, colours, horizons

## When a restart is NOT required

Changes to **data files** only (no Python code changed):
- `vault/_data/actions.json` — adding/editing/moving tasks
- `vault/_data/completions.json` — completion log entries

These take effect on the next browser refresh (Streamlit re-reads JSON on each run).

## How to restart

// turbo
1. Terminate the running Streamlit process
// turbo
2. Run: `uv run streamlit run app.py --server.port 8501` from `c:\Users\alexa\Documents\priorities`

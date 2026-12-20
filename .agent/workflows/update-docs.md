---
description: Update README.md and API docs after documentation-relevant code changes
---

# Update Documentation Workflow

This workflow should be followed whenever code changes affect:
- Project structure (new/deleted/moved files)
- Features (new pages, new functionality, changed behaviour)
- Configuration (port assignments, dependencies, constants)
- Setup or run instructions
- Function signatures or docstrings

## Steps

1. Review the changes made and determine what parts of `README.md` need updating.

2. Update `README.md` with the relevant changes.

// turbo
3. Regenerate the API docs (only if function signatures or docstrings changed):
```bash
uv sync --group docs
$env:PYTHONPATH = "src"; uv run --group docs pdoc models config storage completion_log -o docs
```

## When NOT to trigger this workflow

- Data-only changes (`vault/_data/actions.json`, `vault/_data/completions.json`)
- CSS/styling tweaks that don't change functionality
- Adding/editing/moving tasks (user data, not code)

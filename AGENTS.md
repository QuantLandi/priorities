# priorities

This repository holds the Life Priorities app. Personal notes and data live in `vault/`, which is a separate Git repository and is not part of this public repository.

Read `vault/AGENTS.md` before working with personal notes. Do not copy vault contents into this repository.

The live Life Priorities and accounting copies are on the always-on host. Add a task, mark one done, or record an expense by sending a structured command with `uv run python scripts/send_command.py`. The helper reads `QL_COMMAND_SECRET` or the local secret file. The command format is in `.cursor/rules/always-on-commands.mdc`. Before sending `add_task` or `record_expense`, restate the proposed item and wait for Alexandre to confirm. For `add_task`, include whether the item is recurring. Never print or commit the command secret. After the host records a change, pull the vault and accounting Git remotes on the laptop to see it.

"""Completion log — records every task completion with a timestamp.

Each time a user checks off an action item, a CompletionEntry is
appended to completions.json.  This creates a permanent, append-only
history that powers the Habit Tracker visualisations.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from config import COMPLETIONS_FILE


@dataclass
class CompletionEntry:
    """A single recorded completion event.

    Args:
        id: Unique identifier (ISO timestamp-based).
        task_text: Description of the completed task.
        domain: Name of the parent domain.
        completed_at: ISO-format completion timestamp.
    """

    id: str
    task_text: str
    domain: str
    completed_at: str = field(default_factory=lambda: datetime.now().isoformat())


def load_completions(path: Path = COMPLETIONS_FILE) -> list[CompletionEntry]:
    """Load all completion entries from the JSON store.

    Args:
        path: Path to the completions JSON file.

    Returns:
        List of CompletionEntry objects (empty list if file doesn't exist).
    """
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return [CompletionEntry(**entry) for entry in data]


def save_completions(
    entries: list[CompletionEntry], path: Path = COMPLETIONS_FILE
) -> None:
    """Persist completion entries to the JSON store.

    Args:
        entries: List of CompletionEntry objects to save.
        path: Path to the completions JSON file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            [asdict(e) for e in entries],
            f,
            indent=2,
            ensure_ascii=False,
        )


def log_completion(task_text: str, domain: str, path: Path = COMPLETIONS_FILE) -> None:
    """Append a new completion entry to the log.

    Args:
        task_text: Description of the completed task.
        domain: Name of the parent domain.
        path: Path to the completions JSON file.
    """
    entries = load_completions(path)
    now = datetime.now()
    entry = CompletionEntry(
        id=now.strftime("%Y%m%d%H%M%S%f"),
        task_text=task_text,
        domain=domain,
    )
    entries.append(entry)
    save_completions(entries, path)


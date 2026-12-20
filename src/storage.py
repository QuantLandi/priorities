"""Lightweight JSON persistence for action items.

Stores and retrieves user-created action items from a JSON file
in the vault data directory.  No database required for a personal tool.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from config import ACTIONS_FILE
from models import ActionItem


def load_actions(path: Path = ACTIONS_FILE) -> list[ActionItem]:
    """Load action items from the JSON store.

    Args:
        path: Path to the JSON file.

    Returns:
        List of ActionItem objects (empty list if file doesn't exist).
    """
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    items = []
    for item in data:
        item.setdefault("project", "")
        items.append(ActionItem(**item))
    return items


def save_actions(items: list[ActionItem], path: Path = ACTIONS_FILE) -> None:
    """Persist action items to the JSON store.

    Args:
        items: List of ActionItem objects to save.
        path:  Path to the JSON file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            [asdict(item) for item in items],
            f,
            indent=2,
            ensure_ascii=False,
        )

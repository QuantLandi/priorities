"""Data models for the life priorities dashboard.

Defines the core domain objects: Domain (loaded from Excel)
and ActionItem (user-created tasks).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Domain:
    """A life-priority domain loaded from the Excel file.

    Args:
        rank: Priority rank (1 = highest).
        name: Short domain name (e.g. 'Practice').
        bullets: Semicolon-separated bullet points.
        description: Full descriptive paragraph.
        why: Why this domain matters.
        structural_role: Role label (e.g. 'Foundational and non-negotiable').
    """

    rank: int
    name: str
    bullets: str
    description: str
    why: str
    structural_role: str


@dataclass
class ActionItem:
    """A single prioritised action item.

    Args:
        id: Unique identifier (ISO timestamp-based).
        domain: Name of the parent domain.
        text: Description of the action.
        horizon: Which time horizon this belongs to.
        done: Whether the item has been completed.
        recurring: Whether this item recurs.
        recurrence_interval: Recurrence schedule string.  ``"daily"``
            resets every day (default).  ``"weekly:N"`` resets once per
            week, where *N* is the ISO weekday (0 = Monday … 6 = Sunday).
        created_at: ISO-format creation timestamp.
        horizon_set_at: ISO timestamp of when the item was last moved
            to its current horizon (used for overdue detection).
        skipped_date: Date string (YYYY-MM-DD) when a recurring item
            was skipped; hidden on that day only.
        deadline_date: Date string (YYYY-MM-DD) concrete deadline for
            short-horizon tasks.  When set, the display horizon is
            computed dynamically from ``deadline_date − today``.
        project: Optional relative path of a note under ``01-Projects/``.
            Absent from older JSON files.
    """

    id: str
    domain: str
    text: str
    horizon: str
    done: bool = False
    recurring: bool = False
    recurrence_interval: str = "daily"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    horizon_set_at: str = ""
    skipped_date: str = ""
    deadline_date: str = ""
    project: str = ""

"""Central configuration for the life-priorities dashboard.

All file paths, constants, colour palettes, and the Excel-loading
utility live here.  No magic strings should appear in other modules.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import openpyxl

from models import Domain

# ── Paths ──────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
VAULT_DIR = PROJECT_ROOT / "vault"
DATA_DIR = VAULT_DIR / "_data"
INPUT_FILE = DATA_DIR / "life_priorities.xlsx"
OUTPUT_DIR = DATA_DIR
ACTIONS_FILE = DATA_DIR / "actions.json"
COMPLETIONS_FILE = DATA_DIR / "completions.json"

# ── Time-horizon labels (ordered short → long) ────────────────────
TIME_HORIZONS: list[str] = [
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
]

# ── Domain accent colours (one per domain rank) ───────────────────
DOMAIN_COLOURS: dict[str, str] = {
    "Dzogchen":              "#8B5CF6",   # violet
    "Health":                "#10B981",   # emerald
    "Family":                "#F59E0B",   # amber
    "Assets":                "#3B82F6",   # blue
    "Job":                   "#F97316",   # orange
    "Relationships":         "#EF4444",   # rose
}

# ── Display-name overrides (Excel short name → app label) ─────────
_NAME_MAP: dict[str, str] = {
    "Mental & physical health": "Health",
    "Family & home":            "Family",
    "Personal capital base":    "Assets",
    "Learning":                 "Assets",    # merged into Assets
    "Romantic relationship":    "Relationships",
}

# ── Horizon emoji mapping ─────────────────────────────────────────
HORIZON_ICONS: dict[str, str] = {
    "Today":          "☀️",
    "Tomorrow":       "🌅",
    "Next 3 Days":    "📅",
    "This Week":      "🗓️",
    "Next Week":      "📃",
    "This Month":     "📆",
    "Next Month":     "🗓",
    "This Quarter":   "📊",
    "Next Quarter":   "📈",
    "This Year":      "🌟",
    "Next 3 Years":   "🎯",
    "Next 10 Years":  "🔭",
    "Someday":        "💭",
}


# ── Data loading ──────────────────────────────────────────────────
def load_priorities(path: Path = INPUT_FILE) -> list[Domain]:
    """Read life-priority domains from the Excel workbook.

    Args:
        path: Path to the .xlsx file.

    Returns:
        List of Domain objects ordered by rank.
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active

    domains: list[Domain] = []
    seen_names: set[str] = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        # Skip empty / header-like rows
        if row[0] is None or not isinstance(row[0], int):
            continue
        raw_name = str(row[1]).split("(")[0].strip()
        name = _NAME_MAP.get(raw_name, raw_name)
        # Skip domains that were merged into another (e.g. Learning → Assets)
        if name in seen_names:
            continue
        seen_names.add(name)
        domains.append(
            Domain(
                rank=int(row[0]),
                name=name,
                bullets=str(row[2]),
                description=str(row[3]),
                why=str(row[4]),
                structural_role=str(row[5]),
            )
        )

    wb.close()
    return sorted(domains, key=lambda d: d.rank)


# ── Deadline / display-horizon helpers ────────────────────────────


def _end_of_month(d: date) -> date:
    """Return the last day of the month containing *d*."""
    if d.month == 12:
        return d.replace(day=31)
    return d.replace(month=d.month + 1, day=1) - timedelta(days=1)


def _end_of_quarter(d: date) -> date:
    """Return the last day of the quarter containing *d*."""
    q_end_month = ((d.month - 1) // 3 + 1) * 3
    return _end_of_month(d.replace(month=q_end_month, day=1))


def compute_deadline_date(horizon: str, ref: date | None = None) -> str:
    """Return a concrete YYYY-MM-DD deadline for *horizon*.

    Every horizon now maps to a concrete end-of-period date:
    - Today/Tomorrow/Next 3 Days → offset from ref
    - This Week → Sunday of current week
    - Next Week → Sunday of next week
    - This Month → last day of current month
    - Next Month → last day of next month
    - This Quarter → last day of current quarter
    - Next Quarter → last day of next quarter
    - This Year → Dec 31 of current year
    - Next 3 Years → Dec 31, ref.year + 3
    - Next 10 Years → Dec 31, ref.year + 10
    - Someday → no deadline (empty string)

    Args:
        horizon: Time-horizon label from TIME_HORIZONS.
        ref: Reference date (defaults to today).
    """
    if ref is None:
        ref = date.today()

    if horizon == "Today":
        return ref.isoformat()
    if horizon == "Tomorrow":
        return (ref + timedelta(days=1)).isoformat()
    if horizon == "Next 3 Days":
        return (ref + timedelta(days=3)).isoformat()
    if horizon == "This Week":
        sun = ref + timedelta(days=6 - ref.weekday())
        return sun.isoformat()
    if horizon == "Next Week":
        sun = ref + timedelta(days=13 - ref.weekday())
        return sun.isoformat()
    if horizon == "This Month":
        return _end_of_month(ref).isoformat()
    if horizon == "Next Month":
        first_next = (ref.replace(day=1) + timedelta(days=32)).replace(day=1)
        return _end_of_month(first_next).isoformat()
    if horizon == "This Quarter":
        return _end_of_quarter(ref).isoformat()
    if horizon == "Next Quarter":
        next_q_start = _end_of_quarter(ref) + timedelta(days=1)
        return _end_of_quarter(next_q_start).isoformat()
    if horizon == "This Year":
        return date(ref.year, 12, 31).isoformat()
    if horizon == "Next 3 Years":
        return date(ref.year + 3, 12, 31).isoformat()
    if horizon == "Next 10 Years":
        return date(ref.year + 10, 12, 31).isoformat()
    if horizon == "Someday":
        return ""
    return ""


def compute_display_horizon(deadline_date: str, ref: date | None = None) -> str:
    """Map a deadline date to the horizon tab it should appear under.

    Args:
        deadline_date: ISO date string (YYYY-MM-DD).
        ref: Reference "today" date (defaults to date.today()).

    Returns:
        The most specific matching horizon label, or '' if the
        deadline string is empty / invalid.
    """
    if not deadline_date:
        return ""
    if ref is None:
        ref = date.today()
    try:
        dl = date.fromisoformat(deadline_date)
    except ValueError:
        return ""
    diff = (dl - ref).days
    if diff <= 0:
        return "Today"
    if diff == 1:
        return "Tomorrow"
    if diff <= 3:
        return "Next 3 Days"
    # Within current week? (Sunday of this week)
    sun_this_week = ref + timedelta(days=6 - ref.weekday())
    if dl <= sun_this_week:
        return "This Week"
    # Within next week?
    sun_next_week = sun_this_week + timedelta(days=7)
    if dl <= sun_next_week:
        return "Next Week"
    # Within current month?
    if dl <= _end_of_month(ref):
        return "This Month"
    # Within next month?
    first_next = (ref.replace(day=1) + timedelta(days=32)).replace(day=1)
    if dl <= _end_of_month(first_next):
        return "Next Month"
    # Within current quarter?
    if dl <= _end_of_quarter(ref):
        return "This Quarter"
    # Within next quarter?
    next_q_start = _end_of_quarter(ref) + timedelta(days=1)
    if dl <= _end_of_quarter(next_q_start):
        return "Next Quarter"
    # Within current year?
    if dl.year <= ref.year:
        return "This Year"
    # Within 3 years?
    if dl.year <= ref.year + 3:
        return "Next 3 Years"
    # Within 10 years?
    if dl.year <= ref.year + 10:
        return "Next 10 Years"
    return ""

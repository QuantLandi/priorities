"""Tests for deadline-based horizon cascading logic."""

from __future__ import annotations

from datetime import date, timedelta

from config import compute_deadline_date, compute_display_horizon


# ── compute_deadline_date ─────────────────────────────────────────

def test_deadline_today() -> None:
    ref = date(2026, 3, 1)
    assert compute_deadline_date("Today", ref) == "2026-03-01"


def test_deadline_tomorrow() -> None:
    ref = date(2026, 3, 1)
    assert compute_deadline_date("Tomorrow", ref) == "2026-03-02"


def test_deadline_next_3_days() -> None:
    ref = date(2026, 3, 1)
    assert compute_deadline_date("Next 3 Days", ref) == "2026-03-04"


def test_deadline_this_week() -> None:
    # March 4 2026 is a Wednesday; Sunday = March 8
    ref = date(2026, 3, 4)
    assert compute_deadline_date("This Week", ref) == "2026-03-08"


def test_deadline_next_week() -> None:
    ref = date(2026, 3, 4)  # Wed → next Sun = March 15
    assert compute_deadline_date("Next Week", ref) == "2026-03-15"


def test_deadline_this_month() -> None:
    ref = date(2026, 3, 4)
    assert compute_deadline_date("This Month", ref) == "2026-03-31"


def test_deadline_next_month() -> None:
    ref = date(2026, 3, 4)
    assert compute_deadline_date("Next Month", ref) == "2026-04-30"


def test_deadline_this_quarter() -> None:
    ref = date(2026, 3, 4)  # Q1 ends March 31
    assert compute_deadline_date("This Quarter", ref) == "2026-03-31"


def test_deadline_next_quarter() -> None:
    ref = date(2026, 3, 4)  # Q2 ends June 30
    assert compute_deadline_date("Next Quarter", ref) == "2026-06-30"


def test_deadline_this_year() -> None:
    ref = date(2026, 3, 4)
    assert compute_deadline_date("This Year", ref) == "2026-12-31"


# ── compute_display_horizon ───────────────────────────────────────

def test_display_deadline_today() -> None:
    ref = date(2026, 3, 2)
    assert compute_display_horizon("2026-03-02", ref) == "Today"


def test_display_deadline_tomorrow() -> None:
    ref = date(2026, 3, 2)
    assert compute_display_horizon("2026-03-03", ref) == "Tomorrow"


def test_display_deadline_in_3_days() -> None:
    ref = date(2026, 3, 2)
    assert compute_display_horizon("2026-03-04", ref) == "Next 3 Days"
    assert compute_display_horizon("2026-03-05", ref) == "Next 3 Days"


def test_display_overdue_becomes_today() -> None:
    """Overdue items (deadline in the past) should cascade into Today."""
    ref = date(2026, 3, 5)
    assert compute_display_horizon("2026-03-01", ref) == "Today"


def test_display_this_week() -> None:
    # March 4 Wed, deadline March 8 Sun → This Week
    ref = date(2026, 3, 4)
    assert compute_display_horizon("2026-03-08", ref) == "This Week"


def test_display_next_week() -> None:
    ref = date(2026, 3, 4)  # Wed, next week ends March 15
    assert compute_display_horizon("2026-03-12", ref) == "Next Week"


def test_display_this_month() -> None:
    ref = date(2026, 3, 4)
    assert compute_display_horizon("2026-03-25", ref) == "This Month"


def test_display_next_month() -> None:
    ref = date(2026, 3, 4)
    assert compute_display_horizon("2026-04-15", ref) == "Next Month"


def test_display_this_quarter() -> None:
    ref = date(2026, 1, 15)  # Q1
    # Feb 28 is next month from Jan 15
    assert compute_display_horizon("2026-02-28", ref) == "Next Month"
    # March 31 = end of Q1 but beyond next month
    assert compute_display_horizon("2026-03-31", ref) == "This Quarter"


def test_display_empty_deadline_returns_empty() -> None:
    assert compute_display_horizon("") == ""


def test_display_invalid_deadline_returns_empty() -> None:
    assert compute_display_horizon("not-a-date") == ""


# ── Cascading scenario ───────────────────────────────────────────

def test_cascading_scenario() -> None:
    """Item set to 'Next 3 Days' on March 1 should cascade through tabs."""
    deadline = compute_deadline_date("Next 3 Days", date(2026, 3, 1))
    assert deadline == "2026-03-04"

    # Day 1 (March 1): 3 days away → Next 3 Days
    assert compute_display_horizon(deadline, date(2026, 3, 1)) == "Next 3 Days"
    # Day 2 (March 2): 2 days away → Next 3 Days
    assert compute_display_horizon(deadline, date(2026, 3, 2)) == "Next 3 Days"
    # Day 3 (March 3): 1 day away → Tomorrow
    assert compute_display_horizon(deadline, date(2026, 3, 3)) == "Tomorrow"
    # Day 4 (March 4): due today → Today
    assert compute_display_horizon(deadline, date(2026, 3, 4)) == "Today"
    # Day 5 (March 5): overdue → Today
    assert compute_display_horizon(deadline, date(2026, 3, 5)) == "Today"


def test_cascading_this_week_to_today() -> None:
    """Item set to 'This Week' on Monday should cascade by end of week."""
    deadline = compute_deadline_date("This Week", date(2026, 3, 2))  # Mon → Sun Mar 8
    assert deadline == "2026-03-08"
    assert compute_display_horizon(deadline, date(2026, 3, 2)) == "This Week"
    assert compute_display_horizon(deadline, date(2026, 3, 5)) == "Next 3 Days"
    assert compute_display_horizon(deadline, date(2026, 3, 7)) == "Tomorrow"
    assert compute_display_horizon(deadline, date(2026, 3, 8)) == "Today"
    assert compute_display_horizon(deadline, date(2026, 3, 9)) == "Today"  # overdue

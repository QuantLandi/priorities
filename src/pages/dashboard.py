"""Dashboard page — action-item display and accomplishments.

Shows time-horizon tabs for viewing action items and today's accomplishments.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import streamlit as st

from completion_log import load_completions, log_completion
from config import (
    DOMAIN_COLOURS,
    HORIZON_ICONS,
    TIME_HORIZONS,
    compute_display_horizon,
    load_priorities,
)
from models import ActionItem, Domain
from storage import load_actions, save_actions

# ── Effective horizon (with cascading) ────────────────────────────

def _effective_horizon(item: ActionItem) -> str:
    """Return the tab this item belongs to *today*.

    If the item carries a deadline_date, compute_display_horizon()
    maps it to Today / Tomorrow / Next 3 Days dynamically.
    Otherwise fall back to the stored horizon string.
    """
    dh = compute_display_horizon(item.deadline_date)
    return dh if dh else item.horizon


# ── Overdue detection ─────────────────────────────────────────────

def _is_overdue(item: ActionItem) -> bool:
    """Return True if the item's horizon has expired and it's still undone."""
    if item.done or item.recurring:
        return False

    today = datetime.now().date()

    # Deadline-based items: overdue when deadline is in the past
    if item.deadline_date:
        try:
            return datetime.fromisoformat(item.deadline_date).date() < today
        except ValueError:
            pass

    # Legacy / calendar-anchored horizons
    ref_date_str = item.horizon_set_at or item.created_at
    try:
        created = datetime.fromisoformat(ref_date_str).date()
    except ValueError:
        return False

    horizon = item.horizon

    if horizon == "Today":
        return created < today
    if horizon == "Tomorrow":
        return created + timedelta(days=1) < today
    if horizon == "Next 3 Days":
        return created + timedelta(days=3) < today
    if horizon == "This Week":
        created_week_end = created - timedelta(days=created.weekday()) + timedelta(days=6)
        return created_week_end < today
    if horizon == "Next Week":
        created_next_week_end = created - timedelta(days=created.weekday()) + timedelta(days=13)
        return created_next_week_end < today
    return False


# ── Action-item cards ──────────────────────────────────────────────
def _render_action_card(
    item: ActionItem,
    all_items: list[ActionItem],
    idx: int,
) -> None:
    """Render a single action item as a styled card with checkbox.

    Args:
        item: The action item to render.
        all_items: Full list (for mutation on toggle).
        idx: Index of this item in the list.
    """
    colour = DOMAIN_COLOURS.get(item.domain, "#6B7280")
    overdue = _is_overdue(item)

    # Completed items: strikethrough + faded
    if item.done:
        text_style = "text-decoration: line-through; opacity: 0.45;"
    elif overdue:
        text_style = "font-weight: bold;"
    else:
        text_style = ""

    col_check, col_text, col_badge, col_del = st.columns([0.5, 6, 2, 1])
    with col_check:
        new_state = st.checkbox(
            "done",
            value=item.done,
            key=f"chk_{item.id}",
            label_visibility="collapsed",
        )
        if new_state != item.done:
            all_items[idx].done = new_state
            if new_state:
                log_completion(item.text, item.domain)
            save_actions(all_items)
            st.rerun()
    with col_text:
        overdue_tag = (
            ' <span style="background:#EF4444; color:white; padding:1px 8px; '
            'border-radius:10px; font-size:0.7rem; margin-left:0.5rem;">OVERDUE</span>'
            if overdue else ""
        )
        if item.recurring:
            _interval = getattr(item, "recurrence_interval", "daily")
            _label = "WEEKLY" if _interval.startswith("weekly:") else "RECURRENT"
            recurring_tag = (
                f' <span style="background:#6366F1; color:white; padding:1px 8px; '
                f'border-radius:10px; font-size:0.7rem; margin-left:0.5rem;">{_label}</span>'
            )
        else:
            recurring_tag = ""
        st.markdown(
            f'<span style="{text_style} font-size:1.05rem;">{item.text}</span>'
            f'{overdue_tag}{recurring_tag}',
            unsafe_allow_html=True,
        )
    with col_badge:
        st.markdown(
            f'<span style="background:{colour}; color:white; padding:2px 10px; '
            f'border-radius:12px; font-size:0.8rem;">{item.domain}</span>',
            unsafe_allow_html=True,
        )
    with col_del:
        if item.recurring:
            # Recurring: prompt for this occurrence vs all future
            with st.popover("🗑️", help="Delete this item"):
                st.markdown("**Remove this recurring item?**")
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("This occurrence", key=f"del_occ_{item.id}"):
                        # Skip for today only — reappears tomorrow
                        all_items[idx].skipped_date = datetime.now().strftime("%Y-%m-%d")
                        save_actions(all_items)
                        st.rerun()
                with c2:
                    if st.button("All future", key=f"del_all_{item.id}"):
                        all_items.pop(idx)
                        save_actions(all_items)
                        st.rerun()
        else:
            # Non-recurring: delete directly
            if st.button("🗑️", key=f"del_{item.id}", help="Delete this item"):
                all_items.pop(idx)
                save_actions(all_items)
                st.rerun()


# ── Horizon tabs ───────────────────────────────────────────────────

def _ordinal(n: int) -> str:
    """Return ordinal suffix for a day number (1st, 2nd, 3rd, …)."""
    if 11 <= n % 100 <= 13:
        return f"{n}th"
    return f"{n}{['th','st','nd','rd','th','th','th','th','th','th'][n % 10]}"


def _horizon_date_label(horizon: str, today: datetime) -> str:
    """Return a short date string for a given time horizon."""
    if horizon == "Today":
        return f"{_ordinal(today.day)} {today.strftime('%b %Y')}"
    if horizon == "Tomorrow":
        d = today + timedelta(days=1)
        return f"{_ordinal(d.day)} {d.strftime('%b %Y')}"
    if horizon == "Next 3 Days":
        end = today + timedelta(days=2)
        if today.month == end.month:
            return f"{_ordinal(today.day)}–{_ordinal(end.day)} {today.strftime('%b')}"
        return f"{_ordinal(today.day)} {today.strftime('%b')}–{_ordinal(end.day)} {end.strftime('%b')}"
    if horizon == "This Week":
        mon = today - timedelta(days=today.weekday())
        sun = mon + timedelta(days=6)
        if mon.month == sun.month:
            return f"{_ordinal(mon.day)}–{_ordinal(sun.day)} {mon.strftime('%b')}"
        return f"{_ordinal(mon.day)} {mon.strftime('%b')}–{_ordinal(sun.day)} {sun.strftime('%b')}"
    if horizon == "Next Week":
        mon = today - timedelta(days=today.weekday()) + timedelta(weeks=1)
        sun = mon + timedelta(days=6)
        if mon.month == sun.month:
            return f"{_ordinal(mon.day)}–{_ordinal(sun.day)} {mon.strftime('%b')}"
        return f"{_ordinal(mon.day)} {mon.strftime('%b')}–{_ordinal(sun.day)} {sun.strftime('%b')}"
    if horizon == "This Month":
        return today.strftime("%B %Y")
    if horizon == "Next Month":
        first_next = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        return first_next.strftime("%B %Y")
    if horizon == "This Quarter":
        q = (today.month - 1) // 3 + 1
        return f"Q{q} {today.year}"
    if horizon == "Next Quarter":
        q = (today.month - 1) // 3 + 2
        yr = today.year + (1 if q > 4 else 0)
        return f"Q{q if q <= 4 else q - 4} {yr}"
    if horizon == "This Year":
        return str(today.year)
    if horizon == "Next 3 Years":
        return f"{today.year}–{today.year + 3}"
    if horizon == "Next 10 Years":
        return f"{today.year}–{today.year + 10}"
    if horizon == "Someday":
        return "no deadline"
    return ""


def _reset_recurring_items(items: list[ActionItem]) -> bool:
    """Reset recurring items whose next occurrence has arrived.

    Daily items reset every new day.  Weekly items (``recurrence_interval
    == "weekly:N"``) reset only once the target weekday *N* (0=Mon …
    6=Sun) is reached in a new week after the last completion.

    Returns True if any items were reset (caller should save).
    """
    today = datetime.now().date()
    today_str = today.strftime("%Y-%m-%d")
    completions = load_completions()

    # Build a map: task_text -> most recent completion date
    latest_completion: dict[str, str] = {}
    for entry in completions:
        try:
            c_date = entry.completed_at[:10]  # YYYY-MM-DD
            if entry.task_text not in latest_completion or c_date > latest_completion[entry.task_text]:
                latest_completion[entry.task_text] = c_date
        except (ValueError, IndexError):
            continue

    changed = False
    for item in items:
        if item.recurring and item.done:
            last_done = latest_completion.get(item.text, "")
            if not last_done or last_done >= today_str:
                continue

            interval = getattr(item, "recurrence_interval", "daily")
            if interval.startswith("weekly:"):
                # Parse target weekday (0=Mon … 6=Sun)
                try:
                    target_wd = int(interval.split(":")[1])
                except (IndexError, ValueError):
                    target_wd = 6  # default to Sunday
                # Reset only on or after the target weekday, and only
                # if the completion was in a previous week-window.
                if today.weekday() >= target_wd:
                    item.done = False
                    changed = True
            else:
                # Daily recurrence — reset every new day
                item.done = False
                changed = True
    return changed


def render_horizon_accordion(domains: list[Domain]) -> None:
    """Render time horizons as a reversed-order accordion (long-term first).

    Each horizon is rendered as a collapsible ``st.expander``, all expanded
    by default.  The order is reversed compared to the old tab layout so
    that the longest-term horizon (Next 10 Years) appears at the top and
    Today appears at the bottom.

    Args:
        domains: List of Domain objects (for the add-item dropdown).
    """
    all_items = load_actions()

    # Auto-reset recurring items completed before today
    if _reset_recurring_items(all_items):
        save_actions(all_items)

    domain_rank = {d.name: d.rank for d in domains}

    today = datetime.now()
    today_str = today.strftime("%Y-%m-%d")

    # Load completions once for all sections
    today_completed_texts = {
        c.task_text for c in load_completions()
        if c.completed_at[:10] == today_str
    }

    for horizon in reversed(TIME_HORIZONS):
        icon = HORIZON_ICONS.get(horizon, '')
        date_label = _horizon_date_label(horizon, today)

        # Pre-filter items to show count in the header
        horizon_items = [
            i for i in all_items
            if _effective_horizon(i) == horizon
            and i.skipped_date != today_str
            and (not i.done or i.recurring
                 or (i.text in today_completed_texts
                     and i.deadline_date >= today_str))
        ]
        # Sort: undone first, then done; within each group by domain rank
        horizon_items.sort(key=lambda i: (i.done, domain_rank.get(i.domain, 99)))

        undone_count = sum(1 for i in horizon_items if not i.done)
        count_label = f"  ·  **{undone_count}** item{'s' if undone_count != 1 else ''}" if undone_count else ""
        # Mark empty horizons with a hidden CSS-targetable token
        empty_marker = "  ·  ​empty​" if not horizon_items else ""
        header = f"{icon}  {horizon}  ·  {date_label}{count_label}{empty_marker}"

        with st.expander(header, expanded=bool(horizon_items)):
            if horizon_items:
                for idx_in_all, item in [
                    (all_items.index(i), i) for i in horizon_items
                ]:
                    _render_action_card(item, all_items, idx_in_all)
            else:
                st.markdown(
                    '<p style="opacity:0.4; text-align:center; padding:1rem 0;">'
                    'No items in this horizon yet.</p>',
                    unsafe_allow_html=True,
                )

    # JS: force-collapse expanders whose header contains the "empty" marker
    import streamlit.components.v1 as components
    components.html("""
    <script>
    (function() {
        const doc = parent.document;
        function collapseEmpty() {
            const summaries = doc.querySelectorAll(
                'details[data-testid="stExpander"] summary'
            );
            summaries.forEach(function(s) {
                if (s.textContent.includes('empty')) {
                    const details = s.closest('details');
                    if (details && details.hasAttribute('open')) {
                        details.removeAttribute('open');
                    }
                }
            });
        }
        // Run after Streamlit finishes rendering
        setTimeout(collapseEmpty, 200);
        setTimeout(collapseEmpty, 600);
    })();
    </script>
    """, height=0)


# ── Main render ────────────────────────────────────────────────────
def render() -> None:
    """Render the full dashboard page."""
    domains = load_priorities()

    st.markdown(
        '<h2 style="margin-bottom:0;">📋 Action Items by Time Horizon</h2>',
        unsafe_allow_html=True,
    )
    render_horizon_accordion(domains)

    st.markdown("---")
    st.markdown(
        '<h2 style="margin-bottom:0;">✅ Accomplished Today</h2>',
        unsafe_allow_html=True,
    )
    _render_today_accomplishments()

    st.markdown("---")
    st.markdown(
        '<h2 style="margin-bottom:0;">✅ Accomplished Previous 7 Days</h2>',
        unsafe_allow_html=True,
    )
    _render_previous_7_days_accomplishments()



def _render_today_accomplishments() -> None:
    """Show tasks completed today from the completion log."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    completions = load_completions()
    today_completions = [
        c for c in completions
        if c.completed_at[:10] == today_str
    ]

    if not today_completions:
        st.markdown(
            '<p style="opacity:0.4; text-align:center; padding:1rem 0;">'
            'Nothing completed yet today — get started!</p>',
            unsafe_allow_html=True,
        )
        return
    # Sort by domain priority rank, then by completion time
    domain_rank = {d.name: d.rank for d in load_priorities()}
    today_completions.sort(key=lambda c: (domain_rank.get(c.domain, 99), c.completed_at))

    for entry in today_completions:
        colour = DOMAIN_COLOURS.get(entry.domain, "#6B7280")
        try:
            dt = datetime.fromisoformat(entry.completed_at)
            time_str = dt.strftime("%H:%M")
        except ValueError:
            time_str = ""

        st.markdown(
            f'<div style="display:flex; align-items:center; gap:0.8rem; '
            f'padding:0.35rem 0; border-bottom:1px solid rgba(255,255,255,0.06);">'
            f'<span style="opacity:0.5; font-size:0.85rem; min-width:50px;">'
            f'{time_str}</span>'
            f'<span style="font-size:1rem;">✅ {entry.task_text}</span>'
            f'<span style="background:{colour}; color:white; padding:2px 10px; '
            f'border-radius:12px; font-size:0.75rem; margin-left:auto;">'
            f'{entry.domain}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )


def _render_previous_7_days_accomplishments() -> None:
    """Show tasks completed in the previous 7 days (excluding today)."""
    today = datetime.now().date()
    today_str = today.isoformat()
    week_ago_str = (today - timedelta(days=7)).isoformat()

    completions = load_completions()
    recent = [
        c for c in completions
        if week_ago_str <= c.completed_at[:10] < today_str
    ]

    if not recent:
        st.markdown(
            '<p style="opacity:0.4; text-align:center; padding:1rem 0;">'
            'No completions in the past 7 days.</p>',
            unsafe_allow_html=True,
        )
        return

    # Group by date, most recent first
    from collections import defaultdict
    by_date: dict[str, list] = defaultdict(list)
    for c in recent:
        by_date[c.completed_at[:10]].append(c)

    domain_rank = {d.name: d.rank for d in load_priorities()}

    for day_str in sorted(by_date, reverse=True):
        day_date = datetime.fromisoformat(day_str).date()
        day_label = day_date.strftime("%A, %B ") + _ordinal(day_date.day)
        st.markdown(
            f'<p style="opacity:0.6; font-size:0.85rem; margin:0.8rem 0 0.3rem 0; '
            f'font-weight:600;">📅 {day_label}</p>',
            unsafe_allow_html=True,
        )
        entries = by_date[day_str]
        entries.sort(key=lambda c: (domain_rank.get(c.domain, 99), c.completed_at))
        for entry in entries:
            colour = DOMAIN_COLOURS.get(entry.domain, "#6B7280")
            try:
                dt = datetime.fromisoformat(entry.completed_at)
                time_str = dt.strftime("%H:%M")
            except ValueError:
                time_str = ""
            st.markdown(
                f'<div style="display:flex; align-items:center; gap:0.8rem; '
                f'padding:0.35rem 0; border-bottom:1px solid rgba(255,255,255,0.06);">'
                f'<span style="opacity:0.5; font-size:0.85rem; min-width:50px;">'
                f'{time_str}</span>'
                f'<span style="font-size:1rem;">✅ {entry.task_text}</span>'
                f'<span style="background:{colour}; color:white; padding:2px 10px; '
                f'border-radius:12px; font-size:0.75rem; margin-left:auto;">'
                f'{entry.domain}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

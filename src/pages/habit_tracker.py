"""Habit Tracker page — text log and frequency chart of completions.

Shows a scrollable log of all completed tasks and a bar chart
grouping completions by task name per week for habit tracking.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

import plotly.graph_objects as go
import streamlit as st

from completion_log import load_completions
from config import DOMAIN_COLOURS


def _render_text_log() -> None:
    """Render a scrollable table of all completions, newest first."""
    entries = load_completions()

    if not entries:
        st.info("No completions logged yet. Check off items on the Dashboard!")
        return

    # Sort newest first for chronological display
    entries.sort(key=lambda e: e.completed_at, reverse=True)

    # Render each entry as a styled row with timestamp, task name, and domain badge
    for entry in entries:
        colour = DOMAIN_COLOURS.get(entry.domain, "#6B7280")
        try:
            dt = datetime.fromisoformat(entry.completed_at)
            date_str = dt.strftime("%a %b %d, %H:%M")
        except ValueError:
            date_str = entry.completed_at

        st.markdown(
            f'<div style="display:flex; align-items:center; gap:0.8rem; '
            f'padding:0.4rem 0; border-bottom:1px solid rgba(255,255,255,0.06);">'
            f'<span style="opacity:0.5; font-size:0.85rem; min-width:140px;">'
            f"{date_str}</span>"
            f'<span style="font-size:1rem;">✅ {entry.task_text}</span>'
            f'<span style="background:{colour}; color:white; padding:2px 10px; '
            f'border-radius:12px; font-size:0.75rem; margin-left:auto;">'
            f"{entry.domain}</span>"
            f"</div>",
            unsafe_allow_html=True,
        )


def _render_frequency_chart() -> None:
    """Render a bar chart of completion frequency per task per week."""
    entries = load_completions()

    if not entries:
        return

    # Aggregate completions by (task_text, iso_week) for habit frequency analysis
    weekly: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    all_weeks: set[str] = set()

    for entry in entries:
        try:
            dt = datetime.fromisoformat(entry.completed_at)
            week_label = f"W{dt.isocalendar().week:02d}"
            all_weeks.add(week_label)
            weekly[entry.task_text][week_label] += 1
        except ValueError:
            continue

    if not weekly:
        return

    sorted_weeks = sorted(all_weeks)

    fig = go.Figure()
    # Map each task to its domain colour for consistent chart colouring
    task_domains = {}
    for entry in entries:
        task_domains[entry.task_text] = entry.domain

    for task_text in sorted(weekly.keys()):
        domain = task_domains.get(task_text, "")
        colour = DOMAIN_COLOURS.get(domain, "#6B7280")
        counts = [weekly[task_text].get(w, 0) for w in sorted_weeks]
        fig.add_trace(
            go.Bar(
                name=task_text,
                x=sorted_weeks,
                y=counts,
                marker_color=colour,
                marker_line=dict(width=0),
            )
        )

    fig.update_layout(
        barmode="group",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=13, color="white"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.35,
            font=dict(size=11),
        ),
        margin=dict(t=20, l=40, r=20, b=80),
        height=380,
        xaxis=dict(
            title="Week",
            gridcolor="rgba(255,255,255,0.06)",
        ),
        yaxis=dict(
            title="Completions",
            gridcolor="rgba(255,255,255,0.06)",
            dtick=1,
        ),
    )
    st.plotly_chart(fig, width="stretch")


def render() -> None:
    """Render the full Habit Tracker page."""
    st.markdown(
        '<h2 style="margin-bottom:0;">📊 Habit Tracker</h2>',
        unsafe_allow_html=True,
    )
    st.caption("See your completion history and track habit consistency.")

    st.markdown("### Frequency by Week")
    _render_frequency_chart()

    st.markdown("---")
    st.markdown("### Completion Log")
    _render_text_log()

"""Domain detail page — deep dive into a single life domain.

Shows the full description, bullet points, and why-it-matters text,
plus filtered action items across all time horizons for that domain.
"""

from __future__ import annotations

import streamlit as st

from config import DOMAIN_COLOURS, HORIZON_ICONS, TIME_HORIZONS, compute_display_horizon, load_priorities
from models import ActionItem, Domain
from storage import load_actions


def _effective_horizon(item: ActionItem) -> str:
    """Return the display horizon for this item (cascaded if it has a deadline)."""
    dh = compute_display_horizon(item.deadline_date)
    return dh if dh else item.horizon


def _render_domain_card(domain: Domain) -> None:
    """Render a rich card for a single domain.

    Args:
        domain: The Domain object to display.
    """
    colour = DOMAIN_COLOURS.get(domain.name, "#6B7280")

    # Styled card with coloured left border, collapsible bullet points and why section
    st.markdown(
        f"""
        <div style="
            border-left: 4px solid {colour};
            padding: 1.2rem 1.5rem;
            background: rgba(255,255,255,0.03);
            border-radius: 0 8px 8px 0;
            margin-bottom: 1rem;
        ">
            <h3 style="margin:0 0 0.3rem 0; color:{colour};">
                {domain.rank}. {domain.name}
            </h3>
            <p style="opacity:0.6; font-size:0.85rem; margin:0 0 0.8rem 0;">
                {domain.structural_role}
            </p>
            <p style="margin:0 0 0.6rem 0;">{domain.description}</p>
            <details>
                <summary style="cursor:pointer; opacity:0.7;">
                    Key bullet points
                </summary>
                <ul style="margin-top:0.5rem;">
                    {"".join(f"<li>{b.strip()}</li>" for b in domain.bullets.split(";") if b.strip())}
                </ul>
            </details>
            <details>
                <summary style="cursor:pointer; opacity:0.7;">
                    Why it matters
                </summary>
                <p style="margin-top:0.5rem; font-style:italic;">{domain.why}</p>
            </details>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_domain_actions(domain_name: str) -> None:
    """Show action items for a single domain grouped by horizon.

    Args:
        domain_name: Name of the domain to filter by.
    """
    all_items = load_actions()
    domain_items = [i for i in all_items if i.domain == domain_name]

    if not domain_items:
        st.info("No action items for this domain yet. Add them from the Dashboard.")
        return

    # Group items by time horizon and display each non-empty group
    for horizon in TIME_HORIZONS:
        h_items = [i for i in domain_items if _effective_horizon(i) == horizon]
        if not h_items:
            continue
        icon = HORIZON_ICONS.get(horizon, "")
        st.markdown(f"**{icon} {horizon}**")
        for item in h_items:
            status = "✅" if item.done else "⬜"
            done_style = "opacity:0.5; text-decoration:line-through;" if item.done else ""
            st.markdown(
                f'<span style="{done_style}">{status} {item.text}</span>',
                unsafe_allow_html=True,
            )
        st.markdown("")


# ── Main render ────────────────────────────────────────────────────
def render() -> None:
    """Render the domain detail page."""
    domains = load_priorities()
    domain_names = [d.name for d in domains]

    st.markdown(
        '<h2 style="margin-bottom:0;">🔍 Domain Deep Dive</h2>',
        unsafe_allow_html=True,
    )

    # Domain selector dropdown
    selected = st.selectbox(
        "Choose a domain",
        domain_names,
        label_visibility="collapsed",
    )

    domain = next(d for d in domains if d.name == selected)
    _render_domain_card(domain)

    st.markdown("---")
    st.markdown(f"### Action items for *{selected}*")
    _render_domain_actions(selected)

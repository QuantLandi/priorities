"""Life Priorities Dashboard — entry point.

Launch with:  uv run streamlit run src/app.py
"""

from __future__ import annotations

import streamlit as st

# ── Page config (must be first Streamlit call) ─────────────────────
st.set_page_config(
    page_title="Life Priorities",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global styling ─────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    /* Base typography */
    html, body, p, h1, h2, h3, h4, h5, h6, li, td, th, label, input, textarea, select, button {
        font-family: 'Inter', sans-serif !important;
    }

    /* Dark-theme overrides */
    .stApp {
        background: linear-gradient(135deg, #0f0f1a 0%, #1a1a2e 50%, #16213e 100%);
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background: rgba(15, 15, 26, 0.95);
        border-right: 1px solid rgba(255,255,255,0.06);
    }

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 0.6rem 1.2rem;
    }

    /* Hide Streamlit chrome but keep sidebar controls intact */
    footer {display: none !important;}
    [data-testid="stToolbar"] {display: none !important;}
    [data-testid="stDecoration"] {display: none !important;}
    #MainMenu {display: none !important;}
    [data-testid="stStatusWidget"] {display: none !important;}
    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Smooth transitions */
    * { transition: opacity 0.2s ease, background 0.2s ease; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Sidebar toggle — JS via components.html (st.markdown strips scripts)
import streamlit.components.v1 as components
components.html("""
<script>
(function() {
    const STYLE_ID = 'custom-sidebar-toggle-style';
    const BTN_CLASS = 'custom-sidebar-toggle';
    const doc = parent.document;
    if (!doc.getElementById(STYLE_ID)) {
        const s = doc.createElement('style');
        s.id = STYLE_ID;
        s.textContent = `
            .${BTN_CLASS} {
                position: fixed;
                top: 0.6rem; left: 0.6rem;
                z-index: 999999;
                background: rgba(15,15,26,0.9);
                border: 1px solid rgba(255,255,255,0.12);
                border-radius: 8px;
                color: #FAFAFA;
                font-size: 1.2rem;
                width: 36px; height: 36px;
                cursor: pointer;
                display: flex;
                align-items: center;
                justify-content: center;
                transition: all 0.2s ease;
                backdrop-filter: blur(8px);
            }
            .${BTN_CLASS}:hover {
                background: rgba(255,255,255,0.1);
                transform: scale(1.05);
            }
        `;
        doc.head.appendChild(s);
    }
    function ensureToggle() {
        const sidebar = doc.querySelector(
            'section[data-testid="stSidebar"]'
        );
        const btn = doc.querySelector('.' + BTN_CLASS);
        const isCollapsed = !sidebar
            || sidebar.getAttribute('aria-expanded') === 'false'
            || sidebar.offsetWidth < 10;
        if (isCollapsed && !btn) {
            const b = doc.createElement('button');
            b.className = BTN_CLASS;
            b.innerHTML = '&#9776;';
            b.title = 'Show sidebar';
            b.onclick = function() {
                try {
                    const ls = parent.window.localStorage;
                    for (let i = ls.length - 1; i >= 0; i--) {
                        const key = ls.key(i);
                        if (key && (
                            key.includes('sidebar')
                            || key.includes('Sidebar')
                            || key.includes('collapsed')
                        )) { ls.removeItem(key); }
                    }
                } catch(e) {}
                parent.window.location.reload();
            };
            doc.body.appendChild(b);
        } else if (!isCollapsed && btn) {
            btn.remove();
        }
    }
    setInterval(ensureToggle, 500);
    ensureToggle();
})();
</script>
""", height=0)


# ── Sidebar ────────────────────────────────────────────────────────
from config import DOMAIN_COLOURS, PROJECT_ROOT, load_priorities  # noqa: E402

domains = load_priorities()

with st.sidebar:
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()
    if st.button("🚀 Open in Cursor", use_container_width=True):
        import subprocess
        subprocess.Popen(f'cursor "{PROJECT_ROOT}"', shell=True)

    st.markdown("# 🧭 Life Priorities")
    st.markdown("Navigate your domains and actions across time horizons.")
    st.markdown("---")

    # Domain legend
    status_path = PROJECT_ROOT / "vault" / "_data" / "backup_status.json"
    if status_path.exists():
        import json
        status = json.loads(status_path.read_text(encoding="utf-8-sig"))
        swiss = status.get("swiss") or {}
        st.caption(f"Swiss Backup: {swiss.get('state', 'unknown')}")
    else:
        st.caption("Swiss Backup: no status yet")

    st.markdown("### Domains")
    for d in domains:
        colour = DOMAIN_COLOURS.get(d.name, "#6B7280")
        st.markdown(
            f'<div style="display:flex; align-items:center; gap:0.5rem; '
            f'margin-bottom:0.4rem;">'
            f'<span style="display:inline-block; width:12px; height:12px; '
            f'border-radius:50%; background:{colour};"></span>'
            f'<span style="font-size:0.9rem;">{d.name}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )

# ── Page routing ───────────────────────────────────────────────────
from pages.dashboard import render
render()

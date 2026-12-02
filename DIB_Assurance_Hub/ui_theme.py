"""
Enterprise UI Theme & Reusable Visual Components for DIB Assurance Hub.
Creative Concept: "SOVEREIGN SAPPHIRE & ICE PORCELAIN"
Palette:
  - Ice Porcelain Canvas:  #F5F7FA
  - Midnight Sapphire:     #0B1528
  - Cool Platinum:         #9EB0CB
  - Royal Sapphire:        #4A7BD0
  - Deep Ink:              #161B26
  - Porcelain Surfaces:    #FFFFFF
  - Hairline Borders:      #E2E7F0
"""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any

import streamlit as st

PALETTE = {
    "ivory": "#F5F7FA",
    "forest": "#0B1528",
    "forest_soft": "#13223D",
    "sage": "#9EB0CB",
    "champagne": "#4A7BD0",
    "charcoal": "#161B26",
    "muted": "#5A6578",
    "white": "#FFFFFF",
    "border": "#E2E7F0",
    "danger": "#8C2323",
    "warning": "#A86D1A",
    "success": "#1F6E4A",
}


def apply_enterprise_theme() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Playfair+Display:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        html, body, .stApp {
            background-color: #F5F7FA !important;
            color: #161B26 !important;
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }

        /* Midnight Sapphire Sidebar */
        [data-testid="stSidebar"] {
            background-color: #0B1528 !important;
            border-right: 1px solid #070E1C;
        }
        [data-testid="stSidebar"] > div:first-child {
            background-color: #0B1528 !important;
        }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] div {
            color: #E6EDF7;
        }
        [data-testid="stSidebar"] hr {
            border-color: rgba(122, 164, 242, 0.22) !important;
        }
        [data-testid="stSidebar"] .stButton > button {
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #F5F7FA !important;
            border: 1px solid rgba(122, 164, 242, 0.35) !important;
            border-radius: 6px !important;
            font-size: 0.82rem !important;
            font-weight: 500 !important;
        }
        [data-testid="stSidebar"] .stButton > button:hover {
            background-color: rgba(122, 164, 242, 0.18) !important;
            border-color: #7AA4F2 !important;
        }

        /* Content Surfaces & Inputs */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E7F0 !important;
            border-radius: 8px !important;
            box-shadow: 0 1px 2px rgba(41, 45, 43, 0.04);
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.25rem;
            border-bottom: 1px solid #E2E7F0;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: transparent;
            color: #5A6578;
            font-weight: 500;
            border-radius: 6px 6px 0 0;
            padding: 0.5rem 0.9rem;
        }
        .stTabs [aria-selected="true"] {
            color: #0B1528 !important;
            border-bottom: 2px solid #4A7BD0 !important;
            font-weight: 600;
        }

        /* Primary buttons */
        .stButton > button[kind="primary"] {
            background-color: #0B1528 !important;
            color: #FFFFFF !important;
            border: 1px solid #0B1528 !important;
            border-radius: 6px !important;
            font-weight: 600 !important;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #13223D !important;
        }

        /* Workspace Header & Brand */
        .dib-topbar {
            background: #FFFFFF;
            border: 1px solid #E2E7F0;
            border-top: 2px solid #1F4B99;
            border-radius: 8px;
            padding: 0.95rem 1.25rem;
            margin-bottom: 0.85rem;
            box-shadow: 0 1px 3px rgba(11, 21, 40, 0.04);
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.75rem;
        }
        .dib-breadcrumb {
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #687385;
            margin-bottom: 0.15rem;
        }
        .dib-page-title {
            font-family: 'Playfair Display', Georgia, serif;
            font-size: 1.35rem;
            font-weight: 600;
            color: #0B1528;
            margin: 0;
            line-height: 1.25;
        }
        .dib-topbar-right {
            text-align: right;
            font-size: 0.78rem;
            color: #5A6578;
            font-variant-numeric: tabular-nums;
        }
        .dib-disclaimer {
            background: #FFFFFF;
            border: 1px solid #E2E7F0;
            border-top: 2px solid #4A7BD0;
            color: #3D4656;
            padding: 0.55rem 0.9rem;
            border-radius: 6px;
            font-size: 0.78rem;
            margin-bottom: 0.85rem;
        }

        /* KPI Cards — clean hairline, zero heavy side bars */
        .dib-kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E7F0;
            border-radius: 8px;
            padding: 0.9rem 1rem;
            box-shadow: 0 1px 2px rgba(41, 45, 43, 0.04);
            margin-bottom: 0.5rem;
        }
        .dib-kpi-label {
            font-size: 0.71rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #5A6578;
            margin-bottom: 0.25rem;
        }
        .dib-kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #0B1528;
            line-height: 1.15;
            font-variant-numeric: tabular-nums;
        }
        .dib-kpi-sub {
            font-size: 0.75rem;
            color: #5A6578;
            margin-top: 0.25rem;
            font-variant-numeric: tabular-nums;
        }

        /* Document Reading Card */
        .dib-doc-preview {
            background: #FFFFFF;
            border: 1px solid #E2E7F0;
            border-top: 2px solid #0B1528;
            border-radius: 8px;
            padding: 1.15rem 1.35rem;
            margin: 0.6rem 0;
            box-shadow: 0 1px 3px rgba(41, 45, 43, 0.04);
        }
        .dib-doc-meta {
            display: flex;
            flex-wrap: wrap;
            gap: 1.1rem;
            padding: 0.65rem 0.9rem;
            background: #F5F7FA;
            border: 1px solid #E2E7F0;
            border-radius: 6px;
            margin: 0.65rem 0 0.9rem 0;
            font-size: 0.82rem;
            color: #161B26;
            font-variant-numeric: tabular-nums;
        }
        .dib-mono {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.8rem;
        }
        .dib-status-text {
            font-size: 0.76rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            text-transform: uppercase;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def apply_light_chart_style(fig: Any, height: int = 310) -> Any:
    """Enforce crisp light-mode financial styling on all Plotly figures."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#161B26", "size": 12},
        height=height,
        margin={"t": 28, "b": 24, "l": 24, "r": 20},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.22, "xanchor": "center", "x": 0.5},
    )
    fig.update_xaxes(showgrid=False, linecolor="#E2E7F0", tickfont={"color": "#5A6578"})
    fig.update_yaxes(gridcolor="#EDF1F7", linecolor="#E2E7F0", tickfont={"color": "#5A6578"})
    return fig


def render_workspace_header(
    module_title: str,
    breadcrumb: str,
    user: dict[str, Any] | None = None,
    show_disclaimer: bool = False,
) -> None:
    today_str = datetime.now().strftime("%d %b %Y")
    st.markdown(
        f"""
        <div class="dib-topbar">
            <div>
                <div class="dib-breadcrumb">{html.escape(breadcrumb)}</div>
                <h1 class="dib-page-title">{html.escape(module_title)}</h1>
            </div>
            <div class="dib-topbar-right">
                <div style="font-weight:600;color:#0B1528;">{html.escape(today_str)}</div>
                <div style="margin-top:2px;">DIB Money Transfers</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: object, subtitle: str = "", accent_color: str = "#0B1528") -> None:
    st.markdown(
        f"""
        <div class="dib-kpi-card" style="border-top: 2px solid {html.escape(accent_color)};">
            <div class="dib-kpi-label">{html.escape(str(label))}</div>
            <div class="dib-kpi-value">{html.escape(str(value))}</div>
            <div class="dib-kpi-sub">{html.escape(str(subtitle))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_text_html(status: str) -> str:
    s = (status or "").strip()
    color_map = {
        "Published": "#1F6E4A",
        "Approved": "#0B1528",
        "Active": "#1F6E4A",
        "Completed": "#1F6E4A",
        "Closed": "#1F6E4A",
        "Resolved": "#1F6E4A",
        "PASS": "#1F6E4A",
        "Under Review": "#A86D1A",
        "Pending": "#A86D1A",
        "In Progress": "#A86D1A",
        "In Remediation": "#A86D1A",
        "Due Soon": "#A86D1A",
        "Mitigating": "#A86D1A",
        "Draft": "#5A6578",
        "Archived": "#687385",
        "Open": "#8C2323",
        "FAIL": "#8C2323",
        "Overdue": "#8C2323",
        "Expired": "#8C2323",
    }
    fg = color_map.get(s, "#161B26")
    return f'<span class="dib-status-text" style="color:{fg};">&#9679; {html.escape(s)}</span>'


def render_policy_document(pol: dict) -> None:
    """Render a refined Policy preview/reading card with full date visibility."""
    st.markdown(
        f"""
        <div class="dib-doc-preview">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;">
                <h3 style="margin:0;color:#0B1528;font-size:1.1rem;">{html.escape(str(pol.get('policy_code') or 'NEW'))} &mdash; {html.escape(str(pol.get('title', '')))}</h3>
                {status_text_html(str(pol.get('status', 'Draft')))}
            </div>
            <div class="dib-doc-meta">
                <div><strong>Version:</strong> {html.escape(str(pol.get('version_number') or '1.0'))}</div>
                <div><strong>Effective:</strong> {html.escape(str(pol.get('effective_date') or 'Not set'))}</div>
                <div><strong>Last Review:</strong> {html.escape(str(pol.get('last_review_date') or 'Not recorded'))}</div>
                <div><strong>Next Review:</strong> {html.escape(str(pol.get('next_review_date') or pol.get('review_date') or 'Not scheduled'))}</div>
                <div><strong>Expiry:</strong> {html.escape(str(pol.get('expiry_date') or 'No expiry'))}</div>
                <div><strong>Department:</strong> {html.escape(str(pol.get('responsible_department') or 'IT Security'))}</div>
                <div><strong>Owner:</strong> {html.escape(str(pol.get('policy_owner') or 'TBD'))}</div>
                <div><strong>Mandatory Ack:</strong> {'Yes' if pol.get('mandatory_acknowledgment') else 'No'}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.markdown("**Description**")
        st.write(pol.get("description") or "—")
        st.markdown("**Purpose**")
        st.write(pol.get("purpose") or "—")
        st.markdown("**Scope**")
        st.write(pol.get("scope") or "—")
        st.markdown("**Policy Statements**")
        st.write(pol.get("policy_statements") or "—")
        st.markdown("**Responsibilities**")
        st.write(pol.get("responsibilities") or "—")
        st.markdown("**Enforcement & Compliance**")
        st.write(pol.get("enforcement") or "—")


def render_control_document(ctrl: dict) -> None:
    """Render a refined Control preview card with testing/review dates."""
    st.markdown(
        f"""
        <div class="dib-doc-preview">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;">
                <h3 style="margin:0;color:#0B1528;font-size:1.1rem;">{html.escape(str(ctrl.get('control_code', '')))} &mdash; {html.escape(str(ctrl.get('title', '')))}</h3>
                {status_text_html(str(ctrl.get('status', 'Draft')))}
            </div>
            <div class="dib-doc-meta">
                <div><strong>Version:</strong> {html.escape(str(ctrl.get('version_number') or '1.0'))}</div>
                <div><strong>NIST CSF:</strong> {html.escape(str(ctrl.get('nist_function') or 'Protect'))}</div>
                <div><strong>CIS:</strong> {html.escape(str(ctrl.get('cis_mapping') or 'N/A'))}</div>
                <div><strong>Implementation:</strong> {html.escape(str(ctrl.get('implementation_date') or 'Not set'))}</div>
                <div><strong>Last Tested:</strong> {html.escape(str(ctrl.get('last_tested_date') or 'Not recorded'))}</div>
                <div><strong>Next Test:</strong> {html.escape(str(ctrl.get('next_testing_date') or 'Not scheduled'))}</div>
                <div><strong>Review Due:</strong> {html.escape(str(ctrl.get('review_due_date') or 'Not scheduled'))}</div>
                <div><strong>Owner:</strong> {html.escape(str(ctrl.get('control_owner') or 'IT Security'))}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.markdown("**Description**")
        st.write(ctrl.get("description") or "—")
        st.markdown("**Control Objective**")
        st.write(ctrl.get("control_objective") or "—")
        st.markdown("**Risk Addressed**")
        st.write(ctrl.get("risk_addressed") or "—")
        st.markdown("**Implementation Steps**")
        st.write(ctrl.get("implementation_steps") or "—")
        st.markdown("**Required Evidence**")
        st.write(ctrl.get("required_evidence") or "—")

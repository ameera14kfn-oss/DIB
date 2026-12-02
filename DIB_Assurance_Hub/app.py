"""
DIB Assurance Hub — Enterprise Information Assurance & Governance Platform
Creative Concept: "THE MODERN FINANCIAL INTELLIGENCE WORKSPACE"
Case Study: Dubai Islamic Bank (DIB) – Money Transfers Service (CYBR201 Simulated Academic Project)
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import plotly.express as px
import streamlit as st

import assurance
import auth
import governance
from db import get_db_path, query_all, query_one
from migrate_db import create_timestamped_backup, inspect_database_state, run_migrations
from ui_theme import (
    PALETTE,
    apply_enterprise_theme,
    apply_light_chart_style,
    render_control_document,
    render_kpi_card,
    render_policy_document,
    render_workspace_header,
)

st.set_page_config(
    page_title="DIB Assurance Hub | Financial Intelligence GRC",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_enterprise_theme()


def _parse_date(val: Any) -> Optional[date]:
    if not val:
        return None
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _date_str(val: Optional[date]) -> Optional[str]:
    return val.isoformat() if val else None


def _opt_index(options: list[Any], target: Any, default: int = 0) -> int:
    try:
        return options.index(target)
    except ValueError:
        return default


# -------------------------------------------------------------------
# Safe Startup Migration (runs once per session, idempotent & backed up)
# -------------------------------------------------------------------
def ensure_migrated() -> dict:
    if "migration_report" not in st.session_state:
        report = run_migrations(seed_baseline=True, create_backup=True)
        st.session_state["migration_report"] = report
    return st.session_state["migration_report"]


try:
    migration_report = ensure_migrated()
except Exception as exc:
    st.error(f"Database migration failed safely (transaction rolled back): {exc}")
    st.stop()


# -------------------------------------------------------------------
# Session State Initialization
# -------------------------------------------------------------------
for key, default in [
    ("auth_user_id", None),
    ("pending_ack_user_id", None),
    ("policy_preview_draft", None),
    ("control_preview_draft", None),
    ("nav_group", "Command"),
    ("nav_page", "Executive Dashboard"),
]:
    if key not in st.session_state:
        st.session_state[key] = default


def get_current_user() -> Optional[dict[str, Any]]:
    uid = st.session_state.get("auth_user_id")
    if not uid:
        return None
    user = auth.get_user_by_id(int(uid))
    if not user or int(user["is_active"]) != 1 or user["registration_status"] != "Active":
        st.session_state["auth_user_id"] = None
        return None
    return user


# -------------------------------------------------------------------
# Mandatory Policy Acknowledgment Gate (Registration & Policy Updates)
# -------------------------------------------------------------------
def render_mandatory_acknowledgment_gate(user_id: int, is_registration: bool = True) -> None:
    user = auth.get_user_by_id(user_id)
    if not user:
        st.session_state["pending_ack_user_id"] = None
        st.session_state["auth_user_id"] = None
        st.rerun()
        return

    render_workspace_header(
        "Mandatory Policy Acknowledgment Gate",
        "DIB Assurance Hub / Compliance Gate",
        user=user,
        show_disclaimer=True,
    )

    pending = auth.get_pending_mandatory_policies(user_id)
    if not pending:
        st.success("All mandatory policies have been acknowledged.")
        st.session_state["pending_ack_user_id"] = None
        if user["registration_status"] == "Active" and int(user["is_active"]) == 1:
            st.session_state["auth_user_id"] = user["id"]
        st.rerun()
        return

    st.warning(
        f"You must open, review, and formally acknowledge all {len(pending)} mandatory organizational policy "
        "document(s) below before account access is enabled."
    )
    st.info(
        f"**Account:** {user['full_name']} (`{user['username']}`) · "
        f"**Status:** {user['registration_status']} · "
        f"**Pending:** {len(pending)}"
    )

    for pol in pending:
        pol_code = pol.get("policy_code") or f"POL-{pol['id']:03d}"
        with st.expander(
            f"{pol_code} — {pol['title']} (v{pol.get('version_number') or '1.0'} | Effective {pol.get('effective_date') or 'N/A'})",
            expanded=True,
        ):
            render_policy_document(pol)
            st.markdown("---")
            st.caption("By confirming below, you record a binding audit-logged acknowledgment of this policy version.")
            if st.button(
                f"Formally Acknowledge: {pol['title']} (v{pol.get('version_number') or '1.0'})",
                key=f"ack_btn_{user_id}_{pol['id']}_{pol.get('version_number')}",
                type="primary",
            ):
                try:
                    res = auth.acknowledge_policy(
                        user_id=user_id,
                        policy_id=pol["id"],
                        context="Registration" if is_registration else "Policy Update",
                    )
                    if res["registration_completed"] or res["remaining_mandatory_count"] == 0:
                        st.session_state["pending_ack_user_id"] = None
                        st.session_state["auth_user_id"] = user_id
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    if st.button("Cancel & Return to Sign In"):
        st.session_state["pending_ack_user_id"] = None
        st.session_state["auth_user_id"] = None
        st.rerun()


# -------------------------------------------------------------------
# Direct Workspace Entry (No Login Gate)
# -------------------------------------------------------------------
current_user = get_current_user()
if current_user is None:
    current_user = auth.ensure_workspace_user()
    st.session_state["auth_user_id"] = current_user["id"]
    st.session_state["pending_ack_user_id"] = None



# -------------------------------------------------------------------
# Deep Forest Green Sidebar Navigation (Grouped)
# -------------------------------------------------------------------
role = current_user["role_name"]
st.sidebar.markdown(
    """
    <div style="padding:0.25rem 0 0.75rem 0;border-bottom:1px solid rgba(198,173,120,0.25);margin-bottom:0.75rem;">
        <div style="font-size:1.05rem;font-weight:700;color:#F5F7FA;letter-spacing:-0.01em;">DIB Assurance Hub</div>
        <div style="font-size:0.72rem;color:#4A7BD0;letter-spacing:0.06em;text-transform:uppercase;margin-top:2px;">Financial Intelligence GRC</div>
    </div>
    """,
    unsafe_allow_html=True,
)

search_query = st.sidebar.text_input("Search Workspace", placeholder="Code, asset, policy, risk...")

if role == "Employee":
    NAV_GROUPS: dict[str, list[str]] = {
        "Command": ["Executive Dashboard"],
    }
else:
    NAV_GROUPS = {
        "Command": ["Executive Dashboard"],
        "Governance": [
            "Organization & Departments",
            "Assets & Systems",
            "Policies & Governance",
            "Security Controls",
            "Approvals & Changes",
        ],
        "Assurance & Risk": [
            "Evidence Repository",
            "Assessments",
            "Risk Register",
            "Findings & Remediation",
            "Corrective Actions",
            "Retesting",
            "Monitoring & Incidents",
        ],
        "Intelligence & Admin": [
            "Record Management",
            "Assurance Reports",
            "Audit Trail",
        ],
    }
    if role == "Administrator":
        NAV_GROUPS["Intelligence & Admin"].append("User & Governance Admin")

group_names = list(NAV_GROUPS.keys())
sel_group = st.sidebar.selectbox(
    "Workspace Section",
    group_names,
    index=_opt_index(group_names, st.session_state.get("nav_group"), 0),
)
st.session_state["nav_group"] = sel_group
group_pages = NAV_GROUPS[sel_group]
page = st.sidebar.radio(
    "Module",
    group_pages,
    index=_opt_index(group_pages, st.session_state.get("nav_page"), 0),
)
st.session_state["nav_page"] = page

st.sidebar.divider()
st.sidebar.markdown(
    """
    <div style="font-size:0.78rem;line-height:1.45;color:#9EB0CB;margin-bottom:0.5rem;">
        DIB &middot; Money Transfers
    </div>
    """,
    unsafe_allow_html=True,
)


# Global Search Results Panel when user types in sidebar search
if search_query and search_query.strip() and role != "Employee":
    q_like = f"%{search_query.strip()}%"
    with st.expander(f"Workspace Search Results for '{search_query.strip()}'", expanded=True):
        hits = []
        for label, sql in [
            ("Assets", "SELECT id, name AS title, classification || ' / ' || criticality AS meta FROM assets WHERE name LIKE ? OR owner LIKE ? LIMIT 5"),
            ("Policies", "SELECT id, COALESCE(policy_code,'') || ' ' || title AS title, status AS meta FROM policies WHERE title LIKE ? OR COALESCE(policy_code,'') LIKE ? LIMIT 5"),
            ("Controls", "SELECT id, control_code || ' ' || title AS title, nist_function || ' / ' || status AS meta FROM controls WHERE title LIKE ? OR control_code LIKE ? LIMIT 5"),
            ("Risks", "SELECT id, COALESCE(risk_code,'') || ' ' || title AS title, risk_level || ' / ' || status AS meta FROM risks WHERE title LIKE ? OR COALESCE(risk_code,'') LIKE ? LIMIT 5"),
            ("Findings", "SELECT id, COALESCE(finding_code,'') || ' ' || title AS title, risk_level || ' / ' || status AS meta FROM findings WHERE title LIKE ? OR COALESCE(finding_code,'') LIKE ? LIMIT 5"),
            ("Incidents", "SELECT id, incident_code || ' ' || title AS title, severity || ' / ' || status AS meta FROM incidents WHERE title LIKE ? OR incident_code LIKE ? LIMIT 5"),
        ]:
            for r in query_all(sql, (q_like, q_like)):
                hits.append({"Module": label, "ID": r["id"], "Record": r["title"], "Status / Meta": r["meta"]})
        if hits:
            st.dataframe(pd.DataFrame(hits), use_container_width=True, hide_index=True)
        else:
            st.caption("No matching records found.")


# -------------------------------------------------------------------
# Helper: Reusable Edit / Create Widgets for All 12 Entities
# -------------------------------------------------------------------
def _render_entity_editor(entity_type: str, mode: str, existing: Optional[dict[str, Any]] = None) -> None:
    """Unified Add/Edit form engine supporting all 12 database record types."""
    rec = existing or {}
    key_prefix = f"editor_{entity_type}_{mode}_{rec.get('id', 'new')}"

    if entity_type == "Organizations":
        with st.form(key_prefix):
            name = st.text_input("Organization Name *", value=rec.get("name") or "")
            industry = st.text_input("Industry", value=rec.get("industry") or "")
            country = st.text_input("Country", value=rec.get("country") or "")
            desc = st.text_area("Description", value=rec.get("description") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Create Organization", type="primary"):
                try:
                    if mode == "edit":
                        assurance.update_organization(current_user, int(rec["id"]), name, desc, industry, country)
                        st.success("Organization updated.")
                    else:
                        assurance.add_organization(current_user, name, desc, industry, country)
                        st.success("Organization added.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Departments":
        orgs = query_all("SELECT id, name FROM organizations ORDER BY id")
        if not orgs:
            st.warning("Create an Organization first.")
            return
        org_names = [o["name"] for o in orgs]
        cur_org = next((o["name"] for o in orgs if o["id"] == rec.get("organization_id")), org_names[0])
        with st.form(key_prefix):
            name = st.text_input("Department Name *", value=rec.get("name") or "")
            org_sel = st.selectbox("Organization *", org_names, index=_opt_index(org_names, cur_org))
            head = st.text_input("Head of Department", value=rec.get("head_of_department") or "")
            desc = st.text_area("Description", value=rec.get("description") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Create Department", type="primary"):
                try:
                    oid = next(o["id"] for o in orgs if o["name"] == org_sel)
                    if mode == "edit":
                        assurance.update_department(current_user, int(rec["id"]), name, oid, head, desc)
                        st.success("Department updated.")
                    else:
                        assurance.add_department(current_user, name, oid, head, desc)
                        st.success("Department added.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Assets":
        depts = query_all("SELECT id, name FROM departments ORDER BY id")
        if not depts:
            st.warning("Create a Department first.")
            return
        dept_names = [d["name"] for d in depts]
        cur_dept = next((d["name"] for d in depts if d["id"] == rec.get("department_id")), dept_names[0])
        cls_opts = ["Public", "Internal", "Confidential", "Restricted"]
        crit_opts = ["Low", "Medium", "High", "Critical"]
        with st.form(key_prefix):
            c1, c2 = st.columns(2)
            with c1:
                name = st.text_input("Asset Name *", value=rec.get("name") or "")
                dept_sel = st.selectbox("Department *", dept_names, index=_opt_index(dept_names, cur_dept))
                owner = st.text_input("Asset Owner *", value=rec.get("owner") or "")
            with c2:
                cls_sel = st.selectbox("Classification", cls_opts, index=_opt_index(cls_opts, rec.get("classification") or "Confidential"))
                crit_sel = st.selectbox("Criticality", crit_opts, index=_opt_index(crit_opts, rec.get("criticality") or "High"))
                acq_d = st.date_input("Acquisition Date", value=_parse_date(rec.get("acquisition_date")))
            d1, d2 = st.columns(2)
            with d1:
                last_rev = st.date_input("Last Review Date", value=_parse_date(rec.get("last_review_date")))
            with d2:
                next_rev = st.date_input("Next Review Date", value=_parse_date(rec.get("next_review_date")))
            desc = st.text_area("Description", value=rec.get("description") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Register Asset", type="primary"):
                try:
                    did = next(d["id"] for d in depts if d["name"] == dept_sel)
                    if mode == "edit":
                        assurance.update_asset(
                            current_user, int(rec["id"]), name, did, owner, cls_sel, crit_sel, desc,
                            _date_str(acq_d), _date_str(last_rev), _date_str(next_rev),
                        )
                        st.success("Asset updated.")
                    else:
                        assurance.add_asset(
                            current_user, name, did, owner, cls_sel, crit_sel, desc,
                            _date_str(acq_d), _date_str(last_rev), _date_str(next_rev),
                        )
                        st.success("Asset registered.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Policies":
        with st.form(key_prefix):
            c1, c2, c3 = st.columns(3)
            with c1:
                p_code = st.text_input("Policy Code", value=rec.get("policy_code") or "", disabled=(mode == "edit"))
                title = st.text_input("Policy Title *", value=rec.get("title") or "")
                version = st.text_input("Version Number", value=rec.get("version_number") or "1.0")
            with c2:
                dept = st.text_input("Responsible Department", value=rec.get("responsible_department") or "IT Security")
                owner = st.text_input("Policy Owner", value=rec.get("policy_owner") or "IT Security")
                mand = st.checkbox("Mandatory Acknowledgment", value=bool(rec.get("mandatory_acknowledgment", 1)))
            with c3:
                eff_d = st.date_input("Effective Date", value=_parse_date(rec.get("effective_date")) or date.today())
                last_r = st.date_input("Last Review Date", value=_parse_date(rec.get("last_review_date")))
                next_r = st.date_input("Next Review Date", value=_parse_date(rec.get("next_review_date") or rec.get("review_date")))
                exp_d = st.date_input("Expiry Date", value=_parse_date(rec.get("expiry_date")))
            desc = st.text_area("Description", value=rec.get("description") or "")
            purpose = st.text_area("Purpose", value=rec.get("purpose") or "")
            scope = st.text_area("Scope", value=rec.get("scope") or "")
            stmts = st.text_area("Policy Statements", value=rec.get("policy_statements") or "")
            resp = st.text_area("Responsibilities", value=rec.get("responsibilities") or "")
            enf = st.text_area("Enforcement", value=rec.get("enforcement") or "")
            if mode == "edit":
                st_opts = governance.WORKFLOW_STATUSES
                status_sel = st.selectbox("Status", st_opts, index=_opt_index(st_opts, rec.get("status") or "Draft"))
                chg = st.text_input("Change Summary *", value="Administrative record update")
            else:
                submit_rev = st.checkbox("Submit for Security Manager / Admin Approval upon creation")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Create Policy", type="primary"):
                try:
                    payload = {
                        "policy_code": p_code,
                        "title": title,
                        "version_number": version,
                        "responsible_department": dept,
                        "policy_owner": owner,
                        "mandatory_acknowledgment": mand,
                        "effective_date": _date_str(eff_d),
                        "last_review_date": _date_str(last_r),
                        "next_review_date": _date_str(next_r),
                        "expiry_date": _date_str(exp_d),
                        "description": desc,
                        "purpose": purpose,
                        "scope": scope,
                        "policy_statements": stmts,
                        "responsibilities": resp,
                        "enforcement": enf,
                    }
                    if mode == "edit":
                        payload["status"] = status_sel
                        governance.edit_policy(current_user, int(rec["id"]), payload, chg, preserve_status=True)
                        st.success("Policy updated.")
                    else:
                        governance.create_policy(current_user, payload, submit_for_approval=submit_rev)
                        st.success("Policy created.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Controls":
        pols = query_all("SELECT id, policy_code, title FROM policies ORDER BY id")
        pol_labels = ["None"] + [f"{p['policy_code'] or p['id']} - {p['title']}" for p in pols]
        cur_pol = next((f"{p['policy_code'] or p['id']} - {p['title']}" for p in pols if p["id"] == rec.get("policy_id")), "None")
        nist_opts = governance.NIST_CSF_FUNCTIONS
        with st.form(key_prefix):
            c1, c2, c3 = st.columns(3)
            with c1:
                c_code = st.text_input("Control Code *", value=rec.get("control_code") or "", disabled=(mode == "edit"))
                title = st.text_input("Control Title *", value=rec.get("title") or "")
                nist = st.selectbox("NIST CSF 2.0 Function", nist_opts, index=_opt_index(nist_opts, str(rec.get("nist_function") or "Protect").title()))
            with c2:
                cis = st.text_input("CIS Mapping", value=rec.get("cis_mapping") or "")
                pol_sel = st.selectbox("Linked Policy", pol_labels, index=_opt_index(pol_labels, cur_pol))
                owner = st.text_input("Control Owner", value=rec.get("control_owner") or "IT Security")
            with c3:
                imp_d = st.date_input("Implementation Date", value=_parse_date(rec.get("implementation_date")))
                lt_d = st.date_input("Last Tested Date", value=_parse_date(rec.get("last_tested_date")))
                nt_d = st.date_input("Next Testing Date", value=_parse_date(rec.get("next_testing_date")))
                rd_d = st.date_input("Review Due Date", value=_parse_date(rec.get("review_due_date")))
            dept = st.text_input("Responsible Department", value=rec.get("responsible_department") or "IT Security")
            desc = st.text_area("Description", value=rec.get("description") or "")
            obj = st.text_area("Control Objective", value=rec.get("control_objective") or "")
            risk_a = st.text_area("Risk Addressed", value=rec.get("risk_addressed") or "")
            steps = st.text_area("Implementation Steps", value=rec.get("implementation_steps") or "")
            req_ev = st.text_area("Required Evidence", value=rec.get("required_evidence") or "")
            if mode == "edit":
                st_opts = governance.WORKFLOW_STATUSES
                status_sel = st.selectbox("Status", st_opts, index=_opt_index(st_opts, rec.get("status") or "Draft"))
                ver = st.text_input("Version Number", value=rec.get("version_number") or "1.0")
                chg = st.text_input("Change Summary *", value="Administrative control update")
            else:
                submit_rev = st.checkbox("Submit for Approval upon creation")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Create Control", type="primary"):
                try:
                    pid = None if pol_sel == "None" else pols[pol_labels.index(pol_sel) - 1]["id"]
                    payload = {
                        "control_code": c_code,
                        "title": title,
                        "nist_function": nist,
                        "cis_mapping": cis,
                        "policy_id": pid,
                        "control_owner": owner,
                        "responsible_department": dept,
                        "implementation_date": _date_str(imp_d),
                        "last_tested_date": _date_str(lt_d),
                        "next_testing_date": _date_str(nt_d),
                        "review_due_date": _date_str(rd_d),
                        "description": desc,
                        "control_objective": obj,
                        "risk_addressed": risk_a,
                        "implementation_steps": steps,
                        "required_evidence": req_ev,
                    }
                    if mode == "edit":
                        payload["status"] = status_sel
                        payload["version_number"] = ver
                        governance.edit_control(current_user, int(rec["id"]), payload, chg, preserve_status=True)
                        st.success("Control updated.")
                    else:
                        governance.create_control(current_user, payload, submit_for_approval=submit_rev)
                        st.success("Control created.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Evidence":
        assets = query_all("SELECT id, name FROM assets ORDER BY name")
        ctrls = query_all("SELECT id, control_code, title FROM controls ORDER BY control_code")
        asset_opts = ["None"] + [a["name"] for a in assets]
        ctrl_opts = ["None"] + [f"{c['control_code']} - {c['title']}" for c in ctrls]
        if mode == "create":
            with st.form(key_prefix):
                up = st.file_uploader("Upload Evidence File (.csv, .txt, .json, .log)", type=["csv", "txt", "json", "log"])
                a_sel = st.selectbox("Related Asset", asset_opts)
                c_sel = st.selectbox("Related Control", ctrl_opts)
                col_d = st.date_input("Collection Date", value=date.today())
                desc = st.text_area("Description")
                if st.form_submit_button("Upload & Compute SHA-256", type="primary"):
                    try:
                        if not up:
                            raise ValueError("Select a file to upload.")
                        aid = None if a_sel == "None" else assets[asset_opts.index(a_sel) - 1]["id"]
                        cid = None if c_sel == "None" else ctrls[ctrl_opts.index(c_sel) - 1]["id"]
                        assurance.upload_evidence(
                            current_user, up.name, up.getvalue(), asset_id=aid, control_id=cid,
                            collection_date=_date_str(col_d), description=desc,
                        )
                        st.success("Evidence uploaded and SHA-256 hashed.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
        else:
            cur_a = next((a["name"] for a in assets if a["id"] == rec.get("asset_id")), "None")
            cur_c = next((f"{c['control_code']} - {c['title']}" for c in ctrls if c["id"] == rec.get("control_id")), "None")
            with st.form(key_prefix):
                st.caption(f"File: `{rec.get('filename')}` | SHA-256: `{str(rec.get('sha256_hash') or '')[:16]}...` (immutable)")
                ev_code = st.text_input("Evidence Code", value=rec.get("evidence_code") or "")
                a_sel = st.selectbox("Related Asset", asset_opts, index=_opt_index(asset_opts, cur_a))
                c_sel = st.selectbox("Related Control", ctrl_opts, index=_opt_index(ctrl_opts, cur_c))
                c1, c2, c3 = st.columns(3)
                with c1:
                    col_d = st.date_input("Collection Date", value=_parse_date(rec.get("collection_date")))
                with c2:
                    lr_d = st.date_input("Last Review Date", value=_parse_date(rec.get("last_review_date")))
                with c3:
                    nr_d = st.date_input("Next Review Date", value=_parse_date(rec.get("next_review_date")))
                desc = st.text_area("Description", value=rec.get("description") or "")
                if st.form_submit_button("Save Changes", type="primary"):
                    try:
                        aid = None if a_sel == "None" else assets[asset_opts.index(a_sel) - 1]["id"]
                        cid = None if c_sel == "None" else ctrls[ctrl_opts.index(c_sel) - 1]["id"]
                        assurance.update_evidence_metadata(
                            current_user, int(rec["id"]), ev_code, aid, cid,
                            _date_str(col_d), desc, _date_str(lr_d), _date_str(nr_d),
                        )
                        st.success("Evidence metadata updated.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    elif entity_type == "Assessments":
        ctrls = query_all("SELECT id, control_code, title FROM controls ORDER BY control_code")
        evs = query_all("SELECT id, filename FROM evidence ORDER BY id DESC")
        if not ctrls or not evs:
            st.warning("Controls and Evidence are required.")
            return
        c_opts = [f"{c['control_code']} - {c['title']}" for c in ctrls]
        e_opts = [f"#{e['id']} - {e['filename']}" for e in evs]
        cur_c = next((f"{c['control_code']} - {c['title']}" for c in ctrls if c["id"] == rec.get("control_id")), c_opts[0])
        cur_e = next((f"#{e['id']} - {e['filename']}" for e in evs if e["id"] == rec.get("evidence_id")), e_opts[0])
        res_opts = ["PASS", "FAIL", "NOT ASSESSED", "NOT APPLICABLE"]
        with st.form(key_prefix):
            c_sel = st.selectbox("Control *", c_opts, index=_opt_index(c_opts, cur_c))
            e_sel = st.selectbox("Evidence *", e_opts, index=_opt_index(e_opts, cur_e))
            r_sel = st.selectbox("Result *", res_opts, index=_opt_index(res_opts, rec.get("result") or "PASS"))
            d1, d2, d3 = st.columns(3)
            with d1:
                ad_d = st.date_input("Assessment Date", value=_parse_date(rec.get("assessment_date")) or date.today())
            with d2:
                ts_d = st.date_input("Testing Start Date", value=_parse_date(rec.get("testing_start_date")))
            with d3:
                tc_d = st.date_input("Testing Completion Date", value=_parse_date(rec.get("testing_completion_date")))
            notes = st.text_area("Assessment Notes", value=rec.get("notes") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Record Assessment", type="primary"):
                try:
                    cid = ctrls[c_opts.index(c_sel)]["id"]
                    eid = evs[e_opts.index(e_sel)]["id"]
                    if mode == "edit":
                        assurance.update_assessment(
                            current_user, int(rec["id"]), cid, eid, r_sel,
                            _date_str(ad_d), _date_str(ts_d), _date_str(tc_d), notes,
                        )
                        st.success("Assessment updated.")
                    else:
                        assurance.record_manual_assessment(
                            current_user, cid, eid, r_sel, notes,
                            _date_str(ad_d), _date_str(ts_d), _date_str(tc_d),
                        )
                        st.success("Assessment recorded.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Risks":
        assets = query_all("SELECT id, name FROM assets ORDER BY name")
        ctrls = query_all("SELECT id, control_code, title FROM controls ORDER BY control_code")
        a_opts = ["None"] + [a["name"] for a in assets]
        c_opts = ["None"] + [f"{c['control_code']} - {c['title']}" for c in ctrls]
        cur_a = next((a["name"] for a in assets if a["id"] == rec.get("asset_id")), "None")
        cur_c = next((f"{c['control_code']} - {c['title']}" for c in ctrls if c["id"] == rec.get("control_id")), "None")
        cat_opts = ["Operational", "Access Control", "Compliance", "Data Protection", "Infrastructure", "Fraud / Financial"]
        strat_opts = ["Mitigate", "Accept", "Transfer", "Avoid"]
        st_opts = ["Open", "Mitigating", "Accepted", "Closed"]
        with st.form(key_prefix):
            c1, c2 = st.columns(2)
            with c1:
                title = st.text_input("Risk Title *", value=rec.get("title") or "")
                cat = st.selectbox("Category", cat_opts, index=_opt_index(cat_opts, rec.get("category") or "Operational"))
                owner = st.text_input("Risk Owner *", value=rec.get("owner") or "")
                strat = st.selectbox("Treatment Strategy", strat_opts, index=_opt_index(strat_opts, rec.get("treatment_strategy") or "Mitigate"))
            with c2:
                a_sel = st.selectbox("Affected Asset", a_opts, index=_opt_index(a_opts, cur_a))
                c_sel = st.selectbox("Mitigating Control", c_opts, index=_opt_index(c_opts, cur_c))
                like = st.slider("Likelihood (1-5)", 1, 5, int(rec.get("likelihood") or 3))
                imp = st.slider("Impact (1-5)", 1, 5, int(rec.get("impact") or 3))
            d1, d2, d3, d4 = st.columns(4)
            with d1:
                status_sel = st.selectbox("Status", st_opts, index=_opt_index(st_opts, rec.get("status") or "Open"))
            with d2:
                id_d = st.date_input("Identified Date", value=_parse_date(rec.get("identified_date")) or date.today())
            with d3:
                rev_d = st.date_input("Next Review Date", value=_parse_date(rec.get("review_date")))
            with d4:
                tgt_d = st.date_input("Target Resolution Date", value=_parse_date(rec.get("target_resolution_date")))
            desc = st.text_area("Risk Description", value=rec.get("description") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Register Risk", type="primary"):
                try:
                    aid = None if a_sel == "None" else assets[a_opts.index(a_sel) - 1]["id"]
                    cid = None if c_sel == "None" else ctrls[c_opts.index(c_sel) - 1]["id"]
                    if mode == "edit":
                        assurance.update_risk(
                            current_user, int(rec["id"]), title, desc, cat, aid, cid,
                            like, imp, strat, owner, status_sel, _date_str(id_d), _date_str(rev_d), _date_str(tgt_d),
                        )
                        st.success("Risk updated.")
                    else:
                        assurance.create_risk(
                            current_user, title, desc, cat, aid, cid,
                            like, imp, strat, owner, status_sel, _date_str(id_d), _date_str(rev_d), _date_str(tgt_d),
                        )
                        st.success("Risk registered.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Findings":
        ctrls = query_all("SELECT id, control_code, title FROM controls ORDER BY control_code")
        assets = query_all("SELECT id, name FROM assets ORDER BY name")
        evs = query_all("SELECT id, filename FROM evidence ORDER BY id DESC")
        if not ctrls or not assets or not evs:
            st.warning("Controls, Assets, and Evidence are required.")
            return
        c_opts = [f"{c['control_code']} - {c['title']}" for c in ctrls]
        a_opts = [a["name"] for a in assets]
        e_opts = [f"#{e['id']} - {e['filename']}" for e in evs]
        cur_c = next((f"{c['control_code']} - {c['title']}" for c in ctrls if c["id"] == rec.get("control_id")), c_opts[0])
        cur_a = next((a["name"] for a in assets if a["id"] == rec.get("asset_id")), a_opts[0])
        cur_e = next((f"#{e['id']} - {e['filename']}" for e in evs if e["id"] == rec.get("evidence_id")), e_opts[0])
        with st.form(key_prefix):
            c1, c2 = st.columns(2)
            with c1:
                title = st.text_input("Finding Title *", value=rec.get("title") or "")
                c_sel = st.selectbox("Control *", c_opts, index=_opt_index(c_opts, cur_c))
                a_sel = st.selectbox("Asset *", a_opts, index=_opt_index(a_opts, cur_a))
                e_sel = st.selectbox("Evidence *", e_opts, index=_opt_index(e_opts, cur_e))
            with c2:
                owner = st.text_input("Finding Owner *", value=rec.get("owner") or "")
                like = st.slider("Likelihood (1-5)", 1, 5, int(rec.get("likelihood") or 3))
                imp = st.slider("Impact (1-5)", 1, 5, int(rec.get("impact") or 3))
                st_opts = ["Open", "In Remediation", "Closed"]
                status_sel = st.selectbox("Status", st_opts, index=_opt_index(st_opts, rec.get("status") or "Open")) if mode == "edit" else "Open"
            d1, d2, d3 = st.columns(3)
            with d1:
                disc_d = st.date_input("Discovery Date", value=_parse_date(rec.get("discovery_date")) or date.today())
            with d2:
                due_d = st.date_input("Remediation Due Date", value=_parse_date(rec.get("due_date")))
            with d3:
                cls_d = st.date_input("Closure Date", value=_parse_date(rec.get("closure_date")))
            desc = st.text_area("Finding Description", value=rec.get("description") or "")
            ca = st.text_area("Corrective Action Plan", value=rec.get("corrective_action") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Create Finding", type="primary"):
                try:
                    cid = ctrls[c_opts.index(c_sel)]["id"]
                    aid = assets[a_opts.index(a_sel)]["id"]
                    eid = evs[e_opts.index(e_sel)]["id"]
                    if mode == "edit":
                        assurance.update_finding(
                            current_user, int(rec["id"]), title, cid, aid, eid, like, imp, owner,
                            status_sel, desc, ca, _date_str(disc_d), _date_str(due_d), _date_str(cls_d),
                        )
                        st.success("Finding updated.")
                    else:
                        assurance.create_finding(
                            current_user, title, cid, aid, eid, like, imp, owner, desc, ca,
                            due_date=_date_str(due_d) or "", discovery_date=_date_str(disc_d) or "",
                        )
                        st.success("Finding logged.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Incidents":
        assets = query_all("SELECT id, name FROM assets ORDER BY name")
        evs = query_all("SELECT id, filename FROM evidence ORDER BY id DESC")
        if not assets or not evs:
            st.warning("Assets and Evidence are required.")
            return
        a_opts = [a["name"] for a in assets]
        e_opts = [f"#{e['id']} - {e['filename']}" for e in evs]
        cur_a = next((a["name"] for a in assets if a["id"] == rec.get("asset_id")), a_opts[0])
        cur_e = next((f"#{e['id']} - {e['filename']}" for e in evs if e["id"] == rec.get("evidence_id")), e_opts[0])
        sev_opts = ["Low", "Medium", "High", "Critical"]
        st_opts = ["Open", "Investigating", "Contained", "Resolved", "Closed"]
        with st.form(key_prefix):
            c1, c2 = st.columns(2)
            with c1:
                inc_code = st.text_input("Incident Code *", value=rec.get("incident_code") or "")
                title = st.text_input("Incident Title *", value=rec.get("title") or "")
                sev = st.selectbox("Severity", sev_opts, index=_opt_index(sev_opts, rec.get("severity") or "Medium"))
                status_sel = st.selectbox("Status", st_opts, index=_opt_index(st_opts, rec.get("status") or "Open"))
            with c2:
                a_sel = st.selectbox("Affected Asset *", a_opts, index=_opt_index(a_opts, cur_a))
                e_sel = st.selectbox("Evidence *", e_opts, index=_opt_index(e_opts, cur_e))
                owner = st.text_input("Assigned Owner", value=rec.get("assigned_owner") or "IT Security")
            d1, d2, d3, d4 = st.columns(4)
            with d1:
                inc_d = st.date_input("Incident Date", value=_parse_date(rec.get("incident_date")) or date.today())
            with d2:
                det_d = st.date_input("Detection Date", value=_parse_date(rec.get("detection_date")) or date.today())
            with d3:
                res_d = st.date_input("Resolution Date", value=_parse_date(rec.get("resolution_date")))
            with d4:
                cls_d = st.date_input("Closure Date", value=_parse_date(rec.get("closure_date")))
            desc = st.text_area("Incident Description", value=rec.get("description") or "")
            resp = st.text_area("Response Actions", value=rec.get("response_actions") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Create Incident", type="primary"):
                try:
                    aid = assets[a_opts.index(a_sel)]["id"]
                    eid = evs[e_opts.index(e_sel)]["id"]
                    if mode == "edit":
                        assurance.update_incident(
                            current_user, int(rec["id"]), inc_code, title, sev, status_sel, aid, eid,
                            desc, owner, resp, _date_str(inc_d), _date_str(det_d), _date_str(res_d), _date_str(cls_d),
                        )
                        st.success("Incident updated.")
                    else:
                        assurance.create_incident(
                            current_user, inc_code, title, sev, status_sel, aid, eid, desc,
                            owner, _date_str(det_d) or "", resp, _date_str(inc_d) or "", _date_str(res_d) or "",
                        )
                        st.success("Incident logged.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Corrective Actions":
        fnds = query_all("SELECT id, finding_code, title FROM findings ORDER BY id DESC")
        if not fnds:
            st.warning("Create a Finding first.")
            return
        f_opts = [f"{f['finding_code'] or f['id']} - {f['title']}" for f in fnds]
        cur_f = next((f"{f['finding_code'] or f['id']} - {f['title']}" for f in fnds if f["id"] == rec.get("finding_id")), f_opts[0])
        st_opts = ["Planned", "In Progress", "Completed"]
        with st.form(key_prefix):
            f_sel = st.selectbox("Finding *", f_opts, index=_opt_index(f_opts, cur_f))
            desc = st.text_area("Action Description *", value=rec.get("action_description") or "")
            c1, c2 = st.columns(2)
            with c1:
                status_sel = st.selectbox("Status", st_opts, index=_opt_index(st_opts, rec.get("status") or "Planned"))
                assigned_to = st.text_input("Assigned To", value=rec.get("assigned_to") or "")
            with c2:
                ass_d = st.date_input("Assigned Date", value=_parse_date(rec.get("assigned_date")) or date.today())
                due_d = st.date_input("Due Date", value=_parse_date(rec.get("due_date")))
                comp_d = st.date_input("Completion Date", value=_parse_date(rec.get("completion_date")))
            notes = st.text_area("Progress Notes", value=rec.get("progress_notes") or "")
            if st.form_submit_button("Save Changes" if mode == "edit" else "Save Corrective Action", type="primary"):
                try:
                    fid = fnds[f_opts.index(f_sel)]["id"]
                    if mode == "edit":
                        assurance.update_corrective_action(
                            current_user, int(rec["id"]), fid, desc, status_sel, assigned_to,
                            _date_str(ass_d), _date_str(due_d), _date_str(comp_d), notes,
                        )
                        st.success("Corrective action updated.")
                    else:
                        assurance.add_corrective_action(
                            current_user, fid, desc, status_sel, assigned_to,
                            _date_str(due_d) or "", notes, _date_str(ass_d) or "", _date_str(comp_d) or "",
                        )
                        st.success("Corrective action created.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    elif entity_type == "Retests":
        fnds = query_all("SELECT id, finding_code, title FROM findings ORDER BY id DESC")
        evs = query_all("SELECT id, filename FROM evidence ORDER BY id DESC")
        if not fnds or not evs:
            st.warning("Findings and Evidence are required.")
            return
        f_opts = [f"{f['finding_code'] or f['id']} - {f['title']}" for f in fnds]
        e_opts = [f"#{e['id']} - {e['filename']}" for e in evs]
        cur_f = next((f"{f['finding_code'] or f['id']} - {f['title']}" for f in fnds if f["id"] == rec.get("finding_id")), f_opts[0])
        cur_e = next((f"#{e['id']} - {e['filename']}" for e in evs if e["id"] == rec.get("evidence_id")), e_opts[0])
        with st.form(key_prefix):
            f_sel = st.selectbox("Finding *", f_opts, index=_opt_index(f_opts, cur_f))
            e_sel = st.selectbox("Retest Evidence *", e_opts, index=_opt_index(e_opts, cur_e))
            res_sel = st.selectbox("Retest Result *", ["PASS", "FAIL"], index=0 if rec.get("result", "PASS") == "PASS" else 1)
            d1, d2 = st.columns(2)
            with d1:
                rt_d = st.date_input("Retest Date", value=_parse_date(rec.get("retest_date")) or date.today())
            with d2:
                nr_d = st.date_input("Next Retest Date", value=_parse_date(rec.get("next_retest_date")))
            notes = st.text_area("Verification Notes", value=rec.get("notes") or "")
            auth_close = st.checkbox("Authorize Finding Closure if PASS") if mode == "create" else False
            if st.form_submit_button("Save Changes" if mode == "edit" else "Record Retest", type="primary"):
                try:
                    fid = fnds[f_opts.index(f_sel)]["id"]
                    eid = evs[e_opts.index(e_sel)]["id"]
                    if mode == "edit":
                        assurance.update_retest(
                            current_user, int(rec["id"]), fid, res_sel, eid,
                            _date_str(rt_d), _date_str(nr_d), notes,
                        )
                        st.success("Retest updated.")
                    else:
                        assurance.record_retest_and_review(
                            current_user, fid, res_sel, eid, notes, auth_close,
                            _date_str(rt_d), _date_str(nr_d),
                        )
                        st.success("Retest recorded.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


# ===================================================================
# PAGE: EXECUTIVE DASHBOARD
# ===================================================================
if page == "Executive Dashboard":
    render_workspace_header(
        "Executive Overview",
        "DIB Assurance Hub / Command",
        user=current_user,
        show_disclaimer=True,
    )

    if role == "Employee":
        pub_policies = query_one("SELECT COUNT(*) AS n FROM policies WHERE status = 'Published'")["n"]
        my_acks = len(auth.get_user_acknowledgments(current_user["id"]))
        pending_cnt = len(auth.get_pending_mandatory_policies(current_user["id"]))
        c1, c2, c3 = st.columns(3)
        with c1:
            render_kpi_card("Published Policies", pub_policies, "Active organizational governance", PALETTE["forest"])
        with c2:
            render_kpi_card("My Acknowledgments", my_acks, "Recorded policy acknowledgments", PALETTE["success"])
        with c3:
            render_kpi_card("Pending Mandatory", pending_cnt, "Up to date" if pending_cnt == 0 else "Action required", PALETTE["danger"] if pending_cnt else PALETTE["success"])
        st.stop()

    alerts_bundle = assurance.compute_review_and_expiry_alerts()
    acounts = alerts_bundle["counts"]
    ct_summary = assurance.compute_control_testing_summary()

    assets_n = int(query_one("SELECT COUNT(*) AS n FROM assets")["n"])
    pol_total = int(query_one("SELECT COUNT(*) AS n FROM policies")["n"])
    pol_pub = int(query_one("SELECT COUNT(*) AS n FROM policies WHERE status = 'Published'")["n"])
    ctrl_total = ct_summary["total_controls"]
    ctrl_tested = ct_summary["tested_controls"]
    ctrl_untested = ct_summary["untested_controls"]
    ev_n = int(query_one("SELECT COUNT(*) AS n FROM evidence")["n"])
    pass_n = int(query_one("SELECT COUNT(*) AS n FROM assessments WHERE UPPER(TRIM(result)) = 'PASS'")["n"])
    fail_n = int(query_one("SELECT COUNT(*) AS n FROM assessments WHERE UPPER(TRIM(result)) = 'FAIL'")["n"])
    open_only_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'OPEN'")["n"])
    mit_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'MITIGATING'")["n"])
    acc_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'ACCEPTED'")["n"])
    open_fnd = int(query_one("SELECT COUNT(*) AS n FROM findings WHERE UPPER(TRIM(status)) = 'OPEN'")["n"])
    in_rem_fnd = int(query_one("SELECT COUNT(*) AS n FROM findings WHERE UPPER(TRIM(status)) = 'IN REMEDIATION'")["n"])
    open_inc = int(query_one("SELECT COUNT(*) AS n FROM incidents WHERE UPPER(status) NOT IN ('CLOSED', 'RESOLVED')")["n"])

    # Executive KPI Grid
    r1 = st.columns(5)
    with r1[0]:
        render_kpi_card("Assets & Systems", assets_n, "Protected banking scope", PALETTE["forest"])
    with r1[1]:
        render_kpi_card("Governance Policies", pol_total, f"{pol_pub} Published", PALETTE["champagne"])
    with r1[2]:
        render_kpi_card("Latest Control Status", f"{ctrl_tested} / {ctrl_total}", f"{ct_summary['passed_controls']} PASS · {ctrl_untested} Untested ({ct_summary['coverage_pct']}%)", PALETTE["forest"])
    with r1[3]:
        render_kpi_card("Evidence Records", ev_n, "SHA-256 hashed artifacts", PALETTE["sage"])
    with r1[4]:
        render_kpi_card("Historical Runs", f"{pass_n + fail_n}", f"{pass_n} PASS · {fail_n} historical FAIL", PALETTE["success"] if ct_summary["failed_controls"] == 0 else PALETTE["danger"])

    r2 = st.columns(5)
    with r2[0]:
        render_kpi_card("Enterprise Risks", open_only_risks + mit_risks, f"{open_only_risks} Open · {mit_risks} Mitigating · {acc_risks} Accepted", PALETTE["warning"] if (open_only_risks + mit_risks) else PALETTE["success"])
    with r2[1]:
        render_kpi_card("Unresolved Findings", open_fnd + in_rem_fnd, f"{open_fnd} Open · {in_rem_fnd} In Remediation", PALETTE["danger"] if open_fnd else PALETTE["success"])
    with r2[2]:
        render_kpi_card("Active Incidents", open_inc, "Live operational incidents", PALETTE["danger"] if open_inc else PALETTE["success"])
    with r2[3]:
        render_kpi_card("Overdue Items", acounts["overdue_reviews"], f"{acounts['overdue_corrective_actions']} Overdue CA", PALETTE["danger"] if acounts["overdue_reviews"] else PALETTE["success"])
    with r2[4]:
        render_kpi_card("Due Within 30 Days", acounts["due_within_30_days"], f"{acounts['due_within_7_days']} within 7 days", PALETTE["champagne"])

    st.markdown("---")
    c_left, c_right = st.columns(2)
    th = assurance.get_risk_thresholds()

    with c_left:
        with st.container(border=True):
            st.markdown("#### Risk Distribution (Risks & Findings)")
            risk_df = query_all(
                f"""
                SELECT label AS Severity, SUM(cnt) AS Count FROM (
                    SELECT CASE WHEN risk_score >= {th['critical']} THEN 'Critical'
                                WHEN risk_score >= {th['high']} THEN 'High'
                                WHEN risk_score >= {th['medium']} THEN 'Medium'
                                ELSE 'Low' END AS label, COUNT(*) AS cnt FROM findings GROUP BY label
                    UNION ALL
                    SELECT CASE WHEN risk_score >= {th['critical']} THEN 'Critical'
                                WHEN risk_score >= {th['high']} THEN 'High'
                                WHEN risk_score >= {th['medium']} THEN 'Medium'
                                ELSE 'Low' END AS label, COUNT(*) AS cnt FROM risks GROUP BY label
                ) GROUP BY label
                """
            )
            if risk_df:
                fig_r = px.bar(
                    pd.DataFrame(risk_df),
                    x="Severity",
                    y="Count",
                    color="Severity",
                    color_discrete_map={"Critical": "#8C2323", "High": "#A86D1A", "Medium": "#4A7BD0", "Low": "#1F6E4A"},
                )
                st.plotly_chart(apply_light_chart_style(fig_r), use_container_width=True)
            else:
                st.info("No risk or finding records logged yet.")

    with c_right:
        with st.container(border=True):
            st.markdown("#### Controls by NIST CSF 2.0 Function")
            nist_rows = query_all("SELECT UPPER(nist_function) AS Function, COUNT(*) AS Controls FROM controls GROUP BY UPPER(nist_function) ORDER BY Controls DESC")
            if nist_rows:
                fig_n = px.bar(
                    pd.DataFrame(nist_rows),
                    x="Function",
                    y="Controls",
                    color_discrete_sequence=["#0B1528"],
                )
                st.plotly_chart(apply_light_chart_style(fig_n), use_container_width=True)
            else:
                st.info("No controls recorded.")

    c3, c4 = st.columns(2)
    with c3:
        with st.container(border=True):
            st.markdown("#### Asset Classification Breakdown")
            cls_rows = query_all("SELECT COALESCE(classification, 'Unspecified') AS Classification, COUNT(*) AS Assets FROM assets GROUP BY COALESCE(classification, 'Unspecified')")
            if cls_rows:
                fig_a = px.pie(
                    pd.DataFrame(cls_rows),
                    names="Classification",
                    values="Assets",
                    hole=0.52,
                    color_discrete_sequence=["#0B1528", "#4A7BD0", "#9EB0CB", "#5A6578"],
                )
                st.plotly_chart(apply_light_chart_style(fig_a), use_container_width=True)
    with c4:
        with st.container(border=True):
            st.markdown("#### Assessment Verification Outcomes")
            as_rows = query_all("SELECT UPPER(TRIM(result)) AS Outcome, COUNT(*) AS Records FROM assessments GROUP BY UPPER(TRIM(result))")
            if as_rows:
                fig_as = px.pie(
                    pd.DataFrame(as_rows),
                    names="Outcome",
                    values="Records",
                    hole=0.52,
                    color="Outcome",
                    color_discrete_map={"PASS": "#0B1528", "FAIL": "#8C2323", "NOT ASSESSED": "#4A7BD0"},
                )
                st.plotly_chart(apply_light_chart_style(fig_as), use_container_width=True)

    # Review Calendar & Compliance Alerts + Recent Activity
    cal_col, act_col = st.columns([1.2, 1])
    with cal_col:
        with st.container(border=True):
            st.markdown("#### Review Schedule & Compliance Alerts")
            if alerts_bundle["items"]:
                st.dataframe(pd.DataFrame(alerts_bundle["items"]), use_container_width=True, hide_index=True)
            else:
                st.caption("No scheduled review or expiry dates recorded yet. Set dates in any module or Record Management to track upcoming deadlines.")
    with act_col:
        with st.container(border=True):
            st.markdown("#### Recent Governance & Audit Activity")
            recent = query_all(
                "SELECT timestamp AS Time, username AS Actor, action AS Event, COALESCE(NULLIF(module,''), entity_type) AS Module, status AS Status FROM audit_logs ORDER BY id DESC LIMIT 10"
            )
            if recent:
                st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)


# ===================================================================
# PAGE: ORGANIZATION & DEPARTMENTS
# ===================================================================
elif page == "Organization & Departments":
    render_workspace_header("Organization & Departments", "DIB Assurance Hub / Governance / Organization Structure", user=current_user)
    t_view, t_add, t_edit = st.tabs(["Directory & Details", "Add Organization / Department", "Edit Existing Record"])
    orgs = query_all("SELECT * FROM organizations ORDER BY id")
    depts = query_all(
        "SELECT d.*, o.name AS organization FROM departments d LEFT JOIN organizations o ON d.organization_id = o.id ORDER BY d.id"
    )
    with t_view:
        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                st.markdown("#### Organizations")
                st.dataframe(pd.DataFrame(orgs) if orgs else pd.DataFrame(), use_container_width=True, hide_index=True)
        with c2:
            with st.container(border=True):
                st.markdown("#### Departments")
                st.dataframe(pd.DataFrame(depts) if depts else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t_add:
        if "org.manage" not in current_user["permissions"]:
            st.info("Read-only access for your role.")
        else:
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("#### Add Organization")
                _render_entity_editor("Organizations", "create")
            with c2:
                st.markdown("#### Add Department")
                _render_entity_editor("Departments", "create")
    with t_edit:
        if "org.manage" not in current_user["permissions"]:
            st.info("Read-only access for your role.")
        else:
            kind = st.radio("Record Type", ["Organizations", "Departments"], horizontal=True)
            rows = orgs if kind == "Organizations" else depts
            if rows:
                labels = [f"#{r['id']} — {r['name']}" for r in rows]
                sel = st.selectbox("Select Record to Edit", labels)
                rec = rows[labels.index(sel)]
                _render_entity_editor(kind, "edit", rec)


# ===================================================================
# PAGE: ASSETS & SYSTEMS
# ===================================================================
elif page == "Assets & Systems":
    render_workspace_header("Assets & Systems", "DIB Assurance Hub / Governance / Asset Inventory", user=current_user)
    assets = query_all("SELECT a.*, d.name AS department FROM assets a LEFT JOIN departments d ON a.department_id = d.id ORDER BY a.id")
    t1, t2, t3 = st.tabs(["Asset Register", "Register New Asset", "Edit Asset Details & Dates"])
    with t1:
        st.dataframe(pd.DataFrame(assets) if assets else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "asset.manage" in current_user["permissions"]:
            _render_entity_editor("Assets", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "asset.manage" in current_user["permissions"] and assets:
            labels = [f"#{a['id']} — {a['name']} ({a.get('classification')})" for a in assets]
            sel = st.selectbox("Select Asset to Edit", labels)
            _render_entity_editor("Assets", "edit", assets[labels.index(sel)])


# ===================================================================
# PAGE: POLICIES & GOVERNANCE
# ===================================================================
elif page == "Policies & Governance":
    render_workspace_header("Policies & Governance", "DIB Assurance Hub / Governance / Policy Lifecycle", user=current_user)
    pols = query_all("SELECT * FROM policies ORDER BY id")
    t1, t2, t3, t4 = st.tabs(["Policy Register & Reader", "Create Policy", "Edit Policy / Lifecycle Dates", "Versions & Acknowledgments"])
    with t1:
        if pols:
            st.dataframe(pd.DataFrame([{k: p[k] for k in ("id", "policy_code", "title", "version_number", "status", "effective_date", "next_review_date", "expiry_date", "policy_owner")} for p in pols]), use_container_width=True, hide_index=True)
            sel = st.selectbox("Inspect Policy Document", [f"#{p['id']} {p.get('policy_code') or ''} — {p['title']}" for p in pols])
            idx = [f"#{p['id']} {p.get('policy_code') or ''} — {p['title']}" for p in pols].index(sel)
            render_policy_document(pols[idx])
            if pols[idx]["status"] == "Draft" and "policy.submit" in current_user["permissions"]:
                if st.button("Submit Draft for Approval", type="primary"):
                    governance.submit_policy_for_approval(current_user, pols[idx]["id"], "Submitted from Policy Center")
                    st.rerun()
            if pols[idx]["status"] == "Approved" and "policy.publish" in current_user["permissions"]:
                if st.button("Publish Approved Policy", type="primary"):
                    governance.publish_policy(current_user, pols[idx]["id"])
                    st.rerun()
    with t2:
        if "policy.create" in current_user["permissions"]:
            _render_entity_editor("Policies", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "policy.edit" in current_user["permissions"] and pols:
            labels = [f"#{p['id']} {p.get('policy_code') or ''} — {p['title']} ({p['status']})" for p in pols]
            sel = st.selectbox("Select Policy to Edit", labels)
            _render_entity_editor("Policies", "edit", pols[labels.index(sel)])
    with t4:
        vers = query_all("SELECT pv.id, p.policy_code, p.title, pv.version_number, pv.approval_status, pv.change_summary, pv.changed_at FROM policy_versions pv JOIN policies p ON pv.policy_id = p.id ORDER BY pv.id DESC")
        acks = query_all("SELECT u.username, u.full_name, p.policy_code, p.title, pa.policy_version, pa.acknowledgment_status, pa.acknowledged_at FROM policy_acknowledgments pa JOIN users u ON pa.user_id = u.id JOIN policies p ON pa.policy_id = p.id ORDER BY pa.acknowledged_at DESC")
        st.markdown("#### Version History")
        st.dataframe(pd.DataFrame(vers) if vers else pd.DataFrame(), use_container_width=True, hide_index=True)
        st.markdown("#### Employee Acknowledgment Records")
        st.dataframe(pd.DataFrame(acks) if acks else pd.DataFrame(), use_container_width=True, hide_index=True)


# ===================================================================
# PAGE: SECURITY CONTROLS
# ===================================================================
elif page == "Security Controls":
    render_workspace_header("Security Controls", "DIB Assurance Hub / Governance / NIST CSF & CIS Controls", user=current_user)
    ctrls = query_all("SELECT c.*, p.title AS related_policy FROM controls c LEFT JOIN policies p ON c.policy_id = p.id ORDER BY c.control_code")
    t1, t2, t3, t4 = st.tabs(["Control Catalog", "Create Control", "Edit Control / Testing Dates", "Asset-Control Mappings"])
    with t1:
        if ctrls:
            st.dataframe(pd.DataFrame([{k: c[k] for k in ("id", "control_code", "title", "nist_function", "cis_mapping", "version_number", "status", "last_tested_date", "next_testing_date", "review_due_date")} for c in ctrls]), use_container_width=True, hide_index=True)
            labels = [f"{c['control_code']} — {c['title']}" for c in ctrls]
            sel = st.selectbox("Inspect Control Specification", labels)
            ctrl_rec = ctrls[labels.index(sel)]
            render_control_document(ctrl_rec)
            if ctrl_rec["status"] == "Draft" and "control.submit" in current_user["permissions"]:
                if st.button("Submit Control for Approval", type="primary"):
                    governance.submit_control_for_approval(current_user, ctrl_rec["id"], "Submitted from Control Center")
                    st.rerun()
            if ctrl_rec["status"] == "Approved" and "control.publish" in current_user["permissions"]:
                if st.button("Publish Approved Control", type="primary"):
                    governance.publish_control(current_user, ctrl_rec["id"])
                    st.rerun()
    with t2:
        if "control.create" in current_user["permissions"]:
            _render_entity_editor("Controls", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "control.edit" in current_user["permissions"] and ctrls:
            labels = [f"{c['control_code']} — {c['title']} ({c['status']})" for c in ctrls]
            sel = st.selectbox("Select Control to Edit", labels)
            _render_entity_editor("Controls", "edit", ctrls[labels.index(sel)])
    with t4:
        links = query_all("SELECT ca.control_id, ca.asset_id, c.control_code, c.title AS control, a.name AS asset, ca.linked_date FROM control_assets ca JOIN controls c ON ca.control_id=c.id JOIN assets a ON ca.asset_id=a.id ORDER BY a.name")
        st.dataframe(pd.DataFrame(links) if links else pd.DataFrame(), use_container_width=True, hide_index=True)
        if "asset.manage" in current_user["permissions"] and ctrls:
            assets = query_all("SELECT id, name FROM assets ORDER BY name")
            if assets:
                with st.form("link_ctrl_asset_form"):
                    c_sel = st.selectbox("Control", [f"{c['control_code']} - {c['title']}" for c in ctrls])
                    a_sel = st.selectbox("Asset", [a["name"] for a in assets])
                    if st.form_submit_button("Link Asset to Control", type="primary"):
                        try:
                            cid = ctrls[[f"{c['control_code']} - {c['title']}" for c in ctrls].index(c_sel)]["id"]
                            aid = assets[[a["name"] for a in assets].index(a_sel)]["id"]
                            assurance.link_asset_to_control(current_user, cid, aid)
                            st.success("Asset linked to control.")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))


# ===================================================================
# PAGE: APPROVALS & CHANGES
# ===================================================================
elif page == "Approvals & Changes":
    render_workspace_header("Approvals & Changes", "DIB Assurance Hub / Governance / Approval Queue", user=current_user)
    pending = governance.get_pending_approvals()
    st.markdown(f"#### Pending Approval Queue ({len(pending)})")
    if not pending:
        st.info("No pending approval submissions.")
    for item in pending:
        with st.container(border=True):
            st.markdown(f"**{item['entity_type']} {item['entity_code']} — {item['entity_title']}** (v{item['submitted_version']}) | Submitted by `{item['submitter_username']}`")
            st.caption(f"Notes: {item.get('submission_notes') or 'None'}")
            detail = query_one(
                f"SELECT * FROM {'policies' if item['entity_type']=='Policy' else 'controls'} WHERE id = ?",
                (item["entity_id"],),
            )
            if detail:
                with st.expander("Preview Submitted Document"):
                    if item["entity_type"] == "Policy":
                        render_policy_document(detail)
                    else:
                        render_control_document(detail)
            perm = "policy.approve" if item["entity_type"] == "Policy" else "control.approve"
            if perm in current_user["permissions"]:
                reason = st.text_input("Decision / Rejection Reason (mandatory if rejecting)", key=f"app_reason_{item['id']}")
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Approve", key=f"app_ok_{item['id']}", type="primary"):
                        try:
                            governance.review_approval_request(current_user, item["id"], "Approved", reason)
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                with b2:
                    if st.button("Reject", key=f"app_rej_{item['id']}"):
                        try:
                            governance.review_approval_request(current_user, item["id"], "Rejected", reason)
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

    st.markdown("#### Approval History")
    hist = query_all("SELECT id, entity_type, entity_id, action, actor_username, decision_reason, created_at FROM approval_history ORDER BY id DESC LIMIT 50")
    st.dataframe(pd.DataFrame(hist) if hist else pd.DataFrame(), use_container_width=True, hide_index=True)


# ===================================================================
# PAGE: EVIDENCE REPOSITORY
# ===================================================================
elif page == "Evidence Repository":
    render_workspace_header("Evidence Repository", "DIB Assurance Hub / Assurance & Risk / Evidence Vault", user=current_user)
    evs = query_all(
        "SELECT e.id, e.evidence_code, e.filename, e.evidence_type, e.asset_id, e.control_id, a.name AS asset, c.control_code, e.collection_date, e.upload_date, e.last_review_date, e.next_review_date, e.uploaded_by, e.sha256_hash, e.description FROM evidence e LEFT JOIN assets a ON e.asset_id=a.id LEFT JOIN controls c ON e.control_id=c.id ORDER BY e.id DESC"
    )
    t1, t2, t3 = st.tabs(["Evidence Vault", "Upload Evidence", "Edit Evidence Metadata & Review Dates"])
    with t1:
        st.dataframe(pd.DataFrame(evs) if evs else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "evidence.upload" in current_user["permissions"]:
            _render_entity_editor("Evidence", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "evidence.upload" in current_user["permissions"] and evs:
            labels = [f"#{e['id']} {e.get('evidence_code') or ''} — {e['filename']}" for e in evs]
            sel = st.selectbox("Select Evidence Record to Edit", labels)
            _render_entity_editor("Evidence", "edit", evs[labels.index(sel)])


# ===================================================================
# PAGE: ASSESSMENTS
# ===================================================================
elif page == "Assessments":
    render_workspace_header("Assessments", "DIB Assurance Hub / Assurance & Risk / Control Verification", user=current_user)
    t1, t2, t3 = st.tabs(["Assessment Results & Comparison", "Record Manual Assessment", "Edit Assessment Record"])
    with t1:
        if "assessment.run" in current_user["permissions"]:
            if st.button("Execute Automated CYBR201 Control Checks", type="primary"):
                res = assurance.run_automated_assessments(current_user)
                st.success(f"Automated Run Complete: {res['passed']} PASS, {res['failed']} FAIL, {res['skipped']} SKIPPED.")
                st.rerun()
        comp = assurance.get_control_assessment_comparison()
        st.markdown("#### Control Assessment Summary")
        st.dataframe(comp, use_container_width=True, hide_index=True)
        assess_rows = query_all("SELECT a.*, c.control_code, e.filename FROM assessments a LEFT JOIN controls c ON a.control_id=c.id LEFT JOIN evidence e ON a.evidence_id=e.id ORDER BY a.id DESC")
        st.markdown("#### All Recorded Assessments")
        st.dataframe(pd.DataFrame(assess_rows) if assess_rows else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "assessment.run" in current_user["permissions"]:
            _render_entity_editor("Assessments", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        assess_rows = query_all("SELECT a.*, c.control_code, e.filename FROM assessments a LEFT JOIN controls c ON a.control_id=c.id LEFT JOIN evidence e ON a.evidence_id=e.id ORDER BY a.id DESC")
        if "assessment.run" in current_user["permissions"] and assess_rows:
            labels = [f"#{a['id']} — {a.get('control_code')} ({a['result']} on {a.get('assessment_date')})" for a in assess_rows]
            sel = st.selectbox("Select Assessment to Edit", labels)
            _render_entity_editor("Assessments", "edit", assess_rows[labels.index(sel)])


# ===================================================================
# PAGE: RISK REGISTER
# ===================================================================
elif page == "Risk Register":
    render_workspace_header("Risk Register", "DIB Assurance Hub / Assurance & Risk / Enterprise Risk Register", user=current_user)
    risks = query_all("SELECT r.*, a.name AS asset_name, c.control_code FROM risks r LEFT JOIN assets a ON r.asset_id=a.id LEFT JOIN controls c ON r.control_id=c.id ORDER BY r.risk_score DESC, r.id DESC")
    t1, t2, t3 = st.tabs(["Risk Register", "Register New Risk", "Edit Risk"])
    with t1:
        st.dataframe(pd.DataFrame(risks) if risks else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "finding.manage" in current_user["permissions"]:
            _render_entity_editor("Risks", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "finding.manage" in current_user["permissions"] and risks:
            labels = [f"#{r['id']} {r.get('risk_code') or ''} — {r['title']} ({r['risk_level']})" for r in risks]
            sel = st.selectbox("Select Risk to Edit", labels)
            _render_entity_editor("Risks", "edit", risks[labels.index(sel)])


# ===================================================================
# PAGE: FINDINGS & REMEDIATION
# ===================================================================
elif page == "Findings & Remediation":
    render_workspace_header("Findings & Remediation", "DIB Assurance Hub / Assurance & Risk / Audit Findings", user=current_user)
    findings = query_all("SELECT f.*, c.control_code, a.name AS asset, e.filename AS evidence FROM findings f LEFT JOIN controls c ON f.control_id=c.id LEFT JOIN assets a ON f.asset_id=a.id LEFT JOIN evidence e ON f.evidence_id=e.id ORDER BY f.risk_score DESC, f.id DESC")
    t1, t2, t3 = st.tabs(["Findings Register", "Log New Finding", "Edit Finding"])
    with t1:
        st.dataframe(pd.DataFrame(findings) if findings else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "finding.manage" in current_user["permissions"]:
            _render_entity_editor("Findings", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "finding.manage" in current_user["permissions"] and findings:
            labels = [f"#{f['id']} {f.get('finding_code') or ''} — {f['title']} ({f['status']})" for f in findings]
            sel = st.selectbox("Select Finding to Edit", labels)
            _render_entity_editor("Findings", "edit", findings[labels.index(sel)])


# ===================================================================
# PAGE: CORRECTIVE ACTIONS
# ===================================================================
elif page == "Corrective Actions":
    render_workspace_header("Corrective Actions", "DIB Assurance Hub / Assurance & Risk / Action Plans", user=current_user)
    actions = query_all("SELECT ca.*, f.finding_code, f.title AS finding FROM corrective_actions ca JOIN findings f ON ca.finding_id=f.id ORDER BY ca.id DESC")
    t1, t2, t3 = st.tabs(["Action Plan Register", "Create Corrective Action", "Edit Corrective Action"])
    with t1:
        st.dataframe(pd.DataFrame(actions) if actions else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "remediation.manage" in current_user["permissions"]:
            _render_entity_editor("Corrective Actions", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "remediation.manage" in current_user["permissions"] and actions:
            labels = [f"#{a['id']} ({a.get('finding_code') or a['finding_id']}) — {a['action_description'][:55]}" for a in actions]
            sel = st.selectbox("Select Corrective Action to Edit", labels)
            _render_entity_editor("Corrective Actions", "edit", actions[labels.index(sel)])


# ===================================================================
# PAGE: RETESTING
# ===================================================================
elif page == "Retesting":
    render_workspace_header("Retesting & Closure Verification", "DIB Assurance Hub / Assurance & Risk / Verification", user=current_user)
    retests = query_all("SELECT r.*, f.finding_code, f.title AS finding, f.status AS finding_status, e.filename AS evidence FROM retests r JOIN findings f ON r.finding_id=f.id LEFT JOIN evidence e ON r.evidence_id=e.id ORDER BY r.id DESC")
    t1, t2, t3 = st.tabs(["Retest History", "Record New Retest", "Edit Retest Record"])
    with t1:
        st.dataframe(pd.DataFrame(retests) if retests else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "remediation.manage" in current_user["permissions"]:
            _render_entity_editor("Retests", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "remediation.manage" in current_user["permissions"] and retests:
            labels = [f"#{r['id']} — {r.get('finding_code') or ''} {r['result']} ({r.get('retest_date')})" for r in retests]
            sel = st.selectbox("Select Retest to Edit", labels)
            _render_entity_editor("Retests", "edit", retests[labels.index(sel)])


# ===================================================================
# PAGE: MONITORING & INCIDENTS
# ===================================================================
elif page == "Monitoring & Incidents":
    render_workspace_header("Monitoring & Incidents", "DIB Assurance Hub / Assurance & Risk / Incident Response", user=current_user)
    incs = query_all("SELECT i.*, a.name AS affected_asset, e.filename AS evidence FROM incidents i LEFT JOIN assets a ON i.asset_id=a.id LEFT JOIN evidence e ON i.evidence_id=e.id ORDER BY i.id DESC")
    t1, t2, t3, t4 = st.tabs(["Incident Queue", "Log New Incident", "Edit Incident Details", "Update Incident Timeline"])
    with t1:
        st.dataframe(pd.DataFrame(incs) if incs else pd.DataFrame(), use_container_width=True, hide_index=True)
        timelines = query_all("SELECT it.*, i.incident_code FROM incident_timeline it JOIN incidents i ON it.incident_id=i.id ORDER BY it.id DESC")
        st.markdown("#### Incident Response Timeline")
        st.dataframe(pd.DataFrame(timelines) if timelines else pd.DataFrame(), use_container_width=True, hide_index=True)
    with t2:
        if "incident.manage" in current_user["permissions"]:
            _render_entity_editor("Incidents", "create")
        else:
            st.info("Read-only access for your role.")
    with t3:
        if "incident.manage" in current_user["permissions"] and incs:
            labels = [f"{i['incident_code']} — {i['title']} ({i['status']})" for i in incs]
            sel = st.selectbox("Select Incident to Edit", labels)
            _render_entity_editor("Incidents", "edit", incs[labels.index(sel)])
    with t4:
        if "incident.manage" in current_user["permissions"] and incs:
            with st.form("inc_timeline_form"):
                labels = [f"{i['incident_code']} — {i['title']} ({i['status']})" for i in incs]
                sel = st.selectbox("Incident", labels)
                new_st = st.selectbox("New Status", ["Open", "Investigating", "Contained", "Resolved", "Closed"])
                act = st.text_area("Timeline Log Entry *")
                if st.form_submit_button("Append Timeline Event", type="primary"):
                    try:
                        iid = incs[labels.index(sel)]["id"]
                        assurance.update_incident_and_timeline(current_user, iid, new_st, act)
                        st.success("Incident timeline updated.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))


# ===================================================================
# PAGE: RECORD MANAGEMENT (UNIFIED WORKBENCH FOR ALL 12 ENTITIES)
# ===================================================================
elif page == "Record Management":
    render_workspace_header(
        "Record Management Workbench",
        "DIB Assurance Hub / Intelligence & Admin / Full 12-Entity CRUD",
        user=current_user,
    )
    ENTITY_LIST = [
        "Organizations", "Departments", "Assets", "Policies", "Controls",
        "Evidence", "Assessments", "Risks", "Findings", "Incidents",
        "Corrective Actions", "Retests",
    ]
    sel_entity = st.selectbox("Select Entity Type", ENTITY_LIST)

    sql_map = {
        "Organizations": "SELECT * FROM organizations ORDER BY id",
        "Departments": "SELECT d.*, o.name AS organization FROM departments d LEFT JOIN organizations o ON d.organization_id=o.id ORDER BY d.id",
        "Assets": "SELECT a.*, d.name AS department FROM assets a LEFT JOIN departments d ON a.department_id=d.id ORDER BY a.id",
        "Policies": "SELECT * FROM policies ORDER BY id",
        "Controls": "SELECT * FROM controls ORDER BY control_code",
        "Evidence": "SELECT id, evidence_code, filename, evidence_type, asset_id, control_id, collection_date, upload_date, last_review_date, next_review_date, uploaded_by, sha256_hash, description FROM evidence ORDER BY id DESC",
        "Assessments": "SELECT a.*, c.control_code, e.filename FROM assessments a LEFT JOIN controls c ON a.control_id=c.id LEFT JOIN evidence e ON a.evidence_id=e.id ORDER BY a.id DESC",
        "Risks": "SELECT r.*, a.name AS asset_name, c.control_code FROM risks r LEFT JOIN assets a ON r.asset_id=a.id LEFT JOIN controls c ON r.control_id=c.id ORDER BY r.id DESC",
        "Findings": "SELECT f.*, c.control_code, a.name AS asset FROM findings f LEFT JOIN controls c ON f.control_id=c.id LEFT JOIN assets a ON f.asset_id=a.id ORDER BY f.id DESC",
        "Incidents": "SELECT i.*, a.name AS affected_asset FROM incidents i LEFT JOIN assets a ON i.asset_id=a.id ORDER BY i.id DESC",
        "Corrective Actions": "SELECT ca.*, f.finding_code FROM corrective_actions ca LEFT JOIN findings f ON ca.finding_id=f.id ORDER BY ca.id DESC",
        "Retests": "SELECT r.*, f.finding_code, e.filename FROM retests r LEFT JOIN findings f ON r.finding_id=f.id LEFT JOIN evidence e ON r.evidence_id=e.id ORDER BY r.id DESC",
    }
    rows = query_all(sql_map[sel_entity])
    st.dataframe(pd.DataFrame(rows) if rows else pd.DataFrame(), use_container_width=True, hide_index=True)

    c_add, c_edit = st.tabs([f"Add New {sel_entity}", f"View / Edit {sel_entity}"])
    with c_add:
        _render_entity_editor(sel_entity, "create")
    with c_edit:
        if rows:
            labels = [
                f"#{r['id']} — {r.get('title') or r.get('name') or r.get('filename') or r.get('action_description', '')[:45] or r.get('control_code') or r.get('result')}"
                for r in rows
            ]
            pick = st.selectbox("Select Record to View / Edit", labels)
            rec = rows[labels.index(pick)]
            with st.expander("View Full Record JSON Snapshot", expanded=False):
                st.json(rec)
            _render_entity_editor(sel_entity, "edit", rec)
        else:
            st.info(f"No {sel_entity} records present yet.")


# ===================================================================
# PAGE: ASSURANCE REPORTS
# ===================================================================
elif page == "Assurance Reports":
    render_workspace_header("Assurance Reports", "DIB Assurance Hub / Intelligence & Admin / Executive Reports", user=current_user)
    payload = assurance.build_assurance_report_payload(current_user)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Generate Enterprise PDF Report", type="primary"):
            try:
                pdf = assurance.generate_pdf_report_bytes(current_user, payload)
                st.download_button(
                    "Download DIB_Assurance_Report.pdf",
                    data=pdf,
                    file_name="DIB_Assurance_Report.pdf",
                    mime="application/pdf",
                )
            except Exception as exc:
                st.error(str(exc))
    with c2:
        txt_summary = (
            f"DIB Assurance Hub — Executive Assurance Summary\n"
            f"Generated At: {payload['generated_at']} by {payload['generated_by']}\n"
            f"Assets: {len(payload['assets'])} | Policies: {len(payload['policies'])} | Controls: {len(payload['controls'])}\n"
            f"Evidence: {len(payload['evidence'])} | Assessments: {len(payload['assessments'])} | Risks: {len(payload['risks'])}\n"
            f"Findings: {len(payload['findings'])} | Incidents: {len(payload['incidents'])}\n"
        )
        st.download_button("Download Executive Summary (.txt)", data=txt_summary, file_name="DIB_Assurance_Summary.txt")

    st.markdown("#### Risk Register & Findings Snapshot")
    st.dataframe(payload["risks"], use_container_width=True, hide_index=True)
    st.dataframe(payload["findings"], use_container_width=True, hide_index=True)


# ===================================================================
# PAGE: AUDIT TRAIL
# ===================================================================
elif page == "Audit Trail":
    render_workspace_header("Audit Trail", "DIB Assurance Hub / Intelligence & Admin / Immutable Change Ledger", user=current_user)
    f1, f2, f3 = st.columns(3)
    actions = ["All"] + [r["action"] for r in query_all("SELECT DISTINCT action FROM audit_logs ORDER BY action")]
    entities = ["All"] + [r["entity_type"] for r in query_all("SELECT DISTINCT entity_type FROM audit_logs ORDER BY entity_type")]
    with f1:
        a_fil = st.selectbox("Action Filter", actions)
    with f2:
        e_fil = st.selectbox("Entity Filter", entities)
    with f3:
        q_fil = st.text_input("Search Audit Logs", placeholder="User, summary, before/after...")

    logs = governance.get_audit_logs(current_user, limit=300, action_filter=a_fil, entity_filter=e_fil, search_query=q_fil)
    st.dataframe(
        pd.DataFrame([{k: l[k] for k in ("id", "timestamp", "username", "user_role", "module", "record_id", "action", "change_summary", "status")} for l in logs]) if logs else pd.DataFrame(),
        use_container_width=True,
        hide_index=True,
    )
    if logs:
        with st.expander("Inspect Before / After Value Diff for an Audit Event"):
            ev_labels = [f"#{l['id']} — {l['action']} ({l['entity_type']} #{l['record_id']}) by {l['username']}" for l in logs[:60]]
            pick = st.selectbox("Select Audit Event", ev_labels)
            ev = logs[ev_labels.index(pick)]
            d_left, d_right = st.columns(2)
            with d_left:
                st.markdown("**Previous Value**")
                st.code(ev.get("previous_value") or "null", language="json")
            with d_right:
                st.markdown("**New Value**")
                st.code(ev.get("new_value") or "null", language="json")


# ===================================================================
# PAGE: USER & GOVERNANCE ADMIN
# ===================================================================
elif page == "User & Governance Admin":
    render_workspace_header("User & Governance Admin", "DIB Assurance Hub / Intelligence & Admin / Access & DB Control", user=current_user)
    auth.require_permission(current_user, "settings.manage")
    t1, t2, t3 = st.tabs(["User & Role Directory", "Governance & Risk Thresholds", "Database Migration & Backups"])
    with t1:
        users = auth.list_users(current_user)
        st.dataframe(pd.DataFrame(users) if users else pd.DataFrame(), use_container_width=True, hide_index=True)
        depts = query_all("SELECT id, name FROM departments ORDER BY id")
        with st.form("admin_create_user_form"):
            st.markdown("#### Create New User")
            c1, c2 = st.columns(2)
            with c1:
                fn = st.text_input("Full Name")
                un = st.text_input("Username")
                em = st.text_input("Email")
            with c2:
                rl = st.selectbox("Role", ["Employee", "Security Manager", "Auditor", "Administrator"])
                dp = st.selectbox("Department", [d["name"] for d in depts])
                pw = st.text_input("Temporary Password", type="password")
            act_now = st.checkbox("Activate immediately (bypass registration ack)")
            if st.form_submit_button("Create User", type="primary"):
                try:
                    did = next(d["id"] for d in depts if d["name"] == dp)
                    auth.admin_create_user(current_user, un, em, fn, pw, rl, did, activate_immediately=act_now)
                    st.success("User created.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with t2:
        th = assurance.get_risk_thresholds()
        allow_self = governance.get_allow_self_approval()
        with st.form("gov_settings_form"):
            sa = st.checkbox("Allow Administrator Self-Approval", value=allow_self)
            c1, c2, c3 = st.columns(3)
            with c1:
                m_th = st.number_input("Medium Threshold", 1, 20, th["medium"])
            with c2:
                h_th = st.number_input("High Threshold", 2, 24, th["high"])
            with c3:
                c_th = st.number_input("Critical Threshold", 3, 25, th["critical"])
            if st.form_submit_button("Save Governance Settings", type="primary"):
                try:
                    governance.set_allow_self_approval(current_user, sa)
                    assurance.update_risk_thresholds(current_user, int(c_th), int(h_th), int(m_th))
                    st.success("Governance settings updated.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with t3:
        state = inspect_database_state()
        st.json(state)
        db_file = Path(get_db_path())
        if st.button("Create Timestamped Backup Now", type="primary"):
            bp = create_timestamped_backup(reason="manual_admin")
            if bp:
                st.success(f"Backup created: `{bp.name}`")
        if db_file.exists():
            st.download_button(
                "Download Current SQLite Database (.db)",
                data=db_file.read_bytes(),
                file_name="cybr201.db",
                mime="application/octet-stream",
            )

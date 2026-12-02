"""
Core Information Assurance modules for DIB Assurance Hub:
- Organization, Departments & Assets
- Evidence Repository (type/size validation, SHA-256 integrity, asset/control linking)
- Automated Security Assessment Engine (preserving existing CYBR201 check rules)
- Risk & Findings Management (5x5 Risk Matrix, configurable thresholds)
- Monitoring & Incident Management (timeline, response tracking, no auto-closure)
- Remediation & Retesting (authorized finding closure, overdue tracking)
- Assurance Reports (TXT, CSV, ReportLab PDF with real DB data)
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

try:
    import pandas as pd  # type: ignore
except ImportError:
    pd = None

from auth import record_audit_event, require_permission
from db import query_all, query_df, query_one, transaction, utc_now_iso

ALLOWED_EVIDENCE_EXTENSIONS = {"csv", "txt", "json", "log"}
MAX_EVIDENCE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB per file


def get_risk_thresholds(db_path: Optional[str] = None) -> dict[str, int]:
    rows = query_all(
        "SELECT setting_key, setting_value FROM platform_settings WHERE setting_key LIKE 'risk_threshold_%'",
        db_path=db_path,
    )
    mapping = {r["setting_key"]: int(r["setting_value"]) for r in rows if str(r["setting_value"]).isdigit()}
    return {
        "critical": mapping.get("risk_threshold_critical", 20),
        "high": mapping.get("risk_threshold_high", 12),
        "medium": mapping.get("risk_threshold_medium", 6),
    }


def classify_risk_level(score: int, thresholds: Optional[dict[str, int]] = None) -> str:
    th = thresholds or {"critical": 20, "high": 12, "medium": 6}
    if score >= th["critical"]:
        return "Critical"
    if score >= th["high"]:
        return "High"
    if score >= th["medium"]:
        return "Medium"
    return "Low"


def update_risk_thresholds(
    actor: dict[str, Any],
    critical: int,
    high: int,
    medium: int,
    db_path: Optional[str] = None,
) -> None:
    admin = require_permission(actor, "settings.manage", db_path=db_path)
    if not (1 <= medium < high < critical <= 25):
        raise ValueError("Thresholds must satisfy 1 <= Medium < High < Critical <= 25.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        for key, val in [
            ("risk_threshold_critical", critical),
            ("risk_threshold_high", high),
            ("risk_threshold_medium", medium),
        ]:
            conn.execute(
                """
                INSERT INTO platform_settings (setting_key, setting_value, updated_by, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET
                    setting_value = excluded.setting_value,
                    updated_by = excluded.updated_by,
                    updated_at = excluded.updated_at
                """,
                (key, str(val), admin["id"], now),
            )
        record_audit_event(
            action="RISK_THRESHOLDS_UPDATED",
            entity_type="PlatformSetting",
            entity_id="risk_thresholds",
            change_summary=f"Updated risk thresholds: Medium>={medium}, High>={high}, Critical>={critical}.",
            status="Success",
            actor=admin,
            conn=conn,
        )


# -------------------------------------------------------------------
# Organization, Departments & Assets
# -------------------------------------------------------------------
def _opt_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def add_organization(
    actor: dict[str, Any],
    name: str,
    description: str,
    industry: str = "",
    country: str = "",
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "org.manage", db_path=db_path)
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Organization name is required.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO organizations (name, description, industry, country, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (clean_name, description.strip(), industry.strip(), country.strip(), now, now),
        )
        org_id = cur.lastrowid
        new_row = dict(conn.execute("SELECT * FROM organizations WHERE id = ?", (org_id,)).fetchone())
        record_audit_event(
            action="ORGANIZATION_CREATED",
            entity_type="Organization",
            entity_id=org_id,
            change_summary=f"Added organization '{clean_name}'.",
            status="Success",
            actor=user,
            conn=conn,
            module="Organization & Departments",
            record_id=org_id,
            new_value=new_row,
        )
    return org_id


def update_organization(
    actor: dict[str, Any],
    org_id: int,
    name: str,
    description: str = "",
    industry: str = "",
    country: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "org.manage", db_path=db_path)
    existing = query_one("SELECT * FROM organizations WHERE id = ?", (org_id,), db_path=db_path)
    if not existing:
        raise ValueError("Organization not found.")
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Organization name is required.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE organizations
            SET name = ?, description = ?, industry = ?, country = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (clean_name, description.strip(), industry.strip(), country.strip(), now, now, org_id),
        )
        updated = dict(conn.execute("SELECT * FROM organizations WHERE id = ?", (org_id,)).fetchone())
        record_audit_event(
            action="ORGANIZATION_UPDATED",
            entity_type="Organization",
            entity_id=org_id,
            change_summary=f"Updated organization #{org_id} ('{clean_name}').",
            status="Success",
            actor=user,
            conn=conn,
            module="Organization & Departments",
            record_id=org_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def add_department(
    actor: dict[str, Any],
    name: str,
    organization_id: int,
    head_of_department: str = "",
    description: str = "",
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "org.manage", db_path=db_path)
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Department name is required.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO departments (name, organization_id, head_of_department, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (clean_name, organization_id, head_of_department.strip(), description.strip(), now, now),
        )
        dept_id = cur.lastrowid
        new_row = dict(conn.execute("SELECT * FROM departments WHERE id = ?", (dept_id,)).fetchone())
        record_audit_event(
            action="DEPARTMENT_CREATED",
            entity_type="Department",
            entity_id=dept_id,
            change_summary=f"Added department '{clean_name}' (org_id={organization_id}).",
            status="Success",
            actor=user,
            conn=conn,
            module="Organization & Departments",
            record_id=dept_id,
            new_value=new_row,
        )
    return dept_id


def update_department(
    actor: dict[str, Any],
    dept_id: int,
    name: str,
    organization_id: int,
    head_of_department: str = "",
    description: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "org.manage", db_path=db_path)
    existing = query_one("SELECT * FROM departments WHERE id = ?", (dept_id,), db_path=db_path)
    if not existing:
        raise ValueError("Department not found.")
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Department name is required.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE departments
            SET name = ?, organization_id = ?, head_of_department = ?, description = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (clean_name, int(organization_id), head_of_department.strip(), description.strip(), now, now, dept_id),
        )
        updated = dict(conn.execute("SELECT * FROM departments WHERE id = ?", (dept_id,)).fetchone())
        record_audit_event(
            action="DEPARTMENT_UPDATED",
            entity_type="Department",
            entity_id=dept_id,
            change_summary=f"Updated department #{dept_id} ('{clean_name}').",
            status="Success",
            actor=user,
            conn=conn,
            module="Organization & Departments",
            record_id=dept_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def add_asset(
    actor: dict[str, Any],
    name: str,
    department_id: int,
    owner: str,
    classification: str,
    criticality: str,
    description: str,
    acquisition_date: Optional[str] = None,
    last_review_date: Optional[str] = None,
    next_review_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "asset.manage", db_path=db_path)
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Asset name is required.")
    dup = query_one(
        "SELECT id FROM assets WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))",
        (clean_name,),
        db_path=db_path,
    )
    if dup:
        raise ValueError(f"Asset '{clean_name}' already exists (ID: {dup['id']}).")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO assets (
                name, department_id, owner, classification, criticality, description,
                acquisition_date, last_review_date, next_review_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_name, department_id, owner.strip(), classification, criticality, description.strip(),
                _opt_str(acquisition_date), _opt_str(last_review_date), _opt_str(next_review_date), now, now,
            ),
        )
        asset_id = cur.lastrowid
        new_row = dict(conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone())
        record_audit_event(
            action="ASSET_CREATED",
            entity_type="Asset",
            entity_id=asset_id,
            change_summary=f"Added asset '{clean_name}' ({classification}, {criticality}).",
            status="Success",
            actor=user,
            conn=conn,
            module="Assets & Systems",
            record_id=asset_id,
            new_value=new_row,
        )
    return asset_id


def update_asset(
    actor: dict[str, Any],
    asset_id: int,
    name: str,
    department_id: int,
    owner: str,
    classification: str,
    criticality: str,
    description: str = "",
    acquisition_date: Optional[str] = None,
    last_review_date: Optional[str] = None,
    next_review_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "asset.manage", db_path=db_path)
    existing = query_one("SELECT * FROM assets WHERE id = ?", (asset_id,), db_path=db_path)
    if not existing:
        raise ValueError("Asset not found.")
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Asset name is required.")
    dup = query_one(
        "SELECT id FROM assets WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) AND id != ?",
        (clean_name, asset_id),
        db_path=db_path,
    )
    if dup:
        raise ValueError(f"Another asset named '{clean_name}' already exists (ID: {dup['id']}).")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE assets
            SET name = ?, department_id = ?, owner = ?, classification = ?, criticality = ?,
                description = ?, acquisition_date = ?, last_review_date = ?, next_review_date = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                clean_name, int(department_id), owner.strip(), classification, criticality,
                description.strip(), _opt_str(acquisition_date), _opt_str(last_review_date),
                _opt_str(next_review_date), now, now, asset_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone())
        record_audit_event(
            action="ASSET_UPDATED",
            entity_type="Asset",
            entity_id=asset_id,
            change_summary=f"Updated asset #{asset_id} ('{clean_name}').",
            status="Success",
            actor=user,
            conn=conn,
            module="Assets & Systems",
            record_id=asset_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def link_asset_to_control(
    actor: dict[str, Any],
    control_id: int,
    asset_id: int,
    db_path: Optional[str] = None,
) -> None:
    user = require_permission(actor, "asset.manage", db_path=db_path)
    now = utc_now_iso()
    with transaction(db_path) as conn:
        try:
            conn.execute(
                "INSERT INTO control_assets (control_id, asset_id, linked_date) VALUES (?, ?, ?)",
                (control_id, asset_id, now),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("This asset is already linked to the selected control.") from exc
        record_audit_event(
            action="ASSET_CONTROL_LINKED",
            entity_type="ControlAsset",
            entity_id=f"{control_id}:{asset_id}",
            change_summary=f"Linked asset #{asset_id} to control #{control_id}.",
            status="Success",
            actor=user,
            conn=conn,
        )


# -------------------------------------------------------------------
# Evidence Upload (Secure validation + SHA-256) & Assessments
# -------------------------------------------------------------------
def sanitize_filename(raw_name: str) -> str:
    if not raw_name or "\x00" in raw_name:
        raise ValueError("Invalid file name.")
    base = Path(raw_name).name.strip()
    if not base or base in (".", "..") or ".." in raw_name:
        raise ValueError("Unsafe file name rejected.")
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return clean


def upload_evidence(
    actor: dict[str, Any],
    raw_filename: str,
    raw_bytes: bytes,
    evidence_code: str = "",
    asset_id: Optional[int] = None,
    control_id: Optional[int] = None,
    collection_date: Optional[str] = None,
    description: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "evidence.upload", db_path=db_path)
    filename = sanitize_filename(raw_filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise ValueError(
            f"Unsupported evidence file type '.{ext}'. Allowed types: {', '.join(sorted(ALLOWED_EVIDENCE_EXTENSIONS))}."
        )
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_EVIDENCE_SIZE_BYTES:
        raise ValueError(f"File exceeds maximum allowed size of {MAX_EVIDENCE_SIZE_BYTES // (1024 * 1024)} MB.")

    existing = query_one("SELECT id FROM evidence WHERE filename = ?", (filename,), db_path=db_path)
    if existing:
        raise ValueError(f"Evidence file '{filename}' is already imported (ID: {existing['id']}).")

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    content_text = raw_bytes.decode("utf-8", errors="replace")
    now = utc_now_iso()
    coll_date = (collection_date or now[:10]).strip()

    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO evidence (
                evidence_code, filename, evidence_type, upload_date, content,
                asset_id, control_id, collection_date, uploaded_by, uploaded_by_user_id,
                description, sha256_hash, file_size_bytes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                evidence_code.strip() or None,
                filename,
                ext,
                now,
                content_text,
                asset_id,
                control_id,
                coll_date,
                user["username"],
                user["id"],
                description.strip(),
                sha256_hash,
                len(raw_bytes),
            ),
        )
        ev_id = cur.lastrowid
        if not evidence_code.strip():
            conn.execute("UPDATE evidence SET evidence_code = ? WHERE id = ?", (f"EV-{ev_id:03d}", ev_id))
        record_audit_event(
            action="EVIDENCE_UPLOADED",
            entity_type="Evidence",
            entity_id=ev_id,
            change_summary=f"Uploaded evidence '{filename}' ({len(raw_bytes)} bytes, sha256={sha256_hash[:12]}...).",
            status="Success",
            actor=user,
            conn=conn,
            module="Evidence Repository",
            record_id=ev_id,
        )

    res = query_one("SELECT * FROM evidence WHERE id = ?", (ev_id,), db_path=db_path)
    assert res is not None
    return res


def update_evidence_metadata(
    actor: dict[str, Any],
    evidence_id: int,
    evidence_code: str = "",
    asset_id: Optional[int] = None,
    control_id: Optional[int] = None,
    collection_date: Optional[str] = None,
    description: str = "",
    last_review_date: Optional[str] = None,
    next_review_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Update evidence linkage/metadata/review dates while preserving raw file content & SHA-256."""
    user = require_permission(actor, "evidence.upload", db_path=db_path)
    existing = query_one("SELECT * FROM evidence WHERE id = ?", (evidence_id,), db_path=db_path)
    if not existing:
        raise ValueError("Evidence record not found.")
    now = utc_now_iso()
    code_clean = _opt_str(evidence_code) or existing.get("evidence_code") or f"EV-{evidence_id:03d}"
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE evidence
            SET evidence_code = ?, asset_id = ?, control_id = ?, collection_date = ?,
                description = ?, last_review_date = ?, next_review_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                code_clean,
                int(asset_id) if asset_id else None,
                int(control_id) if control_id else None,
                _opt_str(collection_date),
                description.strip(),
                _opt_str(last_review_date),
                _opt_str(next_review_date),
                now,
                evidence_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM evidence WHERE id = ?", (evidence_id,)).fetchone())
        prev_meta = {k: existing.get(k) for k in ("evidence_code", "asset_id", "control_id", "collection_date", "description", "last_review_date", "next_review_date")}
        new_meta = {k: updated.get(k) for k in ("evidence_code", "asset_id", "control_id", "collection_date", "description", "last_review_date", "next_review_date")}
        record_audit_event(
            action="EVIDENCE_UPDATED",
            entity_type="Evidence",
            entity_id=evidence_id,
            change_summary=f"Updated evidence #{evidence_id} metadata ('{existing['filename']}').",
            status="Success",
            actor=user,
            conn=conn,
            module="Evidence Repository",
            record_id=evidence_id,
            previous_value=prev_meta,
            new_value=new_meta,
        )
    return updated


def record_manual_assessment(
    actor: dict[str, Any],
    control_id: int,
    evidence_id: int,
    result: str,
    notes: str,
    assessment_date: Optional[str] = None,
    testing_start_date: Optional[str] = None,
    testing_completion_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "assessment.run", db_path=db_path)
    if result not in ("PASS", "FAIL", "NOT ASSESSED", "NOT APPLICABLE"):
        raise ValueError("Invalid assessment result.")
    now = utc_now_iso()
    adate = _opt_str(assessment_date) or now
    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO assessments (
                control_id, evidence_id, result, assessment_date, notes, assessed_by,
                assessment_mode, testing_start_date, testing_completion_date, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'Manual', ?, ?, ?, ?)
            """,
            (
                control_id, evidence_id, result, adate, notes.strip(), user["id"],
                _opt_str(testing_start_date), _opt_str(testing_completion_date), now, now,
            ),
        )
        aid = cur.lastrowid
        new_row = dict(conn.execute("SELECT * FROM assessments WHERE id = ?", (aid,)).fetchone())
        record_audit_event(
            action="ASSESSMENT_RECORDED",
            entity_type="Assessment",
            entity_id=aid,
            change_summary=f"Recorded manual assessment for control #{control_id}: {result}.",
            status=result,
            actor=user,
            conn=conn,
            module="Assessments",
            record_id=aid,
            new_value=new_row,
        )
    return aid


def update_assessment(
    actor: dict[str, Any],
    assessment_id: int,
    control_id: int,
    evidence_id: int,
    result: str,
    assessment_date: Optional[str] = None,
    testing_start_date: Optional[str] = None,
    testing_completion_date: Optional[str] = None,
    notes: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "assessment.run", db_path=db_path)
    existing = query_one("SELECT * FROM assessments WHERE id = ?", (assessment_id,), db_path=db_path)
    if not existing:
        raise ValueError("Assessment record not found.")
    if result not in ("PASS", "FAIL", "NOT ASSESSED", "NOT APPLICABLE"):
        raise ValueError("Invalid assessment result.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE assessments
            SET control_id = ?, evidence_id = ?, result = ?, assessment_date = ?,
                testing_start_date = ?, testing_completion_date = ?, notes = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                int(control_id), int(evidence_id), result,
                _opt_str(assessment_date) or existing.get("assessment_date") or now,
                _opt_str(testing_start_date), _opt_str(testing_completion_date),
                notes.strip(), now, now, assessment_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM assessments WHERE id = ?", (assessment_id,)).fetchone())
        record_audit_event(
            action="ASSESSMENT_UPDATED",
            entity_type="Assessment",
            entity_id=assessment_id,
            change_summary=f"Updated assessment #{assessment_id} ({result}).",
            status=result,
            actor=user,
            conn=conn,
            module="Assessments",
            record_id=assessment_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def run_automated_assessments(actor: dict[str, Any], db_path: Optional[str] = None) -> dict[str, Any]:
    """
    Execute the existing four CYBR201 automated evidence checks without fabricating results.
    Records all results in assessments and logs audit events.
    """
    user = require_permission(actor, "assessment.run", db_path=db_path)

    rules = [
        {
            "control": "IA-AC-01",
            "evidence": "Task4_Password_Lockout_Retest.txt",
            "title": "Password and Account Lockout",
            "check": "password",
        },
        {
            "control": "IA-AC-02",
            "evidence": "ACC-13_Former_Employee_Disabled.csv",
            "title": "Former Employee Account Control",
            "check": "former",
        },
        {
            "control": "IA-AU-01",
            "evidence": "ACC-11_Logon_Audit_Verification.txt",
            "title": "Logon Security Auditing",
            "check": "audit",
        },
        {
            "control": "IA-NW-02",
            "evidence": "Task5_Firewall_Logging_Retest.txt",
            "title": "Firewall Connection Logging",
            "check": "firewall",
        },
    ]

    run_timestamp = utc_now_iso()
    outcomes: list[dict[str, Any]] = []
    passed = 0
    failed = 0
    skipped = 0

    with transaction(db_path) as conn:
        for rule in rules:
            control_row = conn.execute(
                "SELECT id FROM controls WHERE control_code = ?",
                (rule["control"],),
            ).fetchone()
            evidence_row = conn.execute(
                "SELECT id, content FROM evidence WHERE filename = ?",
                (rule["evidence"],),
            ).fetchone()

            if not control_row or not evidence_row:
                skipped += 1
                outcomes.append(
                    {
                        "control": rule["control"],
                        "title": rule["title"],
                        "evidence": rule["evidence"],
                        "result": "SKIPPED",
                        "notes": "Required control or evidence file not present in database.",
                    }
                )
                continue

            control_id = int(control_row["id"])
            evidence_id = int(evidence_row["id"])
            content = str(evidence_row["content"] or "")
            lower = content.lower()
            result = "FAIL"
            notes = ""

            if rule["check"] == "password":
                def _num(pattern: str) -> Optional[int]:
                    m = re.search(pattern, content, re.I)
                    return int(m.group(1)) if m else None

                minimum = _num(r"Minimum password length:\s*(\d+)")
                history = _num(r"Password history:\s*(\d+)")
                threshold = _num(r"Account lockout threshold:\s*(\d+)")
                duration = _num(r"Lockout duration:\s*(\d+)")
                checks = [
                    minimum is not None and minimum >= 12,
                    history is not None and history >= 5,
                    threshold is not None and threshold <= 5,
                    duration is not None and duration >= 15,
                ]
                result = "PASS" if all(checks) and "retest result: pass" in lower else "FAIL"
                notes = (
                    f"Minimum length={minimum}; history={history}; "
                    f"lockout threshold={threshold}; duration={duration}. "
                    f"Automated policy checks: {sum(checks)}/4."
                )

            elif rule["check"] == "former":
                rows = [
                    line.strip().lower()
                    for line in content.splitlines()
                    if "dib_former" in line.lower()
                ]
                result = "PASS" if rows and all("false" in line for line in rows) else "FAIL"
                notes = "Checked dib_former account Enabled value in CSV evidence."

            elif rule["check"] == "audit":
                valid = "logon" in lower and "success and failure" in lower
                result = "PASS" if valid else "FAIL"
                notes = "Checked Logon auditing for both success and failure."

            elif rule["check"] == "firewall":
                profiles = re.split(r"(?=Name\s*:)", content)
                required = ["domain", "private", "public"]
                profile_results = {}
                for profile in required:
                    section = next(
                        (p for p in profiles if re.search(rf"Name\s*:\s*{profile}\b", p, re.I)),
                        "",
                    )
                    profile_results[profile] = (
                        bool(section)
                        and bool(re.search(r"Enabled\s*:\s*True", section, re.I))
                        and bool(re.search(r"LogAllowed\s*:\s*True", section, re.I))
                        and bool(re.search(r"LogBlocked\s*:\s*True", section, re.I))
                    )
                result = "PASS" if all(profile_results.values()) else "FAIL"
                notes = "Profile checks: " + ", ".join(f"{k}={v}" for k, v in profile_results.items())

            conn.execute(
                """
                INSERT INTO assessments (control_id, evidence_id, result, assessment_date, notes, assessed_by, assessment_mode)
                VALUES (?, ?, ?, ?, ?, ?, 'Automated')
                """,
                (control_id, evidence_id, result, run_timestamp, "Automated check: " + notes, user["id"]),
            )

            if result == "PASS":
                passed += 1
            else:
                failed += 1
                existing_f = conn.execute(
                    "SELECT id FROM findings WHERE control_id = ? AND title = ? AND UPPER(status) = 'OPEN'",
                    (control_id, rule["title"] + " - Automated Check"),
                ).fetchone()
                if not existing_f:
                    asset_row = conn.execute(
                        "SELECT asset_id FROM control_assets WHERE control_id = ? LIMIT 1",
                        (control_id,),
                    ).fetchone()
                    if asset_row:
                        conn.execute(
                            """
                            INSERT INTO findings
                            (title, control_id, asset_id, evidence_id, likelihood, impact, risk_score, risk_level, owner, status, created_at, updated_at)
                            VALUES (?, ?, ?, ?, 3, 4, 12, 'High', 'IT Security', 'Open', ?, ?)
                            """,
                            (
                                rule["title"] + " - Automated Check",
                                control_id,
                                int(asset_row["asset_id"]),
                                evidence_id,
                                run_timestamp,
                                run_timestamp,
                            ),
                        )

            outcomes.append(
                {
                    "control": rule["control"],
                    "title": rule["title"],
                    "evidence": rule["evidence"],
                    "result": result,
                    "notes": notes,
                }
            )

        record_audit_event(
            action="AUTOMATED_ASSESSMENT_EXECUTED",
            entity_type="Assessment",
            entity_id=run_timestamp,
            change_summary=f"Executed automated assessment: {passed} PASS, {failed} FAIL, {skipped} SKIPPED.",
            status="Success",
            actor=user,
            conn=conn,
        )

    return {"passed": passed, "failed": failed, "skipped": skipped, "outcomes": outcomes, "run_timestamp": run_timestamp}


def _get_open_findings_by_control(db_path: Optional[str] = None) -> dict[int, list[dict[str, Any]]]:
    rows = query_all(
        """
        SELECT id, finding_code, title, status, control_id, due_date, corrective_action
        FROM findings
        WHERE control_id IS NOT NULL AND UPPER(TRIM(status)) != 'CLOSED'
        ORDER BY id
        """,
        db_path=db_path,
    )
    grouped: dict[int, list[dict[str, Any]]] = {}
    for r in rows:
        cid = int(r["control_id"])
        grouped.setdefault(cid, []).append(r)
    return grouped


def get_control_assessment_comparison(db_path: Optional[str] = None) -> pd.DataFrame:
    """
    Show side-by-side comparison of:
    - Control governance status (Published/Approved/Draft)
    - Historical assessment count & prior result
    - Latest assessment result, date, evidence, notes, and any active exception findings
    """
    return query_df(
        """
        SELECT
            c.id AS control_id,
            c.control_code,
            c.title AS control_title,
            c.nist_function,
            c.status AS control_governance_status,
            COUNT(a.id) AS total_assessments,
            (
                SELECT a2.result FROM assessments a2
                WHERE a2.control_id = c.id
                ORDER BY a2.assessment_date DESC, a2.id DESC
                LIMIT 1
            ) AS latest_result,
            (
                SELECT a2.assessment_date FROM assessments a2
                WHERE a2.control_id = c.id
                ORDER BY a2.assessment_date DESC, a2.id DESC
                LIMIT 1
            ) AS latest_date,
            (
                SELECT e2.filename FROM assessments a2
                LEFT JOIN evidence e2 ON a2.evidence_id = e2.id
                WHERE a2.control_id = c.id
                ORDER BY a2.assessment_date DESC, a2.id DESC
                LIMIT 1
            ) AS latest_evidence,
            (
                SELECT a2.notes FROM assessments a2
                WHERE a2.control_id = c.id
                ORDER BY a2.assessment_date DESC, a2.id DESC
                LIMIT 1
            ) AS latest_notes,
            (
                SELECT a3.result FROM assessments a3
                WHERE a3.control_id = c.id
                ORDER BY a3.assessment_date DESC, a3.id DESC
                LIMIT 1 OFFSET 1
            ) AS previous_result,
            (
                SELECT COUNT(*) FROM findings f
                WHERE f.control_id = c.id AND UPPER(TRIM(f.status)) != 'CLOSED'
            ) AS open_exceptions_count,
            (
                SELECT GROUP_CONCAT(COALESCE(f.finding_code, 'FND-' || f.id) || ' (' || f.status || ')', '; ')
                FROM findings f
                WHERE f.control_id = c.id AND UPPER(TRIM(f.status)) != 'CLOSED'
            ) AS open_exceptions_summary
        FROM controls c
        LEFT JOIN assessments a ON c.id = a.control_id
        GROUP BY c.id, c.control_code, c.title, c.nist_function, c.status
        ORDER BY c.control_code
        """,
        db_path=db_path,
    )


# -------------------------------------------------------------------
# Risk Register (Dedicated Risks CRUD)
# -------------------------------------------------------------------
def create_risk(
    actor: dict[str, Any],
    title: str,
    description: str = "",
    category: str = "Operational",
    asset_id: Optional[int] = None,
    control_id: Optional[int] = None,
    likelihood: int = 3,
    impact: int = 3,
    treatment_strategy: str = "Mitigate",
    owner: str = "",
    status: str = "Open",
    identified_date: Optional[str] = None,
    review_date: Optional[str] = None,
    target_resolution_date: Optional[str] = None,
    risk_code: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "finding.manage", db_path=db_path)
    if not (title or "").strip() or not (owner or "").strip():
        raise ValueError("Risk title and owner are required.")
    if not (1 <= int(likelihood) <= 5 and 1 <= int(impact) <= 5):
        raise ValueError("Likelihood and Impact must be between 1 and 5.")
    if status not in ("Open", "Mitigating", "Accepted", "Closed"):
        raise ValueError("Risk status must be Open, Mitigating, Accepted, or Closed.")

    score = int(likelihood) * int(impact)
    lvl = classify_risk_level(score, get_risk_thresholds(db_path=db_path))
    now = utc_now_iso()
    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO risks (
                risk_code, title, description, category, asset_id, control_id,
                likelihood, impact, risk_score, risk_level, treatment_strategy, owner,
                status, identified_date, review_date, target_resolution_date,
                created_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _opt_str(risk_code), title.strip(), description.strip(), category.strip() or "Operational",
                int(asset_id) if asset_id else None, int(control_id) if control_id else None,
                int(likelihood), int(impact), score, lvl, treatment_strategy.strip() or "Mitigate",
                owner.strip(), status, _opt_str(identified_date) or now[:10],
                _opt_str(review_date), _opt_str(target_resolution_date), user["id"], now, now,
            ),
        )
        rid = cur.lastrowid
        rcode = _opt_str(risk_code) or f"RSK-{rid:03d}"
        conn.execute("UPDATE risks SET risk_code = ? WHERE id = ?", (rcode, rid))
        new_row = dict(conn.execute("SELECT * FROM risks WHERE id = ?", (rid,)).fetchone())
        record_audit_event(
            action="RISK_CREATED",
            entity_type="Risk",
            entity_id=rid,
            change_summary=f"Created risk {rcode}: '{title.strip()}' (Score {score}/25 - {lvl}).",
            status=status,
            actor=user,
            conn=conn,
            module="Risk Register",
            record_id=rid,
            new_value=new_row,
        )
    return new_row


def update_risk(
    actor: dict[str, Any],
    risk_id: int,
    title: str,
    description: str = "",
    category: str = "Operational",
    asset_id: Optional[int] = None,
    control_id: Optional[int] = None,
    likelihood: int = 3,
    impact: int = 3,
    treatment_strategy: str = "Mitigate",
    owner: str = "",
    status: str = "Open",
    identified_date: Optional[str] = None,
    review_date: Optional[str] = None,
    target_resolution_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "finding.manage", db_path=db_path)
    existing = query_one("SELECT * FROM risks WHERE id = ?", (risk_id,), db_path=db_path)
    if not existing:
        raise ValueError("Risk not found.")
    if not (title or "").strip() or not (owner or "").strip():
        raise ValueError("Risk title and owner are required.")
    if not (1 <= int(likelihood) <= 5 and 1 <= int(impact) <= 5):
        raise ValueError("Likelihood and Impact must be between 1 and 5.")
    if status not in ("Open", "Mitigating", "Accepted", "Closed"):
        raise ValueError("Risk status must be Open, Mitigating, Accepted, or Closed.")

    score = int(likelihood) * int(impact)
    lvl = classify_risk_level(score, get_risk_thresholds(db_path=db_path))
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE risks
            SET title = ?, description = ?, category = ?, asset_id = ?, control_id = ?,
                likelihood = ?, impact = ?, risk_score = ?, risk_level = ?,
                treatment_strategy = ?, owner = ?, status = ?,
                identified_date = ?, review_date = ?, target_resolution_date = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                title.strip(), description.strip(), category.strip() or "Operational",
                int(asset_id) if asset_id else None, int(control_id) if control_id else None,
                int(likelihood), int(impact), score, lvl, treatment_strategy.strip() or "Mitigate",
                owner.strip(), status, _opt_str(identified_date), _opt_str(review_date),
                _opt_str(target_resolution_date), now, now, risk_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM risks WHERE id = ?", (risk_id,)).fetchone())
        record_audit_event(
            action="RISK_UPDATED",
            entity_type="Risk",
            entity_id=risk_id,
            change_summary=f"Updated risk #{risk_id} ({updated.get('risk_code')}): '{title.strip()}' ({score}/25 {lvl}, {status}).",
            status=status,
            actor=user,
            conn=conn,
            module="Risk Register",
            record_id=risk_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


# -------------------------------------------------------------------
# Findings, Risks & Remediation / Retesting
# -------------------------------------------------------------------
def create_finding(
    actor: dict[str, Any],
    title: str,
    control_id: int,
    asset_id: int,
    evidence_id: int,
    likelihood: int,
    impact: int,
    owner: str,
    description: str = "",
    corrective_action: str = "",
    due_date: str = "",
    discovery_date: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "finding.manage", db_path=db_path)
    if not title.strip() or not owner.strip():
        raise ValueError("Finding title and risk owner are required.")
    if not (1 <= int(likelihood) <= 5 and 1 <= int(impact) <= 5):
        raise ValueError("Likelihood and Impact must be between 1 and 5.")

    score = int(likelihood) * int(impact)
    thresholds = get_risk_thresholds(db_path=db_path)
    lvl = classify_risk_level(score, thresholds)
    now = utc_now_iso()

    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO findings (
                title, description, control_id, asset_id, evidence_id,
                likelihood, impact, risk_score, risk_level, owner,
                corrective_action, discovery_date, due_date, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', ?, ?)
            """,
            (
                title.strip(),
                description.strip(),
                control_id,
                asset_id,
                evidence_id,
                int(likelihood),
                int(impact),
                score,
                lvl,
                owner.strip(),
                corrective_action.strip(),
                _opt_str(discovery_date) or now[:10],
                _opt_str(due_date),
                now,
                now,
            ),
        )
        fid = cur.lastrowid
        fcode = f"FND-{fid:03d}"
        conn.execute("UPDATE findings SET finding_code = ? WHERE id = ?", (fcode, fid))
        new_row = dict(conn.execute("SELECT * FROM findings WHERE id = ?", (fid,)).fetchone())
        record_audit_event(
            action="FINDING_CREATED",
            entity_type="Finding",
            entity_id=fid,
            change_summary=f"Created finding {fcode}: '{title.strip()}' (Risk {score}/25 - {lvl}).",
            status="Open",
            actor=user,
            conn=conn,
            module="Findings",
            record_id=fid,
            new_value=new_row,
        )
    res = query_one("SELECT * FROM findings WHERE id = ?", (fid,), db_path=db_path)
    assert res is not None
    return res


def update_finding(
    actor: dict[str, Any],
    finding_id: int,
    title: str,
    control_id: int,
    asset_id: int,
    evidence_id: int,
    likelihood: int,
    impact: int,
    owner: str,
    status: str = "Open",
    description: str = "",
    corrective_action: str = "",
    discovery_date: Optional[str] = None,
    due_date: Optional[str] = None,
    closure_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "finding.manage", db_path=db_path)
    existing = query_one("SELECT * FROM findings WHERE id = ?", (finding_id,), db_path=db_path)
    if not existing:
        raise ValueError("Finding not found.")
    if not (title or "").strip() or not (owner or "").strip():
        raise ValueError("Finding title and owner are required.")
    if not (1 <= int(likelihood) <= 5 and 1 <= int(impact) <= 5):
        raise ValueError("Likelihood and Impact must be between 1 and 5.")
    if status not in ("Open", "In Remediation", "Closed"):
        raise ValueError("Finding status must be Open, In Remediation, or Closed.")
    if status == "Closed" and existing["status"] != "Closed":
        require_permission(actor, "finding.close", db_path=db_path)
        passed_retest = query_one(
            "SELECT id FROM retests WHERE finding_id = ? AND UPPER(result) = 'PASS' ORDER BY id DESC LIMIT 1",
            (finding_id,),
            db_path=db_path,
        )
        if not passed_retest:
            raise ValueError("Cannot change Finding status to Closed without a recorded PASS retest.")

    score = int(likelihood) * int(impact)
    lvl = classify_risk_level(score, get_risk_thresholds(db_path=db_path))
    now = utc_now_iso()
    eff_closure = _opt_str(closure_date) or (now[:10] if status == "Closed" else None)
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE findings
            SET title = ?, description = ?, control_id = ?, asset_id = ?, evidence_id = ?,
                likelihood = ?, impact = ?, risk_score = ?, risk_level = ?, owner = ?,
                corrective_action = ?, discovery_date = ?, due_date = ?, closure_date = ?,
                status = ?, closed_by = CASE WHEN ? = 'Closed' THEN COALESCE(closed_by, ?) ELSE NULL END,
                closed_at = CASE WHEN ? = 'Closed' THEN COALESCE(closed_at, ?) ELSE NULL END,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                title.strip(), description.strip(), int(control_id), int(asset_id), int(evidence_id),
                int(likelihood), int(impact), score, lvl, owner.strip(), corrective_action.strip(),
                _opt_str(discovery_date), _opt_str(due_date), eff_closure, status,
                status, user["id"], status, now, now, now, finding_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM findings WHERE id = ?", (finding_id,)).fetchone())
        record_audit_event(
            action="FINDING_UPDATED",
            entity_type="Finding",
            entity_id=finding_id,
            change_summary=f"Updated finding #{finding_id} ({updated.get('finding_code')}): '{title.strip()}' ({score}/25 {lvl}, {status}).",
            status=status,
            actor=user,
            conn=conn,
            module="Findings",
            record_id=finding_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def add_corrective_action(
    actor: dict[str, Any],
    finding_id: int,
    action_description: str,
    status: str,
    assigned_to: str = "",
    due_date: str = "",
    progress_notes: str = "",
    assigned_date: str = "",
    completion_date: str = "",
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "remediation.manage", db_path=db_path)
    if not action_description.strip():
        raise ValueError("Corrective action description is required.")
    if status not in ("Planned", "In Progress", "Completed"):
        raise ValueError("Invalid corrective action status.")
    now = utc_now_iso()
    comp_val = _opt_str(completion_date) or (now[:10] if status == "Completed" else None)
    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO corrective_actions
            (finding_id, action_description, status, assigned_to, assigned_date, due_date, completion_date, progress_notes, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                finding_id,
                action_description.strip(),
                status,
                assigned_to.strip(),
                _opt_str(assigned_date) or now[:10],
                _opt_str(due_date),
                comp_val,
                progress_notes.strip(),
                user["id"],
                now,
                now,
            ),
        )
        ca_id = cur.lastrowid
        conn.execute(
            "UPDATE findings SET corrective_action = ?, due_date = COALESCE(?, due_date), updated_at = ? WHERE id = ?",
            (action_description.strip(), _opt_str(due_date), now, finding_id),
        )
        new_row = dict(conn.execute("SELECT * FROM corrective_actions WHERE id = ?", (ca_id,)).fetchone())
        record_audit_event(
            action="CORRECTIVE_ACTION_SAVED",
            entity_type="CorrectiveAction",
            entity_id=ca_id,
            change_summary=f"Added corrective action #{ca_id} ({status}) for finding #{finding_id}.",
            status=status,
            actor=user,
            conn=conn,
            module="Remediation",
            record_id=ca_id,
            new_value=new_row,
        )
    return ca_id


def update_corrective_action_status(
    actor: dict[str, Any],
    action_id: int,
    new_status: str,
    progress_notes: str = "",
    db_path: Optional[str] = None,
) -> None:
    user = require_permission(actor, "remediation.manage", db_path=db_path)
    if new_status not in ("Planned", "In Progress", "Completed"):
        raise ValueError("Invalid status.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        row = conn.execute("SELECT * FROM corrective_actions WHERE id = ?", (action_id,)).fetchone()
        if not row:
            raise ValueError("Corrective action not found.")
        existing = dict(row)
        comp_date = existing.get("completion_date") or (now[:10] if new_status == "Completed" else None)
        if new_status != "Completed":
            comp_date = None
        conn.execute(
            """
            UPDATE corrective_actions
            SET status = ?,
                completion_date = ?,
                progress_notes = CASE WHEN ? != '' THEN ? ELSE progress_notes END,
                updated_at = ?
            WHERE id = ?
            """,
            (new_status, comp_date, progress_notes.strip(), progress_notes.strip(), now, action_id),
        )
        updated = dict(conn.execute("SELECT * FROM corrective_actions WHERE id = ?", (action_id,)).fetchone())
        record_audit_event(
            action="CORRECTIVE_ACTION_UPDATED",
            entity_type="CorrectiveAction",
            entity_id=action_id,
            change_summary=f"Updated corrective action #{action_id} to '{new_status}'.",
            status=new_status,
            actor=user,
            conn=conn,
            module="Remediation",
            record_id=action_id,
            previous_value=existing,
            new_value=updated,
        )


def update_corrective_action(
    actor: dict[str, Any],
    action_id: int,
    finding_id: int,
    action_description: str,
    status: str,
    assigned_to: str = "",
    assigned_date: Optional[str] = None,
    due_date: Optional[str] = None,
    completion_date: Optional[str] = None,
    progress_notes: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "remediation.manage", db_path=db_path)
    existing = query_one("SELECT * FROM corrective_actions WHERE id = ?", (action_id,), db_path=db_path)
    if not existing:
        raise ValueError("Corrective action not found.")
    if not (action_description or "").strip():
        raise ValueError("Action description is required.")
    if status not in ("Planned", "In Progress", "Completed"):
        raise ValueError("Invalid corrective action status.")
    now = utc_now_iso()
    comp_val = _opt_str(completion_date) or (now[:10] if status == "Completed" else None)
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE corrective_actions
            SET finding_id = ?, action_description = ?, status = ?, assigned_to = ?,
                assigned_date = ?, due_date = ?, completion_date = ?, progress_notes = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                int(finding_id), action_description.strip(), status, assigned_to.strip(),
                _opt_str(assigned_date), _opt_str(due_date), comp_val, progress_notes.strip(),
                now, now, action_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM corrective_actions WHERE id = ?", (action_id,)).fetchone())
        record_audit_event(
            action="CORRECTIVE_ACTION_UPDATED",
            entity_type="CorrectiveAction",
            entity_id=action_id,
            change_summary=f"Edited corrective action #{action_id} ({status}).",
            status=status,
            actor=user,
            conn=conn,
            module="Remediation",
            record_id=action_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def record_retest_and_review(
    actor: dict[str, Any],
    finding_id: int,
    result: str,
    evidence_id: int,
    notes: str,
    authorize_closure: bool = False,
    retest_date: Optional[str] = None,
    next_retest_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Record a retest result.
    - Requires a Completed corrective action first (preserving existing CYBR201 rule).
    - Closing a finding requires BOTH PASS retest AND explicit authorized review permission (`finding.close`).
    """
    user = require_permission(actor, "remediation.manage", db_path=db_path)
    if result not in ("PASS", "FAIL"):
        raise ValueError("Retest result must be PASS or FAIL.")

    completed = query_one(
        "SELECT id FROM corrective_actions WHERE finding_id = ? AND status = 'Completed'",
        (finding_id,),
        db_path=db_path,
    )
    if not completed:
        raise ValueError("Complete a corrective action before recording a retest.")

    if authorize_closure and result == "PASS":
        require_permission(actor, "finding.close", db_path=db_path)

    now = utc_now_iso()
    r_date = _opt_str(retest_date) or now
    new_finding_status = "Open"
    review_status = "Pending Authorized Closure"
    if result == "PASS" and authorize_closure:
        new_finding_status = "Closed"
        review_status = "Approved & Closed"
    elif result == "FAIL":
        review_status = "Failed Retest"

    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO retests
            (finding_id, result, evidence_id, retest_date, next_retest_date, notes, tested_by,
             authorized_reviewer_id, review_status, reviewed_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                finding_id,
                result,
                evidence_id,
                r_date,
                _opt_str(next_retest_date),
                notes.strip(),
                user["id"],
                user["id"] if (result == "PASS" and authorize_closure) else None,
                review_status,
                now if (result == "PASS" and authorize_closure) else None,
                now,
                now,
            ),
        )
        retest_id = cur.lastrowid

        if new_finding_status == "Closed":
            conn.execute(
                """
                UPDATE findings
                SET status = 'Closed', retest_results = ?, closure_date = COALESCE(closure_date, ?),
                    closed_by = ?, closed_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (f"PASS ({r_date})", now[:10], user["id"], now, now, finding_id),
            )
            record_audit_event(
                action="FINDING_CLOSED",
                entity_type="Finding",
                entity_id=finding_id,
                change_summary=f"Retest #{retest_id} PASSED and finding #{finding_id} closed by '{user['username']}'.",
                status="Closed",
                actor=user,
                conn=conn,
                module="Retesting",
                record_id=finding_id,
            )
        else:
            conn.execute(
                "UPDATE findings SET status = 'Open', retest_results = ?, updated_at = ? WHERE id = ?",
                (f"{result} ({r_date})", now, finding_id),
            )
            record_audit_event(
                action="RETEST_RECORDED",
                entity_type="Retest",
                entity_id=retest_id,
                change_summary=f"Recorded retest #{retest_id} ({result}) for finding #{finding_id}; status remains Open.",
                status=result,
                actor=user,
                conn=conn,
                module="Retesting",
                record_id=retest_id,
            )

    return {"retest_id": retest_id, "finding_status": new_finding_status, "review_status": review_status}


def update_retest(
    actor: dict[str, Any],
    retest_id: int,
    finding_id: int,
    result: str,
    evidence_id: int,
    retest_date: Optional[str] = None,
    next_retest_date: Optional[str] = None,
    notes: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "remediation.manage", db_path=db_path)
    existing = query_one("SELECT * FROM retests WHERE id = ?", (retest_id,), db_path=db_path)
    if not existing:
        raise ValueError("Retest record not found.")
    if result not in ("PASS", "FAIL"):
        raise ValueError("Retest result must be PASS or FAIL.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE retests
            SET finding_id = ?, result = ?, evidence_id = ?, retest_date = ?, next_retest_date = ?,
                notes = ?, created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                int(finding_id), result, int(evidence_id),
                _opt_str(retest_date) or existing.get("retest_date") or now,
                _opt_str(next_retest_date), notes.strip(), now, now, retest_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM retests WHERE id = ?", (retest_id,)).fetchone())
        record_audit_event(
            action="RETEST_UPDATED",
            entity_type="Retest",
            entity_id=retest_id,
            change_summary=f"Edited retest #{retest_id} ({result}).",
            status=result,
            actor=user,
            conn=conn,
            module="Retesting",
            record_id=retest_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def authorize_finding_closure(
    actor: dict[str, Any],
    finding_id: int,
    closure_notes: str = "",
    db_path: Optional[str] = None,
) -> None:
    """Close an Open finding only after verifying a PASS retest exists."""
    reviewer = require_permission(actor, "finding.close", db_path=db_path)
    passed_retest = query_one(
        "SELECT id FROM retests WHERE finding_id = ? AND UPPER(result) = 'PASS' ORDER BY id DESC LIMIT 1",
        (finding_id,),
        db_path=db_path,
    )
    if not passed_retest:
        raise ValueError("Finding cannot be closed without a recorded PASS retest.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            "UPDATE findings SET status = 'Closed', closure_date = COALESCE(closure_date, ?), closed_by = ?, closed_at = ?, updated_at = ? WHERE id = ?",
            (now[:10], reviewer["id"], now, now, finding_id),
        )
        conn.execute(
            "UPDATE retests SET authorized_reviewer_id = ?, review_status = 'Approved & Closed', reviewed_at = ?, updated_at = ? WHERE id = ?",
            (reviewer["id"], now, now, passed_retest["id"]),
        )
        record_audit_event(
            action="FINDING_CLOSED",
            entity_type="Finding",
            entity_id=finding_id,
            change_summary=f"Authorized closure of finding #{finding_id}: {closure_notes.strip() or 'Verified PASS retest'}",
            status="Closed",
            actor=reviewer,
            conn=conn,
            module="Findings",
            record_id=finding_id,
        )


# -------------------------------------------------------------------
# Incidents & Timeline (never auto-closes existing incidents)
# -------------------------------------------------------------------
def create_incident(
    actor: dict[str, Any],
    incident_code: str,
    title: str,
    severity: str,
    status: str,
    asset_id: int,
    evidence_id: int,
    description: str,
    assigned_owner: str = "",
    detection_date: str = "",
    response_actions: str = "",
    incident_date: str = "",
    resolution_date: str = "",
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "incident.manage", db_path=db_path)
    if not incident_code.strip() or not title.strip():
        raise ValueError("Incident ID and title are required.")
    now = utc_now_iso()
    det = _opt_str(detection_date) or now[:10]
    inc_d = _opt_str(incident_date) or det
    res_d = _opt_str(resolution_date) or (now[:10] if status in ("Resolved", "Closed") else None)
    closure = now[:10] if status in ("Resolved", "Closed") else None

    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO incidents
            (incident_code, title, severity, status, evidence_id, description, asset_id,
             incident_date, detection_date, resolution_date, assigned_owner, response_actions,
             closure_date, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_code.strip(),
                title.strip(),
                severity,
                status,
                evidence_id,
                description.strip(),
                asset_id,
                inc_d,
                det,
                res_d,
                assigned_owner.strip() or user["full_name"],
                response_actions.strip(),
                closure,
                user["id"],
                now,
                now,
            ),
        )
        inc_id = cur.lastrowid
        new_row = dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (inc_id,)).fetchone())
        record_audit_event(
            action="INCIDENT_CREATED",
            entity_type="Incident",
            entity_id=inc_id,
            change_summary=f"Created incident {incident_code.strip()}: '{title.strip()}' ({severity}, {status}).",
            status=status,
            actor=user,
            conn=conn,
            module="Incidents",
            record_id=inc_id,
            new_value=new_row,
        )
    return inc_id


def update_incident(
    actor: dict[str, Any],
    incident_id: int,
    incident_code: str,
    title: str,
    severity: str,
    status: str,
    asset_id: int,
    evidence_id: int,
    description: str = "",
    assigned_owner: str = "",
    response_actions: str = "",
    incident_date: Optional[str] = None,
    detection_date: Optional[str] = None,
    resolution_date: Optional[str] = None,
    closure_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "incident.manage", db_path=db_path)
    existing = query_one("SELECT * FROM incidents WHERE id = ?", (incident_id,), db_path=db_path)
    if not existing:
        raise ValueError("Incident not found.")
    if not (incident_code or "").strip() or not (title or "").strip():
        raise ValueError("Incident code and title are required.")
    now = utc_now_iso()
    eff_closure = _opt_str(closure_date) or (now[:10] if status in ("Resolved", "Closed") else None)
    eff_res = _opt_str(resolution_date) or (now[:10] if status in ("Resolved", "Closed") else None)
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE incidents
            SET incident_code = ?, title = ?, severity = ?, status = ?, asset_id = ?, evidence_id = ?,
                description = ?, assigned_owner = ?, response_actions = ?,
                incident_date = ?, detection_date = ?, resolution_date = ?, closure_date = ?,
                created_at = COALESCE(created_at, ?), updated_at = ?
            WHERE id = ?
            """,
            (
                incident_code.strip(), title.strip(), severity, status, int(asset_id), int(evidence_id),
                description.strip(), assigned_owner.strip(), response_actions.strip(),
                _opt_str(incident_date), _opt_str(detection_date), eff_res, eff_closure,
                now, now, incident_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone())
        record_audit_event(
            action="INCIDENT_EDITED",
            entity_type="Incident",
            entity_id=incident_id,
            change_summary=f"Edited incident #{incident_id} ({incident_code.strip()}): '{title.strip()}' ({severity}, {status}).",
            status=status,
            actor=user,
            conn=conn,
            module="Incidents",
            record_id=incident_id,
            previous_value=existing,
            new_value=updated,
        )
    return updated


def update_incident_and_timeline(
    actor: dict[str, Any],
    incident_id: int,
    new_status: str,
    timeline_action: str,
    response_actions: str = "",
    db_path: Optional[str] = None,
) -> None:
    user = require_permission(actor, "incident.manage", db_path=db_path)
    inc = query_one("SELECT * FROM incidents WHERE id = ?", (incident_id,), db_path=db_path)
    if not inc:
        raise ValueError("Incident not found.")
    if not timeline_action.strip():
        raise ValueError("Timeline action note is required.")

    now = utc_now_iso()
    closure = inc.get("closure_date")
    res_d = inc.get("resolution_date")
    if new_status in ("Resolved", "Closed"):
        if not closure:
            closure = now[:10]
        if not res_d:
            res_d = now[:10]
    else:
        closure = None

    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE incidents
            SET status = ?,
                response_actions = CASE WHEN ? != '' THEN ? ELSE response_actions END,
                resolution_date = ?,
                closure_date = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (new_status, response_actions.strip(), response_actions.strip(), res_d, closure, now, incident_id),
        )
        conn.execute(
            """
            INSERT INTO incident_timeline (incident_id, event_time, action, actor_username, status_after)
            VALUES (?, ?, ?, ?, ?)
            """,
            (incident_id, now, timeline_action.strip(), user["username"], new_status),
        )
        record_audit_event(
            action="INCIDENT_UPDATED",
            entity_type="Incident",
            entity_id=incident_id,
            change_summary=f"Incident {inc['incident_code']} updated to '{new_status}': {timeline_action.strip()}",
            status=new_status,
            actor=user,
            conn=conn,
            module="Incidents",
            record_id=incident_id,
            previous_value={"status": inc.get("status")},
            new_value={"status": new_status, "action": timeline_action.strip()},
        )


# -------------------------------------------------------------------
# Review Calendar & Expiry Alerts (strictly calculated from real dates)
# -------------------------------------------------------------------
def _parse_iso_date(raw: Any) -> Optional[date]:
    if not raw:
        return None
    s = str(raw).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def compute_control_testing_summary(db_path: Optional[str] = None) -> dict[str, Any]:
    """Summarize tested vs untested controls without counting untested controls as passed."""
    controls = query_all(
        "SELECT id, control_code, title, status FROM controls ORDER BY control_code",
        db_path=db_path,
    )
    latest_rows = query_all(
        """
        SELECT a.control_id, a.result, a.assessment_date, a.assessment_mode
        FROM assessments a
        JOIN (
            SELECT control_id, MAX(id) AS max_id
            FROM assessments
            WHERE control_id IS NOT NULL
            GROUP BY control_id
        ) latest ON a.id = latest.max_id
        """,
        db_path=db_path,
    )
    latest_by_control_id: dict[int, dict[str, Any]] = {
        int(r["control_id"]): r for r in latest_rows if r.get("control_id") is not None
    }
    total_controls = len(controls)
    tested_controls = 0
    untested_controls = 0
    passed_controls = 0
    failed_controls = 0
    untested_control_codes: list[str] = []
    published_untested_codes: list[str] = []

    for c in controls:
        cid = int(c["id"])
        latest = latest_by_control_id.get(cid)
        res = str((latest or {}).get("result") or "").strip().upper()
        if res in ("PASS", "FAIL"):
            tested_controls += 1
            if res == "PASS":
                passed_controls += 1
            else:
                failed_controls += 1
        else:
            untested_controls += 1
            untested_control_codes.append(c["control_code"])
            if c.get("status") == "Published":
                published_untested_codes.append(c["control_code"])

    control_pass_rate = round((passed_controls / tested_controls) * 100, 1) if tested_controls else 0.0
    coverage_pct = round((tested_controls / total_controls) * 100, 1) if total_controls else 0.0
    total_assessment_records = int(query_one("SELECT COUNT(*) AS n FROM assessments", db_path=db_path)["n"])
    passed_assessment_records = int(
        query_one("SELECT COUNT(*) AS n FROM assessments WHERE UPPER(TRIM(result)) = 'PASS'", db_path=db_path)["n"]
    )
    failed_assessment_records = int(
        query_one("SELECT COUNT(*) AS n FROM assessments WHERE UPPER(TRIM(result)) = 'FAIL'", db_path=db_path)["n"]
    )

    return {
        "total_controls": total_controls,
        "tested_controls": tested_controls,
        "untested_controls": untested_controls,
        "passed_controls": passed_controls,
        "failed_controls": failed_controls,
        "control_pass_rate": control_pass_rate,
        "coverage_pct": coverage_pct,
        "untested_control_codes": untested_control_codes,
        "published_untested_codes": published_untested_codes,
        "total_assessment_records": total_assessment_records,
        "passed_assessment_records": passed_assessment_records,
        "failed_assessment_records": failed_assessment_records,
        "latest_by_control_id": latest_by_control_id,
    }


def compute_validation_flags(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Return real data integrity & governance warning flags computed strictly from SQLite records."""
    flags: list[dict[str, Any]] = []
    ct = compute_control_testing_summary(db_path=db_path)
    # 1. Policy schedule / date inconsistency check (e.g. next_review_date earlier than effective_date)
    bad_pol_dates = query_all(
        """
        SELECT policy_code, title, effective_date, COALESCE(next_review_date, review_date) AS next_rev
        FROM policies
        WHERE status != 'Archived'
          AND effective_date IS NOT NULL
          AND COALESCE(next_review_date, review_date) IS NOT NULL
          AND COALESCE(next_review_date, review_date) < effective_date
        ORDER BY id
        """,
        db_path=db_path,
    )
    for bp in bad_pol_dates:
        pcode = bp.get("policy_code") or "Policy"
        flags.append({
            "id": f"policy-date-mismatch-{pcode}",
            "code": pcode,
            "module": "Policies",
            "title": "Policy Date Inconsistency Requires Administrator Review",
            "message": (
                f"{pcode} ({bp['title']}) has Effective Date {bp['effective_date']} later than "
                f"Next Review Date {bp['next_rev']}. Existing dates are preserved; administrator review is required."
            ),
            "severity": "Warning",
        })

    # 2. Partial assessment scope vs unresolved open/in-remediation findings
    open_by_ctrl = _get_open_findings_by_control(db_path=db_path)
    latest_map = ct.get("latest_by_control_id") or {}
    ctrl_code_map = {
        int(c["id"]): c["control_code"]
        for c in query_all("SELECT id, control_code FROM controls", db_path=db_path)
    }
    partial_notes: list[str] = []
    partial_codes: list[str] = []
    for cid, flist in open_by_ctrl.items():
        latest_res = str((latest_map.get(cid) or {}).get("result") or "").strip().upper()
        if latest_res == "PASS":
            ccode = ctrl_code_map.get(cid, f"CTL-{cid}")
            f_desc = ", ".join(f"{f.get('finding_code') or f['id']} ({f['status']})" for f in flist)
            partial_codes.append(f"{ccode} -> {f_desc}")
            partial_notes.append(f"{ccode} passed tested scope, while {f_desc} remains unresolved")
    if partial_notes:
        flags.append({
            "id": "partial-assessment-open-findings",
            "code": "; ".join(partial_codes),
            "module": "Assessments & Findings",
            "title": "Partial Assessment PASS Scope vs. Unresolved Findings",
            "message": (
                "Latest control PASS applies only to the tested scope and does not auto-close exceptions: "
                + "; ".join(partial_notes)
                + "."
            ),
            "severity": "Warning",
        })

    # 3. Published controls without verification evidence
    if ct["published_untested_codes"]:
        codes = ", ".join(ct["published_untested_codes"])
        flags.append({
            "id": "pub-untested-controls",
            "code": f"{len(ct['published_untested_codes'])} Controls",
            "module": "Security Controls",
            "title": "Published Controls Without Verification Evidence",
            "message": f"Governance status (Published/Approved/Under Review) does not prove operational compliance. Untested published controls: {codes}.",
            "severity": "Warning",
        })

    # 4. Overdue reviews & corrective actions
    alerts = compute_review_and_expiry_alerts(db_path=db_path)
    if alerts["counts"]["overdue_reviews"] > 0:
        overdue_labels = ", ".join(
            f"{it['code']} ({it['date_type']}: {it['due_date']})"
            for it in alerts["items"]
            if it["status"] in ("Overdue", "Expired")
        )
        flags.append({
            "id": "overdue-reviews",
            "code": f"{alerts['counts']['overdue_reviews']} Overdue",
            "module": "Review Calendar",
            "title": "Overdue Reviews, Corrective Actions & Remediation Deadlines",
            "message": f"Specific overdue items requiring attention: {overdue_labels}.",
            "severity": "Warning",
        })

    # 5. Policies awaiting sign-off
    pending_pols = query_all("SELECT policy_code, title FROM policies WHERE status = 'Under Review'", db_path=db_path)
    if pending_pols:
        flags.append({
            "id": "pending-policy-approvals",
            "code": ", ".join(p.get("policy_code") or "Policy" for p in pending_pols),
            "module": "Approvals",
            "title": "Policies Awaiting Governance Sign-Off",
            "message": f"{len(pending_pols)} policy submission(s) remain Under Review in the Approval Queue.",
            "severity": "Info",
        })

    # 6. Residual risk note for Mitigating risks linked to PASS controls
    mitigating_with_pass = query_all(
        """
        SELECT r.risk_code, c.control_code, r.target_resolution_date
        FROM risks r
        JOIN controls c ON r.control_id = c.id
        WHERE UPPER(TRIM(r.status)) = 'MITIGATING'
        ORDER BY r.risk_code
        """,
        db_path=db_path,
    )
    residual_links = []
    for mr in mitigating_with_pass:
        cid_match = next((k for k, v in ctrl_code_map.items() if v == mr["control_code"]), None)
        if cid_match and str((latest_map.get(cid_match) or {}).get("result") or "").upper() == "PASS":
            residual_links.append(f"{mr['risk_code']} ({mr['control_code']} PASS, target {mr.get('target_resolution_date') or 'TBD'})")
    if residual_links:
        flags.append({
            "id": "residual-risk-mitigating",
            "code": ", ".join(mr["risk_code"] for mr in mitigating_with_pass),
            "module": "Risk Register",
            "title": "Residual Risk Remains on Mitigating Risks Despite Control PASS",
            "message": "Passing control tests do not automatically close risks: " + "; ".join(residual_links) + ".",
            "severity": "Info",
        })

    # 7. Formally accepted risks
    accepted_risks = query_all("SELECT risk_code FROM risks WHERE status = 'Accepted'", db_path=db_path)
    if accepted_risks:
        flags.append({
            "id": "accepted-risks-noted",
            "code": ", ".join(r.get("risk_code") or "RSK" for r in accepted_risks),
            "module": "Risk Register",
            "title": "Formally Accepted Risks Classified Separately",
            "message": f"{len(accepted_risks)} risk(s) carry formal Accepted treatment status and remain tracked on periodic review separately from Open and Mitigating risks.",
            "severity": "Info",
        })
    return flags


def compute_review_and_expiry_alerts(db_path: Optional[str] = None) -> dict[str, Any]:
    """Inspect real date fields across all governance entities without inventing dates."""
    today = date.today()
    items: list[dict[str, Any]] = []

    def _classify(target_date: Optional[date], completed: bool = False, is_expiry: bool = False) -> tuple[str, str, Optional[int]]:
        if completed:
            return "Completed", "Completed", None
        if not target_date:
            return "Active", "Upcoming", None
        days = (target_date - today).days
        if days < 0:
            lbl = "Expired" if is_expiry else "Overdue"
            return lbl, lbl, days
        if days <= 7:
            return "Due Soon", "Due Soon (7d)", days
        if days <= 30:
            return "Due Soon", "Due Soon (30d)", days
        return "Active", "Upcoming", days

    for p in query_all("SELECT id, policy_code, title, status, policy_owner, review_date, next_review_date, expiry_date FROM policies WHERE status != 'Archived'", db_path=db_path):
        rev = _parse_iso_date(p.get("next_review_date") or p.get("review_date"))
        if rev:
            st_lbl, urg_lbl, days = _classify(rev)
            items.append({
                "module": "Policies",
                "entity_type": "Policy",
                "record_id": p["id"],
                "code": p.get("policy_code") or f"POL-{p['id']:03d}",
                "title": p["title"],
                "date_type": "Next Review Date",
                "date_field": "Next Review Date",
                "due_date": rev.isoformat(),
                "days_remaining": days,
                "status": st_lbl,
                "urgency": urg_lbl,
                "owner": p.get("policy_owner") or "IT Security",
            })
        exp = _parse_iso_date(p.get("expiry_date"))
        if exp:
            st_lbl, urg_lbl, days = _classify(exp, is_expiry=True)
            items.append({
                "module": "Policies",
                "entity_type": "Policy",
                "record_id": p["id"],
                "code": p.get("policy_code") or f"POL-{p['id']:03d}",
                "title": p["title"],
                "date_type": "Expiry Date",
                "date_field": "Expiry Date",
                "due_date": exp.isoformat(),
                "days_remaining": days,
                "status": st_lbl,
                "urgency": urg_lbl,
                "owner": p.get("policy_owner") or "IT Security",
            })

    for c in query_all("SELECT id, control_code, title, status, control_owner, next_testing_date, review_due_date FROM controls WHERE status != 'Archived'", db_path=db_path):
        for col, lbl in [("next_testing_date", "Next Control Test"), ("review_due_date", "Control Review Due")]:
            d = _parse_iso_date(c.get(col))
            if d:
                st_lbl, urg_lbl, days = _classify(d)
                items.append({
                    "module": "Security Controls",
                    "entity_type": "Control",
                    "record_id": c["id"],
                    "code": c["control_code"],
                    "title": c["title"],
                    "date_type": lbl,
                    "date_field": lbl,
                    "due_date": d.isoformat(),
                    "days_remaining": days,
                    "status": st_lbl,
                    "urgency": urg_lbl,
                    "owner": c.get("control_owner") or "IT Security",
                })

    for a in query_all("SELECT id, name, owner, next_review_date FROM assets", db_path=db_path):
        d = _parse_iso_date(a.get("next_review_date"))
        if d:
            st_lbl, urg_lbl, days = _classify(d)
            items.append({
                "module": "Assets & Systems",
                "entity_type": "Asset",
                "record_id": a["id"],
                "code": f"AST-{a['id']:03d}",
                "title": a["name"],
                "date_type": "Asset Review",
                "date_field": "Asset Review",
                "due_date": d.isoformat(),
                "days_remaining": days,
                "status": st_lbl,
                "urgency": urg_lbl,
                "owner": a.get("owner") or "IT Security",
            })

    for r in query_all("SELECT id, risk_code, title, status, owner, review_date, target_resolution_date FROM risks", db_path=db_path):
        is_closed = str(r.get("status") or "").lower() == "closed"
        for col, lbl in [("review_date", "Risk Review"), ("target_resolution_date", "Target Resolution")]:
            d = _parse_iso_date(r.get(col))
            if d:
                st_lbl, urg_lbl, days = _classify(d, completed=is_closed)
                items.append({
                    "module": "Risk Register",
                    "entity_type": "Risk",
                    "record_id": r["id"],
                    "code": r.get("risk_code") or f"RSK-{r['id']:03d}",
                    "title": r["title"],
                    "date_type": lbl,
                    "date_field": lbl,
                    "due_date": d.isoformat(),
                    "days_remaining": days,
                    "status": st_lbl,
                    "urgency": urg_lbl,
                    "owner": r.get("owner") or "IT Security",
                })

    for f in query_all("SELECT id, finding_code, title, status, owner, due_date FROM findings", db_path=db_path):
        d = _parse_iso_date(f.get("due_date"))
        if d:
            is_closed = str(f.get("status") or "").upper() == "CLOSED"
            st_lbl, urg_lbl, days = _classify(d, completed=is_closed)
            items.append({
                "module": "Findings",
                "entity_type": "Finding",
                "record_id": f["id"],
                "code": f.get("finding_code") or f"FND-{f['id']:03d}",
                "title": f["title"],
                "date_type": "Finding Remediation Due",
                "date_field": "Finding Remediation Due",
                "due_date": d.isoformat(),
                "days_remaining": days,
                "status": st_lbl,
                "urgency": urg_lbl,
                "owner": f.get("owner") or "IT Security",
            })

    for ca in query_all(
        "SELECT ca.id, ca.action_description, ca.status, ca.assigned_to, ca.due_date, f.finding_code FROM corrective_actions ca LEFT JOIN findings f ON ca.finding_id = f.id",
        db_path=db_path,
    ):
        d = _parse_iso_date(ca.get("due_date"))
        if d:
            is_done = str(ca.get("status") or "").lower() == "completed"
            st_lbl, urg_lbl, days = _classify(d, completed=is_done)
            items.append({
                "module": "Corrective Actions",
                "entity_type": "Action",
                "record_id": ca["id"],
                "code": ca.get("finding_code") or f"CA-{ca['id']:03d}",
                "title": ca["action_description"][:80],
                "date_type": "Action Due Date",
                "date_field": "Action Due Date",
                "due_date": d.isoformat(),
                "days_remaining": days,
                "status": st_lbl,
                "urgency": urg_lbl,
                "owner": ca.get("assigned_to") or "IT Security",
            })

    for rt in query_all(
        "SELECT r.id, r.next_retest_date, f.finding_code, f.title, f.owner FROM retests r LEFT JOIN findings f ON r.finding_id = f.id",
        db_path=db_path,
    ):
        d = _parse_iso_date(rt.get("next_retest_date"))
        if d:
            st_lbl, urg_lbl, days = _classify(d)
            items.append({
                "module": "Retesting",
                "entity_type": "Retest",
                "record_id": rt["id"],
                "code": rt.get("finding_code") or f"RT-{rt['id']:03d}",
                "title": rt.get("title") or f"Retest #{rt['id']}",
                "date_type": "Next Retest Date",
                "date_field": "Next Retest Date",
                "due_date": d.isoformat(),
                "days_remaining": days,
                "status": st_lbl,
                "urgency": urg_lbl,
                "owner": rt.get("owner") or "IT Security",
            })

    items.sort(key=lambda x: (x["days_remaining"] if x["days_remaining"] is not None else 99999, x["due_date"]))
    overdue = [i for i in items if i["status"] == "Overdue"]
    expired_policies = [i for i in items if i["status"] == "Expired"]
    due_7 = [i for i in items if i["status"] == "Due Soon" and i["days_remaining"] is not None and 0 <= i["days_remaining"] <= 7]
    due_30 = [i for i in items if i["status"] == "Due Soon" and i["days_remaining"] is not None and 0 <= i["days_remaining"] <= 30]
    upcoming_control_tests = [i for i in items if i["module"] == "Security Controls" and i["date_type"] == "Next Control Test" and i["status"] in ("Overdue", "Due Soon", "Active")]
    overdue_corrective_actions = [i for i in overdue if i["module"] == "Corrective Actions"]

    return {
        "counts": {
            "overdue_reviews": len(overdue) + len(expired_policies),
            "due_within_7_days": len(due_7),
            "due_within_30_days": len(due_30),
            "expired_policies": len(expired_policies),
            "upcoming_control_tests": len(upcoming_control_tests),
            "overdue_corrective_actions": len(overdue_corrective_actions),
        },
        "items": items,
    }


# -------------------------------------------------------------------
# Comprehensive Assurance Report Builder (TXT + PDF)
# -------------------------------------------------------------------
def build_assurance_report_payload(
    actor: dict[str, Any],
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Gather all real database records for Assurance Reports & log report generation."""
    user = require_permission(actor, "report.view", db_path=db_path)

    orgs = query_df("SELECT * FROM organizations", db_path=db_path)
    depts = query_df(
        """
        SELECT d.id, d.name AS department, o.name AS organization
        FROM departments d LEFT JOIN organizations o ON d.organization_id = o.id
        """,
        db_path=db_path,
    )
    assets = query_df(
        """
        SELECT a.id, a.name, d.name AS department, a.owner, a.classification, a.criticality
        FROM assets a LEFT JOIN departments d ON a.department_id = d.id
        ORDER BY a.id
        """,
        db_path=db_path,
    )
    policies = query_df(
        """
        SELECT id, policy_code, title, version_number, status, mandatory_acknowledgment,
               effective_date, next_review_date, policy_owner
        FROM policies ORDER BY id
        """,
        db_path=db_path,
    )
    controls = query_df(
        """
        SELECT c.id, c.control_code, c.title, c.nist_function, c.cis_mapping, c.version_number, c.status,
               c.next_testing_date, c.review_due_date,
               p.policy_code, p.title AS policy,
               (
                   SELECT a2.result FROM assessments a2
                   WHERE a2.control_id = c.id
                   ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
               ) AS latest_assessment_result,
               (
                   SELECT a2.assessment_date FROM assessments a2
                   WHERE a2.control_id = c.id
                   ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
               ) AS latest_assessment_date,
               (
                   SELECT COALESCE(GROUP_CONCAT(DISTINCT COALESCE(e3.evidence_code || ' ', '') || e3.filename), '')
                   FROM (
                       SELECT e2.id, e2.evidence_code, e2.filename
                       FROM evidence e2
                       WHERE e2.control_id = c.id
                       UNION
                       SELECT e4.id, e4.evidence_code, e4.filename
                       FROM assessments a4
                       JOIN evidence e4 ON a4.evidence_id = e4.id
                       WHERE a4.control_id = c.id
                   ) e3
               ) AS linked_evidence,
               (
                   SELECT COALESCE(GROUP_CONCAT(COALESCE(f2.finding_code, 'FND-' || f2.id) || ' (' || f2.status || ')', '; '), '')
                   FROM findings f2
                   WHERE f2.control_id = c.id AND UPPER(TRIM(f2.status)) != 'CLOSED'
               ) AS open_exceptions
        FROM controls c LEFT JOIN policies p ON c.policy_id = p.id
        ORDER BY c.control_code
        """,
        db_path=db_path,
    )
    evidence = query_df(
        """
        SELECT id, evidence_code, filename, evidence_type, collection_date, upload_date, uploaded_by, sha256_hash
        FROM evidence ORDER BY id DESC
        """,
        db_path=db_path,
    )
    assessments = query_df(
        """
        SELECT a.id, c.control_code, c.title AS control_title, e.filename AS evidence,
               a.result, a.assessment_mode, a.assessment_date, a.notes
        FROM assessments a
        LEFT JOIN controls c ON a.control_id = c.id
        LEFT JOIN evidence e ON a.evidence_id = e.id
        ORDER BY a.id DESC
        """,
        db_path=db_path,
    )
    findings = query_df(
        """
        SELECT f.id, f.finding_code, f.title, c.control_code, asst.name AS asset,
               f.likelihood, f.impact, f.risk_score, f.risk_level, f.owner, f.due_date, f.status,
               f.corrective_action,
               (
                   SELECT a2.result FROM assessments a2
                   WHERE a2.control_id = f.control_id
                   ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
               ) AS latest_control_result
        FROM findings f
        LEFT JOIN controls c ON f.control_id = c.id
        LEFT JOIN assets asst ON f.asset_id = asst.id
        ORDER BY f.risk_score DESC, f.id DESC
        """,
        db_path=db_path,
    )
    incidents = query_df(
        """
        SELECT i.id, i.incident_code, i.title, i.severity, i.status, i.detection_date,
               i.assigned_owner, asst.name AS affected_asset, i.closure_date
        FROM incidents i
        LEFT JOIN assets asst ON i.asset_id = asst.id
        ORDER BY i.id DESC
        """,
        db_path=db_path,
    )
    remediation = query_df(
        """
        SELECT ca.id, f.finding_code, f.title AS finding, ca.action_description, ca.assigned_to,
               ca.due_date, ca.status AS action_status, f.status AS finding_status
        FROM corrective_actions ca
        JOIN findings f ON ca.finding_id = f.id
        ORDER BY ca.id DESC
        """,
        db_path=db_path,
    )
    retests = query_df(
        """
        SELECT r.id, f.title AS finding, r.result, e.filename AS evidence,
               r.retest_date, r.review_status, r.notes, f.status AS finding_status
        FROM retests r
        LEFT JOIN findings f ON r.finding_id = f.id
        LEFT JOIN evidence e ON r.evidence_id = e.id
        ORDER BY r.id DESC
        """,
        db_path=db_path,
    )
    acks = query_df(
        """
        SELECT u.username, u.full_name, u.registration_status,
               p.policy_code, p.title AS policy_title, p.version_number AS current_version,
               pa.policy_version AS acknowledged_version, pa.acknowledgment_status, pa.acknowledged_at
        FROM users u
        LEFT JOIN policy_acknowledgments pa ON u.id = pa.user_id
        LEFT JOIN policies p ON pa.policy_id = p.id
        ORDER BY u.username
        """,
        db_path=db_path,
    )
    risks = query_df(
        """
        SELECT r.id, r.risk_code, r.title, r.description, r.category, a.name AS asset, c.control_code,
               r.likelihood, r.impact, r.risk_score, r.risk_level, r.treatment_strategy,
               r.owner, r.status, r.identified_date, r.review_date, r.target_resolution_date,
               (
                   SELECT a2.result FROM assessments a2
                   WHERE a2.control_id = r.control_id
                   ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
               ) AS control_latest_result,
               (
                   SELECT a2.assessment_date FROM assessments a2
                   WHERE a2.control_id = r.control_id
                   ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
               ) AS control_latest_date
        FROM risks r
        LEFT JOIN assets a ON r.asset_id = a.id
        LEFT JOIN controls c ON r.control_id = c.id
        ORDER BY r.risk_score DESC, r.id DESC
        """,
        db_path=db_path,
    )
    audit_summary = query_df(
        """
        SELECT action, status, COUNT(*) AS event_count
        FROM audit_logs
        GROUP BY action, status
        ORDER BY event_count DESC
        """,
        db_path=db_path,
    )

    def _to_records(val: Any) -> list[dict[str, Any]]:
        if val is None:
            return []
        if hasattr(val, "to_dict"):
            return val.to_dict("records")
        return list(val)

    risk_list = _to_records(risks)
    finding_list = _to_records(findings)
    incident_list = _to_records(incidents)

    ct_summary = compute_control_testing_summary(db_path=db_path)
    val_flags = compute_validation_flags(db_path=db_path)
    alerts = compute_review_and_expiry_alerts(db_path=db_path)

    open_only_risks = sum(1 for r in risk_list if str(r.get("status") or "").strip().upper() == "OPEN")
    mitigating_risks = sum(1 for r in risk_list if str(r.get("status") or "").strip().upper() == "MITIGATING")
    accepted_risks = sum(1 for r in risk_list if str(r.get("status") or "").strip().upper() == "ACCEPTED")
    closed_risks = sum(1 for r in risk_list if str(r.get("status") or "").strip().upper() == "CLOSED")
    open_risks = open_only_risks + mitigating_risks

    open_findings = sum(1 for f in finding_list if str(f.get("status") or "").strip().upper() == "OPEN")
    in_rem_findings = sum(1 for f in finding_list if str(f.get("status") or "").strip().upper() == "IN REMEDIATION")
    closed_findings = sum(1 for f in finding_list if str(f.get("status") or "").strip().upper() == "CLOSED")
    open_incidents = sum(1 for i in incident_list if str(i.get("status") or "").strip().upper() not in ("CLOSED", "RESOLVED"))

    active_users = query_all("SELECT id, username FROM users WHERE is_active = 1", db_path=db_path)
    pending_users = query_all("SELECT username FROM users WHERE is_active = 0 OR policies_acknowledged = 0", db_path=db_path)
    mandatory_pols = query_all(
        "SELECT id, policy_code, COALESCE(version_number, '1.0') AS ver FROM policies WHERE mandatory_acknowledgment = 1 AND status IN ('Published', 'Approved')",
        db_path=db_path,
    )
    ack_rate = 0.0
    if active_users and mandatory_pols:
        total_req = len(active_users) * len(mandatory_pols)
        done = 0
        for u_row in active_users:
            for mp in mandatory_pols:
                if query_one(
                    "SELECT 1 FROM policy_acknowledgments WHERE user_id = ? AND policy_id = ? AND policy_version = ? AND acknowledgment_status = 'Acknowledged'",
                    (u_row["id"], mp["id"], mp["ver"]),
                    db_path=db_path,
                ):
                    done += 1
        ack_rate = round((done / total_req) * 100, 1)

    return {
        "generated_by": user["username"],
        "generated_at": utc_now_iso(),
        "organizations": orgs,
        "departments": depts,
        "assets": assets,
        "policies": policies,
        "controls": controls,
        "evidence": evidence,
        "assessments": assessments,
        "risks": risks,
        "findings": findings,
        "incidents": incidents,
        "remediation": remediation,
        "corrective_actions": remediation,
        "retests": retests,
        "acknowledgments": acks,
        "audit_summary": audit_summary,
        "control_testing": ct_summary,
        "validation_flags": val_flags,
        "review_alerts": alerts,
        "summary": {
            "open_risks": open_risks,
            "open_only_risks": open_only_risks,
            "mitigating_risks": mitigating_risks,
            "accepted_risks": accepted_risks,
            "closed_risks": closed_risks,
            "open_findings": open_findings,
            "in_remediation_findings": in_rem_findings,
            "closed_findings": closed_findings,
            "open_incidents": open_incidents,
            "overdue_reviews": alerts["counts"]["overdue_reviews"],
            "overdue_corrective_actions": alerts["counts"]["overdue_corrective_actions"],
            "due_within_7_days": alerts["counts"]["due_within_7_days"],
            "due_within_30_days": alerts["counts"]["due_within_30_days"],
            "ack_rate": ack_rate,
            "active_users_count": len(active_users),
            "mandatory_policies_count": len(mandatory_pols),
            "mandatory_policy_codes": [mp.get("policy_code") or f"POL-{mp['id']}" for mp in mandatory_pols],
            "pending_ack_usernames": [pu["username"] for pu in pending_users],
        },
    }


def generate_pdf_report_bytes(
    actor: dict[str, Any],
    payload: dict[str, Any],
    db_path: Optional[str] = None,
) -> bytes:
    """Render an enterprise PDF Assurance Report using pure-Python pdf_builder and log audit trail."""
    user = require_permission(actor, "report.generate", db_path=db_path)
    from pdf_builder import build_assurance_pdf_bytes

    pdf_bytes = build_assurance_pdf_bytes(payload)

    record_audit_event(
        action="REPORT_GENERATED",
        entity_type="AssuranceReport",
        entity_id="PDF",
        change_summary=f"Generated PDF Organizational Assurance Report ({len(pdf_bytes)} bytes).",
        status="Success",
        actor=user,
        db_path=db_path,
    )
    return pdf_bytes

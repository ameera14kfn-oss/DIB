"""
Safe, idempotent SQLite schema inspection and migration engine for DIB Assurance Hub.

Design guarantees:
1. Never deletes existing tables or drops existing records.
2. Never resets IDs or overwrites existing evidence, assessments, findings,
   incidents, assets, policies, controls, actions, or retests.
3. Inspects actual sqlite_master & PRAGMA table_info before adding anything.
4. Creates a timestamped backup in backups/ before applying schema changes.
5. Uses atomic SQLite transactions and rolls back cleanly on error.
6. Repeatable (idempotent) across restarts and Streamlit reruns.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from db import BACKUPS_DIR, get_connection, get_db_path, utc_now_iso

MIGRATION_VERSION = "2026.11.dib_assurance_hub_v2"

ROLE_DEFINITIONS = [
    (
        "Administrator",
        "Full platform access: manage users, roles, governance settings, policies, controls, assets, evidence, assessments, findings, incidents, audit logs, and reports.",
        [
            "users.manage", "roles.manage", "settings.manage",
            "policy.create", "policy.edit", "policy.submit", "policy.approve", "policy.publish", "policy.archive", "policy.view",
            "control.create", "control.edit", "control.submit", "control.approve", "control.publish", "control.archive", "control.view",
            "change_request.create", "change_request.review",
            "org.manage", "asset.manage", "evidence.upload", "assessment.run",
            "risk.manage", "finding.manage", "finding.close", "incident.manage", "remediation.manage",
            "audit.view", "report.generate", "report.view", "dashboard.view",
        ],
    ),
    (
        "Security Manager",
        "Review submitted policies and controls, approve or reject submissions, review risks and findings, manage remediation workflows, and view compliance reports.",
        [
            "policy.create", "policy.edit", "policy.submit", "policy.approve", "policy.publish", "policy.view",
            "control.create", "control.edit", "control.submit", "control.approve", "control.publish", "control.view",
            "change_request.create", "change_request.review",
            "evidence.upload", "assessment.run",
            "risk.manage", "finding.manage", "finding.close", "incident.manage", "remediation.manage",
            "audit.view", "report.generate", "report.view", "dashboard.view",
        ],
    ),
    (
        "Employee",
        "View published policies, read and acknowledge mandatory policies, and view personal acknowledgment history and permitted operational summaries.",
        [
            "policy.view_published", "policy.acknowledge", "dashboard.view_employee",
        ],
    ),
    (
        "Auditor",
        "Read-only assurance access: inspect policies, controls, evidence, assessments, findings, incidents, reports, and audit history. Cannot modify records or approve changes.",
        [
            "policy.view", "control.view", "audit.view", "report.view", "report.generate", "dashboard.view",
        ],
    ),
]


def _existing_tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    return {r[0] for r in rows}


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {r[1] for r in rows}


def _add_column_if_missing(
    conn: sqlite3.Connection,
    table: str,
    column: str,
    col_def: str,
    added_columns: list[str],
) -> None:
    cols = _table_columns(conn, table)
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
        added_columns.append(f"{table}.{column}")


def create_timestamped_backup(db_path: Optional[str] = None, reason: str = "migration") -> Optional[Path]:
    """Create a timestamped backup copy of the SQLite database if it already exists."""
    resolved = Path(get_db_path(db_path))
    if not resolved.exists() or resolved.stat().st_size == 0:
        return None
    target_backups_dir = (
        BACKUPS_DIR
        if db_path is None
        else (resolved.parent / "backups")
    )
    target_backups_dir.mkdir(parents=True, exist_ok=True)
    backup_name = f"{resolved.stem}_{reason}_{datetime.now():%Y%m%d_%H%M%S}.db"
    backup_path = target_backups_dir / backup_name
    shutil.copy2(resolved, backup_path)
    return backup_path


def inspect_database_state(db_path: Optional[str] = None) -> dict[str, Any]:
    """Inspect existing tables, column lists, and row counts without modifying data."""
    resolved = Path(get_db_path(db_path))
    if not resolved.exists():
        return {"exists": False, "path": str(resolved), "tables": {}}
    conn = get_connection(str(resolved))
    try:
        tables = sorted(_existing_tables(conn) - {"sqlite_sequence"})
        info: dict[str, Any] = {}
        for tbl in tables:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            count = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            info[tbl] = {"columns": cols, "count": count}
        return {"exists": True, "path": str(resolved), "tables": info}
    finally:
        conn.close()


def _ensure_legacy_core_tables(conn: sqlite3.Connection, created_tables: list[str]) -> None:
    """
    Create core CYBR201 tables ONLY if they do not already exist.
    Existing tables and all their records are untouched.
    """
    existing = _existing_tables(conn)
    core_ddl = {
        "organizations": """
            CREATE TABLE IF NOT EXISTS organizations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT ''
            )
        """,
        "departments": """
            CREATE TABLE IF NOT EXISTS departments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                organization_id INTEGER REFERENCES organizations(id)
            )
        """,
        "assets": """
            CREATE TABLE IF NOT EXISTS assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                department_id INTEGER REFERENCES departments(id),
                owner TEXT DEFAULT '',
                classification TEXT DEFAULT 'Internal',
                criticality TEXT DEFAULT 'Medium',
                description TEXT DEFAULT ''
            )
        """,
        "policies": """
            CREATE TABLE IF NOT EXISTS policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT DEFAULT ''
            )
        """,
        "controls": """
            CREATE TABLE IF NOT EXISTS controls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                control_code TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                nist_function TEXT NOT NULL,
                cis_mapping TEXT,
                policy_id INTEGER REFERENCES policies(id)
            )
        """,
        "control_assets": """
            CREATE TABLE IF NOT EXISTS control_assets (
                control_id INTEGER NOT NULL REFERENCES controls(id),
                asset_id INTEGER NOT NULL REFERENCES assets(id),
                linked_date TEXT,
                PRIMARY KEY (control_id, asset_id)
            )
        """,
        "evidence": """
            CREATE TABLE IF NOT EXISTS evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                evidence_code TEXT,
                filename TEXT NOT NULL,
                evidence_type TEXT,
                upload_date TEXT,
                content TEXT
            )
        """,
        "assessments": """
            CREATE TABLE IF NOT EXISTS assessments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                control_id INTEGER REFERENCES controls(id),
                evidence_id INTEGER REFERENCES evidence(id),
                result TEXT NOT NULL,
                assessment_date TEXT,
                notes TEXT DEFAULT ''
            )
        """,
        "findings": """
            CREATE TABLE IF NOT EXISTS findings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                control_id INTEGER REFERENCES controls(id),
                asset_id INTEGER REFERENCES assets(id),
                evidence_id INTEGER REFERENCES evidence(id),
                likelihood INTEGER NOT NULL DEFAULT 1,
                impact INTEGER NOT NULL DEFAULT 1,
                risk_score INTEGER NOT NULL DEFAULT 1,
                owner TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Open'
            )
        """,
        "incidents": """
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_code TEXT NOT NULL,
                title TEXT NOT NULL,
                severity TEXT NOT NULL,
                status TEXT NOT NULL,
                evidence_id INTEGER REFERENCES evidence(id),
                description TEXT DEFAULT '',
                asset_id INTEGER REFERENCES assets(id)
            )
        """,
        "incident_timeline": """
            CREATE TABLE IF NOT EXISTS incident_timeline (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL REFERENCES incidents(id),
                event_time TEXT NOT NULL,
                action TEXT NOT NULL
            )
        """,
        "corrective_actions": """
            CREATE TABLE IF NOT EXISTS corrective_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                finding_id INTEGER NOT NULL REFERENCES findings(id),
                action_description TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """,
        "retests": """
            CREATE TABLE IF NOT EXISTS retests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                finding_id INTEGER NOT NULL REFERENCES findings(id),
                result TEXT NOT NULL,
                evidence_id INTEGER REFERENCES evidence(id),
                retest_date TEXT,
                notes TEXT DEFAULT ''
            )
        """,
    }
    for tbl, ddl in core_ddl.items():
        if tbl not in existing:
            conn.execute(ddl)
            created_tables.append(tbl)


def _ensure_governance_tables(conn: sqlite3.Connection, created_tables: list[str]) -> None:
    """Create new enterprise governance, auth, versioning, approval, and audit tables."""
    existing = _existing_tables(conn)
    new_ddl = {
        "user_roles": """
            CREATE TABLE IF NOT EXISTS user_roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role_name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL,
                permissions_json TEXT NOT NULL
            )
        """,
        "users": """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                department_id INTEGER REFERENCES departments(id),
                job_title TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                role_id INTEGER NOT NULL REFERENCES user_roles(id),
                is_active INTEGER NOT NULL DEFAULT 0,
                registration_status TEXT NOT NULL DEFAULT 'Pending Policy Acknowledgment',
                policies_acknowledged INTEGER NOT NULL DEFAULT 0,
                registration_date TEXT NOT NULL,
                last_login_date TEXT,
                failed_login_attempts INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """,
        "policy_acknowledgments": """
            CREATE TABLE IF NOT EXISTS policy_acknowledgments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                policy_id INTEGER NOT NULL REFERENCES policies(id) ON DELETE CASCADE,
                policy_version TEXT NOT NULL,
                acknowledgment_status TEXT NOT NULL DEFAULT 'Acknowledged',
                acknowledged_at TEXT NOT NULL,
                acknowledgment_context TEXT DEFAULT 'Registration',
                UNIQUE(user_id, policy_id, policy_version)
            )
        """,
        "policy_versions": """
            CREATE TABLE IF NOT EXISTS policy_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                policy_id INTEGER NOT NULL REFERENCES policies(id) ON DELETE CASCADE,
                version_number TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                change_summary TEXT NOT NULL,
                changed_by INTEGER REFERENCES users(id),
                changed_at TEXT NOT NULL,
                approval_status TEXT NOT NULL
            )
        """,
        "control_versions": """
            CREATE TABLE IF NOT EXISTS control_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                control_id INTEGER NOT NULL REFERENCES controls(id) ON DELETE CASCADE,
                version_number TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                change_summary TEXT NOT NULL,
                changed_by INTEGER REFERENCES users(id),
                changed_at TEXT NOT NULL,
                approval_status TEXT NOT NULL
            )
        """,
        "approval_requests": """
            CREATE TABLE IF NOT EXISTS approval_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                entity_id INTEGER NOT NULL,
                entity_code TEXT,
                entity_title TEXT,
                submitted_version TEXT,
                previous_version TEXT,
                submitted_by INTEGER NOT NULL REFERENCES users(id),
                submitted_at TEXT NOT NULL,
                submission_notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending',
                reviewed_by INTEGER REFERENCES users(id),
                reviewed_at TEXT,
                decision_reason TEXT DEFAULT '',
                allow_self_approval INTEGER NOT NULL DEFAULT 0
            )
        """,
        "approval_history": """
            CREATE TABLE IF NOT EXISTS approval_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                approval_request_id INTEGER REFERENCES approval_requests(id) ON DELETE CASCADE,
                entity_type TEXT NOT NULL,
                entity_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                actor_id INTEGER REFERENCES users(id),
                actor_username TEXT,
                decision_reason TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
        """,
        "change_requests": """
            CREATE TABLE IF NOT EXISTS change_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_type TEXT NOT NULL,
                record_id INTEGER NOT NULL,
                current_version TEXT NOT NULL,
                proposed_version TEXT NOT NULL,
                change_summary TEXT NOT NULL,
                proposed_changes_json TEXT NOT NULL,
                requested_by INTEGER NOT NULL REFERENCES users(id),
                requested_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                reviewed_by INTEGER REFERENCES users(id),
                reviewed_at TEXT,
                review_notes TEXT DEFAULT ''
            )
        """,
        "audit_logs": """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_uuid TEXT NOT NULL UNIQUE,
                user_id INTEGER REFERENCES users(id),
                username TEXT NOT NULL,
                user_role TEXT DEFAULT '',
                action TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT,
                timestamp TEXT NOT NULL,
                change_summary TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """,
        "platform_settings": """
            CREATE TABLE IF NOT EXISTS platform_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL,
                updated_by INTEGER REFERENCES users(id),
                updated_at TEXT NOT NULL
            )
        """,
        "risks": """
            CREATE TABLE IF NOT EXISTS risks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                risk_code TEXT,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                category TEXT DEFAULT 'Operational',
                asset_id INTEGER REFERENCES assets(id),
                control_id INTEGER REFERENCES controls(id),
                likelihood INTEGER NOT NULL DEFAULT 3,
                impact INTEGER NOT NULL DEFAULT 3,
                risk_score INTEGER NOT NULL DEFAULT 9,
                risk_level TEXT DEFAULT 'Medium',
                treatment_strategy TEXT DEFAULT 'Mitigate',
                owner TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Open',
                identified_date TEXT,
                review_date TEXT,
                target_resolution_date TEXT,
                created_by INTEGER REFERENCES users(id),
                created_at TEXT,
                updated_at TEXT
            )
        """,
        "schema_migrations": """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                migration_name TEXT NOT NULL UNIQUE,
                applied_at TEXT NOT NULL,
                backup_file TEXT,
                notes TEXT
            )
        """,
    }
    for tbl, ddl in new_ddl.items():
        if tbl not in existing:
            conn.execute(ddl)
            created_tables.append(tbl)


def _extend_existing_columns(conn: sqlite3.Connection, added_columns: list[str]) -> None:
    """Add missing enterprise columns to existing CYBR201 tables without touching existing rows."""
    org_cols = [
        ("industry", "TEXT DEFAULT ''"),
        ("country", "TEXT DEFAULT ''"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in org_cols:
        _add_column_if_missing(conn, "organizations", col, col_def, added_columns)

    dept_cols = [
        ("head_of_department", "TEXT DEFAULT ''"),
        ("description", "TEXT DEFAULT ''"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in dept_cols:
        _add_column_if_missing(conn, "departments", col, col_def, added_columns)

    asset_cols = [
        ("acquisition_date", "TEXT"),
        ("last_review_date", "TEXT"),
        ("next_review_date", "TEXT"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in asset_cols:
        _add_column_if_missing(conn, "assets", col, col_def, added_columns)

    policy_cols = [
        ("policy_code", "TEXT"),
        ("version_number", "TEXT DEFAULT '1.0'"),
        ("purpose", "TEXT DEFAULT ''"),
        ("scope", "TEXT DEFAULT ''"),
        ("policy_statements", "TEXT DEFAULT ''"),
        ("responsibilities", "TEXT DEFAULT ''"),
        ("enforcement", "TEXT DEFAULT ''"),
        ("effective_date", "TEXT"),
        ("review_date", "TEXT"),
        ("last_review_date", "TEXT"),
        ("next_review_date", "TEXT"),
        ("expiry_date", "TEXT"),
        ("responsible_department", "TEXT DEFAULT 'IT Security'"),
        ("policy_owner", "TEXT DEFAULT 'Information Security Officer'"),
        ("mandatory_acknowledgment", "INTEGER NOT NULL DEFAULT 0"),
        ("status", "TEXT NOT NULL DEFAULT 'Published'"),
        ("created_by", "INTEGER"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
        ("approved_by", "INTEGER"),
        ("approved_at", "TEXT"),
        ("published_by", "INTEGER"),
        ("published_at", "TEXT"),
    ]
    for col, col_def in policy_cols:
        _add_column_if_missing(conn, "policies", col, col_def, added_columns)

    control_cols = [
        ("version_number", "TEXT DEFAULT '1.0'"),
        ("control_objective", "TEXT DEFAULT ''"),
        ("risk_addressed", "TEXT DEFAULT ''"),
        ("implementation_steps", "TEXT DEFAULT ''"),
        ("required_evidence", "TEXT DEFAULT ''"),
        ("responsible_department", "TEXT DEFAULT 'IT Security'"),
        ("control_owner", "TEXT DEFAULT 'IT Security'"),
        ("status", "TEXT NOT NULL DEFAULT 'Published'"),
        ("implementation_date", "TEXT"),
        ("last_tested_date", "TEXT"),
        ("next_testing_date", "TEXT"),
        ("review_due_date", "TEXT"),
        ("created_by", "INTEGER"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
        ("approved_by", "INTEGER"),
        ("approved_at", "TEXT"),
        ("published_by", "INTEGER"),
        ("published_at", "TEXT"),
    ]
    for col, col_def in control_cols:
        _add_column_if_missing(conn, "controls", col, col_def, added_columns)

    evidence_cols = [
        ("asset_id", "INTEGER"),
        ("control_id", "INTEGER"),
        ("collection_date", "TEXT"),
        ("uploaded_by", "TEXT DEFAULT 'System / Lab Import'"),
        ("uploaded_by_user_id", "INTEGER"),
        ("description", "TEXT DEFAULT ''"),
        ("sha256_hash", "TEXT"),
        ("file_size_bytes", "INTEGER"),
        ("last_review_date", "TEXT"),
        ("next_review_date", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in evidence_cols:
        _add_column_if_missing(conn, "evidence", col, col_def, added_columns)

    finding_cols = [
        ("finding_code", "TEXT"),
        ("description", "TEXT DEFAULT ''"),
        ("risk_level", "TEXT"),
        ("corrective_action", "TEXT DEFAULT ''"),
        ("discovery_date", "TEXT"),
        ("due_date", "TEXT"),
        ("closure_date", "TEXT"),
        ("retest_results", "TEXT DEFAULT ''"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
        ("closed_by", "INTEGER"),
        ("closed_at", "TEXT"),
    ]
    for col, col_def in finding_cols:
        _add_column_if_missing(conn, "findings", col, col_def, added_columns)

    incident_cols = [
        ("incident_date", "TEXT"),
        ("detection_date", "TEXT"),
        ("resolution_date", "TEXT"),
        ("assigned_owner", "TEXT DEFAULT ''"),
        ("response_actions", "TEXT DEFAULT ''"),
        ("closure_date", "TEXT"),
        ("created_by", "INTEGER"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in incident_cols:
        _add_column_if_missing(conn, "incidents", col, col_def, added_columns)

    timeline_cols = [
        ("actor_username", "TEXT DEFAULT 'Analyst'"),
        ("status_after", "TEXT"),
    ]
    for col, col_def in timeline_cols:
        _add_column_if_missing(conn, "incident_timeline", col, col_def, added_columns)

    ca_cols = [
        ("assigned_to", "TEXT DEFAULT ''"),
        ("assigned_date", "TEXT"),
        ("due_date", "TEXT"),
        ("completion_date", "TEXT"),
        ("progress_notes", "TEXT DEFAULT ''"),
        ("created_by", "INTEGER"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in ca_cols:
        _add_column_if_missing(conn, "corrective_actions", col, col_def, added_columns)

    retest_cols = [
        ("next_retest_date", "TEXT"),
        ("tested_by", "INTEGER"),
        ("authorized_reviewer_id", "INTEGER"),
        ("review_status", "TEXT DEFAULT 'Recorded'"),
        ("reviewed_at", "TEXT"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in retest_cols:
        _add_column_if_missing(conn, "retests", col, col_def, added_columns)

    assessment_cols = [
        ("assessed_by", "INTEGER"),
        ("assessment_mode", "TEXT DEFAULT 'Manual'"),
        ("testing_start_date", "TEXT"),
        ("testing_completion_date", "TEXT"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ]
    for col, col_def in assessment_cols:
        _add_column_if_missing(conn, "assessments", col, col_def, added_columns)

    audit_cols = [
        ("module", "TEXT DEFAULT ''"),
        ("record_id", "TEXT"),
        ("previous_value", "TEXT"),
        ("new_value", "TEXT"),
    ]
    for col, col_def in audit_cols:
        _add_column_if_missing(conn, "audit_logs", col, col_def, added_columns)


def _create_indexes(conn: sqlite3.Connection) -> None:
    index_statements = [
        "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
        "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role_id)",
        "CREATE INDEX IF NOT EXISTS idx_policy_ack_user ON policy_acknowledgments(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_policy_ack_policy ON policy_acknowledgments(policy_id)",
        "CREATE INDEX IF NOT EXISTS idx_policy_versions_pid ON policy_versions(policy_id)",
        "CREATE INDEX IF NOT EXISTS idx_control_versions_cid ON control_versions(control_id)",
        "CREATE INDEX IF NOT EXISTS idx_approval_req_status ON approval_requests(status, entity_type)",
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_ts ON audit_logs(timestamp DESC)",
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_entity ON audit_logs(entity_type, entity_id)",
        "CREATE INDEX IF NOT EXISTS idx_assessments_ctrl ON assessments(control_id, assessment_date)",
        "CREATE INDEX IF NOT EXISTS idx_findings_status ON findings(status)",
        "CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status)",
        "CREATE INDEX IF NOT EXISTS idx_risks_status ON risks(status)",
    ]
    for stmt in index_statements:
        conn.execute(stmt)


def _seed_roles_and_settings(conn: sqlite3.Connection, now: str) -> None:
    for role_name, description, perms in ROLE_DEFINITIONS:
        conn.execute(
            """
            INSERT INTO user_roles (role_name, description, permissions_json)
            VALUES (?, ?, ?)
            ON CONFLICT(role_name) DO UPDATE SET
                description = excluded.description,
                permissions_json = excluded.permissions_json
            """,
            (role_name, description, json.dumps(perms)),
        )

    defaults = {
        "allow_self_approval": "0",
        "risk_threshold_critical": "20",
        "risk_threshold_high": "12",
        "risk_threshold_medium": "6",
        "max_failed_logins": "5",
        "lockout_minutes": "15",
    }
    for key, val in defaults.items():
        conn.execute(
            """
            INSERT OR IGNORE INTO platform_settings (setting_key, setting_value, updated_at)
            VALUES (?, ?, ?)
            """,
            (key, val, now),
        )


def _backfill_metadata_non_destructively(conn: sqlite3.Connection, now: str) -> None:
    """
    Fill newly added metadata columns ONLY where NULL/empty on existing records.
    Never overwrites existing titles, descriptions, scores, statuses, or IDs.
    """
    today = now[:10]

    # Backfill policies metadata where NULL
    policies = conn.execute("SELECT * FROM policies ORDER BY id").fetchall()
    has_mandatory = any((r["mandatory_acknowledgment"] or 0) == 1 for r in policies)
    for idx, pol in enumerate(policies):
        pid = pol["id"]
        code = pol["policy_code"] or f"POL-{pid:03d}"
        ver = pol["version_number"] or "1.0"
        status = pol["status"] or "Published"
        eff = pol["effective_date"] or today
        created = pol["created_at"] or now
        updated = pol["updated_at"] or now
        mandatory = pol["mandatory_acknowledgment"]
        if mandatory is None:
            mandatory = 1 if (idx == 0 and not has_mandatory) else 0
        elif idx == 0 and not has_mandatory:
            mandatory = 1
        purpose = pol["purpose"] or pol["description"] or "Establish baseline information assurance requirements for DIB Money Transfers simulation."
        scope = pol["scope"] or "All employees, administrators, and simulated assets within the DIB Money Transfers case study scope."
        statements = pol["policy_statements"] or pol["description"] or "Compliance with access control, logging, endpoint security, and transfer verification rules is mandatory."
        responsibilities = pol["responsibilities"] or "IT Security enforces technical controls; Department Owners oversee asset compliance; Employees adhere to policy rules."
        enforcement = pol["enforcement"] or "Violations are logged as findings/incidents and escalated to Security Management."

        conn.execute(
            """
            UPDATE policies
            SET policy_code = COALESCE(policy_code, ?),
                version_number = COALESCE(version_number, ?),
                status = COALESCE(status, ?),
                effective_date = COALESCE(effective_date, ?),
                next_review_date = COALESCE(next_review_date, review_date),
                created_at = COALESCE(created_at, ?),
                updated_at = COALESCE(updated_at, ?),
                mandatory_acknowledgment = ?,
                purpose = CASE WHEN purpose IS NULL OR TRIM(purpose) = '' THEN ? ELSE purpose END,
                scope = CASE WHEN scope IS NULL OR TRIM(scope) = '' THEN ? ELSE scope END,
                policy_statements = CASE WHEN policy_statements IS NULL OR TRIM(policy_statements) = '' THEN ? ELSE policy_statements END,
                responsibilities = CASE WHEN responsibilities IS NULL OR TRIM(responsibilities) = '' THEN ? ELSE responsibilities END,
                enforcement = CASE WHEN enforcement IS NULL OR TRIM(enforcement) = '' THEN ? ELSE enforcement END
            WHERE id = ?
            """,
            (code, ver, status, eff, created, updated, mandatory, purpose, scope, statements, responsibilities, enforcement, pid),
        )

        # Ensure initial baseline snapshot exists in policy_versions (idempotent)
        existing_ver = conn.execute(
            "SELECT id FROM policy_versions WHERE policy_id = ? AND version_number = ?",
            (pid, ver),
        ).fetchone()
        if not existing_ver:
            refreshed = dict(conn.execute("SELECT * FROM policies WHERE id = ?", (pid,)).fetchone())
            conn.execute(
                """
                INSERT INTO policy_versions
                (policy_id, version_number, snapshot_json, change_summary, changed_at, approval_status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (pid, ver, json.dumps(refreshed), "Initial migrated baseline version", now, status),
            )

    # Backfill controls metadata where NULL
    controls = conn.execute("SELECT * FROM controls ORDER BY id").fetchall()
    for ctrl in controls:
        cid = ctrl["id"]
        ver = ctrl["version_number"] or "1.0"
        status = ctrl["status"] or "Published"
        created = ctrl["created_at"] or now
        updated = ctrl["updated_at"] or now
        conn.execute(
            """
            UPDATE controls
            SET version_number = COALESCE(version_number, ?),
                status = COALESCE(status, ?),
                created_at = COALESCE(created_at, ?),
                updated_at = COALESCE(updated_at, ?)
            WHERE id = ?
            """,
            (ver, status, created, updated, cid),
        )
        existing_cver = conn.execute(
            "SELECT id FROM control_versions WHERE control_id = ? AND version_number = ?",
            (cid, ver),
        ).fetchone()
        if not existing_cver:
            refreshed = dict(conn.execute("SELECT * FROM controls WHERE id = ?", (cid,)).fetchone())
            conn.execute(
                """
                INSERT INTO control_versions
                (control_id, version_number, snapshot_json, change_summary, changed_at, approval_status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cid, ver, json.dumps(refreshed), "Initial migrated baseline version", now, status),
            )

    # Backfill SHA-256 & byte size on existing evidence without altering content or IDs
    ev_rows = conn.execute(
        "SELECT id, content, upload_date, sha256_hash, file_size_bytes, collection_date FROM evidence"
    ).fetchall()
    for ev in ev_rows:
        content = ev["content"] or ""
        raw_bytes = content.encode("utf-8", errors="replace")
        digest = ev["sha256_hash"] or hashlib.sha256(raw_bytes).hexdigest()
        size = ev["file_size_bytes"] if ev["file_size_bytes"] is not None else len(raw_bytes)
        coll_date = ev["collection_date"] or ev["upload_date"]
        conn.execute(
            """
            UPDATE evidence
            SET sha256_hash = COALESCE(sha256_hash, ?),
                file_size_bytes = COALESCE(file_size_bytes, ?),
                collection_date = COALESCE(collection_date, ?)
            WHERE id = ?
            """,
            (digest, size, coll_date, ev["id"]),
        )

    # Backfill finding_code and risk_level where NULL (preserving exact existing status and risk_score)
    f_rows = conn.execute(
        "SELECT id, risk_score, finding_code, risk_level FROM findings"
    ).fetchall()
    for f in f_rows:
        score = int(f["risk_score"] or 0)
        lvl = "Critical" if score >= 20 else ("High" if score >= 12 else ("Medium" if score >= 6 else "Low"))
        fcode = f["finding_code"] or f"FND-{f['id']:03d}"
        conn.execute(
            """
            UPDATE findings
            SET finding_code = COALESCE(finding_code, ?),
                risk_level = COALESCE(risk_level, ?)
            WHERE id = ?
            """,
            (fcode, lvl, f["id"]),
        )


def ensure_baseline_project_data(conn: sqlite3.Connection, now: str) -> dict[str, Any]:
    """
    Preserves the safe recovery routine from the original CYBR201 app.py:
    Adds only missing baseline org/departments/assets/policy/controls/links.
    NEVER overwrites or duplicates existing records, and NEVER fabricates
    evidence, assessments, findings, or incidents.
    """
    notes: list[str] = []
    org = conn.execute("SELECT id FROM organizations ORDER BY id LIMIT 1").fetchone()
    if org:
        org_id = org[0]
    else:
        cur = conn.execute(
            "INSERT INTO organizations (name, description) VALUES (?, ?)",
            (
                "Dubai Islamic Bank (DIB) — Money Transfers Simulation",
                "Simulated academic case study environment for CYBR201 Information Assurance. No real bank systems or customer records are used.",
            ),
        )
        org_id = cur.lastrowid
        notes.append("Created baseline simulated organization")

    department_names = [
        "Customer Operations",
        "Finance / Transfer Control",
        "IT Security",
    ]
    dept_ids: dict[str, int] = {}
    for dept_name in department_names:
        row = conn.execute(
            "SELECT id FROM departments WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) ORDER BY id LIMIT 1",
            (dept_name,),
        ).fetchone()
        if row:
            dept_ids[dept_name] = row[0]
        else:
            cur = conn.execute(
                "INSERT INTO departments (name, organization_id) VALUES (?, ?)",
                (dept_name, org_id),
            )
            dept_ids[dept_name] = cur.lastrowid
            notes.append(f"Added missing department: {dept_name}")

    baseline_assets = [
        ("Windows 11 Assessment VM", "IT Security", "IT Security", "Internal", "High", "Isolated virtual machine used for CYBR201 security testing."),
        ("Money Transfer Application", "Customer Operations", "Customer Operations", "Confidential", "High", "Simulated application used to represent the money transfer workflow."),
        ("User accounts and groups", "IT Security", "IT Security", "Internal", "High", "Local Windows user accounts and security group configuration used in the assessment."),
        ("Python software and libraries", "IT Security", "IT Security", "Internal", "Medium", "Python runtime and libraries used to support the assessment platform and scripts."),
        ("Transfer request records", "Customer Operations", "Customer Operations", "Confidential", "High", "Simulated transfer request records used for academic testing."),
        ("Beneficiary test records", "Finance / Transfer Control", "Finance / Transfer Control", "Confidential", "High", "Simulated beneficiary records used for academic testing."),
        ("Transfer ledger", "Finance / Transfer Control", "Finance / Transfer Control", "Confidential", "High", "Simulated transfer ledger used to represent transfer tracking and reconciliation."),
        ("Security and application logs", "IT Security", "IT Security", "Internal", "High", "Windows security and application log records collected for monitoring and assessment."),
    ]
    for name, dept, owner, classification, criticality, description in baseline_assets:
        row = conn.execute(
            "SELECT id FROM assets WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) ORDER BY id LIMIT 1",
            (name,),
        ).fetchone()
        if not row:
            conn.execute(
                """
                INSERT INTO assets (name, department_id, owner, classification, criticality, description)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (name, dept_ids[dept], owner, classification, criticality, description),
            )
            notes.append(f"Added missing asset: {name}")

    pol_row = conn.execute("SELECT id FROM policies ORDER BY id LIMIT 1").fetchone()
    if pol_row:
        policy_id = pol_row[0]
    else:
        cur = conn.execute(
            """
            INSERT INTO policies (
                policy_code, title, version_number, description, purpose, scope,
                policy_statements, responsibilities, enforcement, effective_date,
                responsible_department, policy_owner, mandatory_acknowledgment, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "POL-001",
                "Information Security Baseline Policy",
                "1.0",
                "Baseline requirements for access control, endpoint protection, firewall configuration, and security auditing.",
                "Establish minimum mandatory information security controls for the simulated DIB Money Transfers service.",
                "Applies to all employees, administrators, and simulated transfer system components.",
                "1. Every user must operate under a unique named account.\n2. Strong password and lockout thresholds must be enforced.\n3. Firewall logging and logon auditing must remain enabled.\n4. Sensitive transfer and beneficiary records require role-based access restriction.",
                "IT Security maintains technical controls; Employees must read and acknowledge this policy prior to system activation.",
                "Non-compliance triggers an assurance finding and management review.",
                now[:10],
                "IT Security",
                "Information Security Manager",
                1,
                "Published",
                now,
                now,
            ),
        )
        policy_id = cur.lastrowid
        notes.append("Added baseline Information Security Baseline Policy")

    baseline_controls = [
        ("IA-AC-03", "Unique User Accounts", "Each user must have a unique account to support individual accountability.", "PROTECT", None),
        ("IA-AC-04", "Group Membership and Transfer Approval", "Access group membership and transfer approval permissions must be restricted to authorized roles.", "PROTECT", None),
        ("IA-DP-01", "Sensitive Data Access Protection", "Access to sensitive transfer, beneficiary and ledger test data must be restricted to authorized roles.", "PROTECT", None),
    ]
    for code, title, description, nist_fn, cis in baseline_controls:
        row = conn.execute("SELECT id FROM controls WHERE control_code = ?", (code,)).fetchone()
        if not row:
            conn.execute(
                """
                INSERT INTO controls
                (control_code, title, description, nist_function, cis_mapping, policy_id, version_number, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, '1.0', 'Published', ?, ?)
                """,
                (code, title, description, nist_fn, cis, policy_id, now, now),
            )
            notes.append(f"Added missing baseline control: {code}")

    links = [
        ("IA-AC-03", "User accounts and groups"),
        ("IA-AC-04", "User accounts and groups"),
        ("IA-AC-04", "Money Transfer Application"),
        ("IA-DP-01", "Transfer request records"),
        ("IA-DP-01", "Beneficiary test records"),
        ("IA-DP-01", "Transfer ledger"),
    ]
    for code, asset_name in links:
        c_row = conn.execute("SELECT id FROM controls WHERE control_code = ?", (code,)).fetchone()
        a_row = conn.execute(
            "SELECT id FROM assets WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) ORDER BY id LIMIT 1",
            (asset_name,),
        ).fetchone()
        if c_row and a_row:
            conn.execute(
                "INSERT OR IGNORE INTO control_assets (control_id, asset_id, linked_date) VALUES (?, ?, ?)",
                (c_row[0], a_row[0], now),
            )

    return {"baseline_notes": notes}


def run_migrations(
    db_path: Optional[str] = None,
    seed_baseline: bool = True,
    create_backup: bool = True,
) -> dict[str, Any]:
    """
    Inspect the database and safely upgrade schema & metadata in a single transaction.
    Returns a detailed migration report dictionary.
    """
    resolved = get_db_path(db_path)
    pre_state = inspect_database_state(resolved)

    backup_path: Optional[Path] = None
    if create_backup and pre_state["exists"]:
        backup_path = create_timestamped_backup(resolved, reason="pre_migration")

    now = utc_now_iso()
    created_tables: list[str] = []
    added_columns: list[str] = []
    baseline_info: dict[str, Any] = {"baseline_notes": []}

    conn = get_connection(resolved)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")

        _ensure_legacy_core_tables(conn, created_tables)
        _ensure_governance_tables(conn, created_tables)
        _extend_existing_columns(conn, added_columns)
        _create_indexes(conn)
        _seed_roles_and_settings(conn, now)

        if seed_baseline:
            baseline_info = ensure_baseline_project_data(conn, now)

        _backfill_metadata_non_destructively(conn, now)

        already_recorded = conn.execute(
            "SELECT id FROM schema_migrations WHERE migration_name = ?",
            (MIGRATION_VERSION,),
        ).fetchone()
        if not already_recorded:
            conn.execute(
                """
                INSERT INTO schema_migrations (migration_name, applied_at, backup_file, notes)
                VALUES (?, ?, ?, ?)
                """,
                (
                    MIGRATION_VERSION,
                    now,
                    str(backup_path.name) if backup_path else None,
                    json.dumps(
                        {
                            "created_tables": created_tables,
                            "added_columns": added_columns,
                            "baseline_notes": baseline_info["baseline_notes"],
                        }
                    ),
                ),
            )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    post_state = inspect_database_state(resolved)

    # Check whether record counts are lower than expected (report transparently, never invent)
    warnings: list[str] = []
    ev_count = post_state["tables"].get("evidence", {}).get("count", 0)
    if pre_state["exists"] and ev_count < 38:
        warnings.append(
            f"Database contains {ev_count} evidence record(s) (38 expected in full lab dataset). Existing records preserved without fabricating missing evidence."
        )

    return {
        "db_path": resolved,
        "backup_file": str(backup_path) if backup_path else None,
        "created_tables": created_tables,
        "added_columns": added_columns,
        "baseline_notes": baseline_info["baseline_notes"],
        "pre_counts": {k: v["count"] for k, v in pre_state.get("tables", {}).items()},
        "post_counts": {k: v["count"] for k, v in post_state.get("tables", {}).items()},
        "warnings": warnings,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Safely migrate a CYBR201 SQLite database to DIB Assurance Hub.")
    parser.add_argument("--db", dest="db_path", default=None, help="Path to SQLite database (defaults to data/cybr201.db)")
    parser.add_argument("--no-baseline", action="store_true", help="Do not insert missing baseline org/dept/asset/control records")
    args = parser.parse_args()

    report = run_migrations(db_path=args.db_path, seed_baseline=not args.no_baseline, create_backup=True)
    print(json.dumps(report, indent=2))

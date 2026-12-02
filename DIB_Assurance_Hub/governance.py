"""
Governance workflows for DIB Assurance Hub:
- Policy Management Center (Draft -> Under Review -> Approved -> Published -> Archived)
- Control Management Center (NIST CSF 2.0 + CIS + Workflow)
- Preview & Approval Queue with Mandatory Rejection Reason & Self-Approval Control
- Version History & Change Request Management
- Centralized Audit Log Querying
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from auth import record_audit_event, require_permission
from db import query_all, query_one, transaction, utc_now_iso

NIST_CSF_FUNCTIONS = ["Govern", "Identify", "Protect", "Detect", "Respond", "Recover"]
WORKFLOW_STATUSES = ["Draft", "Under Review", "Approved", "Published", "Archived"]


def _bump_version(current_version: Optional[str], major: bool = False) -> str:
    raw = (current_version or "1.0").strip()
    parts = raw.split(".")
    try:
        maj = int(parts[0])
        min_v = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        return "1.1"
    if major:
        return f"{maj + 1}.0"
    return f"{maj}.{min_v + 1}"


def get_allow_self_approval(db_path: Optional[str] = None) -> bool:
    row = query_one(
        "SELECT setting_value FROM platform_settings WHERE setting_key = 'allow_self_approval'",
        db_path=db_path,
    )
    return bool(row and row["setting_value"] == "1")


def set_allow_self_approval(
    actor: dict[str, Any],
    allowed: bool,
    db_path: Optional[str] = None,
) -> None:
    admin = require_permission(actor, "settings.manage", db_path=db_path)
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            INSERT INTO platform_settings (setting_key, setting_value, updated_by, updated_at)
            VALUES ('allow_self_approval', ?, ?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET
                setting_value = excluded.setting_value,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
            """,
            ("1" if allowed else "0", admin["id"], now),
        )
        record_audit_event(
            action="GOVERNANCE_SETTING_UPDATED",
            entity_type="PlatformSetting",
            entity_id="allow_self_approval",
            change_summary=f"Set allow_self_approval = {'Enabled' if allowed else 'Disabled'}.",
            status="Success",
            actor=admin,
            conn=conn,
        )


# -------------------------------------------------------------------
# Policy Management Center
# -------------------------------------------------------------------
def create_policy(
    actor: dict[str, Any],
    data: dict[str, Any],
    submit_for_approval: bool = False,
    submission_notes: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Create a new policy as Draft (or immediately submit Draft -> Under Review).
    Creation NEVER directly publishes a policy.
    """
    user = require_permission(actor, "policy.create", db_path=db_path)

    title = (data.get("title") or "").strip()
    if not title:
        raise ValueError("Policy title is required.")

    policy_code = (data.get("policy_code") or "").strip()
    version = (data.get("version_number") or "1.0").strip()
    now = utc_now_iso()
    initial_status = "Under Review" if submit_for_approval else "Draft"

    review_date_val = (data.get("next_review_date") or data.get("review_date") or "").strip() or None
    last_rev_val = (data.get("last_review_date") or "").strip() or None
    expiry_val = (data.get("expiry_date") or "").strip() or None

    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO policies (
                policy_code, title, version_number, description, purpose, scope,
                policy_statements, responsibilities, enforcement, effective_date,
                review_date, last_review_date, next_review_date, expiry_date,
                responsible_department, policy_owner,
                mandatory_acknowledgment, status, created_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                policy_code or None,
                title,
                version,
                (data.get("description") or "").strip(),
                (data.get("purpose") or "").strip(),
                (data.get("scope") or "").strip(),
                (data.get("policy_statements") or "").strip(),
                (data.get("responsibilities") or "").strip(),
                (data.get("enforcement") or "").strip(),
                (data.get("effective_date") or now[:10]).strip(),
                review_date_val,
                last_rev_val,
                review_date_val,
                expiry_val,
                (data.get("responsible_department") or "IT Security").strip(),
                (data.get("policy_owner") or user["full_name"]).strip(),
                1 if data.get("mandatory_acknowledgment") else 0,
                initial_status,
                user["id"],
                now,
                now,
            ),
        )
        policy_id = cur.lastrowid
        if not policy_code:
            policy_code = f"POL-{policy_id:03d}"
            conn.execute("UPDATE policies SET policy_code = ? WHERE id = ?", (policy_code, policy_id))

        snapshot = dict(conn.execute("SELECT * FROM policies WHERE id = ?", (policy_id,)).fetchone())
        conn.execute(
            """
            INSERT INTO policy_versions
            (policy_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (policy_id, version, json.dumps(snapshot), "Initial policy creation", user["id"], now, initial_status),
        )

        record_audit_event(
            action="POLICY_CREATED",
            entity_type="Policy",
            entity_id=policy_id,
            change_summary=f"Created policy '{policy_code}: {title}' v{version} as {initial_status}.",
            status=initial_status,
            actor=user,
            conn=conn,
            module="Policies",
            record_id=policy_id,
            new_value=snapshot,
        )

        if submit_for_approval:
            _create_approval_request_in_tx(
                conn=conn,
                entity_type="Policy",
                entity_id=policy_id,
                entity_code=policy_code,
                entity_title=title,
                submitted_version=version,
                previous_version=None,
                actor=user,
                submission_notes=submission_notes or "Submitted upon creation after preview.",
                now=now,
            )

    created = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    assert created is not None
    return created


def edit_policy(
    actor: dict[str, Any],
    policy_id: int,
    data: dict[str, Any],
    change_summary: str,
    submit_for_approval: bool = False,
    major_version: bool = False,
    db_path: Optional[str] = None,
    preserve_status: bool = False,
) -> dict[str, Any]:
    """
    Edit an existing policy in place (preserving original ID and control mappings).
    Records full version snapshots in policy_versions and before/after diffs in audit_logs.
    """
    user = require_permission(actor, "policy.edit", db_path=db_path)
    existing = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    if not existing:
        raise ValueError("Policy not found.")
    if existing["status"] == "Archived" and not preserve_status:
        raise ValueError("Archived policies cannot be edited directly. Create a new policy instead.")
    if not (change_summary or "").strip():
        raise ValueError("A change summary is required when editing a policy.")

    title = (data.get("title") or existing["title"]).strip()
    if not title:
        raise ValueError("Policy title cannot be empty.")

    now = utc_now_iso()
    prev_status = existing["status"]
    prev_version = existing.get("version_number") or "1.0"

    if preserve_status and not submit_for_approval:
        requested_status = (data.get("status") or prev_status).strip()
        new_version = (data.get("version_number") or prev_version).strip()
        new_status = requested_status if requested_status in WORKFLOW_STATUSES else prev_status
    elif prev_status in ("Published", "Approved"):
        new_version = _bump_version(prev_version, major=major_version)
        new_status = "Under Review" if submit_for_approval else "Draft"
    else:
        new_version = prev_version
        new_status = "Under Review" if submit_for_approval else "Draft"

    next_rev_val = data.get("next_review_date") if "next_review_date" in data else (data.get("review_date") if "review_date" in data else existing.get("next_review_date") or existing.get("review_date"))
    next_rev_clean = (next_rev_val or "").strip() or None if next_rev_val is not None else None
    last_rev_val = data.get("last_review_date") if "last_review_date" in data else existing.get("last_review_date")
    last_rev_clean = (last_rev_val or "").strip() or None if last_rev_val is not None else None
    expiry_val = data.get("expiry_date") if "expiry_date" in data else existing.get("expiry_date")
    expiry_clean = (expiry_val or "").strip() or None if expiry_val is not None else None
    eff_val = (data.get("effective_date") if "effective_date" in data else existing.get("effective_date")) or now[:10]
    eff_clean = str(eff_val).strip() or None

    with transaction(db_path) as conn:
        has_prev_snap = conn.execute(
            "SELECT id FROM policy_versions WHERE policy_id = ? AND version_number = ?",
            (policy_id, prev_version),
        ).fetchone()
        if not has_prev_snap:
            conn.execute(
                """
                INSERT INTO policy_versions
                (policy_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (policy_id, prev_version, json.dumps(existing), "Preserved prior version before edit", user["id"], now, prev_status),
            )

        conn.execute(
            """
            UPDATE policies
            SET title = ?,
                version_number = ?,
                description = ?,
                purpose = ?,
                scope = ?,
                policy_statements = ?,
                responsibilities = ?,
                enforcement = ?,
                effective_date = ?,
                review_date = ?,
                last_review_date = ?,
                next_review_date = ?,
                expiry_date = ?,
                responsible_department = ?,
                policy_owner = ?,
                mandatory_acknowledgment = ?,
                status = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                title,
                new_version,
                (data.get("description") if data.get("description") is not None else existing["description"]).strip(),
                (data.get("purpose") if data.get("purpose") is not None else existing.get("purpose") or "").strip(),
                (data.get("scope") if data.get("scope") is not None else existing.get("scope") or "").strip(),
                (data.get("policy_statements") if data.get("policy_statements") is not None else existing.get("policy_statements") or "").strip(),
                (data.get("responsibilities") if data.get("responsibilities") is not None else existing.get("responsibilities") or "").strip(),
                (data.get("enforcement") if data.get("enforcement") is not None else existing.get("enforcement") or "").strip(),
                eff_clean,
                next_rev_clean,
                last_rev_clean,
                next_rev_clean,
                expiry_clean,
                (data.get("responsible_department") or existing.get("responsible_department") or "IT Security").strip(),
                (data.get("policy_owner") or existing.get("policy_owner") or user["full_name"]).strip(),
                1 if data.get("mandatory_acknowledgment", existing.get("mandatory_acknowledgment")) else 0,
                new_status,
                now,
                policy_id,
            ),
        )

        updated_row = dict(conn.execute("SELECT * FROM policies WHERE id = ?", (policy_id,)).fetchone())
        conn.execute(
            """
            INSERT INTO policy_versions
            (policy_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (policy_id, new_version, json.dumps(updated_row), change_summary.strip(), user["id"], now, new_status),
        )

        record_audit_event(
            action="POLICY_EDITED",
            entity_type="Policy",
            entity_id=policy_id,
            change_summary=(
                f"Edited policy '{updated_row.get('policy_code')}' ({prev_version} -> {new_version}): "
                f"{change_summary.strip()}"
            ),
            status=new_status,
            actor=user,
            conn=conn,
            module="Policies",
            record_id=policy_id,
            previous_value=existing,
            new_value=updated_row,
        )

        if submit_for_approval:
            _create_approval_request_in_tx(
                conn=conn,
                entity_type="Policy",
                entity_id=policy_id,
                entity_code=updated_row.get("policy_code") or f"POL-{policy_id:03d}",
                entity_title=title,
                submitted_version=new_version,
                previous_version=prev_version if new_version != prev_version else None,
                actor=user,
                submission_notes=change_summary.strip(),
                now=now,
            )

    res = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    assert res is not None
    return res


def submit_policy_for_approval(
    actor: dict[str, Any],
    policy_id: int,
    submission_notes: str = "",
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "policy.submit", db_path=db_path)
    pol = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    if not pol:
        raise ValueError("Policy not found.")
    if pol["status"] != "Draft":
        raise ValueError(f"Only Draft policies can be submitted for approval (current status: {pol['status']}).")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute("UPDATE policies SET status = 'Under Review', updated_at = ? WHERE id = ?", (now, policy_id))
        req_id = _create_approval_request_in_tx(
            conn=conn,
            entity_type="Policy",
            entity_id=policy_id,
            entity_code=pol.get("policy_code") or f"POL-{policy_id:03d}",
            entity_title=pol["title"],
            submitted_version=pol.get("version_number") or "1.0",
            previous_version=None,
            actor=user,
            submission_notes=submission_notes or "Submitted for Security Manager / Administrator review.",
            now=now,
        )
        record_audit_event(
            action="POLICY_SUBMITTED",
            entity_type="Policy",
            entity_id=policy_id,
            change_summary=f"Submitted policy '{pol['title']}' v{pol.get('version_number')} for approval.",
            status="Under Review",
            actor=user,
            conn=conn,
        )
    return req_id


def publish_policy(
    actor: dict[str, Any],
    policy_id: int,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "policy.publish", db_path=db_path)
    pol = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    if not pol:
        raise ValueError("Policy not found.")
    if pol["status"] != "Approved":
        raise ValueError(f"Policy must be Approved before publishing (current status: {pol['status']}).")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE policies
            SET status = 'Published', published_by = ?, published_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (user["id"], now, now, policy_id),
        )
        conn.execute(
            """
            UPDATE policy_versions
            SET approval_status = 'Published'
            WHERE policy_id = ? AND version_number = ?
            """,
            (policy_id, pol.get("version_number") or "1.0"),
        )
        conn.execute(
            """
            INSERT INTO approval_history
            (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
            VALUES (NULL, 'Policy', ?, 'Published', ?, ?, 'Published approved policy to organization', ?)
            """,
            (policy_id, user["id"], user["username"], now),
        )
        record_audit_event(
            action="POLICY_PUBLISHED",
            entity_type="Policy",
            entity_id=policy_id,
            change_summary=f"Published policy '{pol['title']}' v{pol.get('version_number')}.",
            status="Published",
            actor=user,
            conn=conn,
        )
    res = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    assert res is not None
    return res


def archive_policy(
    actor: dict[str, Any],
    policy_id: int,
    reason: str = "Superseded / retired",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "policy.archive", db_path=db_path)
    pol = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    if not pol:
        raise ValueError("Policy not found.")
    if pol["status"] == "Archived":
        raise ValueError("Policy is already Archived.")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute("UPDATE policies SET status = 'Archived', updated_at = ? WHERE id = ?", (now, policy_id))
        conn.execute(
            """
            INSERT INTO approval_history
            (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
            VALUES (NULL, 'Policy', ?, 'Archived', ?, ?, ?, ?)
            """,
            (policy_id, user["id"], user["username"], reason.strip(), now),
        )
        record_audit_event(
            action="POLICY_ARCHIVED",
            entity_type="Policy",
            entity_id=policy_id,
            change_summary=f"Archived policy '{pol['title']}': {reason.strip()}",
            status="Archived",
            actor=user,
            conn=conn,
        )
    res = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    assert res is not None
    return res


# -------------------------------------------------------------------
# Control Management Center
# -------------------------------------------------------------------
def create_control(
    actor: dict[str, Any],
    data: dict[str, Any],
    submit_for_approval: bool = False,
    submission_notes: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "control.create", db_path=db_path)
    code = (data.get("control_code") or "").strip().upper()
    title = (data.get("title") or "").strip()
    nist = (data.get("nist_function") or "Protect").strip()
    if not code or not title:
        raise ValueError("Control ID and Control Title are required.")
    if nist.upper() not in {f.upper() for f in NIST_CSF_FUNCTIONS}:
        raise ValueError(f"NIST CSF function must be one of: {', '.join(NIST_CSF_FUNCTIONS)}")

    now = utc_now_iso()
    version = (data.get("version_number") or "1.0").strip()
    initial_status = "Under Review" if submit_for_approval else "Draft"

    with transaction(db_path) as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO controls (
                    control_code, title, description, nist_function, cis_mapping, policy_id,
                    version_number, control_objective, risk_addressed, implementation_steps,
                    required_evidence, responsible_department, control_owner, status,
                    implementation_date, last_tested_date, next_testing_date, review_due_date,
                    created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    code,
                    title,
                    (data.get("description") or "").strip(),
                    nist,
                    (data.get("cis_mapping") or "").strip() or None,
                    data.get("policy_id"),
                    version,
                    (data.get("control_objective") or "").strip(),
                    (data.get("risk_addressed") or "").strip(),
                    (data.get("implementation_steps") or "").strip(),
                    (data.get("required_evidence") or "").strip(),
                    (data.get("responsible_department") or "IT Security").strip(),
                    (data.get("control_owner") or user["full_name"]).strip(),
                    initial_status,
                    (data.get("implementation_date") or "").strip() or None,
                    (data.get("last_tested_date") or "").strip() or None,
                    (data.get("next_testing_date") or "").strip() or None,
                    (data.get("review_due_date") or "").strip() or None,
                    user["id"],
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Control ID '{code}' already exists.") from exc

        control_id = cur.lastrowid
        snap = dict(conn.execute("SELECT * FROM controls WHERE id = ?", (control_id,)).fetchone())
        conn.execute(
            """
            INSERT INTO control_versions
            (control_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (control_id, version, json.dumps(snap), "Initial control creation", user["id"], now, initial_status),
        )
        record_audit_event(
            action="CONTROL_CREATED",
            entity_type="Control",
            entity_id=control_id,
            change_summary=f"Created control '{code} - {title}' v{version} as {initial_status}.",
            status=initial_status,
            actor=user,
            conn=conn,
            module="Security Controls",
            record_id=control_id,
            new_value=snap,
        )
        if submit_for_approval:
            _create_approval_request_in_tx(
                conn=conn,
                entity_type="Control",
                entity_id=control_id,
                entity_code=code,
                entity_title=title,
                submitted_version=version,
                previous_version=None,
                actor=user,
                submission_notes=submission_notes or "Submitted upon creation after preview.",
                now=now,
            )

    res = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    assert res is not None
    return res


def edit_control(
    actor: dict[str, Any],
    control_id: int,
    data: dict[str, Any],
    change_summary: str,
    submit_for_approval: bool = False,
    major_version: bool = False,
    db_path: Optional[str] = None,
    preserve_status: bool = False,
) -> dict[str, Any]:
    user = require_permission(actor, "control.edit", db_path=db_path)
    existing = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    if not existing:
        raise ValueError("Control not found.")
    if existing["status"] == "Archived" and not preserve_status:
        raise ValueError("Archived controls cannot be edited.")
    if not (change_summary or "").strip():
        raise ValueError("A change summary is required when editing a control.")

    title = (data.get("title") or existing["title"]).strip()
    if not title:
        raise ValueError("Control title cannot be empty.")

    now = utc_now_iso()
    prev_status = existing["status"]
    prev_version = existing.get("version_number") or "1.0"
    if preserve_status and not submit_for_approval:
        req_status = (data.get("status") or prev_status).strip()
        new_version = (data.get("version_number") or prev_version).strip()
        new_status = req_status if req_status in WORKFLOW_STATUSES else prev_status
    else:
        new_version = _bump_version(prev_version, major=major_version) if prev_status in ("Published", "Approved") else prev_version
        new_status = "Under Review" if submit_for_approval else "Draft"

    def _opt_date(key: str) -> Optional[str]:
        val = data.get(key) if key in data else existing.get(key)
        return (str(val).strip() or None) if val is not None else None

    with transaction(db_path) as conn:
        has_prev = conn.execute(
            "SELECT id FROM control_versions WHERE control_id = ? AND version_number = ?",
            (control_id, prev_version),
        ).fetchone()
        if not has_prev:
            conn.execute(
                """
                INSERT INTO control_versions
                (control_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (control_id, prev_version, json.dumps(existing), "Preserved prior version before edit", user["id"], now, prev_status),
            )

        conn.execute(
            """
            UPDATE controls
            SET title = ?,
                description = ?,
                nist_function = ?,
                cis_mapping = ?,
                policy_id = ?,
                version_number = ?,
                control_objective = ?,
                risk_addressed = ?,
                implementation_steps = ?,
                required_evidence = ?,
                responsible_department = ?,
                control_owner = ?,
                status = ?,
                implementation_date = ?,
                last_tested_date = ?,
                next_testing_date = ?,
                review_due_date = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                title,
                (data.get("description") if data.get("description") is not None else existing["description"]).strip(),
                (data.get("nist_function") or existing["nist_function"]).strip(),
                (data.get("cis_mapping") if data.get("cis_mapping") is not None else existing.get("cis_mapping")),
                data.get("policy_id", existing.get("policy_id")),
                new_version,
                (data.get("control_objective") if data.get("control_objective") is not None else existing.get("control_objective") or "").strip(),
                (data.get("risk_addressed") if data.get("risk_addressed") is not None else existing.get("risk_addressed") or "").strip(),
                (data.get("implementation_steps") if data.get("implementation_steps") is not None else existing.get("implementation_steps") or "").strip(),
                (data.get("required_evidence") if data.get("required_evidence") is not None else existing.get("required_evidence") or "").strip(),
                (data.get("responsible_department") or existing.get("responsible_department") or "IT Security").strip(),
                (data.get("control_owner") or existing.get("control_owner") or user["full_name"]).strip(),
                new_status,
                _opt_date("implementation_date"),
                _opt_date("last_tested_date"),
                _opt_date("next_testing_date"),
                _opt_date("review_due_date"),
                now,
                control_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM controls WHERE id = ?", (control_id,)).fetchone())
        conn.execute(
            """
            INSERT INTO control_versions
            (control_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (control_id, new_version, json.dumps(updated), change_summary.strip(), user["id"], now, new_status),
        )
        record_audit_event(
            action="CONTROL_EDITED",
            entity_type="Control",
            entity_id=control_id,
            change_summary=f"Edited control '{existing['control_code']}' ({prev_version} -> {new_version}): {change_summary.strip()}",
            status=new_status,
            actor=user,
            conn=conn,
            module="Security Controls",
            record_id=control_id,
            previous_value=existing,
            new_value=updated,
        )
        if submit_for_approval:
            _create_approval_request_in_tx(
                conn=conn,
                entity_type="Control",
                entity_id=control_id,
                entity_code=existing["control_code"],
                entity_title=title,
                submitted_version=new_version,
                previous_version=prev_version if new_version != prev_version else None,
                actor=user,
                submission_notes=change_summary.strip(),
                now=now,
            )

    res = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    assert res is not None
    return res


def submit_control_for_approval(
    actor: dict[str, Any],
    control_id: int,
    submission_notes: str = "",
    db_path: Optional[str] = None,
) -> int:
    user = require_permission(actor, "control.submit", db_path=db_path)
    ctrl = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    if not ctrl:
        raise ValueError("Control not found.")
    if ctrl["status"] != "Draft":
        raise ValueError(f"Only Draft controls can be submitted for approval (current status: {ctrl['status']}).")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute("UPDATE controls SET status = 'Under Review', updated_at = ? WHERE id = ?", (now, control_id))
        req_id = _create_approval_request_in_tx(
            conn=conn,
            entity_type="Control",
            entity_id=control_id,
            entity_code=ctrl["control_code"],
            entity_title=ctrl["title"],
            submitted_version=ctrl.get("version_number") or "1.0",
            previous_version=None,
            actor=user,
            submission_notes=submission_notes or "Submitted for review.",
            now=now,
        )
        record_audit_event(
            action="CONTROL_SUBMITTED",
            entity_type="Control",
            entity_id=control_id,
            change_summary=f"Submitted control '{ctrl['control_code']}' v{ctrl.get('version_number')} for approval.",
            status="Under Review",
            actor=user,
            conn=conn,
        )
    return req_id


def publish_control(
    actor: dict[str, Any],
    control_id: int,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "control.publish", db_path=db_path)
    ctrl = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    if not ctrl:
        raise ValueError("Control not found.")
    if ctrl["status"] != "Approved":
        raise ValueError(f"Control must be Approved before publishing (current status: {ctrl['status']}).")

    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE controls
            SET status = 'Published', published_by = ?, published_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (user["id"], now, now, control_id),
        )
        conn.execute(
            """
            UPDATE control_versions
            SET approval_status = 'Published'
            WHERE control_id = ? AND version_number = ?
            """,
            (control_id, ctrl.get("version_number") or "1.0"),
        )
        conn.execute(
            """
            INSERT INTO approval_history
            (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
            VALUES (NULL, 'Control', ?, 'Published', ?, ?, 'Published approved control', ?)
            """,
            (control_id, user["id"], user["username"], now),
        )
        record_audit_event(
            action="CONTROL_PUBLISHED",
            entity_type="Control",
            entity_id=control_id,
            change_summary=f"Published control '{ctrl['control_code']}' v{ctrl.get('version_number')}.",
            status="Published",
            actor=user,
            conn=conn,
        )
    res = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    assert res is not None
    return res


def archive_control(
    actor: dict[str, Any],
    control_id: int,
    reason: str = "Control retired",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "control.archive", db_path=db_path)
    ctrl = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    if not ctrl:
        raise ValueError("Control not found.")
    now = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute("UPDATE controls SET status = 'Archived', updated_at = ? WHERE id = ?", (now, control_id))
        record_audit_event(
            action="CONTROL_ARCHIVED",
            entity_type="Control",
            entity_id=control_id,
            change_summary=f"Archived control '{ctrl['control_code']}': {reason.strip()}",
            status="Archived",
            actor=user,
            conn=conn,
        )
    res = query_one("SELECT * FROM controls WHERE id = ?", (control_id,), db_path=db_path)
    assert res is not None
    return res


# -------------------------------------------------------------------
# Approval Queue & Decision Enforcement
# -------------------------------------------------------------------
def _create_approval_request_in_tx(
    conn,
    entity_type: str,
    entity_id: int,
    entity_code: str,
    entity_title: str,
    submitted_version: str,
    previous_version: Optional[str],
    actor: dict[str, Any],
    submission_notes: str,
    now: str,
) -> int:
    # Cancel any stale pending requests for the same entity
    conn.execute(
        """
        UPDATE approval_requests
        SET status = 'Cancelled'
        WHERE entity_type = ? AND entity_id = ? AND status = 'Pending'
        """,
        (entity_type, entity_id),
    )
    cur = conn.execute(
        """
        INSERT INTO approval_requests (
            entity_type, entity_id, entity_code, entity_title,
            submitted_version, previous_version, submitted_by, submitted_at,
            submission_notes, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
        """,
        (
            entity_type,
            entity_id,
            entity_code,
            entity_title,
            submitted_version,
            previous_version,
            actor["id"],
            now,
            submission_notes,
        ),
    )
    req_id = cur.lastrowid
    conn.execute(
        """
        INSERT INTO approval_history
        (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
        VALUES (?, ?, ?, 'Submitted', ?, ?, ?, ?)
        """,
        (req_id, entity_type, entity_id, actor["id"], actor["username"], submission_notes, now),
    )
    return req_id


def review_approval_request(
    actor: dict[str, Any],
    request_id: int,
    decision: str,
    reason: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Approve or Reject a pending Policy or Control submission.
    - Enforces backend permission (`policy.approve` or `control.approve`).
    - Enforces separation of duties unless Administrator explicitly enabled `allow_self_approval`.
    - Requires a non-empty reason when rejecting.
    """
    req = query_one("SELECT * FROM approval_requests WHERE id = ?", (request_id,), db_path=db_path)
    if not req:
        raise ValueError("Approval request not found.")
    if req["status"] != "Pending":
        raise ValueError(f"Approval request is already '{req['status']}'.")

    perm = "policy.approve" if req["entity_type"] == "Policy" else "control.approve"
    reviewer = require_permission(actor, perm, db_path=db_path)

    clean_decision = decision.strip().capitalize()
    if clean_decision not in ("Approved", "Rejected"):
        raise ValueError("Decision must be 'Approved' or 'Rejected'.")

    clean_reason = (reason or "").strip()
    if clean_decision == "Rejected" and not clean_reason:
        raise ValueError("A rejection reason is mandatory when rejecting a submission.")

    # Separation of duties check
    if int(req["submitted_by"]) == int(reviewer["id"]):
        allow_self = get_allow_self_approval(db_path=db_path)
        if not (allow_self and reviewer["role_name"] == "Administrator"):
            raise PermissionError(
                "Creators cannot approve or reject their own submissions unless an Administrator enables self-approval in Governance Settings."
            )

    now = utc_now_iso()
    target_status = "Approved" if clean_decision == "Approved" else "Draft"

    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE approval_requests
            SET status = ?, reviewed_by = ?, reviewed_at = ?, decision_reason = ?
            WHERE id = ?
            """,
            (clean_decision, reviewer["id"], now, clean_reason, request_id),
        )

        if req["entity_type"] == "Policy":
            if clean_decision == "Approved":
                conn.execute(
                    """
                    UPDATE policies
                    SET status = 'Approved', approved_by = ?, approved_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (reviewer["id"], now, now, req["entity_id"]),
                )
            else:
                conn.execute(
                    "UPDATE policies SET status = 'Draft', updated_at = ? WHERE id = ?",
                    (now, req["entity_id"]),
                )
            conn.execute(
                """
                UPDATE policy_versions
                SET approval_status = ?
                WHERE policy_id = ? AND version_number = ?
                """,
                (target_status if clean_decision == "Approved" else "Rejected", req["entity_id"], req["submitted_version"]),
            )
            audit_action = "POLICY_APPROVED" if clean_decision == "Approved" else "POLICY_REJECTED"
        else:
            if clean_decision == "Approved":
                conn.execute(
                    """
                    UPDATE controls
                    SET status = 'Approved', approved_by = ?, approved_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (reviewer["id"], now, now, req["entity_id"]),
                )
            else:
                conn.execute(
                    "UPDATE controls SET status = 'Draft', updated_at = ? WHERE id = ?",
                    (now, req["entity_id"]),
                )
            conn.execute(
                """
                UPDATE control_versions
                SET approval_status = ?
                WHERE control_id = ? AND version_number = ?
                """,
                (target_status if clean_decision == "Approved" else "Rejected", req["entity_id"], req["submitted_version"]),
            )
            audit_action = "CONTROL_APPROVED" if clean_decision == "Approved" else "CONTROL_REJECTED"

        conn.execute(
            """
            INSERT INTO approval_history
            (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (request_id, req["entity_type"], req["entity_id"], clean_decision, reviewer["id"], reviewer["username"], clean_reason, now),
        )

        record_audit_event(
            action=audit_action,
            entity_type=req["entity_type"],
            entity_id=req["entity_id"],
            change_summary=(
                f"{clean_decision} {req['entity_type']} '{req['entity_code']} - {req['entity_title']}' "
                f"v{req['submitted_version']}. Reason: {clean_reason or 'Approved'}"
            ),
            status=clean_decision,
            actor=reviewer,
            conn=conn,
        )

    res = query_one("SELECT * FROM approval_requests WHERE id = ?", (request_id,), db_path=db_path)
    assert res is not None
    return res


# -------------------------------------------------------------------
# Change Request Workflow
# -------------------------------------------------------------------
def create_change_request(
    actor: dict[str, Any],
    record_type: str,
    record_id: int,
    change_summary: str,
    proposed_changes: dict[str, Any],
    major_bump: bool = False,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    user = require_permission(actor, "change_request.create", db_path=db_path)
    if record_type not in ("Policy", "Control"):
        raise ValueError("record_type must be 'Policy' or 'Control'.")
    if not (change_summary or "").strip():
        raise ValueError("Change summary is required.")

    table = "policies" if record_type == "Policy" else "controls"
    current = query_one(f"SELECT * FROM {table} WHERE id = ?", (record_id,), db_path=db_path)
    if not current:
        raise ValueError(f"{record_type} not found.")

    curr_ver = current.get("version_number") or "1.0"
    prop_ver = _bump_version(curr_ver, major=major_bump)
    now = utc_now_iso()

    with transaction(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO change_requests (
                record_type, record_id, current_version, proposed_version,
                change_summary, proposed_changes_json, requested_by, requested_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
            """,
            (
                record_type,
                record_id,
                curr_ver,
                prop_ver,
                change_summary.strip(),
                json.dumps(proposed_changes),
                user["id"],
                now,
            ),
        )
        cr_id = cur.lastrowid
        record_audit_event(
            action="CHANGE_REQUEST_CREATED",
            entity_type=record_type,
            entity_id=record_id,
            change_summary=f"Change request #{cr_id} ({curr_ver} -> {prop_ver}): {change_summary.strip()}",
            status="Pending",
            actor=user,
            conn=conn,
        )
    res = query_one("SELECT * FROM change_requests WHERE id = ?", (cr_id,), db_path=db_path)
    assert res is not None
    return res


def review_change_request(
    actor: dict[str, Any],
    change_request_id: int,
    decision: str,
    review_notes: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    reviewer = require_permission(actor, "change_request.review", db_path=db_path)
    cr = query_one("SELECT * FROM change_requests WHERE id = ?", (change_request_id,), db_path=db_path)
    if not cr:
        raise ValueError("Change request not found.")
    if cr["status"] != "Pending":
        raise ValueError(f"Change request is already '{cr['status']}'.")

    clean_decision = decision.strip().capitalize()
    if clean_decision not in ("Approved", "Rejected"):
        raise ValueError("Decision must be 'Approved' or 'Rejected'.")
    if clean_decision == "Rejected" and not (review_notes or "").strip():
        raise ValueError("Review notes are required when rejecting a change request.")

    if int(cr["requested_by"]) == int(reviewer["id"]) and not (
        get_allow_self_approval(db_path=db_path) and reviewer["role_name"] == "Administrator"
    ):
        raise PermissionError("Requesters cannot approve their own change requests.")

    now = utc_now_iso()
    proposed = json.loads(cr["proposed_changes_json"] or "{}")

    with transaction(db_path) as conn:
        if clean_decision == "Approved":
            if cr["record_type"] == "Policy":
                existing = dict(conn.execute("SELECT * FROM policies WHERE id = ?", (cr["record_id"],)).fetchone())
                conn.execute(
                    """
                    UPDATE policies
                    SET title = ?, description = ?, purpose = ?, scope = ?,
                        policy_statements = ?, responsibilities = ?, enforcement = ?,
                        mandatory_acknowledgment = ?, version_number = ?,
                        status = 'Approved', approved_by = ?, approved_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        proposed.get("title", existing["title"]),
                        proposed.get("description", existing["description"]),
                        proposed.get("purpose", existing.get("purpose", "")),
                        proposed.get("scope", existing.get("scope", "")),
                        proposed.get("policy_statements", existing.get("policy_statements", "")),
                        proposed.get("responsibilities", existing.get("responsibilities", "")),
                        proposed.get("enforcement", existing.get("enforcement", "")),
                        1 if proposed.get("mandatory_acknowledgment", existing.get("mandatory_acknowledgment")) else 0,
                        cr["proposed_version"],
                        reviewer["id"],
                        now,
                        now,
                        cr["record_id"],
                    ),
                )
                snap = dict(conn.execute("SELECT * FROM policies WHERE id = ?", (cr["record_id"],)).fetchone())
                conn.execute(
                    """
                    INSERT INTO policy_versions
                    (policy_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
                    VALUES (?, ?, ?, ?, ?, ?, 'Approved')
                    """,
                    (cr["record_id"], cr["proposed_version"], json.dumps(snap), cr["change_summary"], cr["requested_by"], now),
                )
            else:
                existing = dict(conn.execute("SELECT * FROM controls WHERE id = ?", (cr["record_id"],)).fetchone())
                conn.execute(
                    """
                    UPDATE controls
                    SET title = ?, description = ?, nist_function = ?, cis_mapping = ?,
                        control_objective = ?, risk_addressed = ?, implementation_steps = ?,
                        required_evidence = ?, version_number = ?,
                        status = 'Approved', approved_by = ?, approved_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        proposed.get("title", existing["title"]),
                        proposed.get("description", existing["description"]),
                        proposed.get("nist_function", existing["nist_function"]),
                        proposed.get("cis_mapping", existing.get("cis_mapping")),
                        proposed.get("control_objective", existing.get("control_objective", "")),
                        proposed.get("risk_addressed", existing.get("risk_addressed", "")),
                        proposed.get("implementation_steps", existing.get("implementation_steps", "")),
                        proposed.get("required_evidence", existing.get("required_evidence", "")),
                        cr["proposed_version"],
                        reviewer["id"],
                        now,
                        now,
                        cr["record_id"],
                    ),
                )
                snap = dict(conn.execute("SELECT * FROM controls WHERE id = ?", (cr["record_id"],)).fetchone())
                conn.execute(
                    """
                    INSERT INTO control_versions
                    (control_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
                    VALUES (?, ?, ?, ?, ?, ?, 'Approved')
                    """,
                    (cr["record_id"], cr["proposed_version"], json.dumps(snap), cr["change_summary"], cr["requested_by"], now),
                )

        final_status = "Applied" if clean_decision == "Approved" else "Rejected"
        conn.execute(
            """
            UPDATE change_requests
            SET status = ?, reviewed_by = ?, reviewed_at = ?, review_notes = ?
            WHERE id = ?
            """,
            (final_status, reviewer["id"], now, review_notes.strip(), change_request_id),
        )
        record_audit_event(
            action=f"CHANGE_REQUEST_{clean_decision.upper()}",
            entity_type=cr["record_type"],
            entity_id=cr["record_id"],
            change_summary=f"Change request #{change_request_id} {final_status}: {review_notes.strip()}",
            status=final_status,
            actor=reviewer,
            conn=conn,
        )

    res = query_one("SELECT * FROM change_requests WHERE id = ?", (change_request_id,), db_path=db_path)
    assert res is not None
    return res


def get_pending_approvals(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT ar.*, u.username AS submitter_username, u.full_name AS submitter_name
        FROM approval_requests ar
        JOIN users u ON ar.submitted_by = u.id
        WHERE ar.status = 'Pending'
        ORDER BY ar.submitted_at ASC
        """,
        db_path=db_path,
    )


def get_audit_logs(
    actor: dict[str, Any],
    limit: int = 300,
    action_filter: Optional[str] = None,
    entity_filter: Optional[str] = None,
    search_query: Optional[str] = None,
    db_path: Optional[str] = None,
) -> list[dict[str, Any]]:
    require_permission(actor, "audit.view", db_path=db_path)
    clauses = []
    params: list[Any] = []
    if action_filter and action_filter != "All":
        clauses.append("action = ?")
        params.append(action_filter)
    if entity_filter and entity_filter != "All":
        clauses.append("entity_type = ?")
        params.append(entity_filter)
    if search_query and search_query.strip():
        q = f"%{search_query.strip()}%"
        clauses.append(
            "(username LIKE ? OR action LIKE ? OR entity_type LIKE ? OR COALESCE(module,'') LIKE ? "
            "OR COALESCE(record_id,'') LIKE ? OR change_summary LIKE ? OR COALESCE(previous_value,'') LIKE ? OR COALESCE(new_value,'') LIKE ?)"
        )
        params.extend([q, q, q, q, q, q, q, q])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(int(limit))
    return query_all(
        f"""
        SELECT id, event_uuid, username, user_role, action, entity_type, entity_id,
               COALESCE(NULLIF(module, ''), entity_type) AS module,
               COALESCE(record_id, entity_id) AS record_id,
               previous_value, new_value,
               timestamp, change_summary, status
        FROM audit_logs
        {where}
        ORDER BY id DESC
        LIMIT ?
        """,
        params,
        db_path=db_path,
    )

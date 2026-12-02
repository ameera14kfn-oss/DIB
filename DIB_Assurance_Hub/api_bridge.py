"""
JSON stdin/stdout bridge allowing the Express/Node server to execute the exact
DIB Assurance Hub Python backend (migrate_db, auth, governance, assurance)
against data/cybr201.db with zero shell interpolation.
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import assurance
import auth
import governance
from db import get_db_path, query_all, query_one
from migrate_db import create_timestamped_backup, inspect_database_state, run_migrations


def _rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    return query_all(sql, params)


def _actor(actor_id: Any) -> dict[str, Any]:
    if actor_id is None:
        raise PermissionError("Authentication is required.")
    user = auth.get_user_by_id(int(actor_id))
    if not user:
        raise PermissionError("Authenticated user no longer exists.")
    return user


def handle_request(req: dict[str, Any]) -> dict[str, Any]:
    action = req.get("action")
    actor_id = req.get("actor_id")
    p = req.get("payload") or {}

    if action == "migrate":
        report = run_migrations(seed_baseline=True, create_backup=True)
        return {"ok": True, "data": report}

    if action == "bootstrap_status":
        depts = _rows("SELECT id, name FROM departments ORDER BY id")
        mandatory = auth.get_mandatory_policies()
        return {
            "ok": True,
            "data": {
                "has_admin": auth.has_any_admin(),
                "departments": depts,
                "mandatory_policy_count": len(mandatory),
            },
        }

    if action == "bootstrap_admin":
        user = auth.bootstrap_initial_admin(
            username=p.get("username", ""),
            email=p.get("email", ""),
            full_name=p.get("full_name", ""),
            password=p.get("password", ""),
            department_id=p.get("department_id"),
        )
        return {"ok": True, "data": {"user": _sanitize_user(user)}}

    if action == "auto_session":
        user = auth.ensure_workspace_user()
        return {"ok": True, "data": {"user": _sanitize_user(user)}}

    if action == "login":
        res = auth.authenticate_user(p.get("username", ""), p.get("password", ""))
        out = {
            "ok": res["ok"],
            "status": res["status"],
            "message": res["message"],
            "user": _sanitize_user(res["user"]) if res.get("user") else None,
            "pending_policies": res.get("pending_policies") or [],
        }
        return {"ok": True, "data": out}

    if action == "register":
        user = auth.register_employee_pending_policies(
            username=p.get("username", ""),
            email=p.get("email", ""),
            full_name=p.get("full_name", ""),
            password=p.get("password", ""),
            department_id=p.get("department_id"),
            job_title=p.get("job_title", "Employee"),
        )
        pending = auth.get_pending_mandatory_policies(user["id"])
        return {
            "ok": True,
            "data": {
                "user": _sanitize_user(user),
                "pending_policies": pending,
            },
        }

    if action == "get_pending_policies":
        uid = int(p.get("user_id") or actor_id)
        user = auth.get_user_by_id(uid)
        if not user:
            raise ValueError("User not found.")
        pending = auth.get_pending_mandatory_policies(uid)
        return {
            "ok": True,
            "data": {
                "user": _sanitize_user(user),
                "pending_policies": pending,
            },
        }

    if action == "acknowledge_policy":
        uid = int(p.get("user_id") or actor_id)
        res = auth.acknowledge_policy(
            user_id=uid,
            policy_id=int(p["policy_id"]),
            context=p.get("context", "Registration"),
        )
        return {
            "ok": True,
            "data": {
                "acknowledged_policy_id": res["acknowledged_policy_id"],
                "policy_version": res["policy_version"],
                "remaining_mandatory_count": res["remaining_mandatory_count"],
                "registration_completed": res["registration_completed"],
                "user": _sanitize_user(res["user"]) if res.get("user") else None,
            },
        }

    if action == "logout":
        if actor_id:
            u = auth.get_user_by_id(int(actor_id))
            auth.record_logout(u)
        return {"ok": True, "data": {}}

    # All remaining routes require an authenticated active user
    actor = _actor(actor_id)
    if int(actor["is_active"]) != 1 or actor["registration_status"] != "Active":
        raise PermissionError("Account is not active.")

    if action == "me":
        pending = auth.get_pending_mandatory_policies(actor["id"])
        return {
            "ok": True,
            "data": {
                "user": _sanitize_user(actor),
                "pending_policies": pending,
            },
        }

    if action == "dashboard":
        return {"ok": True, "data": _build_dashboard(actor)}

    if action == "profile":
        pub_pols = _rows("SELECT * FROM policies WHERE status = 'Published' ORDER BY id")
        acks = auth.get_user_acknowledgments(actor["id"])
        return {
            "ok": True,
            "data": {
                "user": _sanitize_user(actor),
                "published_policies": pub_pols,
                "acknowledgments": acks,
            },
        }

    if action == "org_assets_data":
        return {
            "ok": True,
            "data": {
                "organizations": _rows("SELECT * FROM organizations ORDER BY id"),
                "departments": _rows(
                    """
                    SELECT d.id, d.name, d.organization_id, d.head_of_department, d.description,
                           d.created_at, d.updated_at, o.name AS organization
                    FROM departments d LEFT JOIN organizations o ON d.organization_id = o.id
                    ORDER BY d.id
                    """
                ),
                "assets": _rows(
                    "SELECT a.*, d.name AS department FROM assets a LEFT JOIN departments d ON a.department_id = d.id ORDER BY a.id"
                ),
            },
        }

    if action == "add_organization":
        oid = assurance.add_organization(
            actor, p.get("name", ""), p.get("description", ""), p.get("industry", ""), p.get("country", "")
        )
        return {"ok": True, "data": {"id": oid}}

    if action == "update_organization":
        org = assurance.update_organization(
            actor,
            int(p["id"]),
            p.get("name", ""),
            p.get("description", ""),
            p.get("industry", ""),
            p.get("country", ""),
        )
        return {"ok": True, "data": org}

    if action == "add_department":
        did = assurance.add_department(
            actor,
            p.get("name", ""),
            int(p["organization_id"]),
            p.get("head_of_department", ""),
            p.get("description", ""),
        )
        return {"ok": True, "data": {"id": did}}

    if action == "update_department":
        dept = assurance.update_department(
            actor,
            int(p["id"]),
            p.get("name", ""),
            int(p["organization_id"]),
            p.get("head_of_department", ""),
            p.get("description", ""),
        )
        return {"ok": True, "data": dept}

    if action == "add_asset":
        aid = assurance.add_asset(
            actor,
            p.get("name", ""),
            int(p["department_id"]),
            p.get("owner", ""),
            p.get("classification", "Internal"),
            p.get("criticality", "Medium"),
            p.get("description", ""),
            acquisition_date=p.get("acquisition_date"),
            last_review_date=p.get("last_review_date"),
            next_review_date=p.get("next_review_date"),
        )
        return {"ok": True, "data": {"id": aid}}

    if action == "update_asset":
        asset = assurance.update_asset(
            actor,
            int(p["id"]),
            p.get("name", ""),
            int(p["department_id"]),
            p.get("owner", ""),
            p.get("classification", "Internal"),
            p.get("criticality", "Medium"),
            p.get("description", ""),
            acquisition_date=p.get("acquisition_date"),
            last_review_date=p.get("last_review_date"),
            next_review_date=p.get("next_review_date"),
        )
        return {"ok": True, "data": asset}

    if action == "policies_data":
        if actor["role_name"] == "Employee":
            pols = _rows("SELECT * FROM policies WHERE status = 'Published' ORDER BY id")
            versions = []
            acks = auth.get_user_acknowledgments(actor["id"])
        else:
            pols = _rows("SELECT * FROM policies ORDER BY id")
            versions = _rows(
                """
                SELECT pv.*, p.policy_code, p.title, u.username AS changed_by_username
                FROM policy_versions pv
                JOIN policies p ON pv.policy_id = p.id
                LEFT JOIN users u ON pv.changed_by = u.id
                ORDER BY pv.id DESC
                """
            )
            acks = _rows(
                """
                SELECT u.username, u.full_name, u.registration_status,
                       p.policy_code, p.title AS policy_title,
                       pa.policy_version, pa.acknowledgment_status, pa.acknowledged_at, pa.acknowledgment_context
                FROM policy_acknowledgments pa
                JOIN users u ON pa.user_id = u.id
                JOIN policies p ON pa.policy_id = p.id
                ORDER BY pa.acknowledged_at DESC
                """
            )
        return {"ok": True, "data": {"policies": pols, "versions": versions, "acknowledgments": acks}}

    if action == "create_policy":
        pol = governance.create_policy(
            actor, p.get("data") or {}, bool(p.get("submit_for_approval")), p.get("submission_notes", "")
        )
        return {"ok": True, "data": pol}

    if action == "edit_policy":
        pol = governance.edit_policy(
            actor,
            int(p["policy_id"]),
            p.get("data") or {},
            p.get("change_summary", ""),
            bool(p.get("submit_for_approval")),
            bool(p.get("major_version")),
            preserve_status=bool(p.get("preserve_status")),
        )
        return {"ok": True, "data": pol}

    if action == "submit_policy":
        req_id = governance.submit_policy_for_approval(actor, int(p["policy_id"]), p.get("notes", ""))
        return {"ok": True, "data": {"request_id": req_id}}

    if action == "publish_policy":
        pol = governance.publish_policy(actor, int(p["policy_id"]))
        return {"ok": True, "data": pol}

    if action == "archive_policy":
        pol = governance.archive_policy(actor, int(p["policy_id"]), p.get("reason", "Superseded"))
        return {"ok": True, "data": pol}

    if action == "controls_data":
        return {
            "ok": True,
            "data": {
                "controls": _rows(
                    """
                    SELECT c.*, p.policy_code, p.title AS related_policy,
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
                               SELECT a2.assessment_mode FROM assessments a2
                               WHERE a2.control_id = c.id
                               ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                           ) AS latest_assessment_mode,
                           (
                               SELECT e2.filename FROM assessments a2
                               LEFT JOIN evidence e2 ON a2.evidence_id = e2.id
                               WHERE a2.control_id = c.id
                               ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                           ) AS latest_evidence,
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
                    """
                ),
                "policies": _rows("SELECT id, policy_code, title, status FROM policies ORDER BY id"),
                "assets": _rows("SELECT id, name FROM assets ORDER BY name"),
                "links": _rows(
                    """
                    SELECT ca.control_id, ca.asset_id, a.name AS asset, c.control_code, c.title AS control,
                           c.nist_function, p.title AS policy, ca.linked_date
                    FROM control_assets ca
                    JOIN assets a ON ca.asset_id = a.id
                    JOIN controls c ON ca.control_id = c.id
                    LEFT JOIN policies p ON c.policy_id = p.id
                    ORDER BY a.name
                    """
                ),
                "versions": _rows(
                    """
                    SELECT cv.*, c.control_code, c.title, u.username AS changed_by_username
                    FROM control_versions cv
                    JOIN controls c ON cv.control_id = c.id
                    LEFT JOIN users u ON cv.changed_by = u.id
                    ORDER BY cv.id DESC
                    """
                ),
            },
        }

    if action == "create_control":
        ctrl = governance.create_control(
            actor, p.get("data") or {}, bool(p.get("submit_for_approval")), p.get("submission_notes", "")
        )
        return {"ok": True, "data": ctrl}

    if action == "edit_control":
        ctrl = governance.edit_control(
            actor,
            int(p["control_id"]),
            p.get("data") or {},
            p.get("change_summary", ""),
            bool(p.get("submit_for_approval")),
            bool(p.get("major_version")),
            preserve_status=bool(p.get("preserve_status")),
        )
        return {"ok": True, "data": ctrl}

    if action == "submit_control":
        req_id = governance.submit_control_for_approval(actor, int(p["control_id"]), p.get("notes", ""))
        return {"ok": True, "data": {"request_id": req_id}}

    if action == "publish_control":
        ctrl = governance.publish_control(actor, int(p["control_id"]))
        return {"ok": True, "data": ctrl}

    if action == "archive_control":
        ctrl = governance.archive_control(actor, int(p["control_id"]), p.get("reason", "Control retired"))
        return {"ok": True, "data": ctrl}

    if action == "link_asset_control":
        assurance.link_asset_to_control(actor, int(p["control_id"]), int(p["asset_id"]))
        return {"ok": True, "data": {}}

    if action == "approvals_data":
        pending = governance.get_pending_approvals()
        for item in pending:
            if item["entity_type"] == "Policy":
                item["entity_detail"] = query_one("SELECT * FROM policies WHERE id = ?", (item["entity_id"],))
            else:
                item["entity_detail"] = query_one("SELECT * FROM controls WHERE id = ?", (item["entity_id"],))
        return {
            "ok": True,
            "data": {
                "pending": pending,
                "change_requests": _rows(
                    "SELECT cr.*, u.username AS requester FROM change_requests cr JOIN users u ON cr.requested_by = u.id ORDER BY cr.id DESC"
                ),
                "history": _rows(
                    "SELECT id, approval_request_id, entity_type, entity_id, action, actor_username, decision_reason, created_at FROM approval_history ORDER BY id DESC"
                ),
                "published_policies": _rows("SELECT id, policy_code, title, version_number FROM policies WHERE status='Published' ORDER BY id"),
                "published_controls": _rows("SELECT id, control_code, title, version_number FROM controls WHERE status='Published' ORDER BY control_code"),
            },
        }

    if action == "review_approval":
        res = governance.review_approval_request(
            actor, int(p["request_id"]), p.get("decision", ""), p.get("reason", "")
        )
        return {"ok": True, "data": res}

    if action == "create_change_request":
        res = governance.create_change_request(
            actor,
            p["record_type"],
            int(p["record_id"]),
            p.get("change_summary", ""),
            p.get("proposed_changes") or {},
            bool(p.get("major_bump")),
        )
        return {"ok": True, "data": res}

    if action == "review_change_request":
        res = governance.review_change_request(
            actor, int(p["change_request_id"]), p.get("decision", ""), p.get("review_notes", "")
        )
        return {"ok": True, "data": res}

    if action == "evidence_assessments_data":
        comp = assurance.get_control_assessment_comparison()
        comp_rows = comp.to_dict("records") if hasattr(comp, "to_dict") else comp
        ct_full = assurance.compute_control_testing_summary()
        ct_public = {k: v for k, v in ct_full.items() if k != "latest_by_control_id"}
        return {
            "ok": True,
            "data": {
                "control_testing": ct_public,
                "evidence": _rows(
                    """
                    SELECT e.id, e.evidence_code, e.filename, e.evidence_type, e.asset_id, e.control_id,
                           a.name AS related_asset, c.control_code AS related_control,
                           e.collection_date, e.upload_date, e.uploaded_by, e.file_size_bytes, e.sha256_hash,
                           e.description, e.last_review_date, e.next_review_date, e.updated_at
                    FROM evidence e
                    LEFT JOIN assets a ON e.asset_id = a.id
                    LEFT JOIN controls c ON e.control_id = c.id
                    ORDER BY e.id DESC
                    """
                ),
                "assessments": _rows(
                    """
                    SELECT a.id, a.control_id, a.evidence_id, c.control_code, c.title, e.filename,
                           a.result, a.assessment_mode, a.assessment_date,
                           a.testing_start_date, a.testing_completion_date, a.notes, a.created_at, a.updated_at
                    FROM assessments a
                    LEFT JOIN controls c ON a.control_id = c.id
                    LEFT JOIN evidence e ON a.evidence_id = e.id
                    ORDER BY a.id DESC
                    """
                ),
                "comparison": comp_rows,
                "controls": _rows("SELECT id, control_code, title FROM controls ORDER BY control_code"),
                "assets": _rows("SELECT id, name FROM assets ORDER BY name"),
            },
        }

    if action == "upload_evidence":
        raw = base64.b64decode(p.get("content_b64", ""))
        ev = assurance.upload_evidence(
            actor,
            raw_filename=p.get("filename", ""),
            raw_bytes=raw,
            asset_id=p.get("asset_id"),
            control_id=p.get("control_id"),
            collection_date=p.get("collection_date"),
            description=p.get("description", ""),
        )
        return {"ok": True, "data": ev}

    if action == "update_evidence_metadata":
        ev = assurance.update_evidence_metadata(
            actor,
            int(p["id"]),
            evidence_code=p.get("evidence_code", ""),
            asset_id=p.get("asset_id"),
            control_id=p.get("control_id"),
            collection_date=p.get("collection_date"),
            description=p.get("description", ""),
            last_review_date=p.get("last_review_date"),
            next_review_date=p.get("next_review_date"),
        )
        return {"ok": True, "data": ev}

    if action == "run_automated_assessments":
        res = assurance.run_automated_assessments(actor)
        return {"ok": True, "data": res}

    if action == "record_manual_assessment":
        aid = assurance.record_manual_assessment(
            actor,
            int(p["control_id"]),
            int(p["evidence_id"]),
            p["result"],
            p.get("notes", ""),
            assessment_date=p.get("assessment_date"),
            testing_start_date=p.get("testing_start_date"),
            testing_completion_date=p.get("testing_completion_date"),
        )
        return {"ok": True, "data": {"id": aid}}

    if action == "update_assessment":
        row = assurance.update_assessment(
            actor,
            int(p["id"]),
            int(p["control_id"]),
            int(p["evidence_id"]),
            p["result"],
            assessment_date=p.get("assessment_date"),
            testing_start_date=p.get("testing_start_date"),
            testing_completion_date=p.get("testing_completion_date"),
            notes=p.get("notes", ""),
        )
        return {"ok": True, "data": row}

    if action == "risks_data":
        th = assurance.get_risk_thresholds()
        risks = _rows(
            """
            SELECT r.*, a.name AS asset_name, c.control_code, c.title AS control_title,
                   (
                       SELECT a2.result FROM assessments a2
                       WHERE a2.control_id = r.control_id
                       ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                   ) AS control_latest_result,
                   (
                       SELECT a2.assessment_date FROM assessments a2
                       WHERE a2.control_id = r.control_id
                       ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                   ) AS control_latest_date,
                   (
                       SELECT COUNT(*) FROM findings f2
                       WHERE f2.control_id = r.control_id AND UPPER(TRIM(f2.status)) != 'CLOSED'
                   ) AS control_open_findings_count
            FROM risks r
            LEFT JOIN assets a ON r.asset_id = a.id
            LEFT JOIN controls c ON r.control_id = c.id
            ORDER BY r.risk_score DESC, r.id DESC
            """
        )
        for r in risks:
            r["risk_level_computed"] = assurance.classify_risk_level(int(r.get("risk_score") or 0), th)
        return {
            "ok": True,
            "data": {
                "thresholds": th,
                "risks": risks,
                "assets": _rows("SELECT id, name FROM assets ORDER BY name"),
                "controls": _rows("SELECT id, control_code, title FROM controls ORDER BY control_code"),
            },
        }

    if action == "create_risk":
        r = assurance.create_risk(
            actor,
            title=p.get("title", ""),
            description=p.get("description", ""),
            category=p.get("category", "Operational"),
            asset_id=p.get("asset_id"),
            control_id=p.get("control_id"),
            likelihood=int(p.get("likelihood", 3)),
            impact=int(p.get("impact", 3)),
            treatment_strategy=p.get("treatment_strategy", "Mitigate"),
            owner=p.get("owner", ""),
            status=p.get("status", "Open"),
            identified_date=p.get("identified_date"),
            review_date=p.get("review_date"),
            target_resolution_date=p.get("target_resolution_date"),
            risk_code=p.get("risk_code", ""),
        )
        return {"ok": True, "data": r}

    if action == "update_risk":
        r = assurance.update_risk(
            actor,
            risk_id=int(p["id"]),
            title=p.get("title", ""),
            description=p.get("description", ""),
            category=p.get("category", "Operational"),
            asset_id=p.get("asset_id"),
            control_id=p.get("control_id"),
            likelihood=int(p.get("likelihood", 3)),
            impact=int(p.get("impact", 3)),
            treatment_strategy=p.get("treatment_strategy", "Mitigate"),
            owner=p.get("owner", ""),
            status=p.get("status", "Open"),
            identified_date=p.get("identified_date"),
            review_date=p.get("review_date"),
            target_resolution_date=p.get("target_resolution_date"),
        )
        return {"ok": True, "data": r}

    if action == "findings_data":
        th = assurance.get_risk_thresholds()
        findings = _rows(
            """
            SELECT f.*, c.control_code, c.title AS control_title, a.name AS asset, e.filename AS evidence,
                   (
                       SELECT a2.result FROM assessments a2
                       WHERE a2.control_id = f.control_id
                       ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                   ) AS latest_control_result,
                   (
                       SELECT a2.assessment_date FROM assessments a2
                       WHERE a2.control_id = f.control_id
                       ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                   ) AS latest_control_assessment_date,
                   (
                       SELECT a2.notes FROM assessments a2
                       WHERE a2.control_id = f.control_id
                       ORDER BY a2.assessment_date DESC, a2.id DESC LIMIT 1
                   ) AS latest_control_assessment_notes
            FROM findings f
            LEFT JOIN controls c ON f.control_id = c.id
            LEFT JOIN assets a ON f.asset_id = a.id
            LEFT JOIN evidence e ON f.evidence_id = e.id
            ORDER BY f.risk_score DESC, f.id DESC
            """
        )
        for f in findings:
            f["risk_level_computed"] = assurance.classify_risk_level(int(f.get("risk_score") or 0), th)
        return {
            "ok": True,
            "data": {
                "thresholds": th,
                "findings": findings,
                "controls": _rows("SELECT id, control_code, title FROM controls ORDER BY control_code"),
                "assets": _rows("SELECT id, name FROM assets ORDER BY name"),
                "evidence": _rows("SELECT id, filename FROM evidence ORDER BY id DESC"),
            },
        }

    if action == "create_finding":
        res = assurance.create_finding(
            actor,
            p.get("title", ""),
            int(p["control_id"]),
            int(p["asset_id"]),
            int(p["evidence_id"]),
            int(p["likelihood"]),
            int(p["impact"]),
            p.get("owner", ""),
            description=p.get("description", ""),
            corrective_action=p.get("corrective_action", ""),
            due_date=p.get("due_date", ""),
            discovery_date=p.get("discovery_date", ""),
        )
        return {"ok": True, "data": res}

    if action == "update_finding":
        res = assurance.update_finding(
            actor,
            int(p["id"]),
            p.get("title", ""),
            int(p["control_id"]),
            int(p["asset_id"]),
            int(p["evidence_id"]),
            int(p["likelihood"]),
            int(p["impact"]),
            p.get("owner", ""),
            status=p.get("status", "Open"),
            description=p.get("description", ""),
            corrective_action=p.get("corrective_action", ""),
            discovery_date=p.get("discovery_date"),
            due_date=p.get("due_date"),
            closure_date=p.get("closure_date"),
        )
        return {"ok": True, "data": res}

    if action == "incidents_data":
        return {
            "ok": True,
            "data": {
                "incidents": _rows(
                    """
                    SELECT i.*, a.name AS affected_asset, e.filename AS event_evidence
                    FROM incidents i
                    LEFT JOIN assets a ON i.asset_id = a.id
                    LEFT JOIN evidence e ON i.evidence_id = e.id
                    ORDER BY i.id DESC
                    """
                ),
                "timelines": _rows("SELECT * FROM incident_timeline ORDER BY id ASC"),
                "assets": _rows("SELECT id, name FROM assets ORDER BY name"),
                "evidence": _rows("SELECT id, filename FROM evidence ORDER BY id DESC"),
            },
        }

    if action == "create_incident":
        inc_id = assurance.create_incident(
            actor,
            p.get("incident_code", ""),
            p.get("title", ""),
            p.get("severity", "Medium"),
            p.get("status", "Open"),
            int(p["asset_id"]),
            int(p["evidence_id"]),
            p.get("description", ""),
            assigned_owner=p.get("assigned_owner", ""),
            detection_date=p.get("detection_date", ""),
            response_actions=p.get("response_actions", ""),
            incident_date=p.get("incident_date", ""),
            resolution_date=p.get("resolution_date", ""),
        )
        return {"ok": True, "data": {"id": inc_id}}

    if action == "update_incident":
        inc = assurance.update_incident(
            actor,
            int(p["id"]),
            p.get("incident_code", ""),
            p.get("title", ""),
            p.get("severity", "Medium"),
            p.get("status", "Open"),
            int(p["asset_id"]),
            int(p["evidence_id"]),
            description=p.get("description", ""),
            assigned_owner=p.get("assigned_owner", ""),
            response_actions=p.get("response_actions", ""),
            incident_date=p.get("incident_date"),
            detection_date=p.get("detection_date"),
            resolution_date=p.get("resolution_date"),
            closure_date=p.get("closure_date"),
        )
        return {"ok": True, "data": inc}

    if action == "update_incident_timeline":
        assurance.update_incident_and_timeline(
            actor,
            int(p["incident_id"]),
            p.get("new_status", "Investigating"),
            p.get("timeline_action", ""),
            response_actions=p.get("response_actions", ""),
        )
        return {"ok": True, "data": {}}

    if action == "remediation_data":
        return {
            "ok": True,
            "data": {
                "findings": _rows("SELECT id, finding_code, title, status, owner, risk_score, due_date FROM findings ORDER BY id DESC"),
                "actions": _rows(
                    """
                    SELECT ca.*, f.finding_code, f.title AS finding
                    FROM corrective_actions ca JOIN findings f ON ca.finding_id = f.id
                    ORDER BY ca.id DESC
                    """
                ),
                "retests": _rows(
                    """
                    SELECT r.*, f.finding_code, f.title AS finding, e.filename AS evidence, f.status AS finding_status
                    FROM retests r
                    JOIN findings f ON r.finding_id = f.id
                    LEFT JOIN evidence e ON r.evidence_id = e.id
                    ORDER BY r.id DESC
                    """
                ),
                "evidence": _rows("SELECT id, filename FROM evidence ORDER BY id DESC"),
            },
        }

    if action == "add_corrective_action":
        ca_id = assurance.add_corrective_action(
            actor,
            int(p["finding_id"]),
            p.get("action_description", ""),
            p.get("status", "Planned"),
            assigned_to=p.get("assigned_to", ""),
            due_date=p.get("due_date", ""),
            progress_notes=p.get("progress_notes", ""),
            assigned_date=p.get("assigned_date", ""),
            completion_date=p.get("completion_date", ""),
        )
        return {"ok": True, "data": {"id": ca_id}}

    if action == "update_corrective_action":
        if "action_description" in p:
            row = assurance.update_corrective_action(
                actor,
                int(p.get("action_id") or p["id"]),
                int(p["finding_id"]),
                p.get("action_description", ""),
                p.get("status", "Planned"),
                assigned_to=p.get("assigned_to", ""),
                assigned_date=p.get("assigned_date"),
                due_date=p.get("due_date"),
                completion_date=p.get("completion_date"),
                progress_notes=p.get("progress_notes", ""),
            )
            return {"ok": True, "data": row}
        assurance.update_corrective_action_status(
            actor, int(p["action_id"]), p["status"], p.get("progress_notes", "")
        )
        return {"ok": True, "data": {}}

    if action == "record_retest":
        out = assurance.record_retest_and_review(
            actor,
            int(p["finding_id"]),
            p["result"],
            int(p["evidence_id"]),
            p.get("notes", ""),
            bool(p.get("authorize_closure")),
            retest_date=p.get("retest_date"),
            next_retest_date=p.get("next_retest_date"),
        )
        return {"ok": True, "data": out}

    if action == "update_retest":
        row = assurance.update_retest(
            actor,
            int(p["id"]),
            int(p["finding_id"]),
            p["result"],
            int(p["evidence_id"]),
            retest_date=p.get("retest_date"),
            next_retest_date=p.get("next_retest_date"),
            notes=p.get("notes", ""),
        )
        return {"ok": True, "data": row}

    if action == "authorize_finding_closure":
        assurance.authorize_finding_closure(actor, int(p["finding_id"]), p.get("notes", ""))
        return {"ok": True, "data": {}}

    if action == "review_alerts":
        return {"ok": True, "data": assurance.compute_review_and_expiry_alerts()}

    if action == "global_search":
        q = (p.get("query") or "").strip()
        return {"ok": True, "data": _run_global_search(actor, q)}

    if action == "reports_data":
        payload = assurance.build_assurance_report_payload(actor)
        out = {}
        for k, v in payload.items():
            if k == "control_testing" and isinstance(v, dict):
                out[k] = {ck: cv for ck, cv in v.items() if ck != "latest_by_control_id"}
            else:
                out[k] = v.to_dict("records") if hasattr(v, "to_dict") else v
        return {"ok": True, "data": out}

    if action == "reports_pdf":
        payload = assurance.build_assurance_report_payload(actor)
        pdf_bytes = assurance.generate_pdf_report_bytes(actor, payload)
        return {"ok": True, "data": {"pdf_base64": base64.b64encode(pdf_bytes).decode("ascii")}}

    if action == "audit_logs":
        logs = governance.get_audit_logs(
            actor,
            limit=int(p.get("limit", 300)),
            action_filter=p.get("action_filter"),
            entity_filter=p.get("entity_filter"),
            search_query=p.get("search_query"),
        )
        actions = [r["action"] for r in _rows("SELECT DISTINCT action FROM audit_logs ORDER BY action")]
        entities = [r["entity_type"] for r in _rows("SELECT DISTINCT entity_type FROM audit_logs ORDER BY entity_type")]
        return {"ok": True, "data": {"logs": logs, "actions": actions, "entities": entities}}

    if action == "admin_data":
        users = auth.list_users(actor)
        state = inspect_database_state()
        return {
            "ok": True,
            "data": {
                "users": users,
                "departments": _rows("SELECT id, name FROM departments ORDER BY id"),
                "allow_self_approval": governance.get_allow_self_approval(),
                "risk_thresholds": assurance.get_risk_thresholds(),
                "db_state": state,
            },
        }

    if action == "admin_create_user":
        u = auth.admin_create_user(
            actor,
            p.get("username", ""),
            p.get("email", ""),
            p.get("full_name", ""),
            p.get("password", ""),
            p.get("role_name", "Employee"),
            department_id=p.get("department_id"),
            job_title=p.get("job_title", ""),
            activate_immediately=bool(p.get("activate_immediately")),
        )
        return {"ok": True, "data": _sanitize_user(u)}

    if action == "admin_update_user":
        u = auth.admin_update_user_role_and_status(
            actor, int(p["target_user_id"]), p["role_name"], bool(p["is_active"])
        )
        return {"ok": True, "data": _sanitize_user(u)}

    if action == "admin_update_settings":
        if "allow_self_approval" in p:
            governance.set_allow_self_approval(actor, bool(p["allow_self_approval"]))
        if "risk_thresholds" in p:
            rt = p["risk_thresholds"]
            assurance.update_risk_thresholds(actor, int(rt["critical"]), int(rt["high"]), int(rt["medium"]))
        return {"ok": True, "data": {}}

    if action == "admin_backup":
        auth.require_permission(actor, "settings.manage")
        bpath = create_timestamped_backup(reason="manual_admin")
        if bpath:
            auth.record_audit_event("DATABASE_BACKUP", "Database", bpath.name, f"Created manual backup '{bpath.name}'.", actor=actor)
        return {"ok": True, "data": {"backup_file": bpath.name if bpath else None}}

    raise ValueError(f"Unknown action: {action}")


def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in user.items() if k != "password_hash"}


def _run_global_search(actor: dict[str, Any], query_text: str) -> list[dict[str, Any]]:
    if not query_text:
        return []
    q = f"%{query_text}%"
    results: list[dict[str, Any]] = []
    if actor["role_name"] == "Employee":
        for p in _rows(
            "SELECT id, policy_code, title, status FROM policies WHERE status='Published' AND (title LIKE ? OR policy_code LIKE ?) LIMIT 8",
            (q, q),
        ):
            results.append({"module": "Policies", "page": "policies", "id": p["id"], "code": p.get("policy_code") or f"POL-{p['id']}", "title": p["title"], "meta": p["status"]})
        return results

    queries = [
        ("Organizations", "org-assets", "SELECT id, name AS title, COALESCE(industry, 'Organization') AS meta FROM organizations WHERE name LIKE ? OR COALESCE(description,'') LIKE ? LIMIT 5", "ORG"),
        ("Assets & Systems", "org-assets", "SELECT id, name AS title, classification || ' · ' || criticality AS meta FROM assets WHERE name LIKE ? OR COALESCE(owner,'') LIKE ? LIMIT 6", "AST"),
        ("Policies", "policies", "SELECT id, COALESCE(policy_code, '') AS code, title, status AS meta FROM policies WHERE title LIKE ? OR COALESCE(policy_code,'') LIKE ? LIMIT 6", "POL"),
        ("Security Controls", "controls", "SELECT id, control_code AS code, title, nist_function || ' · ' || status AS meta FROM controls WHERE title LIKE ? OR control_code LIKE ? LIMIT 6", "CTL"),
        ("Evidence", "evidence", "SELECT id, COALESCE(evidence_code, '') AS code, filename AS title, COALESCE(evidence_type,'file') AS meta FROM evidence WHERE filename LIKE ? OR COALESCE(evidence_code,'') LIKE ? LIMIT 6", "EV"),
        ("Risk Register", "risks", "SELECT id, COALESCE(risk_code, '') AS code, title, risk_level || ' · ' || status AS meta FROM risks WHERE title LIKE ? OR COALESCE(risk_code,'') LIKE ? LIMIT 6", "RSK"),
        ("Findings", "findings", "SELECT id, COALESCE(finding_code, '') AS code, title, risk_level || ' · ' || status AS meta FROM findings WHERE title LIKE ? OR COALESCE(finding_code,'') LIKE ? LIMIT 6", "FND"),
        ("Incidents", "incidents", "SELECT id, incident_code AS code, title, severity || ' · ' || status AS meta FROM incidents WHERE title LIKE ? OR incident_code LIKE ? LIMIT 6", "INC"),
    ]
    for mod, page, sql, prefix in queries:
        for r in _rows(sql, (q, q)):
            results.append({
                "module": mod,
                "page": page,
                "id": r["id"],
                "code": r.get("code") or f"{prefix}-{r['id']:03d}",
                "title": r["title"],
                "meta": r.get("meta") or "",
            })
    return results[:30]


def _build_dashboard(actor: dict[str, Any]) -> dict[str, Any]:
    role = actor["role_name"]
    if role == "Employee":
        pub_pols = int(query_one("SELECT COUNT(*) AS n FROM policies WHERE status = 'Published'")["n"])
        acks = auth.get_user_acknowledgments(actor["id"])
        pending = auth.get_pending_mandatory_policies(actor["id"])
        return {
            "mode": "employee",
            "published_policies": pub_pols,
            "my_acknowledgments": len(acks),
            "pending_mandatory": len(pending),
        }

    th = assurance.get_risk_thresholds()
    active_users = _rows("SELECT id, username FROM users WHERE is_active = 1")
    pending_users = _rows("SELECT username FROM users WHERE is_active = 0 OR policies_acknowledged = 0")
    mandatory_pols = _rows(
        "SELECT id, policy_code, COALESCE(version_number, '1.0') AS ver FROM policies WHERE mandatory_acknowledgment = 1 AND status IN ('Published', 'Approved')"
    )
    ack_rate = 0.0
    if active_users and mandatory_pols:
        total_req = len(active_users) * len(mandatory_pols)
        done = 0
        for u in active_users:
            for mp in mandatory_pols:
                if query_one(
                    "SELECT 1 FROM policy_acknowledgments WHERE user_id = ? AND policy_id = ? AND policy_version = ? AND acknowledgment_status = 'Acknowledged'",
                    (u["id"], mp["id"], mp["ver"]),
                ):
                    done += 1
        ack_rate = round((done / total_req) * 100, 1)

    latest_run = query_one("SELECT MAX(assessment_date) AS latest_date FROM assessments WHERE notes LIKE 'Automated check:%'")
    latest_results = []
    if latest_run and latest_run.get("latest_date"):
        latest_results = _rows(
            """
            SELECT c.control_code, c.title AS control, a.result, a.assessment_date, a.notes
            FROM assessments a LEFT JOIN controls c ON a.control_id = c.id
            WHERE a.notes LIKE 'Automated check:%' AND a.assessment_date = ?
            ORDER BY c.control_code
            """,
            (latest_run["latest_date"],),
        )

    latest_control_assessments = _rows(
        """
        SELECT c.control_code, c.title AS control, a.result, a.assessment_mode, a.assessment_date,
               e.filename AS evidence, a.notes,
               (
                   SELECT COALESCE(GROUP_CONCAT(COALESCE(f2.finding_code, 'FND-' || f2.id) || ' (' || f2.status || ')', '; '), '')
                   FROM findings f2
                   WHERE f2.control_id = c.id AND UPPER(TRIM(f2.status)) != 'CLOSED'
               ) AS open_exceptions
        FROM assessments a
        JOIN (
            SELECT control_id, MAX(id) AS max_id
            FROM assessments
            WHERE control_id IS NOT NULL
            GROUP BY control_id
        ) latest ON a.id = latest.max_id
        JOIN controls c ON a.control_id = c.id
        LEFT JOIN evidence e ON a.evidence_id = e.id
        ORDER BY c.control_code
        """
    )

    review_alerts = assurance.compute_review_and_expiry_alerts()
    recent_activity = _rows(
        """
        SELECT id, username, user_role, action, COALESCE(NULLIF(module,''), entity_type) AS module,
               COALESCE(record_id, entity_id) AS record_id, timestamp, change_summary, status
        FROM audit_logs
        ORDER BY id DESC
        LIMIT 8
        """
    )

    ct_full = assurance.compute_control_testing_summary()
    ct_public = {k: v for k, v in ct_full.items() if k != "latest_by_control_id"}
    validation_flags = assurance.compute_validation_flags()
    open_only_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'OPEN'")["n"])
    mitigating_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'MITIGATING'")["n"])
    accepted_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'ACCEPTED'")["n"])
    closed_risks = int(query_one("SELECT COUNT(*) AS n FROM risks WHERE UPPER(TRIM(status)) = 'CLOSED'")["n"])
    open_risks_excl_accepted = open_only_risks + mitigating_risks
    in_remediation_findings = int(query_one("SELECT COUNT(*) AS n FROM findings WHERE UPPER(TRIM(status)) = 'IN REMEDIATION'")["n"])
    open_findings_count = int(query_one("SELECT COUNT(*) AS n FROM findings WHERE UPPER(TRIM(status)) = 'OPEN'")["n"])
    closed_findings_count = int(query_one("SELECT COUNT(*) AS n FROM findings WHERE UPPER(TRIM(status)) = 'CLOSED'")["n"])

    return {
        "mode": "enterprise",
        "control_testing": ct_public,
        "validation_flags": validation_flags,
        "metrics": {
            "total_orgs": int(query_one("SELECT COUNT(*) AS n FROM organizations")["n"]),
            "total_depts": int(query_one("SELECT COUNT(*) AS n FROM departments")["n"]),
            "total_assets": int(query_one("SELECT COUNT(*) AS n FROM assets")["n"]),
            "total_policies": int(query_one("SELECT COUNT(*) AS n FROM policies")["n"]),
            "published_policies": int(query_one("SELECT COUNT(*) AS n FROM policies WHERE status = 'Published'")["n"]),
            "draft_policies": int(query_one("SELECT COUNT(*) AS n FROM policies WHERE status = 'Draft'")["n"]),
            "pending_policies": int(query_one("SELECT COUNT(*) AS n FROM policies WHERE status = 'Under Review'")["n"]),
            "total_controls": ct_public["total_controls"],
            "published_controls": int(query_one("SELECT COUNT(*) AS n FROM controls WHERE status = 'Published'")["n"]),
            "pending_controls": int(query_one("SELECT COUNT(*) AS n FROM controls WHERE status = 'Under Review'")["n"]),
            "tested_controls": ct_public["tested_controls"],
            "untested_controls": ct_public["untested_controls"],
            "passed_controls": ct_public["passed_controls"],
            "failed_controls": ct_public["failed_controls"],
            "control_pass_rate": ct_public["control_pass_rate"],
            "control_coverage_pct": ct_public["coverage_pct"],
            "total_evidence": int(query_one("SELECT COUNT(*) AS n FROM evidence")["n"]),
            "total_assessments": int(query_one("SELECT COUNT(*) AS n FROM assessments")["n"]),
            "passed_assessments": int(query_one("SELECT COUNT(*) AS n FROM assessments WHERE UPPER(TRIM(result)) = 'PASS'")["n"]),
            "failed_assessments": int(query_one("SELECT COUNT(*) AS n FROM assessments WHERE UPPER(TRIM(result)) = 'FAIL'")["n"]),
            "total_risks": int(query_one("SELECT COUNT(*) AS n FROM risks")["n"]),
            "open_only_risks": open_only_risks,
            "mitigating_risks": mitigating_risks,
            "open_risks": open_risks_excl_accepted,
            "accepted_risks": accepted_risks,
            "closed_risks": closed_risks,
            "total_findings": int(query_one("SELECT COUNT(*) AS n FROM findings")["n"]),
            "open_findings": open_findings_count,
            "in_remediation_findings": in_remediation_findings,
            "closed_findings": closed_findings_count,
            "total_incidents": int(query_one("SELECT COUNT(*) AS n FROM incidents")["n"]),
            "open_incidents": int(query_one("SELECT COUNT(*) AS n FROM incidents WHERE UPPER(status) != 'CLOSED' AND UPPER(status) != 'RESOLVED'")["n"]),
            "overdue_reviews": review_alerts["counts"]["overdue_reviews"],
            "overdue_corrective_actions": review_alerts["counts"]["overdue_corrective_actions"],
            "due_within_7_days": review_alerts["counts"]["due_within_7_days"],
            "due_within_30_days": review_alerts["counts"]["due_within_30_days"],
            "ack_rate": ack_rate,
            "active_users_count": len(active_users),
            "mandatory_policies_count": len(mandatory_pols),
            "mandatory_policy_codes": [mp.get("policy_code") or f"POL-{mp['id']}" for mp in mandatory_pols],
            "pending_ack_usernames": [pu["username"] for pu in pending_users],
        },
        "charts": {
            "nist": _rows("SELECT UPPER(nist_function) AS label, COUNT(*) AS value FROM controls GROUP BY UPPER(nist_function) ORDER BY value DESC"),
            "assessments": _rows("SELECT UPPER(TRIM(result)) AS label, COUNT(*) AS value FROM assessments GROUP BY UPPER(TRIM(result))"),
            "control_testing": [
                {"label": "Tested PASS", "value": ct_public["passed_controls"]},
                {"label": "Tested FAIL", "value": ct_public["failed_controls"]},
                {"label": "Untested", "value": ct_public["untested_controls"]},
            ],
            "asset_classification": _rows("SELECT COALESCE(classification, 'Unspecified') AS label, COUNT(*) AS value FROM assets GROUP BY COALESCE(classification, 'Unspecified') ORDER BY value DESC"),
            "risks_by_status": [
                {"label": "Open", "value": open_only_risks},
                {"label": "Mitigating", "value": mitigating_risks},
                {"label": "Accepted", "value": accepted_risks},
                {"label": "Closed", "value": closed_risks},
            ],
            "risks_severity": _rows(
                f"""
                SELECT CASE
                    WHEN risk_score >= {th['critical']} THEN 'Critical'
                    WHEN risk_score >= {th['high']} THEN 'High'
                    WHEN risk_score >= {th['medium']} THEN 'Medium'
                    ELSE 'Low'
                END AS label, COUNT(*) AS value
                FROM risks GROUP BY label
                """
            ),
            "risk_distribution": _rows(
                f"""
                SELECT label, SUM(cnt) AS value FROM (
                    SELECT CASE
                        WHEN risk_score >= {th['critical']} THEN 'Critical'
                        WHEN risk_score >= {th['high']} THEN 'High'
                        WHEN risk_score >= {th['medium']} THEN 'Medium'
                        ELSE 'Low'
                    END AS label, COUNT(*) AS cnt
                    FROM findings GROUP BY label
                    UNION ALL
                    SELECT CASE
                        WHEN risk_score >= {th['critical']} THEN 'Critical'
                        WHEN risk_score >= {th['high']} THEN 'High'
                        WHEN risk_score >= {th['medium']} THEN 'Medium'
                        ELSE 'Low'
                    END AS label, COUNT(*) AS cnt
                    FROM risks GROUP BY label
                ) GROUP BY label
                """
            ),
            "findings_severity": _rows(
                f"""
                SELECT CASE
                    WHEN risk_score >= {th['critical']} THEN 'Critical'
                    WHEN risk_score >= {th['high']} THEN 'High'
                    WHEN risk_score >= {th['medium']} THEN 'Medium'
                    ELSE 'Low'
                END AS label, COUNT(*) AS value
                FROM findings GROUP BY label
                """
            ),
            "policies_status": _rows("SELECT status AS label, COUNT(*) AS value FROM policies GROUP BY status"),
            "controls_status": _rows("SELECT status AS label, COUNT(*) AS value FROM controls GROUP BY status"),
            "user_ack_status": _rows(
                """
                SELECT registration_status AS label,
                       SUM(CASE WHEN policies_acknowledged = 1 THEN 1 ELSE 0 END) AS acknowledged,
                       SUM(CASE WHEN policies_acknowledged = 0 THEN 1 ELSE 0 END) AS pending
                FROM users GROUP BY registration_status
                """
            ),
        },
        "latest_automated_results": latest_results,
        "latest_control_assessments": latest_control_assessments,
        "review_alerts": review_alerts,
        "recent_activity": recent_activity,
    }


def main() -> None:
    try:
        raw = sys.stdin.read()
        req = json.loads(raw) if raw.strip() else {}
        resp = handle_request(req)
        print(json.dumps(resp))
    except PermissionError as exc:
        print(json.dumps({"ok": False, "error": str(exc), "code": 403}))
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc), "code": 400}))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"Server error: {exc}", "code": 500}))


if __name__ == "__main__":
    main()

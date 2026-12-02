"""
Idempotent sample case-study seeder for DIB Assurance Hub (CYBR201).

Populates realistic trial/sample records across all empty governance,
assurance, risk, findings, incident, remediation, and audit tables while:
- Creating a timestamped database backup before writing.
- Preserving every existing organization, department, asset, policy,
  control, control_asset, and user record untouched.
- Leaving `migrate_db.py` clean so automated migration tests remain intact.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
import uuid
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import auth
from db import get_db_path, transaction
from migrate_db import create_timestamped_backup


def _hash_random_password() -> str:
    return auth.hash_password(secrets.token_urlsafe(24) + "!Aa1")


def _table_counts(conn) -> dict[str, int]:
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence' ORDER BY name"
        ).fetchall()
    ]
    return {t: int(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]) for t in tables}


def seed_realistic_sample_data(db_path: Optional[str] = None, create_backup: bool = True) -> dict[str, Any]:
    target = str(db_path or get_db_path())
    backup_path = create_timestamped_backup(db_path=target, reason="pre_sample_seed") if create_backup else None

    summary: dict[str, int] = {}

    with transaction(target) as conn:
        # 1. Additional simulated role accounts (preserve existing id=1 admin untouched)
        role_map = {
            r["role_name"]: int(r["id"])
            for r in conn.execute("SELECT id, role_name FROM user_roles").fetchall()
        }
        sample_users = [
            (
                "sec_manager",
                "sec.manager@dib-sim.local",
                "Security Manager",
                3,
                "Information Security Manager",
                "Security Manager",
                1,
                "Active",
                1,
                "2026-10-15T09:00:00",
                "2026-11-30T11:20:00",
            ),
            (
                "ia_auditor",
                "auditor@dib-sim.local",
                "Internal IA Auditor",
                3,
                "Lead Information Assurance Auditor",
                "Auditor",
                1,
                "Active",
                1,
                "2026-10-18T10:15:00",
                "2026-11-29T15:40:00",
            ),
            (
                "transfer_ops",
                "transfer.ops@dib-sim.local",
                "Transfer Operations Officer",
                1,
                "Senior Money Transfer Specialist",
                "Employee",
                1,
                "Active",
                1,
                "2026-10-20T08:30:00",
                "2026-11-30T09:05:00",
            ),
            (
                "ops_trainee",
                "ops.trainee@dib-sim.local",
                "Operations Onboarding Analyst",
                2,
                "Transfer Control Analyst",
                "Employee",
                0,
                "Pending Policy Acknowledgment",
                0,
                "2026-11-28T13:10:00",
                None,
            ),
        ]
        user_ids: dict[str, int] = {
            r["username"]: int(r["id"])
            for r in conn.execute("SELECT id, username FROM users").fetchall()
        }
        added_users = 0
        for (
            uname,
            email,
            full_name,
            dept_id,
            job_title,
            role_name,
            is_active,
            reg_status,
            pol_ack,
            reg_date,
            last_login,
        ) in sample_users:
            if uname not in user_ids:
                cur = conn.execute(
                    """
                    INSERT INTO users (
                        username, email, full_name, department_id, job_title, password_hash,
                        role_id, is_active, registration_status, policies_acknowledged,
                        registration_date, last_login_date, failed_login_attempts,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        uname,
                        email,
                        full_name,
                        dept_id,
                        job_title,
                        _hash_random_password(),
                        role_map[role_name],
                        is_active,
                        reg_status,
                        pol_ack,
                        reg_date,
                        last_login,
                        reg_date,
                        reg_date,
                    ),
                )
                user_ids[uname] = int(cur.lastrowid)
                added_users += 1
        summary["users_added"] = added_users

        admin_id = user_ids.get("admin", 1)
        mgr_id = user_ids.get("sec_manager", admin_id)
        auditor_id = user_ids.get("ia_auditor", admin_id)
        ops_id = user_ids.get("transfer_ops", admin_id)

        # 2. Additional realistic policies (preserve POL-001 id=1 untouched)
        policy_ids: dict[str, int] = {
            r["policy_code"]: int(r["id"])
            for r in conn.execute("SELECT id, policy_code FROM policies WHERE policy_code IS NOT NULL").fetchall()
        }
        sample_policies = [
            {
                "policy_code": "POL-002",
                "title": "Money Transfer Access & Dual-Control Policy",
                "version_number": "1.0",
                "description": "Governs maker-checker segregation of duties, privileged access reviews, and transfer queue authorization controls.",
                "purpose": "Prevent unauthorized or single-operator money transfer approvals across simulated DIB transfer workflows.",
                "scope": "Applies to Customer Operations, Finance / Transfer Control, and Money Transfer Application operators.",
                "policy_statements": (
                    "1. High-value money transfers require independent maker and checker authorization.\n"
                    "2. Former employee accounts must be disabled immediately upon offboarding.\n"
                    "3. Role assignments on transfer ledgers and beneficiary records must undergo quarterly review."
                ),
                "responsibilities": "Finance / Transfer Control enforces dual approval; IT Security validates RBAC separation quarterly.",
                "enforcement": "Any dual-control bypass is logged as a Critical assurance finding requiring immediate remediation.",
                "effective_date": "2026-10-15",
                "review_date": "2026-12-20",
                "last_review_date": "2026-11-10",
                "next_review_date": "2026-12-20",
                "expiry_date": "2027-10-15",
                "responsible_department": "Finance / Transfer Control",
                "policy_owner": "Security Manager",
                "mandatory_acknowledgment": 1,
                "status": "Published",
                "created_by": mgr_id,
                "approved_by": admin_id,
                "approved_at": "2026-11-10T10:15:00",
                "published_by": admin_id,
                "published_at": "2026-11-10T10:30:00",
                "created_at": "2026-11-08T09:00:00",
                "updated_at": "2026-11-10T10:30:00",
            },
            {
                "policy_code": "POL-003",
                "title": "Security Logging, Monitoring & Incident Response Policy",
                "version_number": "1.0",
                "description": "Defines mandatory Windows logon auditing, firewall connection logging, alert triage timelines, and evidence retention.",
                "purpose": "Ensure rapid detection, containment, and forensic traceability of security events affecting transfer assets.",
                "scope": "Applies to Windows 11 Assessment VM, Security and application logs, and IT Security responders.",
                "policy_statements": (
                    "1. Success and Failure logon events must be audited across all transfer endpoints.\n"
                    "2. Windows Firewall Domain, Private, and Public profiles must log both allowed and blocked connections.\n"
                    "3. Confirmed security incidents must follow documented triage, containment, and closure timelines."
                ),
                "responsibilities": "IT Security monitors event exports and maintains incident timelines through verified resolution.",
                "enforcement": "Disabled audit policies or telemetry gaps constitute a High-severity compliance exception.",
                "effective_date": "2026-12-01",
                "review_date": "2026-12-06",
                "last_review_date": "2026-11-29",
                "next_review_date": "2026-12-06",
                "expiry_date": "2027-12-01",
                "responsible_department": "IT Security",
                "policy_owner": "Security Manager",
                "mandatory_acknowledgment": 1,
                "status": "Under Review",
                "created_by": mgr_id,
                "approved_by": None,
                "approved_at": None,
                "published_by": None,
                "published_at": None,
                "created_at": "2026-11-29T14:00:00",
                "updated_at": "2026-11-30T09:15:00",
            },
            {
                "policy_code": "POL-004",
                "title": "Ledger Backup & Integrity Verification Standard",
                "version_number": "1.0",
                "description": "Establishes cryptographic checksum verification and offline restoration testing for transfer ledgers.",
                "purpose": "Protect transfer ledger completeness and recoverability against tampering or storage corruption.",
                "scope": "Applies to Transfer ledger, Transfer request records, and Python runtime scripts.",
                "policy_statements": (
                    "1. Transfer ledger backups must generate SHA-256 integrity digests prior to archival.\n"
                    "2. Restoration drills must be documented and linked to verified recovery controls."
                ),
                "responsibilities": "IT Security and Finance / Transfer Control jointly verify ledger checksums.",
                "enforcement": "Unverified backups halt scheduled release promotion.",
                "effective_date": "2026-12-01",
                "review_date": "2026-11-25",
                "last_review_date": "2026-10-25",
                "next_review_date": "2026-11-25",
                "expiry_date": "2027-06-01",
                "responsible_department": "IT Security",
                "policy_owner": "Workspace Admin",
                "mandatory_acknowledgment": 0,
                "status": "Draft",
                "created_by": admin_id,
                "approved_by": None,
                "approved_at": None,
                "published_by": None,
                "published_at": None,
                "created_at": "2026-11-25T16:00:00",
                "updated_at": "2026-11-25T16:00:00",
            },
        ]
        added_policies = 0
        for p in sample_policies:
            if p["policy_code"] not in policy_ids:
                cur = conn.execute(
                    """
                    INSERT INTO policies (
                        policy_code, title, version_number, description, purpose, scope,
                        policy_statements, responsibilities, enforcement, effective_date,
                        review_date, last_review_date, next_review_date, expiry_date,
                        responsible_department, policy_owner, mandatory_acknowledgment,
                        status, created_by, approved_by, approved_at, published_by,
                        published_at, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p["policy_code"],
                        p["title"],
                        p["version_number"],
                        p["description"],
                        p["purpose"],
                        p["scope"],
                        p["policy_statements"],
                        p["responsibilities"],
                        p["enforcement"],
                        p["effective_date"],
                        p["review_date"],
                        p["last_review_date"],
                        p["next_review_date"],
                        p["expiry_date"],
                        p["responsible_department"],
                        p["policy_owner"],
                        p["mandatory_acknowledgment"],
                        p["status"],
                        p["created_by"],
                        p["approved_by"],
                        p["approved_at"],
                        p["published_by"],
                        p["published_at"],
                        p["created_at"],
                        p["updated_at"],
                    ),
                )
                pid = int(cur.lastrowid)
                policy_ids[p["policy_code"]] = pid
                snap = dict(conn.execute("SELECT * FROM policies WHERE id = ?", (pid,)).fetchone())
                conn.execute(
                    """
                    INSERT INTO policy_versions
                    (policy_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        p["version_number"],
                        json.dumps(snap),
                        f"Initial baseline draft for {p['policy_code']}",
                        p["created_by"],
                        p["created_at"],
                        p["status"],
                    ),
                )
                added_policies += 1
        summary["policies_added"] = added_policies

        # 3. Policy Acknowledgments
        added_acks = 0
        for uname, ack_ts in [
            ("admin", "2026-11-10T10:35:00"),
            ("sec_manager", "2026-11-10T11:00:00"),
            ("ia_auditor", "2026-11-11T09:20:00"),
            ("transfer_ops", "2026-11-12T08:45:00"),
        ]:
            uid = user_ids[uname]
            for pcode in ("POL-001", "POL-002"):
                pid = policy_ids[pcode]
                exists = conn.execute(
                    "SELECT id FROM policy_acknowledgments WHERE user_id = ? AND policy_id = ? AND policy_version = '1.0'",
                    (uid, pid),
                ).fetchone()
                if not exists:
                    conn.execute(
                        """
                        INSERT INTO policy_acknowledgments
                        (user_id, policy_id, policy_version, acknowledgment_status, acknowledged_at, acknowledgment_context)
                        VALUES (?, ?, '1.0', 'Acknowledged', ?, 'Workspace Compliance')
                        """,
                        (uid, pid, ack_ts),
                    )
                    added_acks += 1
        summary["policy_acknowledgments_added"] = added_acks

        # 4. Additional Security Controls spanning all 6 NIST CSF 2.0 functions
        # (including the 4 controls required for Automated Checks)
        control_ids: dict[str, int] = {
            r["control_code"]: int(r["id"])
            for r in conn.execute("SELECT id, control_code FROM controls").fetchall()
        }
        sample_controls = [
            {
                "control_code": "IA-AC-01",
                "title": "Password & Account Lockout Policy Enforcement",
                "description": "Enforce minimum 12-character password length, password history >= 5, lockout threshold <= 5, and lockout duration >= 15 minutes.",
                "nist_function": "PROTECT",
                "cis_mapping": "CIS 5.2",
                "policy_id": policy_ids["POL-001"],
                "control_objective": "Prevent credential stuffing and brute-force guessing against Windows transfer workstations.",
                "risk_addressed": "RSK-001 / Brute-force account compromise",
                "implementation_steps": "Apply Local Security Policy and GPO account lockout parameters across Assessment VM.",
                "required_evidence": "Task4_Password_Lockout_Retest.txt",
                "responsible_department": "IT Security",
                "control_owner": "Security Manager",
                "status": "Published",
                "implementation_date": "2026-10-20",
                "last_tested_date": "2026-11-30",
                "next_testing_date": "2027-02-28",
                "review_due_date": "2027-03-01",
                "assets": [1, 3],
            },
            {
                "control_code": "IA-AC-02",
                "title": "Former Employee Account Deprovisioning",
                "description": "Verify departed employee accounts (e.g., dib_former) are disabled immediately upon role termination.",
                "nist_function": "PROTECT",
                "cis_mapping": "CIS 5.3",
                "policy_id": policy_ids["POL-002"],
                "control_objective": "Eliminate orphaned credentials after staff offboarding or transfer role changes.",
                "risk_addressed": "RSK-004 / Unauthorized post-employment access",
                "implementation_steps": "Run PowerShell Get-LocalUser audit script and confirm Enabled=False for separated users.",
                "required_evidence": "ACC-13_Former_Employee_Disabled.csv",
                "responsible_department": "IT Security",
                "control_owner": "Security Manager",
                "status": "Published",
                "implementation_date": "2026-10-20",
                "last_tested_date": "2026-11-30",
                "next_testing_date": "2026-12-18",
                "review_due_date": "2027-01-15",
                "assets": [2, 3],
            },
            {
                "control_code": "IA-AU-01",
                "title": "Logon Security Event Auditing",
                "description": "Audit both Success and Failure logon events across transfer workstations and application hosts.",
                "nist_function": "DETECT",
                "cis_mapping": "CIS 8.2",
                "policy_id": policy_ids["POL-001"],
                "control_objective": "Maintain forensic attribution for authentication attempts and lockout bursts.",
                "risk_addressed": "Unattributed authentication attacks",
                "implementation_steps": "Configure auditpol /set /subcategory:Logon /success:enable /failure:enable.",
                "required_evidence": "ACC-11_Logon_Audit_Verification.txt",
                "responsible_department": "IT Security",
                "control_owner": "Security Manager",
                "status": "Published",
                "implementation_date": "2026-10-22",
                "last_tested_date": "2026-11-30",
                "next_testing_date": "2026-12-22",
                "review_due_date": "2027-02-01",
                "assets": [1, 8],
            },
            {
                "control_code": "IA-NW-02",
                "title": "Host Firewall Connection Logging",
                "description": "Enable Windows Defender Firewall and log both allowed and blocked connections across Domain, Private, and Public profiles.",
                "nist_function": "DETECT",
                "cis_mapping": "CIS 4.5",
                "policy_id": policy_ids["POL-001"],
                "control_objective": "Capture anomalous inbound/outbound network traffic attempting to reach the Money Transfer Application.",
                "risk_addressed": "RSK-002 / Blind spots in network telemetry",
                "implementation_steps": "Set NetFirewallProfile Enabled=True, LogAllowed=True, LogBlocked=True for all 3 profiles.",
                "required_evidence": "Task5_Firewall_Logging_Retest.txt",
                "responsible_department": "IT Security",
                "control_owner": "Security Manager",
                "status": "Published",
                "implementation_date": "2026-10-22",
                "last_tested_date": "2026-11-30",
                "next_testing_date": "2027-01-20",
                "review_due_date": "2027-02-15",
                "assets": [1, 8],
            },
            {
                "control_code": "IA-GV-01",
                "title": "Dual-Approval Governance & Role Oversight",
                "description": "Enforce formal review and separation of duties across policy approvals, transfer releases, and risk acceptance.",
                "nist_function": "GOVERN",
                "cis_mapping": "CIS 1.1",
                "policy_id": policy_ids["POL-002"],
                "control_objective": "Ensure no single operator can author, approve, and execute privileged governance or payment actions.",
                "risk_addressed": "RSK-001 / Unreviewed governance and transfer overrides",
                "implementation_steps": "Maintain approval queue workflow logs and periodic role entitlements sign-off.",
                "required_evidence": "DIB_Transfer_App_RBAC_Matrix.csv",
                "responsible_department": "Finance / Transfer Control",
                "control_owner": "Security Manager",
                "status": "Published",
                "implementation_date": "2026-10-15",
                "last_tested_date": "2026-11-25",
                "next_testing_date": "2026-12-08",
                "review_due_date": "2027-01-30",
                "assets": [2, 7],
            },
            {
                "control_code": "IA-ID-01",
                "title": "Critical Transfer Asset & Data Classification",
                "description": "Maintain an up-to-date inventory of transfer systems, beneficiary datasets, and Python runtime components with criticality ratings.",
                "nist_function": "IDENTIFY",
                "cis_mapping": "CIS 1.2",
                "policy_id": policy_ids["POL-001"],
                "control_objective": "Ensure every sensitive transfer dataset and host has an assigned owner and review schedule.",
                "risk_addressed": "RSK-005 / Unmanaged or shadow transfer assets",
                "implementation_steps": "Reconcile asset register quarterly with IT Security and Customer Operations.",
                "required_evidence": "DIB_Transfer_App_RBAC_Matrix.csv",
                "responsible_department": "IT Security",
                "control_owner": "Workspace Admin",
                "status": "Approved",
                "implementation_date": "2026-11-01",
                "last_tested_date": "2026-11-20",
                "next_testing_date": "2027-02-10",
                "review_due_date": "2027-03-10",
                "assets": [4, 5, 6],
            },
            {
                "control_code": "IA-RS-01",
                "title": "Security Incident Triage & Containment",
                "description": "Triage, isolate affected accounts or hosts, and maintain a chronological response timeline for transfer security incidents.",
                "nist_function": "RESPOND",
                "cis_mapping": "CIS 17.3",
                "policy_id": policy_ids["POL-003"],
                "control_objective": "Contain unauthorized export attempts or credential attacks before ledger integrity is impacted.",
                "risk_addressed": "Prolonged dwell time during credential or data abuse",
                "implementation_steps": "Log incident detection, isolate compromised session, preserve forensic export, document closure.",
                "required_evidence": "Security_Logon_Burst_Alert_Export.csv",
                "responsible_department": "IT Security",
                "control_owner": "Security Manager",
                "status": "Published",
                "implementation_date": "2026-11-05",
                "last_tested_date": "2026-11-27",
                "next_testing_date": "2027-02-25",
                "review_due_date": "2027-03-15",
                "assets": [2, 8],
            },
            {
                "control_code": "IA-RC-01",
                "title": "Transfer Ledger Backup & Recovery Checksum",
                "description": "Validate automated SQLite transfer ledger snapshots with SHA-256 verification and periodic restoration drills.",
                "nist_function": "RECOVER",
                "cis_mapping": "CIS 11.4",
                "policy_id": policy_ids["POL-004"],
                "control_objective": "Guarantee deterministic recovery of transfer ledger state in the event of corruption or incident.",
                "risk_addressed": "Irrecoverable ledger corruption",
                "implementation_steps": "Generate pre-change backup, verify SHA-256 hash, test read integrity on isolated copy.",
                "required_evidence": "DIB_Ledger_Backup_Verify.txt",
                "responsible_department": "Finance / Transfer Control",
                "control_owner": "Security Manager",
                "status": "Under Review",
                "implementation_date": "2026-11-15",
                "last_tested_date": None,
                "next_testing_date": "2026-12-07",
                "review_due_date": "2026-12-28",
                "assets": [4, 7],
            },
        ]
        added_controls = 0
        for c in sample_controls:
            if c["control_code"] not in control_ids:
                now_c = "2026-11-20T10:00:00"
                approved_by = admin_id if c["status"] in ("Published", "Approved") else None
                approved_at = "2026-11-22T09:00:00" if approved_by else None
                published_by = admin_id if c["status"] == "Published" else None
                published_at = "2026-11-22T09:30:00" if published_by else None
                cur = conn.execute(
                    """
                    INSERT INTO controls (
                        control_code, title, description, nist_function, cis_mapping, policy_id,
                        version_number, control_objective, risk_addressed, implementation_steps,
                        required_evidence, responsible_department, control_owner, status,
                        created_by, created_at, updated_at, approved_by, approved_at,
                        published_by, published_at, implementation_date, last_tested_date,
                        next_testing_date, review_due_date
                    ) VALUES (?, ?, ?, ?, ?, ?, '1.0', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c["control_code"],
                        c["title"],
                        c["description"],
                        c["nist_function"],
                        c["cis_mapping"],
                        c["policy_id"],
                        c["control_objective"],
                        c["risk_addressed"],
                        c["implementation_steps"],
                        c["required_evidence"],
                        c["responsible_department"],
                        c["control_owner"],
                        c["status"],
                        mgr_id,
                        now_c,
                        now_c,
                        approved_by,
                        approved_at,
                        published_by,
                        published_at,
                        c["implementation_date"],
                        c["last_tested_date"],
                        c["next_testing_date"],
                        c["review_due_date"],
                    ),
                )
                cid = int(cur.lastrowid)
                control_ids[c["control_code"]] = cid
                snap = dict(conn.execute("SELECT * FROM controls WHERE id = ?", (cid,)).fetchone())
                conn.execute(
                    """
                    INSERT INTO control_versions
                    (control_id, version_number, snapshot_json, change_summary, changed_by, changed_at, approval_status)
                    VALUES (?, '1.0', ?, ?, ?, ?, ?)
                    """,
                    (cid, json.dumps(snap), f"Initial control baseline for {c['control_code']}", mgr_id, now_c, c["status"]),
                )
                for aid in c["assets"]:
                    conn.execute(
                        "INSERT OR IGNORE INTO control_assets (control_id, asset_id, linked_date) VALUES (?, ?, ?)",
                        (cid, aid, now_c),
                    )
                added_controls += 1
        summary["controls_added"] = added_controls

        # 5. Approval Requests & History
        added_approvals = 0
        if conn.execute("SELECT COUNT(*) FROM approval_requests").fetchone()[0] == 0:
            # Historical approved policy POL-002
            cur1 = conn.execute(
                """
                INSERT INTO approval_requests (
                    entity_type, entity_id, entity_code, entity_title,
                    submitted_version, previous_version, submitted_by, submitted_at,
                    submission_notes, status, reviewed_by, reviewed_at, decision_reason, allow_self_approval
                ) VALUES ('Policy', ?, 'POL-002', 'Money Transfer Access & Dual-Control Policy',
                          '1.0', NULL, ?, '2026-11-09T14:20:00',
                          'Completed Finance & Transfer Control review; ready for approval.',
                          'Approved', ?, '2026-11-10T10:15:00',
                          'Verified maker-checker separation statements align with IA-AC-04 and IA-GV-01.', 0)
                """,
                (policy_ids["POL-002"], mgr_id, admin_id),
            )
            r1 = int(cur1.lastrowid)
            conn.execute(
                """
                INSERT INTO approval_history
                (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
                VALUES (?, 'Policy', ?, 'Submitted', ?, 'sec_manager', 'Completed Finance & Transfer Control review; ready for approval.', '2026-11-09T14:20:00')
                """,
                (r1, policy_ids["POL-002"], mgr_id),
            )
            conn.execute(
                """
                INSERT INTO approval_history
                (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
                VALUES (?, 'Policy', ?, 'Approved', ?, 'admin', 'Verified maker-checker separation statements align with IA-AC-04 and IA-GV-01.', '2026-11-10T10:15:00')
                """,
                (r1, policy_ids["POL-002"], admin_id),
            )
            conn.execute(
                """
                INSERT INTO approval_history
                (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
                VALUES (NULL, 'Policy', ?, 'Published', ?, 'admin', 'Published approved policy to organization', '2026-11-10T10:30:00')
                """,
                (policy_ids["POL-002"], admin_id),
            )

            # Pending Policy POL-003
            cur2 = conn.execute(
                """
                INSERT INTO approval_requests (
                    entity_type, entity_id, entity_code, entity_title,
                    submitted_version, previous_version, submitted_by, submitted_at,
                    submission_notes, status
                ) VALUES ('Policy', ?, 'POL-003', 'Security Logging, Monitoring & Incident Response Policy',
                          '1.0', NULL, ?, '2026-11-30T09:15:00',
                          'Formalized logon auditing (IA-AU-01) and firewall profile telemetry (IA-NW-02) mandates after recent retests.',
                          'Pending')
                """,
                (policy_ids["POL-003"], mgr_id),
            )
            r2 = int(cur2.lastrowid)
            conn.execute(
                """
                INSERT INTO approval_history
                (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
                VALUES (?, 'Policy', ?, 'Submitted', ?, 'sec_manager', 'Formalized logon auditing and firewall profile telemetry mandates.', '2026-11-30T09:15:00')
                """,
                (r2, policy_ids["POL-003"], mgr_id),
            )

            # Pending Control IA-RC-01
            cur3 = conn.execute(
                """
                INSERT INTO approval_requests (
                    entity_type, entity_id, entity_code, entity_title,
                    submitted_version, previous_version, submitted_by, submitted_at,
                    submission_notes, status
                ) VALUES ('Control', ?, 'IA-RC-01', 'Transfer Ledger Backup & Recovery Checksum',
                          '1.0', NULL, ?, '2026-11-30T11:45:00',
                          'Linked to Transfer Ledger asset and SHA-256 verification artifact for pre-release approval.',
                          'Pending')
                """,
                (control_ids["IA-RC-01"], mgr_id),
            )
            r3 = int(cur3.lastrowid)
            conn.execute(
                """
                INSERT INTO approval_history
                (approval_request_id, entity_type, entity_id, action, actor_id, actor_username, decision_reason, created_at)
                VALUES (?, 'Control', ?, 'Submitted', ?, 'sec_manager', 'Linked to Transfer Ledger asset and SHA-256 verification artifact.', '2026-11-30T11:45:00')
                """,
                (r3, control_ids["IA-RC-01"], mgr_id),
            )
            added_approvals = 3
        summary["approval_requests_added"] = added_approvals

        # 6. Change Requests
        added_cr = 0
        if conn.execute("SELECT COUNT(*) FROM change_requests").fetchone()[0] == 0:
            conn.execute(
                """
                INSERT INTO change_requests (
                    record_type, record_id, current_version, proposed_version,
                    change_summary, proposed_changes_json, requested_by, requested_at, status
                ) VALUES ('Policy', ?, '1.0', '1.1',
                          'Require monthly beneficiary whitelist checksum attestation and dual-control timeout enforcement.',
                          ?, ?, '2026-12-01T10:00:00', 'Pending')
                """,
                (
                    policy_ids["POL-002"],
                    json.dumps(
                        {
                            "mandatory_acknowledgment": 1,
                            "enforcement": "Maker-checker queues automatically expire unapproved high-value transfers after 4 hours; non-compliance triggers a Critical finding.",
                        }
                    ),
                    mgr_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO change_requests (
                    record_type, record_id, current_version, proposed_version,
                    change_summary, proposed_changes_json, requested_by, requested_at,
                    status, reviewed_by, reviewed_at, review_notes
                ) VALUES ('Control', ?, '1.0', '1.1',
                          'Extend temporary exception window for legacy batch operator group membership.',
                          ?, ?, '2026-11-24T13:00:00',
                          'Rejected', ?, '2026-11-25T09:40:00',
                          'Rejected: conflicts with FND-002 remediation requiring strict role separation on transfer approval queues.')
                """,
                (
                    control_ids["IA-AC-04"],
                    json.dumps({"description": "Temporarily permit combined initiator/approver role during shift handover."}),
                    ops_id,
                    mgr_id,
                ),
            )
            added_cr = 2
        summary["change_requests_added"] = added_cr

        # 7. Evidence Repository (8 realistic artifacts including all 4 automated-check artifacts)
        evidence_ids: dict[str, int] = {
            r["filename"]: int(r["id"])
            for r in conn.execute("SELECT id, filename FROM evidence").fetchall()
        }
        sample_evidence = [
            (
                "EV-001",
                "Task4_Password_Lockout_Retest.txt",
                "txt",
                "2026-11-22T13:50:00",
                "2026-11-22",
                "2026-11-28",
                "2027-02-28",
                3,
                control_ids["IA-AC-01"],
                "sec_manager",
                mgr_id,
                "Group Policy security export verifying hardened password complexity and lockout thresholds on Windows 11 Assessment VM.",
                (
                    "DIB CYBR201 - Local Security Policy Export (Task 4 Retest)\n"
                    "Host: WIN11-DIB-LAB01\n"
                    "Minimum password length: 14\n"
                    "Password history: 8\n"
                    "Maximum password age: 60\n"
                    "Account lockout threshold: 5\n"
                    "Lockout duration: 15\n"
                    "Reset account lockout counter after: 15\n"
                    "Retest result: PASS\n"
                ),
            ),
            (
                "EV-002",
                "ACC-13_Former_Employee_Disabled.csv",
                "csv",
                "2026-11-28T09:15:00",
                "2026-11-28",
                "2026-11-28",
                "2026-12-18",
                3,
                control_ids["IA-AC-02"],
                "sec_manager",
                mgr_id,
                "PowerShell Get-LocalUser verification confirming departed account dib_former is disabled.",
                (
                    "Username,Role,Department,Enabled,LastLogon\n"
                    "admin,Administrator,IT Security,True,2026-11-28\n"
                    "transfer_ops,Employee,Customer Operations,True,2026-11-28\n"
                    "dib_former,Former Contractor,Customer Operations,False,2026-10-02\n"
                ),
            ),
            (
                "EV-003",
                "ACC-11_Logon_Audit_Verification.txt",
                "txt",
                "2026-11-29T10:00:00",
                "2026-11-29",
                "2026-11-29",
                "2026-12-22",
                8,
                control_ids["IA-AU-01"],
                "ia_auditor",
                auditor_id,
                "Windows auditpol /get /category:* output verifying Logon auditing captures both Success and Failure.",
                (
                    "System audit policy\n"
                    "Category/Subcategory                      Setting\n"
                    "Logon/Logoff\n"
                    "  Logon                                   Success and Failure\n"
                    "  Account Lockout                         Success and Failure\n"
                    "Account Management\n"
                    "  User Account Management                 Success and Failure\n"
                ),
            ),
            (
                "EV-004",
                "Task5_Firewall_Logging_Retest.txt",
                "txt",
                "2026-11-29T10:10:00",
                "2026-11-29",
                "2026-11-29",
                "2027-01-20",
                1,
                control_ids["IA-NW-02"],
                "sec_manager",
                mgr_id,
                "Post-remediation NetFirewallProfile verification confirming Domain, Private, and Public logging enabled.",
                (
                    "Name : Domain\nEnabled : True\nLogAllowed : True\nLogBlocked : True\nLogFileName : %systemroot%\\system32\\LogFiles\\Firewall\\pfirewall.log\n\n"
                    "Name : Private\nEnabled : True\nLogAllowed : True\nLogBlocked : True\nLogFileName : %systemroot%\\system32\\LogFiles\\Firewall\\pfirewall.log\n\n"
                    "Name : Public\nEnabled : True\nLogAllowed : True\nLogBlocked : True\nLogFileName : %systemroot%\\system32\\LogFiles\\Firewall\\pfirewall.log\n"
                ),
            ),
            (
                "EV-005",
                "Task5_Firewall_Initial_Gap_Log.txt",
                "txt",
                "2026-11-12T10:15:00",
                "2026-11-12",
                "2026-11-29",
                "2027-02-01",
                1,
                control_ids["IA-NW-02"],
                "ia_auditor",
                auditor_id,
                "Initial baseline capture identifying disabled LogBlocked logging on the Public firewall profile.",
                (
                    "Name : Domain\nEnabled : True\nLogAllowed : True\nLogBlocked : True\n\n"
                    "Name : Private\nEnabled : True\nLogAllowed : True\nLogBlocked : False\n\n"
                    "Name : Public\nEnabled : True\nLogAllowed : False\nLogBlocked : False\n"
                ),
            ),
            (
                "EV-006",
                "DIB_Transfer_App_RBAC_Matrix.csv",
                "csv",
                "2026-11-18T11:30:00",
                "2026-11-18",
                "2026-11-25",
                "2026-12-16",
                2,
                control_ids["IA-AC-04"],
                "ia_auditor",
                auditor_id,
                "Role-based entitlement export for Money Transfer Application highlighting pending maker-checker split on Batch Queue.",
                (
                    "Role,CreateTransfer,ApproveHighValueBatch,ExportBeneficiaries,AuditLogs\n"
                    "Customer_Ops_Maker,Allow,Pending_Split_Review,Deny,Deny\n"
                    "Transfer_Control_Checker,Deny,Allow,Restricted_Read,Read\n"
                    "IT_Security_Admin,Deny,Deny,Deny,Full\n"
                ),
            ),
            (
                "EV-007",
                "DIB_Ledger_Backup_Verify.txt",
                "txt",
                "2026-11-26T15:00:00",
                "2026-11-26",
                "2026-11-26",
                "2026-12-19",
                7,
                control_ids["IA-RC-01"],
                "sec_manager",
                mgr_id,
                "SHA-256 verification and SQLite integrity_check log for simulated Transfer Ledger backup.",
                (
                    "DIB Transfer Ledger Backup Verification\n"
                    "PRAGMA integrity_check: ok\n"
                    "Ledger Rows Reconciled: 1,240 simulated entries\n"
                    "Restore Drill Result: PASS (RTO 12m)\n"
                ),
            ),
            (
                "EV-008",
                "Security_Logon_Burst_Alert_Export.csv",
                "csv",
                "2026-11-29T08:40:00",
                "2026-11-29",
                "2026-11-29",
                "2026-12-09",
                8,
                control_ids["IA-RS-01"],
                "sec_manager",
                mgr_id,
                "Windows Security Event ID 4625/4740 export capturing 14 failed logon attempts leading to automatic lockout.",
                (
                    "Timestamp,EventID,TargetUser,SourceWorkstation,Status\n"
                    "2026-11-29T08:12:04,4625,transfer_ops,WIN11-DIB-LAB01,BadPassword\n"
                    "2026-11-29T08:12:19,4625,transfer_ops,WIN11-DIB-LAB01,BadPassword\n"
                    "2026-11-29T08:12:51,4740,transfer_ops,WIN11-DIB-LAB01,AccountLockedOut\n"
                ),
            ),
        ]
        added_ev = 0
        for (
            ev_code,
            fname,
            ftype,
            up_date,
            coll_date,
            l_rev,
            n_rev,
            asset_id,
            ctrl_id,
            up_by,
            up_uid,
            desc,
            content,
        ) in sample_evidence:
            if fname not in evidence_ids:
                raw = content.encode("utf-8")
                sha = hashlib.sha256(raw).hexdigest()
                cur = conn.execute(
                    """
                    INSERT INTO evidence (
                        evidence_code, filename, evidence_type, upload_date, content,
                        asset_id, control_id, collection_date, uploaded_by, uploaded_by_user_id,
                        description, sha256_hash, file_size_bytes, last_review_date, next_review_date, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ev_code,
                        fname,
                        ftype,
                        up_date,
                        content,
                        asset_id,
                        ctrl_id,
                        coll_date,
                        up_by,
                        up_uid,
                        desc,
                        sha,
                        len(raw),
                        l_rev,
                        n_rev,
                        up_date,
                    ),
                )
                evidence_ids[fname] = int(cur.lastrowid)
                added_ev += 1
        summary["evidence_added"] = added_ev

        # 8. Control Assessments (4 automated PASS + 1 historical FAIL + 2 manual PASS)
        added_assess = 0
        if conn.execute("SELECT COUNT(*) FROM assessments").fetchone()[0] == 0:
            auto_ts = "2026-11-30T14:20:00"
            assessments_seed = [
                (
                    control_ids["IA-NW-02"],
                    evidence_ids["Task5_Firewall_Initial_Gap_Log.txt"],
                    "FAIL",
                    "2026-11-12T10:30:00",
                    "Initial baseline assessment identified Public and Private firewall profiles missing LogAllowed/LogBlocked logging.",
                    auditor_id,
                    "Manual",
                    "2026-11-12",
                    "2026-11-12",
                ),
                (
                    control_ids["IA-AC-04"],
                    evidence_ids["DIB_Transfer_App_RBAC_Matrix.csv"],
                    "PASS",
                    "2026-11-25T11:00:00",
                    "Verified standard Transfer Control Checker and IT Security Admin role separation on Money Transfer Application.",
                    auditor_id,
                    "Manual",
                    "2026-11-24",
                    "2026-11-25",
                ),
                (
                    control_ids["IA-DP-01"],
                    evidence_ids["DIB_Transfer_App_RBAC_Matrix.csv"],
                    "PASS",
                    "2026-11-26T15:15:00",
                    "Verified sensitive transfer request, beneficiary, and ledger test datasets restrict general access.",
                    mgr_id,
                    "Manual",
                    "2026-11-26",
                    "2026-11-26",
                ),
                (
                    control_ids["IA-AC-01"],
                    evidence_ids["Task4_Password_Lockout_Retest.txt"],
                    "PASS",
                    auto_ts,
                    "Automated check: Minimum length=14; history=8; lockout threshold=5; duration=15. Automated policy checks: 4/4.",
                    mgr_id,
                    "Automated",
                    "2026-11-30",
                    "2026-11-30",
                ),
                (
                    control_ids["IA-AC-02"],
                    evidence_ids["ACC-13_Former_Employee_Disabled.csv"],
                    "PASS",
                    auto_ts,
                    "Automated check: Checked dib_former account Enabled value in CSV evidence.",
                    mgr_id,
                    "Automated",
                    "2026-11-30",
                    "2026-11-30",
                ),
                (
                    control_ids["IA-AU-01"],
                    evidence_ids["ACC-11_Logon_Audit_Verification.txt"],
                    "PASS",
                    auto_ts,
                    "Automated check: Checked Logon auditing for both success and failure.",
                    mgr_id,
                    "Automated",
                    "2026-11-30",
                    "2026-11-30",
                ),
                (
                    control_ids["IA-NW-02"],
                    evidence_ids["Task5_Firewall_Logging_Retest.txt"],
                    "PASS",
                    auto_ts,
                    "Automated check: Profile checks: domain=True, private=True, public=True",
                    mgr_id,
                    "Automated",
                    "2026-11-30",
                    "2026-11-30",
                ),
            ]
            for cid, eid, res, adate, notes, aby, amode, ts, tc in assessments_seed:
                conn.execute(
                    """
                    INSERT INTO assessments (
                        control_id, evidence_id, result, assessment_date, notes,
                        assessed_by, assessment_mode, testing_start_date, testing_completion_date,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (cid, eid, res, adate, notes, aby, amode, ts, tc, adate, adate),
                )
                added_assess += 1
        summary["assessments_added"] = added_assess

        # 9. Risk Register (5 enterprise banking risks across Critical, High, Medium, Low)
        added_risks = 0
        if conn.execute("SELECT COUNT(*) FROM risks").fetchone()[0] == 0:
            risks_seed = [
                (
                    "RSK-001",
                    "Dual-Control Bypass on High-Value Money Transfer Batch Queue",
                    "Customer Operations maker role retains temporary legacy privilege permitting self-approval of simulated batch transfers during shift overlap.",
                    "Fraud & AML",
                    2,
                    control_ids["IA-AC-04"],
                    4,
                    5,
                    20,
                    "Critical",
                    "Mitigate",
                    "Finance / Transfer Control",
                    "Open",
                    "2026-11-14",
                    "2026-12-08",
                    "2026-12-22",
                ),
                (
                    "RSK-002",
                    "Unmonitored Host Firewall Drops Masking Lateral Movement",
                    "Gaps in blocked-connection logging on endpoint profiles reduce visibility into unauthorized port scans targeting the Money Transfer Application.",
                    "Cybersecurity",
                    1,
                    control_ids["IA-NW-02"],
                    3,
                    5,
                    15,
                    "High",
                    "Mitigate",
                    "IT Security",
                    "Mitigating",
                    "2026-11-12",
                    "2026-12-15",
                    "2026-12-30",
                ),
                (
                    "RSK-003",
                    "Restricted Beneficiary Test Dataset Export Exposure",
                    "Insufficient monthly entitlement review on shared beneficiary test repositories could expose confidential payee metadata.",
                    "Compliance",
                    6,
                    control_ids["IA-DP-01"],
                    3,
                    4,
                    12,
                    "High",
                    "Mitigate",
                    "Customer Operations",
                    "Open",
                    "2026-11-18",
                    "2026-11-27",
                    "2026-12-18",
                ),
                (
                    "RSK-004",
                    "Delayed Offboarding of Former Operations Contractors",
                    "Manual coordination between Customer Operations and IT Security may delay account disablement beyond same-day SLA.",
                    "Operational",
                    3,
                    control_ids["IA-AC-02"],
                    2,
                    4,
                    8,
                    "Medium",
                    "Mitigate",
                    "IT Security",
                    "Mitigating",
                    "2026-11-05",
                    "2027-01-10",
                    "2027-01-25",
                ),
                (
                    "RSK-005",
                    "Minor Patch Cadence Lag in Isolated Python Assessment Libraries",
                    "Non-internet-facing Python helper packages in the isolated lab VM trail upstream minor releases within acceptable risk appetite.",
                    "Infrastructure",
                    4,
                    control_ids["IA-ID-01"],
                    2,
                    2,
                    4,
                    "Low",
                    "Accept",
                    "IT Security",
                    "Accepted",
                    "2026-11-01",
                    "2027-02-15",
                    "2027-03-01",
                ),
            ]
            for r in risks_seed:
                conn.execute(
                    """
                    INSERT INTO risks (
                        risk_code, title, description, category, asset_id, control_id,
                        likelihood, impact, risk_score, risk_level, treatment_strategy,
                        owner, status, identified_date, review_date, target_resolution_date,
                        created_by, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-11-15T10:00:00', '2026-11-30T10:00:00')
                    """,
                    (*r, mgr_id),
                )
                added_risks += 1
        summary["risks_added"] = added_risks

        # 10. Findings (4 realistic findings: 2 Closed with PASS retest, 1 Open overdue, 1 In Remediation)
        finding_ids: dict[str, int] = {
            r["finding_code"]: int(r["id"])
            for r in conn.execute("SELECT id, finding_code FROM findings WHERE finding_code IS NOT NULL").fetchall()
        }
        added_findings = 0
        if conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 0:
            findings_seed = [
                (
                    "FND-001",
                    "Host Firewall Public & Private Profile Logging Disabled",
                    "Baseline inspection showed LogAllowed and LogBlocked disabled on Windows Firewall Public profile and LogBlocked disabled on Private profile.",
                    control_ids["IA-NW-02"],
                    1,
                    evidence_ids["Task5_Firewall_Initial_Gap_Log.txt"],
                    3,
                    4,
                    12,
                    "High",
                    "IT Security",
                    "Closed",
                    "Enable LogAllowed and LogBlocked across Domain, Private, and Public firewall profiles.",
                    "2026-11-12",
                    "2026-11-26",
                    "2026-11-29",
                    "PASS (2026-11-29T10:15:00)",
                    admin_id,
                    "2026-11-29T10:20:00",
                ),
                (
                    "FND-002",
                    "Transfer Approval Maker-Checker Separation Gap on Batch Queue",
                    "Simulated Customer_Ops_Maker entitlement in RBAC matrix allows transitional batch sign-off without independent checker verification.",
                    control_ids["IA-AC-04"],
                    2,
                    evidence_ids["DIB_Transfer_App_RBAC_Matrix.csv"],
                    4,
                    5,
                    20,
                    "Critical",
                    "Finance / Transfer Control",
                    "Open",
                    "Remove self-approval flag from Customer_Ops_Maker role and enforce backend dual-authorization check.",
                    "2026-11-14",
                    "2026-11-26",
                    None,
                    "",
                    None,
                    None,
                ),
                (
                    "FND-003",
                    "Missing Monthly Recertification of Beneficiary Export Access",
                    "Confidential beneficiary test dataset requires documented monthly access recertification between Customer Operations and Finance.",
                    control_ids["IA-DP-01"],
                    6,
                    evidence_ids["DIB_Transfer_App_RBAC_Matrix.csv"],
                    3,
                    4,
                    12,
                    "High",
                    "Customer Operations",
                    "In Remediation",
                    "Implement monthly ACL recertification workflow for Beneficiary test records.",
                    "2026-11-18",
                    "2026-12-16",
                    None,
                    "",
                    None,
                    None,
                ),
                (
                    "FND-004",
                    "Initial Account Lockout Duration Below 15-Minute Baseline",
                    "Pre-hardening assessment VM allowed lockout duration reset below the 15-minute threshold defined in POL-001.",
                    control_ids["IA-AC-01"],
                    3,
                    evidence_ids["Task4_Password_Lockout_Retest.txt"],
                    2,
                    3,
                    6,
                    "Medium",
                    "IT Security",
                    "Closed",
                    "Set password minimum length 14, history 8, lockout threshold 5, and lockout duration 15 minutes.",
                    "2026-11-08",
                    "2026-11-20",
                    "2026-11-22",
                    "PASS (2026-11-22T14:00:00)",
                    admin_id,
                    "2026-11-22T14:10:00",
                ),
            ]
            for f in findings_seed:
                cur = conn.execute(
                    """
                    INSERT INTO findings (
                        finding_code, title, description, control_id, asset_id, evidence_id,
                        likelihood, impact, risk_score, risk_level, owner, status,
                        corrective_action, discovery_date, due_date, closure_date, retest_results,
                        closed_by, closed_at, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-11-15T09:00:00', '2026-11-29T10:20:00')
                    """,
                    f,
                )
                finding_ids[f[0]] = int(cur.lastrowid)
                added_findings += 1
        summary["findings_added"] = added_findings

        # 11. Corrective Actions & Retests
        added_ca = 0
        if conn.execute("SELECT COUNT(*) FROM corrective_actions").fetchone()[0] == 0:
            ca_seed = [
                (
                    finding_ids["FND-001"],
                    "Enable LogAllowed and LogBlocked across Domain, Private, and Public Windows Firewall profiles.",
                    "Completed",
                    "sec_manager",
                    "2026-11-13",
                    "2026-11-26",
                    "2026-11-28",
                    "Applied netsh advfirewall / Set-NetFirewallProfile GPO across WIN11-DIB-LAB01.",
                ),
                (
                    finding_ids["FND-002"],
                    "Enforce strict backend maker-checker separation preventing transfer initiator from approving the same batch.",
                    "In Progress",
                    "Customer Operations",
                    "2026-11-15",
                    "2026-11-26",
                    None,
                    "RBAC patch staged in test build; awaiting Finance / Transfer Control sign-off.",
                ),
                (
                    finding_ids["FND-003"],
                    "Establish scheduled monthly entitlement recertification for Beneficiary test records.",
                    "Planned",
                    "Finance / Transfer Control",
                    "2026-11-19",
                    "2026-12-16",
                    None,
                    "Recertification checklist drafted and queued for December operational cycle.",
                ),
                (
                    finding_ids["FND-004"],
                    "Configure password policy minimum length 14, history 8, lockout threshold 5, and duration 15m.",
                    "Completed",
                    "IT Security",
                    "2026-11-09",
                    "2026-11-20",
                    "2026-11-21",
                    "Hardened GPO validated via secedit export.",
                ),
            ]
            for fid, desc, st, ass_to, ass_d, due_d, comp_d, pnotes in ca_seed:
                conn.execute(
                    """
                    INSERT INTO corrective_actions (
                        finding_id, action_description, status, assigned_to,
                        assigned_date, due_date, completion_date, progress_notes,
                        created_by, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-11-15T10:00:00', '2026-11-29T10:00:00')
                    """,
                    (fid, desc, st, ass_to, ass_d, due_d, comp_d, pnotes, mgr_id),
                )
                added_ca += 1
        summary["corrective_actions_added"] = added_ca

        added_rt = 0
        if conn.execute("SELECT COUNT(*) FROM retests").fetchone()[0] == 0:
            retests_seed = [
                (
                    finding_ids["FND-001"],
                    "PASS",
                    evidence_ids["Task5_Firewall_Logging_Retest.txt"],
                    "2026-11-29T10:15:00",
                    "2027-02-28",
                    "Verified Domain, Private, and Public firewall profiles all report Enabled=True, LogAllowed=True, LogBlocked=True.",
                    mgr_id,
                    admin_id,
                    "Approved & Closed",
                    "2026-11-29T10:20:00",
                ),
                (
                    finding_ids["FND-004"],
                    "PASS",
                    evidence_ids["Task4_Password_Lockout_Retest.txt"],
                    "2026-11-22T14:00:00",
                    "2027-02-22",
                    "Verified hardened lockout duration (15 min), threshold (5 attempts), length (14 chars), and history (8).",
                    mgr_id,
                    admin_id,
                    "Approved & Closed",
                    "2026-11-22T14:10:00",
                ),
            ]
            for rt in retests_seed:
                conn.execute(
                    """
                    INSERT INTO retests (
                        finding_id, result, evidence_id, retest_date, next_retest_date,
                        notes, tested_by, authorized_reviewer_id, review_status, reviewed_at,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-11-22T14:00:00', '2026-11-29T10:20:00')
                    """,
                    rt,
                )
                added_rt += 1
        summary["retests_added"] = added_rt

        # 12. Incidents & Chronological Incident Timeline
        added_inc = 0
        if conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0:
            inc_seed = [
                (
                    "INC-2026-001",
                    "Repeated Failed Logon Burst on Transfer Workstation",
                    "Medium",
                    "Investigating",
                    evidence_ids["Security_Logon_Burst_Alert_Export.csv"],
                    "Automated Windows Security Event ID 4625 monitoring flagged 14 consecutive failed logon attempts within 90 seconds before automatic lockout (Event ID 4740).",
                    8,
                    "2026-11-29",
                    "2026-11-29",
                    None,
                    "IT Security",
                    "Confirmed automatic 15-minute lockout engaged; verifying source workstation session history.",
                    None,
                    [
                        ("2026-11-29T08:13:05", "Automated logon burst alert triggered on Security and application logs.", "sec_manager", "Open"),
                        ("2026-11-29T08:25:00", "Verified IA-AC-01 threshold locked target account automatically after 5 failed attempts.", "sec_manager", "Investigating"),
                        ("2026-11-29T09:10:00", "Exported Event ID 4625/4740 CSV evidence for assurance audit trace.", "ia_auditor", "Investigating"),
                    ],
                ),
                (
                    "INC-2026-002",
                    "Unauthorized Export Attempt on Beneficiary Test Records",
                    "High",
                    "Contained",
                    evidence_ids["DIB_Transfer_App_RBAC_Matrix.csv"],
                    "Alert generated when an unprivileged test session attempted bulk read access against confidential beneficiary test records.",
                    6,
                    "2026-11-27",
                    "2026-11-27",
                    None,
                    "Security Manager",
                    "Session token revoked immediately; dataset permissions hardened pending FND-003 monthly ACL recertification.",
                    None,
                    [
                        ("2026-11-27T14:05:00", "Access denied alert recorded on Beneficiary test records folder.", "sec_manager", "Open"),
                        ("2026-11-27T14:18:00", "Revoked active session token and isolated test operator account.", "sec_manager", "Contained"),
                    ],
                ),
                (
                    "INC-2026-003",
                    "Firewall Logging Policy Drift After VM Snapshot Restore",
                    "Low",
                    "Closed",
                    evidence_ids["Task5_Firewall_Initial_Gap_Log.txt"],
                    "Host firewall connection logging reverted on Public profile after an assessment VM snapshot rollback.",
                    1,
                    "2026-11-12",
                    "2026-11-12",
                    "2026-11-29",
                    "IT Security",
                    "Restored all three firewall profile logging flags and closed associated finding FND-001 via PASS retest.",
                    "2026-11-29",
                    [
                        ("2026-11-12T10:20:00", "Firewall profile logging discrepancy logged as FND-001.", "ia_auditor", "Open"),
                        ("2026-11-28T16:00:00", "Applied baseline firewall logging policy across Domain, Private, and Public profiles.", "sec_manager", "Contained"),
                        ("2026-11-29T10:20:00", "Verified PASS retest (Task5_Firewall_Logging_Retest.txt) and closed incident.", "admin", "Closed"),
                    ],
                ),
            ]
            for (
                icode,
                title,
                sev,
                st,
                ev_id,
                desc,
                asset_id,
                inc_d,
                det_d,
                res_d,
                owner,
                resp_act,
                clos_d,
                tl_items,
            ) in inc_seed:
                cur = conn.execute(
                    """
                    INSERT INTO incidents (
                        incident_code, title, severity, status, evidence_id, description, asset_id,
                        incident_date, detection_date, resolution_date, assigned_owner,
                        response_actions, closure_date, created_by, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        icode,
                        title,
                        sev,
                        st,
                        ev_id,
                        desc,
                        asset_id,
                        inc_d,
                        det_d,
                        res_d,
                        owner,
                        resp_act,
                        clos_d,
                        mgr_id,
                        f"{inc_d}T09:00:00",
                        "2026-11-29T10:20:00",
                    ),
                )
                inc_id = int(cur.lastrowid)
                for ev_time, act_txt, actor_u, st_after in tl_items:
                    conn.execute(
                        """
                        INSERT INTO incident_timeline (incident_id, event_time, action, actor_username, status_after)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (inc_id, ev_time, act_txt, actor_u, st_after),
                    )
                added_inc += 1
        summary["incidents_added"] = added_inc

        # 13. Meaningful Audit Trail Events (preserve existing id=1)
        existing_audit_count = int(conn.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0])
        added_audit = 0
        if existing_audit_count <= 1:
            audit_seed = [
                (mgr_id, "sec_manager", "Security Manager", "POLICY_PUBLISHED", "Policy", str(policy_ids["POL-002"]), "2026-11-10T10:30:00", "Published policy 'POL-002: Money Transfer Access & Dual-Control Policy' v1.0.", "Published", "Policies"),
                (auditor_id, "ia_auditor", "Auditor", "FINDING_CREATED", "Finding", str(finding_ids["FND-001"]), "2026-11-12T10:35:00", "Created finding FND-001: 'Host Firewall Public & Private Profile Logging Disabled' (12/25 - High).", "Open", "Findings"),
                (mgr_id, "sec_manager", "Security Manager", "RISK_CREATED", "Risk", "1", "2026-11-14T11:20:00", "Logged Critical risk RSK-001: 'Dual-Control Bypass on High-Value Money Transfer Batch Queue' (20/25).", "Open", "Risk Register"),
                (admin_id, "admin", "Administrator", "FINDING_CLOSED", "Finding", str(finding_ids["FND-004"]), "2026-11-22T14:10:00", "Retest PASSED (EV-001) and finding FND-004 closed after password hardening.", "Closed", "Retesting"),
                (mgr_id, "sec_manager", "Security Manager", "INCIDENT_UPDATED", "Incident", "2", "2026-11-27T14:18:00", "Incident INC-2026-002 updated to 'Contained': Revoked session token and isolated test operator account.", "Contained", "Incidents"),
                (admin_id, "admin", "Administrator", "FINDING_CLOSED", "Finding", str(finding_ids["FND-001"]), "2026-11-29T10:20:00", "Retest PASSED (Task5_Firewall_Logging_Retest.txt) and finding FND-001 closed.", "Closed", "Retesting"),
                (mgr_id, "sec_manager", "Security Manager", "AUTOMATED_ASSESSMENT_EXECUTED", "Assessment", "2026-11-30T14:20:00", "2026-11-30T14:20:00", "Executed 4 CYBR201 automated evidence checks: 4 PASS, 0 FAIL, 0 SKIPPED.", "Success", "Assessments"),
                (mgr_id, "sec_manager", "Security Manager", "POLICY_SUBMITTED", "Policy", str(policy_ids["POL-003"]), "2026-11-30T09:15:00", "Submitted policy 'POL-003: Security Logging, Monitoring & Incident Response Policy' v1.0 for approval.", "Under Review", "Approvals"),
                (mgr_id, "sec_manager", "Security Manager", "CHANGE_REQUEST_CREATED", "Policy", str(policy_ids["POL-002"]), "2026-12-01T10:00:00", "Created change request proposing v1.1 dual-control timeout enforcement on POL-002.", "Pending", "Change Requests"),
            ]
            for uid, uname, urole, act, etype, eid, ts, csum, st, mod in audit_seed:
                conn.execute(
                    """
                    INSERT INTO audit_logs (
                        event_uuid, user_id, username, user_role, action, entity_type,
                        entity_id, timestamp, change_summary, status, module, record_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (str(uuid.uuid4()), uid, uname, urole, act, etype, eid, ts, csum, st, mod, eid),
                )
                added_audit += 1
        summary["audit_logs_added"] = added_audit

        summary["table_counts"] = _table_counts(conn)

    return {"backup_file": str(backup_path) if backup_path else None, **summary}


if __name__ == "__main__":
    result = seed_realistic_sample_data(create_backup=True)
    print(json.dumps(result, indent=2))

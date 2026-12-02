"""
Comprehensive automated verification suite for DIB Assurance Hub.
Tests all 22 requirements against a realistic pre-upgrade CYBR201 SQLite database
with existing baseline records, 38 evidence artifacts, assessments, findings,
incidents, corrective actions, and retests.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import assurance
import auth
import governance
from db import query_all, query_one
from migrate_db import inspect_database_state, run_migrations


def _build_legacy_cybr201_db(db_path: str) -> None:
    """Create a realistic pre-upgrade CYBR201 SQLite database with 38 evidence records."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE organizations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT
        );
        CREATE TABLE departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            organization_id INTEGER REFERENCES organizations(id)
        );
        CREATE TABLE assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            department_id INTEGER REFERENCES departments(id),
            owner TEXT,
            classification TEXT,
            criticality TEXT,
            description TEXT
        );
        CREATE TABLE policies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT
        );
        CREATE TABLE controls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            control_code TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            description TEXT,
            nist_function TEXT NOT NULL,
            cis_mapping TEXT,
            policy_id INTEGER REFERENCES policies(id)
        );
        CREATE TABLE control_assets (
            control_id INTEGER NOT NULL REFERENCES controls(id),
            asset_id INTEGER NOT NULL REFERENCES assets(id),
            linked_date TEXT,
            PRIMARY KEY (control_id, asset_id)
        );
        CREATE TABLE evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            evidence_code TEXT,
            filename TEXT NOT NULL,
            evidence_type TEXT,
            upload_date TEXT,
            content TEXT
        );
        CREATE TABLE assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            control_id INTEGER REFERENCES controls(id),
            evidence_id INTEGER REFERENCES evidence(id),
            result TEXT NOT NULL,
            assessment_date TEXT,
            notes TEXT
        );
        CREATE TABLE findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            control_id INTEGER REFERENCES controls(id),
            asset_id INTEGER REFERENCES assets(id),
            evidence_id INTEGER REFERENCES evidence(id),
            likelihood INTEGER,
            impact INTEGER,
            risk_score INTEGER,
            owner TEXT,
            status TEXT
        );
        CREATE TABLE incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_code TEXT NOT NULL,
            title TEXT NOT NULL,
            severity TEXT,
            status TEXT,
            evidence_id INTEGER REFERENCES evidence(id),
            description TEXT,
            asset_id INTEGER REFERENCES assets(id)
        );
        CREATE TABLE incident_timeline (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id INTEGER REFERENCES incidents(id),
            event_time TEXT,
            action TEXT
        );
        CREATE TABLE corrective_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_id INTEGER REFERENCES findings(id),
            action_description TEXT,
            status TEXT
        );
        CREATE TABLE retests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_id INTEGER REFERENCES findings(id),
            result TEXT,
            evidence_id INTEGER REFERENCES evidence(id),
            retest_date TEXT,
            notes TEXT
        );
        """
    )

    conn.execute("INSERT INTO organizations (id, name, description) VALUES (1, 'DIB Simulated Org', 'CYBR201 lab')")
    conn.execute("INSERT INTO departments (id, name, organization_id) VALUES (1, 'IT Security', 1)")
    conn.execute("INSERT INTO departments (id, name, organization_id) VALUES (2, 'Customer Operations', 1)")
    conn.execute("INSERT INTO assets (id, name, department_id, owner, classification, criticality, description) VALUES (1, 'Windows 11 Assessment VM', 1, 'IT Security', 'Internal', 'High', 'VM')")
    conn.execute("INSERT INTO policies (id, title, description) VALUES (1, 'Information Security Baseline Policy', 'Baseline security policy for DIB simulation')")

    controls_seed = [
        (1, "IA-AC-01", "Password and Lockout Policy", "Strong password & lockout", "PROTECT", "CIS 5.2", 1),
        (2, "IA-AC-02", "Former Employee Deprovisioning", "Disable departed accounts", "PROTECT", "CIS 5.3", 1),
        (3, "IA-AU-01", "Logon Security Auditing", "Audit logon success & failure", "DETECT", "CIS 8.2", 1),
        (4, "IA-NW-02", "Firewall Connection Logging", "Enable firewall logging on all profiles", "DETECT", "CIS 4.5", 1),
    ]
    conn.executemany(
        "INSERT INTO controls (id, control_code, title, description, nist_function, cis_mapping, policy_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        controls_seed,
    )
    conn.execute("INSERT INTO control_assets VALUES (1, 1, '2026-01-10T10:00:00')")

    # Insert 38 genuine-style evidence records including the 4 automated check files
    ev_rows = [
        (1, "EV-001", "Task4_Password_Lockout_Retest.txt", "txt", "2026-02-01T10:00:00",
         "Minimum password length: 14\nPassword history: 8\nAccount lockout threshold: 5\nLockout duration: 15\nRetest result: PASS\n"),
        (2, "EV-002", "ACC-13_Former_Employee_Disabled.csv", "csv", "2026-02-01T10:05:00",
         "Username,Enabled\ndib_former,False\n"),
        (3, "EV-003", "ACC-11_Logon_Audit_Verification.txt", "txt", "2026-02-01T10:10:00",
         "Logon: Success and Failure\n"),
        (4, "EV-004", "Task5_Firewall_Logging_Retest.txt", "txt", "2026-02-01T10:15:00",
         "Name : Domain\nEnabled : True\nLogAllowed : True\nLogBlocked : True\n"
         "Name : Private\nEnabled : True\nLogAllowed : True\nLogBlocked : True\n"
         "Name : Public\nEnabled : True\nLogAllowed : True\nLogBlocked : True\n"),
    ]
    for i in range(5, 39):
        ev_rows.append((i, f"EV-{i:03d}", f"Lab_Artifact_{i:02d}.txt", "txt", "2026-02-02T12:00:00", f"Sample log line {i}"))
    conn.executemany(
        "INSERT INTO evidence (id, evidence_code, filename, evidence_type, upload_date, content) VALUES (?, ?, ?, ?, ?, ?)",
        ev_rows,
    )

    conn.execute("INSERT INTO assessments (id, control_id, evidence_id, result, assessment_date, notes) VALUES (1, 1, 1, 'PASS', '2026-02-01T11:00:00', 'Initial verified pass')")
    conn.execute("INSERT INTO findings (id, title, control_id, asset_id, evidence_id, likelihood, impact, risk_score, owner, status) VALUES (1, 'Legacy Firewall Logging Gap', 4, 1, 4, 3, 4, 12, 'IT Security', 'Open')")
    conn.execute("INSERT INTO findings (id, title, control_id, asset_id, evidence_id, likelihood, impact, risk_score, owner, status) VALUES (2, 'Closed Historical Finding', 1, 1, 1, 2, 3, 6, 'IT Security', 'Closed')")
    conn.execute("INSERT INTO incidents (id, incident_code, title, severity, status, evidence_id, description, asset_id) VALUES (1, 'IR-001', 'Simulated Failed Logon Burst', 'Medium', 'Open', 3, 'Existing open incident', 1)")
    conn.execute("INSERT INTO incident_timeline (id, incident_id, event_time, action) VALUES (1, 1, '2026-02-03T09:00:00', 'Initial triage started')")
    conn.execute("INSERT INTO corrective_actions (id, finding_id, action_description, status) VALUES (1, 1, 'Enable all firewall profile logging', 'Completed')")
    conn.execute("INSERT INTO retests (id, finding_id, result, evidence_id, retest_date, notes) VALUES (1, 2, 'PASS', 1, '2026-02-04T10:00:00', 'Verified password policy')")
    conn.commit()
    conn.close()


class TestDIBAssuranceHub(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp(prefix="dib_test_")
        self.db_path = os.path.join(self.tmpdir, "cybr201.db")
        _build_legacy_cybr201_db(self.db_path)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_end_to_end_22_requirements(self) -> None:
        # 1, 2, 3, 18, 19, 20: Existing DB opens, migration runs & creates backup, existing records preserved
        rep = run_migrations(db_path=self.db_path, seed_baseline=True, create_backup=True)
        self.assertIsNotNone(rep["backup_file"])
        self.assertTrue(Path(rep["backup_file"]).exists())

        # Verify existing 38 evidence records, assessments, findings, incidents, timeline remain intact
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM evidence", db_path=self.db_path)["n"], 38)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM assessments", db_path=self.db_path)["n"], 1)
        self.assertEqual(query_one("SELECT id, status FROM findings WHERE id = 1", db_path=self.db_path)["status"], "Open")
        self.assertEqual(query_one("SELECT id, status FROM findings WHERE id = 2", db_path=self.db_path)["status"], "Closed")
        self.assertEqual(query_one("SELECT id, status FROM incidents WHERE id = 1", db_path=self.db_path)["status"], "Open")
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM assets", db_path=self.db_path)["n"], 8)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM controls", db_path=self.db_path)["n"], 7)

        # Idempotent second migration does not duplicate records
        rep2 = run_migrations(db_path=self.db_path, seed_baseline=True, create_backup=False)
        self.assertEqual(rep2["created_tables"], [])
        self.assertEqual(rep2["added_columns"], [])
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM evidence", db_path=self.db_path)["n"], 38)

        # Bootstrap Initial Admin & create Security Manager and Auditor
        admin = auth.bootstrap_initial_admin(
            "admin1", "admin1@dib.local", "Lead Admin", "Str0ng!AdminPass", db_path=self.db_path
        )
        self.assertEqual(admin["role_name"], "Administrator")
        sec_mgr = auth.admin_create_user(
            admin, "secmgr1", "mgr@dib.local", "Security Manager", "Str0ng!MgrPass1", "Security Manager",
            activate_immediately=True, db_path=self.db_path
        )
        auditor = auth.admin_create_user(
            admin, "auditor1", "aud@dib.local", "External Auditor", "Str0ng!AudPass1", "Auditor",
            activate_immediately=True, db_path=self.db_path
        )

        # 4 & 5: New employee registration & mandatory policy acknowledgment BEFORE activation
        emp = auth.register_employee_pending_policies(
            "emp_ali", "ali@dib.local", "Ali Hassan", "Str0ng!EmpPass1", db_path=self.db_path
        )
        self.assertEqual(emp["is_active"], 0)
        self.assertEqual(emp["registration_status"], "Pending Policy Acknowledgment")

        # Cannot log in as active until mandatory policies acknowledged
        pre_login = auth.authenticate_user("emp_ali", "Str0ng!EmpPass1", db_path=self.db_path)
        self.assertEqual(pre_login["status"], "pending_policies")
        self.assertGreaterEqual(len(pre_login["pending_policies"]), 1)

        # Acknowledge each mandatory policy
        for mp in pre_login["pending_policies"]:
            ack_res = auth.acknowledge_policy(emp["id"], mp["id"], context="Registration", db_path=self.db_path)

        self.assertTrue(ack_res["registration_completed"])
        post_login = auth.authenticate_user("emp_ali", "Str0ng!EmpPass1", db_path=self.db_path)
        self.assertEqual(post_login["status"], "authenticated")
        emp_active = post_login["user"]
        self.assertEqual(emp_active["is_active"], 1)

        # 6: Employee & Auditor cannot access Administrator / mutation functions (backend RBAC)
        with self.assertRaises(PermissionError):
            auth.list_users(emp_active, db_path=self.db_path)
        with self.assertRaises(PermissionError):
            governance.create_policy(emp_active, {"title": "Unauthorized Policy"}, db_path=self.db_path)
        with self.assertRaises(PermissionError):
            governance.publish_policy(auditor, 1, db_path=self.db_path)

        # 7: Administrator can manage users
        users_list = auth.list_users(admin, db_path=self.db_path)
        self.assertGreaterEqual(len(users_list), 4)

        # 8, 9, 10, 11, 12: Policy draft -> submit -> reject requires reason -> resubmit -> approve -> publish -> edit creates version history
        new_pol = governance.create_policy(
            admin,
            {
                "policy_code": "POL-002",
                "title": "Wire Transfer Dual-Control Policy",
                "description": "Requires dual approval for high-value transfers.",
                "purpose": "Prevent unauthorized transfers.",
                "scope": "Money Transfers Service",
                "policy_statements": "Two authorized operators must sign off.",
                "responsibilities": "Finance Control",
                "enforcement": "Automated workflow block",
                "mandatory_acknowledgment": True,
            },
            submit_for_approval=False,
            db_path=self.db_path,
        )
        self.assertEqual(new_pol["status"], "Draft")
        req_id = governance.submit_policy_for_approval(admin, new_pol["id"], "Initial submission", db_path=self.db_path)

        # Self-approval blocked by default
        with self.assertRaises(PermissionError):
            governance.review_approval_request(admin, req_id, "Approved", db_path=self.db_path)

        # Rejection without reason fails
        with self.assertRaises(ValueError):
            governance.review_approval_request(sec_mgr, req_id, "Rejected", reason="", db_path=self.db_path)

        # Approve by Security Manager, Publish by Admin
        governance.review_approval_request(sec_mgr, req_id, "Approved", reason="Meets DIB transfer standard", db_path=self.db_path)
        pub_pol = governance.publish_policy(admin, new_pol["id"], db_path=self.db_path)
        self.assertEqual(pub_pol["status"], "Published")

        # Newly published mandatory policy triggers pending re-acknowledgment for existing active employee!
        emp_pending_update = auth.get_pending_mandatory_policies(emp_active["id"], db_path=self.db_path)
        self.assertTrue(any(p["id"] == pub_pol["id"] for p in emp_pending_update))
        auth.acknowledge_policy(emp_active["id"], pub_pol["id"], context="Policy Update", db_path=self.db_path)

        # Editing published policy preserves old version in policy_versions and bumps version to 2.0
        edited_pol = governance.edit_policy(
            admin,
            pub_pol["id"],
            {"policy_statements": "Dual approval + manager sign-off above threshold."},
            change_summary="Added threshold escalation requirement",
            submit_for_approval=True,
            major_version=True,
            db_path=self.db_path,
        )
        self.assertEqual(edited_pol["version_number"], "2.0")
        self.assertEqual(edited_pol["status"], "Under Review")
        p_versions = query_all("SELECT version_number, approval_status FROM policy_versions WHERE policy_id = ? ORDER BY id", (pub_pol["id"],), db_path=self.db_path)
        self.assertGreaterEqual(len(p_versions), 2)
        self.assertEqual(p_versions[0]["version_number"], "1.0")

        # 13, 14, 15, 16: Control creation, approval, publish, edit version history
        new_ctrl = governance.create_control(
            admin,
            {
                "control_code": "IA-AC-09",
                "title": "Transfer Dual Approval Enforcement",
                "description": "Enforce maker-checker on transfers",
                "nist_function": "Protect",
                "cis_mapping": "CIS 6.8",
                "policy_id": pub_pol["id"],
            },
            submit_for_approval=True,
            db_path=self.db_path,
        )
        c_req = query_one("SELECT id FROM approval_requests WHERE entity_type='Control' AND entity_id=? AND status='Pending'", (new_ctrl["id"],), db_path=self.db_path)
        governance.review_approval_request(sec_mgr, c_req["id"], "Approved", reason="Verified", db_path=self.db_path)
        pub_ctrl = governance.publish_control(admin, new_ctrl["id"], db_path=self.db_path)
        self.assertEqual(pub_ctrl["status"], "Published")
        edited_ctrl = governance.edit_control(
            admin, pub_ctrl["id"], {"description": "Enforce maker-checker + logging"}, "Updated description", submit_for_approval=False, db_path=self.db_path
        )
        self.assertEqual(edited_ctrl["version_number"], "1.1")

        # Automated assessment run & comparison
        auto_res = assurance.run_automated_assessments(admin, db_path=self.db_path)
        self.assertEqual(auto_res["passed"], 4)
        self.assertEqual(auto_res["failed"], 0)
        comp_df = assurance.get_control_assessment_comparison(db_path=self.db_path)
        self.assertGreaterEqual(len(comp_df), 7)

        # Remediation & authorized closure
        retest_out = assurance.record_retest_and_review(
            sec_mgr, finding_id=1, result="PASS", evidence_id=4, notes="Firewall logging verified", authorize_closure=True, db_path=self.db_path
        )
        self.assertEqual(retest_out["finding_status"], "Closed")
        # Existing incident IR-001 remains Open (never auto-closed)
        self.assertEqual(query_one("SELECT status FROM incidents WHERE incident_code='IR-001'", db_path=self.db_path)["status"], "Open")

        # Evidence security validation (SHA-256, reject dangerous extension & path traversal)
        with self.assertRaises(ValueError):
            assurance.upload_evidence(admin, "malware.exe", b"MZ...", db_path=self.db_path)
        with self.assertRaises(ValueError):
            assurance.upload_evidence(admin, "../../etc/passwd.txt", b"test", db_path=self.db_path)
        up_ev = assurance.upload_evidence(
            admin, "New_Control_Check.txt", b"Logon check passed", asset_id=1, control_id=1, db_path=self.db_path
        )
        self.assertEqual(len(up_ev["sha256_hash"]), 64)

        # Formal Change Request workflow on Published control
        cr = governance.create_change_request(
            admin, "Control", pub_ctrl["id"], "Add quarterly review cadence", {"description": "Enforce maker-checker + quarterly audit"}, db_path=self.db_path
        )
        cr_done = governance.review_change_request(sec_mgr, cr["id"], "Approved", "Approved quarterly review", db_path=self.db_path)
        self.assertEqual(cr_done["status"], "Applied")

        # Incident timeline update without altering unupdated incidents
        assurance.update_incident_and_timeline(sec_mgr, 1, "Investigating", "Reviewed logon burst logs", db_path=self.db_path)
        self.assertEqual(query_one("SELECT status FROM incidents WHERE incident_code='IR-001'", db_path=self.db_path)["status"], "Investigating")

        # 17: Audit logs recorded across actions
        logs = governance.get_audit_logs(auditor, limit=100, db_path=self.db_path)
        actions_seen = {l["action"] for l in logs}
        self.assertIn("LOGIN_SUCCESS", actions_seen)
        self.assertIn("POLICY_ACKNOWLEDGED", actions_seen)
        self.assertIn("POLICY_PUBLISHED", actions_seen)
        self.assertIn("CONTROL_PUBLISHED", actions_seen)
        self.assertIn("AUTOMATED_ASSESSMENT_EXECUTED", actions_seen)
        self.assertIn("UNAUTHORIZED_ACCESS_ATTEMPT", actions_seen)
        self.assertIn("EVIDENCE_UPLOADED", actions_seen)

        # 21 & 22: Reports generate cleanly (Payload + PDF when reportlab installed)
        payload = assurance.build_assurance_report_payload(auditor, db_path=self.db_path)
        self.assertGreaterEqual(len(payload["evidence"]), 39)
        self.assertGreaterEqual(len(payload["assets"]), 8)
        import importlib.util
        if importlib.util.find_spec("reportlab") is not None:
            pdf_bytes = assurance.generate_pdf_report_bytes(auditor, payload, db_path=self.db_path)
            self.assertTrue(pdf_bytes.startswith(b"%PDF"))
            self.assertGreater(len(pdf_bytes), 1000)

        # Check database schema state helper
        state = inspect_database_state(self.db_path)
        self.assertIn("audit_logs", state["tables"])
        self.assertIn("policy_acknowledgments", state["tables"])
        self.assertIn("risks", state["tables"])

    def test_risks_full_12_entity_edits_alerts_and_audit_diffs(self) -> None:
        from datetime import date, timedelta

        run_migrations(db_path=self.db_path, seed_baseline=True, create_backup=False)
        admin = auth.bootstrap_initial_admin(
            "admin_v2", "admin_v2@dib.local", "Admin V2", "Str0ng!AdminPass", db_path=self.db_path
        )

        # 1. Organizations & Departments updates
        upd_org = assurance.update_organization(admin, 1, "DIB Simulated Banking Group", "Updated desc", "Islamic Banking", "UAE", db_path=self.db_path)
        self.assertEqual(upd_org["industry"], "Islamic Banking")
        upd_dept = assurance.update_department(admin, 1, "Information Security & Assurance", 1, "CISO", "Core sec team", db_path=self.db_path)
        self.assertEqual(upd_dept["head_of_department"], "CISO")

        # 2. Asset edit + upcoming review date
        soon_date = (date.today() + timedelta(days=5)).isoformat()
        overdue_date = (date.today() - timedelta(days=10)).isoformat()
        upd_asset = assurance.update_asset(
            admin, 1, "Windows 11 Assessment VM", 1, "SecOps", "Confidential", "High", "Primary lab VM",
            acquisition_date="2025-01-15", last_review_date="2026-01-01", next_review_date=soon_date, db_path=self.db_path,
        )
        self.assertEqual(upd_asset["next_review_date"], soon_date)

        # 3. Policy & Control direct edit preserving status and tracking dates
        upd_pol = governance.edit_policy(
            admin, 1, {"expiry_date": overdue_date, "next_review_date": soon_date}, "Added policy review and expiry dates", preserve_status=True, db_path=self.db_path
        )
        self.assertEqual(upd_pol["expiry_date"], overdue_date)
        upd_ctrl = governance.edit_control(
            admin, 1, {"next_testing_date": soon_date, "review_due_date": overdue_date}, "Added control testing cadence", preserve_status=True, db_path=self.db_path
        )
        self.assertEqual(upd_ctrl["next_testing_date"], soon_date)

        # 4. Evidence metadata update preserves immutable SHA-256 & content
        orig_ev = query_one("SELECT content, sha256_hash FROM evidence WHERE id = 1", db_path=self.db_path)
        upd_ev = assurance.update_evidence_metadata(
            admin, 1, "EV-001", 1, 1, "2026-02-01", "Verified password lockout artifact", "2026-02-01", soon_date, db_path=self.db_path
        )
        self.assertEqual(upd_ev["content"], orig_ev["content"])

        # 5. Assessment update
        upd_as = assurance.update_assessment(admin, 1, 1, 1, "PASS", "2026-02-01", "2026-01-30", "2026-02-01", "Updated verification window", db_path=self.db_path)
        self.assertEqual(upd_as["testing_start_date"], "2026-01-30")

        # 6. Dedicated Risk Register Create & Update
        risk = assurance.create_risk(
            admin, "Unauthorized Cross-Border Transfer Bypass", "Dual-control risk", "Fraud / Financial", 1, 1, 4, 5,
            "Mitigate", "Head of Transfers", "Open", review_date=soon_date, target_resolution_date=overdue_date, db_path=self.db_path
        )
        self.assertEqual(risk["risk_score"], 20)
        self.assertEqual(risk["risk_level"], "Critical")
        upd_risk = assurance.update_risk(
            admin, risk["id"], "Unauthorized Cross-Border Transfer Bypass", "Updated mitigation plan", "Fraud / Financial", 1, 1, 3, 4,
            "Mitigate", "Head of Transfers", "Mitigating", identified_date="2026-02-10", review_date=soon_date, target_resolution_date=soon_date, db_path=self.db_path
        )
        self.assertEqual(upd_risk["risk_score"], 12)
        self.assertEqual(upd_risk["status"], "Mitigating")

        # 7. Finding, Corrective Action, Retest & Incident edits
        upd_fnd = assurance.update_finding(
            admin, 1, "Legacy Firewall Logging Gap", 4, 1, 4, 3, 4, "IT Security", "In Remediation",
            "Missing logging on Public profile", "Enable all profiles", "2026-02-01", overdue_date, None, db_path=self.db_path
        )
        self.assertEqual(upd_fnd["status"], "In Remediation")
        upd_ca = assurance.update_corrective_action(
            admin, 1, 1, "Enable Domain/Private/Public firewall logging", "In Progress", "NetSec", "2026-02-02", overdue_date, None, "Deploying GPO", db_path=self.db_path
        )
        self.assertEqual(upd_ca["status"], "In Progress")
        upd_rt = assurance.update_retest(admin, 1, 2, "PASS", 1, "2026-02-04", soon_date, "Updated next retest date", db_path=self.db_path)
        self.assertEqual(upd_rt["next_retest_date"], soon_date)
        upd_inc = assurance.update_incident(
            admin, 1, "IR-001", "Simulated Failed Logon Burst", "High", "Investigating", 1, 3,
            "Investigating source IP", "SOC Lead", "Enabled lockout monitoring", "2026-02-03", "2026-02-03", None, None, db_path=self.db_path
        )
        self.assertEqual(upd_inc["severity"], "High")

        # 8. Review & Expiry alerts computed strictly from real dates
        alerts = assurance.compute_review_and_expiry_alerts(db_path=self.db_path)
        self.assertGreaterEqual(alerts["counts"]["expired_policies"], 1)
        self.assertGreaterEqual(alerts["counts"]["overdue_reviews"], 1)
        self.assertGreaterEqual(alerts["counts"]["due_within_7_days"], 1)
        self.assertGreaterEqual(alerts["counts"]["overdue_corrective_actions"], 1)

        # 9. Audit logs record before/after diffs (previous_value / new_value)
        diff_logs = governance.get_audit_logs(admin, search_query="Updated risk", db_path=self.db_path)
        self.assertTrue(any(l.get("previous_value") and l.get("new_value") for l in diff_logs))


if __name__ == "__main__":
    unittest.main()


import streamlit as st
import sqlite3
import shutil
import pandas as pd
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = str(DATA_DIR / "cybr201.db")

st.set_page_config(
    page_title="CYBR201 | Information Assurance",
    page_icon="🔐",
    layout="wide"
)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def query(sql, params=()):
    with db() as conn:
        return pd.read_sql_query(sql, conn, params=params)

def execute(sql, params=()):
    with db() as conn:
        conn.execute(sql, params)
        conn.commit()


# -------------------------------------------------------------------
# SAFE PROJECT DATA RECOVERY
# Adds only missing baseline departments, assets, and controls.
# Existing evidence, assessments, findings, incidents, actions and
# retests are preserved. The routine is safe to run more than once.
# -------------------------------------------------------------------
def ensure_project_baseline():
    required_tables = {
        "organizations", "departments", "assets", "policies",
        "controls", "control_assets"
    }
    with db() as conn:
        present = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = required_tables - present
        if missing:
            st.error(
                "The project database is missing required tables: "
                + ", ".join(sorted(missing))
                + ". No recovery data was inserted. Check the database file."
            )
            st.stop()

        # Create a one-time backup before making any recovery changes.
        asset_count = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
        control_count = conn.execute("SELECT COUNT(*) FROM controls").fetchone()[0]
        dept_count = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]

        needs_recovery = (
            asset_count < 8 or control_count < 13 or dept_count < 3
        )
        backup_message = None
        if needs_recovery and Path(DB_PATH).exists():
            backup_path = Path(DB_PATH).with_name(
                f"cybr201_backup_before_recovery_{datetime.now():%Y%m%d_%H%M%S}.db"
            )
            try:
                shutil.copy2(DB_PATH, backup_path)
                backup_message = str(backup_path.name)
            except Exception as exc:
                st.warning(
                    "Could not create an automatic database backup "
                    f"({exc}). Recovery was stopped for safety."
                )
                st.stop()

        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")

        try:
            # Organization: reuse existing record; create only if absent.
            org = conn.execute(
                "SELECT id FROM organizations ORDER BY id LIMIT 1"
            ).fetchone()
            if org:
                org_id = org[0]
            else:
                cur = conn.execute(
                    """INSERT INTO organizations (name, description)
                       VALUES (?, ?)""",
                    (
                        "CYBR201 Simulated Organization",
                        "Isolated Windows 11 virtual lab environment for academic assessment."
                    )
                )
                org_id = cur.lastrowid

            # Departments: preserve existing rows and add missing ones.
            department_names = [
                "Customer Operations",
                "Finance / Transfer Control",
                "IT Security"
            ]
            dept_ids = {}
            for dept_name in department_names:
                row = conn.execute(
                    """SELECT id FROM departments
                       WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
                       ORDER BY id LIMIT 1""",
                    (dept_name,)
                ).fetchone()
                if row:
                    dept_ids[dept_name] = row[0]
                else:
                    cur = conn.execute(
                        """INSERT INTO departments (name, organization_id)
                           VALUES (?, ?)""",
                        (dept_name, org_id)
                    )
                    dept_ids[dept_name] = cur.lastrowid

            # Asset register: add only names not already present.
            # Classifications/owners are conservative baseline descriptions.
            assets_to_restore = [
                (
                    "Windows 11 Assessment VM", "IT Security", "IT Security",
                    "Internal", "High",
                    "Isolated virtual machine used for CYBR201 security testing."
                ),
                (
                    "Money Transfer Application", "Customer Operations",
                    "Customer Operations", "Confidential", "High",
                    "Simulated application used to represent the money transfer workflow."
                ),
                (
                    "User accounts and groups", "IT Security", "IT Security",
                    "Internal", "High",
                    "Local Windows user accounts and security group configuration used in the assessment."
                ),
                (
                    "Python software and libraries", "IT Security", "IT Security",
                    "Internal", "Medium",
                    "Python runtime and libraries used to support the assessment platform and scripts."
                ),
                (
                    "Transfer request records", "Customer Operations",
                    "Customer Operations", "Confidential", "High",
                    "Simulated transfer request records used for academic testing."
                ),
                (
                    "Beneficiary test records", "Finance / Transfer Control",
                    "Finance / Transfer Control", "Confidential", "High",
                    "Simulated beneficiary records used for academic testing."
                ),
                (
                    "Transfer ledger", "Finance / Transfer Control",
                    "Finance / Transfer Control", "Confidential", "High",
                    "Simulated transfer ledger used to represent transfer tracking and reconciliation."
                ),
                (
                    "Security and application logs", "IT Security", "IT Security",
                    "Internal", "High",
                    "Windows security and application log records collected for monitoring and assessment."
                )
            ]

            asset_ids = {}
            for name, dept, owner, classification, criticality, description in assets_to_restore:
                row = conn.execute(
                    """SELECT id FROM assets
                       WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
                       ORDER BY id LIMIT 1""",
                    (name,)
                ).fetchone()
                if row:
                    asset_ids[name] = row[0]
                else:
                    cur = conn.execute(
                        """INSERT INTO assets
                           (name, department_id, owner, classification,
                            criticality, description)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (
                            name, dept_ids[dept], owner, classification,
                            criticality, description
                        )
                    )
                    asset_ids[name] = cur.lastrowid

            # Keep the existing policy; create a baseline policy only if absent.
            policy = conn.execute(
                "SELECT id FROM policies ORDER BY id LIMIT 1"
            ).fetchone()
            if policy:
                policy_id = policy[0]
            else:
                cur = conn.execute(
                    """INSERT INTO policies (title, description)
                       VALUES (?, ?)""",
                    (
                        "Information Security Baseline Policy",
                        "Baseline requirements for access control, endpoint protection, firewall configuration and security auditing."
                    )
                )
                policy_id = cur.lastrowid

            # Add only the three missing controls. Existing controls/results remain untouched.
            controls_to_restore = [
                (
                    "IA-AC-03", "Unique User Accounts",
                    "Each user must have a unique account to support individual accountability.",
                    "PROTECT", None
                ),
                (
                    "IA-AC-04", "Group Membership and Transfer Approval",
                    "Access group membership and transfer approval permissions must be restricted to authorized roles.",
                    "PROTECT", None
                ),
                (
                    "IA-DP-01", "Sensitive Data Access Protection",
                    "Access to sensitive transfer, beneficiary and ledger test data must be restricted to authorized roles.",
                    "PROTECT", None
                )
            ]

            control_ids = {}
            for code, title, description, nist_function, cis_mapping in controls_to_restore:
                row = conn.execute(
                    "SELECT id FROM controls WHERE control_code = ?",
                    (code,)
                ).fetchone()
                if row:
                    control_ids[code] = row[0]
                else:
                    cur = conn.execute(
                        """INSERT INTO controls
                           (control_code, title, description, nist_function,
                            cis_mapping, policy_id)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (
                            code, title, description, nist_function,
                            cis_mapping, policy_id
                        )
                    )
                    control_ids[code] = cur.lastrowid

            # Add only straightforward asset-control links for the restored controls.
            # No assessment results or evidence are fabricated.
            links = [
                ("IA-AC-03", "User accounts and groups"),
                ("IA-AC-04", "User accounts and groups"),
                ("IA-AC-04", "Money Transfer Application"),
                ("IA-DP-01", "Transfer request records"),
                ("IA-DP-01", "Beneficiary test records"),
                ("IA-DP-01", "Transfer ledger")
            ]
            now = datetime.now().isoformat(timespec="seconds")
            for code, asset_name in links:
                control_row = conn.execute(
                    "SELECT id FROM controls WHERE control_code = ?", (code,)
                ).fetchone()
                asset_row = conn.execute(
                    """SELECT id FROM assets
                       WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
                       ORDER BY id LIMIT 1""",
                    (asset_name,)
                ).fetchone()
                if control_row and asset_row:
                    conn.execute(
                        """INSERT OR IGNORE INTO control_assets
                           (control_id, asset_id, linked_date)
                           VALUES (?, ?, ?)""",
                        (control_row[0], asset_row[0], now)
                    )

            conn.commit()
        except Exception:
            conn.rollback()
            raise

    # Confirm actual totals after recovery.
    final_assets = query("SELECT COUNT(*) AS n FROM assets").iloc[0, 0]
    final_controls = query("SELECT COUNT(*) AS n FROM controls").iloc[0, 0]
    final_departments = query("SELECT COUNT(*) AS n FROM departments").iloc[0, 0]

    if backup_message:
        st.sidebar.success(f"Database backup created: {backup_message}")

    if final_assets >= 8 and final_controls >= 13 and final_departments >= 3:
        st.sidebar.success(
            f"Baseline ready: {final_assets} assets, "
            f"{final_controls} controls, {final_departments} departments."
        )
    else:
        st.sidebar.warning(
            f"Current totals: {final_assets} assets, "
            f"{final_controls} controls, {final_departments} departments."
        )


ensure_project_baseline()


st.sidebar.title("🔐 CYBR201 Platform")
page = st.sidebar.radio("Navigation", [
    "Dashboard",
    "Organization & Assets",
    "Policies & Controls",
    "Evidence & Assessments",
    "Findings & Risks",
    "Monitoring & Incidents",
    "Remediation & Retesting",
    "Assurance Reports"
])

st.title("Information Assurance Assessment Platform")
st.caption("CYBR201 | Organizational Security Assessment")
st.divider()


if page == "Dashboard":
    st.header("Executive Information Assurance Dashboard")
    st.caption(
        "CYBR201 | DIB Money Transfers Simulation | "
        "Organizational Security Assessment"
    )

    # 1. Organization overview
    st.subheader("Organization Overview")

    organizations = query("SELECT COUNT(*) AS n FROM organizations").iloc[0]["n"]
    departments = query("SELECT COUNT(*) AS n FROM departments").iloc[0]["n"]
    assets = query("SELECT COUNT(*) AS n FROM assets").iloc[0]["n"]
    policies = query("SELECT COUNT(*) AS n FROM policies").iloc[0]["n"]
    controls = query("SELECT COUNT(*) AS n FROM controls").iloc[0]["n"]
    mappings = query("SELECT COUNT(*) AS n FROM control_assets").iloc[0]["n"]
    evidence = query("SELECT COUNT(*) AS n FROM evidence").iloc[0]["n"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Organizations", organizations)
    c2.metric("Departments", departments)
    c3.metric("Assets", assets)
    c4.metric("Policies", policies)

    c1, c2, c3 = st.columns(3)
    c1.metric("Security Controls", controls)
    c2.metric("Asset-Control Links", mappings)
    c3.metric("Evidence Records", evidence)

    st.divider()

    # 2. Asset classification
    st.subheader("Asset Classification")

    asset_summary = query("""
        SELECT classification, COUNT(*) AS total
        FROM assets
        GROUP BY classification
        ORDER BY total DESC
    """)

    if not asset_summary.empty:
        st.bar_chart(
            asset_summary.set_index("classification")["total"]
        )

    st.subheader("Department Asset Distribution")

    department_summary = query("""
        SELECT departments.name AS department,
               COUNT(assets.id) AS total_assets
        FROM departments
        LEFT JOIN assets
        ON departments.id = assets.department_id
        GROUP BY departments.id, departments.name
        ORDER BY total_assets DESC
    """)

    st.dataframe(department_summary, use_container_width=True)

    st.divider()

    # 3. NIST control coverage
    st.subheader("Security Controls by NIST CSF Function")

    nist_summary = query("""
        SELECT nist_function, COUNT(*) AS total
        FROM controls
        GROUP BY nist_function
        ORDER BY nist_function
    """)

    if not nist_summary.empty:
        st.bar_chart(
            nist_summary.set_index("nist_function")["total"]
        )

    st.divider()

    # 4. Assessment summary
    st.subheader("Security Assessment Results")

    assessment_summary = query("""
        SELECT UPPER(TRIM(result)) AS result,
               COUNT(*) AS total
        FROM assessments
        GROUP BY UPPER(TRIM(result))
    """)

    result_counts = {
        row["result"]: int(row["total"])
        for _, row in assessment_summary.iterrows()
    }

    passed = result_counts.get("PASS", 0)
    failed = result_counts.get("FAIL", 0)
    not_assessed = result_counts.get("NOT ASSESSED", 0)
    not_applicable = result_counts.get("NOT APPLICABLE", 0)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Passed Assessments", passed)
    c2.metric("Failed Assessments", failed)
    c3.metric("Not Assessed", not_assessed)
    c4.metric("Not Applicable", not_applicable)

    if not assessment_summary.empty:
        st.bar_chart(
            assessment_summary.set_index("result")["total"]
        )

    # Latest automated assessment run
    st.subheader("Latest Automated Assessment")

    latest_run = query("""
        SELECT MAX(assessment_date) AS latest_date
        FROM assessments
        WHERE notes LIKE 'Automated check:%'
    """).iloc[0]["latest_date"]

    if pd.notna(latest_run):
        latest_results = query("""
            SELECT controls.control_code,
                   controls.title AS control,
                   assessments.result,
                   assessments.assessment_date
            FROM assessments
            LEFT JOIN controls
            ON assessments.control_id = controls.id
            WHERE assessments.notes LIKE 'Automated check:%'
              AND assessments.assessment_date = ?
            ORDER BY controls.control_code
        """, (latest_run,))

        latest_pass = int(
            (latest_results["result"].str.upper() == "PASS").sum()
        )
        latest_fail = int(
            (latest_results["result"].str.upper() == "FAIL").sum()
        )

        c1, c2, c3 = st.columns(3)
        c1.metric("Checks Executed", len(latest_results))
        c2.metric("Checks Passed", latest_pass)
        c3.metric("Checks Failed", latest_fail)

        st.dataframe(latest_results, use_container_width=True)
    else:
        st.info("No automated assessment run recorded.")

    st.divider()

    # 5. Findings and risk summary
    st.subheader("Findings & Risk Management")

    finding_summary = query("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN UPPER(status) = 'OPEN'
                THEN 1 ELSE 0 END) AS open_count,
            SUM(CASE WHEN UPPER(status) = 'CLOSED'
                THEN 1 ELSE 0 END) AS closed_count
        FROM findings
    """).iloc[0]

    total_findings = int(finding_summary["total"] or 0)
    open_findings = int(finding_summary["open_count"] or 0)
    closed_findings = int(finding_summary["closed_count"] or 0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Findings", total_findings)
    c2.metric("Open Findings", open_findings)
    c3.metric("Closed Findings", closed_findings)

    risk_summary = query("""
        SELECT
            CASE
                WHEN risk_score >= 20 THEN 'Critical'
                WHEN risk_score >= 12 THEN 'High'
                WHEN risk_score >= 6 THEN 'Medium'
                ELSE 'Low'
            END AS risk_level,
            COUNT(*) AS total
        FROM findings
        GROUP BY risk_level
    """)

    if not risk_summary.empty:
        st.write("Risk Level Distribution")
        st.bar_chart(
            risk_summary.set_index("risk_level")["total"]
        )

    recent_findings = query("""
        SELECT findings.title,
               controls.control_code,
               assets.name AS asset,
               findings.risk_score,
               findings.owner,
               findings.status
        FROM findings
        LEFT JOIN controls ON findings.control_id = controls.id
        LEFT JOIN assets ON findings.asset_id = assets.id
        ORDER BY findings.id DESC
    """)

    if not recent_findings.empty:
        st.write("Finding Register")
        st.dataframe(recent_findings, use_container_width=True)

    st.divider()

    # 6. Incident monitoring
    st.subheader("Incident Management")

    incident_summary = query("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN UPPER(status) = 'OPEN'
                THEN 1 ELSE 0 END) AS open_count,
            SUM(CASE WHEN UPPER(status) = 'RESOLVED'
                THEN 1 ELSE 0 END) AS resolved_count
        FROM incidents
    """).iloc[0]

    total_incidents = int(incident_summary["total"] or 0)
    open_incidents = int(incident_summary["open_count"] or 0)
    resolved_incidents = int(incident_summary["resolved_count"] or 0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Incidents", total_incidents)
    c2.metric("Open Incidents", open_incidents)
    c3.metric("Resolved Incidents", resolved_incidents)

    incident_details = query("""
        SELECT incident_code, title, severity, status
        FROM incidents
        ORDER BY id DESC
    """)

    if not incident_details.empty:
        st.dataframe(incident_details, use_container_width=True)

    st.divider()

    # 7. Corrective actions
    st.subheader("Corrective Actions")

    action_summary = query("""
        SELECT UPPER(TRIM(status)) AS status,
               COUNT(*) AS total
        FROM corrective_actions
        GROUP BY UPPER(TRIM(status))
    """)

    total_actions = int(action_summary["total"].sum()) if not action_summary.empty else 0

    completed_actions = int(
        action_summary.loc[
            action_summary["status"] == "COMPLETED", "total"
        ].sum()
    ) if not action_summary.empty else 0

    c1, c2 = st.columns(2)
    c1.metric("Total Corrective Actions", total_actions)
    c2.metric("Completed Actions", completed_actions)

    if not action_summary.empty:
        st.dataframe(action_summary, use_container_width=True)

    st.divider()

    # 8. Retesting
    st.subheader("Retesting Results")

    retest_summary = query("""
        SELECT UPPER(TRIM(result)) AS result,
               COUNT(*) AS total
        FROM retests
        GROUP BY UPPER(TRIM(result))
    """)

    retest_counts = {
        row["result"]: int(row["total"])
        for _, row in retest_summary.iterrows()
    }

    retest_passed = retest_counts.get("PASS", 0)
    retest_failed = retest_counts.get("FAIL", 0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Retests", sum(retest_counts.values()))
    c2.metric("Retests Passed", retest_passed)
    c3.metric("Retests Failed", retest_failed)

    if not retest_summary.empty:
        st.dataframe(retest_summary, use_container_width=True)

    st.divider()

    # 9. Management conclusion
    st.subheader("Management Summary")

    st.write(
        f"""
        The CYBR201 Information Assurance Platform currently records
        **{assets} assets**, **{controls} security controls**,
        **{evidence} evidence records**, and **{departments} departments**.

        The assessment history contains **{passed} passed** and
        **{failed} failed** assessment records.

        The platform records **{total_findings} findings**,
        including **{open_findings} open** and **{closed_findings} closed** findings.

        Incident monitoring records **{total_incidents} incidents**,
        including **{open_incidents} open** incidents.

        Corrective action and retesting records are displayed above
        to support management review and security assurance.
        """
    )

    st.success(
        "All dashboard figures are calculated dynamically from the "
        "CYBR201 project database."
    )

elif page == "Organization & Assets":
    st.header("Organization Profile")

    with st.form("organization_form"):
        org_name = st.text_input("Organization name")
        org_description = st.text_area("Organization description")
        save_org = st.form_submit_button("Save organization")

        if save_org:
            if org_name.strip():
                execute(
                    "INSERT INTO organizations (name, description) VALUES (?, ?)",
                    (org_name.strip(), org_description.strip())
                )
                st.success("Organization saved.")
            else:
                st.error("Enter an organization name.")

    st.subheader("Departments")

    organizations = query("SELECT id, name FROM organizations")

    if not organizations.empty:
        org_options = dict(zip(organizations["name"], organizations["id"]))

        with st.form("department_form"):
            department_name = st.text_input("Department name")
            selected_org = st.selectbox("Organization", list(org_options.keys()))
            save_department = st.form_submit_button("Add department")

            if save_department:
                if department_name.strip():
                    execute(
                        "INSERT INTO departments (name, organization_id) VALUES (?, ?)",
                        (department_name.strip(), org_options[selected_org])
                    )
                    st.success("Department added.")
                else:
                    st.error("Enter a department name.")
    else:
        st.info("Add an organization before adding departments.")

    st.subheader("Asset Register")

    departments = query("""
        SELECT departments.id, departments.name,
               organizations.name AS organization
        FROM departments
        LEFT JOIN organizations
        ON departments.organization_id = organizations.id
    """)

    if not departments.empty:
        department_options = dict(zip(departments["name"], departments["id"]))

        with st.form("asset_form"):
            asset_name = st.text_input("Asset name")
            owner = st.text_input("Asset owner")
            department = st.selectbox(
                "Department", list(department_options.keys())
            )
            classification = st.selectbox(
                "Classification",
                ["Public", "Internal", "Confidential", "Highly Confidential"]
            )
            criticality = st.selectbox(
                "Criticality", ["Low", "Medium", "High", "Critical"]
            )
            description = st.text_area("Business purpose / description")

            save_asset = st.form_submit_button("Add asset")

            if save_asset:
                cleaned_asset_name = asset_name.strip()

                if not cleaned_asset_name:
                    st.error("Enter an asset name.")
                else:
                    duplicate = query("""
                        SELECT id, name
                        FROM assets
                        WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
                        ORDER BY id
                    """, (cleaned_asset_name,))

                    if not duplicate.empty:
                        duplicate_ids = ", ".join(
                            str(value) for value in duplicate["id"].tolist()
                        )
                        st.warning(
                            f"An asset with this name already exists "
                            f"(record ID: {duplicate_ids}). "
                            "No new record was added. Review the Asset Inventory below."
                        )
                    else:
                        execute("""
                            INSERT INTO assets
                            (name, department_id, owner, classification,
                             criticality, description)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                            cleaned_asset_name,
                            department_options[department],
                            owner.strip(),
                            classification,
                            criticality,
                            description.strip()
                        ))
                        st.success("Asset added successfully.")
    else:
        st.info("Create a department before adding assets.")

    st.subheader("Registered Organizations")
    st.dataframe(query("SELECT * FROM organizations"), use_container_width=True)

    st.subheader("Registered Departments")
    st.dataframe(query("""
        SELECT departments.id, departments.name,
               organizations.name AS organization
        FROM departments
        LEFT JOIN organizations
        ON departments.organization_id = organizations.id
    """), use_container_width=True)

    st.subheader("Asset Inventory")
    asset_inventory = query("""
        SELECT assets.id, assets.name, departments.name AS department,
               assets.owner, assets.classification, assets.criticality,
               assets.description
        FROM assets
        LEFT JOIN departments
        ON assets.department_id = departments.id
        ORDER BY assets.id
    """)
    st.dataframe(asset_inventory, use_container_width=True)

    duplicate_assets = query("""
        SELECT LOWER(TRIM(name)) AS normalized_name,
               GROUP_CONCAT(id, ', ') AS record_ids,
               COUNT(*) AS record_count
        FROM assets
        GROUP BY LOWER(TRIM(name))
        HAVING COUNT(*) > 1
        ORDER BY record_count DESC, normalized_name
    """)

    if not duplicate_assets.empty:
        st.warning(
            "Duplicate asset names were found. They are listed below for review. "
            "No records have been deleted because other project records may refer to them."
        )
        st.dataframe(duplicate_assets, use_container_width=True)
    else:
        st.success("No duplicate asset names detected.")

elif page == "Policies & Controls":
    st.header("Policies & Controls")

    st.subheader("Add Security Policy")
    with st.form("policy_form"):
        title = st.text_input("Policy title")
        description = st.text_area("Policy description")
        submitted = st.form_submit_button("Save Policy")
        if submitted:
            if title.strip():
                execute(
                    "INSERT INTO policies (title, description) VALUES (?, ?)",
                    (title.strip(), description.strip())
                )
                st.success("Policy saved successfully.")
            else:
                st.error("Enter a policy title.")

    st.divider()
    st.subheader("Add Security Control")
    policies = query("SELECT id, title FROM policies")

    if not policies.empty:
        options = dict(zip(policies["title"], policies["id"]))
        with st.form("control_form"):
            code = st.text_input("Control ID")
            control_title = st.text_input("Control title")
            control_description = st.text_area("Control requirement")
            nist = st.selectbox(
                "NIST CSF 2.0 Function",
                ["Govern", "Identify", "Protect", "Detect", "Respond", "Recover"]
            )
            cis = st.text_input("CIS Safeguard (if applicable)")
            policy = st.selectbox("Associated policy", list(options.keys()))
            save = st.form_submit_button("Save Control")

            if save:
                if not code.strip() or not control_title.strip():
                    st.error("Control ID and title are required.")
                else:
                    try:
                        execute("""
                            INSERT INTO controls
                            (control_code, title, description, nist_function,
                             cis_mapping, policy_id)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                            code.strip(), control_title.strip(),
                            control_description.strip(), nist,
                            cis.strip(), options[policy]
                        ))
                        st.success("Control saved successfully.")
                    except sqlite3.IntegrityError:
                        st.error("This Control ID already exists.")
    else:
        st.info("Create a policy before adding controls.")

    st.subheader("Policy Register")
    st.dataframe(query("SELECT * FROM policies"), use_container_width=True)


    st.divider()
    st.subheader("Link Assets to Security Controls")

    assets = query("SELECT id, name FROM assets")
    controls = query("SELECT id, control_code, title FROM controls")

    if not assets.empty and not controls.empty:
        asset_options = {
            r.name: r.id for r in assets.itertuples()
        }

        control_options = {
            f"{r.control_code} - {r.title}": r.id
            for r in controls.itertuples()
        }

        with st.form("asset_control_link_form"):
            selected_asset = st.selectbox(
                "Select Asset", list(asset_options)
            )
            selected_control = st.selectbox(
                "Select Security Control", list(control_options)
            )
            submit_link = st.form_submit_button("Link Asset to Control")

            if submit_link:
                try:
                    execute("""
                        INSERT INTO control_assets
                        (control_id, asset_id, linked_date)
                        VALUES (?, ?, ?)
                    """, (
                        control_options[selected_control],
                        asset_options[selected_asset],
                        datetime.now().isoformat(timespec="seconds")
                    ))
                    st.success("Asset successfully linked to control.")
                except sqlite3.IntegrityError:
                    st.warning("This asset is already linked to this control.")

    else:
        st.info("Create at least one asset and one control before linking.")

    st.subheader("Asset-Control Relationship Register")

    relationships = query("""
        SELECT assets.name AS asset,
               controls.control_code,
               controls.title AS control,
               controls.nist_function,
               policies.title AS policy,
               control_assets.linked_date
        FROM control_assets
        JOIN assets ON control_assets.asset_id = assets.id
        JOIN controls ON control_assets.control_id = controls.id
        LEFT JOIN policies ON controls.policy_id = policies.id
        ORDER BY assets.name
    """)

    st.dataframe(relationships, use_container_width=True)

    st.subheader("Control Register")
    st.dataframe(query("""
        SELECT controls.control_code, controls.title,
               controls.nist_function, controls.cis_mapping,
               policies.title AS policy
        FROM controls
        LEFT JOIN policies ON controls.policy_id = policies.id
    """), use_container_width=True)

elif page == "Evidence & Assessments":
    st.header("Evidence Import & Assessment")

    uploaded_files = st.file_uploader(
        "Upload genuine lab evidence",
        type=["csv", "txt", "json"],
        accept_multiple_files=True
    )

    if uploaded_files:
        for file in uploaded_files:
            content = file.getvalue().decode("utf-8", errors="replace")

            existing = query(
                "SELECT id FROM evidence WHERE filename = ?",
                (file.name,)
            )

            if existing.empty:
                execute("""
                    INSERT INTO evidence
                    (filename, evidence_type, upload_date, content)
                    VALUES (?, ?, ?, ?)
                """, (
                    file.name,
                    file.name.split(".")[-1].lower(),
                    datetime.now().isoformat(timespec="seconds"),
                    content
                ))
                st.success(f"Imported: {file.name}")
            else:
                st.warning(f"Already imported: {file.name}")


    st.subheader("Automated Security Assessment")

    st.write(
        "Run four evidence-based checks against the imported Windows VM evidence."
    )

    if st.button("Run Automated Assessment", type="primary"):

        import re

        rules = [
            {
                "control": "IA-AC-01",
                "evidence": "Task4_Password_Lockout_Retest.txt",
                "title": "Password and Account Lockout",
                "check": "password"
            },
            {
                "control": "IA-AC-02",
                "evidence": "ACC-13_Former_Employee_Disabled.csv",
                "title": "Former Employee Account Control",
                "check": "former"
            },
            {
                "control": "IA-AU-01",
                "evidence": "ACC-11_Logon_Audit_Verification.txt",
                "title": "Logon Security Auditing",
                "check": "audit"
            },
            {
                "control": "IA-NW-02",
                "evidence": "Task5_Firewall_Logging_Retest.txt",
                "title": "Firewall Connection Logging",
                "check": "firewall"
            }
        ]

        passed = 0
        failed = 0

        for rule in rules:

            control_row = query(
                "SELECT id FROM controls WHERE control_code = ?",
                (rule["control"],)
            )

            evidence_row = query(
                "SELECT id, content FROM evidence WHERE filename = ?",
                (rule["evidence"],)
            )

            if control_row.empty or evidence_row.empty:
                st.error(
                    f"Missing control or evidence: {rule['control']} / "
                    f"{rule['evidence']}"
                )
                continue

            control_id = int(control_row.iloc[0]["id"])
            evidence_id = int(evidence_row.iloc[0]["id"])
            content = str(evidence_row.iloc[0]["content"])
            lower = content.lower()

            result = "FAIL"
            notes = ""

            if rule["check"] == "password":
                def number(pattern):
                    match = re.search(pattern, content, re.I)
                    return int(match.group(1)) if match else None

                minimum = number(r"Minimum password length:\s*(\d+)")
                history = number(r"Password history:\s*(\d+)")
                threshold = number(r"Account lockout threshold:\s*(\d+)")
                duration = number(r"Lockout duration:\s*(\d+)")

                checks = [
                    minimum is not None and minimum >= 12,
                    history is not None and history >= 5,
                    threshold is not None and threshold <= 5,
                    duration is not None and duration >= 15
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
                result = (
                    "PASS"
                    if rows and all("false" in line for line in rows)
                    else "FAIL"
                )
                notes = "Checked dib_former account Enabled value in CSV evidence."

            elif rule["check"] == "audit":
                valid = (
                    "logon" in lower
                    and "success and failure" in lower
                )
                result = "PASS" if valid else "FAIL"
                notes = "Checked Logon auditing for both success and failure."

            elif rule["check"] == "firewall":
                profiles = re.split(r"(?=Name\s*:)", content)
                required = ["domain", "private", "public"]
                profile_results = {}

                for profile in required:
                    section = next(
                        (p for p in profiles if re.search(
                            rf"Name\s*:\s*{profile}\b", p, re.I
                        )),
                        ""
                    )
                    profile_results[profile] = (
                        bool(section)
                        and bool(re.search(r"Enabled\s*:\s*True", section, re.I))
                        and bool(re.search(r"LogAllowed\s*:\s*True", section, re.I))
                        and bool(re.search(r"LogBlocked\s*:\s*True", section, re.I))
                    )

                result = (
                    "PASS"
                    if all(profile_results.values())
                    else "FAIL"
                )
                notes = "Profile checks: " + ", ".join(
                    f"{name}={value}" for name, value in profile_results.items()
                )

            execute("""
                INSERT INTO assessments
                (control_id, evidence_id, result, assessment_date, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (
                control_id,
                evidence_id,
                result,
                datetime.now().isoformat(timespec="seconds"),
                "Automated check: " + notes
            ))

            if result == "PASS":
                passed += 1
                st.success(f"PASS — {rule['title']}")
            else:
                failed += 1
                st.error(f"FAIL — {rule['title']}")

                existing = query("""
                    SELECT id FROM findings
                    WHERE control_id = ? AND title = ? AND status = 'Open'
                """, (control_id, rule["title"] + " - Automated Check"))

                if existing.empty:
                    asset_row = query("""
                        SELECT asset_id FROM control_assets
                        WHERE control_id = ?
                        LIMIT 1
                    """, (control_id,))

                    if not asset_row.empty:
                        execute("""
                            INSERT INTO findings
                            (title, control_id, asset_id, evidence_id,
                             likelihood, impact, risk_score, owner, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Open')
                        """, (
                            rule["title"] + " - Automated Check",
                            control_id,
                            int(asset_row.iloc[0]["asset_id"]),
                            evidence_id,
                            3,
                            4,
                            12,
                            "IT Security"
                        ))

        st.metric("Automated Checks Passed", passed)
        st.metric("Automated Checks Failed", failed)
        st.info("Results have been saved to the assessment history.")

    st.divider()
    st.subheader("Imported Evidence")

    evidence = query("""
        SELECT id, evidence_code, filename, evidence_type, upload_date
        FROM evidence ORDER BY id DESC
    """)
    st.dataframe(evidence, use_container_width=True)

    st.divider()
    st.subheader("Record Control Assessment")

    controls = query("SELECT id, control_code, title FROM controls")
    evidence = query("SELECT id, filename FROM evidence")

    if not controls.empty and not evidence.empty:
        control_options = {
            f"{row.control_code} - {row.title}": row.id
            for row in controls.itertuples()
        }
        evidence_options = {
            row.filename: row.id for row in evidence.itertuples()
        }

        with st.form("assessment_form"):
            selected_control = st.selectbox(
                "Control", list(control_options.keys())
            )
            selected_evidence = st.selectbox(
                "Evidence", list(evidence_options.keys())
            )
            result = st.selectbox(
                "Assessment result",
                ["PASS", "FAIL", "NOT ASSESSED", "NOT APPLICABLE"]
            )
            notes = st.text_area("Assessment notes")
            submit = st.form_submit_button("Save Assessment")

            if submit:
                execute("""
                    INSERT INTO assessments
                    (control_id, evidence_id, result, assessment_date, notes)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    control_options[selected_control],
                    evidence_options[selected_evidence],
                    result,
                    datetime.now().isoformat(timespec="seconds"),
                    notes
                ))
                st.success("Assessment recorded.")

    else:
        st.info("Add at least one control and one evidence file first.")

    st.subheader("Assessment History")
    st.dataframe(query("""
        SELECT assessments.id, controls.control_code,
               controls.title, evidence.filename,
               assessments.result, assessments.assessment_date,
               assessments.notes
        FROM assessments
        LEFT JOIN controls ON assessments.control_id = controls.id
        LEFT JOIN evidence ON assessments.evidence_id = evidence.id
        ORDER BY assessments.id DESC
    """), use_container_width=True)
elif page == "Findings & Risks":
    st.header("Findings & Risk Management")

    st.subheader("Register a Verified Finding")

    controls = query("SELECT id, control_code, title FROM controls")
    assets = query("SELECT id, name FROM assets")
    evidence = query("SELECT id, filename FROM evidence")

    if not controls.empty and not assets.empty and not evidence.empty:
        control_options = {
            f"{r.control_code} - {r.title}": r.id
            for r in controls.itertuples()
        }
        asset_options = {r.name: r.id for r in assets.itertuples()}
        evidence_options = {r.filename: r.id for r in evidence.itertuples()}

        with st.form("finding_form"):
            title = st.text_input("Finding title")
            control = st.selectbox("Related control", list(control_options))
            asset = st.selectbox("Affected asset", list(asset_options))
            evidence_file = st.selectbox("Supporting evidence", list(evidence_options))
            likelihood = st.slider("Likelihood", 1, 5, 2)
            impact = st.slider("Impact", 1, 5, 2)
            owner = st.text_input("Risk owner")
            submit = st.form_submit_button("Save Finding")

            if submit:
                if not title.strip() or not owner.strip():
                    st.error("Finding title and owner are required.")
                else:
                    score = likelihood * impact
                    execute("""
                        INSERT INTO findings
                        (title, control_id, asset_id, evidence_id,
                         likelihood, impact, risk_score, owner, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Open')
                    """, (
                        title.strip(), control_options[control],
                        asset_options[asset], evidence_options[evidence_file],
                        likelihood, impact, score, owner.strip()
                    ))
                    st.success(f"Finding saved. Risk score: {score}/25")
    else:
        st.warning("Add controls, assets, and evidence before registering a finding.")

    st.divider()
    st.subheader("Risk Register")

    findings = query("""
        SELECT findings.id, findings.title, controls.control_code,
               assets.name AS asset, evidence.filename,
               findings.likelihood, findings.impact, findings.risk_score,
               findings.owner, findings.status
        FROM findings
        LEFT JOIN controls ON findings.control_id = controls.id
        LEFT JOIN assets ON findings.asset_id = assets.id
        LEFT JOIN evidence ON findings.evidence_id = evidence.id
        ORDER BY findings.risk_score DESC
    """)

    if not findings.empty:
        def risk_level(score):
            if score >= 20:
                return "Critical"
            if score >= 12:
                return "High"
            if score >= 6:
                return "Medium"
            return "Low"

        findings["Risk Level"] = findings["risk_score"].apply(risk_level)
        st.dataframe(findings, use_container_width=True)

        st.subheader("Finding Details")
        finding_choices = {
            f"#{row.id} - {row.title}": int(row.id)
            for row in findings.itertuples()
        }
        selected_finding_label = st.selectbox(
            "Select a finding to view its details",
            list(finding_choices.keys()),
            key="finding_detail_select"
        )
        selected_finding_id = finding_choices[selected_finding_label]
        selected_finding = query("""
            SELECT findings.id, findings.title,
                   controls.control_code, controls.title AS control_title,
                   assets.name AS asset, evidence.filename AS evidence,
                   findings.likelihood, findings.impact, findings.risk_score,
                   findings.owner, findings.status
            FROM findings
            LEFT JOIN controls ON findings.control_id = controls.id
            LEFT JOIN assets ON findings.asset_id = assets.id
            LEFT JOIN evidence ON findings.evidence_id = evidence.id
            WHERE findings.id = ?
        """, (selected_finding_id,))

        if not selected_finding.empty:
            detail = selected_finding.iloc[0]
            st.write(f"**Finding:** {detail['title']}")
            st.write(f"**Control:** {detail['control_code']} - {detail['control_title']}")
            st.write(f"**Affected asset:** {detail['asset']}")
            st.write(f"**Supporting evidence:** {detail['evidence']}")
            st.write(
                f"**Risk:** Likelihood {detail['likelihood']} × "
                f"Impact {detail['impact']} = {detail['risk_score']}/25"
            )
            st.write(f"**Risk owner:** {detail['owner']}")
            st.write(f"**Status:** {detail['status']}")
    else:
        st.info("No findings have been registered.")

elif page == "Monitoring & Incidents":
    st.header("Monitoring & Incident Management")

    st.subheader("Create Security Incident")

    assets = query("SELECT id, name FROM assets")
    evidence = query("SELECT id, filename FROM evidence")

    if not assets.empty and not evidence.empty:
        asset_options = {r.name: r.id for r in assets.itertuples()}
        evidence_options = {r.filename: r.id for r in evidence.itertuples()}

        with st.form("incident_form"):
            incident_code = st.text_input("Incident ID", "IR-002")
            title = st.text_input("Incident title")
            severity = st.selectbox(
                "Severity", ["Low", "Medium", "High", "Critical"]
            )
            status = st.selectbox(
                "Status", ["Open", "Investigating", "Contained", "Resolved"]
            )
            asset = st.selectbox("Affected asset", list(asset_options))
            evidence_file = st.selectbox(
                "Event evidence", list(evidence_options)
            )
            description = st.text_area("Incident description")
            submit = st.form_submit_button("Create Incident")

            if submit:
                if not incident_code.strip() or not title.strip():
                    st.error("Incident ID and title are required.")
                else:
                    execute("""
                        INSERT INTO incidents
                        (incident_code, title, severity, status,
                         evidence_id, description, asset_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        incident_code.strip(), title.strip(), severity,
                        status, evidence_options[evidence_file],
                        description.strip(), asset_options[asset]
                    ))
                    st.success("Incident created successfully.")

    else:
        st.warning("Add an asset and import event evidence first.")

    st.divider()
    st.subheader("Incident Register")

    incidents = query("""
        SELECT incidents.id, incidents.incident_code,
               incidents.title, incidents.severity,
               incidents.status, assets.name AS affected_asset,
               evidence.filename AS event_evidence,
               incidents.description
        FROM incidents
        LEFT JOIN assets ON incidents.asset_id = assets.id
        LEFT JOIN evidence ON incidents.evidence_id = evidence.id
        ORDER BY incidents.id DESC
    """)

    st.dataframe(incidents, use_container_width=True)

    st.divider()
    st.subheader("Incident Timeline")

    if not incidents.empty:
        incident_options = {
            f"{r.incident_code} - {r.title}": r.id
            for r in incidents.itertuples()
        }

        selected = st.selectbox(
            "Select incident", list(incident_options)
        )
        incident_id = incident_options[selected]

        with st.form("timeline_form"):
            action = st.text_area("Analyst action / timeline event")
            save_event = st.form_submit_button("Add Timeline Event")

            if save_event:
                if action.strip():
                    execute("""
                        INSERT INTO incident_timeline
                        (incident_id, event_time, action)
                        VALUES (?, ?, ?)
                    """, (
                        incident_id,
                        datetime.now().isoformat(timespec="seconds"),
                        action.strip()
                    ))
                    st.success("Timeline event saved.")
                else:
                    st.error("Enter a timeline event.")

        timeline = query("""
            SELECT event_time, action
            FROM incident_timeline
            WHERE incident_id = ?
            ORDER BY id
        """, (incident_id,))

        st.dataframe(timeline, use_container_width=True)
    else:
        st.info("No incidents recorded yet.")


elif page == "Remediation & Retesting":
    st.header("Corrective Actions & Retesting")

    findings = query("""
        SELECT id, title, status, owner, risk_score
        FROM findings
        ORDER BY id DESC
    """)

    if not findings.empty:
        finding_options = {
            f"#{r.id} - {r.title} ({r.status})": r.id
            for r in findings.itertuples()
        }

        st.subheader("1. Register Corrective Action")

        with st.form("corrective_action_form"):
            selected = st.selectbox(
                "Related finding", list(finding_options)
            )
            description = st.text_area("Corrective action plan")
            action_status = st.selectbox(
                "Action status",
                ["Planned", "In Progress", "Completed"]
            )
            save = st.form_submit_button("Save Corrective Action")

            if save:
                if description.strip():
                    execute("""
                        INSERT INTO corrective_actions
                        (finding_id, action_description, status)
                        VALUES (?, ?, ?)
                    """, (
                        finding_options[selected],
                        description.strip(),
                        action_status
                    ))
                    st.success("Corrective action saved.")
                else:
                    st.error("Enter a corrective action.")

        st.divider()
        st.subheader("2. Record Retest")

        evidence = query("SELECT id, filename FROM evidence")

        if not evidence.empty:
            evidence_options = {
                r.filename: r.id for r in evidence.itertuples()
            }

            with st.form("retest_form"):
                selected_finding = st.selectbox(
                    "Finding to retest",
                    list(finding_options),
                    key="retest_finding"
                )
                result = st.selectbox("Retest result", ["PASS", "FAIL"])
                selected_evidence = st.selectbox(
                    "Retest evidence", list(evidence_options)
                )
                notes = st.text_area("Retest notes")
                submit = st.form_submit_button("Save Retest Result")

                if submit:
                    finding_id = finding_options[selected_finding]
                    evidence_id = evidence_options[selected_evidence]

                    # Require a completed corrective action first
                    completed = query("""
                        SELECT id FROM corrective_actions
                        WHERE finding_id = ? AND status = 'Completed'
                    """, (finding_id,))

                    if completed.empty:
                        st.error(
                            "Complete a corrective action before retesting."
                        )
                    else:
                        execute("""
                            INSERT INTO retests
                            (finding_id, result, evidence_id, retest_date, notes)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            finding_id, result, evidence_id,
                            datetime.now().isoformat(timespec="seconds"),
                            notes.strip()
                        ))

                        if result == "PASS":
                            execute("""
                                UPDATE findings
                                SET status = 'Closed'
                                WHERE id = ?
                            """, (finding_id,))
                            st.success("Retest passed. Finding closed.")
                        else:
                            execute("""
                                UPDATE findings
                                SET status = 'Open'
                                WHERE id = ?
                            """, (finding_id,))
                            st.warning("Retest failed. Finding remains open.")
        else:
            st.warning("Import retest evidence first.")

        st.divider()
        st.subheader("3. Corrective Action History")

        actions = query("""
            SELECT corrective_actions.id,
                   findings.title AS finding,
                   corrective_actions.action_description,
                   corrective_actions.status
            FROM corrective_actions
            JOIN findings
            ON corrective_actions.finding_id = findings.id
            ORDER BY corrective_actions.id DESC
        """)
        st.dataframe(actions, use_container_width=True)

        st.subheader("4. Retest History")

        retests = query("""
            SELECT retests.id, findings.title AS finding,
                   retests.result, evidence.filename AS evidence,
                   retests.retest_date, retests.notes
            FROM retests
            JOIN findings ON retests.finding_id = findings.id
            LEFT JOIN evidence ON retests.evidence_id = evidence.id
            ORDER BY retests.id DESC
        """)
        st.dataframe(retests, use_container_width=True)

    else:
        st.info("Register a finding before creating corrective actions.")


elif page == "Assurance Reports":
    st.header("Organizational Information Assurance Reports")

    assets = query("SELECT * FROM assets")
    controls = query("SELECT * FROM controls")
    findings = query("""
        SELECT findings.id, findings.title,
               controls.control_code, assets.name AS asset,
               findings.likelihood, findings.impact,
               findings.risk_score, findings.owner, findings.status
        FROM findings
        LEFT JOIN controls ON findings.control_id = controls.id
        LEFT JOIN assets ON findings.asset_id = assets.id
        ORDER BY findings.risk_score DESC
    """)
    assessments = query("""
        SELECT assessments.id, controls.control_code,
               controls.title AS control_title,
               evidence.filename AS evidence,
               assessments.result, assessments.assessment_date,
               assessments.notes
        FROM assessments
        LEFT JOIN controls ON assessments.control_id = controls.id
        LEFT JOIN evidence ON assessments.evidence_id = evidence.id
        ORDER BY assessments.id DESC
    """)
    incidents = query("SELECT * FROM incidents")

    passed = 0
    failed = 0
    not_assessed = 0

    if not assessments.empty:
        passed = int((assessments["result"] == "PASS").sum())
        failed = int((assessments["result"] == "FAIL").sum())
        not_assessed = int(
            (assessments["result"] == "NOT ASSESSED").sum()
        )

    st.subheader("Management Summary")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Assets", len(assets))
    col2.metric("Controls", len(controls))
    col3.metric("Open Findings", (
        int((findings["status"] == "Open").sum())
        if not findings.empty else 0
    ))
    col4.metric("Incidents", len(incidents))

    st.write("### Assessment Overview")
    st.write(f"- Passed assessments: {passed}")
    st.write(f"- Failed assessments: {failed}")
    st.write(f"- Not assessed: {not_assessed}")

    if not findings.empty:
        st.write("### Risk Register")
        st.dataframe(findings, use_container_width=True)

    st.divider()
    st.subheader("Technical Assessment History")
    st.dataframe(assessments, use_container_width=True)

    retests = query("""
        SELECT
            retests.id,
            findings.title AS finding,
            retests.result,
            evidence.filename AS evidence,
            retests.retest_date,
            retests.notes,
            findings.status AS finding_status,
            COALESCE((
                SELECT status FROM corrective_actions
                WHERE finding_id = findings.id
                ORDER BY id DESC LIMIT 1
            ), 'Not recorded') AS corrective_action_status
        FROM retests
        LEFT JOIN findings ON retests.finding_id = findings.id
        LEFT JOIN evidence ON retests.evidence_id = evidence.id
        ORDER BY retests.id DESC
    """)

    st.subheader("Retest History")
    st.dataframe(retests, use_container_width=True)

    st.divider()
    st.subheader("Download Reports")

    report_text = [
        "CYBR201 - Organizational Information Assurance Report",
        "Generated: " + datetime.now().strftime("%Y-%m-%d %H:%M"),
        "",
        "MANAGEMENT SUMMARY",
        f"Total assets: {len(assets)}",
        f"Total controls: {len(controls)}",
        f"Total findings: {len(findings)}",
        f"Open findings: {int((findings['status'] == 'Open').sum()) if not findings.empty else 0}",
        f"Total incidents: {len(incidents)}",
        f"Passed assessments: {passed}",
        f"Failed assessments: {failed}",
        f"Not assessed: {not_assessed}",
        "",
        "FINDINGS AND RISKS"
    ]

    if findings.empty:
        report_text.append("No findings recorded.")
    else:
        for r in findings.itertuples():
            report_text.append(
                f"Finding #{r.id}: {r.title} | "
                f"Control: {r.control_code} | Asset: {r.asset} | "
                f"Risk: {r.risk_score}/25 | Owner: {r.owner} | "
                f"Status: {r.status}"
            )

    report_text.extend(["", "ASSESSMENT HISTORY"])

    if assessments.empty:
        report_text.append("No assessments recorded.")
    else:
        for r in assessments.itertuples():
            report_text.append(
                f"{r.control_code} - {r.control_title} | "
                f"Evidence: {r.evidence} | Result: {r.result} | "
                f"Date: {r.assessment_date}"
            )

    report_text.extend(["", "RETEST HISTORY"])

    if retests.empty:
        report_text.append("No retests recorded.")
    else:
        for r in retests.itertuples():
            report_text.append(
                f"Finding: {r.finding} | "
                f"Corrective Action: {r.corrective_action_status} | "
                f"Retest Result: {r.result} | "
                f"Evidence: {r.evidence} | "
                f"Finding Status: {r.finding_status} | "
                f"Date: {r.retest_date}"
            )
            report_text.append(f"Retest Notes: {r.notes}")

    report_content = "\n".join(report_text)

    st.download_button(
        "Download Management & Technical Report (TXT)",
        data=report_content,
        file_name="CYBR201_Assurance_Report.txt",
        mime="text/plain"
    )

    if not findings.empty:
        st.download_button(
            "Download Risk Register (CSV)",
            data=findings.to_csv(index=False),
            file_name="CYBR201_Risk_Register.csv",
            mime="text/csv"
        )

    if not assessments.empty:
        st.download_button(
            "Download Assessment History (CSV)",
            data=assessments.to_csv(index=False),
            file_name="CYBR201_Assessment_History.csv",
            mime="text/csv"
        )

    if not retests.empty:
        st.download_button(
            "Download Retest History (CSV)",
            data=retests.to_csv(index=False),
            file_name="CYBR201_Retest_History.csv",
            mime="text/csv"
        )

    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from io import BytesIO

    pdf_buffer = BytesIO()
    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()
    story = []

    for line in report_text:
        safe_line = (
            line.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
        )
        if line in [
            "MANAGEMENT SUMMARY",
            "FINDINGS AND RISKS",
            "ASSESSMENT HISTORY",
            "RETEST HISTORY"
        ]:
            story.append(Paragraph(safe_line, styles["Heading2"]))
        elif line == "":
            story.append(Spacer(1, 0.12 * inch))
        else:
            story.append(Paragraph(safe_line, styles["BodyText"]))

    document.build(story)
    pdf_buffer.seek(0)

    st.download_button(
        "Download Assurance Report (PDF)",
        data=pdf_buffer.getvalue(),
        file_name="CYBR201_Assurance_Report.pdf",
        mime="application/pdf"
    )

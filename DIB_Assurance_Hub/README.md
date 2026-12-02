# DIB Assurance Hub

**Organizational Information Assurance & Governance Platform**  
**Design Identity:** The Modern Financial Intelligence Workspace (`#F6F5F0` Warm Ivory · `#183B35` Deep Forest Green · `#C6AD78` Soft Champagne · `#A8B7A0` Muted Sage)  
**Academic Case Study:** Dubai Islamic Bank (DIB) – Money Transfers Service (`CYBR201`)

> **Academic Simulation Disclaimer:** This project is a simulated university Information Assurance case study. No real Dubai Islamic Bank systems, customer records, or confidential banking data are accessed or stored. Presence of documented policies or controls alone does not establish full compliance without verified assessment evidence and remediation closure.

---

## Project Structure

```text
DIB_Assurance_Hub/
├── .streamlit/
│   └── config.toml            # Light financial workspace theme configuration
├── app.py                     # Main Streamlit enterprise application (18+ modules + Record Management)
├── auth.py                    # Password hashing, RBAC enforcement, registration & mandatory policy gate
├── governance.py              # Policy/Control centers, preview, approval workflow, versioning & audit queries
├── assurance.py               # Assets, Risks, Evidence SHA-256, Automated Checks, Alerts, Incidents, PDF/CSV reports
├── db.py                      # Portable SQLite path resolution, foreign-key connections, atomic transactions
├── migrate_db.py              # Safe schema inspection & idempotent v2 migration engine with timestamped backups
├── ui_theme.py                # The Modern Financial Intelligence Workspace styling & light Plotly chart helper
├── requirements.txt           # Python dependencies
├── README.md                  # Setup, migration, GitHub & Streamlit Community Cloud guide
├── data/
│   └── cybr201.db             # Place your existing CYBR201 SQLite database here before running
├── backups/                   # Automatic timestamped pre-migration & manual .db backups
└── tests/
    └── test_assurance_hub.py  # Automated end-to-end verification suite
```

---

## Safe Database Migration (`2026.11.dib_assurance_hub_v2`)

1. Copy your existing `cybr201.db` into `DIB_Assurance_Hub/data/cybr201.db`.
2. Run the standalone migration script (or launch `streamlit run app.py`, which executes it safely once per session):

```bash
python3 migrate_db.py
```

What `migrate_db.py` guarantees:
- Creates a timestamped `.db` backup in `backups/` prior to altering schema.
- Inspects `sqlite_master` and `PRAGMA table_info(...)` on every existing table.
- **Never** drops tables, deletes rows, resets IDs, invents historical dates, or overwrites existing evidence, assessments, findings, incidents, assets, policies, controls, actions, or retests.
- Adds the dedicated `risks` table, missing lifecycle/review date columns (`last_review_date`, `next_review_date`, `expiry_date`, `implementation_date`, `next_testing_date`, `review_due_date`, `updated_at`, etc.), and `module`, `record_id`, `previous_value`, `new_value` columns on `audit_logs`.
- Safe and idempotent across repeated executions.

---

## Running Locally

```bash
cd DIB_Assurance_Hub
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 migrate_db.py
streamlit run app.py
```

### First-Run Administrator Setup
No passwords or secrets are hardcoded in the source code. On first launch with a migrated database without an Administrator, the platform opens an **Initial Administrator Setup** screen. Once an active Administrator exists, that screen locks permanently.

---

## Automated Testing

```bash
python3 -m unittest discover -s tests -v
```

---

## Publishing to GitHub & Streamlit Community Cloud

### 1. Push to GitHub
```bash
git init
git add DIB_Assurance_Hub/
git commit -m "DIB Assurance Hub — Modern Financial Intelligence Workspace"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

### 2. Deploy on Streamlit Community Cloud
1. Open [share.streamlit.io](https://share.streamlit.io) and click **New app**.
2. Select your GitHub repository and branch (`main`).
3. Set **Main file path** to `DIB_Assurance_Hub/app.py` (or `app.py` if `DIB_Assurance_Hub` is the repository root).
4. Ensure `requirements.txt` and `.streamlit/config.toml` are in place.
5. Click **Deploy**.

### Important Storage & Persistence Note for Streamlit Cloud
Streamlit Community Cloud containers use an **ephemeral local filesystem**. Writes to `data/cybr201.db` persist during the active container lifecycle but reset when the container restarts or redeploys. Use **User & Governance Admin → Database Migration & Backups → Download Current SQLite Database (.db)** regularly before ending a session or redeploying.

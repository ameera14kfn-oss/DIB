"""
Authentication, secure password hashing, RBAC enforcement, user registration,
and mandatory policy acknowledgment enforcement for DIB Assurance Hub.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from db import execute_sql, query_all, query_one, transaction, utc_now_iso

try:
    import bcrypt  # type: ignore
    HAS_BCRYPT = True
except ImportError:
    HAS_BCRYPT = False


# -------------------------------------------------------------------
# Audit Logging (centralized, immutable for ordinary users)
# -------------------------------------------------------------------
def _serialize_audit_val(val: Any) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, str):
        return val
    try:
        return json.dumps(val, default=str)
    except Exception:
        return str(val)


def record_audit_event(
    action: str,
    entity_type: str,
    entity_id: Optional[Any],
    change_summary: str,
    status: str = "Success",
    actor: Optional[dict[str, Any]] = None,
    username_override: Optional[str] = None,
    conn=None,
    db_path: Optional[str] = None,
    module: str = "",
    record_id: Optional[Any] = None,
    previous_value: Optional[Any] = None,
    new_value: Optional[Any] = None,
) -> str:
    """Write a centralized immutable audit log entry with optional before/after diffs."""
    event_uuid = str(uuid.uuid4())
    user_id = actor.get("id") if actor else None
    username = (
        actor.get("username")
        if actor and actor.get("username")
        else (username_override or "anonymous")
    )
    user_role = actor.get("role_name", "") if actor else ""
    ts = utc_now_iso()
    eff_module = (module or entity_type or "").strip()
    eff_rec_id = str(record_id if record_id is not None else (entity_id if entity_id is not None else "")) or None

    params = (
        event_uuid,
        user_id,
        username,
        user_role,
        action,
        entity_type,
        str(entity_id) if entity_id is not None else None,
        eff_module,
        eff_rec_id,
        _serialize_audit_val(previous_value),
        _serialize_audit_val(new_value),
        ts,
        change_summary,
        status,
    )
    sql = """
        INSERT INTO audit_logs
        (event_uuid, user_id, username, user_role, action, entity_type, entity_id,
         module, record_id, previous_value, new_value, timestamp, change_summary, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    if conn is not None:
        conn.execute(sql, params)
    else:
        execute_sql(sql, params, db_path=db_path)
    return event_uuid


# -------------------------------------------------------------------
# Password Hashing & Validation
# -------------------------------------------------------------------
def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate enterprise password complexity requirements."""
    if not password or len(password) < 10:
        return False, "Password must be at least 10 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one digit."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must include at least one special character."
    return True, ""


def hash_password(password: str) -> str:
    """Hash a password using bcrypt (preferred) or PBKDF2-HMAC-SHA256."""
    if HAS_BCRYPT:
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))
        return "bcrypt$" + hashed.decode("utf-8")
    salt = secrets.token_hex(16)
    iterations = 310_000
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt or PBKDF2 hash."""
    if not password or not stored_hash:
        return False
    if stored_hash.startswith("bcrypt$") and HAS_BCRYPT:
        raw_hash = stored_hash.split("bcrypt$", 1)[1].encode("utf-8")
        try:
            return bcrypt.checkpw(password.encode("utf-8"), raw_hash)
        except Exception:
            return False
    if stored_hash.startswith("pbkdf2_sha256$"):
        parts = stored_hash.split("$")
        if len(parts) != 4:
            return False
        _, iter_str, salt, expected_hex = parts
        try:
            iterations = int(iter_str)
        except ValueError:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    return False


# -------------------------------------------------------------------
# RBAC Permission Checking (Backend Enforced)
# -------------------------------------------------------------------
def get_user_by_id(user_id: int, db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    row = query_one(
        """
        SELECT u.*, r.role_name, r.permissions_json, d.name AS department_name
        FROM users u
        JOIN user_roles r ON u.role_id = r.id
        LEFT JOIN departments d ON u.department_id = d.id
        WHERE u.id = ?
        """,
        (user_id,),
        db_path=db_path,
    )
    if row:
        row["permissions"] = json.loads(row.get("permissions_json") or "[]")
    return row


def get_user_by_username(username: str, db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    row = query_one(
        """
        SELECT u.*, r.role_name, r.permissions_json, d.name AS department_name
        FROM users u
        JOIN user_roles r ON u.role_id = r.id
        LEFT JOIN departments d ON u.department_id = d.id
        WHERE LOWER(TRIM(u.username)) = LOWER(TRIM(?))
        """,
        (username,),
        db_path=db_path,
    )
    if row:
        row["permissions"] = json.loads(row.get("permissions_json") or "[]")
    return row


def has_permission(actor: Optional[dict[str, Any]], permission: str) -> bool:
    if not actor or not actor.get("id"):
        return False
    if int(actor.get("is_active") or 0) != 1:
        return False
    if actor.get("registration_status") != "Active":
        return False
    perms = actor.get("permissions")
    if perms is None and actor.get("permissions_json"):
        perms = json.loads(actor["permissions_json"])
    return permission in (perms or [])


def require_permission(
    actor: Optional[dict[str, Any]],
    permission: str,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Re-verify the actor directly against SQLite and enforce RBAC permission
    before executing any sensitive backend operation.
    """
    if not actor or not actor.get("id"):
        raise PermissionError("Authentication is required to perform this action.")
    fresh_user = get_user_by_id(int(actor["id"]), db_path=db_path)
    if not fresh_user:
        raise PermissionError("User account no longer exists.")
    if int(fresh_user["is_active"]) != 1 or fresh_user["registration_status"] != "Active":
        raise PermissionError("Account is not active or pending mandatory policy acknowledgment.")
    if permission not in fresh_user["permissions"]:
        record_audit_event(
            action="UNAUTHORIZED_ACCESS_ATTEMPT",
            entity_type="Authorization",
            entity_id=permission,
            change_summary=f"Role '{fresh_user['role_name']}' attempted forbidden operation '{permission}'.",
            status="Denied",
            actor=fresh_user,
            db_path=db_path,
        )
        raise PermissionError(
            f"Access denied: role '{fresh_user['role_name']}' does not have permission '{permission}'."
        )
    return fresh_user


def has_any_admin(db_path: Optional[str] = None) -> bool:
    row = query_one(
        """
        SELECT COUNT(*) AS cnt
        FROM users u
        JOIN user_roles r ON u.role_id = r.id
        WHERE r.role_name = 'Administrator' AND u.is_active = 1
        """,
        db_path=db_path,
    )
    return bool(row and int(row["cnt"]) > 0)


# -------------------------------------------------------------------
# First-Run Initial Administrator Bootstrap
# -------------------------------------------------------------------
def bootstrap_initial_admin(
    username: str,
    email: str,
    full_name: str,
    password: str,
    department_id: Optional[int] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    One-time bootstrap creating the first active Administrator account when none exists.
    Locks permanently once an active Administrator exists.
    """
    if has_any_admin(db_path=db_path):
        raise PermissionError("Initial Administrator has already been configured.")

    clean_user = username.strip()
    clean_email = email.strip().lower()
    clean_name = full_name.strip()
    if not clean_user or not clean_email or not clean_name:
        raise ValueError("Username, email, and full name are required.")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean_email):
        raise ValueError("Enter a valid email address.")

    ok, msg = validate_password_strength(password)
    if not ok:
        raise ValueError(msg)

    pw_hash = hash_password(password)
    now = utc_now_iso()

    with transaction(db_path) as conn:
        role = conn.execute(
            "SELECT id FROM user_roles WHERE role_name = 'Administrator'"
        ).fetchone()
        if not role:
            raise RuntimeError("Administrator role missing; run database migration first.")
        cur = conn.execute(
            """
            INSERT INTO users
            (username, email, full_name, department_id, job_title, password_hash, role_id,
             is_active, registration_status, policies_acknowledged, registration_date,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, 'System Administrator', ?, ?, 1, 'Active', 1, ?, ?, ?)
            """,
            (clean_user, clean_email, clean_name, department_id, pw_hash, role["id"], now, now, now),
        )
        new_id = cur.lastrowid
        record_audit_event(
            action="INITIAL_ADMIN_BOOTSTRAP",
            entity_type="User",
            entity_id=new_id,
            change_summary=f"Created initial Administrator account '{clean_user}'.",
            status="Success",
            username_override=clean_user,
            conn=conn,
        )
    user = get_user_by_id(new_id, db_path=db_path)
    assert user is not None
    return user


def ensure_workspace_user(db_path: Optional[str] = None) -> dict[str, Any]:
    """
    Return the primary active workspace Administrator (or first active user),
    automatically provisioning a non-interactive workspace Administrator if
    no active user exists yet—enabling direct workspace entry with no login screen.
    """
    existing = query_one(
        """
        SELECT u.id
        FROM users u
        JOIN user_roles r ON u.role_id = r.id
        WHERE u.is_active = 1 AND u.registration_status = 'Active'
        ORDER BY CASE WHEN r.role_name = 'Administrator' THEN 0 ELSE 1 END, u.id ASC
        LIMIT 1
        """,
        db_path=db_path,
    )
    if existing:
        user = get_user_by_id(int(existing["id"]), db_path=db_path)
        if user:
            return user

    now = utc_now_iso()
    random_secret = secrets.token_urlsafe(24) + "!Aa1"
    pw_hash = hash_password(random_secret)

    with transaction(db_path) as conn:
        role = conn.execute(
            "SELECT id FROM user_roles WHERE role_name = 'Administrator'"
        ).fetchone()
        if not role:
            raise RuntimeError("Administrator role missing; run database migration first.")
        dept = conn.execute("SELECT id FROM departments ORDER BY id ASC LIMIT 1").fetchone()
        dept_id = int(dept["id"]) if dept else None

        # Avoid username/email collision if an inactive admin row already exists
        candidate_user = "admin"
        candidate_email = "admin@dib-sim.local"
        dup = conn.execute(
            "SELECT id FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
            (candidate_user, candidate_email),
        ).fetchone()
        if dup:
            suffix = secrets.token_hex(3)
            candidate_user = f"admin_{suffix}"
            candidate_email = f"admin_{suffix}@dib-sim.local"

        cur = conn.execute(
            """
            INSERT INTO users
            (username, email, full_name, department_id, job_title, password_hash, role_id,
             is_active, registration_status, policies_acknowledged, registration_date,
             last_login_date, created_at, updated_at)
            VALUES (?, ?, 'Workspace Admin', ?, 'Administrator', ?, ?, 1, 'Active', 1, ?, ?, ?, ?)
            """,
            (candidate_user, candidate_email, dept_id, pw_hash, role["id"], now, now, now, now),
        )
        new_id = cur.lastrowid
        record_audit_event(
            action="WORKSPACE_SESSION_INITIALIZED",
            entity_type="User",
            entity_id=new_id,
            change_summary=f"Initialized direct workspace session as '{candidate_user}' (Administrator).",
            status="Success",
            username_override=candidate_user,
            conn=conn,
        )

    user = get_user_by_id(int(new_id), db_path=db_path)
    assert user is not None
    return user


# -------------------------------------------------------------------
# Mandatory Policy Acknowledgment & Employee Registration Gate
# -------------------------------------------------------------------
def get_mandatory_policies(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Return all active mandatory policies (Published or Approved) that require acknowledgment."""
    return query_all(
        """
        SELECT *
        FROM policies
        WHERE mandatory_acknowledgment = 1
          AND status IN ('Published', 'Approved')
        ORDER BY id ASC
        """,
        db_path=db_path,
    )


def get_pending_mandatory_policies(user_id: int, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """
    Return mandatory policies whose CURRENT version has not yet been acknowledged
    by the specified user_id.
    """
    return query_all(
        """
        SELECT p.*
        FROM policies p
        WHERE p.mandatory_acknowledgment = 1
          AND p.status IN ('Published', 'Approved')
          AND NOT EXISTS (
              SELECT 1
              FROM policy_acknowledgments pa
              WHERE pa.user_id = ?
                AND pa.policy_id = p.id
                AND pa.policy_version = COALESCE(p.version_number, '1.0')
                AND pa.acknowledgment_status = 'Acknowledged'
          )
        ORDER BY p.id ASC
        """,
        (user_id,),
        db_path=db_path,
    )


def register_employee_pending_policies(
    username: str,
    email: str,
    full_name: str,
    password: str,
    department_id: Optional[int] = None,
    job_title: str = "Employee",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Step 1 of Employee Registration:
    Creates the user in 'Pending Policy Acknowledgment' status (is_active = 0).
    Account CANNOT be activated until all mandatory policies are acknowledged.
    """
    clean_user = username.strip()
    clean_email = email.strip().lower()
    clean_name = full_name.strip()
    if not clean_user or len(clean_user) < 3:
        raise ValueError("Username must be at least 3 characters.")
    if not re.match(r"^[A-Za-z0-9_.-]+$", clean_user):
        raise ValueError("Username may contain only letters, numbers, dots, underscores, and hyphens.")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean_email):
        raise ValueError("Enter a valid email address.")
    if not clean_name:
        raise ValueError("Full name is required.")

    ok, msg = validate_password_strength(password)
    if not ok:
        raise ValueError(msg)

    existing = query_one(
        "SELECT id FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
        (clean_user, clean_email),
        db_path=db_path,
    )
    if existing:
        raise ValueError("An account with that username or email already exists.")

    pw_hash = hash_password(password)
    now = utc_now_iso()

    with transaction(db_path) as conn:
        role = conn.execute("SELECT id FROM user_roles WHERE role_name = 'Employee'").fetchone()
        if not role:
            raise RuntimeError("Employee role is missing; run database migration.")
        cur = conn.execute(
            """
            INSERT INTO users
            (username, email, full_name, department_id, job_title, password_hash, role_id,
             is_active, registration_status, policies_acknowledged, registration_date,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'Pending Policy Acknowledgment', 0, ?, ?, ?)
            """,
            (clean_user, clean_email, clean_name, department_id, job_title.strip(), pw_hash, role["id"], now, now, now),
        )
        new_id = cur.lastrowid
        record_audit_event(
            action="USER_REGISTRATION_INITIATED",
            entity_type="User",
            entity_id=new_id,
            change_summary=f"Employee '{clean_user}' submitted registration; awaiting mandatory policy acknowledgment.",
            status="Pending",
            username_override=clean_user,
            conn=conn,
        )

    user = get_user_by_id(new_id, db_path=db_path)
    assert user is not None
    return user


def acknowledge_policy(
    user_id: int,
    policy_id: int,
    context: str = "Registration",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Record an explicit, timestamped policy acknowledgment for (user_id, policy_id, current_version).
    If all mandatory policies are now acknowledged AND user is in 'Pending Policy Acknowledgment',
    atomically activates the account and completes registration.
    """
    user = get_user_by_id(user_id, db_path=db_path)
    if not user:
        raise ValueError("User record not found.")

    policy = query_one("SELECT * FROM policies WHERE id = ?", (policy_id,), db_path=db_path)
    if not policy:
        raise ValueError("Policy record not found.")
    if policy["status"] not in ("Published", "Approved"):
        raise ValueError("Only Approved or Published policies can be acknowledged.")

    version = policy.get("version_number") or "1.0"
    now = utc_now_iso()

    with transaction(db_path) as conn:
        conn.execute(
            """
            INSERT INTO policy_acknowledgments
            (user_id, policy_id, policy_version, acknowledgment_status, acknowledged_at, acknowledgment_context)
            VALUES (?, ?, ?, 'Acknowledged', ?, ?)
            ON CONFLICT(user_id, policy_id, policy_version) DO UPDATE SET
                acknowledgment_status = 'Acknowledged',
                acknowledged_at = excluded.acknowledged_at
            """,
            (user_id, policy_id, version, now, context),
        )
        record_audit_event(
            action="POLICY_ACKNOWLEDGED",
            entity_type="Policy",
            entity_id=policy_id,
            change_summary=(
                f"User '{user['username']}' formally acknowledged policy "
                f"'{policy['title']}' v{version} ({context})."
            ),
            status="Success",
            actor=user,
            conn=conn,
        )

    # Check if any mandatory policy version remains unacknowledged
    remaining = get_pending_mandatory_policies(user_id, db_path=db_path)
    completed_registration = False
    if len(remaining) == 0:
        with transaction(db_path) as conn:
            if user["registration_status"] == "Pending Policy Acknowledgment":
                conn.execute(
                    """
                    UPDATE users
                    SET is_active = 1,
                        registration_status = 'Active',
                        policies_acknowledged = 1,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (now, user_id),
                )
                record_audit_event(
                    action="USER_REGISTRATION_COMPLETED",
                    entity_type="User",
                    entity_id=user_id,
                    change_summary=(
                        f"Employee '{user['username']}' acknowledged all mandatory policies; "
                        f"account activated."
                    ),
                    status="Success",
                    actor=user,
                    conn=conn,
                )
                completed_registration = True
            else:
                conn.execute(
                    "UPDATE users SET policies_acknowledged = 1, updated_at = ? WHERE id = ?",
                    (now, user_id),
                )

    return {
        "acknowledged_policy_id": policy_id,
        "policy_version": version,
        "remaining_mandatory_count": len(remaining),
        "registration_completed": completed_registration,
        "user": get_user_by_id(user_id, db_path=db_path),
    }


def get_user_acknowledgments(user_id: int, db_path: Optional[str] = None) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT pa.id, pa.policy_id, p.policy_code, p.title AS policy_title,
               pa.policy_version, p.version_number AS current_version,
               pa.acknowledgment_status, pa.acknowledged_at, pa.acknowledgment_context
        FROM policy_acknowledgments pa
        JOIN policies p ON pa.policy_id = p.id
        WHERE pa.user_id = ?
        ORDER BY pa.acknowledged_at DESC
        """,
        (user_id,),
        db_path=db_path,
    )


# -------------------------------------------------------------------
# Login / Logout & Account Lockout Protection
# -------------------------------------------------------------------
def authenticate_user(
    username: str,
    password: str,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """
    Authenticate user credentials safely.
    Returns dict with keys: ok, status, message, user, pending_policies.
    status in {'authenticated', 'pending_policies', 'inactive', 'locked', 'invalid'}.
    """
    clean_user = (username or "").strip()
    if not clean_user or not password:
        record_audit_event(
            action="LOGIN_FAILED",
            entity_type="Session",
            entity_id=clean_user or "empty",
            change_summary="Login attempt with missing username or password.",
            status="Failed",
            username_override=clean_user or "anonymous",
            db_path=db_path,
        )
        return {"ok": False, "status": "invalid", "message": "Invalid username or password.", "user": None, "pending_policies": []}

    user = get_user_by_username(clean_user, db_path=db_path)
    if not user:
        record_audit_event(
            action="LOGIN_FAILED",
            entity_type="Session",
            entity_id=clean_user,
            change_summary=f"Failed login attempt for unknown username '{clean_user}'.",
            status="Failed",
            username_override=clean_user,
            db_path=db_path,
        )
        return {"ok": False, "status": "invalid", "message": "Invalid username or password.", "user": None, "pending_policies": []}

    now_dt = datetime.now()
    if user.get("locked_until"):
        try:
            lock_dt = datetime.fromisoformat(user["locked_until"])
            if now_dt < lock_dt:
                record_audit_event(
                    action="LOGIN_BLOCKED_LOCKED",
                    entity_type="User",
                    entity_id=user["id"],
                    change_summary=f"Blocked login attempt while account '{clean_user}' is temporarily locked.",
                    status="Denied",
                    actor=user,
                    db_path=db_path,
                )
                return {
                    "ok": False,
                    "status": "locked",
                    "message": f"Account temporarily locked due to repeated failed attempts until {user['locked_until']}.",
                    "user": None,
                    "pending_policies": [],
                }
        except ValueError:
            pass

    if not verify_password(password, user["password_hash"]):
        max_attempts_row = query_one(
            "SELECT setting_value FROM platform_settings WHERE setting_key = 'max_failed_logins'",
            db_path=db_path,
        )
        lock_mins_row = query_one(
            "SELECT setting_value FROM platform_settings WHERE setting_key = 'lockout_minutes'",
            db_path=db_path,
        )
        max_attempts = int(max_attempts_row["setting_value"]) if max_attempts_row else 5
        lock_mins = int(lock_mins_row["setting_value"]) if lock_mins_row else 15

        attempts = int(user.get("failed_login_attempts") or 0) + 1
        locked_until = (
            (now_dt + timedelta(minutes=lock_mins)).isoformat(timespec="seconds")
            if attempts >= max_attempts
            else None
        )
        with transaction(db_path) as conn:
            conn.execute(
                "UPDATE users SET failed_login_attempts = ?, locked_until = ?, updated_at = ? WHERE id = ?",
                (attempts, locked_until, utc_now_iso(), user["id"]),
            )
            record_audit_event(
                action="LOGIN_FAILED",
                entity_type="User",
                entity_id=user["id"],
                change_summary=f"Invalid password for '{clean_user}' (attempt {attempts}/{max_attempts}).",
                status="Failed",
                actor=user,
                conn=conn,
            )
        return {"ok": False, "status": "invalid", "message": "Invalid username or password.", "user": None, "pending_policies": []}

    # Credentials valid — check account status
    if user["registration_status"] == "Pending Policy Acknowledgment":
        pending = get_pending_mandatory_policies(user["id"], db_path=db_path)
        return {
            "ok": False,
            "status": "pending_policies",
            "message": "Mandatory policy acknowledgment must be completed before your account is activated.",
            "user": user,
            "pending_policies": pending,
        }

    if int(user["is_active"]) != 1 or user["registration_status"] != "Active":
        record_audit_event(
            action="LOGIN_DENIED_INACTIVE",
            entity_type="User",
            entity_id=user["id"],
            change_summary=f"Login denied for deactivated/suspended user '{clean_user}'.",
            status="Denied",
            actor=user,
            db_path=db_path,
        )
        return {
            "ok": False,
            "status": "inactive",
            "message": f"Account status is '{user['registration_status']}'. Contact an Administrator.",
            "user": None,
            "pending_policies": [],
        }

    # Check if a published mandatory policy was updated to a new version since user last acknowledged
    pending = get_pending_mandatory_policies(user["id"], db_path=db_path)
    now_iso = utc_now_iso()
    with transaction(db_path) as conn:
        conn.execute(
            """
            UPDATE users
            SET failed_login_attempts = 0,
                locked_until = NULL,
                last_login_date = ?,
                policies_acknowledged = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (now_iso, 1 if len(pending) == 0 else 0, now_iso, user["id"]),
        )
        record_audit_event(
            action="LOGIN_SUCCESS",
            entity_type="User",
            entity_id=user["id"],
            change_summary=f"Successful login by '{clean_user}' ({user['role_name']}).",
            status="Success",
            actor=user,
            conn=conn,
        )

    refreshed = get_user_by_id(user["id"], db_path=db_path)
    if pending:
        return {
            "ok": True,
            "status": "pending_policies",
            "message": "Updated mandatory policy requires acknowledgment before continuing.",
            "user": refreshed,
            "pending_policies": pending,
        }

    return {
        "ok": True,
        "status": "authenticated",
        "message": "Login successful.",
        "user": refreshed,
        "pending_policies": [],
    }


def record_logout(actor: Optional[dict[str, Any]], db_path: Optional[str] = None) -> None:
    if actor and actor.get("id"):
        record_audit_event(
            action="LOGOUT",
            entity_type="User",
            entity_id=actor["id"],
            change_summary=f"User '{actor['username']}' logged out.",
            status="Success",
            actor=actor,
            db_path=db_path,
        )


# -------------------------------------------------------------------
# Administrator User & Role Management (Backend Enforced)
# -------------------------------------------------------------------
def list_users(actor: dict[str, Any], db_path: Optional[str] = None) -> list[dict[str, Any]]:
    require_permission(actor, "users.manage", db_path=db_path)
    return query_all(
        """
        SELECT u.id, u.username, u.email, u.full_name, u.job_title,
               d.name AS department, r.role_name, u.is_active,
               u.registration_status, u.policies_acknowledged,
               u.registration_date, u.last_login_date
        FROM users u
        JOIN user_roles r ON u.role_id = r.id
        LEFT JOIN departments d ON u.department_id = d.id
        ORDER BY u.id ASC
        """,
        db_path=db_path,
    )


def admin_create_user(
    actor: dict[str, Any],
    username: str,
    email: str,
    full_name: str,
    password: str,
    role_name: str,
    department_id: Optional[int] = None,
    job_title: str = "",
    activate_immediately: bool = True,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    admin = require_permission(actor, "users.manage", db_path=db_path)

    clean_user = username.strip()
    clean_email = email.strip().lower()
    clean_name = full_name.strip()
    if not clean_user or not clean_email or not clean_name:
        raise ValueError("Username, email, and full name are required.")
    ok, msg = validate_password_strength(password)
    if not ok:
        raise ValueError(msg)

    dup = query_one(
        "SELECT id FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
        (clean_user, clean_email),
        db_path=db_path,
    )
    if dup:
        raise ValueError("Username or email already exists.")

    pw_hash = hash_password(password)
    now = utc_now_iso()
    reg_status = "Active" if activate_immediately else "Pending Policy Acknowledgment"
    is_active = 1 if activate_immediately else 0

    with transaction(db_path) as conn:
        role = conn.execute("SELECT id FROM user_roles WHERE role_name = ?", (role_name,)).fetchone()
        if not role:
            raise ValueError(f"Unknown role: {role_name}")
        cur = conn.execute(
            """
            INSERT INTO users
            (username, email, full_name, department_id, job_title, password_hash, role_id,
             is_active, registration_status, policies_acknowledged, registration_date,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
            """,
            (clean_user, clean_email, clean_name, department_id, job_title.strip(), pw_hash, role["id"], is_active, reg_status, now, now, now),
        )
        new_id = cur.lastrowid
        record_audit_event(
            action="USER_CREATED_BY_ADMIN",
            entity_type="User",
            entity_id=new_id,
            change_summary=f"Administrator '{admin['username']}' created user '{clean_user}' with role '{role_name}'.",
            status="Success",
            actor=admin,
            conn=conn,
        )
    created = get_user_by_id(new_id, db_path=db_path)
    assert created is not None
    return created


def admin_update_user_role_and_status(
    actor: dict[str, Any],
    target_user_id: int,
    new_role_name: str,
    is_active: bool,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    admin = require_permission(actor, "users.manage", db_path=db_path)
    target = get_user_by_id(target_user_id, db_path=db_path)
    if not target:
        raise ValueError("Target user not found.")

    if target["id"] == admin["id"] and not is_active:
        raise ValueError("Administrators cannot deactivate their own active account.")

    # Prevent leaving system without any active Administrator
    if target["role_name"] == "Administrator" and (new_role_name != "Administrator" or not is_active):
        other_admins = query_one(
            """
            SELECT COUNT(*) AS cnt
            FROM users u JOIN user_roles r ON u.role_id = r.id
            WHERE r.role_name = 'Administrator' AND u.is_active = 1 AND u.id != ?
            """,
            (target_user_id,),
            db_path=db_path,
        )
        if not other_admins or int(other_admins["cnt"]) == 0:
            raise ValueError("At least one active Administrator must remain in the platform.")

    now = utc_now_iso()
    reg_status = "Active" if is_active else "Deactivated"
    if is_active and target["registration_status"] == "Pending Policy Acknowledgment" and int(target["policies_acknowledged"]) == 0:
        # Keep pending mandatory policy gate intact unless already acknowledged
        pending = get_pending_mandatory_policies(target_user_id, db_path=db_path)
        if pending:
            raise ValueError(
                "Cannot activate an employee whose mandatory policy acknowledgments are still pending."
            )

    with transaction(db_path) as conn:
        role = conn.execute("SELECT id FROM user_roles WHERE role_name = ?", (new_role_name,)).fetchone()
        if not role:
            raise ValueError(f"Unknown role '{new_role_name}'.")
        conn.execute(
            """
            UPDATE users
            SET role_id = ?, is_active = ?, registration_status = ?, updated_at = ?
            WHERE id = ?
            """,
            (role["id"], 1 if is_active else 0, reg_status, now, target_user_id),
        )
        record_audit_event(
            action="USER_UPDATED",
            entity_type="User",
            entity_id=target_user_id,
            change_summary=(
                f"Updated user '{target['username']}': role {target['role_name']} -> {new_role_name}, "
                f"status -> {reg_status}."
            ),
            status="Success",
            actor=admin,
            conn=conn,
        )
    updated = get_user_by_id(target_user_id, db_path=db_path)
    assert updated is not None
    return updated

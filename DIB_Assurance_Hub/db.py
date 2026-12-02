"""
Database connectivity, safe query helpers, and transaction management
for DIB Assurance Hub.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

try:
    import pandas as pd  # type: ignore
except ImportError:
    pd = None

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
BACKUPS_DIR = BASE_DIR / "backups"
DATA_DIR.mkdir(parents=True, exist_ok=True)
BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = str(DATA_DIR / "cybr201.db")


def get_db_path(db_path: Optional[str] = None) -> str:
    """Resolve portable SQLite database path."""
    if db_path:
        return str(Path(db_path))
    env_path = os.environ.get("DIB_DB_PATH", "").strip()
    if env_path:
        return env_path
    return DEFAULT_DB_PATH


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and Row factory enabled."""
    resolved = get_db_path(db_path)
    Path(resolved).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(resolved, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(db_path: Optional[str] = None):
    """Context manager guaranteeing atomic commit or rollback."""
    conn = get_connection(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query_df(sql: str, params: Iterable[Any] = (), db_path: Optional[str] = None):
    """Execute a parameterized SELECT query and return a pandas DataFrame (or list of dicts if pandas unavailable)."""
    conn = get_connection(db_path)
    try:
        if pd is not None:
            return pd.read_sql_query(sql, conn, params=tuple(params))
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def query_all(sql: str, params: Iterable[Any] = (), db_path: Optional[str] = None) -> list[dict[str, Any]]:
    """Execute a parameterized SELECT query and return a list of dicts."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def query_one(sql: str, params: Iterable[Any] = (), db_path: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Execute a parameterized SELECT query and return a single dict or None."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(sql, tuple(params)).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def execute_sql(sql: str, params: Iterable[Any] = (), db_path: Optional[str] = None) -> int:
    """Execute a single parameterized write statement inside a transaction."""
    with transaction(db_path) as conn:
        cur = conn.execute(sql, tuple(params))
        return cur.lastrowid


def utc_now_iso() -> str:
    """Return current local ISO timestamp without sub-second noise."""
    return datetime.now().isoformat(timespec="seconds")

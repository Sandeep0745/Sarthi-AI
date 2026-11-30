"""SQLite (stdlib) with WAL; tables auto-created at startup."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT);
CREATE TABLE IF NOT EXISTS complaints(id TEXT PRIMARY KEY, session_id TEXT, category TEXT, institution_id TEXT,
  dedupe_key TEXT, status TEXT, created_at TEXT, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_complaints_dedupe ON complaints(dedupe_key);
CREATE TABLE IF NOT EXISTS events(session_id TEXT, seq INTEGER, ts TEXT, data TEXT NOT NULL, PRIMARY KEY(session_id, seq));
CREATE TABLE IF NOT EXISTS consents(id TEXT PRIMARY KEY, session_id TEXT, complaint_version INTEGER, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS budget_ledger(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, kind TEXT, chars INTEGER, ref TEXT);
CREATE TABLE IF NOT EXISTS sim_ledger(reference_id TEXT PRIMARY KEY, call_id TEXT, scenario TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, session_id TEXT, idem_key TEXT, status TEXT, variant TEXT, seed INTEGER,
  navigator TEXT, started_at TEXT, finished_at TEXT, latency_ms INTEGER, steps INTEGER, data TEXT);
CREATE INDEX IF NOT EXISTS idx_runs_idem ON runs(idem_key);
CREATE TABLE IF NOT EXISTS audio_owner(hash TEXT, owner TEXT, PRIMARY KEY(hash, owner));
"""
LEGACY_OWNER = "legacy-local-data"  # rows written before owner scoping (see docs/OWNERSHIP.md)


def _migrate(conn) -> None:
    """Add owner columns to databases created before Phase 5 and assign existing rows to LEGACY_OWNER."""
    for table in ("sessions", "complaints"):
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if "owner" not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN owner TEXT")
        conn.execute(f"UPDATE {table} SET owner=? WHERE owner IS NULL", (LEGACY_OWNER,))
    conn.execute("CREATE INDEX IF NOT EXISTS idx_complaints_owner ON complaints(owner, dedupe_key)")


class Database:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            self.conn.executescript(SCHEMA)
            _migrate(self.conn)

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.lock:
            return self.conn.execute(sql, params)

    def all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    def one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute(sql, params).fetchone()

    def close(self) -> None:
        with self.lock:
            self.conn.close()


def dumps(o) -> str:
    return json.dumps(o, ensure_ascii=False, default=str)

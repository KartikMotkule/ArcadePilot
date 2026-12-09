"""SQLite persistence (local only)."""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS activities(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  kind TEXT DEFAULT 'unknown',
  points REAL,
  verified INTEGER DEFAULT 0,       -- points value confirmed by the user/evidence
  difficulty INTEGER DEFAULT 3,     -- 1 easy .. 5 hard
  est_minutes INTEGER,
  requirements TEXT DEFAULT '',
  status TEXT DEFAULT 'pending',    -- pending | in_progress | completed
  evidence TEXT DEFAULT '',
  seconds_spent INTEGER DEFAULT 0,
  created_at REAL, completed_at REAL
);
CREATE TABLE IF NOT EXISTS points_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, points REAL, note TEXT
);
CREATE TABLE IF NOT EXISTS memory(
  key TEXT PRIMARY KEY, value TEXT
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS commands(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, command TEXT, explanation TEXT, activity TEXT
);
CREATE TABLE IF NOT EXISTS milestones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, activity TEXT, description TEXT
);
"""


class Database:
    def __init__(self, path: Path | str):
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        with self._lock:
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    # memory
    def mem_get(self, key: str, default: str = "") -> str:
        r = self.query("SELECT value FROM memory WHERE key=?", (key,))
        return r[0]["value"] if r else default

    def mem_set(self, key: str, value: str) -> None:
        self.execute("INSERT INTO memory(key,value) VALUES(?,?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    # events
    def log_event(self, kind: str, message: str) -> None:
        self.execute("INSERT INTO events(ts,kind,message) VALUES(?,?,?)", (time.time(), kind, message))

    def recent_events(self, kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        if kind:
            return self.query("SELECT * FROM events WHERE kind=? ORDER BY id DESC LIMIT ?", (kind, limit))
        return self.query("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))

    # commands
    def add_command(self, command: str, explanation: str, activity: str) -> None:
        self.execute("INSERT INTO commands(ts,command,explanation,activity) VALUES(?,?,?,?)",
                     (time.time(), command, explanation, activity))

    def command_history(self, limit: int = 200) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM commands ORDER BY id DESC LIMIT ?", (limit,))

    def milestones(self, activity: str | None = None) -> list[dict[str, Any]]:
        if activity:
            return self.query("SELECT * FROM milestones WHERE activity=? ORDER BY id", (activity,))
        return self.query("SELECT * FROM milestones ORDER BY id")

    def close(self) -> None:
        with self._lock:
            self.conn.close()

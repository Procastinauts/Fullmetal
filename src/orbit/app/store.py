"""Local storage for the desktop app: one SQLite file in the user's data folder."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self._conn() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS kv    (k  TEXT PRIMARY KEY, v    TEXT NOT NULL);""")

    @contextmanager
    def _conn(self):
        c = sqlite3.connect(self.path, timeout=10)      # one connection per call: safe across server threads
        try:
            with c:                                      # commit or roll back
                yield c
        finally:
            c.close()

    # ---- tasks -------------------------------------------------------------
    def tasks(self) -> list[dict]:
        with self._conn() as c:
            return [json.loads(r[0]) for r in c.execute("SELECT data FROM tasks ORDER BY rowid")]

    def upsert_task(self, rec: dict) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO tasks(id, data) VALUES(?, ?) "
                      "ON CONFLICT(id) DO UPDATE SET data = excluded.data", (rec["id"], json.dumps(rec)))

    def delete_task(self, task_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.set_sessions([s for s in self.sessions() if s.get("taskId") != task_id])

    # ---- calendar sessions (the UI always sends/receives the whole list) ----
    def sessions(self) -> list[dict]:
        return json.loads(self.get("sessions", "[]"))

    def set_sessions(self, items: list[dict]) -> None:
        self.set("sessions", json.dumps(items))

    # ---- settings ----------------------------------------------------------
    def get(self, key: str, default=None):
        with self._conn() as c:
            row = c.execute("SELECT v FROM kv WHERE k = ?", (key,)).fetchone()
        return row[0] if row else default

    def set(self, key: str, value: str) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO kv(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (key, value))

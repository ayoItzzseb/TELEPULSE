"""SQLite persistence for TELEPULSE. The database lives outside the install directory."""
from __future__ import annotations
import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator
from .config import data_dir

DB_PATH = data_dir() / "telepulse.db"

def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(str(DB_PATH), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=10000")
    return con

@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    con = _connect()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS groups(
            chat_id TEXT PRIMARY KEY, title TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
            verified INTEGER NOT NULL DEFAULT 0 CHECK(verified IN (0,1)),
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            chat_id TEXT, group_title TEXT NOT NULL,
            status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS templates(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE, body TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS schedules(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            body TEXT NOT NULL, chat_ids TEXT NOT NULL, send_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_schedules_due ON schedules(status, send_at);
        CREATE INDEX IF NOT EXISTS idx_logs_created ON logs(created_at DESC);
        """)
        cols = {row["name"] for row in con.execute("PRAGMA table_info(groups)")}
        if "verified" not in cols:
            con.execute("ALTER TABLE groups ADD COLUMN verified INTEGER NOT NULL DEFAULT 0")
        if "updated_at" not in cols:
            con.execute("ALTER TABLE groups ADD COLUMN updated_at TEXT")
            con.execute("UPDATE groups SET updated_at=CURRENT_TIMESTAMP WHERE updated_at IS NULL")
        cols = {row["name"] for row in con.execute("PRAGMA table_info(logs)")}
        if "chat_id" not in cols:
            con.execute("ALTER TABLE logs ADD COLUMN chat_id TEXT")
        cols = {row["name"] for row in con.execute("PRAGMA table_info(templates)")}
        if "updated_at" not in cols:
            con.execute("ALTER TABLE templates ADD COLUMN updated_at TEXT")
            con.execute("UPDATE templates SET updated_at=CURRENT_TIMESTAMP WHERE updated_at IS NULL")
        # Convert old local/naive timestamps once; all new schedules are stored in UTC.
        from datetime import datetime, timezone
        for row in con.execute("SELECT id,send_at FROM schedules WHERE status='pending'").fetchall():
            try:
                value = datetime.fromisoformat(row["send_at"])
                if value.tzinfo is None:
                    value = value.astimezone()
                utc_value = value.astimezone(timezone.utc).isoformat(timespec="seconds")
                con.execute("UPDATE schedules SET send_at=? WHERE id=?", (utc_value, row["id"]))
            except (TypeError, ValueError):
                con.execute("UPDATE schedules SET status='invalid' WHERE id=?", (row["id"],))

def get_groups():
    with db() as con:
        return con.execute("SELECT * FROM groups ORDER BY title COLLATE NOCASE").fetchall()

def get_group(chat_id: str):
    with db() as con:
        return con.execute("SELECT * FROM groups WHERE chat_id=?", (str(chat_id),)).fetchone()

def put_group(chat_id: str, title: str, enabled: int = 0, verified: bool = False) -> None:
    with db() as con:
        con.execute("""INSERT INTO groups(chat_id,title,enabled,verified) VALUES(?,?,?,?)
          ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title, enabled=excluded.enabled,
          verified=excluded.verified, updated_at=CURRENT_TIMESTAMP""",
          (str(chat_id), title.strip(), int(bool(enabled)), int(bool(verified))))

def set_group_verification(chat_id: str, title: str, verified: bool) -> None:
    with db() as con:
        con.execute("UPDATE groups SET title=?, verified=?, enabled=0, updated_at=CURRENT_TIMESTAMP WHERE chat_id=?",
                    (title, int(verified), str(chat_id)))

def enable_group(chat_id: str, enabled: bool) -> bool:
    with db() as con:
        cur = con.execute("UPDATE groups SET enabled=?, updated_at=CURRENT_TIMESTAMP WHERE chat_id=? AND verified=1",
                          (int(bool(enabled)), str(chat_id)))
        return cur.rowcount > 0

def remove_group(chat_id: str) -> None:
    with db() as con:
        con.execute("DELETE FROM groups WHERE chat_id=?", (str(chat_id),))

def get_enabled_groups():
    with db() as con:
        return con.execute("SELECT * FROM groups WHERE enabled=1 AND verified=1 ORDER BY title COLLATE NOCASE").fetchall()

def log(title: str, status: str, detail: str, chat_id: str | None = None) -> None:
    with db() as con:
        con.execute("INSERT INTO logs(chat_id,group_title,status,detail) VALUES(?,?,?,?)",
                    (str(chat_id) if chat_id is not None else None, str(title)[:200], str(status)[:30], str(detail)[:800]))

def get_logs(status: str | None = None, limit: int = 250):
    with db() as con:
        if status and status != "All":
            return con.execute("SELECT * FROM logs WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit)).fetchall()
        return con.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

def save_template(name: str, body: str) -> None:
    with db() as con:
        existing = con.execute("SELECT id FROM templates WHERE name=? ORDER BY id DESC LIMIT 1", (name.strip(),)).fetchone()
        if existing:
            con.execute("UPDATE templates SET body=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (body, existing["id"]))
        else:
            con.execute("INSERT INTO templates(name,body) VALUES(?,?)", (name.strip(), body))

def delete_template(template_id: int) -> None:
    with db() as con:
        con.execute("DELETE FROM templates WHERE id=?", (int(template_id),))

def get_templates():
    with db() as con:
        return con.execute("SELECT * FROM templates ORDER BY name COLLATE NOCASE").fetchall()

def add_schedule(body: str, chat_ids: list[str], send_at: str) -> int:
    with db() as con:
        cur = con.execute("INSERT INTO schedules(body,chat_ids,send_at) VALUES(?,?,?)", (body, json.dumps([str(i) for i in chat_ids]), send_at))
        return int(cur.lastrowid)

def get_schedules(status: str = "pending"):
    with db() as con:
        return con.execute("SELECT * FROM schedules WHERE status=? ORDER BY send_at", (status,)).fetchall()

def cancel_schedule(schedule_id: int) -> bool:
    with db() as con:
        cur = con.execute("UPDATE schedules SET status='cancelled' WHERE id=? AND status='pending'", (int(schedule_id),))
        return cur.rowcount == 1

def update_schedule(schedule_id: int, body: str, chat_ids: list[str], send_at: str) -> bool:
    with db() as con:
        cur = con.execute("UPDATE schedules SET body=?, chat_ids=?, send_at=? WHERE id=? AND status='pending'",
                          (body, json.dumps([str(i) for i in chat_ids]), send_at, int(schedule_id)))
        return cur.rowcount == 1

def claim_due_schedules(now_iso: str):
    """Atomically claim due work so timer ticks or process races cannot double-start it."""
    with db() as con:
        rows = con.execute("SELECT * FROM schedules WHERE status='pending' AND send_at<=? ORDER BY send_at", (now_iso,)).fetchall()
        claimed = []
        for row in rows:
            cur = con.execute("UPDATE schedules SET status='processing' WHERE id=? AND status='pending'", (row['id'],))
            if cur.rowcount:
                claimed.append(row)
        return claimed

def set_schedule_status(schedule_id: int, status: str) -> None:
    allowed = {"pending", "processing", "sent", "partial", "failed", "cancelled", "skipped", "invalid"}
    if status not in allowed:
        raise ValueError("Unsupported schedule status")
    with db() as con:
        con.execute("UPDATE schedules SET status=? WHERE id=?", (status, int(schedule_id)))

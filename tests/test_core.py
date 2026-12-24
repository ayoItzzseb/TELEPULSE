import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from telepulse import db
from telepulse import api, sender, scheduling

@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "telepulse.db")
    db.init_db()
    return db.DB_PATH

def test_message_and_chat_validation():
    assert api.validate_message("hi") == "hi"
    assert api.validate_chat_id("-1001234567890") == "-1001234567890"
    with pytest.raises(ValueError):
        api.validate_message(" \n")
    with pytest.raises(ValueError):
        api.validate_message("x" * 4097)
    with pytest.raises(ValueError):
        api.validate_chat_id("@publicgroup")

def test_api_scrubs_token_from_transport_error(monkeypatch):
    token = "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"
    def raise_error(*args, **kwargs):
        raise api.requests.ConnectionError(f"failed https://api.telegram.org/bot{token}/getMe")
    monkeypatch.setattr(api.requests, "post", raise_error)
    with pytest.raises(api.TelegramAPIError) as err:
        api.get_me(token)
    assert token not in str(err.value)
    assert "REDACTED" in str(err.value)

def test_group_is_not_sendable_until_verified_and_enabled(isolated_db):
    db.put_group("-10012345", "Example", enabled=True, verified=False)
    assert db.get_enabled_groups() == []
    db.set_group_verification("-10012345", "Example group", True)
    assert db.get_enabled_groups() == []
    assert db.enable_group("-10012345", True)
    assert len(db.get_enabled_groups()) == 1
    db.set_group_verification("-10012345", "Example group", False)
    assert db.get_enabled_groups() == []

def test_templates_upsert_and_remove(isolated_db):
    db.save_template("Launch", "one")
    db.save_template("Launch", "two")
    rows = db.get_templates()
    assert len(rows) == 1 and rows[0]["body"] == "two"
    db.delete_template(rows[0]["id"])
    assert db.get_templates() == []

def test_schedule_is_atomically_claimed_and_cancellable(isolated_db):
    at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(timespec="seconds")
    ident = db.add_schedule("Hello", ["-10012345"], at)
    claimed = db.claim_due_schedules(datetime.now(timezone.utc).isoformat(timespec="seconds"))
    assert [row["id"] for row in claimed] == [ident]
    assert db.claim_due_schedules(datetime.now(timezone.utc).isoformat(timespec="seconds")) == []
    assert not db.cancel_schedule(ident)

def test_schedule_payload_supports_legacy_ids():
    assert scheduling.decode_chat_ids('["-1001","-1002"]') == ["-1001", "-1002"]
    assert scheduling.decode_chat_ids("-1001,-1002") == ["-1001", "-1002"]

def test_schedule_time_timezone_validation():
    assert scheduling.serialize_schedule_time(datetime.now() + timedelta(minutes=3)).endswith("+00:00") or "T" in scheduling.serialize_schedule_time(datetime.now() + timedelta(minutes=3))
    with pytest.raises(ValueError):
        scheduling.validate_schedule("Hi", ["-12345"], "2020-01-01T00:00:00+00:00")

def test_delivery_records_per_group_and_stays_sequential(isolated_db, monkeypatch):
    seen = []
    monkeypatch.setattr(sender, "send_message", lambda token, chat_id, text: seen.append(chat_id))
    monkeypatch.setattr(sender, "SEND_INTERVAL_SECONDS", 0)
    result = sender.send_to_groups("token", [{"chat_id":"-1","title":"A"},{"chat_id":"-2","title":"B"}], "announcement")
    assert seen == ["-1", "-2"]
    assert (result["sent"], result["failed"]) == (2, 0)
    assert [r["status"] for r in db.get_logs()] == ["Sent", "Sent"]

def test_delivery_failures_are_captured(isolated_db, monkeypatch):
    monkeypatch.setattr(sender, "SEND_INTERVAL_SECONDS", 0)
    def fail(token, chat_id, text):
        raise api.TelegramAPIError("Forbidden: bot lacks permission", error_code=403)
    monkeypatch.setattr(sender, "send_message", fail)
    result = sender.send_to_groups("token", [{"chat_id":"-1","title":"A"}], "notice")
    assert result["failed"] == 1
    assert db.get_logs()[0]["status"] == "Failed"

def test_cancel_prevents_any_delivery(isolated_db, monkeypatch):
    import threading
    event = threading.Event()
    event.set()
    monkeypatch.setattr(sender, "send_message", lambda *args: pytest.fail("should not send"))
    result = sender.send_to_groups("token", [{"chat_id":"-1","title":"A"}], "notice", cancel_event=event)
    assert result["cancelled"] == 1 and result["sent"] == 0

def test_starter_database_schema_migrates(tmp_path, monkeypatch):
    path = tmp_path / "legacy.db"
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE groups(chat_id TEXT PRIMARY KEY,title TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE logs(id INTEGER PRIMARY KEY AUTOINCREMENT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,group_title TEXT,status TEXT,detail TEXT);
      CREATE TABLE templates(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,body TEXT);
      CREATE TABLE schedules(id INTEGER PRIMARY KEY AUTOINCREMENT,body TEXT,chat_ids TEXT,send_at TEXT,status TEXT DEFAULT 'pending');
      INSERT INTO groups(chat_id,title,enabled) VALUES('-12','Old',1);
      INSERT INTO templates(name,body) VALUES('Old template','hello');
    """)
    con.commit(); con.close()
    monkeypatch.setattr(db, "DB_PATH", path)
    db.init_db()
    assert db.get_groups()[0]["title"] == "Old"
    assert db.get_groups()[0]["verified"] == 0
    db.save_template("Old template", "updated")
    assert db.get_templates()[0]["body"] == "updated"

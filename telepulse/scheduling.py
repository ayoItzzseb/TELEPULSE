"""Schedule validation and UTC serialization helpers."""
from datetime import datetime, timezone
import json
from .api import validate_message, validate_chat_id

def normalize_chat_ids(chat_ids):
    ids = [validate_chat_id(chat_id) for chat_id in chat_ids]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Choose one or more distinct authorized destinations.")
    return ids

def serialize_schedule_time(local_datetime: datetime) -> str:
    if local_datetime.tzinfo is None:
        local_datetime = local_datetime.astimezone()
    utc_value = local_datetime.astimezone(timezone.utc)
    if utc_value <= datetime.now(timezone.utc):
        raise ValueError("Choose a future date and time.")
    return utc_value.isoformat(timespec="seconds")

def decode_chat_ids(raw: str) -> list[str]:
    try:
        value = json.loads(raw)
        if isinstance(value, list):
            return [str(item) for item in value]
    except (TypeError, ValueError):
        pass
    # Preserve schedules from the starter version's comma-separated schema.
    return [part for part in str(raw).split(",") if part]

def validate_schedule(body: str, chat_ids: list[str], send_at: str):
    validate_message(body)
    ids = normalize_chat_ids(chat_ids)
    parsed = datetime.fromisoformat(send_at)
    if parsed.tzinfo is None:
        raise ValueError("Schedule time must include a timezone.")
    if parsed <= datetime.now(timezone.utc):
        raise ValueError("Choose a future date and time.")
    return ids, parsed.astimezone(timezone.utc).isoformat(timespec="seconds")

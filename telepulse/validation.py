"""Input validation kept separate from presentation code."""
from .api import validate_chat_id, validate_message

def validate_group_title(value: str) -> str:
    title = " ".join(str(value).split())
    if not title or len(title) > 120:
        raise ValueError("Group label must contain 1–120 characters.")
    if any(ord(char) < 32 for char in title):
        raise ValueError("Group label contains unsupported control characters.")
    return title

__all__ = ["validate_chat_id", "validate_message", "validate_group_title"]

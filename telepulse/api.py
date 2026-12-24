"""Minimal client for the official Telegram Bot API; never expose the bot token in errors."""
from __future__ import annotations
import re
import requests

API_ROOT = "https://api.telegram.org"
MAX_MESSAGE_LENGTH = 4096

class TelegramAPIError(Exception):
    def __init__(self, message: str, error_code: int | None = None, retry_after: int | None = None):
        self.error_code, self.retry_after = error_code, retry_after
        super().__init__(message)

def validate_message(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Message cannot be empty.")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise ValueError("Telegram messages are limited to 4096 characters.")
    return text

def validate_chat_id(chat_id: str) -> str:
    value = str(chat_id).strip()
    if not re.fullmatch(r"-?\d{1,20}", value):
        raise ValueError("Enter a numeric Telegram group chat ID (usually a negative number).")
    return value

def _safe_error(text: str, token: str) -> str:
    text = str(text or "Telegram API error")
    if token:
        text = text.replace(token, "[REDACTED]")
    return re.sub(r"(?i)(/bot)[^/\s]+", r"\1[REDACTED]", text)[:500]

def call(token: str, method: str, **payload):
    if not token or not isinstance(token, str):
        raise TelegramAPIError("No bot token configured.")
    token = token.strip()
    if not re.fullmatch(r"\d{5,15}:[A-Za-z0-9_-]{20,}", token):
        raise TelegramAPIError("The bot token format is invalid. Check the token from BotFather.")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{1,40}", method):
        raise TelegramAPIError("Unsupported Telegram API method.")
    try:
        response = requests.post(f"{API_ROOT}/bot{token}/{method}", json=payload, timeout=(5, 20))
        try:
            data = response.json()
        except ValueError as exc:
            raise TelegramAPIError("Telegram returned an invalid response.") from exc
    except requests.Timeout as exc:
        raise TelegramAPIError("Telegram request timed out. Delivery status may be unknown; check Activity before retrying.") from exc
    except requests.RequestException as exc:
        raise TelegramAPIError(_safe_error(str(exc), token)) from exc
    if not isinstance(data, dict) or not data.get("ok"):
        params = data.get("parameters", {}) if isinstance(data, dict) else {}
        raise TelegramAPIError(
            _safe_error(data.get("description", "Telegram API error") if isinstance(data, dict) else "Telegram returned an invalid response.", token),
            data.get("error_code") if isinstance(data, dict) else None,
            params.get("retry_after") if isinstance(params, dict) else None,
        )
    return data.get("result")

def get_me(token: str):
    return call(token, "getMe")

def get_chat(token: str, chat_id: str):
    return call(token, "getChat", chat_id=validate_chat_id(chat_id))

def send_message(token: str, chat_id: str, text: str):
    return call(token, "sendMessage", chat_id=validate_chat_id(chat_id), text=validate_message(text), disable_web_page_preview=False)

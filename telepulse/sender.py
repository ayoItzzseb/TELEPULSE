"""Conservative sequential delivery; ambiguous outcomes are never automatically retried."""
from __future__ import annotations
import time
from .api import send_message, TelegramAPIError, validate_message
from .db import log

SEND_INTERVAL_SECONDS = 1.2

def send_to_groups(token, groups, message, progress=None, cancel_event=None, test_mode=False):
    validate_message(message)
    if not groups:
        raise ValueError("Select at least one verified, enabled destination.")
    sent = failed = cancelled = 0
    results = []
    for index, group in enumerate(groups):
        if cancel_event and cancel_event.is_set():
            cancelled = len(groups) - index
            break
        title, chat_id = str(group["title"]), str(group["chat_id"])
        try:
            send_message(token, chat_id, message)
            sent += 1
            outcome, detail = "Sent", "Accepted by Telegram Bot API."
        except TelegramAPIError as exc:
            failed += 1
            outcome, detail = "Failed", str(exc)
            if exc.error_code == 429 and exc.retry_after and exc.retry_after <= 30:
                interrupted = cancel_event.wait(exc.retry_after) if cancel_event else False
                if interrupted:
                    cancelled = len(groups) - index - 1
                else:
                    try:
                        send_message(token, chat_id, message)
                        failed -= 1
                        sent += 1
                        outcome, detail = "Sent", "Accepted after Telegram rate-limit cooldown."
                    except TelegramAPIError as retry_exc:
                        detail = str(retry_exc)
        log(title, outcome, detail, chat_id)
        results.append({"chat_id": chat_id, "title": title, "status": outcome, "detail": detail})
        if progress:
            progress(index + 1, len(groups), f"{outcome}: {title}")
        if index < len(groups) - 1 and cancel_event:
            if cancel_event.wait(SEND_INTERVAL_SECONDS):
                cancelled = len(groups) - index - 1
                break
        elif index < len(groups) - 1:
            time.sleep(SEND_INTERVAL_SECONDS)
    if cancelled:
        log("Delivery", "Cancelled", f"Cancelled before {cancelled} destination(s); no automatic retry.")
    return {"sent": sent, "failed": failed, "cancelled": cancelled, "total": len(groups), "results": results}

def schedule_status(result: dict) -> str:
    if (result["failed"] or result["cancelled"]) and result["sent"]:
        return "partial"
    if result["failed"]:
        return "failed"
    if result["cancelled"]:
        return "cancelled"
    return "sent"

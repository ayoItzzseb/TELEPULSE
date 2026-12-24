"""Application diagnostics without logging request payloads or bot tokens."""
import logging
import re
from logging.handlers import RotatingFileHandler
from .config import data_dir

class TokenFilter(logging.Filter):
    def filter(self, record):
        text = record.getMessage()
        text = re.sub(r"(?i)(/bot)[^/\s]+", r"\1[REDACTED]", text)
        record.msg, record.args = text, ()
        return True

def configure_logging():
    logger = logging.getLogger("telepulse")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(data_dir() / "telepulse.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.addFilter(TokenFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger

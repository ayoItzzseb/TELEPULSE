"""TELEPULSE application entry point."""
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from telepulse.ui import MainWindow
from telepulse.db import init_db
from telepulse.logging_config import configure_logging

def main():
    init_db()
    logger = configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("TELEPULSE")
    app.setOrganizationName("TELEPULSE")
    style_path = Path(__file__).resolve().parent / "telepulse" / "theme.qss"
    try:
        app.setStyleSheet(style_path.read_text(encoding="utf-8"))
    except OSError:
        logger.exception("Could not load application theme")
    window = MainWindow()
    window.show()
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())

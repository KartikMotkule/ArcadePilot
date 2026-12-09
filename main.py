"""ArcadePilot entry point."""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from ai.providers import build_provider  # noqa: E402
from ai.service import AIService  # noqa: E402
from config.settings import Settings, data_dir, setup_logging  # noqa: E402
from database.db import Database  # noqa: E402
from notifications.notifier import Notifier  # noqa: E402
from services.context import Context  # noqa: E402
from services.observer import Observer  # noqa: E402
from tracker.tracker import Tracker  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def build_context() -> Context:
    settings = Settings.load()
    db = Database(data_dir() / "arcadepilot.db")
    tracker = Tracker(db, settings.current_points, settings.target_points)
    ai = AIService(build_provider(settings), db)
    notifier = Notifier(settings.notifications)
    observer = Observer(settings, db, ai, notifier)
    return Context(settings, db, tracker, ai, notifier, observer)


def main() -> int:
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("ArcadePilot")
    try:
        ctx = build_context()
        win = MainWindow(ctx)
    except Exception as e:  # noqa: BLE001
        logging.getLogger("arcadepilot").exception("Startup failed")
        QMessageBox.critical(None, "ArcadePilot", f"Startup failed: {e}")
        return 1
    win.show()
    if "--smoke-test" in sys.argv:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1500, app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

"""Notifications: Windows toast via Qt tray icon; prominent modal for verification."""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QStyle, QSystemTrayIcon

log = logging.getLogger(__name__)


class Notifier(QObject):
    verification_required = Signal(str, str)  # kind, evidence
    notified = Signal(str, str, str)  # category, title, message

    def __init__(self, enabled: bool = True):
        super().__init__()
        self.enabled = enabled
        self.tray: QSystemTrayIcon | None = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            icon = QApplication.style().standardIcon(QStyle.SP_ComputerIcon)
            self.tray = QSystemTrayIcon(QIcon(icon))
            self.tray.setToolTip("ArcadePilot")
            self.tray.show()

    def notify(self, category: str, title: str, message: str) -> None:
        log.info("Notification [%s] %s: %s", category, title, message)
        self.notified.emit(category, title, message)
        if self.enabled and self.tray:
            icon = QSystemTrayIcon.Critical if category in ("verification", "error") else QSystemTrayIcon.Information
            self.tray.showMessage(title, message, icon, 8000)

    def verification(self, kind: str, evidence: str) -> None:
        self.notify("verification", "Verification required - assistance paused",
                    f"{kind}: complete it manually in your browser.")
        self.verification_required.emit(kind, evidence)

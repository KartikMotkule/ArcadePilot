from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ui.copilot import CopilotPage
from ui.dashboard import DashboardPage
from ui.explorer import ActivityExplorerPage
from ui.live import LivePage
from ui.progress import ProgressPage
from ui.settings_page import SettingsPage
from ui.theme import stylesheet
from ui.widgets import label

TIME_TICK_SEC = 30


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle("ArcadePilot")
        self.resize(1250, 800)
        central = QWidget()
        self.setCentralWidget(central)
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(200)
        sl = QVBoxLayout(side)
        sl.addWidget(label("ArcadePilot", "h1"))
        self.stack = QStackedWidget()
        self.pages = [("Dashboard", DashboardPage(ctx)), ("Live Screen", LivePage(ctx)), ("AI Copilot", CopilotPage(ctx)),
                      ("Activity Explorer", ActivityExplorerPage(ctx)), ("Progress Tracker", ProgressPage(ctx)),
                      ("Settings", SettingsPage(ctx, self.apply_theme))]
        group = QButtonGroup(self)
        group.setExclusive(True)
        for i, (name, page) in enumerate(self.pages):
            b = QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _, i=i: self.show_page(i))
            group.addButton(b)
            sl.addWidget(b)
            self.stack.addWidget(page)
            if i == 0:
                b.setChecked(True)
        sl.addStretch()
        self.theme_btn = QPushButton("Toggle dark / light")
        self.theme_btn.setObjectName("secondary")
        self.theme_btn.clicked.connect(self.toggle_theme)
        sl.addWidget(self.theme_btn)
        lay.addWidget(side)
        lay.addWidget(self.stack, 1)

        ctx.notifier.verification_required.connect(self._verification_popup)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(TIME_TICK_SEC * 1000)
        self.apply_theme(ctx.settings.theme)
        self.pages[0][1].refresh()

    def showEvent(self, e):
        super().showEvent(e)
        # Keep ArcadePilot out of its own screenshots (avoids the recursive "infinite mirror" preview
        # and the app covering the browser being captured). Windows 10 2004+.
        try:
            import ctypes
            ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x11)
        except (AttributeError, OSError):
            pass

    def show_page(self, i: int):
        self.stack.setCurrentIndex(i)
        self.pages[i][1].refresh()

    def apply_theme(self, name: str):
        self.ctx.settings.theme = name
        QApplication.instance().setStyleSheet(stylesheet(name))

    def toggle_theme(self):
        self.apply_theme("light" if self.ctx.settings.theme == "dark" else "dark")
        self.ctx.settings.save()

    def _verification_popup(self, kind: str, evidence: str):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Verification required")
        box.setText(f"<h2>Human verification needed</h2>Type: <b>{kind}</b><br>{evidence}<br><br>"
                    "ArcadePilot has paused. Complete the verification yourself in your browser, then press "
                    "<b>Resume</b> on the Live Screen page.")
        box.setWindowModality(0)
        box.setAttribute(box.WidgetAttribute.WA_DeleteOnClose)
        box.show()
        box.raise_()
        box.activateWindow()

    def _tick(self):
        act = self.ctx.tracker.current_activity()
        if act and not self.ctx.observer.paused:
            self.ctx.tracker.add_time(act["id"], TIME_TICK_SEC)

    def closeEvent(self, e):
        self.ctx.settings.save()
        self.ctx.db.close()
        super().closeEvent(e)

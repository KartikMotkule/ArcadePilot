"""Observation service: user-initiated / user-configured capture + analysis with verification pausing."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal

from ai.models import ScreenAnalysis
from ai.providers import AIError
from ai.service import AIService
from browser import cdp
from database.db import Database
from notifications.notifier import Notifier
from services.workers import run_async
from terminal import assistant as term
from vision import capture, verification

log = logging.getLogger(__name__)


@dataclass
class Frame:
    image: np.ndarray
    window_title: str
    page_url: str = ""
    page_title: str = ""
    page_text: str = ""


class Observer(QObject):
    frame_ready = Signal(object)          # Frame
    analysis_ready = Signal(object)       # ScreenAnalysis
    status = Signal(str)
    error = Signal(str)
    paused_changed = Signal(bool, str)    # paused, reason
    busy_changed = Signal(bool)

    def __init__(self, settings, db: Database, ai: AIService, notifier: Notifier):
        super().__init__()
        self.settings, self.db, self.ai, self.notifier = settings, db, ai, notifier
        self.source_hwnd: int | None = None
        self.use_browser = False
        self.full_tab = False
        self.auto_analyze = False
        self.paused = False
        self.pause_reason = ""
        self.last_frame: Frame | None = None
        self.last_png: bytes | None = None
        self.last_analysis: ScreenAnalysis | None = None
        self._busy = False
        self._last_ai_img: np.ndarray | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    # ---- configuration
    def set_window(self, hwnd: int | None) -> None:
        self.source_hwnd = hwnd

    def set_interval(self, seconds: int) -> None:
        self.settings.observe_interval_sec = max(3, int(seconds))
        if self.timer.isActive():
            self.timer.start(self.settings.observe_interval_sec * 1000)

    def start_auto(self) -> None:
        self.timer.start(max(3, self.settings.observe_interval_sec) * 1000)
        self.status.emit(f"Observing every {self.settings.observe_interval_sec}s (visible to you; stop anytime).")

    def stop_auto(self) -> None:
        self.timer.stop()
        self.status.emit("Observation stopped.")

    def _tick(self) -> None:
        self.refresh(analyze=self.auto_analyze, automatic=True)

    # ---- verification pause
    def pause(self, kind: str, evidence: str) -> None:
        if self.paused:
            return
        self.paused, self.pause_reason = True, f"{kind}: {evidence}"
        self.db.log_event("verification", self.pause_reason)
        self.paused_changed.emit(True, self.pause_reason)
        self.notifier.verification(kind, evidence)

    def resume(self) -> None:
        self.paused, self.pause_reason = False, ""
        self.paused_changed.emit(False, "")
        self.status.emit("Resumed after manual verification.")

    # ---- capture
    def refresh(self, analyze: bool = False, automatic: bool = False) -> None:
        if self._busy:
            self.status.emit("Still working on the previous request - please wait.")
            return
        self._busy = True
        self.busy_changed.emit(True)
        hwnd, use_browser, cdp_url = self.source_hwnd, self.use_browser, self.settings.cdp_url
        full_tab = self.full_tab
        title_lookup = {w.hwnd: w.title for w in capture.list_windows()} if hwnd else {}

        def work() -> Frame:
            if use_browser:
                snap = cdp.snapshot(cdp_url, full_page=full_tab)
                if snap.png:
                    import cv2
                    img = cv2.imdecode(np.frombuffer(snap.png, np.uint8), cv2.IMREAD_COLOR)
                else:
                    img = capture.capture(None)
                return Frame(img, snap.title, snap.url, snap.title, snap.text)
            return Frame(capture.capture(hwnd), title_lookup.get(hwnd, "Screen"))

        def done(frame: Frame) -> None:
            self._busy = False
            self.busy_changed.emit(False)
            self.last_frame = frame
            self.frame_ready.emit(frame)
            res = verification.detect(frame.image, [frame.window_title, frame.page_url, frame.page_title,
                                                    frame.page_text[:5000]])
            if res.required:
                self.pause(res.kind, res.evidence)
                return
            if self.paused:
                return
            if analyze or (self.auto_analyze and automatic and capture.image_changed(self._last_ai_img, frame.image)):
                self._analyze(frame)

        def failed(msg: str) -> None:
            self._busy = False
            self.busy_changed.emit(False)
            if not automatic:
                self.error.emit(msg)
            else:
                self.status.emit(f"Capture failed: {msg}")

        run_async(work, done, failed)

    def _analyze(self, frame: Frame) -> None:
        if not self.ai.available:
            self.status.emit("No AI key configured - local analysis only.")
            return
        png = capture.to_png(frame.image)
        self.last_png = png
        self._last_ai_img = frame.image
        extra = f"Window/page title: {frame.window_title}\nURL: {frame.page_url}\nFull page text (all frames):\n{frame.page_text[:20000]}"
        self._busy = True
        self.busy_changed.emit(True)

        def done(res: ScreenAnalysis) -> None:
            self._busy = False
            self.busy_changed.emit(False)
            self.last_analysis = res
            if res.verification.required and res.verification.kind != "none":
                self.pause(res.verification.kind, res.verification.evidence or "Detected by AI vision")
            if res.errors_detected:
                self.notifier.notify("error", "Error detected", res.errors_detected[0][:200])
            self.analysis_ready.emit(res)

        def failed(msg: str) -> None:
            self._busy = False
            self.busy_changed.emit(False)
            self.error.emit(f"AI analysis failed: {msg}")

        run_async(lambda: self.ai.analyze_screen(png, extra), done, failed)

    @property
    def last_ai_image(self):
        return self._last_ai_img

    def analyze_now(self) -> None:
        if self.paused:
            self.error.emit("Paused for human verification. Complete it manually, then press Resume.")
            return
        self.refresh(analyze=True)

    def is_terminal_visible(self) -> bool:
        f = self.last_frame
        if not f:
            return False
        return term.is_terminal_context(f.window_title, f.page_url) or capture.terminal_like_regions(f.image)

from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QPushButton, QSpinBox, QTextEdit, QVBoxLayout)

from ai.models import ScreenAnalysis
from ui.widgets import Page, PreviewLabel, card, copy_text, label
from vision import capture


def format_analysis(a: ScreenAnalysis) -> str:
    L = [f"PAGE: {a.page_description}", f"TASK: {a.current_task}", f"SUMMARY: {a.instructions_summary}", ""]
    if a.observed_facts:
        L += ["OBSERVED FACTS:"] + [f"  - {x}" for x in a.observed_facts]
    if a.assumptions:
        L += ["ASSUMPTIONS (unverified):"] + [f"  - {x}" for x in a.assumptions]
    if a.progress_indicators:
        L += ["PROGRESS INDICATORS:"] + [f"  - {x}" for x in a.progress_indicators]
    if a.steps:
        L += ["STEPS:"] + [f"  {i}. {s}" for i, s in enumerate(a.steps, 1)]
    L += ["", f"NEXT STEP: {a.suggested_next_step}"]
    if a.click_targets:
        L += ["WHERE TO CLICK (you do the clicking):"]
        L += [f"  [{i}] {t.action.upper()} {t.label} - {t.where}" + (f" ({t.reason})" if t.reason else "")
              for i, t in enumerate(a.click_targets, 1)]
    c = a.suggested_command
    if c.command:
        L += [f"SUGGESTED COMMAND (review before running): {c.command}", f"  {c.explanation}"]
        L += [f"    {x}" for x in c.arguments]
    if a.errors_detected:
        L += ["ERRORS:"] + [f"  - {x}" for x in a.errors_detected]
    if a.potential_risks:
        L += ["RISKS:"] + [f"  - {x}" for x in a.potential_risks]
    L += [f"VERIFICATION: {a.verification.kind if a.verification.required else 'none'}",
          f"CONFIDENCE: {a.confidence:.0%}"]
    return "\n".join(L)


class LivePage(Page):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.obs = ctx.observer
        root = QVBoxLayout(self)
        root.addWidget(label("Live Screen", "h1"))
        root.addWidget(label("Captures only when you press Refresh or enable observation below. Nothing is recorded or "
                             "saved; screenshots stay in memory (and are sent to your AI provider only when you analyze).",
                             "muted"))

        self.banner = label("", "bannerBad")
        self.banner.hide()
        self.resume_btn = QPushButton("I completed the verification manually - Resume")
        self.resume_btn.hide()
        self.resume_btn.clicked.connect(self.obs.resume)
        root.addWidget(self.banner)
        root.addWidget(self.resume_btn)

        r1 = QHBoxLayout()
        self.source = QComboBox()
        self.source.setMinimumWidth(320)
        self.reload_btn = QPushButton("Reload windows")
        self.reload_btn.setObjectName("secondary")
        self.reload_btn.clicked.connect(self.load_windows)
        self.source.currentIndexChanged.connect(lambda _: self.obs.set_window(self.source.currentData()))
        self.browser_chk = QCheckBox("Use browser integration (CDP)")
        self.browser_chk.toggled.connect(self._browser_toggled)
        self.full_chk = QCheckBox("Read entire tab (full page + all text)")
        self.full_chk.toggled.connect(self._full_toggled)
        for w in (self.source, self.reload_btn, self.browser_chk, self.full_chk):
            r1.addWidget(w)
        self.launch_btn = QPushButton("Launch browser for tab reading (you sign in manually)")
        self.launch_btn.clicked.connect(self.launch_browser)
        r1.addWidget(self.launch_btn)
        r1.addStretch()
        root.addLayout(r1)

        r2 = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh")
        self.analyze_btn = QPushButton("Capture && Analyze with AI")
        self.interval = QSpinBox()
        self.interval.setRange(3, 600)
        self.interval.setSuffix(" s")
        self.interval.setValue(ctx.settings.observe_interval_sec)
        self.auto_chk = QCheckBox("Auto-observe")
        self.auto_ai_chk = QCheckBox("Auto-analyze changes with AI")
        self.refresh_btn.clicked.connect(lambda: self._capture(False))
        self.analyze_btn.clicked.connect(lambda: self._capture(True))
        self.interval.valueChanged.connect(self.obs.set_interval)
        self.auto_chk.toggled.connect(lambda on: self.obs.start_auto() if on else self.obs.stop_auto())
        self.auto_ai_chk.toggled.connect(lambda on: setattr(self.obs, "auto_analyze", on))
        self.auto_guide = QCheckBox("Auto-guide (watch screen & tell me where to click)")
        self.auto_guide.toggled.connect(lambda on: (self.auto_chk.setChecked(on), self.auto_ai_chk.setChecked(on)))
        for w in (self.refresh_btn, self.analyze_btn, label("Interval:", wrap=False), self.interval,
                  self.auto_guide, self.auto_chk, self.auto_ai_chk):
            r2.addWidget(w)
        r2.addStretch()
        root.addLayout(r2)

        body = QHBoxLayout()
        c1, l1 = card("Preview")
        self.preview = PreviewLabel(300)
        l1.addWidget(self.preview)
        body.addWidget(c1, 3)
        c2, l2 = card("Analysis")
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("Analysis appears here. Without an AI key, only local checks "
                                    "(verification/terminal detection) run.")
        l2.addWidget(self.out)
        cp = QPushButton("Copy suggested command")
        cp.setObjectName("secondary")
        cp.clicked.connect(self._copy_cmd)
        l2.addWidget(cp)
        body.addWidget(c2, 2)
        root.addLayout(body, 1)
        self.status = label("", "muted")
        root.addWidget(self.status)

        self.obs.frame_ready.connect(self._frame)
        self.obs.analysis_ready.connect(self._analysis)
        self.obs.status.connect(self.status.setText)
        self.obs.error.connect(self._error)
        self.obs.paused_changed.connect(self._paused)
        self.load_windows()

    def refresh(self):
        self.load_windows()

    def load_windows(self):
        prev = self.source.currentData()
        self.source.blockSignals(True)
        self.source.clear()
        self.source.addItem("Entire primary screen", None)
        for w in capture.list_windows():
            self.source.addItem(w.title[:90], w.hwnd)
        idx = self.source.findData(prev) if prev else 0
        self.source.setCurrentIndex(max(idx, 0))
        self.source.blockSignals(False)
        self.obs.set_window(self.source.currentData())

    def _error(self, m: str):
        self.status.setText(f"Error: {m[:300]}")
        if "Cannot connect to browser" in m:
            self.launch_btn.show()

    def launch_browser(self):
        from browser import cdp
        from config.settings import data_dir
        try:
            port = int(self.ctx.settings.cdp_url.rsplit(":", 1)[-1])
            if cdp.is_port_open("127.0.0.1", port):
                self.status.setText("Browser is already listening. Press Capture again.")
                return
            cdp.launch_debuggable_browser(port, data_dir() / "browser_profile")
            self.launch_btn.hide()
            self.status.setText("Browser started. Sign in yourself, open your lab tab, then press Capture again.")
        except (RuntimeError, ValueError, OSError) as e:
            self.status.setText(f"Could not launch browser: {e}")

    def _full_toggled(self, on: bool):
        self.obs.full_tab = on
        if on:
            self.browser_chk.setChecked(True)  # full-tab reading needs the browser connection
            self.status.setText("Reading the whole tab (scrolling page + iframes) via the browser connection.")

    def _browser_toggled(self, on: bool):
        self.obs.use_browser = on
        if not on:
            self.full_chk.setChecked(False)
        self.source.setEnabled(not on)
        if on:
            self.status.setText(f"Using browser at {self.ctx.settings.cdp_url}. Start it from Settings if needed.")

    def _capture(self, analyze: bool):
        self.obs.set_window(self.source.currentData())
        self.obs.refresh(analyze=False) if not analyze else self.obs.analyze_now()

    def _frame(self, f):
        last = self.obs.last_ai_image
        annotated = bool(self.obs.last_analysis and self.obs.last_analysis.click_targets)
        if not (annotated and last is not None and not capture.image_changed(last, f.image)):
            self.preview.set_image(f.image)
        local = []
        if self.obs.is_terminal_visible():
            local.append("Terminal/Cloud Shell appears visible.")
        if not self.ctx.ai.available and not self.obs.paused:
            local.append("No AI key configured - add one in Settings for AI analysis.")
        if local:
            self.status.setText(" ".join(local))

    def _analysis(self, a):
        self.out.setPlainText(format_analysis(a))
        img = self.obs.last_ai_image
        if img is None or not a.click_targets:
            return
        import cv2
        shot = img.copy()
        h, w = shot.shape[:2]
        for i, t in enumerate(a.click_targets, 1):
            if len(t.box_2d) != 4:
                continue
            y0, x0, y1, x1 = (max(0, min(1000, v)) for v in t.box_2d)
            p0, p1 = (int(x0 * w / 1000), int(y0 * h / 1000)), (int(x1 * w / 1000), int(y1 * h / 1000))
            cv2.rectangle(shot, p0, p1, (0, 0, 255), max(3, w // 400))
            cv2.putText(shot, str(i), (p0[0], max(25, p0[1] - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                        max(1.0, w / 1200), (0, 0, 255), max(2, w // 600))
        self.preview.set_image(shot)

    def _paused(self, paused: bool, reason: str):
        self.banner.setVisible(paused)
        self.resume_btn.setVisible(paused)
        self.banner.setText(f"HUMAN VERIFICATION REQUIRED - complete it yourself in the browser. ({reason})")
        self.analyze_btn.setEnabled(not paused)

    def _copy_cmd(self):
        a = self.obs.last_analysis
        if a and a.suggested_command.command:
            copy_text(a.suggested_command.command)
            self.status.setText("Command copied. Review it, then paste it into your terminal yourself.")

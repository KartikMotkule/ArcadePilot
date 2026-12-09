from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSpinBox, QVBoxLayout)

from ai.providers import build_provider
from browser import cdp
from config.settings import data_dir
from ui.widgets import Page, card, label


class SettingsPage(Page):
    def __init__(self, ctx, on_theme):
        super().__init__()
        self.ctx, self.on_theme = ctx, on_theme
        s = ctx.settings
        root = QVBoxLayout(self)
        root.addWidget(label("Settings", "h1"))
        c, form = card()
        f = QFormLayout()
        form.addLayout(f)
        self.provider = QComboBox()
        self.provider.addItems(["gemini", "openai", "local"])
        self.provider.setCurrentText(s.provider)
        self.oa_url = QLineEdit(s.openai_base_url)
        self.oa_key = QLineEdit(s.openai_api_key)
        self.oa_key.setEchoMode(QLineEdit.Password)
        self.oa_model = QLineEdit(s.openai_model)
        preset = QComboBox()
        preset.addItems(["Presets...", "OpenAI", "XKiro", "OpenRouter", "Groq"])
        presets = {"OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
                   "XKiro": ("https://api.xkiro.com/v1", "qwen/qwen3.7-plus:free"),
                   "OpenRouter": ("https://openrouter.ai/api/v1", "google/gemini-2.0-flash-001"),
                   "Groq": ("https://api.groq.com/openai/v1", "meta-llama/llama-4-scout-17b-16e-instruct")}
        preset.currentTextChanged.connect(
            lambda n: (self.oa_url.setText(presets[n][0]), self.oa_model.setText(presets[n][1]),
                       self.provider.setCurrentText("openai")) if n in presets else None)
        self.key = QLineEdit(s.api_key)
        self.key.setEchoMode(QLineEdit.Password)
        self.model = QLineEdit(s.model)
        self.local_ep = QLineEdit(s.local_endpoint)
        self.local_model = QLineEdit(s.local_model)
        self.theme = QComboBox()
        self.theme.addItems(["dark", "light"])
        self.theme.setCurrentText(s.theme)
        self.base = QDoubleSpinBox()
        self.base.setRange(0, 100000)
        self.base.setValue(ctx.tracker.current_points())
        self.target = QDoubleSpinBox()
        self.target.setRange(1, 100000)
        self.target.setValue(ctx.tracker.target)
        self.interval = QSpinBox()
        self.interval.setRange(3, 600)
        self.interval.setValue(s.observe_interval_sec)
        self.timeout = QSpinBox()
        self.timeout.setRange(5, 300)
        self.timeout.setValue(s.api_timeout_sec)
        self.cdp = QLineEdit(s.cdp_url)
        self.notif = QCheckBox("Enable Windows notifications")
        self.notif.setChecked(s.notifications)
        for n, w in (("AI provider", self.provider), ("Gemini API key", self.key), ("Gemini model", self.model),
                     ("OpenAI-compatible preset", preset), ("OpenAI-compatible base URL", self.oa_url),
                     ("OpenAI-compatible API key", self.oa_key), ("OpenAI-compatible model", self.oa_model),
                     ("Local endpoint (Ollama)", self.local_ep), ("Local model", self.local_model),
                     ("Theme", self.theme), ("Current verified points", self.base),
                     ("Target points", self.target), ("Observation interval (s)", self.interval),
                     ("API timeout (s)", self.timeout), ("Browser CDP URL", self.cdp), ("", self.notif)):
            f.addRow(n, w)
        save = QPushButton("Save settings")
        save.clicked.connect(self.save)
        launch = QPushButton("Launch debuggable browser (sign in manually)")
        launch.setObjectName("secondary")
        launch.clicked.connect(self.launch)
        for b in (save, launch):
            form.addWidget(b)
        form.addWidget(label("Privacy: all data stays on this PC. Only the Gemini API key is stored (in %APPDATA%\\"
                             "ArcadePilot\\settings.json). Passwords, OTPs, tokens and cookies are never stored. "
                             "Screenshots are sent to the AI provider only when you analyze.", "muted"))
        root.addWidget(c)
        root.addStretch()

    def save(self):
        s, t = self.ctx.settings, self.ctx.tracker
        s.provider, s.api_key, s.model = self.provider.currentText(), self.key.text().strip(), self.model.text().strip()
        s.local_endpoint, s.local_model = self.local_ep.text().strip(), self.local_model.text().strip()
        s.openai_base_url, s.openai_api_key = self.oa_url.text().strip(), self.oa_key.text().strip()
        s.openai_model = self.oa_model.text().strip()
        s.observe_interval_sec, s.api_timeout_sec = self.interval.value(), self.timeout.value()
        s.cdp_url, s.notifications = self.cdp.text().strip(), self.notif.isChecked()
        s.theme = self.theme.currentText()
        t.set_base_points(t.base_points + (self.base.value() - t.current_points()))
        t.set_target(self.target.value())
        s.current_points, s.target_points = int(self.base.value()), int(self.target.value())
        s.save()
        self.ctx.notifier.enabled = s.notifications
        self.ctx.ai.set_provider(build_provider(s))
        self.ctx.observer.set_interval(s.observe_interval_sec)
        self.on_theme(s.theme)
        QMessageBox.information(self, "ArcadePilot", "Settings saved.")

    def launch(self):
        try:
            port = int(self.cdp.text().rsplit(":", 1)[-1])
            exe = cdp.launch_debuggable_browser(port, data_dir() / "browser_profile")
            QMessageBox.information(self, "ArcadePilot", f"Started {exe}.\nSign in to Google yourself in that window, "
                                                         "then tick 'Use browser integration' on Live Screen.")
        except (RuntimeError, ValueError, OSError) as e:
            QMessageBox.warning(self, "ArcadePilot", str(e))

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton,
                               QTabWidget, QTextEdit, QVBoxLayout, QWidget)

from ai.models import CopilotAnswer, ErrorExplanation
from ai.providers import AIError
from services.workers import run_async
from terminal import assistant as term
from ui.widgets import Page, card, copy_text, label


class CommandList(QWidget):
    """Commands are only ever copied to the clipboard - never executed by the app."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.detail = label("", "muted")
        self.copy_btn = QPushButton("Copy selected command")
        self.copy_btn.clicked.connect(self._copy)
        self.list.currentRowChanged.connect(self._sel)
        lay.addWidget(self.list)
        lay.addWidget(self.detail)
        lay.addWidget(self.copy_btn)
        self.items: list[tuple[str, str]] = []

    def set_items(self, items: list[tuple[str, str]]):
        self.items = items
        self.list.clear()
        for c, _ in items:
            self.list.addItem(c)
        if items:
            self.list.setCurrentRow(0)

    def _sel(self, i):
        self.detail.setText(self.items[i][1] if 0 <= i < len(self.items) else "")

    def _copy(self):
        i = self.list.currentRow()
        if 0 <= i < len(self.items):
            copy_text(self.items[i][0])
            self.detail.setText("Copied. Review it and run it yourself in your terminal.")


class CopilotPage(Page):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.addWidget(label("AI Copilot", "h1"))
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # chat
        chat = QWidget()
        cl = QVBoxLayout(chat)
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask about the lab, a gcloud command, or a Google Cloud concept...")
        self.input.returnPressed.connect(self.send)
        row = QHBoxLayout()
        self.send_btn = QPushButton("Ask")
        self.send_btn.clicked.connect(self.send)
        self.with_screen = QPushButton("Ask with current screenshot")
        self.with_screen.setObjectName("secondary")
        self.with_screen.clicked.connect(lambda: self.send(True))
        row.addWidget(self.input, 1)
        row.addWidget(self.send_btn)
        row.addWidget(self.with_screen)
        self.cmds = CommandList()
        cl.addWidget(self.chat, 3)
        cl.addLayout(row)
        cl.addWidget(label("Suggested commands (for your review):", "muted"))
        cl.addWidget(self.cmds, 2)
        tabs.addTab(chat, "Chat")

        # terminal assistant
        t = QWidget()
        tl = QVBoxLayout(t)
        self.term_status = label("", "muted")
        self.err_in = QPlainTextEdit()
        self.err_in.setPlaceholderText("Paste terminal output / error here (or use the last analyzed screenshot).")
        r = QHBoxLayout()
        b1 = QPushButton("Explain (local rules)")
        b1.clicked.connect(self.local_explain)
        b2 = QPushButton("Explain with AI")
        b2.clicked.connect(self.ai_explain)
        b3 = QPushButton("Explain error from last screenshot (AI)")
        b3.setObjectName("secondary")
        b3.clicked.connect(lambda: self.ai_explain(True))
        for b in (b1, b2, b3):
            r.addWidget(b)
        self.err_out = QTextEdit()
        self.err_out.setReadOnly(True)
        self.err_cmds = CommandList()
        for w in (self.term_status, self.err_in):
            tl.addWidget(w)
        tl.addLayout(r)
        tl.addWidget(self.err_out, 2)
        tl.addWidget(self.err_cmds, 1)
        tabs.addTab(t, "Terminal Assistant")

        # history
        h = QWidget()
        hl = QVBoxLayout(h)
        self.hist = CommandList()
        hl.addWidget(self.hist)
        tabs.addTab(h, "Command History")
        tabs.currentChanged.connect(lambda _: self.refresh())
        ctx.observer.frame_ready.connect(lambda _: self._term_state())

    def _term_state(self):
        vis = self.ctx.observer.is_terminal_visible()
        self.term_status.setText("Terminal / Cloud Shell appears visible in the observed screen." if vis
                                 else "No terminal detected in the last capture.")

    def refresh(self):
        self.hist.set_items([(c["command"], c["explanation"] or "") for c in self.ctx.db.command_history()])

    def _png(self):
        return self.ctx.observer.last_png

    def send(self, with_screen: bool = False):
        q = self.input.text().strip()
        if not q:
            return
        if not self.ctx.ai.available:
            self.chat.append("<i>No AI configured. Add a Gemini API key (or local model) in Settings.</i>")
            return
        self.input.clear()
        self.chat.append(f"<b>You:</b> {q}")
        png = self._png() if with_screen is True else None
        self.send_btn.setEnabled(False)

        def done(a: CopilotAnswer):
            self.send_btn.setEnabled(True)
            self.chat.append(f"<b>ArcadePilot:</b> {a.answer.replace(chr(10), '<br>')}")
            if a.risks:
                self.chat.append("<i>Risks: " + "; ".join(a.risks) + "</i>")
            self.cmds.set_items([(c.command, c.explanation + ("\n" + "\n".join(c.arguments) if c.arguments else ""))
                                 for c in a.commands if c.command])

        def fail(m: str):
            self.send_btn.setEnabled(True)
            self.chat.append(f"<span style='color:#e55'>Error: {m}</span>")

        run_async(lambda: self.ctx.ai.ask(q, png), done, fail)

    def local_explain(self):
        text = self.err_in.toPlainText()
        diags = term.diagnose(text)
        if not diags:
            self.err_out.setPlainText("No known pattern matched. Try 'Explain with AI'.\n\nError lines found:\n"
                                      + "\n".join(term.find_error_lines(text)))
            return
        out, cmds = [], []
        for d in diags:
            out.append(f"== {d.title} ==\n{d.explanation}\n" + "\n".join(f"  - {s}" for s in d.steps))
            if d.command:
                cmds.append((d.command, d.command_explanation))
        for ln in term.find_error_lines(text):
            self.ctx.db.log_event("error", ln)
        self.err_out.setPlainText("\n\n".join(out))
        self.err_cmds.set_items(cmds)

    def ai_explain(self, use_screen: bool = False):
        text = self.err_in.toPlainText().strip()
        png = self._png() if use_screen is True else None
        if not text and not png:
            QMessageBox.information(self, "ArcadePilot", "Paste an error or analyze a screenshot first.")
            return
        if not self.ctx.ai.available:
            self.local_explain()
            self.err_out.append("\n(No AI configured - showing local analysis.)")
            return
        self.err_out.setPlainText("Thinking...")

        def done(r: ErrorExplanation):
            self.err_out.setPlainText(
                f"{r.explanation}\n\nLikely causes:\n" + "\n".join(f"  - {x}" for x in r.likely_causes)
                + "\n\nTroubleshooting:\n" + "\n".join(f"  {i}. {x}" for i, x in enumerate(r.troubleshooting, 1))
                + f"\n\nConfidence: {r.confidence:.0%}")
            c = r.corrected_command
            self.err_cmds.set_items([(c.command, c.explanation)] if c.command else [])

        run_async(lambda: self.ctx.ai.explain_error(text or "See screenshot", png), done,
                  lambda m: self.err_out.setPlainText(f"Error: {m}"))

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QListWidget, QProgressBar, QVBoxLayout

from ui.widgets import Page, PreviewLabel, card, label


def fmt_pts(v: float) -> str:
    return f"{v:g}"


class DashboardPage(Page):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.addWidget(label("Dashboard", "h1"))

        row = QHBoxLayout()
        self.cur, self.tgt, self.rem = label("", "big"), label("", "big"), label("", "big")
        for title, w in (("Current points", self.cur), ("Target points", self.tgt), ("Remaining", self.rem)):
            c, l = card(title)
            l.addWidget(w)
            row.addWidget(c)
        root.addLayout(row)

        self.bar = QProgressBar()
        root.addWidget(self.bar)

        self.verif_banner = label("", "bannerBad")
        self.verif_banner.hide()
        root.addWidget(self.verif_banner)

        grid = QGridLayout()
        c1, l1 = card("Current activity")
        self.activity = label("None selected")
        self.daily = label("", "muted")
        self.eta = label("", "muted")
        for w in (self.activity, self.daily, self.eta):
            l1.addWidget(w)
        grid.addWidget(c1, 0, 0)

        c2, l2 = card("AI recommendations")
        self.reco = label("Run 'Analyze' on the Live Screen page for guidance.")
        l2.addWidget(self.reco)
        grid.addWidget(c2, 0, 1)

        c3, l3 = card("Live screen preview")
        self.preview = PreviewLabel(200)
        l3.addWidget(self.preview)
        grid.addWidget(c3, 1, 0, 2, 1)

        c4, l4 = card("Recent errors")
        self.errors = QListWidget()
        l4.addWidget(self.errors)
        grid.addWidget(c4, 1, 1)

        c5, l5 = card("Verification notifications")
        self.verifs = QListWidget()
        l5.addWidget(self.verifs)
        grid.addWidget(c5, 2, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        root.addLayout(grid, 1)

        ctx.observer.frame_ready.connect(lambda f: self.preview.set_image(f.image))
        ctx.observer.analysis_ready.connect(self._analysis)
        ctx.observer.paused_changed.connect(self._paused)

    def _analysis(self, a):
        parts = []
        if a.suggested_next_step:
            parts.append(f"Next step: {a.suggested_next_step}")
        for i, t in enumerate(a.click_targets[:3], 1):
            parts.append(f"{i}. {t.action} {t.label} - {t.where}")
        if a.potential_risks:
            parts.append("Risks: " + "; ".join(a.potential_risks[:3]))
        parts.append(f"Confidence: {a.confidence:.0%}")
        self.reco.setText("\n".join(parts))
        self.refresh()

    def _paused(self, paused: bool, reason: str):
        self.verif_banner.setVisible(paused)
        self.verif_banner.setText(f"HUMAN VERIFICATION REQUIRED - assistance paused. {reason}")
        self.refresh()

    def refresh(self):
        t = self.ctx.tracker
        self.cur.setText(fmt_pts(t.current_points()))
        self.tgt.setText(fmt_pts(t.target))
        self.rem.setText(fmt_pts(t.remaining()))
        self.bar.setValue(int(t.progress_fraction() * 100))
        self.bar.setFormat(f"{t.progress_fraction():.0%}")
        act = t.current_activity()
        self.activity.setText(act["name"] if act else "None in progress")
        self.daily.setText(f"Points earned today (tracked): {fmt_pts(t.points_today())}")
        mins, note = t.estimate_remaining_minutes()
        self.eta.setText(f"Estimated remaining: {mins/60:.1f} h. {note}" if mins is not None else note)
        self.errors.clear()
        for e in self.ctx.db.recent_events("error", 8):
            self.errors.addItem(e["message"][:140])
        self.verifs.clear()
        for e in self.ctx.db.recent_events("verification", 8):
            self.verifs.addItem(e["message"][:140])

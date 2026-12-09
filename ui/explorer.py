from __future__ import annotations

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView,
                               QInputDialog, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from services.workers import run_async
from ui.widgets import Page, label


class ActivityDialog(QDialog):
    def __init__(self, parent=None, data: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle("Activity")
        d = data or {}
        f = QFormLayout(self)
        self.name = QLineEdit(d.get("name", ""))
        self.kind = QLineEdit(d.get("kind", "unknown"))
        self.points = QDoubleSpinBox()
        self.points.setRange(-1, 1000)
        self.points.setSpecialValueText("unknown")
        self.points.setValue(d["points"] if d.get("points") is not None else -1)
        self.verified = QPlainTextEdit()
        self.verified.hide()
        self.diff = QSpinBox()
        self.diff.setRange(1, 5)
        self.diff.setValue(d.get("difficulty") or 3)
        self.mins = QSpinBox()
        self.mins.setRange(0, 1000)
        self.mins.setSpecialValueText("unknown")
        self.mins.setValue(d.get("est_minutes") or 0)
        self.req = QPlainTextEdit(d.get("requirements", ""))
        for n, w in (("Name", self.name), ("Type (quest/game/lab)", self.kind),
                     ("Points (only if you saw it)", self.points), ("Difficulty 1-5", self.diff),
                     ("Estimated minutes", self.mins), ("Requirements", self.req)):
            f.addRow(n, w)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def values(self) -> dict:
        p = self.points.value()
        return dict(name=self.name.text().strip(), kind=self.kind.text().strip() or "unknown",
                    points=None if p < 0 else p, verified=0 if p < 0 else 1, difficulty=self.diff.value(),
                    est_minutes=self.mins.value() or None, requirements=self.req.toPlainText())


class ActivityExplorerPage(Page):
    COLS = ["#", "Name", "Type", "Points", "Pts verified", "Difficulty", "Est. min", "Status"]

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.addWidget(label("Activity Explorer", "h1"))
        root.addWidget(label("Open the public Arcade / Skills Boost page, then press 'Discover from current screen'. "
                             "Points are stored only if visible on the page. Activities are never submitted "
                             "automatically. Ranked: short, high-value first; unknown points last.", "muted"))
        r = QHBoxLayout()
        self.disc = QPushButton("Discover from current screen (AI)")
        self.disc.clicked.connect(self.discover)
        add = QPushButton("Add manually")
        add.setObjectName("secondary")
        add.clicked.connect(self.add)
        edit = QPushButton("Edit selected")
        edit.setObjectName("secondary")
        edit.clicked.connect(self.edit)
        rm = QPushButton("Delete selected")
        rm.setObjectName("danger")
        rm.clicked.connect(self.delete)
        for b in (self.disc, add, edit, rm):
            r.addWidget(b)
        r.addStretch()
        root.addLayout(r)
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)
        self.status = label("", "muted")
        root.addWidget(self.status)

    def refresh(self):
        rows = self.ctx.tracker.ranked_pending()
        self.table.setRowCount(len(rows))
        for i, a in enumerate(rows):
            vals = [a["id"], a["name"], a["kind"], "?" if a["points"] is None else f"{a['points']:g}",
                    "yes" if a["verified"] else "no", a["difficulty"], a["est_minutes"] or "?", a["status"]]
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))

    def _selected_id(self) -> int | None:
        r = self.table.currentRow()
        return int(self.table.item(r, 0).text()) if r >= 0 else None

    def add(self):
        d = ActivityDialog(self)
        if d.exec() == QDialog.Accepted:
            v = d.values()
            try:
                if self.ctx.tracker.add_activity(**v) is None:
                    self.status.setText("Activity already exists.")
            except ValueError as e:
                QMessageBox.warning(self, "ArcadePilot", str(e))
            self.refresh()

    def edit(self):
        aid = self._selected_id()
        if aid is None:
            return
        cur = next(a for a in self.ctx.tracker.activities() if a["id"] == aid)
        d = ActivityDialog(self, cur)
        if d.exec() == QDialog.Accepted:
            self.ctx.tracker.update_activity(aid, **d.values())
            self.refresh()

    def delete(self):
        aid = self._selected_id()
        if aid is not None and QMessageBox.question(self, "Delete", "Delete this activity?") == QMessageBox.Yes:
            self.ctx.tracker.delete_activity(aid)
            self.refresh()

    def discover(self):
        obs = self.ctx.observer
        if not self.ctx.ai.available:
            QMessageBox.information(self, "ArcadePilot", "Discovery needs an AI provider. Add activities manually "
                                                         "or configure a key in Settings.")
            return
        if obs.paused:
            QMessageBox.warning(self, "ArcadePilot", "Paused for human verification. Resume on the Live Screen page.")
            return
        if obs.last_frame is None:
            QMessageBox.information(self, "ArcadePilot", "Capture a screen first on the Live Screen page.")
            return
        from vision import capture
        png, text = capture.to_png(obs.last_frame.image), obs.last_frame.page_text
        self.status.setText("Analyzing...")
        self.disc.setEnabled(False)

        def done(res):
            self.disc.setEnabled(True)
            added = 0
            for a in res.activities:
                pts = a.points if a.points_observed else None
                if self.ctx.tracker.add_activity(a.name, a.kind, pts, a.points_observed,
                                                 max(1, min(5, a.difficulty)), a.est_minutes, a.requirements):
                    added += 1
            if added:
                self.ctx.notifier.notify("activity", "New activities discovered", f"{added} added to Activity Explorer")
            self.status.setText(f"{added} new activities added. {res.notes}")
            self.refresh()

        def fail(m):
            self.disc.setEnabled(True)
            self.status.setText(f"Discovery failed: {m}")

        run_async(lambda: self.ctx.ai.discover_activities(png, text), done, fail)

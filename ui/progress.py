from __future__ import annotations

import time

from PySide6.QtWidgets import (QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QInputDialog, QDialog,
                               QDialogButtonBox, QLineEdit, QMessageBox, QProgressBar, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from ui.widgets import Page, card, label


class CompleteDialog(QDialog):
    def __init__(self, parent, default_pts):
        super().__init__(parent)
        self.setWindowTitle("Record completion")
        f = QFormLayout(self)
        f.addRow(label("Only record what you have verified (e.g. badge visible on your profile)."))
        self.pts = QDoubleSpinBox()
        self.pts.setRange(0, 1000)
        self.pts.setValue(default_pts or 0)
        self.evidence = QLineEdit()
        self.evidence.setPlaceholderText("Evidence: badge/profile URL or note (required)")
        f.addRow("Points earned", self.pts)
        f.addRow("Evidence", self.evidence)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)


class ProgressPage(Page):
    COLS = ["#", "Activity", "Status", "Points", "Time", "Evidence"]

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.addWidget(label("Progress Tracker", "h1"))
        c, l = card("Daily target")
        self.summary = label("")
        self.bar = QProgressBar()
        self.est = label("", "muted")
        for w in (self.summary, self.bar, self.est):
            l.addWidget(w)
        root.addWidget(c)
        r = QHBoxLayout()
        for text, fn, name in (("Start timing selected", self.start, None), ("Record completion", self.complete, None),
                               ("Add lab milestone", self.milestone, "secondary"),
                               ("Adjust points manually", self.adjust, "secondary")):
            b = QPushButton(text)
            if name:
                b.setObjectName(name)
            b.clicked.connect(fn)
            r.addWidget(b)
        r.addStretch()
        root.addLayout(r)
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 2)
        root.addWidget(label("Confirmed milestones", "muted"))
        self.ms = QTableWidget(0, 3)
        self.ms.setHorizontalHeaderLabels(["When", "Activity", "Milestone"])
        self.ms.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        root.addWidget(self.ms, 1)

    def _id(self):
        r = self.table.currentRow()
        return int(self.table.item(r, 0).text()) if r >= 0 else None

    def refresh(self):
        t = self.ctx.tracker
        self.summary.setText(f"{t.current_points():g} / {t.target:g} points  |  remaining {t.remaining():g}  |  "
                             f"earned today (tracked): {t.points_today():g}  |  total time: "
                             f"{t.total_time_seconds()/60:.0f} min")
        self.bar.setValue(int(t.progress_fraction() * 100))
        mins, note = t.estimate_remaining_minutes()
        self.est.setText((f"Estimated remaining: {mins/60:.1f} h. " if mins is not None else "") + note)
        rows = t.activities()
        order = {"in_progress": 0, "pending": 1, "completed": 2}
        rows.sort(key=lambda a: order.get(a["status"], 3))
        self.table.setRowCount(len(rows))
        for i, a in enumerate(rows):
            pts = "?" if a["points"] is None else f"{a['points']:g}" + ("" if a["verified"] else " (unverified)")
            vals = [a["id"], a["name"], a["status"], pts, f"{a['seconds_spent']//60} min", a["evidence"]]
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))
        ms = t.milestones()
        self.ms.setRowCount(len(ms))
        for i, m in enumerate(ms):
            for j, v in enumerate((time.strftime("%H:%M", time.localtime(m["ts"])), m["activity"], m["description"])):
                self.ms.setItem(i, j, QTableWidgetItem(v))

    def start(self):
        aid = self._id()
        if aid is not None:
            self.ctx.tracker.start_activity(aid)
            self.refresh()

    def complete(self):
        aid = self._id()
        if aid is None:
            return
        a = next(x for x in self.ctx.tracker.activities() if x["id"] == aid)
        d = CompleteDialog(self, a["points"])
        if d.exec() != QDialog.Accepted:
            return
        try:
            self.ctx.tracker.complete_activity(aid, d.evidence.text(), d.pts.value())
        except ValueError as e:
            QMessageBox.warning(self, "ArcadePilot", str(e))
            return
        t = self.ctx.tracker
        self.ctx.notifier.notify("progress", "Points update",
                                 f"{t.current_points():g}/{t.target:g} points ({t.remaining():g} to go)")
        self.refresh()

    def milestone(self):
        text, ok = QInputDialog.getText(self, "Milestone", "Which lab milestone did you complete?")
        if ok and text.strip():
            self.ctx.tracker.add_milestone(self.ctx.db.mem_get("current_activity", "General"), text.strip())
            self.ctx.notifier.notify("milestone", "Lab milestone completed", text.strip())
            self.refresh()

    def adjust(self):
        val, ok = QInputDialog.getDouble(self, "Adjust points", "Set your current verified total points:",
                                         self.ctx.tracker.current_points(), 0, 100000, 1)
        if ok:
            t = self.ctx.tracker
            t.set_base_points(t.base_points + (val - t.current_points()))
            self.refresh()

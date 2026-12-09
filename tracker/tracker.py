"""Points & activity tracker. Points only change from user-confirmed entries (no fabrication)."""
from __future__ import annotations

import time

from database.db import Database


class Tracker:
    def __init__(self, db: Database, start_points: float = 35, target: float = 100):
        self.db = db
        if not self.db.mem_get("base_points"):
            self.db.mem_set("base_points", str(start_points))
        if not self.db.mem_get("target_points"):
            self.db.mem_set("target_points", str(target))

    # ---- points
    @property
    def base_points(self) -> float:
        return float(self.db.mem_get("base_points", "0") or 0)

    def set_base_points(self, pts: float) -> None:
        self.db.mem_set("base_points", str(pts))

    @property
    def target(self) -> float:
        return float(self.db.mem_get("target_points", "100") or 100)

    def set_target(self, pts: float) -> None:
        self.db.mem_set("target_points", str(pts))

    def earned_points(self) -> float:
        r = self.db.query("SELECT COALESCE(SUM(points),0) s FROM points_log")
        return float(r[0]["s"])

    def current_points(self) -> float:
        return self.base_points + self.earned_points()

    def remaining(self) -> float:
        return max(0.0, self.target - self.current_points())

    def progress_fraction(self) -> float:
        return min(1.0, self.current_points() / self.target) if self.target else 0.0

    # ---- activities
    def add_activity(self, name: str, kind: str = "unknown", points: float | None = None,
                     verified: bool = False, difficulty: int = 3, est_minutes: int | None = None,
                     requirements: str = "") -> int | None:
        name = name.strip()
        if not name:
            raise ValueError("Activity name required")
        existing = self.db.query("SELECT id FROM activities WHERE name=? COLLATE NOCASE", (name,))
        if existing:
            return None
        cur = self.db.execute(
            "INSERT INTO activities(name,kind,points,verified,difficulty,est_minutes,requirements,created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (name, kind, points, int(verified), difficulty, est_minutes, requirements, time.time()))
        return cur.lastrowid

    def update_activity(self, aid: int, **fields) -> None:
        allowed = {"name", "kind", "points", "verified", "difficulty", "est_minutes", "requirements", "status"}
        fields = {k: v for k, v in fields.items() if k in allowed}
        if not fields:
            return
        sets = ",".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE activities SET {sets} WHERE id=?", (*fields.values(), aid))

    def delete_activity(self, aid: int) -> None:
        self.db.execute("DELETE FROM activities WHERE id=?", (aid,))

    def activities(self, status: str | None = None) -> list[dict]:
        if status:
            return self.db.query("SELECT * FROM activities WHERE status=? ORDER BY id", (status,))
        return self.db.query("SELECT * FROM activities ORDER BY id")

    def start_activity(self, aid: int) -> None:
        self.db.execute("UPDATE activities SET status='in_progress' WHERE id=?", (aid,))
        row = self.db.query("SELECT name FROM activities WHERE id=?", (aid,))
        if row:
            self.db.mem_set("current_activity", row[0]["name"])
            self.db.mem_set("current_activity_id", str(aid))

    def current_activity(self) -> dict | None:
        aid = self.db.mem_get("current_activity_id")
        if not aid:
            return None
        rows = self.db.query("SELECT * FROM activities WHERE id=? AND status='in_progress'", (int(aid),))
        return rows[0] if rows else None

    def add_time(self, aid: int, seconds: int) -> None:
        self.db.execute("UPDATE activities SET seconds_spent=seconds_spent+? WHERE id=?", (int(seconds), aid))

    def complete_activity(self, aid: int, evidence: str, points: float) -> None:
        """Requires user-supplied evidence (e.g. badge URL / text) and confirmed points."""
        if not evidence.strip():
            raise ValueError("Evidence (e.g. badge/profile URL or note) is required to record completion")
        if points < 0:
            raise ValueError("Points cannot be negative")
        row = self.db.query("SELECT status,name FROM activities WHERE id=?", (aid,))
        if not row:
            raise ValueError("Unknown activity")
        if row[0]["status"] == "completed":
            return
        now = time.time()
        self.db.execute("UPDATE activities SET status='completed',evidence=?,points=?,verified=1,completed_at=? "
                        "WHERE id=?", (evidence.strip(), points, now, aid))
        self.db.execute("INSERT INTO points_log(ts,points,note) VALUES(?,?,?)",
                        (now, points, f"Completed: {row[0]['name']}"))

    def add_manual_points(self, points: float, note: str) -> None:
        self.db.execute("INSERT INTO points_log(ts,points,note) VALUES(?,?,?)", (time.time(), points, note))

    def points_today(self) -> float:
        lt = time.localtime()
        midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
        r = self.db.query("SELECT COALESCE(SUM(points),0) s FROM points_log WHERE ts>=?", (midnight,))
        return float(r[0]["s"])

    # ---- estimation based on real data
    def estimate_remaining_minutes(self) -> tuple[float | None, str]:
        done = [a for a in self.activities("completed") if a["seconds_spent"] and a["points"]]
        if not done:
            return None, "No timed completed activities yet - estimate unavailable."
        secs = sum(a["seconds_spent"] for a in done)
        pts = sum(a["points"] for a in done)
        if pts <= 0 or secs <= 0:
            return None, "Not enough timing data."
        mins = self.remaining() * (secs / pts) / 60.0
        return mins, f"Based on {len(done)} completed activities ({secs/60:.0f} min for {pts:g} pts)."

    def total_time_seconds(self) -> int:
        r = self.db.query("SELECT COALESCE(SUM(seconds_spent),0) s FROM activities")
        return int(r[0]["s"])

    def ranked_pending(self) -> list[dict]:
        """Short, high-value activities first. Unknown points sort last."""
        rows = self.activities("pending") + self.activities("in_progress")

        def score(a):
            pts = a["points"]
            mins = a["est_minutes"] or (a["difficulty"] or 3) * 20
            if pts is None:
                return (1, 0.0)
            return (0, -(pts / max(mins, 1)))
        return sorted(rows, key=score)

    # ---- milestones
    def add_milestone(self, activity: str, description: str) -> None:
        self.db.execute("INSERT INTO milestones(ts,activity,description) VALUES(?,?,?)",
                        (time.time(), activity, description))
        self.db.log_event("milestone", f"{activity}: {description}")

    def milestones(self, activity: str | None = None) -> list[dict]:
        if activity:
            return self.db.query("SELECT * FROM milestones WHERE activity=? ORDER BY id", (activity,))
        return self.db.query("SELECT * FROM milestones ORDER BY id")

"""Where checks and reports are kept: one SQLite file and a folder of pictures and videos."""

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS night_checks (
    id TEXT PRIMARY KEY,
    pattern TEXT NOT NULL,
    width_m REAL NOT NULL,
    max_gap_m REAL NOT NULL,
    practice INTEGER NOT NULL,
    asked_at TEXT NOT NULL,
    received_at TEXT,
    outcome TEXT,
    reason TEXT
);
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    accuracy_m REAL,
    place TEXT NOT NULL,
    note TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'reported',
    received_at TEXT NOT NULL,
    seen TEXT,
    seen_score REAL,
    seen_area TEXT
);
"""
# Added after the first version, so older databases may not have them.
NEWER_COLUMNS = {"seen": "TEXT", "seen_score": "REAL", "seen_area": "TEXT"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        for name in ("reports", "night-checks"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db:
            db.executescript(SCHEMA)
            have = {row["name"] for row in db.execute("PRAGMA table_info(reports)")}
            for name, kind in NEWER_COLUMNS.items():
                if name not in have:
                    db.execute(f"ALTER TABLE reports ADD COLUMN {name} {kind}")

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.folder / "pratyaksh.db", timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def ask_for_check(self, pattern: tuple[int, ...], width_m: float, max_gap_m: float, practice: bool) -> str:
        check_id = uuid.uuid4().hex
        with closing(self._open()) as db, db:
            db.execute(
                "INSERT INTO night_checks (id, pattern, width_m, max_gap_m, practice, asked_at) VALUES (?, ?, ?, ?, ?, ?)",
                (check_id, "".join(map(str, pattern)), width_m, max_gap_m, practice, now()),
            )
        return check_id

    def find_check(self, check_id: str) -> sqlite3.Row | None:
        with closing(self._open()) as db:
            return db.execute("SELECT * FROM night_checks WHERE id = ?", (check_id,)).fetchone()

    def claim_check(self, check_id: str) -> bool:
        """Marks the one video this check may receive. False if a video already came."""
        with closing(self._open()) as db, db:
            done = db.execute(
                "UPDATE night_checks SET received_at = ? WHERE id = ? AND received_at IS NULL", (now(), check_id)
            )
            return done.rowcount == 1

    def finish_check(self, check_id: str, outcome: str, reason: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("UPDATE night_checks SET outcome = ?, reason = ? WHERE id = ?", (outcome, reason, check_id))

    def add_report(
        self, report_id: str, kind: str, latitude: float | None, longitude: float | None, accuracy_m: float | None, place: str, note: str
    ) -> None:
        with closing(self._open()) as db, db:
            db.execute(
                "INSERT INTO reports (id, kind, latitude, longitude, accuracy_m, place, note, received_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (report_id, kind, latitude, longitude, accuracy_m, place, note, now()),
            )

    def add_sight(self, report_id: str, seen: str, score: float, area: tuple[float, ...] | None) -> None:
        """What the photo check saw. It is kept beside what the person said, and never replaces it."""
        with closing(self._open()) as db, db:
            db.execute(
                "UPDATE reports SET seen = ?, seen_score = ?, seen_area = ? WHERE id = ?",
                (seen, score, json.dumps(area) if area else None, report_id),
            )

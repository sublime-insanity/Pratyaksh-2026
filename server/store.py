"""Where checks and reports are kept: one SQLite file and a folder of pictures and videos."""

import json
import sqlite3
import uuid
from contextlib import closing
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from .clock import Clock, real_clock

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
CREATE TABLE IF NOT EXISTS sites (
    id TEXT PRIMARY KEY,
    record_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    contractor TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    width_m REAL NOT NULL,
    max_gap_m REAL NOT NULL,
    deadline TEXT NOT NULL,
    depth_m REAL NOT NULL,
    in_lane INTEGER NOT NULL,
    lit INTEGER NOT NULL,
    example INTEGER NOT NULL,
    first_night TEXT NOT NULL,
    closed INTEGER NOT NULL DEFAULT 0,
    place TEXT NOT NULL DEFAULT 'confirmed',  -- 'missing', 'sent' by the crew, or 'confirmed' by an engineer
    accuracy_m REAL  -- how well the crew's phone knew the place
);
-- Who did what, and when. Rows are only ever added.
CREATE TABLE IF NOT EXISTS actions (
    number INTEGER PRIMARY KEY,
    target TEXT NOT NULL,
    what TEXT NOT NULL,
    night TEXT NOT NULL,
    officer TEXT NOT NULL,
    note TEXT NOT NULL,
    at TEXT NOT NULL
);
"""
# Added after the first version, so older databases may not have them.
NEWER_COLUMNS = {
    "reports": {"seen": "TEXT", "seen_score": "REAL", "seen_area": "TEXT", "example": "INTEGER NOT NULL DEFAULT 0"},
    "night_checks": {"site_id": "TEXT"},
}


class Store:
    def __init__(self, folder: Path, clock: Clock = real_clock) -> None:
        self.folder, self.clock = folder, clock
        for name in ("reports", "night-checks", "fixes"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db:
            db.executescript(SCHEMA)
            for table, columns in NEWER_COLUMNS.items():
                have = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
                for name, kind in columns.items():
                    if name not in have:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
            self._allow_sites_without_a_place(db)

    def _allow_sites_without_a_place(self, db: sqlite3.Connection) -> None:
        """Older databases insist on a location. SQLite can't relax that, so the sites are copied into a new table, all or nothing."""
        columns = {row["name"]: row["notnull"] for row in db.execute("PRAGMA table_info(sites)")}
        if not columns["latitude"]:
            return
        new_table = next(part for part in SCHEMA.split(";") if "TABLE IF NOT EXISTS sites" in part)
        names = ", ".join(columns)
        db.execute("BEGIN IMMEDIATE")
        with db:
            db.execute("ALTER TABLE sites RENAME TO older_sites")
            db.execute(new_table)
            db.execute(f"INSERT INTO sites ({names}) SELECT {names} FROM older_sites")
            db.execute("DROP TABLE older_sites")

    def now(self) -> str:
        return self.clock().isoformat()

    def _all(self, question: str, *values: object) -> list[sqlite3.Row]:
        with closing(self._open()) as db:
            return db.execute(question, values).fetchall()

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.folder / "pratyaksh.db", timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def ask_for_check(self, pattern: tuple[int, ...], width_m: float, max_gap_m: float, site_id: str | None = None) -> str:
        """Without a site it is a practice check, which never counts for anything."""
        check_id = uuid.uuid4().hex
        with closing(self._open()) as db, db:
            db.execute(
                "INSERT INTO night_checks (id, pattern, width_m, max_gap_m, practice, asked_at, site_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (check_id, "".join(map(str, pattern)), width_m, max_gap_m, site_id is None, self.now(), site_id),
            )
        return check_id

    def find_check(self, check_id: str) -> sqlite3.Row | None:
        with closing(self._open()) as db:
            return db.execute("SELECT * FROM night_checks WHERE id = ?", (check_id,)).fetchone()

    def claim_check(self, check_id: str) -> bool:
        """Marks the one video this check may receive. False if a video already came."""
        with closing(self._open()) as db, db:
            done = db.execute(
                "UPDATE night_checks SET received_at = ? WHERE id = ? AND received_at IS NULL", (self.now(), check_id)
            )
            return done.rowcount == 1

    def finish_check(self, check_id: str, outcome: str, reason: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("UPDATE night_checks SET outcome = ?, reason = ? WHERE id = ?", (outcome, reason, check_id))

    def add_report(
        self, report_id: str, kind: str, latitude: float | None, longitude: float | None, accuracy_m: float | None, place: str, note: str, example: bool = False
    ) -> None:
        with closing(self._open()) as db, db:
            db.execute(
                "INSERT INTO reports (id, kind, latitude, longitude, accuracy_m, place, note, received_at, example) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (report_id, kind, latitude, longitude, accuracy_m, place, note, self.now(), example),
            )

    def add_sight(self, report_id: str, seen: str, score: float, area: tuple[float, ...] | None) -> None:
        """What the photo check saw. It is kept beside what the person said, and never replaces it."""
        with closing(self._open()) as db, db:
            db.execute(
                "UPDATE reports SET seen = ?, seen_score = ?, seen_area = ? WHERE id = ?",
                (seen, score, json.dumps(area) if area else None, report_id),
            )

    def open_reports(self) -> list[sqlite3.Row]:
        return self._all("SELECT * FROM reports WHERE status IN ('reported', 'confirmed') ORDER BY received_at DESC")

    def move_report(self, report_id: str, before: Iterable[str], after: str, officer: str, night: date, note: str = "") -> bool:
        """Changes the status and records who did it, both or neither. False if the report isn't in one of the earlier statuses."""
        before = list(before)
        with closing(self._open()) as db, db:
            marks = ", ".join("?" * len(before))
            done = db.execute(f"UPDATE reports SET status = ? WHERE id = ? AND status IN ({marks})", (after, report_id, *before))
            if done.rowcount:
                self._add_action(db, report_id, after, officer, night, note)
            return done.rowcount == 1

    def add_site(self, site: dict, officer: str, night: date) -> str:
        """`site` holds the columns the engineer filled in."""
        row = {"id": uuid.uuid4().hex, "record_key": uuid.uuid4().hex, **site}
        with closing(self._open()) as db, db:
            db.execute(f"INSERT INTO sites ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))
            self._add_action(db, row["id"], "added", officer, night)
        return row["id"]

    def open_sites(self) -> list[sqlite3.Row]:
        return self._all("SELECT * FROM sites WHERE closed = 0")

    def find_site(self, site_id: str) -> sqlite3.Row | None:
        return next(iter(self._all("SELECT * FROM sites WHERE id = ?", site_id)), None)

    def site_for_crew(self, record_key: str) -> sqlite3.Row | None:
        return next(iter(self._all("SELECT * FROM sites WHERE record_key = ?", record_key)), None)

    def place_site(self, site_id: str, latitude: float, longitude: float, accuracy_m: float | None, officer: str | None, night: date) -> bool:
        """The crew's phone may send a place until an engineer confirms one. An engineer can always set it. False if it couldn't change."""
        place, what, open_to = ("confirmed", "placed", "") if officer else ("sent", "located", " AND place != 'confirmed'")
        with closing(self._open()) as db, db:
            done = db.execute(
                f"UPDATE sites SET latitude = ?, longitude = ?, accuracy_m = ?, place = ? WHERE id = ? AND closed = 0{open_to}",
                (latitude, longitude, accuracy_m, place, site_id),
            )
            if done.rowcount:
                self._add_action(db, site_id, what, officer or "the crew", night, f"{latitude:.6f}, {longitude:.6f}")
            return done.rowcount == 1

    def close_site(self, site_id: str, officer: str, night: date) -> bool:
        with closing(self._open()) as db, db:
            done = db.execute("UPDATE sites SET closed = 1 WHERE id = ? AND closed = 0", (site_id,))
            if done.rowcount:
                self._add_action(db, site_id, "closed", officer, night)
            return done.rowcount == 1

    def checks_of(self, site_id: str) -> list[sqlite3.Row]:
        return self._all("SELECT * FROM night_checks WHERE site_id = ? AND received_at IS NOT NULL ORDER BY received_at", site_id)

    def add_action(self, target: str, what: str, officer: str, night: date, note: str = "") -> None:
        with closing(self._open()) as db, db:
            self._add_action(db, target, what, officer, night, note)

    def _add_action(self, db: sqlite3.Connection, target: str, what: str, officer: str, night: date, note: str = "") -> None:
        db.execute(
            "INSERT INTO actions (target, what, night, officer, note, at) VALUES (?, ?, ?, ?, ?, ?)",
            (target, what, night.isoformat(), officer, note, self.now()),
        )

    def actions_on(self, target: str) -> list[sqlite3.Row]:
        return self._all("SELECT * FROM actions WHERE target = ? ORDER BY number", target)

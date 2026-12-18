"""Application facade, transactional event fan-out, and SQLite persistence."""
import sqlite3
from dataclasses import dataclass

from triage import evaluate
from workflow import STATES

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL,
    evidence TEXT NOT NULL, privileged INTEGER NOT NULL, base TEXT NOT NULL,
    priority TEXT NOT NULL, advice TEXT NOT NULL, status TEXT NOT NULL,
    updated TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
    stage TEXT NOT NULL, note TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS mail (
    case_id INTEGER PRIMARY KEY REFERENCES cases(id),
    status TEXT NOT NULL, attempts INTEGER NOT NULL
);
"""


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@dataclass(frozen=True)
class Event:
    case_id: int
    stage: str
    priority: str
    note: str


class EventBus:
    def __init__(self, *subscribers):
        self.subscribers = subscribers

    def publish(self, db, event):
        for subscriber in self.subscribers:
            subscriber.update(db, event)


class Timeline:
    def update(self, db, event):
        db.execute("INSERT INTO events(case_id,stage,note) VALUES (?,?,?)",
                   (event.case_id, event.stage, event.note))


class DemoMail:
    """A local outbox. Simulate one failure on urgent intake when requested."""

    def __init__(self, fail_first=False):
        self.fail_first = fail_first

    def update(self, db, event):
        if event.priority in ("High", "Critical") and event.stage == "New":
            db.execute("INSERT INTO mail(case_id,status,attempts) VALUES (?,?,1)",
                       (event.case_id, "Failed" if self.fail_first else "Sent"))


class Desk:
    """Facade used by HTTP routes and by the demo data importer."""

    def __init__(self, db, bus=None):
        self.db = db
        self.bus = bus or EventBus(Timeline(), DemoMail())

    def report(self, title, kind, value, privileged=False):
        title = title.strip()
        if not 1 <= len(title) <= 90:
            raise ValueError("Enter a title with 1 to 90 characters.")
        finding, priority = evaluate(kind, value, privileged)
        with self.db:
            case_id = self.db.execute(
                """INSERT INTO cases(title,kind,evidence,privileged,base,priority,advice,status)
                   VALUES (?,?,?,?,?,?,?,'New')""",
                (title, kind, finding.evidence, privileged, finding.base, priority, finding.advice)
            ).lastrowid
            self.bus.publish(self.db, Event(case_id, "New", priority, finding.evidence))
        return case_id

    def advance(self, case_id, expected, note):
        note = note.strip()
        if len(note) > 300:
            raise ValueError("Keep the note under 301 characters.")
        with self.db:
            row = self.db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
            if not row or row["status"] != expected:
                raise ValueError("This incident changed. Check its current status.")
            stage, detail = STATES[expected].advance(note)
            write = self.db.execute(
                "UPDATE cases SET status=?,updated=CURRENT_TIMESTAMP WHERE id=? AND status=?",
                (stage, case_id, expected))
            if write.rowcount != 1:
                raise ValueError("Another update was saved first.")
            self.bus.publish(self.db, Event(case_id, stage, row["priority"], detail))

    def retry(self, case_id):
        with self.db:
            result = self.db.execute(
                "UPDATE mail SET status='Sent',attempts=attempts+1 WHERE case_id=? AND status='Failed'",
                (case_id,))
            if result.rowcount != 1:
                raise ValueError("Only failed notifications can be retried.")

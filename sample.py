"""Fictional records for the separate demo workspace. No network operations."""
from datetime import datetime, timedelta, timezone
from random import Random
from service import Desk, DemoMail, EventBus, Timeline

# Number of new reports per local calendar day, oldest first.
VOLUME = [7, 4, 8, 6, 9, 6, 5, 8, 11, 6, 9, 5, 7, 4, 10, 8,
          5, 9, 7, 13, 8, 6, 11, 9, 15, 10, 7, 12, 8, 10]
SCENARIOS = [
    ("phishing", "received", "Suspicious meeting invitation"),
    ("phishing", "clicked", "Shared document link opened"),
    ("phishing", "submitted", "Credentials submitted on a lookalike site"),
    ("phishing", "clicked", "Unverified password reset link opened"),
    ("phishing", "received", "Unexpected invoice email"),
    ("brute_force", "6", "Unrecognized login attempts"),
    ("brute_force", "64", "Failed sign-ins on finance portal"),
    ("brute_force", "27", "Repeated VPN login failures"),
    ("brute_force", "112", "Sign-in failures on remote desktop"),
    ("malware", "blocked", "File quarantined by endpoint protection"),
    ("malware", "detected", "Suspicious attachment detected"),
    ("malware", "executed", "Untrusted executable on a workstation"),
    ("unauthorized_access", "unusual", "New device on the customer portal"),
    ("unauthorized_access", "confirmed", "Unauthorized access to shared files"),
]
# Title, category, evidence, privileged account, number of completed transitions.
RECENT = [
    ("Suspicious email attachment blocked", "malware", "blocked", False, 3),
    ("Sign-in from an unknown device", "unauthorized_access", "unusual", False, 1),
    ("Malware detected on FIN-WS-04", "malware", "executed", False, 2),
    ("Repeated VPN login failures", "brute_force", "26", False, 1),
    ("Admin credentials entered on a fake login page", "phishing", "submitted", True, 0),
]
NOTES = ["Reviewed the initial alert.", "Restricted the affected resource.",
         "Verified recovery with the owner."]


def utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def seed(db):
    """Use the regular write path, then place synthetic event times in the past."""
    rng = Random(17)
    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    desk = Desk(db)
    faulty = Desk(db, EventBus(Timeline(), DemoMail(fail_first=True)))
    for offset, count in enumerate(VOLUME):
        age = len(VOLUME) - 1 - offset
        start = today - timedelta(days=age)
        until = now if age == 0 else start + timedelta(days=1)
        for n in range(count):
            created = start + (until - start) * ((n + 0.7) / count)
            if age == 0 and n >= count - len(RECENT):
                title, kind, value, privileged, steps = RECENT[n - count]
            else:
                kind, value, title = rng.choice(SCENARIOS)
                title += f" · {rng.choice(['HR', 'OPS', 'IT', 'FIN'])}-{rng.randrange(1, 40):02}"
                privileged = rng.random() < .24
                steps = 3 if age > 4 or rng.random() < .58 else rng.randrange(3)
            writer = faulty if age == 0 and n == count - 3 else desk
            key = writer.report(title, kind, value, privileged)
            for stage, note in list(zip(("New", "Investigating", "Contained"), NOTES))[:steps]:
                desk.advance(key, stage, note)
            gap = min(timedelta(minutes=rng.randint(10, 130)), (now - created) / 4)
            with db:
                for i, stage in enumerate(["New", "Investigating", "Contained", "Resolved"][:steps+1]):
                    db.execute("UPDATE events SET created=? WHERE case_id=? AND stage=?",
                               (utc(created + gap * i), key, stage))
                db.execute("UPDATE cases SET updated=? WHERE id=?", (utc(created + steps * gap), key))

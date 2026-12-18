"""Shared read model. A report belongs to its creation day even after closure."""
from datetime import date, timedelta
from triage import INTAKES

LEVELS = ("Critical", "High", "Medium", "Low")
RANGES = (7, 14, 30)


def load_cases(db):
    return db.execute("""
        SELECT c.*, e.created, date(e.created, 'localtime') AS day
        FROM cases c JOIN events e ON c.id=e.case_id AND e.stage='New'
        ORDER BY e.created DESC, c.id DESC
    """).fetchall()


def within(rows, days):
    if not days:
        return rows
    first = (date.today() - timedelta(days=days-1)).isoformat()
    return [r for r in rows if first <= r["day"] <= date.today().isoformat()]


def summary(db, days):
    dates = [(date.today() - timedelta(days=i)).isoformat() for i in reversed(range(days))]
    cases = within(load_cases(db), days)
    received = dict.fromkeys(dates, 0)
    by_type = dict.fromkeys(INTAKES, 0)
    by_level = {level: dict.fromkeys(dates, 0) for level in LEVELS}
    active = dict.fromkeys(LEVELS, 0)
    for c in cases:
        received[c["day"]] += 1
        by_level[c["priority"]][c["day"]] += 1
        by_type[c["kind"]] += 1
        if c["status"] != "Resolved":
            active[c["priority"]] += 1
    urgent = [by_level["Critical"][d] + by_level["High"][d] for d in dates]
    stats = {level: dict(total=sum(series.values()), active=active[level],
                         bars=list(series.values())) for level, series in by_level.items()}
    series = dict(dates=dates, received=list(received.values()), urgent=urgent,
                  categories=list(by_type.values()))
    return dict(cases=cases[:5], stats=stats, by_type=by_type, total=len(cases), chart=series)

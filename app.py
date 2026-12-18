"""Run with python app.py and open http://127.0.0.1:5050/."""
import secrets
from pathlib import Path
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from service import connect, SCHEMA, Desk
from triage import INTAKES
from workflow import STATES
from overview import LEVELS, RANGES, summary, load_cases, within
from sample import seed


def create_app(database=None, demo=True):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=8192,
                      SESSION_COOKIE_SAMESITE="Strict")
    root = Path(app.instance_path)
    root.mkdir(exist_ok=True)
    # Keep the first release's database independent from synthetic history.
    paths = {"local": Path(database) if database else root / "sentinel.sqlite"}
    if demo:
        paths["demo"] = paths["local"].with_name("sentinel-demo.sqlite")
    for name, path in paths.items():
        db = connect(path)
        try:
            db.executescript(SCHEMA)
            if name == "demo" and not db.execute("SELECT 1 FROM cases LIMIT 1").fetchone():
                # Publish the sample in one pass so a restart cannot leave a partial set.
                memory = connect(":memory:")
                try:
                    memory.executescript(SCHEMA)
                    seed(memory)
                    memory.backup(db)
                finally:
                    memory.close()
        finally:
            db.close()

    @app.before_request
    def prepare():
        if request.endpoint == "static":
            return
        if "token" not in session:
            session["token"] = secrets.token_hex(24)
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400, "Workspace or session changed. Refresh the page and try again.")
        g.source = session.get("source", "demo" if demo else "local")
        g.db = connect(paths[g.source])
        g.desk = Desk(g.db)

    @app.teardown_request
    def close(error):
        if "db" in g:
            g.db.close()

    @app.context_processor
    def shared():
        failures = g.db.execute("SELECT count(*) FROM mail WHERE status='Failed'").fetchone()[0]
        return dict(types=INTAKES, states=STATES, levels=LEVELS, ranges=RANGES,
                    failures=failures, can_switch=demo)

    @app.post("/workspace")
    def switch():
        name = request.form.get("source")
        if name not in paths:
            abort(400)
        session["source"] = name
        session["token"] = secrets.token_hex(24)
        return redirect(url_for("dashboard"), 303)

    @app.get("/")
    def dashboard():
        days = request.args.get("days", 14, type=int)
        if days not in RANGES:
            days = 14
        return render_template("dashboard.html", days=days, **summary(g.db, days))

    @app.get("/incidents")
    def incidents():
        days = request.args.get("days", 0, type=int)
        days = days if days in RANGES else 0
        rows = within(load_cases(g.db), days)
        for field, choices in [("kind", INTAKES), ("priority", LEVELS), ("status", STATES)]:
            value = request.args.get(field)
            if value in choices:
                rows = [r for r in rows if r[field] == value]
        query = request.args.get("q", "").strip().casefold()
        if query:
            rows = [r for r in rows if query in f"INC-{r['id']:03d} {r['title']}".casefold()]
        pages = max(1, (len(rows) + 11) // 12)
        page = min(pages, max(1, request.args.get("page", 1, type=int)))
        params = {k: request.args[k] for k in ("q", "kind", "priority", "status", "days") if k in request.args}
        return render_template("index.html", cases=rows[(page-1)*12:page*12],
                               total=len(rows), days=days, page=page, pages=pages, params=params)

    @app.get("/case/<int:key>")
    def detail(key):
        case = g.db.execute("SELECT * FROM cases WHERE id=?", (key,)).fetchone()
        if case is None:
            abort(404)
        events = g.db.execute("SELECT * FROM events WHERE case_id=? ORDER BY id DESC",
                              (key,)).fetchall()
        mail = g.db.execute("SELECT status FROM mail WHERE case_id=?", (key,)).fetchone()
        return render_template("case.html", c=case, events=events, mail=mail)

    @app.post("/report")
    def report():
        data = request.form
        try:
            kind = data.get("kind")
            if kind not in INTAKES:
                raise ValueError("Select an incident type.")
            value = data.get(INTAKES[kind].field, "")
            key = g.desk.report(data.get("title", ""), kind, value, "privileged" in data)
        except ValueError as err:
            flash(str(err))
            return redirect(url_for("incidents"), 303)
        return redirect(url_for("detail", key=key), 303)

    @app.post("/case/<int:key>/advance")
    def advance(key):
        try:
            g.desk.advance(key, request.form.get("expected"), request.form.get("note", ""))
        except ValueError as err:
            flash(str(err))
        return redirect(url_for("detail", key=key), 303)

    @app.get("/notifications")
    def notifications():
        rows = g.db.execute("""SELECT m.*, c.title, c.priority, e.created FROM mail m
                             JOIN cases c ON m.case_id=c.id
                             JOIN events e ON e.case_id=c.id AND e.stage='New'
                             ORDER BY m.status='Failed' DESC, c.id DESC""").fetchall()
        if request.args.get("filter") == "failed":
            rows = [r for r in rows if r["status"] == "Failed"]
        return render_template("mail.html", rows=rows)

    @app.post("/notifications/<int:key>/retry")
    def retry(key):
        try:
            g.desk.retry(key)
        except ValueError as err:
            flash(str(err))
        return redirect(url_for("notifications"), 303)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5050)

"""Run with python app.py and open http://127.0.0.1:5050/."""
import os
import secrets
from pathlib import Path
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from service import connect, SCHEMA, Desk, EventBus, Timeline, DemoMail
from triage import INTAKES
from workflow import STATES


def seed(db):
    desk = Desk(db)
    first = desk.report("Unrecognized login attempts", "brute_force", "16")
    desk.advance(first, "New", "Review access records.")
    desk.advance(first, "Investigating", "Locked the affected test account.")
    desk.advance(first, "Contained", "Owner confirmed access was restored.")
    desk.report("Suspicious meeting invitation", "phishing", "received")
    test = Desk(db, EventBus(Timeline(), DemoMail(fail_first=True)))
    key = test.report("Failed sign-ins on finance portal", "brute_force", "86")
    desk.advance(key, "New", "Review sign-in history.")
    desk.advance(key, "Investigating", "Temporarily restricted access.")
    desk.report("Shared document link opened", "phishing", "clicked")
    key = desk.report("Repeated VPN login failures", "brute_force", "32", True)
    desk.advance(key, "New", "Checking the account owner's activity.")
    desk.report("Admin credentials entered on a fake login page", "phishing", "submitted", True)


def create_app(database=None, demo=True):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=8192,
                      SESSION_COOKIE_SAMESITE="Strict")
    Path(app.instance_path).mkdir(exist_ok=True)
    path = database or os.path.join(app.instance_path, "sentinel.sqlite")
    db = connect(path)
    try:
        db.executescript(SCHEMA)
        if demo and not db.execute("SELECT 1 FROM cases LIMIT 1").fetchone():
            seed(db)
    finally:
        db.close()

    @app.before_request
    def prepare():
        if request.endpoint == "static":
            return
        if "token" not in session:
            session["token"] = secrets.token_hex(24)
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400, "Refresh this page and submit the form again.")
        g.db = connect(path)
        g.desk = Desk(g.db)

    @app.teardown_request
    def close(error):
        if "db" in g:
            g.db.close()

    @app.get("/")
    @app.get("/case/<int:key>")
    def index(key=None):
        cases = g.db.execute("SELECT * FROM cases ORDER BY id DESC").fetchall()
        selected = next((c for c in cases if c["id"] == key), None)
        if key is not None and not selected:
            abort(404)
        if cases and not selected:
            selected = cases[0]
        events = []
        if selected:
            events = g.db.execute("SELECT * FROM events WHERE case_id=? ORDER BY id DESC",
                                  (selected["id"],)).fetchall()
        return render_template("index.html", cases=cases, current=selected,
                               states=STATES, types=INTAKES, events=events)

    @app.post("/report")
    def report():
        data = request.form
        try:
            kind = data.get("kind")
            value = data.get("interaction" if kind == "phishing" else "attempts", "")
            key = g.desk.report(data.get("title", ""), kind, value, "privileged" in data)
        except ValueError as err:
            flash(str(err))
            return redirect(url_for("index"), 303)
        return redirect(url_for("index", key=key), 303)

    @app.post("/case/<int:key>/advance")
    def advance(key):
        try:
            g.desk.advance(key, request.form.get("expected"), request.form.get("note", ""))
        except ValueError as err:
            flash(str(err))
        return redirect(url_for("index", key=key), 303)

    @app.get("/notifications")
    def notifications():
        rows = g.db.execute("""SELECT m.*, c.title, c.priority FROM mail m
                             JOIN cases c ON m.case_id = c.id ORDER BY c.id DESC""").fetchall()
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

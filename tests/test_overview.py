"""Exercise new example products, time windows and workspace isolation."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from app import create_app
from overview import summary
from service import Desk, connect, SCHEMA
from triage import assess


class AdditionalProducts(unittest.TestCase):
    def test_endpoint_outcomes(self):
        for outcome, level in [("blocked", "Low"), ("detected", "Medium"), ("executed", "High")]:
            self.assertEqual(assess("malware", outcome)[0], level)
        self.assertEqual(assess("malware", "executed", True)[0], "Critical")

    def test_access_outcomes(self):
        for outcome, level in [("denied", "Low"), ("unusual", "Medium"), ("confirmed", "High")]:
            self.assertEqual(assess("unauthorized_access", outcome)[0], level)
        self.assertEqual(assess("unauthorized_access", "unusual", True)[0], "High")

    def test_unknown_signals(self):
        for kind in ("unauthorized_access", "malware"):
            with self.assertRaises(ValueError):
                assess(kind, "unknown")


class OverviewTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.db.executescript(SCHEMA)
        self.addCleanup(self.db.close)
        self.desk = Desk(self.db)

    def test_empty(self):
        s = summary(self.db, 14)
        self.assertEqual(s["total"], 0)
        self.assertEqual(s["chart"]["received"], [0] * 14)

    def test_creation_date_window_and_counts(self):
        self.desk.report("Urgent", "malware", "executed", True)
        self.desk.report("Login", "unauthorized_access", "unusual")
        key = self.desk.report("Prior", "brute_force", "5")
        earlier = (datetime.now() - timedelta(days=7)).astimezone().timestamp()
        with self.db:
            self.db.execute("UPDATE events SET created=datetime(?, 'unixepoch') WHERE case_id=?",
                            (earlier, key))
        self.desk.advance(key, "New", "Checked")
        s = summary(self.db, 7)
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["chart"]["urgent"][-1], 1)
        self.assertEqual(s["by_type"]["malware"], 1)
        self.assertEqual(sum(s["chart"]["received"]), sum(s["chart"]["categories"]))
        self.assertEqual(summary(self.db, 14)["total"], 3)

    def test_resolution_reduces_only_open_count(self):
        key = self.desk.report("Test", "malware", "detected")
        for state in ("New", "Investigating", "Contained"):
            self.desk.advance(key, state, "Verified")
        medium = summary(self.db, 30)["stats"]["Medium"]
        self.assertEqual((medium["total"], medium["active"]), (1, 0))


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sentinel.sqlite"
        db = connect(self.path)
        db.executescript(SCHEMA)
        Desk(db).report("First version example", "phishing", "received")
        Desk(db).report("Different record", "brute_force", "84")
        db.close()
        self.client = create_app(self.path).test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.old_token = session["token"]

    def select_local(self):
        return self.client.post("/workspace", data={"source": "local", "token": self.old_token},
                                follow_redirects=True)

    def test_isolation_and_previous_records(self):
        self.assertNotIn(b"First version example", self.client.get("/incidents?q=First").data)
        self.assertIn(b"First version example", self.select_local().data)
        self.assertNotIn(b"Admin credentials", self.client.get("/").data)
        self.assertEqual(self.client.post("/case/1/advance",
                         data={"token": self.old_token, "expected": "New"}).status_code, 400)

    def test_combined_filters(self):
        self.select_local()
        page = self.client.get("/incidents?days=7&status=New&kind=phishing&priority=Low&q=INC-001")
        self.assertIn(b"First version example", page.data)
        self.assertNotIn(b"Different record", page.data)
        self.assertIn(b"No matching", self.client.get("/incidents?kind=phishing&priority=High").data)

import unittest
from service import connect, SCHEMA, Desk, DemoMail, Timeline, EventBus


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.desk = Desk(self.db)
        self.case = self.desk.report("Demo", "phishing", "submitted", True)

    def stages(self):
        return [r[0] for r in self.db.execute("SELECT stage FROM events ORDER BY id")]

    def test_workflow(self):
        self.desk.advance(self.case, "New", "")
        self.desk.advance(self.case, "Investigating", "Restricted affected account")
        self.desk.advance(self.case, "Contained", "Confirmed recovery")
        with self.assertRaises(ValueError):
            self.desk.advance(self.case, "Resolved", "Again")
        self.assertEqual(self.stages(), ["New", "Investigating", "Contained", "Resolved"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM mail").fetchone()[0], 1)

    def test_stale_request(self):
        self.desk.advance(self.case, "New", "")
        with self.assertRaises(ValueError):
            self.desk.advance(self.case, "New", "")
        self.assertEqual(len(self.stages()), 2)

    def test_reject_skip_and_missing_evidence(self):
        with self.assertRaises(ValueError):
            self.desk.advance(self.case, "Contained", "Skip")
        self.desk.advance(self.case, "New", "")
        with self.assertRaises(ValueError):
            self.desk.advance(self.case, "Investigating", "  ")
        self.assertEqual(len(self.stages()), 2)

    def test_observers(self):
        self.desk.report("Minor", "brute_force", "4")
        self.assertEqual(len(self.stages()), 2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM mail").fetchone()[0], 1)

    def test_retry(self):
        desk = Desk(self.db, EventBus(Timeline(), DemoMail(fail_first=True)))
        key = desk.report("Test", "brute_force", "50")
        desk.retry(key)
        result = self.db.execute("SELECT status,attempts FROM mail WHERE case_id=?", (key,))
        self.assertEqual(tuple(result.fetchone()), ("Sent", 2))
        with self.assertRaises(ValueError):
            desk.retry(key)

    def test_transaction(self):
        class Broken:
            def update(self, db, event):
                raise RuntimeError("forced observer failure")
        desk = Desk(self.db, EventBus(Timeline(), Broken()))
        with self.assertRaises(RuntimeError):
            desk.advance(self.case, "New", "")
        self.assertEqual(self.stages(), ["New"])
        self.assertEqual(self.db.execute("SELECT status FROM cases").fetchone()[0], "New")

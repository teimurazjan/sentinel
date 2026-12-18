from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from app import create_app


class WebTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "demo.sqlite"
        self.client = create_app(self.path, demo=False).test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.token = session["token"]

    def test_form_and_persistence(self):
        data = dict(token=self.token, title="<b>Demo</b>", kind="phishing",
                    interaction="submitted", privileged="on")
        page = self.client.post("/report", data=data, follow_redirects=True)
        self.assertIn(b"&lt;b&gt;Demo&lt;/b&gt;", page.data)
        self.assertIn(b"Critical", page.data)
        fresh = create_app(self.path, demo=False).test_client()
        self.assertIn(b"Demo", fresh.get("/notifications").data)

    def test_reject_missing_token(self):
        self.assertEqual(self.client.post("/report", data={}).status_code, 400)

    def test_invalid_report(self):
        data = dict(token=self.token, title="Example", kind="brute_force", attempts="-1")
        page = self.client.post("/report", data=data, follow_redirects=True)
        self.assertIn(b"whole number", page.data)
        self.assertEqual(self.client.get("/case/1").status_code, 404)

import unittest
from triage import assess


class RiskTests(unittest.TestCase):
    def test_boundaries(self):
        for count, risk in [(1, "Low"), (9, "Low"), (10, "Medium"),
                            (49, "Medium"), (50, "High"), (100000, "High")]:
            with self.subTest(count=count):
                self.assertEqual(assess("brute_force", str(count))[0], risk)

    def test_phishing(self):
        for interaction, level in [("received", "Low"), ("clicked", "Medium"),
                                   ("submitted", "High")]:
            self.assertEqual(assess("phishing", interaction)[0], level)

    def test_privileged_account(self):
        self.assertEqual(assess("phishing", "submitted", True),
                         ("Critical", "Review account activity and revoke affected sessions."))
        self.assertEqual(assess("brute_force", "10", True)[0], "High")
        self.assertEqual(assess("brute_force", "1", True)[0], "Low")

    def test_invalid_inputs(self):
        for kind, value in [("phishing", "typo"), ("unknown", "1"), ("brute_force", "0"),
                            ("brute_force", "100001"), ("brute_force", "1.5")]:
            with self.subTest(kind=kind, value=value), self.assertRaises(ValueError):
                assess(kind, value)

"""PI-003. Fixed expected boundaries independent of runtime clock or adapter output."""
import unittest
from pathlib import Path
from unittest.mock import patch

from commons_engine import parse, digest
from protocol_index import Index


class Calendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index("knowledge", digest(Path("knowledge/knowledge.json").read_bytes()))
        cls.data = cls.index.data
        cls.coverage = cls.data["coverage"]

    def query(self, date, operation="discover", args=None, blocked=()):
        return self.index.query(dict(operation=operation, inputs=args or {}, as_of=date,
                                     withdrawn=list(blocked)))

    def test_later_dates(self):
        for code, row in self.index.profiles.items():
            op = row["operations"][0]
            phase = dict(H="response-lost", W="abnormal-close", M="publish")[code[0]]
            path = dict(profile=code, operation=op, payload="application/json", authentication="none")
            choice = dict(path, **({"max_qos": "omitted"} if code == "M5" else {}))
            a, b = [dict(role=r, offers=[path], features={"extended-connect": True,
                         "invoice-subprotocol": True}) for r in row["roles"]]
            calls = dict(discover={}, find=dict(query=code), filter=dict(operation=op),
                         inspect=dict(id=code), compare=dict(left=code, right="H1"),
                         related=dict(id=code), recover=dict(profile=code, operation=op, phase=phase),
                         trace=parse(Path(f"examples/{code}.json").read_bytes())["inputs"],
                         negotiate=dict(sender=a, receiver=b, alternatives=[choice]))
            for name, args in calls.items():
                base = self.query("2026-12-30", name, args)
                self.assertEqual(base["temporal"]["mode"], "observation")
                self.assertTrue(base["evidence"])
                for date in ("2026-12-31", "2027-01-29", "2027-06-29"):
                    with self.subTest(code=code, op=name, date=date):
                        res = self.query(date, name, args)
                        self.assertEqual(res["as_of"], date)
                        self.assertEqual(res["value"], base["value"])
                        self.assertEqual(res["evidence"], base["evidence"])
                        self.assertEqual(res["qualification"], "unqualified")
                        t = res["temporal"]
                        self.assertEqual(t["current_verification"], "not-verified")
                        self.assertEqual(t["mode"], "conditional-reuse")
                        self.assertEqual(t["observed_at"], "2026-12-30T07:13:38.576503+00:00")
                        self.assertEqual(t["discovery_cutoff"], "2026-12-29T23:59:59Z")
                        self.assertEqual(t["usable_until_exclusive"], "2027-06-30")
                        self.assertEqual(t["premises"].keys(), res["evidence"].keys())
                for date in ("2027-06-30", "2027-07-01", "2099-01-01"):
                    expired = self.query(date, name, args)
                    self.assertEqual(expired["status"], "unavailable", (name, code))
                    self.assertFalse(expired["evidence"])
                    self.assertFalse(expired["sources"])
                    self.assertIsNone(expired["temporal"]["usable_until_exclusive"])
                    if name == "negotiate":
                        self.assertFalse(expired["value"]["admissible"])
                    if name == "discover":
                        self.assertEqual(expired["value"]["profiles"], [])
                self.assertEqual(self.query("2026-12-30", name, args), base)

    def test_earlier_limits(self):
        date = "2027-01-29"
        policy = self.coverage["temporal_policy"]
        args = parse(Path("examples/H2.json").read_bytes())["inputs"]
        for key, end in [(policy["claim_ends"], {"h2-11": date}),
                         (policy["profile_ends"], {"H2": date}),
                         (policy["sources"]["rfc9110--1"], {"end_exclusive": date})]:
            with patch.dict(key, end):
                prior = self.query("2027-01-28", "trace", args)["temporal"]
                self.assertEqual(prior["usable_until_exclusive"], date)
                self.assertEqual(prior["revalidate_by"], "2027-06-30")
                self.assertEqual(self.query(date, "trace", args)["status"], "unavailable")
                self.assertIn("M3", self.query(date)["value"]["profiles"])
        for item in [self.data["sources"]["rfc9110--1"], self.data["ledger"]["h2-11"]["claim"]]:
            for due in (date+"T00:00:00Z", date+"T12:00:00Z", None, "invalid", date):
                with patch.dict(item["revalidation"], due=due):
                    self.assertEqual(self.query(date, "trace", args)["status"], "unavailable")
        self.assertEqual(self.query(date, "trace", args, ["h2-8"])["value"]["status"], "complete")
        self.assertEqual(self.query(date, "trace", args, ["h2-11"])["status"], "unavailable")

    def test_receipts_and_history(self):
        receipts = self.coverage["snapshot"]["sources"]
        for changes in [dict(sha256="a"*64), dict(locator="other"),
                        dict(retrieved_at="2026-12-31T00:00:00Z"), dict(retrieved_at="bad")]:
            with patch.dict(receipts["rfc9113--1"], changes):
                profiles = self.query("2027-01-29")["value"]["profiles"]
                self.assertNotIn("H2", profiles)
                self.assertIn("M5", profiles)
        old = self.query("2018-09-30", "inspect", dict(id="W1"))
        self.assertEqual(old["temporal"]["mode"], "historical")
        self.assertNotIn("w1-10", old["evidence"])
        self.assertIn("w1-10", self.query("2018-10-01", "inspect", dict(id="W1"))["evidence"])
        self.assertNotIn("H2", self.query("2022-06-30")["value"]["profiles"])

    def test_peer_deadlines(self):
        for owner, pin in self.data["peers"].items():
            stop = "2027-03-29" if owner == "specification-index" else "2027-06-29"
            for label, row in pin["records"].items():
                args = dict(dataset=owner, label=label)
                late = self.query(stop, "peer", args)
                self.assertEqual(late["value"]["reason"], "expired")
                self.assertEqual(late["temporal"]["revalidate_by"], stop)
                self.assertFalse(late["value"]["current_trust"])
                for key in [row["id"], *row["claims"], *row["sources"]]:
                    answer = self.query("2027-01-29", "peer", args, [owner + "/" + key])
                    self.assertEqual(answer["value"]["reason"], "withdrawn")
                self.assertEqual(self.query("2027-01-29", "peer", args)["value"]["reason"], "not installed")

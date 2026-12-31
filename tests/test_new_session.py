"""Keep the M3 recovery boundary separate from any decision to resend."""
from pathlib import Path
import unittest

from commons_engine import digest, parse
from protocol_index import Index


class NewSession(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index("knowledge", digest(Path("knowledge/knowledge.json").read_bytes()))
        cls.example = parse(Path("examples/M3.json").read_bytes())["inputs"]["events"]

    def reconnect(self, qos, prefix, clean=False):
        events = [event.copy() for event in self.example[:prefix]]
        events[2]["event"] = f"C.publish{qos}"
        events.extend([
            dict(event="loss", connection="X", session="S"),
            dict(events[0], event="C.reconnect", connection="Y", clean=clean),
            dict(events[1], event="S.cleanNew", connection="Y"),
        ])
        return events

    def trace(self, events, withdrawn=(), day="2026-12-31"):
        return self.index.query(dict(operation="trace", as_of=day, withdrawn=list(withdrawn),
                                     inputs=dict(profile="M3", events=events)))

    def test_recovery_evidence_at_each_pending_phase(self):
        for qos, prefix in ((1, 3), (2, 3), (2, 4), (2, 5)):
            events = self.reconnect(qos, prefix)
            for day in ("2026-12-29", "2026-12-30", "2026-12-31", "2027-01-29", "2027-06-29"):
                with self.subTest(qos=qos, prefix=prefix, day=day):
                    result = self.trace(events, day=day)
                    issue, = result["value"]["issues"]
                    self.assertEqual(issue["index"], len(events) - 1)
                    self.assertEqual(issue["status"], "unsupported")
                    self.assertEqual(issue["evidence"], ["m3-9"])
                    self.assertEqual(result["evidence"]["m3-9"]["claim"]["revision"], 1)
                    self.assertIn("m3-9", result["temporal"]["premises"])
                    self.assertNotIn("action", result["value"])

                    held = self.trace(events, ["m3-9"], day)
                    self.assertEqual(held["status"], "unavailable")
                    self.assertEqual(held["reasons"]["m3-9"], "withdrawn m3-9")
                    self.assertNotIn("m3-9", held["evidence"])
                    self.assertEqual(held["value"]["issues"], [dict(
                        index=len(events) - 1, status="unavailable",
                        reason="missing evidence m3-9", evidence=[])])
                    self.assertEqual(held["value"]["status"], "unavailable")
                    self.assertNotIn("action", held["value"])
                    self.assertEqual(self.trace(events, ["m5-10"], day)["value"], result["value"])

    def test_new_session_controls(self):
        events = self.reconnect(2, 5)
        for day in ("2027-06-30", "2027-07-01"):
            self.assertEqual(self.trace(events, day=day)["value"], {"status": "unavailable"})
        self.assertEqual(self.trace(events, ["m3doc--1"])["value"], {"status": "unavailable"})
        clean = self.reconnect(2, 5, clean=True)
        for inputs in (clean, self.example):
            actual = self.trace(inputs, ["m3-9"])
            self.assertNotIn("m3-9", actual["evidence"])
            self.assertNotIn("m3-9", actual["reasons"])
            self.assertEqual(actual["value"], self.trace(inputs)["value"])
            self.assertEqual(actual["value"]["issues"], [])

    def test_independent_observations_remain_visible(self):
        events = self.reconnect(1, 3)
        events[-1]["present"] = True
        result = self.trace(events, ["m3-9"])
        self.assertEqual(result["value"]["status"], "invalid")
        self.assertEqual({(i["status"], i["reason"]) for i in result["value"]["issues"]},
                         {("invalid", "unexpected resumed session"),
                          ("unavailable", "missing evidence m3-9")})
        self.assertNotIn("m3-9", result["evidence"])

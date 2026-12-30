"""PI-002 consumer challenge. Expectations come from declared scenarios and clauses."""
import unittest
from pathlib import Path
from unittest.mock import patch

from commons_engine import digest, parse
from protocol_index import Index


def sample(code):
    return parse(Path(f"examples/{code}.json").read_bytes())["inputs"]


class Corrective(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index("knowledge", digest(Path("knowledge/knowledge.json").read_bytes()))

    def ask(self, op, args, blocked=(), date="2026-12-30"):
        return self.index.query(dict(operation=op, inputs=args, withdrawn=list(blocked), as_of=date))

    def test_mixed(self):
        # Caller omissions cannot erase a visible prohibition, even across events.
        cases = [
            ("H1", 2, dict(created=None, length=0, event="S.204.end"), "created"),
            ("H2", 0, dict(length=None, connection_fields=True), "length"),
            ("H2", 0, dict(connection_fields=None, te="gzip"), "connection_fields"),
            ("W1", 1, dict(selected=None, accept=False), "selected"),
            ("W2", 1, dict(offers=None, protocol="bad"), "offers"),
            ("M3", 0, dict(clean=None, user=False, password=True), "clean"),
            ("M5", 2, dict(dup=None, packet=0), "dup"),
        ]
        for code, i, changes, missing in cases:
            args = sample(code)
            args["events"][i].update(changes)
            result = self.ask("trace", args)["value"]
            self.assertEqual((result["status"], result["first"]), ("invalid", i), code)
            self.assertIn(("incomplete", missing), [(x["status"], x["reason"]) for x in result["issues"]])
            # Reject unrecognized metadata without losing independent findings.
            with self.subTest(profile=code, missing=missing):
                args["events"][i]["extra"] = True
                value = self.ask("trace", args, date="2027-06-29")["value"]
                local = [(v["status"], v["reason"]) for v in value["issues"] if v["index"] == i]
                self.assertIn(("invalid", "unexpected input fields"), local)
                self.assertIn(("incomplete", missing), local)
                self.assertGreaterEqual(sum(status == "invalid" for status, _ in local), 2)
                self.assertFalse(any(v["index"] >= i for v in value["steps"]))
        for code in ("W1", "W2"):
            args = sample(code)
            args["events"][-3].update(masked=None, fin=False, data="x"*126)
            result = self.ask("trace", args)["value"]
            self.assertGreaterEqual(len(result["issues"]), 3)
            self.assertEqual(result["status"], "invalid")
        for code in ("H1", "H2"):
            args = sample(code)
            del args["events"][0]["length"]
            args["events"][-1].update(event="S.401.end", challenge=False)
            result = self.ask("trace", args, [code.lower()+"-5"])["value"]
            self.assertEqual(result["status"], "invalid")
            self.assertEqual({x["status"] for x in result["issues"]},
                             {"incomplete", "invalid", "unavailable"})

    def test_windows_and_expiry(self):
        for code, row in self.index.profiles.items():
            self.assertTrue(self.ask("inspect", dict(id=code), date=row["window"][0])["value"])
            for day, status in [("2026-12-29", "complete"), ("2026-12-30", "complete"),
                                ("2026-12-31", "complete"), ("2027-06-30", "unavailable")]:
                self.assertEqual(self.ask("trace", sample(code), date=day)["value"]["status"], status)
        self.assertNotIn("w1-10", self.ask("inspect", dict(id="W1"), date="2018-09-30")["evidence"])
        self.assertIn("w1-10", self.ask("inspect", dict(id="W1"), date="2018-10-01")["evidence"])
        for item in (self.index.data["sources"]["rfc9110--1"],
                     self.index.data["ledger"]["h2-11"]["claim"]):
            with patch.dict(item["revalidation"], due="2026-12-30T00:00:00Z"):
                self.assertEqual(self.ask("trace", sample("H2"))["value"]["status"], "unavailable")
                self.assertEqual(self.ask("trace", sample("W2"))["value"]["status"], "complete")

    def test_individual_withdrawals(self):
        # Every source and claim against each operation. Check isolation as well as non-disclosure.
        data = self.index.data
        keys = set(data["ledger"]) | set(data["sources"]) | set(data["peers"])
        for code, profile in self.index.profiles.items():
            op = profile["operations"][0]
            phase = dict(H="response-lost", W="abnormal-close", M="publish")[code[0]]
            path = dict(profile=code, operation=op, payload="application/json", authentication="none")
            choice = dict(path, **({"max_qos": "omitted"} if code == "M5" else {}))
            a, b = [dict(role=role, offers=[path], features={"extended-connect": True,
                         "invoice-subprotocol": True}) for role in profile["roles"]]
            calls = dict(inspect=dict(id=code), related=dict(id=code), find=dict(query=code),
                         trace=sample(code), recover=dict(profile=code, operation=op, phase=phase),
                         negotiate=dict(sender=a, receiver=b, alternatives=[choice]),
                         compare=dict(left=code, right="H1"), filter=dict(operation=op), discover={},
                         peer=dict(dataset="specification-index", label="RFC 9110"))
            for name, args in calls.items():
                baseline = self.ask(name, args)
                used = set(baseline["evidence"]) | set(baseline["sources"])
                for key in sorted(keys):
                    result = self.ask(name, args, [key])
                    self.assertNotIn(key, result["evidence"])
                    self.assertNotIn(key, result["sources"])
                    if key in used:
                        self.assertTrue(result["withheld"], (code, name, key))
                    elif name != "peer":
                        self.assertEqual(result["value"], baseline["value"], (code, name, key))
                        self.assertFalse(result["withheld"], (code, name, key))

    def test_uncertain_routing(self):
        for code in self.index.profiles:
            for i, event in enumerate(sample(code)["events"]):
                for key in event.keys() & {"connection", "stream", "session", "event"}:
                    if key == "stream" and event["event"] == "S.enable":
                        continue
                    args = sample(code)
                    del args["events"][i][key]
                    self.assertEqual(self.ask("trace", args)["value"]["status"], "incomplete",
                                     (code, i, key))
        args = sample("W2")
        args["events"].pop(0)
        self.assertEqual(self.ask("trace", args, ["w2-3"])["value"]["status"], "unavailable")
        args = sample("M5")
        del args["events"][0]["user"]
        args["events"][1].update(event="S.pubcomp", packet=3, success=True)
        self.assertEqual(self.ask("trace", args)["value"]["status"], "invalid")

    def test_recovery_scopes(self):
        for code in ("H1", "H2"):
            for method, required, other in [("POST", 8, 7), ("PUT", 7, 8)]:
                args = dict(profile=code, operation=method, phase="response-lost")
                blocked = [f"{code.lower()}-{other}"]
                self.assertIn("action", self.ask("recover", args, blocked)["value"])
                blocked = [f"{code.lower()}-{required}"]
                self.assertNotIn("action", self.ask("recover", args, blocked)["value"])
                self.assertIn("action", self.ask("recover", dict(args, failed_retry=True), blocked)["value"])
        for code in ("M3", "M5"):
            base = 4 if code == "M3" else 5
            for q, phases in enumerate([["publish"], ["publish", "puback"],
                                        ["publish", "pubrec", "pubrel", "pubcomp"]]):
                for phase in phases:
                    args = dict(profile=code, operation=f"QoS{q}", phase=phase,
                                clean=False, present=True, retained=True)
                    blocked = [f"{code.lower()}-{base + j}" for j in range(3) if j != q]
                    self.assertIn("action", self.ask("recover", args, blocked)["value"])
                    missing = self.ask("recover", args, [f"{code.lower()}-{base+q}"])
                    self.assertNotIn("action", missing["value"])

    def test_partial_answers(self):
        answer = self.ask("compare", dict(left="H2", right="H1"), ["h2-8"])
        self.assertIsNone(answer["value"]["obligations"]["equal"])
        self.assertTrue(answer["value"]["roles"]["equal"])
        self.assertNotIn("h2-8", answer["evidence"])
        self.assertTrue(self.ask("related", dict(id="H2"), ["h1-9"])["value"])
        self.assertFalse(self.ask("related", dict(id="H2"), ["h2-9"])["value"])
        args = dict(alternatives=[dict(profile="H2", operation="POST")],
                    sender=dict(exhaustive=True, offers=[dict(operation="PUT")]))
        answer = self.ask("negotiate", args)["value"]["alternatives"][0]
        self.assertEqual(answer["result"], "failed")
        self.assertIn("missing", [c["result"] for c in answer["components"]])

    def test_independent_sessions(self):
        for code in ("M3", "M5"):
            original = sample(code)["events"]
            other = [dict(event, connection="Y", session="T") for event in original]
            prefix = [original[0], other[0], dict(original[1], session=None)]
            args = dict(profile=code, events=prefix + other[1:])
            value = self.ask("trace", args)["value"]
            self.assertEqual(value["status"], "incomplete")
            self.assertEqual(value["scopes"][1]["state"], "done")
            args["events"] = prefix + [other[5]]
            value = self.ask("trace", args)["value"]
            self.assertEqual((value["status"], value["first"]), ("invalid", 3))

    def test_setting_requires_valid_observation(self):
        for changes, expected in [
            (dict(actor=None), "incomplete"), (dict(actor="client"), "invalid"),
            (dict(stream=-1), "invalid"), (dict(connection=None), "incomplete"),
        ]:
            with self.subTest(changes=changes):
                args = sample("W2")
                args["events"][0].update(changes)
                value = self.ask("trace", args, date="2027-01-29")["value"]
                self.assertEqual(value["status"], expected)
                self.assertFalse(value["steps"])
                self.assertFalse(value["scopes"])
                # An independent prohibition can still be decided.
                args["events"][3]["masked"] = False
                value = self.ask("trace", args)["value"]
                self.assertIn((3, "invalid", "frame masking"),
                              [(v["index"], v["status"], v["reason"]) for v in value["issues"]])

    def test_setting_isolation_and_recovery(self):
        good = sample("W2")["events"]
        for changes in (dict(actor=None), dict(connection=None)):
            first = [dict(good[0], **changes), *good[1:]]
            other = [dict(v, connection="Y") for v in good]
            restored = [good[0], *(dict(v, stream=3) for v in good[1:])]
            mixed = self.ask("trace", dict(profile="W2", events=first+other+restored))["value"]
            self.assertEqual(mixed["status"], "incomplete")
            self.assertEqual([(v["scope"], v["state"]) for v in mixed["scopes"]],
                             [(("Y", 1), "done"), (("X", 3), "done")])
            self.assertEqual([v["index"] for v in mixed["steps"]], list(range(8, 24)))
        # A later malformed setting cannot take away an observed prerequisite.
        events = [good[0], dict(good[0], actor=None), *good[1:]]
        result = self.ask("trace", dict(profile="W2", events=events))["value"]
        self.assertEqual(result["scopes"][0]["state"], "done")

"""Developer checks for the opt-in invoice trace proposal and archived reader."""
from collections import OrderedDict
from enum import IntEnum
from itertools import product
from pathlib import Path
import unittest

from commons_engine import DataError, digest, encode, parse
from protocol_index import LIMIT, Index
from protocol_index.validation import Limited
from research.stream_order import DOCUMENT, RULE, OpeningCheck


MAX = 2**31 - 1
DAY = "2026-12-31"
METHODS = ("PUT", "POST", "CONNECT")


def opening(method, number, conn="X"):
    if method == "CONNECT":
        event = dict(event="C.extConnect", protocol="websocket", offers=["invoice"])
    else:
        event = dict(event=f"C.{method}.headers", length=2, connection_fields=False)
    return dict(event, connection=conn, stream=number)


def request(method, events, day=DAY, withdrawn=()):
    profile = "W2" if method == "CONNECT" else "H2"
    if profile == "W2":
        connections = sorted({e["connection"] for e in events if e.get("connection")})
        events = [dict(event="S.enable", connection=c) for c in connections] + events
    return dict(operation="trace", as_of=day, inputs=dict(profile=profile, events=events),
                withdrawn=list(withdrawn))


def regressions(method):
    def gap(a, b, omitted, key="stream"):
        events = [opening(method, n) for n in (a, 3, b)]
        if omitted:
            del events[1][key]
        else:
            events[1][key] = None
        return events

    for omitted in (True, False):
        for a, b in product((1, 3, 5, MAX), repeat=2):
            if b <= a + 2:
                yield request(method, gap(a, b, omitted))
        yield request(method, gap(MAX - 4, MAX - 6, omitted))
        yield request(method, gap(5, 3, omitted, "connection"))
    other = "h2-4" if method == "CONNECT" else "w2-3"
    for day in ("2026-12-29", "2026-12-30", DAY, "2027-06-29"):
        for withdrawal in ([], ["m3-9"], [other]):
            if day != DAY or withdrawal:  # This request already occurs in the grid.
                yield request(method, gap(5, 3, True), day, withdrawal)


class StreamOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = Index("knowledge", DOCUMENT)
        cls.check = OpeningCheck("knowledge", DOCUMENT)

    def assess(self, req):
        result = self.check.assess(req)
        self.assertEqual(result["archived"], self.reader.query(req))
        self.assertEqual(result["qualification"], "unqualified")
        self.assertEqual(result["rule"], RULE)
        self.assertNotIn("steps", result)
        self.assertNotIn("scopes", result)
        return result

    def test_incomplete_to_invalid(self):
        seen = set()
        for method in METHODS:
            for req in regressions(method):
                with self.subTest(request=req):
                    seen.add(encode(req))
                    result = self.assess(req)
                    self.assertEqual(result["archived"]["value"]["status"], "incomplete")
                    events = req["inputs"]["events"]
                    first = len(events) - (2 if events[-3]["stream"] == MAX else 1)
                    self.assertEqual((result["status"], result["first"]), ("invalid", first))
                    local = result["finding"]
                    self.assertEqual(local["index"], first)
                    self.assertFalse(local["conflicts_with_archived_step"])
                    self.assertEqual(local["evidence"], [])
                    gate = "w2-3" if method == "CONNECT" else "h2-4"
                    self.assertEqual(local["prerequisites"], [gate])
                    self.assertIn(gate, result["archived"]["temporal"]["premises"])
        self.assertEqual(len(seen), 117)

    def test_same_json_same_fingerprints_and_assessment(self):
        class Stream(IntEnum):
            FIVE = 5

        for method in METHODS:
            events = [opening(method, n) for n in (5, None, 3)]
            plain = request(method, events)
            expected = self.assess(plain)
            self.assertEqual(expected["status"], "invalid")
            variants = [
                request(method, [OrderedDict(events[0]), *events[1:]]),
                request(method, [opening(method, Stream.FIVE), *events[1:]]),
                OrderedDict(plain),
                parse(encode(plain)),
            ]
            for variant in variants:
                result = self.assess(variant)
                self.assertEqual(encode(variant), encode(plain))
                self.assertEqual(result["archived"]["input_sha256"], digest(encode(plain)))
                self.assertEqual(result, expected)
                self.assertEqual(digest(encode(result)), digest(encode(expected)))

    def test_reader_input_limits(self):
        req = request("PUT", [opening("PUT", 5)])
        event = req["inputs"]["events"][0]
        event["connection"] += "X" * (LIMIT - len(encode(req)))
        self.assertEqual(len(encode(req)), LIMIT)
        self.assertEqual(self.assess(req)["status"], "incomplete")
        event["connection"] += "X"
        for evaluate in (self.reader.query, self.check.assess):
            with self.assertRaisesRegex(Limited, "request byte limit"):
                evaluate(req)
            with self.assertRaises(DataError):
                evaluate(request("PUT", [opening("PUT", 5.0)]))

    def test_capacity_and_mixed_methods(self):
        for method in METHODS:
            for start, end in ((0, 1), (0, 7), (1, 5), (MAX - 6, MAX)):
                for missing in range(5):
                    numbers = ([start] if start else []) + [None] * missing + [end]
                    events = [opening(method, n) for n in numbers]
                    result = self.assess(request(method, events))
                    room = sum(n % 2 for n in range(start + 1, end))
                    self.assertEqual(result["status"], "invalid" if missing > room else "incomplete")
        mixed = [opening("PUT", 1), opening("POST", None), opening("PUT", 3)]
        self.assertEqual(self.assess(request("PUT", mixed))["status"], "invalid")

    def test_loss_and_stray_responses_do_not_relax_prior_failures(self):
        for method in METHODS:
            response = "S.refusal" if method == "CONNECT" else "S.400.end"
            offset = int(method == "CONNECT")
            for label in ("loss", response):
                for start, number in ((1, MAX), (5, 3)):
                    events = [opening(method, start), dict(event=label, connection="X", stream=number)]
                    if start == 1:
                        events.append(opening(method, 3))
                    result = self.assess(request(method, events))
                    self.assertIsNone(result["finding"])
                    accepted_loss = label == "loss" and number == MAX
                    self.assertEqual(result["status"], "invalid")
                    self.assertEqual(result["first"], offset + 1 + int(accepted_loss))
                    archived = result["archived"]["value"]
                    expected = [("X", start)] + ([("X", MAX)] if accepted_loss else [])
                    self.assertEqual([s["scope"] for s in archived["scopes"]], expected)
                    self.assertEqual([s["index"] for s in archived["steps"]],
                                     list(range(offset + len(expected))))

    def test_null_actor_has_only_one_admissible_completion(self):
        for method in METHODS:
            offset = int(method == "CONNECT")
            for actor in (None, "client", "server"):
                events = [opening(method, 1), dict(opening(method, MAX), actor=actor),
                          opening(method, 3)]
                result = self.assess(request(method, events))
                self.assertEqual(result["status"], "invalid")
                self.assertEqual(result["first"], offset + (1 if actor == "server" else 2))
                self.assertEqual(result["finding"] is None, actor == "server")
                archived = result["archived"]["value"]
                self.assertNotIn(("X", 3), [s["scope"] for s in archived["scopes"]])
                if actor is None:
                    self.assertIn("actor", [issue["reason"] for issue in archived["issues"]])
                    self.assertNotIn(("X", MAX), [s["scope"] for s in archived["steps"]])
                    events[1]["stream"] = None
                    self.assertEqual(self.assess(request(method, events))["status"], "invalid")
                    events[2]["stream"] = 5
                    self.assertEqual(self.assess(request(method, events))["status"], "incomplete")

    def test_conflicting_archived_step(self):
        for method in METHODS:
            events = [opening(method, 5, None), opening(method, 5), opening(method, 3)]
            result = self.assess(request(method, events))
            self.assertEqual(result["archived"]["value"]["status"], "incomplete")
            self.assertEqual(result["status"], "invalid")
            self.assertTrue(result["finding"]["conflicts_with_archived_step"])

    def test_settings_and_reverse_completion(self):
        events = [opening("CONNECT", 1), dict(event="S.enable", connection="X", stream=MAX),
                  opening("CONNECT", 3)]
        result = self.assess(request("CONNECT", events))
        self.assertEqual(len(result["archived"]["value"]["steps"]), 4)
        self.assertIsNone(result["finding"])
        for code in ("H2", "W2"):
            req = parse(Path(f"examples/{code}.json").read_bytes())
            prefix = int(code == "W2")
            events = req["inputs"]["events"]
            first = events[prefix:]
            second = [dict(e, stream=3) for e in first]
            events[prefix:] = first[:1] + second + first[1:]
            result = self.assess(req)
            self.assertIsNone(result["finding"])
            self.assertEqual(result["status"], "complete")

    def test_local_parity_and_withdrawal(self):
        for method in METHODS:
            w2 = method == "CONNECT"
            claim, source = ("w2-3", "rfc8441--1") if w2 else ("h2-4", "rfc9113--1")
            for numbers in ([2], [5, None, 3], [MAX, None]):
                events = [opening(method, n) for n in numbers]
                for key in (claim, source):
                    result = self.assess(request(method, events, withdrawn=[key]))
                    self.assertEqual(result["status"], "unavailable")
                    self.assertNotIn(claim, result["archived"]["evidence"])
                    self.assertIsNone(result["finding"])
                expired = self.assess(request(method, events, "2027-06-30"))
                self.assertEqual(expired["status"], "unavailable")
                self.assertIsNone(expired["finding"])
                result = self.assess(request(method, events, "2018-10-01" if w2 else "2022-07-01"))
                self.assertEqual(result["finding"]["rule"], RULE)
                self.assertEqual(result["finding"]["evidence"], [])
                if w2:
                    self.assertNotIn("rfc9113--1", result["archived"]["sources"])

    def test_scope_and_pin(self):
        for code in ("M3", "M5", "H1", "W1"):
            with self.assertRaises(ValueError):
                self.check.assess(parse(Path(f"examples/{code}.json").read_bytes()))
        with self.assertRaises(ValueError):
            self.check.assess(dict(request("PUT", []), local_rule=RULE))
        with self.assertRaises(ValueError):
            OpeningCheck("knowledge", "f" * 64)

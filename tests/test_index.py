import itertools
import unittest
from pathlib import Path

from commons_engine import digest, DataError
from protocol_index import Index, Limited
from protocol_index.negotiate import quality
from tools.build import compile_index

ROOT = Path("knowledge")
PIN = digest((ROOT / "knowledge.json").read_bytes())
PATH = dict(profile="H1", operation="PUT", payload="text/csv;header=present", authentication="none")


def declarations(*paths):
    return dict(sender=dict(role="client", offers=list(paths)),
                receiver=dict(role="server", offers=list(paths)), alternatives=list(paths))


def event(name, **kw):
    return dict(event=name, connection="A", **kw)


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index(ROOT, PIN)

    def run_op(self, op, args, date="2026-12-29", withdrawn=None):
        return self.index.query(dict(as_of=date, operation=op, inputs=args, withdrawn=withdrawn or []))

    def trace(self, code, events):
        return self.run_op("trace", dict(profile=code, events=events))["value"]

    def test_build(self):
        for name, data in compile_index().items():
            self.assertEqual(data, (ROOT / name).read_bytes())
        with self.assertRaises(DataError):
            Index(ROOT, "f"*64)

    def test_a1(self):
        for code in self.index.profiles:
            self.assertEqual(self.run_op("inspect", dict(id=code))["value"]["label"],
                             self.index.profiles[code]["label"])
        self.assertEqual(self.run_op("inspect", dict(id="MQTT"))["status"], "ambiguous")
        self.assertEqual(self.run_op("inspect", dict(id="MQTT 7"))["status"], "unknown")
        self.assertEqual(self.run_op("find", dict(query="MQTT 7"))["value"], [])
        for invalid in ["", " ", "unknown", "n/a", None, False, 0]:
            with self.assertRaises(ValueError):
                self.run_op("inspect", dict(id=invalid))

    def test_a2_5(self):
        other = dict(PATH, operation="POST", payload="application/json")
        for exhaustive, expected in [(False, "missing"), (True, "failed")]:
            data = declarations(PATH, other)
            data["receiver"].update(exhaustive=exhaustive,
                                    offers=[dict(PATH, operation="POST"), dict(other, operation="PUT")])
            out = self.run_op("negotiate", data)["value"]
            self.assertEqual([r["result"] for r in out["alternatives"]], [expected]*2)
        data = declarations(PATH, other)
        data["receiver"]["denies"] = [PATH]
        data["first"] = True
        result = self.run_op("negotiate", data)["value"]
        self.assertEqual(result["alternatives"][0]["result"], "conflict")
        self.assertEqual(result["selected"], 1)
        data["receiver"]["offers"] = [other]
        data["alternatives"][0] = dict(PATH, requires=["optional"])
        result = self.run_op("negotiate", data)["value"]
        self.assertEqual(result["alternatives"][0]["result"], "failed")
        self.assertEqual(result["admissible"], [1])
        data["sender"]["role"] = "server"
        self.assertEqual(self.run_op("negotiate", data)["value"]["result"], "failed")
        for order in itertools.permutations([dict(media="text/*"), dict(media="text/csv", q=0)]):
            self.assertEqual(quality(list(order), PATH["payload"]), 0)

    def test_a9_10(self):
        for auth in ("none", "inert"):
            data = declarations(dict(PATH, authentication=auth))
            data["alternatives"][0] = dict(PATH, authentication=auth, requires=["optional"])
            for flag, expected in [(None, "missing"), (False, "failed"), (True, "satisfied")]:
                for side in ["sender", "receiver"]:
                    data[side]["features"] = {"optional": flag, "ready": True}
                result = self.run_op("negotiate", data)
                self.assertEqual(result["authorization"], "unknown")
                self.assertEqual(result["value"]["alternatives"][0]["result"], expected)
        data = declarations(dict(PATH, payload="text/csv"))
        self.assertEqual(self.run_op("negotiate", data)["value"]["result"], "unresolved")

    def test_a11(self):
        def action(op, **kw):
            return self.run_op("recover", dict(profile="H1", operation=op, phase="response-lost",
                                               **kw))["value"]["action"]
        self.assertTrue(action("PUT").startswith("retry-permitted"))
        self.assertTrue(action("POST", same_key=True).startswith("should-not"))
        self.assertEqual(action("POST", same_key=True, same_payload=True, enforced=True,
                                within_window=True), action("PUT"))
        self.assertTrue(action("PUT", failed_retry=True).endswith("again"))

    def test_a13_14(self):
        for bad in ["2026-02-29", "20261229", "2026-W12-1", None]:
            with self.assertRaises(ValueError):
                self.run_op("find", dict(query="H"), bad)
        for date, ok in [("2022-06-30", False), ("2022-07-01", True), ("2026-12-29", True),
                         ("2026-12-30", True), ("2026-12-31", True), ("2027-06-30", False)]:
            self.assertEqual(bool(self.run_op("inspect", dict(id="H1"), date)["value"]), ok)
        original = self.run_op("inspect", dict(id="H1"))
        for key in [*original["evidence"], *original["sources"]]:
            answer = self.run_op("inspect", dict(id="H1"), withdrawn=[key])
            self.assertTrue(answer["withheld"])
            self.assertNotIn(key, answer["evidence"])
            self.assertNotIn(key, answer["sources"])
            if answer["value"]:
                self.assertNotIn(key, answer["value"]["facts"]["obligations"]["evidence"])
            self.assertTrue(self.run_op("inspect", dict(id="M3"), withdrawn=["h1-1"])["value"])
        self.assertEqual(original, self.run_op("inspect", dict(id="H1")))

    def test_a6_8_http(self):
        for code, method in itertools.product(["H1", "H2"], ["POST", "PUT"]):
            def send(name, **kw):
                return event(name, **kw, **(dict(stream=1) if code == "H2" else {}))
            start = send(f"C.{method}.headers", length=4, connection_fields=False)
            prefix = [start, send("S.100"), send("C.chunk", size=2), send("C.last", size=2)]
            self.assertEqual(self.trace(code, prefix)["status"], "incomplete")
            for status in (200, 201, 204, 400, 401, 500):
                events = prefix + [send(f"S.{status}.end", created=status == 201, challenge=True)]
                self.assertEqual(self.trace(code, events)["status"], "complete")
                self.assertEqual(self.trace(code, events*2)["first"], len(events))
            self.assertEqual(self.trace(code, prefix+[send("S.401.end", challenge=False)])["status"],
                             "invalid")
            bad = [start, send("C.last", size=3)]
            self.assertEqual(self.trace(code, bad)["status"], "invalid" if code == "H2" else "incomplete")
        self.assertEqual(self.trace("H2", [dict(start, te="trailers")])["status"], "incomplete")
        self.assertEqual(self.trace("H2", [dict(start, te="gzip")])["status"], "invalid")
        early = [start, send("S.400.end"), send("S.resetNoError")]
        self.assertEqual(self.trace("H2", early)["scopes"][0]["status"], 400)
        interleaved = [start, dict(start, stream=3), dict(start, connection="B"),
                       send("C.last", size=4), send("S.500.end")]
        result = self.trace("H2", interleaved)
        self.assertEqual([s["state"] for s in result["scopes"]], ["done", "body", "body"])

    def test_websocket(self):
        for code in ("W1", "W2"):
            def send(name, **kw):
                return event(name, **kw, **(dict(stream=1) if code == "W2" else {}))
            begin = [send("C.upgrade", offers=["alt", "invoice"])] if code == "W1" else [
                send("S.enable"), send("C.extConnect", offers=["invoice"], protocol="websocket")]
            selected = send("S.101.select" if code == "W1" else "S.200.select",
                            selected="invoice", extension=False, accept=True)
            self.assertEqual(self.trace(code, begin+[dict(selected, selected="bad")])["status"], "invalid")
            ping = send("S.ping", fin=True, data="x"*125, masked=False)
            control = [ping, send("C.pong", fin=True, data="x"*125, masked=True)]
            first = begin+[selected, send("C.textMore", masked=True)]
            for bad in [dict(ping, data="x"*126), dict(ping, fin=False), dict(ping, masked=True)]:
                self.assertEqual(self.trace(code, first+[bad])["status"], "invalid")
            events = first + control*2 + [send("C.contMore", masked=True),
                send("C.contFinal", masked=True, utf8=True),
                send("S.outcome", masked=False, utf8=True, outcome="receipt"),
                send("C.close", data="", fin=True, masked=True),
                send("S.close", data="", fin=True, masked=False),
                send("tcpEnd" if code == "W1" else "streamEnd")]
            self.assertEqual(self.trace(code, events)["status"], "complete")
            self.assertEqual(self.trace(code, events+[ping])["status"], "invalid")

    def test_a12(self):
        for code, q in itertools.product(["M3", "M5"], range(3)):
            def send(name, **kw):
                return event(name, session="s", **kw)
            initial = [send("C.connect", clean=False, user=False, password=False, expiry=30),
                       send("S.accept", present=False, maximum="omitted"),
                       send("C.publish"+str(q), dup=False, **({"packet": 17} if q else {}))]
            acks = [send(name, packet=17, success=True) for name in
                    [[], ["S.puback"], ["S.pubrec", "C.pubrel", "S.pubcomp"]][q]]
            complete = initial + acks + [send("C.disconnect")]
            self.assertEqual(self.trace(code, complete)["status"], "complete")
            if q:
                wrong = dict(acks[0], packet=18)
                self.assertEqual(self.trace(code, initial+[wrong])["status"], "invalid")
                self.assertEqual(self.trace(code, initial+[dict(acks[0], session="b")])["status"], "invalid")
                resumed = initial+[send("loss")]+[dict(e, connection="B") for e in [
                    dict(initial[0], event="C.reconnect"), send("S.present", present=True, maximum="omitted"),
                    send("C.dup"+str(q), dup=True, packet=17), *acks, send("C.disconnect")]]
                self.assertEqual(self.trace(code, resumed)["status"], "complete")
                action = self.run_op("recover", dict(profile=code, operation=f"QoS{q}",
                    phase="publish", clean=False, retained=True, present=False))["value"]["action"]
                self.assertEqual(action, "no-session-resend" if code == "M5" else
                                 "resend-publish-dup-original-id")

    def test_a16(self):
        prefix = [event("C.POST.headers", length=1023)]
        items = prefix + [event("C.chunk", size=1)] * 1023
        self.assertEqual(len(self.trace("H1", items)["steps"]), 1024)
        with self.assertRaises(Limited):
            self.trace("H1", items + items[:1])
        data = declarations(PATH)
        data["alternatives"] *= 64
        self.assertEqual(len(self.run_op("negotiate", data)["value"]["admissible"]), 64)
        with self.assertRaises(Limited):
            self.run_op("negotiate", dict(data, alternatives=[PATH]*65))

    def test_review_regressions(self):
        from commons_engine import parse
        events = parse(Path("examples/W2.json").read_bytes())["inputs"]["events"]
        streams = [events[0]] + [dict(e, stream=s) for s in (3, 5) for e in events[1:]]
        self.assertEqual(self.trace("W2", streams)["status"], "complete")
        self.assertEqual(self.trace("W2", [events[0], dict(events[1], connection="Y")])["status"],
                         "invalid")
        for code in ("M3", "M5"):
            events = parse(Path(f"examples/{code}.json").read_bytes())["inputs"]["events"]
            for present, expected in [(True, "invalid"), (False, "complete")]:
                refusal = dict(event="S.refuse", connection="X", session="S", present=present)
                self.assertEqual(self.trace(code, [events[0], events[2], refusal])["status"], expected)
        answer = self.run_op("recover", dict(profile="M5", operation="QoS2", phase="pubcomp"),
                             withdrawn=["m5-7"])
        self.assertEqual(answer["value"]["status"], "unavailable")
        data = declarations(dict(PATH, payload="application/json"))
        data.update(response=PATH["payload"], accept=[dict(media="text/csv")])
        self.assertFalse(self.run_op("negotiate", data, withdrawn=["rfc7111--1"])["value"]["admissible"])
        with self.assertRaises(ValueError):
            self.run_op("negotiate", dict(data, response=None, accept="bad"))

    def test_array_boundaries(self):
        from protocol_index.validation import sequence
        from protocol_index.negotiate import endpoint
        for key in ("offers", "denies"):
            endpoint({key: [PATH]*64})
            with self.assertRaises(Limited):
                endpoint({key: [PATH]*65})
        for key in ("requires", "accept"):
            data = declarations(PATH)
            if key == "accept":
                data.update(response=PATH["payload"], accept=[dict(media="*/*")]*64)
                target = data[key]
            else:
                data["alternatives"] = [dict(PATH, requires=["optional"]*64)]
                target = data["alternatives"][0][key]
            self.run_op("negotiate", data)
            target.append(target[0])
            with self.assertRaises(Limited):
                self.run_op("negotiate", data)
        for n, want in [(64, "incomplete"), (65, "unsupported")]:
            self.assertEqual(self.trace("W1", [event("C.upgrade", offers=list(map(str, range(n))))])
                             ["status"], want)
        self.run_op("inspect", dict(id="M3"), withdrawn=["h1-1"]*256)
        with self.assertRaises(Limited):
            self.run_op("inspect", dict(id="M3"), withdrawn=["h1-1"]*257)
        for n in [255, 256, 257, 1024]:
            if n > 256:
                with self.assertRaises(Limited):
                    sequence([0]*n, 256)
            else:
                self.assertEqual(len(sequence([0]*n, 256)), n)

    def test_rehearsals(self):
        from commons_engine import parse
        for path in Path("examples").glob("*.json"):
            request = parse(path.read_bytes())
            outcome = self.index.query(request)
            self.assertTrue(outcome["evidence"])
            if request["operation"] == "trace":
                self.assertEqual(outcome["value"]["status"], "complete")
                self.assertTrue(all(s["evidence"] for s in outcome["value"]["steps"]))
        # Same caller requirement with and without an acknowledgement.
        options = [dict(PATH, profile="M3", operation=f"QoS{q}") for q in range(3)]
        inputs = declarations(*options)
        inputs["sender"]["role"] = "publisher"
        inputs["receiver"]["role"] = "broker"
        for flag, expected in [(False, [0, 1, 2]), (True, [1, 2])]:
            inputs["alternatives"] = [dict(p, ack=flag) for p in options]
            self.assertEqual(self.run_op("negotiate", inputs)["value"]["admissible"], expected)
        self.assertEqual(len(self.run_op("filter", dict(operation="PUT"))["value"]["matched"]), 2)
        self.assertFalse(self.run_op("compare", dict(left="M3", right="M5"))
                         ["value"]["profile"]["equal"])
        self.assertEqual(self.run_op("related", dict(id="H2"))["value"][0]["label"], "HTTP/1.1")

    def test_missing_never_matches(self):
        for k in PATH:
            for value in (None, "", " ", "unknown", "inapplicable", "n/a", False, 0, [], {}):
                with self.subTest(key=k, value=value):
                    data = declarations(dict(PATH, **{k: value}))
                    if value is None:
                        self.assertFalse(self.run_op("negotiate", data)["value"]["admissible"])
                    else:
                        with self.assertRaises(ValueError):
                            self.run_op("negotiate", data)
            missing = dict(PATH)
            del missing[k]
            self.assertFalse(self.run_op("negotiate", declarations(missing))["value"]["admissible"])

    def test_feature_capacity(self):
        for n in (64, 65):
            data = declarations(PATH)
            data["sender"]["features"] = {str(i): True for i in range(n)}
            if n == 64:
                self.assertEqual(self.run_op("negotiate", data)["value"]["result"], "satisfied")
            else:
                with self.assertRaises(Limited):
                    self.run_op("negotiate", data)

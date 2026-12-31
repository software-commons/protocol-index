"""PI-002 decision boundaries for directed comparison links."""
import unittest
from pathlib import Path

from commons_engine import Engine, digest, parse
from protocol_index import Index


# Source P1, source P8, target P1. A target's comparison context is irrelevant.
EDGES = {
    "H2": ("H1", "h2-1", "h2-9", "h1-1"),
    "M5": ("M3", "m5-1", "m5-11", "m3-1"),
    "W2": ("W1", "w2-1", "w2-10", "w1-1"),
}


class LinkEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path("knowledge/knowledge.json")
        cls.reader = Engine.open(path, sha256=digest(path.read_bytes()))
        cls.index = Index(path.parent, digest(path.read_bytes()))
        cls.rows = {}
        cls.claims = {}
        for entity in Path("registry/entities").glob("*/*.json"):
            row = parse(entity.read_bytes())
            cls.rows[row["profile"]] = row
            for binding in row["bindings"]:
                key = binding["claim"]
                cls.claims[key] = dict(status="supported", revision=str(binding["revision"]),
                                       locator="sces:claim/" + key)

    def test_common_evidence(self):
        policy = dict(status="policy", revision="1", locator="research/PI-001.md")
        for code, row in self.rows.items():
            local = {b["claim"] for b in row["bindings"]}
            identity = {b["claim"] for b in row["bindings"] if b["cell"] == "P1"}
            for op in ("inspect", "related"):
                with self.subTest(code=code, op=op):
                    answer = self.reader.run(op, id=code)
                    self.assertEqual(answer["status"], "unqualified")
                    self.assertIsNone(answer["identity"]["approval"])
                    expected = set(local if op == "inspect" else identity)
                    links = []
                    if code in EDGES:
                        other, src, context, dst = EDGES[code]
                        expected.update([src, context, dst])
                        links.append(dict(relation="compare-with", id=self.rows[other]["id"],
                                          evidence=["invoice-scope", src, context, dst]))
                    if op == "inspect":
                        self.assertEqual(answer["value"]["links"], links)
                    else:
                        self.assertEqual([v["link"] for v in answer["value"]], links)
                    ledger = {k: self.claims[k] for k in expected}
                    ledger["invoice-scope"] = policy
                    self.assertEqual(answer["trace"], [dict(identity=self.reader.identity, evidence=ledger)])

    def test_unresolved_common_premises(self):
        for code, (_, src, context, dst) in EDGES.items():
            for key in (src, context, dst):
                doc = parse(Path("knowledge/knowledge.json").read_bytes())
                doc["evidence"][key]["status"] = "withdrawn"
                reader = Engine(doc)
                for op in ("inspect", "related"):
                    with self.subTest(code=code, key=key, op=op):
                        answer = reader.run(op, id=code)
                        self.assertEqual(answer["status"], "unresolved")
                        self.assertEqual(answer["trace"][0]["evidence"][key]["status"], "withdrawn")

    def test_adapter_withdrawals(self):
        for code, (other, src, context, dst) in EDGES.items():
            for op in ("inspect", "related"):
                def ask(*blocked):
                    return self.index.query(dict(operation=op, inputs=dict(id=code),
                                                 as_of="2026-12-31", withdrawn=list(blocked)))

                baseline = ask()
                self.assertEqual(baseline["status"], "evaluated")
                self.assertEqual(baseline["value"], self.reader.run(op, id=code)["value"])
                self.assertEqual(ask(other.lower() + "-2")["value"], baseline["value"])
                for key in (src, context, dst):
                    with self.subTest(code=code, key=key, op=op):
                        result = ask(key)
                        self.assertEqual(result["qualification"], "unqualified")
                        self.assertEqual(result["authorization"], "unknown")
                        self.assertEqual(result["product_support"], "unknown")
                        self.assertEqual(result["withheld"], {other if key == dst else code: [key]})
                        self.assertEqual(result["reasons"], {key: "withdrawn " + key})
                        self.assertNotIn(key, result["evidence"])
                        self.assertNotIn(dst, result["evidence"])
                        if key == src:
                            self.assertIsNone(result["value"])
                            self.assertFalse(result["evidence"])
                        elif op == "related":
                            self.assertEqual(result["value"], [])
                            self.assertEqual(set(result["evidence"]), {src} if key == context else {src, context})
                        else:
                            self.assertEqual(result["value"]["links"], [])
                            expected = baseline["value"]["facts"]["obligations"]
                            pairs = [(k, v) for k, v in zip(expected["evidence"], expected["value"], strict=True)
                                     if k != key]
                            self.assertEqual(result["value"]["facts"]["obligations"],
                                             dict(evidence=[k for k, _ in pairs], value=[v for _, v in pairs]))
                self.assertEqual(ask(), baseline)

"""Attribution covers one ledger row, even when the peer examined many."""

from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from commons_engine import digest, encode, parse
from protocol_index.peer import lookup


class PeerIsolation(TestCase):
    def setUp(self):
        self.pins = parse(Path("registry/peer-pins.json").read_bytes())
        self.today = date(2026, 12, 31)
        self.read = self.enterContext(patch("protocol_index.peer.read_package"))
        cls = self.enterContext(patch("protocol_index.peer.Engine"))
        self.engine = cls.return_value

    def select(self, name, label):
        self.name, self.label = name, label
        pin = self.pins[name]
        self.row = pin["records"][label]
        self.engine.identity = pin["identity"]
        keys = list(self.row["claims"])
        self.other = next(v for k, v in pin["records"].items() if k != label)
        outsider = next(iter(self.other["claims"]))
        if name == "specification-index":
            fields = dict(issuer="RFC-Editor", designation="RFC", edition=label.split()[1])
            facts = {k: dict(value=v, evidence=[keys[i]]) for i, (k, v) in enumerate(fields.items())}
            facts["published"] = dict(value="omitted", evidence=[outsider])
            returned = dict(matched=[self.row["id"]], excluded=[self.other["id"]])
        else:
            facts = dict(packaging=dict(value=None, evidence=keys))
        self.source = dict(id=self.row["id"], label=label, evidence=[keys[-1]], facts=facts,
                           links=[dict(id=self.other["id"], evidence=[outsider])])
        self.row["canonical_row_sha256"] = digest(encode(self.source))
        self.read.return_value = dict(records=[self.source],
                                     evidence={k: dict(status="supported") for k in keys})
        self.engine.run.return_value = dict(
            value=self.source if name == "format-index" else returned,
            trace=[dict(evidence={outsider: dict(status="supported")})])

    def ask(self, *blocked):
        return lookup(self.pins, {self.name: "fixture"}, self.name, self.label, self.today,
                      {self.name + "/" + k for k in blocked})

    def test_unrelated_withdrawals_never_surface_other_rows(self):
        for name, pin in self.pins.items():
            for label in pin["records"]:
                self.select(name, label)
                result = self.ask()
                self.assertEqual(result["status"], "conditional-attribution")
                self.assertFalse(result["current_trust"])
                for key in [self.other["id"], *self.other["claims"]]:
                    self.assertEqual(self.ask(key), result)
                    self.assertNotIn(key.encode(), encode(result))
                record = result["record"]
                self.assertEqual(record["claims"], self.row["claims"])
                self.assertEqual(record["sources"], self.row["sources"])
                self.assertEqual(record["row_sha256"], self.row["canonical_row_sha256"])
                self.assertNotIn("trace", record)
                self.assertNotIn("links", record)
                if name == "specification-index":
                    self.assertEqual(set(record["facts"]), {"issuer", "designation", "edition"})
                    self.engine.run.assert_called_with("resolve", issuer="RFC-Editor", designation="RFC",
                                                       edition=label.split()[1], part="", published="")
                else:
                    self.assertIsNone(record["facts"]["packaging"]["value"])
                    self.assertEqual(record["unknown_fields"], ["packaging"])
                    self.engine.run.assert_called_with("get", id=self.row["id"])

    def test_refuse_changed_digest_or_missing_bindings(self):
        for name, pin in self.pins.items():
            for label in pin["records"]:
                self.select(name, label)
                self.assertNotIn("record", self.ask(self.row["id"]))
                with patch.dict(self.row, canonical_row_sha256="0" * 64):
                    self.assertNotIn("record", self.ask())
                with patch.dict(self.read.return_value, records=[]):
                    self.assertNotIn("record", self.ask())
                with patch.dict(self.read.return_value, evidence={}):
                    self.assertNotIn("record", self.ask())
                fact = next(iter(self.source["facts"].values()))
                for keys in ([], list(self.other["claims"])):
                    with patch.dict(fact, evidence=keys):
                        with patch.dict(self.row, canonical_row_sha256=digest(encode(self.source))):
                            self.assertNotIn("record", self.ask())

    def test_ambiguous_and_changed_reader_responses(self):
        self.select("specification-index", "RFC 9110")
        self.engine.run.return_value["value"]["matched"].append(self.other["id"])
        self.assertNotIn("record", self.ask())
        self.select("format-index", "CSV (header present)")
        self.engine.run.return_value["value"] = self.other
        self.assertNotIn("record", self.ask())

    def test_caller_cannot_change_ledger_through_result(self):
        self.select("format-index", "CSV (header present)")
        original = deepcopy(self.pins)
        answer = self.ask()["record"]
        for key in ("claims", "sources"):
            next(iter(answer[key].values()))["due"] = "2099-01-01T00:00:00Z"
        self.assertEqual(self.pins, original)

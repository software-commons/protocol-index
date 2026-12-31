"""Offline domain adapter for the Protocol Index candidate."""
import re
from copy import deepcopy
from pathlib import Path
from commons_engine import VERSION, Engine, DataError, digest, encode, parse

from .evidence import Evidence, common
from .validation import fields, check, token, day, sequence, Missing, Limited
from .negotiate import negotiate
from .peer import lookup
from .trace import evaluate
from .recovery import assess

ADAPTER = "1.3.0"
LIMIT = 1048576


class Index:
    def __init__(self, directory, pin, peers=None):
        self.peers = peers or {}
        self.reader, files = Engine.open_product(Path(directory), sha256=token(pin))
        self.data = parse(files["domain.json"])
        check(self.reader.identity["dataset"] == "protocol-index" and VERSION == "1.1.1"
              and self.data["adapter"] == ADAPTER, "incompatible interpreter")
        self.profiles = self.data["profiles"]
        self.peer_keys = {name + "/" + key for name, peer in self.data["peers"].items()
                          for row in peer["records"].values() for key in [row["id"], *row["claims"], *row["sources"]]}

    def query(self, request):
        raw = encode(request)
        if len(raw) > LIMIT:
            raise Limited("request byte limit")
        request = parse(raw)
        fields(request, ("as_of", "operation", "inputs", "withdrawn"))
        date = day(request.get("as_of"))
        op = token(request.get("operation"))
        args = request.get("inputs", {})
        check(type(args) is dict, "inputs")
        blocked = {token(x) for x in sequence(request.get("withdrawn", []), 256)}
        check(blocked <= self.data["ledger"].keys() | self.data["sources"].keys() | self.data["peers"].keys() | self.peer_keys,
              "unknown withdrawal target")
        proof = Evidence(self.data, date, blocked)
        used, withheld = proof.used, proof.withheld
        result = dict(adapter=ADAPTER, identity=self.reader.identity, as_of=date.isoformat(),
                      input_sha256=digest(raw), qualification="unqualified", operation=op,
                      withheld=withheld, reasons=proof.reasons,
                      snapshot_at=proof.snapshot["at"] if op != "peer" else None,
                      authorization="unknown", product_support="unknown")
        if op == "discover":
            fields(args, ())
            value = dict(common=self.reader.describe(), domain=["negotiate", "trace", "recover", "peer"],
                         profiles=sorted(k for k, row in self.profiles.items() if proof.select(row, 1)))
        elif op == "peer":
            fields(args, ("dataset", "label"))
            value = lookup(self.data["peers"], self.peers, token(args.get("dataset")),
                           args.get("label"), date, blocked)
            result["temporal"] = value.pop("temporal")
            result["snapshot_at"] = result["temporal"]["observed_at"]
        elif op == "negotiate":
            value = negotiate(args, self.profiles, proof)
        elif op in ("trace", "recover"):
            code = token(args.pop("profile", None))
            row = self.profiles.get(code)
            if not row:
                value = dict(status="out-of-scope")
            elif not proof.select(row, 1):
                value = dict(status="unavailable")
            elif op == "trace":
                fields(args, ("events",))
                value = evaluate(row, args.get("events"), proof)
            else:
                value = assess(row, args, proof)
        else:
            if "id" in args and type(args["id"]) is str and len(args["id"]) == 32:
                check(re.fullmatch("[a-f0-9]{32}", args["id"]), "invalid identifier")
            for v in args.values():
                token(v)
            try:
                output = self.reader.run(op, **args)
            except DataError as exc:
                if str(exc).startswith(("unknown identifier:", "ambiguous identifier:")):
                    return dict(result, value=None, temporal=proof.describe(),
                                status=str(exc).split()[0], reason=str(exc))
                raise
            value = common(self.reader, op, args, deepcopy(output["value"]), proof)
            result["engine_status"] = output["status"]
            if op == "filter" and withheld:
                value["unavailable"] = sorted(self.profiles[k]["id"] for k in withheld)
        if op != "peer":
            result["temporal"] = proof.describe()
        evidence = {k: self.data["ledger"][k] for k in sorted(used)}
        sources = sorted({c["source"] for v in evidence.values() for c in v["citations"]})
        return dict(result, value=value, evidence=deepcopy(evidence),
                    sources={k: deepcopy(self.data["sources"][k]) for k in sources},
                    status="unavailable" if value is None or (withheld and not used) or (not value and withheld) or
                    (isinstance(value, dict) and value.get("status") == "unavailable") else
                    "partial" if withheld else "evaluated")

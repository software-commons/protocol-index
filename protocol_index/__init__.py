"""Offline domain adapter for the Protocol Index candidate."""
import re
from copy import deepcopy
from pathlib import Path
from commons_engine import VERSION, Engine, DataError, digest, encode, parse

from .validation import fields, check, token, day, sequence, Missing, Limited
from .negotiate import negotiate
from .peer import lookup
from .trace import evaluate
from .recovery import assess

ADAPTER = "1.0.0"
LIMIT = 1048576


class Index:
    def __init__(self, directory, pin, peers=None):
        self.peers = peers or {}
        self.reader, files = Engine.open_product(Path(directory), sha256=token(pin))
        self.data = parse(files["domain.json"])
        check(self.reader.identity["dataset"] == "protocol-index" and VERSION == "1.1.1"
              and self.data["adapter"] == ADAPTER, "incompatible interpreter")
        self.profiles = self.data["profiles"]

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
        check(blocked <= self.data["ledger"].keys() | self.data["sources"].keys() | self.data["peers"].keys(),
              "unknown withdrawal target")
        used = set()
        withheld = {}

        def available(row, cells, operation=None, payload=None, *, tracing=False):
            if not row:
                return []
            key = row["profile"]
            try:
                start, stop = map(day, row["window"])
            except (TypeError, ValueError):
                withheld[key] = ["disputed or unavailable window"]
                return []
            if not start <= date < stop:
                withheld[key] = ["outside inspection window"]
                return []
            refs, gaps = [], []
            for b in row["bindings"]:
                if b["cell"][1:] not in cells:
                    continue
                name = b["claim"]
                item = self.data["ledger"][name]
                claim = item["claim"]
                if operation and claim["scope"]["operation"] not in ("all", operation):
                    continue
                sources = {c["source"] for c in item["citations"]}
                if "rfc7111--1" in sources and (tracing or
                        (cells == "1234568" and (not payload or not payload.startswith("text/csv")))):
                    continue
                if date < day("2022-07-01") and "rfc9110--1" in sources:
                    gaps.append(name)
                if date < day("2014-02-01") and "rfc7111--1" in sources:
                    gaps.append(name)
                refs.append(name)
                if blocked.intersection({name, *sources}) or date >= day(claim["revalidation"]["due"][:10]):
                    gaps.append(name)
            if gaps:
                withheld.setdefault(key, []).extend(gaps)
                return []
            used.update(refs)
            return refs

        result = dict(adapter=ADAPTER, identity=self.reader.identity, as_of=date.isoformat(),
                      input_sha256=digest(raw), qualification="unqualified", operation=op,
                      withheld=withheld, authorization="unknown", product_support="unknown")
        if op == "discover":
            fields(args, ())
            value = dict(common=self.reader.describe(), domain=["negotiate", "trace", "recover", "peer"],
                         profiles=sorted(k for k, row in self.profiles.items() if available(row, "1")))
        elif op == "peer":
            fields(args, ("dataset", "label"))
            value = lookup(self.data["peers"], self.peers, token(args.get("dataset")),
                           args.get("label"), date, blocked)
        elif op == "negotiate":
            value = negotiate(args, self.profiles, available)
        elif op in ("trace", "recover"):
            code = token(args.pop("profile", None))
            row = self.profiles.get(code)
            if not row:
                value = dict(status="out-of-scope")
            elif not available(row, "1234567" if op == "trace" else
                               ("123478" if code.startswith("M") else "1278"),
                               args.get("operation"), tracing=op == "trace"):
                value = dict(status="unavailable")
            elif op == "trace":
                fields(args, ("events",))
                value = evaluate(row, args.get("events"))
                for step in value["steps"]:
                    name = step["event"]
                    if name in ("S.enable", "C.upgrade", "C.extConnect", "C.connect",
                                "C.reconnect", "S.present", "S.cleanNew", "S.accept", "S.refuse") or name.endswith(".select"):
                        cells = "2367"
                    elif name.startswith("S.401"):
                        cells = "46"
                    elif name in ("loss", "S.refusedBeforeProcessing", "S.resetNoError"):
                        cells = "47"
                    else:
                        cells = "245"
                    step["evidence"] = [b["claim"] for b in row["bindings"]
                                        if b["cell"][1:] in cells and b["claim"] in used]
            else:
                value = assess(row, args)
        else:
            if "id" in args and type(args["id"]) is str and len(args["id"]) == 32:
                check(re.fullmatch("[a-f0-9]{32}", args["id"]), "invalid identifier")
            for v in args.values():
                token(v)
            try:
                output = self.reader.run(op, **args)
            except DataError as exc:
                if str(exc).startswith(("unknown identifier:", "ambiguous identifier:")):
                    return dict(result, value=None, status=str(exc).split()[0], reason=str(exc))
                raise
            value = output["value"]
            rows = {r["id"]: r for r in self.profiles.values()}
            if op == "find":
                value = [uid for uid in value if available(rows[uid], "1")]
            elif op == "filter":
                for part in value:
                    value[part] = [uid for uid in value[part] if available(rows[uid], "1")]
            else:
                ids = [self.reader.run("inspect", id=x)["value"]["id"] for x in args.values()]
                if op == "related":
                    ids.extend(link["link"]["id"] for link in value)
                if not all(available(rows[uid], "18" if op == "related" else "12345678") for uid in ids):
                    value = None
            result["engine_status"] = output["status"]
            if op == "filter" and withheld:
                value["unavailable"] = sorted(self.profiles[k]["id"] for k in withheld)
        evidence = {k: self.data["ledger"][k] for k in sorted(used)}
        sources = sorted({c["source"] for v in evidence.values() for c in v["citations"]})
        return dict(result, value=value, evidence=deepcopy(evidence),
                    sources={k: deepcopy(self.data["sources"][k]) for k in sources},
                    status="unavailable" if value is None or (not value and withheld) else
                    "partial" if withheld else "evaluated")

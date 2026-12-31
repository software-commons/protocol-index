"""Evaluate pinned editions independently of the observation calendar."""
from datetime import datetime, timedelta

from .validation import check, day


def instant(value):
    moment = datetime.fromisoformat(value)
    check("T" in value and moment.utcoffset() == timedelta(0), "UTC timestamp required")
    return moment


def deadline(value):
    # Dates represent full UTC days. Never round a partial last day upwards.
    return instant(value).date()


class Evidence:
    def __init__(self, data, date, blocked):
        self.data, self.date, self.blocked = data, date, blocked
        self.used, self.withheld, self.reasons = set(), {}, {}
        self.bounds = {}
        coverage = data["coverage"]
        self.policy = coverage["temporal_policy"]
        self.snapshot = coverage["snapshot"]
        self.observation = instant(self.snapshot["at"])
        self.selection = coverage["selection"]
        check(self.policy["id"] == "pinned-edition/1" and
              self.selection["outcome"] == "structure-and-recorded-review-qualified" and
              instant(self.selection["evaluated_at"]) >= self.observation, "unsupported selection")

    def describe(self):
        observed = self.observation.date()
        mode = ("historical" if self.date < observed else
                "observation" if self.date == observed else "conditional-reuse")
        active = [self.bounds[k] for k in sorted(self.used)]
        return dict(mode=mode, basis="pinned-editions", observed_at=self.snapshot["at"],
                    discovery_cutoff=self.selection["research_cutoff"],
                    selection=self.selection.copy(), current_verification="not-verified",
                    uncertainty="Later changes are unknown. Applies only to the recorded editions and conditions.",
                    revalidate_by=min((b["revalidate_by"] for b in active), default=None),
                    usable_until_exclusive=min((b["usable_until_exclusive"] for b in active), default=None),
                    premises=dict(sorted(self.bounds.items())))

    def reason(self, row, key):
        if key in self.used or key in self.reasons:
            return self.reasons.get(key)
        try:
            profile = row["profile"]
            start, historical_stop = map(day, row["window"])
            if self.date < self.observation.date() and self.date >= historical_stop:
                return "outside historical coverage"
            item = self.data["ledger"][key]
            sources = sorted({c["source"] for c in item["citations"]})
            check(sources, "no cited edition")
            ends = [self.policy["profile_ends"].get(profile), self.policy["claim_ends"].get(key)]
            deadlines = {}
            for name in [key, *sources]:
                if name in self.blocked:
                    return "withdrawn " + name
                record = item["claim"] if name == key else self.data["sources"][name]
                deadlines[name] = deadline(record["revalidation"]["due"])
                if name == key:
                    continue
                scope = self.policy["sources"][name]
                start = max(start, day(scope["start"]))
                ends.append(scope["end_exclusive"])
                receipt = self.snapshot["sources"][name]
                if (receipt["sha256"] != record["captured_sha256"] or
                        receipt["locator"] != record["locator"] or
                        deadline(receipt["retrieved_at"]) != self.observation.date() or
                        instant(receipt["retrieved_at"]) > self.observation):
                    return "unconfirmed " + name
            end = min((day(v) for v in ends if v is not None), default=None)
            first = min(deadlines, key=deadlines.get)
            due = deadlines[first]
            stop = min(due, end) if end else due
            self.bounds[key] = dict(applicable_from=start.isoformat(),
                                    applicable_until_exclusive=end.isoformat() if end else None,
                                    revalidate_by=due.isoformat(), usable_until_exclusive=stop.isoformat())
            if self.date < start:
                return "predates edition"
            if end and self.date >= end:
                return "outside edition applicability"
            if self.date >= due:
                return "expired " + first
        except (TypeError, ValueError, KeyError, AttributeError):
            return "unverified premise"

    def select(self, row, *numbers):
        return self.select_keys(row, (f"{row['profile'].lower()}-{n}" for n in numbers))

    def select_keys(self, row, keys):
        code = row["profile"]
        refs = []
        for key in keys:
            reason = self.reason(row, key)
            if reason:
                if key not in self.reasons:
                    self.withheld.setdefault(code, []).append(key)
                    self.reasons[key] = reason
            else:
                refs.append(key)
                self.used.add(key)
        return refs

    def inspect(self, row, record, links=True):
        if not self.select(row, 1):
            return None
        fact = record["facts"]["obligations"]
        pairs = [(k, v) for k, v in zip(fact["evidence"], fact["value"], strict=True)
                 if self.select(row, k.split("-")[1])]
        fact.update(evidence=[k for k, _ in pairs], value=[v for _, v in pairs])
        if links:
            record["links"] = [link for link in record["links"] if self.link(row, link)]
        return record

    def link(self, row, link):
        target = next(r for r in self.data["profiles"].values() if r["id"] == link["id"])
        # Scope by owner and cell. Evidence order cannot identify a premise.
        source = [b["claim"] for b in row["bindings"] if b["cell"] in ("P1", "P8")]
        identity = [b["claim"] for b in target["bindings"] if b["cell"] == "P1"]
        check(set(link["evidence"]) == {"invoice-scope", *source, *identity},
              "incorrect link evidence")
        return self.select_keys(row, source) == source and self.select_keys(target, identity) == identity


def common(reader, op, args, value, evidence):
    rows = {r["id"]: r for r in evidence.data["profiles"].values()}
    if op == "find":
        return [uid for uid in value if evidence.select(rows[uid], 1)]
    if op == "filter":
        for part in value:
            value[part] = [uid for uid in value[part] if evidence.select(rows[uid], 1)]
        return value
    if op == "compare":
        for side in ("left", "right"):
            record = reader.run("inspect", id=args[side])["value"]
            filtered = evidence.inspect(rows[record["id"]], record, links=False)
            for field, pair in value.items():
                part = filtered["facts"][field]["value"] if filtered else None
                if pair[side] != part:
                    pair.update({side: part, "equal": None})
        return value if any(value["profile"][s] for s in ("left", "right")) else None
    if op == "inspect":
        return evidence.inspect(rows[value["id"]], value)
    row = rows[reader.run("inspect", id=args["id"])["value"]["id"]]
    if evidence.select(row, 1):
        return [v for v in value if evidence.link(row, v["link"])]

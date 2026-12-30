"""Per-inquiry selection over the pinned ledger, never a predicate-wide gate."""
from .validation import day

# RFC publication precision is one month. Exclude the entire publication month.
START = dict(rfc6455="2012-01-01", rfc7111="2014-02-01", rfc7231="2014-07-01",
             rfc8441="2018-10-01", rfc9110="2022-07-01", rfc9112="2022-07-01",
             rfc9113="2022-07-01")


class Evidence:
    def __init__(self, data, date, blocked):
        self.data, self.date, self.blocked = data, date, blocked
        self.used, self.withheld, self.reasons = set(), {}, {}
        self.snapshot = data["coverage"]["snapshot"]
        self.current = date == day(self.snapshot["at"][:10])

    def reason(self, row, key):
        try:
            start, stop = map(day, row["window"])
            if self.date < start or (not self.current and self.date >= stop):
                return "outside inspection window"
            item = self.data["ledger"][key]
            for name in [key] + [c["source"] for c in item["citations"]]:
                if name in self.blocked:
                    return "withdrawn " + name
                record = item["claim"] if name == key else self.data["sources"][name]
                if self.date >= day(record["revalidation"]["due"][:10]):
                    return "expired " + name
                if name != key:
                    if self.date < day(START.get(record["id"], record["published"])):
                        return "predates " + name
                    if self.current:
                        receipt = self.snapshot["sources"][name]
                        if (receipt["sha256"] != record["captured_sha256"] or
                                receipt["locator"] != record["locator"] or
                                day(receipt["retrieved_at"][:10]) != self.date):
                            return "unconfirmed " + name
        except (TypeError, ValueError, KeyError):
            return "unverified premise"

    def select(self, row, *numbers):
        code = row["profile"]
        refs = []
        for n in numbers:
            key = f"{code.lower()}-{n}"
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
        return self.select(row, link["evidence"][-1].split("-")[1]) and self.select(target, 1)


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

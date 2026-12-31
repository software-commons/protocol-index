"""Deterministic PI-001 compiler. Never edits the registry."""
import argparse
from datetime import date, timedelta
import re
from pathlib import Path

from commons_engine import Engine, digest, encode, parse
from commons_engine.algorithms import dependency_order

ROOT = Path(__file__).resolve().parents[1]
FIELDS = dict(profile="string", roles="strings", operations="strings", obligations="strings")
OPS = {
    "find": dict(kind="search", explanation="Literal name, alias or identifier fragment."),
    "inspect": dict(kind="get", explanation="Resolve exact id or unique name."),
    "compare": dict(kind="compare", fields=list(FIELDS), explanation="Compare aligned profile attributes."),
    "related": dict(kind="traverse", relation="compare-with", explanation="Follow explicit comparison pointers."),
    "filter": dict(kind="filter", inputs={"operation": "string"},
                   expression={"contains": [{"field": "operations"}, {"input": "operation"}]},
                   explanation="Membership in the bounded operation inventory."),
}


def read(path):
    return parse(path.read_bytes())


def edition_start(published):
    # RFC dates specify an English month, regardless of the build locale.
    if " " not in published:
        return date.fromisoformat(published)
    months = ("January February March April May June July August September "
              "October November December").split()
    month, year = published.split()
    return (date(int(year), months.index(month) + 1, 1) + timedelta(days=32)).replace(day=1)


def check_profile(row, path):
    uid = row["id"]
    if not re.fullmatch("[0-9a-f]{32}", uid) or path.parts[-2:] != (uid[:2], uid + ".json"):
        raise ValueError(f"misplaced identity {path}")
    transitions = row["transitions"]
    if len({(s, e) for s, e, _ in transitions}) != len(transitions):
        raise ValueError("ambiguous transition")
    reachable = {"idle"}
    while True:
        more = {end for s, _, end in transitions if s in reachable} - reachable
        if not more:
            break
        reachable.update(more)
    if any(s not in reachable for s, _, _ in transitions):
        raise ValueError("unreachable transition")
    for field in ("transitions", "relations", "bindings", "aliases"):
        row[field].sort(key=encode)


CELLS = dict(zip(("P" + str(n) for n in range(1, 9)),
                 "identity roles negotiation transition envelope authentication recovery lineage".split()))


def reviewed_records(root, publication):
    if not publication:
        return {}
    folder = root / "sces/releases" / publication["release"]
    report = read(folder / "qualification.json")
    if (not all(report.get(k) == v for k, v in publication.items())
            or report["selection_sha256"] != digest((root / "sces/publication.json").read_bytes())
            or report["synthetic"] or report["outcome"] != "structure-and-recorded-review-qualified"
            or (root / "sces/advisories" / (publication["release"] + ".json")).exists()):
        raise ValueError("inactive evidence selection")
    bundle = (folder / "claims.json").read_bytes()
    if report["artifacts"] != [{"path": (folder / "claims.json").relative_to(root).as_posix(),
                                "sha256": digest(bundle)}]:
        raise ValueError("claim attachment")
    decisions = {}
    for path in sorted((root / "sces/records/disposition").glob("*.json")):
        row = read(path)
        key = encode(row["target"])
        if key not in decisions or row["revision"] > decisions[key]["revision"]:
            decisions[key] = row
    for ref in publication["claims"]:
        decision = decisions[encode(ref)]
        if (decision["verification"], decision["evidence"]) != ("independently-reviewed", "supported"):
            raise ValueError("unsupported verdict")
    return {entry["claim"]["id"]: entry for entry in parse(bundle)}


def compile_index(root=ROOT):
    entities = {}
    for path in sorted((root / "registry/entities").rglob("*.json")):
        row = read(path)
        check_profile(row, path)
        if row["profile"] in entities:
            raise ValueError("duplicate profile")
        entities[row["profile"]] = row
    graph = {r["id"]: [edge["target"] for edge in r["relations"]] for r in entities.values()}
    dependency_order(graph)
    policy = "invoice-scope"
    evidence = {policy: dict(status="policy", revision="1", locator="research/PI-001.md")}
    selection = root / "sces/publication.json"
    selected = read(selection) if selection.exists() else {}
    chosen = {c["id"]: c["revision"] for c in selected.get("claims", [])}
    reviewed = reviewed_records(root, selected)
    records = []
    ledger = {}
    folder = root / "sces/records"
    dependencies = {}
    for path in sorted((folder / "dependency").glob("*.json")):
        edge = read(path)
        claim = edge["claim"]
        dependencies.setdefault((claim["id"], claim["revision"]), []).append(edge)
    sources = {}
    for row in entities.values():
        cells = {}
        for binding in row["bindings"]:
            key, rev = binding["claim"], binding["revision"]
            claim = read(folder / f"claim/{key}--{rev}.json")
            if (claim["predicate"] != CELLS[binding["cell"]] or claim["id"] != key
                    or claim["revision"] != rev or type(rev) is not int):
                raise ValueError("incorrect binding")
            if chosen and (claim != reviewed[key]["claim"] or
                           sorted(dependencies[key, rev], key=encode) !=
                           sorted(reviewed[key]["dependencies"], key=encode)):
                raise ValueError("selection differs from ledger")
            if (claim["subject"] != "p-" + row["id"] or claim["scope"]["profile"] != row["profile"]
                    or key in ledger or (chosen and chosen.get(key) != rev)):
                raise ValueError(f"unbound claim {key}")
            citations = []
            for edge in dependencies[key, rev]:
                source = edge["basis"]
                name = source["id"] + "--" + str(source["revision"])
                sources[name] = read(folder / f"source/{name}.json")
                if any(sources[name][field] != value for field, value in source.items()):
                    raise ValueError("citation source mismatch")
                citations.append(dict(source=name, **edge["citation"]))
            cells.setdefault(binding["cell"], []).append(key)
            ledger[key] = dict(claim=claim, citations=citations)
            evidence[key] = dict(status="supported" if chosen else "unknown",
                                 revision=str(rev), locator="sces:claim/" + key)
        if set(cells) != {f"P{i}" for i in range(1, 9)}:
            raise ValueError("missing cell")
        keys = sorted(k for group in cells.values() for k in group)
        values = {k: row[k] for k in ("roles", "operations", "profile")}
        values["obligations"] = [ledger[k]["claim"]["statement"] for k in keys]
        facts = {k: dict(value=v, evidence=keys if k == "obligations" else [policy, *cells["P1"]])
                 for k, v in values.items()}
        links = [dict(relation=r["type"], id=r["target"], evidence=[policy, *cells["P1"], *cells["P8"]])
                 for r in row["relations"]]
        records.append(dict(id=row["id"], label=row["label"], aliases=row["aliases"],
                            evidence=cells["P1"], facts=facts, links=links))
    if chosen and set(ledger) != set(chosen):
        raise ValueError("selection coverage")
    # A get reads the link without traversing it. Bind the target's validated P1
    # here, once all records are available regardless of their shard order.
    identities = {record["id"]: record["evidence"] for record in records}
    for record in records:
        for link in record["links"]:
            link["evidence"].extend(identities[link["id"]])
    data = dict(peers=read(root / "registry/peer-pins.json"), profiles=entities, ledger=ledger, sources=sources, adapter="1.3.1",
                coverage=read(root / "registry/coverage/current.json"))
    if chosen:
        report = root / "sces/releases" / selected["release"] / "qualification.json"
        data["coverage"]["selection"] = dict(
            release=selected["release"], research_cutoff=selected["research_cutoff"],
            evaluated_at=selected["evaluated_at"], outcome=read(report)["outcome"],
            report_sha256=digest(report.read_bytes()))
        policy_dates = data["coverage"]["temporal_policy"]
        if (set(policy_dates["sources"]) != set(sources) or
                not policy_dates["claim_ends"].keys() <= ledger.keys() or
                not policy_dates["profile_ends"].keys() <= entities.keys()):
            raise ValueError("temporal coverage")
        snapshot = data["coverage"]["snapshot"]
        raw = (root / "research/pi-002-receipts.json").read_bytes()
        receipts = parse(raw)
        if (digest(raw) != snapshot["receipts_sha256"] or
                snapshot["at"] != max(e["retrieved_at"] for e in receipts) or
                set(snapshot["sources"]) != set(sources)):
            raise ValueError("unverified snapshot")
        for name, source in sources.items():
            if date.fromisoformat(policy_dates["sources"][name]["start"]) < edition_start(source["published"]):
                raise ValueError("premature edition " + name)
            receipt = snapshot["sources"][name]
            if (receipt["sha256"] != source["captured_sha256"] or
                    receipt["locator"] != source["locator"] or
                    receipt["retrieved_at"][:10] != snapshot["at"][:10] or
                    not any(all(event[k] == v for k, v in receipt.items()) for event in receipts)):
                raise ValueError("unverified issuer " + name)
    content = encode(data)
    operations = {k: dict(v, evidence=[policy]) for k, v in OPS.items()}
    doc = dict(contract="software-commons/1.0", dataset="protocol-index", edition="1.0.2",
               source=selected.get("source_commit", digest(content)),
               requires=sorted({op["kind"] for op in operations.values()}),
               coverage=dict(scope="PI-001 declared invoice alternatives",
                             limitations=["No product inference. See domain.json for state and recovery."],
                             exclusions={"rank": "No empirical costs or preference weights",
                                         "compose": "No payload translation"}),
               schema=dict(id="protocol-index/profile", edition="1.0.0", fields=FIELDS),
               rules=dict(edition="1.3.1", operations=operations), evidence=evidence,
               attachments={"domain.json": digest(content)}, records=records)
    Engine(doc)
    return {"knowledge.json": encode(doc), "domain.json": content}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    files = compile_index()
    args.output.mkdir(exist_ok=True, parents=True)
    for name, data in files.items():
        (args.output / name).write_bytes(data)

"""Conditional, caller-installed peer packages. No external trust promotion."""
from copy import deepcopy

from commons_engine import Engine, DataError, digest, encode, read_package
from .evidence import deadline, instant
from .validation import day, token, check


def attribution(doc, source, row, label, specification):
    """Project one verified row. A resolver trace can span the entire peer."""
    check(source["id"] == row["id"] and source["label"] == label, "unexpected record")
    check(digest(encode(source)) == row["canonical_row_sha256"], "unexpected row digest")
    fields = ("issuer", "designation", "edition") if specification else source["facts"]
    facts = {key: source["facts"][key] for key in fields}
    if specification:
        check([facts[key]["value"] for key in fields] ==
              ["RFC-Editor", "RFC", label.removeprefix("RFC ")], "unexpected designation")
    groups = [source["evidence"], *(v["evidence"] for v in facts.values())]
    check(all(groups) and set().union(*groups) == row["claims"].keys(), "unbound evidence")
    check(all(doc["evidence"][key]["status"] == "supported" for key in row["claims"]),
          "unavailable evidence")
    return dict(scope="document-identity" if specification else "format-profile",
                id=row["id"], label=label, row_sha256=row["canonical_row_sha256"],
                facts=facts, evidence=source["evidence"],
                unknown_fields=sorted(k for k, v in facts.items() if v["value"] is None),
                claims=deepcopy(row["claims"]), sources=deepcopy(row["sources"]))


def lookup(pins, paths, name, label, date, withdrawn):
    token(label)
    check(name in pins, "unsupported dataset")
    pin = pins[name]
    row = pin["records"].get(label)
    result = dict(owner=name, commit=pin["commit"], document=pin["identity"]["sha256"],
                  status="unavailable", current_trust=False)
    historical = day(pin["snapshot_date"])
    observed = instant(pin["observed_at"])
    result["temporal"] = timing = dict(
        basis="peer-attribution", observed_at=pin["observed_at"],
        discovery_cutoff=pin["research_cutoff"], snapshot_date=pin["snapshot_date"],
        current_verification="not-verified", revalidate_by=None, usable_until_exclusive=None,
        mode="historical" if date <= historical else "conditional-reuse",
        uncertainty="Pinned historical record only. Current peer status is unknown.")
    if not row:
        return dict(result, status="out-of-scope")
    result.update(id=row["id"])
    if date < historical or historical < date < observed.date():
        return dict(result, reason="outside the peer inspection snapshot")
    keys = {name, *(name + "/" + key for key in [row["id"], *row["claims"], *row["sources"]])}
    if withdrawn.intersection(keys):
        return dict(result, reason="withdrawn")
    try:
        check(row["claims"] and row["sources"], "missing peer evidence")
        due = min(deadline(c["due"]) for group in ("claims", "sources") for c in row[group].values())
    except (ValueError, KeyError, TypeError):
        return dict(result, reason="unverified peer deadline")
    timing["revalidate_by"] = due.isoformat()
    if date >= due:
        return dict(result, reason="expired")
    if name not in paths:
        return dict(result, reason="not installed")
    try:
        doc = read_package(paths[name])
        peer = Engine(doc, sha256=result["document"])
        if peer.identity != pin["identity"]:
            return dict(result, reason="reader or edition differs")
        status = "historical-inspection" if date == historical else "conditional-attribution"
        rows = [item for item in doc["records"] if item["id"] == row["id"]]
        if len(rows) != 1:
            return dict(result, reason="missing or ambiguous row")
        specification = name == "specification-index"
        if specification:
            output = peer.run("resolve", issuer="RFC-Editor", designation="RFC",
                              edition=label.removeprefix("RFC "), part="", published="")
            if output["value"]["matched"] != [row["id"]]:
                return dict(result, reason="ambiguous documentary record")
        else:
            output = peer.run("get", id=row["id"])
            if digest(encode(output["value"])) != row["canonical_row_sha256"]:
                return dict(result, reason="row differs")
        record = attribution(doc, rows[0], row, label, specification)
        timing["usable_until_exclusive"] = due.isoformat()
        return dict(result, status=status, record=record)
    except (DataError, OSError, ValueError, KeyError, TypeError):
        return dict(result, reason="unavailable or changed package")

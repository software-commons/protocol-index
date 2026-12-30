"""Conditional, caller-installed peer packages. No external trust promotion."""
from commons_engine import Engine, DataError, digest, encode
from .evidence import deadline, instant
from .validation import day, token, check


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
        peer = Engine.open(paths[name], sha256=result["document"])
        if peer.identity != pin["identity"]:
            return dict(result, reason="reader or edition differs")
        status = "historical-inspection" if date == historical else "conditional-attribution"
        if name == "specification-index":
            output = peer.run("resolve", issuer="RFC-Editor", designation="RFC",
                              edition=label.removeprefix("RFC "), part="", published="")
            if output["value"]["matched"] != [row["id"]]:
                return dict(result, reason="ambiguous documentary record")
            timing["usable_until_exclusive"] = due.isoformat()
            return dict(result, status=status, record=output)
        output = peer.run("get", id=row["id"])
        if digest(encode(output["value"])) != row["canonical_row_sha256"]:
            return dict(result, reason="row differs")
        timing["usable_until_exclusive"] = due.isoformat()
        return dict(result, status=status, record=output)
    except (DataError, OSError, ValueError):
        return dict(result, reason="unavailable or changed package")

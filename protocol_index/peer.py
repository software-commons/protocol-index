"""Conditional, caller-installed peer packages. No external trust promotion."""
from commons_engine import Engine, DataError, digest, encode
from .validation import day, token, check


def lookup(pins, paths, name, label, date, withdrawn):
    token(label)
    check(name in pins, "unsupported dataset")
    pin = pins[name]
    row = pin["records"].get(label)
    result = dict(owner=name, commit=pin["commit"], document=pin["identity"]["sha256"],
                  status="unavailable", current_trust=False)
    if not row:
        return dict(result, status="out-of-scope")
    result.update(id=row["id"])
    if date != day("2026-12-29"):
        return dict(result, reason="outside the peer inspection snapshot")
    keys = {name, *(name + "/" + key for key in [row["id"], *row["claims"]])}
    if withdrawn.intersection(keys) or name not in paths:
        return dict(result, reason="withdrawn or not installed")
    if any(date >= day(c["due"][:10]) for c in row["claims"].values()):
        return dict(result, reason="expired")
    try:
        peer = Engine.open(paths[name], sha256=result["document"])
        if peer.identity != pin["identity"]:
            return dict(result, reason="reader or edition differs")
        if name == "specification-index":
            output = peer.run("resolve", issuer="RFC-Editor", designation="RFC",
                              edition=label.removeprefix("RFC "), part="", published="")
            if output["value"]["matched"] != [row["id"]]:
                return dict(result, reason="ambiguous documentary record")
            return dict(result, status="historical-inspection", record=output)
        output = peer.run("get", id=row["id"])
        if digest(encode(output["value"])) != row["canonical_row_sha256"]:
            return dict(result, reason="row differs")
        return dict(result, status="historical-inspection", record=output)
    except (DataError, OSError, ValueError):
        return dict(result, reason="unavailable or changed package")

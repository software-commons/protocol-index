"""Match entire caller-declared tuples. No Cartesian product of capabilities."""
from .validation import check, token, sequence, boolean, integer, fields

KEYS = ("profile", "operation", "payload", "authentication")
MEDIA = ("text/csv;header=present", "text/csv;header=absent", "application/json")


def path(value):
    fields(value, KEYS)
    return tuple(token(value.get(k), optional=True) for k in KEYS)


def endpoint(data):
    fields(data, ("role", "offers", "denies", "exhaustive", "features"))
    for name in ("offers", "denies"):
        if name in data:
            data[name] = [path(item) for item in sequence(data[name], 64)]
    token(data.get("role"), optional=True)
    boolean(data.get("exhaustive"), optional=True)
    features = data.get("features", {})
    check(type(features) is dict, "features")
    sequence(list(features), 64)
    for k, v in features.items():
        token(k)
        boolean(v, optional=True)
    return data


def inventory(ep, key):
    if None in key:
        if ep.get("exhaustive") and "offers" in ep and not any(
                all(a is None or b is None or a == b for a, b in zip(row, key))
                for row in ep["offers"]):
            return "failed"
        return "missing"
    offered = key in ep.get("offers", [])
    excluded = key in ep.get("denies", [])
    if offered and excluded:
        return "conflict"
    if offered:
        return "satisfied"
    if excluded:
        return "failed"
    if ep.get("exhaustive") and "offers" in ep:
        for row in ep["offers"]:
            if all(a is None or a == b for a, b in zip(row, key)):
                return "missing"
        return "failed"
    return "missing"


def quality(ranges, media):
    # Only unparameterized type wildcards and the three exact profile values.
    weights = {}
    for item in sequence(ranges, 64):
        fields(item, ("media", "q"))
        name = token(item.get("media"))
        check(name in (*MEDIA, "text/csv", "text/*", "application/*", "*/*"), "media range")
        weight = integer(item.get("q", 1000), 0, 1000)
        if name in weights and weights[name] != weight:
            weights[name] = None
        else:
            weights[name] = weight
    for name in (media, media.split(";")[0], media.split("/")[0] + "/*", "*/*"):
        if name in weights:
            return weights[name]
    return 0


def negotiate(data, profiles, evidence):
    fields(data, ("sender", "receiver", "alternatives", "first", "accept", "response"))
    response = token(data.get("response"), optional=True)
    if response is not None:
        check(response in MEDIA, "response")
    weight = None
    if data.get("accept") is not None:
        computed = quality(data["accept"], response or MEDIA[0])
        if response:
            weight = computed
    endpoints = [endpoint(data.get(side, {})) for side in ("sender", "receiver")]
    choices = sequence(data.get("alternatives"), 64)
    check(choices, "empty alternatives")
    first = boolean(data.get("first", False))
    results = []
    for choice in choices:
        fields(choice, (*KEYS, "requires", "ack", "max_qos"))
        key = path({k: choice.get(k) for k in KEYS})
        code, operation, payload, auth = key
        row = profiles.get(code)
        parts = []

        proof = set()

        def note(rule, supplied, required, result, *deps):
            refs = evidence.select(row, *deps) if deps else []
            proof.update(refs)
            if len(refs) != len(deps):
                result = "unavailable"
                supplied = required = None
            parts.append(dict(rule=rule, supplied=supplied, required=required,
                              result=result, evidence=refs))

        def match(rule, actual, expected, *deps):
            note(rule, actual, expected, "missing" if actual is None else
                 "satisfied" if actual == expected else "failed", *deps)

        for k, value in zip(KEYS, key):
            note(k, value, "explicit declaration", "missing" if value is None else "satisfied")
        note("profile scope", code, "known profile", "satisfied" if row else "unavailable")
        if "ack" in choice:
            boolean(choice["ack"])
        if "max_qos" in choice:
            check(code == "M5", "maximum QoS context")
        if row and not evidence.select(row, 1):
            note("profile evidence", None, "eligible identity", "unavailable")
            row = None
        if row:
            proof.add(code.lower() + "-1")
            note("operation scope", operation, list(row["operations"]),
                 "satisfied" if operation in row["operations"] else "unavailable")
            if choice.get("ack"):
                known = operation in row["operations"]
                has_ack = not code.startswith("W") and operation != "QoS0"
                deps = []
                if known and code.startswith("M"):
                    deps = [(5 if code == "M5" else 4) + int(operation[-1])]
                elif known and code.startswith("H"):
                    deps = [3]
                match("protocol acknowledgement", has_ack if known else None, True, *deps)
            if code == "M5" and "max_qos" not in choice:
                note("broker maximum", None, operation, "missing")
            if "max_qos" in choice:
                check(operation is None or operation in row["operations"], "maximum QoS context")
                maximum = choice["max_qos"]
                if maximum != "omitted":
                    maximum = integer(maximum, 0, 1, optional=True)
                else:
                    maximum = 2
                note("broker maximum", maximum, operation, "missing" if maximum is None or operation is None else
                     "failed" if int(operation[-1]) > maximum else "satisfied", 4)
            if code.startswith("H") and ("accept" in data or "response" in data):
                note("honor response preference", weight, "positive q in thousandths",
                     "missing" if weight is None else "failed" if weight == 0 else "satisfied", 2)
        note("representation", payload, list(MEDIA), "satisfied" if payload in MEDIA else "missing")
        features = [token(v) for v in sequence(choice.get("requires", []), 64)]
        if row and code == "W2":
            features.append("extended-connect")
        if row and code in ("W1", "W2"):
            features.append("invoice-subprotocol")
        for i, ep in enumerate(endpoints):
            side = ("sender", "receiver")[i]
            if row:
                match(side + " role", ep.get("role"), row["roles"][i])
            note(side + " complete tuple",
                 dict(offered=key in ep.get("offers", []) if "offers" in ep else None,
                      denied=key in ep.get("denies", []) if "denies" in ep else None,
                      exhaustive=ep.get("exhaustive")), key, inventory(ep, key))
            for feature in sorted(set(features)):
                deps = []
                if row and code == "W2" and feature == "extended-connect":
                    deps = [3]
                if row and code.startswith("W") and feature == "invoice-subprotocol":
                    deps = [4]
                match(side + " " + feature, ep.get("features", {}).get(feature), True, *deps)
            if i == 0 and auth and auth != "none":
                match("inert authentication prerequisite", ep.get("features", {}).get("ready"), True)
        if row and (payload in MEDIA[:2] or (code.startswith("H") and response in MEDIA[:2])):
            csv = dict(H1=10, H2=10, W1=11, W2=11, M3=11, M5=12)
            note("CSV header parameter", True, True, "satisfied", csv[code])
        states = {p["result"] for p in parts}
        result = next((s for s in ("failed", "conflict", "unavailable", "missing") if s in states),
                      "satisfied")
        results.append(dict(path=key, result=result, components=parts, evidence=sorted(proof)))
    viable = [i for i, r in enumerate(results) if r["result"] == "satisfied"]
    return dict(alternatives=results, admissible=viable,
                selected=viable[0] if viable and first else None,
                result="satisfied" if viable else "failed" if all(
                    row["result"] == "failed" for row in results) else "unresolved")

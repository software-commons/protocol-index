"""Private negative check for H2/W2 transcripts. No adapter or package changes."""

from commons_engine import encode, parse
from protocol_index import LIMIT, Index
from protocol_index.validation import Limited, token


DOCUMENT = "2daa2b4ecf0dc881d3b8ca852cf57280006a5b99e1825910b945af6d6a904232"
RULE = "client-opening-order/1.0.0-draft.3"
PROFILES = {
    "H2": ("h2-4", ("C.PUT.headers", "C.POST.headers")),
    "W2": ("w2-3", ("C.extConnect",)),
}
MAX = 2**31 - 1


def _contradiction(events, claim, openings):
    """Find the earliest impossible opening under necessary client conditions."""
    minimum = {}
    for i, event in enumerate(events):
        if type(event) is not dict or event.get("event") not in openings:
            continue
        # An explicit null is unresolved. The only role that could satisfy
        # this event is client. The archived reader rejects a different role.
        if event.get("actor") not in (None, "client"):
            continue
        try:
            connection = token(event.get("connection"))
        except ValueError:
            continue
        stream = event.get("stream")
        least = minimum.get(connection, 1)
        if stream is None:
            if least <= MAX:
                # Count one necessary odd slot without assigning any identifier.
                minimum[connection] = least + 2
                continue
            reason = "no client stream left in this profile"
        elif type(stream) is not int or not 1 <= stream <= MAX:
            continue  # The reader reports malformed values independently.
        elif stream % 2 == 0:
            reason = "this profile requires an odd client stream"
        elif stream < least:
            reason = "client stream cannot follow earlier openings in this profile"
        else:
            minimum[connection] = stream + 2
            continue
        return dict(index=i, status="invalid", reason=reason, rule=RULE,
                    connection=connection, prerequisites=[claim], evidence=[])


class OpeningCheck:
    """Keep the exact reader answer separate. Never certify or extend a prefix."""

    def __init__(self, directory, pin):
        if pin != DOCUMENT:
            raise ValueError("unexpected document for the opening check")
        self.reader = Index(directory, pin)

    def assess(self, request):
        # Read the caller's object once. Both paths use its bounded JSON value.
        raw = encode(request)
        if len(raw) > LIMIT:
            raise Limited("request byte limit")
        request = parse(raw)
        if type(request) is not dict or request.get("operation") != "trace":
            raise ValueError("expected a trace")
        archived = self.reader.query(request)
        args = request["inputs"]
        profile = args["profile"]
        if profile not in PROFILES:
            raise ValueError("expected H2 or W2")
        value = archived["value"]
        claim, openings = PROFILES[profile]
        # Only use the applicable, selected role returned for this request.
        # It gates this local policy and supplies no new issuer assertion.
        finding = None
        if claim in archived["evidence"]:
            finding = _contradiction(args["events"], claim, openings)
        status, first, reason = value["status"], value.get("first"), value.get("reason")
        if finding:
            finding["conflicts_with_archived_step"] = any(
                step["index"] == finding["index"] for step in value["steps"])
            if status != "invalid" or finding["index"] < first:
                status, first, reason = "invalid", finding["index"], finding["reason"]
        return dict(rule=RULE, qualification="unqualified", archived=archived,
                    finding=finding, status=status, first=first, reason=reason)

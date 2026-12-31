"""Evaluate independent observations even when a transition cannot be certified."""
from copy import deepcopy
from .validation import Limited, check, token, fields, integer, sequence, boolean


def size(value):
    return integer(value, 0, 2**53 - 1)


class Event:
    def __init__(self, row, proof, i, raw):
        self.row, self.proof, self.i, self.raw = row, proof, i, raw
        self.code = row["profile"]
        self.refs = {self.code.lower() + "-1"}
        self.issues = []

    def issue(self, kind, reason, refs=()):
        item = dict(index=self.i, status=kind, reason=reason, evidence=sorted(refs))
        if item not in self.issues:
            self.issues.append(item)

    def read(self, key, convert=token):
        if self.raw.get(key) is None:
            self.issue("incomplete", key)
            return None
        try:
            return convert(self.raw[key])
        except Limited as exc:
            self.issue("unsupported", str(exc))
        except ValueError as exc:
            self.issue("invalid", f"{key} {exc}")

    def supporting(self, *numbers):
        refs = self.proof.select(self.row, *numbers)
        self.refs.update(refs)
        if len(refs) != len(numbers):
            missing = [f"{self.code.lower()}-{n}" for n in numbers
                       if f"{self.code.lower()}-{n}" not in refs]
            self.issue("unavailable", "missing evidence " + ", ".join(missing), refs)
            return None
        return refs

    def require(self, condition, reason, *numbers):
        refs = self.supporting(*numbers)
        if refs is not None and condition is False:
            self.issue("invalid", reason, refs)

    def expect(self, value, wanted, reason, *numbers):
        self.require(value is None or value == wanted, reason, *numbers)


def http(e, state, name):
    h2 = e.code == "H2"
    if name.endswith(".headers"):
        state.update(operation=name.split(".")[1], length=e.read("length", size), received=0)
        e.require(True, "request framing", 5)
        if h2:
            e.expect(e.read("connection_fields", boolean), False, "connection-specific field", 5)
            if "te" in e.raw:
                e.expect(e.read("te"), "trailers", "invalid TE", 5)
    if name in ("C.chunk", "C.last"):
        count = e.read("size", size)
        length = state.get("length")
        total = state.get("received")
        known = total is not None and count is not None
        lower = state.get("minimum", total or 0) + (count or 0)
        if not known:
            state["minimum"] = lower
        state["received"] = lower if known else None
        short = known and length is not None and name == "C.last" and lower < length
        if short and not h2:
            e.issue("incomplete", "truncated request content")
        e.require(length is None or (lower <= length and not (short and h2)), "content length", 5)
    if name.startswith("S.") and name[2].isdigit():
        if not h2:
            e.require(True, "response association", 4)
        if not name.startswith("S.401"):
            e.require(True, "response sequence", 3)
    if name.startswith("S.401"):
        e.expect(e.read("challenge", boolean), True, "401 requires challenge", 6)
    if name.startswith("S.204"):
        count = e.read("size", size) if "size" in e.raw else 0
        e.require("length" not in e.raw and not count, "204 forbids content and length", 12)
    if name.startswith("S.2") and state.get("operation") == "PUT":
        e.expect(e.read("created", boolean), name.startswith("S.201"),
                 "PUT creation versus replacement", 11)
    if name.endswith((".begin", ".end")):
        state["status"] = int(name.split(".")[1])
    if name.endswith(".end") or name == "S.last":
        state["acknowledged"] = "final HTTP response"
    if name == "S.refusedBeforeProcessing":
        e.require(True, "refused stream", 14)
        state["unapplied"] = True
    if name == "S.resetNoError":
        e.require(True, "retained response", 15)


def websocket(e, state, name):
    if name == "S.enable":
        e.require(True, "enable extended CONNECT", 3)
    elif name in ("C.upgrade", "C.extConnect"):
        offers = e.read("offers", lambda xs: [token(x) for x in sequence(xs, 64)])
        state["offers"] = offers
        e.require(offers is None or len(set(offers)) == len(offers), "duplicate subprotocol")
        e.require(True, "opening", 3)
        if e.code == "W2":
            e.expect(e.read("protocol"), "websocket", "extended CONNECT protocol", 3)
    elif name.endswith(".select"):
        if e.code == "W1":
            e.expect(e.read("accept", boolean), True, "invalid handshake accept", 3)
        selected = e.read("selected")
        offers = state.get("offers")
        if selected and offers is not None:
            e.require(selected in offers, "unoffered subprotocol", 4)
            if selected in offers:
                state["preference_index"] = offers.index(selected)
        e.expect(selected, "invoice", "invoice subprotocol required")
        e.expect(e.read("extension", boolean), False, "extension outside offer", 4)
    elif name[:2] in ("C.", "S.") and name != "S.refusal":
        sender, frame = name.split(".")
        e.expect(e.read("masked", boolean), sender == "C", "frame masking", 8)
        if frame in ("ping", "pong", "close"):
            payload = e.read("data", literal)
            e.expect(e.read("fin", boolean), True, "control framing", 8)
            e.require(payload is None or len(payload.encode()) <= 125, "control size", 8)
            pending = state.setdefault("pings", {})
            if frame == "close":
                e.require(payload is None or len(payload.encode()) != 1, "one-byte close payload", 7)
            else:
                if frame == "ping" or sender in pending:
                    e.require(True, "ping response", 6)
                if frame == "ping":
                    pending["S" if sender == "C" else "C"] = payload
                elif payload is not None and pending.get(sender) == payload:
                    del pending[sender]
        else:
            if frame.endswith("More") or frame.startswith("cont"):
                e.require(True, "fragment order", 5)
            if frame.endswith("Final") or frame == "outcome":
                e.expect(e.read("utf8", boolean), True, "invalid complete text", 8)
            if frame == "outcome":
                e.require("outcome" not in state, "one outcome per invoice")
                state["outcome"] = e.read("outcome")
                state["acknowledged"] = "application response observed"


def literal(value):
    check(type(value) is str, "literal control data")
    return value


def mqtt(e, state, name):
    v5 = e.code == "M5"
    base = 4 + int(v5)
    before = state.get("state", "")
    if name in ("C.connect", "C.reconnect"):
        e.require(True, "connection opening", 2)
        state.pop("maximum", None)
        state["clean"] = e.read("clean", boolean)
        user, password = e.read("user", boolean), e.read("password", boolean)
        if not v5:
            e.require(user is not False or password is not True, "password requires username in 3.1.1", 8)
        if v5:
            state["expiry"] = e.read("expiry", lambda v: integer(v, 0, 4294967295))
    if name == "S.refuse":
        if before.startswith("early"):
            e.require(True, "early rejection", "early")
            state["acknowledged"] = "connection refused before publish processing"
        e.expect(e.read("present", boolean), False, "refused CONNACK cannot resume a session", "refusal")
    if name in ("S.accept", "S.present", "S.cleanNew"):
        e.require(True, "successful CONNACK", 3)
        present = e.read("present", boolean)
        if state.get("clean"):
            e.expect(present, False, "clean session cannot resume", base + 8)
        if name == "S.present":
            e.expect(present, True, "session present expected")
            if state.get("clean"):
                e.require(False, "clean reconnect", base + 8)
            e.require(state.pop("resumable", None) is not False, "session cannot resume",
                      14 if v5 else 9)
        if name == "S.cleanNew":
            e.expect(present, False, "unexpected resumed session")
            if not v5 and state.get("clean") is False and state.get("resumable"):
                refs = e.supporting(9)
                if refs is not None:
                    e.issue("unsupported", "CleanSession=0 recovery outside trace profile", refs)
        if v5:
            state["maximum"] = e.read("maximum", lambda v: 2 if v == "omitted" else integer(v, 0, 1))
    if name.startswith(("C.publish", "C.dup")):
        q = int(name[-1])
        retry = name.startswith("C.dup")
        if before == "connecting":
            e.require(True, "early publish", "early")
        if retry:
            e.require(True, "resend", base + 5)
        e.expect(e.read("dup", boolean), retry, "DUP mismatch", base + 3 if retry else base + q)
        if q == 0:
            e.require("packet" not in e.raw, "QoS 0 has no identifier", base + 3)
        elif not retry:
            state["packet"] = packet(e, base)
        state["operation"] = "QoS" + str(q)
    if name in ("C.dup1", "C.dup2", "S.puback", "S.pubrec", "C.pubrel", "S.pubcomp"):
        actual = packet(e, base)
        dep = base + (1 if name in ("S.puback", "C.dup1") else 2)
        if name.startswith("C.dup") or before.startswith("retry"):
            dep = base + 5
        if state.get("packet") is not None:
            e.expect(actual, state["packet"], "packet correlation", dep)
        if name.startswith("S."):
            if v5 and e.read("success", boolean) is False:
                e.issue("unsupported", "negative acknowledgement outside success path")
            state["acknowledged"] = name[2:]
    if v5 and (name.startswith(("C.publish", "C.dup")) or
               (before.startswith("early") and name == "S.accept")):
        maximum = state.get("maximum")
        if maximum is not None:
            e.require(int(state["operation"][-1]) <= maximum, "broker maximum QoS", 4)
    if name.endswith(".disconnect"):
        e.require(True, "disconnect", 15 if v5 else 13)
    if (name in ("loss", "C.disconnect", "S.disconnect") and "clean" in state
            and before in {"ack", "comp", "rec", "release"}):
        if v5 and state.get("expiry") is not None:
            e.require(True, "session expiry", 14)
            state["resumable"] = state["expiry"] > 0
        elif not v5 and state["clean"] is not None:
            state["resumable"] = not state["clean"]


def packet(e, base):
    value = e.read("packet", lambda v: integer(v, -2**53, 2**53))
    e.require(value is None or 1 <= value <= 65535, "packet identifier", base + 3)
    return value


KEYS = ("event actor connection stream session length size connection_fields te challenge created "
        "offers protocol accept selected extension masked data fin utf8 outcome clean user password "
        "expiry present maximum dup packet success").split()


def scope(e, name, connections):
    conn = e.read("connection")
    key = (conn,)
    if e.code in ("H2", "W2") and name != "S.enable":
        stream = e.read("stream", lambda v: integer(v, 1, 2147483647))
        key = (conn, stream)
        dep = 4 if e.code == "H2" else 3
        if stream is not None:
            e.require(stream % 2 == 1, "client stream must be odd", dep)
    elif e.code.startswith("M"):
        session = e.read("session")
        # An established connection constrains the affected session even when
        # its mandatory observation is missing. The missing fact still blocks
        # certification. It cannot contaminate another session.
        key = (session or connections.get(conn),)
        if conn and session:
            e.require(connections.setdefault(conn, session) == session, "connection/session mismatch")
    return conn, key


def order_basis(code, before, name):
    if code.startswith("W"):
        if before in ("idle", "enabled") or name.endswith(".select"):
            return [3]
        if "close" in before.lower() or name.endswith(".close"):
            return [7]
        if "cont" in name or "frag" in before:
            return [5]
    if code.startswith("M"):
        base = 5 if code == "M5" else 4
        if before == "idle":
            return [2]
        if before == "connecting":
            return [3]
        if before == "ack":
            return [base + 1]
        if before in ("rec", "release", "comp"):
            return [base + 2]
        if before.startswith(("down", "retry", "resume")):
            return [base + 5]
    if code.startswith("H") and name.startswith("S.") and name[2].isdigit():
        return [3]
    return []


def evaluate(row, events, proof):
    code = row["profile"]
    guard = {"H": http, "W": websocket, "M": mqtt}[code[0]]
    table = {(a, b): c for a, b, c in row["transitions"]}
    recognized = {ev for _, ev in table}
    states, accepted, connections = {}, {}, {}
    enabled, uncertain = set(), set()
    # An incomplete connection setting can explain a later opening, but
    # cannot certify it. None denotes an observation without a connection.
    pending_enable = set()
    # Partial routing tuples may alias only compatible later scopes.
    ambiguous = set()
    log, issues = [], []
    result = dict(steps=log, scopes=[], issues=issues, status="incomplete", business="unknown")
    for i, raw in enumerate(sequence(events, 1024)):
        e = Event(row, proof, i, raw)
        try:
            fields(raw, KEYS)
        except ValueError as exc:
            e.issue("invalid", str(exc))
            if type(raw) is not dict:
                issues.extend(e.issues)
                continue
        name = e.read("event") or ""
        if name.startswith(("S.", "C.")) and "actor" in raw:
            role = row["roles"][int(name.startswith("S."))]
            e.expect(e.read("actor"), role, "wrong event actor")
        conn, key = scope(e, name, connections)
        enable = code == "W2" and name == "S.enable"
        if not enable and (not name or not conn or None in key or name not in recognized):
            pattern = key
            if code == "W2" and not name:
                pattern = (conn, None)
            ambiguous.add(pattern)
        unlocated = any(len(p) == len(key) and all(x is None or x == y for x, y in zip(p, key))
                        for p in ambiguous)
        if unlocated:
            uncertain.add(key)
            states.pop(key, None)
        elif code in ("H2", "W2") and not enable and key not in states:
            stream = key[1]
            e.require(stream > connections.get(conn, 0), "stream reuse or decrease",
                      4 if code == "H2" else 3)
            connections[conn] = max(stream, connections.get(conn, 0))
        initial = "enabled" if conn in enabled else "idle"
        if (code == "W2" and not enable and key not in states and conn not in enabled
                and (conn in pending_enable or None in pending_enable)):
            initial = "enabled"
            uncertain.add(key)
        state = deepcopy(states.get(key, dict(state=initial, connection=conn, acknowledged=None)))
        before = state["state"]
        after = table.get((before, name))
        if enable:
            if "stream" in raw:
                e.read("stream", lambda v: integer(v, 0, 2147483647))
            after = "enabled"
        if name not in recognized:
            if name:
                e.issue("unsupported", "unsupported event " + name)
        else:
            if name == "C.reconnect" and key in states:
                e.require(conn != state["connection"] and conn not in state.get("past", []),
                          "reconnect requires a fresh connection")
                state.setdefault("past", []).append(state["connection"])
                state["connection"] = conn
            if not unlocated:
                e.require(state["connection"] == conn, "wrong connection")
                if after is None:
                    e.require(False, f"{name} forbidden from {before} in this profile",
                              *order_basis(code, before, name))
                    ambiguous.add(key)
            guard(e, state, name)
            if code.startswith("W") and name.endswith(".close") and state.get("pings"):
                state["unanswered_at_close"] = sorted(state["pings"])
        issues.extend(e.issues)
        if enable:
            if e.issues:
                pending_enable.add(conn)
            else:
                enabled.add(conn)
                pending_enable.discard(conn)
                log.append(dict(index=i, scope=key, event=name, before=before,
                                after=after, evidence=sorted(e.refs)))
            continue
        if not conn or None in key:
            continue
        if e.issues or after is None:
            uncertain.add(key)
        if after and not unlocated:
            state["state"] = after
            states[key] = state
            if key not in uncertain:
                accepted[key] = state
                log.append(dict(index=i, scope=key, event=name, before=before,
                                after=after, evidence=sorted(e.refs)))
    for key, state in accepted.items():
        options = sorted(ev for s, ev in table if s == state["state"])
        result["scopes"].append(dict(scope=key, next=options, **state))
    if issues:
        priority = ("invalid", "unsupported", "unavailable", "incomplete")
        first = min(issues, key=lambda item: priority.index(item["status"]))
        result.update(status=first["status"], first=first["index"], reason=first["reason"])
    elif states:
        ends = {x["state"] for x in states.values()}
        if any(s.get("unanswered_at_close") for s in states.values()):
            result["status"] = "incomplete"
        elif ends <= {"done", "refused", "cancelled", "retryable"}:
            result["status"] = "complete"
        elif ends & {"unknown", "lost"} or any(s.startswith("down") for s in ends):
            result["status"] = "interrupted"
    return result

"""Finite transcript evaluator over normalized observations, never wire input."""
from copy import deepcopy
from .validation import Missing, Limited, check, token, fields, integer, sequence, boolean


class Violation(Exception):
    pass


def require(condition, rule):
    if not condition:
        raise Violation(rule)


def observed(event, key):
    if event.get(key) is None:
        raise Missing(key)
    return event[key]


def http(code, state, name, e):
    if name.endswith(".headers"):
        state["operation"] = name.split(".")[1]
        state["length"] = integer(observed(e, "length"), 0, 2**53 - 1)
        state["received"] = 0
        if code == "H2":
            require(not boolean(observed(e, "connection_fields")), "connection-specific field")
            if "te" in e:
                require(token(e["te"]) == "trailers", "invalid TE")
    if name in ("C.chunk", "C.last"):
        state["received"] += integer(observed(e, "size"), 0, 2**53 - 1)
        if name == "C.last" and state["received"] < state["length"] and code == "H1":
            raise Missing("truncated request content")
        require(state["received"] <= state["length"] and
                (name != "C.last" or state["length"] == state["received"]), "content length")
    if name.startswith("S.401"):
        require(boolean(observed(e, "challenge")), "401 requires challenge")
    if name.startswith("S.204"):
        require("length" not in e and integer(e.get("size", 0), 0, 2**53-1) == 0,
                "204 forbids content and length")
    if name.startswith("S.2") and state["operation"] == "PUT":
        created = boolean(observed(e, "created"))
        require(created == name.startswith("S.201"), "PUT creation versus replacement")
    if name.endswith((".begin", ".end")):
        state["status"] = int(name.split(".")[1])
    if name.endswith(".end") or name == "S.last":
        state["acknowledged"] = "final HTTP response"
    if name == "S.refusedBeforeProcessing":
        state["unapplied"] = True


def websocket(code, state, name, e):
    if name in ("C.upgrade", "C.extConnect"):
        state["offers"] = [token(x) for x in sequence(observed(e, "offers"), 64)]
        require(len(set(state["offers"])) == len(state["offers"]), "duplicate subprotocol")
        if code == "W2":
            require(token(observed(e, "protocol")) == "websocket", "extended CONNECT protocol")
    elif name.endswith(".select"):
        if code == "W1":
            require(boolean(observed(e, "accept")), "invalid handshake accept")
        selected = token(observed(e, "selected"))
        require(selected in state["offers"], "unoffered subprotocol")
        require(selected == "invoice", "invoice subprotocol required")
        require(not boolean(observed(e, "extension")), "extension outside offer")
        state["preference_index"] = state["offers"].index(selected)
    elif name[:2] in ("C.", "S.") and name not in ("S.refusal", "S.enable"):
        sender, frame = name.split(".")
        require(boolean(observed(e, "masked")) == (sender == "C"), "frame masking")
        if frame in ("ping", "pong", "close"):
            payload = observed(e, "data")
            check(type(payload) is str, "literal control data")
            require(boolean(observed(e, "fin")) and len(payload.encode()) <= 125, "control framing")
            pending = state.setdefault("pings", {})
            if frame == "ping":
                pending["S" if sender == "C" else "C"] = payload
            elif frame == "pong" and pending.get(sender) == payload:
                del pending[sender]
            elif frame == "close":
                require(len(payload.encode()) != 1, "one-byte close payload")
        elif frame.endswith("Final") or frame == "outcome":
            require(boolean(observed(e, "utf8")), "invalid complete text")
            if frame == "outcome":
                require("outcome" not in state, "one outcome per invoice")
                state["outcome"] = token(observed(e, "outcome"))
                state["acknowledged"] = "application response observed"


def mqtt(code, state, name, e):
    if name in ("C.connect", "C.reconnect"):
        if name == "C.reconnect":
            state.pop("maximum", None)
        state["clean"] = boolean(observed(e, "clean"))
        user = boolean(observed(e, "user"))
        password = boolean(observed(e, "password"))
        require(code != "M3" or user or not password, "password requires username in 3.1.1")
        if code == "M5":
            state["expiry"] = integer(observed(e, "expiry"), 0, 4294967295)
    if name == "S.refuse":
        if state["state"].startswith("early"):
            state["acknowledged"] = "connection refused before publish processing"
        require(not boolean(observed(e, "present")), "refused CONNACK cannot resume a session")
    if name in ("S.accept", "S.present", "S.cleanNew"):
        present = boolean(observed(e, "present"))
        require(not (state["clean"] and present), "clean session cannot resume")
        if name == "S.present":
            require(present and state.pop("resumable", False), "session cannot resume")
        if name == "S.cleanNew":
            require(not present, "unexpected resumed session")
            if code == "M3" and not state["clean"] and state.get("resumable"):
                raise Limited("CleanSession=0 retains client resend obligation despite absent server state")
        if code == "M5":
            maximum = observed(e, "maximum")
            state["maximum"] = 2 if maximum == "omitted" else integer(maximum, 0, 1)
    if name.startswith(("C.publish", "C.dup")):
        q = int(name[-1])
        require(boolean(observed(e, "dup")) == name.startswith("C.dup"), "DUP mismatch")
        if q == 0:
            require("packet" not in e, "QoS 0 has no identifier")
        elif name.startswith("C.publish"):
            state["packet"] = integer(observed(e, "packet"), 1, 65535)
        state["operation"] = "QoS" + str(q)
    if name in ("C.dup1", "C.dup2", "S.puback", "S.pubrec", "C.pubrel", "S.pubcomp"):
        require(integer(observed(e, "packet"), 1, 65535) == state["packet"], "packet correlation")
        if name.startswith("S."):
            if code == "M5" and not boolean(observed(e, "success")):
                raise Limited("negative acknowledgement outside success path")
            state["acknowledged"] = name[2:]
    if "operation" in state and "maximum" in state:
        require(int(state["operation"][-1]) <= state["maximum"], "broker maximum QoS")
    if name in ("loss", "C.disconnect", "S.disconnect") and "clean" in state:
        state["resumable"] = not state["clean"] if code == "M3" else state["expiry"] > 0


def evaluate(row, events):
    code = row["profile"]
    guard = {"H": http, "W": websocket, "M": mqtt}[code[0]]
    table = {(a, b): c for a, b, c in row["transitions"]}
    states, log, connections = {}, [], {}
    enabled = set()
    result = dict(steps=log, scopes=[], status="incomplete", business="unknown")
    for i, e in enumerate(sequence(events, 1024)):
        try:
            fields(e, ("event actor connection stream session length size connection_fields te "
                       "challenge created offers protocol accept selected extension masked data "
                       "fin utf8 outcome clean user password expiry present maximum dup packet success").split())
            name = token(observed(e, "event"))
            if name.startswith(("S.", "C.")) and "actor" in e:
                role = row["roles"][int(name.startswith("S."))]
                require(token(e["actor"]) == role, "wrong event actor")
            conn = token(observed(e, "connection"))
            key = (conn,)
            if code == "W2" and name == "S.enable":
                if "stream" in e:
                    integer(e["stream"], 0, 2147483647)
                enabled.add(conn)
                log.append(dict(index=i, scope=key, event=name, before="idle", after="enabled"))
                continue
            if code in ("H2", "W2"):
                stream = integer(observed(e, "stream"), 1, 2147483647)
                require(stream % 2 == 1, "client stream must be odd")
                key = (conn, stream)
                if key not in states:
                    require(stream > connections.get(conn, 0), "stream reuse or decrease")
                    connections[conn] = stream
            elif code.startswith("M"):
                session = token(observed(e, "session"))
                key = (session,)
                require(connections.setdefault(conn, session) == session, "connection/session mismatch")
            initial = "enabled" if conn in enabled else "idle"
            current = states.get(key, dict(state=initial, connection=conn, acknowledged=None))
            state = deepcopy(current)
            before = state["state"]
            if name == "C.reconnect":
                require(conn != state["connection"] and conn not in state.get("past", []),
                        "reconnect requires a fresh connection")
                state.setdefault("past", []).append(state["connection"])
                state["connection"] = conn
            require(state["connection"] == conn, "wrong connection")
            if (before, name) not in table and name not in {ev for _, ev in table}:
                raise Limited("unsupported event " + name)
            require((before, name) in table, f"{name} forbidden from {before} in this profile")
            guard(code, state, name, e)
            if code.startswith("W") and name.endswith(".close") and state.get("pings"):
                state["unanswered_at_close"] = sorted(state["pings"])
            state["state"] = table[before, name]
            states[key] = state
            log.append(dict(index=i, scope=key, event=name, before=before, after=state["state"]))
        except (Missing, Violation, Limited, ValueError) as exc:
            result.update(status="incomplete" if isinstance(exc, Missing) else
                          "unsupported" if isinstance(exc, Limited) else "invalid",
                          first=i, reason=str(exc))
            break
    for key, state in states.items():
        options = sorted(e for s, e in table if s == state["state"])
        result["scopes"].append(dict(scope=key, next=options, **state))
    if states and "first" not in result:
        ends = {x["state"] for x in states.values()}
        if any(s.get("unanswered_at_close") for s in states.values()):
            result["status"] = "incomplete"
        elif ends <= {"done", "refused", "cancelled", "retryable"}:
            result["status"] = "complete"
        elif ends & {"unknown", "lost"} or any(s.startswith("down") for s in ends):
            result["status"] = "interrupted"
    return result

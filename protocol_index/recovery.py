from .validation import fields, boolean, token, check


def assess(row, data, evidence):
    fields(data, ("operation", "phase", "unapplied", "idempotent", "failed_retry",
                  "same_key", "same_payload", "enforced", "within_window",
                  "clean", "present", "retained"))
    op = token(data.get("operation"))
    phase = token(data.get("phase"))
    check(op in row["operations"], "operation outside profile")
    for key in data.keys() - {"operation", "phase"}:
        boolean(data[key], optional=True)
    code = row["profile"]
    result = dict(business="unknown", acknowledged=None, duplicate_effects="unknown", premises=data)

    def supported(*refs):
        return len(evidence.select(row, *refs)) == len(refs)

    if code.startswith("H"):
        check(phase in ("response-lost", "refused-stream") and
              (phase != "refused-stream" or code == "H2"), "HTTP loss phase")
        dedup = all(data.get(k) is True for k in
                    ("same_key", "same_payload", "enforced", "within_window"))
        refs = [13] if data.get("failed_retry") else [7 if op == "PUT" else 8]
        if phase == "refused-stream" and not data.get("failed_retry") and not data.get("unapplied"):
            refs.append(14)
        if not supported(*refs):
            return dict(result, status="unavailable")
        if data.get("failed_retry"):
            action = "should-not-automatically-retry-again"
        elif phase == "refused-stream" or data.get("unapplied"):
            action = "retry-permitted-unapplied"
        elif op == "PUT" or data.get("idempotent") or dedup:
            action = "retry-permitted-identical-intended-effect"
        else:
            action = "should-not-automatically-retry"
    elif code.startswith("W"):
        check(phase == "abnormal-close", "WebSocket loss phase")
        if not supported(9):
            return dict(result, status="unavailable")
        action = "backoff-recommended-replay-unknown"
    else:
        phases = {"QoS0": ["publish"], "QoS1": ["publish", "puback"],
                  "QoS2": ["publish", "pubrec", "pubrel", "pubcomp"]}
        check(phase in phases[op], "MQTT loss phase")
        offset = int(code == "M5")
        if data.get("clean") and data.get("present"):
            if supported(12 + offset):
                return dict(result, action="conflicting-session-premises")
            return dict(result, status="unavailable")
        if not supported(4 + offset + int(op[-1])):
            return dict(result, status="unavailable")
        if phase in ("puback", "pubcomp"):
            result["acknowledged"] = phase
            action = "complete-at-broker"
        elif op == "QoS0":
            action = "no-protocol-ack"
        else:
            if phase in ("pubrec", "pubrel"):
                result["acknowledged"] = "pubrec"
            if not supported(9 + offset):
                return dict(result, status="unavailable")
            if data.get("clean") or data.get("retained") is False:
                action = "old-session-unavailable"
            elif code == "M5" and data.get("present") is False:
                action = "no-session-resend"
            elif data.get("clean") is None or data.get("retained") is None or (
                    code == "M5" and data.get("present") is None):
                action = "unknown-resumption"
            else:
                if phase == "publish" and not supported(7 + offset):
                    return dict(result, status="unavailable")
                action = {"publish": "resend-publish-dup-original-id",
                          "pubrec": "send-pubrel-original-id",
                          "pubrel": "resend-pubrel-original-id"}[phase]
    return dict(result, action=action)

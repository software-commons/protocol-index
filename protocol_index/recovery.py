from .validation import fields, boolean, token, check


def assess(row, data):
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
    if code.startswith("H"):
        check(phase in ("response-lost", "refused-stream") and
              (phase != "refused-stream" or code == "H2"), "HTTP loss phase")
        dedup = all(data.get(k) is True for k in
                    ("same_key", "same_payload", "enforced", "within_window"))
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
        action = "backoff-recommended-replay-unknown"
    else:
        if data.get("clean") and data.get("present"):
            return dict(result, action="conflicting-session-premises")
        phases = {"QoS0": ["publish"], "QoS1": ["publish", "puback"],
                  "QoS2": ["publish", "pubrec", "pubrel", "pubcomp"]}
        check(phase in phases[op], "MQTT loss phase")
        if phase in ("puback", "pubcomp"):
            result["acknowledged"] = phase
            action = "complete-at-broker"
        elif op == "QoS0":
            action = "no-protocol-ack"
        else:
            if phase in ("pubrec", "pubrel"):
                result["acknowledged"] = "pubrec"
            if data.get("clean") or data.get("retained") is False:
                action = "old-session-unavailable"
            elif code == "M5" and data.get("present") is False:
                action = "no-session-resend"
            elif data.get("clean") is None or data.get("retained") is None or (
                    code == "M5" and data.get("present") is None):
                action = "unknown-resumption"
            else:
                action = {"publish": "resend-publish-dup-original-id",
                          "pubrec": "send-pubrel-original-id",
                          "pubrel": "resend-pubrel-original-id"}[phase]
    return dict(result, action=action)

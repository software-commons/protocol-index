"""Verify and exercise the extracted private kit with no package downloads."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(args, data=None):
    return subprocess.run([sys.executable, "-I", "-B", *args], input=data, check=True,
                          cwd=root, capture_output=True).stdout


def replay():
    manifest = json.loads((root / "checksums.json").read_bytes())
    for path, expected in manifest.items():
        verify(sha((root / path).read_bytes()) == expected, path)
    pin = manifest["knowledge/knowledge.json"]
    with tempfile.TemporaryDirectory() as tmp:
        wheels = [str(root / path) for path in manifest if path.endswith(".whl")]
        verify(len(wheels) == 2, "wheel inventory")
        run(["-m", "pip", "install", "--disable-pip-version-check", "--no-index",
             "--no-deps", "--no-cache-dir", "--target", tmp, *wheels])
        prefix = "import sys; sys.path.insert(0, " + repr(tmp) + "); "
        # Exercise the public engine as installed, separately from the adapter.
        script = """
from commons_engine import Engine, encode, digest, parse
from pathlib import Path
engine = Engine.open("knowledge", sha256=sys.argv[1])
cases = parse(Path("knowledge/cases.json").read_bytes())
for case in cases:
    answer = engine.run(case["operation"], **case["inputs"])
    if (answer["status"] != case["expect"]["status"] or
            digest(encode(answer["value"])) != case["expect"]["sha256"]):
        raise ValueError(case)
print(len(cases))
"""
        count = int(run(["-c", prefix + script, pin]))
        verify(count == 20, "registered cases")
        cli = ["-c", prefix + "from protocol_index.__main__ import main; sys.exit(main())",
               "knowledge", pin]
        for path in sorted((root / "examples").glob("*.json")):
            answer = json.loads(run(cli, path.read_bytes()))
            verify(answer["qualification"] == "unqualified" and answer["evidence"], path)
            value = answer["value"]
            if answer["operation"] == "trace":
                verify(value["status"] == "complete", path)
            elif answer["operation"] == "negotiate":
                expected = {"both": [0, 1], "fallback": [1], "unknown": [1], "near-miss": []}
                verify(value["admissible"] == expected[path.stem], path)
            elif answer["operation"] == "recover":
                verify(value["action"] == "should-not-automatically-retry", path)
            print(path.name, sha(encode_result(answer)))
        for code, independent, needed in [
            ("H1", "h1-8", "h1-11"), ("H2", "h2-8", "h2-11"),
            ("W1", "w1-6", "w1-8"), ("W2", "w2-6", "w2-8"),
            ("M3", "m3-refusal", "m3-6"), ("M5", "m5-refusal", "m5-7")
        ]:
            request = json.loads((root / "examples" / (code + ".json")).read_bytes())
            for date, blocked, status in [("2026-12-30", independent, "complete"),
                                          ("2026-12-30", needed, "unavailable"),
                                          ("2026-12-31", independent, "complete"),
                                          ("2027-01-29", independent, "complete"),
                                          ("2027-01-29", needed, "unavailable"),
                                          ("2027-06-29", independent, "complete"),
                                          ("2027-06-30", independent, "unavailable"),
                                          ("2027-07-01", independent, "unavailable")]:
                answer = json.loads(run(cli, encode_result(dict(request, as_of=date, withdrawn=[blocked]))))
                verify(answer["value"]["status"] == status and blocked not in answer["evidence"], code)
                temporal = answer["temporal"]
                verify(answer["as_of"] == date and temporal["current_verification"] == "not-verified"
                       and temporal["observed_at"] == "2026-12-30T07:13:38.576503+00:00", code)
                if status == "complete" and date > "2026-12-30":
                    verify(temporal["mode"] == "conditional-reuse" and
                           temporal["usable_until_exclusive"] == "2027-06-30", code)
        request = json.loads((root / "examples/H2.json").read_bytes())
        request["inputs"]["events"][0].update(length=None, connection_fields=True)
        value = json.loads(run(cli, encode_result(request)))["value"]
        verify(value["status"] == "invalid" and value["first"] == 0 and
               {issue["status"] for issue in value["issues"]} == {"invalid", "incomplete"}, "mixed")
        request = json.loads((root / "examples/W2.json").read_bytes())
        request["as_of"] = "2027-01-29"
        for actor, status in [(None, "incomplete"), ("client", "invalid")]:
            request["inputs"]["events"][0]["actor"] = actor
            value = json.loads(run(cli, encode_result(request)))["value"]
            verify(value["status"] == status and not value["steps"] and not value["scopes"],
                   "uncertain connection setting")
        print(count, "common cases and 51 corrective and calendar checks passed. No trust approval.")


def encode_result(answer):
    return json.dumps(answer, sort_keys=True, separators=(",", ":")).encode()


if __name__ == "__main__":
    replay()

"""Verify and exercise the extracted private kit with no package downloads."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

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
        print(count, "common cases passed. No trust approval.")


def encode_result(answer):
    return json.dumps(answer, sort_keys=True, separators=(",", ":")).encode()


if __name__ == "__main__":
    replay()

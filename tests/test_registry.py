import shutil
import tempfile
import unittest
from pathlib import Path

from commons_engine import Engine, encode, parse
from jsonschema import Draft202012Validator, FormatChecker
from tools.build import compile_index


class Registry(unittest.TestCase):
    def test_schemas(self):
        for schema, paths in [
            ("export", [Path("knowledge/domain.json")]),
            ("entity", Path("registry/entities").glob("*/*.json")),
            ("coverage", Path("registry/coverage").rglob("*.json")),
        ]:
            spec = parse(Path(f"schemas/domain/{schema}.json").read_bytes())
            Draft202012Validator.check_schema(spec)
            validator = Draft202012Validator(spec, format_checker=FormatChecker())
            for path in paths:
                validator.validate(parse(path.read_bytes()))

    def test_a15(self):
        # Isolate synthetic extensions from any publication or certification.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for directory in ["registry", "sces/records/claim", "sces/records/dependency",
                              "sces/records/source"]:
                shutil.copytree(directory, root / directory)
            initial = compile_index(root)
            files = sorted((root / "registry/entities").glob("*/*.json"))
            row = parse(files[0].read_bytes())
            row["aliases"].reverse()
            row["transitions"].reverse()
            row["bindings"].reverse()
            files[0].write_bytes(encode(row))
            self.assertEqual(compile_index(root), initial)
            uid = "f"*32
            row.update(id=uid, profile="H9", label="Synthetic", aliases=["HTTP", "H9"])
            row["relations"] = [dict(type="compare-with", target=p.stem) for p in files[:2]]
            row["transitions"].append(["idle", "C.custom", "done"])
            for b in row["bindings"]:
                base = b["claim"]
                b["claim"] = "test-" + base
                rev = b["revision"]
                folder = root / "sces/records/claim"
                claim = parse((folder / f"{base}--{rev}.json").read_bytes())
                claim.update(id=b["claim"], subject="p-"+uid, statement="Synthetic rule")
                claim["scope"]["profile"] = "H9"
                (folder / f"test-{base}--{rev}.json").write_bytes(encode(claim))
                for p in (root / "sces/records/dependency").glob(f"{base}-*--{rev}.json"):
                    edge = parse(p.read_bytes())
                    edge["claim"]["id"] = b["claim"]
                    edge["id"] = "test-" + edge["id"]
                    p.with_name("test-" + p.name).write_bytes(encode(edge))
            path = root / f"registry/entities/ff/{uid}.json"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(encode(row))
            product = compile_index(root)
            reader = Engine(parse(product["knowledge.json"]))
            self.assertEqual(reader.run("inspect", id="H9")["value"]["id"], uid)
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                reader.run("inspect", id="HTTP")
            for bad in ["0"*32, uid]:
                row["relations"][0]["target"] = bad
                path.write_bytes(encode(row))
                with self.assertRaises(ValueError):
                    compile_index(root)

    def test_graph_population(self):
        doc = parse(Path("knowledge/domain.json").read_bytes())
        self.assertEqual(len(doc["profiles"]), 6)
        self.assertEqual(len(doc["ledger"]), 83)
        self.assertEqual(sum(len(r["transitions"]) for r in doc["profiles"].values()), 318)
        for key, row in doc["profiles"].items():
            seen = {"idle"}
            for _ in range(12):
                seen.update({dst for src, _, dst in row["transitions"] if src in seen})
            self.assertEqual(seen, {s for src, _, dst in row["transitions"] for s in (src, dst)})

    def test_reject_binding_swaps(self):
        from unittest.mock import patch
        from tools.build import read

        def mutate(path):
            row = read(path)
            if path.parent.parent.name == "entities":
                for binding in row["bindings"]:
                    binding["cell"] = {"P1": "P2", "P2": "P1"}.get(binding["cell"], binding["cell"])
            return row

        with patch("tools.build.read", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "incorrect binding"):
                compile_index()

    def test_compiler_review_gate(self):
        from unittest.mock import patch
        from tools.build import read

        def mutate(path):
            row = read(path)
            if path.parent.name == "disposition":
                row["verification"] = "invalidated"
            return row

        with patch("tools.build.read", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "unsupported verdict"):
                compile_index()

    def test_installed_contract_limits(self):
        import subprocess
        import sys
        from commons_engine import digest
        from protocol_index import LIMIT
        pin = digest(Path("knowledge/knowledge.json").read_bytes())
        args = [sys.executable, "-B", "-m", "protocol_index", "knowledge", pin]
        payload = encode(dict(as_of="2026-12-29", operation="discover")).ljust(LIMIT)
        for raw, expected in [(payload, "evaluated"), (payload+b" ", "unsupported"),
                              (b'{"inputs":{},"inputs":{}}', "invalid")]:
            call = subprocess.run(args, input=raw, capture_output=True)
            self.assertEqual(parse(call.stdout)["status"], expected)
            self.assertEqual(call.returncode, 0 if expected == "evaluated" else 2)

    def test_pinned_peer_boundaries(self):
        from protocol_index.peer import lookup
        from datetime import date
        peers = parse(Path("registry/peer-pins.json").read_bytes())
        for name, spec in peers.items():
            for label in spec["records"]:
                for instant in ("1900-01-01", "2026-12-28", "2026-12-30"):
                    response = lookup(peers, {}, name, label, date.fromisoformat(instant), set())
                    self.assertEqual(response["status"], "unavailable")
                    self.assertIn("outside", response["reason"])
                snapshot = date(2026, 12, 29)
                self.assertEqual(lookup(peers, {}, name, label, snapshot, set())["status"], "unavailable")
                self.assertEqual(lookup(peers, {name: Path("knowledge")}, name, label, snapshot,
                                        set())["status"], "unavailable")

    def test_public_examples(self):
        spec = parse(Path("schemas/domain/request.json").read_bytes())
        Draft202012Validator.check_schema(spec)
        validator = Draft202012Validator(spec, format_checker=FormatChecker())
        for path in Path("examples").glob("*.json"):
            validator.validate(parse(path.read_bytes()))

    def test_expression_capacity(self):
        from commons_engine.expressions import infer, evaluate
        for n in (255, 256, 257, 1024):
            expr = {"all": [{"any": [{"const": True}, {"const": False}]}] * (n - 1)
                            + [{"const": False}]}
            if n > 256:
                with self.assertRaises(ValueError):
                    infer(expr, {}, {})
            else:
                self.assertEqual(infer(expr, {}, {}), "boolean")
                self.assertIs(evaluate(expr, lambda _: None, {}), False)

    def test_operation_mapping(self):
        from protocol_index import Index
        from commons_engine import digest
        index = Index("knowledge", digest(Path("knowledge/knowledge.json").read_bytes()))
        register = parse(Path("research/acceptance.json").read_bytes())
        operations = register["operations"]
        self.assertEqual(len(register["cells"]), 48)
        for profile, row in index.profiles.items():
            method = row["operations"][0]
            phase = {"H": "response-lost", "W": "abnormal-close", "M": "publish"}[profile[0]]
            choice = dict(profile=profile, operation=method, payload="text/csv;header=present",
                          authentication="none")
            if profile == "M5":
                choice["max_qos"] = "omitted"
            calls = dict(discover={}, find=dict(query=profile), inspect=dict(id=profile),
                         related=dict(id=profile), compare=dict(left=profile, right="H1"),
                         filter=dict(operation=method), negotiate=dict(alternatives=[choice]),
                         trace=parse(Path(f"examples/{profile}.json").read_bytes())["inputs"],
                         recover=dict(profile=profile, operation=method, phase=phase),
                         peer=dict(dataset="specification-index", label="RFC 9110"))
            self.assertEqual(set(calls), set(operations))
            for op, inputs in calls.items():
                result = index.query(dict(operation=op, inputs=inputs, as_of="2026-12-29"))
                brief = operations[op]
                for name, item in result["evidence"].items():
                    owner = item["claim"]["scope"]["profile"]
                    cells = brief["profiles"][owner]
                    covered = [register["cells"][owner+"-"+c]["claims"] for c in cells]
                    self.assertTrue(any(name in c and c[name]["revision"] == item["claim"]["revision"]
                                        for c in covered), (op, owner, name))

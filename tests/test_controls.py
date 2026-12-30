import json
import unittest
from pathlib import Path


class Controls(unittest.TestCase):
    def test_pins(self):
        adoption = json.loads(Path("sces/adoption.json").read_bytes())
        agents = Path("AGENTS.md").read_text(encoding="utf8")
        pin = "ab26f278422772f2d9e5d4dd016407d14372a710"
        caller = Path(".github/workflows/sces-ci.yml").read_text()
        self.assertIn("sces-validate.yml@" + pin, caller)
        self.assertIn("policy-ref: " + pin, caller)
        self.assertIn(pin, agents)
        self.assertIn(adoption["policy_sha256"], agents)
        self.assertIn("sces/** -text", Path(".gitattributes").read_text().splitlines())
        self.assertEqual(adoption["repository"], "software-commons/protocol-index")
        self.assertEqual(set(adoption["predicates"]), set(
            "identity roles negotiation transition envelope authentication recovery lineage".split()))
        for name, predicate in adoption["predicates"].items():
            self.assertIs(predicate["targeted_review"], True)
            required = {"edition", "profile"}
            if name not in {"identity", "lineage"}:
                required.update(("role", "operation"))
            self.assertEqual(set(predicate["scope_dimensions"]), required)

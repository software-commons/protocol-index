"""The CLI must preserve distinct peers and reject duplicate labels before input."""

from io import BytesIO, StringIO
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from commons_engine import digest, encode, parse
from protocol_index import __main__ as cli


FORMAT = "format-index"
SPEC = "specification-index"


class PeerArguments(TestCase):
    def test_duplicate_stops_before_request_and_package_access(self):
        for first, last in (("one", "two"), ("two", "one"), ("one", "one"), ("", "two")):
            for middle in ([], ["--peer", SPEC, "separate"]):
                args = ["protocol-index", "--peer", FORMAT, first, "knowledge", "pin",
                        *middle, "--peer", FORMAT, last]
                with (patch.object(sys, "argv", args),
                      patch.object(sys, "stdin") as stdin, patch.object(sys, "stdout") as stdout,
                      patch.object(sys, "stderr", StringIO()) as errors,
                      patch.object(cli, "Index") as index, self.assertRaises(SystemExit) as stop):
                    cli.main()
                self.assertEqual(stop.exception.code, 2)
                self.assertIn("Supply each --peer dataset at most once", errors.getvalue())
                stdin.buffer.read.assert_not_called()
                stdout.buffer.write.assert_not_called()
                index.assert_not_called()

    def test_only_the_requested_directory_is_used(self):
        pin = digest(Path("knowledge/knowledge.json").read_bytes())
        paths = {FORMAT: "format path", SPEC: "specification path"}
        for dataset, label in ((FORMAT, "CSV (header present)"), (SPEC, "RFC 9110")):
            request = dict(operation="peer", as_of="2026-12-31", inputs=dict(dataset=dataset, label=label))
            for names in ([], [dataset], [FORMAT, SPEC], [SPEC, FORMAT]):
                args = ["protocol-index", "knowledge", pin]
                for name in names:
                    args.extend(["--peer", name, paths[name]])
                out = BytesIO()
                with (patch.object(sys, "argv", args),
                      patch.object(sys, "stdin", SimpleNamespace(buffer=BytesIO(encode(request)))),
                      patch.object(sys, "stdout", SimpleNamespace(buffer=out)),
                      patch("protocol_index.peer.read_package", side_effect=FileNotFoundError) as read):
                    self.assertEqual(cli.main(), 0)
                result = parse(out.getvalue())
                self.assertEqual(result["qualification"], "unqualified")
                self.assertEqual(result["value"]["status"], "unavailable")
                if names:
                    read.assert_called_once_with(paths[dataset])
                else:
                    read.assert_not_called()
                    self.assertEqual(result["value"]["reason"], "not installed")

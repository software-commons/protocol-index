import argparse
import sys

from commons_engine import DataError, parse, encode
from . import Index, LIMIT, Limited, Missing


def main():
    parser = argparse.ArgumentParser(description="Read one Protocol Index request on stdin.")
    parser.add_argument("directory")
    parser.add_argument("sha256")
    parser.add_argument("--peer", nargs=2, action="append", default=[], metavar=("DATASET", "DIRECTORY"),
                        help="supply each peer dataset at most once")
    args = parser.parse_args()
    peers = {}
    for dataset, directory in args.peer:
        if dataset in peers:
            parser.error("Supply each --peer dataset at most once")
        peers[dataset] = directory
    try:
        data = sys.stdin.buffer.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise Limited("request byte limit")
        result = Index(args.directory, args.sha256, peers).query(parse(data))
    except (ValueError, DataError, OSError, KeyError, RecursionError) as exc:
        status = "unsupported" if isinstance(exc, Limited) else (
            "incomplete" if isinstance(exc, Missing) else "invalid")
        sys.stdout.buffer.write(encode(dict(status=status, reason=str(exc))))
        return 2
    sys.stdout.buffer.write(encode(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

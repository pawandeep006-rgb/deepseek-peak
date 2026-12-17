"""CLI entry point for deepseek-peak."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from .core import format_timestamp, is_peak, next_off_peak, next_peak, parse_timestamp
from .server import create_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deepseek-peak",
        description="Tell whether DeepSeek 4.1 1214 is in a peak or off-peak window.",
    )
    subparsers = parser.add_subparsers(dest="command")

    check = subparsers.add_parser("check", help="Print true for peak, false for off-peak.")
    check.add_argument(
        "--at",
        metavar="ISO8601",
        help="Check a specific instant instead of now (naive timestamps are UTC).",
    )
    check.add_argument(
        "--json",
        action="store_true",
        help='Print {"peak", "next_off_peak", "next_peak"} with ISO-8601 UTC timestamps.',
    )

    serve = subparsers.add_parser("serve", help="Run the HTTP API.")
    serve.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    serve.add_argument("--port", type=int, default=8099, help="Bind port (default: 8099).")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if not raw_args:
        raw_args = ["check"]
    elif raw_args[0] not in {"check", "serve", "-h", "--help"}:
        raw_args = ["check", *raw_args]

    parser = build_parser()
    args = parser.parse_args(raw_args)

    if args.command == "serve":
        server = create_server(args.host, args.port)
        host, port = server.server_address[:2]
        print(f"deepseek-peak listening on http://{host}:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    try:
        instant = parse_timestamp(args.at) if args.at else None
    except ValueError as exc:
        parser.error(f"invalid --at timestamp: {exc}")

    peak = is_peak(instant)
    if args.json:
        payload = {
            "peak": peak,
            "next_off_peak": format_timestamp(next_off_peak(instant)),
            "next_peak": format_timestamp(next_peak(instant)),
        }
        print(json.dumps(payload, separators=(",", ":")))
    else:
        print("true" if peak else "false")
    return 0

"""schema-infer CLI — infer a JSON Schema from samples, or check data against one."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .__version__ import __version__
from .infer import infer_schema
from .validate import validate


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _load_samples(text: str, *, jsonl: bool, wrap: bool = False) -> list:
    text = text.strip()
    if not text:
        return []
    if jsonl:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    value = json.loads(text)
    # A top-level array is a list of samples unless --wrap says it is one sample
    # (an array). A single object/value is always one sample.
    if isinstance(value, list) and not wrap:
        return value
    return [value]


def cmd_infer(args: argparse.Namespace) -> int:
    try:
        text = _read(args.input)
        samples = _load_samples(text, jsonl=args.jsonl, wrap=args.wrap)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not samples:
        print("error: no samples found in input", file=sys.stderr)
        return 1
    schema = infer_schema(
        samples,
        title=args.title,
        detect_format=not args.no_format,
        infer_enums=args.enum,
        enum_max=args.enum_max,
        add_schema_uri=not args.no_schema_uri,
    )
    indent = None if args.compact else 2
    print(json.dumps(schema, indent=indent, sort_keys=args.sort_keys))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    try:
        schema = json.loads(_read(args.schema))
        data_text = _read(args.data)
        instances = _load_samples(data_text, jsonl=args.jsonl)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    total_errors = 0
    for i, inst in enumerate(instances):
        errors = validate(schema, inst, check_format=args.check_format)
        if errors:
            total_errors += len(errors)
            label = f"sample {i}: " if len(instances) > 1 else ""
            for e in errors:
                print(f"{label}{e}")
    if total_errors:
        print(f"\n{total_errors} error(s) across {len(instances)} sample(s).", file=sys.stderr)
        return 1
    print(f"OK — {len(instances)} sample(s) valid.")
    return 0


def cmd_version(_: argparse.Namespace) -> int:
    print(f"schema-infer {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="schema-infer",
        description="Infer a JSON Schema (draft 2020-12) from JSON/JSONL samples, "
                    "or check data against a schema.",
    )
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command")

    pi = sub.add_parser("infer", help="Infer a JSON Schema from samples")
    pi.add_argument("input", nargs="?", default="-", help="JSON/JSONL file, or '-' for stdin")
    pi.add_argument("--jsonl", action="store_true", help="Treat input as JSONL (one sample per line)")
    pi.add_argument("--wrap", action="store_true",
                    help="Treat a top-level JSON array as ONE sample (an array), not a list of samples")
    pi.add_argument("--title", default=None, help="Set the schema 'title'")
    pi.add_argument("--no-format", action="store_true", help="Disable date-time/email/uri detection")
    pi.add_argument("--enum", action="store_true", help="Infer enums for low-cardinality string fields")
    pi.add_argument("--enum-max", type=int, default=12, help="Max distinct values to treat as an enum")
    pi.add_argument("--no-schema-uri", action="store_true", help="Omit the $schema key")
    pi.add_argument("--compact", action="store_true", help="Single-line JSON output")
    pi.add_argument("--sort-keys", action="store_true", help="Sort object keys in output")
    pi.set_defaults(func=cmd_infer)

    pc = sub.add_parser("check", help="Validate data against a JSON Schema")
    pc.add_argument("schema", help="Schema JSON file, or '-' for stdin")
    pc.add_argument("data", help="Data JSON/JSONL file, or '-' for stdin")
    pc.add_argument("--jsonl", action="store_true", help="Treat data as JSONL (one sample per line)")
    pc.add_argument("--check-format", action="store_true", help="Enforce known formats (date-time/email/uri)")
    pc.set_defaults(func=cmd_check)

    sub.add_parser("version", help="Print version").set_defaults(func=cmd_version)
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if not getattr(args, "command", None):
        parser.print_help()
        sys.exit(0)
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()

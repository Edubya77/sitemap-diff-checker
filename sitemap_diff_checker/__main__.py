"""Offline command-line entry point for sitemap comparison.

This module implements exactly one offline command:

    python3 -m sitemap_diff_checker compare PREVIOUS.xml CURRENT.xml

It reads both local inputs as bytes, reuses :func:`parse_urlset` and
:func:`diff_urls`, and prints added and removed URLs. Both inputs are read and
parsed before any result is printed, so a malformed or missing input on either
side never produces partial output. The command performs no network access and
does not traverse sitemap indexes or manage snapshots; those remain
unimplemented.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sitemap_diff_checker.diff import diff_urls
from sitemap_diff_checker.parse import parse_urlset


def _compare(previous_path: str, current_path: str) -> int:
    """Print the added/removed diff of two local sitemap XML files.

    Returns 0 on success. Returns 2 for a missing or malformed input on either
    side, writing a single-line diagnostic to stderr and nothing to stdout.
    """
    # Read both inputs fully before parsing or printing anything.
    try:
        previous_bytes = Path(previous_path).read_bytes()
        current_bytes = Path(current_path).read_bytes()
    except FileNotFoundError as error:
        print(f"compare: input file not found: {error.filename}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"compare: cannot read input: {error}", file=sys.stderr)
        return 2

    # Parse both inputs before printing, preserving existing parser behavior.
    try:
        previous = parse_urlset(previous_bytes)
        current = parse_urlset(current_bytes)
    except ValueError as error:
        print(f"compare: {error}", file=sys.stderr)
        return 2

    result = diff_urls(previous, current)
    added = result["added"]
    removed = result["removed"]
    print(f"Added ({len(added)})")
    for url in added:
        print(url)
    print(f"Removed ({len(removed)})")
    for url in removed:
        print(url)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sitemap_diff_checker",
        description="Offline sitemap URL comparison tool.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    compare = subparsers.add_parser(
        "compare",
        help="Compare two local sitemap XML files and print added/removed URLs.",
        description=(
            "Read two local sitemap XML files, reuse the existing parser and "
            "diff, and print added and removed URLs in sorted, distinct order."
        ),
    )
    compare.add_argument("previous", help="Path to the previous sitemap XML file.")
    compare.add_argument("current", help="Path to the current sitemap XML file.")
    return parser


def main(argv: "list[str] | None" = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "compare":
        return _compare(args.previous, args.current)
    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

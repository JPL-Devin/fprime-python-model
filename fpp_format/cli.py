"""Command-line interface for fpp-format."""

import argparse
import sys
from pathlib import Path

from fpp_format.formatter import format_source


def main():
    parser = argparse.ArgumentParser(
        prog="fpp-format",
        description="Format FPP source files according to a standard code style.",
    )
    parser.add_argument(
        "files",
        nargs="*",
        type=Path,
        help="FPP files to format. If none given, reads from stdin.",
    )
    parser.add_argument(
        "-i", "--in-place",
        action="store_true",
        help="Format files in place (modify the files).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check if files are already formatted. Exit with 1 if not.",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Print a diff of the changes that would be made.",
    )

    args = parser.parse_args()

    if not args.files:
        source = sys.stdin.read()
        try:
            formatted = format_source(source)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        sys.stdout.write(formatted)
        return

    exit_code = 0
    for filepath in args.files:
        if not filepath.exists():
            print(f"Error: {filepath} does not exist", file=sys.stderr)
            exit_code = 1
            continue

        source = filepath.read_text()
        try:
            formatted = format_source(source)
        except Exception as e:
            print(f"Error formatting {filepath}: {e}", file=sys.stderr)
            exit_code = 1
            continue

        if args.check:
            if source != formatted:
                print(f"Would reformat {filepath}")
                exit_code = 1
            continue

        if args.diff:
            import difflib
            diff = difflib.unified_diff(
                source.splitlines(keepends=True),
                formatted.splitlines(keepends=True),
                fromfile=str(filepath),
                tofile=str(filepath),
            )
            diff_text = "".join(diff)
            if diff_text:
                sys.stdout.write(diff_text)
                exit_code = 1
            continue

        if args.in_place:
            if source != formatted:
                filepath.write_text(formatted)
                print(f"Reformatted {filepath}")
        else:
            sys.stdout.write(formatted)

    sys.exit(exit_code)


if __name__ == "__main__":
    main()

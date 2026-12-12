import argparse

# https://stackoverflow.com/a/19476216/598057
import sys
from pathlib import Path

main_parser = argparse.ArgumentParser()

main_parser.add_argument(
    "input_path", type=str, help="One or more folders with *.sdoc files"
)

main_parser.add_argument(
    "--file",
    action="store_true",
    default=False,
    help="Enforce checking that input_path is a file",
)

main_parser.add_argument(
    "--dir",
    action="store_true",
    default=False,
    help="Enforce checking that input_path is a directory",
)

main_parser.add_argument(
    "--invert",
    action="store_true",
    default=False,
    help="Enforce checking that input_path is a file",
)

args = main_parser.parse_args()

invert: bool = args.invert
if not invert:
    if not Path(args.input_path).exists():
        print(  # noqa: T201
            f"error: path does not exist: {args.input_path}",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.file and not Path(args.input_path).is_file():
        print(  # noqa: T201
            f"error: path is not a file: {args.input_path}",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.dir and not Path(args.input_path).is_dir():
        print(  # noqa: T201
            f"error: path is not a directory: {args.input_path}",
            file=sys.stderr,
        )
        sys.exit(1)
else:
    if Path(args.input_path).exists():
        print(  # noqa: T201
            f"error: expected path to not exist, but it does: {args.input_path}",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.file and Path(args.input_path).is_file():
        print(  # noqa: T201
            f"error: expected path to not exist, but is a file: {args.input_path}",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.dir and Path(args.input_path).is_dir():
        print(  # noqa: T201
            f"error: expected path to not exist, but is a directory: {args.input_path}",
            file=sys.stderr,
        )
        sys.exit(1)
sys.exit(0)

import argparse
import filecmp
import sys
from pathlib import Path

main_parser = argparse.ArgumentParser()

main_parser.add_argument("lhs_file", type=str, help="")

main_parser.add_argument("rhs_file", type=str, help="")

args = main_parser.parse_args()

if not Path(args.lhs_file).exists():
    print(  # noqa: T201
        f"error: path does not exist: {args.lhs_file}", file=sys.stderr
    )
    sys.exit(1)
if not Path(args.rhs_file).exists():
    print(  # noqa: T201
        f"error: path does not exist: {args.rhs_file}", file=sys.stderr
    )
    sys.exit(1)

if not filecmp.cmp(args.lhs_file, args.rhs_file):
    print(  # noqa: T201
        f"error: files {args.lhs_file} and {args.rhs_file} are not identical"
    )
    sys.exit(1)

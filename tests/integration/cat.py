import sys
from pathlib import Path

if len(sys.argv) == 1 or len(sys.argv) != 2:
    print("error: expect one argument: input file.")  # noqa: T201
    sys.exit(1)

input_file = sys.argv[1]
if not Path(input_file).is_file():
    print(f"error: is not a file: {input_file}")  # noqa: T201
    sys.exit(1)

# How to make python 3 print() utf8
# https://stackoverflow.com/a/68007720/598057
# The file stays open as stdout, so it cannot use a with statement.
sys.stdout = open(1, "w", encoding="utf-8", closefd=False, buffering=1)  # noqa: SIM115

# How to print without a newline or space
# https://stackoverflow.com/a/71272802/598057
print(Path(input_file).read_text(encoding="utf-8"), end="")  # noqa: T201

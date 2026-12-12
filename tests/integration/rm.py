import os
import sys
from pathlib import Path


def rm_dir(directory: str) -> None:
    for root, dirs, files in os.walk(directory, topdown=False):
        for name in files:
            Path(root, name).unlink()
        for name in dirs:
            Path(root, name).rmdir()


if len(sys.argv) == 1 or len(sys.argv) != 2:
    print(  # noqa: T201
        "error: expect one argument: file or folder to be deleted."
    )
    sys.exit(1)

input_dir_or_file = sys.argv[1]
if Path(input_dir_or_file).is_dir():
    rm_dir(input_dir_or_file)
    sys.exit(0)

if Path(input_dir_or_file).is_file():
    Path(input_dir_or_file).unlink()
    sys.exit(0)

print(  # noqa: T201
    f"error: is neither a file or a folder: {input_dir_or_file}"
)
sys.exit(1)

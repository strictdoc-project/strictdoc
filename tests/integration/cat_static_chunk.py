"""
Print the HTML stored in a static-export chunk .js file.

The chunk file has the form
window.StrictDoc.chunks[...] = {"z": base64(gzip(html))}.
"""

import base64
import gzip
import json
import sys
from pathlib import Path

if len(sys.argv) != 2:
    print("error: expect one argument: input file.")  # noqa: T201
    sys.exit(1)

# The file stays open as stdout, so it cannot use a with statement.
sys.stdout = open(1, "w", encoding="utf-8", closefd=False, buffering=1)  # noqa: SIM115

with Path(sys.argv[1]).open(encoding="utf-8") as input_file:
    content = input_file.read()

payload = json.loads(content.split("] = ", 1)[1].rstrip().rstrip(";"))
if isinstance(payload, dict):
    payload = gzip.decompress(base64.b64decode(payload["z"])).decode("utf-8")
print(payload, end="")  # noqa: T201

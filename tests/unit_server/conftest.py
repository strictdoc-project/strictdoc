import os
import sys
from pathlib import Path

STRICTDOC_ROOT_PATH = os.path.abspath(os.path.join(__file__, "../../.."))
assert Path(STRICTDOC_ROOT_PATH).exists(), (
    f"does not exist: {STRICTDOC_ROOT_PATH}"
)
sys.path.append(STRICTDOC_ROOT_PATH)

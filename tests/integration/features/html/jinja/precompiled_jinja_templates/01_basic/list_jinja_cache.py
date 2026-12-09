"""
Print the files of the Jinja bytecode cache in the given temporary folder,
with their modification times. On POSIX systems, Jinja stores the files in
the folder _jinja2-cache-<uid> in the temporary folder. On Windows, Jinja
stores them in the temporary folder itself.
"""

import os
import sys
from pathlib import Path

temporary_folder = Path(sys.argv[1])
cache_files = sorted(
    str(path_)
    for pattern_ in ("__jinja2_*.cache", "_jinja2-cache*/__jinja2_*.cache")
    for path_ in temporary_folder.glob(pattern_)
)
print(f"Jinja bytecode cache files: {len(cache_files)}")  # noqa: T201
for cache_file_ in cache_files:
    print(  # noqa: T201
        f"{os.path.basename(cache_file_)} {Path(cache_file_).stat().st_mtime_ns}"
    )

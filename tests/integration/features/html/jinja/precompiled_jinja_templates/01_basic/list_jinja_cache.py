"""
Print the files of the Jinja bytecode cache in the given temporary folder,
with their modification times. On POSIX systems, Jinja stores the files in
the folder _jinja2-cache-<uid> in the temporary folder. On Windows, Jinja
stores them in the temporary folder itself.
"""

import glob
import os
import sys

temporary_folder = sys.argv[1]
cache_files = sorted(
    glob.glob(os.path.join(temporary_folder, "__jinja2_*.cache"))
    + glob.glob(
        os.path.join(temporary_folder, "_jinja2-cache*", "__jinja2_*.cache")
    )
)
print(f"Jinja bytecode cache files: {len(cache_files)}")  # noqa: T201
for cache_file_ in cache_files:
    print(  # noqa: T201
        f"{os.path.basename(cache_file_)} {os.stat(cache_file_).st_mtime_ns}"
    )

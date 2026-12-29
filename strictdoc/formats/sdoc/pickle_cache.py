"""
@relation(SDOC-SRS-95, scope=file)
"""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from strictdoc.core.project_config import ProjectConfig
from strictdoc.helpers.md5 import get_file_md5
from strictdoc.helpers.pickle import pickle_dump, pickle_load


@dataclass(frozen=True)
class FileState:
    mtime_ns: int
    size: int
    md5: str


@dataclass
class PickleCacheEntry:
    mtime_ns: int
    size: int
    md5: str
    content: Any


class PickleCache:
    @staticmethod
    def get_file_state(file_path: str) -> FileState:
        """
        Return the state of a file, to be passed to save_to_cache().

        Call this method before reading the file.
        """
        file_stat: os.stat_result = Path(file_path).stat()
        return FileState(
            mtime_ns=file_stat.st_mtime_ns,
            size=file_stat.st_size,
            md5=get_file_md5(file_path),
        )

    @staticmethod
    def read_from_cache(
        file_path: str, project_config: ProjectConfig, content_kind: str
    ) -> Any:
        path_to_cached_file: str = PickleCache.get_cached_file_path(
            file_path, project_config, content_kind
        )
        # A missing cache file is a cache miss. Opening the file directly
        # saves the stat() call of an os.path.isfile() check. An export
        # without changes reads a cache file for every document and every
        # source file.
        try:
            with Path(path_to_cached_file).open("rb") as cache_file:
                pickled_entry = cache_file.read()
        except FileNotFoundError:
            return None
        try:
            entry = pickle_load(pickled_entry)
        except Exception as exception_:
            msg = (
                "MUST NOT REACH HERE: "
                f"Error when unpickling a cache file: {path_to_cached_file}. "
                "To fix the issue, simply remove the cache file or the whole cache folder. "
                "Please report this exception to StrictDoc developers: "
                f"https://github.com/strictdoc-project/strictdoc/issues/new"
            )
            raise AssertionError(msg) from exception_

        # A None result (schema change, see pickle_load()) or an entry
        # written by a previous, incompatible cache format both count as a
        # cache miss.
        if not isinstance(entry, PickleCacheEntry):
            return None

        # Fast path: if the file's mtime and size are unchanged since the
        # entry was written, trust the cache without reading and hashing the
        # file's content. This is the common case on a no-op re-run and
        # turns the cache-freshness check into a single stat() call.
        file_stat = Path(file_path).stat()
        if (
            file_stat.st_mtime_ns == entry.mtime_ns
            and file_stat.st_size == entry.size
        ):
            return entry.content

        # Slow path: mtime/size changed (e.g., a git checkout touching the
        # file's mtime without changing its content). Fall back to a content
        # hash, like ccache/git do, before deciding the cache is stale.
        if get_file_md5(file_path) == entry.md5:
            # Content is unchanged: heal the entry so that the next read
            # hits the fast path again.
            entry.mtime_ns = file_stat.st_mtime_ns
            entry.size = file_stat.st_size
            with Path(path_to_cached_file).open("wb") as cache_file:
                cache_file.write(pickle_dump(entry))
            return entry.content

        return None

    @staticmethod
    def save_to_cache(
        content: Any,
        file_path: str,
        project_config: ProjectConfig,
        content_kind: str,
        file_state: FileState,
    ) -> None:
        # If the file changed after file_state was taken, the content can belong
        # to either version of the file. Do not cache it.
        # The comparison includes the MD5, because a file system with coarse
        # timestamps can give both versions the same mtime.
        if PickleCache.get_file_state(file_path) != file_state:
            return

        path_to_cached_file: str = PickleCache.get_cached_file_path(
            file_path, project_config, content_kind
        )
        path_to_cached_file_dir: str = os.path.dirname(path_to_cached_file)
        Path(path_to_cached_file_dir).mkdir(parents=True, exist_ok=True)

        entry: PickleCacheEntry = PickleCacheEntry(
            mtime_ns=file_state.mtime_ns,
            size=file_state.size,
            md5=file_state.md5,
            content=content,
        )
        pickled_entry: bytes = pickle_dump(entry)
        with Path(path_to_cached_file).open("wb") as cache_file:
            cache_file.write(pickled_entry)

    @staticmethod
    def get_cached_file_path(
        file_path: str, project_config: ProjectConfig, content_kind: str
    ) -> str:
        path_to_tmp_dir = project_config.get_path_to_cache_dir()

        full_path_to_file = (
            file_path
            if os.path.isabs(file_path)
            else os.path.abspath(file_path)
        )

        # File name contains an MD5 hash of its full path to ensure the
        # uniqueness of the cached items. Additionally, the unique file name
        # contains a full path to the output root to prevent collisions
        # between StrictDoc invocations running against the same set of SDoc
        # files in parallel.
        #
        # The file name is stable across content changes: unlike before, it
        # no longer embeds a content hash, because computing that hash is
        # exactly the per-run cost this cache is meant to avoid (see
        # read_from_cache()'s stat-based fast path). One cache entry is
        # reused and overwritten in place per input file, instead of
        # accumulating one file per historical content version.
        unique_identifier = project_config.output_dir + full_path_to_file
        unique_identifier_md5 = hashlib.md5(
            unique_identifier.encode("utf-8"), usedforsecurity=False
        ).hexdigest()
        file_name = Path(full_path_to_file).name + "_" + unique_identifier_md5

        return os.path.join(
            path_to_tmp_dir,
            content_kind,
            file_name,
        )

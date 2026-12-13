"""
Serve the local draw.io editor of the DRAWIO feature.

The local editor is used with drawio_editor="local" or drawio_path.

draw.io publishes its web app as draw.war with each release. The file is a
ZIP archive of static files plus the parts for a Java server, which the
editor in embed mode does not need. The StrictDoc server serves the static
files, so the diagram widget loads the editor without the internet.

With drawio_editor="local" and no drawio_path, StrictDoc downloads draw.war
of the version below. The widget is tested with this version, and the
checksum makes sure that the server serves exactly this file. Another
version goes through drawio_path.

@relation(SDOC-LLR-233, scope=file)
"""

import hashlib
import os
import shutil
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Optional

from strictdoc.core.project_config import ProjectConfig
from strictdoc.helpers.md5 import get_md5

DRAWIO_VERSION = "32.7.10"
DRAWIO_WAR_URL = (
    "https://github.com/jgraph/drawio/releases/download/"
    f"v{DRAWIO_VERSION}/draw.war"
)
# The digest that GitHub shows for draw.war of the release.
DRAWIO_WAR_SHA256 = (
    "104ca6c64479a0306b9e0d6c53df1e6f76de287758bd616b1cb0d2c29ae95ac3"
)

# The folders of draw.war for a Java server.
_SERVER_ONLY_FOLDERS = ("WEB-INF/", "META-INF/")

# Written last into an unpacked folder, so an interrupted unpacking is not
# taken for a complete one.
_COMPLETE_MARKER = ".strictdoc_complete"

# The download prints its progress after every this many bytes.
_PROGRESS_STEP = 5 * 1024 * 1024


def prepare_drawio_editor_folder(
    project_config: ProjectConfig,
) -> Optional[str]:
    """
    Return the folder of the local draw.io editor to serve.

    Return None if the project has no local editor or the download failed.

    A folder in drawio_path is served as it is. A draw.war file, from
    drawio_path or downloaded, is unpacked once into the StrictDoc cache.
    """
    drawio_path = project_config.drawio_path
    if drawio_path is not None:
        if Path(drawio_path).is_dir():
            return drawio_path
        return _unpack(drawio_path, project_config)
    if not project_config.is_drawio_editor_local():
        return None
    war_path = _download(project_config)
    if war_path is None:
        return None
    return _unpack(war_path, project_config)


def _download(project_config: ProjectConfig) -> Optional[str]:
    """
    Download draw.war of the pinned version into the StrictDoc cache, once.

    Return its path, or None if the download or the checksum failed. The
    server still starts in this case, without the diagram editor.
    """
    download_folder = os.path.join(
        project_config.get_path_to_cache_dir(), "drawio_download"
    )
    war_path = os.path.join(download_folder, f"draw-{DRAWIO_VERSION}.war")
    if Path(war_path).is_file():
        return war_path

    Path(download_folder).mkdir(parents=True, exist_ok=True)
    partial_path = war_path + ".part"
    print(  # noqa: T201
        f"Downloading the draw.io editor {DRAWIO_VERSION}: {DRAWIO_WAR_URL}"
    )
    checksum = hashlib.sha256()
    try:
        # DRAWIO_WAR_URL is a fixed https:// URL.
        with urllib.request.urlopen(  # noqa: S310
            DRAWIO_WAR_URL, timeout=60
        ) as response, Path(partial_path).open("wb") as war_file:
            downloaded = 0
            next_progress = _PROGRESS_STEP
            while chunk := response.read(1024 * 1024):
                war_file.write(chunk)
                checksum.update(chunk)
                downloaded += len(chunk)
                if downloaded >= next_progress:
                    print(  # noqa: T201
                        f"Downloading the draw.io editor: "
                        f"{downloaded // (1024 * 1024)} MB"
                    )
                    next_progress += _PROGRESS_STEP
        _check_checksum(checksum.hexdigest())
    except (OSError, urllib.error.URLError, ValueError) as exception:
        if Path(partial_path).exists():
            Path(partial_path).unlink()
        print(  # noqa: T201
            "error: The draw.io editor cannot be downloaded: "
            f"{exception}.\n"
            "The diagram editor does not work. Download draw.war from "
            f"{DRAWIO_WAR_URL} yourself and give its path in the "
            "drawio_path option of the project configuration."
        )
        return None
    Path(partial_path).replace(war_path)
    return war_path


def _check_checksum(checksum: str) -> None:
    """
    Raise ValueError if the checksum is not the one of the draw.io release.

    _download() handles the ValueError like a failed download: it deletes
    the partial file and prints the error.
    """
    if checksum != DRAWIO_WAR_SHA256:
        msg = "the file has another checksum than the draw.io release"
        raise ValueError(msg)


def _unpack(war_path: str, project_config: ProjectConfig) -> str:
    """
    Unpack draw.war into the StrictDoc cache and return the folder.

    The parts for a Java server are left out. The folder depends on the
    path, the size, and the modification time of the file, so a server start
    reuses it, and a new draw.war is unpacked again.
    """
    file_stat = Path(war_path).stat()
    cache_folder = os.path.join(
        project_config.get_path_to_cache_dir(), "drawio"
    )
    unpacked_folder = os.path.join(
        cache_folder,
        get_md5(f"{war_path}:{file_stat.st_size}:{file_stat.st_mtime_ns}"),
    )
    if Path(os.path.join(unpacked_folder, _COMPLETE_MARKER)).is_file():
        return unpacked_folder

    print(  # noqa: T201
        f"Unpacking the draw.io editor: {war_path} -> {unpacked_folder}"
    )
    # The unpacked editor takes over 100 MB, so the copies of an older
    # draw.war go away.
    shutil.rmtree(cache_folder, ignore_errors=True)
    with zipfile.ZipFile(war_path) as archive:
        # ZipFile.extract() removes ".." and absolute parts from the names,
        # so no file can be written outside the folder.
        for member_ in archive.infolist():
            if not member_.filename.startswith(_SERVER_ONLY_FOLDERS):
                archive.extract(member_, unpacked_folder)
    if not Path(os.path.join(unpacked_folder, "index.html")).is_file():
        msg = (
            "config: drawio_path: the archive has no index.html of the "
            f"draw.io editor: {war_path}."
        )
        raise ValueError(msg)
    with Path(os.path.join(unpacked_folder, _COMPLETE_MARKER)).open(
        "w", encoding="utf8"
    ):
        pass
    return unpacked_folder

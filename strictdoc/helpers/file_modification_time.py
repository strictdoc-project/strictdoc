import datetime
import os
from pathlib import Path


def get_file_modification_time(path: str) -> datetime.datetime:
    timestamp: float = Path(path).stat().st_mtime
    time = datetime.datetime.fromtimestamp(timestamp)
    return time


def set_file_modification_time(path: str, mod_time: datetime.datetime) -> None:
    assert os.path.isfile(path), path

    # Convert datetime to a timestamp.
    timestamp = mod_time.timestamp()
    # Set the modification time (and optionally access time)
    os.utime(path, times=(timestamp, timestamp))

import hashlib

from strictdoc.helpers.file_system import file_open_read_bytes


def get_md5(obj: str) -> str:
    return hashlib.md5(obj.encode("utf-8"), usedforsecurity=False).hexdigest()


def get_file_md5(path: str, buf_size: int = 65536) -> str:
    m = hashlib.md5(usedforsecurity=False)
    with file_open_read_bytes(path) as f:
        b = f.read(buf_size)
        while len(b) > 0:
            m.update(b)
            b = f.read(buf_size)
    return m.hexdigest()

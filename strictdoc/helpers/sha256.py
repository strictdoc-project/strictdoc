import hashlib
import uuid
from typing import Union


def get_sha256(byte_array: bytes) -> str:
    return hashlib.sha256(byte_array).hexdigest()


def get_random_sha256() -> str:
    uid = uuid.uuid4()
    return hashlib.sha256(uid.bytes).hexdigest()


def is_sha256(content: Union[bytes, str]) -> bool:
    return len(content) == 64

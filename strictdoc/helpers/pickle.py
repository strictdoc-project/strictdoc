import pickle
from typing import Any, Optional


def pickle_dump(obj: Any) -> bytes:
    return pickle.dumps(obj, pickle.HIGHEST_PROTOCOL)


def pickle_load(content: bytes) -> Optional[Any]:
    try:
        # The callers pass files that StrictDoc wrote with pickle_dump(): the
        # cache files and the project config of the server.
        return pickle.loads(content)  # noqa: S301
    except AttributeError:
        # Known issue: when SDoc schema, e.g., core classes, changes,
        # unpicking results in Exceptions. So far, only the AttributeError
        # was observed.
        return None

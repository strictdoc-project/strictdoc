import dataclasses
import json
from typing import Any


def serialize_to_json_bytes(obj: Any) -> bytes:
    """
    Serialize an object to compact JSON, encoded as UTF-8.

    Besides the types that the json module supports, sets become arrays and
    dataclass instances become objects.

    NaN and Infinity raise a ValueError because JSON cannot represent them.
    """
    return json.dumps(
        obj,
        allow_nan=False,
        default=_convert_to_json_type,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _convert_to_json_type(obj: Any) -> Any:
    if isinstance(obj, set):
        return list(obj)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        # dataclasses.asdict() copies all nested values. The JSON encoder calls
        # this function for each nested dataclass, so one level is enough.
        return {
            field_.name: getattr(obj, field_.name)
            for field_ in dataclasses.fields(obj)
        }
    raise TypeError(type(obj))

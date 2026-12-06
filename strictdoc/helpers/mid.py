import uuid

from typing_extensions import Self


class MID(str):
    __slots__ = ()

    def __new__(cls, mid_value: str) -> Self:
        assert isinstance(mid_value, str), mid_value
        assert len(mid_value) > 0, mid_value
        return super().__new__(cls, mid_value)

    @staticmethod
    def create() -> "MID":
        return MID(uuid.uuid4().hex)

    def get_string_value(self) -> str:
        return str(self)

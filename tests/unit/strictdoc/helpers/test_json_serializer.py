import json
from dataclasses import dataclass
from typing import Optional, Tuple

import pytest

from strictdoc.helpers.json_serializer import serialize_to_json_bytes


@dataclass(frozen=True)
class Node:
    title: str
    count: Optional[int]
    children: Tuple["Node", ...]


def test_writes_compact_json_with_utf8_characters() -> None:
    result = serialize_to_json_bytes({"TITLE": "Größe ≥ 5 µm", "UID": "ÄÖÜß"})

    assert result == '{"TITLE":"Größe ≥ 5 µm","UID":"ÄÖÜß"}'.encode()


def test_escapes_quotes_backslashes_and_control_characters() -> None:
    result = serialize_to_json_bytes('"a"\\b\n\t\x01')

    assert result == b'"\\"a\\"\\\\b\\n\\t\\u0001"'


def test_writes_nested_dataclasses_as_objects() -> None:
    child_node = Node(title="Kind", count=None, children=())
    root_node = Node(title="Übersicht", count=1, children=(child_node,))

    result = serialize_to_json_bytes(root_node)

    expected_json = (
        '{"title":"Übersicht","count":1,"children":'
        '[{"title":"Kind","count":null,"children":[]}]}'
    )
    assert result == expected_json.encode()


def test_writes_sets_as_arrays() -> None:
    result = json.loads(
        serialize_to_json_bytes({"term": {3, 1, 2}, "empty": set()})
    )

    assert sorted(result["term"]) == [1, 2, 3]
    assert result["empty"] == []


def test_writes_non_string_keys_as_strings() -> None:
    result = serialize_to_json_bytes(
        {7: "int", 1.5: "float", True: "bool", None: "none"}
    )

    assert result == b'{"7":"int","1.5":"float","true":"bool","null":"none"}'


def test_rejects_unsupported_keys_and_values() -> None:
    with pytest.raises(TypeError):
        serialize_to_json_bytes({("tuple",): "value"})
    with pytest.raises(TypeError, match="object"):
        serialize_to_json_bytes({"key": object()})


@pytest.mark.parametrize("number", [float("nan"), float("inf"), -float("inf")])
def test_rejects_numbers_without_json_representation(number: float) -> None:
    with pytest.raises(ValueError, match="not JSON compliant"):
        serialize_to_json_bytes({"key": number})

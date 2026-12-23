from strictdoc.core.query_engine.query_object import (
    AllInExpression,
    AnyInExpression,
    EqualExpression,
    InExpression,
    NodeContainsAnyFreeTextExpression,
    NodeFieldExpression,
    NodeHasParentRequirementsExpression,
    NodeIsRequirementExpression,
    NodeIsSectionExpression,
    NoneInExpression,
    NotEqualExpression,
    NotExpression,
    OrExpression,
    Query,
    StringExpression,
)
from strictdoc.core.query_engine.query_reader import QueryReader


def assert_query_rejected(query: str) -> None:
    try:
        QueryReader.read(query)
    except Exception:  # noqa: BLE001
        return
    msg = f"Query was expected to be rejected: {query}"
    raise AssertionError(msg)


def test_30_equal_expression_two_node_field_expressions() -> None:
    query = """\
node["TITLE"] == node["TITLE2"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, EqualExpression)
    assert isinstance(
        query_object.root_expression.lhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.lhs_expr.field_name == "TITLE"
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TITLE2"


def test_31_equal_expression_node_field_expression_and_string() -> None:
    query = """\
node["TITLE"] == "FOO"\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, EqualExpression)
    assert isinstance(
        query_object.root_expression.lhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.lhs_expr.field_name == "TITLE"
    assert isinstance(query_object.root_expression.rhs_expr, StringExpression)
    assert query_object.root_expression.rhs_expr.string == "FOO"


def test_32_node_field_expression_with_underscore_and_hyphen() -> None:
    query = """\
node["VERIFICATION_METHOD"] == node["VERIFICATION-METHOD"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, EqualExpression)
    assert isinstance(
        query_object.root_expression.lhs_expr, NodeFieldExpression
    )
    assert (
        query_object.root_expression.lhs_expr.field_name
        == "VERIFICATION_METHOD"
    )
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert (
        query_object.root_expression.rhs_expr.field_name
        == "VERIFICATION-METHOD"
    )


def test_40_non_equal_expression() -> None:
    query = """\
node["TITLE"] != node["TITLE2"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, NotEqualExpression)
    assert isinstance(
        query_object.root_expression.lhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.lhs_expr.field_name == "TITLE"
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TITLE2"


def test_50_in_expression_two_node_field_expressions() -> None:
    query = """\
node["TITLE"] in node["TITLE2"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, InExpression)
    assert isinstance(
        query_object.root_expression.lhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.lhs_expr.field_name == "TITLE"
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TITLE2"


def test_51_in_expression_node_field_expression_and_string() -> None:
    query = """\
node["TITLE"] in "FOO"\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, InExpression)
    assert isinstance(
        query_object.root_expression.lhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.lhs_expr.field_name == "TITLE"
    assert isinstance(query_object.root_expression.rhs_expr, StringExpression)
    assert query_object.root_expression.rhs_expr.string == "FOO"


def test_52_in_expression_with_string_and_node_field_expression() -> None:
    query = """\
"CRUD" in node["TITLE"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, InExpression)
    assert isinstance(query_object.root_expression.lhs_expr, StringExpression)
    assert query_object.root_expression.lhs_expr.string == "CRUD"
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TITLE"


def test_53_any_in_expression_with_string_list_and_node_field_expression() -> (
    None
):
    query = """\
any(["A", "B"]) in node["TAGS"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, AnyInExpression)
    assert [
        string_expression.string
        for string_expression in query_object.root_expression.lhs_expr.strings
    ] == ["A", "B"]
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TAGS"


def test_54_all_in_expression_with_string_list_and_node_field_expression() -> (
    None
):
    query = """\
all(["A", "B"]) in node["TAGS"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, AllInExpression)
    assert [
        string_expression.string
        for string_expression in query_object.root_expression.lhs_expr.strings
    ] == ["A", "B"]
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TAGS"


def test_55_none_in_expression_with_string_list_and_node_field_expression() -> (
    None
):
    query = """\
none(["A", "B"]) in node["TAGS"]\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, NoneInExpression)
    assert [
        string_expression.string
        for string_expression in query_object.root_expression.lhs_expr.strings
    ] == ["A", "B"]
    assert isinstance(
        query_object.root_expression.rhs_expr, NodeFieldExpression
    )
    assert query_object.root_expression.rhs_expr.field_name == "TAGS"


def test_56_bare_list_items_are_not_supported() -> None:
    assert_query_rejected('any([A, B]) in node["TAGS"]')


def test_57_reverse_list_field_semantics_are_not_supported() -> None:
    assert_query_rejected('all(node["TAGS"]) in ["A", "B"]')


def test_61_node_has_parent_requirements() -> None:
    query = """\
node.has_parent_requirements\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(
        query_object.root_expression, NodeHasParentRequirementsExpression
    )


def test_62_node_is_requirement() -> None:
    query = """\
node.is_requirement\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, NodeIsRequirementExpression)


def test_63_node_is_section() -> None:
    query = """\
node.is_section\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, NodeIsSectionExpression)


def test_81_or_expression() -> None:
    query = """\
(node["TITLE"] == "FOO" or node["TITLE2"] == "BAR")\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, OrExpression)
    assert isinstance(
        query_object.root_expression.expressions[0], EqualExpression
    )
    assert isinstance(
        query_object.root_expression.expressions[1], EqualExpression
    )


def test_82_nested_or_expression() -> None:
    query = """\
("FOO" == "FOO" or ("FOO" == "FOO" or "FOO" == "FOO"))\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, OrExpression)
    assert isinstance(
        query_object.root_expression.expressions[0], EqualExpression
    )
    assert isinstance(query_object.root_expression.expressions[1], OrExpression)


def test_90_not_expression() -> None:
    query = """\
not node["TITLE"] == "FOO"\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(query_object.root_expression, NotExpression)
    assert isinstance(query_object.root_expression.expression, EqualExpression)


def test_95_contains_any_free_text() -> None:
    query = """\
node.contains_any_text\
"""
    query_object = QueryReader.read(query)
    assert isinstance(query_object, Query)
    assert isinstance(
        query_object.root_expression, NodeContainsAnyFreeTextExpression
    )

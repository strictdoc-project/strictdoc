from strictdoc.helpers.string import create_safe_acronym


def test_01() -> None:
    input_string = "Hello World"
    result = create_safe_acronym(input_string)
    assert result == "HW"


def test_02() -> None:
    input_string = "HelloWorld"
    result = create_safe_acronym(input_string)
    assert result == "H"


def test_03() -> None:
    input_string = "Hello 1orld"
    result = create_safe_acronym(input_string)
    assert result == "H"


def test_04() -> None:
    input_string = "hello world"
    result = create_safe_acronym(input_string)
    assert result == "HW"


def test_05() -> None:
    input_string = "F.A.Q"
    result = create_safe_acronym(input_string)
    assert result == "FAQ"


def test_06() -> None:
    input_string = "Specification - Subsystem A"
    result = create_safe_acronym(input_string)
    assert result == "SSA"

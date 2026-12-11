from src.foo import foo


def test_foo() -> None:
    """
    @relation(REQ-1, scope=function)
    """
    assert foo()

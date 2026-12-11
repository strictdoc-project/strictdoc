class Foo:
    """@relation(REQ-001, scope=class, role=Implementation)"""


def foo() -> None:
    """@relation(REQ-001, scope=function, role=Implementation)"""


# @relation(REQ-001, scope=range_start, role=Implementation)
def bar1() -> None:
    pass


def bar2() -> None:
    pass
# @relation(REQ-001, scope=range_end)


if __name__ == "__main__":
    # @relation(REQ-001, scope=line, role=Implementation)
    pass

"""
@relation(SECT-1, scope=file)
"""

def hello_world() -> None:
    """
    @relation(SECT-1, scope=function)
    """

    # @relation(SECT-1, scope=range_start)
    print("hello world")  # noqa: T201
    # @relation(SECT-1, scope=range_end)

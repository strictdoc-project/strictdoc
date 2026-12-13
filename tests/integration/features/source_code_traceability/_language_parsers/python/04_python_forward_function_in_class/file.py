class Foo:
    class Bar:  # noqa: D106
        class Baz:  # noqa: D106
            def hello_world(self) -> None:
                print("hello world")  # noqa: T201

    def hello_world(self) -> None:
        """
        @relation(REQ-1, scope=function)
        """
        # @relation(REQ-1, scope=range_start)
        print("hello world")  # noqa: T201
        # @relation(REQ-1, scope=line)
        print("hello world")  # noqa: T201
        print("hello world")  # noqa: T201
        # @relation(REQ-1, scope=range_end)

def hello_world_2() -> None:
    print("hello world")  # noqa: T201

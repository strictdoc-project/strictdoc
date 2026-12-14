import unittest

from src.foo import foo


class TestFoo(unittest.TestCase):
    def test_foo(self) -> None:
        """
        @relation(REQ-1, scope=function)
        """
        assert foo()

    def test_second_method_in_class(self) -> None:
        """
        @relation(REQ-2, scope=function)
        """
        assert foo()

    @unittest.skipIf(condition=False, reason="This test is never skipped")
    def test_with_decorator(self) -> None:
        """
        @relation(REQ-3, scope=function)
        """
        assert foo()

    @unittest.skipIf(condition=False, reason="This test is never skipped")
    @unittest.skipUnless(condition=True, reason="This test is never skipped")
    def test_with_multiple_decorators(self) -> None:
        """
        @relation(REQ-4, scope=function)
        """
        assert foo()

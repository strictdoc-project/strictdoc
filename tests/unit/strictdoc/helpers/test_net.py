from strictdoc.helpers.net import is_valid_host


def test_is_valid_host() -> None:
    assert is_valid_host("192.168.1.1") is True  # Valid IPv4.
    assert is_valid_host("::1") is True  # Valid IPv6.
    assert is_valid_host("example.com") is True  # Valid hostname.
    assert is_valid_host("sub.domain.org") is True  # Valid hostname.
    assert is_valid_host("-badhost.com") is False  # Starts with `-`.
    assert (
        is_valid_host("invalid_host!") is False
    )  # Contains invalid characters.
    assert is_valid_host("a" * 300 + ".com") is False  # Too long (>253 chars).

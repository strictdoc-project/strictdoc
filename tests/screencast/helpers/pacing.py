from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page


def pause(page: Page, seconds: float = 1.0) -> None:
    """
    Pause for a beat, for viewers to register what just happened.
    """
    page.wait_for_timeout(int(seconds * 1000))

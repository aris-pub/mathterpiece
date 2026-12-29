"""What the tests of this folder share."""

import pytest

from ..live import Page

rule = pytest.mark.rule
near = pytest.approx


def fault(reason: str):
    """A test of a claim that the code breaks today. It may fail at its assertion only."""
    raises = (AssertionError, pytest.fail.Exception)
    return pytest.mark.xfail(strict=True, raises=raises, reason=f"FAULT {reason}")


def move(target: str, to: str, duration: float = 1) -> str:
    return f"(move {target} (to {to}) (duration {duration}))"


def in_order(*members: str) -> str:
    return f"(in-order {' '.join(members)})"


def at_once(*members: str) -> str:
    return f"(at-once {' '.join(members)})"


def button(name: str, movement: str, more: str = "") -> str:
    return f"(button {name} {movement} {more}) "


def act(page: Page, *acts) -> None:
    """Presses a button for each name, and lets time pass for each number of seconds."""
    for a in acts:
        if isinstance(a, str):
            page.press(a)
        else:
            page.wait(a, 0.125)

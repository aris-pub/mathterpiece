"""What the conformance tests of docs/spec/time.md share: imports, sources and helpers."""

import pytest

from .. import support
from ..support import accepted, compile_error, mtpc, obj, rejected, same_meaning, value

rule = pytest.mark.rule


K = "(real k 0) (real j 0) "
SCENE = "(scene s (circle c (r 1)) (group g (circle a (r 1)) (circle e (r 2))))\n"


def button(movement: str, before: str = "") -> str:
    """A source whose button b plays the movement, with the reals k and j and what comes before."""
    return f"{K}{before}(button b {movement})"


def effect(d: dict, name: str = "b") -> list:
    """The expression of the movement that a control plays, in a .mtpc."""
    return obj(d, name)["effect"]


def group(movement: list) -> dict:
    """The parts of a movement group."""
    assert movement[0] == "with-lag"
    return movement[2]


def moves(movement) -> list[dict]:
    """The parts of each move with a target in a movement, in the order written."""
    return [m for m in support.moves(movement) if m["target"] is not None]


def target(d: dict, move: dict) -> tuple:
    """The name and the attribute of the target of a move."""
    ((i, attr),) = move["target"]
    return d["objects"][i]["name"], attr


__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "mtpc",
    "obj",
    "rejected",
    "same_meaning",
    "value",
    "rule",
    "K",
    "SCENE",
    "button",
    "effect",
    "moves",
    "target",
    "group",
]

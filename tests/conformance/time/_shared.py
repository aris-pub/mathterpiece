"""What the conformance tests of docs/spec/time.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, mtpc, obj, rejected, same_meaning, value

rule = pytest.mark.rule


K = "(real k 0) (real j 0) "
SCENE = "(scene s (circle c (r 1)) (group g (circle a (r 1)) (circle e (r 2))))\n"


def button(movement: str, before: str = "") -> str:
    """A source whose button b plays the movement, with the reals k and j and what comes before."""
    return f"{K}{before}(button b {movement})"


def effect(d: dict, name: str = "b") -> list:
    """The steps of the animation that the control or listener of that name plays, in a .mtpc."""
    return d["objects"][obj(d, name)["animation"]]["steps"]


def moves(step: list) -> list:
    """Each move step of a tree of steps, in the order of the tree."""
    if step[0] == "move":
        return [step]
    if step[0] == "wait":
        return []
    if step[0] == "loop":
        return moves(step[2])
    if step[0] == "if":
        return moves(step[2]) + moves(step[3])
    return [m for s in step[1:] for m in moves(s)]


def target(d: dict, step: list) -> tuple:
    """The name and the attribute of the target of a move step."""
    i, attr = step[1]
    return d["objects"][i]["name"], attr


def ends(d: dict, step: list) -> dict:
    """The transition of a move step, which holds its ends."""
    return d["objects"][step[2]]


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
    "ends",
]

"""What the conformance tests of docs/spec/time.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, mtpc, obj, rejected, same_meaning, value

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


MOVEMENT_FORM = xfail("mtp-kir3", "a movement is declared with transition, not movement")

MOVE_VALUE = xfail("mtp-kir3", "a move is not an expression that a let may bind")

LAG = xfail("mtp-idcs", "a movement takes no lag")

WITH_LAG = xfail("mtp-08wd.10", "the compiler has no with-lag")

NO_DURATION = xfail("mtp-08wd.15", "a move with no duration is a compile error")

ROUNDS = xfail("mtp-08wd.17", "a movement group repeats with (loop …), not (rounds …)")

GROUPS = xfail("mtp-cg47", "in-order and at-once are written only inside an (animation …)")

JUMP = xfail("mtp-96um", "the compiler calls jump set")

TEMPLATE = xfail("mtp-cg47", "an animation that takes parameters is declared with choreo")

TEMPLATE_ARGUMENT = xfail(
    "mtp-cg47 and mtp-08wd.5",
    "an animation that takes parameters is a choreo, whose arguments must be known when compiling",
)

PARAMETER_TARGET = xfail(
    "mtp-cg47 and mtp-ydd4.7.56",
    "an animation that takes parameters is a choreo, and a parameter whose argument is a name is "
    "that name",
)

DISCRETE = xfail("mtp-08wd.16", "a movement of a bool or a string may take any duration")

LERP = xfail("mtp-08wd.16", "lerp is not a built-in function")

UNIT = xfail("mtp-vc5g", "unit is not a built-in type")

MEMBER_DEFAULTS = xfail("mtp-ydd4.7.26", "the defaults of a group apply at any depth")

DICE_ROLL = xfail("mtp-ydd4.7.89", "the file rand names dice-roll roll-dice")

DOC = xfail("mtp-08wd.26", "a movement takes no (doc …)")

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
    "xfail",
    "MOVEMENT_FORM",
    "MOVE_VALUE",
    "LAG",
    "WITH_LAG",
    "NO_DURATION",
    "ROUNDS",
    "GROUPS",
    "JUMP",
    "TEMPLATE",
    "TEMPLATE_ARGUMENT",
    "PARAMETER_TARGET",
    "DISCRETE",
    "LERP",
    "UNIT",
    "MEMBER_DEFAULTS",
    "DICE_ROLL",
    "DOC",
    "K",
    "SCENE",
    "button",
    "effect",
    "moves",
    "target",
    "ends",
]

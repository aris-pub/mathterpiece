"""What the conformance tests of docs/spec/reactivity.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, mtpc, obj, rejected

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


AS = xfail("mtp-ydd4.7.100", "no listener takes (as N), and an on-drag reads the name pointer")

MOVEMENT_REQUIRED = xfail("mtp-ydd4.7.100", "a listener with no movement compiles")

INSTANT = xfail("mtp-ydd4.7.100", "an on-drag holds one move, written without a duration")

INSTANT_GROUP = xfail(
    "mtp-ydd4.7.100 and mtp-cg47",
    "an on-drag holds one move, and an at-once is written only inside an (animation …)",
)

TERM_DRAG = xfail("mtp-ydd4.7.64", "a term takes only on-click, on-enter and on-leave")

GROUPS = xfail("mtp-cg47", "in-order and at-once are written only inside an (animation …)")

SCENE = (
    "(real k 0) (real j 0) (point q [0 0])"
    " (scene s (circle c (r 1)) (group g (circle a (r 1)) (circle e (r 2))))"
    " (formula f $'\\term{t}{x}')\n"
)
MOVE = "(move k (to 1) (duration 1))"

# Each listener on a shape, written with the movement and the guard that the tests give it. The
# on-drag is written with the sugar (on-drag S S.pos), which the compiler reads today.
ON_SHAPE = {
    "on-drag": "(on-drag c c.pos{args} (<= c.x 5))",
    "on-click": f"(on-click c {MOVE}{{args}} (<= k 5))",
    "on-release": f"(on-release c {MOVE}{{args}} (<= k 5))",
    "on-dragstart": f"(on-dragstart c {MOVE}{{args}} (<= k 5))",
    "on-dragend": f"(on-dragend c {MOVE}{{args}} (<= k 5))",
    "on-enter": f"(on-enter c {MOVE}{{args}} (<= k 5))",
    "on-leave": f"(on-leave c {MOVE}{{args}} (<= k 5))",
}

POINTERMOVE = "(on-pointermove (as p) (move k (to p.x) (duration 0)){args} (<= k 5))"

STOP_PROPAGATION = ["on-click", "on-release", "on-dragstart", "on-dragend"]


def canvas(listener: str) -> str:
    """A source with a canvas v of the scene whose body holds the listener."""
    return f"{SCENE}(canvas v s {listener})"


def display(listener: str) -> str:
    """A source with a display d of the formula whose body holds the listener."""
    return f"{SCENE}(display d f {listener})"


def listener(d: dict, kind: str) -> dict:
    (found,) = [o for o in d["objects"] if o["kind"] == kind]
    return found


__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "mtpc",
    "obj",
    "rejected",
    "rule",
    "xfail",
    "AS",
    "MOVEMENT_REQUIRED",
    "INSTANT",
    "INSTANT_GROUP",
    "TERM_DRAG",
    "GROUPS",
    "SCENE",
    "MOVE",
    "ON_SHAPE",
    "POINTERMOVE",
    "STOP_PROPAGATION",
    "canvas",
    "display",
    "listener",
]

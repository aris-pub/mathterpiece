"""What the conformance tests of docs/spec/lifecycle.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, mtpc, rejected

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


GROUPS = xfail("mtp-cg47", "in-order and at-once are written only inside an (animation …)")

ROUNDS = xfail("mtp-08wd.17", "a movement group repeats with (loop …), not (rounds …)")

TEMPLATE = xfail("mtp-cg47", "an animation that takes parameters is declared with choreo")

ONE_ON_VIEW = xfail("mtp-08wd.18", "the compiler accepts several on-view listeners in a canvas")

VIEW_MOVEMENT = xfail("mtp-08wd.35", "an on-view and an on-ready with no movement compile")

SHOW_DOC = xfail(
    "mtp-cg47 and mtp-08wd.26",
    "an at-once is written only inside an (animation …), and an on-show takes no (doc …)",
)

SCENE = (
    "(real k 0) (real j 0) (bool show false)"
    " (scene s (circle c (r 1)) (circle d (r 1)) (group g (circle a (r 1)) (circle e (r 2))))"
    " (formula f $'\\term{t}{x}')\n"
)
MOVE = "(move k (to 1) (duration 1))"

VIEW_LISTENERS = ["on-view", "on-ready", "on-live", "on-quiet"]


def appear(*shapes: str, extra: str = "") -> str:
    """A movement that writes 1 to the drawn and the opacity of each shape, and then extra."""
    moves = " ".join(
        f"(move {x}.drawn (to 1) (duration 0)) (move {x}.opacity (to 1) (duration 1))"
        for x in shapes
    )
    return f"(at-once {moves}{extra})"


def view_listener(kind: str, args: str = "") -> str:
    """A view listener of that kind with the move of k and the arguments, in a canvas body."""
    own = f"({kind} {MOVE}{args})"
    return f"(on-live {MOVE}) {own}" if kind == "on-quiet" else own


def canvas(*items: str) -> str:
    """A source with a canvas v of the scene whose body holds the items."""
    return f"{SCENE}(canvas v s {' '.join(items)})"


def shown(*items: str) -> str:
    """A source with a canvas v that draws c, d and g while show is true, and holds the items."""
    return f"{SCENE}(canvas v (when show c) (when show d) (when show g) {' '.join(items)})"


def listener(d: dict, kind: str) -> dict:
    (found,) = [o for o in d["objects"] if o["kind"] == kind]
    return found


__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "mtpc",
    "rejected",
    "rule",
    "xfail",
    "GROUPS",
    "ROUNDS",
    "TEMPLATE",
    "ONE_ON_VIEW",
    "VIEW_MOVEMENT",
    "SHOW_DOC",
    "SCENE",
    "MOVE",
    "VIEW_LISTENERS",
    "appear",
    "view_listener",
    "canvas",
    "shown",
    "listener",
]

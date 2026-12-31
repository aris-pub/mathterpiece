"""What the conformance tests of docs/spec/lifecycle.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, mtpc, rejected

rule = pytest.mark.rule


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


# The ways to write one on-show or one on-hide for each of several circles, with a foreach.
EACH = {
    "a list": "(foreach q {c d} (KIND q MOVEMENT))",
    "the members of a group": "(foreach q g.members (KIND q MOVEMENT))",
    "built names": "(foreach i 3 (KIND @'n-{i}' MOVEMENT))",
}


def in_a_foreach(over: str, kind: str, body: str, how: str) -> str:
    """A source with a listener of that kind on each of several circles, whose movement is body with
    the circle in place of X: written in the listener, in an animation that the listener uses, or in
    an animation that is used by the animation that the listener uses."""
    shape = "@'n-{i}'" if over == "built names" else "q"
    use = {
        "inline": body.replace("X", shape),
        "an animation": f"(enter {shape})",
        "an animation in an animation": f"(outer {shape})",
    }[how]
    listeners = EACH[over].replace("KIND", kind).replace("MOVEMENT", use)
    return (
        "(real k 0) (bool show false)"
        " (scene s (circle c (r 1)) (circle d (r 1)) (circle z (r 1))"
        " (group g (circle a (r 1)) (circle e (r 2)))"
        " (group h (foreach i 3 (circle @'n-{i}' (r 1)))))\n"
        f"(animation enter ((circle x)) {body.replace('X', 'x')})"
        " (animation outer ((circle y)) (enter y))\n"
        f"(canvas v (when show c) (when show d) (when show g) (when show h) {listeners})"
    )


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
    "SCENE",
    "MOVE",
    "VIEW_LISTENERS",
    "appear",
    "view_listener",
    "canvas",
    "shown",
    "EACH",
    "in_a_foreach",
    "listener",
]

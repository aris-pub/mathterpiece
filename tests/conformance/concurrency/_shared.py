"""What the conformance tests of docs/spec/concurrency.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, mtpc, rejected

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


GROUPS = xfail("mtp-cg47", "in-order and at-once are written only inside an (animation …)")

GROUPS_AND_DURATION = xfail(
    "mtp-cg47 and mtp-08wd.15",
    "in-order and at-once are written only inside an (animation …), and a move needs a duration",
)

WITH_LAG = xfail(
    "mtp-idcs and mtp-08wd.10",
    "the compiler has no with-lag, and checks only the members of an at-once",
)

ROUNDS = xfail("mtp-08wd.17", "a movement group repeats with (loop …), not (rounds …)")

SHIFT = xfail(
    "mtp-cg47 and mtp-1vyc",
    "an at-once is written only inside an (animation …), and a group has a translate and no shift",
)

SCENE = (
    "(real k 0) (real j 0) (point q [0 0]) (bool show false)"
    " (scene s (circle c (r 1)) (group g (circle a (r 1)) (circle e (r 2)))"
    " (polyline pl (points {[0 0] [1 1]})))\n"
)
MOVE = "(move k (to 1) (duration 1))"
SHOW = "(at-once (move c.drawn (to 1) (duration 0)) (move c.opacity (to 1) (duration 1)))"

# Every writer but on-show and on-hide, written with its kind and with {args} where its named
# arguments go.
WRITERS = {
    "button": f"(button w {MOVE}{{args}})",
    "play": f"(play w {MOVE}{{args}})",
    "stepper": f"(stepper w {MOVE}{{args}})",
    "on-drag": "(canvas v s (on-drag c c.pos{args}))",
    "on-click": f"(canvas v s (on-click c {MOVE}{{args}}))",
    "on-pointermove": "(canvas v s (on-pointermove q{args}))",
    "on-release": f"(canvas v s (on-release c {MOVE}{{args}}))",
    "on-dragstart": f"(canvas v s (on-dragstart c {MOVE}{{args}}))",
    "on-dragend": f"(canvas v s (on-dragend c {MOVE}{{args}}))",
    "on-enter": f"(canvas v s (on-enter c {MOVE}{{args}}))",
    "on-leave": f"(canvas v s (on-leave c {MOVE}{{args}}))",
    "on-view": f"(canvas v s (on-view {MOVE}{{args}}))",
    "on-ready": f"(canvas v s (on-ready {MOVE}{{args}}))",
    "on-live": f"(canvas v s (on-live {MOVE}{{args}}))",
    "on-quiet": f"(canvas v s (on-live {MOVE}) (on-quiet {MOVE}{{args}}))",
}


def writer(d: dict, kind: str) -> dict:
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
    "GROUPS_AND_DURATION",
    "WITH_LAG",
    "ROUNDS",
    "SHIFT",
    "SCENE",
    "MOVE",
    "SHOW",
    "WRITERS",
    "writer",
]

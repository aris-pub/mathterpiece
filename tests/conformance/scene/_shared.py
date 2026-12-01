"""What the conformance tests of docs/spec/scene.md share: imports, sources and helpers."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from ..support import (
    accepted,
    compile_error,
    examples,
    free,
    mtpc,
    obj,
    same_meaning,
    value,
)

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


FRAMES = xfail(
    "mtp-1vyc", "shapes, groups and the scene take translate and transform, not frame attributes"
)

BEZIER = xfail("mtp-qnws", "the shape bezier is named curve")

FACE = xfail("mtp-1vyc", "a text takes its font with (font F), and has no attribute face")

GROUP_ATTRIBUTES = xfail(
    "mtp-08wd.13", "clip, fixed-size, gap, align and doc are not attributes of a group"
)

SPREAD_NONE = xfail(
    "mtp-ydd4.7.104", "a spread over a member with no such attribute, or over a group, is an error"
)

POINTER_EVENTS = xfail("mtp-327t", "pointer-events on a group is a default for its members")

EXISTS_WHEN_ORDER = xfail("mtp-ydd4.7.10", "an exists-when in a group may come before its shape")

FIXED_POSITIONS = xfail(
    "mtp-08wd.40", "a read of a member of a fixed-size group outside it reads the member"
)

TEXT_BOX = xfail("mtp-08wd.39", "the box points of a text are a compile error")

DOC = xfail("mtp-08wd.36", "doc is not an attribute of a shape or of the scene")

DOT_STRING = xfail("mtp-g3xb", "(. X K) takes a label, not a string, as K")

TEXT_VALUE = xfail("mtp-08wd.37", "a text with no value compiles")

FIXED_SIZE_CONST = xfail("mtp-08wd.38", "fixed-size takes only the literals true and false")

# The attributes of (like shape) other than the frame, each written with its default.
LIKE_SHAPE = (
    "(fill (light-dark #'000000' #'ffffff')) (stroke none) (stroke-width 1) (opacity 1)"
    " (fill-opacity 1) (stroke-opacity 1) (dash {} 0) (line-cap 'butt') (line-join 'miter')"
    " (drawn 1) (pointer-events true)"
)

FRAME = "(shift-x 0) (shift-y 0) (rotate 0) (scale-x 1) (scale-y 1)"

HEADS = "(head-start none) (head-end none) (head-size 1)"

# Each kind of shape that is not a group, as a declaration with no named argument, and with every
# named argument that its own signature adds to (like shape) written with its default.
KINDS = {
    "circle": ("(circle k)", "(circle k (x 0) (y 0) (r 1))"),
    "rect": ("(rect k)", "(rect k (x 0) (y 0) (width 1) (height 1) (rx 0) (ry 0))"),
    "ellipse": ("(ellipse k)", "(ellipse k (x 0) (y 0) (rx 1) (ry 1))"),
    "arc": ("(arc k)", f"(arc k (x 0) (y 0) (r 1) (from 0) (to 360) {HEADS})"),
    "ring": ("(ring k)", "(ring k (x 0) (y 0) (r 1) (width 0.5) (from 0) (to 360))"),
    "text": ("(text k 'a')", "(text k 'a' (x 0) (y 0) (halign 'start') (valign 'baseline'))"),
    "line": ("(line k)", f"(line k (from [0 0]) (to [1 0]) {HEADS})"),
    "triangle": ("(triangle k)", "(triangle k (a [0 0]) (b [1 0]) (c [0 1]))"),
    "polyline": ("(polyline k)", f"(polyline k (points (as list[point] {{}})) {HEADS})"),
    "polygon": ("(polygon k)", "(polygon k (points (as list[point] {})))"),
}

BEZIER_KIND = ("(bezier k)", f"(bezier k (from [0 0]) (to [1 0]) (controls {{[0.5 1]}}) {HEADS})")

# A declaration of each kind of shape, for the tests that need one of each.
SHAPES = {kind: short for kind, (short, _) in KINDS.items()}

POINT_SHAPES = ["line", "triangle", "polyline", "polygon"]

HEAD_SHAPES = ["line", "polyline", "arc"]

HEAD_KINDS = ["'dart'", "'curved'", "'open'", "'bar'", "'dot'", "none"]

CLIP_SHAPES = {
    "circle": "(circle w)",
    "rect": "(rect w)",
    "ellipse": "(ellipse w)",
    "triangle": "(triangle w)",
    "polygon": "(polygon w (points {[0 0] [1 0] [0 1]}))",
    "ring": "(ring w)",
}

NOT_CLIP_SHAPES = {
    "line": "(line w)",
    "polyline": "(polyline w)",
    "arc": "(arc w)",
    "text": "(text w 'a')",
    "group": "(group w (circle q))",
}

UNITS = st.floats(min_value=0, max_value=1)

OUTSIDE_UNIT = st.one_of(
    st.floats(min_value=-1e6, max_value=-1e-6), st.floats(min_value=1.000001, max_value=1e6)
)


def scene(*items: str) -> str:
    return f"(scene s {' '.join(items)})"


def writes(target: str, to: str, shape: str) -> str:
    """A canvas of the scene s with a click on a shape that moves a target."""
    return f" (canvas v s (on-click {shape} (move {target} (to {to}) (duration 1))))"


def attributes(src: str, name: str) -> dict:
    """The value or the expression of each attribute of an object of the .mtpc of a source.

    The types are left out, since an attribute written with its default value may have a type with
    the condition const where the one left out has none."""
    attrs = obj(mtpc(src), name)["attrs"]
    return {a: {k: v for k, v in c.items() if k != "type"} for a, c in attrs.items()}


def same_attributes(written: str, rewrite: str, name: str = "k") -> None:
    assert attributes(written, name) == attributes(rewrite, name)


def ids(d: dict, *names: str) -> list:
    return [d["names"][n] for n in names]


def deps(d: dict, name: str) -> list:
    """The containers that the expression of a bound variable can read, as [name, attr]."""
    by_id = {i: o.get("name") for i, o in enumerate(d["objects"])}
    return [[by_id[i], attr] for i, attr in obj(d, name)["value"]["deps"]]


__all__ = [
    "pytest",
    "DOT_STRING",
    "example",
    "given",
    "st",
    "accepted",
    "compile_error",
    "examples",
    "free",
    "mtpc",
    "obj",
    "same_meaning",
    "value",
    "rule",
    "xfail",
    "FRAMES",
    "BEZIER",
    "FACE",
    "GROUP_ATTRIBUTES",
    "SPREAD_NONE",
    "POINTER_EVENTS",
    "EXISTS_WHEN_ORDER",
    "FIXED_POSITIONS",
    "TEXT_BOX",
    "DOC",
    "TEXT_VALUE",
    "FIXED_SIZE_CONST",
    "LIKE_SHAPE",
    "FRAME",
    "HEADS",
    "KINDS",
    "BEZIER_KIND",
    "SHAPES",
    "POINT_SHAPES",
    "HEAD_SHAPES",
    "HEAD_KINDS",
    "CLIP_SHAPES",
    "NOT_CLIP_SHAPES",
    "UNITS",
    "OUTSIDE_UNIT",
    "scene",
    "writes",
    "attributes",
    "same_attributes",
    "ids",
    "deps",
]

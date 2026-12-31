"""Conformance tests of the rule box-points (docs/spec/builtins.md).

The compiler does not fold a point on the box of a shape: the .mtpc holds it as
["anchor", T, side, e, gap, frame] (docs/spec/compiled-format.md), and the runtime works out the
point. The tests of the numbers therefore read them from the runtime."""

import random
from decimal import Context, Decimal

from ..live import live
from ._shared import Fraction, accepted, compile_error, mtpc, obj, pytest, rule, same_meaning

SIDES = [
    "top",
    "bottom",
    "left",
    "right",
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
]

SCENE = "(scene s (rect p (pos [0 0]) (width 2) (height 1)))"


@rule("box-points")
class TestBoxPoints:
    @pytest.mark.parametrize("side", SIDES)
    def test_each_evaluates_to_a_point_on_the_box(self, side):
        d = mtpc(f"{SCENE} (point v ({side} p 0.05))")
        bound = obj(d, "v")["value"]["bound"]
        assert bound[0] == "call" and bound[2] == side
        assert bound[3][1] == ["value", "real", 0.05]

    @pytest.mark.parametrize("side", SIDES)
    def test_the_gap_is_0_when_left_out(self, side):
        same_meaning(f"{SCENE} (point v ({side} p))", f"{SCENE} (point v ({side} p 0))")

    @pytest.mark.parametrize("side", SIDES)
    def test_the_type_is_point(self, side):
        accepted(f"{SCENE} (point v ({side} p))")
        compile_error(f"{SCENE} (real v ({side} p))")

    @pytest.mark.parametrize(
        "args",
        ["1", "[0 0]", "p 'a'", "p [0 0]", "", "p 1 2"],
    )
    def test_the_arguments_are_a_shape_and_a_real(self, args):
        compile_error(f"{SCENE} (point v (top {args}))")

    def test_a_circle_has_a_box(self):
        accepted("(scene s (circle c (r 1))) (point v (bottom-left c 0.1))")


def around(x, y, w, h) -> tuple:
    return (x - w, y - h, x + w, y + h)


def around_points(*ns) -> tuple:
    return (min(ns[::2]), min(ns[1::2]), max(ns[::2]), max(ns[1::2]))


POINTS = "(points {[0 0] [1 0] [0 1]})"
# Each shape, the attributes that a test writes with how many numbers each holds, and its box, as
# left, bottom, right and top, from those numbers.
PLACED = {
    "circle": ("(circle p (r 1))", {"pos": 2, "r": 1}, lambda x, y, r: around(x, y, r, r)),
    "ellipse": ("(ellipse p (rx 1) (ry 1))", {"pos": 2, "rx": 1, "ry": 1}, around),
    "rect": (
        "(rect p (width 1) (height 1))",
        {"pos": 2, "width": 1, "height": 1},
        lambda x, y, w, h: around(x, y, w / 2, h / 2),
    ),
    "text": ("(text p 'a')", {"pos": 2}, around_points),
    "line": ("(line p)", {"from": 2, "to": 2}, around_points),
    "triangle": ("(triangle p)", {"a": 2, "b": 2, "c": 2}, around_points),
    "polygon": (f"(polygon p {POINTS})", {"points": 6}, around_points),
    "polyline": (f"(polyline p {POINTS})", {"points": 6}, around_points),
}


def after(box, scale, shift) -> tuple:
    (left, bottom, right, top), (sx, sy), (dx, dy) = box, scale, shift
    return around_points(left * sx + dx, bottom * sy + dy, right * sx + dx, top * sy + dy)


def point_on(box, side, gap) -> tuple:
    left, bottom, right, top = box
    x = left - gap if "left" in side else right + gap if "right" in side else (left + right) / 2
    y = top + gap if "top" in side else bottom - gap if "bottom" in side else (bottom + top) / 2
    return x, y


def rounded(p) -> list[float]:
    return [float(Fraction(n)) for n in p]


@rule("box-points", "correctly-rounded-reals")
class TestEachCoordinateIsRoundedOnce:
    """The expected numbers are worked out with fractions, which are exact."""

    @pytest.mark.parametrize("kind", PLACED)
    def test_a_shape_in_a_group_that_shifts_and_scales(self, kind):
        shape, attrs, box_of = PLACED[kind]
        calls = " ".join(
            f"(point {of}-{side} ({side} {at} gap))"
            for of, at in (("shape", "g.p"), ("group", "g"))
            for side in SIDES
        )
        reader = "(group h (scale-x 3) (circle c (r 1) (pos (top g.p gap))))"
        page = live(f"(real gap 0) (scene s (group g {shape}) {reader}) {calls}")
        r = random.Random(kind)
        for _ in range(20):
            ns = []
            for attr, count in attrs.items():
                own = [r.randint(1, 30) / 10 for _ in range(count)]
                ns += own
                pairs = [own[i : i + 2] for i in range(0, count, 2)]
                page[f"p.{attr}"] = own[0] if count == 1 else own if count == 2 else pairs
            gap = page["gap"] = r.randint(0, 9) / 10
            frames = []
            for name in ("p", "g"):
                scale = [r.choice([-1.5, 0.1, 0.7, 1, 1.1]) for _ in "xy"]
                shift = [r.randint(-30, 30) / 10 for _ in "xy"]
                for axis, by, to in zip("xy", scale, shift, strict=True):
                    page[f"{name}.scale-{axis}"] = by
                    page[f"{name}.shift-{axis}"] = to
                frames.append([[Fraction(n) for n in part] for part in (scale, shift)])
            own_frame, (scale, shift) = frames
            gap = Fraction(gap)
            box = after(box_of(*map(Fraction, ns)), *own_frame)
            whole = after(box, scale, shift)
            for side in SIDES:
                x, y = point_on(box, side, gap)
                outside = (x * scale[0] + shift[0], y * scale[1] + shift[1])
                assert page[f"shape-{side}"] == rounded(outside)
                assert page[f"group-{side}"] == rounded(point_on(whole, side, gap))
                if side == "top":
                    assert page.values("c.x", "c.y") == rounded((outside[0] / 3, outside[1]))

    @pytest.mark.parametrize(
        "shapes, call, at",
        [
            # A quarter of a turn takes the right side of the box to its top: 0.1 + 0.7 + 0.1 + 0.1.
            (
                "(circle p (x 0.1) (r 0.7) (rotate 90) (shift [0 0.1]))",
                "(top p 0.1)",
                (0, 3 * Fraction(0.1) + Fraction(0.7)),
            ),
            # The clip cuts the box at 0.1 + 0.7 / 2.
            (
                "(group p (clip (rect w (x 0.1) (width 0.7) (height 9))) (circle a (r 5)))",
                "(right p 0.1)",
                (2 * Fraction(0.1) + Fraction(0.7) / 2, 0),
            ),
            # The position of a shape declared with a motif shifts its body, before its own scale.
            (
                "(m p (x 0.1) (scale-x 1.1) (shift [0.3 0]))",
                "(right p 0.1)",
                (
                    (Fraction(0.1) + Fraction(0.7)) * Fraction(1.1) + Fraction(0.3) + Fraction(0.1),
                    0,
                ),
            ),
            (
                "(group p (shift [0.4 0]) (scale-x 1.1)"
                " (group a (fixed-size true) (shift [0.1 0]) (circle c (r 5))))",
                "(right p 0.1)",
                (Fraction(0.1) * Fraction(1.1) + Fraction(0.4) + Fraction(0.1), 0),
            ),
            # A group with no members has a box of no size at its shift.
            (
                "(group g (shift [0.1 0]) (scale-x 1.1) (group p (shift [0.2 0])))",
                "(right g.p 0.1)",
                ((Fraction(0.2) + Fraction(0.1)) * Fraction(1.1) + Fraction(0.1), 0),
            ),
            (
                "(rect p (x 0.1) (y 0.1) (width 0.7) (height 0.7) (rx 0.2) (ry 0.2))",
                "(top-right p 0.1)",
                (2 * Fraction(0.1) + Fraction(0.7) / 2,) * 2,
            ),
        ],
    )
    def test_the_other_boxes_of_shapes_with_no_turn(self, shapes, call, at):
        motif = "(motif m () (circle_ (r 0.7)))"
        assert live(f"{motif} (scene s {shapes}) (point v {call})")["v"] == rounded(at)

    def test_a_point_read_through_a_turned_group(self):
        page = live(
            "(scene s (group g (rotate 30) (circle p (r 1)))) (real gap 0) (point v (top g.p gap))"
        )
        # sin 30° is 1/2, and cos 30° is √3 / 2.
        c = Context(prec=80)
        cos = c.divide(c.sqrt(Decimal(3)), 2)
        r = random.Random(1)
        for _ in range(40):
            x, y, radius, gap = (r.randint(1, 30) / 10 for _ in range(4))
            page["p.x"], page["p.y"], page["p.r"], page["gap"] = x, y, radius, gap
            x, up = Decimal(x), c.add(c.add(Decimal(y), Decimal(radius)), Decimal(gap))
            half = Decimal("0.5")
            assert page["v"] == [
                float(c.subtract(c.multiply(cos, x), c.multiply(half, up))),
                float(c.add(c.multiply(half, x), c.multiply(cos, up))),
            ]

    @rule("number-limit")
    def test_the_result_is_clamped_once(self):
        # The right side is at 1.5e150, past the number limit, and the gap brings it back.
        page = live(
            "(scene s (circle p (x 1e150) (r 5e149))) (real gap -1e150) (point v (right p gap))"
        )
        assert page["v"][0] == float(Fraction(5e149))
        page["gap"] = 1.0
        assert page["v"][0] == 1e150

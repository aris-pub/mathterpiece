"""Boxes, positions, spreads and defaults, worked out by hand from docs/spec/scene.md."""

from math import sqrt

import pytest

from mathterpiece.errors import CompileError

from ..live import live
from ..support import accepted, compile_error
from ._shared import near, rule

RED, BLUE, GREEN = "#ff0000ff", "#0000ffff", "#00ff00ff"
HALF = sqrt(0.5)


def boxes(body: str, names: str, before: str = "") -> list:
    """The box of each shape in the coordinates of the scene, as [left, bottom, right, top]."""
    ends = (("low", "bottom-left"), ("high", "top-right"))
    reads = [f"(point|none {end}-{n} ({at} {n}))" for n in names.split() for end, at in ends]
    page = live(f"{before} (scene s {body}) {' '.join(reads)}")
    found = [(page[f"low-{n}"], page[f"high-{n}"]) for n in names.split()]
    return [None if low is None else near([*low, *high], abs=1e-6) for low, high in found]


def runs(src: str):
    """The page of a source that the spec allows."""
    try:
        return live(src)
    except CompileError as error:
        pytest.fail(str(error))


@rule("shape-box")
class TestShapeBox:
    @pytest.mark.parametrize(
        "shape, box",
        [
            ("(arc a (from 135) (to 45))", [-HALF, HALF, HALF, 1]),
            ("(arc a (r 2) (from -90) (to 90))", [0, -2, 2, 2]),
            ("(arc a (from 0) (to 800))", [-1, -1, 1, 1]),
            ("(arc a (from 0) (to 90) (rotate 90))", [-1, 0, 0, 1]),
            ("(ring a (from 30) (to 60))", [0.25, 0.25, sqrt(3) / 2, sqrt(3) / 2]),
            ("(ring a (from 30) (to 60) (width 2))", [0, 0, sqrt(3) / 2, sqrt(3) / 2]),
            ("(bezier a)", [0, 0, 1, 0.5]),
            ("(bezier a (controls {[0 1] [1 1]}))", [0, 0, 1, 0.75]),
            ("(ellipse a (rx 3) (rotate 45))", [-sqrt(5), -sqrt(5), sqrt(5), sqrt(5)]),
            ("(rect a (width 2) (height 2) (rx 1) (ry 1) (rotate 45))", [-1, -1, 1, 1]),
            ("(circle a (x 1) (scale-x -2))", [-4, -1, 0, 1]),
            # The box is around the ellipse, and not around the turned box of the ellipse.
            ("(group a (rotate 45) (ellipse_ (rx 3)))", [-sqrt(5), -sqrt(5), sqrt(5), sqrt(5)]),
        ],
    )
    def test_the_box_is_around_what_is_drawn(self, shape, box):
        assert boxes(shape, "a") == [box]


TWO = "(width 2) (height 2)"


@rule("rows-and-columns")
class TestRowsAndColumns:
    def test_the_first_member_that_exists_stays_in_place(self):
        body = f"""(row w (gap 1) (rect|none a (x 50) {TWO}) (exists-when a on)
          (rect b (x 7) (y 3) {TWO}) (rect c {TWO}))"""
        found = boxes(body, "a b c", "(bool on false)")
        assert found == [None, [6, 2, 8, 4], [9, 2, 11, 4]]

    @pytest.mark.parametrize(
        "member",
        ["(circle|none a (r k))", "(group|none a (rect_ (width 9))) (exists-when a (some? k))"],
    )
    def test_a_member_that_does_not_exist_leaves_one_gap(self, member):
        body = f"(row w (gap 1) (rect b {TWO}) {member} (rect c {TWO}))"
        assert boxes(body, "a b c", "(nonneg|none k none)") == [None, [-1, -1, 1, 1], [2, -1, 4, 1]]

    def test_the_position_and_the_shift_of_a_later_member_change_nothing(self):
        body = f"(row w (gap 1) (rect b {TWO} (shift [3 3])) (rect c {TWO} (x 7) (shift [30 3])))"
        assert boxes(body, "b c") == [[2, 2, 4, 4], [5, 2, 7, 4]]

    def test_rows_in_a_column(self):
        body = f"""(column p (gap 1) (row q (rect_ {TWO}) (rect_ (width 2) (height 4)))
          (row z (rect c (x 100) (width 6) (height 2))))"""
        assert boxes(body, "q c") == [[-1, -2, 3, 2], [-2, -5, 4, -3]]

    def test_the_frame_of_the_row_applies_to_the_gap(self):
        body = f"""(row w (gap 1) (scale-x 2) (shift [10 0]) (rect a {TWO})
          (rect b (width 4) (height 2)))"""
        assert boxes(body, "a b w") == [[8, -1, 12, 1], [14, -1, 22, 1], [8, -1, 22, 1]]

    def test_a_shape_declared_with_a_motif(self):
        body = f"(row w (gap 1) (rect b {TWO}) (m d (x 5) (y 5) (scale-x 2)) (rect c {TWO}))"
        found = boxes(body, "d c", f"(motif m () (rect u {TWO}))")
        assert found == [[2, -1, 6, 1], [7, -1, 9, 1]]

    def test_a_fixed_size_group_with_a_shift(self):
        body = f"""(row w (gap 0.5) (rect_ {TWO})
          (group h (fixed-size true) (shift [9 9]) (circle_ (r 6))) (rect c {TWO}))"""
        assert boxes(body, "h c") == [[1.5, 0, 1.5, 0], [2, -1, 4, 1]]


@rule("frames", "motif-shapes")
class TestFrames:
    def test_the_x_of_a_shape_declared_with_a_motif_comes_before_its_frame(self):
        page = live("""(motif m () (circle c (x 1)))
        (scene s (m d (x 2) (y 1) (scale-x 3) (shift [10 0]))) (point p d.c.pos) (point q d.pos)""")
        assert page.values("p", "q") == [[19, 1], [16, 1]]

    def test_a_read_from_one_turned_group_into_another(self):
        page = live("""(scene s (group g (shift [10 0]) (circle a (x 1)))
          (group h (scale-x 2) (shift [4 0]) (circle b (x a.x))))""")
        assert page["b.x"] == 3.5


@rule("positions")
class TestPositions:
    def test_a_write_is_in_the_coordinates_of_the_shape(self):
        page = live("(scene s (line l (from [0 0]) (to [2 0]) (scale-x 2) (shift [5 0])))")
        page["l.x"] = 3
        assert page.values("l.from", "l.to") == [[2, 0], [4, 0]]

    def test_a_shape_with_no_points(self):
        page = live("(scene s (polygon l)) (button b (jump l.x 5))")
        page.press("b")
        assert page.values("l.x", "l.points") == [0, []]


@rule("fixed-size-positions")
class TestFixedSizePositions:
    def test_a_member_at_any_depth_and_the_frames_around_the_group(self):
        page = live("""(scene s (group o (shift [100 0]) (scale-x 2)
          (group g (shift [10 1]) (fixed-size true) (circle a (x 1))
            (group h (shift [3 0]) (circle b (x 2))) (line l (to [4 0]))))
          (circle z (pos b.pos))) (point p a.pos) (point q b.pos) (point r l.pos)""")
        assert page.values("p", "q", "r", "z.x") == [[120, 1], [120, 1], [120, 1], 120]


@rule("exists-when")
class TestExistsWhen:
    def test_the_two_reasons_not_to_exist(self):
        page = live("""(bool t true) (nonneg|none k 3) (scene s (circle|none c (r k))
          (exists-when c t)) (bool there (some? c)) (toggle tt t) (button b (jump k none))""")
        page.press("tt", "box")
        assert page["there"] is False
        page.press("tt", "box")
        assert page["there"] is True
        page.press("b")
        assert page.values("there", "c.r") == [False, None]

    def test_a_fill_of_none_is_no_reason(self):
        page = live("(color|none k none) (scene s (circle|none c (fill k))) (bool there (some? c))")
        assert page["there"] is True


@rule("spreads", "positions", "movements-at-once", "self-reference")
class TestSpreads:
    def test_a_member_that_does_not_exist_and_one_without_the_attribute(self):
        page = live("""(bool t false) (scene s (group g (circle|none a) (exists-when a t)
          (rect_) (group h (circle_ (r 2)) (line_)))) (list[real|none|list[real|none]] v g.r)""")
        assert page["v"] == [None, None, [2, None]]

    def test_positions_with_the_frame_of_the_group(self):
        page = live("""(scene s (group g (shift [10 0]) (circle a (x 1)) (line l (to [4 0]))))
        (list[point] v g.pos) (list[real] w g.x)""")
        assert page.values("v", "w") == [[[11, 0], [12, 0]], [11, 12]]

    @pytest.mark.parametrize(
        "members, target, value",
        [
            ("(circle a (r 2)) (circle b)", "g.x", "3"),
            ("(circle a (r 2)) (circle b)", "g.pos", "[3 0]"),
            ("(circle a (r 2)) (group h (circle b))", "g.x", "3"),
            ("(circle a (r 2)) (line b)", "g.x", "3"),
        ],
    )
    def test_a_write_to_the_position_of_each_member(self, members, target, value):
        page = runs(f"(scene s (group g {members})) (button go (jump {target} {value}))")
        page.press("go")
        assert page.values("a.x", "b.x") == [3, 3]

    @pytest.mark.parametrize(
        "members, attribute, type_, value",
        [
            ("(line a (to [4 0]))", "x", "real", [2]),
            ("(line a (to [4 0]))", "pos", "point", [[2, 0]]),
            ("(triangle a) (polygon b)", "y", "real", [near(1 / 3), 0]),
            ("(text a 'one') (text b 'two')", "value", "string", ["one", "two"]),
            ("(text a 'one' (face f))", "face", "font", ["f"]),
            ("(m a (x 3)) (line b)", "pos", "point", [[3, 0], [0.5, 0]]),
            ("(group h (line a)) (circle b (x 1))", "x", "real|list[real]", [[0.5], 1]),
            ("(text a 'one') (circle b)", "value", "string|none", ["one", None]),
        ],
    )
    def test_an_attribute_that_members_have(self, members, attribute, type_, value):
        before = "(motif m () (circle p (x 1))) (font f)"
        page = runs(f"{before} (scene s (group g {members})) (list[{type_}] v g.{attribute})")
        assert page["v"] == value

    def test_the_containers_of_a_position(self):
        group = "(scene s (group g (circle a) (line l (from [0 0])))) "
        two = "(button go (at-once (jump g.{} {}) (jump {} 1)))"
        for first, value, second in (
            ("x", "2", "a.x"),
            ("x", "2", "l.from.x"),
            ("pos", "[2 2]", "l.y"),
            ("pos", "[2 2]", "a.y"),
        ):
            compile_error(group + two.format(first, value, second))
        for second in ("a.y", "l.from.y", "a.shift-x"):
            accepted(group + two.format("x", "2", second))

    def test_a_member_does_not_read_the_position_of_each_member(self):
        compile_error("(scene s (group g (circle a) (circle b (r (abs g.x[0])))))")


@rule("collection-defaults", "default-attributes")
class TestCollectionDefaults:
    MOTIF = "(motif own () (circle p (fill #'0000ff')) (rect u) (text v 'x')) "

    def test_the_nearest_group_and_the_shape_itself(self):
        page = live("""(scene s (group g (defaults (fill #'ff0000') (opacity 0.5)) (circle a)
          (circle d (fill none)) (group h (defaults (fill #'0000ff')) (group k (circle c)))))""")
        assert page.values("a.fill", "d.fill", "c.fill", "c.opacity") == [RED, None, BLUE, 0.5]

    def test_the_shapes_of_a_motif(self):
        page = live(f"""{self.MOTIF} (scene s (group g (defaults (fill #'ff0000') (stroke #'red')
          (opacity 0.25)) (own o) (own q (defaults (fill #'00ff00')))))""")
        assert page.values("o.p.fill", "o.u.fill", "o.v.fill") == [BLUE, RED, RED]
        assert page.values("o.u.stroke", "o.v.stroke") == [RED, None]
        assert page.values("q.p.fill", "q.u.fill", "q.u.opacity") == [BLUE, GREEN, 0.25]

    def test_the_shape_of_a_clip_takes_no_part(self):
        page = live("""(scene s (group g (clip (circle w (r 9))) (circle a (r 1))))
        (list[real] v g.r) (button b (jump g.r 2))""")
        page.press("b")
        assert page.values("v", "w.r") == [[2], 9]

    def test_each_shape_has_a_value_of_its_own(self):
        page = live("""(scene s (group g (defaults (opacity 0.5)) (circle a) (circle b)))
        (button go (jump a.opacity 1))""")
        page.press("go")
        assert page.values("a.opacity", "b.opacity") == [1, 0.5]


OP = "(real op 0.5 (>= 0) (<= 1)) "


@rule("collection-defaults", "writable-targets")
class TestABoundDefault:
    """(defaults (opacity op)) binds the opacity of each shape to op, so no writer writes to it."""

    def test_a_shape_with_an_argument(self):
        scene = "(scene s (group g (defaults (opacity op)) (group h (circle p (r 1))))) "
        page = live(OP + scene)
        page["op"] = 0.75
        assert page["p.opacity"] == 0.75
        for target in ("p.opacity", "h.opacity", "h.p.opacity"):
            compile_error(OP + scene + f"(button go (jump {target} 1))")

    def test_a_shape_with_no_arguments(self):
        scene = "(scene s (group g (defaults (opacity op)) (circle p))) "
        compile_error(OP + scene + "(button go (jump p.opacity 1))")

    @pytest.mark.parametrize(
        "body", ["(group g (defaults (opacity op)) (own o))", "(own o (defaults (opacity op)))"]
    )
    def test_a_shape_of_the_body_of_a_motif(self, body):
        src = f"{OP} (motif own () (circle p (r 1)) (rect u)) (scene s {body}) "
        compile_error(src + "(button go (jump o.p.opacity 1))")

    def test_the_nearest_default_of_a_shape_of_the_body(self):
        motif = "(motif own () (circle p) (circle q (opacity 1))) "
        src = f"{OP}{motif}(scene s (group g (defaults (opacity op)) (own o {{}}))) "
        jump = "(button go (jump o.{}.opacity 0))"
        for shape in "pq":
            page = live(src.format("(defaults (opacity 1))") + jump.format(shape))
            page.press("go")
            assert page[f"o.{shape}.opacity"] == 0
        compile_error(src.format("") + jump.format("p"))
        page = live(src.format("") + jump.format("q"))
        page.press("go")
        assert page["o.q.opacity"] == 0


@rule("motif-shapes", "dot-name-part", "writable-targets", "movements-at-once")
class TestMotifShapes:
    MOTIF = """(motif m ((nonneg size 1)) (circle p (r size)) (real twice (* 2 size))
      (group mg (rect u (width 3)))) (scene s (group g (m d) (m e (size 4)))) """

    def test_a_spread_over_a_parameter_and_a_variable_of_the_body(self):
        page = live(self.MOTIF + "(list[real] v g.size) (list[real] w g.twice)")
        assert page.values("v", "w") == [[1, 4], [2, 8]]

    @pytest.mark.parametrize(
        "src",
        [
            "(real v d.mg.u.width) (button go (jump d.mg.u.width 5))",
            "(real v d.mg.width[0]) (button go (jump d.mg.width 5))",
            "(real v d.mg[0].width) (button go (jump d.mg.width 5))",
        ],
    )
    def test_a_member_of_a_group_of_the_body(self, src):
        page = runs(self.MOTIF + src)
        page.press("go")
        assert page["v"] == 5

    def test_a_group_in_a_group_of_a_motif_in_a_motif(self):
        src = """(motif m ((nonneg size 1)) (group h (group k (circle c (r size)))) (circle p))
        (motif n () (m i (size 5)) (m j)) (scene s (n q)) """
        reads = "(real v q.i.h.k.c.r) (list[list[real]] w q.i.h.r) (point at q.j.h.k.c.pos)"
        page = live(src + reads + "(button go (at-once (jump q.j.h.x 3) (jump q.i.opacity 0)))")
        page.press("go")
        assert page.values("v", "w", "at") == [5, [[5]], [3, 0]]
        compile_error(src + "(button go (jump q.i.h.k.c.r 3))")
        compile_error(src + "(button go (at-once (jump q.i.h.opacity 0) (jump q.i.opacity 1)))")
        accepted(src + "(button go (at-once (jump q.i.h.opacity 0) (jump q.j.h.opacity 1)))")

    def test_a_spread_over_a_shape_of_the_body(self):
        assert runs(self.MOTIF + "(real v g.p[1].r)")["v"] == 4

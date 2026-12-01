"""Conformance tests of the rule shape-signatures (docs/spec/scene.md)."""

from ._shared import (
    BEZIER,
    BEZIER_KIND,
    DOC,
    FACE,
    KINDS,
    POINT_SHAPES,
    SHAPES,
    TEXT_VALUE,
    accepted,
    compile_error,
    free,
    mtpc,
    pytest,
    rule,
    same_attributes,
    scene,
    value,
    writes,
)

WRONG = [
    "(circle k (r -1))",
    "(arc k (r -1))",
    "(ring k (r -1))",
    "(ring k (width -1))",
    "(arc k (head-size -1))",
    "(line k (head-size -1))",
    "(polyline k (head-size -1))",
    "(arc k (head-end 'arrow'))",
    "(line k (head-start 'arrow'))",
    "(text k 'a' (halign 'left'))",
    "(text k 'a' (valign 'center'))",
    "(text k 3)",
    "(line k (from 1))",
    "(triangle k (a 1))",
    "(polygon k (points {1 2}))",
    "(rect k (width 'a'))",
]

NOT_AN_ARGUMENT = [
    "(circle k (width 1))",
    "(rect k (r 1))",
    "(ellipse k (r 1))",
    "(ring k (head-end 'dart'))",
    "(circle k (head-end 'dart'))",
    "(text k 'a' (r 1))",
    "(line k (points {}))",
    "(polygon k (head-end 'dart'))",
    "(triangle k (from [0 0]))",
]

ATTRIBUTES = [
    ("(circle k (r 2))", "(real v k.r)"),
    ("(rect k (width 2))", "(real v (+ k.width k.height k.rx k.ry))"),
    ("(ellipse k)", "(real v (+ k.rx k.ry))"),
    ("(arc k (to 90))", "(real v (+ k.r k.from k.to k.head-size))"),
    ("(arc k)", "(string|none v k.head-end)"),
    ("(ring k)", "(real v (+ k.r k.width k.from k.to))"),
    ("(text k 'a')", "(string v (concat k.value k.halign k.valign))"),
    ("(line k)", "(point v (+ k.from k.to))"),
    ("(triangle k)", "(point v (+ k.a k.b k.c))"),
    ("(polyline k)", "(list[point] v k.points)"),
    ("(polygon k)", "(list[point] v k.points)"),
]


@rule("shape-signatures")
class TestShapeSignatures:
    @pytest.mark.parametrize("kind", KINDS)
    def test_the_defaults_of_each_kind_of_shape(self, kind):
        short, written = KINDS[kind]
        same_attributes(scene(short), scene(written))

    @BEZIER
    def test_the_defaults_of_a_bezier(self):
        short, written = BEZIER_KIND
        same_attributes(scene(short), scene(written))

    @pytest.mark.parametrize("kind", KINDS)
    def test_each_kind_of_shape_takes_a_doc(self, kind):
        short, _ = KINDS[kind]
        accepted(scene(f"{short[:-1]} (doc 'a shape'))"))

    @DOC
    def test_the_doc_is_an_attribute(self):
        assert value(scene("(circle c (doc 'a disk'))") + " (string v c.doc)", "v") == "a disk"

    @FACE
    def test_the_face_of_a_text_is_the_font_with_every_default(self):
        same_attributes(scene("(text k 'a')"), scene("(text k 'a' (face (font_)))"))

    @FACE
    def test_the_face_of_a_text_is_a_font(self):
        accepted("(font big (size 30)) " + scene("(text k 'a' (face big))"))
        compile_error(scene("(text k 'a' (face 3))"))

    def test_the_value_of_a_text(self):
        assert free(mtpc(scene("(text k 'hello')")), "k", "value") == "hello"

    @TEXT_VALUE
    def test_a_text_has_a_value(self):
        compile_error(scene("(text k)"))

    @pytest.mark.parametrize("shape", WRONG)
    def test_a_value_of_the_wrong_type(self, shape):
        compile_error(scene(shape))

    @pytest.mark.parametrize("shape", NOT_AN_ARGUMENT)
    def test_an_argument_that_the_kind_does_not_have(self, shape):
        compile_error(scene(shape))

    @pytest.mark.parametrize("shape, read", ATTRIBUTES)
    def test_each_named_argument_is_an_attribute(self, shape, read):
        accepted(scene(shape) + " " + read)

    @pytest.mark.parametrize("kind", POINT_SHAPES)
    def test_a_shape_that_takes_points_takes_no_x_and_no_y(self, kind):
        short = SHAPES[kind]
        compile_error(scene(f"{short[:-1]} (x 1))"))
        compile_error(scene(f"{short[:-1]} (y 1))"))

    @pytest.mark.parametrize("kind", POINT_SHAPES)
    def test_a_shape_that_takes_points_has_the_attributes_x_and_y(self, kind):
        accepted(scene(SHAPES[kind]) + " (real v (+ k.x k.y))")

    @BEZIER
    def test_a_bezier_takes_no_x_and_has_the_attribute_x(self):
        compile_error(scene("(bezier k (x 1))"))
        accepted(scene("(bezier k)") + " (real v (+ k.x k.y))")

    @pytest.mark.parametrize("kind", ["circle", "rect", "ellipse", "arc", "ring", "text"])
    def test_a_shape_that_takes_x_and_y(self, kind):
        short = SHAPES[kind]
        d = mtpc(scene(f"{short[:-1]} (x 2) (y 3))"))
        assert (free(d, "k", "x"), free(d, "k", "y")) == (2, 3)

    def test_an_attribute_is_written_to_as_a_free_container(self):
        accepted(scene("(rect k)") + writes("k.width", "3", "k"))

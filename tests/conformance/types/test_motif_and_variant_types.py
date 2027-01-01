"""Conformance tests of the rule motif-and-variant-types (docs/spec/types.md)."""

from ..live import live
from ._shared import accepted, compile_error, pytest, rule


@rule("motif-and-variant-types")
class TestMotifAndVariantTypes:
    BAR = "(variant bar ((real p 0 (>= 0))) (rect_ (width 0.8) (height (* 5 p)))) "
    M = "(motif m () (circle_ (r 1))) "

    def test_a_variant_is_a_subtype_of_the_type_of_its_shape(self):
        accepted(
            self.BAR + "(func area ((rect q)) (* q.width q.height))"
            " (scene s (bar b1 (p 1))) (real v (area b1))"
        )

    @pytest.mark.parametrize("attr", ["width", "height"])
    def test_a_variant_may_not_set_an_attribute_that_its_shape_sets(self, attr):
        compile_error(self.BAR + f"(scene s (bar b2 ({attr} 2)))")

    def test_a_parameter_named_like_an_attribute(self):
        compile_error("(variant bar ((real width 1)) (rect_ (width width) (height 1)))")

    def test_a_parameter_that_the_shape_does_not_read(self):
        compile_error("(variant bar ((real p 0) (real q 1)) (rect_ (width 0.8) (height (* 5 p))))")

    def test_a_motif_type_is_disjoint_from_every_other_type(self):
        accepted(self.M + "(func f ((m c)) 1) (scene s (m a)) (real v (f a))")
        compile_error(self.M + "(func f ((circle c)) 1) (scene s (m a)) (real v (f a))")
        compile_error(self.M + "(func f ((m c)) 1) (scene s (circle b (r 1))) (real v (f b))")


COPIES = (
    "(foreach i 2 (variant @'v-{i}' () (circle_ (r (+ i 1))))"
    " (animation @'go-{i}' () (in-order (wait (+ i 1)))))"
    " (variant w () (v-1_))"
)
SHAPES = " (scene s (v-0 a) (v-1 b) (w c) (group g (v-1_))) "


@rule("motif-and-variant-types", "form-types", "parameters")
class TestTheCopiesOfAForeachDeclareTypesOfTheirOwn:
    @pytest.mark.parametrize(
        "use",
        [
            "(var x v-0 b)",
            "(var x v-1 a)",
            "(var x v-0 c)",
            "(var x v-0 g.members[0])",
            "(list[v-1] x {a b})",
            "(func f ((v-1 x)) x.r) (real y (f a))",
            "(func f ((list[v-1] x)) 1) (real y (f {a}))",
            "(var x go-0 (go-1))",
        ],
    )
    def test_a_shape_of_another_copy(self, use):
        compile_error(COPIES + SHAPES + use)

    @pytest.mark.parametrize(
        "use",
        [
            "(var x v-0 a)",
            "(var x v-1 b)",
            "(var x v-1 c)",
            "(var x v-1 g.members[0])",
            "(var x circle a)",
            "(var x v-0|v-1 a)",
            "(list[v-0|v-1] x {a b})",
            "(func f ((v-1 x)) x.r) (real y (f b)) (real z (f c))",
            "(motif m ((v-1 x)) (circle k (r x.r))) (var y v-1 b)",
            "(var x go-1 (go-1))",
        ],
    )
    def test_a_shape_of_the_same_copy(self, use):
        accepted(COPIES + SHAPES + use)

    def test_membership(self):
        page = live(
            COPIES
            + SHAPES
            + "(var x shape free@a) (button to-b (jump x b)) (button to-c (jump x c))"
            " (bool p (is a v-0)) (bool q (is a v-1)) (bool y (is x v-0)) (bool z (is x v-1))"
        )
        assert page.values("p", "q", "y", "z") == [True, False, True, False]
        page.press("to-b")
        assert page.values("y", "z") == [False, True]

    def test_a_file_that_is_imported(self, tmp_path):
        lib = COPIES + " (func f ((v-1 x)) x.r)"
        (tmp_path / "lib.mtp").write_text(lib, encoding="utf-8")
        path = tmp_path / "main.mtp"
        for start, dot in (("(import lib)", "lib."), ("(import lib v-0 v-1 f)", "")):
            src = f"{start} (scene s ({dot}v-0 a) ({dot}v-1 b)) (real y ({dot}f NAME))"
            assert live(src.replace("NAME", "b") + f" (var x {dot}v-1 b)", path)["y"] == 2
            compile_error(src.replace("NAME", "a"), path)


@rule("motif-and-variant-types")
class TestTheNameOfTheShapeInAVariant:
    @pytest.mark.parametrize(
        ("variant", "shape", "read"),
        [
            ("(variant v () (as self) (circle_ (x self.y)))", "(v a (y 3))", 3),
            ("(variant v ((real q 1)) (as self) (circle_ (x self.q)))", "(v a (q 4))", 4),
            ("(variant v ((real q 1)) (as self) (circle_ (x self.q)))", "(v a)", 1),
            (
                "(variant u () (circle_ (r 1))) (variant v () (as me) (u_ (x me.y)))",
                "(v a (y 3))",
                3,
            ),
            ("(motif m () (circle c)) (variant v () (as me) (m_ (x me.y)))", "(v a (y 3))", 3),
            ("(motif v () (circle c))", "(v a (y 3) (x a.y))", 3),
        ],
    )
    def test_the_x_that_it_reads(self, variant, shape, read):
        assert live(f"{variant} (scene s {shape}) (real k a.x)")["k"] == read

    def test_its_name(self):
        assert (
            live("(variant v () (as self) (text_ self.name)) (scene s (v a)) (string k a.value)")[
                "k"
            ]
            == "a"
        )

    def test_it_is_not_needed(self):
        accepted("(variant v () (as self) (circle_ (x 2))) (scene s (v a))")

    def test_a_parameter_that_the_shape_does_not_read(self):
        compile_error("(variant v ((real q 1)) (as self) (circle_ (x self.y))) (scene s (v a))")

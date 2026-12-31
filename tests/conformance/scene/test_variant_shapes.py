"""Conformance tests of the rule variant-shapes (docs/spec/scene.md)."""

from ..live import live
from ._shared import accepted, compile_error, free, mtpc, obj, pytest, rule, scene, writes

SQUARE = "(variant square ((real side 1 (>= 0))) (rect_ (width side) (height side))) "


@rule("variant-shapes")
class TestVariantShapes:
    def test_the_shape_of_the_variant(self):
        d = mtpc(SQUARE + scene("(square q (side 2) (fill #'008080'))"))
        assert obj(d, "q")["kind"] == "rect"
        assert free(d, "q", "side") == 2
        assert free(d, "q", "fill") == [0, 128 / 255, 128 / 255, 1]

    def test_an_attribute_that_the_shape_sets_follows_the_parameter(self):
        d = mtpc(SQUARE + scene("(square q (side 2))"))
        assert "bound" in obj(d, "q")["attrs"]["width"]
        assert "bound" in obj(d, "q")["attrs"]["height"]

    def test_a_parameter_with_no_argument_holds_its_default(self):
        assert free(mtpc(SQUARE + scene("(square q)")), "q", "side") == 1

    def test_the_named_arguments_of_the_kind_of_the_shape(self):
        accepted(SQUARE + scene("(square q (side 2) (x 3) (stroke #'000000') (rx 0.2))"))

    def test_a_named_argument_that_the_kind_does_not_have(self):
        compile_error(SQUARE + scene("(square q (r 2))"))

    def test_each_parameter_is_an_attribute(self):
        src = SQUARE + scene("(square q (side 2))")
        accepted(src + " (real v q.side) (real w q.width)")
        accepted(src + writes("q.side", "3", "q"))


@rule("variant-shapes")
class TestAVariantWhoseShapeMayBeNone:
    """(V N …) declares the shape of the variant, so it may be none when that shape is declared
    H|none."""

    MAYBE = "(variant v ((real p 1)) (circle|none_ (x (/ 1 p)))) "
    K = "(real k 1) "

    def test_its_default(self):
        src = "(variant v ((real|none p 1)) (circle|none_ (x p))) " + scene("(v d)")
        accepted(src)
        assert live(src).exists("d")
        assert not live(src.replace("p 1", "p none")).exists("d")

    @pytest.mark.parametrize("arg", ["(p k)", "(y (/ 1 k))"])
    def test_it_exists_while_no_attribute_is_none(self, arg):
        src = self.K + self.MAYBE + scene(f"(v d {arg})") + " (real|none o d.opacity)"
        accepted(src)
        page = live(src)
        assert page.exists("d") and page["o"] == 1
        page["k"] = 0
        assert not page.exists("d") and page["o"] is None

    @pytest.mark.parametrize("arg", ["2", "free@2", "(* 1 2)"])
    def test_an_argument_known_when_compiling(self, arg):
        src = self.MAYBE + scene(f"(v d (p {arg}))") + " (real|none o d.x) (real|none a d.p)"
        accepted(src)
        assert live(src).values("o", "a") == [0.5, 2]
        assert not live(src.replace(arg, "0")).exists("d")

    @pytest.mark.parametrize("head", ["v", "v|none", "w"])
    def test_an_argument_that_is_random(self, head):
        src = "(import rand rand) (variant v ((real p 1)) (circle|none_ (x (/ 1 (+ 1 p))) (y p))) "
        src += "(variant w ((real p 1)) (circle_ (x (+ 1 p)) (y p))) "
        src += scene(f"({head} d (p (rand 0 1)))") + " (real|none a d.p) (real|none b d.y)"
        accepted(src)
        page = live(src)
        assert page.exists("d") and page["a"] is not None and page["a"] == page["b"]

    def test_an_exists_when(self):
        src = "(bool on true) " + self.MAYBE + scene("(v d)", "(exists-when d on)")
        accepted(src)
        page = live(src)
        assert page.exists("d")
        page["on"] = False
        assert not page.exists("d")

    @pytest.mark.parametrize("below", ["w", "w|none"])
    def test_a_variant_of_it(self, below):
        src = self.K + self.MAYBE + "(variant w ((real q 1)) (v_ (p q))) "
        src += scene(f"({below} d (q k))") + " (real|none o d.x)"
        accepted(src)
        page = live(src)
        assert page["o"] == 1
        page["k"] = 0
        assert page["o"] is None

    @pytest.mark.parametrize("shape", ["m|none_", "none|circle_", "u|none_"])
    def test_the_shape_of_a_motif_or_of_a_variant(self, shape):
        src = "(motif m () (circle c)) (variant u () (circle_)) (real k 1) "
        src += f"(variant v ((real p 1)) ({shape} (x (/ 1 p)))) " + scene("(v d (p k))")
        accepted(src)
        page = live(src)
        assert page.exists("d")
        page["k"] = 0
        assert not page.exists("d")

    def test_a_write_to_an_attribute(self):
        accepted(
            self.MAYBE.replace("variant v", "variant u") + scene("(u d)") + writes("d.y", "3", "d")
        )

    def test_the_offset_of_a_dash(self):
        src = "(real|none r none) (variant v ((real p 1)) (circle_ (x p))) "
        src += scene("(v|none d (dash {1} r))")
        accepted(src)
        page = live(src)
        assert not page.exists("d")
        page["r"] = 2
        assert page.exists("d")

"""Conformance tests of the rule exists-when (docs/spec/scene.md)."""

from ..live import live
from ._shared import (
    accepted,
    compile_error,
    mtpc,
    obj,
    pytest,
    rule,
    scene,
    writes,
)

ON = "(bool on true) "

INVERSE = "(func f ((real x)) (/ 1 x)) (real k 1) "


@rule("exists-when")
class TestExistsWhen:
    def test_a_shape_declared_with_none(self):
        d = mtpc(ON + scene("(circle|none c (r 1))", "(exists-when c on)"))
        assert "exists" in obj(d, "c")

    def test_a_shape_not_declared_with_none(self):
        compile_error(ON + scene("(circle c (r 1))", "(exists-when c on)"))

    def test_a_shape_declared_after_it(self):
        compile_error(ON + scene("(exists-when c on)", "(circle|none c (r 1))"))

    def test_a_shape_declared_after_it_in_a_group(self):
        compile_error(ON + scene("(group g (exists-when c on) (circle|none c (r 1)))"))

    def test_a_shape_in_a_group(self):
        accepted(ON + scene("(group g (circle|none c (r 1)) (exists-when c on))"))

    def test_a_condition_that_is_not_a_bool(self):
        compile_error(scene("(circle|none c (r 1))", "(exists-when c 1)"))

    def test_a_condition_known_only_while_drawing(self):
        d = mtpc("(real a 1) " + scene("(circle|none c (r 1))", "(exists-when c (> a 0))"))
        assert "bound" in obj(d, "c")["exists"]

    def test_a_name_that_is_not_a_shape(self):
        compile_error("(real|none k 1) " + ON + scene("(circle c)", "(exists-when k on)"))

    def test_two_for_one_shape(self):
        compile_error(
            ON + scene("(circle|none c (r 1))", "(exists-when c on)", "(exists-when c on)")
        )

    def test_a_read_of_an_attribute_may_be_none(self):
        src = ON + scene("(circle|none c (r 1))", "(exists-when c on)")
        accepted(src + " (real|none v c.r)")
        compile_error(src + " (real v c.r)")

    def test_a_read_of_the_shape_may_be_none(self):
        src = ON + scene("(circle|none c (r 1))", "(exists-when c on)")
        accepted(src + " (list[circle|none] v {c})")
        compile_error(src + " (list[circle] v {c})")

    def test_an_attribute_that_may_be_none_needs_a_shape_declared_with_none(self):
        accepted(INVERSE + scene("(circle|none c (r (f k)))"))
        compile_error(INVERSE + scene("(circle c (r (f k)))"))

    def test_a_shape_in_a_group_declared_with_none(self):
        src = ON + scene("(group|none g (circle c (r 1)))", "(exists-when g on)")
        accepted(src + " (real|none v c.r)")
        compile_error(src + " (real v c.r)")

    def test_the_shapes_in_a_group_declared_with_none_at_any_depth(self):
        src = ON + scene("(group|none g (group h (circle c (r 1))))", "(exists-when g on)")
        compile_error(src + " (real v c.r)")

    def test_a_write_to_a_shape_that_may_not_exist(self):
        accepted(
            ON + scene("(circle|none c (r 1))", "(exists-when c on)") + writes("c.r", "3", "c")
        )


# The start of a source, and the head of a shape with an attribute p that is 0 or above.
HEADS = {
    "motif": ("(motif m (((real (>= 0)) p 1)) (circle c (r p))) ", "m"),
    "variant": ("(variant v (((real (>= 0)) p 1)) (circle_ (r p))) ", "v"),
    "variant of a variant": (
        "(variant v (((real (>= 0)) p 1)) (circle_ (r p)))"
        " (variant w (((real (>= 0)) q 1)) (v_ (p q))) ",
        "w",
    ),
    "variant of a motif": (
        "(motif m (((real (>= 0)) p 1)) (circle c (r p)))"
        " (variant w (((real (>= 0)) q 1)) (m_ (p q))) ",
        "w",
    ),
}


@rule("exists-when")
@pytest.mark.parametrize("kind", HEADS)
class TestShapesOfMotifsAndVariants:
    """A shape declared with a motif or a variant may be none as a circle may."""

    def page(self, kind: str, before: str, items: str, after: str = ""):
        pre, head = HEADS[kind]
        param = "q" if head == "w" else "p"
        items = items.replace("HEAD", head).replace("PARAM", param)
        src = before + pre + scene(items) + after.replace("PARAM", param)
        accepted(src)
        return live(src)

    def test_an_exists_when(self, kind):
        page = self.page(
            kind, ON, "(HEAD|none d (x 3)) (exists-when d on)", " (real|none o (* 2 d.x))"
        )
        assert page.exists("d") and page["o"] == 6
        page["on"] = False
        assert not page.exists("d") and page["o"] is None

    @pytest.mark.parametrize("arg", ["(PARAM r)", "(x r)", "(rotate r)", "(shift [r 0])"])
    def test_an_argument_that_is_none(self, kind, arg):
        page = self.page(kind, "(real|none r none) ", f"(HEAD|none d {arg})", " (real|none o d.y)")
        assert not page.exists("d") and page["o"] is None
        page["r"] = 2
        assert page.exists("d") and page["o"] == 0

    @pytest.mark.parametrize("arg", ["(PARAM none)", "(x none)", "(rotate none)", "(shift none)"])
    def test_an_argument_that_is_always_none(self, kind, arg):
        assert not self.page(kind, "", f"(HEAD|none d {arg})").exists("d")

    def test_an_argument_that_breaks_the_conditions_of_its_parameter(self, kind):
        page = self.page(kind, "(real k 1) ", "(HEAD|none d (PARAM (- k 2)))")
        assert not page.exists("d")
        page["k"] = 4
        assert page.exists("d")

    def test_an_exists_when_and_an_argument(self, kind):
        items = "(HEAD|none d (PARAM (/ 1 k))) (exists-when d on)"
        page = self.page(kind, ON + "(real k 1 (>= 0)) ", items)
        assert page.exists("d")
        page["k"] = 0
        assert not page.exists("d")
        page["k"] = 1
        page["on"] = False
        assert not page.exists("d")

    @pytest.mark.parametrize("collection", ["group", "row", "column"])
    def test_in_a_collection(self, kind, collection):
        items = f"({collection} g (HEAD|none d (x r)) (HEAD e))"
        page = self.page(kind, "(real|none r none) ", items)
        assert [page.exists("d"), page.exists("e")] == [False, True]

    def test_in_a_group_declared_with_none(self, kind):
        pre, head = HEADS[kind]
        src = ON + pre + scene(f"(group|none g ({head} d))", "(exists-when g on)")
        accepted(src + " (real|none o d.x)")
        compile_error(src + " (real o d.x)")

    def test_in_the_body_of_a_motif(self, kind):
        body = "(HEAD|none d (x (/ 1 u))) (exists-when d (< u 5))"
        pre, head = HEADS[kind]
        motif = f"(motif o ((real u 1)) {body.replace('HEAD', head)}) "
        src = "(real k 1) " + pre + motif + scene("(o z (u k)) (o y)") + " (real|none a z.d.x)"
        accepted(src)
        page = live(src)
        assert page["a"] == 1
        page["k"] = 0
        assert page["a"] is None
        page["k"] = 6
        assert page["a"] is None


@rule("exists-when")
class TestAVariantWhoseShapeIsDeclaredWithNone:
    def test_a_read_may_be_none(self):
        src = "(variant v ((real p 1)) (circle|none_ (x (/ 1 p)))) " + scene("(v d)")
        accepted(src + " (real|none o d.x) (list[circle|none] l {d})")
        compile_error(src + " (real o d.x)")
        compile_error(src + " (list[circle] l {d})")

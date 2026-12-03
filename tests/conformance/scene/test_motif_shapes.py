"""Conformance tests of the rule motif-shapes (docs/spec/scene.md)."""

from ._shared import (
    FRAME,
    accepted,
    compile_error,
    free,
    mtpc,
    obj,
    pytest,
    rule,
    scene,
    value,
    writes,
)

DOT = "(motif dot (((real (>= 0)) size 1)) (real twice (* 2 size)) (circle c (r size))) "


@rule("motif-shapes")
class TestMotifShapes:
    def test_a_parameter_holds_its_argument_and_is_free(self):
        d = mtpc(DOT + scene("(dot d1 (size 0.5) (x 2))"))
        assert free(d, "d1", "size") == 0.5
        accepted(DOT + scene("(dot d1 (size 0.5))") + writes("d1.size", "2", "d1"))

    def test_a_parameter_with_no_argument_holds_its_default(self):
        assert free(mtpc(DOT + scene("(dot d1)")), "d1", "size") == 1

    def test_a_parameter_whose_argument_reads_a_variable_is_bound(self):
        d = mtpc("(real k 2 (>= 0)) " + DOT + scene("(dot d1 (size k))"))
        assert "bound" in obj(d, "d1")["attrs"]["size"]
        compile_error(
            "(real k 2 (>= 0)) " + DOT + scene("(dot d1 (size k))") + writes("d1.size", "2", "d1")
        )

    def test_the_shapes_and_the_variables_of_the_body_are_attributes(self):
        src = DOT + scene("(dot d1 (size 0.5))")
        assert value(src + " (string v d1.c.name)", "v") == "c"
        accepted(src + " (real v d1.twice) (real w d1.c.r)")

    def test_a_shape_of_the_body_follows_the_parameter(self):
        d = mtpc(DOT + scene("(dot d1 (size 0.5))"))
        assert "bound" in obj(d, "d1.c")["attrs"]["r"]

    def test_x_and_y_are_reals_whose_default_is_0(self):
        d = mtpc(DOT + scene("(dot d1)", "(dot d2 (x 2) (y -1))"))
        assert (free(d, "d1", "x"), free(d, "d1", "y")) == (0, 0)
        assert (free(d, "d2", "x"), free(d, "d2", "y")) == (2, -1)
        compile_error(DOT + scene("(dot d1 (x 'a'))"))

    def test_the_frame(self):
        accepted(DOT + scene(f"(dot d1 {FRAME})"))
        d = mtpc(DOT + scene("(dot d1 (rotate 30))"))
        assert free(d, "d1", "rotate") == 30

    def test_defaults_and_a_clip_among_the_arguments(self):
        accepted(DOT + scene("(dot d1 (defaults (fill #'ff0000')) (clip (rect w (width 1))))"))

    def test_an_argument_that_is_no_parameter(self):
        compile_error(DOT + scene("(dot d1 (r 2))"))
        compile_error(DOT + scene("(dot d1 (fill #'ff0000'))"))

    def test_a_read_of_an_attribute_that_a_collection_may_set_is_a_spread(self):
        src = DOT + scene("(dot d1)")
        accepted(src + " (list[color|none] v d1.fill)")
        assert value(src + " (int v d1.fill.length)", "v") == 1

    def test_a_write_to_an_attribute_that_a_collection_may_set_is_a_spread(self):
        accepted(DOT + scene("(dot d1)") + writes("d1.fill", "#'ff0000'", "d1"))

    def test_an_attribute_that_is_neither(self):
        compile_error(DOT + scene("(dot d1)") + " (real v d1.r)")


@rule("motif-shapes")
class TestWritesToACopy:
    @pytest.mark.parametrize(
        "write",
        [
            "(button b (move d-0.a (to 2)))",
            "(button b (move g[0].a (to 2)))",
            "(canvas v s (foreach p g.members (on-click p (move p.a (to 2)))))",
            "(animation t ((shape p)) (move p.a (to 2))) (button b (t d-0))",
        ],
    )
    @pytest.mark.parametrize("name", ["@'d-{i}'", "none"])
    def test_the_body_follows_a_parameter_that_a_writer_writes_to(self, write, name):
        if name == "none" and "d-0" in write:
            return
        d = mtpc(
            "(motif m ((real a 1)) (circle c (x a)))"
            f" (scene s (group g (foreach i 2 (m {name})))) {write}"
        )
        circles = [o for o in d["objects"] if o["kind"] == "circle"]
        assert all("bound" in o["attrs"]["x"] for o in circles) and len(circles) == 2

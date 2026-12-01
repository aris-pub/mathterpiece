"""Conformance tests of the rule exists-when (docs/spec/scene.md)."""

from ._shared import (
    EXISTS_WHEN_ORDER,
    accepted,
    compile_error,
    mtpc,
    obj,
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
        assert "exists" in obj(d, "c")["attrs"]

    def test_a_shape_not_declared_with_none(self):
        compile_error(ON + scene("(circle c (r 1))", "(exists-when c on)"))

    def test_a_shape_declared_after_it(self):
        compile_error(ON + scene("(exists-when c on)", "(circle|none c (r 1))"))

    @EXISTS_WHEN_ORDER
    def test_a_shape_declared_after_it_in_a_group(self):
        compile_error(ON + scene("(group g (exists-when c on) (circle|none c (r 1)))"))

    def test_a_shape_in_a_group(self):
        accepted(ON + scene("(group g (circle|none c (r 1)) (exists-when c on))"))

    def test_a_condition_that_is_not_a_bool(self):
        compile_error(scene("(circle|none c (r 1))", "(exists-when c 1)"))

    def test_a_condition_known_only_while_drawing(self):
        d = mtpc("(real a 1) " + scene("(circle|none c (r 1))", "(exists-when c (> a 0))"))
        assert "bound" in obj(d, "c")["attrs"]["exists"]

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

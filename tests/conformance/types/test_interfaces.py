"""Conformance tests of the rule interfaces (docs/spec/types.md)."""

import json
import re

from mathterpiece.errors import CompileError

from ..support import raw_mtpc
from ._shared import accepted, compile_error, pytest, rule


@rule("interfaces")
class TestInterfaces:
    def test_positioned_takes_points_and_shapes(self):
        src = "(func label-at ((positioned o)) o.x) "
        accepted(src + "(point p [1 2]) (real v (label-at p))")
        accepted(src + "(scene s (circle c (r 1) (x 3))) (real v (label-at c))")

    def test_a_value_is_read_only_through_the_attributes_of_its_interface(self):
        compile_error("(func f ((positioned o)) o.r)")

    def test_a_declared_interface(self):
        accepted(
            "(interface radial (real r)) (func area ((radial o)) (* pi o.r o.r))"
            " (motif dot ((real r 0.5 (>= 0))) (circle face (r r)))"
            " (scene s (circle c (r 1)) (dot d (r 0.5))) (real v (area c)) (real w (area d))"
        )

    def test_an_attribute_must_be_of_a_subtype_of_the_listed_type(self):
        src = "(record disk (real r 1)) (func f ((radial o)) o.r) (real v (f disk))"
        accepted("(interface radial (real r)) " + src)
        compile_error("(interface radial (real r (>= 0))) " + src)

    def test_zero_duration_and_instant(self):
        accepted("(func f ((zero-duration m) (instant n)) 1)")


RADIAL = "(interface radial (real r)) (func area ((radial o)) (* o.r o.r)) "


@rule("interfaces")
class TestWhatAnInterfaceHolds:
    def test_a_shape_without_the_attribute(self):
        accepted(RADIAL + "(scene s (circle c)) (real v (area c))")
        compile_error(RADIAL + "(scene s (rect c)) (real v (area c))")

    @pytest.mark.parametrize("x", ["3", "'a'", "true", "[1 2]", "{1 2}"])
    def test_a_primitive_without_the_attribute(self, x):
        compile_error(RADIAL + f"(real v (area {x}))")

    def test_a_primitive_with_the_attributes(self):
        long = "(interface long (int length)) (func n ((long o)) o.length) "
        accepted(long + "(int v (n 'abc')) (int w (n {1 2}))")
        compile_error(long + "(int v (n 3))")

    def test_the_conditions_of_a_listed_attribute(self):
        src = "(interface big (real r (>= 1))) (func f ((big o)) o.r) "
        motif = "(motif m (((real (>= 2)) r 2)) (circle c (r r))) "
        accepted(src + motif + "(scene s (m d)) (real v (f d))")
        compile_error(src + "(scene s (circle d)) (real v (f d))")

    def test_a_value_of_another_interface(self):
        src = RADIAL + "(interface ring-like (real r) (real x)) (interface wide (real width)) "
        accepted(src + "(func g ((ring-like o)) (area o))")
        compile_error(src + "(func g ((wide o)) (area o))")

    def test_a_list_of_values_of_an_interface(self):
        src = RADIAL + "(scene s (circle c) (rect d)) "
        accepted(src + "(list[radial] xs {c})")
        compile_error(src + "(list[radial] xs {c d})")

    def test_an_instant_is_a_movement_of_no_duration(self):
        src = "(real k 0) (func f ((instant m)) 1) "
        accepted(src + "(int v (f (move k (to 1) (duration 0))))")
        compile_error(src + "(int v (f (move k (to 1) (duration 1))))")


SHAPES = "(scene s (circle c (x 1)) (rect q (x 3)) (group g (circle e))) (bool on true) "


@rule("interfaces")
class TestABuiltInInterfaceIsLikeADeclaredOne:
    """The same source, with I a built-in interface or a declared one that lists the same
    attributes, compiles to the same file, or is an error of the same rules."""

    def result(self, src: str, built: str, declared: str) -> tuple:
        try:
            text = json.dumps(raw_mtpc(src))
        except CompileError as e:
            return e.rules
        # The number in the name of a parameter counts the declarations before it.
        return (re.sub(r"#\d+", "", text.replace(declared, built)),)

    def same(self, src: str, built: str, declared: str, attributes: str, compiles: bool) -> None:
        one = self.result(re.sub(r"\bI\b", built, src), built, declared)
        two = f"(interface {declared} {attributes}) " + re.sub(r"\bI\b", declared, src)
        assert one == self.result(two, built, declared)
        assert compiles == one[0].startswith("{")

    @pytest.mark.parametrize(
        "src",
        [
            "(I p [1 2]) (real z p.x)",
            "(I p const@[1 2])",
            "(I|none p none)",
            "(I p c)",
            "(I p (if on c [1 2])) (real z p.y)",
            "(I p [1 2]) (button b (jump p [3 4]))",
            "(record r (I p c)) (real z r.p.x)",
            "(let ((a 2)) (I p [a 0]))",
            "(foreach i 2 (I @'p{i}' [i 0]))",
            "(list[I] l {c q})",
            "(type T I) (T p [1 2])",
            "(var w shape (if on c g)) (bool z (is w I))",
        ],
    )
    def test_positioned(self, src):
        self.same(SHAPES + src, "positioned", "positive", "(real x) (real y)", "foreach" not in src)

    @pytest.mark.parametrize("src", ["(I p)", "(I p 3)", "(I p g)", "(I p c) (real z p.r)"])
    def test_an_error_with_positioned(self, src):
        self.same(SHAPES + src, "positioned", "positive", "(real x) (real y)", False)

    @pytest.mark.parametrize(
        ("src", "compiles"),
        [
            ("(scene s (I p [1 2]) (circle d (x p.x)))", True),
            ("(scene s (group h (I p [1 2])))", False),
            ("(motif m ((I p [1 2])) (circle a (x p.x))) (scene s (m d))", True),
            ("(motif m () (I p [1 2]) (circle a (x p.x))) (scene s (m d))", False),
        ],
    )
    def test_positioned_in_a_body(self, src, compiles):
        self.same(src, "positioned", "positive", "(real x) (real y)", compiles)

    @pytest.mark.parametrize(
        "src",
        [
            "(I m (jump k 1)) (real z m.duration)",
            "(var m I (jump k 1))",
            "(movement&I m (jump k 1)) (button b m)",
            "(movement&I m (in-order (jump k 1) (jump k 2))) (button b m)",
            "(func f ((I m)) m.duration) (real z (f (jump k 1)))",
            "(bool z (is (jump k 1) I))",
            "(bool z (is (move k (to 1) (duration 2)) I))",
        ],
    )
    def test_zero_duration(self, src):
        listed = "(real duration (one-of 0))"
        self.same("(real k 0) " + src, "zero-duration", "zero-seconds", listed, True)

    @pytest.mark.parametrize(
        "src", ["(I m)", "(I m (move k (to 1) (duration 2)))", "(movement-group&I m (jump k 1))"]
    )
    def test_an_error_with_zero_duration(self, src):
        listed = "(real duration (one-of 0))"
        self.same("(real k 0) " + src, "zero-duration", "zero-seconds", listed, False)

    def test_an_interface_that_lists_other_durations(self):
        src = "(interface short (real duration (<= 1))) (real k 0) (short m (move k (to 1) {}))"
        accepted(src.format("(duration 0.5)"))
        compile_error(src.format("(duration 2)"))

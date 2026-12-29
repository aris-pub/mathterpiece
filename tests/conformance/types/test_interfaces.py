"""Conformance tests of the rule interfaces (docs/spec/types.md)."""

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

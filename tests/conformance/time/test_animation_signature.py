"""Conformance tests of the rule animation-signature (docs/spec/time.md)."""

from ._shared import (
    DOC,
    TEMPLATE,
    accepted,
    button,
    compile_error,
    pytest,
    rule,
    same_meaning,
)

A = "(move k (to 1) (duration 1))"
B = "(move j (to 1) (duration 1))"


@rule("animation-signature")
class TestAnimationSignature:
    @TEMPLATE
    def test_an_animation_with_no_parameters(self):
        accepted(button("(pulse)", f"(animation pulse () {A}) "))

    @TEMPLATE
    def test_an_animation_with_parameters(self):
        accepted(
            button("(pulse 2)", "(animation pulse ((real t 1)) (move k (to t) (duration 1))) ")
        )

    @TEMPLATE
    def test_the_body_may_be_a_movement_group(self):
        accepted(button("(pulse)", f"(animation pulse () (at-once {A} {B})) "))

    @TEMPLATE
    def test_a_body_of_several_movements_is_an_in_order(self):
        same_meaning(
            button("(pulse)", f"(animation pulse () {A} {B}) "),
            button("(pulse)", f"(animation pulse () (in-order {A} {B})) "),
        )

    @TEMPLATE
    @DOC
    def test_a_doc(self):
        accepted(button("(pulse)", f"(animation pulse () (doc 'Moves k.') {A}) "))

    @TEMPLATE
    def test_the_parameters_are_written_even_when_there_are_none(self):
        accepted(button("(pulse)", f"(animation pulse () {A}) "))
        compile_error(button("(pulse)", f"(animation pulse {A}) "))

    @TEMPLATE
    def test_an_animation_needs_a_body(self):
        accepted(button("(pulse)", f"(animation pulse () {A}) "))
        compile_error(button("(pulse)", "(animation pulse ()) "))

    @TEMPLATE
    @pytest.mark.parametrize("body", ["3", "k", "(circle q (r 1))"])
    def test_the_body_is_a_movement(self, body):
        accepted(button("(pulse)", f"(animation pulse () {A}) "))
        compile_error(button("(pulse)", f"(animation pulse () {body}) "))

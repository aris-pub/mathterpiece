"""Conformance tests of the rule number-field (docs/spec/controls.md): what the compiler writes."""

from ._shared import broken_rule, control, given, pytest, rule

N = "(int n 3 (>= 3) (<= 12)) "


@rule("number-field")
class TestNumberField:
    def test_the_defaults(self):
        o = control(N + "(number-field f n (label 'sides'))")
        assert o["target"] == [[0, None]]
        assert {a: given(v) for a, v in o["attrs"].items()} == {
            "active": True,
            "label": "sides",
            "step": 1,
            "buttons": True,
            "typing": True,
        }
        assert [o["attrs"][a]["type"] for a in ("step", "buttons", "typing")] == [
            "real",
            "bool",
            "bool",
        ]

    def test_the_arguments_that_are_given(self):
        o = control("(real n 3) (number-field f n (step 0.5) (buttons false) (typing false))")
        assert [given(o["attrs"][a]) for a in ("step", "buttons", "typing")] == [0.5, False, False]

    def test_arguments_that_read_variables(self):
        o = control(
            N + "(real s 2 (>= 1)) (bool b true)"
            " (number-field f n (step s) (buttons b) (typing (not b)))"
        )
        for a, i in (("step", 1), ("buttons", 2), ("typing", 2)):
            assert f"{i}, None]" in str(o["attrs"][a]["bound"])

    def test_a_label_that_is_a_tex_string_is_an_ordinary_string(self):
        o = control(N + r"(number-field f n (label $'\alpha'))")
        assert given(o["attrs"]["label"]) == r"\alpha"

    @pytest.mark.parametrize("step", ["0", "-1", "(- n 4)"])
    def test_a_step_that_may_be_0_or_below_is_an_error(self, step):
        broken_rule(N + f"(number-field f n (step {step}))", "form-types")

    @pytest.mark.parametrize("q", ["(real q 0.5 (> 0))", "(int q 1 (> 0))", "(ratio q 1/2 (> 0))"])
    def test_a_step_whose_type_is_above_0(self, q):
        control(N + q + " (number-field f n (step q))")

    @pytest.mark.parametrize("arg", ["(buttons 1)", "(typing 'x')"])
    def test_an_argument_that_is_no_bool_is_an_error(self, arg):
        broken_rule(N + f"(number-field f n {arg})", "form-types")

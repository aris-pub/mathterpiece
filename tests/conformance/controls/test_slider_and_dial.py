"""Conformance tests of the rule slider-and-dial (docs/spec/controls.md)."""

from ._shared import accepted, compile_error, pytest, refused, rule

SLIDER = "(real k 0.5) {before}(slider s k (from 0) (to 1) {arg})"
BAD = ["0", "-1", "0.0", "-0.5", "0/5", "(- 1 1)", "(min 1 -2)"]


@rule("slider-and-dial")
class TestStepAndTicksOfASlider:
    @pytest.mark.parametrize("label", ["step", "ticks"])
    @pytest.mark.parametrize("value", BAD)
    def test_0_or_below(self, label, value):
        refused(SLIDER.format(before="", arg=f"({label} {value})"), "slider-and-dial")

    @pytest.mark.parametrize("label", ["step", "ticks"])
    @pytest.mark.parametrize("value", ["1", "0.1", "1/3", "1e-9", "(- 2 1)"])
    def test_above_0(self, label, value):
        accepted(SLIDER.format(before="", arg=f"({label} {value})"))

    def test_neither(self):
        accepted(SLIDER.format(before="", arg=""))

    @pytest.mark.parametrize("label", ["step", "ticks"])
    def test_a_const_variable(self, label):
        arg = f"({label} q)"
        refused(SLIDER.format(before="(real q const@0) ", arg=arg), "slider-and-dial")
        accepted(SLIDER.format(before="(real q const@0.5) ", arg=arg))

    @pytest.mark.parametrize("label", ["step", "ticks"])
    def test_a_variable_whose_every_value_is_0_or_below(self, label):
        arg = f"({label} q)"
        refused(SLIDER.format(before="(real q -1 (<= 0)) ", arg=arg), "slider-and-dial")
        accepted(SLIDER.format(before="(real q 1 (> 0)) ", arg=arg))

    @pytest.mark.parametrize("label", ["step", "ticks"])
    def test_a_copy_of_a_foreach(self, label):
        src = (
            "(real k 0.5) (foreach i {items} (slider @'s-{{i}}' k (from 0) (to 1) ("
            + label
            + " i)))"
        )
        refused(src.format(items="3"), "slider-and-dial")
        refused(src.format(items="{1 0}"), "slider-and-dial")
        accepted(src.format(items="{1 2}"))
        accepted(src.format(items="3").replace(" i))", " (+ i 1)))"))


@rule("slider-and-dial")
class TestStepAndTicksOfARangeSlider:
    # A range slider is a slider with two thumbs, and Rule slider-and-dial is the only rule that
    # gives its step and its ticks a meaning.
    RANGE = "(real a 0) (real b 1) (range-slider s a b (from 0) (to 1) {arg})"

    @pytest.mark.parametrize("label", ["step", "ticks"])
    @pytest.mark.parametrize("value", BAD)
    def test_0_or_below(self, label, value):
        refused(self.RANGE.format(arg=f"({label} {value})"), "slider-and-dial")

    @pytest.mark.parametrize("label", ["step", "ticks"])
    def test_above_0(self, label):
        accepted(self.RANGE.format(arg=f"({label} 0.1)"))


@rule("slider-and-dial")
class TestStepAndTicksOfADial:
    @pytest.mark.parametrize("label", ["step", "ticks"])
    @pytest.mark.parametrize("value", BAD)
    def test_0_or_below(self, label, value):
        refused(f"(angle k 0) (dial s k ({label} {value}))", "slider-and-dial")

    @pytest.mark.parametrize("label", ["step", "ticks"])
    def test_above_0(self, label):
        accepted(f"(angle k 0) (dial s k ({label} 15))")

    def test_both(self):
        accepted("(angle k 0) (dial s k (step 15) (ticks 90))")
        compile_error("(angle k 0) (dial s k (step 15) (ticks 0))")


@rule("slider-and-dial")
class TestStepAndTicksNotProvedAbove0:
    # A step or a ticks that may be 0 or below while drawing is refused, as the step of a number
    # field is: the prover proves that it is above 0 (Rule constraint-proof).
    CASES = [
        "(real k 0.5) {before}(slider s k (from 0) (to 1) ({label} q))",
        "(real a 0) (real b 1) {before}(range-slider s a b (from 0) (to 1) ({label} q))",
        "(angle k 0) {before}(dial s k ({label} q))",
    ]

    @pytest.mark.parametrize("label", ["step", "ticks"])
    @pytest.mark.parametrize("src", CASES)
    @pytest.mark.parametrize(
        "before", ["(real q 0.1) ", "(real q 0.1 (>= 0)) ", "(int q 1) ", "(ratio q 1/2 (>= 0)) "]
    )
    def test_refused(self, src, label, before):
        refused(src.format(before=before, label=label), "slider-and-dial")

    @pytest.mark.parametrize("label", ["step", "ticks"])
    @pytest.mark.parametrize("src", CASES)
    @pytest.mark.parametrize(
        "before",
        [
            "(real q 0.1 (> 0)) ",
            "(real q 0.1 (>= 0.01)) ",
            "(int q 1 (>= 1)) ",
            "(int q 1 (> 0)) ",
            "(ratio q 1/2 (> 0)) ",
        ],
    )
    def test_accepted(self, src, label, before):
        accepted(src.format(before=before, label=label))

    @pytest.mark.parametrize("label", ["step", "ticks"])
    def test_an_expression(self, label):
        src = "(real k 0.5) (real q 0.1 (>= 0)) (slider s k (from 0) (to 1) ({label} {value}))"
        refused(src.format(label=label, value="(* q 2)"), "slider-and-dial")
        accepted(src.format(label=label, value="(+ q 1)"))

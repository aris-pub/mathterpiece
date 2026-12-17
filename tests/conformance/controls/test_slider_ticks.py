"""Conformance tests of the rule slider-ticks (docs/spec/controls.md): what the compiler writes for
the ticks of a slider and of a dial. The runtime decides where it draws the ticks."""

from ._shared import control, given, pytest, rule

SLIDER = "(real k 0.5) (slider f k (from 0) (to 1) {})"
DIAL = "(angle k 0) (dial f k {})"


@rule("slider-ticks")
class TestSliderTicks:
    @pytest.mark.parametrize("src", [SLIDER, DIAL])
    def test_no_ticks_is_none(self, src):
        assert given(control(src.format(""))["attrs"]["ticks"]) is None

    @pytest.mark.parametrize("src", [SLIDER, DIAL])
    def test_ticks_and_step_are_written_apart(self, src):
        attrs = control(src.format("(step 0.25) (ticks 0.5)"))["attrs"]
        assert [given(attrs["step"]), given(attrs["ticks"])] == [0.25, 0.5]

    @pytest.mark.parametrize("src", [SLIDER, DIAL])
    def test_a_step_with_no_ticks_leaves_ticks_as_none(self, src):
        attrs = control(src.format("(step 0.25)"))["attrs"]
        assert given(attrs["step"]) == 0.25 and given(attrs["ticks"]) is None

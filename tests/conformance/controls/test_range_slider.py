"""Conformance tests of the rule range-slider (docs/spec/controls.md): what the compiler writes."""

from ._shared import broken_rule, control, given, pytest, rule

VARS = "(real lo 0.2) (real hi 0.8) "
SHAPES = "(scene s (circle c (r 1)) (circle d (r 1))) (canvas v s) (canvas w s) "
MAYBE_REAL = {"union": ["real", "none"]}


@rule("range-slider")
class TestRangeSlider:
    def test_writes_to_low_and_high(self):
        o = control(VARS + "(range-slider f lo hi (from 0) (to 1))")
        assert o["low"] == [[0, None]] and o["high"] == [[1, None]]
        assert "target" not in o

    def test_its_attributes(self):
        o = control(VARS + "(range-slider f lo hi (from -1) (to 2) (label 'band'))")
        assert set(o["attrs"]) == {"active", "label", "from", "to", "step", "ticks"}
        assert [given(o["attrs"][a]) for a in ("label", "from", "to")] == ["band", -1, 2]
        for a in ("step", "ticks"):
            assert o["attrs"][a] == {"type": MAYBE_REAL, "free": None}

    def test_a_step_and_ticks_that_are_given(self):
        o = control(VARS + "(range-slider f lo hi (from 0) (to 1) (step 0.1) (ticks 0.5))")
        assert o["attrs"]["step"] == {"type": MAYBE_REAL, "free": 0.1}
        assert o["attrs"]["ticks"] == {"type": MAYBE_REAL, "free": 0.5}

    def test_guards_of_both_targets(self):
        o = control(VARS + "(range-slider f lo hi (from 0) (to 1) (>= lo 0.1) (<= hi 0.9))")
        assert [g["container"] for g in o["guards"]] == [[0, None], [1, None]]

    def test_attributes_of_shapes(self):
        o = control(SHAPES + "(range-slider f c.r d.r (from 0) (to 1))")
        assert [o["low"][0][1], o["high"][0][1]] == ["r", "r"] and o["low"] != o["high"]

    @pytest.mark.parametrize("targets", ["c.r k", "k c.r"])
    def test_the_canvases_that_draw_what_either_target_changes(self, targets):
        o = control(f"(real k 1) {SHAPES} (range-slider f {targets} (from 0) (to 1))")
        assert len(o["canvases"]) == 2

    def test_a_label_that_is_a_tex_string(self):
        o = control(VARS + r"(range-slider f lo hi (from 0) (to 1) (label $'\alpha'))")
        assert given(o["attrs"]["label"]) == r"\alpha"

    @pytest.mark.parametrize("targets", ["lo b", "b lo"])
    def test_a_bound_target_is_an_error(self, targets):
        src = f"(real lo 0) (real b (+ lo 1)) (range-slider f {targets} (from 0) (to 1))"
        broken_rule(src, "writable-targets")

    @pytest.mark.parametrize("targets", ["lo t", "t lo"])
    def test_a_target_that_is_no_number_is_an_error(self, targets):
        src = f"(real lo 0) (string t 'x') (range-slider f {targets} (from 0) (to 1))"
        broken_rule(src, "form-types")

    @pytest.mark.parametrize("targets", ["z @'w-{n}'", "@'w-{n}' z"])
    def test_a_target_named_by_a_string_known_only_while_drawing_is_an_error(self, targets):
        src = (
            "(int n 0 (>= 0) (<= 1)) (real w-0 0) (real w-1 1) (real z 1) "
            f"(range-slider f {targets} (from 0) (to 1))"
        )
        broken_rule(src, "names-from-values")


GROUPS = (
    "(scene s (group g (circle a (r 1)) (circle b (r 2))) "
    "(group h (circle c (r 2)) (circle d (r 3)))) "
)


@rule("range-slider")
@rule("spreads")
class TestARangeSliderOnSpreads:
    @pytest.mark.parametrize("targets", ["g.r h.r", "g.r c.r", "c.r h.r"])
    def test_low_and_high_may_each_be_a_spread(self, targets):
        o = control(GROUPS + f"(range-slider f {targets} (from 0) (to 3))")
        assert {attr for _, attr in o["low"] + o["high"]} == {"r"}

    def test_a_spread_writes_to_each_member(self):
        o = control(GROUPS + "(range-slider f g.r h.r (from 0) (to 3))")
        assert len(o["low"]) > 1 and not any(ref in o["high"] for ref in o["low"])

    def test_a_spread_with_a_bound_member_is_an_error(self):
        src = (
            "(scene s (group g (circle a (r 1)) (circle b (r (+ a.r 1)))) (circle c (r 2))) "
            "(range-slider f c.r g.r (from 0) (to 3))"
        )
        broken_rule(src, "writable-targets")

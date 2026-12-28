"""Conformance tests of the rule color-channel-values (docs/spec/evaluation.md)."""

from ._shared import pytest, rule, value


@rule("color-channel-values")
class TestColorChannelValues:
    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.133: channels are held as k / 255")
    def test_a_channel_is_not_rounded(self):
        assert value("(color c (rgb 0.5 0 0)) (real v c.r)", "v") == 0.5

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.133: channels are held as k / 255")
    def test_two_colors_that_differ_by_less_than_one_step_differ(self):
        assert value("(bool v (= (rgb 0.5 0 0) (rgb 0.501 0 0)))", "v") is False

    def test_a_channel_of_a_hex_color(self):
        assert value("(color c const@#'800000') (real v c.r)", "v") == 128 / 255

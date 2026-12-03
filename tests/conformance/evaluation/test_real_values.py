"""Conformance tests of the rule number-types (docs/spec/evaluation.md): a value declared real is
held as a real, so an int or a ratio that goes there becomes the nearest real."""

from fractions import Fraction

import pytest

from ..support import value


@pytest.mark.rule("number-types")
class TestRealValues:
    @pytest.mark.parametrize(
        "src,held",
        [
            ("(real v 2)", 2.0),
            ("(real v 1/2)", 0.5),
            ("(real v const@2)", 2.0),
            ("(real v)", 0.0),
            ("(real v (>= 1))", 1.0),
            ("(real|none v 2)", 2.0),
            ("(real v (+ 1 2))", 3.0),
            ("(list[real] v {1 1/2})", [1.0, 0.5]),
            ("(list[real] v (length 2))", [0.0, 0.0]),
            ("(list v {1.5 2})", [1.5, 2.0]),
            ("(list[list[real]] v {{1} {2}})", [[1.0], [2.0]]),
            ("(int v 2)", 2),
            ("(list v {1 2})", [1, 2]),
            ("(ratio v 1/2)", Fraction(1, 2)),
        ],
    )
    def test_a_variable(self, src, held):
        assert repr(value(src, "v")) == repr(held)

    @pytest.mark.parametrize(
        "src,text",
        [
            ("(func[string] f ((real x)) (fmt x)) (string v (f 2))", "2.0"),
            ("(func[string] f ((real x 2)) (fmt x)) (string v (f))", "2.0"),
            ("(func[string] f ((real x)) (fmt x)) (string v (f))", "0.0"),
            ("(func[real] f ((int x)) x) (string v (fmt (f 2)))", "2.0"),
            ("(func[string] f ((list[real] x)) (fmt x)) (string v (f {1 2}))", "{1.0 2.0}"),
            ("(real x const@2) (string v (fmt x))", "2.0"),
            ("(real x const@2) (string v f'{x}')", "2.0"),
            ("(string v (fmt {1.5 2}))", "{1.5 2.0}"),
            ("(string v (fmt 2))", "2"),
            ("(string v (fmt {1 2}))", "{1 2}"),
            ("(string v (fmt (/ 1 2)))", "1/2"),
        ],
    )
    def test_fmt(self, src, text):
        assert value(src, "v") == text

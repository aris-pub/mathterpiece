"""The error messages for the mistakes that somebody new to the language makes first."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source


@pytest.mark.parametrize(
    "src, message",
    [
        ("(list[int] v (map {1 2} (fn [x] (+ x 1))))", "parameters stand in parentheses"),
        ("(func f [x y] (+ x y))", "parameters stand in parentheses"),
        ("(motif m [x y] (circle c))", "parameters stand in parentheses"),
        ("(real v [1 2 3])", "a point has two items, not 3"),
        ("(scene s (circle c (radius 1)))", "a circle has no argument 'radius', and it has 'r'"),
        ("(scene s (circle c (center [0 0])))", "no argument 'center', and it has 'pos'"),
        (
            "(scene s (ellipse e (opacty 1)))",
            "an ellipse has no argument 'opacty', and it has 'opacity'",
        ),
        ("(scene s (circle c (corners 4)))", "a circle has no argument 'corners'"),
        ("(scene s (circle c 4))", "circle takes no item like this one"),
        (
            "(scene s (group g (x 1) (circle c)))",
            "a group has no argument 'x', and (shift [1 0]) moves it",
        ),
        ("(scene s (group g (circle c) (r 1)))", "a group has no argument 'r'"),
        ("(scene s (circle c doc@'d' (r 1)))", "a docstring comes after the arguments"),
        ("(scene s (group g (circle c) doc@'d'))", "a docstring comes before the body"),
    ],
)
def test_the_message_names_the_mistake(src, message):
    with pytest.raises(CompileError) as e:
        compile_source(src)
    assert message in e.value.msg


def test_a_name_that_is_also_an_argument_is_found():
    compile_source("(motif width () (circle c)) (scene s (group g (width w)))")

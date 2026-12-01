"""Conformance tests of the rule drawn-strokes (docs/spec/scene.md).

How much of a stroke the runtime draws is not in the .mtpc beyond the attribute drawn, so these
tests check what the compiler accepts for drawn on each kind of shape, and the value that it
writes."""

from ._shared import (
    BEZIER,
    SHAPES,
    accepted,
    examples,
    free,
    given,
    mtpc,
    pytest,
    rule,
    scene,
    st,
    writes,
)


@rule("drawn-strokes")
class TestDrawnStrokes:
    @pytest.mark.parametrize("kind", SHAPES)
    @examples(10)
    @given(st.floats(min_value=0, max_value=1))
    def test_each_kind_of_shape_has_drawn(self, kind, share):
        d = mtpc(scene(f"{SHAPES[kind][:-1]} (stroke #'000000') (drawn {share!r}))"))
        assert free(d, "k", "drawn") == share

    @BEZIER
    def test_a_bezier_has_drawn(self):
        accepted(scene("(bezier k (stroke #'000000') (drawn 0.5))"))

    @pytest.mark.parametrize("kind", SHAPES)
    def test_a_movement_of_drawn(self, kind):
        src = scene(f"{SHAPES[kind][:-1]} (stroke #'000000'))")
        accepted(src + writes("k.drawn", "0", "k"))

    def test_drawn_on_a_shape_with_no_stroke(self):
        accepted(scene("(circle k (drawn 0.5))", "(circle q (stroke #'000000') (stroke-width 0))"))

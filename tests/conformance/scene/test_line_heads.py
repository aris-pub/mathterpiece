"""Conformance tests of the rule line-heads (docs/spec/scene.md).

How the runtime draws a head is not in the .mtpc beyond the attributes, so these tests check which
heads the compiler accepts on which shapes, and the attributes that it writes for them."""

from ._shared import (
    BEZIER,
    HEAD_KINDS,
    HEAD_SHAPES,
    SHAPES,
    accepted,
    compile_error,
    examples,
    free,
    given,
    mtpc,
    pytest,
    rule,
    scene,
    st,
)

NO_HEADS = ["circle", "rect", "ellipse", "ring", "text", "triangle", "polygon"]


@rule("line-heads")
class TestLineHeads:
    @pytest.mark.parametrize("kind", HEAD_SHAPES)
    @pytest.mark.parametrize("head", HEAD_KINDS)
    def test_each_kind_of_head(self, kind, head):
        short = SHAPES[kind][:-1]
        d = mtpc(scene(f"{short} (stroke #'000000') (head-start {head}) (head-end {head}))"))
        written = None if head == "none" else head.strip("'")
        assert free(d, "k", "head-start") == free(d, "k", "head-end") == written

    @BEZIER
    @pytest.mark.parametrize("head", HEAD_KINDS)
    def test_each_kind_of_head_on_a_bezier(self, head):
        accepted(scene(f"(bezier k (stroke #'000000') (head-start {head}) (head-end {head}))"))

    @pytest.mark.parametrize("kind", HEAD_SHAPES)
    def test_a_kind_of_head_that_does_not_exist(self, kind):
        compile_error(scene(f"{SHAPES[kind][:-1]} (head-end 'arrow'))"))

    @pytest.mark.parametrize("kind", NO_HEADS)
    def test_a_shape_with_no_ends_has_no_heads(self, kind):
        compile_error(scene(f"{SHAPES[kind][:-1]} (head-end 'dart'))"))

    @examples(30)
    @given(st.floats(min_value=0, max_value=1e6))
    def test_a_head_size_of_0_or_more(self, size):
        accepted(scene(f"(line k (stroke #'000000') (head-end 'dart') (head-size {size!r}))"))

    @examples(30)
    @given(st.floats(min_value=-1e6, max_value=-1e-6))
    def test_a_head_size_below_0(self, size):
        compile_error(scene(f"(line k (head-end 'dart') (head-size {size!r}))"))

    def test_a_head_on_a_shape_with_no_stroke(self):
        accepted(scene("(line k (head-end 'dart'))"))

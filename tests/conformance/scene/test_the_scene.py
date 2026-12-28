"""Conformance tests of the rule the-scene (docs/spec/scene.md)."""

from ._shared import (
    FRAME,
    accepted,
    compile_error,
    examples,
    free,
    given,
    mtpc,
    rule,
    same_meaning,
    st,
    value,
)

HEX = st.text(alphabet="0123456789abcdef", min_size=6, max_size=6)


@rule("the-scene")
class TestTheScene:
    def test_a_source_with_no_scene(self):
        accepted("(real k 1)")

    def test_a_source_with_two_scenes(self):
        compile_error("(scene s (circle c)) (scene t (circle d))")

    def test_the_background_is_none_by_default(self):
        same_meaning("(scene s (circle c))", "(scene s (background none) (circle c))")
        assert free(mtpc("(scene s (circle c))"), "s", "background") is None

    @examples(30)
    @given(HEX)
    def test_the_background_is_a_color(self, hex):
        d = mtpc(f"(scene s (background #'{hex}') (circle c))")
        assert free(d, "s", "background") == [int(hex[k : k + 2], 16) / 255 for k in (0, 2, 4)] + [
            1
        ]

    def test_a_background_that_is_not_a_color(self):
        compile_error("(scene s (background 3) (circle c))")

    def test_the_frame_and_the_doc_have_defaults(self):
        same_meaning("(scene s (circle c))", f"(scene s {FRAME} (doc '') (circle c))")

    def test_the_frame_is_attributes_of_the_scene(self):
        d = mtpc("(scene s (scale-y -1) (rotate 30) (circle c))")
        assert free(d, "s", "scale-y") == -1 and free(d, "s", "rotate") == 30

    def test_the_doc_is_an_attribute_of_the_scene(self):
        assert value("(scene s (doc 'a disk') (circle c)) (string v s.doc)", "v") == "a disk"

    def test_the_items_of_the_body(self):
        accepted(
            "(scene s (real k 1 (>= 0)) (bool on true) (circle c (r k)) (circle|none d)"
            " (exists-when d on) (let ((a 2)) (circle e (r a))) (foreach i 2 (circle @'f-{i}')))"
        )

    def test_a_function_in_the_body(self):
        compile_error("(scene s (func f ((real x)) x) (circle c))")

    def test_a_canvas_in_the_body(self):
        compile_error("(scene s (canvas v s) (circle c))")

    def test_a_variable_of_the_body_is_read_by_its_name(self):
        accepted("(scene s (real k 1 (>= 0)) (circle c (r k))) (real v (* 2 k))")

    def test_a_variable_of_the_body_is_an_attribute_of_the_scene(self):
        assert value("(scene s (real k const@2) (circle c)) (real v s.k)", "v") == 2
        same_meaning(
            "(scene s (real k 1 (>= 0)) (circle c)) (real v (* 2 s.k))",
            "(scene s (real k 1 (>= 0)) (circle c)) (real v (* 2 k))",
        )

    def test_a_write_to_a_variable_through_the_scene(self):
        src = "(scene s (real k 1) (circle c)) (button b (move {} (to 3)))"
        same_meaning(src.format("s.k"), src.format("k"))

    def test_a_shape_reads_a_variable_through_the_scene(self):
        src = "(scene s (real k 1 (>= 0)) (circle c (r {})))"
        same_meaning(src.format("s.k"), src.format("k"))

    def test_a_name_that_the_body_does_not_declare(self):
        compile_error("(scene s (real k 1) (circle c)) (real v s.j)")

    def test_a_read_of_the_frame_and_of_the_background(self):
        src = "(scene s (background const@#'red') (rotate const@30) (circle c)) "
        assert value(src + "(real v s.rotate)", "v") == 30
        accepted(src + "(color|none v s.background)")
        compile_error(src + "(color v s.background)")

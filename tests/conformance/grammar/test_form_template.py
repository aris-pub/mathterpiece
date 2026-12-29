"""Conformance tests of the rule form-template (docs/spec/grammar.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("form-template")
class TestFormTemplate:
    @pytest.mark.parametrize(
        "src",
        [
            "(real k 1 (>= 0))",
            "(list[color] cs {#'red' #'blue'})",
            "(func[real] f ((real x)) x)",
            "(real|none k none)",
            "((real (>= 0)) r 1)",
            "(scene s (circle c (r 1) (fill #'red')))",
        ],
    )
    def test_heads_of_each_kind(self, src):
        accepted(src)

    def test_a_form_head_gives_a_type(self):
        compile_error("((real (>= 0)) r -1)")

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (if true 1))",
            "(real v (if true 1 2 3))",
            "(real v (or? 1))",
            "(real v (let ((a 1)) a a))",
            "(real v (let ((a 1))))",
            "(string v (type-of))",
            "(string v (type-of 1 2))",
            "(string v (name))",
            "(color v (color-of))",
            "(point v (point-of 1))",
            "(point v (point-of 1 2 3))",
            "(scene s (circle c (r)))",
            "(scene s (circle c (r 1 2)))",
            "(scene s (circle|none c (r 1 2)))",
            "(scene s (circle c (dash {1} 2 3)))",
            "(scene s (group g (defaults (fill #'red' #'blue')) (circle c)))",
            "(scene s (group g (defaults) (circle c)))",
            "(motif m ((real k 1)) (circle_)) (scene s (m a (k 1 2)))",
            "(formula f $'\\term{a}{x}' (term a (fill #'red' 2)))",
            "(real k 0) (button b (move k (to 1 2)))",
            "(scene s) (canvas v (x 0 1) (y 0) (width 1) (height 1) s)",
            "(scene s) (canvas v (zoom 1) s)",
        ],
    )
    def test_the_number_of_parts_of_a_form(self, src):
        compile_error(src)

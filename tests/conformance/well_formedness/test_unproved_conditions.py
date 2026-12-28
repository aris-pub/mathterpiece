"""Conformance tests of the rule unproved-conditions (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
    has_check,
    mtpc,
    obj,
    pytest,
    rule,
    value,
)

H = "(func[(real|none (>= 0))] h ((real x)) x) "


@rule("unproved-conditions")
class TestUnprovedConditions:
    @pytest.mark.parametrize(
        "src", ["(real k 5 (<= 3))", "(scene s (circle c (r (- 1 2))))", "(int n 2 (one-of 1 3))"]
    )
    def test_a_value_known_in_the_prove_step(self, src):
        compile_error(src)

    def test_the_value_of_a_bound_variable(self):
        src = "(real k 1 (>= 0) (<= 2)) (real|none v (* 2 k) (<= 3))"
        assert has_check(src, "v")

    def test_the_value_of_a_bound_variable_that_is_proved(self):
        assert not has_check("(real k 1 (>= 0) (<= 1)) (real|none v (* 2 k) (<= 3))", "v")

    def test_the_value_of_a_bound_attribute(self):
        d = mtpc("(real k 1) (scene s (circle|none c (r (* 2 k))))")
        assert obj(d, "c")["attrs"]["r"]["bound"][0] == "check"

    @pytest.mark.parametrize(
        "src",
        [
            "(real|none v (* 2 3) (<= 3))",
            "(string|none v (concat 'a' 'b') (one-of 'a'))",
            "(list[int]|none v (range 0 3) (length 2))",
            "(scene s (circle|none c (r (- 1 2))))",
        ],
    )
    def test_a_known_value_where_the_type_includes_none(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src, conditions",
        [
            ("(real q 1) (real|none v (* q 1) (one-of 1 2))", [["one-of", [1, 2]]]),
            ("(string q 'a') (string|none v q (one-of 'a' 'b'))", [["one-of", ["a", "b"]]]),
            (
                "(real|none q 1) (string|none v (if (= q 1) 'a' 'z') (one-of 'a' 'b'))",
                [["one-of", ["a", "b"]]],
            ),
            (
                "(list[real] q {1 2}) (list[real]|none v (map q (fn x (* 2 x))) (length 2))",
                [["length", 2]],
            ),
        ],
    )
    def test_the_check_of_a_bound_variable(self, src, conditions):
        held = obj(mtpc(src), "v")["value"]
        assert held["bound"][0] == "check"
        assert held["type"]["union"][0]["conditions"] == conditions

    @pytest.mark.parametrize(
        "src",
        [
            "(real q 1) (real v (* q 1) (one-of 1 2))",
            "(list[real] q {1 2}) (list[real] v (map q (fn x (* 2 x))) (length 2))",
        ],
    )
    def test_a_bound_variable_whose_type_has_no_none(self, src):
        compile_error(src)

    def test_an_attribute_whose_type_includes_none(self):
        d = mtpc("(string q 'dart') (scene s (line l (from [0 0]) (to [1 1]) (head-start q)))")
        assert obj(d, "l")["attrs"]["head-start"]["bound"][0] == "check"

    def test_the_choices_and_the_length_of_a_result(self):
        f = "(func[(string|none (one-of 'a' 'b'))] f ((string x)) x) "
        assert value(f + "(string|none v (f 'z'))", "v") is None
        assert value(f + "(string|none v (f 'a'))", "v") == "a"
        (g,) = mtpc(f + "(string q 'a') (string|none v (f q))")["functions"]
        assert g["body"][0] == "check"
        f = "(func[(list[real]|none (length 2))] f ((list[real] x)) x) "
        assert value(f + "(list[real]|none v (f {1 2 3}))", "v") is None
        (g,) = mtpc(f + "(list[real] q {1}) (list[real]|none v (f q))")["functions"]
        assert g["body"][0] == "check"

    def test_a_call_that_is_none_in_the_prove_step(self):
        accepted(H + "(real|none v (h -1) (>= 0))")

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (func g (((real (>= 0)) x)) (* 2 x)) (real v (g a))",
            "(real a 1) (motif m ((real w 1 (>= 0))) (circle c (r w))) (scene s (m p (w a)))",
        ],
    )
    def test_an_argument_of_a_call_and_of_a_motif(self, src):
        compile_error(src)

    def test_an_argument_of_an_animation(self):
        compile_error(
            "(real a 1) (real k 0) (animation an (((real (>= 0)) w)) (move k (to w) (duration 0)))"
            " (button b (an a))"
        )

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (func g (((real (>= 0)) x)) (* 2 x)) (real v (g (abs a)))",
            "(real a 1) (motif m ((real w 1 (>= 0))) (circle c (r w))) (scene s (m p (w (abs a))))",
        ],
    )
    def test_an_argument_that_is_proved(self, src):
        accepted(src)

    def test_the_body_of_a_function_whose_result_type_includes_none(self):
        accepted(H + "(real a 1) (real|none v (h a))")
        assert value(H + "(real|none v (h -1))", "v") is None
        assert value(H + "(real|none v (h 2))", "v") == 2

    def test_the_body_of_a_function_whose_result_type_includes_none_holds_a_check(self):
        (h,) = mtpc(H + "(real a 1) (real|none v (h a))")["functions"]
        assert h["body"][0] == "check"

    def test_the_body_of_a_function_whose_result_type_has_no_none(self):
        compile_error("(func[(real (>= 0))] h ((real x)) x)")

    def test_an_item_of_a_list(self):
        compile_error("(real a 1) (list[(real (>= 0))] xs {a 1})")

    def test_an_item_of_a_list_that_is_proved(self):
        accepted("(real a 1) (list[(real (>= 0))] xs {(abs a) 1})")

    def test_a_value_that_a_writer_writes(self):
        accepted("(real a 1) (real k 0 (>= 0)) (button b (move k (to a) (duration 0)))")


@rule("unproved-conditions")
class TestAStartingValueInACopyOfAForeach:
    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 3 (real|none @'x-{i}' i (<= 1)))",
            "(foreach i 3 (real|none @'x-{i}' (* 1 i) (<= 1)))",
            "(foreach i 3 (real|none @'x-{i}' const@i (<= 1)))",
            "(foreach i {0 5 2} (real|none @'x-{i}' i (<= 2)))",
            "(foreach i 3 (string|none @'x-{i}' (fmt i) (one-of '0' '1')))",
            "(foreach i 2 (foreach j 2 (real|none @'x-{i}-{j}' (+ i j) (<= 1))))",
            "(foreach i 3 (let ((k (* 2 i))) (real|none @'x-{i}' k (<= 2))))",
            "(int n 2 (>= 0) (<= 3)) (foreach i n (real|none @'x-{i}' i (<= 1)))",
        ],
    )
    def test_a_copy_that_breaks_the_condition(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 2 (real|none @'x-{i}' i (<= 1)))",
            "(foreach i 3 (real|none @'x-{i}' (mod i 2) (<= 1)))",
            "(foreach i {0 2 1} (real|none @'x-{i}' i (<= 2)))",
            "(foreach i 2 (string|none @'x-{i}' (fmt i) (one-of '0' '1')))",
            "(foreach i 2 (foreach j 2 (real|none @'x-{i}-{j}' (+ i j) (<= 2))))",
            "(real q 2) (foreach i 3 (real|none @'x-{i}' (* q i) (<= 1)))",
        ],
    )
    def test_no_copy_that_breaks_the_condition(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 3 (real @'x-{i}' (mod i 2) (<= 1)))",
            "(foreach i 3 (real @'x-{i}' (* i (- 2 i)) (<= 1)))",
            "(foreach i 3 (string @'x-{i}' (fmt i) (one-of '0' '1' '2')))",
            "(foreach i 2 (foreach j 2 (real @'x-{i}-{j}' (+ i j) (<= 2))))",
            "(foreach i 3 (let ((k (mod i 2))) (real @'x-{i}' k (<= 1))))",
        ],
    )
    def test_a_type_without_none_that_each_copy_meets(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 3 (real @'x-{i}' i (<= 1)))",
            "(foreach i 3 (string @'x-{i}' (fmt i) (one-of '0' '1')))",
            "(real q 2) (foreach i 3 (real @'x-{i}' (* q i) (<= 1)))",
        ],
    )
    def test_a_type_without_none_that_a_copy_breaks(self, src):
        compile_error(src)

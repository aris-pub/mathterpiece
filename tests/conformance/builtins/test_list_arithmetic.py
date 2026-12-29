"""Conformance tests of the rule list-arithmetic (docs/spec/builtins.md)."""

from ._shared import compile_error, pytest, rule, value


@rule("list-arithmetic")
class TestListArithmetic:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(+ {1 2} {10 20})", [11, 22]),
            ("(- {1 2} {10 20})", [-9, -18]),
            ("(* {1 2} {3 4})", [3, 8]),
            ("(+ {1 2} {10 20} {100 200})", [111, 222]),
        ],
    )
    def test_lists_of_the_same_known_length_item_by_item(self, expr, expected):
        assert value(f"(list[real] v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(* 2 {1 2})", [2, 4]),
            ("(* {1 2} 2)", [2, 4]),
            ("(* 2 0.5 {1 2})", [1.0, 2.0]),
        ],
    )
    def test_reals_times_a_list(self, expr, expected):
        assert value(f"(list[real] v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "src",
        [
            "(list[real] v (+ {1 2} {10 20 30}))",
            "(list[real] xs {1 2}) (list[real] v (+ xs xs))",
            "(list[real] v (+ 2 {1 2}))",
            "(list[real] v (- {1 2} 1))",
            "(list[real] v (/ {1 2} 2))",
            "(list[real] v (* {'a'} 2))",
            "(list[real] v (* {1 2} {3 4} 2))",
            "(list v (* {1 2} true))",
            "(list v (* {'a'} 3))",
            "(list v (+ {[1 2]} {[3 4]}))",
        ],
    )
    def test_other_calls_on_lists_are_compile_errors(self, src):
        compile_error(src)

"""Conformance tests of the rule where-types-are-written (docs/spec/types.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("where-types-are-written")
class TestWhereTypesAreWritten:
    def test_types_where_types_are_expected(self):
        accepted("(type pos real (>= 0)) (func f ((pos x)) x) (pos k 1)")

    @pytest.mark.parametrize("src", ["(real a real)", "(real a 1) (real b (+ a int))"])
    def test_a_type_where_a_value_is_expected(self, src):
        compile_error(src)

    @pytest.mark.parametrize("name", ["circle", "shape", "group", "movement", "button"])
    @pytest.mark.parametrize(
        "src",
        [
            "(real a {})",
            "(real k 0) (button b {})",
            "(real k 0) (slider s k (from {}) (to 1))",
        ],
    )
    def test_the_name_of_a_kind_of_object_where_a_value_is_expected(self, name, src):
        compile_error(src.format(name))

    @pytest.mark.parametrize("src", ["(func f ((3 x)) x)", "(real a 1) (a b 2)"])
    def test_a_value_where_a_type_is_expected(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "value",
        [
            "(list c e)",
            "(real c)",
            "(pos c)",
            "pos",
            "(pos (<= 5))",
            "real|int",
            "(real|int c)",
            "list[real]",
            "((real (>= 0)) c)",
            "(modular real 0 1)",
            "(+ c (list c e))",
            "(f (list c e))",
            "(if t c (list c e))",
        ],
    )
    def test_a_form_whose_head_is_a_type_where_a_value_is_expected(self, value):
        src = "(type pos real (>= 0)) (real c 1) (real e 2) (bool t true) (func f ((real x)) x) "
        accepted(src + "(real v c)")
        compile_error(src + f"(real v {value})")

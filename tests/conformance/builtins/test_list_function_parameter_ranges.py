"""Conformance tests of the rule list-function-parameter-ranges (docs/spec/builtins.md).

Each test passes a function whose body evaluates to none for an argument below 0. The body is
never none when the parameter has the range of the items of the list, and may be none when the
range of the items holds a value below 0."""

from ._shared import MIN_MAX, NAMES, NEW_LISTS, accepted, compile_error, pytest, rule

POSITIVE = "(real k 2 (>= 1) (<= 3))"
MAY_BE_NEGATIVE = "(real k 2 (>= -1) (<= 3))"

ROOT = "(fn x (sqrt x))"
TEST = "(fn x (> (sqrt x) 0))"

CALLS = [
    ("list[real]", f"(map {{k 1}} {ROOT})"),
    ("list[real]", f"(where {{k 1}} {TEST})"),
    pytest.param("real|none", f"(first {{k 1}} {TEST})", marks=NAMES),
    pytest.param("list[real]", f"(sorted {{k 1}} {ROOT})", marks=NAMES),
    ("real", "(reduce {k 1} 0 (fn ((real a) (real x)) (sqrt x)))"),
    ("int", f"(count {{k 1}} {TEST})"),
    ("bool", f"(any {{k 1}} {TEST})"),
    ("bool", f"(all {{k 1}} {TEST})"),
    pytest.param("list[real]", f"(distinct {{k 1}} (key {ROOT}))", marks=NEW_LISTS),
    pytest.param("real", f"(min {{k 1}} (key {ROOT}))", marks=MIN_MAX),
    pytest.param("real", f"(max {{k 1}} (key {ROOT}))", marks=MIN_MAX),
]

# The same calls, with no marks: a call of a function that the compiler does not have is a compile
# error too.
REJECTED = [c.values if hasattr(c, "values") else c for c in CALLS]


@rule("list-function-parameter-ranges")
class TestListFunctionParameterRanges:
    @pytest.mark.parametrize("t, call", CALLS)
    def test_the_parameter_has_the_range_of_the_items(self, t, call):
        accepted(f"{POSITIVE} ({t} v {call})")

    @pytest.mark.parametrize("t, call", REJECTED)
    def test_a_range_of_the_items_that_holds_a_negative_value(self, t, call):
        compile_error(f"{MAY_BE_NEGATIVE} ({t} v {call})")

    def test_a_list_known_in_the_prove_step_gives_its_smallest_and_largest_items(self):
        decls = "(real a 0 (>= 0) (<= 1))"
        accepted(f"{decls} (list[real] v (map {{1 4 9}} (fn x (sqrt (- x a)))))")
        compile_error(f"{decls} (list[real] v (map {{0 4 9}} (fn x (sqrt (- x a)))))")

    def test_a_list_that_is_not_known_gives_the_range_of_its_item_type(self):
        accepted("(list[(real (>= 1))] ys {1 2}) (list[real] v (map ys (fn x (sqrt x))))")
        compile_error("(list[real] ys {1 2}) (list[real] v (map ys (fn x (sqrt x))))")

    def test_the_first_parameter_of_reduce_has_the_range_of_a(self):
        f = "(fn ((real a) (real x)) (sqrt a))"
        compile_error(f"{POSITIVE} (real v (reduce {{k 1}} 4 {f}))")

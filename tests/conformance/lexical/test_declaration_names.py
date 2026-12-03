"""Conformance tests of the rule declaration-names (docs/spec/lexical.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("declaration-names")
class TestDeclarationNames:
    @pytest.mark.parametrize(
        "src",
        [
            "(real if 1)",
            "(scene s (circle line (r 1)))",
            "(func if ((real a)) a)",
            "(func f ((real if)) if)",
            "(real v (let ((if 2)) if))",
            "(scene s (foreach if 2 (circle_ (r 1))))",
            "(record n (real if 1))",
            "(palette p (if #'red'))",
            "(formula if $'x')",
            "(motif if () (circle_ (r 1)))",
            "(font if (size 12))",
        ],
    )
    def test_no_declaration_of_any_kind_takes_a_keyword(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "word",
        [
            t
            for t in [
                "int", "ratio", "real", "complex", "bool", "string", "color", "font", "point",
                "transform", "func", "list", "shape", "positioned",
                "sequence",
            ]
        ],
    )  # fmt: skip
    def test_no_declaration_takes_a_built_in_type(self, word):
        compile_error(f"(real {word} 1)")

    def test_no_declaration_takes_the_type_of_seeds(self):
        compile_error("(real rand-seed 1)")

    @pytest.mark.parametrize("word", ["pointer", "self"])
    def test_pointer_and_self_are_ordinary_names(self, word):
        # Neither is a keyword, a built-in type or an operator: the pointer is bound with (as N).
        accepted(f"(real {word} 1)")
        accepted(f"(real v (let (({word} 2)) {word}))")

    def test_a_declaration_may_take_the_name_of_a_built_in_function(self):
        m = accepted("(func max ((real a) (real b)) a) (real v (max 1 2))")
        assert m.get("v").value.value == 1

    def test_no_declaration_takes_the_name_of_an_operator(self):
        compile_error("(func + ((real a) (real b)) 7)")

    @pytest.mark.parametrize("constant", ["pi", "tau", "euler"])
    def test_a_declaration_may_take_the_name_of_a_built_in_constant(self, constant):
        m = accepted(f"(real {constant} 3) (real v {constant})")
        assert m.get("v").value.deps == {(m.id(constant), None)}

    def test_a_function_may_take_the_name_of_a_constant(self):
        m = accepted("(func pi ((real a)) a) (real v (pi 2))")
        assert m.get("v").value.value == 2

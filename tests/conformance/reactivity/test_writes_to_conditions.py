"""Conformance tests of the rule writes-to-conditions (docs/spec/reactivity.md).

How the runtime brings a written value into the conditions is checked with the runtime. The
compiler writes the conditions of the declared type of each container into the .mtpc, and accepts
a writer whose written value breaks them."""

from ._shared import accepted, mtpc, obj, pytest, rule


@rule("writes-to-conditions")
class TestWritesToConditions:
    @pytest.mark.parametrize(
        "decl,name,conditions",
        [
            ("(real p 0.5 (>= 0) (<= 1))", "p", [[">=", 0], ["<=", 1]]),
            ("(real p 0.5 (> 0) (< 1))", "p", [[">", 0], ["<", 1]]),
            ("(string w 'a' (one-of 'a' 'b'))", "w", [["one-of", ["a", "b"]]]),
            ("(list[real] xs {1 2} (length 2))", "xs", [["length", 2]]),
        ],
    )
    def test_the_mtpc_holds_the_conditions_of_each_container(self, decl, name, conditions):
        assert obj(mtpc(decl), name)["value"]["type"]["conditions"] == conditions

    # Each written value reads a free variable, so that it is known only while drawing. A known
    # value that breaks the conditions is a compile error (Rule written-values).
    @pytest.mark.parametrize(
        "decl,movement",
        [
            ("(real a 1.4) (real p 0.5 (>= 0) (<= 1))", "(move p (to a) (duration 0))"),
            ("(real a 1) (real p 0.5 (> 0) (< 1))", "(move p (to a) (duration 1))"),
            ("(string a 'c') (string w 'a' (one-of 'a' 'b'))", "(move w (to a) (duration 0))"),
            (
                "(list[real] a {1 2 3}) (list[real] xs {1 2} (length 2))",
                "(move xs (to a) (duration 0))",
            ),
        ],
    )
    def test_a_writer_may_write_a_value_that_breaks_the_conditions(self, decl, movement):
        accepted(f"{decl} (button b {movement})")

    def test_a_movement_of_an_int(self):
        assert (
            obj(mtpc("(int n 0) (button b (move n (to 3) (duration 1)))"), "n")["value"]["type"]
            == "int"
        )

"""Conformance tests of the rule const-value (docs/spec/binding-time.md)."""

from ._shared import accepted, compile_error, mtpc, obj, pytest, rule, value

GAUGE = "(motif gauge (((int (>= 1)) ticks const@10)) (foreach i ticks (circle_ (x i) (r 0.1)))) "


@rule("const-value")
class TestConstValue:
    def test_a_const_variable_holds_its_value(self):
        assert value("(real c const@3) (real v (* 2 c))", "v") == 6

    def test_no_writer_writes_to_a_const_variable(self):
        compile_error("(real c const@3) (slider s c (from 0) (to 5))")

    def test_x_is_known_when_compiling(self):
        accepted("(real k const@2) (real c const@(* 2 k))")
        compile_error("(real k 2) (real c const@k)")

    def test_a_const_attribute(self):
        d = mtpc("(scene s (circle c (r const@2)))")
        assert obj(d, "c")["attrs"]["r"]["free"] == 2
        compile_error("(scene s (circle c (r const@2))) (slider sl c.r (from 0) (to 5))")

    def test_a_const_parameter_lets_a_foreach_count_with_it(self):
        d = mtpc(GAUGE + "(scene s (gauge g (ticks 3)))")
        assert {"g", "s"} <= set(d["names"])
        accepted(GAUGE + "(scene s (gauge g))")

    def test_the_argument_of_a_const_parameter_is_known_when_compiling(self):
        compile_error(GAUGE + "(int k 3 (>= 1) (<= 5)) (scene s (gauge g (ticks k)))")

    def test_a_const_parameter_of_a_function(self):
        src = "(func twice ((real x const@1)) (* 2 x)) "
        assert value(src + "(real v (twice 4))", "v") == 8
        compile_error(src + "(real k 4) (real v (twice k))")

    @pytest.mark.parametrize("src", ["(real c 3 (const))", "((real (const)) c 3)"])
    def test_const_is_not_a_condition(self, src):
        compile_error(src)

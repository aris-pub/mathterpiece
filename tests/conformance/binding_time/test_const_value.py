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

    def test_x_may_read_a_bound_variable_that_is_known(self):
        accepted("(real d const@2) (real b (* 2 d)) (real c const@b)")
        compile_error("(real d 2) (real b (* 2 d)) (real c const@b)")

    def test_x_may_read_the_name_of_a_foreach(self):
        d = mtpc("(scene s (foreach i 2 (circle @'c{i}' (r const@(+ i 1)))))")
        assert [obj(d, f"c{i}")["attrs"]["r"]["free"] for i in range(2)] == [1, 2]
        compile_error("(real a 1) (scene s (foreach x {a 2} (rect_ (x const@x))))")

    def test_x_that_is_not_evaluated_may_read_a_free_variable(self):
        accepted("(real z 1) (string t const@(type-of z)) (bool u const@(is z real))")

    def test_x_may_not_read_a_parameter_that_is_not_const(self):
        source = "(motif m ((real k {0})) (rect_ (x const@k)))"
        accepted(source.format("const@1"))
        compile_error(source.format("1"))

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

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

    @pytest.mark.parametrize(
        "src, expected",
        [
            ("(scene s (circle c (r const@1))) (real v const@c.r)", 1),
            ("(scene s (circle c (r const@1))) (real v const@(+ c.r 1))", 2),
            ("(scene s (circle c (r const@1))) (real v const@s.c.r)", 1),
            ("(scene s (circle c (r const@1))) (real v c.r)", 1),
            ("(scene s (circle c (r const@1))) (string k const@'r') (real v const@(. c k))", 1),
            ("(scene s (circle c (r const@1)) (circle d (like c))) (real v const@d.r)", 1),
            ("(scene s (circle c (r const@1)) (circle d (r const@c.r))) (real v const@d.r)", 1),
            ("(scene s (group g (circle c (r const@1)))) (real v const@g.c.r)", 1),
            ("(scene s (group g (circle c (r const@1)))) (real v const@g[0].r)", 1),
            (
                "(scene s (group g (circle c (r const@1)) (circle_ (r const@2))))"
                " (list[real] v const@g.r)",
                [1, 2],
            ),
            (
                "(scene s (group g (circle_ (r const@1)) (rect_ (width 2) (height 1))))"
                " (list[real|none] v const@g.r)",
                [1, None],
            ),
            ("(scene s (circle c (opacity const@0.5))) (real v const@c.opacity)", 0.5),
            ("(scene s (circle c (r const@2))) (func f ((circle q)) q.r) (real v const@(f c))", 2),
            ("(scene s (circle c (r const@2))) (func f () c.r) (real v const@(f))", 2),
            ("(scene s (foreach i 2 (circle @'c{i}' (r const@(+ i 1))))) (real v const@c1.r)", 2),
            (
                "(formula f 'a+\\\\term{b}{b}' (term b (opacity const@0.5)))"
                " (real v const@f.b.opacity)",
                0.5,
            ),
            (
                "(motif m (((real (>= 0)) k const@1)) (circle c (r k)))"
                " (scene s (m d (k 4))) (real v const@d.k)",
                4,
            ),
            (
                "(motif m (((real (>= 0)) k const@1)) (circle c (r k)))"
                " (scene s (m d (k 4))) (real v const@d.c.r)",
                4,
            ),
            (
                "(motif m (((real (>= 0)) k 1)) (circle c (r k)))"
                " (scene s (m d (k const@4))) (real v const@d.k)",
                4,
            ),
            (
                "(motif m (((real (>= 0)) k const@1)) (circle c (r k)))"
                " (scene s (m d)) (real v const@d.k)",
                1,
            ),
            (
                "(motif m (((real (>= 0)) k 1)) (circle c (r k)))"
                " (scene s (m d (k const@4)) (m e)) (real v const@d.c.r)",
                4,
            ),
            (
                "(motif m (((real (>= 0)) k const@1)) (as self) (circle c (r const@self.k)))"
                " (scene s (m d (k 4))) (real v const@d.c.r)",
                4,
            ),
        ],
    )
    def test_x_may_read_a_const_attribute(self, src, expected):
        assert value(src, "v") == expected

    @pytest.mark.parametrize("r, expected", [("(* 2 k)", 4), ("k", 2), ("pi", 3.141592653589793)])
    def test_x_may_read_an_attribute_that_reads_only_const_containers(self, r, expected):
        src = f"((real (>= 0)) k const@2) (scene s (circle c (r {r}))) (real v const@c.r)"
        assert value(src, "v") == expected

    def test_a_const_attribute_is_read_in_the_body_of_a_motif(self):
        d = mtpc(
            "(motif m (((real (>= 0)) k const@1)) (circle c (r const@k))"
            " (rect w (width const@c.r) (height 1))) (scene s (m d (k 4)))"
        )
        assert obj(d, "d.w")["attrs"]["width"]["free"] == 4

    def test_a_const_attribute_counts_as_known_wherever_that_is_needed(self):
        s = "(scene s (circle c (r const@2)) (circle d (r 1))"
        accepted(s + ") (animation a () (move d.r (to 3) (duration c.r)))")
        accepted(s + " (foreach i (floor c.r) (rect_ (x i) (width 1) (height 1))))")
        accepted(s + ") (func f ((real x const@1)) x) (real v (f c.r))")

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle c (r 1))) (real v const@c.r)",
            "(scene s (circle c)) (real v const@c.r)",
            "(scene s (circle c (r (+ 1 2)))) (real v const@c.r)",
            "(real k const@2) (scene s (circle c (r free@(* 2 k)))) (real v const@c.r)",
            "((real (>= 0)) k 1) (scene s (circle c (r k))) (real v const@c.r)",
            "(scene s (circle c (r const@1)) (circle d (r 2))) (real v const@(+ c.r d.r))",
            "(scene s (group g (circle c (r 1)))) (real v const@g[0].r)",
            "(scene s (group g (circle c (r const@1)) (circle d (r 1)))) (list[real] v const@g.r)",
            "(scene s (foreach i 2 (circle @'c{i}' (r 1)))) (real v const@c1.r)",
            "(scene s (circle c (r 1))) (func f ((circle q)) q.r) (real v const@(f c))",
            "(motif m (((real (>= 0)) k 1)) (circle c (r k))) (scene s (m d)) (real v const@d.k)",
            "(motif m (((real (>= 0)) k 1)) (circle c (r k))) (scene s (m d)) (real v const@d.c.r)",
            "(motif m (((real (>= 0)) k 1)) (circle c (r k)) (rect_ (width const@c.r))) "
            "(scene s (m d (k const@2)))",
        ],
    )
    def test_x_may_not_read_a_free_or_bound_attribute(self, src):
        compile_error(src)

"""Conformance tests of the rule const-value (docs/spec/binding-time.md)."""

from mathterpiece.errors import CompileError

from ..support import in_folder
from ._shared import accepted, compile_error, mtpc, obj, pytest, rule, same_meaning, value

GAUGE = "(motif gauge (((int (>= 1)) ticks const@10)) (foreach i ticks (circle_ (x i) (r 0.1)))) "


@rule("const-value")
class TestConstValue:
    def test_a_const_variable_holds_its_value(self):
        assert value("(real c const@3) (real v (* 2 c))", "v") == 6

    def test_no_writer_writes_to_a_const_variable(self):
        compile_error("(real c const@3) (slider s c (from 0) (to 5))")

    def test_x_may_read_any_variable(self):
        assert value("(real k const@2) (real c const@(* 2 k))", "c") == 4
        assert started("(real k 2) (real c const@k)", "c")
        assert value("(real d const@2) (real b (* 2 d)) (real c const@b)", "c") == 4
        assert started("(real d 2) (real b (* 2 d)) (real c const@b)", "c")
        assert value("(real a (* 2 pi)) (real v const@a)", "v") == 6.283185307179586

    def test_x_may_call_a_random_function(self):
        src = "(import rand rand shuffled) (rand-seed sd 1) "
        assert started(src + "(real v const@(rand 0 1))", "v")
        assert started(src + "(list[int] v const@(shuffled (range 0 4)))", "v")

    def test_x_may_read_the_name_of_a_foreach(self):
        d = mtpc("(scene s (foreach i 2 (circle @'c{i}' (r const@(+ i 1)))))")
        assert [obj(d, f"c{i}")["attrs"]["r"]["free"] for i in range(2)] == [1, 2]
        d = mtpc("(real a 1) (scene s (foreach i 2 (rect @'w{i}' (x const@(+ a i)))))")
        slots = [obj(d, f"w{i}")["attrs"]["x"] for i in range(2)]
        assert all("start" in x and is_const(x) for x in slots)
        accepted("(real a 1) (scene s (foreach x {a 2} (rect_ (x const@x))))")

    def test_x_that_is_not_evaluated_may_read_a_free_variable(self):
        accepted("(real z 1) (string t const@(type-of z)) (bool u const@(is z real))")

    @pytest.mark.parametrize("default", ["const@1", "1"])
    def test_x_may_read_any_parameter(self, default):
        d = mtpc(f"(motif m ((real k {default})) (rect w (x const@k))) (scene s (m d (k 4)))")
        assert is_const(obj(d, "d.w")["attrs"]["x"])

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
            "(scene s (circle c (r 1) (x 3))) (real v const@c.x)",
        ],
    )
    def test_x_may_read_a_free_or_bound_attribute(self, src):
        assert started(src, "v")
        if "list[real]" not in src:
            compile_error(src + " (button b (move v (to 2) (duration 0)))")

    def test_a_const_attribute_that_is_not_known(self):
        src = "((real (>= 0)) k 2) (scene s (circle c (r const@k) (pos (const [k 2]))))"
        a = obj(mtpc(src), "c")["attrs"]
        assert all("start" in a[n] and is_const(a[n]) for n in ("r", "x"))
        assert a["y"]["free"] == 2 and is_const(a["y"])
        compile_error(src + " (button b (move c.r (to 2) (duration 0)))")
        compile_error(src + " (button b (move c.x (to 2) (duration 0)))")

    @pytest.mark.parametrize("attr", ["shift-x", "rotate", "scale-x"])
    @pytest.mark.parametrize("shape", ["(circle c (r 1) {0})", "(group c {0} (circle d (r 1)))"])
    def test_a_const_frame_attribute_that_is_not_known(self, attr, shape):
        d = mtpc(f"(real k 2) (scene s {shape.format(f'({attr} const@k)')})")
        a = obj(d, "c")["attrs"]
        assert "start" in a[attr] and is_const(a[attr])
        assert "bound" in a["translate" if attr == "shift-x" else "transform"]

    @pytest.mark.parametrize("attr", ["shift-x", "rotate", "scale-x"])
    def test_a_const_frame_attribute_of_a_canvas_beside_a_bound_one(self, attr):
        # The runtime draws a canvas with one transform. The const part is computed once, so
        # the transform reads it and not k.
        bound = "(shift-y t)" if attr != "shift-y" else "(rotate t)"
        d = mtpc(f"(real k 2) (real t 0) (scene s) (canvas v s ({attr} const@k) {bound})")
        a = obj(d, "v")["attrs"]
        assert "start" in a[attr] and is_const(a[attr])
        k = next(i for i, o in enumerate(d["objects"]) if o.get("name") == "k")
        assert [k, None] not in a["transform"]["deps"]

    def test_a_const_attribute_of_a_record_that_is_not_known(self):
        src = "(real k 2) (record r (real a const@k)) (real v (+ r.a 1))"
        assert started(src, "r.a")
        assert "bound" in obj(mtpc(src), "v")["value"]

    def test_a_const_variable_of_a_motif_that_is_not_known(self):
        src = "(motif m (((real (>= 0)) q 2)) (real w const@q) (circle c (r w)))"
        src += " (scene s (m d (q 3)))"
        w = obj(mtpc(src), "d")["attrs"]["w"]
        assert "start" in w and is_const(w)
        compile_error(src + " (button b (move d.w (to 2) (duration 0)))")

    def test_a_const_attribute_that_holds_an_argument(self):
        src = "((real (>= 0)) k 1) (motif m (((real (>= 0)) q 2)) (circle c (r q)))"
        src += " (scene s (m d (q const@k)))"
        a = obj(mtpc(src), "d")["attrs"]["q"]
        assert "start" in a and is_const(a)
        compile_error(src + " (button b (move d.q (to 2) (duration 0)))")

    def test_a_const_number_of_a_modular_type_is_brought_into_its_interval(self):
        start = obj(mtpc("(real a 400) (angle v const@a)"), "v")["value"]["start"]
        assert start[0] == "wrap"

    def test_a_const_value_that_may_break_the_conditions_is_checked(self):
        start = obj(mtpc("(real a 4) (type u (real (<= 1))) (u|none v const@a)"), "v")["value"]
        assert start["start"][0] == "check"

    def test_the_length_of_a_const_list_is_known(self):
        src = "(real k 1) (list[real] o const@{k 2 3})"
        accepted(src + " (scene s (foreach x o (circle_ (x x) (r 1)))) (real v o[2])")

    @pytest.mark.parametrize(
        "src",
        [
            "(int k 3 (>= 1) (<= 5)) (int c const@k) " + GAUGE + "(scene s (gauge g (ticks c)))",
            "(int k 3 (>= 1)) " + GAUGE + "(scene s (gauge g (ticks (const k))))",
            "(real k 4) (real c const@k) (func f ((real x const@1)) x) (real v (f c))",
            "(real k 4) (func f ((real x const@k)) x)",
            "(scene s (circle c (r 1))) (func f ((real x const@c.r)) x)",
            "(import rand rand) (rand-seed sd 1) (func f ((real x const@(rand 0 1))) x)",
            "(import rand rand) (rand-seed sd 1) (motif m ((real x const@(rand 0 1))) (rect_))",
        ],
    )
    def test_the_arguments_of_a_const_parameter_and_its_default_are_known(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(motif m (((int (>= 1)) k const@1)) (foreach i k (circle_ (r 1))))"
            " (scene s (m d (k free@2)))",
            "(motif m (((int (>= 1)) k const@1)) (circle c (x k) (r 1)))"
            " (scene s (m d (k free@(+ 1 1))))",
            "(variant v (((real (>= 0)) k const@1)) (circle (r k))) (scene s (v d (k free@2)))",
        ],
    )
    def test_a_free_argument_of_a_const_parameter_is_an_error(self, src):
        compile_error(src)
        accepted(src.replace("free@", "const@"))
        accepted(src.replace("free@", ""))

    def test_a_free_argument_of_a_parameter_that_is_not_const(self):
        accepted("(motif m ((real k 1)) (circle c (r (abs k)))) (scene s (m d (k free@2)))")

    def test_a_condition_may_come_before_the_value(self):
        assert value("(real v (>= 0) const@1)", "v") == 1
        accepted("(real v (>= 0) free@1)")
        assert value("(real v (one-of 1 2) const@1)", "v") == 1

    def test_an_imported_variable_whose_x_is_not_known(self, tmp_path):
        lib = "(import rand rand) (rand-seed sd 1) (real v const@(rand 0 1))"
        m = in_folder(tmp_path, {"lib.mtp": lib}, "(import lib v) (real w v)")
        assert m.get("w").value.bound

    def test_a_const_position(self):
        same_meaning(
            "(scene s (circle c (pos (const [1 2])) (r 1)))",
            "(scene s (circle c (x const@1) (y const@2) (r 1)))",
        )
        same_meaning(
            "(point p [1 2]) (scene s (circle c (pos (const p)) (r 1)))",
            "(point p [1 2]) (scene s (circle c (x (const (. p 0))) (y (const (. p 1))) (r 1)))",
        )

    @pytest.mark.parametrize("at", ["free", "const"])
    @pytest.mark.parametrize(
        "src",
        [
            "(real v (+ 1 {0}@2))",
            "(list[real] v {{{0}@1 2}})",
            "(real v (if true {0}@1 2))",
            "(point v [{0}@1 2])",
            "(real v (const ({0} 1)))",
            "(real v (free ({0} 1)))",
            "(real v 1 {0}@2)",
            "(real k 0 (>= {0}@-1))",
            "(type t (real (>= {0}@1)))",
            "(func f ((real x)) {0}@x)",
            "(func f ((real x 1 {0}@2)) x)",
            "(func f ((real x)) x) (real v (f {0}@1))",
            "(real v (let ((k {0}@1)) k))",
            "(string s f'{{{0}@1}}')",
            "(scene s (circle c (r (+ 1 {0}@2))))",
            "(scene s (foreach i {0}@2 (circle_ (r 1))))",
            "(scene s (text t {0}@'a'))",
            "(formula f {0}@'a')",
        ],
    )
    def test_anywhere_else_is_an_error(self, src, at):
        with pytest.raises(CompileError) as error:
            accepted(src.format(at))
        assert error.value.rules == ("const-value",)


def started(src: str, name: str) -> bool:
    """Whether the .mtpc holds a starting value for a variable, and a (const) in its type."""
    v = obj(mtpc(src), name)["value"]
    return "start" in v and is_const(v)


def is_const(slot: dict) -> bool:
    t = slot["type"]
    return isinstance(t, dict) and ["const"] in t.get("constraints", [])

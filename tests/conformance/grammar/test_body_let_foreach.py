"""Conformance tests of the rule body-let-foreach (docs/spec/grammar.md)."""

from ._shared import (
    REJECTION,
    accepted,
    compile_error,
    in_folder,
    mtpc,
    pytest,
    rejected,
    rule,
    same_meaning,
    value,
)


@rule("body-let-foreach")
class TestBodyLetForeach:
    def test_a_foreach_at_the_top_level(self):
        d = mtpc("(foreach i 3 (real @'k-{i}' i))")
        assert {"k-0", "k-1", "k-2"} <= set(d["names"])

    def test_a_let_at_the_top_level(self):
        accepted("(let ((k 2)) (real a k))")

    def test_a_let_at_the_top_level_holds_a_scene(self):
        accepted("(let ((k 2)) (scene s (circle c (r k))))")

    def test_a_scene_in_a_let_reads_its_names(self):
        m = accepted("(let ((k 2)) (scene s (background #'white') (circle c (r k))))")
        assert m.get("c").attrs["r"].value == 2

    def test_a_foreach_holds_no_scene(self):
        compile_error("(foreach i {2} (scene @'s{i}' (circle c (r i))))")

    def test_a_motif_in_a_let_keeps_its_values_where_it_is_used(self):
        m = accepted(
            "(let ((k 2)) (motif m ((real w k (>= 0))) (circle c (r (+ k w)))))"
            " (real k const@5) (scene s (m a))"
        )
        assert m.get("a.c").attrs["r"].value == 4

    def test_a_foreach_holds_no_motif(self):
        compile_error("(foreach i 2 (motif @'m{i}' () (circle c (r (+ i 1))))) (scene s (m1 a))")

    def test_a_function_in_a_let_keeps_its_values_where_it_is_called(self):
        src = "(let ((k 2)) (func f ((real x)) (* k x))) (real k const@5) (real v (f 1))"
        assert value(src, "v") == 2

    def test_a_function_in_a_let_called_on_a_free_variable(self):
        m = accepted(
            "(let ((k 2)) (func f ((real x k)) (* k x)))"
            " (func probe (((real (>= 0) (<= 6)) y)) y)"
            " (real x 1 (>= 0) (<= 3)) (real v (probe (f x))) (real w (f))"
        )
        assert m.get("w").value.value == 4

    def test_a_foreach_holds_no_function(self):
        compile_error("(foreach i 3 (func @'f{i}' ((real x)) (* i x))) (real v (f2 3))")
        compile_error("(foreach i 3 (let ((k i)) (func @'f{i}' ((real x)) (* k x))))")

    def test_an_animation_in_a_let_reads_its_names(self):
        src = "(real a 0) (let ((k 2)) (animation an () (move a (to k) (duration k))))"
        assert value(src + " (real v (let ((m (an))) m.duration))", "v") == 2

    def test_an_animation_in_a_foreach_reads_its_names(self):
        src = "(real a 0) (foreach i {1 2} (animation @'an{i}' () (move a (to i) (duration i))))"
        assert value(src + " (real v (let ((m (an2))) m.duration))", "v") == 2

    def test_a_movement_in_a_let_reads_its_names(self):
        accepted("(real a 0) (let ((k 2)) (movement t a (to k) (duration k)))")

    def test_a_movement_in_a_foreach_reads_its_names(self):
        src = "(real a 0) (foreach i 2 (movement @'t{i}' a (to i) (duration (+ i 1))))"
        assert value(src + " (real v t1.duration)", "v") == 2

    def test_an_animation_in_a_let_keeps_its_values_where_it_is_used(self):
        m = accepted(
            "(real a 0) (let ((k 2)) (animation go ((nonneg d k)) (move a (to k) (duration d))))"
            " (real k const@5) (real v (let ((m (go))) m.duration))"
        )
        assert m.get("v").value.value == 2

    def test_an_animation_in_a_foreach_keeps_its_values_where_it_is_used(self):
        m = accepted(
            "(real a 0) (foreach i {1 2} (animation @'go{i}' () (move a (to i) (duration i))))"
            " (real v (let ((m (go2))) m.duration))"
        )
        assert m.get("v").value.value == 2

    def test_a_type_in_a_foreach_reads_its_names(self):
        accepted("(foreach i 2 (type @'t{i}' real (>= 0))) (t1 v 1)")

    LOW = "(foreach i 3 (type @'t{i}' real (>= i))) "
    PAIRS = "(foreach i 2 (foreach j 2 (type @'t{i}{j}' (real (>= i)) (<= (+ i j))))) "
    WORDS = "(foreach w {'a' 'b'} (type @'t{w}' string (one-of w 'x'))) "
    LISTS = "(foreach i 3 (type @'t{i}' list[(real (>= i))] (length i))) "
    DOUBLED = "(foreach i 3 (let ((j (* 2 i))) (type @'t{i}' real (>= j)))) "

    @pytest.mark.parametrize(
        "src",
        [
            LOW,
            LOW + "(t0 v 0) (t1 w 1) (t2 x 2)",
            LOW + "(func f ((t1 a)) a) (t2 v 3) (real w (f v))",
            LOW + "(motif m ((t2 r 3)) (circle_ (r r))) (scene s (m a))",
            LOW + "(foreach j 2 (t1 @'v{j}' 1))",
            PAIRS + "(t11 v 2)",
            WORDS + "(ta v 'a') (tb w 'b')",
            LISTS + "(t2 v {2 3})",
            DOUBLED + "(t2 v 4)",
        ],
    )
    def test_each_copy_of_a_type_has_the_conditions_of_its_copy(self, src):
        accepted(src)

    def test_a_type_of_a_copy_holds_its_default_value(self):
        assert value(self.LOW + "(t2 v)", "v") == 2

    @pytest.mark.parametrize(
        "src",
        [
            LOW + "(t2 v 1)",
            LOW + "(func f ((t2 a)) a) (t1 v 3) (real w (f v))",
            PAIRS + "(t10 v 2)",
            WORDS + "(ta v 'b')",
            LISTS + "(t2 v {2 1})",
            LISTS + "(t2 v {2})",
            DOUBLED + "(t2 v 3)",
            "(real k 1) (foreach i 3 (type @'t{i}' real (>= (* i k))))",
        ],
    )
    @rule("constraints", "constraint-proof")
    def test_a_value_that_breaks_the_conditions_of_its_copy(self, src):
        compile_error(src)

    def test_an_interface_in_a_foreach_reads_its_names(self):
        accepted("(foreach i 2 (interface @'has-r{i}' (real r))) (func f ((has-r1 s)) s.r)")

    def test_a_variant_in_a_let_keeps_its_values_where_it_is_used(self):
        m = accepted(
            "(let ((k 2)) (variant big ((real w k (>= 0))) (circle_ (r (+ k w)))))"
            " (real k const@5) (scene s (big b))"
        )
        assert m.get("b").attrs["r"].value == 4

    def test_a_variant_in_a_foreach_reads_its_names(self):
        m = accepted("(foreach i 2 (variant @'v{i}' () (circle_ (r (+ i 1))))) (scene s (v1 b))")
        assert m.get("b").attrs["r"].value == 2

    def test_a_colormap_in_a_let_reads_its_names(self):
        m = accepted(
            "(let ((c #'red') (k 2)) (colormap cm {c #'blue'} (positions {0 k})))"
            " (color v (cm 0)) (color w (cm 2))"
        )
        assert m.get("v").value.value != m.get("w").value.value

    def test_a_colormap_in_a_foreach_reads_its_names(self):
        accepted("(foreach i 2 (colormap @'cm{i}' {#'red' #'blue'} (positions {0 (+ i 1)})))")

    def test_a_let_in_a_foreach_at_the_top_level(self):
        d = mtpc("(foreach i 3 (let ((k (* 2 i))) (real @'v-{i}' k)))")
        assert {"v-0", "v-1", "v-2"} <= set(d["names"])

    def test_a_let_at_the_top_level_of_a_file_to_import(self, tmp_path):
        lib = {"lib.mtp": "(let ((k 2)) (real v const@k))\n"}
        in_folder(tmp_path, lib, "(import lib)\n(real w lib.v)\n")

    def test_a_foreach_at_the_top_level_of_a_file_to_import(self, tmp_path):
        lib = {"lib.mtp": "(foreach i 3 (real @'v{i}' const@i))\n"}
        in_folder(tmp_path, lib, "(import lib)\n(real w lib.v2)\n")

    def test_a_let_in_a_foreach_in_a_file_to_import(self, tmp_path):
        lib = {"lib.mtp": "(foreach i 3 (let ((k (* 2 i))) (real @'v{i}' const@k)))\n"}
        in_folder(tmp_path, lib, "(import lib)\n(real w lib.v2)\n")

    @pytest.mark.parametrize(
        "text",
        [
            "(let ((k 2)) (real v k))",
            "(foreach i 3 (real @'v{i}' i))",
            "(foreach i 3 (let ((k i)) (real @'v{i}' k)))",
        ],
    )
    def test_a_file_to_import_holds_in_a_let_or_foreach_only_what_it_may(self, tmp_path, text):
        with pytest.raises(REJECTION):
            in_folder(tmp_path, {"lib.mtp": text + "\n"}, "(import lib)\n")

    def test_a_file_to_import_holds_no_scene_in_a_let(self, tmp_path):
        lib = {"lib.mtp": "(let ((k 2)) (scene s (circle c (r 1))))\n"}
        with pytest.raises(REJECTION):
            in_folder(tmp_path, lib, "(import lib)\n")

    def test_a_let_in_the_scene(self):
        accepted("(scene s (let ((k 2)) (circle c (r k))))")

    def test_a_let_in_an_animation(self):
        accepted("(real k 0) (animation a () (let ((t 1)) (move k (to 1) (duration t))))")

    def test_a_let_in_a_record(self):
        accepted("(record n (let ((t 1)) (real k t)))")

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle c (let ((k 2)) (r k))))",
            "(scene s (circle c (foreach i 1 (r 2))))",
        ],
    )
    def test_never_among_the_arguments_of_a_form(self, src):
        compile_error(src)

    def test_a_let_as_the_source_of_a_listener_is_an_expression(self):
        src = "(real k 0) (scene s (circle c (r 1)) (circle d (r 1)))"
        d = mtpc(src + " (canvas v s (on-click (let ((q d)) q) (move k (to 1))))")
        (listener,) = [o for o in d["objects"] if o["kind"] == "on-click"]
        assert d["objects"][listener["source"]]["name"] == "d"

    def test_never_in_the_body_of_a_function(self):
        rejected("(func f ((real x)) (let ((k 2)) (real a k)))")

    @pytest.mark.parametrize(
        "src",
        [
            "(func f () (foreach i 2 i)) (real v (f))",
            "(func f () (let ((k 1)) (foreach i 2 k)))",
            "(real v (foreach i 2 i))",
            "(real v (+ 1 (let ((k 1)) (foreach i 2 k))))",
            "(real v (let ((k 1)) (foreach i 2 k)))",
            "(list[int] v {(foreach i 2 i)})",
            "(real v (+ 1 (foreach i 2 i)))",
            "(scene s (circle c (r (foreach i 2 i))))",
            "(real k 0) (button b (move k (to (foreach i 2 i)) (duration 1)))",
            "(readout r (foreach i 2 'a'))",
            "(readout r (foreach i 1 'a'))",
            "(readout r (foreach i 2))",
            "(real k 1) (formula f $'x')"
            " (display d (foreach i 1 (on-live (move k (to i) (duration 1)))) f)",
            "(real k 1) (readout r (foreach i 1 (on-live (move k (to i) (duration 1)))) 'a')",
            "(readout r 'a' (foreach i 1 'b'))",
        ],
    )
    def test_a_foreach_where_an_expression_is_expected_is_an_error(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(real k 0) (animation a () (in-order (foreach i 2 (move k (to i) (duration 1)))))",
            "(real k 0) (button b (in-order (foreach i 2 (move k (to i) (duration 1)))))",
            "(scene s (circle c (r 1)) (circle d (r 1))) (canvas v (foreach x {c d} x))",
            "(scene s (circle c (r 1))) (canvas v s (let ((k 2)) (foreach x {c} x)))",
            "(real k 1) (slider sl k (from 0) (to 1) (foreach i {0} (>= k i)))",
            "(real k 1) (button b (move k (to 2) (duration 1)) (foreach i {0} (>= k i)))",
            "(scene s (circle c (r 1)))"
            " (canvas v s (on-click c (move c.r (to 2) (duration 0)) (foreach i {0} (>= c.r i))))",
            "(real k 1 (foreach i {0} (>= i)))",
            "(type t real (foreach i {0} (>= i))) (t k 1)",
            "(real k 1) (readout r 'a' (foreach i 1 (on-live (move k (to i) (duration 1)))))",
        ],
    )
    def test_a_foreach_in_a_body_that_holds_expressions(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(int n N (foreach k 3 (>= k)))",
            "(int n N (let ((k 2)) (>= k)))",
            "(int n N (foreach k 2 (foreach j 2 (>= (+ k j)))))",
            "(int n N (foreach k 2 (let ((j k)) (>= (+ k j)))))",
            "(type t real (foreach k {0 2} (>= k))) (t n N)",
            "((real (foreach k {0 2} (>= k))) n N)",
            "(func f (((real (foreach k {0 2} (>= k))) x)) x) (real v (f N))",
            "(record p (real x N (>= N))) (interface i (real x (foreach k {0 2} (>= k))))"
            " (func f ((i q)) q.x) (real v (f p))",
        ],
    )
    def test_the_conditions_in_a_foreach_or_a_let_count(self, src):
        accepted(src.replace("N", "2"))
        compile_error(src.replace("N", "1"))

    def test_the_type_of_a_variable_holds_the_conditions_in_a_foreach(self):
        d = mtpc("(int n 2 (foreach k {2} (>= k)) (let ((m 5)) (<= m)))")
        assert d["objects"][0]["value"]["type"]["conditions"] == [[">=", 2], ["<=", 5]]

    @pytest.mark.parametrize(
        "body", ["(foreach i {0 2} (>= k i))", "(foreach i {0 2} (let ((j i)) (>= k j)))"]
    )
    def test_the_guards_in_a_foreach_count(self, body):
        d = mtpc(f"(real k 1) (slider sl k (from 0) (to 1) {body})")
        (slider,) = [o for o in d["objects"] if o["kind"] == "slider"]
        assert [c["limit"][2] for c in slider["guards"]] == [0, 2]
        assert all(c["container"] == [0, None] and c["op"] == ">=" for c in slider["guards"])

    def test_a_guard_in_a_foreach_over_shapes(self):
        d = mtpc(
            "(scene s (circle a (r 1)) (circle b (r 1))) (button go (at-once (jump a.r 2)"
            " (jump b.r 2)) (foreach c {a b} (<= c.r 5)))"
        )
        (button,) = [o for o in d["objects"] if o["kind"] == "button"]
        assert [c["container"] for c in button["guards"]] == [
            [d["names"]["a"], "r"],
            [d["names"]["b"], "r"],
        ]

    def test_a_count_of_guards_that_reads_a_name_of_an_outer_foreach(self):
        d = mtpc(
            "(real k 0) (foreach i 3 (button @'b-{i}' (move k (to 1)) (foreach j i (<= k j))))"
        )
        limits = {
            o["name"]: [c["limit"][2] for c in o["guards"]]
            for o in d["objects"]
            if o["kind"] == "button"
        }
        assert limits == {"b-0": [], "b-1": [0], "b-2": [0, 1]}

    def test_a_count_of_options_that_reads_a_name_of_an_outer_foreach(self):
        d = mtpc("(int k 0) (foreach i (range 1 4) (select @'s-{i}' k (foreach j i (opt j))))")
        values = {
            o["name"]: [x["value"]["free"] for x in o["options"]]
            for o in d["objects"]
            if o["kind"] == "select"
        }
        assert values == {"s-1": [0], "s-2": [0, 1], "s-3": [0, 1, 2]}

    def test_a_guard_in_a_foreach_that_limits_nothing_is_an_error(self):
        compile_error("(real k 1) (real j 1) (slider sl k (from 0) (to 1) (foreach i 2 (>= j i)))")

    def test_an_exists_when_names_a_shape_declared_before_it(self):
        compile_error("(scene s (group g (exists-when c true) (circle|none c (r 1))))")


@rule("body-let-foreach")
class TestLetAndForeachInOtherBodies:
    def test_in_a_palette(self):
        same_meaning("(palette p (let ((k #'red')) (a k)))", "(palette p (a #'red'))")
        same_meaning(
            "(palette p (foreach n {'a' 'b'} (@'c-{n}' #'red'))) (color c p.c-b)",
            "(palette p (c-a #'red') (c-b #'red')) (color c p.c-b)",
        )

    def test_in_a_record(self):
        same_meaning(
            "(record r (let ((k 2)) (real a k) (real b (* 2 k)))) (real v r.b)",
            "(record r (real a 2) (real b 4)) (real v r.b)",
        )
        same_meaning(
            "(record r (foreach n 3 (real @'x-{n}' n))) (real v r.x-2)",
            "(record r (real x-0 0) (real x-1 1) (real x-2 2)) (real v r.x-2)",
        )

    def test_in_an_interface(self):
        src = "(interface i (foreach n {'a' 'b'} (real @'c-{n}')))"
        src += " (record r (real c-a 1) (real c-b 2)) (func[real] f ((i o)) (+ o.c-a o.c-b))"
        accepted(src + " (real v (f r))")
        compile_error(src.replace("(real c-b 2)", "") + " (real v (f r))")

    def test_in_the_defaults_of_a_group(self):
        m = accepted(
            "(scene s (group g (defaults (let ((k 2)) (stroke-width k) (opacity (/ k 4))))"
            " (circle c)))"
        )
        assert m.get("c").attrs["stroke-width"].value == 2
        assert m.get("c").attrs["opacity"].value == 0.5

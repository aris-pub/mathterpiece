"""Conformance tests of the rule names-from-values (docs/spec/core.md)."""

from ._shared import (
    accepted,
    compile_error,
    mtpc,
    obj,
    pytest,
    rejected,
    rule,
    same_meaning,
    value,
)

# The example of the rule: each circle has half the radius of the one before it.
HALVES = (
    "(scene s (circle d-0 (pos [0 0]) (r 1))"
    " (foreach k (range {start} 5) (let ((prev @'d-{{(- k 1)}}'))"
    " (circle @'d-{{k}}' (pos [k 0]) (r (/ prev.r 2))))))"
)


@rule("names-from-values")
class TestNamesFromValues:
    def test_a_name_built_from_the_variable_of_a_foreach(self):
        d = mtpc(
            "(scene s (foreach k 3 (circle @'d-{k}' (pos [k 0])"
            " (r (if (= k 0) 1 (/ @'d-{(- k 1)}'.r 2))))))"
        )
        assert set(d["names"]) >= {"d-0", "d-1", "d-2"}

    def test_a_name_that_names_no_declaration_before_it_is_an_error(self):
        rejected("(scene s (foreach k 2 (circle @'d-{k}' (r @'d-{(+ k 1)}'.r))))")

    def test_a_let_may_bind_a_name_built_from_values(self):
        inline = (
            "(scene s (circle d-0 (pos [0 0]) (r 1)) (foreach k (range 1 5)"
            " (circle @'d-{k}' (pos [k 0]) (r (/ @'d-{(- k 1)}'.r 2)))))"
        )
        same_meaning(HALVES.format(start=1), inline)

    @pytest.mark.parametrize(
        "read",
        [
            "@'d-{(- k 1)}'.r",
            "(let ((j (- k 1))) @'d-{j}'.r)",
            "(let ((j (- k 1)) (i j)) @'d-{i}'.r)",
        ],
    )
    def test_each_copy_reads_the_copy_that_it_names(self, read):
        d = mtpc(f"(scene s (foreach k 3 (circle @'d-{{k}}' (r (if (= k 0) 1 {read})))))")
        for k in (1, 2):
            r = d["objects"][d["names"][f"d-{k}"]]["attrs"]["r"]
            assert f"""{d["names"][f"d-{k - 1}"]}, 'r']""" in str(r["bound"])
            assert "'real', None]" not in str(r["bound"])

    def test_the_name_names_an_object_for_every_value_of_the_string(self):
        compile_error(HALVES.format(start=0))

    def test_a_name_that_names_nothing_is_an_error_of_the_prove_step(self):
        compile_error(
            "(scene s (circle d-0 (r 1))"
            " (foreach k (range 0 3) (circle @'e-{k}' (r (/ @'d-{(- k 1)}'.r 2)))))"
        )

    def test_the_type_of_the_object_is_checked(self):
        compile_error(
            "(scene s (rect d-0 (width 1) (height 1))"
            " (foreach k (range 1 2) (circle @'e-{k}' (r @'d-{(- k 1)}'.r))))"
        )

    def test_the_branch_of_an_if_narrows_the_values_of_the_string(self):
        accepted(
            "(int n 24 (>= 1) (<= 60)) (scene s (foreach k n (circle @'dot-{k}' (r 0.1)"
            " (pos (if (= k 0) [3 0] (* 0.9 @'dot-{(- k 1)}'.pos))))))"
        )

    def test_a_name_of_a_later_copy_is_not_declared_before(self):
        compile_error(
            "(scene s (foreach k 3 (circle @'d-{k}' (r 1)"
            " (pos (if (= k 2) [0 0] @'d-{(+ k 1)}'.pos)))))"
        )

    def test_the_name_of_an_object_names_it(self):
        same_meaning(
            "(scene s (circle c (r 1)) (circle d (r (. (name c.name) 'r'))))",
            "(scene s (circle c (r 1)) (circle d (r c.r)))",
        )

    def test_a_let_outside_an_if_keeps_the_range_of_its_value(self):
        source = (
            "(scene s (foreach k 3 (circle @'d-{{k}}' (r (if (= k 0) 1 {0}))))"
            " (circle e (r d-2.r)))"
        )
        accepted(source.format("(let ((j (- k 1))) @'d-{j}'.r)"))
        compile_error(
            "(scene s (foreach k 3 (let ((j (- k 1)))"
            " (circle @'d-{k}' (r (if (= k 0) 1 @'d-{j}'.r))))))"
        )

    def test_the_type_is_checked_through_a_let_and_for_every_value(self):
        compile_error(
            "(scene s (rect d-0 (width 1) (height 1)) (foreach k (range 1 2)"
            " (let ((p @'d-{(- k 1)}')) (circle @'e-{k}' (r p.r)))))"
        )
        mixed = (
            "(scene s (rect d-0 (width 1) (height 1)) (circle d-1 (r 1))"
            " (foreach k 2 (circle @'e-{{k}}' {0})))"
        )
        accepted(mixed.format("(r 1) (pos @'d-{k}'.pos)"))
        compile_error(mixed.format("(r @'d-{k}'.r)"))

    def test_a_declaration_does_not_come_before_its_own_arguments(self):
        compile_error("(scene s (foreach k 2 (circle @'a-{k}' (r @'a-{k}'.r))))")

    def test_a_declaration_later_in_the_body_does_not_come_before(self):
        accepted("(scene s (foreach k 2 (circle @'a-{k}' (r 1)) (circle @'e-{k}' (r @'a-{k}'.r))))")
        compile_error(
            "(scene s (foreach k 2 (circle @'e-{k}' (r @'a-{k}'.r)) (circle @'a-{k}' (r 1))))"
        )

    def test_a_name_written_out_names_a_copy_declared_before(self):
        dots = "(scene s (foreach k 3 (circle @'d-{k}' (r 1)))"
        accepted(dots + " (circle e (r d-2.r)))")
        compile_error(dots + " (circle e (r d-3.r)))")
        compile_error(dots + " (rect e (width d-2.width)))")

    def test_the_source_of_a_listener_is_declared_before(self):
        source = (
            "(scene s (foreach k 2 (circle @'c-{{k}}' (r 1))))"
            " (canvas v s (foreach k {0} (on-click @'c-{{k}}' (move c-0.r (to 2) (duration 1)))))"
        )
        accepted(source.format(2))
        compile_error(source.format(3))

    def test_the_body_of_a_motif_names_a_declaration_outside_it(self):
        d = mtpc(
            "(foreach k 2 (real @'z-{k}' 1 (>= 0)))"
            " (motif m () (foreach k 2 (circle @'d-{k}' (r @'z-{k}')))) (scene s (m a))"
        )
        for k in range(2):
            circle = d["objects"][d["names"][f"a.d-{k}"]]
            assert circle["attrs"]["r"]["bound"][2] == d["names"][f"z-{k}"]

    def test_a_name_built_from_a_const_parameter(self):
        source = (
            "(motif m (({0} i const@{1})) (circle @'c{{i}}' (r 1)) (circle e (r @'{2}{{i}}'.r)))"
            " (scene s (m a (i {1})))"
        )
        accepted(source.format("(int (>= 0) (<= 2))", 2, "c"))
        compile_error(source.format("(int (>= 0) (<= 2))", 2, "d"))
        accepted(source.format("string", "'q'", "c"))
        compile_error(source.format("string", "'q'", "d"))

    def test_a_name_built_from_the_parameter_of_an_animation(self):
        source = (
            "(scene s (circle c-0 (r 1)) (circle c-1 (r 1)))"
            " (animation go (((int (>= 0) (<= {0})) i)) (move @'c-{{i}}'.r (to 2) (duration 1)))"
            " (button b (go 1))"
        )
        accepted(source.format(1))
        compile_error(source.format(2))

    def test_a_type_whose_name_is_built_is_checked(self):
        types = "(foreach i 2 (type @'t{i}' real (>= 0))) "
        accepted(types + "(t1 v 1)")
        compile_error(types + "(t1 v -1)")

    def test_a_shape_declared_in_each_copy_has_its_arguments_checked(self):
        compile_error(
            "(motif dot ((real k 1)) (circle_ (r k)))"
            " (scene s (foreach i 3 (dot @'d-{i}' (k (/ 1 i)))))"
        )


DIE = "(motif die ((int face 1) (string mark 'a')) (circle c (x face))) "


@rule("names-from-values")
class TestTypeOfACopy:
    @pytest.mark.parametrize(
        "scene",
        [
            "(foreach k 2 (die @'die-{k}'))",
            "(group g (foreach k 2 (die @'die-{k}')))",
            "(foreach i 1 (foreach k 2 (die @'die-{(+ i k)}')))",
            "(foreach i 1 (group @'g-{i}' (foreach k 2 (die @'die-{k}'))))",
        ],
    )
    @pytest.mark.parametrize("label, t", [("face", "int"), ("mark", "string")])
    def test_a_parameter_of_a_copy_has_its_type(self, scene, label, t):
        d = mtpc(DIE + f"(scene s {scene}) (readout r f'{{die-0.{label}}}')")
        bound = obj(d, "r")["attrs"]["value"]["bound"]
        assert bound[2] == [[["read", t, d["names"]["die-0"], label], ""]]

    @pytest.mark.parametrize("read", ["g[0]", "(. g 'die-0')", "@'die-{i}'", "g[i]"])
    def test_a_member_read_in_another_way_has_the_type_too(self, read):
        src = DIE + "(int i const@0) (scene s (group g (foreach k 2 (die @'die-{k}'))))"
        d = mtpc(src + f" (readout r f'{{(. {read} 'face')}}')")
        bound = obj(d, "r")["attrs"]["value"]["bound"]
        assert bound[2] == [[["read", "int", d["names"]["die-0"], "face"], ""]]

    def test_a_name_of_shapes_of_two_kinds_has_the_attributes_of_both(self):
        src = "(scene s (circle d-0 (r 1)) (rect d-1 (width 1)) (foreach k 2 {}))"
        accepted(src.format("(circle @'e-{k}' (x @'d-{k}'.x) (fill @'d-{k}'.fill))"))
        compile_error(src.format("(circle @'e-{k}' (r @'d-{k}'.r))"))
        compile_error(src.format("(circle @'e-{k}' (x @'d-{k}'.fill))"))

    def test_a_parameter_of_shapes_of_two_motifs(self):
        src = (
            "(motif m1 ((real q 1)) (circle c)) (motif m2 (({t} q)) (circle c))"
            " (scene s (m1 d-0) (m2 d-1 (q {v})) (foreach k 2 (circle_ (x @'d-{{k}}'.q))))"
        )
        accepted(src.format(t="int", v=2))
        compile_error(src.format(t="string", v="'a'"))


DRAWN = (
    "(int n 1 (>= 0) (<= 2)) (real k 1)"
    " (scene s (group g (foreach k 3 (circle @'c-{k}' (r (+ k 1))))) (circle d (r 5))) "
)


@rule("names-from-values")
class TestStringKnownOnlyWhileDrawing:
    @pytest.mark.parametrize(
        "read, t",
        [
            ("@'c-{n}'.r", "real"),
            ("(. (name (concat 'c-' (fmt n))) 'r')", "real"),
            ("@'c-{(- 2 n)}'.r", "real"),
            ("@'c-{(if (< n 2) n 0)}'.r", "real"),
            ("(if (< n 1) 0 @'c-{(- n 1)}'.r)", "real"),
            ("(let ((m (- 2 n))) @'c-{m}'.r)", "real"),
            ("(let ((p @'c-{n}')) (+ p.r p.x))", "real"),
            ("@'c-{n}'.pos", "point"),
            ("(top @'c-{n}')", "point"),
            ("@'c-{n}'.name", "string"),
            ("(. (name (if (< n 1) 'd' 'c-0')) 'r')", "real"),
        ],
    )
    def test_a_read_of_one_of_the_objects_that_the_string_spells(self, read, t):
        accepted(DRAWN + f"({t} v {read})")

    @pytest.mark.parametrize(
        "read",
        [
            "@'c-{(+ n 1)}'.r",
            "@'c-{(floor k)}'.r",
            "@'e-{n}'.r",
            "@'c-{n}'.width",
        ],
    )
    def test_a_string_that_may_spell_a_name_of_no_such_object(self, read):
        compile_error(DRAWN + f"(real v {read})")

    def test_the_type_of_the_objects_is_checked(self):
        compile_error(DRAWN + "(string v @'c-{n}'.r)")

    def test_the_object_is_declared_before(self):
        compile_error(
            "(int n 1 (>= 0) (<= 2)) (scene s (circle d (r @'c-{n}'.r))"
            " (foreach k 3 (circle @'c-{k}' (r 1))))"
        )

    def test_a_bool_and_a_choice_spell_the_string(self):
        scene = "(scene s (circle c-true (r 1)) (circle c-false (r 2))) "
        accepted("(bool b true) " + scene + "(real v @'c-{b}'.r)")
        choice = "((string (one-of 'true' 'false')) b 'true') "
        accepted(choice + scene + "(real v @'c-{b}'.r)")
        compile_error("((string (one-of 'true' 'no')) b 'true') " + scene + "(real v @'c-{b}'.r)")
        compile_error("(string b 'true') " + scene + "(real v @'c-{b}'.r)")

    def test_an_attribute_and_a_random_value_spell_the_string(self):
        motif = "(motif m (((int (>= 0) (<= 2)) q 0)) (circle c (r 1))) "
        src = motif + DRAWN.replace("(circle d (r 5))", "(m i) (circle d (r @'c-{i.q}'.r))")
        accepted(src)
        compile_error(src.replace("(<= 2)) q", "(<= 3)) q"))
        accepted("(import rand rand-int) " + DRAWN + "(real v @'c-{(rand-int 0 2)}'.r)")
        compile_error("(import rand rand-int) " + DRAWN + "(real v @'c-{(rand-int 0 3)}'.r)")

    def test_a_parameter_of_a_function_and_of_a_motif_spells_the_string(self):
        accepted(DRAWN + "(func f (((int (>= 0) (<= 2)) i)) @'c-{i}'.r) (real v (f n))")
        compile_error(DRAWN + "(func f (((int (>= 0)) i)) @'c-{i}'.r)")
        accepted(DRAWN + "(list[real] v (map {0 1 2} (fn ((int i (>= 0) (<= 2))) @'c-{i}'.r)))")
        src = DRAWN.replace("(circle d (r 5))", "(m a (i n))").replace(
            "(scene", "(motif m (((int (>= 0) (<= 2)) i 0)) (circle w (r 1))) (scene"
        )
        accepted(src)

    def test_in_a_copy_of_a_foreach(self):
        src = (
            "(int n 1 (>= 0) (<= 1)) (scene s (foreach i 2 (foreach j 2"
            " (circle @'c-{i}-{j}' (r 1)))) (foreach i 2 (circle @'d-{i}' (r @'c-{i}-{n}'.r))))"
        )
        d = mtpc(src)
        for i in (0, 1):
            r = obj(d, f"d-{i}")["attrs"]["r"]
            ids = [d["names"][f"c-{i}-{j}"] for j in (0, 1)]
            reads = [f"{d['names']['n']}, None]", *(f"{k}, 'r']" for k in ids)]
            assert all(x in str(r["bound"]) for x in reads)

    def test_a_name_in_the_body_of_a_motif(self):
        src = (
            "(int n 1 (>= 0) (<= 1)) (motif m () (foreach k 2 (circle @'c-{k}' (r 1)))"
            " (circle d (r @'c-{n}'.r))) (scene s (m a) (m b))"
        )
        d = mtpc(src)
        for name in ("a", "b"):
            bound = str(obj(d, f"{name}.d")["attrs"]["r"]["bound"])
            for k in (0, 1):
                assert f"""{d["names"][f"{name}.c-{k}"]}, 'r']""" in bound

    def test_a_variable_and_a_record(self):
        n = "(int n 1 (>= 0) (<= 1)) "
        accepted(n + "(foreach i 2 (real @'v-{i}' (+ i 1))) (real w @'v-{n}')")
        compile_error(n + "(foreach i 2 (string @'v-{i}' 'a')) (real w @'v-{n}')")
        accepted(n + "(record v-0 (real a 1)) (record v-1 (real a 2)) (real w (. @'v-{n}' 'a'))")

    def test_a_member_of_one_of_the_objects(self):
        src = (
            "(int n 1 (>= 0) (<= 1)) (motif m ((real q 1)) (circle c (r 2)))"
            " (scene s (foreach i 2 (m @'m-{i}')) (group g-0 (circle_ (r 1)))"
            " (group g-1 (circle_ (r 2))))"
        )
        accepted(src + " (real v @'m-{n}'.c.r) (real w @'m-{n}'.q) (list[real] u @'g-{n}'.r)")
        compile_error(src + " (real v @'m-{n}'.c.width)")
        compile_error(src + " (list[real] v @'g-{n}'.width)")

    def test_a_copy_that_may_be_none(self):
        src = (
            "(int m 1 (>= 1) (<= 3)) (int n 1 (>= 0) (<= 2))"
            " (scene s (foreach k m (circle @'c-{k}' (r 1)))) "
        )
        compile_error(src + "(real v @'c-{n}'.r)")
        accepted(src + "(real v (or? @'c-{n}'.r 0))")
        accepted(src + "(real v (if (= n 0) @'c-{n}'.r 0))")

    def test_it_is_known_only_while_drawing(self):
        d = mtpc(DRAWN + "(string v (. (name f'c-{n}') 'name'))")
        assert "bound" in obj(d, "v")["value"]
        compile_error(
            "(func f ((string x const@'a')) x) "
            + DRAWN
            + "(string v (f (. (name f'c-{n}') 'name')))"
        )

    def test_the_name_of_a_declaration_is_known_when_compiling(self):
        compile_error("(int n 1 (>= 0) (<= 2)) (scene s (circle @'c-{n}' (r 1)))")
        compile_error("(int n 1 (>= 0) (<= 2)) (scene s (foreach k 2 (circle @'c-{n}' (r 1))))")

    @pytest.mark.parametrize(
        "src",
        [
            "(button b (move @'c-{n}'.r (to 2)))",
            "(slider sl @'c-{n}'.r (from 0) (to 2))",
            "(canvas v s (on-drag c-0 @'c-{n}'.pos))",
            "(canvas v s (let ((p @'c-{n}')) (on-click c-0 (move p.r (to 2)))))",
            "(animation a ((circle p)) (move p.r (to 2))) (button b (a @'c-{n}'))",
            "(canvas v s (on-click @'c-{n}' (move c-0.r (to 2))))",
            "(canvas v s (on-drag c-0 c-0.pos (<= @'c-{n}'.x 3)))",
            "(canvas v s (foreach p {@'c-{n}' d} (on-click p (move k (to 2)))))",
        ],
    )
    def test_a_target_and_a_source_are_known_when_compiling(self, src):
        compile_error(DRAWN + src)

    def test_the_expression_in_the_mtpc(self):
        d = mtpc(DRAWN + "(real v @'c-{n}'.r)")
        t, pairs, body = obj(d, "v")["value"]["bound"][1:]
        ((local, string),) = pairs
        assert (t, string[0]) == ("real", "text")
        for k in range(2):
            form, _, test, read, body = body
            lit = ["value", "string", f"c-{k}"]
            assert form == "if"
            assert test == ["call", "bool", "=", [["local", "string", local], lit], {}]
            assert read == ["read", "real", d["names"][f"c-{k}"], "r"]
        assert body == ["read", "real", d["names"]["c-2"], "r"]

    def test_the_shape_of_an_exists_when_is_known_when_compiling(self):
        src = (
            "(int n 1 (>= 0) (<= 1)) (scene s (foreach k 2 (circle|none @'c-{k}')) (exists-when X))"
        )
        accepted(src.replace("X", "@'c-{(- 1 1)}' (= n 0)"))
        compile_error(src.replace("X", "@'c-{n}' true"))
        compile_error(src.replace("X", "@'c-{(- 1 1)}' n"))

    @pytest.mark.parametrize(
        "src",
        [
            "(real k 0) (movement m-0 k (to 1)) (movement m-1 k (to 0)) (button b @'m-{n}')",
            "(func m-0 ((real x)) x) (func m-1 ((real x)) 2) (list[real] v (map {1 2} @'m-{n}'))",
            r"(formula m-0 $'\\term{a}{x}') (formula m-1 $'\\term{a}{y}') (display d @'m-{n}')",
        ],
    )
    def test_a_movement_a_function_and_a_formula_are_known_when_compiling(self, src):
        compile_error("(int n 1 (>= 0) (<= 1)) " + src)

    @pytest.mark.parametrize(
        "body", ["(* i @'c-{n}'.r)", "(let ((y (* i n))) (+ y y))", "(let ((y i)) @'c-{n}'.r)"]
    )
    def test_a_function_whose_body_binds_a_name(self, body):
        d = mtpc(DRAWN + f"(list[real] v (map {{0 1}} (fn ((int i)) {body})))")
        assert obj(d, "v")["value"]["bound"][3][1][0] == "fn"


@rule("names-from-values")
class TestABuiltNameInAUseOfAnAnimation:
    @pytest.mark.parametrize(
        "use", ["(up @'d-{k}')", "(up (name f'd-{k}'))", "(let ((q @'d-{k}')) (up q))"]
    )
    def test_a_name_that_is_the_argument_of_an_animation_declares_nothing(self, use):
        """The items of a use of an animation are its arguments, so a (name S) among them names a
        declaration before it."""
        accepted(
            "(animation up ((circle q)) (move q.y (to 1) (duration 1)))"
            " (scene s (foreach k 3 (circle @'d-{k}' (x k))))"
            f" (button b (at-once (foreach k 3 {use})))"
        )

    def test_a_name_that_is_the_argument_of_an_animation_names_a_declaration(self):
        compile_error(
            "(animation up ((circle q)) (move q.y (to 1) (duration 1)))"
            " (scene s (foreach k 3 (circle @'d-{k}' (x k))))"
            " (button b (at-once (foreach k 3 (up @'e-{k}'))))"
        )


@rule("names-from-values")
class TestAFunctionWithABuiltName:
    """A call may leave out the last arguments (Rule parameters), as with a name that is written."""

    @pytest.mark.parametrize(
        ("params", "call", "expected"),
        [
            ("((real a) (real b 5))", "(f1 1 2)", 3),
            ("((real a) (real b 5))", "(f1 1)", 6),
            ("((real a) (real b))", "(f1 1)", 1),
            ("((real a 7) (real b 5))", "(f1)", 12),
            ("((real a) (real b (+ i 3)))", "(f1 1)", 5),
        ],
    )
    def test_a_call_that_leaves_out_arguments(self, params, call, expected):
        src = f"(let ((i 1)) (func @'f{{i}}' {params} (+ a b))) (real v {call})"
        assert value(src, "v") == expected

"""Conformance tests of the rule names-from-values (docs/spec/core.md)."""

from ._shared import accepted, compile_error, mtpc, obj, pytest, rejected, rule, same_meaning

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
            assert [d["names"][f"d-{k - 1}"], "r"] in r["deps"]
            assert str(["lit", "real", None]) not in str(r["bound"])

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
        assert bound[2] == [["read", t, d["names"]["die-0"], label, None], ""]

    @pytest.mark.parametrize("read", ["g[0]", "(. g 'die-0')", "@'die-{i}'", "g[i]"])
    def test_a_member_read_in_another_way_has_the_type_too(self, read):
        src = DIE + "(int i const@0) (scene s (group g (foreach k 2 (die @'die-{k}'))))"
        d = mtpc(src + f" (readout r f'{{(. {read} 'face')}}')")
        bound = obj(d, "r")["attrs"]["value"]["bound"]
        assert bound[2] == [["read", "int", d["names"]["die-0"], "face", None], ""]

    def test_a_name_of_shapes_of_two_kinds_has_the_attributes_of_both(self):
        src = "(scene s (circle d-0 (r 1)) (rect d-1 (width 1)) (foreach k 2 {}))"
        accepted(src.format("(circle @'e-{k}' (x @'d-{k}'.x) (fill @'d-{k}'.fill))"))
        compile_error(src.format("(circle @'e-{k}' (r @'d-{k}'.r))"))
        compile_error(src.format("(circle @'e-{k}' (x @'d-{k}'.fill))"))

    def test_a_parameter_of_shapes_of_two_motifs(self):
        src = (
            "(motif m1 ((real q 1)) (circle c)) (motif m2 (({t} q)) (circle c))"
            " (scene s (m1 d-0) (m2 d-1 (q {v})) (foreach k 2 (circle @'e-{{k}}' (x @'d-{{k}}'.q))))"
        )
        accepted(src.format(t="int", v=2))
        compile_error(src.format(t="string", v="'a'"))

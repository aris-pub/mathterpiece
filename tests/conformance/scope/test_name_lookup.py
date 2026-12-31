"""Conformance tests of the rule name-lookup (docs/spec/scope.md)."""

from mathterpiece.errors import CompileError

from ..live import live
from ..support import dependencies
from ._shared import accepted, compile_error, free, mtpc, pytest, rule, value


@rule("name-lookup")
class TestNameLookup:
    def test_a_parameter_hides_a_variable(self):
        src = "(real x 1 (>= 0) (<= 4)) (func tenfold ((real x)) (* 10 x)) (real v (tenfold 2))"
        assert value(src, "v") == 20

    def test_a_let_name_hides_a_name_of_the_file_scope(self):
        assert value("(real k const@5) (real v (let ((k 2)) k))", "v") == 2

    def test_a_foreach_name_hides_a_name_of_the_file_scope(self):
        src = "(real i const@5) (scene s (foreach i 2 (circle @'c-{i}' (r (+ i 1)))))"
        assert free(mtpc(src), "c-1", "r") == 2

    def test_an_attribute_of_a_record_hides_a_top_level_name_inside_the_record(self):
        src = "(real w const@5) (record n (real w const@1) (real u w)) (real v n.u)"
        assert value(src, "v") == 1

    def test_a_built_in_is_found_when_no_scope_has_the_name(self):
        assert value("(real v (max 1 2))", "v") == 2

    def test_a_declaration_hides_a_built_in_from_there_on(self):
        src = "(real u (max 1 2)) (func max ((real a) (real b)) a) (real v (max 1 2))"
        assert value(src, "u") == 2
        assert value(src, "v") == 1
        assert value("(real pi const@3) (real v (* 2 pi))", "v") == 6

    def test_the_parts_after_the_first_are_not_looked_up(self):
        m = accepted("(real r const@5) (scene s (circle p (r 1))) (real v p.r)")
        assert (m.id("p"), "r") in dependencies(m)

    @pytest.mark.parametrize(
        "src", ["(real v zz)", "(int v (rand-int 1 6))", "(int v (rand.rand-int 1 6))"]
    )
    def test_a_name_that_is_not_found_is_an_error(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src, name",
        [
            ("(scene s (axes_ (left -1) (right 1)))", "marks axes"),
            ("(scene s (group g (grid_)))", "marks grid"),
            ("(scene s (foreach i 2 (angle-mark_ (to 60))))", "marks angle-mark"),
            ("(import marks) (scene s (measure m))", "marks measure"),
            ("(import marks grid) (scene s (axes a))", "marks axes"),
            ("(motif m () (axes a))", "marks axes"),
            ("(point p (midpoint [0 0] [2 2]))", "geometry midpoint"),
            ("(scene s (circle c (fill ink)))", "style ink"),
        ],
    )
    def test_a_name_of_the_library_that_is_not_imported_names_the_import(self, src, name):
        with pytest.raises(CompileError) as e:
            mtpc(src)
        assert f"(import {name})" in e.value.msg

    def test_a_source_may_declare_a_name_of_the_library_itself(self):
        src = (
            "(motif axes (((real (>= 0)) left 0)) (circle c (r left))) (scene s (axes a (left 3)))"
        )
        assert live(src + " (real v a.c.r)")["v"] == 3
        assert value("(func grid ((real x)) (* 2 x)) (real v (grid 4))", "v") == 8


USE = " (scene s (m a) (m b)) (real v a.c.r)"


@rule("name-lookup")
class TestANameBuiltFromAString:
    @pytest.mark.parametrize(
        "src, result",
        [
            # In the body of a motif.
            ("(motif m () (real (name 'pi') const@30) (circle c (r pi)))" + USE, 30),
            ("(motif m () (circle (name 'max') (r 30)) (circle c (r max.r)))" + USE, 30),
            (
                "(motif m () (foreach w {'max' 'min'} (circle (name w) (r 30)))"
                " (circle c (r min.r)))" + USE,
                30,
            ),
            # In the body of a record.
            ("(record q (real (name 'pi') const@30) (real b const@pi)) (real v q.b)", 30),
            ("(record q (record (name 'max') (real a 30)) (real b max.a)) (real v q.b)", 30),
            (
                "(record q (real (name 'pi') const@30) (record o (real b const@pi)))"
                " (real v q.o.b)",
                30,
            ),
            # In the body of a formula.
            (
                r"(formula q $'\term{a}{a}' (real (name 'pi') const@30) (real b const@pi))"
                " (real v q.b)",
                30,
            ),
            # In the scope of the file.
            ("(real (name 'pi') const@30) (real v pi)", 30),
            ("(scene s (group g (circle (name 'max') (r 30)))) (real v max.r)", 30),
            # A name of a scope around the declaration is hidden as a built-in one is.
            (
                "(real z const@1) (record q (real (name 'z') const@30) (real b const@z))"
                " (real v q.b)",
                30,
            ),
            (
                "(let ((z 1)) (record q (real (name 'z') const@30) (real b const@z))) (real v q.b)",
                30,
            ),
        ],
    )
    def test_it_hides_a_name_in_its_own_scope(self, src, result):
        assert live(src)["v"] == result

    @pytest.mark.parametrize(
        "src, result",
        [
            # In a scope inside its own that has the name too.
            (
                "(real (name 'pi') const@30) (func f ((real pi)) (sum (map {1 2} (fn q (* q pi)))))"
                " (real v (f 10))",
                30,
            ),
            (
                "(real (name 'pi') const@50)"
                " (let ((pi 10)) (real v (sum (map {1 2} (fn q (* q pi))))))",
                30,
            ),
            # Before the declaration, and outside its scope.
            ("(motif m () (circle c (r (max 1 2))) (circle (name 'max') (r 30)))" + USE, 2),
            ("(motif m () (circle (name 'max') (r 30))) (scene s (m a)) (real v (max 1 2))", 2),
            (
                "(motif n () (circle (name 'max') (r 30)))"
                " (motif m () (circle c (r (max 1 2))))" + USE,
                2,
            ),
            ("(record q (real (name 'max') 30)) (real v (max 1 2))", 2),
            ("(real z const@1) (record q (real (name 'z') const@30)) (real v z)", 1),
        ],
    )
    def test_it_hides_no_other_name(self, src, result):
        assert live(src)["v"] == result

    @rule("form-types")
    def test_a_built_in_function_that_it_hides_may_not_be_called(self):
        src = "(motif m () (circle NAME (r 3)) (circle c (r (max 1 2))))"
        for name in ("max", "(name 'max')"):
            compile_error(src.replace("NAME", name))

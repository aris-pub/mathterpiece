"""Conformance tests of the rule one-declaration-per-scope (docs/spec/scope.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("one-declaration-per-scope")
class TestOneDeclarationPerScope:
    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (real a 2)",
            "(real f 1) (func f ((real x)) x)",
            "(type pos real (>= 0)) (real pos 1)",
            "(func f ((real x)) x) (scene s (circle f (r 1)))",
            "(scene s (group g (circle c (r 1))) (group h (circle c (r 1))))",
            "(func f ((real x) (real x)) x)",
            "(motif m () (circle c (r 1)) (circle c (r 2)))",
            "(motif m ((real c 1)) (circle c (r 1)))",
            "(import math mean mean)",
            "(real v (let ((a 1) (a 2)) a))",
            "(motif m () (circle c (r 1))) (scene s (m a (clip (rect w))) (m b (like a)))",
            "(scene s (circle d-0 (r 1)) (foreach k 3 (circle @'d-{k}' (r 2))))",
            "(scene s (foreach k 3 (circle @'d-{k}' (r 2))) (circle d-0 (r 1)))",
            "(scene s (foreach k 3 (circle @'d-{(mod k 2)}' (r 2))))",
            "(scene s (foreach k 2 (foreach j 2 (circle @'d-{k}' (r 2)))))",
            "(motif m ((real d-0 1)) (foreach k 2 (circle @'d-{k}' (r 1))))",
            "(motif m ((string l const@'q')) (foreach k 2 (circle @'c{l}' (r 1))))",
            "(import eases cubic-out) (foreach k {'out'} (real @'cubic-{k}' 1))",
        ],
    )
    def test_a_second_declaration_of_a_name_is_an_error(self, src):
        compile_error(src)

    def test_the_copies_of_a_foreach_declare_different_names(self):
        accepted("(scene s (foreach k 2 (circle @'dot-{k}' (r 1))))")

    @pytest.mark.parametrize(
        "src",
        [
            "(record p (real d-0 1)) (scene s (foreach k 2 (circle @'d-{k}' (r 1))))",
            "(formula f $'\\term{d-0}{x}') (scene s (foreach k 2 (circle @'d-{k}' (r 1))))",
            "(motif m () (foreach k 2 (circle @'d-{k}' (r 1)))) (scene s (circle d-0 (r 1)) (m a))",
        ],
    )
    def test_the_copies_may_declare_a_name_of_another_scope(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (foreach k {} (circle c (r 1))))",
            "(scene s (foreach k {} (group g (circle_ (r 1)))))",
            "(scene s (foreach k {} (group_ (circle c (r 1)))))",
            "(scene s (foreach k {} (let ((j k)) (circle c (r 1)))))",
            "(scene s (foreach k {} (foreach j 1 (circle c (r 1)))))",
            "(foreach k {} (real v k))",
            "(real k 1) (foreach j {} (slider sl k (from 0) (to 1)))",
            "(motif m () (foreach k {} (circle c (r 1)))) (scene s (m a))",
        ],
    )
    def test_a_plain_name_in_the_copies_of_a_foreach(self, src):
        accepted(src.replace("{}", "1"))
        accepted(src.replace("{}", "{0}"))
        compile_error(src.replace("{}", "2"))
        compile_error(src.replace("{}", "{0 1}"))

    def test_a_plain_name_in_copies_counted_while_drawing(self):
        src = "(int n 1 (>= 0) (<= N)) (scene s (foreach k n (circle|none c (r 1))))"
        accepted(src.replace("N", "1"))
        compile_error(src.replace("N", "2"))

"""Conformance tests of the rule contexts (docs/spec/grammar.md)."""

from ._shared import REJECTION, accepted, compile_error, in_folder, pytest, rejected, rule


@rule("contexts")
class TestContexts:
    @pytest.mark.parametrize(
        "src",
        [
            "(circle c (r 1))",
            "(real k 0) (scene s (circle c (r 1))) (on-click c (move k (to 1) (duration 1)))",
            "(formula f $'\\term{a}{x}') (term a (fill #'red'))",
            "(scene s (group g (real k 1) (circle c (r 1))))",
            "(scene s (motif m () (circle_ (r 1))))",
            "(scene s (circle c (r 1)) (canvas v s))",
            "(record n (func f ((real x)) x))",
            "(palette p (palette q ('a' #'red')))",
            "(variant v ((real k 1 (>= 0))) (circle_ (r k)) (circle_ (r k)))",
            "(func f ((real x)) x x)",
            "(scene s (group g (clip (line_ (from [0 0]) (to [1 1]))) (circle c (r 1))))",
            "(real k 0) (scene s (circle c (r 1))) (canvas v s (move k (to 1)))",
            "(real k 0) (motif m () (slider s k (from 0) (to 1)))",
            "(motif m () (readout r 'a'))",
            "(motif m () (foreach i 2 (readout @'r-{i}' 'a')))",
            "(canvas v (circle c))",
            "(canvas v (circle_))",
            "(readout r (circle c))",
            "(scene s (shape h))",
            "(scene s (positioned h))",
            "(scene s ())",
            "()",
            "(real v (+ 1 ()))",
            "(scene s (let ((a 1)) (type t real)))",
            "(real k 0) (motif m () (animation a () (move k (to 1) (duration 1))) (circle_ (r 1)))",
        ],
    )
    def test_an_item_that_the_body_does_not_hold_is_an_error(self, src):
        rejected(src)

    def test_a_file_to_import_holds_only_what_it_may(self, tmp_path):
        with pytest.raises(REJECTION):
            in_folder(tmp_path, {"lib.mtp": "(real k 1)\n"}, "(import lib)\n(real v lib.k)\n")

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (real k 1 (>= 0)) (circle c (r k)))",
            "(scene s (group g (circle c (r 1)) (circle|none d (r 1)) (exists-when d true)))",
            "(motif m ((real k 1 (>= 0))) (circle_ (r k))) (scene s (m a))",
            "(record n (real k 1) (record m (real j 2)))",
            "(palette p (a #'red') (b #'blue'))",
            "(formula f $'\\term{a}{x}' (term a (fill #'red')))",
        ],
    )
    def test_items_that_the_body_holds(self, src):
        accepted(src)


@rule("contexts")
class TestAVariableInTheBodyOfAMotif:
    @pytest.mark.parametrize(
        "variable",
        [
            "(real q 1)",
            "(real q)",
            "(real q free@1)",
            "(real q free@pi)",
            "(real q (+ 1 2))",
            "(foreach i 2 (real @'q-{i}' i))",
            "(real q (g 1))",
        ],
    )
    def test_it_is_not_free(self, variable):
        before = "(func g ((real x)) (* 2 x)) "
        compile_error(before + f"(motif m () {variable} (circle c (r 1))) (scene s (m z))")

    @pytest.mark.parametrize(
        "variable",
        [
            "(real q const@1)",
            "(real q pi)",
            "(real q (* 2 p))",
            "(as self) (real q self.p)",
            "(let ((h p)) (real q h))",
            "(real q a)",
            "(real q const@a)",
            "(real q b)",
            "(real q (g 1))",
            "(foreach i 2 (real @'q-{i}' const@i))",
        ],
    )
    def test_it_may_be_bound_or_const(self, variable):
        before = "(real a 1) (real b const@2) (func g ((real x)) (* pi x)) "
        src = f"(motif m ((real p 1)) {variable} (circle c (r 1))) (scene s (m z))"
        accepted(before + src)


@rule("contexts")
class TestDeclarationsInExpressions:
    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle_)) (canvas v (circle_ (r 1)))",
            "(display d (formula_ $'x'))",
            "(real v (. (circle c) 'r'))",
        ],
    )
    def test_an_object_is_declared_in_a_body(self, src):
        compile_error(src)


@rule("contexts")
class TestExpressionsInBodiesOfDeclarations:
    @pytest.mark.parametrize(
        "body",
        [
            "{}",
            "(scene s (circle c) {})",
            "(scene s (group g {}))",
            "(scene s (group_ {}))",
            "(scene s (let ((a 1)) {}))",
            "(scene s (foreach a 2 {}))",
            "(motif m () (circle c) {}) (scene s (m d))",
            "(record r {})",
            "(formula f $'x' {})",
            "(let ((a 1)) {})",
        ],
    )
    @pytest.mark.parametrize("x", ["(+ 1 2)", "(if true 1 2)", "(move k (to 1))"])
    def test_an_expression_is_no_item(self, body, x):
        compile_error("(real k 0) " + body.format(x))

    @pytest.mark.parametrize("body", ["(scene s {})", "(scene s (group g {}))", "(record r {})"])
    @pytest.mark.parametrize("x", ["3", "k", "'a'", "none"])
    def test_a_name_or_a_literal_is_no_item(self, body, x):
        compile_error("(real k 0) " + body.format(x))


@rule("contexts")
class TestShapesWithNoName:
    @pytest.mark.parametrize(
        "body",
        ["{}", "(group_ {})", "(group g {})", "(let ((a 1)) (group_ {}))", "(foreach n 2 {})"],
    )
    def test_their_arguments_are_checked(self, body):
        accepted(f"(scene s {body.format('(circle_ (r 1))')})")
        compile_error(f"(scene s {body.format("(circle_ (r 'a'))")})")
        compile_error(f"(scene s {body.format('(circle_ (nosuch 1))')})")

    def test_a_shape_of_a_motif(self):
        src = "(motif m ((real k 1)) (circle c (x k))) (scene s (m_ (k {})))"
        accepted(src.format("2"))
        compile_error(src.format("'a'"))

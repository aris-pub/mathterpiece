"""Conformance tests of the rule on-view-reads-no-target (docs/spec/lifecycle.md)."""

from ._shared import SCENE, accepted, canvas, compile_error, pytest, rule

GO = "(animation go ((real t)) (move k (to t) (duration 1))) "


@rule("on-view-reads-no-target")
class TestOnViewReadsNoTarget:
    def test_a_to_that_reads_another_container(self):
        accepted(canvas("(on-view (move k (to j) (duration 1)))"))

    @pytest.mark.parametrize("to", ["k", "(+ k 1)", "(* 2 k)"])
    def test_a_to_that_reads_the_target(self, to):
        compile_error(canvas(f"(on-view (move k (to {to}) (duration 1)))"))

    def test_a_to_that_reads_a_container_that_depends_on_the_target(self):
        compile_error(
            f"{SCENE}(real m (* 2 k)) (canvas v s (on-view (move k (to m) (duration 1))))"
        )

    def test_a_movement_held_by_a_group(self):
        accepted(
            canvas("(on-view (in-order (move j (to 1) (duration 1)) (move k (to j) (duration 1))))")
        )
        compile_error(
            canvas("(on-view (in-order (move j (to 1) (duration 1)) (move k (to k) (duration 1))))")
        )

    def test_a_movement_of_an_animation_after_the_expand_step(self):
        accepted(f"{SCENE}{GO}(canvas v s (on-view (go j)))")
        compile_error(f"{SCENE}{GO}(canvas v s (on-view (go k)))")

    def test_an_on_ready_may_read_its_target(self):
        accepted(canvas("(on-ready (move k (to (+ k 1)) (duration 1)))"))


@rule("on-view-reads-no-target")
class TestAnAnimationWithAShapeAsItsArgument:
    """The rule holds after the expand step, with the argument in place of the parameter."""

    @pytest.mark.parametrize(
        "to, use, ok",
        [
            ("(+ w.x 1)", "(an a)", False),
            ("(+ w.y 1)", "(an a)", True),
            ("(. w.pos 0)", "(an a)", False),
            ("(+ a.x 1)", "(an a)", False),
            ("(+ a.x 1)", "(an b)", True),
            ("(+ w.x 1)", "(in-order (an a) (wait 1))", False),
            ("(+ w.x 1)", "(in-order (two a) (wait 1))", False),
            ("(+ w.y 1)", "(in-order (two a) (wait 1))", True),
        ],
    )
    def test_the_to_of_its_movement(self, to, use, ok):
        src = (
            "(scene s (circle a (r 1)) (circle b (r 1)))"
            f" (animation an ((circle w)) (move w.x (to {to}) (duration 1)))"
            " (animation two ((circle u)) (in-order (an u) (wait 1)))"
            f" (canvas v s (on-view {use}))"
        )
        accepted(src) if ok else compile_error(src)

    @pytest.mark.parametrize("use, ok", [("(an a b)", True), ("(an a a)", False)])
    def test_two_shapes(self, use, ok):
        src = (
            "(scene s (circle a (r 1)) (circle b (r 1)))"
            " (animation an ((circle w) (circle u)) (move w.x (to u.x) (duration 1)))"
            f" (canvas v s (on-view {use}))"
        )
        accepted(src) if ok else compile_error(src)

    @pytest.mark.parametrize("t, ok", [("a.y", True), ("(+ a.x 1)", False)])
    def test_a_parameter_of_the_to_whose_argument_reads_the_target(self, t, ok):
        src = (
            "(scene s (circle a (r 1)))"
            " (animation an ((circle w) (real t)) (move w.x (to t) (duration 1)))"
            f" (canvas v s (on-view (an a {t})))"
        )
        accepted(src) if ok else compile_error(src)


@rule("on-view-reads-no-target")
class TestACallOfAFunction:
    """The body of the function counts, with the argument in place of the parameter."""

    FUNCTIONS = (
        "(func[movement] go ((real t)) (move k (to t) (duration 1)))"
        " (func[movement] next () (move k (to (+ k 1)) (duration 1)))"
        " (func[movement] x-to ((circle w) (real t)) (move w.x (to (+ w.y t)) (duration 1)))"
        " (func[movement] run ((func[real movement] p) (real t)) (p t))"
        " (func[movement] rep ((int i) (real t))"
        " (if (<= i 0) (move k (to t) (duration 1)) (rep (- i 1) t)))"
    )

    @pytest.mark.parametrize("around", ["{}", "(in-order {} (wait 1))"])
    @pytest.mark.parametrize(
        "use, ok",
        [
            ("(go j)", True),
            ("(go k)", False),
            ("(go (* 2 k))", False),
            ("(next)", False),
            ("(x-to c 1)", True),
            ("(x-to c c.x)", False),
            ("(run go j)", True),
            ("(run go k)", False),
            ("(rep 3 j)", True),
            ("(rep 3 k)", False),
        ],
    )
    def test_the_to_of_its_movement(self, around, use, ok):
        src = f"{SCENE}{self.FUNCTIONS} (canvas v s (on-view {around.format(use)}))"
        accepted(src) if ok else compile_error(src)

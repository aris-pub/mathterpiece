"""Rules of docs/spec/reactivity.md, checked from the text of the spec alone."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source

from ..live import live
from ..support import accepted, compile_error

rule = pytest.mark.rule


@rule("writes-to-conditions")
class TestWritesToConditions:
    @pytest.mark.parametrize(
        ("declared", "written", "held"),
        [
            ("(real v 0.5 (>= 0) (<= 1))", 1e200, 1),
            ("(real v 0.5)", 1e200, 1e150),
            ("(real v 0.5)", -1e200, -1e150),
            ("(int v 1 (> 0))", 0.4, 1),
            ("(int v 1 (> 0))", 0.5, 1),
            ("(int v 3 (> 0))", 0.5, 1),
            ("(int v 1 (< 3))", 2.5, 1),
            ("(int v 1 (<= 3))", 2.5, 3),
            ("(int v 1)", -2.5, -3),
            ("(int v 1 (one-of 1 2 5))", 2.4, 2),
            ("(int v 1 (one-of 1 2 5))", 3, 1),
            ("(int v 1 (>= 0) (<= 9) (one-of 1 2 9))", 100, 9),
            ("(real|none v 1 (>= 0))", None, None),
            ("(real|none v 1 (>= 0))", -4, 0),
            ("(angle v 10)", -1, 359),
            ("(angle v 10)", 360, 0),
            ("(angle v 10)", 725, 5),
            ("((modular real -180 180) v 10)", 180, -180),
            ("((modular int 0 12) v 1)", 11.5, 0),
            ("((modular int 0 12) v 1)", -0.4, 0),
            ("((modular int 0 12) v 1)", 11.4, 11),
            ("(list[(int (>= 0) (<= 3))] v {1})", [5, -1, 2.5], [3, 0, 3]),
            ("(list[angle] v {})", [-1, 361], [359, 1]),
            ("(list[real] v {1 2} (length 2))", [1, 2, 3], [1, 2]),
            ("(list[real] v {1 2} (length 2))", [4, 5], [4, 5]),
            ("(list[real] v {1})", [1e200], [1e150]),
            ("(point v [1 2])", [1e200, 3], [1e150, 3]),
            ("(point v [1 2] (one-of [1 2] [3 4]))", [3, 4], [3, 4]),
            ("(point v [1 2] (one-of [1 2] [3 4]))", [3, 5], [1, 2]),
            ("(string v 'ab' (length 2))", "abc", "ab"),
            ("(string v 'ab' (length 2))", "éé", "éé"),
            ("(ratio v 1 (<= 2))", 2.5, 2),
        ],
    )
    def test_a_write(self, declared, written, held):
        page = live(declared)
        page["v"] = written
        assert page["v"] == held

    def test_a_modular_value_is_below_the_upper_end(self):
        page = live("(angle v 10)")
        page["v"] = -1e-20
        assert 0 <= page["v"] < 360

    def test_each_write_of_a_movement(self):
        page = live(
            "(real k 0 (<= 1)) (angle a 350) (real far 4)"
            "(button b (at-once (move k (to far) (duration 4)) (move a (to 370) (duration 4))))"
        )
        page.press("b")
        page.wait(0.5, step=0.25)
        assert page["k"] == 0.5
        page.wait(3, step=0.25)
        assert page["k"] == 1
        page.wait(1)
        assert page["a"] == pytest.approx(10)


@rule("guard-limits")
class TestGuardLimits:
    SCENE = "(scene s (group g (circle c (r 1)) (circle d (r 2)))) (canvas v s)"

    @pytest.mark.parametrize(
        ("declared", "writer", "read", "held"),
        [
            ("(real k 0) (real far 9)", "(jump k far) (<= k 5)", "k", 5),
            ("(real k 0) (real far 9)", "(jump k far) (< k 5)", "k", 5),
            ("(real k 9) (real far 1)", "(jump k far) (> k 5)", "k", 5),
            ("(real k 0 (< 5)) (real far 9)", "(jump k far) (< k 5)", "k", 0),
            ("(real k 0 (<= 3)) (real far 9)", "(jump k far) (<= k 5)", "k", 3),
            ("(point k [0 0]) (point far [9 9])", "(jump k far) (<= k.x 5)", "k", [5, 9]),
            ("(point k [0 0]) (point far [9 9])", "(jump k.y far.y) (<= k.y 5)", "k", [0, 5]),
            (
                "(real k 0) (real j 0) (real far 9)",
                "(at-once (jump k far) (jump j far)) (<= k 5)",
                "j",
                9,
            ),
            ("(real k 0) (real lim 4)", "(in-order (jump lim 6) (jump k 9)) (<= k lim)", "k", 6),
            ("(real k 0) (real far 9)", "(jump k far) (>= k 0) (<= k 5)", "k", 5),
            ("(int k 0) (real far 9)", "(jump k 9) (<= k 5)", "k", 5),
        ],
    )
    def test_a_write(self, declared, writer, read, held):
        page = live(f"{declared} (button b {writer})")
        page.press("b")
        assert page[read] == held

    def test_one_member_of_a_spread(self):
        page = live(f"(real far 9) {self.SCENE} (button b (jump g.r far) (<= c.r 5))")
        page.press("b")
        assert page.values("c.r", "d.r") == [5, 9]

    def test_each_write_of_a_movement_is_limited_and_its_path_is_not(self):
        page = live("(real k 0) (button b (move k (to 10) (duration 10)) (<= k 5))")
        page.press("b")
        page.wait(4, step=0.5)
        assert page["k"] == 4
        page.wait(2, step=0.5)
        assert page["k"] == 5
        page.wait(5, step=0.5)
        assert page["k"] == 5


@rule("writer-guards", "guard-limits")
class TestTheContainerOfAGuard:
    @pytest.mark.parametrize(
        ("target", "guarded", "read"),
        [
            ("f.t.opacity", "f.t.opacity", "f.t.opacity"),
            ("g[0].opacity", "c.opacity", "c.opacity"),
            ("c.opacity", "g.c.opacity", "c.opacity"),
            ("g[-1].opacity", "g.c.opacity", "c.opacity"),
        ],
    )
    def test_the_target_of_the_writer(self, target, guarded, read):
        page = live(
            r"(formula f $'\term{t}{x}') (scene s (group g (circle c)))"
            f"(button b (jump {target} 0.9) (<= {guarded} 0.5))"
        )
        page.press("b")
        assert page[read] == 0.5

    @pytest.mark.parametrize(
        ("declared", "target", "held"),
        [
            ("(list[real] v {1 2} (length 2))", "v[0]", [5, 2]),
            ("(list[point] v {[1 2]} (length 1))", "v[0].x", [[5, 2]]),
            ("(list[real] v {1 2})", "v[-1]", [1, 5]),
        ],
    )
    def test_an_item_of_a_list(self, declared, target, held):
        page = live(f"{declared} (real far 9) (button b (jump {target} far) (<= {target} 5))")
        page.press("b")
        assert page["v"] == held

    @pytest.mark.parametrize(
        ("target", "guard"),
        [
            ("v[1]", "(<= v[0] 5)"),
            ("w[0]", "(<= w[0].x 5)"),
            ("v[0]", "(<= v[0] (or? v[1] 0))"),
            ("f.t.opacity", "(<= f.u.opacity 0.5)"),
            ("f.t.opacity", "(<= f.t.opacity (* 2 f.t.opacity))"),
            ("g[1].opacity", "(<= c.opacity 0.5)"),
        ],
    )
    def test_another_container(self, target, guard):
        compile_error(
            "(list[real] v {1 2} (length 2)) (list[point] w {[1 2]} (length 1))"
            r"(formula f $'\term{t}{x} \term{u}{x}') (scene s (group g (circle c) (circle d)))"
            "(real far 1) (point there [1 1])"
            f"(button b (jump {target} {'there' if target == 'w[0]' else 'far'}) {guard})"
        )

    def test_two_movements_to_one_attribute_of_a_term(self):
        with pytest.raises(CompileError) as e:
            compile_source(
                r"(formula f $'\term{t}{x}')"
                "(button b (at-once (jump f.t.opacity 1) (jump f.t.opacity 0)))"
            )
        assert "movements-at-once" in e.value.rules


@rule("spreads", "none-ends")
class TestASpreadOverAShapeThatLacksTheAttribute:
    @pytest.mark.parametrize("rect", ["(rect a)", "(rect a (width 2))"])
    def test_a_movement_of_the_other_shapes(self, rect):
        page = live(
            f"(scene s (group h {rect} (circle c (r 2)))) (button b (move h.r (to 3) (duration 1)))"
        )
        page.press("b")
        page.wait(0.5)
        assert page["c.r"] == pytest.approx(2.5)


@rule("listener-signatures", "one-show-and-hide-per-shape", "one-on-view")
class TestTwoListenersWithOneSource:
    SHAPES = (
        r"(real k 0) (formula f $'\term{t}{x} \term{u}{x}') (motif m () (circle a) (circle b))"
        "(scene s (group g (circle c) (circle d)) (m m1) (m m2) (foreach i 2 (circle @'e-{i}')))"
        "(animation show ((shape who))"
        " (at-once (move who.drawn (to 1)) (move who.opacity (to 1))))"
    )

    @pytest.mark.parametrize(
        "view",
        [
            "(canvas v s (on-click c (jump k 1)) (on-click g[0] (jump k 2)))",
            "(canvas v s (on-click c (jump k 1)) (on-click g.c (jump k 2)))",
            "(canvas v s (on-click c (jump k 1)) (on-click s[0][-2] (jump k 2)))",
            "(canvas v s (on-click c (jump k 1)) (let ((x c)) (on-click x (jump k 2))))",
            "(canvas v s (on-click d (jump k 1)) (foreach i 2 (on-click g[i] (jump k 2))))",
            "(canvas v s (on-click d (jump k 1)) (foreach x g.members (on-click x (jump k 2))))",
            "(canvas v s (on-click e-1 (jump k 1)) (foreach i 2 (on-click @'e-{i}' (jump k 2))))",
            "(canvas v s (foreach i 2 (on-click c (jump k i))))",
            "(canvas v s (foreach i 2 (on-view (jump k i))))",
            "(canvas v s (on-show c (show c)) (on-show g[0] (show c)))",
            "(display v f (on-click f.t (jump k 1)) (on-click f.t (jump k 2)))",
        ],
    )
    def test_the_source_written_in_another_way(self, view):
        compile_error(f"{self.SHAPES} {view}")

    @pytest.mark.parametrize(
        "view",
        [
            "(canvas v s (on-click c (jump k 1)) (on-click g[1] (jump k 2)))",
            "(canvas v s (on-click c (jump k 1)) (on-release g[0] (jump k 2)))",
            "(canvas v s (foreach i 2 (on-click g[i] (jump k i)) (on-click @'e-{i}' (jump k i))))",
            "(canvas v s (on-click m1.a (jump k 1)) (on-click m2.a (jump k 2)))",
            "(display v f (on-click f.t (jump k 1)) (on-click f.u (jump k 2)))",
        ],
    )
    def test_two_sources(self, view):
        accepted(f"{self.SHAPES} {view}")


@rule("dependencies", "stale-containers", "recompute-on-read")
class TestDependencies:
    def test_a_read_that_chooses_its_container(self):
        page = live(
            "(int side 0) (scene s (group g (circle a (x 1)) (circle b (x 2) (shift-x 10))))"
            "(point|none at g[side].pos)"
            "(func twice ((real x)) (* 2 (+ x a.x))) (real f (twice b.x)) (canvas v s)"
        )
        assert page.values("at", "f") == [[1, 0], 26]
        page["a.x"] = 3
        assert page.values("at", "f") == [[3, 0], 30]
        page["side"] = 1
        assert page["at"] == [12, 0]
        page["b.shift-x"] = 20
        assert page["at"] == [22, 0]
        page["g.shift-y"] = 3
        assert page["at"] == [22, 3]
        page["g.rotate"] = 90
        assert page["at"] == pytest.approx([0, 25])
        page["side"] = 7
        assert page["at"] is None

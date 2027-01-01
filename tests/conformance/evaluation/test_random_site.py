"""Conformance tests of the rule random-site (docs/spec/evaluation.md)."""

import pytest

from ..support import raw_mtpc
from ._shared import RAND, _sites, mtpc, obj, rule


@rule("random-site")
class TestRandomSite:
    def test_sites_count_from_0_in_the_order_of_the_text(self):
        d = mtpc(RAND + "(rand-seed s 1) (real a (rand)) (real b (rand)) (int c (rand-int 1 6))")
        assert _sites(d) == {"a": 0, "b": 1, "c": 2}

    def test_each_copy_of_a_foreach_has_its_own_site(self):
        d = mtpc(RAND + "(rand-seed s 1) (foreach i 3 (real @'k-{i}' (rand)))")
        assert _sites(d) == {"k-0": 0, "k-1": 1, "k-2": 2}

    def test_the_order_in_which_the_attributes_of_a_shape_are_written(self):
        d = mtpc(RAND + "(rand-seed sd 1) (scene s (circle c (r (rand 1 2)) (x (rand 0 5))))")
        c = obj(d, "c")["attrs"]
        assert (c["r"]["bound"][3], c["x"]["bound"][3]) == (0, 1)

    def test_a_call_in_the_arguments_of_another_call_comes_after_it(self):
        d = mtpc(RAND + "(rand-seed sd 1) (real v (rand (rand 0 1) 5))")
        outer = obj(d, "v")["value"]["bound"]
        inner = next(x for x in outer[5] if x[0] == "random")
        assert outer[3] == 0 and inner[3] == 1


def all_sites(src: str) -> list[int]:
    """The site of each random call that the .mtpc holds."""

    def found(x):
        if isinstance(x, dict):
            x = list(x.values())
        if isinstance(x, list):
            if x[:1] == ["random"]:
                yield x[3]
            for y in x:
                yield from found(y)

    return sorted(found(raw_mtpc(RAND + "(rand-seed sd 1) (real y 0) (real z 0) " + src)))


@rule("random-site")
class TestSitesInFunctions:
    def test_the_body_of_a_function_is_read_once_where_it_is_declared(self):
        src = "(real a (rand)) (func f ((int k)) (+ (rand) (rand))) (real b (f 1)) (real c (f 2))"
        assert all_sites(src + " (real d (rand))") == [0, 1, 2, 3]

    def test_a_fn_has_a_site_in_each_copy_of_a_foreach(self):
        src = "(foreach i 3 (list[real] @'k-{i}' (map {1 2} (fn j (rand)))))"
        assert all_sites(src + " (real d (rand))") == [0, 1, 2, 3]

    def test_a_fn_has_a_site_in_each_member_that_takes_a_default(self):
        fn = "(max (map {1 2} (fn j (rand 1 2))))"
        src = f"(scene s (group g (defaults (stroke-width {fn})) (circle a) (circle b)))"
        assert all_sites(src + " (real d (rand))") == [0, 1, 2]

    def test_a_function_that_is_a_movement_has_one_site_for_all_its_calls(self):
        src = "(func f ((real k)) (move y (to (rand)))) (button b (in-order (f 1) (f 2)))"
        assert all_sites(src + " (button c (f z)) (real d (rand))") == [0, 0, 0, 1]

    def test_the_copies_of_a_function_that_calls_itself_have_one_site(self):
        src = (
            "(scene s (circle a) (circle b)) (func[movement] f ((circle c) (int k)) (if (> k 0)"
            " (in-order (move c.x (to (rand))) (f c (- k 1))) (move c.x (to 0))))"
        )
        assert all_sites(src + "(button b1 (f a 2)) (button b2 (f b 2)) (real d (rand))") == [
            0,
            0,
            1,
        ]

    def test_each_copy_of_a_foreach_in_a_function_has_a_site(self):
        src = "(func f ((int k)) (in-order (foreach i 3 (move y (to (rand)))))) (button b (f 1))"
        assert all_sites(src + " (button c (f 2)) (real d (rand))") == [0, 0, 1, 1, 2, 2, 3]

    def test_a_let_of_a_function_that_is_a_movement_holds_one_value(self):
        src = "(func f ((int k)) (let ((a (rand))) (at-once (move y (to a)) (move z (to a)))))"
        assert all_sites(src + " (button b (f 1)) (real d (rand))") == [0, 0, 1]


@rule("random-site", "forms-evaluate-some-parts")
class TestALetAroundMovementsHoldsOneValue:
    BOTH = "(at-once (move y (to a)) (move z (to a)))"

    def test_in_an_animation(self):
        src = f"(animation go () (let ((a (rand))) {self.BOTH})) (button b (go)) (real d (rand))"
        assert all_sites(src) == [0, 0, 1]

    def test_in_each_use_of_an_animation(self):
        src = f"(animation go () (let ((a (rand))) {self.BOTH})) (button b (in-order (go) (go)))"
        assert all_sites(src + " (real d (rand))") == [0, 0, 1, 1, 2]

    def test_in_a_button(self):
        src = f"(button b (let ((a (rand))) {self.BOTH})) (real d (rand))"
        assert all_sites(src) == [0, 0, 1]

    @pytest.mark.parametrize("head", ["(animation go ()", "(func[movement] go ((int k))"])
    def test_around_a_foreach(self, head):
        use = "(go)" if "animation" in head else "(go 1)"
        src = f"{head} (let ((a (rand))) (in-order (foreach i 3 (move y (to (+ a i)))))))"
        assert all_sites(f"{src} (button b {use}) (real d (rand))") == [0, 0, 0, 1]

    def test_in_each_copy_of_a_foreach(self):
        each = f"(foreach i 2 (let ((a (rand))) {self.BOTH}))"
        assert all_sites(f"(button b (in-order {each})) (real d (rand))") == [0, 0, 1, 1, 2]

    def test_two_names_with_a_value_each(self):
        both = "(at-once (move y (to c)) (move z (to a)))"
        src = f"(button b (let ((a (rand)) (c (+ a (rand)))) {both}))"
        assert all_sites(src + " (real d (rand))") == [0, 0, 1, 2]

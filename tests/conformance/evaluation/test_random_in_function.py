"""Conformance tests of the rule random-in-function (docs/spec/evaluation.md)."""

import json

from ..live import live
from ..support import raw_mtpc
from ._shared import accepted, compile_error, drawn, numbers, pytest, random_hash, rule

RANDOM = "(import rand rand rand-int choice shuffled) (rand-seed s 7) "


def at(*values, site: int = 0, seed: int = 7) -> float:
    """What (rand) evaluates to in functions whose parameters have these values."""
    return drawn(seed, site, [n for v in values for n in numbers(v)])


@rule("random-in-function")
class TestTheParametersThatCount:
    def test_a_map_has_an_independent_value_for_each_item(self):
        page = live(RANDOM + "(list[real] v (map (range 0 200) (fn k (rand))))")
        assert page["v"] == [at(k) for k in range(200)]
        assert len(set(page["v"])) == 200

    def test_the_parameters_of_every_function_around_the_call_count(self):
        page = live(
            RANDOM
            + "(list[list[real]] v (map (range 0 10) (fn i (map (range 0 5) (fn j (rand))))))"
        )
        assert page["v"] == [[at(i, j) for j in range(5)] for i in range(10)]
        assert len({x for row in page["v"] for x in row}) == 50

    def test_a_call_of_a_declared_function_depends_on_its_own_arguments_alone(self):
        page = live(
            RANDOM + "(func toss () (rand)) (func toss-of ((int i)) (rand))"
            " (list[real] v (map (range 0 10) (fn i (toss))))"
            " (list[real] w (map (range 0 10) (fn i (toss-of i)))) (real x (toss-of 3))"
        )
        assert page["v"] == [random_hash(7, 0, 0) / 2**32] * 10
        assert page["w"] == [at(i, site=1) for i in range(10)]
        assert page["x"] == page["w"][3]

    def test_the_parameters_count_in_their_order(self):
        page = live(
            RANDOM + "(func f ((int i) (string t)) (rand)) (func g ((int i) (int j)) (rand))"
            " (real v (f 1 'a')) (real w (g 1 2)) (real x (g 2 1))"
        )
        assert page["v"] == at(1, "a")
        assert (page["w"], page["x"]) == (at(1, 2, site=1), at(2, 1, site=1))

    def test_a_let_and_a_container_do_not_count(self):
        page = live(
            RANDOM + "(real q 1) (func f ((int k)) (let ((a (* q k))) (+ a (rand)))) (real v (f 2))"
        )
        assert page["v"] == 2 + at(2)
        page["q"] = 5
        assert page["v"] == 10 + at(2)

    def test_the_default_of_a_parameter_counts(self):
        page = live(RANDOM + "(func f ((int k 4)) (rand)) (real v (f)) (real w (f 4))")
        assert page["v"] == page["w"] == at(4)

    def test_none_counts_and_the_call_is_not_none(self):
        page = live(RANDOM + "(func f ((int|none k)) (rand)) (real v (f none))")
        assert page["v"] == at(None)

    def test_two_calls_in_one_body_have_values_of_their_own(self):
        page = live(RANDOM + "(func f ((int k)) {(rand) (rand)}) (list[real] v (f 1))")
        assert page["v"] == [at(1), at(1, site=1)]


@rule("random-in-function")
class TestTheSeed:
    def test_a_new_seed_draws_every_value_again(self):
        page = live(RANDOM + "(list[real] v (map (range 0 20) (fn k (rand))))")
        page["s"] = 8
        assert page["v"] == [at(k, seed=8) for k in range(20)]
        page["s"] = 7
        assert page["v"] == [at(k) for k in range(20)]

    def test_a_longer_range_keeps_the_values_that_were_there(self):
        page = live(
            RANDOM + "(int n 5 (>= 0) (<= 200))"
            " (list[int] v (map (range 0 n) (fn k (rand-int 0 1)))) (slider t n (from 0) (to 200))"
        )
        before = page["v"]
        page["n"] = 200
        assert (len(before), page["v"][:5]) == (5, before)
        page["n"] = 5
        assert page["v"] == before


@rule("random-in-function")
class TestEachRandomFunction:
    def test_rand_int(self):
        page = live(RANDOM + "(list[int] v (map (range 0 50) (fn k (rand-int 1 6))))")
        assert page["v"] == [1 + int(at(k) * 6) for k in range(50)]

    def test_choice(self):
        page = live(RANDOM + "(list[string] v (map (range 0 50) (fn k (choice {'a' 'b' 'c'}))))")
        assert page["v"] == ["abc"[int(at(k) * 3)] for k in range(50)]

    def test_shuffled(self):
        page = live(RANDOM + "(list[list[int]] v (map (range 0 20) (fn k (shuffled {0 1 2 3 4}))))")

        def order(k):
            xs = list(range(5))
            for i in range(4, 0, -1):
                j = int(drawn(7, 0, numbers(k), i) * (i + 1))
                xs[i], xs[j] = xs[j], xs[i]
            return xs

        assert page["v"] == [order(k) for k in range(20)]


@rule("random-in-function")
class TestWhereAFunctionIsCalled:
    def test_where(self):
        page = live(RANDOM + "(list[int] v (where (range 0 40) (fn k (< (rand) 0.5))))")
        assert page["v"] == [k for k in range(40) if at(k) < 0.5]

    def test_sorted_with_a_key(self):
        page = live(RANDOM + "(list[int] v (sorted (range 0 20) (fn k (rand))))")
        assert page["v"] == sorted(range(20), key=at)

    def test_reduce(self):
        page = live(
            RANDOM + "(real v (reduce (range 0 4) 0.0 (fn ((real a) (int k)) (+ a (rand)))))"
        )
        total = 0.0
        for k in range(4):
            total += at(total, k)
        assert page["v"] == total

    def test_a_collect(self):
        page = live(RANDOM + "(list[real] v (collect ((i {0 1}) (j {0 1 2})) (rand)))")
        assert page["v"] == [at(i, j) for i in range(2) for j in range(3)]

    def test_each_copy_of_a_foreach_has_a_site_of_its_own(self):
        page = live(RANDOM + "(foreach i 3 (list[real] @'v-{i}' (map (range 0 4) (fn k (rand)))))")
        found = [page[f"v-{i}"] for i in range(3)]
        assert found == [[at(k, site=i) for k in range(4)] for i in range(3)]

    def test_each_shape_declared_with_a_motif_has_a_site_of_its_own(self):
        page = live(
            RANDOM
            + "(motif dot ((int n)) (circle c) (list[real] v (map (range 0 2) (fn k (rand)))))"
            " (scene sc (dot a (n 1)) (dot b (n 1)))"
        )
        assert page["a.v"] == [at(0), at(1)]
        assert page["b.v"] == [at(0, site=1), at(1, site=1)]

    def test_a_parametric_curve(self):
        page = live(RANDOM + "(scene sc (parametric p (range 0 1 (num 5)) (fn t [t (rand)])))")
        assert page["p.points"] == [[t / 4, at(t / 4)] for t in range(5)]

    def test_the_position_of_a_shape(self):
        page = live(
            RANDOM
            + "(func corner ((int k)) [(rand) (rand)]) (scene sc (circle c (pos (corner 3))))"
        )
        assert (page["c.x"], page["c.y"]) == (at(3), at(3, site=1))

    def test_a_function_given_to_another_function(self):
        page = live(
            RANDOM + "(func twice ((func[int real] g) (int k)) (+ (g k) (g (+ k 1))))"
            " (func f ((int k)) (rand)) (real v (twice f 1)) (real w (twice (fn k (rand)) 1))"
        )
        assert page["v"] == at(1) + at(2)
        assert page["w"] == at(1, site=1) + at(2, site=1)

    def test_a_starting_value_is_drawn_once(self):
        page = live(RANDOM + "(list[real] v free@(map (range 0 3) (fn k (rand))))")
        page["s"] = 8
        assert page["v"] == [at(k) for k in range(3)]

    @pytest.mark.parametrize(
        "src",
        [
            "(scene sc (foreach i (f 3) (circle_)))",
            "(readout r f'{(f 1)}')",
            "(scene sc (circle c) (circle|none d) (exists-when d (> (f 1) 3))) (canvas v sc)",
            "(slider t q (from 0) (to (f 1)))",
        ],
    )
    def test_other_places(self, src):
        accepted(RANDOM + "(real q 0) (func f ((int k)) (rand-int 1 6)) " + src)


@rule("random-in-function")
class TestAFunctionThatCallsItself:
    WALK = "(func[real] walk ((int n)) (if (<= n 0) 0 (+ (walk (- n 1)) (rand -1 1)))) "

    def test_each_step_has_a_value_of_its_own(self):
        page = live(
            RANDOM + self.WALK + "(int n 5 (>= 0) (<= 200)) (real v (walk n)) (real w (walk 5))"
        )
        total = 0.0
        for k in range(1, 6):
            total += 2 * at(k) - 1
        assert page["v"] == page["w"]
        assert page["v"] == pytest.approx(total, abs=1e-12)
        page["n"] = 6
        assert page["v"] == pytest.approx(total + 2 * at(6) - 1, abs=1e-12)

    def test_a_function_that_draws_until_a_value_is_large(self):
        src = "(func[int] tries ((int k)) (if (or (>= k 200) (> (rand) 0.9)) k (tries (+ k 1)))) "
        page = live(RANDOM + src + "(int v (tries 0))")
        assert page["v"] == next(k for k in range(200) if at(k) > 0.9)

    def test_a_function_that_calls_itself_twice(self):
        src = (
            "(func[real] tree ((int n) (int side)) (if (<= n 0) 0"
            " (+ (rand) (tree (- n 1) (* 2 side)) (tree (- n 1) (+ 1 (* 2 side)))))) "
        )
        page = live(RANDOM + src + "(int n 4 (>= 0) (<= 8)) (real v (tree n 1))")

        def tree(n, side):
            return 0 if n == 0 else at(n, side) + tree(n - 1, 2 * side) + tree(n - 1, 2 * side + 1)

        assert page["v"] == pytest.approx(tree(4, 1), abs=1e-12)

    def test_a_fn_in_it_reads_its_parameters(self):
        src = (
            "(func[real] f ((int n)) (if (<= n 0) 0"
            " (+ (f (- n 1)) (sum (map (range 0 2) (fn j (rand))))))) "
        )
        page = live(RANDOM + src + "(real v (f 3))")
        total = sum(at(n, j) for n in range(1, 4) for j in range(2))
        assert page["v"] == pytest.approx(total, abs=1e-12)


@rule("random-in-function")
class TestMovements:
    def test_a_function_that_evaluates_to_a_movement(self):
        page = live(
            RANDOM + "(real y 0) (real q 3) (func f ((real k)) (jump y (rand)))"
            " (button a (f 1)) (button b (f 2)) (button c (f q))"
        )
        for button, k in [("a", 1), ("b", 2), ("c", 3), ("a", 1)]:
            page.press(button)
            assert page["y"] == at(k)

    def test_a_let_holds_one_value(self):
        page = live(
            RANDOM + "(real y 0) (real z 0) (func f ((int k))"
            " (let ((a (rand))) (at-once (jump y a) (jump z a)))) (button b (f 1))"
        )
        page.press("b")
        assert page["y"] == page["z"] == at(1)

    def test_a_function_that_calls_itself_and_writes_to_a_shape(self):
        page = live(
            RANDOM + "(scene sc (circle a) (circle b)) (func[movement] f ((circle c) (int k))"
            " (if (> k 0) (in-order (jump c.x (+ c.x (rand))) (f c (- k 1))) (jump c.y 9)))"
            " (button to-a (f a 3)) (button to-b (f b 3))"
        )
        page.press("to-a")
        page.press("to-b")
        doc = raw_mtpc(RANDOM + "(scene sc (circle a) (circle b))")
        ids = {o["name"]: i for i, o in enumerate(doc["objects"])}
        for shape in "ab":
            around = [8, ids[shape]]
            steps = [drawn(7, 0, [*around, *numbers(k)]) for k in (3, 2, 1)]
            assert page[f"{shape}.x"] == pytest.approx(sum(steps), abs=1e-12)
        assert page["a.x"] != page["b.x"]

    def test_a_fn_given_to_a_function_that_calls_itself(self):
        page = live(
            RANDOM + "(func[movement] each ((func[int movement] f) (int k))"
            " (if (> k 0) (in-order (f k) (each f (- k 1))) (f 0))) (real y 0)"
            " (func go ((int m)) (each (fn ((int i)) (jump y (+ y (rand)))) 2))"
            " (button a (go 1)) (button b (go 2))"
        )
        page.press("a")
        first = sum(at(1, i) for i in range(3))
        assert page["y"] == pytest.approx(first, abs=1e-12)
        page.press("b")
        assert page["y"] == pytest.approx(first + sum(at(2, i) for i in range(3)), abs=1e-12)

    def test_a_fn_in_the_body_of_an_animation(self):
        page = live(
            RANDOM + "(real y 0) (animation go ((int m))"
            " (jump y (sum (map (range 0 3) (fn k (rand)))))) (button b (go 1))"
        )
        page.press("b")
        assert page["y"] == pytest.approx(sum(at(k) for k in range(3)), abs=1e-12)


@rule("random-in-function")
class TestIndependence:
    """Each test compares many values, so that a hash that puts neighbors close together fails."""

    N = 10_000

    @staticmethod
    def correlation(xs, ys):
        n = len(xs)
        a, b = sum(xs) / n, sum(ys) / n
        both = sum((x - a) * (y - b) for x, y in zip(xs, ys, strict=True))
        spread = sum((x - a) ** 2 for x in xs) * sum((y - b) ** 2 for y in ys)
        return both / spread**0.5

    def test_the_mean_of_many_tosses_is_near_one_half(self):
        page = live(RANDOM + f"(list[int] v (map (range 0 {self.N}) (fn k (rand-int 0 1))))")
        for seed in (0, 1, 7, 2**31):
            page["s"] = seed
            assert abs(sum(page["v"]) / self.N - 0.5) < 0.02

    def test_each_tenth_of_the_range_has_a_tenth_of_the_values(self):
        page = live(RANDOM + f"(list[int] v (map (range 0 {self.N}) (fn k (rand-int 0 9))))")
        found = page["v"]
        assert all(abs(found.count(d) - 1000) < 150 for d in range(10))

    @pytest.mark.parametrize("step", ["k", "(/ k 100)", "(- k)", "(* k 1024)"])
    def test_neighbors_are_not_correlated(self, step):
        page = live(
            RANDOM + "(func f ((real x)) [(rand) (rand)])"
            f" (list[point] v (map (range 0 {self.N}) (fn k (f {step}))))"
        )
        xs, ys = zip(*page["v"], strict=True)
        # Between k and k + 1, between k and k + 2, and between the two sites of one body.
        assert abs(self.correlation(xs[1:], xs[:-1])) < 0.04
        assert abs(self.correlation(xs[2:], xs[:-2])) < 0.04
        assert abs(self.correlation(xs, ys)) < 0.04

    def test_two_seeds_are_not_correlated(self):
        page = live(RANDOM + f"(list[real] v (map (range 0 {self.N}) (fn k (rand))))")
        before = page["v"]
        page["s"] = 8
        assert abs(self.correlation(before, page["v"])) < 0.04


FUNCTION = "(func f ((func[real real] g) (int k)) (g (rand)))"
MOVEMENT = "(func f ((movement m) (int k)) (if (> (rand) 0.5) m none))"


@rule("random-in-function")
class TestAParameterWithNoNumbers:
    @pytest.mark.parametrize(
        "src",
        [
            FUNCTION,
            MOVEMENT,
            "(func f ((ease e)) (e (rand)))",
            "(func f ((colormap m)) (m (rand)))",
            "(func f ((func[real real]|none g)) (rand))",
            "(func f ((func[real real] g)) (sum (map {1 2} (fn k (g (rand))))))",
            "(interface timed (nonneg duration)) (func f ((timed m)) (rand))",
            "(func f ((list[movement] ms)) (rand))",
        ],
    )
    def test_a_random_call_that_reads_it(self, src):
        compile_error(RANDOM + src)

    def test_a_random_call_in_a_function_of_its_own(self):
        page = live(
            RANDOM + "(func draw ((int k)) (rand))"
            " (func f ((func[real real] g) (int n)) (map (range 0 3) (fn k (g (draw k)))))"
            " (list[real] v (f (fn x (* 2 x)) 3))"
        )
        assert page["v"] == [2 * at(k) for k in range(3)]

    def test_a_function_with_such_a_parameter_and_no_random_call(self):
        accepted(RANDOM + "(func f ((func[real real] g) (real k)) (g k)) (real v (f sin (rand)))")


@rule("known-when-compiling")
class TestKnownOnlyWhileDrawing:
    @pytest.mark.parametrize(
        "src", ["(real v (f 1))", "(real v const@(f 1))", "(real v (sum (map {1 2} f)))"]
    )
    def test_a_call_of_a_function_that_draws_is_not_folded(self, src):
        doc = raw_mtpc(RANDOM + "(func f ((int k)) (rand)) " + src)
        (v,) = [o["value"] for o in doc["objects"] if o["name"] == "v"]
        assert "bound" in v or "const-from" in v


@rule("mtpc-random-values")
class TestInTheMtpc:
    def test_the_parameters_are_written_after_the_arguments(self):
        doc = raw_mtpc(RANDOM + "(list[int] v (map (range 0 9) (fn k (rand-int 0 1))))")
        (v,) = [o["value"] for o in doc["objects"] if o["name"] == "v"]
        fn = v["bound"][3][1]
        ((name, t),) = fn[2]
        assert fn[3][0] == "random" and len(fn[3]) == 7
        assert fn[3][6] == [["local", t, name]]

    def test_a_call_that_reads_no_parameter_has_no_such_array(self):
        doc = raw_mtpc(RANDOM + "(func f () (rand)) (real v (+ (rand) (f)))")
        text = json.dumps(doc)
        assert text.count('"random"') == 2
        assert len(doc["functions"][0]["body"]) == 6

"""Conformance tests of a function that calls itself and whose movement writes to a shape, or has a
time, that a parameter gives: one entry of functions for each combination of shapes and times with
which it is called (Rule mtpc-functions)."""

from mathterpiece.middle import copies as made_copies

from ._shared import accepted, compile_error, moves, mtpc, obj, pytest, rule, target

BEFORE = (
    "(real k 0) (real j 0) (bool on true) (int n 3 (>= 0) (<= 9)) (scene s (circle c) (circle d)"
    " (group g (circle a) (circle e)))\n"
)
TIME = "((real (>= 0)) t)"


def function(params: str, last: str, more: str) -> str:
    return f"(func[movement] f ((int i) {params}) (if (<= i 0) {last} {more}))\n"


def button(movement: str, function: str = "", before: str = BEFORE) -> str:
    return f"{before}{function}(button b {movement})"


def calls(e) -> list[int]:
    """The entries of functions that an expression calls, in the order written."""
    if isinstance(e, dict):
        return [i for x in e.values() for i in calls(x)]
    if not isinstance(e, list):
        return []
    here = [e[2]] if e[:1] == ["call"] and isinstance(e[2], int) else []
    return here + [i for x in e for i in calls(x)]


def copies(d: dict) -> list[tuple]:
    """For each entry of functions, the targets of its moves, their durations, and the entries that
    it calls."""
    return [
        (
            [".".join(filter(None, target(d, m))) for m in moves(f["body"])],
            [m["duration"] for m in moves(f["body"])],
            calls(f["body"]),
        )
        for f in d["functions"]
    ]


WRITES = function("(circle w)", "(move w.r (to 2))", "(f (- i 1) w)")
LASTS = function(TIME, "(move k (to 2) (duration t))", "(f (- i 1) t)")


@rule("mtpc-functions", "mtpc-calls", "mtpc-movements")
class TestAShapeThatAParameterGives:
    def test_the_parameter_is_passed_on(self):
        d = mtpc(button("(f n c)", WRITES))
        assert copies(d) == [(["c.r"], [None], [0])]
        assert [p[0].split("#")[0] for p in d["functions"][0]["params"]] == ["i", "w"]
        call = obj(d, "b")["effect"]
        assert (call[0], call[2], len(call[3])) == ("call", 0, 2)

    def test_another_shape_that_is_known(self):
        f = function(
            "(circle w)", "(move w.r (to 2))", "(in-order (move w.x (to i)) (f (- i 1) d))"
        )
        assert copies(mtpc(button("(f n c)", f))) == [
            (["c.r", "c.x"], [None] * 2, [1]),
            (["d.r", "d.x"], [None] * 2, [1]),
        ]

    def test_two_parameters_in_swapped_order(self):
        f = function(
            "(circle v) (circle w)",
            "(move w.r (to 2))",
            "(at-once (move v.x (to i)) (f (- i 1) w v))",
        )
        assert copies(mtpc(button("(f n c d)", f))) == [
            (["d.r", "c.x"], [None] * 2, [1]),
            (["c.r", "d.x"], [None] * 2, [0]),
        ]

    def test_a_default(self):
        f = function("(circle w c)", "(move w.r (to 2))", "(f (- i 1) w)")
        assert copies(mtpc(button("(f n)", f))) == [(["c.r"], [None], [0])]

    def test_calls_with_the_same_shape(self):
        d = mtpc(button("(f n c)", WRITES) + "(button b2 (f 2 c)) (button b3 (f n d))")
        assert [f["name"] for f in d["functions"]] == ["f", "f"]
        assert [obj(d, x)["effect"][2] for x in ("b", "b2", "b3")] == [0, 0, 1]

    def test_a_test_that_reads_the_shape(self):
        f = function("(circle w)", "(move w.r (to 2))", "(if (= w c) (f (- i 1) d) (f (- i 1) w))")
        assert copies(mtpc(button("(f n c)", f)))[-1] == (["d.r"], [None], [1, 1])

    @pytest.mark.parametrize(
        "use,made",
        [
            ("(let ((x c)) (f n x))", ["c.r"]),
            ("(in-order (foreach x {c d} (f n x)))", ["c.r", "d.r"]),
            ("(in-order (foreach i 2 (f n g.members[i])))", ["a.r", "e.r"]),
            ("(if on (f n c) (f n d))", ["c.r", "d.r"]),
            ("(go c)", ["c.r"]),
            ("(h c)", ["c.r"]),
            ("(again n c)", ["c.r"]),
        ],
    )
    def test_the_places_of_a_call(self, use, made):
        around = (
            "(animation go ((circle x)) (f n x)) (func[movement] h ((circle x)) (f 3 x))"
            "(func[movement] again ((int i) (circle x)) (if (<= i 0) (f 2 x) (again (- i 1) x)))\n"
        )
        d = mtpc(button(use, WRITES + around))
        written = {x[0][0]: x for x in copies(d) if x[0]}
        assert list(written) == made

    def test_the_shapes_of_a_motif(self):
        before = (
            "(int n 3 (>= 0) (<= 9)) (motif dot () (circle p) (circle q))"
            " (scene s (dot d1) (dot d2 (x 3)))\n"
        )
        views = (
            " (animation go ((circle x)) (f n x))"
            " (canvas v s (on-click d1.p (go d1.p)) (on-click d2.p (go d2.p)))"
        )
        d = mtpc(button("(f n d1.q)", WRITES, before) + views)
        assert sorted(x[0] for x in copies(d)) == [["p.r"], ["p.r"], ["q.r"]]
        ids = {m["target"][0][0] for f in d["functions"] for m in moves(f["body"])}
        assert len(ids) == 3

    @pytest.mark.parametrize(
        "param,written,given,made",
        [
            ("(group w)", "w.shift-x", "g", "g.shift-x"),
            ("(group w)", "w.members[0].opacity", "g", "a.opacity"),
            ("(list[circle] w)", "w[1].r", "{c d}", "d.r"),
            ("(circle|rect w)", "w.opacity", "c", "c.opacity"),
            ("(shape w)", "w.opacity", "d", "d.opacity"),
        ],
    )
    def test_the_types_of_a_parameter(self, param, written, given, made):
        f = function(param, f"(move {written} (to 1))", "(f (- i 1) w)")
        assert copies(mtpc(button(f"(f n {given})", f))) == [([made], [None], [0])]

    def test_a_foreach_over_the_members_of_a_parameter(self):
        last = "(at-once (foreach x w.members (move x.opacity (to 0.5))))"
        f = function("(group w)", last, "(f (- i 1) w)")
        assert copies(mtpc(button("(f n g)", f)))[0][0] == ["a.opacity", "e.opacity"]

    def test_a_seed(self):
        before = "(import rand rand next-seed) (rand-seed q 1) (int n 3 (>= 0) (<= 9))\n"
        f = function("(rand-seed w)", "(jump w (next-seed w))", "(f (- i 1) w)")
        assert copies(mtpc(button("(f n q)", f, before))) == [(["q"], [0], [0])]

    def test_a_movement(self):
        f = function("(circle w) (movement m)", "(at-once m (move w.r (to 2)))", "(f (- i 1) w m)")
        use = "(in-order (f n c (move k (to 3))) (f n c (move j (to n))))"
        assert copies(mtpc(button(use, f))) == [(["c.r"], [None], [0])]

    def test_a_shape_that_is_only_read(self):
        f = function("(circle w)", "(move k (to w.r))", "(f (- i 1) w)")
        d = mtpc(button("(in-order (f n c) (f n d) (f n (if on c d)))", f))
        assert [x[0] for x in copies(d)] == [["k"]]


@rule("mtpc-functions", "known-durations")
class TestATimeThatAParameterGives:
    def test_the_parameter_is_passed_on(self):
        d = mtpc(button("(f n 2)", LASTS) + "(button b2 (f n 3)) (button b3 (f 1 2.0))")
        assert copies(d) == [(["k"], [2], [0]), (["k"], [3], [1])]
        assert [obj(d, x)["effect"][2] for x in ("b", "b2", "b3")] == [0, 1, 0]

    def test_a_shape_and_a_time(self):
        f = function(
            f"(circle w) {TIME}", "(move w.r (to 2) (duration (* 2 t)))", "(f (- i 1) w t)"
        )
        use = "(in-order (f n c 1) (f n d 1) (f n c 2))"
        assert copies(mtpc(button(use, f))) == [
            (["c.r"], [2], [0]),
            (["d.r"], [2], [1]),
            (["c.r"], [4], [2]),
        ]

    @pytest.mark.parametrize(
        "last,member,value",
        [
            ("(with-lag (lag t) (move k (to 1)))", "lag", 2),
            ("(with-lag (defaults (lag t)) (move k (to 1)))", "defaults", 2),
            ("(with-lag (defaults (duration t)) (move k (to 1)))", "defaults", 2),
            ("(with-lag (rounds t) (move k (to 1) (duration 1)))", "rounds", 2),
        ],
    )
    def test_the_times_of_a_movement_group(self, last, member, value):
        f = function("((int (>= 1)) t)", last, "(f (- i 1) t)")
        d = mtpc(button("(f n 2)", f))
        (made,) = d["functions"]
        held = made["body"][3][2][member]
        assert value in (held.values() if isinstance(held, dict) else [held])

    def test_the_duration_of_a_movement(self):
        f = function(
            "(movement m)",
            "(at-once m (move j (to 1) (duration (or? m.duration 1))))",
            "(f (- i 1) m)",
        )
        d = mtpc(button("(f n (move k (to n) (duration 3)))", f))
        assert copies(d) == [(["j"], [3], [0])]

    def test_a_time_known_in_each_step(self):
        f = function("", "(move k (to 0))", "(in-order (move k (to 1) (duration i)) (f (- i 1)))")
        made = copies(mtpc(button("(f 2)", f)))
        assert made == [(["k"], [2], [1]), (["k"], [1], [2]), (["k"], [None], [])]
        compile_error(button("(f n)", f))

    @pytest.mark.parametrize("given", ["j", "(* 2 j)", "c.r"])
    def test_a_time_that_is_not_known_when_compiling(self, given):
        f = LASTS.replace(TIME, "(real t)").replace("(duration t)", "(duration (max 0 t))")
        accepted(button("(f n 1)", f))
        compile_error(button(f"(f n {given})", f))
        compile_error(button("(f n 1)", f.replace("(f (- i 1) t)", f"(f (- i 1) {given})")))
        compile_error(button("(f n 1)", f.replace("(f (- i 1) t)", "(f (- i 1) (* t i))")))

    @pytest.mark.parametrize("step", ["(/ t 2)", "(+ t 1)", "(* t 3)"])
    def test_a_time_that_changes_at_each_step(self, step):
        f = LASTS.replace("(f (- i 1) t)", f"(f (- i 1) {step})")
        compile_error(button("(f n 2)", f))

    def test_a_movement_that_lasts_longer_with_more_steps(self):
        more = "(in-order (move j (to i) (duration t)) (f (- i 1) t))"
        f = LASTS.replace("(f (- i 1) t)", more)
        compile_error(button("(f n 2)", f))
        accepted(button("(f n 0)", f))

    def test_a_time_that_changes_and_does_not_change_the_duration(self):
        # No call goes deeper than max-call-depth, so the copies end there.
        more = "(at-once (move j (to i) (duration 5)) (f (- i 1) (/ t 2)))"
        last = "(at-once (move j (to 0) (duration 5)) (move k (to 2) (duration t)))"
        source = button("(f n 2)", function(TIME, last, more))
        made = copies(mtpc(source))
        assert [x[1][1] for x in made[:4]] == [2, 1, 0.5, 0.25]
        assert len(made) == 256
        # A second call that starts one step later reaches one step further.
        d = mtpc(source + "(button b2 (f n 1))")
        assert len(d["functions"]) == 257


@rule("writable-targets")
class TestAShapeThatIsNotKnown:
    @pytest.mark.parametrize("given", ["(if on c d)", "g.members[(min n 1)]"])
    @pytest.mark.parametrize("use", ["(f n {})", "(in-order (f n c) (f n {}))", "(go {})"])
    def test_a_shape_known_only_while_drawing(self, given, use):
        go = "(animation go ((circle x)) (f n x))\n"
        accepted(button(use.format("c"), WRITES + go))
        compile_error(button(use.format(given), WRITES + go))

    def test_a_step_with_a_shape_known_only_while_drawing(self):
        compile_error(button("(f n c)", WRITES.replace("(- i 1) w", "(- i 1) (if on w d)")))
        accepted(button("(f n c)", WRITES.replace("(- i 1) w", "(- i 1) (if true w d)")))


@rule("identity", "equality-by-content", "mtpc-functions")
class TestTheFunctionIsOneObject:
    F = WRITES + "(func[movement] h ((int i) (circle w)) (move k (to i)))\n"

    def test_two_references_to_the_function(self):
        same = "(bool same (= f f)) (bool other (= f h)) (string x f.name)"
        d = mtpc(button("(in-order (f n c) (f n d))", self.F) + same)
        assert [list(obj(d, x)["value"].values())[1] for x in ("same", "other", "x")] == [
            True,
            False,
            "f",
        ]

    def test_a_reference_chosen_while_drawing(self):
        d = mtpc(button("(in-order (f n c) (f n d))", self.F) + "(bool same (= (if on f h) f))")
        chosen, name = obj(d, "same")["value"]["bound"][3]
        assert chosen[3] == name and name[0] == "function"
        assert d["functions"][name[2]]["name"] == "f"

    def test_a_function_passed_to_a_function(self):
        run = "(func[movement] run ((func[int circle movement] p) (circle x)) (p 2 x))\n"
        d = mtpc(button("(in-order (run f c) (run f d))", self.F + run))
        assert [x[0] for x in copies(d)] == [["c.r"], ["d.r"]]

    def test_a_function_passed_to_a_function_that_calls_itself(self):
        run = (
            "(func[movement] run ((int i) (func[int circle movement] p) (circle x))"
            " (if (<= i 0) (p 2 x) (run (- i 1) p x)))\n"
        )
        d = mtpc(button("(in-order (run n f c) (run n f d))", self.F + run))
        assert [x[0] for x in copies(d) if x[0]] == [["c.r"], ["d.r"]]


@rule("mtpc-functions")
class TestTheNumberOfCopies:
    def test_a_function_that_needs_no_copies(self):
        f = function("(circle w)", "(move k (to w.r))", "(f (- i 1) w)")
        assert len(mtpc(button("(in-order (f n c) (f n d))", f))["functions"]) == 1

    def test_too_many_copies(self, monkeypatch):
        more = "(at-once (move j (to i) (duration 5)) (f (- i 1) (/ t 2)) (f (- i 1) (/ t 3)))"
        last = "(at-once (move j (to 0) (duration 5)) (move k (to 2) (duration t)))"
        monkeypatch.setattr(made_copies, "RANGE_ITEMS", 50)
        compile_error(button("(f n 2)", function(TIME, last, more)))
        accepted(button("(f n 2)", LASTS))

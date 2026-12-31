"""Conformance tests of a function that calls itself and whose movement writes to a shape, or has a
time, that a parameter gives: one entry of functions for each combination of shapes and times with
which it is called (Rule mtpc-functions)."""

from mathterpiece.middle import copies as made_copies

from ._shared import accepted, compile_error, moves, mtpc, obj, pytest, rule, target, value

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

    @rule("mtpc-controls")
    def test_the_canvases_that_show_a_shape_written_by_a_call_in_a_let(self):
        f = function("(circle w)", "(move w.r (to 2))", "(let ((m (- i 1))) (f m d))")
        d = mtpc(button("(let ((x c)) (f n x))", f) + " (canvas v c) (canvas u d) (canvas t a)")
        assert [d["objects"][i]["name"] for i in obj(d, "b")["canvases"]] == ["v", "u"]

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
        # The prover proves a depth of 10 with n at most 9, so the copies end there.
        more = "(at-once (move j (to i) (duration 5)) (f (- i 1) (/ t 2)))"
        last = "(at-once (move j (to 0) (duration 5)) (move k (to 2) (duration t)))"
        source = button("(f n 2)", function(TIME, last, more))
        made = copies(mtpc(source))
        assert [x[1][1] for x in made[:4]] == [2, 1, 0.5, 0.25]
        assert len(made) == 10
        # A second call that starts one step later reaches one step further.
        d = mtpc(source + "(button b2 (f n 1))")
        assert len(d["functions"]) == 11

    def test_the_defaults_of_the_group_around_a_call(self):
        more = "(if (= i 1) (move w.r (to 1)) (f (- i 1) w))"
        f = function("(circle w)", "(at-once (move w.r (to 2)))", more)
        accepted(button("(f n c)", f))
        accepted(button("(with-lag (defaults (duration 3) (lag 2)) (f n c))", f))

    def test_a_movement_that_a_let_names(self):
        f = function("(movement m)", "m", "(f (- i 1) m)")
        both = "(at-once m (move j (to 1) (duration (or? m.duration 1))))"
        d = mtpc(button(f"(f n (let ((m (move k (to 1) (duration 3)))) {both}))", f))
        assert [m["duration"] for m in moves(obj(d, "b")["effect"])] == [3, 3]


FEW = BEFORE.replace("(<= 9)", "(<= 1)").replace("(int n 3", "(int n 1")
CHANGES = "(f (- i 1) (* t 2))"


@rule("mtpc-functions", "call-depth-proof")
class TestStepsThatCannotHappen:
    INDEX = function("(list[circle] w) (int m)", "(move w[m].r (to 1))", "(f (- i 1) w (+ m 1))")

    @pytest.mark.parametrize("use", ["(f n {c d} 0)", "(f 1 {c d} 0)", "(h n)", "(run f {c d})"])
    def test_an_index_that_changes_at_each_step(self, use):
        around = (
            "(func[movement] h (((int (<= 1)) i)) (f i {c d} 0)) (func[movement] run"
            " ((func[int list[circle] int movement] p) (list[circle] w)) (p n w 0))\n"
        )
        made = copies(mtpc(button(use, self.INDEX + around, FEW)))
        assert [x[0] for x in made] == [["c.r"], ["d.r"]]

    @rule("writable-targets")
    def test_an_index_past_the_end_in_a_step_that_can_happen(self):
        compile_error(button("(f n {c d} 0)", self.INDEX))

    def test_a_call_in_a_function_that_calls_itself(self):
        again = (
            "(func[movement] again ((int i)) (if (<= i 0) (move k (to 1))"
            " (at-once (f i {c d} 0) (again (- i 1)))))\n"
        )
        made = copies(mtpc(button("(again n)", self.INDEX + again, FEW)))
        assert [x[0] for x in made if x[0] != ["k"]] == [["c.r"], ["d.r"]]

    @rule("known-durations")
    def test_branches_that_differ_only_in_a_step_that_cannot_happen(self):
        f = function(TIME, "(at-once (wait 5) (move k (to 2) (duration t)))", CHANGES)
        # The steps last 5 seconds with a t of 1, 2 and 4, and 8 seconds with a t of 8.
        accepted(button("(f n 1)", f, FEW))
        accepted(button("(f n 1)", f, FEW.replace("(<= 1)", "(<= 2)")))
        compile_error(button("(f n 1)", f, FEW.replace("(<= 1)", "(<= 3)")))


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


@rule("mtpc-functions", "mtpc-movements")
class TestAFunctionWrittenInPlace:
    AROUND = (
        "(func[movement] run ((int i) (func[circle movement] p) (circle x))"
        " (if (<= i 0) (p x) (run (- i 1) p x)))\n"
        "(func[movement] once ((func[circle movement] p) (circle x)) (p x))\n"
    )
    WRITE = "(fn ((circle y)) (move y.r (to 3)))"

    @pytest.mark.parametrize("use", [f"(run n {WRITE} c)", f"(run 2 {WRITE} c)"])
    def test_passed_to_a_function_that_calls_itself(self, use):
        assert [x[0] for x in copies(mtpc(button(use, self.AROUND)))] == [["c.r"]]

    @pytest.mark.parametrize("place", [f"(once {WRITE} c)", "(once (fn ((circle y)) (f 2 y)) c)"])
    def test_passed_to_a_function_that_does_not_call_itself(self, place):
        d = mtpc(button(place, WRITES + self.AROUND))
        effect = obj(d, "b")["effect"]
        written = moves(effect) or [m for f in d["functions"] for m in moves(f["body"])]
        assert [target(d, m) for m in written] == [("c", "r")]

    @pytest.mark.parametrize("run", ["once", "run 1"])
    def test_one_that_reads_a_parameter_of_a_function_around_it(self, run):
        place = "(fn ((circle y)) (move y.r (to i)))"
        go = f"(func[movement] go ((int i) (circle x)) ({run} {place} x))"
        d = mtpc(button("(go n c)", self.AROUND + go))
        (written,) = moves(obj(d, "b")["effect"]) or moves(d["functions"][0]["body"])
        assert target(d, written) == ("c", "r")
        assert written["to"] == ["read", "int", d["names"]["n"], None]

    def test_one_that_writes_to_no_parameter_is_passed_while_drawing(self):
        both = (
            "(func[movement] run ((int i) (func[int movement] p) (circle x))"
            " (if (<= i 0) (at-once (p 1) (move x.r (to 2))) (run (- i 1) p x)))\n"
            "(func[movement] go ((int i) (circle x)) (if (<= i 0) (move x.y (to 1))"
            " (at-once (run 1 (fn ((int y)) (move k (to (+ y i)))) x) (go (- i 1) x))))\n"
        )
        source = button("(go n c)", both)
        accepted(source)
        made = copies(mtpc(source))
        assert [x[0] for x in made] == [["c.y", "k"], ["c.r"]]

    def test_the_times_of_two_functions(self):
        run = (
            "(func[movement] run ((int i) (func[real movement] p))"
            " (if (<= i 0) (p 2) (at-once (p 1) (run (- i 1) p))))\n"
        )
        place = "(fn ((real t)) (move {} (to 3) (duration (max 0 (* {} t)))))"
        use = f"(in-order (run n {place.format('k', 1)}) (run n {place.format('j', 2)}))"
        made = copies(mtpc(button(use, run)))
        assert [x[:2] for x in made] == [(["k", "k"], [2, 1]), (["j", "j"], [4, 2])]

    @rule("known-durations")
    def test_steps_that_last_longer(self):
        run = (
            "(func[movement] run ((int i) (func[real movement] p))"
            " (if (<= i 0) (p 2) (in-order (p 1) (run (- i 1) p))))\n"
        )
        compile_error(button("(run n (fn ((real t)) (move k (to 3) (duration (max 0 t)))))", run))

    def test_two_functions(self):
        other = self.WRITE.replace("y.r", "y.x")
        use = f"(in-order (run n {self.WRITE} c) (run n {other} c))"
        assert [x[0] for x in copies(mtpc(button(use, self.AROUND)))] == [["c.r"], ["c.x"]]


@rule("writable-targets")
class TestAFunctionThatIsNotKnown:
    AROUND = TestAFunctionWrittenInPlace.AROUND
    H = "(func[movement] h ((circle y)) (move y.x (to 3)))\n"
    G = "(func[movement] g2 ((circle y)) (move y.r (to 3)))\n"

    @pytest.mark.parametrize("run", ["once", "run n"])
    def test_a_function_chosen_while_drawing(self, run):
        accepted(button(f"({run} (if true h g2) c)", self.H + self.G + self.AROUND))
        compile_error(button(f"({run} (if on h g2) c)", self.H + self.G + self.AROUND))

    def test_a_function_that_reads_a_parameter_of_a_copy(self):
        place = "(fn ((circle y)) (move y.r (to i)))"
        go = "(func[movement] go ((int i)) (if (<= i 0) ({} c) (go (- i 1))))\n"
        accepted(button("(go n)", self.AROUND + go.format(f"run 1 {place}")))
        accepted(button("(go n)", self.AROUND + go.format(f"once {place}")))


class TestFunctionsThatDoNotCallThemselves:
    """What the same steps of the compiler do for the other functions and movements."""

    @rule("writable-targets")
    @pytest.mark.parametrize(
        "use", ["(move g.members[n].r (to 2))", "(go g.members[n])", "(h g.members[n])"]
    )
    def test_a_member_at_an_index_known_only_while_drawing(self, use):
        around = (
            "(animation go ((circle x)) (move x.r (to 2)))"
            " (func[movement] h ((circle x)) (move x.r (to 2)))\n"
        )
        accepted(button(use.replace("[n]", "[1]"), around, FEW))
        compile_error(button(use, around, FEW))

    @rule("known-durations")
    def test_the_rounds_of_a_parameter(self):
        body = "(with-lag (rounds t) (move k (to 1) (duration 1)))"
        h = f"(func[movement] h (((int (>= 1)) t)) {body})\n"
        assert obj(mtpc(button("(h 3)", h)), "b")["effect"][2]["rounds"] == 3
        compile_error(button("(h (max n 1))", h))

    @rule("mtpc-controls")
    def test_a_test_that_compares_a_shape(self):
        body = "(if (= w none) (move k (to 3)) (move c.r (to 4)))"
        h = f"(func[movement] h ((circle|none w)) {body})\n"
        d = mtpc(button("(h c)", h) + "(canvas v c) (canvas u d)")
        assert [d["objects"][i]["name"] for i in obj(d, "b")["canvases"]] == ["v"]

    @rule("mtpc-movements")
    def test_a_function_passed_to_a_function(self):
        around = (
            "(func[movement] h ((circle y)) (move y.r (to 3)))"
            " (func[movement] once ((func[circle movement] p) (circle x)) (p x))\n"
        )
        d = mtpc(button("(once h c)", around))
        assert [target(d, m) for m in moves(obj(d, "b")["effect"])] == [("c", "r")]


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


HALVES = function(TIME, "(move k (to 2) (duration t))", "(f (- i 1) (/ t 2))")


@rule("known-durations", "mtpc-functions", "check-bodies-once")
class TestATimeThatChangesAtEachStep:
    """The number of steps is known when compiling, so each time is too."""

    def test_the_time_of_the_last_step(self):
        d = mtpc(button("(f 3 2)", HALVES))
        assert copies(d) == [([], [], [1]), ([], [], [2]), ([], [], [3]), (["k"], [0.25], [])]
        assert obj(d, "b")["effect"][2] == 0

    @rule("movement-duration")
    @pytest.mark.parametrize("steps, lasts", [(0, 2), (1, 1), (3, 0.25)])
    def test_the_duration_of_the_call(self, steps, lasts):
        source = button(f"(f {steps} 2)", HALVES)
        accepted(source)
        assert value(f"{source} (real sum (. (f {steps} 2) 'duration'))", "sum") == lasts

    def test_a_number_of_steps_known_only_while_drawing(self):
        compile_error(button("(f n 2)", HALVES))
        compile_error(button("(in-order (f 3 2) (f n 2))", HALVES))
        compile_error(button("(f 3 (max 0 j))", HALVES))
        accepted(button("(f n 0)", HALVES))

    def test_steps_one_after_another(self):
        more = "(in-order (move j (to i) (duration t)) (f (- i 1) (/ t 2)))"
        d = mtpc(button("(f 2 2)", HALVES.replace("(f (- i 1) (/ t 2))", more)))
        assert copies(d) == [(["j"], [2], [1]), (["j"], [1], [2]), (["k"], [0.5], [])]

    def test_a_time_that_does_not_change_and_a_longer_movement(self):
        more = "(in-order (move j (to i) (duration t)) (f (- i 1) t))"
        f = HALVES.replace("(f (- i 1) (/ t 2))", more)
        d = mtpc(button("(f 2 2)", f))
        assert [x[:2] for x in copies(d)] == [(["j"], [2]), (["j"], [2]), (["k"], [2])]
        assert value(button("(f 2 2)", f) + "(real sum (. (f 2 2) 'duration'))", "sum") == 6
        compile_error(button("(f n 2)", f))

    @pytest.mark.parametrize(
        "param, last, change, member, value",
        [
            (TIME, "(move k (to 1) (lag t))", "(/ t 2)", "lag", 0.5),
            (TIME, "(with-lag (lag t) (move k (to 1)))", "(/ t 2)", "lag", 0.5),
            (
                "((int (>= 1)) t)",
                "(with-lag (rounds t) (move k (to 1) (duration 1)))",
                "(+ t 1)",
                "rounds",
                4,
            ),
        ],
    )
    def test_a_lag_and_rounds(self, param, last, change, member, value):
        f = function(param, last, f"(at-once (wait 1) (f (- i 1) {change}))")
        *_, end = mtpc(button("(f 2 2)", f))["functions"]
        assert end["body"][2][member] == value
        compile_error(button("(f n 2)", f))

    @pytest.mark.parametrize(
        "use", ["(h 3)", "(o 3)", "(go 3)", "(at-once (foreach m {3} (f m 2)))"]
    )
    def test_the_places_of_a_call(self, use):
        around = (
            "(func[movement] h (((int (<= 9)) m)) (f m 2)) (animation o (((int (<= 9)) m)) (f m 2))"
            " (func[movement] go ((int m)) (if (<= m 0) (f 3 2) (go (- m 1))))\n"
        )
        made = copies(mtpc(button(use, HALVES + around)))
        assert [x[1] for x in made if x[0]] == [[0.25]]
        compile_error(button(use.replace("3", "n"), HALVES + around)) if use != "(go 3)" else None

    def test_two_calls(self):
        d = mtpc(button("(in-order (f 1 2) (f 1 4) (f 1 2))", HALVES))
        lasts = [x[1] for x in copies(d) if x[0]]
        assert lasts == [[1], [2]]

    @rule("movements-at-once")
    def test_the_writes_of_each_step(self):
        two = "(at-once (f 3 2) (in-order (wait {}) (move k (to 1))))"
        accepted(button(two.format("0.25"), HALVES))
        compile_error(button(two.format("0.2"), HALVES))

    @rule("writable-targets")
    def test_an_index_that_changes_at_each_step(self):
        f = function("(list[circle] w) (int m)", "(move w[m].r (to 1))", "(f (- i 1) w (+ m 5))")
        made = copies(mtpc(button("(f 1 {c d} -4)", f)))
        assert [x[0] for x in made if x[0]] == [["d.r"]]


@rule("mtpc-functions", "mtpc-calls")
class TestAFunctionThatReadsAParameterOfACopy:
    """An fn that reads a parameter of the function around it is passed from one function that calls
    itself to another. The entry of the second has a parameter more, with the value of the first."""

    RUN = (
        "(func[movement] run ((int i) (func[circle movement] p) (circle x))"
        " (if (<= i 0) (p x) (run (- i 1) p x)))\n"
    )
    GO = "(func[movement] go ((int m)) (if (<= m 0) {} (go (- m 1))))\n"

    def entry(self, d: dict, name: str) -> dict:
        return [f for f in d["functions"] if f["name"] == name and moves(f["body"])][0]

    @pytest.mark.parametrize("steps", ["1", "n"])
    def test_the_value_is_passed_on(self, steps):
        go = self.GO.format(f"(run {steps} (fn ((circle y)) (move y.r (to m))) c)")
        source = button("(go n)", self.RUN + go)
        accepted(source)
        d = mtpc(source)
        run = self.entry(d, "run")
        assert [p[0].split("#")[0] for p in run["params"]] == ["i", "p", "x", "m"]
        (move,) = moves(run["body"])
        assert target(d, move) == ("c", "r")
        assert move["to"][2] == run["params"][3][0]
        # The call of itself passes the value on too.
        again = [c for c in found_calls(run["body"])]
        assert [c[3][3][2] for c in again] == [run["params"][3][0]]

    def test_two_values(self):
        place = "(fn ((circle y)) (at-once (move y.r (to m)) (move y.x (to u))))"
        go = self.GO.replace("((int m))", "((int m) (real u))").replace(
            "(- m 1)", "(- m 1) (+ u m)"
        )
        source = button("(go n j)", self.RUN + go.format(f"(run 1 {place} c)"))
        accepted(source)
        params = self.entry(mtpc(source), "run")["params"]
        assert sorted(p[0].split("#")[0] for p in params[3:]) == ["m", "u"]

    def test_the_name_of_a_let(self):
        place = "(fn ((circle y)) (move y.r (to u)))"
        go = self.GO.format(f"(let ((u (+ m n))) (run 1 {place} c))")
        source = button("(go n)", self.RUN + go)
        accepted(source)
        params = self.entry(mtpc(source), "run")["params"]
        assert [p[0].split("#")[0] for p in params[3:]] == ["m"]

    def test_a_function_that_wraps_the_one_that_it_is_given(self):
        run = (
            "(func[movement] run ((int i) (func[circle movement] p) (circle x))"
            " (if (<= i 0) (p x) (run (- i 1)"
            " (fn ((circle y)) (in-order (move k (to i)) (p y))) x)))\n"
        )
        source = button("(run 2 (fn ((circle y)) (move y.r (to 3))) c)", run)
        accepted(source)
        d = mtpc(source)
        last = [f for f in d["functions"] if ["c.r"] == copies({**d, "functions": [f]})[0][0][-1:]]
        reads = [m["to"] for m in moves(last[-1]["body"])]
        names = [p[0] for p in last[-1]["params"]]
        # Each step wrote its own i, and each has a name of its own.
        written = [e[2] for e in reads if e[0] == "local"]
        assert len(written) == len(set(written)) and set(written) <= set(names)

    @rule("known-durations")
    def test_a_time_that_reads_the_parameter(self):
        place = "(fn ((circle y)) (move y.r (to 1) (duration (max 0 m))))"
        go = self.GO.format(f"(run 1 {place} c)")
        accepted(button("(go 2)", self.RUN + go))
        compile_error(
            button(
                "(go n)",
                self.RUN + go.replace("(<= m 0)", "(<= m 1)").replace("(- m 1)", "(- m 2)"),
            )
        )


def found_calls(e) -> list:
    """Each call of an entry of functions in an expression."""
    if isinstance(e, dict):
        return [c for x in e.values() for c in found_calls(x)]
    if not isinstance(e, list):
        return []
    here = [e] if e[:1] == ["call"] and isinstance(e[2], int) else []
    return here + [c for x in e for c in found_calls(x)]


@rule("writable-targets")
class TestAFunctionPassedToMap:
    def test_a_function_that_calls_itself_is_as_any_other(self):
        once = "(func[movement] h ((circle w)) {})"
        source = "(list[movement] ms (map {{c d}} h)) (button b ms[0])"
        for body in ("(move w.r (to 2))", "(if true (move w.r (to 2)) (h w))"):
            compile_error(BEFORE + once.format(body) + source.format())
        for body in ("(move k (to w.r))", "(if true (move k (to w.r)) (h w))"):
            accepted(BEFORE + once.format(body) + source.format())

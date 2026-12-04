"""Conformance tests of the rule jumper-signatures (docs/spec/controls.md)."""

from ._shared import accepted, mtpc, obj, pytest, refused, rule

SCENE = "(scene s (circle c (r 1)) (arc a (r 1)) (group g (circle d (r 1)))) "


@rule("jumper-signatures")
class TestTheTargetOfADial:
    @pytest.mark.parametrize(
        "declared",
        [
            "(angle k 0)",
            "((modular real 0 1) k 0)",
            "((modular int 0 12) k 0)",
            "(type hour (modular int 0 12)) (hour k 0)",
        ],
    )
    def test_a_modular_type(self, declared):
        accepted(f"{declared} (dial s k)")

    @pytest.mark.parametrize(
        "declared",
        [
            "(real k 0)",
            "(int k 0)",
            "(ratio k 1/2)",
            "(real k 0 (>= 0) (<= 360))",
            "(string k 'a')",
            "(bool k true)",
            "(point k [0 0])",
            "(list[real] k {0 1})",
            "(angle|none k none)",
        ],
    )
    def test_any_other_type(self, declared):
        refused(f"{declared} (dial s k)", "jumper-signatures")

    @pytest.mark.parametrize("target", ["c.rotate", "a.from", "g.rotate", "c.r"])
    def test_an_attribute_of_a_shape_that_is_a_real(self, target):
        refused(f"{SCENE}(dial t {target})", "jumper-signatures")

    def test_a_target_in_a_foreach(self):
        src = "(foreach i 2 ({} (name f'k{{i}}') 0) (dial (name f'd{{i}}') (name f'k{{i}}')))"
        accepted(src.format("angle"))
        refused(src.format("real"), "jumper-signatures")


REALS = "(real k 0) (real j 1) (angle t 0) (string w 'a') (bool b true) (list[string] ws {}) "

# The required arguments of each jumper.
JUMPERS = {
    "slider": ["k", "(from 0)", "(to 1)"],
    "range-slider": ["k", "j", "(from 0)", "(to 1)"],
    "dial": ["t"],
    "number-field": ["k"],
    "text-field": ["w"],
    "toggle": ["b"],
    "select": ["w", "(opt 'a')"],
    "multi-select": ["ws", "(opt 'a')"],
}


@rule("jumper-signatures")
class TestRequiredArguments:
    @pytest.mark.parametrize("kind", JUMPERS)
    def test_every_required_argument(self, kind):
        accepted(f"{REALS}({kind} s {' '.join(JUMPERS[kind])})")

    @pytest.mark.parametrize(
        "kind, k", [(kind, k) for kind, args in JUMPERS.items() for k in range(len(args))]
    )
    def test_one_left_out(self, kind, k):
        args = JUMPERS[kind][:k] + JUMPERS[kind][k + 1 :]
        refused(f"{REALS}({kind} s {' '.join(args)})", "jumper-signatures")

    @pytest.mark.parametrize("kind", JUMPERS)
    @pytest.mark.parametrize("args", ["", "(label 'a')", "(active false)", "doc@'a'", "(<= k 1)"])
    def test_all_left_out(self, kind, args):
        refused(f"{REALS}({kind} s {args})", "jumper-signatures")

    def test_a_guard_is_not_the_high_of_a_range_slider(self):
        refused(f"{REALS}(range-slider s k (from 0) (to 1) (<= k 1))", "jumper-signatures")

    @pytest.mark.parametrize("args", ["(from) (to 1)", "(from 0) (to)"])
    def test_a_required_named_argument_with_no_value(self, args):
        refused(f"{REALS}(slider s k {args})", "jumper-signatures")

    def test_in_a_foreach(self):
        src = "(foreach i 2 (real (name f'k{i}') 0) (slider (name f's{i}') TARGET (from 0) (to 1)))"
        accepted(src.replace("TARGET", "(name f'k{i}')"))
        refused(src.replace("TARGET", ""), "jumper-signatures")


POINTS = (
    "(point pt [0 0]) (record rc (point v [0 0])) (foreach i 2 (point @'p-{i}' [0 0]))"
    " (scene s (circle c (r 1)))"
)


@rule("jumper-signatures")
class TestTheTargetInTheMtpc:
    @pytest.mark.parametrize(
        "target, owner, rest",
        [
            ("pt.x", "pt", [None, 0]),
            ("pt[0]", "pt", [None, 0]),
            ("pt[1]", "pt", [None, 1]),
            ("pt[-1]", "pt", [None, 1]),
            ("(. pt (- 2 2))", "pt", [None, 0]),
            ("@'p-{1}'.x", "p-1", [None, 0]),
            ("@'p-{1}'[1]", "p-1", [None, 1]),
            ("rc.v.y", "rc.v", [None, 1]),
            ("rc.v[0]", "rc.v", [None, 0]),
            ("c.pos[0]", "c", ["x"]),
        ],
    )
    def test_the_x_and_the_y_of_a_point(self, target, owner, rest):
        # The x and the y of a point variable are its items 0 and 1 (docs/spec/compiled-format.md).
        d = mtpc(
            f"{POINTS}(slider w {target} (from 0) (to 1)) (button b (move {target} (to 1)))"
            f" (range-slider rs {target} pt.x (from 0) (to 1))"
        )
        where = [d["names"][owner], *rest]
        assert obj(d, "w")["target"] == where
        assert obj(d, "rs")["low"] == where
        (moves,) = [o["steps"] for o in d["objects"] if o["kind"] == "animation"]
        assert moves[1] == where

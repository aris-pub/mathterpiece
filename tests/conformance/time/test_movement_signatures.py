"""Conformance tests of the rule movement-signatures (docs/spec/time.md)."""

from ._shared import (
    SCENE,
    accepted,
    button,
    compile_error,
    effect,
    moves,
    mtpc,
    pytest,
    rejected,
    rule,
    target,
)

GROW = "(movement grow c.r (to 2) (duration 1))\n"


@rule("movement-signatures")
class TestMovementSignatures:
    def test_movement_declares_a_named_movement(self):
        d = mtpc(button("grow", SCENE + GROW))
        assert effect(d)[0] == "object"
        (step,) = moves(d["objects"][effect(d)[2]]["value"])
        assert target(d, step) == ("c", "r")
        assert step["duration"] == 1
        assert step["to"][2] == 2

    def test_movement_is_a_top_level_form(self):
        accepted(SCENE + GROW)
        rejected("(scene s (circle c (r 1)) (movement grow c.r (to 2) (duration 1)))")

    def test_movement_takes_a_name_and_a_target(self):
        accepted(SCENE + GROW)
        compile_error(SCENE + "(movement c.r (to 2) (duration 1))")

    def test_a_movement_to_none(self):
        accepted("(movement pause none (duration 1))")

    def test_move_results_in_a_movement_with_no_name(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert target(d, step) == ("k", None)
        assert effect(d)[0] == "move"

    def test_move_takes_no_name(self):
        compile_error(button("(move j k (to 1) (duration 2))"))

    def test_move_to_none(self):
        accepted(button("(move none (duration 1))"))

    @pytest.mark.parametrize(
        "read",
        [
            "(string|none n (let ((m MOVE)) m.name))",
            "(string n (let ((m MOVE)) (or? m.name 'x')))",
            "(string|none n (let ((m MOVE) (o m)) o.name))",
            "(string|none n (let ((m MOVE) (o m.name)) o))",
            "(real|none n (let ((m MOVE)) (if (= m.name none) 1 m.duration)))",
            "(let ((m MOVE)) (string|none n m.name))",
            "(let ((m MOVE) (o m.name)) (string|none n o))",
            "(let ((m MOVE)) (bool n (= m none)))",
            "(let ((m MOVE)) (var n movement m))",
            "(let ((m MOVE)) (button b m))",
            "(let ((m MOVE)) (button b (in-order m (wait m.duration) m)))",
            "(record r (let ((m MOVE)) (string|none n m.name)))",
            "(foreach i 2 (let ((m MOVE)) (string|none @'n-{i}' m.name)))",
            "(scene s (let ((m MOVE)) (text_ (or? m.name 'x'))))",
            "(motif dot () (let ((m MOVE)) (text_ (or? m.name 'x')))) (scene s (dot d))",
            "(scene s (circle c)) (canvas v s (let ((m MOVE)) (if (= m.name none) c none)))",
            "(scene s (circle c)) (canvas v s"
            " (let ((m MOVE)) (on-click c (move k (to (if (= m.name none) 1 2))))))",
        ],
    )
    @pytest.mark.parametrize(
        "movement",
        ["(move k (to 1))", "(in-order (move k (to 1)) (wait 1))", "grow", "(go)"],
    )
    def test_a_let_name_bound_to_a_movement(self, read, movement):
        before = "(real k 0) (movement grow k (to 2)) (animation go () (move k (to 3))) "
        accepted(before + read.replace("MOVE", movement))

    def test_a_let_whose_items_read_only_the_duration_holds_no_movement(self):
        d = mtpc("(real k 0) (let ((m (move k (to 1) (duration 2)))) (real n m.duration))")
        assert [o["name"] for o in d["objects"]] == ["k", "n"]

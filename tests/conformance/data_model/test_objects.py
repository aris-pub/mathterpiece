"""Conformance tests of the rule objects (docs/spec/data-model.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("objects")
class TestObjects:
    def test_two_circles_with_the_same_attributes_are_two_objects(self):
        m = accepted("(scene s (circle a (r 1)) (circle b (r 1)))")
        assert m.id("a") != m.id("b")

    def test_a_shape_has_its_name(self):
        assert accepted("(scene s (circle c (r 1))) (string v c.name)").get("v").value.value == "c"

    @pytest.mark.parametrize("kind", ["group", "row", "column"])
    def test_a_collection_has_its_name_a_string(self, kind):
        src = f"(scene s ({kind} g (circle c (r 1))))"
        assert accepted(src + " (string v g.name)").get("v").value.value == "g"
        compile_error(src + " (real v g.name)")

    def test_a_function_has_its_name(self):
        accepted("(func f ((real x)) x) (string v f.name)")


@rule("objects")
class TestTheNameOfEachObject:
    def test_a_movement_and_a_record_have_their_names(self):
        assert (
            accepted("(movement t none (duration 1)) (string v t.name)").get("v").value.value == "t"
        )
        assert accepted("(record r (real a 1)) (string v r.name)").get("v").value.value == "r"
        compile_error("(record r (real a 1)) (real v r.name)")

    def test_the_name_of_a_let_name_may_be_none(self):
        src = "(real k 0) (movement grow k (to 2)) (string n (let ((m MADE)) m.name))"
        accepted(src.replace("MADE", "grow"))
        for made in ("(move k (to 1))", "(if (> k 0) grow (move k (to 1)))"):
            compile_error(src.replace("MADE", made))

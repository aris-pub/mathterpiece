"""Conformance tests of the rule objects (docs/spec/data-model.md)."""

from ..live import live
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


SHAPES = (
    "(scene s (circle a) (circle_) (group g (circle b) (circle c)))"
    " (int k 0 (>= 0) (<= 1)) (bool t true) (movement grow a.r (to 2)) "
)


@rule("objects")
class TestANameThatMayBeNone:
    """The type of a name includes none unless the object is one that has a name."""

    @pytest.mark.parametrize(
        "x",
        [
            "s.members[1]",
            "s.members[-2]",
            "s.members[k]",
            "{s.a s.members[1]}[1]",
            "(if t s.a s.members[1])",
        ],
    )
    def test_a_shape_with_no_name(self, x):
        accepted(SHAPES + f"(string|none n (. {x} 'name')) (string m (or? (. {x} 'name') 'x'))")
        compile_error(SHAPES + f"(string n (. {x} 'name'))")

    def test_a_shape_that_may_not_exist(self):
        src = "(scene s (circle|none e)) "
        accepted(src + "(string|none n e.name)")
        compile_error(src + "(string n e.name)")

    @pytest.mark.parametrize(
        ("x", "held"),
        [
            ("s.members[0]", "a"),
            ("g.members[1]", "c"),
            ("g.members[k]", "b"),
            ("g[k]", "b"),
            ("(if t s.a g.b)", "a"),
            ("{s.a s.g}[1]", "g"),
            ("(let ((q s.a)) q)", "a"),
            ("grow", "grow"),
            ("s", "s"),
        ],
    )
    def test_an_object_with_a_name(self, x, held):
        assert live(SHAPES + f"(string n (. {x} 'name'))")["n"] == held

    @pytest.mark.parametrize(
        ("t", "x"),
        [
            ("circle", "a"),
            ("movement", "(move s.a.r (to 1))"),
            ("movement", "grow"),
            ("shape", "a"),
            ("record", "(rec (real u const@1))"),
        ],
    )
    def test_the_object_of_a_variable(self, t, x):
        src = SHAPES + f"(var v {t} {x}) "
        accepted(src + "(string|none n v.name)")
        compile_error(src + "(string n v.name)")

    def test_a_member_that_is_chosen_by_a_name(self):
        src = SHAPES + "(string w 'b' (one-of 'b' 'c')) (string|none n g[w].name) "
        accepted(src + "(string m g[w].name)")
        src = src.replace("(group g ", "(group g (circle_) ")
        accepted(src + "(string m g[w].name)")
        compile_error(src.replace("(one-of 'b' 'c')", "") + "(string m g[w].name)")

    def test_a_variable_that_always_holds_one_object(self):
        accepted(SHAPES + "(var v circle const@s.a) (string n v.name)")
        accepted(SHAPES + "(var v circle (if t g.b g.c)) (string n v.name)")
        accepted(SHAPES + "(var v movement const@grow) (string n v.name)")
        compile_error(SHAPES + "(var v circle const@s.members[1]) (string n v.name)")

    @pytest.mark.parametrize(
        "t",
        ["circle", "shape", "group", "movement", "movement-group", "record", "func[real real]"],
    )
    def test_a_parameter(self, t):
        src = f"(func[RESULT] f (({t} o)) o.name)"
        accepted(src.replace("RESULT", "string|none"))
        compile_error(src.replace("RESULT", "string"))

    def test_a_parameter_of_a_function_that_is_called_where_it_is_written(self):
        call = "(string n ((fn ((shape o)) o.name) {}))"
        accepted(SHAPES + call.format("a"))
        compile_error(SHAPES + call.format("s.members[1]"))

    def test_a_parameter_of_a_motif(self):
        src = "(motif m ((circle o)) (as self) (text c VALUE)) (scene s (circle a) (m b (o a)))"
        accepted(src.replace("VALUE", "(or? o.name 'x')"))
        compile_error(src.replace("VALUE", "o.name"))
        accepted(src.replace("VALUE", "self.name"))

    def test_the_argument_of_a_motif(self):
        src = "(motif m ((circle o)) (circle c)) (scene s (circle a) (m b (o a))) "
        compile_error(src + "(string n b.o.name)")
        accepted(src + "(string|none n b.o.name) (string q b.c.name)")

    def test_a_name_of_a_foreach(self):
        accepted(SHAPES + "(foreach o g.members (string @'n-{o.name}' o.name))")
        accepted(SHAPES + "(foreach o {s.a g.b} (string @'n-{o.name}' o.name))")
        accepted(SHAPES + "(foreach i 2 (string @'n-{i}' g.members[i].name))")
        compile_error(SHAPES + "(foreach o s.members (string|none @'n-{o.name}' o.name))")
        compile_error(SHAPES + "(foreach i 2 (string @'n-{i}' s.members[i].name))")
        accepted(SHAPES + "(foreach i 2 (string|none @'n-{i}' s.members[i].name))")

    def test_a_name_that_a_string_builds(self):
        src = "(scene s (foreach i 2 (circle @'c-{i}'))) "
        accepted(src + "(string n s.c-1.name) (string m s.members[1].name)")
        accepted(src + "(foreach i 2 (string @'n-{i}' @'c-{i}'.name))")
        held = "(foreach i 2 (var @'v-{i}' circle free@s.members[i])) "
        compile_error(src + held + "(string n v-1.name)")
        accepted(src + held + "(string|none n v-1.name)")

    def test_a_field_of_a_record(self):
        src = SHAPES + "(record r (record q (real u 1)) (var v circle a)) "
        accepted(src + "(string n r.q.name) (string|none m r.v.name)")
        compile_error(src + "(string n r.v.name)")

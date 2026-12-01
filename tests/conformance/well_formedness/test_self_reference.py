"""Conformance tests of the rule self-reference (docs/spec/well-formedness.md)."""

from ._shared import (
    AS_NAME,
    COLLECTION_DEFAULTS,
    MEMBER_THROUGH_GROUP,
    MEMBERS_LENGTH,
    OWN_ATTRIBUTES,
    accepted,
    compile_error,
    pytest,
    rule,
    value,
)


def in_group(shape: str) -> str:
    """A group g whose first member is a, with the shape after it."""
    return f"(scene s (group g (circle a (r 1)) {shape}))"


@rule("self-reference")
class TestFunctionsAndNames:
    def test_a_function_calls_itself(self):
        src = "(func[int] f ((int n)) (if (<= n 1) 1 (* n (f (- n 1))))) (int v (f 5))"
        assert value(src, "v") == 120

    @pytest.mark.parametrize(
        "src",
        [
            "(real k (+ k 1))",
            "(int k (* 2 k))",
            "(let ((m (+ m 1))) (real a m))",
            "(func f ((int n)) (let ((m (+ m 1))) m))",
            "(motif m ((real w (+ w 1))) (circle c (r 1))) (scene s (m p))",
        ],
    )
    def test_a_variable_a_let_name_and_a_parameter_never_read_themselves(self, src):
        compile_error(src)


@rule("self-reference")
class TestGroups:
    @pytest.mark.parametrize(
        "shape",
        [
            "(circle b (r g.r))",
            "(circle b (r (max g.r)))",
            "(circle b (r (sum (map g.members (fn ((shape m)) 1)))))",
            "(circle b (r (count g.members (fn ((shape m)) true))))",
            "(group h (circle b (r g.r)))",
            "(group h (group i (circle b (r (max g.r)))))",
        ],
    )
    def test_a_member_never_reads_the_whole_group(self, shape):
        compile_error(in_group(shape))

    def test_a_member_never_calls_a_function_on_the_members(self):
        compile_error("(func f ((list[shape] xs)) 1) " + in_group("(circle b (r (f g.members)))"))

    def test_a_member_never_reads_a_member_chosen_while_drawing(self):
        compile_error("(int k 0) " + in_group("(circle b (r g[k].r))"))

    @pytest.mark.parametrize("shape", ["(circle b (r g[0].r))", "(group h (circle b (r g[0].r)))"])
    def test_a_member_reads_a_member_chosen_by_a_known_index(self, shape):
        accepted(in_group(shape))

    @MEMBER_THROUGH_GROUP
    def test_a_member_reads_another_member_through_the_group(self):
        accepted(in_group("(circle b (r g.a.r))"))

    @MEMBERS_LENGTH
    @pytest.mark.parametrize(
        "shape", ["(circle b (r g.members.length))", "(group h (circle b (r g.members.length)))"]
    )
    def test_a_member_reads_the_number_of_members(self, shape):
        accepted(in_group(shape))

    @pytest.mark.parametrize(
        "foreach",
        [
            "(foreach i g.members.length (circle_ (r 1)))",
            "(foreach m g.members (circle_ (r 1)))",
            "(foreach x g.r (circle_ (r x)))",
        ],
    )
    def test_the_count_and_the_list_of_a_foreach_never_read_the_group(self, foreach):
        compile_error(in_group(foreach))

    def test_a_shape_outside_the_group_reads_the_whole_group(self):
        accepted("(scene s (group g (circle a (r 1))) (circle b (r (max g.r))))")


@rule("self-reference")
class TestCollections:
    @pytest.mark.parametrize(
        "group",
        [
            "(group g (clip (rect_ (width (max g.r)) (height 1))) (circle a (r 1)))",
            "(group g (defaults (stroke-width (max g.r))) (circle a (r 1)))",
            "(group g (defaults (stroke-width g.members.length)) (circle a (r 1)))",
        ],
    )
    def test_the_clip_and_the_defaults_never_read_the_collection(self, group):
        compile_error(f"(scene s {group})")

    @COLLECTION_DEFAULTS
    def test_the_defaults_never_read_an_attribute_of_the_members(self):
        compile_error(
            "(scene s (group g (defaults (fill (. g.fill 0))) (circle a (r 1) (fill #'red'))))"
        )

    def test_the_defaults_read_another_collection(self):
        accepted(
            "(scene s (group g (circle a (r 1)))"
            " (group h (defaults (stroke-width (max g.r))) (circle b (r 1))))"
        )


@rule("self-reference")
class TestOwnAttributes:
    @OWN_ATTRIBUTES
    @pytest.mark.parametrize(
        "shape",
        [
            "(circle c (r 1) (x c.r))",
            "(circle c (x 2) (y c.x) (r (abs c.y)))",
            "(circle c (r 1) (fill #'red') (stroke c.fill))",
        ],
    )
    def test_a_shape_reads_its_own_attributes(self, shape):
        accepted(f"(scene s {shape})")

    @AS_NAME
    def test_a_shape_reads_the_attributes_of_its_motif_through_the_as_name(self):
        accepted("(motif m () (as me) (circle c (r 1) (x me.y))) (scene s (m p (y 2)))")

    @pytest.mark.parametrize("shape", ["(circle c (r c.r))", "(circle c (x c.y) (y c.x) (r 1))"])
    def test_a_read_of_its_own_attributes_that_makes_a_cycle(self, shape):
        compile_error(f"(scene s {shape})")

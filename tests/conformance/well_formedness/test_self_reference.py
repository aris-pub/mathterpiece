"""Conformance tests of the rule self-reference (docs/spec/well-formedness.md)."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source

from ..live import live
from ._shared import (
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
class TestAFieldOfARecordWithTheNameOfAVariableOutside:
    """A string builds the name of the field, which hides the variable in its own form."""

    BEFORE = "(real z 1) (real z0 1) "

    @pytest.mark.parametrize(
        "field",
        [
            "(real NAME z)",
            "(real NAME (+ z 1))",
            "(real NAME free@z)",
            "(real NAME const@z)",
            "(let ((k 1)) (real NAME (+ k z)))",
            "(record r (real NAME z))",
        ],
    )
    def test_it_does_not_read_itself(self, field):
        for name in ("z", "(name 'z')"):
            compile_error(self.BEFORE + f"(record q {field.replace('NAME', name)})")

    @pytest.mark.parametrize("read", ["(name 'z')", "@'z{(- 1 1)}'"])
    def test_by_a_name_that_a_string_builds(self, read):
        name = "'z'" if read == "(name 'z')" else "'z0'"
        compile_error(self.BEFORE + f"(record q (real (name {name}) {read}))")

    def test_a_copy_of_a_foreach(self):
        src = self.BEFORE + "(record q (foreach i 3 (real @'z{i}' VALUE))) (real v q.z2)"
        compile_error(src.replace("VALUE", "z0"))
        for value_of in (
            "(if (= i 0) 5 z0)",
            "(if (= (mod i 3) 0) 5 z0)",
            "(if (= i 0) 5 @'z{(- i 1)}')",
        ):
            assert live(src.replace("VALUE", value_of))["v"] == 5
        assert live(src.replace("@'z{i}' VALUE", "@'z{(+ i 1)}' z0"))["v"] == 1

    def test_what_it_may_read(self):
        assert (
            live(self.BEFORE + "(record q (real (name 'z') 5) (real w z)) (real v q.w)")["v"] == 5
        )
        inner = "(record q (real (name 'z') (let ((z 2)) (+ z 1)))) (real v q.z)"
        assert live(self.BEFORE + inner)["v"] == 3
        call = "(func f ((real x)) (+ x z)) (record q (real (name 'z') (f 1))) (real v q.z)"
        assert live(self.BEFORE + call)["v"] == 2

    def test_a_record_reads_its_own_fields_and_not_those_of_the_record_outside(self):
        src = "(record a (real u 1)) (record q (record NAME BODY)) "
        for name in ("a", "(name 'a')"):
            here = src.replace("NAME", name)
            assert (
                live(here.replace("BODY", "(real u 5) (real w a.u)") + "(real v q.a.w)")["v"] == 5
            )
            with pytest.raises(CompileError):
                compile_source(here.replace("BODY", "(real w a.u)"))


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

    def test_a_member_reads_another_member_through_the_group(self):
        accepted(in_group("(circle b (r g.a.r))"))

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
            "(group g (defaults (stroke-width (count g.members (fn m true)))) (circle a (r 1)))",
        ],
    )
    def test_the_clip_and_the_defaults_never_read_the_collection(self, group):
        compile_error(f"(scene s {group})")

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

    def test_a_shape_reads_the_attributes_of_its_motif_through_the_as_name(self):
        accepted("(motif m () (as me) (circle c (r 1) (x me.y))) (scene s (m p (y 2)))")

    @pytest.mark.parametrize("shape", ["(circle c (r c.r))", "(circle c (x c.y) (y c.x) (r 1))"])
    def test_a_read_of_its_own_attributes_that_makes_a_cycle(self, shape):
        compile_error(f"(scene s {shape})")

"""Conformance tests of the rules random-signatures, rand-module and random-calls
(docs/spec/stdlib.md)."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source

from ..builtins._shared import known_length, range_is
from ..support import accepted, compile_error, moves, mtpc, obj, reads

rule = pytest.mark.rule
ALL = "(import rand rand rand-int choice shuffled next-seed seed dice-roll) "
N = "(real k 2 (>= 1) (<= 3)) (int n 2 (>= 1) (<= 3)) "


@rule("random-signatures")
class TestRandomSignatures:
    @pytest.mark.parametrize(
        ("call", "t"),
        [
            ("(rand)", "real"),
            ("(rand 0 k)", "real"),
            ("(rand-int 1 n)", "int"),
            ("(choice {1 2 3})", "int"),
            ("(choice {'a' 'b'})", "string"),
            ("(shuffled {1 2 3})", "list[int]"),
        ],
    )
    def test_the_type_of_each_call(self, call, t):
        accepted(f"{ALL}{N}({t} v {call})")
        accepted(f"{ALL}{N}(rand-seed other 7) ({t} v {call[:-1]} (seed other)))")

    @pytest.mark.parametrize("call", ["(rand 1)", "(rand 1 2 3)", "(rand-int 1)", "(choice 3)"])
    def test_the_arguments(self, call):
        compile_error(f"{ALL}(real v {call})")

    def test_a_const_seed_gives_no_seed(self):
        compile_error(f"{ALL}(real v (rand 0 1 (seed 3)))")

    def test_the_ranges(self):
        range_is(ALL, "(rand)", 0, 1)
        range_is(ALL, "(rand 2 5)", 2, 5)
        range_is(ALL, "(rand-int 1 6)", 1, 6, "int")
        range_is(ALL + N, "(rand 0 k)", None, None)
        range_is(ALL, "(choice {3 9 4})", 3, 9, "int")

    def test_the_length_of_a_shuffled_list(self):
        known_length(ALL, "(shuffled {1 2 3})", 3)

    def test_the_next_value_of_a_seed(self):
        accepted(f"{ALL}(rand-seed s 4) (button b (jump s (next-seed s)))")


@rule("rand-module")
class TestRandModule:
    def test_its_names(self):
        accepted(ALL)
        accepted("(import rand) (real v (rand.rand))")
        for name in ("uniform", "random", "normal"):
            compile_error(f"(import rand {name})")

    def test_the_seed_starts_at_0(self):
        compiled = mtpc("(import rand rand seed) (real v (rand))")
        seeds = [o for o in compiled["objects"] if o["name"] == "seed"]
        assert [o["value"]["free"] for o in seeds] == [0]

    @pytest.mark.parametrize(
        ("source", "name"),
        [
            ("(import rand rand dice-roll) (real v (rand)) (button b (dice-roll))", "seed"),
            (
                "(import rand rand dice-roll) (rand-seed own 3) (real v (rand))"
                " (button b (dice-roll))",
                "own",
            ),
            (
                "(import rand dice-roll) (rand-seed a 3) (rand-seed c 4) (button b (dice-roll c))",
                "c",
            ),
        ],
    )
    def test_a_dice_roll_writes_the_next_value_of_the_seed(self, source, name):
        compiled = mtpc(source)
        button = obj(compiled, "b")
        (move,) = moves(button)
        written = [i for i, _ in move["target"]]
        assert [compiled["objects"][i]["name"] for i in written] == [name]
        assert move["to"][:3] == ["call", move["to"][1], "next-seed"]
        assert reads(move["to"]) == [(i, None) for i in written]


@rule("random-calls")
@pytest.mark.parametrize("name", ["rand", "rand-int", "choice", "shuffled", "next-seed"])
def test_a_name_of_a_random_function_is_only_called(name):
    for source in (
        f"(import rand {name}) (list[real] v (map {{1 2}} {name}))",
        f"(import rand {name}) (real v {name})",
    ):
        with pytest.raises(CompileError) as e:
            compile_source(source)
        assert f"{name} is only called, as ({name} …)" in str(e.value)


@rule("random-calls")
def test_through_the_name_of_the_file():
    accepted("(import rand) (list[real] v {(rand.rand) (rand.rand 1 2)})")
    compile_error("(import rand) (list[real] v (map {1 2} rand.rand))")

"""Conformance tests of the rule known-when-compiling (docs/spec/binding-time.md) for random
values."""

from ._shared import RAND, is_bound, pytest, rule


@rule("known-when-compiling")
class TestRandomNeverFolded:
    @pytest.mark.parametrize(
        "src",
        [
            RAND + "(rand-seed s 1) (real v (rand))",
            RAND + "(rand-seed s 1) (int v (rand-int 1 6))",
            "(import rand choice) (rand-seed s 1) (real|none v (choice (as list[real] {1 2})))",
            "(import rand shuffled) (rand-seed s 1) (list[int] v (shuffled {1 2 3}))",
        ],
    )
    def test_a_random_value_is_known_only_while_drawing(self, src):
        assert is_bound(src, "v")

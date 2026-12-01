"""Conformance tests of the rule random-never-folded (docs/spec/evaluation.md)."""

from ._shared import RAND, RANDOM_NAMES, is_bound, pytest, rule


@rule("random-never-folded")
class TestRandomNeverFolded:
    @pytest.mark.parametrize(
        "src",
        [
            RAND + "(rand-seed s 1) (real v (rand))",
            RAND + "(rand-seed s 1) (int v (rand-int 1 6))",
            pytest.param(
                "(import rand choice) (rand-seed s 1) (real|none v (choice (as list[real] {1 2})))",
                marks=RANDOM_NAMES,
            ),
            pytest.param(
                "(import rand shuffled) (rand-seed s 1) (list[int] v (shuffled {1 2 3}))",
                marks=RANDOM_NAMES,
            ),
        ],
    )
    def test_a_random_value_is_known_only_while_drawing(self, src):
        assert is_bound(src, "v")

"""Conformance tests of the rule priorities (docs/spec/concurrency.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    GROUPS,
    SCENE,
    SHOW,
    WRITERS,
    accepted,
    compile_error,
    mtpc,
    pytest,
    rule,
    writer,
)


def priority(kind: str, n) -> str:
    return SCENE + WRITERS[kind].format(args=f" (priority {n})")


@rule("priorities")
class TestPriorities:
    @pytest.mark.parametrize("kind", WRITERS)
    @pytest.mark.parametrize("n", [1, 1000])
    def test_every_writer_takes_a_priority(self, kind, n):
        assert writer(mtpc(priority(kind, n)), kind)["priority"] == n

    @examples(50)
    @example("button", 500)
    @given(st.sampled_from(sorted(WRITERS)), st.integers(1, 1000))
    def test_every_int_from_1_to_1000(self, kind, n):
        assert writer(mtpc(priority(kind, n)), kind)["priority"] == n

    @examples(50)
    @example("button", 0)
    @example("on-view", 1001)
    @given(
        st.sampled_from(sorted(WRITERS)),
        st.one_of(st.integers(max_value=0), st.integers(min_value=1001)),
    )
    def test_every_other_int(self, kind, n):
        compile_error(priority(kind, n))

    @pytest.mark.parametrize("kind", WRITERS)
    @pytest.mark.parametrize("n", ["2.5", "'high'", "k"])
    def test_a_priority_that_is_not_an_int(self, kind, n):
        compile_error(priority(kind, n))

    @GROUPS
    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_on_show_and_on_hide_have_no_priority(self, kind):
        accepted(SCENE + f"(canvas v (when show c) ({kind} c {SHOW}))")
        compile_error(SCENE + f"(canvas v (when show c) ({kind} c {SHOW} (priority 500)))")

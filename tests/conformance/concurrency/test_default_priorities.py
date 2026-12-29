"""Conformance tests of the rule default-priorities (docs/spec/concurrency.md).

The priority that the runtime gives a writer with no (priority …) is checked with the runtime. The
compiler writes no "priority" for such a writer (rule mtpc-priority), so that the runtime gives it
the default of its signature."""

from ._shared import SCENE, WRITERS, mtpc, pytest, rule, writer


@rule("default-priorities")
class TestDefaultPriorities:
    @pytest.mark.parametrize("kind", WRITERS)
    def test_a_writer_with_no_priority(self, kind):
        assert writer(mtpc(SCENE + WRITERS[kind].format(args="")), kind)["priority"] is None

    @pytest.mark.parametrize("kind", WRITERS)
    def test_a_writer_whose_priority_is_the_default(self, kind):
        found = writer(mtpc(SCENE + WRITERS[kind].format(args=" (priority 500)")), kind)
        assert found["priority"] == 500

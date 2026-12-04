"""Conformance tests of the rule listener-arguments (docs/spec/reactivity.md).

The default priority D of each listener is checked with the runtime, and with the rule
default-priorities (tests/conformance/concurrency)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    MOVE,
    ON_SHAPE,
    POINTERMOVE,
    accepted,
    canvas,
    compile_error,
    listener,
    mtpc,
    pytest,
    rule,
)

ALL = " (active true) (priority 900) (doc 'D.')"


@rule("listener-arguments")
class TestListenerArguments:
    @pytest.mark.parametrize("kind", ON_SHAPE)
    def test_every_argument_but_as(self, kind):
        found = listener(mtpc(canvas(ON_SHAPE[kind].format(args=ALL))), kind)
        assert found["priority"] == 900
        assert len(found["conditions"]) == 1

    def test_every_argument_of_an_on_pointermove(self):
        found = listener(mtpc(canvas(POINTERMOVE.format(args=ALL))), "on-pointermove")
        assert found["priority"] == 900
        assert len(found["conditions"]) == 1

    @pytest.mark.parametrize(
        "src",
        [
            "(on-drag c (as p) (move c.pos (to p) (duration 0)))",
            f"(on-click c (as p) {MOVE})",
            f"(on-release c (as p) {MOVE})",
            f"(on-dragstart c (as p) {MOVE})",
            f"(on-dragend c (as p) {MOVE})",
            f"(on-enter c (as p) {MOVE})",
            f"(on-leave c (as p) {MOVE})",
            "(on-pointermove c (as p) (move q (to p) (duration 0)))",
        ],
    )
    def test_as(self, src):
        accepted(canvas(src))

    @pytest.mark.parametrize("kind", ON_SHAPE)
    def test_active_is_a_bool(self, kind):
        accepted("(bool on true) " + canvas(ON_SHAPE[kind].format(args=" (active on)")))
        compile_error(canvas(ON_SHAPE[kind].format(args=" (active 3)")))

    @pytest.mark.parametrize("kind", ON_SHAPE)
    @pytest.mark.parametrize("argument", ["active true", "priority 3", "doc 'a'"])
    def test_a_named_argument_holds_one_value(self, kind, argument):
        name, value = argument.split()
        accepted(canvas(ON_SHAPE[kind].format(args=f" ({name} {value})")))
        compile_error(canvas(ON_SHAPE[kind].format(args=f" ({name})")))
        compile_error(canvas(ON_SHAPE[kind].format(args=f" ({name} {value} {value})")))

    @pytest.mark.parametrize("kind", ON_SHAPE)
    def test_doc_is_a_string(self, kind):
        compile_error(canvas(ON_SHAPE[kind].format(args=" (doc 3)")))

    @pytest.mark.parametrize("kind", ON_SHAPE)
    @pytest.mark.parametrize("n", [1, 1000])
    def test_the_least_and_the_greatest_priority(self, kind, n):
        found = listener(mtpc(canvas(ON_SHAPE[kind].format(args=f" (priority {n})"))), kind)
        assert found["priority"] == n

    @pytest.mark.parametrize("kind", ON_SHAPE)
    @pytest.mark.parametrize("n", ["0", "1001", "2.5", "'high'"])
    def test_a_priority_that_is_not_an_int_from_1_to_1000(self, kind, n):
        compile_error(canvas(ON_SHAPE[kind].format(args=f" (priority {n})")))

    @examples(50)
    @example(500)
    @given(st.integers(1, 1000))
    def test_every_priority_from_1_to_1000(self, n):
        found = listener(
            mtpc(canvas(ON_SHAPE["on-click"].format(args=f" (priority {n})"))), "on-click"
        )
        assert found["priority"] == n

    @examples(50)
    @example(0)
    @example(1001)
    @given(st.one_of(st.integers(max_value=0), st.integers(min_value=1001)))
    def test_every_other_int(self, n):
        compile_error(canvas(ON_SHAPE["on-click"].format(args=f" (priority {n})")))

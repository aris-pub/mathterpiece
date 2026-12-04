"""Conformance tests of the rule view-listener-arguments (docs/spec/lifecycle.md).

The default priority D of each listener is checked with the runtime, and with the rule
default-priorities (tests/conformance/concurrency)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    VIEW_LISTENERS,
    accepted,
    canvas,
    compile_error,
    listener,
    mtpc,
    pytest,
    rule,
    view_listener,
)


@rule("view-listener-arguments")
class TestViewListenerArguments:
    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_every_argument(self, kind):
        args = " (active true) (priority 900) (doc 'D.') (<= k 5)"
        found = listener(mtpc(canvas(view_listener(kind, args))), kind)
        assert found["priority"] == 900
        assert len(found["conditions"]) == 1

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_active_is_a_bool(self, kind):
        accepted("(bool on true) " + canvas(view_listener(kind, " (active on)")))
        compile_error(canvas(view_listener(kind, " (active 3)")))

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    @pytest.mark.parametrize("argument", ["active true", "priority 3", "doc 'a'"])
    def test_a_named_argument_holds_one_value(self, kind, argument):
        name, value = argument.split()
        accepted(canvas(view_listener(kind, f" ({name} {value})")))
        compile_error(canvas(view_listener(kind, f" ({name})")))
        compile_error(canvas(view_listener(kind, f" ({name} {value} {value})")))

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_doc_is_a_string(self, kind):
        compile_error(canvas(view_listener(kind, " (doc 3)")))

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    @pytest.mark.parametrize("n", [1, 1000])
    def test_the_least_and_the_greatest_priority(self, kind, n):
        found = listener(mtpc(canvas(view_listener(kind, f" (priority {n})"))), kind)
        assert found["priority"] == n

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    @pytest.mark.parametrize("n", ["0", "1001", "2.5", "'high'"])
    def test_a_priority_that_is_not_an_int_from_1_to_1000(self, kind, n):
        compile_error(canvas(view_listener(kind, f" (priority {n})")))

    @examples(50)
    @example("on-view", 1000)
    @given(st.sampled_from(VIEW_LISTENERS), st.integers(1, 1000))
    def test_every_priority_from_1_to_1000(self, kind, n):
        found = listener(mtpc(canvas(view_listener(kind, f" (priority {n})"))), kind)
        assert found["priority"] == n

    @examples(50)
    @example("on-ready", 0)
    @given(
        st.sampled_from(VIEW_LISTENERS),
        st.one_of(st.integers(max_value=0), st.integers(min_value=1001)),
    )
    def test_every_other_int(self, kind, n):
        compile_error(canvas(view_listener(kind, f" (priority {n})")))

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    @pytest.mark.parametrize("arg", ["(as p)", "(stop-propagation true)"])
    def test_no_other_argument(self, kind, arg):
        compile_error(canvas(view_listener(kind, f" {arg}")))

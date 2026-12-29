"""Conformance tests of the rule schema-strength (docs/spec/compiler-runtime.md)."""

from ._shared import (
    FIGURE,
    LISTENERS,
    SPEC_VERSION,
    _listener,
    format_errors,
    raw_mtpc,
    rule,
)


@rule("schema-strength")
class TestSchemaStrength:
    def test_a_valid_mtpc_matches(self):
        assert format_errors(raw_mtpc(FIGURE)) == []

    def test_another_version_does_not_match(self):
        d = raw_mtpc(FIGURE)
        d["mtpc"] = SPEC_VERSION + 1
        assert format_errors(d)

    def test_an_unknown_kind_of_object_does_not_match(self):
        d = raw_mtpc(FIGURE)
        d["objects"][0]["kind"] = "no-such-kind"
        assert format_errors(d)

    def test_a_source_that_is_not_an_id_does_not_match(self):
        d = raw_mtpc(LISTENERS)
        _listener(d, "on-click")["source"] = "zero"
        assert format_errors(d)

    def test_a_listener_with_no_view_does_not_pass(self):
        d = raw_mtpc(LISTENERS)
        assert format_errors(d) == []
        _listener(d, "on-click")["parent"] = None
        assert format_errors(d)

    def test_a_listener_with_no_movement_does_not_match(self):
        d = raw_mtpc(LISTENERS)
        del _listener(d, "on-enter")["movement"]
        assert format_errors(d)

"""Conformance tests of the rule show-and-hide-sources (docs/spec/lifecycle.md): what the compiler
writes for an on-show whose source is a group, and for one whose source is a member of it."""

from ._shared import appear, mtpc, rule, shown


def sources(d: dict, kind: str) -> list:
    return [d["objects"][o["source"]]["name"] for o in d["objects"] if o["kind"] == kind]


@rule("show-and-hide-sources")
class TestShowAndHideSources:
    def test_a_group_is_the_source_of_one_listener(self):
        d = mtpc(shown(f"(on-show g {appear('g')})"))
        assert sources(d, "on-show") == ["g"]

    def test_a_group_and_one_of_its_members_are_each_a_source(self):
        d = mtpc(shown(f"(on-show g {appear('g')})", f"(on-show a {appear('a')})"))
        assert sources(d, "on-show") == ["g", "a"]

    def test_an_on_hide_is_written_in_the_same_way(self):
        d = mtpc(shown(f"(on-hide g {appear('g')})", f"(on-hide a {appear('a')})"))
        assert sources(d, "on-hide") == ["g", "a"]

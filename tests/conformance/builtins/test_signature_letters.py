"""Conformance tests of the rule signature-letters (docs/spec/builtins.md)."""

from ._shared import accepted, compile_error, rule, value


@rule("signature-letters")
class TestSignatureLetters:
    def test_a_letter_is_the_narrowest_type_that_holds_every_argument(self):
        assert value("(list[real] v (joined {1} {2.5}))", "v") == [1, 2.5]
        compile_error("(list[int] v (joined {1} {2.5}))")

    def test_a_letter_is_never_a_union_that_no_argument_has(self):
        compile_error("(list[int|string] v (joined {1} {'a'}))")

    def test_one_letter_is_one_type_in_the_whole_signature(self):
        accepted("(bool v (has? {1 2 3} 2))")
        compile_error("(bool v (has? {1 2 3} 'a'))")

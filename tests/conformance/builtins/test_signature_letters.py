"""Conformance tests of the rule signature-letters (docs/spec/builtins.md)."""

from ._shared import accepted, compile_error, pytest, rule, value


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

    LISTS = (
        "(list[string] xs {'a' 'b'}) (list[int] ks {1 2})"
        " (func wide ((string|color q)) (= q 'b'))"
        " (func key ((string|color q)) (if (= q 'b') 1 0)) "
    )

    @pytest.mark.parametrize(
        "src",
        [
            "(string|none v (first xs (fn ((string|color q)) (= q 'b'))))",
            "(string|none v (first xs wide))",
            "(int|none v (first ks (fn ((real q)) (> q 1))))",
            "(int|none v (first ks (fn ((int|string q)) (= q 1))))",
            "(string|none v (min xs (key (fn ((string|color q)) 1))))",
            "(string|none v (max xs (key key)))",
            "(string v (reduce xs 'a' (fn ((string|color a) (string|color q)) 'b')))",
            "(int v (reduce ks 0 (fn ((real a) (real q)) 1)))",
            "(int v (reduce ks 0 (fn ((real|none a) (real q)) 1)))",
            "(scene s (group g (circle c) (circle d)))"
            " (real|none v (. (first g.members (fn ((shape q)) (= q d))) 'r'))",
            "(list[string] v (map xs (fn ((string|color q)) 'b')))",
            "(list[string] v (where xs wide))",
            "(list[string] v (sorted xs key))",
            "(list[string] v (distinct xs (key key)))",
            "(int v (count xs wide))",
            "(bool v (any xs wide))",
            "(bool v (all xs wide))",
            # The function takes more types than those of the items, and the result still fits.
            "(string|color|none v (first xs wide))",
        ],
    )
    def test_a_function_that_takes_more_than_the_items_widens_no_letter(self, src):
        accepted(self.LISTS + src)

    @pytest.mark.parametrize(
        "src",
        [
            "(int|none v (first (as list[real] {1 2}) (fn ((real q)) (> q 1))))",
            "(string v (reduce xs 0 (fn ((int|string a) (string q)) 'a')))",
            "(string|none v (first (as list[string|color] xs) wide))",
        ],
    )
    def test_a_letter_holds_every_item_and_every_result(self, src):
        compile_error(self.LISTS + src)

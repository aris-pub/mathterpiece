"""Conformance tests of the rule color-literals (docs/spec/lexical.md)."""

from ..support import free, mtpc, obj, value
from ._shared import accepted, compile_error, pytest, rule


@rule("color-literals")
class TestColorLiterals:
    def test_three_spellings_of_one_color(self):
        a = accepted("(color c #'red')").get("c").value.value
        assert a == accepted("(color c #'#ff0000')").get("c").value.value
        assert a == accepted("(color c #'ff0000')").get("c").value.value

    def test_a_string_is_never_a_color(self):
        accepted("(color c #'red')")
        compile_error("(color c 'red')")

    def test_a_string_in_a_fill_is_an_error(self):
        accepted("(scene s (circle c (r 1) (fill #'red')))")
        compile_error("(scene s (circle c (r 1) (fill 'red')))")

    def test_a_color_is_never_a_string(self):
        compile_error("(string s #'red')")


@rule("color-literals")
class TestColorOf:
    def test_a_known_string_is_folded_to_its_color(self):
        assert value("(color k (color-of 'f00'))", "k") == "#ff0000ff"
        assert value("(color k (color-of '#F00'))", "k") == "#ff0000ff"
        assert value("(color k (color-of 'red'))", "k") == "#ff0000ff"
        assert value("(color k (color-of 'transparent'))", "k") == "#00000000"
        assert value("(color k (color-of 'ff000080'))", "k") == "#ff000080"

    def test_a_known_string_in_a_fill(self):
        d = mtpc("(scene s (circle c (r 1) (fill (color-of 'f00'))))")
        assert free(d, "c", "fill") == [1, 0, 0, 1]

    def test_a_const_string_is_known(self):
        src = "(string h const@'f00') (color k (color-of h))"
        assert value(src, "k") == "#ff0000ff"

    def test_known_bad_text_in_a_const_string_is_an_error(self):
        compile_error("(string h const@'zzz') (color k (color-of h))")

    @pytest.mark.parametrize("text", ["zzz", "ff00f", "#ff", " red", "#red", "f00 ", ""])
    def test_known_text_that_names_no_color_is_an_error(self, text):
        compile_error(f"(color k (color-of '{text}'))")

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach n {'red' 'zzz'} (color @'c-{n}' (color-of n)))",
            "(let ((n 'zzz')) (color c (color-of n)))",
            "(func f () 'zzz') (color|none c (color-of (f)))",
            "(func f ((string s)) (color-of s)) (color|none c (f 'zzz'))",
            "(motif m ((string n const@'red')) (circle c (fill (color-of n))))"
            " (scene s (m a (n 'zzz')))",
        ],
    )
    def test_bad_text_in_every_expression_known_when_compiling_is_an_error(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach n {'red' 'blue'} (color @'c-{n}' (color-of n)))",
            "(foreach i 2 (color @'c-{i}' (color-of (if (= i 0) 'red' 'blue'))))",
            "(foreach i 2 (foreach n {'red' 'blue'} (color @'c-{i}-{n}' (color-of n))))",
            "(foreach n {'red' 'blue'} (let ((t n)) (color @'c-{n}' (color-of t))))",
            "(foreach n {'f0' '0f'} (color @'c-{n}' (color-of f'#{n}f')))",
            "(scene s (foreach n {'red' 'blue'} (circle_ (r 1) (fill (color-of n)))))",
        ],
    )
    def test_a_string_known_in_each_copy_of_a_foreach_is_a_color(self, src):
        accepted(src)

    def test_a_string_of_a_foreach_is_folded_to_its_color(self):
        d = mtpc("(foreach n {'red' 'blue'} (color @'c-{n}' (color-of n)))")
        assert obj(d, "c-blue")["value"]["free"] == [0, 0, 1, 1]

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 2 (color @'c-{i}' (color-of (if (= i 0) 'red' 'zzz'))))",
            "(foreach n {'f0' 'zz'} (color @'c-{n}' (color-of f'#{n}f')))",
            "(scene s (foreach n {'red' 'zzz'} (circle_ (r 1) (fill (color-of n)))))",
        ],
    )
    def test_bad_text_in_one_copy_of_a_foreach_is_an_error(self, src):
        compile_error(src)

    def test_a_string_of_a_foreach_known_only_while_drawing_may_be_none(self):
        src = "(string h 'red') (foreach i 2 (T @'c-{i}' (color-of h)))"
        compile_error(src.replace("T", "color"))
        accepted(src.replace("T", "color|none"))

    def test_a_string_known_only_while_drawing_is_read_while_drawing(self):
        d = mtpc("(string h 'f00') (color|none k (color-of h))")
        bound = obj(d, "k")["value"]["bound"]
        read = ["read", "string", d["names"]["h"], None]
        assert bound[0] == "call" and bound[2:4] == ["color-of", [read]]

    def test_unknown_text_gives_a_color_or_none(self):
        compile_error("(string h 'f00') (color k (color-of h))")
        accepted("(string h 'zzz') (color|none k (color-of h))")

    @pytest.mark.parametrize(
        "src",
        [
            "(func f () 'red') (color k (color-of (f)))",
            "(func f ((string s)) s) (color k (color-of (f 'red')))",
            "(func f ((int i)) (if (= i 0) 'blue' 'red')) (color k (color-of (f 1)))",
            "(func f () 'red') (func g () (f)) (color k (color-of (g)))",
            "(func f () 'red') (color k (let ((n (f))) (color-of n)))",
            "(func f () 'red') (color k const@(color-of (f)))",
        ],
    )
    def test_a_call_of_a_declared_function_that_is_known_when_compiling(self, src):
        assert value(src, "k") == "#ff0000ff"

    def test_a_call_of_a_declared_function_that_is_known_only_while_drawing(self):
        src = "(string h 'red') (func f ((string s)) s) ({} k (color-of (f h)))"
        compile_error(src.format("color"))
        accepted(src.format("color|none"))


@rule("color-literals")
class TestBracesInAColor:
    def test_the_value_in_the_braces_is_part_of_the_color(self):
        assert value("(string h const@'red') (color c #'{h}')", "c") == "#ff0000ff"
        assert value("(string h const@'ff') (color c #'#{h}0000')", "c") == "#ff0000ff"

    def test_it_is_none_for_a_string_that_names_no_color(self):
        accepted("(string h 'red') (color|none c #'{h}')")
        compile_error("(string h 'red') (color c #'{h}')")
        compile_error("(string h const@'nope') (color c #'{h}')")

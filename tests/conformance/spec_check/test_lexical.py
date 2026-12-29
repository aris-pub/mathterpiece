import pytest

from mathterpiece.parse import parse

from ..live import live
from ..support import compile_error, mtpc, obj, rejected

rule = pytest.mark.rule


@rule("interpolated-strings", "string-functions")
class TestFormatSpecs:
    @pytest.mark.parametrize("spec", ["[<5d", "[^7"])
    def test_a_format_spec_holds_no_bracket(self, spec):
        rejected(f"(string v f'{{5:{spec}}}')")

    def test_a_slice_and_then_a_format_spec(self):
        page = live("(list[int] xs {1 2 3}) (string v f'{xs[1:3]} {xs.length:03d}')")
        assert page["v"] == "{2 3} 003"

    def test_a_quote_and_a_brace_in_a_string_in_the_braces(self):
        assert live("(string v f'{f'{'}'}'}-{{')")["v"] == "}-{"


@rule("prefix-forms")
class TestOperatorsBeforeAnAt:
    @pytest.mark.parametrize(
        "src", ["(bool v not@true)", "(bool b true) (bool v not@b)", "(int v mod@1)"]
    )
    def test_a_word_that_is_an_operator(self, src):
        rejected(src)


@rule("number-limit", "number-literals")
class TestLiteralsBeyondTheLimit:
    @pytest.mark.parametrize(
        "src",
        [
            "(complex v 1e200i)",
            "(complex v 1+1e200i)",
            "(complex v 1e200-1i)",
            f"(ratio v {10**151}/3)",
        ],
    )
    def test_a_part_of_a_complex_and_a_ratio(self, src):
        compile_error(src)

    def test_a_literal_at_the_limit(self):
        page = live(f"(real a 1e150) (int b {10**150}) (ratio c {10**151}/10) (complex d 1e150i)")
        assert page.values("a", "b", "c", "d") == [1e150, 10**150, 10**150, 1e150j]
        compile_error(f"(int b {10**150 + 1})")


@rule("expression-positions")
class TestColumns:
    @pytest.mark.parametrize(
        "src, item, line, column",
        [
            ("(a '😀' b)", 2, 1, 8),
            ("(a 'x\ny' b)", 2, 2, 4),
            ("(a\n\t b)", 1, 2, 3),
            ("(a @'d-{k}'.x)", 1, 1, 12),
        ],
    )
    def test_each_character_is_one_column(self, src, item, line, column):
        pos = parse(src)[0].items[item].pos
        assert (pos.line, pos.col) == (line, column)


@rule("source-text")
def test_the_line_ends_of_an_imported_file(tmp_path):
    text = "﻿(string t const@'x\r\ny\rz') ; c\r(real q const@3)\r\n"
    (tmp_path / "file.mtp").write_bytes(text.encode())
    page = live("(import file t q) (string v t) (real w q)", tmp_path / "main.mtp")
    assert page.values("v", "w") == ["x\ny\nz", 3]


@rule("color-literals")
class TestColorsReadOnThePage:
    @pytest.mark.parametrize(
        "text, color",
        [
            ("f00", "#ff0000ff"),
            ("#F00a", "#ff0000aa"),
            ("RED", "#ff0000ff"),
            ("Transparent", "#00000000"),
            ("12345", None),
            ("##f00", None),
            (" red", None),
            ("currentcolor", None),
            ("", None),
        ],
    )
    def test_a_text_that_a_writer_writes(self, text, color):
        page = live("(string h 'blue') (color|none v (color-of h))")
        assert page["v"] == "#0000ffff"
        page["h"] = text
        assert page["v"] == color


@rule("keywords", "declaration-names")
class TestNamesThatAreNoKeywords:
    @pytest.mark.parametrize("word", "dial select number-field opt var modular key pos".split())
    def test_a_head_that_is_not_in_the_table(self, word):
        assert live(f"(real {word} 1) (real v (+ {word} 1))")["v"] == 2


@rule("docstrings")
class TestADocstringAfterAnArgumentThatIsNone:
    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle c (fill none) doc@'a ring'))",
            "(scene s (group c (clip none) doc@'a group' (circle_)))",
            "(motif m ((color|none f none)) (circle_)) (scene s (m c (f none) doc@'an m'))",
        ],
    )
    def test_it_is_read(self, src):
        assert obj(mtpc(src), "c")["doc"].startswith("a")

    def test_a_shape_with_no_name_is_no_argument(self):
        compile_error("(scene s (group c (circle_) doc@'late'))")

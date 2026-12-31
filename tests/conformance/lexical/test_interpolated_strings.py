"""Conformance tests of the rule interpolated-strings (docs/spec/lexical.md)."""

from mathterpiece.parse import ParseError, parse

from ._shared import Form, StrLit, field, form, interp, items, name, pytest, rule, syntax_error


@rule("interpolated-strings")
class TestInterpolatedStrings:
    def test_text_and_braces(self):
        assert items("(f f'a = {a}')") == (interp(("a = ", name("a"))),)

    def test_doubled_braces_and_escapes(self):
        assert items("(f f'{{x}}\\'')") == (interp(("{x}'",)),)

    def test_a_format_spec(self):
        assert items("(f f'{x:.2f}')") == (interp((field(name("x"), ".2f"),)),)

    def test_whitespace_around_the_expression(self):
        assert items("(f f'{ x }')") == items("(f f'{x}')")

    def test_a_comment_inside_a_form_in_the_braces(self):
        assert items("(f f'{(g ; c\n x)}')") == items("(f f'{(g x)}')")

    @pytest.mark.parametrize(
        "src", ["(f f'{x ; c\n}')", "(f f'{ ;c\n x}')", "(f @'a{k ;c\n}')", "(f f'{(g) ;c\n:>5}')"]
    )
    def test_a_comment_around_the_expression_is_an_error(self, src):
        syntax_error(src)

    def test_a_name_string(self):
        assert items("(f @'dot-{k}')") == (form(name("name"), interp(("dot-", name("k")))),)

    @pytest.mark.parametrize(
        "src", ["(f f'}')", "(f f'a}b')", "(f @'plain')", "(f f'{}')", "(f f'{a b}')"]
    )
    def test_errors(self, src):
        syntax_error(src)

    def test_a_colon_in_a_nested_expression_is_an_error(self):
        syntax_error("(f f'{(g a:b)}')")

    def test_braces_are_read_the_same_at_every_depth(self):
        assert items("(f f'{f'{a}'}')") == (interp((interp((name("a"),)),)),)

    def test_after_a_nested_name_string_the_braces_go_on(self):
        (s,) = items("(f f'{@'n-{k}'.x:y}')")
        (_, piece) = s.items
        assert isinstance(piece, Form) and piece.items[2] == StrLit("y")
        assert isinstance(piece.items[1], Form)


def refusal(src: str) -> ParseError:
    with pytest.raises(ParseError) as e:
        parse(src)
    return e.value


class TestBracesThatAreNotClosed:
    """The error names the braces that are not closed, and points at the place where they open. It
    cites the rule that the text up to the quote breaks, such as name-characters for (f f'{x')."""

    @pytest.mark.parametrize(
        ("src", "col"),
        [
            ("(f f'{x')", 6),
            ("(f f'{x' (g 1)) (f f'{y}')", 6),
            ("(f f'{x') (f {1 2})", 6),
            ("(f f'{1')", 6),
            ("(f f'{x?')", 6),
            ("(f f'{x ')", 6),
            ("(f f'{')", 6),
            ("(f f'{x y')", 6),
            ("(f f'{(g x)')", 6),
            ("(f f'{(g x')", 6),
            ("(f f'{xs[0]')", 6),
            ("(f f'{ {1 2}')", 6),
            ("(f f'{x:.2f')", 6),
            ("(f f'{x:.2f') (f f'{y}')", 6),
            ("(f f'{'a'')", 6),
            ("(f f'{$'\\alpha'')", 6),
            ("(f f'\\'{x')", 8),
            ("(f f'{{{x')", 8),
            ("(f f'a {x} b {y')", 14),
            ("(f f'a {x} b {y:.2f')", 14),
            ("(f f'{f'{x'}')", 9),
            ("(f f'{f'{x:.2f'}')", 9),
            ("(f f'{f'{x}'')", 6),
            ("(f {f'{x'})", 7),
            ("(f @'c-{k')", 8),
            ("(f #'{x')", 6),
        ],
    )
    def test_the_place_where_they_open(self, src, col):
        e = refusal(src)
        assert "unclosed '{'" in e.msg
        assert (e.pos.line, e.pos.col) == (1, col)

    def test_braces_on_a_line_after_the_first(self):
        e = refusal("(f f'a\n b {(g 1\n x')")
        assert "unclosed '{'" in e.msg
        assert (e.pos.line, e.pos.col) == (2, 4)

    @pytest.mark.parametrize(
        ("src", "cited"),
        [
            ("(f f'{x')", "name-characters"),
            ("(f f'{1')", "word-ends"),
            ("(f f'{x:.2f')", "interpolated-strings"),
        ],
    )
    def test_the_rule_that_it_cites(self, src, cited):
        assert refusal(src).rules == (cited,)

    def test_the_fixes_in_the_error(self):
        assert "write '}' before the quote" in refusal("(f f'{x')").msg
        assert items("(f f'{x}')") == (interp((name("x"),)),)
        assert "'{{' for a literal brace" in refusal("(f f'{x')").msg
        assert items("(f f'{{x')") == (interp(("{x",)),)

    @pytest.mark.parametrize(
        "src",
        [
            "(f f'{x'}')",
            "(f f'{x'a'}')",
            "(f f'{f'{x'}'}')",
            "(f f'{(g x' y)}')",
            "(f f'{x\\'}')",
            "(f f'{'a'b}')",
            "(f f'{x y}')",
            "(f f'{x!}')",
        ],
    )
    def test_braces_that_are_closed(self, src):
        assert "unclosed" not in refusal(src).msg


@rule("interpolated-strings")
class TestAQuoteInAFormatSpec:
    @pytest.mark.parametrize(
        "src",
        [
            "(f f'{x:a'b}')",
            "(f f'{x:a\\'b}')",
            "(f f'{x:'>5}')",
            "(f f'{x:a'b')",
            "(f f'{x:a' }')",
            "(f f'{f'{x:a'b}'}')",
            "(f @'c-{k:a'b}')",
        ],
    )
    def test_the_error_states_it(self, src):
        syntax_error(src)
        assert "a format spec cannot hold a quote" in refusal(src).msg

    def test_the_fix_in_the_error(self):
        assert "write \\' outside the braces" in refusal("(f f'{x:'>5}')").msg
        assert items("(f f'\\'{x:>5}')") == (interp(("'", field(name("x"), ">5"))),)


@rule("interpolated-strings")
class TestAQuoteInTheExpression:
    @pytest.mark.parametrize(
        ("src", "piece"),
        [
            ("(f f'{'a'}')", StrLit("a")),
            ("(f f'{$'\\alpha'}')", StrLit("\\alpha", tex=True)),
            ("(f f'{(g 'a')}')", form(name("g"), StrLit("a"))),
        ],
    )
    def test_a_string_of_its_own_is_allowed(self, src, piece):
        assert items(src) == (interp((piece,)),)

    def test_a_format_spec_after_it(self):
        assert items("(f f'{'a':>5}')") == (interp((field(StrLit("a"), ">5"),)),)

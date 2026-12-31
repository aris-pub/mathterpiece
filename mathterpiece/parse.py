import re
import unicodedata
from dataclasses import replace
from fractions import Fraction

from mathterpiece.colors import color_of
from mathterpiece.nodes import (
    Amp,
    Bar,
    BoolLit,
    Brackets,
    ColorLit,
    ComplexLit,
    Form,
    IntLit,
    ListLit,
    Name,
    Node,
    NoneLit,
    PointLit,
    Pos,
    RatioLit,
    RealLit,
    StrLit,
)

OPERATORS = frozenset({"+", "-", "*", "/", "^", "<", "<=", ">", ">=", "=", "!="})
# The operators that are spelled as names (Rule literal-words).
WORD_OPERATORS = frozenset({"not", "mod"})
ESCAPES = {"'": "'", "\\": "\\", "n": "\n"}
NAME_PART_RE = re.compile(r"[A-Za-z][A-Za-z0-9-]*\??")
LITERALS = frozenset({"true", "false", "none"})
UNDERSCORE = "an underscore may only end the head of a form, as in (circle_ (r 1))"

# A digit is 0 to 9 only: \d would match every decimal digit of Unicode, such as ٣.
_UREAL = r"(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?"
INT_RE = re.compile(r"[+-]?[0-9]+")
RATIO_RE = re.compile(r"([+-]?[0-9]+)/([0-9]+)")
REAL_RE = re.compile(rf"[+-]?{_UREAL}")
IMAG_RE = re.compile(rf"([+-]?{_UREAL})i")
COMPLEX_RE = re.compile(rf"([+-]?{_UREAL})([+-]{_UREAL})i")
LOOKS_NUMERIC_RE = re.compile(r"[+-]?\.?[0-9]")
# The H@ of a form that is written H@X.
PREFIXED = re.compile(rf"{NAME_PART_RE.pattern}(\.{NAME_PART_RE.pattern})*@")
# The rest of a word up to a quote, and the rest of the text in braces up to one.
WORD_TO_QUOTE = re.compile(r"[^\s()\[\]{}']*'")
TEXT_TO_QUOTE = re.compile(r"[^'{}\n]*'")
# A '}' and then a quote, as at the end of an interpolated string.
CLOSES = re.compile(r"[^'{}\n]*\}[^'{}\n]*'")
BOM = "\ufeff"
WHITESPACE = " \t\n"
# Characters that unicodedata gives no name.
CONTROL_NAMES = {
    "\x0b": "vertical tab",
    "\x0c": "form feed",
    "\r": "carriage return",
    "\x85": "next line",
}


class ParseError(Exception):
    def __init__(self, msg: str, pos: Pos, rules: tuple[str, ...]):
        super().__init__(f"{pos}: {msg}")
        self.msg = msg
        # The labels of the rules of the spec that the source breaks (Rule conformance).
        self.rules = rules
        self.pos = pos


def parse(src: str, file: str | None = None) -> tuple[Form, ...]:
    """The forms of a source; file, for one imported, is kept in every position."""
    return _Parser(src, file).parse()


# Positions inside the string would be relative to the string, so every node gets its position.
def _at(node: Node, pos: Pos) -> Node:
    if isinstance(node, Name):
        return Name(tuple(p if isinstance(p, str) else _at(p, pos) for p in node.parts), pos)
    if isinstance(node, Form):
        return Form(tuple(_at(item, pos) for item in node.items), pos)
    return replace(node, pos=pos)


def _is_delimiter(ch: str) -> bool:
    return ch in WHITESPACE or ch in "();"


def _ends_run(ch: str) -> bool:
    return _is_delimiter(ch) or ch in '[]{}"|&:'


def _shown(ch: str) -> str:
    """A character that cannot be seen, as an error message names it: U+00A0 (no-break space)."""
    name = CONTROL_NAMES.get(ch) or unicodedata.name(ch, "").lower()
    return f"U+{ord(ch):04X} ({name})" if name else f"U+{ord(ch):04X}"


def _check_char(ch: str, pos: Pos) -> None:
    """Raises for a character that may not be written in a word."""
    if ch == BOM:
        raise ParseError(
            "a byte order mark (U+FEFF) may only be the first character of a source",
            pos,
            rules=("source-text",),
        )
    if ch.isdecimal() and not ch.isascii():
        raise ParseError(
            f"{ch!r} is not a digit: the digits are 0 to 9", pos, rules=("source-text",)
        )
    # Python counts more characters as space than mtp does, such as U+00A0 and U+2028.
    if ch.isspace() and ch not in WHITESPACE:
        raise ParseError(
            f"{_shown(ch)} is not whitespace: whitespace is only space, tab and newline",
            pos,
            rules=("whitespace-and-comments",),
        )


def valid_name_part(part: str) -> bool:
    return NAME_PART_RE.fullmatch(part) is not None and part not in LITERALS


def _part_error(part: str, text: str, at: Pos, first: bool) -> ParseError | None:
    """The error for a part of the name text that starts at at, or None if the part is right."""
    if valid_name_part(part):
        return None
    if not part:
        if first:
            return ParseError(
                f"a name starts with an ASCII letter: {text!r}", at, rules=("name-characters",)
            )
        dot = Pos(at.line, at.col - 1, at.file)
        return ParseError(
            f"each '.' in a name is followed by a name part: {text!r}",
            dot,
            rules=("name-characters",),
        )
    if part in LITERALS:
        return ParseError(
            f"{part!r} cannot be a part of a name: {text!r}", at, rules=("name-characters",)
        )
    for j, ch in enumerate(part):
        where = Pos(at.line, at.col + j, at.file)
        if ch.isascii() and ch.isalpha():
            continue
        if j and (ch.isascii() and ch.isdigit() or ch == "-"):
            continue
        if j and ch == "?" and j == len(part) - 1:
            continue
        if ch == "_":
            return ParseError(UNDERSCORE, where, rules=("name-underscore",))
        if j == 0 and (ch.isascii() and ch.isdigit() or ch in "-?"):
            if first:
                return ParseError(
                    f"a name starts with an ASCII letter: {text!r}",
                    where,
                    rules=("name-characters",),
                )
            return ParseError(
                f"each part of a name starts with an ASCII letter: {text!r}",
                where,
                rules=("name-characters",),
            )
        if ch == "?":
            return ParseError(
                f"'?' may only end a part of a name: {text!r}", where, rules=("name-characters",)
            )
        shown = repr(ch) if ch.isprintable() else _shown(ch)
        return ParseError(
            f"a name holds only ASCII letters, digits and hyphens: {shown}",
            where,
            rules=("name-characters",),
        )
    raise AssertionError(part)


def _unnamed(head: Node) -> Node | None:
    """The head of (head_ …) without its underscore, or None if it has none."""
    if isinstance(head, Bar):
        last = _unnamed(head.items[-1])
        return None if last is None else Bar((*head.items[:-1], last), head.pos)
    if isinstance(head, Name) and isinstance(head.parts[-1], str):
        text = head.parts[-1]
        if len(text) > 1 and text.endswith("_"):
            if head.parts == ("none_",):
                return NoneLit(head.pos)
            # A motif of a file imported whole: (marks.grid_ …) is (marks.grid none …).
            return Name((*head.parts[:-1], text[:-1]), head.pos)
    return None


def _name_parts(text: str, pos: Pos, after_dot: bool = False) -> list[str | Node]:
    """The parts of the name text, which starts at pos; after_dot when text follows the '.' after
    brackets, as in xs[0].x."""
    parts = text.split(".")
    col = pos.col
    for k, part in enumerate(parts):
        first = k == 0 and not after_dot
        if error := _part_error(part, text, Pos(pos.line, col, pos.file), first):
            raise error
        col += len(part) + 1
    return list(parts)


def _number(text: str, pos: Pos) -> Node | None:
    if INT_RE.fullmatch(text):
        return IntLit(int(text), pos)
    if m := RATIO_RE.fullmatch(text):
        if int(m[2]) == 0:
            raise ParseError(f"zero denominator in {text!r}", pos, rules=("number-literals",))
        return RatioLit(Fraction(int(m[1]), int(m[2])), pos)
    if REAL_RE.fullmatch(text):
        return RealLit(float(text), pos)
    if m := IMAG_RE.fullmatch(text):
        return ComplexLit(complex(0, float(m[1])), pos)
    if m := COMPLEX_RE.fullmatch(text):
        return ComplexLit(complex(float(m[1]), float(m[2])), pos)
    return None


class _Parser:
    def __init__(self, src: str, file: str | None = None):
        self.src = src
        self.file = file
        self.i = 0
        self.line = 1
        self.col = 1
        # How many braces of interpolated strings are open here.
        self.in_braces = 0

    def pos(self) -> Pos:
        return Pos(self.line, self.col, self.file)

    def peek(self, offset: int = 0) -> str:
        j = self.i + offset
        return self.src[j] if j < len(self.src) else ""

    def advance(self) -> str:
        ch = self.src[self.i]
        self.i += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def skip_blank(self):
        while ch := self.peek():
            if ch in WHITESPACE:
                self.advance()
            elif ch == ";":
                while self.peek() and self.peek() != "\n":
                    self.advance()
            else:
                break

    def parse(self) -> tuple[Form, ...]:
        # The mark is skipped without moving the column, so positions count from the next character.
        if self.src.startswith(BOM):
            self.i = 1
        forms: list[Form] = []
        while True:
            self.skip_blank()
            if not self.peek():
                return tuple(forms)
            if self.peek() != "(":
                pos, start = self.pos(), self.i
                node = self.node()
                if PREFIXED.match(self.src, start) and isinstance(node, Form):
                    # H@X is the form (H X) (Rule prefix-forms), as in the docstring of the whole
                    # file (Rule docstrings).
                    forms.append(node)
                    continue
                raise ParseError(
                    "expected a form at the top level", pos, rules=("top-level-forms",)
                )
            forms.append(self.form())

    def node(self, head: bool = False) -> Node:
        ch = self.peek()
        pos = self.pos()
        if ch == "(":
            return self.form()
        if ch == ")":
            raise ParseError("unexpected ')'", pos, rules=("forms",))
        if ch == "'":
            return self.string()
        if ch == "$":
            if self.peek(1) != "'":
                raise ParseError(
                    "'$' must be followed by a quote", pos, rules=("reserved-characters",)
                )
            return self.tex_string()
        if ch == "#":
            if self.peek(1) != "'":
                raise ParseError("'#' starts a color: #'red'", pos, rules=("reserved-characters",))
            return self.color_literal()
        if ch == "@" and self.peek(1) == "'":
            return self.name_string()
        if ch == '"':
            raise ParseError(
                "double quotes are not allowed: use single quotes",
                pos,
                rules=("reserved-characters",),
            )
        if ch in "[{":
            return self.list_literal()
        if ch in "]}":
            raise ParseError(f"unexpected {ch!r}", pos, rules=("forms",))
        if ch == ":":
            raise ParseError(
                "':' may only start the format spec in the braces of an interpolated string, as"
                " in f'{x:.2f}'",
                pos,
                rules=("reserved-characters",),
            )
        if self.src.startswith("f'", self.i):
            return self.interp_string()
        if self.prefix_end() is not None:
            return self.prefixed()
        return self.atom(head)

    def prefix_end(self) -> int | None:
        """Where the @ of H@X is, when the word that starts here holds one."""
        j = self.i
        while j < len(self.src) and not _ends_run(self.src[j]):
            if self.src[j] == "@":
                return j
            j += 1
        return None

    def prefixed(self) -> Form:
        """H@X, which is (H X): H a name, X any expression but another H@X."""
        pos = self.pos()
        end = self.prefix_end()
        assert end is not None
        head = self.src[self.i : end]
        while self.i < end:
            _check_char(self.peek(), self.pos())
            self.advance()
        if not head:
            raise ParseError(
                "'@' follows the name of a head, as in r@1", pos, rules=("prefix-forms",)
            )
        words = OPERATORS | WORD_OPERATORS | LITERALS | {"."}
        if head in words or head.endswith("_"):
            raise ParseError(
                f"'@' cannot follow {head!r}, only the name of a head", pos, rules=("prefix-forms",)
            )
        name = Name(tuple(_name_parts(head, pos)), pos)
        self.advance()
        return Form((name, self.prefixed_item(head)), pos)

    def prefixed_item(self, head: str) -> Node:
        ch = self.peek()
        if not ch or ch in WHITESPACE or ch in ");]}":
            raise ParseError(
                f"{head}@ is followed directly by its item, as in {head}@1",
                self.pos(),
                rules=("prefix-forms",),
            )
        starts_word = ch not in "'$#[{(" and not self.src.startswith(("f'", "@'"), self.i)
        if starts_word and self.prefix_end() is not None:
            raise ParseError(
                f"a prefixed form cannot follow {head}@: write ({head} …)",
                self.pos(),
                rules=("prefix-forms",),
            )
        return self.node()

    def name_string(self) -> Node:
        """@'dot-{k}', which is (name f'dot-{k}'): the string with values filled in, read as a
        name. Parts may follow it, as they follow a name: @'dot-{k}'.pos, @'row-{i}'[0]."""
        pos = self.pos()
        # The string's own check for what follows it would refuse a part, so it is read here.
        text = self.interp_string(parts_may_follow=True)
        if all(isinstance(piece, StrLit) for piece in text.items[1:]):
            raise ParseError(
                "a name string fills values into a name: with none, write the name itself, or"
                " (name 'text')",
                pos,
                rules=("interpolated-strings",),
            )
        whole: Node = Form((Name(("name",), pos), text), pos)
        while self.peek() in (".", "["):
            at = self.pos()
            if self.peek() == ".":
                self.advance()
                part_pos = self.pos()
                part = self.run()
                if not part:
                    raise ParseError(
                        "expected a name after '.'", part_pos, rules=("name-characters",)
                    )
                for name in _name_parts(part, part_pos, after_dot=True):
                    whole = Form((Name((".",), at), whole, StrLit(name, part_pos)), at)
            else:
                index = self.items_in("brackets")
                if len(index) != 1:
                    raise ParseError(
                        "brackets after a name hold one position", at, rules=("name-brackets",)
                    )
                whole = Form((Name((".",), at), whole, index[0]), at)
        self.expect_delimiter()
        return whole

    def form(self) -> Form:
        pos = self.pos()
        self.advance()
        items: list[Node] = []
        while True:
            self.skip_blank()
            if not self.peek():
                raise ParseError("unclosed '('", pos, rules=("forms",))
            if self.peek() == ")":
                self.advance()
                break
            items.append(self.node(head=not items))
        if self.peek() in (".", "["):
            raise ParseError(
                "a part cannot follow a form: use (. X Y)",
                self.pos(),
                rules=("no-name-part-after-form",),
            )
        # (head_ …) is (head none …): the form has no name.
        if items and (head := _unnamed(items[0])) is not None:
            items = [head, NoneLit(items[0].pos), *items[1:]]
        return Form(tuple(items), pos)

    # A { that starts a value opens a list, and a [ a point; a [ right after a name indexes it
    # (see access), and one right after a list or a point too: {a b c}[h] is (. {a b c} h).
    def list_literal(self) -> Node:
        what = "list" if self.peek() == "{" else "point"
        pos = self.pos()
        items = self.items_in(what)
        whole: Node = ListLit(items, pos) if what == "list" else PointLit(items, pos)
        while self.peek() == "[":
            bracket = self.pos()
            index = self.items_in("brackets")
            if len(index) != 1:
                raise ParseError(
                    f"brackets after a {what} hold one position", bracket, rules=("name-brackets",)
                )
            whole = Form((Name((".",), bracket), whole, index[0]), whole.pos)
        if self.peek() and not (
            _is_delimiter(self.peek()) or self.peek() in "]}" or self.ends_braces()
        ):
            _check_char(self.peek(), self.pos())
            raise ParseError(
                f"unexpected {self.peek()!r} after a {what}", self.pos(), rules=("adjacent-items",)
            )
        return whole

    def items_in(self, what: str) -> tuple[Node, ...]:
        """The items between a [ and its ], or a { and its }; what names them in an error."""
        pos = self.pos()
        opening = self.advance()
        closing = "]" if opening == "[" else "}"
        items: list[Node] = []
        while True:
            self.skip_blank()
            if not self.peek():
                raise ParseError(f"unclosed {opening!r}", pos, rules=("lists",))
            if self.peek() == closing:
                self.advance()
                break
            if self.peek() in ")]}":
                raise ParseError(
                    f"expected {closing!r} to close the {what}", self.pos(), rules=("lists",)
                )
            items.append(self.node())
        return tuple(items)

    def run(self) -> str:
        start = self.i
        while self.peek() and not _ends_run(self.peek()):
            _check_char(self.peek(), self.pos())
            self.advance()
        return self.src[start : self.i]

    def atom(self, head: bool = False) -> Node:
        pos = self.pos()
        node = self.operand(head)
        if self.peek() in ("|", "&"):
            sep = self.peek()
            items = [node]
            while self.peek() in ("|", "&"):
                if self.peek() != sep:
                    # A word holds | or &, not both (Rule broadened-types).
                    raise ParseError(
                        "a type joins its words with | or with &, not both",
                        self.pos(),
                        rules=("broadened-types",),
                    )
                self.advance()
                if not self.peek() or _is_delimiter(self.peek()) or self.peek() in "|&]}":
                    raise ParseError(
                        f"expected a type after '{sep}'", self.pos(), rules=("broadened-types",)
                    )
                items.append(self.operand(head))
            node = Bar(tuple(items), pos) if sep == "|" else Amp(tuple(items), pos)
        # A word ends at '{', so {…} right after it would otherwise be read as an item of its own.
        if self.peek() == "{":
            raise ParseError("a space must come before '{'", self.pos(), rules=("adjacent-items",))
        return node

    def operand(self, head: bool = False) -> Node:
        """A word; head is true when it may be the head of a form, and so end with '_'."""
        pos = self.pos()
        text = self.run()
        if not text:
            raise ParseError(f"unexpected {self.peek()!r}", pos, rules=("word-ends",))
        if self.peek() == "[":
            return self.access(text, pos)
        if text in OPERATORS or text == ".":
            return Name((text,), pos)
        if text in ("true", "false"):
            return BoolLit(text == "true", pos)
        if text == "none":
            return NoneLit(pos)
        if "@" in text:
            raise ParseError(
                "'@' follows only the name of a head, as in r@1", pos, rules=("prefix-forms",)
            )
        if text == "_":
            raise ParseError(
                "_ is not a name: write none, or head_ for a form with no name",
                pos,
                rules=("name-underscore",),
            )
        if (number := _number(text, pos)) is not None:
            return number
        if LOOKS_NUMERIC_RE.match(text):
            raise ParseError(f"invalid number {text!r}", pos, rules=("word-ends",))
        # In (line|none_ …) only the last word of the head may end with '_'. form() takes it off.
        if head and self.peek() not in ("|", "&") and text.endswith("_"):
            if text == "none_":
                return Name((text,), pos)
            *parts, last = _name_parts(text[:-1], pos)
            return Name((*parts, f"{last}_"), pos)
        return Name(tuple(_name_parts(text, pos)), pos)

    def access(self, text: str, pos: Pos) -> Name:
        if text in OPERATORS or text in LITERALS or LOOKS_NUMERIC_RE.match(text):
            raise ParseError(
                f"only names can be indexed, got {text!r}", pos, rules=("name-brackets",)
            )
        parts = _name_parts(text, pos)
        while self.peek() == "[":
            bracket = self.pos()
            self.advance()
            self.skip_blank()
            if self.peek() == "]":
                raise ParseError("empty index", bracket, rules=("name-brackets",))
            if not self.peek():
                raise ParseError("unclosed '['", bracket, rules=("name-brackets",))
            if (cut := self.slice_part(bracket)) is not None:
                parts.append(cut)
                if self.peek() == ".":
                    raise ParseError(
                        "a part cannot follow a slice: use (. X Y)",
                        self.pos(),
                        rules=("name-brackets",),
                    )
                continue
            items = [self.node()]
            self.skip_blank()
            if self.peek() == ":":
                parts.append(self.slice_part(bracket, items[0]))
                continue
            while self.peek() and self.peek() not in "])}":
                items.append(self.node())
                self.skip_blank()
            if self.peek() != "]":
                raise ParseError("expected ']' after '['", bracket, rules=("name-brackets",))
            self.advance()
            parts.append(items[0] if len(items) == 1 else Brackets(tuple(items), bracket))
            if self.peek() == ".":
                self.advance()
                part_pos = self.pos()
                part = self.run()
                if not part:
                    raise ParseError(
                        "expected a name after '.'", part_pos, rules=("name-characters",)
                    )
                parts.extend(_name_parts(part, part_pos, after_dot=True))
        if self.peek() and not _ends_run(self.peek()):
            _check_char(self.peek(), self.pos())
            raise ParseError(
                f"unexpected {self.peek()!r} after index", self.pos(), rules=("name-brackets",)
            )
        return Name(tuple(parts), pos)

    def slice_part(self, bracket: Pos, start: Node | None = None) -> Form | None:
        """The rest of N[A:B], N[A:] or N[:B] after its A, as the part (: A B), where none stands
        for an end that is left out. None when no ':' comes next."""
        if self.peek() != ":":
            return None
        self.advance()
        self.skip_blank()
        end: Node = NoneLit(bracket)
        if self.peek() and self.peek() != "]":
            end = self.node()
            self.skip_blank()
        if self.peek() != "]":
            raise ParseError("expected ']' after '['", bracket, rules=("name-brackets",))
        self.advance()
        return Form((Name((":",), bracket), start or NoneLit(bracket), end), bracket)

    # Inside an interpolated string's braces, a value may end at the closing brace or a format spec.
    def ends_braces(self) -> bool:
        return self.in_braces > 0 and self.peek() in "}:"

    def expect_delimiter(self):
        if self.peek() and not (
            _is_delimiter(self.peek()) or self.peek() in "]}" or self.ends_braces()
        ):
            _check_char(self.peek(), self.pos())
            raise ParseError(
                "expected whitespace, '(', ')' or ';' after a string",
                self.pos(),
                rules=("adjacent-items",),
            )

    def escape(self, start: Pos) -> str:
        pos = self.pos()
        self.advance()
        ch = self.peek()
        if not ch:
            raise ParseError("unterminated string", start, rules=("string-literals",))
        if ch not in ESCAPES:
            raise ParseError(f"invalid escape '\\{ch}'", pos, rules=("string-literals",))
        self.advance()
        return ESCAPES[ch]

    def string(self) -> StrLit:
        pos = self.pos()
        self.advance()
        chars: list[str] = []
        while True:
            ch = self.peek()
            if not ch:
                raise ParseError("unterminated string", pos, rules=("string-literals",))
            if ch == "'":
                self.advance()
                break
            chars.append(self.escape(pos) if ch == "\\" else self.advance())
        self.expect_delimiter()
        return StrLit("".join(chars), pos)

    def color_literal(self) -> Node:
        """#'red', #'#f00' or #'f00': a CSS color name, transparent, or hex digits. With braces,
        #'{h}' is (color-of f'{h}') (Rule color-literals)."""
        pos = self.pos()
        whole = self.interp_string()
        pieces = whole.items[1:]
        if not all(isinstance(piece, StrLit) for piece in pieces):
            return Form((Name(("color-of",), pos), whole), pos)
        text = "".join(piece.value for piece in pieces)
        value = color_of(text)
        if value is None:
            raise ParseError(
                f"'{text}' is not a color: write a CSS color name or hex digits",
                pos,
                rules=("color-literals",),
            )
        return ColorLit(value, pos)

    def tex_string(self) -> StrLit:
        """$'…': LaTeX, which uses backslashes everywhere, so only \\' is an escape. \\\\ is
        kept whole, so that it never escapes the quote after it."""
        pos = self.pos()
        self.advance()
        self.advance()
        chars: list[str] = []
        while True:
            ch = self.peek()
            if not ch:
                raise ParseError("unterminated string", pos, rules=("string-literals",))
            if ch == "'":
                self.advance()
                break
            if ch == "\\" and self.peek(1) == "'":
                self.advance()
            elif ch == "\\" and self.peek(1) == "\\":
                chars.append(self.advance())
            chars.append(self.advance())
        self.expect_delimiter()
        return StrLit("".join(chars), pos, tex=True)

    def interp_string(self, parts_may_follow: bool = False) -> Form:
        """f'…', or the string of @'…': two characters open it. It is (concat PIECE…): each piece
        of text, as long as possible, a string literal, each {X} (fmt X) and each {X:S}
        (fmt X 'S'), each at the position of its text."""
        pos = self.pos()
        self.advance()
        self.advance()
        parts: list[Node] = [Name(("concat",), pos)]
        text: list[str] = []
        start = pos

        def flush():
            if text:
                parts.append(StrLit("".join(text), start))
                text.clear()

        while True:
            ch = self.peek()
            if not ch:
                raise ParseError("unterminated string", pos, rules=("string-literals",))
            if ch == "'":
                self.advance()
                break
            if not text:
                start = self.pos()
            if ch == "\\":
                text.append(self.escape(pos))
            elif ch == "{" and self.peek(1) == "{":
                self.advance()
                self.advance()
                text.append("{")
            elif ch == "}" and self.peek(1) == "}":
                self.advance()
                self.advance()
                text.append("}")
            elif ch == "}":
                raise ParseError(
                    "unmatched '}': write '}}' for a literal brace",
                    self.pos(),
                    rules=("interpolated-strings",),
                )
            elif ch == "{":
                flush()
                parts.append(self.interp_part())
            else:
                text.append(self.advance())
        flush()
        if not parts_may_follow:
            self.expect_delimiter()
        return Form(tuple(parts), pos)

    def skip_space_in_braces(self):
        """Whitespace around the expression in braces. A comment there would run to the end of the
        line, and so could hide the closing brace and the end of the string."""
        while self.peek() and self.peek() in WHITESPACE:
            self.advance()
        if self.peek() == ";":
            raise ParseError(
                "no comment may be written in the braces of an interpolated string",
                self.pos(),
                rules=("interpolated-strings",),
            )

    def ends_string(self, quote: int, depth: int) -> bool:
        """Whether a quote inside depth open braces of interpolated strings ends the innermost
        of these strings: what may follow a string comes next, and fewer than depth braces are
        closed later in the line."""
        after = quote + 1
        if after < len(self.src) and not (
            _is_delimiter(self.src[after]) or self.src[after] in "]}"
        ):
            return False
        closed = 0
        while found := CLOSES.match(self.src, after):
            closed, after = closed + 1, found.end()
        return closed < depth

    def unclosed(self, brace: Pos, rules: tuple[str, ...]) -> ParseError:
        msg = (
            "unclosed '{': write '}' before the quote that ends the string, or '{{' for a literal"
            " brace"
        )
        return ParseError(msg, brace, rules)

    def interp_part(self) -> Form:
        brace, opened = self.pos(), self.i
        self.advance()
        self.skip_space_in_braces()
        if self.peek() in ("}", ":", ""):
            raise ParseError(
                "expected an expression inside braces", brace, rules=("interpolated-strings",)
            )
        # Inside braces, '}' and ':' may follow a string or a list. The braces are counted, since
        # these may be inside a string that is itself inside braces, as in f'{f'{a}'}'.
        self.in_braces += 1
        try:
            expr = self.node()
        except ParseError as e:
            # A quote right after a value ends the string, so the braces are the mistake, and not
            # the word with the quote in it.
            at = opened
            for _ in range(e.pos.line - brace.line):
                at = self.src.index("\n", at) + 1
            at += e.pos.col - (brace.col if e.pos.line == brace.line else 1)
            word = WORD_TO_QUOTE.match(self.src, at)
            if word and self.ends_string(word.end() - 1, self.in_braces):
                raise self.unclosed(brace, e.rules) from None
            raise
        finally:
            self.in_braces -= 1
        self.skip_space_in_braces()
        spec = None
        if self.peek() == ":":
            self.advance()
            at, start = self.pos(), self.i
            while self.peek() and self.peek() not in "{}[]'":
                self.advance()
            spec = StrLit(self.src[start : self.i], at)
            if self.peek() and self.peek() in "{[]":
                raise ParseError(
                    "a format spec cannot hold braces or brackets",
                    self.pos(),
                    rules=("interpolated-strings",),
                )
        if self.peek() != "}":
            text = TEXT_TO_QUOTE.match(self.src, self.i)
            if text and self.ends_string(text.end() - 1, self.in_braces + 1):
                raise self.unclosed(brace, ("interpolated-strings",))
            if spec is not None and self.peek() == "'":
                raise ParseError(
                    "a format spec cannot hold a quote: write \\' outside the braces",
                    brace,
                    rules=("interpolated-strings",),
                )
            raise ParseError(
                "expected a single expression and '}' inside braces",
                brace,
                rules=("interpolated-strings",),
            )
        self.advance()
        head = Name(("fmt",), brace)
        return Form((head, expr) if spec is None else (head, expr, spec), brace)

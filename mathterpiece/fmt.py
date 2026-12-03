"""mtp fmt: a source file in the house layout (docs/data-model.md, "The mtp command"). Each line
is indented as the Emacs mode (editors/mtp-mode.el) indents it, trailing spaces are dropped, at
most one blank line is kept in a row, (doc 'text') is written doc@'text', (free X) is written
free@X when it fits on its line, and nothing else changes: it works on lines, not on parsed forms,
so comments and how the author broke the lines stay as written."""

import re
from dataclasses import dataclass, field

from mathterpiece.parse import ParseError, parse

# How many positional arguments each form takes before its body, counting its name: their lines go
# 4 in from the form's opening parenthesis, its body's 2. The same table as the Emacs mode's.
INDENT = {
    "scene": 1,
    "group": 1,
    "row": 1,
    "column": 1,
    "circle": 1,
    "rect": 1,
    "ellipse": 1,
    "line": 1,
    "triangle": 1,
    "polyline": 1,
    "polygon": 1,
    "bezier": 1,
    "arc": 1,
    "ring": 1,
    "text": 2,
    "parametric": 3,
    "font": 1,
    "record": 1,
    "palette": 1,
    "interface": 1,
    "colormap": 2,
    "formula": 2,
    "term": 1,
    "display": 2,
    "movement": 2,
    "rand-seed": 2,
    "real": 2,
    "int": 2,
    "ratio": 2,
    "complex": 2,
    "unit": 2,
    "nonneg": 2,
    "angle": 2,
    "bool": 2,
    "string": 2,
    "point": 2,
    "list": 2,
    "color": 2,
    "curve": 2,
    "var": 3,
    "type": 2,
    "motif": 2,
    "variant": 2,
    "func": 2,
    "animation": 2,
    "canvas": 1,
    "readout": 2,
    "slider": 2,
    "dial": 2,
    "range-slider": 3,
    "number-field": 2,
    "text-field": 2,
    "select": 2,
    "multi-select": 2,
    "button": 1,
    "play": 1,
    "stepper": 1,
    "toggle": 2,
    "move": 1,
    "jump": 2,
    "wait": 1,
    "with-lag": 0,
    "at-once": 0,
    "in-order": 0,
    "on-drag": 2,
    "on-click": 1,
    "on-release": 1,
    "on-dragstart": 1,
    "on-dragend": 1,
    "on-view": 0,
    "on-enter": 1,
    "on-leave": 1,
    "on-ready": 0,
    "on-live": 0,
    "on-quiet": 0,
    "on-show": 1,
    "on-hide": 1,
    "on-pointermove": 2,
    "defaults": 0,
    "exists-when": 1,
    "collect": 2,
    "when": 1,
    "foreach": 2,
    "let": 1,
    "fn": 1,
    "if": 2,
}
# Forms that take a name, so that (head_ …), or one with a list where its name would be, has one
# positional argument fewer before its body.
NAMED = {
    "angle",
    "animation",
    "arc",
    "bezier",
    "bool",
    "button",
    "canvas",
    "circle",
    "color",
    "colormap",
    "column",
    "complex",
    "curve",
    "dial",
    "display",
    "ellipse",
    "font",
    "formula",
    "func",
    "group",
    "int",
    "interface",
    "line",
    "list",
    "motif",
    "movement",
    "multi-select",
    "nonneg",
    "number-field",
    "palette",
    "parametric",
    "play",
    "point",
    "polygon",
    "polyline",
    "range-slider",
    "ratio",
    "readout",
    "real",
    "record",
    "rect",
    "ring",
    "row",
    "scene",
    "select",
    "slider",
    "stepper",
    "string",
    "text",
    "text-field",
    "toggle",
    "triangle",
    "type",
    "unit",
    "var",
    "variant",
}
# Forms that take a body, and their keyword arguments. A keyword argument on a line of its own goes
# 4 in, like a positional argument, so it reads apart from the body at 2. The same table as the
# Emacs mode's.
KEYWORDS = {
    "scene": {"background", "doc", "rotate", "scale-x", "scale-y", "shift", "shift-x", "shift-y"},
    "group": {
        "align",
        "clip",
        "dash",
        "defaults",
        "doc",
        "fill",
        "fill-opacity",
        "fixed-size",
        "gap",
        "line-cap",
        "line-join",
        "opacity",
        "pos",
        "rotate",
        "scale-x",
        "scale-y",
        "shift",
        "shift-x",
        "shift-y",
        "stroke",
        "stroke-opacity",
        "stroke-width",
        "x",
        "y",
    },
    "row": {
        "align",
        "clip",
        "dash",
        "defaults",
        "doc",
        "fill",
        "fill-opacity",
        "fixed-size",
        "gap",
        "line-cap",
        "line-join",
        "opacity",
        "pos",
        "rotate",
        "scale-x",
        "scale-y",
        "shift",
        "shift-x",
        "shift-y",
        "stroke",
        "stroke-opacity",
        "stroke-width",
        "x",
        "y",
    },
    "column": {
        "align",
        "clip",
        "dash",
        "defaults",
        "doc",
        "fill",
        "fill-opacity",
        "fixed-size",
        "gap",
        "line-cap",
        "line-join",
        "opacity",
        "pos",
        "rotate",
        "scale-x",
        "scale-y",
        "shift",
        "shift-x",
        "shift-y",
        "stroke",
        "stroke-opacity",
        "stroke-width",
        "x",
        "y",
    },
    "canvas": {
        "doc",
        "height",
        "pan",
        "rotate",
        "scale-x",
        "scale-y",
        "shift",
        "shift-x",
        "shift-y",
        "width",
        "x",
        "y",
        "zoom",
    },
    "animation": {"doc"},
    "with-lag": {"defaults", "duration", "ease", "lag", "rounds"},
    "at-once": {"defaults", "duration", "ease", "lag", "rounds"},
    "in-order": {"defaults", "duration", "ease", "lag", "rounds"},
    "motif": {"doc"},
    "variant": {"doc"},
    "func": {"doc"},
    "record": {"doc"},
    "palette": {"doc"},
    "formula": {"defaults", "doc"},
    "display": {"doc", "kind"},
    "readout": {"doc", "font"},
}
# Forms that take no body: every item after their positional arguments goes 4 in. The same list
# as the Emacs mode's.
NO_BODY = {
    "angle",
    "arc",
    "bezier",
    "bool",
    "button",
    "circle",
    "color",
    "colormap",
    "complex",
    "curve",
    "defaults",
    "dial",
    "ellipse",
    "font",
    "int",
    "interface",
    "jump",
    "line",
    "list",
    "move",
    "movement",
    "multi-select",
    "nonneg",
    "number-field",
    "on-click",
    "on-drag",
    "on-dragend",
    "on-dragstart",
    "on-enter",
    "on-hide",
    "on-leave",
    "on-live",
    "on-pointermove",
    "on-quiet",
    "on-ready",
    "on-release",
    "on-show",
    "on-view",
    "parametric",
    "play",
    "point",
    "polygon",
    "polyline",
    "rand-seed",
    "range-slider",
    "ratio",
    "real",
    "rect",
    "ring",
    "select",
    "slider",
    "stepper",
    "string",
    "term",
    "text",
    "text-field",
    "toggle",
    "triangle",
    "unit",
    "var",
    "wait",
}
OPEN, CLOSE = "([{", ")]}"
_DOC = re.compile(r"\(doc\s+('(?:[^'\\]|\\.)*')\s*\)")
_FREE = re.compile(r"\(free\s+")


@dataclass
class _Frame:
    col: int
    bracket: str
    # The columns and lines where its items start, in order: the head first.
    items: list[tuple[int, int]] = field(default_factory=list)
    head: str | None = None
    second: str = ""


def layout(src: str) -> str:
    out: list[str] = []
    stack: list[_Frame] = []
    in_string = False
    blank = 0
    for number, raw in enumerate(src.split("\n")):
        line = raw.rstrip()
        if not in_string:
            if not line.strip():
                blank += 1
                continue
            text = _sugar(line.lstrip())
            line = " " * (_indent(stack, text) if stack else 0) + text
        if out and blank:
            out.append("")
        blank = 0
        out.append(line)
        in_string = _scan(line, number, stack, in_string)
    return "\n".join(out) + "\n"


def _sugar(line: str) -> str:
    """The line with each (doc 'text') outside strings and comments written doc@'text', and each
    (free X) that _free_sugar allows written free@X. It starts outside a string: a line that
    starts inside one is left as it is."""
    out, i, in_string = [], 0, False
    while i < len(line):
        c = line[i]
        if in_string:
            out.append(line[i : i + 2] if c == "\\" else c)
            i += 2 if c == "\\" else 1
            in_string = c != "'"
            continue
        if c == ";":
            out.append(line[i:])
            break
        if m := _DOC.match(line, i):
            out.append("doc@" + m.group(1))
            i = m.end()
            continue
        if c == "(" and (free := _free_sugar(line, i)) is not None:
            out.append(free[0])
            i = free[1]
            continue
        in_string = c == "'"
        out.append(c)
        i += 1
    return "".join(out)


def _free_sugar(line: str, i: int) -> tuple[str, int] | None:
    """free@X, and where (free X) ends, for a (free X) at i that ends on the line and means the
    same written free@X. The parser decides that, since the text around X decides it too."""
    before = line[i - 1] if i else " "
    if not (before.isspace() or before in OPEN):
        return None
    m = _FREE.match(line, i)
    if m is None:
        return None
    end = _item_end(line, m.end())
    if end is None:
        return None
    item = line[m.end() : end]
    close = end
    while close < len(line) and line[close].isspace():
        close += 1
    if close == len(line) or line[close] != ")":
        return None
    # (free x)y holds two items, and free@xy one.
    after = line[close + 1 : close + 2]
    if after and not (after.isspace() or after in CLOSE + ";(") and not item.endswith(")"):
        return None
    try:
        if parse(f"(f free@{item})") != parse(f"(f (free {item}))"):
            return None
    except ParseError:
        return None
    return "free@" + item, close + 1


def _item_end(line: str, start: int) -> int | None:
    """Where the item that starts at start ends, when it ends on the line before a comment."""
    depth, quoted, j = 0, False, start
    while j < len(line):
        c = line[j]
        if quoted:
            j += 2 if c == "\\" else 1
            quoted = c != "'"
            continue
        if c == "'":
            quoted = True
        elif c in OPEN:
            depth += 1
        elif c in CLOSE:
            if depth == 0:
                return j
            depth -= 1
        elif c == ";":
            return None
        elif c.isspace() and depth == 0:
            return j
        j += 1
    return None if quoted or depth else j


def _indent(stack: list[_Frame], text: str) -> int:
    f = stack[-1]
    if f.bracket in "[{" or f.head is None:
        return f.col + 1
    # A docstring reads with the body, whatever form it documents.
    if text.startswith("doc@"):
        return f.col + 2
    unnamed = f.head.endswith("_")
    base = f.head.removesuffix("_").split("|")[0]
    count = INDENT.get(base)
    if count is None:
        # A call: under its first argument, when that is on the head's line.
        if len(f.items) > 1 and f.items[1][1] == f.items[0][1]:
            return f.items[1][0]
        return f.col + 1
    # The item after the head is this line's first when the head ends its own line.
    second = f.second if len(f.items) > 1 else text[:1]
    if base in NAMED and (unnamed or (second != "" and second in OPEN)):
        count = max(0, count - 1)
    # (foreach ((i n) (j m)) …) has its bindings in one list, where (foreach i n …) has two items.
    if base == "foreach" and second == "(":
        count = 1
    before = len(f.items) - 1
    if before < count or base in NO_BODY:
        return f.col + 4
    head = re.match(r"\(([^\s(){}\[\]';]+)", text)
    if head is not None and head.group(1) in KEYWORDS.get(base, ()):
        return f.col + 4
    return f.col + 2


def _scan(line: str, number: int, stack: list[_Frame], in_string: bool) -> bool:
    """Follows the line's brackets, strings and comments into stack; gives whether a string is
    still open at its end."""
    i, atom = 0, False
    while i < len(line):
        c = line[i]
        if in_string:
            if c == "\\":
                i += 2
                continue
            if c == "'":
                in_string = False
            i += 1
            continue
        if c == ";":
            break
        if c.isspace():
            atom = False
        elif c == "'" or (c == "$" and line[i + 1 : i + 2] == "'"):
            # The text of doc@'text' is part of the same item.
            if not atom:
                _item(stack, i, number, line)
            in_string, atom = True, False
            i += 2 if c == "$" else 1
            continue
        elif c in OPEN:
            # g[0] indexes g: the bracket is part of the name, not an item of its own.
            if not (c == "[" and atom):
                _item(stack, i, number, line)
            stack.append(_Frame(i, c))
            atom = False
        elif c in CLOSE:
            if stack:
                stack.pop()
            atom = True
        else:
            if not atom:
                _item(stack, i, number, line)
            atom = True
        i += 1
    return in_string


def _item(stack: list[_Frame], col: int, number: int, line: str) -> None:
    if not stack:
        return
    f = stack[-1]
    f.items.append((col, number))
    word = line[col:]
    end = next((k for k, ch in enumerate(word) if ch.isspace() or ch in OPEN + CLOSE), len(word))
    if len(f.items) == 1 and f.bracket == "(" and word[:1] not in OPEN + "'$":
        f.head = word[:end]
    elif len(f.items) == 2:
        f.second = word[:1]

"""Checks that the LaTeX of a formula can be typeset (Rule formula-latex, docs/spec/formulas.md).

The page typesets with MathJax 3.2.2, so this follows the parser of MathJax: the same reading of
arguments, and the same stack of open groups, tables and environments. It builds only what decides
whether a string is an error. latex_commands.json lists the commands, and scripts/latex_commands.cjs
writes it. scripts/latex_compare.py compares the two on random strings."""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

MAX_MACROS = 1000
MAX_BUFFER = 5 * 1024

NUMBER = re.compile(r"[0-9]+(?:\{,\}[0-9]{3})*(?:\.[0-9]*)?|\.[0-9]+")
COMMAND = re.compile(r"([a-zA-Z]+) ?|.", re.S)
UNIT = r"(em|ex|pt|pc|px|in|cm|mm|mu)"
DIMEN = r"\s*([-+]?(\.\d+|\d+([.,]\d*)?))\s*" + UNIT
SPACE = re.compile(r"\s")


class LatexError(Exception):
    """Why a string cannot be typeset."""


@cache
def _table() -> dict:
    return json.loads(Path(__file__).with_name("latex_commands.json").read_text("utf-8"))


def latex_problem(tex: str) -> str | None:
    """Why a string of LaTeX cannot be typeset, or None when it can."""
    try:
        _Parser(tex, {}, _Shared()).node()
    except LatexError as e:
        return str(e)
    except RecursionError:
        return "a command is defined by itself"
    return None


class _Node:
    """A part of a formula: only what the commands after it look at."""

    __slots__ = ("kind", "kids", "moves", "accepts", "operator", "row", "spaces")

    def __init__(self, kind, kids=(), moves=None, accepts=False, operator=False, row=False):
        self.kind = kind
        self.kids = list(kids)
        # Whether its scripts go above and below it, as those of a sum do. None when nothing
        # has set it.
        self.moves = moves
        # Whether it takes another script beside the one that it has.
        self.accepts = accepts
        self.operator = operator
        # Whether it stands for several nodes with nothing around them.
        self.row = row

    @property
    def scripts(self) -> bool:
        return self.kind in ("msubsup", "msup")

    @property
    def under_over(self) -> bool:
        return self.kind in ("munderover", "mover", "munder")

    def kid(self, k: int) -> _Node | None:
        return self.kids[k] if k < len(self.kids) else None

    def embellished(self) -> bool:
        """Whether it is an operator, or one with scripts or a box around it."""
        if self.kind == "mo":
            return True
        if self.row or self.kind == "mrow":
            real = [x for x in self.kids if x is not None and not x.is_space()]
            return len(real) == 1 and real[0].embellished()
        if self.kind in WRAPS or self.scripts or self.under_over:
            return bool(self.kids) and self.kids[0] is not None and self.kids[0].embellished()
        return False

    def is_space(self) -> bool:
        if self.kind in ("mspace", "mtext"):
            return True
        if self.kind in ("mstyle", "mpadded", "mphantom", "mrow") or self.row:
            return all(x is None or x.is_space() for x in self.kids)
        return False

    def core(self) -> _Node:
        if self.kind == "mo" or not self.embellished():
            return self
        if self.row or self.kind == "mrow":
            return next(x for x in self.kids if x is not None and not x.is_space()).core()
        return self.kids[0].core()


WRAPS = ("atom", "mstyle", "mpadded", "mphantom", "mfrac")


class _Item:
    """An entry of the stack: an open group, environment or table, or something that waits for what
    comes after it."""

    OPEN = frozenset({"start", "open", "left", "begin", "array", "eqnarray", "flalign"}) | {
        "multline",
        "multlined",
        "equation",
        "beginEnv",
        "braket",
    }
    CLOSE = frozenset({"stop", "close", "over", "right", "middle", "end", "cell"})
    ARRAYS = frozenset({"array", "eqnarray", "flalign", "multline", "multlined"})

    def __init__(self, kind: str, nodes=(), **props):
        self.kind = kind
        self.nodes = list(nodes)
        self.props = props
        self.env: dict | None = {} if self.is_open else None
        self.rows = 0
        self.cells = 0

    @property
    def is_open(self) -> bool:
        return self.kind in self.OPEN

    @property
    def is_close(self) -> bool:
        return self.kind in self.CLOSE

    @property
    def is_array(self) -> bool:
        return self.kind in self.ARRAYS

    @property
    def first(self) -> _Node | None:
        return self.nodes[-1] if self.nodes else None

    def whole(self) -> _Node:
        if len(self.nodes) == 1:
            return self.nodes[0]
        return _Node("row", self.nodes, row=True)


class _Shared:
    """What the parsers of one formula share: the commands that it defines, and its tags."""

    def __init__(self):
        self.macros: dict = {"term": ["Macro", "\\class{term-#1}{#2}", 2]}
        self.delimiters: set = set()
        self.tag_forms: set = set()
        self.environments: dict = {}
        self.labels: set = set()
        self.tag = _Tag()
        self.tags: list[_Tag] = []


class _Tag:
    def __init__(self, env: str = "", taggable: bool = False):
        self.env = env
        self.taggable = taggable
        self.tag: str | None = None
        self.label = ""


ERRORS = {
    "end": "an \\end with no \\begin",
    "close": "a } with no { before it",
    "right": "a \\right with no \\left",
    "middle": "a \\middle outside \\left and \\right",
}
FAIL, SUCCESS = (None, False), (None, True)


class _Parser:
    def __init__(self, tex: str, env: dict, shared: _Shared):
        self.tex = tex
        self.i = 0
        self.shared = shared
        self.macros = 0
        self.first_env = dict(env)
        self.env = self.first_env
        self.in_equation = False
        self.root: set = set()
        start = _Item("start")
        start.env = self.first_env
        self.stack = [start]
        while self.i < len(self.tex):
            c = self.tex[self.i]
            self.i += 1
            self.character(c)
        self.push(_Item("stop"))

    def node(self) -> _Node | None:
        """The one node that the string gives."""
        return self.top.first if self.top.kind == "mml" else None

    # The stack.

    @property
    def top(self) -> _Item:
        return self.stack[-1]

    def push(self, *what) -> None:
        for x in what:
            if x is None:
                continue
            item = x if isinstance(x, _Item) else _Item("mml", [x])
            given, success = self.check(self.top, item) if self.stack else SUCCESS
            if not success:
                continue
            if given is not None:
                self.pop()
                self.push(*given)
                continue
            self.stack.append(item)
            if item.env is not None:
                item.env.update(self.env)
                self.env = item.env
            else:
                item.env = self.env

    def pop(self) -> _Item:
        item = self.stack.pop()
        if not item.is_open:
            item.env = None
        self.env = (self.top.env or {}) if self.stack else {}
        return item

    def add(self, node: _Node | None) -> None:
        if node is not None and node.row:
            self.push(*node.kids)
        else:
            self.push(node)

    def check(self, top: _Item, item: _Item) -> tuple:
        """What the last entry of the stack does with the next one: the entries that take its
        place, or None, and whether the next one goes on the stack."""
        kind = top.kind
        if kind in ("start", "open") and item.kind == ("stop" if kind == "start" else "close"):
            whole = top.whole()
            return [_Item("mml", [whole if kind == "start" else _Node("atom", [whole])])], True
        if kind == "open" and item.kind == "stop":
            raise LatexError("a { is not closed")
        if kind == "prime":
            base, prime = self.primed(top)
            if not base.scripts or base.kind == "msup":
                return [_Node("msup", [base, prime]), item], True
            base.kids[2] = prime
            return [base, item], True
        if kind == "subsup":
            return self.script(top, item)
        if kind == "over":
            if item.kind == "over":
                raise LatexError("\\over is used twice in one group")
            if item.is_close:
                return [_Node("mfrac", [top.props.get("num"), top.whole()]), item], True
        elif kind == "left":
            if item.kind == "right":
                return [_Node("mrow", [_Node("mo"), top.whole(), _Node("mo")])], True
            if item.kind == "middle":
                top.nodes += [_Node("atom"), _Node("mo"), _Node("atom")]
                top.env = {}
                return [top], True
            if item.kind == "stop":
                raise LatexError("a \\left has no \\right")
        elif kind in ("begin", "beginEnv", "equation"):
            if item.kind == "end":
                if kind == "equation":
                    self.end_tag()
                    return [top.whole(), item], True
                if item.props["name"] != top.props["name"]:
                    raise LatexError(
                        f"\\begin{{{top.props['name']}}} ended with \\end{{{item.props['name']}}}"
                    )
                if kind == "beginEnv" or not top.props.get("end"):
                    return [top.whole()], True
                return FAIL
            if item.kind == "stop":
                raise LatexError(f"\\begin{{{top.props['name']}}} has no \\end")
        elif kind == "style":
            if item.is_close:
                return [_Node("mstyle", top.nodes), item], True
        elif kind == "position":
            if item.is_close:
                raise LatexError(f"{top.props['name']} has no box after it")
            if item.kind == "mml":
                if top.props["move"] == "vertical":
                    return [_Node("mpadded", [item.whole()])], True
                return [_Node("mspace"), item, _Node("mspace")], True
        elif kind == "fn":
            if top.first is not None:
                if item.is_open:
                    return SUCCESS
                return [top.first, item], True
        elif kind == "not":
            if item.kind in ("open", "left"):
                return SUCCESS
            simple = item.kind == "mml" and item.first is not None
            if simple and item.first.kind in ("mo", "mi", "mtext") and not item.first.moves:
                return [item], True
            return [_Node("atom", [_Node("mpadded")]), item], True
        elif kind == "nonscript":
            return [item], True
        elif kind == "dots":
            return SUCCESS if item.kind in ("open", "left") else ([_Node("mo"), item], True)
        elif kind == "braket":
            if item.kind == "close":
                return [self.fenced(top)], True
            if item.kind == "mml":
                top.nodes.append(item.whole())
                return ([self.fenced(top)], True) if top.props["single"] else FAIL
        elif top.is_array and item.is_close and item.kind != "over":
            if item.props.get("entry") or item.props.get("row"):
                self.end_entry(top)
                if item.props.get("row"):
                    self.end_row(top)
                top.env.clear()
                return FAIL
            self.end_table(top)
            top.env.clear()
            table = _Node("mtable" if not top.props.get("fence") else "mrow", [_Node("mtable")])
            if top.props.get("closes"):
                if item.kind == "close":
                    return [table], True
                raise LatexError("a { is not closed")
            return [table, item], True
        return self.usual(top, item)

    @staticmethod
    def primed(top: _Item) -> list:
        if len(top.nodes) != 2:
            raise LatexError("a prime has nothing before it")
        return top.nodes

    def usual(self, top: _Item, item: _Item) -> tuple:
        if item.kind == "over" and top.is_open:
            item.props["num"] = top.whole()
            top.nodes.clear()
        if item.kind == "cell" and top.is_open:
            if item.props.get("break"):
                return FAIL
            raise LatexError(f"{item.props['name']} is outside a table")
        if item.is_close and item.kind in ERRORS:
            raise LatexError(ERRORS[item.kind])
        if item.kind != "mml":
            return SUCCESS
        if item.first is not None:
            top.nodes.append(item.first)
        return FAIL

    def script(self, top: _Item, item: _Item) -> tuple:
        if item.kind in ("open", "left"):
            return SUCCESS
        base, at = top.first, top.props["at"]
        if item.kind == "mml":
            primes = top.props["primes"]
            given = item.first
            if primes is not None:
                if at != 2:
                    base.kids[2] = primes
                else:
                    given = _Node("mrow", [primes, given])
            base.kids[at] = given
            if top.props["moves"] is not None:
                base.moves = top.props["moves"]
            return [base], True
        if item.kind == "stop":
            raise LatexError("a ^ or a _ has nothing after it")
        if self.usual(top, item)[1]:
            raise LatexError("the text after a ^ or a _ needs braces")
        return FAIL

    @staticmethod
    def fenced(top: _Item) -> _Node:
        return _Node("mrow", [_Node("mo"), top.whole(), _Node("mo")])

    # Tables.

    def end_entry(self, top: _Item) -> None:
        top.cells += 1
        top.nodes.clear()
        limit = top.props.get("most")
        if limit and top.cells > limit:
            raise LatexError("a row has too many &")

    def end_row(self, top: _Item) -> None:
        if top.kind in ("multline", "multlined") and top.cells != 1:
            raise LatexError("a row of multline has more than one column")
        if top.kind in ("eqnarray", "flalign"):
            self.shared.tag.label = ""
            self.shared.tag.tag = None
        top.rows += 1
        top.cells = 0

    def end_table(self, top: _Item) -> None:
        if top.nodes or top.cells:
            self.end_entry(top)
            self.end_row(top)
        if top.kind != "array":
            self.end_tag()

    def start_tag(self, env: str, taggable: bool) -> None:
        self.shared.tags.append(self.shared.tag)
        self.shared.tag = _Tag(env, taggable)

    def end_tag(self) -> None:
        self.shared.tag = self.shared.tags.pop() if self.shared.tags else _Tag()

    # Reading.

    def next(self) -> str:
        while self.i < len(self.tex) and SPACE.match(self.tex[self.i]):
            self.i += 1
        return self.tex[self.i] if self.i < len(self.tex) else ""

    def command(self) -> str:
        found = COMMAND.match(self.tex, self.i)
        if found is None:
            self.i += 1
            return " "
        self.i = found.end()
        return found[1] or found[0]

    def argument(self) -> str:
        c = self.next()
        if c == "":
            raise LatexError(f"{self.name} has no argument")
        if c == "}":
            raise LatexError("a } with no { before it")
        self.i += 1
        if c == "\\":
            return "\\" + self.command()
        if c != "{":
            return c
        start, depth = self.i, 1
        while self.i < len(self.tex):
            c = self.tex[self.i]
            self.i += 1
            if c == "\\":
                self.i += 1
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return self.tex[start : self.i - 1]
        raise LatexError("a { is not closed")

    def brackets(self, default: str | None = None) -> str | None:
        if self.next() != "[":
            return default
        self.i += 1
        start, depth = self.i, 0
        while self.i < len(self.tex):
            c = self.tex[self.i]
            self.i += 1
            if c == "{":
                depth += 1
            elif c == "\\":
                self.i += 1
            elif c == "}":
                depth -= 1
                if depth < 0:
                    raise LatexError("a } with no { before it, in brackets")
            elif c == "]" and depth == 0:
                return self.tex[start : self.i - 1]
        raise LatexError(f"a [ after {self.name} is not closed")

    def is_delimiter(self, c: str) -> bool:
        return c in self.shared.delimiters or c in _table()["delimiters"]

    def delimiter(self, braces: bool = False) -> None:
        c = self.next()
        self.i += 1
        if self.i <= len(self.tex):
            if c == "\\":
                c += self.command()
            elif c == "{" and braces:
                self.i -= 1
                c = self.argument().strip()
            if self.is_delimiter(c):
                return
        raise LatexError(f"{self.name} has no delimiter after it")

    def delimiter_argument(self) -> None:
        c = _trimmed(self.argument())
        if c and not self.is_delimiter(c):
            raise LatexError(f"{self.name} has no delimiter after it")

    def dimension(self) -> None:
        if self.next() == "{":
            if re.fullmatch(DIMEN + r"\s*", self.argument()):
                return
        elif found := re.match(DIMEN + " ?", self.tex[self.i :]):
            self.i += found.end()
            return
        raise LatexError(f"{self.name} takes a length, such as 2em")

    def up_to(self, token: str) -> str:
        self.next()
        start, depth = self.i, 0
        while self.i < len(self.tex):
            at = self.i
            c = self.next()
            self.i += 1
            if c == "\\":
                c += self.command()
            elif c == "{":
                depth += 1
            elif c == "}":
                if depth == 0:
                    raise LatexError("a } with no { before it")
                depth -= 1
            if depth == 0 and c == token:
                return self.tex[start:at]
        raise LatexError(f"{self.name} has no {token}")

    def star(self) -> bool:
        if self.next() == "*":
            self.i += 1
            return True
        return False

    def parsed(self, tex: str, env: dict | None = None) -> _Node | None:
        return _Parser(tex, self.env if env is None else env, self.shared).node()

    def parsed_argument(self) -> _Node | None:
        return self.parsed(self.argument())

    def replace(self, tex: str) -> None:
        """Puts the text of a macro before what is left to read."""
        self.tex = _joined(tex, self.tex[self.i :])
        self.i = 0

    def count(self) -> None:
        self.macros += 1
        if self.macros > MAX_MACROS:
            raise LatexError("a command is defined by itself")

    # Characters and commands.

    def character(self, c: str) -> None:
        if c in SPECIAL:
            getattr(self, SPECIAL[c])(c)
        elif c.isascii() and (c.isdigit() or c in ".,"):
            found = NUMBER.match(self.tex, self.i - 1)
            if found:
                self.i = found.end()
            self.push(_Node("mn" if found else "mo"))
        elif c.isascii() and c.isalpha():
            self.push(_Node("mi"))
        elif c == "\\":
            self.run(self.command())
        else:
            self.push(_Node("mo", operator=c in _table()["operators"]))

    def run(self, name: str) -> None:
        self.name = "\\" + name
        if name in self.shared.macros:
            method, *args = self.shared.macros[name]
        elif "\\" + name in self.shared.delimiters:
            method, args = "Symbol", ["mo", False, False]
        elif name in _table()["macros"]:
            method, *args = _table()["macros"][name]
        else:
            raise LatexError(f"there is no command \\{name}")
        getattr(self, "do_" + method, self.unknown)(*args)

    def unknown(self, *args) -> None:
        raise LatexError(f"{self.name} cannot be used in a formula")

    def nothing(self, c: str) -> None:
        pass

    def tilde(self, c: str) -> None:
        self.push(_Node("mtext"))

    def open(self, c: str) -> None:
        self.push(_Item("open"))

    def close(self, c: str) -> None:
        self.push(_Item("close"))

    def comment(self, c: str) -> None:
        end = self.tex.find("\n", self.i)
        self.i = len(self.tex) if end < 0 else end

    def hash(self, c: str) -> None:
        raise LatexError("a # is outside the definition of a command")

    def colon(self, c: str) -> None:
        self.push(_Node("mo"))

    def superscript(self, c: str) -> None:
        self.add_script(2, "two exponents on one base: use braces")

    def subscript(self, c: str) -> None:
        self.add_script(1, "two subscripts on one base: use braces")

    def add_script(self, at: int, twice: str) -> None:
        if self.next().isdigit() and self.next().isascii():
            # A script with no braces takes one digit.
            self.tex = f"{self.tex[: self.i + 1]} {self.tex[self.i + 1 :]}"
        primes = None
        if self.top.kind == "prime":
            base, primes = self.primed(self.top)
            self.pop()
        else:
            base = self.top.nodes.pop() if self.top.nodes else _Node("mi")
        there = 1 if base.kind == "mover" and at == 2 else at
        if base.kind == "msubsup" and base.kid(at) is not None:
            raise LatexError(twice)
        if base.under_over and base.kind != "mover" and base.kid(at) is not None:
            if not base.accepts:
                raise LatexError(twice)
        moves = base.moves
        if base.kind != "msubsup":
            if moves:
                if base.kind not in ("munderover", "munder") or base.kid(there) is not None:
                    base = _Node("munderover", [base, None, None], moves=True)
                while len(base.kids) < 3:
                    base.kids.append(None)
            else:
                base = _Node("msubsup", [base, None, None])
        self.push(_Item("subsup", [base], at=at, primes=primes, moves=moves))

    def prime(self, c: str) -> None:
        base = self.top.nodes.pop() if self.top.nodes else _Node("mi")
        if base.kind == "msubsup" and base.kid(2) is not None:
            raise LatexError("a prime after an exponent: use braces")
        while self.next() in ("'", "\u2019") and self.next():
            self.i += 1
        self.push(_Item("prime", [base, _Node("mo")]))

    def bar(self, c: str = "|") -> None:
        top = self.top
        if top.kind != "braket" or top.props["bars"] >= (top.props["most"] or 0):
            self.push(_Node("mo"))
            return
        if c == "|" and self.next() == "|":
            self.i += 1
        if not top.props["stretchy"]:
            self.push(_Node("mo"))
            return
        self.push(_Node("atom"))
        top.props["bars"] += 1
        self.push(_Node("mo"), _Node("atom"))

    def entry(self, c: str) -> None:
        self.push(_Item("cell", entry=True, name="&"))
        top = self.top
        env = top.props.get("cases")
        if env is None:
            return
        depth, close, i, m = 0, -1, self.i, len(self.tex)
        end = re.compile(r"\\end\s*\{" + re.escape(env) + r"\}") if env else None
        while i < m:
            c = self.tex[i]
            if c == "{":
                depth += 1
            elif c == "}":
                if depth == 0:
                    break
                depth -= 1
                if depth == 0 and close < 0:
                    close = i - self.i
            elif c == "&" and depth == 0:
                raise LatexError("a row of cases has more than one &")
            elif c == "\\":
                if re.match(r"\\cr[^a-zA-Z]|\\\\", self.tex[i:]) or end and end.match(self.tex, i):
                    break
                i += 1
            i += 1
        text = self.tex[self.i : i]
        if not re.match(r"\s*\\text[^a-zA-Z]", text) or close != len(text.rstrip()) - 1:
            self.text(_trimmed(text))
            self.push(_Node("mstyle"))
            self.i = i

    # Commands that only read arguments.

    def do_Symbol(self, kind: str, operator: bool, moves: bool) -> None:
        self.push(_Node(kind, moves=moves or None, operator=operator))

    def do_MathFont(self, *_) -> None:
        self.push(_Node("atom", [self.parsed_argument()]))

    def do_nothing(self, *_) -> None:
        pass

    do_SetFont = do_nothing

    def do_SetStyle(self, *_) -> None:
        self.push(_Item("style"))

    do_SetSize = do_SetStyle

    def do_Spacer(self, *_) -> None:
        self.push(_Node("mstyle", [_Node("mspace")]))

    def do_Tilde(self) -> None:
        self.push(_Node("mtext"))

    def do_LeftRight(self) -> None:
        self.delimiter()
        self.push(_Item(self.name[1:]))

    def do_NamedFn(self, *_) -> None:
        self.push(_Item("fn", [_Node("mi", operator=True)]))

    def do_NamedOp(self, *_) -> None:
        self.push(_Node("mo", moves=True, operator=True))

    def do_Limits(self, limits: int) -> None:
        op = self.top.first
        if op is None or not op.core().operator and op.moves is None:
            raise LatexError(f"{self.name} comes only after an operator")
        if op.under_over and not limits or op.scripts and limits:
            kids = [*op.kids, None, None][:3]
            op = _Node("munderover" if limits else "msubsup", kids, operator=op.operator)
            self.top.nodes[-1] = op
        op.moves = bool(limits)

    def do_Over(self, *fence) -> None:
        if not fence and self.name.endswith("withdelims"):
            self.delimiter()
            self.delimiter()
        if self.name.startswith("\\above"):
            self.dimension()
        self.push(_Item("over", name=self.name))

    def do_Sqrt(self) -> None:
        n = self.brackets()
        arg = self.argument()
        if arg == "\\frac":
            arg += "{" + self.argument() + "}{" + self.argument() + "}"
        self.parsed(arg)
        if n:
            self.root_of(n)
        self.push(_Node("msqrt"))

    def root_of(self, n: str) -> None:
        was = self.env.get("root")
        self.env["root"] = True
        self.parsed(n)
        self.env["root"] = was

    def do_Root(self) -> None:
        n = self.up_to("\\of")
        self.parsed_argument()
        self.root_of(n)
        self.push(_Node("mroot"))

    def do_MoveRoot(self, which: str) -> None:
        if not self.env.get("root"):
            raise LatexError(f"{self.name} is outside a root")
        if which in self.root:
            raise LatexError(f"{self.name} is used twice")
        if not re.search(r"-?[0-9]+", self.argument()):
            raise LatexError(f"{self.name} takes an integer")
        self.root.add(which)

    def do_Accent(self, *_) -> None:
        self.push(_Node("atom", [_Node("munderover", [self.parsed_argument(), None, _Node("mo")])]))

    def under_or_over(self, over: bool, stack, base: _Node | None) -> None:
        if base is not None and base.under_over and base.embellished():
            base = _Node("mrow", [_Node("mo"), base])
        mark = _Node("mo")
        kids = [base, None, mark] if over else [base, mark, None]
        node = _Node("munderover", kids, accepts=True)
        if stack:
            node = _Node("atom", [node], moves=True, operator=True)
        node.accepts = True
        self.push(node)

    def do_UnderOver(self, _c, stack=None) -> None:
        self.under_or_over(self.name[1] == "o", stack, self.parsed_argument())

    def do_UnderOverBracket(self) -> None:
        self.brackets()
        self.brackets()
        self.under_or_over(self.name[1] == "o", True, self.parsed_argument())

    def do_Overset(self) -> None:
        top, base = self.parsed_argument(), self.parsed_argument()
        self.push(_Node("mover", [base, top]))

    def do_Underset(self) -> None:
        under, base = self.parsed_argument(), self.parsed_argument()
        self.push(_Node("munder", [base, under]))

    def do_Overunderset(self) -> None:
        top, under, base = (self.parsed_argument() for _ in range(3))
        self.push(_Node("munderover", [base, under, top]))

    def do_TeXAtom(self, kind: int) -> None:
        if kind != 1:
            self.push(_Node("atom", [self.parsed_argument()]))
            return
        arg = self.argument()
        if re.fullmatch(r"\s*\\rm\s+([a-zA-Z0-9 ]+)", arg):
            node = _Node("mi", moves=True, operator=True)
        else:
            node = _Node("atom", [self.parsed(arg)], moves=True, operator=True)
        self.push(_Item("fn", [node]))

    def do_MmlToken(self) -> None:
        kind = self.argument()
        attrs = self.brackets("").lstrip()
        self.argument()
        known = _table()["tokens"].get(kind)
        if known is None:
            raise LatexError(f"{kind} is no element that holds text")
        while attrs:
            found = re.match(
                r"([a-z]+)\s*=\s*('[^']*'|\"[^\"]*\"|[^ ,]*)\s*,?\s*", attrs, re.IGNORECASE
            )
            if not found or found[1] not in known:
                raise LatexError(f"{attrs} is no attribute of {kind}")
            attrs = attrs[found.end() :]
        self.push(_Node(kind))

    def do_Strut(self) -> None:
        self.push(_Node("mrow", [_Node("mpadded")]))

    def do_Phantom(self, *_) -> None:
        self.push(_Node("atom", [_Node("mphantom", [self.parsed_argument()])]))

    def do_Smash(self) -> None:
        self.brackets("")
        self.push(_Node("atom", [_Node("mpadded", [self.parsed_argument()])]))

    def do_Lap(self) -> None:
        self.push(_Node("atom", [_Node("mpadded", [self.parsed_argument()])]))

    def do_RaiseLower(self) -> None:
        self.dimension()
        self.push(_Item("position", name=self.name, move="vertical"))

    def do_MoveLeftRight(self) -> None:
        self.dimension()
        self.push(_Item("position", name=self.name, move="horizontal"))

    def do_Hskip(self) -> None:
        self.dimension()
        self.push(_Node("mspace"))

    def do_Nonscript(self) -> None:
        self.push(_Item("nonscript"))

    def do_Rule(self, *_) -> None:
        for _ in range(3):
            self.dimension()
        self.push(_Node("mspace"))

    def do_rule(self) -> None:
        self.brackets()
        self.dimension()
        self.dimension()
        self.push(_Node("mspace"))

    def do_MakeBig(self, *_) -> None:
        self.delimiter(braces=True)
        self.push(_Node("atom", [_Node("mo")]))

    def do_BuildRel(self) -> None:
        self.parsed(self.up_to("\\over"))
        self.push(_Node("atom", [_Node("munderover", [self.parsed_argument(), None, None])]))

    def text(self, text: str) -> None:
        """Text with formulas in it, between $ or in \\( and \\)."""
        if not re.search(r"\\?[${}\\]|\\\(|\\(eq)?ref\s*\{", text):
            return
        i = start = depth = 0
        until = ""
        while i < len(text):
            c = text[i]
            i += 1
            if c == "$":
                if until == "$" and depth == 0:
                    self.parsed(text[start : i - 1], {})
                    until, start = "", i
                elif until == "":
                    until, start = "$", i
            elif c == "{" and until:
                depth += 1
            elif c == "}":
                if until == "}" and depth == 0:
                    self.parsed(text[start:i], {})
                    until, start = "", i
                elif until and depth:
                    depth -= 1
            elif c == "\\":
                found = re.match(r"(eq)?ref\s*\{", text[i:])
                if until == "" and found:
                    until, start = "}", i - 1
                    i += found.end()
                    continue
                c = text[i : i + 1]
                i += 1
                if c == "(" and until == "":
                    until, start = ")", i
                elif c == ")" and until == ")" and depth == 0:
                    self.parsed(text[start : i - 2], {})
                    until, start = "", i
                elif c and c in "${}\\" and until == "":
                    i -= 1
                    text = text[: i - 1] + text[i:]
        if until:
            raise LatexError("the formula in a text is not closed")

    def do_HBox(self, *_) -> None:
        arg = self.argument()
        self.text(arg)
        if arg:
            self.push(_Node("mrow" if re.search(r"[$\\]", arg) else "mtext"))

    def do_FBox(self) -> None:
        self.text(self.argument())
        self.push(_Node("menclose"))

    def do_FrameBox(self) -> None:
        self.brackets()
        self.brackets()
        self.do_FBox()

    def do_MtLap(self, *_) -> None:
        self.text(self.argument())
        self.push(_Node("mpadded"))

    def do_Not(self) -> None:
        self.push(_Item("not"))

    def do_Dots(self) -> None:
        self.push(_Item("dots"))

    def do_Matrix(self, open=None, close=None, _a=None, _s=None, _v=None, _t=None, cases=None, _=0):
        c = self.next()
        if c == "":
            raise LatexError(f"{self.name} has no argument")
        self.i += 1
        if c != "{":
            self.tex = c + "}" + self.tex[self.i :]
            self.i = 0
        table = _Item("array", closes=True, fence=bool(open or close))
        if cases:
            table.props["cases"] = ""
        self.push(table)

    def do_Cr(self) -> None:
        self.push(_Item("cell", row=True, name=self.name))

    def do_CrLaTeX(self, no_brackets: bool = False) -> None:
        if not no_brackets:
            if self.tex[self.i : self.i + 1] == "*":
                self.i += 1
            if self.tex[self.i : self.i + 1] == "[":
                size = self.brackets("")
                if size and not re.fullmatch(DIMEN + r"\s*", size):
                    raise LatexError(f"the brackets after {self.name} hold a length, such as 2em")
        self.push(_Item("cell", row=True, name=self.name, **{"break": True}))
        if not self.top.is_array:
            self.push(_Node("mspace"))

    def do_HLine(self, *_) -> None:
        if not self.top.is_array or self.top.nodes:
            raise LatexError(f"{self.name} comes only at the start of a row")

    def do_HFill(self) -> None:
        if not self.top.is_array:
            raise LatexError(f"{self.name} is outside a table")

    def do_HandleNoTag(self) -> None:
        self.shared.tag.tag = ""

    def do_HandleLabel(self) -> None:
        label = self.argument()
        if label == "":
            return
        if self.shared.tag.label:
            raise LatexError(f"{self.name} is used twice")
        if label in self.shared.labels:
            raise LatexError(f"the label {label} is used twice")
        self.shared.tag.label = label
        self.shared.labels.add(label)

    def do_HandleRef(self, *_) -> None:
        self.argument()
        self.push(_Node("mrow"))

    def do_HandleTag(self) -> None:
        tag = self.shared.tag
        if not tag.taggable and tag.env:
            raise LatexError(f"{self.name} is not allowed in {tag.env}")
        if tag.tag:
            raise LatexError(f"{self.name} is used twice")
        self.star()
        tag.tag = _trimmed(self.argument())

    def do_MathChoice(self) -> None:
        for _ in range(4):
            self.parsed_argument()
        self.push(_Node("choice"))

    # The definitions of a formula, and the commands that stand for a text.

    def do_Macro(self, text: str, count=None, default=None) -> None:
        if count and int(count):
            args = []
            if default is not None:
                given = self.brackets()
                args.append(default if given is None else given)
            while len(args) < int(count):
                args.append(self.argument())
            text = _filled(args, text)
        self.replace(text)
        self.count()

    def do_MacroWithTemplate(self, text: str, count, *params) -> None:
        if int(count):
            args = []
            self.next()
            if params and params[0] and not self.matches(params[0]):
                raise LatexError(f"{self.name} is not used as it is defined")
            for k in range(int(count)):
                args.append(self.up_to_text(params[k + 1] if k + 1 < len(params) else None))
            text = _filled(args, text)
        self.replace(text)
        self.count()

    def matches(self, param: str) -> bool:
        end = self.i + len(param)
        if self.tex[self.i : end] != param:
            return False
        if re.search(r"\\[a-zA-Z]+$", param) and re.match(r"[a-zA-Z]", self.tex[end : end + 1]):
            return False
        self.i = end
        return True

    def up_to_text(self, param: str | None) -> str:
        if param is None:
            return self.argument()
        start, size, braces = self.i, 0, False
        while self.i < len(self.tex):
            c = self.tex[self.i]
            if c == "{":
                braces = braces or self.i == start
                self.argument()
                size = self.i - start
            elif self.matches(param):
                return self.tex[start + 1 : start + size - 1] if braces else self.tex[start:][:size]
            else:
                braces = False
                self.i += 1
                if c == "\\":
                    found = re.match(r"[a-zA-Z]+|.", self.tex[self.i :])
                    self.i += found.end() if found else 0
                size = self.i - start
        raise LatexError(f"{self.name} has an argument with no end")

    def defined_name(self) -> str:
        name = _trimmed(self.argument())
        name = name[1:] if name.startswith("\\") else name
        if not re.fullmatch(r"[^\n]|[a-zA-Z]+", name):
            raise LatexError(f"{self.name} takes the name of a command")
        return name

    def control(self) -> str:
        if self.next() != "\\":
            raise LatexError(f"{self.name} takes the name of a command")
        return _trimmed(self.argument())[1:]

    def number_of_arguments(self) -> str | None:
        n = self.brackets()
        if n:
            n = _trimmed(n)
            if not re.fullmatch(r"[0-9]+", n):
                raise LatexError(f"{self.name} takes a number of arguments")
        return n

    def do_NewCommand(self) -> None:
        name, n = self.defined_name(), self.number_of_arguments()
        default, text = self.brackets(), self.argument()
        self.shared.macros[name] = ["Macro", text, n, default]

    def do_NewEnvironment(self) -> None:
        env, n = _trimmed(self.argument()), self.number_of_arguments()
        default, before, after = self.brackets(), self.argument(), self.argument()
        self.shared.environments[env] = ["BeginEnv", True, before, after, n, default]

    def do_HandleDeclareOp(self) -> None:
        star = "*" if self.star() else ""
        name = _trimmed(self.argument())
        name = name[1:] if name.startswith("\\") else name
        self.shared.macros[name] = ["Macro", f"\\operatorname{star}{{{self.argument()}}}"]

    def do_MacroDef(self) -> None:
        name = self.control()
        params, n, start = {}, 0, None
        self.next()
        start = self.i
        while self.i < len(self.tex):
            c = self.next()
            if c == "#":
                if start != self.i:
                    params[n] = self.tex[start : self.i]
                self.i += 1
                c = self.tex[self.i : self.i + 1]
                if not re.fullmatch(r"[1-9]", c):
                    raise LatexError(f"a # in the definition of \\{name} has no number after it")
                n += 1
                if int(c) != n:
                    raise LatexError(f"the arguments of \\{name} are numbered in order")
                start = self.i + 1
            elif c == "{":
                if start != self.i:
                    params[n] = self.tex[start : self.i]
                break
            self.i += 1
        else:
            raise LatexError(f"{self.name} has no text for the command")
        text = self.argument()
        if params:
            given = [params.get(k) for k in range(max(params) + 1)]
            self.shared.macros[name] = ["MacroWithTemplate", text, n, *given]
        else:
            self.shared.macros[name] = ["Macro", text, n]

    def do_Let(self) -> None:
        name = self.control()
        c = self.next()
        if c == "=":
            self.i += 1
            c = self.next()
        if c == "\\":
            other = self.control()
            if self.is_delimiter("\\" + other):
                self.shared.delimiters.add("\\" + name)
            elif other in self.shared.macros or other in _table()["macros"]:
                same = self.shared.macros.get(other) or _table()["macros"][other]
                self.shared.macros[name] = same
            return
        self.i += 1
        if self.is_delimiter(c):
            self.shared.delimiters.add("\\" + name)
        else:
            self.shared.macros[name] = ["Macro", c]

    # Environments.

    def do_BeginEnd(self) -> None:
        env = self.argument()
        if "\\" in env:
            raise LatexError(f"{env} is no name of an environment")
        known = self.shared.environments.get(env) or _table()["environments"].get(env)
        if known and self.name == "\\end":
            if not any(known[1:2]):
                self.push(_Item("end", name=env))
                return
            self.env["closing"] = env
        self.count()
        if not known:
            raise LatexError(f"there is no environment {env}")
        method, end, *args = [*known, None][: max(len(known), 2)]
        begin = _Item("begin", name=env, end=end)
        self.name = f"\\begin{{{env}}}"
        self.push(getattr(self, "env_" + method)(begin, *args))

    def only_equation(self) -> None:
        if self.in_equation:
            raise LatexError("an equation is inside another")
        self.in_equation = True

    def env_BeginEnv(self, begin: _Item, before: str, after: str, count=None, default=None):
        name = begin.props["name"]
        if begin.props["end"] and self.env.get("closing") == name:
            del self.env["closing"]
            rest = self.tex[self.i :]
            self.tex, self.i = after, 0
            while self.i < len(self.tex):
                c = self.tex[self.i]
                self.i += 1
                self.character(c)
            self.tex, self.i = rest, 0
            return _Item("end", name=name)
        if count and int(count):
            args = []
            if default is not None:
                given = self.brackets()
                args.append(default if given is None else given)
            while len(args) < int(count):
                args.append(self.argument())
            before = _filled(args, before)
            after = _filled([], after)
        self.replace(before)
        return _Item("beginEnv", name=name)

    def env_Array(self, begin: _Item, open=None, close=None, align=None, *_):
        if not align:
            self.argument()
        self.push(begin)
        return _Item("array", fence=bool(open or close))

    def env_AlignedArray(self, begin: _Item):
        self.brackets()
        return self.env_Array(begin)

    def env_Equation(self, begin: _Item, *_):
        self.push(begin)
        self.only_equation()
        self.start_tag("equation", True)
        return _Item("equation", name=begin.props["name"])

    def env_EqnArray(self, begin: _Item, _numbered, taggable, *_):
        self.push(begin)
        if taggable:
            self.only_equation()
        self.start_tag(begin.props["name"], bool(taggable))
        return _Item("eqnarray")

    def env_AmsEqnArray(self, begin: _Item, numbered, taggable, *_):
        self.brackets()
        return self.env_EqnArray(begin, numbered, taggable)

    def columns(self) -> int:
        n = self.argument()
        if re.search(r"[^0-9]", n):
            raise LatexError(f"{self.name} takes a number of columns")
        return int(n) if n else 0

    def env_AlignAt(self, begin: _Item, numbered, taggable):
        if not taggable:
            self.brackets()
        self.columns()
        return self.env_EqnArray(begin, numbered, taggable)

    def env_Multline(self, begin: _Item, _numbered):
        self.push(begin)
        self.only_equation()
        self.start_tag("multline", True)
        return _Item("multline")

    def env_MtMultlined(self, begin: _Item):
        if self.brackets("c"):
            self.brackets("")
        self.push(begin)
        self.start_tag("multline", True)
        return _Item("multlined")

    def env_FlalignArray(self, begin: _Item, numbered, *_):
        self.push(begin)
        self.only_equation()
        self.start_tag(begin.props["name"], bool(numbered))
        return _Item("flalign")

    def env_XalignAt(self, begin: _Item, numbered, *_):
        most = 2 * self.columns()
        table = self.env_FlalignArray(begin, numbered)
        table.props["most"] = most
        return table

    def env_MtMatrix(self, begin: _Item, open=None, close=None):
        self.brackets("c")
        self.push(begin)
        return _Item("array", fence=bool(open or close))

    def env_MtSmallMatrix(self, begin: _Item, open=None, close=None, align=None):
        if not align:
            self.brackets("c")
        self.push(begin)
        return _Item("array", fence=bool(open or close))

    def env_Cases(self, begin: _Item, *_):
        self.push(begin)
        return _Item("array", cases=begin.props["name"], fence=True)

    def env_SpreadLines(self, begin: _Item):
        if self.env.get("closing") == begin.props["name"]:
            del self.env["closing"]
            self.add(self.pop().whole())
            return None
        self.dimension()
        self.push(begin)
        return None

    # The packages ams, mathtools, braket, html, color and cancel.

    def do_HandleOperatorName(self) -> None:
        star = self.star()
        node = self.parsed(_trimmed(self.argument()))
        if node is None or node.kind != "mi":
            node = _Node("atom", [node])
        node.moves, node.operator = star, True
        if not star and self.next() == "\\":
            at = self.i
            self.i += 1
            if self.command() != "limits":
                self.i = at
        self.push(node)

    def do_SideSet(self) -> None:
        for _ in range(3):
            self.parsed_argument()
        self.push(_Node("atom", moves=True, operator=True))

    def do_MultiIntegral(self, integral: str) -> None:
        if self.next() == "\\":
            at = self.i
            if self.argument() == "\\limits":
                integral = "\\!\\!\\mathop{\\,\\," + integral + "}"
            self.i = at
        self.tex = integral + " " + self.tex[self.i :]
        self.i = 0

    def do_xArrow(self, *_) -> None:
        under = self.brackets()
        over = self.parsed_argument()
        kids = [_Node("mstyle", [_Node("mo")]), None, _Node("mpadded", [over])]
        if under:
            kids[1] = _Node("mpadded", [self.parsed(under)])
        self.push(_Node("munderover", kids, accepts=True))

    def do_CFrac(self) -> None:
        align = _trimmed(self.brackets(""))
        num, den = self.argument(), self.argument()
        self.parsed("\\strut\\textstyle{" + num + "}")
        self.parsed("\\strut\\textstyle{" + den + "}")
        if align not in ("l", "r", ""):
            raise LatexError(f"{self.name} is aligned by l or r")
        self.push(_Node("mfrac"))

    def do_Genfrac(self, left=None, right=None, thick=None, style=None) -> None:
        for given in (left, right):
            if given is None:
                self.delimiter_argument()
        if thick is None:
            self.argument()
        if style is None:
            style = _trimmed(self.argument())
        num = self.parsed_argument()
        self.parsed_argument()
        if style != "" and not re.match(r"\s*\+?0*[0-3](?![0-9])", style):
            raise LatexError(f"{self.name} takes a style from 0 to 3")
        self.push(_Node("mfrac", [num]))

    def do_HandleShove(self, _side: str) -> None:
        if self.top.kind not in ("multline", "multlined"):
            raise LatexError(f"{self.name} is outside multline")
        if self.top.nodes:
            raise LatexError(f"{self.name} comes only at the start of a line")
        self.brackets()
        self.add(self.parsed_argument())

    def do_MathLap(self, *_) -> None:
        self.brackets("")
        kid = _Node("mstyle", [_Node("mpadded", [self.parsed_argument()])])
        self.push(_Node("atom", [kid]))

    def do_Cramped(self) -> None:
        self.brackets("")
        self.push(_Node("mstyle", [self.parsed_argument()]))

    def do_MathMakeBox(self) -> None:
        self.brackets()
        self.brackets("c")
        self.push(_Node("mpadded", [self.parsed_argument()]))

    def do_MathMBox(self) -> None:
        self.push(_Node("mrow", [self.parsed_argument()]))

    def alignment(self) -> _Item:
        if self.top.kind != "eqnarray":
            raise LatexError(f"{self.name} is outside an environment such as aligned")
        return self.top

    def do_Aboxed(self) -> None:
        top = self.alignment()
        if top.cells % 2:
            top.cells += 1
        arg = self.argument()
        rest = self.tex[self.i :]
        self.tex, self.i = arg + "&&\\endAboxed", 0
        left, right = self.up_to("&"), self.up_to("&")
        self.up_to("\\endAboxed")
        box = r"\rlap{\boxed{#1{}#2}}\kern.267em\phantom{#1}&\phantom{{}#2}\kern.267em"
        self.tex, self.i = _filled([left, right], box) + rest, 0

    def do_ArrowBetweenLines(self) -> None:
        top = self.alignment()
        if top.nodes or top.cells:
            raise LatexError(f"{self.name} is on a line of its own")
        star = self.star()
        symbol = self.brackets("\\Updownarrow")
        self.add(self.parsed("\\quad" + symbol if star else symbol + "\\quad"))
        self.end_entry(top)
        self.end_row(top)

    def do_VDotsWithin(self) -> None:
        if not self.top.is_array:
            raise LatexError(f"{self.name} is outside a table")
        self.parsed("\\mmlToken{mi}{}" + self.argument() + "\\mmlToken{mi}{}")
        self.push(_Node("mpadded", [_Node("mpadded")]))

    def do_ShortVDotsWithin(self) -> None:
        top = self.top
        star = self.star()
        self.do_FlushSpaceAbove()
        if not star:
            self.end_entry(top)
        self.do_VDotsWithin()
        if star:
            self.end_entry(top)
        self.do_FlushSpaceBelow()

    def do_FlushSpaceAbove(self) -> None:
        self.alignment()

    def do_FlushSpaceBelow(self) -> None:
        top = self.alignment()
        if top.nodes:
            self.end_entry(top)
        self.end_row(top)

    def do_PairedDelimiters(self, open, close, body="#1", count=1, before="", after="") -> None:
        star = self.star()
        size = "" if star else self.brackets()
        left, right = (size + "l", size + "r") if size else ("", "")
        if star:
            left, right = "\\left", "\\right"
        if count and int(count):
            args = [self.argument() for _ in range(int(count))]
            before, body, after = (_filled(args, x) for x in (before, body, after))
        body = body.replace("\\delimsize", "\\middle" if star else size or "")
        text = ""
        for part in (before, left, open, body, right, close, after, self.tex[self.i :]):
            text = _joined(text, part)
        self.tex, self.i = text, 0
        self.count()

    def do_DeclarePairedDelimiter(self) -> None:
        name = self.defined_name()
        self.shared.macros[name] = ["PairedDelimiters", self.argument(), self.argument()]

    def do_DeclarePairedDelimiterX(self) -> None:
        name, n = self.defined_name(), self.number_of_arguments()
        open, close, body = (self.argument() for _ in range(3))
        count = 1 if n is None else n
        self.shared.macros[name] = ["PairedDelimiters", open, close, body, count]

    def do_DeclarePairedDelimiterXPP(self) -> None:
        name, n = self.defined_name(), self.number_of_arguments()
        before, open, close, after, body = (self.argument() for _ in range(5))
        count = 1 if n is None else n
        self.shared.macros[name] = ["PairedDelimiters", open, close, body, count, before, after]

    def do_CenterColon(self, *_) -> None:
        self.push(_Node("mo"))

    def do_Relation(self, tex: str, *_) -> None:
        tex = tex.replace(":", "\\MTThinColon").replace("-", "\\mathrel{-}")
        self.replace("\\mathrel{" + tex + "}")

    def do_NArrow(self, *_) -> None:
        self.push(_Node("atom", [_Node("mtext")]))

    def do_SplitFrac(self, *_) -> None:
        self.parsed_argument()
        self.parsed_argument()
        self.push(_Node("mstyle", [_Node("mfrac")]))

    def do_XMathStrut(self) -> None:
        depth, height = self.brackets(), self.argument()
        for x in (height, depth or height):
            if not re.fullmatch(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", x.strip()):
                raise LatexError(f"{self.name} takes a number")
        self.push(_Node("atom", [_Node("mpadded", [_Node("mphantom", [_Node("mo")])])]))

    def do_Prescript(self) -> None:
        parts = []
        for _ in range(3):
            arg = _trimmed(self.argument())
            parts.append(self.parsed(arg) if arg else None)
        if parts[0] is None and parts[1] is None:
            self.push(parts[2] or _Node("none"))
        else:
            self.push(_Node("mmultiscripts", [parts[2]]))

    def do_NewTagForm(self, again: bool = False) -> None:
        name = self.argument().strip()
        if not name:
            raise LatexError(f"{self.name} takes a name")
        self.brackets("")
        self.argument()
        self.argument()
        if not again and name in self.shared.tag_forms:
            raise LatexError(f"the tag form {name} is defined twice")
        self.shared.tag_forms.add(name)

    def do_UseTagForm(self) -> None:
        name = self.argument().strip()
        if name and name not in self.shared.tag_forms:
            raise LatexError(f"there is no tag form {name}")

    def do_SetOptions(self) -> None:
        for key in _keys(self.argument()):
            if key not in _table()["options"]:
                raise LatexError(f"{self.name} has no option {key}")

    def do_Braket(self, _open, _close, stretchy, most=None) -> None:
        c = self.next()
        if c == "":
            raise LatexError(f"{self.name} has no argument")
        if c == "{":
            self.i += 1
        self.push(
            _Item("braket", single=c != "{", stretchy=bool(stretchy), bars=0, most=most, name="")
        )

    def do_Bar(self) -> None:
        self.bar("||")

    def do_Href(self) -> None:
        self.argument()
        node = self.parsed_argument()
        if node is not None and node.row:
            node = node.kids[0] if len(node.kids) == 1 else _Node("mrow", node.kids)
        self.push(node)

    do_Class = do_Style = do_Id = do_Href

    def color(self, model: str | None, text: str) -> None:
        if model in (None, "", "named"):
            return
        parts = re.split(r"\s*,\s*", text.strip())
        decimal = r"(\d+(\.\d*)?|\.\d+)"
        limits = {"rgb": (3, decimal, 1), "RGB": (3, r"\d+", 255), "gray": (1, decimal, 1)}
        if model not in limits:
            raise LatexError(f"there is no color model {model}")
        count, form, most = limits[model]
        if len(parts) != count:
            raise LatexError(f"a color of the model {model} has {count} numbers")
        if not all(re.fullmatch(form, p) and float(p) <= most for p in parts):
            raise LatexError(f"the numbers of a color of the model {model} are from 0 to {most}")

    def do_Color(self) -> None:
        self.color(self.brackets(""), self.argument())
        self.push(_Item("style"))

    def do_TextColor(self) -> None:
        self.color(self.brackets(""), self.argument())
        self.push(_Node("mstyle", [self.parsed_argument()]))

    def do_DefineColor(self) -> None:
        self.argument()
        self.color(self.argument(), self.argument())

    def do_ColorBox(self) -> None:
        self.argument()
        self.do_MtLap()

    def do_FColorBox(self) -> None:
        self.argument()
        self.do_ColorBox()

    def do_Cancel(self, *_) -> None:
        attrs = self.brackets("")
        self.push(_Node("menclose", [self.parsed_argument()]))
        _keys(attrs)

    def do_CancelTo(self) -> None:
        attrs = self.brackets("")
        self.parsed_argument()
        self.parsed_argument()
        _keys(attrs)
        self.push(_Node("msup", [_Node("menclose"), _Node("mpadded")]))

    def do_Boldsymbol(self) -> None:
        self.add(self.parsed_argument())


SPECIAL = {
    "{": "open",
    "}": "close",
    "~": "tilde",
    "^": "superscript",
    "_": "subscript",
    "'": "prime",
    "\u2019": "prime",
    "%": "comment",
    "&": "entry",
    "#": "hash",
    ":": "colon",
    "|": "bar",
    **dict.fromkeys(" \t\n\r\u00a0", "nothing"),
}


def _trimmed(text: str) -> str:
    out = text.strip()
    return out + " " if out.endswith("\\") and text.endswith(" ") else out


def _joined(first: str, second: str) -> str:
    if re.match(r"[a-zA-Z]", second) and re.search(r"(^|[^\\])(\\\\)*\\[a-zA-Z]+$", first):
        first += " "
    if len(first) + len(second) > MAX_BUFFER:
        raise LatexError("a command is defined by itself")
    return first + second


def _filled(args: list[str], text: str) -> str:
    """The text of a command with its arguments in place of #1, #2 and so on."""
    out = part = ""
    i = 0
    while i < len(text):
        c = text[i]
        i += 1
        if c == "\\":
            part += text[i - 1 : i + 1]
            i += 1
        elif c == "#":
            c = text[i : i + 1]
            i += 1
            if c == "#":
                part += c
                continue
            if not re.fullmatch(r"[1-9]", c) or int(c) > len(args):
                raise LatexError("a command uses an argument that it does not have")
            out, part = _joined(_joined(out, part), args[int(c) - 1]), ""
        else:
            part += c
    return _joined(out, part)


def _keys(text: str) -> list[str]:
    """The names in a list such as a=1, b=2."""
    out, depth, key, reading = [], 0, "", True
    for c in text:
        depth += (c == "{") - (c == "}" and depth > 0)
        if depth == 0 and c == ",":
            out.append(key)
            key, reading = "", True
        elif depth == 0 and c == "=" and reading:
            reading = False
        elif reading:
            key += c
    if depth:
        raise LatexError("a { is not closed")
    return [k for k in (x.strip() for x in (*out, key)) if k]

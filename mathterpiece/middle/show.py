"""Writes forms back as mtp text, so that the result of a step of the new compiler can be read.

Run: uv run python -m mathterpiece.middle.show FILE.mtp, which prints the core forms that the
rewrite step makes from the file."""

import sys
from pathlib import Path

from mathterpiece.errors import CompileError
from mathterpiece.middle.rewrite import rewrite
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
    RatioLit,
    RealLit,
    StrLit,
)
from mathterpiece.parse import ParseError, parse

WIDTH = 100


def text(node: Node) -> str:
    """The node on one line."""
    if isinstance(node, Form):
        return "(" + " ".join(text(x) for x in node.items) + ")"
    if isinstance(node, Name):
        out = ""
        for k, part in enumerate(node.parts):
            if isinstance(part, str):
                out += ("." if k else "") + part
            else:
                out += f"[{text(part)}]" if k else text(part)
        return out
    if isinstance(node, StrLit):
        if node.tex:
            return "$'" + node.value.replace("'", "\\'") + "'"
        return "'" + node.value.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if isinstance(node, ColorLit):
        return f"#'{node.value.lstrip('#')}'"
    if isinstance(node, BoolLit):
        return "true" if node.value else "false"
    if isinstance(node, NoneLit):
        return "none"
    if isinstance(node, (IntLit, RealLit)):
        return repr(node.value)
    if isinstance(node, RatioLit):
        return f"{node.value.numerator}/{node.value.denominator}"
    if isinstance(node, ComplexLit):
        v = node.value
        return f"{v.real!r}{'+' if v.imag >= 0 else '-'}{abs(v.imag)!r}i"
    if isinstance(node, ListLit):
        return "{" + " ".join(text(x) for x in node.items) + "}"
    if isinstance(node, (PointLit, Brackets)):
        return "[" + " ".join(text(x) for x in node.items) + "]"
    if isinstance(node, Bar):
        return "|".join(text(x) for x in node.items)
    if isinstance(node, Amp):
        return "&".join(text(x) for x in node.items)
    raise TypeError(node)


def pretty(node: Node, indent: int = 0) -> str:
    """The node on one line when it fits, and otherwise with each item of a form on its own line."""
    one = text(node)
    if len(one) + indent <= WIDTH or not isinstance(node, Form) or len(node.items) < 2:
        return one
    head = text(node.items[0])
    inner = "\n".join(" " * (indent + 2) + pretty(x, indent + 2) for x in node.items[1:])
    return f"({head}\n{inner})"


def main() -> None:
    path = Path(sys.argv[1])
    try:
        forms = rewrite(parse(path.read_text(encoding="utf-8")))
    except (ParseError, CompileError) as e:
        sys.exit(f"{path}:{e}")
    print("\n\n".join(pretty(f) for f in forms))


if __name__ == "__main__":
    main()

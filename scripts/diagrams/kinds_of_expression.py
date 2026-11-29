"""Writes docs/spec/diagrams/kinds-of-expression.svg, the figure of the six kinds of expression
on the spec page docs/spec/grammar.md, which docs/spec/one-page.md also shows.

The kinds are boxes, one under the other. The box of the compounds holds two smaller boxes, one
for the calls and one for the special forms. A bracket on the left spans every box (the
expressions), and a bracket on the right spans the boxes of the forms.

Run: uv run --no-project python scripts/diagrams/kinds_of_expression.py
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[2] / "docs" / "spec" / "diagrams" / "kinds-of-expression.svg"

WIDTH = 560
BOX_X, BOX_W, BOX_H = 120, 370, 62
GAP = 10
TOP = 30
TEXT_PAD = 14
SUB_LINE = 16

PART_INSET = 16
PART_H = 52
PART_GAP = 8
PART_TOP = 36

DESCRIPTION = (
    "Six kinds of expression that the parser produces, one under the other: literals, names, "
    "compounds, declarations, clauses, and a let or a foreach written in a body. All six are "
    "expressions. Compounds, declarations, clauses, and a let or a foreach written in a body are "
    "forms. Each compound is a call or a special form. A literal evaluates to a primitive, a name "
    "to what it refers to, and a compound to a value or a type. A call evaluates every argument, "
    "and a special form has its own way of evaluating. A declaration creates a variable, a type "
    "or an object, a clause has no result and is part of the form around it, and a let or a "
    "foreach in a body is replaced by its items."
)


@dataclass
class Kind:
    name: str
    code: str
    sub: list[str]
    parts: list[Kind] | None = None


KINDS = [
    Kind("literals", "3  'hi'  true  none", ["evaluates to a primitive"]),
    Kind("names", "a  real  circle", ["evaluates to what", "it refers to"]),
    Kind(
        "compounds",
        "",
        ["evaluates to a value or a type"],
        parts=[
            Kind("calls", "(+ 1 2)  (f x)", ["evaluates every", "argument"]),
            Kind("special forms", "(if c a b)  (. p 'r')", ["has its own way", "of evaluating"]),
        ],
    ),
    Kind(
        "declarations", "(real a 1)  (circle c …)", ["creates a variable,", "a type or an object"]
    ),
    Kind("clauses", "(r 1)  (else 0)", ["has no result, and is", "part of the form", "around it"]),
    Kind("let or foreach in a body", "(let …)  (foreach …)", ["replaced by", "its items"]),
]

FIRST_FORM = 2


def text(cls: str, x: float, y: float, s: str, anchor: str) -> str:
    return (
        f'<text class="{cls}" x="{num(x)}" y="{num(y)}" text-anchor="{anchor}">{escape(s)}</text>'
    )


def num(v: float) -> str:
    return f"{v:.1f}" if v != int(v) else str(int(v))


def subs(lines: list[str], right: float, mid: float) -> list[str]:
    first = mid - (len(lines) - 1) * SUB_LINE / 2 + 4
    return [text("mtp-d-sub", right, first + i * SUB_LINE, s, "end") for i, s in enumerate(lines)]


def leaf(k: Kind, cls: str, x: float, y: float, w: float, h: float) -> list[str]:
    out = [
        f'<rect class="{cls}" x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="6"/>'
    ]
    name_y, code_y = (y + 25, y + 46) if h == BOX_H else (y + 21, y + 40)
    out.append(text("mtp-d-name", x + TEXT_PAD, name_y, k.name, "start"))
    out.append(text("mtp-d-code", x + TEXT_PAD, code_y, k.code, "start"))
    out += subs(k.sub, x + w - 12, y + h / 2)
    return out


def bracket(x: float, top: float, bottom: float, depth: float) -> str:
    d = f"M{num(x)} {num(top)} H{num(x + depth)} V{num(bottom)} H{num(x)}"
    return f'<path class="mtp-d-arrow" fill="none" d="{d}"/>'


def build() -> str:
    out: list[str] = [
        text("mtp-d-label", BOX_X + BOX_W / 2, 18, "what the parser produces", "middle")
    ]
    y = TOP
    forms_top = 0.0
    for i, k in enumerate(KINDS):
        if i == FIRST_FORM:
            forms_top = y
        if k.parts is None:
            out += leaf(k, "mtp-d-file", BOX_X, y, BOX_W, BOX_H)
            y += BOX_H + GAP
            continue
        h = PART_TOP + len(k.parts) * PART_H + (len(k.parts) - 1) * PART_GAP + 10
        out.append(
            f'<rect class="mtp-d-file" x="{BOX_X}" y="{y}" width="{BOX_W}" height="{h}" rx="6"/>'
        )
        out.append(text("mtp-d-name", BOX_X + TEXT_PAD, y + 25, k.name, "start"))
        out += subs(k.sub, BOX_X + BOX_W - 12, y + 21)
        py = y + PART_TOP
        for p in k.parts:
            out += leaf(p, "mtp-d-part", BOX_X + PART_INSET, py, BOX_W - 2 * PART_INSET, PART_H)
            py += PART_H + PART_GAP
        y += h + GAP
    bottom = y - GAP - 4
    left, right = BOX_X - 6, BOX_X + BOX_W + 6
    out.append(bracket(left, TOP + 4, bottom, -10))
    out.append(text("mtp-d-label", left - 16, (TOP + 4 + bottom) / 2, "expressions", "end"))
    out.append(bracket(right, forms_top + 4, bottom, 10))
    out.append(text("mtp-d-label", right + 16, (forms_top + 4 + bottom) / 2, "forms", "start"))
    height = y - GAP + 6
    head = (
        f'<svg viewBox="0 0 {WIDTH} {num(height)}" role="img" aria-labelledby="mtp-items-title">'
        f'<title id="mtp-items-title">{escape(DESCRIPTION)}</title>'
    )
    return head + "".join(out) + "</svg>\n"


def main() -> None:
    OUT.write_text(build())
    print(OUT)


if __name__ == "__main__":
    main()

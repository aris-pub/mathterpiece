"""Writes docs/spec/diagrams/view-lifecycle.svg, the figure of the lifecycle of a view on the spec
page docs/spec/lifecycle.md.

A canvas whose body holds an on-view starts not ready. When a copy comes into view, the on-view
runs, and the canvas is ready when its movement ends, or at once when the targets of the movement
no longer match state -1. A view with no on-view is ready when the page opens. A ready view with an
on-live starts quiet and switches between quiet and live. While a canvas is ready, on-show and
on-hide run as shapes come into it and leave it.

Run: uv run --no-project python scripts/diagrams/view_lifecycle.py
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[2] / "docs" / "spec" / "diagrams" / "view-lifecycle.svg"

WIDTH = 720
X, W, H = 220, 280, 62
RIGHT = X + W

DESCRIPTION = (
    "The lifecycle of a view. When the page opens, a canvas whose body holds an on-view is not "
    "ready, in state -1. When a copy comes into view while the targets of the on-view still match "
    "state -1, the on-view runs, and the canvas becomes ready, in state 0, when its movement ends. "
    "When a copy comes into view after the targets have changed, the canvas becomes ready at once. "
    "A view whose body holds no on-view is ready when the page opens. A canvas becomes ready in "
    "every copy at once, and its on-ready runs once. A ready view whose body holds an on-live "
    "starts quiet: the switch, Enter or Space makes a copy live and runs on-live, and the switch "
    "or Escape makes it quiet and runs on-quiet. A view with no on-live is always live. While a "
    "canvas is ready, on-show runs when a shape comes into it and on-hide when a shape leaves it."
)


def num(v: float) -> str:
    return f"{v:.1f}" if v != int(v) else str(int(v))


def text(cls: str, x: float, y: float, s: str, anchor: str = "start") -> str:
    return (
        f'<text class="{cls}" x="{num(x)}" y="{num(y)}" text-anchor="{anchor}">{escape(s)}</text>'
    )


def lines(cls: str, x: float, y: float, ss: list[str], anchor: str = "start") -> list[str]:
    return [text(cls, x, y + i * 15, s, anchor) for i, s in enumerate(ss)]


def box(
    x: float, y: float, w: float, h: float, name: str, sub: str, cls: str = "mtp-d-file"
) -> list[str]:
    return [
        f'<rect class="{cls}" x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="6"/>',
        text("mtp-d-name", x + 14, y + 25, name),
        text("mtp-d-sub", x + 14, y + 45, sub),
    ]


def arrow(d: str) -> str:
    return f'<path class="mtp-d-arrow" fill="none" marker-end="url(#mtp-d-head-l)" d="{d}"/>'


def build() -> str:
    out: list[str] = [
        '<defs><marker id="mtp-d-head-l" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        'markerHeight="7" orient="auto-start-reverse"><path class="mtp-d-headpath" '
        'd="M0 0 L10 5 L0 10 z"/></marker></defs>'
    ]
    out.append(text("mtp-d-label", X + W / 2, 18, "the page opens", "middle"))
    a_y, b_y, c_y = 40, 160, 280
    out += box(X, a_y, W, H, "not ready", "state -1, for a canvas with an on-view")
    out += box(X, b_y, W, H, "on-view runs", "in the copy that came into view")
    out += box(X, c_y, W, H, "ready", "state 0, in every copy, and on-ready runs once")
    out.append(arrow(f"M{X + W / 2} 24 V{a_y - 2}"))
    out.append(arrow(f"M{X + W / 2} {a_y + H} V{b_y - 2}"))
    out += lines(
        "mtp-d-label",
        X + W / 2 + 10,
        a_y + H + 22,
        ["a copy comes into view, and the", "targets still match state -1"],
    )
    out.append(arrow(f"M{X + W / 2} {b_y + H} V{c_y - 2}"))
    out += lines("mtp-d-label", X + W / 2 + 10, b_y + H + 30, ["its movement ends"])
    # A copy that comes into view after the targets changed: ready at once.
    rx = RIGHT + 40
    out.append(arrow(f"M{RIGHT} {a_y + H / 2} H{rx} V{c_y + H / 2} H{RIGHT + 2}"))
    out += lines(
        "mtp-d-label",
        rx + 10,
        a_y + 110,
        ["a copy comes", "into view, and the", "targets have", "changed"],
    )
    # A view with no on-view: ready when the page opens.
    lx = X - 40
    out.append(arrow(f"M{X + W / 2} 28 H{lx} V{c_y + H / 2} H{X - 2}"))
    out += lines("mtp-d-label", lx - 10, a_y + 110, ["a view with", "no on-view"], "end")
    # Quiet and live.
    q_y = c_y + H + 70
    qw = 120
    qx, lvx = X - 40, RIGHT + 40 - qw
    out += box(qx, q_y, qw, H, "quiet", "")
    out += box(lvx, q_y, qw, H, "live", "")
    out.append(arrow(f"M{qx + qw / 2} {c_y + H} V{q_y - 2}"))
    out += lines("mtp-d-label", qx + qw / 2 - 8, c_y + H + 30, ["with an on-live"], "end")
    out.append(arrow(f"M{lvx + qw / 2} {c_y + H} V{q_y - 2}"))
    out += lines("mtp-d-label", lvx + qw / 2 + 8, c_y + H + 30, ["with no on-live"])
    out.append(arrow(f"M{qx + qw} {q_y + 22} H{lvx - 2}"))
    out.append(arrow(f"M{lvx} {q_y + 42} H{qx + qw + 2}"))
    out += lines("mtp-d-label", X + W / 2, q_y - 8, ["switch, Enter or Space: on-live"], "middle")
    out += lines("mtp-d-label", X + W / 2, q_y + H + 18, ["switch or Escape: on-quiet"], "middle")
    # Shapes that come and go while a canvas is ready.
    s_y = q_y + H + 70
    out += box(
        X, s_y, W, H, "while ready", "on-show and on-hide, as shapes come and go", "mtp-d-part"
    )
    height = s_y + H + 10
    head = (
        f'<svg viewBox="0 0 {WIDTH} {num(height)}" role="img" aria-labelledby="mtp-life-title">'
        f'<title id="mtp-life-title">{escape(DESCRIPTION)}</title>'
    )
    return head + "".join(out) + "</svg>\n"


def main() -> None:
    OUT.write_text(build())
    print(OUT)


if __name__ == "__main__":
    main()

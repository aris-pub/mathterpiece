"""Write the Examples pages of mtp-lang.org into site/examples/: a gallery at /examples/, and one page for
each example at /examples/NAME/ with its live figure and its whole source. Run by just site-build.

The figures are the sources in examples/, compiled into site/data/. The header, the footer and the styles
are those of the About page, so a change there reaches these pages too. The pictures of the gallery are
site/pictures/NAME-light.png and NAME-dark.png, made by just site-pictures."""

import html
import json
import subprocess
import sys
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter

SITE = Path(__file__).parent
REPO = SITE.parent
sys.path.insert(0, str(REPO / "docs" / "_ext"))
from mtp_sphinx import MtpLexer  # noqa: E402

GITHUB = "https://github.com/aris-pub/mathterpiece/blob/main/examples"
DOCS = "https://docs.mtp-lang.org"

# The sections of the docs' examples page, each a short figure for one feature.
FEATURES = {
    "slider": ("a slider", "a-slider-and-a-number-in-the-text"),
    "drag": ("points to drag", "points-to-drag"),
    "button": ("buttons", "buttons"),
    "toggle": ("a shape that comes and goes", "show-and-hide-a-shape"),
    "play": ("an animation with a play button", "an-animation-with-a-play-button"),
    "foreach": ("many shapes from one line", "many-shapes-from-one-line"),
    "graph": ("the graph of a function", "the-graph-of-a-function"),
    "formula": ("a formula with a live value", "a-formula-with-a-live-value"),
    "motif": ("a shape of your own", "a-shape-of-your-own"),
    "hover": ("a shape that reacts to the pointer", "a-shape-that-reacts-to-the-pointer"),
}

# In the order of the gallery: the name of the source, a title, what the figure is, and the features that it
# has in common with the short examples of the docs.
EXAMPLES = [
    ("times-tables", "Times tables on a circle",
     "Of 200 points around a circle, each point k is joined to the point m times k. The chords outline a cardioid for m\u00a0=\u00a02, a nephroid for m\u00a0=\u00a03, and m\u00a0−\u00a01 cusps for every whole m.",
     ["play", "slider", "foreach"]),
    ("unit-circle", "The unit circle",
     "The six trigonometric functions of an angle, each drawn as a length in the figure.",
     ["drag", "toggle"]),
    ("pythagoras", "The Pythagorean theorem",
     "Four copies of a right triangle inside a square leave a² and b² uncovered in one layout, and c² in the other.",
     ["formula", "slider", "button", "hover"]),
    ("three-body", "Three bodies",
     "Three equal masses that attract each other by gravity, with the figure-eight orbit and a start that turns chaotic.",
     ["button", "drag"]),
    ("ball-puzzle", "A packing puzzle",
     "Twelve pieces made of 55 balls, and a board with 55 holes.",
     ["drag", "foreach"]),
    ("koch-snowflake", "The Koch snowflake",
     "Each step replaces the middle third of every side by two sides of the same length. The points come from a function that calls itself.",
     ["slider"]),
    ("function-machine", "The terms of a quadratic",
     "The graph of ax² + bx + c, and what each of the three terms adds to it.",
     ["graph", "formula", "slider", "hover"]),
    ("triangle-lines", "The lines of a triangle",
     "Medians, altitudes, angle bisectors and the Euler line of any triangle, with the points in which they meet.",
     ["drag", "toggle"]),
    ("sorting-race", "Bubble sort and insertion sort",
     "Two sorting algorithms on the same shuffled bars, one comparison each per step.",
     ["play", "button", "foreach"]),
    ("ulam-spiral", "The Ulam spiral",
     "The whole numbers on a square spiral, with a dot for every prime.",
     ["toggle", "foreach"]),
    ("split-screen-race", "A race on a split screen",
     "Three canvases of one scene: a map of the track, and one view for each car that turns with it.",
     ["slider", "motif", "toggle"]),
    ("spiral-of-copies", "A spiral of copies",
     "Each dot is the one before it, turned by an angle about the center and pulled in by a factor.",
     ["slider", "foreach"]),
]

STYLE = """
/* The background of a figure is the color paper of examples/house.mtp, which a page cannot set, so the box
   around it takes the same color. */
.figure, .cards .picture { background: light-dark(#ffffff, #13181b); }
.gallery-page { padding-block: 56px 72px; }
.gallery-page h1, .example-page h1 { font: 400 2.6rem/1.15 var(--serif); margin: 0 0 16px; }
.gallery-page h1::after, .example-page h1::after { content: "."; color: var(--accent); }
.gallery-page > .section-lede { margin-bottom: 32px; }
.cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px; list-style: none; margin: 0; padding: 0; }
.cards li { display: grid; }
.cards a { display: flex; flex-direction: column; background: var(--surface); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; text-decoration: none; color: var(--ink); }
.cards a:hover { border-color: var(--accent); }
.cards .picture { aspect-ratio: 4 / 3; display: grid; place-items: center; padding: 14px; border-bottom: 1px solid var(--line); min-height: 0; }
.cards img { width: 100%; height: 100%; object-fit: contain; min-height: 0; }
.cards h2 { font: 500 1.35rem/1.25 var(--serif); margin: 14px 18px 4px; }
.cards h2::after { content: ""; }
.cards p { font-size: 16px; line-height: 1.5; color: var(--soft); margin: 0 18px 18px; }
.for-dark { display: none; }
:root[data-theme="dark"] .for-dark { display: block; }
:root[data-theme="dark"] .for-light { display: none; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) .for-dark { display: block; }
  :root:not([data-theme="light"]) .for-light { display: none; }
}
.example-page { padding-block: 40px 72px; }
.example-page .back { display: inline-block; margin-bottom: 20px; font-size: 16px; text-decoration: none; }
.example-page .section-lede { max-width: 68ch; margin-bottom: 28px; }
.example-page h2 { font: 400 1.7rem/1.2 var(--serif); margin: 44px 0 12px; }
.figure { border: 1px solid var(--line); border-radius: 10px; padding: 24px; }
.figure .canvases { display: grid; gap: 16px; grid-template-columns: minmax(0, 640px); justify-content: center; }
.figure .canvases mtp-canvas { display: block; width: 100%; }
.figure .canvases.two, .figure .canvases.three { grid-template-columns: repeat(2, minmax(0, 1fr)); justify-content: stretch; }
.figure .canvases.three mtp-canvas:first-child { grid-column: 1 / -1; }
.figure .line { text-align: center; margin: 16px 0 0; font-size: 18px; }
.figure mtp-display { display: block; text-align: center; margin: 0 0 12px; font-size: 24px; overflow-x: auto; }
.figure .controls { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 12px 24px; margin-top: 20px; }
.figure .controls :is(mtp-slider, mtp-play) { flex: 1 1 260px; max-width: 420px; }
.figure .controls mtp-dial { flex: 0 0 100%; display: flex; justify-content: center; }
.example-page pre.mtp { border: 1px solid var(--line); border-radius: 10px; font-size: 13.5px; line-height: 1.65; padding: 18px 20px; }
.example-page .links { font-size: 17px; margin: 0 0 14px; }
@media (max-width: 860px) {
  .cards, .figure .canvases.two, .figure .canvases.three { grid-template-columns: minmax(0, 1fr); }
  .cards .picture { aspect-ratio: 16 / 10; }
  .figure { padding: 14px; }
  .example-page pre.mtp { font-size: 12.5px; padding: 16px 14px; }
}
"""

shell = (SITE / "about" / "index.html").read_text(encoding="utf-8")


def once(s: str, old: str, new: str) -> str:
    assert s.count(old) == 1, (s.count(old), old[:80])
    return s.replace(old, new)


def page(path: str, title: str, description: str, body: str, runtime: bool) -> None:
    """The About page with another title, description, address and content."""
    head, rest = shell.split('<main class="about">', 1)
    foot = rest.split("</main>", 1)[1]
    head = once(head, "<title>About Mathterpiece</title>", f"<title>{html.escape(title)} · Mathterpiece</title>")
    head = once(head, 'property="og:title" content="About Mathterpiece"', f'property="og:title" content="{html.escape(title)}"')
    old = "A language for math you can touch: interactive, accessible, typesafe math figures for web-based papers, slides and lecture notes."
    assert head.count(f'content="{old}"') == 2
    head = head.replace(f'content="{old}"', f'content="{html.escape(description)}"')
    head = once(head, "https://mtp-lang.org/about/", f"https://mtp-lang.org/{path}/")
    script = '<script type="module" src="/mathterpiece.js"></script>\n' if runtime else ""
    head = once(head, "</head>", f"{script}<style>{STYLE}</style>\n</head>")
    out = SITE / path / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"{head}<main>\n{body}</main>{foot}", encoding="utf-8")


def source(name: str) -> str:
    text = (REPO / "examples" / f"{name}.mtp").read_text(encoding="utf-8").rstrip("\n")
    lines = highlight(text, MtpLexer(), HtmlFormatter(nowrap=True)).rstrip("\n").split("\n")
    width = len(str(len(lines)))
    return "".join(
        f'<span class="line"><span class="ln" aria-hidden="true">{i:>{width}}</span>{line or " "}</span>'
        for i, line in enumerate(lines, 1)
    )


def figure(name: str) -> str:
    """Every view and control of the figure, in the order of the source: formulas, canvases, values, controls."""
    objects = json.loads((SITE / "data" / f"{name}.mtpc").read_text(encoding="utf-8"))["objects"]

    def tag(o: dict) -> str:
        return f'<mtp-{o["kind"]} model="figure" name="{o["name"]}"></mtp-{o["kind"]}>'

    canvases = [tag(o) for o in objects if o["kind"] == "canvas"]
    displays = [tag(o) for o in objects if o["kind"] == "display"]
    readouts = [tag(o) for o in objects if o["kind"] == "readout" and name != "unit-circle"]
    if name == "unit-circle":
        # Its two values are made for a sentence, not for a line of their own.
        x, y = (tag(o) for o in objects if o["kind"] == "readout")
        readouts = [f"cos θ = {x}, sin θ = {y}"]
    controls = [tag(o) for o in objects if o["kind"] in ("slider", "toggle", "button", "play", "dial")]
    known = {"canvas", "display", "readout", "slider", "toggle", "button", "play", "dial"}
    others = {o["kind"] for o in objects} & {"select", "stepper", "range-slider", "number-field"}
    assert not others, f"{name} has {others}, which this page does not place ({known} are placed)"
    count = {1: "one", 2: "two", 3: "three"}[len(canvases)]
    parts = displays + [f'<div class="canvases {count}">{"".join(canvases)}</div>'] + [f'<p class="line">{r}</p>' for r in readouts]
    if controls:
        parts.append(f'<div class="controls">{"".join(controls)}</div>')
    return "\n".join(parts)


for name, *_ in EXAMPLES:
    subprocess.run(["uv", "run", "mtp", "compile", f"examples/{name}.mtp", "-o", f"site/data/{name}.mtpc"], cwd=REPO, check=True)

cards = "\n".join(
    f"""<li><a href="/examples/{name}/">
<span class="picture"><img class="for-light" src="/pictures/{name}-light.png" alt="" loading="lazy"><img class="for-dark" src="/pictures/{name}-dark.png" alt="" loading="lazy"></span>
<h2>{html.escape(title)}</h2>
<p>{html.escape(what)}</p>
</a></li>"""
    for name, title, what, _ in EXAMPLES
)
page(
    "examples",
    "Examples",
    "Twelve interactive math figures made with Mathterpiece, each with its whole source.",
    f"""<div class="wrap gallery-page">
<h1>Examples</h1>
<p class="section-lede">Twelve figures, each with its whole source. The <a href="{DOCS}/examples.html">docs</a> have ten shorter ones, one for each feature of the language.</p>
<ul class="cards">
{cards}
</ul>
</div>
""",
    runtime=False,
)
for name, title, what, features in EXAMPLES:
    links = ", ".join(f'<a href="{DOCS}/examples.html#{FEATURES[f][1]}">{FEATURES[f][0]}</a>' for f in features)
    page(
        f"examples/{name}",
        title,
        what,
        f"""<div class="wrap example-page">
<a class="back" href="/examples/">← All examples</a>
<h1>{html.escape(title)}</h1>
<p class="section-lede">{html.escape(what)}</p>
<mtp-model id="figure" src="/data/{name}.mtpc"></mtp-model>
<div class="figure">
{figure(name)}
</div>
<h2>Source</h2>
<p class="links">This is <a href="{GITHUB}/{name}.mtp">{name}.mtp</a>. Its colors and fonts come from <a href="{GITHUB}/house.mtp">house.mtp</a>, which goes in the same folder. The <a href="{DOCS}/quickstart.html">quickstart</a> explains how to put a figure on a page.</p>
<pre class="mtp">{source(name)}</pre>
<h2>In the docs</h2>
<p class="links">Shorter examples of what this figure uses: {links}.</p>
</div>
""",
        runtime=True,
    )

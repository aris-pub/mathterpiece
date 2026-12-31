# Mathterpiece

A language for math you can touch.

[Website](https://mtp-lang.org) · [Docs](https://docs.mtp-lang.org) ·
[Specification](https://spec.mtp-lang.org) · [Quickstart](https://docs.mtp-lang.org/quickstart.html)

Mathterpiece (mtp) is a small language for math figures that readers can drag, slide and play.
You describe a figure in a `.mtp` file, in a Lisp-like syntax: its variables and their ranges, its
shapes, and how each one depends on the others. The compiler checks it and writes a `.mtpc` file,
which a JavaScript runtime draws on any web page.

![The source of a figure next to the figure it draws: a spiral of dots, each one turned and scaled from the one before. Moving the sliders changes how many dots there are, how far each one turns and how much each one shrinks.](docs/images/spiral.gif)

The compiler checks the types and the ranges. A figure that could draw something undefined, such
as a circle with a negative radius, does not compile.

## Why a language

- Every figure gets touch, controls that work from the keyboard, light and dark mode, and labels
  for screen readers, so you do not build them again for each figure.
- Every figure uses the same sliders, buttons and gestures, so readers learn them once. A page
  can restyle them with CSS.
- The source of a figure is a few dozen lines, short enough to
  review and to compare between versions.
- A figure is saved as data (the `.mtpc` file), separate from the runtime that draws it. When the
  runtime improves, every published figure gets the improvement, and the file keeps working when
  browsers change.

## Install

```sh
uv tool install mathterpiece     # the compiler, which gives you the mtp command
```

A page loads the runtime from npm, through jsDelivr:

```html
<script type="module" src="https://cdn.jsdelivr.net/npm/mathterpiece@0.3.0/dist/mathterpiece.js"></script>
```

The [quickstart](https://docs.mtp-lang.org/quickstart.html) walks through a first figure.

## Write figures with an AI agent

The folder [skills/mathterpiece](skills/mathterpiece) is a skill that teaches an AI agent to write figures
in mtp. For Claude Code, copy it to `~/.claude/skills`:

```sh
git clone --depth 1 --branch v0.3.0 https://github.com/aris-pub/mathterpiece
mkdir -p ~/.claude/skills
cp -R mathterpiece/skills/mathterpiece ~/.claude/skills/
```

The [docs](https://docs.mtp-lang.org/agents.html) have more on it, and on what to check in the result.

## Work from the repository

You need Python 3.13 or later with [uv](https://docs.astral.sh/uv/), and, for the web runtime,
Node with [pnpm](https://pnpm.io/). [just](https://just.systems/) runs the common tasks.

```sh
uv sync
cd web && pnpm install
```

## Try the examples

```sh
just web-dev
```

This builds every example in `examples/` and serves a page that draws any of them. Vite prints
the address to open.

## Build a world model

```sh
uv run mtp build dial.mtp              # writes build_dial/: the .mtpc and the inventory page
uv run mtp serve dial.mtp              # serves that page, building again on each save
uv run mtp compile dial.mtp            # writes dial.mtpc next to it
uv run mtp compile dial.mtp -o out.mtpc
uv run mtp check dial.mtp              # reports the first error, writes nothing
uv run mtp parse dial.mtp              # prints the forms the parser reads
uv run mtp fmt dial.mtp                # indents the file as the Emacs mode does
```

`mtp build` also writes an inventory page that shows every component of the figure live, next to
the line of HTML that places it on a page. In the repository, `mtp build` and `mtp serve` need Node
and pnpm, because they build the runtime too. The installed package has the runtime in it.

## Put a live figure on a page

Build the runtime with `just build-web`, which writes `web/dist/mathterpiece.js`. A page loads
it and places the world model's components anywhere in its text. The inventory page `mtp build`
writes lists every component with the line that places it:

```html
<script type="module" src="mathterpiece.js"></script>

<mtp-model id="dial" src="dial.mtpc"></mtp-model>
<p>Drag the slider <mtp-slider model="dial" name="radius"></mtp-slider>
   and watch the <mtp-readout model="dial" name="area"></mtp-readout>.</p>
<mtp-canvas model="dial" name="v"></mtp-canvas>
```

`<mtp-model>` can also read the compiled model from a JSON block anywhere in the page, as in
`<mtp-model id="dial" src="#dial-data">` with `<script type="application/json" id="dial-data">`,
so the page needs no second file. The same lines work in a Markdown file. The data model
("On the page") describes the page's elements, how the author writes them in Markdown, and how a
page restyles a world model's components with CSS.

## Develop

```sh
just web-dev     # build the examples and serve a page that shows any of them
just test        # the compiler's tests
just web-test    # the runtime's tests
just check       # lint, type checks and both test suites
```

## Layout

- `mathterpiece/`: the parser (`parse.py`), the compiler (`middle/`) and the `mtp` command
  (`cli.py`).
- `mathterpiece/stdlib/`: the standard library, eight `.mtp` files that a source can import, as in
  `(import math)`.
- `web/src/`: the runtime, which plays a `.mtpc` and defines the page's elements.
- `docs/`: the language and the file format, and `docs/figure-guidelines.md`, the rules every
  figure here follows (phones and touch first).
- `examples/`: one figure per feature to read and try, plus the interactive figures from the
  Bourgain notes (`bourgain-*.mtp`). `house.mtp` is not a figure: it holds the colors and fonts that
  the other examples import.
- `tests/`: the compiler's tests; `tests/shared/` holds cases both the compiler and the runtime
  check.
- `web/test/`: the runtime's tests.
- `editors/mtp-mode.el`: an Emacs mode for `.mtp` files.

## Docs

- [docs.mtp-lang.org](https://docs.mtp-lang.org): the guides, starting with the
  [quickstart](https://docs.mtp-lang.org/quickstart.html).
- [spec.mtp-lang.org](https://spec.mtp-lang.org): the specification of the language, every form
  and every rule, and the compiled `.mtpc` format.

## License

MIT. See [LICENSE](LICENSE). The runtime holds the font Source Sans 3 by Adobe, which is under the
SIL Open Font License 1.1.

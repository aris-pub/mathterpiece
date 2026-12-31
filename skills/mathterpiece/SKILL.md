---
name: mathterpiece
description: Write interactive figures for mathematics in mathterpiece (mtp), a small language. A .mtp file compiles to a figure that a reader can drag, slide and play on a web page. Use this skill when somebody asks for an interactive or animated illustration of mathematics, such as a graph with a slider, a geometric construction with points to drag, a proof in steps or a simulation, and whenever a request or a file names mathterpiece, mtp, .mtp or .mtpc. The skill teaches the language, the mtp commands, and how to put a figure on a page.
---

# Figures in mathterpiece

mathterpiece (mtp) is a declarative, typed language in parentheses. You declare variables, shapes and
how each shape depends on the variables. Controls and drags change the variables, and everything
that depends on them follows. There are no loops that run, no callbacks and no drawing commands.

You have not seen this language before. It looks like Clojure or Scheme, and most guesses from them
are errors. Look up each form that is not on this page in [forms.md](reference/forms.md).

The result is a `.mtp` file (the source) and a `.mtpc` file (the compiled figure), which a web page
draws with elements such as `<mtp-canvas>` and `<mtp-slider>`.

## How to work

1. Decide what the reader changes, what follows from it, and what the reader should see happen.
2. Read [patterns.md](reference/patterns.md), and start from the figure nearest to yours.
3. Write `NAME.mtp`. Start it with a comment that states what the figure is about.
4. Run `mtp check NAME.mtp`. It prints the first error only, as `file:line:column: message`, or
   `no errors`. Correct that error and run it again. When the message does not help, search
   [mistakes.md](reference/mistakes.md).
5. Run `mtp build NAME.mtp` and look at `build_NAME/index.html` in a headless browser, 390 pixels wide,
   on a light and on a dark page. Press each control. The end of [page.md](reference/page.md) has the
   commands. A figure that compiles may still be wrong: the end of
   [mistakes.md](reference/mistakes.md) lists the usual causes.
6. Put the figure on the author's page, with a text for readers who do not see it:
   [page.md](reference/page.md).

If the command `mtp` is missing, `uv tool install mathterpiece` installs it. In a clone of the
mathterpiece repository, write `uv run mtp`.

## A first figure

```mtp
; a point on the unit circle, with its cosine in red and its sine in green
(import style soft red green accent)

(angle theta 40)

(scene plane
  (circle rim (r 1) (fill none) (stroke soft))
  (line cosine (from [0 0]) (to [(cosd theta) 0]) (stroke red) (stroke-width 4))
  (line sine (from [(cosd theta) 0]) (to (polar 1 theta)) (stroke green) (stroke-width 4))
  (circle p (pos (polar 1 theta)) (r 0.07) (fill accent)))

(canvas v (x -1.25) (y -1.25) (width 2.5) (height 2.5)
  doc@'The unit circle, with a point to drag and the lines of its cosine and sine.'
  plane
  (on-drag p (as q) (jump theta (or? q.arg theta))))
(dial turn theta (label 'angle'))
(readout value f'sin = {(sind theta):.2f}')
```

The order of a source is always: imports, variables, functions and motifs, the scene, the canvases
with their listeners, the controls and readouts. Every name is declared before it is used.

## Rules of the syntax

- A form is `(head name values… (argument value)… items…)`. Values come first, then the named
  arguments, then a `doc@'…'`, then the items of the body.
- `(circle c (r 1))` has the name `c`. `(circle_ (r 1))` has none. You need a name to drag, move or
  read a shape.
- `[x y]` is a point, `{1 2 3}` is a list, `'text'` is a string and `#'crimson'` is a color. There are
  no commas and no double quotes. A comment starts with `;`.
- `f'x = {x:.2f}'` puts a value in a string. The braces hold one expression: `{(* 2 x):.1f}`.
- `c.r`, `c.pos`, `p.x`, `xs[0]` and `xs.length` read a part of a value.
- Names have letters, digits and hyphens: `side-a`. Many plain words are taken, such as `line`, `shape`,
  `curve`, `ratio`, `unit` and `term`: see [the list](reference/forms.md#names-that-are-taken).

## Variables

```mtp
(real a 3 (>= 0) (<= 5))         ; free: a control or a drag may change it
(real double (* 2 a))            ; bound: it follows a, and nothing may write to it
(real g const@9.81)              ; it never changes
(int n 4 (>= 1) (<= 10))
(bool shown true)
(point center [1 2])
(angle theta 30)                 ; degrees, 0 again after 360
(list[real] heights const@{3 1 2})
(string mode 'sine' (one-of 'sine' 'cosine'))
(slider by-a a (from 0) (to 5) (label 'a'))
```

Write the smallest and the largest value of each variable, as `(>= 0) (<= 5)`. The compiler uses them
to prove that no value is ever wrong, such as a radius below 0, an opacity above 1, or a division by 0.

- `(/ 1 a)` may be `none` when `a` may be 0. Give another value with `(or? (/ 1 a) 0)`.
- When the compiler reports that an argument may break its conditions, add conditions to the
  variables, or bring the value into the range with `(clamped x 0 1)`, `(max 0 x)` or `(abs x)`.
- A parameter needs its range too, in its type: `(func period (((real (> 0)) size)) …)`. One that counts
  needs both ends: `(func total (((int (>= 1) (<= 99)) n)) …)`.
- An `angle` is no `real`. `sind`, `cosd` and `polar` accept it. Elsewhere write `(unwrap theta)`, and
  `(or? (unwrap p.arg) 0)` for the direction of a point.

## Scene and canvas

The `scene` holds the shapes, and later ones are drawn on top. A canvas draws the scene. `x` and `y`
are its lower left corner, **y grows up**, and angles are in degrees, counterclockwise. Lengths are in
units of the scene. Stroke widths and font sizes are in pixels.

```mtp
(import style ink soft blue variable)
(real h 1.5 (>= 0) (<= 2))
(scene plane
  (rect base (pos [1 (/ h 2)]) (width 2) (height h) (fill blue) (fill-opacity 0.3))
  (polyline_ (points {[0 0] [1 1] [2 0]}) (stroke ink) (stroke-width 2))
  (arc_ (pos [0 0]) (r 0.5) (from 0) (to 45) (stroke soft))
  (line_ (from [0 0]) (to [2 h]) (stroke ink) (head-end 'dart'))
  (group_ (shift [3 1]) (rotate 30)
    (rect_ (width 0.5) (height 0.5) (fill none) (stroke soft)))
  (text_ 'h' (pos (right base 0.1)) (valign 'middle') (face variable) (fill ink)))
(canvas v (x -0.5) (y -0.5) (width 4.5) (height 3) plane)
(slider height h (from 0) (to 2) (label 'h'))
```

- The position of a `rect`, a `circle`, an `ellipse`, an `arc` and a `ring` is the center.
- A `line`, a `polyline`, a `bezier` and an `arc` are **invisible without a `stroke`**. Every other shape
  is filled with black (white on a dark page) unless you set its `fill`.
- `rotate` turns a shape around `[0 0]`. To turn it in place, draw it at `[0 0]` in a `group` with a
  `rotate` and a `shift`.

## Controls and dragging

A `slider` is for a number, a `dial` for an `angle`, a `toggle` for a `bool`, a `select` for one of
several values, a `number-field` for a number to type, and a `button`, a `play` and a `stepper` for
movements. Each has its own name, then its target.

A drag is written in the canvas. A shape at a plain position moves itself, `(on-drag c c.pos)`. A
shape whose position is computed stands for a variable, and the drag changes that variable:

```mtp
(real k 2 (>= 0) (<= 4))
(scene s
  (circle free-one (pos [1 1]) (r 0.15) (fill #'crimson'))
  (line_ (from [0 0]) (to [4 0]) (stroke #'gray'))
  (circle on-the-line (pos [k 0]) (r 0.15) (fill #'steelblue')))
(canvas v (x -0.5) (y -0.5) (width 5) (height 3) s
  (on-drag free-one free-one.pos (>= free-one.y 0) (<= free-one.y 2))
  (on-drag on-the-line (as q) (jump k q.x)))
(slider by-k k (from 0) (to 4) (label 'k'))
```

`q` is the place to which the drag brings the center of the shape. The conditions of `k` keep the
circle on the line.

## Functions, curves and copies

```mtp
(import marks axes)
(real a 1 (>= 0) (<= 3))
(int n 6 (>= 1) (<= 12))
(func f ((real x)) (sin (* a x)))
(scene plane
  (axes_ (left 0) (right 6) (bottom -1.5) (top 1.5) (ticks 1))
  (parametric graph (range 0 6 (num 200)) (fn x [x (f x)]) (stroke #'crimson') (stroke-width 2))
  (foreach k n
    (let ((x (/ (* 6 k) n)))
      (line_ (from [x 0]) (to [x (f x)]) (stroke #'gray'))
      (circle @'dot-{k}' (pos [x (f x)]) (r 0.08)))))
(canvas v (x -0.5) (y -2) (width 7) (height 4) plane)
(slider by-a a (from 0) (to 3) (label 'a'))
(slider count n (from 1) (to 12) (label 'dots'))
(readout total f'sum {(sum (map (range 0 n) (fn k (f k)))):.2f}')
```

- `(foreach k n …)` runs `k` from 0 to `n - 1`. `n` needs an upper bound. Copies that have a name
  need a different one each, as `@'dot-{k}'`.
- A function that calls itself declares its result: `(func[int] fact ((int k)) …)`. Use one for a
  recursive figure: a motif cannot draw itself.
- A random call such as `(rand 0 1)` is one value for each place in the source, and never in a function.
  For a list of them, copy [the pattern](reference/patterns.md#many-random-values).
- **Import what you use from the library.** Without the import of `axes`, no axes are drawn, and there
  is no error.

## Movements

```mtp
(import eases cubic-in-out)
(real t 0 (>= 0) (<= 1))
(int part 1 (>= 1) (<= 3))
(scene s
  (circle ball (pos [(* 4 t) 0]) (r 0.2) (fill #'crimson'))
  (rect box (pos [2 1]) (width part) (height 0.3) (fill #'steelblue')))
(canvas v (x -0.5) (y -0.5) (width 5) (height 2) s)
(button there (move t (to 1) (duration 0.8) (ease cubic-in-out)) (label 'move'))
(play back-and-forth
  (in-order (rounds none)
    (move t (from 0) (to 1) (duration 1))
    (move t (to 0) (duration 1)))
  (label 'repeat'))
(stepper parts (in-order (jump part 1) (jump part 2) (jump part 3)) (label 'parts'))
```

- A duration is in seconds and is a constant. A `move` with no `duration` happens at once.
- `in-order` plays its members one after another, `at-once` together. `(wait 0.5)` is a pause.
- Each member of the `in-order` in a `stepper` is a step. The first step is a `jump` to the start.
- A movement changes a free variable or a free attribute: `t`, `c.pos`, `c.r`, `g.shift`, `c.opacity`.
  When many shapes depend on the time, move one variable and compute the rest from it.

## Shapes of your own

```mtp
(motif flag ((color paint #'crimson') (nonneg tall 1))
  (line_ (from [0 0]) (to [0 tall]) (stroke #'gray') (stroke-width 3))
  (rect_ (pos [0.3 (- tall 0.2)]) (width 0.6) (height 0.4) (fill paint)))
(scene s
  (flag_ (pos [0 0]))
  (flag_ (pos [2 0]) (paint #'seagreen') (tall 1.5)))
(canvas v (x -0.5) (y -0.5) (width 4) (height 2.5) s)
```

## Text and formulas

A `text` in the scene is one line of plain characters: write `'x² + 1'` or `'θ'`. LaTeX is only for a
`formula`, which stands on the page, beside the canvas:

```mtp
(real x 3 (>= 0) (<= 9))
(formula square $'x^2 = \term{value}{}'
  (term value f'{(* x x):.1f}' (fill #'crimson')))
(display shown square)
(slider by-x x (from 0) (to 9) (label 'x'))
```

## What makes a good figure

- **One idea.** The reader changes one or two things, and sees one thing follow. Leave out the rest.
- **It has something to see before the reader touches it.** Choose starting values that are not a
  special case.
- **It works by finger.** Nothing appears only on hover. A drag also works by two taps, without any
  work from you. Keep shapes to drag or tap at least 44 pixels from each other: on a phone the
  canvas is about 360 pixels wide, so one unit is 360 divided by the `width` of the canvas.
- **It works without a pointer.** The keyboard reaches controls and never a shape. For each drag that
  matters, add a slider or a dial that changes the same variable.
- **It fits a phone.** At 390 pixels wide, no text overlaps or is cut off. Text keeps its size in
  pixels while the drawing shrinks, so keep it short, and leave space around it. A number that
  changes belongs in a `readout`, where no moving shape crosses it.
- **It works on a light and on a dark page.** Use the colors of the library file `style`: `ink` for text
  and main lines, `soft` for helper lines, `accent`, `red`, `green` and so on for what matters. A
  color of your own needs two values: `(light-dark #'navy' #'skyblue')`.
- **One color means one thing**, in the figure, the formula and the text around it. Never use color as
  the only sign.
- **It has a text for readers who do not see it.** Write `doc@'…'` on each canvas, put that text on the
  page as an `aria-label` ([page.md](reference/page.md)), and give each control a `label`.
- **Fix the box of the canvas** with `x`, `y`, `width` and `height` when anything moves or grows.

## Before you finish

- `mtp check` prints `no errors`, and you looked at the figure, light and dark, 390 pixels wide.
- You moved each control to both ends, and nothing left the canvas or overlapped.
- Every number and label in the figure is right. The compiler checks ranges, not mathematics.
- You tell the author which components the figure has and where each one goes on the page.

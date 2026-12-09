# Page interface

This page defines how a page places the {term}`components <component>` of a {term}`world model`,
the attributes and events that the {term}`runtime` puts in the page for each of them, the inputs of
each view and control, and the CSS custom properties that a page may set. What each control writes
is defined in {doc}`controls`, and what the runtime provides to a screen reader and the keyboard in
{doc}`accessibility`.

## The elements of a page

This rule exists to specify how a page loads a .mtpc and names its {term}`live model`.

```{rule} model-element
A page loads the {term}`runtime script` with a `<script type="module">` element. Each
`<mtp-model>` element loads one .mtpc ({numref}`runtime-loads-mtpc`), and its `id` attribute names
the live model of that .mtpc in the page. Its `src` attribute is the address of the .mtpc, or `#`
followed by the `id` of a `<script type="application/json">` element of the page that holds the
.mtpc, before or after the `<mtp-model>`. Every `</` of the .mtpc in such a script element must be
written `<\/`. A page may hold several `<mtp-model>` elements, and each has a live model of its own.
```

So `<mtp-model id="dial" src="dial.mtpc"></mtp-model>` loads the file dial.mtpc, which the page
fetches from where it is served, and `<mtp-model id="dial" src="#dial-data"></mtp-model>` reads the
.mtpc from `<script type="application/json" id="dial-data">`, which may stand anywhere in the page.
A component of one live model never reads or writes to another live model.

This rule exists to specify how a page places each view and control, and what the runtime shows when
it cannot draw one.

```{rule} component-elements
A page places a view or a control with an element whose tag is `mtp-` followed by the head of its
declaration. The `model` attribute of the element is the `id` of an `<mtp-model>`, and its `name`
attribute is the name of the component. The element may stand anywhere in the page, inside a
paragraph too, and may be added to the page at any time. A component may be placed in several
elements, its copies, and every copy shows the same live model. The runtime shows a
`<pre class="mtp-error">` that holds the error, in place of the content of the element, when the
.mtpc was refused or declares no component of that name and kind.
```

So `<mtp-slider model="dial" name="turn"></mtp-slider>` places the slider `turn` of the live model
`dial`, and two `<mtp-canvas model="dial" name="v">` elements are two copies of the canvas `v`. A
number field is placed with `<mtp-number-field>`.

## Page state

This rule exists so that the CSS and the scripts of a page can read the state of each element
without calling the runtime.

```{rule} page-state
The page state of an element is a set of attributes whose names start with `data-mtp-`, which the
runtime sets on `<mtp-model>` and on each copy of a view and a control. An attribute for a state
that holds or does not hold is present, with no value, while the state holds, and absent otherwise.
Every other attribute holds a value. The runtime fires one `mtp-state` event, which bubbles, on an
element at each change of its page state.
```

This rule exists to list the page state of each kind of element.

```{rule} page-state-attributes
The page state of each element is made of the attributes of its row:

| Element | Its attributes, each written here without `data-mtp-` |
|---|---|
| `mtp-model` | `ready`: every copy of every view of its model on the page is ready ({numref}`canvas-ready`) |
| a view | `ready`: the view is ready ({numref}`canvas-ready`). `seen`: this copy has come into view ({numref}`comes-into-view`). `mode`: `quiet` or `live`, only on a view whose body holds an `on-live` ({numref}`quiet-and-live`) |
| a control | `inactive`: the `active` of the control is false ({numref}`control-arguments`) |
| a slider, a range slider, a dial, a number field | also `held`: from a press on the `track`, the `ring`, a thumb, or the `scrub` or underlined `value` of a number field ({numref}`input-names`), until its release |
| a play, a stepper | also `step`, `playing` and `exploring`: its step, 0 in explore mode, whether it plays, and whether it is in explore mode ({doc}`time`) |
```

So a page may show a question once a play reaches its second step, with the CSS
`.fig:has(mtp-play[data-mtp-step="2"]) .q2 { display: block }`, and a script may wait for the
event `mtp-state` on `<mtp-model>` until it has `data-mtp-ready`.

This rule exists to specify how a control that belongs to views is shown while the reader does not
use those views.

```{rule} control-folding
A control that belongs to views ({numref}`control-arguments`) is folded while every one of those
views is quiet, and only then: the page does not show it. The runtime changes its height and its
opacity over 300 milliseconds when it folds or unfolds, or at once by {numref}`reduced-motion`. Each
copy of the control has `data-mtp-folded` while it is folded, and `data-mtp-folding` while its
height changes. These two attributes are not page state, so the runtime fires no `mtp-state` when
they change.
```

A view whose body holds no `on-live` is never quiet ({numref}`quiet-and-live`), so a control that
belongs to no view, or to a view whose body holds no `on-live`, is never folded.

## Events

This rule exists so that a script of a page can act when a model has loaded and when its values
change.

```{rule} model-events
The runtime fires these events on an `<mtp-model>`, each of which bubbles: `mtp-loaded`, once, when
its .mtpc has loaded or has been refused ({numref}`runtime-loads-mtpc`), and `mtp-change` after each
change of a value of its live model.
```

This rule exists so that a script that hears `mtp-state` on a play or a stepper reads values that
match the attributes of the element.

```{rule} step-before-state
The attributes `step` and `playing` of a play or a stepper in the live model already hold the
values of `data-mtp-step` and `data-mtp-playing` of a copy when the runtime fires `mtp-state` on
that copy. These attributes of a control with several copies hold the values of the copy that the
reader used last, or the values that every copy has before the reader has used one. The runtime
fires this `mtp-state` before the `mtp-change` of the same change.
```

## Values and inputs

This rule exists so that a script of a page can read the live model and never change it in a way
that the reader could not.

```{rule} script-reads-values
The values of a live model are not page state, and the runtime never shows them as attributes. A
script of the page may read them from the `<mtp-model>` element, and may not write to them.
```

This rule exists so that a script can act on a page as the reader does, which is all that a test or
a recording needs.

```{rule} inputs
An input is a part of an element that the reader presses, clicks, drags or types into. Each input
has the attribute `data-mtp-input`, whose value is its name, unique within its element. A script of
the page may act on an element only through its inputs, as the reader does: no element has a method
that changes it. A script must load the page again to bring it back to its starting state.
```

This rule exists to name the inputs of each kind of element.

```{rule} input-names
Each element has the inputs of its row, and only those. N is the number of options of a select or
a multi-select, of steps of a stepper, and of bars of a play: one per step with `(buttons true)`,
and one without.

| Element | Its inputs |
|---|---|
| a view whose body holds an `on-live` | `switch`, the button that makes the view live and quiet again ({numref}`quiet-and-live`). Every other view has no input |
| a button | `button` |
| a toggle | `box`, its checkbox |
| a slider | `track` and `thumb` |
| a range slider | `track`, and `low` and `high`, the thumbs of `LOW` and `HIGH` |
| a dial | `ring` and `thumb` |
| a number field | `scrub`, its label. With `(typing true)`, `box`, the box that the reader types into, and with `(typing false)`, `value`, the text of the value. With `(buttons true)`, `minus` and `plus` |
| a text field | `box` |
| a select, a multi-select | `option-1` to `option-N`, its options in the order of the source, and with `(kind 'menu')`, `menu`, the button that opens the list of options |
| a play | `button`, and `bar-1` to `bar-N` |
| a stepper | `back`, `next`, and `dot-1` to `dot-N` |
```

So a script presses the plus of a number field with
`field.querySelector('[data-mtp-input="plus"]').click()`. What each input does is defined in
{doc}`controls` for the jumpers and in {doc}`time` for the play and the stepper.

## CSS custom properties

This rule exists to name the CSS custom properties through which a page sets the colors of the
controls and the fonts of a world model.

```{rule} page-custom-properties
A page may set these CSS custom properties, and the runtime draws each element with the values that
it inherits:

- `--mtp-control-rest` and `--mtp-control-active`, two CSS colors: the color of every control at
  rest, and while the reader presses it, holds it or moves the focus to it from the keyboard, or
  while a play or a stepper plays. Both are the color `--primary-700`, or `--primary-600` for a
  toggle, where the page sets neither.
- `--mtp-N-family`, `--mtp-N-style` and `--mtp-N-weight`, for each font whose name is N. Each dot of
  a {term}`qualified name` is written `-` in N, and a name declared in another file has the name of
  that file first. The runtime draws with the declared value where the page sets none.
```

A variable of type `color` is an ordinary variable, and the page sets no color of a world model.

So with `(font serif (family 'serif'))`, the CSS `mtp-canvas { --mtp-serif-family: Georgia }` draws
in Georgia every text of the canvas whose `face` is `serif`, and `serif` from the file `house.mtp`
is `--mtp-house-serif-family`. The runtime adds its own stylesheet for the controls to the page,
once. That stylesheet also reads the custom properties `--surface-page`, `--surface-hover`,
`--border-primary`, `--border-action`, `--radius-lg`, `--text-body`, `--text-subtle`,
`--text-error`, `--primary-200`, `--primary-300`, `--primary-600`, `--primary-700`, `--gray-100`,
`--ring` and `--ring-color`, which the page sets with a stylesheet of its own.

## Listeners in views

This rule exists so that a listener acts only in the view where the reader can see what it acts on.

```{rule} listeners-in-views
The runtime triggers a listener only for events in the view whose body holds it. A listener on that
view itself is written without the view's name.
```

So the `on-view` of a view is written `(on-view (move …))`.

A listener may be written only in the body of a view, and only in these views:

- in a canvas: a listener on a shape, `on-show`, `on-hide`, `on-view`, `on-ready`, `on-live`,
  `on-quiet` and `on-pointermove`
- in a display: a listener on a term of its formula, `on-live` and `on-quiet`
- in a readout: `on-live` and `on-quiet`.

A listener may not be written at the top level, and has no `(in …)`. A control is written at the
top level, and may hold `(in …)` with the names of the views that it belongs to.

## The arguments of a canvas and of a readout

This rule exists to fix the arguments of a canvas, so that the compiler can check every canvas in a
source.

````{rule} canvas-signature
A canvas has this signature ({ref}`signatures`):

```mtp-sig
(canvas NAME
  (x:real none) (y:real none) (width:real none) (height:real none)
  (shift-x:real 0) (shift-y:real 0) (rotate:real 0) (scale-x:real 1) (scale-y:real 1)
  (pan:bool false)
  (zoom LO:real HI:real)
  (doc:string '')
  ITEMS:(shape|scene|list[shape]|none|on-click|on-drag|on-release|on-dragstart|on-dragend|on-enter|on-leave|on-show|on-hide|on-view|on-ready|on-live|on-quiet|on-pointermove|let|foreach)*)
```

`x`, `y`, `width` and `height` are the view box of the canvas ({numref}`canvas-view-box`), and a
canvas with none of them fits its shapes ({numref}`canvas-fit`). `shift-x`, `shift-y`, `rotate`,
`scale-x` and `scale-y` are the frame of the canvas ({numref}`canvas-fit`), and `(shift P)` sets
`shift-x` and `shift-y` ({numref}`frames`). `pan` and `zoom` are defined in
{numref}`canvas-pan-and-zoom`. `ITEMS` are the shapes that the runtime draws, each written as an
expression whose value is a shape, the scene, a list of shapes or `none`, and the listeners of the
canvas ({numref}`listeners-in-views`). A form in the body whose head is not an argument of a
canvas, and does not name a declaration, is a compile error that names the head.
````

So `(canvas v (x -3) (y -2) (width 6) (height 4) (pan true) s)` draws the scene `s` in the box from
-3 to 3 across, and `(canvas v s (label 'figure'))` is the compile error "a canvas has no argument
'label'".

This rule exists to fix the arguments of a readout, so that the compiler can check every readout in
a source.

````{rule} readout-signature
A readout has this signature:

```mtp-sig
(readout NAME VALUE:string
  (font:font none)
  (doc:string '')
  LISTENERS:(on-live|on-quiet|let|foreach)*)
```

`VALUE` is the text that the runtime shows, and a readout with no `VALUE` is a compile error. `font`
is the font of the text ({numref}`font-parts`). `LISTENERS` are the listeners of the readout
({numref}`listeners-in-views`). A form whose head is not an argument of a readout, and does not name
a declaration, is a compile error that names the head.
````

So with `(real a 1)`, `(readout r f'a = {a:.2f}')` shows `a = 1.00`, and `(readout r)` and
`(readout r f'{a}' (label 'a'))` are compile errors.

## The view box of a canvas

This rule exists so that the runtime always has a whole box to draw, never part of one.

```{rule} canvas-view-box
A canvas has all four of the named arguments `x`, `y`, `width` and `height`, or none. One, two or
three of them is a compile error whose message names the missing ones. The runtime draws, for a
canvas with all four, the box of size `width` by `height` whose lower-left corner is [`x` `y`], in
the scene's coordinates. A canvas with none has no attributes `x`, `y`, `width` and `height`, so
reading one or writing to one is a compile error.
```

So in `(canvas v (x -3) (y -2) (width 6) (height 4) s)`, the runtime draws the box from -3 to 3
across and from -2 to 2 up, in `(canvas v s)` the box around the shapes of `s`, and
`(canvas v (x -3) (width 6) s)` is a compile error whose message holds the names `y` and `height`.

This rule exists so that a canvas that has no box still shows all of its shapes.

```{rule} canvas-fit
The runtime draws the box around the shapes of a canvas that has none of `x`, `y`, `width` and
`height`, with a margin on each side of 5% of the larger side of the box. It works the box out for
each copy of the canvas on the page, from the shapes when it first draws that copy at a size on
screen, and then keeps it, however the shapes or the size of the copy change later.
```

The runtime works the box out as follows.

- **Which shapes count.** The shapes that count are the shapes that are in the canvas
  ({numref}`shapes-in-a-canvas`) at the moment when the runtime works the box out. A group counts by
  its members that exist, cut to the box of its clip when it has one. A shape counts whatever its
  `fill`, its `stroke` and its `opacity` are. A shape for which the movement of an `on-show` or an
  `on-hide` is executed at that moment counts with the attributes that it has in the scene, not as
  its stand-in.
- **How a shape counts.** A shape counts by the smallest rectangle, with sides along the axes,
  around its geometry after the frames of the shape and of every collection that holds it. Strokes
  and heads are left out, since their sizes are in screen pixels. A group with `(fixed-size true)`
  counts by its position, since its members have no size in the units of the scene.
- **Texts.** A text counts by the box that its letters take up when the runtime draws them. The size
  of a text on screen is fixed, so its size in the scene depends on the box that the runtime draws
  in the copy. The box is therefore the smallest box that holds every text at the size that the text
  has in this box. Each text counts by its position alone when no box can hold the texts, because
  they are wider than the copy on screen, and the texts can then reach past the edges of the canvas.
- **The margin.** The margin is the same on each side, so a line along an axis has a margin across
  it too. The runtime draws the box from -0.5 to 10.5 across and from -0.5 to 0.5 up for a line from
  `[0 0]` to `[10 0]`.
- **A box of no size.** The runtime draws the square of side 20 whose center is that point, with no
  margin, when the box around the shapes that count has no width and no height, as for a circle of
  radius 0. The runtime draws the box from -10 to 10 on both axes when no shape counts, because
  every item evaluates to `none` or no shape exists at that moment.
- **Frame, pan and zoom.** The frame of the canvas ({numref}`frames`) applies about the center of
  the box, as the frame of a shape does ({doc}`data-model`). The runtime works the box out before it
  applies the frame, so a frame can move shapes out of the box, as it can in a canvas with `x`, `y`,
  `width` and `height`. The reader can pan and zoom from this box as from a box set by `x`, `y`,
  `width` and `height`, and on a double click the runtime draws this box again.
- **Before a copy has a size.** The runtime can measure a text only in a copy that has a size on
  screen. A copy has no size, for example, while it is in a part of the page that is hidden, and
  then no part of the copy is visible. The runtime draws a copy that has no size yet with the box
  around the shapes of the canvas at the first time that the runtime draws the copy, with each text
  counted by its position.
- **Copies.** A text has the same size on screen in every copy, so the runtime can draw different
  boxes in two copies of one canvas that hold a text and have different widths on screen.

## Panning and zooming a canvas

This rule exists so that the reader moves or scales the view of a canvas only where the illustrator
allows it, and only by amounts that mean something.

```{rule} canvas-pan-and-zoom
The reader can pan a canvas with `(pan true)`, and cannot pan a canvas with `(pan false)` or no
`pan`. The reader can zoom a canvas with `(zoom LO HI)` from LO to HI times the size at which the
runtime first draws it. LO and HI must be numbers known when compiling, with LO above 0 and HI at
least LO, and anything else is a compile error. A canvas with no `zoom` is `(zoom 1 1)`, and the
reader cannot zoom it.
```

So the reader can pan `(canvas v (pan true) (zoom 1 10) s)` and zoom it up to 10 times, can do
neither with `(canvas v s)`, and `(canvas v (zoom 0 2) s)` is a compile error.

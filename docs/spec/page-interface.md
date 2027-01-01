# Page interface

This page defines how a page places the {term}`components <component>` of a {term}`world model`,
the inputs of each view and control, the attributes and events that the {term}`runtime` puts in the
page for each of them, the CSS custom properties that a page may set, the arguments of a canvas and
of a readout, and the box that a canvas draws. What each control writes is defined in
{doc}`controls`, and what the runtime provides to a screen reader and the keyboard in
{doc}`accessibility`.

## The elements of a page

This rule exists to specify how a page loads a .mtpc and names its {term}`live model`.

```{rule} model-element
A page loads the {term}`runtime script` with a `<script type="module">` element. Each
`<mtp-model>` element of the page has a live model of its own, which its `id` attribute names in the
page, and which the runtime builds from the .mtpc that its `src` attribute names
({numref}`runtime-loads-mtpc`). The `src` attribute is the address of the .mtpc, or `#` followed by
the `id` of a `<script type="application/json">` element that holds the .mtpc and stands anywhere in
the page. Every `</` of a .mtpc held in a script element must be written `<\/`.
```

So `<mtp-model id="dial" src="dial.mtpc"></mtp-model>` loads the file dial.mtpc, which the page
fetches from where it is served, and `<mtp-model id="dial" src="#dial-data"></mtp-model>` reads the
.mtpc from `<script type="application/json" id="dial-data">`, which may stand before or after the
`<mtp-model>`. A component of one live model never reads or writes to another live model.

This rule exists to specify how a page places each view and control.

```{rule} component-elements
A page places a view or a control with an element whose tag is `mtp-` followed by the head of its
declaration. The `model` attribute of the element is the `id` of an `<mtp-model>`, and its `name`
attribute is the name of the component ({numref}`runtime-serves-components`). The element may stand
anywhere in the page, inside a paragraph too, and may be added to the page at any time. Each element
that places a component is a copy of the component. A page may hold several copies of one component,
and every copy shows the same live model.
```

So `<mtp-slider model="dial" name="turn"></mtp-slider>` places the slider `turn` of the live model
`dial`, and two `<mtp-canvas model="dial" name="v">` elements are two copies of the canvas `v`. A
number field is placed with `<mtp-number-field>`.

This rule exists so that an author sees, in the page, why a copy shows no component.

```{rule} element-errors
The runtime shows a `<pre class="mtp-error">` that holds the error, in place of the content of a
copy, when the .mtpc of its model was refused ({numref}`runtime-loads-mtpc`), or declares no
component with the name and the kind of the copy. A copy whose `model` attribute is the `id` of no
`<mtp-model>` of the page stays empty until the page holds such an `<mtp-model>`.
```

## Inputs

This rule exists so that a script can act on a page as the reader does, which is all that a test or
a recording needs.

```{rule} inputs
An input is a part of an element that the reader presses, clicks, drags or types into. Each input
has the attribute `data-mtp-input`, whose value is its name, unique within its element. A script of
the page may act on an element only through its inputs, as the reader does, and no element has a
method that changes it. A script must load the page again to bring it back to its starting state.
```

This rule exists to name the inputs of each kind of element.

```{rule} input-names
Each element has the inputs of its row, and only those. N is the number of options of a select or
a multi-select, of steps of a stepper ({numref}`movement-steps`), and of bars of a play, which has
one bar for each step with `(buttons true)`, and one bar otherwise.

| Element | Its inputs |
|---|---|
| a view whose body holds an `on-live` | `switch` ({numref}`mode-switch`). Every other view has no input |
| a button | `button` |
| a toggle | `box`, its checkbox |
| a slider | `track` and `thumb` |
| a range slider | `track`, and `low` and `high`, the thumbs of its low target and of its high target |
| a dial | `ring` and `thumb` |
| a number field | `scrub`, its label. `box`, the box that the reader types into, with `(typing true)`, and `value`, the text of the value, with `(typing false)`. `minus` and `plus` with `(buttons true)` |
| a text field | `box` |
| a select, a multi-select | `option-1` to `option-N`, its options in the order of the source, and with `(kind 'menu')`, `menu`, the button that opens the list of options |
| a play | `button`, and `bar-1` to `bar-N` |
| a stepper | `back`, `next`, and `dot-1` to `dot-N` |
```

So a script presses the plus of a number field with
`field.querySelector('[data-mtp-input="plus"]').click()`. What each input does is defined in
{doc}`controls` for the jumpers and in {doc}`time` for the play and the stepper.

## Page state

This rule exists so that the CSS and the scripts of a page can read the state of each element
without calling the runtime.

```{rule} page-state
The page state of an element is a set of attributes whose names start with `data-mtp-`, which the
runtime sets on each `<mtp-model>` and on each copy. An attribute for a state that holds or does
not hold is present, with no value, while the state holds, and absent otherwise. Every other
attribute holds a value. The runtime fires one `mtp-state` event, which bubbles, on an element at
each change of its page state.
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
| a play, a stepper | also `step`, `playing` and `exploring`: its step, 0 in explore mode, whether it plays, and whether it is in explore mode ({numref}`step-read`, {numref}`explore-mode`) |
```

So a page may show a question once a play reaches its second step, with the CSS
`.fig:has(mtp-play[data-mtp-step="2"]) .q2 { display: block }`, and a script may wait for the
event `mtp-state` on `<mtp-model>` until it has `data-mtp-ready`.

This rule exists to specify how a control that belongs to views is shown while the reader does not
use those views.

```{rule} control-folding
A control that belongs to views ({numref}`control-arguments`) is folded while every one of those
views is quiet ({numref}`quiet-and-live`), and at no other moment. The page does not show a folded
control. The runtime changes the height and the opacity of each copy of the control over 300
milliseconds when the control folds or unfolds, or at once by {numref}`reduced-motion`. Each copy
has `data-mtp-folded` while the control is folded, and `data-mtp-folding` while its height changes.
These two attributes are not page state ({numref}`page-state`).
```

So the runtime fires no `mtp-state` when a control folds. A view whose body holds no `on-live` is
never quiet, so a control that belongs to no view, or to a view whose body holds no `on-live`, is
never folded.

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
The attributes `step` and `playing` of a play or a stepper in the live model ({numref}`step-read`)
already hold the values of `data-mtp-step` and `data-mtp-playing` of a copy when the runtime fires
`mtp-state` on that copy. All copies of one play or stepper have the same values ({numref}`play-button`).
The runtime fires this `mtp-state` before the `mtp-change` of the same change.
```

## Values

This rule exists to keep the values of a live model out of reach of the scripts of a page.

```{rule} script-reads-values
The values of a live model are not page state ({numref}`page-state`), and the runtime never shows
them as attributes. No script of the page can read them or write to them
({numref}`live-model-access`).
```

## CSS custom properties

This rule exists so that one stylesheet of a page sets the look of every control.

```{rule} control-stylesheet
The runtime adds one stylesheet for the controls to the page, once. That stylesheet holds the default
look of every control, and needs no other stylesheet and no file. It declares the font `mtp controls`,
which has the Latin letters of Source Sans 3 in the weights from 400 to 700. It reads these CSS custom properties, and uses
the default of each one that the page does not set:

| Property | What it sets | Default on a light page | Default on a dark page |
|---|---|---|---|
| `--mtp-control-rest` | the color of a control at rest | `#0361a1` | `#2ba1ea` |
| `--mtp-control-active` | the color of a control in use | `#0361a1` | `#2ba1ea` |
| `--mtp-control-ink` | text | `#3c4952` | `#ced6dc` |
| `--mtp-control-soft` | ticks, counts and placeholders | `#6e787f` | `#788188` |
| `--mtp-control-paper` | the inside of buttons and boxes | `#ffffff` | `#13181b` |
| `--mtp-control-line` | tracks and outlines | `#dae1e5` | `#475662` |
| `--mtp-control-hover-line` | outlines under the pointer | `#7dcdfc` | `#0f5586` |
| `--mtp-control-hover` | the inside of a button under the pointer | `#f5f7f8` | `#2a3740` |
| `--mtp-control-press` | the inside of a button while pressed | `#edf0f2` | `#2a3740` |
| `--mtp-control-highlight` | the inside of what is chosen | `#bae3fd` | `#0d446d` |
| `--mtp-control-focus` | the ring around what has the focus | `#0e9ae9` | `#1577ba` |
| `--mtp-control-error` | the outline of a field whose text is refused | `#ef4444` | `#b61c1c` |
| `--mtp-control-font` | the font | `"mtp controls", "Source Sans 3", system-ui, sans-serif` | the same |
| `--mtp-control-size` | the size of the text | `0.875rem` | the same |
| `--mtp-control-corner` | the radius of the corners of buttons and boxes | `0.5rem` | the same |
| `--mtp-control-line-width` | the width of outlines | `1px` | the same |

A dark page is one whose CSS `color-scheme` is dark where the control is. For a toggle, the default of
the first two is `#027ac7` on a light page and `#1a8cd4` on a dark one.
```

This rule exists to name the CSS custom properties through which a page sets the colors of the
controls and the fonts of a world model.

```{rule} page-custom-properties
A page may set these CSS custom properties, and the runtime draws each element with the values that
the element inherits:

- `--mtp-control-rest` and `--mtp-control-active`, two CSS colors: the color of every control at
  rest, and its color while the reader presses it, holds it or moves the focus to it from the
  keyboard, or while a play or a stepper plays. {numref}`control-stylesheet` lists their defaults and
  the other properties of the controls.
- `--mtp-N-family`, `--mtp-N-style` and `--mtp-N-weight`, for each font whose name is N. Each dot of
  a {term}`qualified name` is written `-` in N, and a name declared in another file has the name of
  that file first. The runtime draws with the declared value of each of the three that the page
  does not set.
```

So with `(font serif (family 'serif'))`, the CSS `mtp-canvas { --mtp-serif-family: Georgia }` draws
in Georgia every text of the canvas whose `face` is `serif`, and `serif` from the file `house.mtp`
is `--mtp-house-serif-family`. A variable of type `color` is an ordinary variable, and the page sets
no color of a world model.

## Listeners in views

This rule exists so that the compiler can check where each listener is written.

```{rule} listeners-in-views
The body of each view may hold the listeners of its row, and no other listener ({numref}`contexts`).
A listener on the view itself, which is every listener of the table that is not on a shape or a
term, is written without the name of the view, and with that name it is a compile error.

| View | The listeners that its body may hold |
|---|---|
| a canvas | a listener on a shape ({numref}`listener-signatures`), `on-show`, `on-hide`, `on-view`, `on-ready`, `on-live`, `on-quiet`, and an `on-pointermove` or an `on-click` without a source |
| a display | a listener on a term of its formula, `on-live` and `on-quiet` |
| a readout | `on-live` and `on-quiet` |
```

So the `on-view` of a canvas `v` is written `(on-view (move …))` in the body of `v`, and
`(on-view v (move …))` is a compile error.

This rule exists so that a listener acts only in the view where the reader can see what it acts on.

```{rule} listener-events-in-view
The runtime triggers a listener only for events in the copies of the view whose body holds it.
```

So a click on a circle `c` in a canvas `w` does not trigger an `(on-click c …)` in the body of
another canvas `v` that draws `c` too.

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

`ITEMS` are the listeners of the canvas ({numref}`listeners-in-views`) and the expressions whose
values the runtime draws: each evaluates to a shape, the scene, a list of shapes or `none`. A canvas with
no such expression, or with only `none`, is a compile error.
````

So `(canvas v (x -3) (y -2) (width 6) (height 4) (pan true) s)` draws the scene `s`, and
`(canvas v s (label 'v'))` is a compile error, since the body of a canvas holds no `(label …)`
({numref}`contexts`).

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

`VALUE` is the text that the runtime shows. `font` is the font of the text ({numref}`font-parts`).
`LISTENERS` are the listeners of the readout ({numref}`listeners-in-views`).
````

So with `(real a 1)`, `(readout r f'a = {a:.2f}')` shows `a = 1.00`. `(readout r)` is a compile
error, since `VALUE` has no `?` in the signature and so may not be left out
({numref}`form-template`), and `(readout r f'{a}' (label 'a'))` is one, since the body of a readout
holds no `(label …)` ({numref}`contexts`).

## The view box of a canvas

This rule exists so that the runtime always has a whole box to draw, never part of one.

```{rule} canvas-view-box
A canvas has all four of the named arguments `x`, `y`, `width` and `height`, or none. A canvas with
one, two or three of them is a compile error, and the message of the error holds the name of each
one that is missing. A copy of a canvas with all four draws the box of size `width` by `height`
whose lower-left corner is the point `[x y]`, in the coordinates of the scene
({numref}`coordinates`). A canvas with none has no attributes `x`, `y`, `width` and `height`, so a
read of one or a write to one is a compile error. A `width` or a `height` that is known when
compiling and is not above 0 is a compile error, and a copy draws nothing while one of them is 0 or below.
```

So in `(canvas v (x -3) (y -2) (width 6) (height 4) s)`, the runtime draws the box from -3 to 3
across and from -2 to 2 up, and `(canvas v (x -3) (width 6) s)` is a compile error whose message
holds the names `y` and `height`.

This rule exists to fix which shapes a canvas that has no box fits, and the box by which it fits
each one.

```{rule} canvas-fit-shapes
The shapes that count for a canvas at a moment are the shapes that are in the canvas
({numref}`shapes-in-a-canvas`) at that moment, whatever their `fill`, their `stroke` and their
`opacity` are. Each counts by its box ({numref}`shape-box`) after the frame of every group that
holds it, and before the frame of the scene. A group with a `clip` counts by the part of its members
that is inside the box of the shape of the clip. A group with `(fixed-size true)` counts as one
point ({numref}`fixed-size-positions`). A shape for which the movement of an `on-show` or an
`on-hide` is executed at that moment counts with the attributes that it has in the live model, and
not as its stand-in ({numref}`stand-ins`).
```

This rule exists so that a canvas that has no box still shows all of its shapes.

```{rule} canvas-fit
A copy of a canvas that has none of `x`, `y`, `width` and `height` draws its fitted box: the
smallest box, with sides along the axes, around the shapes that count
({numref}`canvas-fit-shapes`), with a margin on each side of 5% of the larger side of that box. The
runtime works the fitted box out for each copy when it first draws that copy at a size on screen,
and then keeps it, however the shapes or the size of the copy change later. A copy that has no size
on screen draws the fitted box of that moment until it has a size.
```

So a copy in a part of the page that is hidden has no size on screen, and its fitted box changes
with its shapes until that part is shown. The margin is the same on each side, and a line along an
axis has a margin across it too: the runtime draws the box from -0.5 to 10.5 across and from -0.5 to
0.5 up for a line from `[0 0]` to `[10 0]`.

This rule exists because the size of a text is fixed on screen, so its size in the units of the
scene depends on the box that the copy draws.

```{rule} canvas-fit-texts
A text that is not in a group with `(fixed-size true)` counts in the fitted box of a copy
({numref}`canvas-fit`) by the box that its letters take up when the copy draws them. The fitted box
is the smallest box that holds every text at the size that the text has when the copy draws that
box. Each text counts as the one point of its position when no such box exists, and in a
copy that has no size on screen.
```

So the runtime may draw different boxes in two copies of one canvas that hold a text and have
different widths on screen, since a text has the same size in screen pixels in every copy. No box holds a
text that is wider than the copy on screen, and such a text can reach past the edges of the canvas.

This rule exists so that a canvas whose shapes take up no space, or that has no shape, still draws
a box.

```{rule} canvas-fit-empty
The fitted box of a copy ({numref}`canvas-fit`) is the square of side 20 around a point, with no
margin, when the box around the shapes that count is that one point. The fitted box is the square
from -10 to 10 on both axes when no shape counts.
```

So a canvas whose only shape is a circle of radius 0 at `[3 1]` draws the box from -7 to 13 across
and from -9 to 11 up, and a canvas whose every item evaluates to `none` draws the box from -10 to 10
on both axes.

This rule exists so that the frame of a canvas places what the canvas draws as the frame of a group
places its members.

```{rule} canvas-frame
The frame of a canvas is its `shift-x`, `shift-y`, `rotate`, `scale-x` and `scale-y`, and `(shift
P)` sets `shift-x` and `shift-y` as on a shape ({numref}`frames`). A copy of the canvas draws each
shape with the frame of the canvas applied after the frame of the scene, as the frame of a group
that held the scene would apply. The frame of a canvas changes neither the box of
{numref}`canvas-view-box` nor the fitted box ({numref}`canvas-fit`).
```

So `(canvas v (rotate 90) s)` draws the scene turned a quarter turn about the point `[0 0]`, and a
frame can move shapes out of the box that the canvas draws.

## Panning and zooming a canvas

This rule exists so that the reader pans and zooms a canvas only as far as the illustrator allows.

```{rule} canvas-pan-and-zoom
The reader can pan a canvas with `(pan true)`, and cannot pan a canvas with `(pan false)`. The
reader can zoom a canvas with `(zoom LO HI)`, for two numbers LO and HI, from LO to HI
times the size at which the runtime first draws it. LO and HI must be known when compiling, with LO
above 0 and HI at least LO, and anything else is a compile error. A canvas with no `zoom` is
`(zoom 1 1)`, and the reader cannot zoom it.
```

So the reader can zoom `(canvas v (pan true) (zoom 1 10) s)` up to 10 times and pan it, can do
neither with `(canvas v s)`, and `(canvas v (zoom 0 2) s)` is a compile error.

This rule exists to fix how the reader pans and zooms a copy of a canvas, and how far.

```{rule} pan-and-zoom-gestures
The first box of a copy of a canvas is the box that the copy draws before the reader pans or zooms
it ({numref}`canvas-view-box`, {numref}`canvas-fit`), and each of these changes the box that the
copy draws, within what {numref}`canvas-pan-and-zoom` allows:

- A press of a finger, the tip of a pen or the main button of the mouse that drags no shape
  ({numref}`dragged-shape`), followed by a motion of the pointer, pans the copy by that motion.
- A turn of the mouse wheel zooms the copy about the point under the pointer, and a pinch of two
  fingers zooms it about the point midway between them.
- A double click draws the first box again.
```

So the reader can pan a copy that draws its first box when the canvas has `(pan true)`.

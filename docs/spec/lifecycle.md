# Lifecycle

This page defines the quiet and live modes of a view, the states of a canvas before the reader acts
on it, the moment when a view becomes ready, and what a canvas draws while it starts or stops drawing
a shape. Each element that places a view on the page is a copy of the view
({numref}`component-elements`), and each rule of this page applies to each copy on its own unless
the rule states otherwise. The listeners of this page are triggered when a view changes, or when the
set of shapes that a canvas draws changes, and never by the pointer events of
{numref}`listener-triggers`.

## The listeners on views

This rule exists to fix the arguments of each listener on a view, so that the compiler can check every such listener in a source.

````{rule} view-listener-signatures
```mtp-sig
(on-view MOVEMENT:movement
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) 1000)
  (doc:string '')
  CONDITIONS:bool*)

(on-ready MOVEMENT:movement
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) 300)
  (doc:string '')
  CONDITIONS:bool*)

(on-live MOVEMENT:movement
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) 500)
  (doc:string '')
  CONDITIONS:bool*)

(on-quiet MOVEMENT:movement
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) 500)
  (doc:string '')
  CONDITIONS:bool*)

(on-show SOURCE:shape MOVEMENT:movement
  (doc:string ''))

(on-hide SOURCE:shape MOVEMENT:movement
  (doc:string ''))
```

`MOVEMENT` is the movement that the runtime executes when the listener is triggered. `SOURCE` is a
shape that the canvas may draw. `CONDITIONS` are the guards of the listener ({numref}`writer-guards`).
````

## Quiet and live

This rule exists so that a view can stay on the page as a plain figure until the reader chooses to use it.

```{rule} quiet-and-live
Each copy of a view whose body holds an `on-live` is quiet or live, and is quiet when the page
opens. Each copy of every other view is always live. A view is quiet while every copy of it is
quiet.

The runtime draws a button, the switch, in the top right corner of each copy of a view whose body
holds an `on-live`. A press on the switch of a quiet copy, or Enter or Space while the switch has the
focus, makes the copy live, and the runtime then triggers each `on-live` of the view. A press on the
switch of a live copy, or Escape while the focus is in the copy, makes the copy quiet, and the
runtime then triggers each `on-quiet` of the view. An `on-quiet` in a view whose body holds no
`on-live` is a compile error.
```

So every container that the `on-quiet` of a view does not write to keeps its value when a copy of
the view becomes quiet, and a control that belongs to views is folded while every copy of each of
them is quiet ({numref}`control-folding`).

:::{admonition} Code differs
:class: note
The runtime keeps one mode for each view, shared by all its copies (`runtime.ts:169`, and `setLive`
in `elements.ts:220`), so a press on the button of one copy makes every copy live. Bead
mtp-ydd4.7.103.
:::

This rule exists so that the pointer acts on nothing in a quiet copy but its switch, and a reader who scrolls past the copy on a phone scrolls the page.

```{rule} while-quiet
The runtime triggers none of the listeners in the table of {numref}`listener-triggers` in a quiet
copy of a view. A quiet copy of a canvas neither pans nor zooms, so a finger on it scrolls the page.
A copy of a canvas that becomes quiet goes back to the pan and the zoom that it had when the page
opened.
```

## From page load to ready

This rule exists to name the values from which a canvas starts, before and after its `on-view`.

```{rule} start-states
A state holds one value for each free container of the live model. State -1 of a canvas is the
state when the page opens, and exists only when the canvas has an `on-view`. State 0 of a canvas is
the state that the movement of its `on-view` reaches from state -1, or the state when the page opens
for a canvas with no `on-view`.
```

This rule exists so that the compiler can work out state 0, and so that every `on-view` ends.

```{rule} on-view-movement
The movement of an `on-view` that holds a movement group with `(rounds none)` ({numref}`group-rounds`) is a
compile error, and so is a `(move …)` in it whose `to` reads its target or a container that depends
on its target ({numref}`dependencies`).
```

This rule exists to define the first moment when the reader can see a copy of a view.

```{rule} comes-into-view
A copy of a view comes into view at the first moment when part of it is on the screen and neither it
nor an element that contains it has, in CSS, an `opacity` of 0, a `visibility` of `hidden` or a
`display` of `none`.
```

So a quiet copy comes into view as a live one does, and a copy inside an element whose opacity is 0
while the page loads comes into view only once that opacity is above 0.

This rule exists so that every copy of a canvas becomes ready at the same moment, and as soon as one copy has reached state 0.

```{rule} canvas-ready
A canvas becomes ready in every copy at once, at the first moment when either the movement of the
`on-view` of one of its copies ends, or one of its copies comes into view
({numref}`comes-into-view`) while a free container that the movement of its `on-view` writes to does
not match ({numref}`matching`) its value in state -1 ({numref}`start-states`). A canvas with no
`on-view` is ready when the page opens. A canvas stays ready once it is ready. A display and a
readout are ready when the page opens, and the page is ready once every view on it is ready.
```

:::{admonition} Code differs
:class: note
The runtime makes a canvas ready only once no `on-view` of any of its copies is executed
(`lifecycle.ts:78`), so a canvas is not ready while the `on-view` of a second copy is executed,
although the `on-view` of the first copy has ended. Bead mtp-ydd4.7.102.
:::

This rule exists so that the runtime triggers an `on-view` the first time that the reader can see its canvas, and never over a container whose value a writer has changed.

```{rule} on-view-trigger
The runtime triggers the `on-view` of a copy of a canvas when the copy comes into view
({numref}`comes-into-view`), if the canvas is not ready yet ({numref}`canvas-ready`) and every free
container that the movement of the `on-view` writes to still matches ({numref}`matching`) its value
in state -1. The runtime triggers that `on-view` at no other moment.
```

This rule exists so that the reader acts on a canvas only once it has reached state 0.

```{rule} before-ready
The runtime triggers none of the listeners in the table of {numref}`listener-triggers` in a canvas
until the canvas is ready, and the switch of each copy of the canvas ({numref}`quiet-and-live`) does
nothing when the reader acts on it until then. A control does nothing when the reader acts on it
while a canvas that has a copy on the page is not ready, if the control writes to a container on
which a shape that the canvas may draw depends.
```

This rule exists so that a canvas can start a movement once, when the reader can first act on it.

```{rule} on-ready-trigger
The runtime triggers the `on-ready` of a canvas when the canvas becomes ready, once for the canvas
and not once for each copy.
```

So a movement group with `(rounds none)` that is to run while the reader uses a canvas may be written in
its `on-ready`, and not in its `on-view` ({numref}`on-view-movement`).

## Showing and hiding a shape

This rule exists to define the moments when a canvas starts and stops drawing a shape, at which the runtime triggers its `on-show` and its `on-hide`.

```{rule} shapes-in-a-canvas
A shape is in a canvas while the shape exists ({numref}`exists-when`) and an item of the body of the
canvas evaluates to the shape or to a value that holds it at any depth. A shape comes into a canvas
when it starts being in the canvas, and leaves the canvas when it stops being in it.
```

So with `(bool show false)`, the shape `d` comes into a canvas whose body holds the item
`(when show d)` when `show` becomes true, and leaves it when `show` becomes false again.

This rule exists so that a canvas can move a shape on the screen as it starts or stops drawing it, without any change to the live model.

```{rule} show-and-hide
The runtime triggers the `on-show` of a shape in a copy of a ready canvas when the shape comes into
the canvas, and its `on-hide` when the shape leaves the canvas ({numref}`shapes-in-a-canvas`). The
copy goes on drawing a shape that has left the canvas until the movement of its `on-hide` ends. The
runtime triggers no `on-show` and no `on-hide` in a canvas that is not ready, so each copy of it draws
exactly the shapes that are in the canvas. An `on-show` or an `on-hide` on a collection is triggered
for each shape that the collection holds, at any depth, unless the shape or a collection nearer to it
has its own listener of the same kind.
```

This rule exists so that the runtime triggers at most one `on-show` and at most one `on-hide` in a canvas for each shape that is the source of one.

```{rule} one-show-and-hide-per-shape
Two `on-show` listeners with the same source in the body of one canvas are a compile error, and so
are two `on-hide` listeners with the same source in the body of one canvas.
```

This rule exists because a shape that a canvas does not draw is hidden, with `drawn` 0 and `opacity` 0, so the movement of an `on-show` and that of an `on-hide` must both write to these two attributes.

```{rule} show-and-hide-movements
The movement of an `on-show` or an `on-hide` must write to the `drawn` and the `opacity` of its source
and of every shape that the source holds, at any depth, directly or through a collection that holds
the shape, and may write only to attributes of these shapes. Any other movement of an `on-show` or an
`on-hide` is a compile error.
```

This rule exists so that the runtime can move a shape on the screen during its `on-show` or its `on-hide` while the shape in the live model keeps every attribute ({numref}`runtime-adds-no-objects`).

```{rule} stand-ins
A copy draws a stand-in in place of a shape while the movement of an `on-show` or an `on-hide` of the
shape is executed in it, and the movement writes to the stand-in. Each attribute of the stand-in
holds the value of the same attribute of the shape, plus an offset when the movement writes to that
attribute. A move turns its `from` and its `to` into offsets from the value of the shape when the
move starts, and writes only the offset, so a move with no `to` ends on the value of the shape. A
color and `drawn` have no offset: the stand-in blends a color from the value of the move to the color
of the shape, and holds the value of `drawn` that the move writes. The pointer passes through a
stand-in, and the copy drops the stand-in when the movement ends. The stand-in of a shape that stops
existing holds the last values of the shape.
```

So a text `name` whose `y` is -4 rises from -6 to -4 with an `on-show` that writes to `name.y` from
-6, and the stand-in ends on -3 when a writer writes -3 to `name.y` while the `on-show` is executed.

This rule exists so that a shape that comes into a canvas and leaves it again in quick succession turns back from where it is drawn, with no jump.

```{rule} show-and-hide-reversed
The runtime ends the movement of the `on-hide` of a shape in a copy when the shape comes into the
canvas while that movement is executed, and starts the movement of the `on-show` from the stand-in as
the copy draws it at that moment. The runtime ends the movement of the `on-show` in the same way when
the shape leaves the canvas while that movement is executed, and starts the movement of the `on-hide`
from the stand-in.
```

This rule exists so that a state set by a play or a stepper looks the same however the reader reached it.

```{rule} states-drawn-at-once
The runtime triggers no `on-show` and no `on-hide` while a play or a stepper sets a state
({doc}`time`), and ends at once the movement of each `on-show` and `on-hide` that is executed at that
moment ({numref}`stand-ins`).
```

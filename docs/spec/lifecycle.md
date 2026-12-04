# Lifecycle of a view

This page defines the quiet and live modes of a view, the states of a canvas before the reader acts
on it, the moment when a view becomes ready, and what a canvas draws while it starts or stops drawing
a shape. Each element that places a view on the page is a copy of the view
({numref}`component-elements`), and each rule of this page applies to each copy on its own unless
the rule states otherwise. The runtime triggers the listeners of this page when a copy of a view
becomes live or quiet, when a copy of a canvas comes into view, when a canvas becomes ready, and when
a shape comes into a canvas or leaves it, and never at an event in the table of
{numref}`listener-triggers`.

```{diagram} view-lifecycle
:file: diagrams/view-lifecycle.svg

The lifecycle of a view, from the moment when the page opens.
```

## The listeners on views

This rule exists to fix the arguments that `on-view`, `on-ready`, `on-live` and `on-quiet` share.

````{rule} view-listener-arguments
`on-view`, `on-ready`, `on-live` and `on-quiet` take these arguments, which their signatures write as
`(like view-listener)`. D is 1000 for `on-view`, 300 for `on-ready`, and 500 for `on-live` and
`on-quiet`. `CONDITIONS` are the guards of the listener ({numref}`writer-guards`):

```mtp-sig
(view-listener
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) D)
  (doc:string '')
  CONDITIONS:bool*)
```
````

This rule exists to fix the arguments of each listener on a view, so that the compiler can check every such listener in a source.

````{rule} view-listener-signatures
```mtp-sig
(on-view MOVEMENT:movement (like view-listener))

(on-ready MOVEMENT:movement (like view-listener))

(on-live MOVEMENT:movement (like view-listener))

(on-quiet MOVEMENT:movement (like view-listener))

(on-show SOURCE:shape MOVEMENT:movement
  (doc:string ''))

(on-hide SOURCE:shape MOVEMENT:movement
  (doc:string ''))
```

`MOVEMENT` is the movement that the runtime executes when the listener is triggered. `SOURCE` is a
shape, the source of the listener.
````

## Quiet and live

This rule exists so that a view can stay on the page as a plain figure until the reader chooses to use it.

```{rule} quiet-and-live
Each copy of a view whose body holds an `on-live` is quiet or live, and is quiet when the page
opens. Each copy of every other view is always live. A view is quiet while every copy of it is
quiet.

The runtime draws a button, the switch, in the top right corner of each copy of a view whose body
holds an `on-live`. A press on the switch of a quiet copy, or a press of Enter or Space while the
switch has the focus, makes the copy live, and the runtime then triggers each `on-live` of the view.
A press on the switch of a live copy, or a press of Escape while the focus is in the copy, makes the
copy quiet, and the runtime then triggers each `on-quiet` of the view.
```

So every container that no `on-quiet` of a view writes to keeps its value when a copy of the view
becomes quiet, and a control that belongs to views is folded while every copy of each of them is
quiet ({numref}`control-folding`).

:::{admonition} Code differs
:class: note
The runtime keeps one mode for each view, shared by all its copies (`runtime.ts:169`, and `setLive`
in `elements.ts:220`), so a press on the button of one copy makes every copy live. Bead
mtp-ydd4.7.103.
:::

This rule exists because a view whose body holds no `on-live` is always live, so the runtime would never trigger an `on-quiet` in it.

```{rule} on-quiet-needs-on-live
An `on-quiet` in a view whose body holds no `on-live` is a compile error.
```

This rule exists so that the pointer has the same effect on a quiet copy of a view as on an image, except on its switch.

```{rule} while-quiet
The runtime triggers none of the listeners in the table of {numref}`listener-triggers` in a quiet
copy of a view. A quiet copy of a canvas neither pans nor zooms.
```

So a finger on a quiet copy of a canvas scrolls the page, and a reader who scrolls past the copy on a
phone scrolls the page.

This rule exists so that a canvas that becomes quiet shows the same part of the scene as when the page opened.

```{rule} quiet-pan-and-zoom
A copy of a canvas that becomes quiet goes back to the pan and the zoom that it had when the page
opened.
```

## The shapes in a canvas

This rule exists to define which shapes are in a canvas, and the moments when each one comes into the canvas and leaves it.

```{rule} shapes-in-a-canvas
A shape is in a canvas while the shape exists ({numref}`exists-when`) and an item of the body of the
canvas evaluates to the shape or to a value that holds it at any depth. A shape comes into a canvas
when it starts being in the canvas, and leaves the canvas when it stops being in it.
```

So the shape `d` comes into a canvas whose body holds the item `(when show d)` when a bool `show`
becomes true, and leaves it when `show` becomes false again.

## From page load to ready

This rule exists because a canvas has one state 0, which the movement of one `on-view` reaches.

```{rule} one-on-view
Two `on-view` listeners in the body of one canvas are a compile error.
```

So two movements that a canvas plays when it first comes into view are written as one `on-view`
whose movement is an `(at-once …)` of the two.

This rule exists to name the values from which a canvas starts, before and after its `on-view`.

```{rule} start-states
A state holds one value for each free container of the live model. State -1 of a canvas is the
state when the page opens, and exists only when the body of the canvas holds an `on-view`. State 0
of a canvas is the state that the movement of its `on-view` reaches from state -1, or the state when
the page opens for a canvas whose body holds no `on-view`.
```

This rule exists so that every `on-view` ends.

```{rule} on-view-movement
An `on-view` whose movement is or holds, at any depth, a movement group with `(rounds none)`
({numref}`group-rounds`) is a compile error.
```

This rule exists so that the compiler can work out state 0.

```{rule} on-view-reads-no-target
A movement made by `(movement …)` or `(move …)` that the movement of an `on-view` holds at any depth,
after the expand step, is a compile error when its `to` reads the target of that movement, one of the
containers that the target stands for ({numref}`target-containers`), or a container that depends on
one of them ({numref}`dependencies`).
```

This rule exists to define the first moment when the reader can see a copy of a view.

```{rule} comes-into-view
A copy of a view comes into view at the first moment when part of it is on the screen and neither it
nor an element that contains it has, in CSS, an `opacity` of 0, a `visibility` of `hidden` or a
`display` of `none`.
```

So a quiet copy comes into view as a live one does, and a copy inside an element whose opacity is 0
while the page loads comes into view only once that opacity is above 0.

This rule exists so that a canvas becomes ready, in every copy at once, as soon as one of its copies has reached state 0.

```{rule} canvas-ready
A canvas whose body holds an `on-view` becomes ready in every copy at once when the movement of the
`on-view` ends in one of its copies, or when one of its copies comes into view
({numref}`comes-into-view`) while a free container that the movement of the `on-view` writes to does
not match ({numref}`matching`) its value in state -1 ({numref}`start-states`). A view whose body
holds no `on-view` is ready when the page opens. A view stays ready once it is ready.
```

:::{admonition} Code differs
:class: note
The runtime makes a canvas ready only once no `on-view` of any of its copies is executed
(`lifecycle.ts:78`), so a canvas is not ready while the `on-view` of a second copy is executed,
although the `on-view` of the first copy has ended. Bead mtp-ydd4.7.102.
:::

This rule exists so that a page is ready only when the reader can use every view on it.

```{rule} page-ready
A page is ready once every view on it is ready ({numref}`canvas-ready`).
```

This rule exists so that the movement of an `on-view` starts from state -1, while the reader can see the canvas.

```{rule} on-view-trigger
The runtime triggers the `on-view` of a canvas in a copy of the canvas when that copy comes into view
({numref}`comes-into-view`), if the canvas is not ready yet ({numref}`canvas-ready`) and every free
container that the movement of the `on-view` writes to matches ({numref}`matching`) its value in
state -1. The runtime triggers that `on-view` at no other moment.
```

This rule exists so that the reader acts on a canvas only once it has reached state 0.

```{rule} before-ready
The runtime triggers none of the listeners in the table of {numref}`listener-triggers` in a canvas
until the canvas is ready, and the switch of each copy of the canvas ({numref}`quiet-and-live`) does
nothing when the reader acts on it until then.
```

This rule exists so that the reader can change what a canvas draws only once the canvas has reached state 0.

```{rule} controls-before-ready
A control does nothing when the reader acts on it while a canvas that has a copy on the page is not
ready, if the control writes to an attribute of a shape that is in the canvas
({numref}`shapes-in-a-canvas`) in some state ({numref}`start-states`), or to a container on which
such an attribute or an item of the body of the canvas depends ({numref}`dependencies`).
```

This rule exists so that a canvas can start a movement once, when the reader can first act on it.

```{rule} on-ready-trigger
The runtime triggers each `on-ready` of a canvas when the canvas becomes ready, once for the canvas
and not once for each copy.
```

So a movement group with `(rounds none)` that runs while the reader uses a canvas is written in its
`on-ready`, since it may not be written in its `on-view` ({numref}`on-view-movement`).

## Showing and hiding a shape

This rule exists so that the reader sees a shape move when it comes into a canvas or leaves it.

```{rule} show-and-hide
The runtime triggers each `on-show` of a ready canvas in every copy of the canvas when its source
comes into the canvas ({numref}`shapes-in-a-canvas`), and each `on-hide` when its source leaves the
canvas. It triggers neither in a canvas that is not ready. An `on-show` or an `on-hide` whose source
holds other shapes is triggered for each shape that the source holds at any depth, unless that
shape, or a shape that holds it and that the source holds, is the source of a listener of the same
kind. A copy goes on drawing a shape that has left the canvas until the movement of the `on-hide`
triggered for the shape ends in that copy.
```

So each copy of a canvas that is not ready draws exactly the shapes that are in the canvas.

So a canvas shows a shape at once when the shape comes into it, unless the shape has an `on-show`
in that canvas, and hides a shape at once when the shape leaves it, unless the shape has an
`on-hide` in that canvas. For example, a canvas whose body holds `(when show d)` draws `d` fully as
soon as `show` becomes true. An author who wants `d` to fade in and out writes an `on-show` and an
`on-hide` for `d` that move its `opacity` ({numref}`show-and-hide-movements`).

This rule exists so that the runtime triggers at most one `on-show` and at most one `on-hide` in a canvas for each shape that is the source of one.

```{rule} one-show-and-hide-per-shape
Two `on-show` listeners, or two `on-hide` listeners, with the same source in the body of one canvas
are a compile error.
```

This rule exists because a shape that a canvas does not draw is hidden, with `drawn` 0 and `opacity` 0, so the movement of an `on-show` and that of an `on-hide` must both write to these two attributes.

```{rule} show-and-hide-movements
An `on-show` or an `on-hide` is a compile error when its movement does not write to the `drawn` and
the `opacity` of its source and of every shape that the source holds at any depth, either directly
or through a shape that holds it.
```

This rule exists so that an `on-show` or an `on-hide` changes how the canvas draws its source and nothing else.

```{rule} show-and-hide-targets
An `on-show` or an `on-hide` is a compile error when its movement writes to a container other than an
attribute of its source or of a shape that the source holds at any depth.
```

This rule exists so that the runtime can move a shape on the screen during its `on-show` or its `on-hide` while the shape in the live model keeps every attribute ({numref}`runtime-adds-no-objects`).

```{rule} stand-ins
A copy of a canvas draws a stand-in in place of a shape while the movement of an `on-show` or an
`on-hide` triggered for the shape is executed in that copy, and that movement writes to the stand-in
in place of the shape. The pointer passes through a stand-in. The copy drops the stand-in when the
movement ends.
```

This rule exists so that a stand-in ends on the values of its shape, even when a writer writes to the shape while the movement is executed.

```{rule} stand-in-values
Each attribute of a stand-in holds the value of the same attribute of its shape, plus an offset when
the movement writes to that attribute. A movement made by `(movement …)` or `(move …)` turns its `from` and its `to` into offsets from the
value of the shape when the move starts, and writes only the offset. An attribute that holds a color,
and `drawn`, have no offset. A color of the stand-in is the color that the move writes, with the
color of the shape in place of a `from` or a `to` that the move does not have, and `drawn` holds the
value that the move writes. The stand-in of a shape that stops existing holds the last values of the
shape.
```

So a movement with no `to` ends on the value of the shape. For example, the stand-in of a text `name`
whose `y` is -4 moves from -6 to -4 during an `on-show` that writes to `name.y` from -6, and ends on
-3 when a writer writes -3 to `name.y` while the `on-show` is executed.

This rule exists so that a shape that comes into a canvas and leaves it again in quick succession turns back from where it is drawn, with no jump.

```{rule} show-and-hide-reversed
The runtime ends the movement of the `on-hide` triggered for a shape in a copy when the shape comes
into the canvas while that movement is executed, and starts the movement of the `on-show` for the
shape from the stand-in as the copy draws it at that moment. The runtime ends the movement of the
`on-show` in the same way when the shape leaves the canvas while that movement is executed, and
starts the movement of the `on-hide` from the stand-in.
```

This rule exists so that a state set by a play or a stepper looks the same however the reader reached it.

```{rule} states-drawn-at-once
The runtime triggers no `on-show` and no `on-hide` while a play or a stepper sets a state
({doc}`time`), and ends at once the movement of each `on-show` and `on-hide` that is executed at that
moment ({numref}`stand-ins`).
```

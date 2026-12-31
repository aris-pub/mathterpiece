# Lifecycle of a view

This page defines the quiet and live modes of a {term}`view`, the states of a canvas before the
reader acts on it, the moment when a canvas becomes ready, what a canvas draws while it starts or
stops drawing a shape, and the moments when the {term}`runtime` triggers the
{term}`listeners <listener>` `on-view`, `on-ready`, `on-live`, `on-quiet`, `on-show` and `on-hide`.
Each element that places a view on the page is a copy of the view ({numref}`component-elements`),
and each rule of this page applies to each copy on its own unless the rule states otherwise.

```{diagram} view-lifecycle
:file: diagrams/view-lifecycle.svg

The lifecycle of a view, from the moment when the page opens.
```

## The listeners on views

This rule exists to fix the arguments that `on-view`, `on-ready`, `on-live` and `on-quiet` share.

````{rule} view-listener-arguments
`(like view-listener)` stands for these arguments, which the signatures of `on-view`, `on-ready`,
`on-live` and `on-quiet` hold:

```mtp-sig
(view-listener
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) D)
  (doc:string '')
  CONDITIONS:bool*)
```

D is 1000 for `on-view`, 300 for `on-ready`, and 500 for `on-live` and `on-quiet`. `active` is
defined in {numref}`writer-active`, and `priority` in {numref}`priorities`. `CONDITIONS` are the
guards of the listener ({numref}`writer-guards`).
````

This rule exists to fix the arguments of each listener of this page, so that the compiler can check
every such listener in a source.

````{rule} view-listener-signatures
The listeners of this page have these signatures:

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

`MOVEMENT` is the movement that the runtime executes each time that the listener is triggered.
`SOURCE` is the source of the listener: the shape for which the runtime triggers the listener.
````

## Quiet and live

This rule exists so that a view can stay on the page as an image does until the reader chooses to
use it.

```{rule} quiet-and-live
Each copy of a view has a mode, quiet or live. A copy of a view whose body holds an `on-live` is
quiet when the runtime first draws it. Each copy of every other view is always live. A view is quiet
while every copy of it is quiet.
```

This rule exists so that the reader chooses when each copy of a view becomes live, and when it
becomes quiet again.

```{rule} mode-switch
The switch of a copy of a view whose body holds an `on-live` is a button that the runtime draws in
the top right corner of the copy. A press on the switch of a quiet copy makes the copy live, and
the runtime then triggers each `on-live` of the view once. A press on the switch of a live copy
makes the copy quiet, and the runtime then triggers each `on-quiet` of the view once. Nothing else
changes the mode of a copy, and the runtime triggers an `on-live` or an `on-quiet` at no other
moment.
```

So every container that no `on-quiet` of a view writes to keeps its value when a copy of the view
becomes quiet. The keys that press the switch are stated in {numref}`view-keys`.

This rule exists because a view whose body holds no `on-live` is always live, so the runtime would
never trigger an `on-quiet` in it.

```{rule} on-quiet-needs-on-live
An `on-quiet` in a view whose body holds no `on-live` is a compile error.
```

This rule exists so that the pointer has the same effect on a quiet copy of a view as on an image,
except on its switch.

```{rule} while-quiet
The runtime triggers none of the listeners in the table of {numref}`listener-triggers` in a quiet
copy of a view, and a tap in a quiet copy selects no shape ({numref}`drag-by-taps`). The reader can
neither pan nor zoom a quiet copy of a canvas.
```

So a reader who moves a finger over a quiet copy of a canvas scrolls the page.

This rule exists so that a canvas that becomes quiet shows the same part of the scene as when the
runtime first drew it.

```{rule} quiet-pan-and-zoom
A copy of a canvas that becomes quiet draws again the box that it drew before the reader first
panned or zoomed it.
```

## The shapes in a canvas

This rule exists to define which shapes are in a canvas, and the moments when each one comes into
the canvas and leaves it.

```{rule} shapes-in-a-canvas
A shape is in a canvas while the shape exists ({numref}`exists-when`) and an item of the body of the
canvas evaluates to the shape or to a value that holds it at any depth. A shape comes into a canvas
when it starts being in the canvas, and leaves the canvas when it stops being in it. A shape that is
in a canvas when the page opens does not come into the canvas at that moment.
```

So the shape `d` comes into a canvas whose body holds the item `(when show d)` when a bool `show`
becomes true, and leaves it when `show` becomes false again.

## From page load to ready

This rule exists so that the `on-view` of a canvas is one listener, with one movement.

```{rule} one-on-view
Two `on-view` listeners in the body of one canvas are a compile error.
```

So an illustrator who wants two movements to start when a canvas first comes into view writes one
`on-view` whose movement is an `(at-once …)` of the two.

This rule exists to name the values from which a canvas starts, before and after its `on-view`.

```{rule} start-states
A state holds one value for each free container of the live model. State -1 of a canvas is the
state when the page opens, and exists only when the body of the canvas holds an `on-view`. State 0
of a canvas is the state that the movement of its `on-view` reaches from state -1, or the state when
the page opens for a canvas whose body holds no `on-view`.
```

This rule exists so that every `on-view` ends.

```{rule} on-view-movement
An `on-view` is a compile error when the `duration` of its movement is `none`
({numref}`movement-duration`).
```

So `(on-view (in-order (rounds none) (move k (to 1) (duration 1)) (jump k 0)))` is a compile error.

This rule exists so that the compiler can work out state 0.

```{rule} on-view-reads-no-target
A movement made by `(movement …)` or `(move …)` that is the movement of an `on-view`, or that the
movement of an `on-view` holds at any depth after the expand step, is a compile error when its `to`
reads the target of that movement, one of the containers that the target stands for
({numref}`target-containers`), or a container that depends on one of them ({numref}`dependencies`).
```

So `(on-view (move k (to (+ k 1)) (duration 1)))` is a compile error.

This rule exists to define the first moment when the reader can see a copy of a view.

```{rule} comes-into-view
A copy of a view comes into view at the first moment when part of it is inside the viewport of the
browser and neither it nor an element that contains it has, in CSS, an `opacity` of 0, a
`visibility` of `hidden` or a `display` of `none`.
```

So a quiet copy comes into view as a live one does, and a copy inside an element whose opacity is 0
while the page loads comes into view only once that opacity is above 0.

This rule exists so that a canvas becomes ready, in every copy at once, as soon as one of its copies
has reached state 0.

```{rule} canvas-ready
A canvas whose body holds an `on-view` becomes ready, in every copy at once, at the first of these
moments:

- the movement of the `on-view` ends in one of its copies, or the runtime cancels the `on-view` in
  one of its copies ({numref}`cancelled-writers`)
- one of its copies comes into view ({numref}`comes-into-view`) while the `active` of the `on-view`
  is false, or while a free container that the movement of the `on-view` writes to does not match
  ({numref}`matching`) its value in state -1 ({numref}`start-states`).

Every other view is ready when the page opens. A view stays ready once it is ready.
```

This rule exists so that a page is ready only when the reader can use every view on it.

```{rule} page-ready
A page is ready while every view that has a copy on it is ready ({numref}`canvas-ready`).
```

This rule exists so that the movement of an `on-view` starts from state -1, while the reader can see
the canvas.

```{rule} on-view-trigger
The runtime triggers the `on-view` of a canvas when the first of its copies comes into view
({numref}`comes-into-view`) while the canvas is not ready ({numref}`canvas-ready`) and every free
container that the movement of the `on-view` writes to matches ({numref}`matching`) its value in
state -1. The runtime triggers the `on-view` once when several copies come into view at the same
moment. The runtime triggers that `on-view` at no other moment.
```

This rule exists so that the reader acts on a canvas only once it has reached state 0.

```{rule} before-ready
The runtime triggers none of the listeners in the table of {numref}`listener-triggers` in a canvas
that is not ready, and a tap in such a canvas selects no shape ({numref}`drag-by-taps`). A press on
the switch of a copy of such a canvas ({numref}`mode-switch`) changes nothing. The reader can
neither pan nor zoom a copy of such a canvas.
```

This rule exists so that the reader can change what a canvas draws only once the canvas has reached
state 0.

```{rule} controls-before-ready
A canvas shows a container when the container is an attribute of a shape that is in the canvas
({numref}`shapes-in-a-canvas`) in some state ({numref}`start-states`), or when such an attribute or
an item of the body of the canvas depends on the container ({numref}`dependencies`). The reader
cannot use a control that writes to a container shown by a canvas that has a copy on the page and
is not ready. An attribute of the frame of a group counts
as an attribute of each shape in the group.
```

So the reader cannot move a slider that writes to the `r` of a circle while the `on-view` of a
canvas that draws the circle is executed.

This rule exists so that a canvas can start a movement once, when the reader can first act on it.

```{rule} on-ready-trigger
The runtime triggers each `on-ready` of a canvas once, and not once for each copy: when the canvas
becomes ready, or, for a canvas that is ready when the page opens, when the runtime first draws a
copy of it.
```

So a movement group with `(rounds none)` that runs while the reader uses a canvas may be written in
the `on-ready` of the canvas, and may not be written in its `on-view` ({numref}`on-view-movement`).

## Showing and hiding a shape

This rule exists so that at most one `on-show` and at most one `on-hide` of a canvas apply to each
shape, also when a group is the source.

```{rule} show-and-hide-sources
The `on-show` of a shape in a canvas is the `on-show` in the body of the canvas whose source is the
shape. The `on-show` of a shape that is the source of none is the `on-show` whose source is the
nearest group that holds the shape and is the source of one. The `on-hide` of a shape in a canvas is
found in the same way.
```

So with a group `g` that holds the circles `a` and `e`, `(on-show g …)` is the `on-show` of `a` and
of `e`, and with `(on-show g …)` and `(on-show a …)` in one canvas, the second is the `on-show` of
`a` and the first is the `on-show` of `e`.

This rule exists so that the reader sees a shape move when it comes into a canvas or leaves it.

```{rule} show-and-hide
The runtime triggers the `on-show` of a shape ({numref}`show-and-hide-sources`), for that shape and
in every copy of the canvas, when the shape comes into the canvas ({numref}`shapes-in-a-canvas`),
and the `on-hide` of the shape when the shape leaves the canvas. The runtime triggers neither in a
canvas that is not ready ({numref}`canvas-ready`), and neither for a group.
```

So each copy of a canvas that is not ready draws exactly the shapes that are in the canvas. A canvas
starts drawing a shape at once when the shape comes into it, unless the shape has an `on-show` in
that canvas, and stops drawing a shape at once when the shape leaves it, unless the shape has an
`on-hide` there. For example, a canvas whose body holds `(when show d)` and no `on-show` draws `d`
as soon as `show` becomes true. An illustrator who wants `d` to fade in and out writes an `on-show`
and an `on-hide` whose source is `d`.

This rule exists so that no two listeners of one kind in a canvas have the same source.

```{rule} one-show-and-hide-per-shape
Two `on-show` listeners, or two `on-hide` listeners, with the same source in the body of one canvas
are a compile error.
```

This rule exists because a shape that a canvas does not draw is hidden, with `drawn` 0 and `opacity`
0, so the movement of an `on-show` and that of an `on-hide` must both write to these two attributes.

```{rule} show-and-hide-movements
An `on-show` or an `on-hide` is a compile error when its movement does not write to the attributes
`drawn` and `opacity` ({numref}`shape-attributes`) of its source and of every shape that the source
holds at any depth, either directly or through a shape that holds it.
```

This rule exists so that an `on-show` or an `on-hide` changes how the canvas draws its source and
nothing else.

```{rule} show-and-hide-targets
An `on-show` or an `on-hide` is a compile error when its movement writes to a container other than
an attribute of its source or of a shape that the source holds at any depth.
```

This rule exists so that the runtime can move a shape on the screen during its `on-show` or its
`on-hide` while the shape in the live model keeps every attribute
({numref}`runtime-adds-no-objects`).

```{rule} stand-ins
A copy of a canvas draws a stand-in in place of a shape while the movement of an `on-show` or an
`on-hide` triggered for the shape is executed in that copy, and that movement writes to the stand-in
in place of the shape. A stand-in is never the shape hit ({numref}`shape-hit`). The copy drops the
stand-in when the movement ends.
```

So a copy goes on drawing a shape that has left the canvas, as its stand-in, until the movement of
the `on-hide` of the shape ends in that copy.

This rule exists so that a stand-in ends on the values of its shape, even when a writer writes to
the shape while the movement is executed.

```{rule} stand-in-values
Each attribute of a stand-in holds the value of the same attribute of its shape, plus an offset when
the movement writes to that attribute. The runtime turns the `from` and the `to` of a movement made
by `(movement …)` or `(move …)` into offsets from the value that the shape holds when the movement
starts, and the movement writes only the offset. An attribute that holds a color, and `drawn`, have
no offset. A color of the stand-in is the color that the movement writes, with the color of the
shape in place of a `from` or a `to` that the movement does not have, and `drawn` holds the value
that the movement writes. An attribute that depends ({numref}`dependencies`) on an attribute that the
movement writes to has, in every stand-in of that `on-show` or `on-hide`, the value that it would have
if the shapes held what the stand-ins hold, and so has the place of a stand-in in a row or a column.
The movement changes nothing of a shape that has no stand-in of that `on-show` or `on-hide`. Whether a
shape exists follows the live model alone. The stand-in of a shape that stops existing holds the last
values of the shape. The `drawn` and the `opacity` of a stand-in of an `on-show` are 0 until the
movement writes them. When the movement moves a group or a shape declared with a motif, by its frame
({numref}`frames`) or by its `x` or its `y`, its clip and each clip inside it ({numref}`clips`) move with
each stand-in: a clip cuts off a stand-in where the clip is when the group is moved as it is for that
stand-in. A clip cuts off a member that has no stand-in where the clip is in the scene.
```

So a movement whose `to` is the attribute that it writes ends on the value of the shape. For example,
with `(move name.y (from -6) (to name.y) (duration 1))` in the `on-show` of a text `name` whose `y`
is -4, the stand-in moves from -6 to -4, and ends on -3 when a writer writes -3 to `name.y` while the
`on-show` is executed.

So an `on-show` may move a parameter of a motif. With `(motif dot (((real (>= 0)) size 1)) (circle c
(r size)))` and `(dot d (size 2))`, the movement `(move d.size (from 6) (to 2) (duration 1))` in the
`on-show` of `d` draws `d.c` with a radius that goes from 6 to 2, while `d.size` and `d.c.r` are 2 in
the live model. A circle in the body of `dot` with `(exists-when e (> size 3))` is never drawn there,
since `size` is 2 in the live model.

So when the `on-show` of a group `g` with a clip slides `g` in, the clip slides in with the members. When
a member of `g` comes into the canvas a moment after the others, its `on-show` starts later, and the
clip cuts off that member and the others at two places until both movements have ended.

This rule exists so that a shape that comes into a canvas and leaves it again in quick succession
turns back from where it is drawn, with no jump.

```{rule} show-and-hide-reversed
The runtime ends the movement of an `on-hide` triggered for a shape in a copy when the shape comes
into the canvas while that movement is executed, and ends the movement of an `on-show` when the
shape leaves the canvas while that movement is executed. The movement of the `on-show` or the
`on-hide` that the runtime triggers for the shape at that moment ({numref}`show-and-hide`) starts
from the stand-in as the copy draws it at that moment. A `from` of that movement is a jump
({numref}`sugar-rewrites`), so a stand-in whose movement has a `from` jumps to it.
```

This rule exists so that a state set by a play or a stepper looks the same however the reader
reached it.

```{rule} states-drawn-at-once
The runtime triggers no `on-show` and no `on-hide` while a play or a stepper sets a state
({numref}`step-states`), and ends at once the movement of each `on-show` and `on-hide` that is
executed at that moment ({numref}`stand-ins`).
```

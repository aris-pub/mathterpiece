# Reactivity

This page defines the following, in this order:

- when a {term}`writer` may write, and how its {term}`guards <guard>` and the
  {term}`conditions <condition>` of the {term}`container` change the value that it writes
- the {term}`listeners <listener>` that the {term}`reader` triggers with the pointer, on a shape or
  on a term of a formula
- which bound containers the {term}`runtime` computes again after a write

The {term}`controls <control>` are defined in {doc}`controls`, the listeners that react to a view in
{doc}`lifecycle`, and what happens when two writers write to the same container in
{doc}`concurrency`.

## What limits a writer and its writes

This rule exists so that the illustrator can turn a writer on and off with a bool.

```{rule} writer-active
The runtime triggers a writer only when the argument `active` of the writer is true at the moment
of the event that would trigger it, and the reader cannot use a control whose `active` is false. The
runtime goes on executing a {term}`movement` that a writer has started when the `active` of the
writer becomes false. An `on-drag` that a press has triggered also goes on until the release when
its `active` becomes false.
```

So with `(bool on true)`, a press of `(button b (move k (to 1) (duration 2)) (active on))` moves `k`
for 2 seconds, even when a toggle writes `false` to `on` during those 2 seconds. A press of `b`
while `on` is false does nothing.

This rule exists so that a container always holds a value that meets the conditions of its type,
whatever a writer writes.

```{rule} writes-to-conditions
The runtime brings each value that is written to a container into the conditions of the declared
type of the container ({numref}`constraints`), for a number c and an int n:

- `(>= c)`: a number below c becomes c.
- `(<= c)`: a number above c becomes c.
- `(> c)` and `(< c)`: a number that breaks the condition is not written.
- `(one-of …)`: a value outside it is not written.
- `(length n)`: a list whose length is not n is not written.
- A modular type: a number wraps by {numref}`modular-types`.

The runtime first clamps each number in the written value to the {term}`number limit`
({numref}`number-limit`), then rounds a number written to an `int` ({numref}`rounding`), and then
applies the list above. A container keeps its value when a value is not written to it.
```

So `p`, declared `(real p 0.5 (>= 0) (<= 1))`, holds exactly 1 after a slider writes 1.4 to it, and
an int declared with `(<= 3)` holds 3 after a writer writes 3.4 to it. The values that a writer may
write are defined in {numref}`written-values`.

This rule exists so that a writer can keep its writes within limits that hold for that writer
alone.

```{rule} guard-limits
A guard `(OP A B)` of a writer ({numref}`writer-guards`) limits each number that the writer or one
of its movements writes to the container A, and the runtime evaluates B at the moment of the write.
A number below B becomes B when OP is `>` or `>=`, and a number above B becomes B when OP is `<` or
`<=`.
```

So `(on-drag c c.pos (<= c.x 5))` keeps `c.x` at 5 when the reader drags `c` past an `x` of 5, since
a write to `c.pos` is a write to `c.x` and to `c.y` ({numref}`target-containers`), and a slider with
no guard may still write 8 to `c.x`.

## The listeners that the pointer triggers

This rule exists to fix the arguments that every listener triggered by the pointer shares.

````{rule} listener-arguments
`(like listener)` stands for these arguments, which the signature of every listener that the reader
triggers with the pointer holds:

```mtp-sig
(listener
  (as:NAME none)
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) D)
  (doc:string '')
  CONDITIONS:bool*)
```

D is 700 for `on-drag` and `on-pointermove`, and 500 for every other of these listeners.
`CONDITIONS` are the guards of the listener ({numref}`writer-guards`).
````

This rule exists to fix the arguments of each listener that the reader triggers with the pointer,
so that the compiler can check each listener against them.

````{rule} listener-signatures
The listeners that the reader triggers with the pointer have these signatures:

```mtp-sig
(on-drag SOURCE:shape MOVEMENT:instant (like listener)
  (tap-to-move:bool true))

(on-pointermove SOURCE:shape? MOVEMENT:instant (like listener)
  (stop-propagation:bool false))

(on-click SOURCE:shape|term? MOVEMENT:movement (like listener)
  (stop-propagation:bool false))

(on-release SOURCE:shape MOVEMENT:movement (like listener)
  (stop-propagation:bool false))

(on-dragstart SOURCE:shape MOVEMENT:movement (like listener)
  (stop-propagation:bool false))

(on-dragend SOURCE:shape MOVEMENT:movement (like listener)
  (stop-propagation:bool false))

(on-enter SOURCE:shape|term MOVEMENT:movement (like listener))

(on-leave SOURCE:shape|term MOVEMENT:movement (like listener))
```

`SOURCE` is the shape or the term on which the reader acts, and must be known when compiling
({numref}`known-when-compiling`). The runtime executes `MOVEMENT` each time that the listener is
triggered, and executes the `MOVEMENT` of an `on-drag` at each motion of the pointer from the press
that triggers the `on-drag` to the release. An `on-pointermove` or an `on-click` without a source is
triggered by the pointer anywhere on the canvas whose body holds it ({numref}`listener-triggers`).
Two listeners of the same kind with the same `SOURCE` in the body of one view are a
{term}`compile error`, and so are two of the same kind without a source.
````

So `(on-drag c (as p) (move c.pos (to p) (duration 1)))` is a compile error, since the movement of
an `on-drag` is an `instant`, a movement whose duration is 0 ({numref}`interfaces`).
`(on-click g[n] …)` is a compile error for a group `g` and a free `n`, and is not one for a const
`n`. `(on-click (move k (to (+ k 1))))` adds 1 to `k` at each click on the canvas, on a shape or beside
all of them.

This rule exists so that the movement of a listener can read the position of the pointer.

```{rule} pointer-binding
`(as N)` in a listener of {numref}`listener-signatures` makes `N` a {term}`binding` in the movement
of the listener. The value of `N` is the position of the pointer when the movement starts, as a
point in the coordinates in which the listener writes the position of the source
({numref}`point-writes`): the runtime draws the source under the pointer when the listener writes
that point to its position. The point for a group is in the coordinates of its `shift`
({numref}`drag-group-shift`). The point for a listener without a
source is in the coordinates of the scene ({numref}`coordinates`). No other expression reads the
position of the pointer. An `(as N)` in an `on-click`, an `on-enter` or an `on-leave` whose source
is a term is a {term}`compile error`. In an `on-drag`, the value of `N` is instead the position of the
source at the press plus the motion of the pointer since, in the same coordinates. A listener on a group in a frame with a
scale of 0 does nothing, since the point cannot be worked out.
```

So when a reader presses a disk near its edge and drags it, with `(on-drag c c.pos)`, the center of
the disk does not jump to the pointer: the offset between the two stays the same during the whole
drag. `(on-drag p (as ptr) (move a (to ptr.x) (duration 0)))` writes the x of the position that `p`
would have to `a` at each motion of the pointer, and
`(on-click board (as pointer) (move marker.pos (to pointer) (duration 0.3)))` moves a marker to the
point where the reader clicked, also when `board` and `marker` are in different groups.

This rule exists to define the shape on which an event of the pointer happens.

```{rule} shape-hit
The shape hit is the shape under the pointer that the view draws over every other shape under the
pointer ({numref}`members`). An event of the pointer happens on the shape hit, on each group that
holds it and on each shape declared with a motif that holds it. When a finger, or a
pen that does not hover, presses where no shape has a listener for the press, the shape hit is the nearest
shape that has one, up to 22 CSS pixels away.
```

So a press on a point where a circle `c` is drawn over a rect `q` happens on `c`, and on the group
`g` when `c` is a member of `g`. It does not happen on `q`.

This rule exists so that one press drags exactly one shape.

```{rule} dragged-shape
A press of a finger, the tip of a pen or the main button of the mouse drags at most one shape: the
first that is the source of an `on-drag` whose `active` is true ({numref}`writer-active`), among the
shapes on which the press happens ({numref}`shape-hit`), from the shape hit out. The press triggers
only the first written of those `on-drag` listeners on that shape. A press of another button drags
no shape.
```

So a press on a circle `c` in a group `g` drags `g` when `g` is the source of an `on-drag` and `c`
is the source of none, and drags `c` and not `g` when each is the source of one.

This rule exists so that each listener is triggered by the same action of the reader as the event
of the DOM that has its name.

```{rule} listener-triggers
The runtime triggers each listener at the event of its row.

| Listener | The event that triggers it |
|---|---|
| `on-drag` | a press that drags its source ({numref}`dragged-shape`) |
| `on-dragstart` | the first motion of the pointer after a press that drags its source, before the movement of the `on-drag` is executed for that motion |
| `on-dragend` | the release that ends a drag of its source in which the pointer moved |
| `on-release` | a release of a finger, the tip of a pen or the main button of the mouse over its source |
| `on-click` | a release after a press of a finger, the tip of a pen or the main button of the mouse, on the innermost shape or term that holds both the one pressed and the one released, or anywhere on the canvas for one without a source, when both the press and the release are on the canvas |
| `on-enter` | the pointer coming onto its source, or onto a shape that it holds, from off all of them |
| `on-leave` | the pointer going off its source and off every shape that it holds |
| `on-pointermove` | each motion of the pointer over its source, or anywhere over the canvas for one without a source, and the press of a finger there, which has no motion before it |
```

This rule exists so that the listeners that one action of the reader triggers are triggered in the
order of the events of the DOM that have their names.

```{rule} listener-order
A release triggers the `on-release` listeners first, then the `on-dragend` listeners, then the
`on-click` listeners ({numref}`listener-triggers`). One motion of the pointer triggers the
`on-leave` listeners first, from the innermost shape out, then the `on-enter` listeners, from the
outermost shape in.
```

This rule exists so that one event triggers the listeners on a shape before those on the
collections that hold it, as an event of the DOM bubbles.

```{rule} event-propagation
An event that triggers `on-click`, `on-release`, `on-dragstart`, `on-dragend` or `on-pointermove`
listeners triggers the listeners of that kind on the shape or the term on which the event happens
({numref}`listener-triggers`) first, then those on each collection or term that holds it, from the
nearest out. The event triggers an `on-pointermove` or an `on-click` without a source after those on
shapes.
```

So a click on a circle `c` in a group `g` triggers both `(on-click c …)` and `(on-click g …)`, the
one on `c` first, and then the `on-click` without a source of the canvas, when it has one.

This rule exists so that a listener can keep an event from the collections that hold its source, as
`stopPropagation` does in the DOM.

```{rule} stop-propagation
An event that triggers a listener whose argument `stop-propagation`
({numref}`listener-signatures`) is true at the moment of the event triggers no listener on the
collections or the terms that hold the source of that listener ({numref}`event-propagation`), and no
`on-pointermove` or `on-click` without a source.
```

So a click on a circle `c` in a group `g` triggers only `(on-click c … (stop-propagation true))`,
and not `(on-click g …)`. It still triggers every other `on-click` whose source is `c`.

This rule exists because a finger is never quite still, so the runtime tells a tap from a drag by a
distance.

```{rule} touch-events
A tap is a press and a release of a finger that has moved less than 8 CSS pixels between them. The
runtime starts a drag by a finger only once the finger has moved 8 CSS pixels from its press.
```

This rule exists so that a reader who uses a finger, which cannot hover, can trigger `on-enter` and
`on-leave` listeners.

```{rule} touch-enter-leave
A press of a finger on a shape triggers the `on-enter` listeners that the pointer coming onto the
shape would trigger ({numref}`listener-triggers`). The next press of a finger elsewhere on the page
triggers the `on-leave` listeners of the same shapes.
```

This rule exists so that a reader who cannot drag can make a drag with two taps, to meet
success criterion 2.5.7 of WCAG 2.2.

```{rule} drag-by-taps
A tap ({numref}`touch-events`) on a shape that a press would drag ({numref}`dragged-shape`) selects
the shape, and the runtime draws a ring around it. A tap selects nothing when the argument
`tap-to-move` ({numref}`listener-signatures`) of the `on-drag` that the press would trigger is false
at the moment of the tap. The next tap on the same canvas after a selection drags the shape
as a drag from the point of the first tap to the point of the second would: the runtime triggers its
`on-dragstart`, executes the movement of its `on-drag` once, triggers its `on-dragend`, and ends the
selection. A tap on the selected shape, a press of a finger off the canvas, and a press that is not
a tap end the selection with no drag. The tap that drags the shape triggers every other listener
that a tap at that point triggers, and selects nothing.
```

So with `(on-drag c c.pos (tap-to-move false))`, a tap on `c` triggers only its other listeners. A
figure that turns this off should give another way to move the shape, for a reader who cannot drag.

## What the runtime computes again

This rule exists so that the runtime can find, for each write, the bound containers that the write
can change.

```{rule} dependencies
A bound container depends on each container that its expression can read, directly or through each
function that it calls. A read that chooses its container by a value known only while drawing can
read each container that it can choose. A bound container that reads a position also depends on the
attributes of each frame that applies to that position ({numref}`frames`). A bound container A also
depends on a container C when A depends on a container B and B depends on C.
```

So `c.r` depends on `d` and on `k`, for `(real k 1)`, `(real d (* 2 k))` and `(circle c (r d))`,
and no bound container depends on `c.r`. A bound container that reads `g[side].pos`, with a free
variable `side`, depends on `side` and on the `pos` of each member of `g` that `side` can choose.

This rule exists so that the runtime computes again, after a write, only the bound containers that
the write can change.

```{rule} stale-containers
A bound container is stale from the moment when the runtime builds the {term}`live model`, or when
a write changes a container on which it depends ({numref}`dependencies`), until the runtime next
computes it. A write changes a container exactly when the value that it writes, after
{numref}`writes-to-conditions`, is not equal to the value that the container holds
({numref}`equality-by-content`).
```

This rule exists to fix the moments when the runtime computes a bound container.

```{rule} recompute-on-read
The runtime computes a bound container at each read of it while it is stale, and at no other time.
A read of a bound container that is not stale results in the value that the runtime last computed
for it.
```

So the runtime computes, after a write, each bound container that depends on the written container
and that is read, once, and no other bound container. Each of them then holds the value of its
expression at that moment ({numref}`evaluation-is-pure`).

This rule exists so that every component on the page draws the values that the live model holds.

```{rule} components-draw-again
Each {term}`component` that reads a container that a write changes, or a bound container that the
write makes stale ({numref}`stale-containers`), draws again with the values that the live model
holds, after the write and before the browser draws its next frame.
```

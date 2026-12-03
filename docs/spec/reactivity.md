# Reactivity

This page defines three things, in this order:

- when a {term}`writer` may write, and how its guards and the conditions of the container change the
  value that it writes
- the {term}`listeners <listener>` that the reader triggers with the pointer, on a shape or on a term
  of a formula
- which bound containers the runtime computes again after a write

The controls are defined in {doc}`controls`, the listeners that react to a view in {doc}`lifecycle`,
and what happens when two writers write to the same container in {doc}`concurrency`.

## What limits a writer and its writes

This rule exists so that the illustrator can turn a writer on and off with a bool, and the movements that the writer has started are not cut short.

```{rule} writer-active
The runtime triggers a writer only when its `active` is true at the moment of the event that would
trigger it, and the reader cannot use a control whose `active` is false. A movement that a writer
has started goes on being executed when the `active` of the writer becomes false.
```

This rule exists so that a container always holds a value that meets the conditions of its type, whatever a writer writes.

```{rule} writes-to-conditions
Each write to a {term}`container` brings the written value into the conditions of the declared type
of the container ({numref}`constraints`), for a number c and an int n:

- `(>= c)`: a number below c becomes c.
- `(<= c)`: a number above c becomes c.
- `(> c)` and `(< c)`: a number that breaks the condition is not written.
- `(one-of …)`: a value outside it is not written.
- `(length n)`: a list whose length is not n is not written.
- A modular type: a number wraps by {numref}`modular-types`.

A number written to an `int` is rounded by {numref}`rounding`, and each number in a written value is
clamped to the {term}`number limit` ({numref}`number-limit`). A value that is not written leaves the
container as it was.
```

So `p`, declared `(real p 0.5 (>= 0) (<= 1))`, holds exactly 1 after a slider writes 1.4 to it. The
values that a writer may write are defined in {numref}`written-values`.

This rule exists so that a writer can keep its writes within limits that hold for that writer alone, while other writers may write past them.

```{rule} guard-limits
The runtime brings each number that a writer or one of its movements writes to a container A into
each guard `(OP A B)` of the writer ({numref}`writer-guards`), with the limit B evaluated at the
moment of the write. A number below B becomes B when OP is `>` or `>=`, and a number above B becomes
B when OP is `<` or `<=`. The runtime then brings the result into the conditions of A
({numref}`writes-to-conditions`).
```

So `(on-drag c c.pos (<= c.x 5))` keeps `c.x` at 5 when the reader drags `c` past an `x` of 5, since
a write to `c.pos` is a write to `c.x` and to `c.y` ({numref}`target-containers`), and a slider with
no guard may still write 8 to `c.x`.

:::{admonition} Code differs
:class: note
A guard limits only a number that is written to exactly the container that it names
(`player.ts:327`, `clamped`), so `(<= c.x 5)` does not limit a movement that writes a point to
`c.pos`. Bead mtp-ydd4.7.101.
:::

## The listeners on shapes and terms

This rule exists to fix the arguments that every listener on a shape or a term shares.

````{rule} listener-arguments
Every listener on a shape or a term takes these arguments, which the signatures of these listeners
write as `(like listener)`. D is 700 for `on-drag` and `on-pointermove`, and 500 for every other such
listener. `CONDITIONS` are the guards of the listener ({numref}`writer-guards`):

```mtp-sig
(listener
  (as:NAME none)
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) D)
  (doc:string '')
  CONDITIONS:bool*)
```
````

This rule exists to fix the arguments of each listener that the reader triggers with the pointer, so that the compiler can check each listener against them.

````{rule} listener-signatures
```mtp-sig
(on-drag SOURCE:shape|term MOVEMENT:instant (like listener))

(on-pointermove SOURCE:shape? MOVEMENT:instant (like listener)
  (stop-propagation:bool false))

(on-click SOURCE:shape|term MOVEMENT:movement (like listener)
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

`SOURCE` is the shape or the term on which the reader acts, and is known when compiling. `MOVEMENT` is
the movement that the runtime executes: for an `on-drag`, at each motion of the pointer from the press
that triggers the listener to the release, and for every other listener, each time that it is triggered.
````

So `(on-drag c (as p) (move c.pos (to p) (duration 1)))` is a compile error, since the movement of
an `on-drag` is an `instant`, a movement whose duration is 0 ({numref}`interfaces`). With a group `g`
and a free `n`, `(on-click g[n] …)` is a compile error, and with a const `n` it is not.

This rule exists so that a listener can read where the pointer is, measured as the position of the shape that it drags is.

```{rule} pointer-binding
`(as N)` in a listener of {numref}`listener-signatures` makes `N` a {term}`binding` in the movement of
the listener. The value of `N` is the position of the pointer when the movement starts: a point
measured as the position of the source is, so that the source, with that point as its position, is
drawn under the pointer. For a group, the point is measured as the positions of its members are. For
an `on-pointermove` without a source, it is in the frame of the scene. No other expression reads the
position of the pointer. An `(as N)` in an `on-click`, an `on-enter` or an `on-leave` whose source is a term is a compile error.
```

So `(on-drag p (as ptr) (move a (to ptr.x) (duration 0)))` writes the x of the pointer to `a` at each
motion of the pointer, and `(on-click board (as pointer) (move marker.pos (to pointer) (duration 0.3)))`
moves a marker to the point where the reader clicked, when `board` and `marker` are in one collection
and have no frame of their own.

:::{admonition} Code differs
:class: note
- An `on-drag` in the compiler holds exactly one `(move …)`, written without a duration, and the
  compiler has no interface `instant`. Beads mtp-rk1i and mtp-idcs.
- The compiler takes the movement of a listener as `(animation …)`, a `(move …)` or a use of a
  choreo, anywhere among its arguments, and a listener with no movement compiles
  (`compiler.py:4006`, `animated`). The compiler writes only the target of the movement of an
  `on-pointermove`, so the runtime writes the position of the pointer, whatever the `to` is
  (`_Lowerer.writer` in mathterpiece/middle/lower.py, `Pointer.write` in web/src/pointer.ts). In an
  `on-drag`, the value of the name is the position of the shape at the press plus the motion of the
  pointer since (`moveTo` in web/src/drag.ts). Bead mtp-ydd4.7.100.
:::

This rule exists so that each event of the pointer happens on the shape that the reader sees under the pointer, and on the collections that hold that shape.

```{rule} shape-hit
An event of the pointer happens on the shape hit, which is the topmost shape under the pointer that
the view draws, and on each collection that holds the shape hit.
```

This rule exists so that one press drags exactly one shape.

```{rule} dragged-shape
A press drags at most one shape: the first shape that is the source of an `on-drag` whose `active`
is true, from the shape hit ({numref}`shape-hit`) up through the collections that hold it. The press
triggers only the first written of those `on-drag` listeners on that shape.
```

This rule exists so that each listener is triggered by the same action of the reader as the event of the DOM that has its name, as authors of web pages expect.

```{rule} listener-triggers
The runtime triggers each listener at the event in the table below. The events follow the pointer
events of the DOM in their names, their order, and the shape or the term on which they happen. A
release triggers the `on-release` listeners first, then the `on-dragend` listeners, then the
`on-click` listeners. One motion of the pointer triggers the `on-leave` listeners first, from the
innermost shape out, then the `on-enter` listeners, from the outermost shape in.

| Listener | The event that triggers it |
|---|---|
| `on-drag` | a press that drags its source ({numref}`dragged-shape`) |
| `on-dragstart` | the first motion of the pointer after a press that drags its source, before the movement of the `on-drag` is executed for that motion |
| `on-dragend` | the release that ends a drag of its source in which the pointer moved |
| `on-release` | a release of the pointer over its source |
| `on-click` | a release after a press, on the innermost shape or term that holds both the one pressed and the one released |
| `on-enter` | the pointer coming onto its source, or onto a shape that it holds, from off all of them |
| `on-leave` | the pointer going off its source and off every shape that it holds |
| `on-pointermove` | each motion of the pointer over its source, or anywhere over the canvas for one without a source |
```

This rule exists so that one event triggers the listeners on a shape before those on the collections that hold it, and so that a listener can keep the event from those collections, as in the DOM.

```{rule} event-propagation
An event that triggers `on-click`, `on-release`, `on-dragstart`, `on-dragend` or `on-pointermove`
listeners triggers the listeners of that kind on the shape on which the event happens
({numref}`listener-triggers`) first, then those on each collection that holds it, in order up to the
scene. The event triggers no listener on the collections that hold the source of a triggered
listener whose `stop-propagation` is true. An `on-pointermove` without a source is triggered after
those on shapes, and only when no listener triggered on a source other than the scene has a
`stop-propagation` that is true.
```

So a click on a circle `c` in a group `g` triggers both `(on-click c …)` and `(on-click g …)`, the
one on `c` first, and triggers only the one on `c` when that one has `(stop-propagation true)`.

This rule exists because a finger has no hover and is never quite still, so the runtime tells a tap from a drag by a distance.

```{rule} touch-events
A tap is a press and a release of a finger that has moved less than 8 CSS pixels between them. The
runtime starts a drag by a finger only once the finger has moved 8 CSS pixels from its press. A press
of a finger on a shape triggers the `on-enter` listeners that the pointer coming onto the shape would
trigger. The next press of a finger elsewhere on the page triggers the `on-leave` listeners of the
same shapes.
```

This rule exists so that a reader who cannot drag can make every drag with two taps, to meet success criterion 2.5.7 of WCAG 2.2.

```{rule} drag-by-taps
A tap on a shape that a press would drag ({numref}`dragged-shape`) selects the shape, and the runtime
draws a ring around it. The next tap on the same canvas drags the shape as a drag from the point of
the first tap to the point of the second would: the runtime triggers its `on-dragstart`, executes the
movement of its `on-drag` once, triggers its `on-dragend`, and ends the selection. A tap on the
selected shape, a press of a finger off the canvas, and a press that is not a tap end the selection
with no drag. The tap that drags the shape triggers every other listener that a tap at that point
triggers, and selects nothing.
```

## What the runtime computes again

This rule exists so that the runtime can find, for each write, the bound containers that the write can change.

```{rule} dependencies
A bound container depends on each container that its expression may read, directly or through each
function that it calls. A read that chooses its container by a value known only while drawing may
read each container that it can choose. A bound container that reads a position also depends on the
attributes of each frame that applies to that position ({numref}`frames`). A bound container A also
depends on a container C when A depends on a container B and B depends on C.
```

So `c.r` depends on `d` and on `k`, for `(real k 1)`, `(real d (* 2 k))` and `(circle c (r d))`, and
no bound container depends on `c.r`. A bound container that reads `g[side].pos`, with a free variable
`side`, depends on `side` and on the `pos` of each member of `g` that `side` can choose.

This rule exists so that the runtime computes again, after a write, only the bound containers that the write can change.

```{rule} stale-containers
A bound container is stale from the moment when the runtime builds the live model, or when a write
changes a container on which it depends ({numref}`dependencies`), until the runtime next computes
it. A write changes a container exactly when the value that it writes, after
{numref}`writes-to-conditions`, is not equal to the value that the container holds
({numref}`equality-by-content`).
```

This rule exists so that the runtime computes each bound container at most once after each write, and only when its value is needed.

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
Each component that reads a container that a write changes, or a bound container that the write
makes stale ({numref}`stale-containers`), draws again with the values that the live model holds,
after the write and before the browser draws its next frame.
```

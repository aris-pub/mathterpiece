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
The runtime triggers a writer only when its `active` is true at the moment of the event that would
trigger it, and the reader cannot use a control whose `active` is false. A {term}`movement` that a
writer has started goes on being executed when the `active` of the writer becomes false. An
`on-drag` that a press has triggered goes on until the release in the same way.
```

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
applies the list above. A value that is not written leaves the container as it was.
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
`<=`. The runtime then brings the result into the conditions of A
({numref}`writes-to-conditions`).
```

So `(on-drag c c.pos (<= c.x 5))` keeps `c.x` at 5 when the reader drags `c` past an `x` of 5, since
a write to `c.pos` is a write to `c.x` and to `c.y` ({numref}`target-containers`), and a slider with
no guard may still write 8 to `c.x`.

:::{admonition} Code differs
:class: note
A guard limits only a number that is written to exactly the container that it names
(web/src/player.ts:404, `clamped`), so `(<= c.x 5)` does not limit a movement that writes a point
to `c.pos`. Bead mtp-ydd4.7.101.
:::

## The listeners that the pointer triggers

This rule exists to fix the arguments that every listener triggered by the pointer shares.

````{rule} listener-arguments
Every listener that the reader triggers with the pointer takes these arguments, which the
signatures of these listeners write as `(like listener)`:

```mtp-sig
(listener
  (as:NAME none)
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) D)
  (doc:string '')
  CONDITIONS:bool*)
```

D is 700 for `on-drag` and `on-pointermove`, and 500 for every other such listener. `CONDITIONS` are
the guards of the listener ({numref}`writer-guards`).
````

This rule exists to fix the arguments of each listener that the reader triggers with the pointer,
so that the compiler can check each listener against them.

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

`SOURCE` is the shape or the term on which the reader acts, and must be known when compiling
({numref}`known-when-compiling`). `MOVEMENT` is the movement that the runtime executes: for an
`on-drag`, at each motion of the pointer from the press that triggers the listener to the release,
and for every other listener, each time that it is triggered.
````

So `(on-drag c (as p) (move c.pos (to p) (duration 1)))` is a compile error, since the movement of
an `on-drag` is an `instant`, a movement whose duration is 0 ({numref}`interfaces`). With a group
`g` and a free `n`, `(on-click g[n] …)` is a compile error, and with a const `n` it is not.

:::{admonition} Code differs
:class: note
The compiler takes the movement of a listener anywhere among its arguments, so
`(on-click c (stop-propagation true) (move k (to 1)))` compiles (`_Prover.listener_movement` in
mathterpiece/middle/prove.py). Bead mtp-ydd4.7.100.
:::

This rule exists so that the movement of a listener can read the position of the pointer.

```{rule} pointer-binding
`(as N)` in a listener of {numref}`listener-signatures` makes `N` a {term}`binding` in the movement
of the listener. The value of `N` is the position of the pointer when the movement starts, as a
point in the coordinates in which the position of the source is measured: the source, with that
point as its position, is drawn under the pointer. The point for a group is in the coordinates in
which the positions of its members are measured. The point for an `on-pointermove` without a source
is in the coordinates of the scene ({numref}`coordinates`). No other expression reads the position
of the pointer. An `(as N)` in an `on-click`, an `on-enter` or an `on-leave` whose source is a term
is a {term}`compile error`.
```

So `(on-drag p (as ptr) (move a (to ptr.x) (duration 0)))` writes the x of the pointer to `a` at
each motion of the pointer, and
`(on-click board (as pointer) (move marker.pos (to pointer) (duration 0.3)))` moves a marker to the
point where the reader clicked, when `board` and `marker` are in one {term}`collection` and have no
frame of their own.

:::{admonition} Code differs
:class: note
The value of the name of an `(as N)` in an `on-drag` is the position of the shape at the press plus
the motion of the pointer since (`pointer` in web/src/drag.ts:207). Bead mtp-ydd4.7.100.
:::

This rule exists to define the shape on which an event of the pointer happens.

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

This rule exists so that each listener is triggered by the same action of the reader as the event
of the DOM that has its name.

```{rule} listener-triggers
The runtime triggers each listener at the event of its row. The events are the same as the pointer
events of the DOM in their names and in the shape or the term on which they happen.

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
nearest out. The event triggers an `on-pointermove` without a source after those on shapes.
```

So a click on a circle `c` in a group `g` triggers both `(on-click c …)` and `(on-click g …)`, the
one on `c` first.

This rule exists so that a listener can keep an event from the collections that hold its source, as
`stopPropagation` does in the DOM.

```{rule} stop-propagation
An event triggers no listener on the collections or the terms that hold the source of a listener
that it has triggered ({numref}`event-propagation`), and no `on-pointermove` without a source, when
the `stop-propagation` of that listener is true at the moment of the event.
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

This rule exists so that a reader who cannot drag can make every drag with two taps, to meet
success criterion 2.5.7 of WCAG 2.2.

```{rule} drag-by-taps
A tap ({numref}`touch-events`) on a shape that a press would drag ({numref}`dragged-shape`) selects
the shape, and the runtime draws a ring around it. The next tap on the same canvas drags the shape
as a drag from the point of the first tap to the point of the second would: the runtime triggers its
`on-dragstart`, executes the movement of its `on-drag` once, triggers its `on-dragend`, and ends the
selection. A tap on the selected shape, a press of a finger off the canvas, and a press that is not
a tap end the selection with no drag. The tap that drags the shape triggers every other listener
that a tap at that point triggers, and selects nothing.
```

## What the runtime computes again

This rule exists so that the runtime can find, for each write, the bound containers that the write
can change.

```{rule} dependencies
A bound container depends on each container that its expression may read, directly or through each
function that it calls. A read that chooses its container by a value known only while drawing may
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

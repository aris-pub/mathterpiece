(concurrency)=
# Concurrency model

Several {term}`writers <writer>` may write to one {term}`container` at the same time, for example a
play that moves a shape while the reader drags that shape. This page defines when each writer emits
writes, which containers each target stands for, and which writes the runtime accepts when two
writers write to one container. The runtime reads the step of a play or a stepper from the
containers by {numref}`step-read`, and by no rule of this page.

## Writers and their effects

This rule exists to define when a writer emits writes, which every other rule of this page needs.

```{rule} writer-effects
A writer is triggered, and then emits writes to containers until its effect ends or it is
cancelled. Its effect is one of these:

- A movement, known when the writer is triggered: the effect of a mover
  ({numref}`jumpers-and-movers`) and the movement of every listener but `on-drag` and
  `on-pointermove`. It ends when the movement ends ({numref}`movement-duration`), and the effect of
  a stepper ends at the end of one step ({numref}`stepper-inputs`).
- A gesture that the reader holds: an `on-drag`, a drag of the bars of a play
  ({numref}`play-scrub`), and a slider, a range slider, a dial or a number field while it is held
  ({numref}`page-state-attributes`). The writer emits a write at each motion of the pointer from the
  press on, and the gesture ends at the release.
- One write that takes no time: each motion of the pointer for an `on-pointermove`, and every other
  action of the reader on a jumper. It ends once the writer has emitted that write.
```

So a button emits writes for as long as its movement runs, and a click on a toggle is one write that
takes no time.

This rule exists so that an `on-show` or an `on-hide` and a writer of the live model never write to
one container.

```{rule} stand-in-writers
`on-show` and `on-hide` emit writes only to the stand-ins of a canvas
({numref}`runtime-adds-no-objects`), and no other writer emits writes to a stand-in.
```

So the only writers that write to one stand-in are the `on-show` and the `on-hide` triggered for its
shape, and the one triggered later ends the other by {numref}`show-and-hide-reversed`.

## Containers

This rule exists to name the case that the rules of this page decide.

```{rule} writers-meet
Two writers meet on a container when both emit writes to it. Every rule of this page applies to
each container on its own.
```

This rule exists to define which containers a target stands for, since writers meet only on
containers.

```{rule} target-containers
A write to a target that stands for several containers is a write to each of them:

- The `pos` of a shape stands for its `x` and its `y`, and its `shift` for its `shift-x` and its
  `shift-y` ({doc}`data-model`).
- A spread stands for the attribute of each shape to which a write to the spread writes
  ({numref}`spreads`, {numref}`motif-shapes`).
- The `x` of a shape that has no `x` and no `y` of its own ({numref}`positions`) stands for the `x`
  of each of the points from which its position is worked out, its `y` for their `y`, and its `pos`
  for both. The `x`, the `y` and the `pos` each stand for the list when those points are items of a
  list, as the `points` of a polyline or a polygon and the `controls` of a bezier are.

The rules of this page count the `x` and the `y` of a point that a variable or an attribute holds
as two containers, so a write to that variable or attribute is a write to both. They count a list
as one container: a write to an item, or to the `x` or the `y` of an item, is a write to the
container that holds the list ({numref}`writable-targets`).
```

So a writer that writes to the `x` of a line meets a writer that writes to its `from` on `from.x`,
and never meets a writer that writes to its `y`. A writer that writes to the `x` of a polyline
writes to its `points`, so it meets a writer that writes to its `points` and a writer that writes to
its `y`. A writer that writes to `g.r` meets a writer that writes to `c.r` on `c.r` only, for a
group `g` that has no `r` of its own and a member `c` of `g`. The `shift` of a group is an attribute
of its own ({doc}`data-model`), so a writer that writes to `g.shift` meets no writer that writes to
an attribute of a member.

## Owners and priorities

This rule exists to define the owner of a container, by which the runtime decides each write.

```{rule} owners
Each container has at most one owner: the writer that emitted the last write to it that the runtime
accepted, until that writer ends, is paused ({numref}`play-pause`) or is cancelled. The write makes
the writer the owner whether or not it changes the value of the container.
```

So an `on-drag` whose press comes with no motion of the pointer emits no write and owns nothing, and
a play that writes to the dragged shape runs on.

:::{admonition} Open question
:class: warning
A writer whose effect is one write that takes no time ends once it has emitted that write, and so
owns nothing after it. So the runtime accepts a later write of a play to the bool of a toggle, and
the bool changes back, when the reader clicks the toggle while the play runs. The options:

- (a) Keep it so.
- (b) A writer whose effect takes no time keeps its container from every writer that was triggered
  before it, until that writer ends.
:::

This rule exists so that the illustrator can choose which of two writers that meet on a container
goes on writing to it.

```{rule} priorities
Every writer but `on-show` and `on-hide` has a priority: the value of the argument `priority` of its
signature ({numref}`listener-arguments`, {numref}`view-listener-arguments`,
{numref}`control-arguments`).
```

So `(button b (move k (to 1)) (priority 800))` has the priority 800, and an `on-click` with no
`(priority …)` has the priority 500, the default in its signature.

This rule exists to fix the priority of a control with no `(priority …)` while the reader holds it.

```{rule} default-priorities
A control with no `(priority …)` has the priority 700, in place of the default of its signature
({numref}`control-arguments`), while its effect is a gesture that the reader holds
({numref}`writer-effects`).
```

So a slider with no `(priority …)` has the priority 700 from the press on its thumb to the release.

## Deciding each write

This rule exists so that every runtime decides the same way between two writers that write to one
container.

```{rule} write-decision
The runtime decides each write of a writer A to a container v, after the guards of A have limited it
({numref}`guard-limits`), by these steps, in order:

1. The runtime rejects the write when v has an owner B other than A ({numref}`owners`), and A has a
   lower priority than B, or the same priority and was triggered before B.
2. The runtime accepts every other write, brings it into the conditions of v
   ({numref}`writes-to-conditions`), and cancels the owner of v when v has an owner other than A.
```

So the runtime accepts the writes of a button and cancels a play, when both have priority 500, both
write to one container, and the reader presses the button while the play runs. A write of the writer
that was triggered later is accepted at the same priority, even when the other writer writes after
it. The runtime never cancels an `on-view` for a writer that the reader triggers, and cancels an
`on-ready` whose movement never ends at the first write to one of its containers by a writer that
the reader triggers, when no writer has a `(priority …)`. The runtime cancels a drag that owns `k`
at the first write of `(button b (move k (to 1) (duration 2)) (priority 800))` to `k`.

This rule exists to define which writes a writer still emits after the runtime cancels it or rejects
one of its writes.

```{rule} cancelled-writers
A cancelled writer emits no more writes, to any container, and the values that it wrote stay. A
writer whose write to a container is rejected emits no more writes to that container for the rest of
its effect, and goes on emitting writes to its other containers. A writer that is triggered again
starts a new effect, in which it emits writes to every container of that effect again.
```

So a writer whose write to a container is rejected never becomes the owner of that container during
that effect. A play that is pressed while the reader holds a drag on `k` writes to every container
of its movement but `k`, and goes on without `k` when the drag ends. A press on a button while its
movement runs starts the movement again, and a play that resumes after a pause is triggered again
({numref}`play-button`), so it writes again to a container where its write was rejected.

## Movements of one movement group that write to one container

This rule exists because two movements of one movement group that write to the same container at
once would leave the container with no single value.

```{rule} movements-at-once
Two movements of one movement group that write to the same container ({numref}`target-containers`)
at times that overlap are a compile error. A movement writes from its start up to its start plus its
duration ({numref}`movement-value`), and a movement whose duration is `none` writes from its start
on. The times of two movements overlap when the two start together ({numref}`start-order`), or when
each starts before the other ends.
```

So `(at-once (move k (to 2) (duration 1)) (move k (to 3) (duration 1)))` is a compile error, and
`(at-once (move k (to 0) (duration 0)) (in-order (wait 2) (move k (to 1))))` is not.
`(at-once (move pl.x (to 3)) (move pl.points (to {[0 0] [2 0]})))` and
`(at-once (move pl.x (to 3)) (move pl.y (to 3)))` are compile errors for a polyline `pl`, and
`(at-once (move ln.x (to 3)) (move ln.y (to 3)))` is not for a line `ln`.
`(at-once (move g.shift (to [1 1])) (move c.x (to 3)))` is not a compile error for a member `c` of
`g`, since the `shift` of a group is not a container of its members ({numref}`target-containers`).
`(move k (from 0) (to 1) (duration 1))` is not a compile error, since the movement after its `jump`
starts after it ({numref}`sugar-rewrites`).

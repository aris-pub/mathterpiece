# Time and animation

This page defines the forms that create {term}`movements <movement>`, the value that a movement
writes to its target at each instant, when each member of a {term}`movement group` starts, how a
movement group repeats its members, {term}`animations <animation>`, which are templates of
movements, and what a play and a stepper do with the steps of their movement. The page
{doc}`concurrency` defines what happens when two {term}`writers <writer>` write to one
{term}`container`.

## Movements

This rule exists to fix the arguments that the forms `movement` and `move` share, so that the
{term}`compiler` can check each of them.

````{rule} movement-arguments
`(like movement-arguments)` stands for these arguments, which the signatures of `movement` and
`move` hold:

```mtp-sig
(movement-arguments
  (to:T TARGET)
  (duration:nonneg 0)
  (ease:ease (fn ((unit t)) t))
  (path:func[T T real T] lerp)
  (lag:nonneg 0.5)
  (doc:string ''))
```

`TARGET` is `none`, or the container that the movement writes to ({numref}`writable-targets`), whose
type is `T`. A duration is a number of seconds, and `lerp` is the built-in function of
{numref}`number-functions`. A movement whose target is `none` writes to nothing, and has only the
{term}`named arguments <named argument>` `duration`, `lag` and `doc`. A movement with no `to` ends
at the value that its target holds when it starts.
````

:::{admonition} Code differs
:class: note
- An ease or a path whose result may be `none` compiles, such as `(ease (fn ((unit t)) (/ 1 t)))`.
  Bead mtp-ydd4.7.110.
- The built-in function `lerp` clamps its third argument to the range 0 to 1 in the compiler and in
  the runtime (web/src/builtins.ts), so `(lerp 0 10 1.1)` is 10. Bead mtp-ydd4.7.128.
:::

This rule exists to fix the two forms that create one movement: a declaration that names it, and a
compound that creates a new movement each time that it is evaluated.

````{rule} movement-signatures
The two forms that create one movement have these signatures:

```mtp-sig
(movement NAME TARGET:T|none (like movement-arguments))

(move TARGET:T|none (like movement-arguments)):movement
```

`(movement NAME …)` is a top-level form that declares the movement `NAME`. `(move …)` is a compound
that evaluates to a new movement with no name ({numref}`identity`).
````

So `(move k (to 1) (duration 2))` results in a movement that writes to `k` for 2 seconds and ends
at 1, and `(movement grow c.r (to 2) (duration 1))` declares a movement named `grow`. `jump`, `wait`
and a `(move …)` with a `from` are {term}`syntactic sugar` ({numref}`sugar-rewrites`), so
`(jump k 3)` is a movement of duration 0, and `(wait 1)` is a movement that writes to nothing for 1
second.

This rule exists to fix the instants at which the {term}`runtime` executes a movement, since a
browser draws a page only some tens of times each second.

```{rule} drawing-instants
The runtime executes the movement of a writer only at the drawing instants of the writer: the
instant when the writer is triggered, and each later instant at which the browser calls the runtime
before it draws the page, as it calls a callback of `requestAnimationFrame`.
```

So a movement that lasts 1 second, on a page that the browser draws 60 times each second, is
executed at about 61 drawing instants.

This rule exists to define the time of a writer, in which this page states every start and every
end of a movement.

```{rule} writer-time
The time of a writer is 0 when the writer is triggered, and grows by one second each second while
the runtime executes its movement. Every start and every end of a movement on this page is a time of
its writer. A start or an end that falls between two drawing instants ({numref}`drawing-instants`)
happens at the later one, with the values that this page states for that start or that end.
```

So the second movement of
`(button b (in-order (move k (to 1) (duration 0.5)) (move j (to 1) (duration 1))))` starts at the
time 0.5 of `b`, half a second after the press, or at the first drawing instant after that.

:::{admonition} Code differs
:class: note
The time of a writer that is triggered while another writer runs grows, at its first drawing
instant after the trigger, by the seconds since the browser last drew the page, which may be more
than the seconds since the trigger (`Scheduler.tick` in web/src/animate.ts). Bead mtp-ydd4.7.124.
:::

This rule exists to define the value that a movement writes to its target at each instant.

```{rule} movement-value
A movement made by `(movement …)` or `(move …)` that starts at the time s and lasts d seconds runs
from s to s + d ({numref}`writer-time`). Its progress at a time t is p = (t - s)/d. X0 is the value
of the target and X1 the value of the `to` when the movement starts, both fixed while the movement
runs, E is its `ease`, and P its `path` ({numref}`movement-arguments`). The movement writes to its
target the value P(X0, X1, E(p)) at each drawing instant while it runs
({numref}`drawing-instants`), and its last write is the value for p = 1. A movement of duration 0
writes X1 once, at its start, without its path or its ease. A movement writes nothing before s and
nothing after its last write.
```

So a movement that starts at 0 seconds and lasts 2 seconds writes P(X0, X1, E(0.5)) at 1 second
and P(X0, X1, E(1)) at 2 seconds, or at the first drawing instant after 2 seconds. The runtime
decides each of these writes by {numref}`write-decision`.

This rule exists because a shape may not exist when a movement to one of its attributes starts.

```{rule} absent-target
A movement whose target is an attribute of a shape that does not exist ({numref}`exists-when`) when
the movement starts writes to nothing for its whole duration, even when the shape starts to exist
while the movement runs.
```

So a press of `(button b (move c.r (to 3) (duration 1)))` while `on` is false changes nothing, for
`(circle|none c (r 1))` and `(exists-when c on)`, and `c.r` is still 1 when `on` becomes true.

This rule exists because the containers that a spread stands for may hold different values, and a
movement starts at one value.

```{rule} group-target-start
A movement whose target is a spread ({numref}`spreads`) starts at the value of the first of the
containers that the spread stands for ({numref}`target-containers`), in the order in which the
runtime draws their shapes ({numref}`members`).
```

So the movement `(move g.r (to 3) (duration 1))` starts at 1, the `r` of `a`, for
`(group g (rect q) (circle a (r 1)) (circle e (r 2)))`, and writes each of its values to `a.r` and
to `e.r`.

:::{admonition} Code differs
:class: note
The runtime looks for the value only in the first member of each group, and not in the first shape
that has the attribute (`Player.holder` in web/src/player.ts). Bead mtp-ydd4.7.125.
:::

This rule exists because no value lies between `none` and another value, so a movement from or to
`none` has no path.

```{rule} none-ends
A movement whose duration is above 0 is a {term}`compile error` when the value at which it starts
or the value at which it ends ({numref}`movement-value`) can be `none`, or can be a list with an
item that is `none`. The compiler proves that the movement does not start at such a value when it
is written `(move … (from F) …)` with an F that is not such a value ({numref}`sugar-rewrites`), or
when no container of its target can hold such a value: neither its value nor its default is one,
and no writer writes one to it. The movement can end at such a value when the type of its `to`
includes `none`, or is a list type whose items can be `none`. A movement of duration 0 may write
`none`.
```

So the {term}`movement group`
`(in-order (move c.fill (from #'red') (to #'transparent') (duration 1)) (jump c.fill none))` results
in a movement that moves the fill of `c` from red to transparent over 1 second, and then writes
`none` to it. The `(move …)` is a compile error without its `from`, since the jump writes `none` to
the fill, so the fill may be `none` when the movement starts again.
`(move c.stroke (to #'red') (duration 1))` is a compile error when the stroke of `c` has its
default, `none`, and compiles with `(from #'transparent')`.

This rule exists because a path moves each item of a list to the item at the same index, which needs
two lists of one length.

```{rule} list-ends
A movement that starts at a list and ends at a list of another length ({numref}`movement-value`)
does not use its path: each of its writes, from its start on, is the list at which it ends.
```

So `(move xs (to {1 2 3}) (duration 1))`, with `(list[real] xs {0 1})`, results in a movement that
writes `{1 2 3}` to `xs` from its start.

This rule exists because no value lies between two values of some types, such as two bools or two
strings, so a value of such a type cannot change gradually.

```{rule} discrete-targets
A movement whose duration is not 0 is a compile error when the type of its target, with `none` left
out, holds a value that is not a number, a point, a color or a list of these.
```

So `(jump shown true)` writes `true` to a bool `shown` at once, and
`(move shown (to true) (duration 1))` is a compile error.

## Movement groups

This rule exists to fix the arguments of `with-lag`, the form that creates a movement group, so that
the compiler can check each one.

````{rule} with-lag-signature
`with-lag` has this signature:

```mtp-sig
(with-lag
  (lag:nonneg 0.5)
  (rounds:(int (>= 1))|none 1)
  (defaults ITEMS:(duration|ease|lag)+)
  (doc:string '')
  MEMBERS:movement*):movement-group
```

`(with-lag …)` results in a new movement group whose members are `MEMBERS`, in order. A `foreach` in
`MEMBERS` adds each of its copies as a member, in the order of the copies
({numref}`foreach-copies`). The `lag` of a `(with-lag …)` is its lag as a member of another movement
group, like the `lag` of a movement made by `(movement …)` or `(move …)`. A member may also be
`none`. The runtime evaluates each member when it starts, and a member that evaluates to `none`
lasts 0 seconds and writes nothing.
````

So `(in-order (wait 1) (when t (move k (to 1) (duration 1))))` waits 1 second and then moves `k`
while `t` is true, and only waits while `t` is false.

`(in-order …)` and `(at-once …)` are syntactic sugar for a `(with-lag …)` whose `(defaults …)` holds
`(lag 1)` or `(lag 0)` ({numref}`sugar-rewrites`). So the members of an `in-order` play one after
another, the members of an `at-once` start together, and `(in-order (wait 1) (jump shown true))`
writes `true` to `shown` after 1 second.

This rule exists so that every movement has a duration, an ease and a lag, even when the
{term}`illustrator` writes none of them.

```{rule} movement-defaults
A member of a movement group that has no `lag` of its own has the `lag` in the `(defaults …)` of
the group. A member made by `(movement …)` or `(move …)` that has no `duration` or no `ease` of its
own has the one in that `(defaults …)`. A movement with no `duration`, `ease` or `lag` of its own,
and none from a `(defaults …)`, has the default of its signature ({numref}`movement-arguments`,
{numref}`with-lag-signature`).
```

So `(button b (move k (to 1)))` writes 1 to `k` at once, since the default duration is 0. The first
movement of `(in-order (defaults (duration 0.5)) (move a (to 1)) (move b (to 1) (duration 2)))`
lasts 0.5 seconds, and the second 2 seconds. The movement of `c` lasts 0 seconds in
`(in-order (defaults (duration 3)) (move a (to 1)) (at-once (move c (to 1))))`, since the
`(defaults …)` of the `in-order` does not apply inside the `at-once` ({numref}`animation-step`). The
`at-once` starts when the movement of `a` ends, since it has the lag 1 of the `in-order`.

This rule exists so that the compiler can compute the start of every member of a movement group,
relative to the start of the group.

```{rule} known-durations
The `duration` and the `lag` of a movement, and the `rounds` of a movement group, must each be
known when compiling ({numref}`known-when-compiling`), or it is a compile error.
```

So `(move k (to 1) (duration (* 2 a)))` is a compile error when `a` is free, and
`(move k (to (* 2 a)) (duration 1))` is not.
`(if t (move k (to 1) (duration 1)) (move k (to 0) (duration 2)))` is a compile error when `t` is
free, since the movement lasts 1 second or 2 seconds, depending on `t`. It compiles when both
branches last the same time.

This rule exists to place each member of a movement group in time, as each member of a group is
placed in space by its position.

```{rule} lag-starts
The first member of a movement group starts when the group starts. Each later member, with the lag
L, starts at s + L × d, where s is the start of the member before it and d the duration of that
member in seconds. A member that comes right after a member that never ends starts at s when its lag
is 0, and never starts otherwise. A member that comes right after a member that never starts never
starts. The lag of the first member, and the lag of a movement that is not a member of a movement
group, have no effect.
```

So `b` starts when `a` ends in `(in-order a b)`, which is `(with-lag (defaults (lag 1)) a b)`, and
both start at the same instant in `(at-once a b)`. A member whose lag is above 1 starts later than
the end of the member before it. The movement of `b` starts at 0.25 seconds and the movement of `c`
at 0.5 seconds in
`(with-lag (defaults (lag 0.25) (duration 1)) (move a (to 1)) (move b (to 1)) (move c (to 1)))`.
`(at-once (foreach d dots (move d.r (to 0) (duration 1))))` results in a movement that moves the `r`
of every item of `dots` to 0 over the same second.

:::{admonition} Code differs
:class: note
- The compiler does not use a `lag` written on a `(move …)`: the second movement of
  `(with-lag (move k (to 1) (duration 2)) (move j (to 1) (lag 0)))` starts after 1 second.
- A member that comes right after a member that never ends starts as if that member lasted one
  round: after `(in-order (rounds none) a b)`, with an `a` and a `b` of 1 second each, a member
  with the lag 0.5 starts after 1 second.

Bead mtp-ydd4.7.126.
:::

This rule exists to order the movements that start at the same instant, by the order of the members
of their movement groups.

```{rule} start-order
A member of a movement group whose lag is at least 1 starts after the member before it, even when
the two start at the same instant, and every movement inside that member starts after every movement
inside the member before it. A movement that starts after a second movement also starts after every
movement that the second one starts after. Two movements that start at the same instant, with
neither starting after the other, start together.
```

This rule exists to fix which writes a movement reads when it starts, so that what the movements
that start at the same instant write does not depend on the order in which the runtime computes
them.

```{rule} ends-read-at-start
The movements that start together ({numref}`start-order`) read the values at which they start and
end ({numref}`movement-value`) before any of them writes. A movement that starts at the time s
reads what every movement of its writer that started before it has written for the time s, even
when the drawing instant comes after s ({numref}`writer-time`).
```

So `(at-once (defaults (duration 1)) (move a (to b)) (move b (to a)))` results in a movement that
swaps the values of `a` and `b`, and
`(in-order (defaults (duration 0)) (move a (to 5)) (move b (to a)))` results in a movement that
writes 5 to `b`, since the second movement starts after the first one, at the same instant.

This rule exists to define how a movement group repeats its members.

```{rule} group-rounds
Each time that a movement group plays its members is a round, which lasts from its start to the
latest end of its members ({numref}`lag-starts`). A movement group with `(rounds n)` plays n rounds,
one after another, and a movement group with `(rounds none)` plays rounds without end. Each round
starts when the round before it ends, after every movement of that round, and every member starts
again in it, so each movement reads again the values at which it starts and ends
({numref}`movement-value`). A movement group with `(rounds none)`, or with `(rounds n)` for an n
above 1, whose round lasts 0 seconds is a compile error.
```

So `(in-order (rounds none) (move a (to 1) (duration 1)) (move a (to 0) (duration 1)))` results in a
movement that moves `a` to 1 and back, without end. Two movements of different rounds never run at
the same time, so they never write to the same container at the same time
({numref}`movements-at-once`): the jump of the first round of
`(in-order (rounds 2) (move k (to 1) (duration 1)) (jump k 0))`, at second 1, comes before the move
of the second round, which starts at second 1 too. A movement with no `from` starts each round from
the value that its target holds when the round before ends, and a movement with a `from` starts each
round from its `from`, since its `from` is a `jump` ({numref}`sugar-rewrites`). A movement in the
second round reads the values that the {term}`reader` changed during the first round
({numref}`movement-value`).

This rule exists so that an expression may read how long a movement lasts, including a movement that
never ends.

```{rule} movement-duration
Every movement has the {term}`const <const container>` attribute `duration`: the number of seconds
that it lasts, a real, or `none` when it never ends. The `duration` of a movement made by `(move …)`
is set by {numref}`movement-arguments` and {numref}`movement-defaults`. The `duration` of a movement
declared with `(movement N …)` holds the `duration` of its declaration, or the default of its
signature, and a `(defaults …)` of a group that names N sets only how long N lasts in that group.
The `duration` of a movement group is the sum of the durations of its rounds
({numref}`group-rounds`), and `none` when the group has `(rounds none)` or when one of its rounds
never ends.
```

So with `(movement grow k (to 2))` named in a group with `(defaults (duration 3))` and in another
with `(defaults (duration 5))`, `grow` lasts 3 seconds in the first group and 5 in the second, and
`grow.duration` is 0.

So `(in-order a b)` lasts as long as `a` and `b` together, and `(at-once a b)` as long as the longer
of the two. `grow.duration` is 1 for `(movement grow c.r (to 2) (duration 1))`, and
`(. (in-order (rounds none) grow) 'duration')` is `none`, so a variable that holds it is declared
`real|none`.

This rule exists so that the members of a movement group start at the times set by their lags,
whatever happens to the writes of the group.

```{rule} start-times-fixed
The start of every movement inside a movement group is fixed when the group starts, as a time of its
writer ({numref}`writer-time`), by {numref}`lag-starts` and {numref}`group-rounds`. A rejected
write ({doc}`concurrency`) changes the start of no movement.
```

So the movement of `j` still starts at 1 second when the reader drags `k` while a play runs
`(in-order (move k (to 1) (duration 1)) (move j (to 1) (duration 1)))`, whatever happens to the
writes to `k`.

(animation-uses)=
## `(A …)` for an animation `A`

This rule exists to fix the arguments of the form that declares an animation, which is a template of
movements as a motif is a template of shapes.

````{rule} animation-signature
An animation has this signature:

```mtp-sig
(animation NAME PARAMS
  (doc:string '')
  BODY:movement)
```

`NAME` is the name of the animation and of the movement type that it declares
({numref}`motif-and-variant-types`). `PARAMS` are the parameters of the animation
({numref}`parameters`), and `BODY` is one movement, which may be a movement group.
````

So the body of `(animation pulse () (in-order a b))` is one movement group, which holds two
movements, and `(animation pulse () a b)` is syntactic sugar for that form
({numref}`sugar-rewrites`).

This rule exists to define what `(A …)` creates, so that every compiler writes the same movements
for it.

```{rule} animation-movements
The form `(A X1 … Xk)`, with an animation `A` and k arguments, results in a new `A`, which is a
movement, and it may be written wherever a movement may be written. k must be at least the position
of the last parameter with no default, except for `dice-roll` ({doc}`stdlib`), and at most the
number of parameters.

The compiler replaces `(A X1 … Xk)` with the body of `A` in the expand step
({numref}`compile-steps`), with each parameter replaced by its argument, or by its default when
`(A …)` has no argument for it. The {term}`prover`
checks that the type of each argument is a {term}`subtype` of the type of its parameter. An argument
may be any expression that may be written in each place in the body where its parameter is written.
```

So a `(A …)` written as a member of a movement group is one member of that group
({numref}`animation-step`). `(pulse (* 2 k))`, with a free variable `k`, is a compile error when the
parameter of `pulse` is written as a duration, by {numref}`known-durations`, and is accepted when it
is written as a `to`. The body of `A` may not hold an `(A …)`, directly or through the bodies of
other animations ({numref}`declare-before-use`).

:::{admonition} Code differs
:class: note
- `(pulse 1)` compiles for `(animation pulse ((real d 1) (real e)) …)`, although the last parameter
  with no default is the second one.
- `(pulse (d 2))` compiles for `(animation pulse ((real d 1)) …)` when the source declares no
  function `d`.

Bead mtp-ydd4.7.110.
:::

This rule exists because a movement in the body of an animation writes to containers, and a
parameter is not a container.

```{rule} animation-parameters
A parameter of an animation is bound to a value, and not to a variable. A movement in the body of
the animation may write to an attribute of a shape that is the argument of a parameter, and may not
write to the parameter itself.
```

So a parameter may be bound to a number or to a shape, for example, and a movement may write to
`who.opacity` when the argument of the parameter `who` is a shape.

This rule exists so that a movement in the body of an animation can write to a {term}`seed` whose
name is an argument of the animation.

```{rule} seed-parameters
A parameter of type `rand-seed` is the one exception to {numref}`animation-parameters`: the compiler
replaces it in the body by the seed that is its argument, and not by the value of that seed, so a
movement whose target is the parameter writes to that seed. Its argument must be the name of a
seed, and any other argument is a compile error.
```

So `(dice-roll s)` results in a movement that writes to the seed `s`, with the animation `dice-roll`
of the file rand, `(animation dice-roll ((rand-seed s)) (jump s (next-seed s)))`
({numref}`rand-module`).

## Names of movements in a movement group

This rule exists so that a movement group can hold a movement or an animation by its name.

```{rule} movement-names
A member of a movement group may be written as a name. The name of a movement declared with
`movement` stands for that movement, and the name `A` of an animation with no parameters stands for
`(A)` ({numref}`animation-movements`). The name of an animation that has parameters, even when each
of them has a default, is a compile error as a member.
```

So `(in-order grow (wait 1))`, written after `(movement grow c.r (to 2) (duration 1))`, results in a
movement that plays `grow` and then waits for 1 second.

:::{admonition} Code differs
:class: note
The compiler also accepts the name of an animation with no parameters where it is not a member of a
movement group: `(button b pulse)` and `pulse.duration` compile for `(animation pulse () …)`. Bead
mtp-ydd4.7.110.
:::

## Plays and steppers

The inputs of a play and of a stepper are named in {numref}`input-names`, their keys are stated in
{numref}`control-keys`, and what a screen reader gets for them in {numref}`mover-roles`.

This rule exists so that the reader has time to look at what each step of a play did before the
next step starts.

```{rule} play-rest
`(rest t)` on a play adds t seconds between the end of each step of its effect
({numref}`movement-steps`) and the start of the next step of the same round
({numref}`group-rounds`), so each later movement of that round starts t seconds later. Those t
seconds are part of the step before them. The `rest` must be known when compiling
({numref}`known-when-compiling`), or it is a compile error.
```

So step 2 of `(play p (in-order a b) (rest 0.5))` starts 0.5 seconds after `a` ends, and a play
with one step has no rest.

:::{admonition} Code differs
:class: note
A `rest` that is not known when compiling stops the compiler with an exception of Python, and not
with a compile error (`_Lowerer.writer` in mathterpiece/middle/lower.py). Bead mtp-ydd4.7.127.
:::

This rule exists to define the values that the containers hold after each step of a play or a
stepper, which the runtime writes when the reader goes to a step.

```{rule} step-states
State k of a play or a stepper with N steps ({numref}`movement-steps`), for k from 1 to N, holds
one value for each container to which a movement with a `to` in the steps 1 to k writes: the `to`
of the last of those movements to start ({numref}`start-order`). State 0 holds one value for each
container to which a movement of duration 0 in step 1 writes, when another movement in step 1 that
writes to that container starts after it at the same instant: the `to` of the first such movement of
duration 0. The runtime evaluates each `to` at the moment when it sets or reads the state.

The runtime sets a state by writing each of its values to its container at one instant. Each of
those writes is a write of the play or the stepper ({numref}`write-decision`).
```

So state 0 of
`(play p (in-order (move k (from 0) (to 1) (duration 1)) (move j (to 5) (duration 1))))` holds 0 for
`k`, since a `from` is a jump ({numref}`sugar-rewrites`), state 1 holds 1 for
`k`, and state 2 holds 1 for `k` and 5 for `j`. No state holds a value for a container that the
movements write to only with no `to`.

This rule exists so that a play and a stepper show the step that the containers are in, whichever
writer brought them there.

```{rule} step-read
The step of a play or a stepper with N steps ({numref}`movement-steps`) is an int from 0 to N. It
is the last step that has started at the time of the play or the stepper
({numref}`writer-time`) while it plays, while the reader drags the bars of the play, and while the
play is paused at a time that is not the end of a step. The step at every other moment is the
highest k from 1 to N for which each container of state k ({numref}`step-states`) holds a value
that matches ({numref}`matching`) its value in state k after {numref}`writes-to-conditions`, and 0
when there is no such k. The attribute `step` of a play or a stepper holds its step, and its
attribute `playing` holds `true` while it plays ({numref}`step-before-state`).
```

So a play whose two steps move `k` to 1 and then to 2 is at step 2 once a slider has brought `k` to
2, and at step 0 while `k` is 1.5.

This rule exists so that the reader can tell when the containers are in no state of a play or a
stepper.

```{rule} explore-mode
A play or a stepper is in explore mode while its step is 0 ({numref}`step-read`). It then shows the
word `Exploring` over its bars or its dots.
```

This rule exists to define a paused play, which keeps its time while it writes nothing.

```{rule} play-pause
A paused play writes to no container and keeps its time ({numref}`writer-time`). A pause ends when
the play is triggered again. A pause also ends, and the play with it, when the runtime accepts a
write of another writer ({numref}`write-decision`) to a container to which a movement of the play
writes.
```

So a play that the reader pauses halfway through step 2 stays at step 2, and goes to the step that
the containers are in once the reader moves a slider that writes to one of its containers
({numref}`step-read`).

This rule exists to fix what a press of the button of a play does.

```{rule} play-button
A press of the `button` of a play does the first of these that applies, with k the step of the play
({numref}`step-read`) and N its number of steps:

- The press pauses a play that plays ({numref}`play-pause`).
- The press resumes a play that is paused at a time that is not the end of a step: the runtime
  triggers the play again and executes its effect from the time of the pause.
- The press triggers the play with k below N: the runtime sets state k ({numref}`step-states`) and
  executes the effect from the start of step k + 1 of its first round.
- The press triggers the play with k equal to N: the runtime sets state 0 and executes the effect
  from its start.
```

So a press of the button of a play that has ended plays it again from state 0, and a press after
the reader has brought the containers to state 1 by other controls plays from step 2.

This rule exists so that the reader can start a play at the step of their choice.

```{rule} play-bars
A tap on the bars of a play is a press and a release between which the pointer has moved sideways
at most 3 CSS pixels for a mouse, and at most 8 CSS pixels for a finger or a pen. A tap on `bar-i`
of a play with `(buttons true)` triggers the play: the runtime sets state i - 1
({numref}`step-states`) and executes the effect from the start of step i of its first round. A tap
on the one bar of a play without `(buttons true)` sets state 0 and executes the effect from its
start. A press on the bars pauses a play that plays ({numref}`play-pause`), and the play resumes, as
by a press of its button ({numref}`play-button`), when the browser cancels the press before the
pointer has moved farther than that.
```

This rule exists so that the reader can move a play to any time of its effect by hand.

```{rule} play-scrub
A press on the bars of a play, followed by a motion of the pointer that is not part of a tap
({numref}`play-bars`), is a drag of the bars. The drag triggers the play at that motion, as a
gesture that the reader holds ({numref}`writer-effects`), and only the motions of the pointer change
the time of the play while the drag lasts.

Each bar stands for a span of time: `bar-i` of a play with `(buttons true)` for the time from the
start of step i to its end without its rest ({numref}`play-rest`), and the one bar of any other play
for the time from the start of the first round of the effect to its end. Each motion of the pointer
sets the time of the play to T, which is the same fraction of the way through the span of a bar as
the pointer is across the width of that bar. That bar is the bar under the pointer, or the bar
nearest to the pointer. The runtime then sets state i - 1, for the step i that T is in
({numref}`step-states`), and writes the value of each movement for T ({numref}`movement-value`). The
release pauses the play at T ({numref}`play-pause`).
```

This rule exists to fix what each input of a stepper does.

```{rule} stepper-inputs
A press of `dot-i` of a stepper triggers the stepper: the runtime sets state i - 1
({numref}`step-states`) and executes the effect from the start of step i to the end of step i,
where the stepper ends. No movement of a later step starts, not even one whose start is at that
same time. A press of `next` at step k ({numref}`step-read`) acts as a press of `dot-(k+1)`, and does
nothing at the last step. A press of `back` at step k acts as a press of `dot-k`, or of `dot-(k-1)`
when k is above 1 and step k started less than 300 milliseconds before the press, and does nothing
at step 0.
```

So a press of `back` plays the step of the stepper again, and a second press right after it plays
the step before.

This rule exists to fix the count that a play and a stepper show beside their steps.

```{rule} step-count
A stepper, and a play with `(buttons true)`, show the count `k / N` beside their dots or their bars,
with k the step ({numref}`step-read`) and N the number of steps, and with the character U+2013 in
place of k in explore mode ({numref}`explore-mode`).
```

So a stepper with 3 steps shows `2 / 3` at step 2.

This rule exists so that a play can show a name for the step that it is at.

```{rule} play-labels
`(labels …)` on a play with N steps makes its ith string the label of step i, and a string after the
Nth is the label of no step. A play with `(buttons true)` shows ` · ` and the label of step k after
the count ({numref}`step-count`) when step k has a label. Each string of `(labels …)` must be known
when compiling ({numref}`known-when-compiling`), or it is a compile error.
```

So `(play p (in-order a b) (buttons true) (labels 'Grow' 'Shrink'))` shows `1 / 2 · Grow` at step 1.

:::{admonition} Code differs
:class: note
A string of `(labels …)` that is not known when compiling stops the compiler with an exception of
Python, and not with a compile error (`_Lowerer.writer` in mathterpiece/middle/lower.py). Bead
mtp-ydd4.7.127.
:::

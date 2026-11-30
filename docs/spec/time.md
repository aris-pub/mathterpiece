# Time and animation

This page defines the forms that create {term}`movements <movement>`, the value that a movement
writes to its target at each instant, how a {term}`movement group` places its members in time and
repeats them, and animations, which are templates of movements. The page {doc}`concurrency`
defines what happens when two writers write to one container.

## Movements

This rule exists to fix the arguments of the forms that create one movement, so that the compiler can check each of them.

````{rule} move-signature
```mtp-sig
(move TARGET
  (to:T TARGET)
  (duration:(real (>= 0)) D)
  (ease:ease E)
  (path:func[T T real T] P)
  (lag:(real (>= 0)) L)
  (doc:string ''))

(movement NAME TARGET (like move))
```

`TARGET` is the container that the movement writes to ({numref}`writable-targets`), or `none`, and
`T` is the type of `TARGET`. `(move …)` results in a new movement with no name, and
`(movement NAME …)` is a top-level form that declares the movement `NAME`. A duration is a number
of seconds. A movement whose target is `none` writes to nothing, and has only the named arguments
`duration` and `lag`. A movement with no `to` ends at the value that its target holds when it starts.
````

So `(move k (to 1) (duration 2))` results in a movement that writes to `k` for 2 seconds and ends
at 1, and `(movement grow c.r (to 2) (duration 1))` declares a movement named `grow`. `jump`, `wait`
and a `(move …)` with a `from` are syntactic sugar ({numref}`sugar-rewrites`), so `(jump k 3)` is
a movement of duration 0, and `(wait 1)` is a movement that writes to nothing for 1 second.

:::{admonition} Code differs
:class: note
The compiler calls a movement a transition, declared with `(transition t TARGET …)`, and reads `from`
as an argument of the movement and not as syntactic sugar (compiler.py:3117-3180). It has no `lag`.
Beads mtp-kir3 and mtp-idcs.
:::

This rule exists to define the value that a movement writes to its target at each instant, which makes a movement a function of time.

```{rule} movement-value
A movement made by `(move …)` that starts at the instant s and lasts d seconds runs from s to s + d.
Its progress at an instant t is p = (t - s)/d, and is 1 when d is 0. The movement writes to its
target the value P(X0, X1, E(p)) at each instant t at which the runtime draws while the movement
runs. X0 is the value of the target and X1 the value of the `to` at the instant s, and both stay
fixed while the movement runs. E is the ease of the movement, and P its path. Its last write is the
value for p = 1, even when the runtime next draws after s + d, and it writes nothing before s and
nothing after its last write.
```

So a movement that starts at 0 seconds and lasts 2 seconds writes P(X0, X1, E(0.5)) at 1 second
and P(X0, X1, E(1)) at 2 seconds, and a movement of duration 0 writes P(X0, X1, E(1)) once, at its
start. The runtime decides each of these writes by {numref}`write-decision`.

This rule exists because a target that stands for several containers may hold a different value in each, and a movement starts from one value.

```{rule} group-target-start
The X0 of a movement ({numref}`movement-value`) whose target stands for one attribute of several
members of a group ({numref}`target-containers`) is the value of that attribute in the first member
that has it.
```

This rule exists to define the straight line, the path of every movement that has no `path`, for each type of target.

```{rule} straight-line
The path `P` of a `(move …)` with no `path` ({numref}`move-signature`) is the straight line from X0
to X1 ({numref}`movement-value`). The straight line P(X0, X1, u), for a real u, is the following for
each type of target:

| The type of the target | P(X0, X1, u) |
|---|---|
| `int`, `ratio`, `real` | X0 + (X1 - X0) × u, for every u |
| `point` | the same, for `x` and for `y` |
| `color` | X0 when u is at most 0, X1 when u is at least 1, and `(mix X0 X1 u)` between them, with `none` mixed as the transparent color |
| any other type | X0 while u is below 1, and X1 from u = 1 |
```

So a u above 1 or below 0 results in a number past X1 or X0, and a movement of a bool, a string or
a list changes its value at one instant.

This rule exists because no value lies between `none` and a value that is not a color, so a movement from or to `none` changes at one instant.

```{rule} none-ends
A movement whose X0 or X1 is `none` ({numref}`movement-value`), and whose target is not a color,
does not use its path. It writes X0 before the progress Q and X1 from Q on when its ease is
`(steps 1 (at Q))`, and X1 from its start otherwise.
```

So `(move m (to none) (duration 1))`, with `(real|none m 2)`, results in a movement that writes
`none` to `m` from its start. A `to` of `none` is a compile error for a target whose type does not
include `none` ({numref}`written-values`).

This rule exists so that a movement of a value that cannot change smoothly changes at one instant, and never stops at a value between its ends.

```{rule} discrete-eases
The ease of a movement whose target is a bool, a string or of a {term}`choice type` must be
`(steps 1 (at Q))`, for a progress Q ({numref}`steps-ease`). Any other ease is a compile error, "an
ease for a bool takes only the values 0 and 1".
```

So `(move shown (to true) (duration 1) (ease (steps 1 (at 0.5))))` results in a movement that
changes `shown` to `true` at 0.5 seconds.

:::{admonition} Code differs
:class: note
The compiler has `(step-ease Q)` in place of `(steps 1 (at Q))`, and uses the ease `(step 1)` for a
bool, a string or a choice type, which changes at the start (compiler.py:3482-3500). Beads
mtp-ydd4.7.40 and mtp-6a4r.
:::

## Movement groups

This rule exists to fix the arguments of `with-lag`, the form that creates a movement group, so that the compiler can check each one.

````{rule} with-lag-signature
```mtp-sig
(with-lag
  (lag:(real (>= 0)) L)
  (loop COUNT:(int (>= 1))?)
  (defaults ITEMS:(duration|ease|lag)*)
  (doc:string '')
  MEMBERS:movement*)
```

`(with-lag …)` results in a new movement group whose members are `MEMBERS`, in order. A `foreach`
in `MEMBERS` adds each of its copies as a member, in the order of the copies
({numref}`foreach-copies`). `L` is the lag of the movement group as a member of another movement
group, like the `lag` of a `(move …)`.
````

This rule exists so that the illustrator need not write the duration, the ease and the lag of each movement inside a movement group, and so that every movement has each of them.

```{rule} movement-defaults
A member of a movement group that has no `duration`, `ease` or `lag` of its own has the one in the
`(defaults …)` of the group ({numref}`animation-step`). The following holds for a movement that has
neither its own `duration`, `ease` or `lag` nor one from a `(defaults …)`:

- A `(move …)` with no duration is a compile error, "this move needs a duration".
- A movement whose target is a bool, a string or of a choice type has the ease `(steps 1 (at 0))`,
  and every other movement has the ease E(p) = p.
- A member with no lag, other than the first member of its group, is a compile error, "this
  movement needs a lag".
```

So `(button b (move k (to 1)))` is a compile error. In
`(in-order (defaults (duration 0.5)) (move a (to 1)) (move b (to 1) (duration 2)))`, the first
movement lasts 0.5 seconds and the second 2 seconds. Every member of an `(in-order …)` or an
`(at-once …)` has a lag, since the rewrite of each adds a `lag` to its `(defaults …)`
({numref}`sugar-rewrites`). `(move k (to 1) (duration 2))`, with `k` at 0, results in a movement
that writes 0.5 to `k` at 1 second and 1 at 2 seconds, and `(jump k 3)` in one that writes 3 at its
start. A movement of a bool with no ease changes its value at its start.

:::{admonition} Code differs
:class: note
The compiler applies the defaults of an animation, an `in-order` and an `at-once` to every movement
inside them, at any depth, and not only to their members (compiler.py:3308-3330). Bead mtp-ydd4.7.26.
:::

This rule exists so that the compiler can compute the start of every member of a movement group, relative to the start of the group.

```{rule} known-durations
The duration and the lag of a movement, and the count of a `(loop …)`, must be known when compiling
({numref}`known-when-compiling`). A duration that is not known when compiling is a compile error, "a
duration is a number of seconds known when compiling", and so is such a lag or count.
```

So `(move k (to 1) (duration (* 2 a)))` is a compile error when `a` is free, and the `to` of a
movement may read any container.

This rule exists to place each member of a movement group in time, as each member of a group is placed in space by its position.

```{rule} lag-starts
The first member of a movement group starts when the group starts. Each later member, with the lag
L, starts at s + L × d, where s is the start of the member before it and d its duration in seconds.
A member that comes right after a member that never ends starts at s when its lag is 0, and never
starts otherwise. The lag of the first member, and the lag of a movement that is not a member of a
movement group, have no effect.
```

So `b` starts when `a` ends in `(in-order a b)`, which is `(with-lag (defaults (lag 1)) a b)`, and
both start at the same instant in `(at-once a b)`. A lag above 1 leaves a pause between the end of
one member and the start of the next. The movement of `b` starts at 0.25 seconds and the movement of
`c` at 0.5 seconds in
`(with-lag (defaults (lag 0.25) (duration 1)) (move a (to 1)) (move b (to 1)) (move c (to 1)))`.
`(at-once (foreach d dots (move d.r (to 0) (duration 1))))` results in a movement that shrinks every
dot at once.

:::{admonition} Code differs
:class: note
The compiler has no `with-lag` and no `lag`: `in-order` and `at-once` are the only movement groups,
and each places its members as the lags 1 and 0 do. Beads mtp-idcs and mtp-08wd.10.
:::

This rule exists to order the movements that start at the same instant, by the order of the members of their movement groups.

```{rule} start-order
A member of a movement group starts after the member before it when its lag is at least 1, even
when the two start at the same instant. Every movement inside that member starts after the member
before it too. Two movements that start at the same instant, with neither starting after the other,
start together.
```

This rule exists to fix which writes a movement reads when it starts, so that what the movements that start at the same instant write does not depend on the order in which the runtime computes them.

```{rule} ends-read-at-start
The movements that start together ({numref}`start-order`) read their X0 and X1
({numref}`movement-value`) before any of them writes. A movement reads what every movement that
starts before it has written.
```

So `(at-once (defaults (duration 1)) (move a (to b)) (move b (to a)))` results in a movement that
swaps the values of `a` and `b`, and `(in-order (defaults (duration 0)) (move a (to 5)) (move b (to a)))`
results in a movement that writes 5 to `b`, since the second movement starts after the first one,
at the same instant.

This rule exists to define how a movement group repeats its members.

```{rule} group-loop
Each time that a movement group plays its members is a round, which lasts from its start to the
latest end of its members ({numref}`lag-starts`). A movement group with `(loop n)` plays n rounds,
one after another, a movement group with `(loop)` plays rounds without end, and a movement group
with no `(loop …)` plays one round. Each round starts when the round before it ends, and every member
starts again in it, so each movement reads its X0 and X1 again ({numref}`movement-value`). A
movement group with a `(loop …)` whose round lasts 0 seconds is a compile error, "this movement group
loops, but a round of it takes no time".
```

So `(in-order (loop) (move a (to 1) (duration 1)) (move a (to 0) (duration 1)))` results in a
movement that moves `a` to 1 and back, without end. A movement with no `from` carries on in each
round from where the round before left its target, and a movement with a `from` jumps back to it,
since its `from` is a `jump` ({numref}`sugar-rewrites`). A movement in the second round reads what
the reader changed during the first round ({numref}`ends-read-at-start`).

:::{admonition} Code differs
:class: note
Only an `(animation …)` takes `(loop …)` (compiler.py:3268-3285), and an animation is a movement
group and not a template in the compiler. Bead mtp-cg47.
:::

This rule exists so that an expression may read how long a movement lasts, including a movement that never ends.

```{rule} movement-duration
Every movement has the const attribute `duration`: the number of seconds that it lasts, a real, or
`none` when it never ends. The `duration` of a `(move …)` is set by {numref}`move-signature` and
{numref}`movement-defaults`. The `duration` of a movement group is the sum of the durations of its
rounds ({numref}`group-loop`), and `none` when it loops without end or when one of its rounds never
ends.
```

So `(in-order a b)` lasts as long as `a` and `b` together, and `(at-once a b)` as long as the longer
of the two. `(real d m.duration)` is a compile error when `m` is a movement that loops without end,
since `m.duration` is `none`, and `d` is `none` with `(real|none d m.duration)`.

This rule exists so that the members of a movement group start at the instants set by their lags, whatever happens to the writes of the group.

```{rule} start-times-fixed
The start of every movement inside a movement group is fixed when the group starts, by
{numref}`lag-starts` and {numref}`group-loop`. No rejected write and no cancelled writer
({doc}`concurrency`) changes the start of a movement.
```

So the movement of `j` still starts at 1 second when the reader drags `k` while a play runs
`(in-order (move k (to 1) (duration 1)) (move j (to 1) (duration 1)))`, whatever happens to the
writes to `k`.

(animation-uses)=
## `(A …)` for an animation `A`

This rule exists to fix the arguments of the form that declares an animation, which is a template of movements as a motif is a template of shapes.

````{rule} animation-signature
```mtp-sig
(animation NAME PARAMS
  (doc:string '')
  BODY:movement)
```

`NAME` is the name of the animation and of the movement type that it declares
({numref}`motif-and-variant-types`). `PARAMS` are the parameters of the animation
({numref}`parameters`), and `BODY` is one movement.
````

So `(animation pulse () a b)` is `(animation pulse () (in-order a b))` ({numref}`sugar-rewrites`).

This rule exists to define what `(A …)` creates, so that every compiler writes the same movements for it.

```{rule} animation-movements
The form `(A X1 … Xk)`, with an animation `A` and k arguments, results in a new `A`, which is a
movement. It is a core form, and it may be written wherever a movement may be written. k must be at
least the position of the last parameter with no default, except for `dice-roll` ({doc}`stdlib`).

The compiler replaces `(A X1 … Xk)` with the body of `A` in the expand step, with each parameter
replaced by the value of its argument, or by its default when `(A …)` has no argument for it. The
prover checks that the type of each argument is a {term}`subtype` of the type of its parameter. An
argument may be any expression that may be written in each place in the body where its parameter
is written.
```

So a `(A …)` written as a member of a movement group is one member of that group
({numref}`animation-step`). `(pulse (* 2 k))`, with a free variable `k`, is a compile error when the
parameter of `pulse` is written as a duration, by {numref}`known-durations`, and is accepted when it
is written as a `to`. The body of `A` may not hold an `(A …)`, directly or through the bodies of
other animations ({numref}`declare-before-use`).

This rule exists because a movement in the body of an animation writes to containers, and a parameter is not a container.

```{rule} animation-parameters
A parameter of an animation is bound to a value, and not to a variable. A movement in the body of
the animation may write to an attribute of a shape that is the argument of a parameter, and may not
write to the parameter itself.
```

So a parameter may be bound to a number or to a shape, for example, and a movement may write to
`who.opacity` when the argument of the parameter `who` is a shape.

This rule exists so that a movement in the body of an animation can write to a seed whose name is an argument of the animation.

```{rule} seed-parameters
A parameter of type `rand-seed` is the one exception to {numref}`animation-parameters`: the compiler
replaces it in the body by the seed that is its argument, and not by the value of that seed, so a
movement whose target is the parameter writes to that seed. Its argument must be the name of a
seed, and any other argument is a compile error, "the argument for P is the name of a seed, as in
(A dots)".
```

So `(dice-roll s)` results in a movement that writes to the seed `s`, with the animation `dice-roll`
of the file rand, `(animation dice-roll ((rand-seed s)) (jump s (next-seed s)))`.

:::{admonition} Code differs
:class: note
The compiler calls an animation a choreo, declared with `(choreo …)`, and writes out each
`(C …)` for a choreo `C` where it is written (compiler.py:1907-1980), and checks the body again
for each one. It also compiles once on its own each choreo whose parameters all have defaults. It
takes only arguments known when compiling, and binds a parameter that is not a seed, and whose
argument is a name, to that name, so that a movement whose target is the parameter writes to what
the name refers to (mtp-ydd4.7.56).
:::

## Names of movements in a movement group

This rule exists so that a movement group can hold a movement or an animation by its name.

```{rule} movement-names
A member of a movement group may be written as a name. The name of a movement declared with
`movement` stands for that movement, and the name `A` of an animation with no parameters stands for
`(A)` ({numref}`animation-movements`).
```

So `(in-order grow (wait 1))`, written after `(movement grow c.r (to 2) (duration 1))`, results in a
movement that plays `grow` and then waits for 1 second.

## Steps of a play and a stepper

This rule exists to define the steps through which a play and a stepper go.

```{rule} movement-steps
The steps of the effect of a play or a stepper ({numref}`mover-signatures`) are the members of one
round of the effect, in order, when the effect is a movement group whose members after the first
all have the lag 1. Every other effect is one step.
```

So `(play p (in-order grow (wait 1) shrink))` has three steps, since every member of an `in-order`
after the first has the lag 1 ({numref}`sugar-rewrites`), and `(play p (at-once grow shrink))` has
one. A member that is a movement group is one step ({numref}`animation-step`). The effect
`(fade-in c)` of an animation `fade-in` has the steps of the body of `fade-in`, since the expand
step replaces it with that body ({numref}`animation-movements`).

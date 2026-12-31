# Controls

This page defines the signature of each {term}`control` ({ref}`signatures`) and what each one
writes.

## What every control takes

This rule exists to fix the arguments that every control shares.

````{rule} control-arguments
`(like control)` stands for these arguments, which the signature of every control holds:

```mtp-sig
(control
  (label:string '')
  (active:bool true)
  (in VIEWS:view+)
  (priority:(int (>= 1) (<= 1000)) 500)
  (doc:string '')
  CONDITIONS:bool*)
```

`label` is the text that the page shows with the control. `active` is defined in
{numref}`writer-active`, and `priority` in {numref}`priorities`. `VIEWS` are the views that the
control belongs to ({numref}`control-folding`). `CONDITIONS` are the {term}`guards <guard>` of the
control ({numref}`writer-guards`).
````

## Jumpers and movers

This rule exists to define the target of a jumper and the effect of a mover, which the rules of
this page use.

```{rule} jumpers-and-movers
A jumper ({numref}`the-types`) has a target: a {term}`container` to which the jumper writes a value
at once each time that the {term}`reader` acts on it. A range slider has two targets. A mover has an
effect: a {term}`movement` that the {term}`runtime` executes when the reader acts on the mover.
```

So a slider writes its number at once, wherever the reader drags its thumb, and a button executes a
movement that may take any time.

## The jumpers

This rule exists to fix the arguments of each jumper, so that the compiler can check every jumper
in a source.

````{rule} jumper-signatures
The jumpers have these signatures:

```mtp-sig
(slider NAME TARGET:real
  (from:real)
  (to:real)
  (step:real none)
  (ticks:real none)
  (like control))

(range-slider NAME LOW:real HIGH:real
  (from:real)
  (to:real)
  (step:real none)
  (ticks:real none)
  (like control))

(dial NAME TARGET:modular
  (step:real none)
  (ticks:real none)
  (like control))

(number-field NAME TARGET:real
  (step:(real (> 0)) 1)
  (buttons:bool true)
  (typing:bool true)
  (like control))

(text-field NAME TARGET:string (like control))

(toggle NAME TARGET:bool (like control))

(select NAME TARGET
  (kind:(string (one-of 'menu' 'buttons' 'radio')) 'menu')
  (like control)
  OPTIONS:opt+)

(multi-select NAME TARGET
  (kind:(string (one-of 'menu' 'buttons' 'checkbox')) 'menu')
  (like control)
  OPTIONS:opt+)
```

`TARGET` is the target of the jumper, and `LOW` and `HIGH` are the low target and the high target of
a range slider. `TARGET:modular` is a target whose type is a modular type ({numref}`modular-types`),
written with the head `modular`. The `TARGET` of a select is a container of any type, and the
`TARGET` of a multi-select is a container whose type is a list. `OPTIONS` are the options of the
select or the multi-select.
````

This rule exists to fix where the thumb of a slider and of a dial stands, and at which values it
stops.

```{rule} slider-and-dial
The thumb of a slider stands on a straight track that runs from `from` to `to`
({numref}`jumper-signatures`), and the thumb of a dial on a ring, one full turn of which is the
interval of the modular type of its target ({numref}`modular-types`). The thumb stands at the value
of the target, and the thumb of a slider stands at the nearer end of the track while the target
holds a value outside the track. The thumb of a control with `(step s)` stops only at the values
that are a whole number of s away from the start, which is `from` on a slider and the lower end of
the interval on a dial. The thumb of a control with no `step` stops at every value when the target
is a real, and at each whole number when the target is an int. A `step` or a `ticks` that the
compiler cannot prove to be above 0 is a {term}`compile error`. A `step` that is known when compiling and is no
whole number is a compile error when a target is an int, here and on a number field.
```

So the thumb of `(slider size k (from 0) (to 1) (step 0.25))` stops at 0, 0.25, 0.5, 0.75 and 1, and
the thumb of a dial wraps: it passes from the upper end of the interval to the lower end.
`(slider size k (from 0) (to 1) (step 0))` is a compile error, and so is `(step q)` for a variable
declared `(real q 0.1)`, which a writer may set to 0.

This rule exists so that the number in the middle of a dial fits inside its ring.

```{rule} dial-value
A dial shows the value of its target in the middle of its ring: an int in digits, and a real rounded
to a number of decimals that depends on the length L of the interval of the modular type of the
target ({numref}`modular-types`). There are 3 decimals while L is below 10, 2 from 10 on, 1 from 100
on, and none from 1000 on. A value that rounds to the upper end of the interval is shown as the lower
end. The target itself holds the value that is not rounded.
```

So a dial of an angle shows `102.7` while the angle is 102.6526, and `0.0` while it is 359.99. A dial
of a `(modular real 0 1)` shows `0.283` while its target holds 0.28274.

This rule exists to fix how the reader moves a thumb, and what the control then writes.

```{rule} thumb-moves
A press on the `track` of a slider or on the `ring` of a dial ({numref}`input-names`) moves the
thumb to the value nearest to the pointer at which the thumb stops ({numref}`slider-and-dial`), and
each motion of the pointer from that press to its release moves the thumb again. Each arrow key of
{numref}`control-keys` moves the thumb by one key step: s with `(step s)`, and otherwise 1 when the
target is an int and 1/100 of the length of the track or of the interval when the target is a real.
The control writes the new value of the thumb to its target at each of these moves. A move that
leaves the thumb where it stands writes nothing. An arrow key on a thumb that stands
between two stops moves it to the stop nearest to the value one key step away.
```

This rule exists to fix where a slider and a dial have ticks.

```{rule} slider-ticks
A slider or a dial with `(ticks s)` has a tick at each value that is a whole number of s away from
the start ({numref}`slider-and-dial`). A slider or a dial with no `ticks` has a tick at each value
at which its `(step s)` stops the thumb, and no tick when it has no `step`. The runtime draws the
first 1000 of these ticks, counted from the start.
```

So `(dial turn theta (step 15) (ticks 90))` stops every 15 degrees and has four ticks, and a slider
on an int with neither `step` nor `ticks` has no tick.

This rule exists to specify how the two thumbs of a range slider differ from the thumb of a slider.

```{rule} range-slider
A range slider has two thumbs on one track, the low thumb for its low target and the high thumb for
its high target ({numref}`jumper-signatures`). {numref}`slider-and-dial`, {numref}`thumb-moves` and
{numref}`slider-ticks` hold for a range slider as for a slider, and for each thumb with its target.
The low thumb stops at the value of the high target when the reader moves it past that value, and
the high thumb stops at the value of the low target when the reader moves it past that value. A
press on the track away from both thumbs moves the thumb whose value is nearer to the pointer, and
the low thumb when the pointer is midway between the two. When both thumbs are at
one value, a press on the side of the smaller values moves the low thumb, and one on the side of the
larger values moves the high thumb.
A press on the two thumbs themselves while they stand at one place moves neither of them. A drag from
that press moves the low thumb when it goes towards the `from`, and the high thumb when it goes towards the
`to`, or the other way round when the `from` is above the `to`. The direction counts once the pointer
has reached the next value at which that thumb stops, and the drag moves the same thumb from then
until the release.
```

So no action of the reader on a range slider makes its low target larger than its high target.
Another writer may do so, and each thumb then still stands at the value of its target.

This rule exists to specify when the runtime writes the text that the reader types into a number
field or a text field.

```{rule} typed-commits
The reader commits the text typed into the `box` of a number field or a text field
({numref}`input-names`) with Enter, or by moving the focus out of the `box`. A number field then
writes the number that the text reads as, a ratio such as `1/3` included, and writes nothing for a text
that is no number. A text field writes the text. The `box` then shows the value of the target
({numref}`writes-to-conditions`), and has a red outline for 1500 milliseconds after a commit that
leaves the target with a value other than the committed number or text.

Escape drops the text that is not committed, and the `box` shows the value of the target again. The
arrow keys move the text cursor while the `box` holds text that is not committed.
```

So a number field on `(int n 3 (>= 3) (<= 12))` shows 12, with a red outline, after the reader
types 40 and presses Enter, and the target does not change while the reader types. What a screen
reader is told of such a commit is stated in {numref}`refused-commit-message`.

This rule exists to specify every way in which the reader changes the value of a number field.

```{rule} number-field
A number field shows the value of its target, and the reader changes that value in these ways,
with the inputs of the number field ({numref}`input-names`):

- The reader types a number into the `box` and commits it ({numref}`typed-commits`).
- A press on `minus` subtracts `step` from the value, and a press on `plus` adds it, or ten times
  `step` while Shift is held.
- The up arrow key adds `step` and the down arrow key subtracts it, or ten times `step` while Shift
  is held, while the `box` or the `value` has the focus and holds no text that is not committed.
- A drag on the `scrub`, or on the `value` that is underlined, adds `step` for every 4 CSS pixels that the pointer has moved to the right
  of its press, or subtracts it for every 4 pixels to the left, and ten times `step` while Shift is
  held.

A number field whose target holds `none`, or whose containers hold different numbers, shows nothing, and
these ways then count from 0. The value of a number field with `(buttons false)` and `(typing false)` has a dotted underline. The
mouse wheel does not change the value of a number field.
```

So the reader may still scrub a number field that has neither buttons nor a box, and the underline
is the sign of it.

This rule exists to specify how the reader changes the string of a text field.

```{rule} text-field
A text field shows the string of its target in its `box`, and the reader changes that string by
typing into the `box` and committing the text ({numref}`typed-commits`).
```

This rule exists to specify what a toggle shows and what a click on it writes.

```{rule} toggle
A toggle shows a checkbox, its `box` ({numref}`input-names`). The checkbox is checked while the
target holds `true`. A click on the checkbox writes `false` to the target when every container that
the target stands for ({numref}`target-containers`) holds `true`, and writes `true` otherwise.
```

So a toggle holds no value of its own, and always shows the current value of its target.

This rule exists to specify how the options of a select are written, and how the compiler checks
their values.

```{rule} select-options
Each option of a select or a multi-select is a form `(opt V L)` in its body, with a value V and a
label L, a string, which may be left out. The page shows an option by its label, or by its value
when it has no label. The type of each V must be a {term}`subtype` of the type of the target, or of
its item type in a multi-select. A V known when compiling that breaks a condition of that type is a
compile error.
```

So with `(int m 1 (>= 0) (<= 3))`, `(select pick m (opt 1) (opt 5))` is a compile error, and so is
`(select pick m (opt 'one'))`.

This rule exists to specify what a select writes and which option it shows as chosen.

```{rule} select-choice
A select writes the value of an option to its target at once when the reader chooses that option. A
select shows an option as chosen while the target holds the value of that option, and shows no
option as chosen while the target holds the value of none.
```

This rule exists to fix the ways in which the runtime may draw a select and a multi-select.

```{rule} select-kinds
The named argument `kind` ({numref}`jumper-signatures`) sets how the runtime draws a select or a
multi-select:

- `'menu'`: a button that shows the chosen options, or the label of the control when none is chosen,
  and that opens the list of all the options
- `'buttons'`: a row of connected buttons, one for each option
- `'radio'`, on a select only: one option on each line, with a round mark
- `'checkbox'`, on a multi-select only: one option on each line, with a checkbox.
```

This rule exists so that the list that a multi-select writes has one order, whatever order the
reader chose in.

```{rule} multi-select
A multi-select shows an option as chosen while the list that its target holds has the value of that
option. A multi-select writes a new list to its target when the reader chooses an option: the old
list with the value of the option added when the list does not have it, and removed otherwise. The
new list holds the values of the chosen options first, in the order of the options in the source,
and then every value of the old list that is the value of no option, in the order of the old list.
```

So the list may hold any number of options, none included. A value that is no option, which another
writer may have put in the list, is shown as nothing chosen and stays in the list.

This rule exists to specify what a jumper shows and writes when its target stands for several
containers, which may hold different values.

```{rule} jumpers-on-several-containers
A jumper whose target stands for several containers ({numref}`target-containers`) shows their value
while they all hold values that are equal, and shows the following while they do not:

- a slider, a range slider and a dial: no thumb for that target, and no value in the middle of a
  dial. An arrow key then moves the thumb from the start ({numref}`slider-and-dial`)
- a number field and a text field: nothing
- a toggle: a checkbox that is neither checked nor empty
- a select and a multi-select: no option as chosen.

A jumper writes each value to every container that its target stands for. A multi-select whose
containers hold different lists adds the value of the option that the reader chooses to each list
that does not have it, and removes it from none.
```

For example:

```mtp
(string mean 'arithmetic')
(select means mean (label 'mean') (kind 'buttons')
  (opt 'arithmetic' $'\frac{a+b}{2}')
  (opt 'geometric' $'\sqrt{ab}')
  (opt 'harmonic'))

(list[string] curves {'circle'})
(multi-select shown curves (label 'curves') (kind 'checkbox')
  (opt 'circle') (opt 'ellipse') (opt 'parabola') (opt 'hyperbola'))

(real k 0.5)
(slider size k (from 0) (to 1) (label 'k'))
(angle theta 0)
(dial turn theta (step 15))
(int n 3 (>= 3) (<= 12))
(number-field sides n (label 'sides'))
```

## The movers

This rule exists to fix the arguments of each mover, so that the compiler can check every mover in
a source.

````{rule} mover-signatures
The movers have these signatures:

```mtp-sig
(button NAME EFFECT:movement (like control))

(play NAME EFFECT:movement
  (buttons:bool false)
  (rest:nonneg 0)
  (labels LABELS:string+)
  (like control))

(stepper NAME EFFECT:movement (like control))
```

`EFFECT` is the effect of the mover ({numref}`jumpers-and-movers`). What the reader does with a play
and a stepper, and what `buttons`, `rest` and `labels` do, is defined in {doc}`time`. The value of
`buttons` must be known when compiling ({numref}`known-when-compiling`).
````

This rule exists to fix what a press on a button does.

```{rule} button-press
A press on a button triggers the button, and the runtime executes its effect
({numref}`mover-signatures`) from the start.
```

So a press on the button below moves `k` to 1 over 2 seconds, and a second press during those 2
seconds starts the movement again ({numref}`cancelled-writers`).

```mtp
(real k 0)
(button b (move k (to 1) (duration 2)) (label 'go'))
```

### The steps of a play and a stepper

This rule exists to define the steps through which a play and a stepper go.

```{rule} movement-steps
The steps of the effect of a play or a stepper ({numref}`mover-signatures`) are the members of one
round of the effect ({numref}`group-rounds`), in order, when the effect is a {term}`movement group`
whose members after the first all have the lag 1. Every other effect is one step. A movement
group with no members is one step, which lasts 0 seconds.
```

So `(play p (in-order grow (wait 1) shrink))` has three steps, since every member of an `in-order`
after the first has the lag 1 ({numref}`sugar-rewrites`), and `(play p (at-once grow shrink))` has
one. A member that is a movement group is one step ({numref}`animation-step`). The effect
`(fade-in c)` of an {term}`animation` `fade-in` has the steps of the body of `fade-in`, since the
expand step replaces it with that body ({numref}`animation-movements`).

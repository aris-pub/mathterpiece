# Controls

This page defines the signature of each {term}`control` ({ref}`signatures`) and what each one
writes.

## What every control takes

This rule exists so that every control takes the same common arguments, which the signatures below
then need not repeat.

````{rule} control-arguments
Every control takes these arguments, which the signatures below write as `(like control)`:

```mtp-sig
(control
  (label:string '')
  (active:bool true)
  (in VIEWS:view+)
  (priority:(int (>= 1) (<= 1000)) 500)
  (doc:string '')
  CONDITIONS:bool*)
```

`label` is the text shown with the control. `VIEWS` are the views that the control belongs to
({numref}`listeners-in-views`). `CONDITIONS` are the {term}`guards <guard>` of the control
({numref}`writer-guards`).
````

## Jumpers and movers

This rule exists to separate the controls that write to a container directly from those that play
a movement, since the runtime handles the two kinds differently.

```{rule} jumpers-and-movers
A control is a `jumper` or a `mover` ({numref}`the-types`). A jumper names one {term}`container`,
its target, and writes a value to it by a jump each time the {term}`reader` acts on it, with no
{term}`movement`. A mover takes a movement, its effect, and plays it when the reader acts on it.
```

So a slider writes its number at once, wherever the reader drags its thumb, and a button plays a
movement that may take any time.

## The jumpers

This rule exists to fix the arguments of each jumper, so that the compiler can check every control
in a source.

````{rule} jumper-signatures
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

`TARGET:modular` is a target whose type is a modular type, written with the head `modular`. The
`TARGET` of a select is a container of any type, and the `TARGET` of a multi-select is a container
whose type is a list.
````

This rule exists so that the runtime draws and handles a slider and a dial the same way, apart from
wrapping.

```{rule} slider-and-dial
A slider and a dial are one control on two kinds of number. The thumb of a slider runs along a
straight track from `from` to `to`. The thumb of a dial runs around a ring, one full turn covering
the interval of its modular type, so it wraps. On both:

- The reader clicks on the track or the ring to move the thumb there, drags the thumb, or steps it
  with the arrow keys.
- A `step` or a `ticks` that is 0 or below is a {term}`compile error`.
- The thumb of a control with `(step s)` stops every s from the start, and an arrow key moves it one
  step. The thumb of a control with no `step` moves smoothly when the target is a real, an arrow key
  moving it 1/100 of the range, and stops at each whole number when the target is an int.
- A control with `(ticks s)` has a tick every s from the start. A control with no `ticks` has a tick
  at each step, and none when there is no step.
- A slider or a dial with no `(priority …)` has the priority 700 while the reader holds its thumb,
  and the priority of {numref}`control-arguments` at every other moment.

A slider or a dial whose target stands for several containers ({numref}`target-containers`) shows
no thumb, and a dial no value, while they hold different values, and shows their value while they
all hold the same one. A value that the reader sets is written to each of them, and the control
then shows it.
```

This rule exists to specify how the runtime keeps the two values of a range slider in order.

```{rule} range-slider
A range slider has two thumbs on one straight track and writes to `LOW` and `HIGH`. A thumb dragged
into the other stops there, so `LOW` is never above `HIGH`. A press on the track away from both
thumbs moves the nearer one there. The thumb of a `LOW` or a `HIGH` that stands for several
containers ({numref}`target-containers`) works as the thumb of a slider does
({numref}`slider-and-dial`): it is not shown while they hold different values.
```

This rule exists to specify every way in which the reader changes a number field, and when the
runtime writes the value.

```{rule} number-field
A number field shows the value of its target. The reader changes it by typing, by the − and +
buttons, by the up and down arrow keys, which add or subtract the step, or ten steps with Shift, or
by dragging sideways on its label (scrubbing), one step every few pixels. The mouse wheel does not
change it.

- `(buttons false)` leaves out the buttons, and `(typing false)` turns typing off and shows the
  value as plain text. The value of a field with both has a dotted underline, since the reader may
  still scrub it.
- A typed value is written only when the reader commits it, with Enter, with Tab or by leaving the
  field.
- A committed value is written by {numref}`writes-to-conditions`. The field shows the value of the
  target, and its box shows a red outline for a moment, when the committed value is refused or
  brought into range.
- A number field whose target stands for several containers ({numref}`target-containers`) is empty
  while they hold different values, and shows their value while they all hold the same one. A
  committed value is written to each of them, and the field then shows it.
```

This rule exists to specify when the runtime writes the text of a text field, and what it shows
when the text is refused.

```{rule} text-field
A text field shows the string of its target. A typed string is written only when committed, as in
a number field, and a string that breaks the conditions of the target is not written, with a red
outline on the box for a moment. The arrow keys move the text cursor, as in any text box, while a
number field or a text field holds typed text that is not committed, and Escape drops that text and
shows the value of the target again. A text field whose target stands for several containers
({numref}`target-containers`) is empty while they hold different strings, and a committed string is
written to each of them, as in a number field.
```

This rule exists to specify what a toggle writes, and that it always shows the current value of
its target.

```{rule} toggle
A toggle shows a checkbox with the value of its target and its label, and a click writes
`(not TARGET)`. It holds no value of its own, so it always shows the current value of the target.
```

This rule exists to specify how the options of a select are written, and how the compiler checks
their values.

```{rule} select-options
The body of a select is its options. `(opt V L?)` is the value V with an optional label L, a
string, and an option without one shows its value. Each V must be of a {term}`subtype` of the type
of the target, or, in a multi-select, of its item type.

Choosing an option writes it to the target at once. No option is shown chosen when the target holds
the value of no option. No option of a select whose target stands for several containers
({numref}`target-containers`) is shown chosen while they hold different values, and the chosen
option is written to each of them.
```

This rule exists to fix the ways in which the runtime may draw a select.

```{rule} select-kinds
`kind` sets how a select is drawn:

- `'menu'`: a button that shows the chosen option, or the label of the control when none is chosen,
  and that opens the list of all the options
- `'buttons'`: a row of connected buttons
- `'radio'`: one option on each line, with a round mark.

A multi-select has `'menu'`, `'buttons'` and `'checkbox'`, which is one checkbox for each option.
```

This rule exists so that the list that a multi-select writes has one order, whatever order the
reader chose in.

```{rule} multi-select
Choosing an option of a multi-select adds its value to the target list, and choosing it again
removes it. The list keeps the order of the options in the source, and may hold any number of them,
none included. A value in the list that is no option, which another writer may have put there, is
shown as nothing chosen, and stays in the list after the chosen options. No option of a multi-select
whose target stands for several containers ({numref}`target-containers`) is shown chosen while they
hold different lists, and choosing an option adds it to each of their lists that does not hold it,
in the order stated above. Each container keeps every other value that it held.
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

This rule exists to fix the arguments of each mover, so that the compiler can check every control
in a source.

````{rule} mover-signatures
```mtp-sig
(button NAME EFFECT:movement (like control))

(play NAME EFFECT:movement
  (buttons:bool false)
  (rest:nonneg 0)
  (labels LABELS:string+)
  (like control))

(stepper NAME EFFECT:movement (like control))
```

A press of a button plays its effect from the start. A play plays its effect and lets the reader
scrub it, and a stepper goes through its steps one at a time ({doc}`time`).
````

```mtp
(real k 0)
(button b (move k (to 1) (duration 2)) (label 'go'))
```

### The steps of a play and a stepper

This rule exists to define the steps through which a play and a stepper go.

```{rule} movement-steps
The steps of the effect of a play or a stepper ({numref}`mover-signatures`) are the members of one
round of the effect, in order, when the effect is a {term}`movement group` whose members after the
first all have the lag 1. Every other effect is one step.
```

So `(play p (in-order grow (wait 1) shrink))` has three steps, since every member of an `in-order`
after the first has the lag 1 ({numref}`sugar-rewrites`), and `(play p (at-once grow shrink))` has
one. A member that is a movement group is one step ({numref}`animation-step`). The effect
`(fade-in c)` of an {term}`animation` `fade-in` has the steps of the body of `fade-in`, since the
expand step replaces it with that body ({numref}`animation-movements`).

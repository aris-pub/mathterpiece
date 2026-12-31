# `control`

What the controls have in common. The reader changes a figure with controls: sliders, buttons, menus and so on. Every one of them takes the arguments on this page.

```mtp-sig
(control
  (label:string '')
  (active:bool true)
  (in VIEWS:view+)
  (priority:(int (>= 1) (<= 1000)) 500)
  (doc:string '')
  CONDITIONS:bool*)
```

## Example

```{mtp-example}
:title: Example 1
(real a 0.5 (>= 0) (<= 1))
(bool on true)
(slider s a (from 0) (to 1)
    (label 'a') (active on))
(toggle t on (label 'the slider works'))
```

## Arguments

```{mtp-arguments} control
label: The text that the page shows with the control. Screen readers read it too.
active: While this is false, the reader cannot use the control.
in: The views to which the control belongs, such as `(in v)`.
priority: Which of two writers wins when both write to one variable at one moment: the one with the higher number.
CONDITIONS: Conditions at the end, such as `(<= a b)`. The control never writes a value that breaks one of them.
```

## Nice examples

```{mtp-example}
:title: A condition on a slider
(real a 2)
(real b 5)
(scene s
  (line_ (from [0 0]) (to [10 0])
      (stroke #'silver') (stroke-width 4))
  (line_ (from [a 0]) (to [b 0])
      (stroke #'mediumslateblue')
      (stroke-width 12)))
(canvas v (x 0) (y -1) (width 10) (height 2) s)
(slider left a (from 0) (to 10)
    (label 'left') (<= a (- b 1)))
(slider right b (from 0) (to 10)
    (label 'right') (>= b (+ a 1)))
```

```{mtp-example}
:title: Buttons that take turns
(int step 0 (>= 0) (<= 2))
(real h 1 (>= 0))
(scene s
  (rect r (width 1) (height h)
      (fill #'seagreen')))
(canvas v (x -2) (y -2)
    (width 4) (height 4) s)
(button first (at-once (jump step 1)
    (move h (to 3) (duration 0.5)))
    (label 'grow') (active (!= step 1)))
(button second (at-once (jump step 2)
    (move h (to 1) (duration 0.5)))
    (label 'shrink') (active (= step 1)))
```

## See also

{doc}`slider`, {doc}`button`, {doc}`toggle`, {doc}`select`, {doc}`play` and {doc}`stepper`, and in the specification {ref}`what the controls share <spec:control-arguments>`.

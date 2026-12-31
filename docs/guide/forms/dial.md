# `dial`

A thumb on a ring, with which the reader sets a number that starts again after a full turn, such as an angle.

```{mtp-signature} dial
```

## Example

```{mtp-example}
:title: Example 1
(angle a 40)
(dial d a (label 'angle'))
```

## Arguments

```{mtp-arguments} dial
TARGET: The number that the dial sets: an `angle`, or another number of a type such as `(modular int 0 12)`.
step: The distance between two values at which the thumb stops. With `none`, it stops everywhere, or at whole numbers for an `int`.
ticks: The distance between two ticks. With `none`, there is a tick at each stop of `step`.
```

## Nice examples

```{mtp-example}
:title: A compass
(angle a 60)
(scene s
  (circle_ (r 1.2) (fill #'ivory')
      (stroke #'gray'))
  (foreach k 12
    (line_ (from (polar 1.05 (* 30 k)))
        (to (polar 1.2 (* 30 k)))
        (stroke #'gray')))
  (group needle (rotate (unwrap a))
    (triangle_ (a [0.95 0]) (b [0 0.12])
        (c [0 -0.12]) (fill #'crimson'))
    (triangle_ (a [-0.95 0]) (b [0 0.12])
        (c [0 -0.12]) (fill #'steelblue'))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6) s)
(dial turn a (step 15) (label 'direction'))
```

```{mtp-example}
:title: A week that goes around
((modular int 0 7) day 2)
(list days const@{'Monday' 'Tuesday'
  'Wednesday' 'Thursday' 'Friday' 'Saturday'
  'Sunday'})
(dial d day (label 'day'))
(readout r (or? days[(unwrap day)] ''))
```

## See also

{doc}`slider`, and in the specification {ref}`sliders and dials <spec:slider-and-dial>`.

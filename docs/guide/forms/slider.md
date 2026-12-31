# `slider`

A thumb on a track, with which the reader sets a number.

```{mtp-signature} slider
```

## Example

```{mtp-example}
:title: Example 1
(real a 3)
(slider s a (from 0) (to 10) (label 'a'))
(readout r f'{a:.1f}')
```

## Arguments

```{mtp-arguments} slider
TARGET: The number that the slider sets: a variable, or an attribute such as `c.r`.
from: The value at the left end.
to: The value at the right end.
step: The distance between two values at which the thumb stops. With `none`, it stops everywhere, or at whole numbers for an `int`.
ticks: The distance between two ticks. With `none`, there is a tick at each stop of `step`.
```

## Nice examples

```{mtp-example}
:title: A slider for the time of day
(real t 7)
(scene s
  (circle_ (pos (polar 2 (- 270 (* 15 t))))
      (r 0.35) (fill #'gold'))
  (circle_ (pos (polar 2 (- 90 (* 15 t))))
      (r 0.25) (fill #'silver'))
  (rect_ (y -1.5) (width 6) (height 3)
      (fill #'seagreen')))
(canvas v (x -3) (y -1)
    (width 6) (height 4) s)
(slider hour t (from 0) (to 24) (step 0.5)
    (ticks 6) (label 'hour'))
```

```{mtp-example}
:title: How many sides
(int n 5 (>= 3) (<= 12))
(scene s
  (foreach k 9
    (polygon_ (fill none)
        (stroke #'mediumslateblue')
        (points (map (range 0 n)
          (fn i (polar (/ (+ k 1) 9)
            (+ (* 4 k)
               (/ (* 360 i) n)))))))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider sides n (from 3) (to 12)
    (label 'sides'))
```

## See also

{doc}`range-slider`, {doc}`dial` and {doc}`number-field`, and in the specification {ref}`sliders and dials <spec:slider-and-dial>`.

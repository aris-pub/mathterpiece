# `range-slider`

Two thumbs on one track, with which the reader sets the two ends of an interval.

```{mtp-signature} range-slider
```

## Example

```{mtp-example}
:title: Example 1
(real lo 2)
(real hi 6)
(range-slider s lo hi (from 0) (to 10)
    (label 'interval'))
(readout r f'{lo:.1f} to {hi:.1f}')
```

## Arguments

```{mtp-arguments} range-slider
LOW: The number that the left thumb sets.
HIGH: The number that the right thumb sets. Neither thumb passes the other.
from: The value at the left end of the track.
to: The value at the right end.
step: The distance between two values at which a thumb stops. With `none`, it stops everywhere, or at whole numbers for an `int`.
ticks: The distance between two ticks. With `none`, there is a tick at each stop of `step`.
```

## Nice examples

```{mtp-example}
:title: The area under a curve
(real a -0.5)
(real b 1.2)
(func f ((real x)) (exp (- (* x x))))
(scene s
  (polygon area (fill #'mediumslateblue')
      (points (joined {[a 0]}
        (map (range a b (num 40))
          (fn x [x (f x)]))
        {[b 0]})))
  (polyline graph (stroke #'gray')
      (stroke-width 2)
      (points (map (range -2 2 (num 80))
                (fn x [x (f x)])))))
(canvas v (x -2) (y -0.3)
    (width 4) (height 1.6) s)
(range-slider ends a b (from -2) (to 2)
    (label 'from a to b'))
```

```{mtp-example}
:title: Sift the numbers
(int lo 20)
(int hi 60)
(scene s
  (foreach k 100
    (rect_ (x (mod k 10))
        (y (- (floor (/ k 10))))
        (width 0.85) (height 0.85)
        (fill (if (and (>= k lo) (<= k hi))
                  #'orange' #'gainsboro')))))
(canvas v s)
(range-slider keep lo hi (from 0) (to 99)
    (label 'keep'))
```

## See also

{doc}`slider` and {doc}`number-field`, and in the specification {ref}`range sliders <spec:range-slider>`.

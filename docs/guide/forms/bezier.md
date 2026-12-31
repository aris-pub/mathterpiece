# `bezier`

A Bézier curve from one point to another, bent by one or two controls.

```{mtp-signature} bezier
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (bezier b (from [0 0]) (to [3 0])
      (controls {[1 2] [2 -2]})
      (stroke #'mediumslateblue')))
(canvas v s)
```

## Arguments

```{mtp-arguments} bezier
from: The point at which the curve starts.
to: The point at which it ends.
controls: One control for a quadratic curve, or two for a cubic one.
```

## Nice examples

```{mtp-example}
:title: A heart and its mirror
(scene s
  (foreach side {1 -1}
    (bezier_ (from [0 -1]) (to [0 0.5])
        (controls {[1.9 0.2] [0.7 1.6]})
        (scale-x side)
        (stroke #'crimson')
        (stroke-width 8)
        (line-cap 'round'))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6) s)
```

```{mtp-example}
:title: A bundle of curves
(scene s
  (circle p (pos [0.4 1]) (r 0.08)
      (fill #'crimson'))
  (foreach k 25
    (bezier_ (from [-1 0]) (to [1 0])
        (controls {(* (- (/ k 12) 1)
                      p.pos)})
        (stroke (mix #'seagreen'
                     #'dodgerblue'
                     (/ k 24)))
        (pointer-events false))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6)
  s (on-drag p p.pos))
```

## See also

{doc}`line`, {doc}`polyline` and {doc}`arc`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

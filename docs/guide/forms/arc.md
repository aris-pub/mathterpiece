# `arc`

A part of the circle of radius r around (x, y), from one angle to another.

```{mtp-signature} arc
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (arc a (r 1) (from 0) (to 120)
      (stroke #'mediumslateblue')))
(canvas v s)
```

## Arguments

```{mtp-arguments} arc
r: The radius of the circle.
from: The angle at which the arc starts, in degrees.
to: The angle at which the arc ends, in degrees. The arc runs counterclockwise when it is larger than `from`.
x, y: The center of the circle. `(pos [1 2])` sets both.
```

## Nice examples

```{mtp-example}
:title: A rainbow
(scene s
  (foreach k 7
    (arc_ (r (- 1 (* 0.09 k)))
        (from 180) (to 0)
        (stroke {#'crimson' #'darkorange'
                 #'gold' #'seagreen'
                 #'dodgerblue' #'mediumblue'
                 #'darkviolet'}[k])
        (stroke-width 9))))
(canvas v (x -1.1) (y -0.1)
    (width 2.2) (height 1.25) s)
```

```{mtp-example}
:title: Arcs that turn past each other
(real t 1)
(scene s
  (foreach k 9
    (arc_ (r (* 0.11 (+ k 1)))
        (from (* 40 k t))
        (to (+ 250 (* 40 k t)))
        (stroke (mix #'mediumslateblue'
                     #'crimson' (/ k 8)))
        (stroke-width 5)
        (line-cap 'round'))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider turn t (from 0) (to 9)
    (label 'turn'))
```

## See also

{doc}`ring`, {doc}`circle` and {doc}`line`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

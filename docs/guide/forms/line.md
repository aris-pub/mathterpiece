# `line`

A line segment from one point to another.

```{mtp-signature} line
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (line l (from [0 0]) (to [2 1])
      (stroke #'mediumslateblue')))
(canvas v s)
```

## Arguments

```{mtp-arguments} line
from: The point at which the line starts.
to: The point at which it ends.
```

## Nice examples

```{mtp-example}
:title: Curves made of lines
(scene s
  (foreach q 4
    (group_ (rotate (* 90 q))
      (foreach k 21
        (line_ (from [(/ k 20) 0])
            (to [0 (- 1 (/ k 20))])
            (stroke #'mediumslateblue'))))))
(canvas v s)
```

```{mtp-example}
:title: Arrows that point at a dot
(scene s
  (circle p (pos [0.3 0.4]) (r 0.09)
      (fill #'crimson'))
  (foreach i 9
    (foreach j 9
      (let ((a [(- (/ i 4) 1) (- (/ j 4) 1)])
            (d (- p.pos a)))
        (line_ (from a) (stroke #'steelblue')
            (to (+ a (polar 0.18
                       (or? d.arg 0))))
            (stroke-width 1.5)
            (head-end 'dart')
            (pointer-events false))))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6)
  s (on-drag p p.pos))
```

## See also

{doc}`polyline`, {doc}`bezier` and {doc}`arc`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

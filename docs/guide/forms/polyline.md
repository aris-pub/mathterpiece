# `polyline`

A path of line segments through a list of points, open at both ends.

```{mtp-signature} polyline
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (polyline p (points {[0 0] [1 1] [2 0] [3 1]})
      (stroke #'mediumslateblue')))
(canvas v s)
```

## Arguments

```{mtp-arguments} polyline
points: The points, in the order of the path.
```

## Nice examples

```{mtp-example}
:title: Roses
(int n 5 (>= 1) (<= 9))
(scene s
  (polyline rose (stroke #'crimson')
      (points (map (range 0 360 (num 361))
                (fn a (* (cosd (* n a))
                         (polar 1 a)))))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider petals n (from 1) (to 9)
    (label 'n'))
```

```{mtp-example}
:title: A wheel inside a ring
(scene s
  (polyline path (stroke #'mediumslateblue')
      (line-join 'round')
      (points (map (range 0 1080 (num 721))
                (fn a (+ (polar 0.6 a)
                         (polar 0.5
                           (* -5/3 a))))))))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(play draw
    (move path.drawn (from 0) (to 1)
      (duration 6))
    (label 'draw'))
```

## See also

{doc}`polygon`, {doc}`line` and {doc}`bezier`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

# `ellipse`

An ellipse with its center at (x, y) and radii rx across and ry up.

```{mtp-signature} ellipse
```

## Example

```{mtp-example}
:title: Example 1
(scene s (ellipse e (rx 2) (ry 1)))
(canvas v s)
```

## Arguments

```{mtp-arguments} ellipse
rx, ry: The radius across, and the radius up.
x, y: The center. `(pos [1 2])` sets both.
```

## Nice examples

```{mtp-example}
:title: A turning globe
(real turn 0 (>= 0) (<= 15))
(scene s
  (circle_ (fill #'aliceblue')
      (stroke #'steelblue'))
  (foreach k 12
    (ellipse_ (fill none)
        (stroke #'steelblue')
        (rx (abs (sind (+ turn (* 15 k)))))
        (ry 1))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(play spin
    (in-order (rounds none)
      (move turn (from 0) (to 15)
        (duration 1.5)))
    (label 'spin'))
```

```{mtp-example}
:title: Thirty-six ellipses
(real b 0.45 (>= 0) (<= 1))
(scene s
  (foreach k 36
    (ellipse_ (rx 1) (ry b) (rotate (* 5 k))
        (fill none) (stroke-opacity 0.6)
        (stroke #'mediumslateblue'))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider up b (from 0) (to 1) (label 'ry'))
```

## See also

{doc}`circle`, {doc}`arc` and {doc}`ring`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

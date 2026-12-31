# `polygon`

The region inside a closed path through a list of points.

```{mtp-signature} polygon
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (polygon p (points {[0 0] [2 0] [3 1] [1 2]})))
(canvas v s)
```

## Arguments

```{mtp-arguments} polygon
points: The corners, in the order of the path. The last one is joined to the first.
```

## Nice examples

```{mtp-example}
:title: Stars
(int n 7 (>= 3) (<= 15))
(int k 3 (>= 1) (<= 7))
(scene s
  (polygon star (fill #'orange')
      (fill-opacity 0.35)
      (stroke #'crimson') (stroke-width 2)
      (line-join 'round')
      (points (map (range 0 n)
                (fn i (polar 1
                  (+ 90 (/ (* 360 k i)
                           n))))))))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(slider corners n (from 3) (to 15)
    (label 'corners'))
(slider jump-by k (from 1) (to 7)
    (label 'step'))
```

```{mtp-example}
:title: A drop that wobbles
(real t 0)
(scene s
  (polygon drop (fill #'mediumslateblue')
      (points (map (range 0 360 (gap 4))
        (fn a (polar
          (+ 1 (* 0.12 (sind (+ t (* 3 a))))
             (* 0.08 (sind (- (* 5 a)
                              (* 2 t)))))
          a))))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6) s)
(play run
    (in-order (rounds none)
      (move t (from 0) (to 360)
        (duration 4)))
    (label 'wobble'))
```

## See also

{doc}`polyline`, {doc}`triangle` and {doc}`rect`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

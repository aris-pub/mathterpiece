# `ring`

The region between two circles around (x, y), or a part of it between two angles.

```{mtp-signature} ring
```

## Example

```{mtp-example}
:title: Example 1
(scene s (ring r (r 1) (width 0.4)))
(canvas v s)
```

## Arguments

```{mtp-arguments} ring
r: The radius of the outer circle.
width: The distance between the two circles. With a width of `r` or more, the region reaches the center.
from: The angle at which the region starts, in degrees.
to: The angle at which the region ends, in degrees.
x, y: The center of both circles. `(pos [1 2])` sets both.
```

## Nice examples

```{mtp-example}
:title: A twisted checkerboard
(real twist 7)
(scene s
  (foreach i 6
    (foreach j 12
      (ring_ (r (/ (+ i 1) 6)) (width 1/6)
          (from (+ (* 30 j) (* twist i)
                   (* 15 (mod i 2))))
          (to (+ (* 30 j) (* twist i)
                 (* 15 (mod i 2)) 15))
          (fill #'mediumslateblue')))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider by twist (from -30) (to 30)
    (label 'twist'))
```

```{mtp-example}
:title: A shell of wedges
(scene s
  (foreach k 24
    (let ((size (+ 0.25 (* 0.032 k))))
      (ring_ (r size) (width size)
          (from (* 15 k)) (to (* 15 (+ k 1)))
          (fill (mix #'gold' #'crimson'
                     (/ k 23)))))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
```

## See also

{doc}`arc` and {doc}`circle`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

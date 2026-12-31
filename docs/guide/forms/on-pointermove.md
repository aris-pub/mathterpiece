# `on-pointermove`

Changes a value while the pointer moves over a shape, or over the whole canvas, without a press.

```{mtp-signature} on-pointermove
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (r 0.2)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-pointermove c.pos))
```

## Arguments

```{mtp-arguments} on-pointermove
SOURCE: The shape or the group. Left out, the whole canvas.
MOVEMENT: What changes: a point, or a {doc}`move` with no duration, which can read the pointer with `(as p)`.
stop-propagation: With `true`, a motion over the shape is not one over the groups that hold it, nor over the canvas.
```

## Nice examples

```{mtp-example}
:title: Everyone looks at you
(point p [0.5 0.5])
(scene s
  (foreach i 4
    (foreach j 3
      (let ((c [i j]) (d (- p c)))
        (circle_ (pos c) (r 0.4)
            (fill #'white')
            (stroke #'gray'))
        (circle_ (r 0.16)
            (pos (+ c (polar 0.2
                        (or? d.arg 0)))))))))
(canvas v (x -0.6) (y -0.6)
    (width 4.2) (height 3.2)
  s (on-pointermove p))
```

```{mtp-example}
:title: Fields of dots
(point p [2 2])
(scene s
  (foreach i 14
    (foreach j 14
      (circle_ (pos [(/ i 3) (/ j 3)])
          (r (+ 0.03 (* 0.13 (exp (- (dist p
                  [(/ i 3) (/ j 3)]))))))
          (fill #'mediumslateblue')))))
(canvas v (x -0.3) (y -0.3)
    (width 5) (height 5)
  s (on-pointermove p))
```

## See also

{doc}`on-enter` and {doc}`on-drag`, and in the specification {ref}`what triggers each listener <spec:listener-triggers>`.

# `triangle`

A triangle with the corners a, b and c.

```{mtp-signature} triangle
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (triangle t (a [0 0]) (b [2 0]) (c [1 1.5])))
(canvas v s)
```

## Arguments

```{mtp-arguments} triangle
a: The first corner.
b: The second corner.
c: The third corner.
```

## Nice examples

```{mtp-example}
:title: A kaleidoscope
(scene s
  (circle p (pos [0.2 0.9]) (r 0.06)
      (fill #'crimson'))
  (foreach k 12
    (let ((q p.pos) (turn (* 30 k)))
      (triangle_ (a [0 0]) (b (polar 1 turn))
          (c (polar q.mod
               (+ turn (or? (unwrap q.arg)
                        0))))
          (fill #'mediumslateblue')
          (fill-opacity 0.25)
          (stroke #'mediumslateblue')
          (pointer-events false)))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6)
  s (on-drag p p.pos))
```

```{mtp-example}
:title: Triangles inside triangles
(real turn 10 (>= 0) (<= 60))
(real f (or? (/ 0.5 (cosd (- 60 turn))) 1))
(scene s
  (foreach k 20
    (triangle_ (a (polar 1 90))
        (b (polar 1 210)) (c (polar 1 330))
        (rotate (* turn k))
        (scale-x (^ f k)) (scale-y (^ f k))
        (fill (if (= (mod k 2) 0)
                  #'seagreen'
                  #'honeydew')))))
(canvas v (x -1.1) (y -0.8)
    (width 2.2) (height 2) s)
(slider by turn (from 0) (to 60)
    (label 'rotate'))
```

## See also

{doc}`polygon` and {doc}`rect`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

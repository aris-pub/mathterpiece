# `circle`

A circle with its center at (x, y) and radius r.

```{mtp-signature} circle
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (r 1)))
(canvas v s)
```

## Arguments

```{mtp-arguments} circle
r: The radius.
x, y: The center. `(pos [1 2])` sets both.
```

## Nice examples

```{mtp-example}
:title: Circles through one point
(scene s
  (circle p (pos [1 0]) (r 0.1) (fill #'crimson'))
  (foreach k 48
    (circle_ (pos (polar 1 (* 7.5 k)))
        (r (dist p.pos (polar 1 (* 7.5 k))))
        (fill #'mediumslateblue')
        (fill-opacity 0.03)
        (stroke #'mediumslateblue')
        (stroke-opacity 0.5)
        (pointer-events false))))
(canvas v (x -3.4) (y -2.8)
    (width 5.6) (height 5.6)
  s
  (on-drag p p.pos))
```

```{mtp-example}
:title: Progress rings
(real t 0.8 (>= 0) (<= 1))
(scene s
  (foreach k 3
    (let ((size (- 1 (* 0.27 k)))
          (c (mix #'crimson' #'orange'
                  (* 0.5 k))))
      (circle_ (r size) (fill none) (stroke c)
          (stroke-width 20) (stroke-opacity 0.2))
      (circle_ (r size) (fill none) (stroke c)
          (stroke-width 20) (line-cap 'round')
          (drawn (* t (- 1 (* 0.2 k))))
          (scale-y -1) (rotate 90)))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6) s)
(slider share t (from 0) (to 1) (label 'done'))
```

```{mtp-example}
:title: Two fans of dashes
(real apart 0.12 (>= 0) (<= 0.4))
(scene s
  (circle_ (x (- apart)) (r 0.5) (fill none)
      (stroke #'mediumslateblue')
      (stroke-width 100) (dash {3 3}))
  (circle_ (x apart) (r 0.5) (fill none)
      (stroke #'mediumslateblue')
      (stroke-width 100) (dash {3 3})))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(slider d apart (from 0) (to 0.4)
    (label 'apart'))
```

## See also

{doc}`ellipse`, {doc}`arc` and {doc}`ring`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

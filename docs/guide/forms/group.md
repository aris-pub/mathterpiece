# `group`

Several shapes that are moved, turned, clipped or styled together.

```{mtp-signature} group
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (group g (rotate 45)
    (rect_ (width 2) (height 1))
    (circle_ (y 1) (r 0.5))))
(canvas v s)
```

## Arguments

```{mtp-arguments} group
defaults: Values for the attributes of the members, such as `(defaults (fill none) (stroke-width 2))`. A member that sets one of them itself keeps its own.
clip: A shape, such as `(clip (circle_ (r 1)))`. The members are drawn only inside it, and it is not drawn itself.
fixed-size: With `true`, one unit inside the group is one pixel, whatever the canvas shows.
MEMBERS: The shapes and groups in the group. The first one is drawn at the bottom.
```

A read of an attribute that the group does not have is a list of those of its members: with two circles in `g`, `g.r` is a list of two radii, and a movement of `g.r` changes both.

## Nice examples

```{mtp-example}
:title: One flower, many times
(scene s
  (foreach j 6
    (group_ (shift (polar 1.9 (* 60 j)))
        (rotate (* 60 j))
        (defaults (fill-opacity 0.5)
            (fill (mix #'crimson' #'orange'
                       (/ j 5))))
      (foreach k 6
        (ellipse_ (x 0.45) (rx 0.45) (ry 0.18)
            (rotate (* 60 k)))))))
(canvas v (x -3) (y -3)
    (width 6) (height 6) s)
```

```{mtp-example}
:title: Stripes inside a circle
(real x 0)
(scene s
  (group stripes
      (clip (circle_ (x x) (r 1)))
    (foreach k 24
      (rect_ (x (- (/ k 6) 2)) (width 1/12)
          (height 3)
          (fill #'mediumslateblue')))))
(canvas v (x -2) (y -1.1)
    (width 4) (height 2.2) s)
(slider place x (from -1) (to 1)
    (label 'x of the circle'))
```

```{mtp-example}
:title: Marks that keep their size
(scene s
  (foreach k 5
    (group_ (shift [(- k 2) (* 0.4
                               (sin (* 2 k)))])
        (fixed-size true)
      (circle_ (r 9) (fill #'crimson'))
      (text_ f'{k}' (halign 'middle')
          (valign 'middle') (fill #'white')))))
(canvas v (x -3) (y -2) (zoom 1 4)
    (width 6) (height 4) s)
```

## See also

{doc}`row`, {doc}`column`, {doc}`motif` and {doc}`foreach`, and in the specification {ref}`groups <spec:collection-signatures>`.

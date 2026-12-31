# `shape`

What the shapes have in common. `shape` is the type of every circle, rectangle, line and so on, and every one of them takes the arguments on this page.

```{mtp-signature} shape
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (rect r (width 2) (height 1)
      (fill #'lavender')
      (stroke #'mediumslateblue')
      (stroke-width 4)
      (dash {12 6})
      (rotate 20)))
(canvas v s)
```

## Arguments

```{mtp-arguments} shape
fill: The color of the inside, or `none` for no fill. By default black on a light page and white on a dark one. A line, a polyline, a bezier and an arc have no inside.
stroke: The color of the outline, or `none` for no outline.
stroke-width: The width of the outline, in pixels.
opacity: How opaque the whole shape is, from 0 to 1.
fill-opacity: How opaque the inside is.
stroke-opacity: How opaque the outline is.
dash: The lengths of the dashes of the outline and of the gaps between them, in pixels. `(dash {4 2} 1)` also shifts the pattern by 1 pixel along the outline.
line-cap: The shape of the ends of the outline, and of the ends of each dash.
line-join: The shape of the corners of the outline.
drawn: The share of the outline that is drawn, from its start.
shift-x, shift-y: How far the shape is moved, after it is scaled and turned. `(shift [1 2])` sets both.
rotate: The angle by which the shape is turned about `[0 0]`, in degrees.
scale-x, scale-y: The factors by which the shape is stretched from `[0 0]`, across and up.
pointer-events: With `false`, a press on the shape goes to what is drawn under it.
```

Every shape also takes a docstring as its last argument, written `doc@'text'`.

## Heads

A `line`, a `polyline`, a `bezier` and an `arc` also take these arguments, for a mark at each end.

```{mtp-arguments} headed
head-start: The mark at the start, or `none` for no mark.
head-end: The mark at the end, or `none` for no mark.
head-size: The size of the marks. A mark of size 1 is five times as long as the outline is wide.
```

## Nice examples

```{mtp-example}
:title: One slider for four outlines
(real t 0.7 (>= 0) (<= 1))
(scene s
  (group all (defaults (fill none) (drawn t)
                 (stroke-width 6)
                 (line-cap 'round')
                 (line-join 'round'))
    (circle_ (pos [0 0]) (r 0.8)
        (stroke #'crimson'))
    (rect_ (pos [2 0]) (width 1.5)
        (height 1.5) (stroke #'orange'))
    (triangle_ (a [-0.8 -2.7]) (b [0.8 -2.7])
        (c [0 -1.3]) (stroke #'seagreen'))
    (ellipse_ (pos [2 -2]) (rx 0.9) (ry 0.5)
        (stroke #'dodgerblue'))))
(canvas v (x -1) (y -3) (width 4) (height 4) s)
(slider share t (from 0) (to 1)
    (label 'drawn'))
```

```{mtp-example}
:title: A square and its copies
(real turn 20)
(scene s
  (foreach k 40
    (rect_ (x 1) (width 0.35) (height 0.35)
        (rotate (* turn k))
        (scale-x (^ 0.93 k))
        (scale-y (^ 0.93 k))
        (opacity (^ 0.97 k))
        (fill #'mediumslateblue'))))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6) s)
(slider by turn (from 0) (to 60)
    (label 'rotate'))
```

## See also

{doc}`circle`, {doc}`ellipse`, {doc}`rect`, {doc}`triangle`, {doc}`polygon`, {doc}`line`, {doc}`polyline`, {doc}`bezier`, {doc}`arc`, {doc}`ring` and {doc}`text`, and in the specification {ref}`what each argument does <spec:shape-attributes>`.

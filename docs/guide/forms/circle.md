# `circle`

A circle with its center at (x, y) and radius r.

```{mtp-signature} circle
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (pos [0 0]) (r 1)
      (fill #'lavender')
      (stroke #'mediumslateblue')
      (stroke-width 3)))
(canvas v (x -2) (y -2)
    (width 4) (height 4)
  s
  (on-drag c c.pos))
(slider radius c.r
    (from 0) (to 1.5) (label 'r'))
```

## Arguments

```{mtp-arguments} circle
r: The radius.
x, y: The center. `(pos [1 2])` sets both.
fill: The color of the inside, or `none` for no fill.
stroke: The color of the outline, or `none` for no outline.
stroke-width: The width of the outline, in pixels.
opacity: How opaque the whole circle is.
fill-opacity: How opaque the inside is.
stroke-opacity: How opaque the outline is.
dash: The lengths of the dashes of the outline and of the gaps between them, in pixels. `(dash {4 2} 1)` also shifts the pattern by 1 pixel.
line-cap: The shape of the ends of each dash.
line-join: The shape of the corners of the outline. A circle has none, so this changes nothing.
drawn: The share of the outline that is drawn, from the right of the circle and counterclockwise.
shift-x, shift-y: How far the circle is moved after it is scaled and turned. `(shift [1 2])` sets both.
rotate: The angle by which the circle is turned about `[0 0]`, in degrees.
scale-x, scale-y: The factors by which the circle is stretched from `[0 0]`.
pointer-events: With `false`, the pointer does not touch the circle, and reaches what is under it.
doc: The docstring, a note about the circle in the source, written `doc@'text'`.
```

## See also

`ellipse`, `arc` and `ring`, and in the specification
{ref}`the attributes of every shape <spec:shape-attributes>` and
{ref}`the signatures of the shapes <spec:shape-signatures>`.

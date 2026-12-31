# The file marks

Axes, a grid, a mark for an angle and a mark for a length. The file is part of the standard library.

```{mtp-signature} axes
```

```{mtp-signature} grid
```

```{mtp-signature} angle-mark
```

```{mtp-signature} measure
```

## Example

```{mtp-example}
:title: Example 1
(import marks axes grid)
(scene s
  (grid_ (left -3) (right 3)
         (bottom -2) (top 2))
  (axes_ (left -3) (right 3) (bottom -2) (top 2)
      (ticks 1) (arrows true)))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `left`, `right`, `bottom`, `top` | The ends of the axes or of the grid. |
| `ticks` | The distance between two ticks of the axes, or `none` for no ticks. |
| `numbers` | Whether the ticks have their numbers. |
| `arrows` | Whether the axes end in arrows. |
| `step` | The distance between two lines of the grid. |
| `from`, `to` | The two directions of an angle, in degrees, or the two ends of a length. |
| `r` | The radius of the arc of an `angle-mark`, in pixels. |
| `label` | A text beside the mark. |
| `stroke` | The color, or `none` for that of the text. |

## Nice examples

```{mtp-example}
:title: The angles of a triangle
(import marks angle-mark)
(scene s
  (circle p (pos [0.3 2]) (r 0.09)
      (fill #'crimson'))
  (triangle_ (a [-1.5 0]) (b [1.5 0])
      (c p.pos) (fill none) (stroke #'gray')
      (stroke-width 2))
  (let ((u (- p.pos [-1.5 0]))
        (w (- p.pos [1.5 0]))
        (a (or? (unwrap u.arg) 0))
        (b (or? (unwrap w.arg) 180)))
    (angle-mark_ (pos [-1.5 0]) (from 0) (to a)
        (r 22) (label f'{a:.0f}°'))
    (angle-mark_ (pos [1.5 0]) (from b)
        (to 180) (r 22)
        (label f'{(- 180 b):.0f}°'))))
(canvas v (x -2.2) (y -0.5)
    (width 4.4) (height 3)
  s (on-drag p p.pos (>= p.y 0.2)))
```

```{mtp-example}
:title: How long is it
(import marks measure)
(scene s
  (circle a (pos [-1 -0.3]) (r 0.1)
      (fill #'crimson'))
  (circle b (pos [1 0.4]) (r 0.1)
      (fill #'crimson'))
  (measure_ (from a.pos) (to b.pos)
      (label f'{(dist a.pos b.pos):.2f}')))
(canvas v (x -1.6) (y -1.1)
    (width 3.2) (height 2.2)
  s (on-drag a a.pos) (on-drag b b.pos))
```

## See also

{doc}`import`, {doc}`line` and {doc}`arc`, and in the specification {ref}`the file marks <spec:marks-file>`.

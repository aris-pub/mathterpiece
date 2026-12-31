# The file animations

Four animations that many figures need. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import animations pulse)
(scene s (circle c (r 0.6)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(button go (pulse c) (label 'pulse'))
```

## Names

| Name | What it does |
|---|---|
| `(fade-in s duration)` | the shape comes into view |
| `(fade-out s duration)` | the shape goes out of view |
| `(draw-on s duration)` | the outline of the shape is drawn, from its start |
| `(pulse s size duration)` | the shape grows and shrinks once |

The duration is in seconds, and can be left out.

## Nice examples

```{mtp-example}
:title: Drawn by an invisible pen
(import animations draw-on fade-in)
(scene s
  (group g (defaults (fill none)
             (stroke #'mediumslateblue')
             (stroke-width 3))
    (circle a (pos (polar 0.7 90)))
    (circle b (pos (polar 0.7 210)))
    (circle c (pos (polar 0.7 330))))
  (circle m (r 0.3) (fill #'crimson')))
(canvas v (x -1.9) (y -1.6)
    (width 3.8) (height 3.5) s)
(button go (in-order (jump m.opacity 0)
    (with-lag (defaults (lag 0.4))
      (draw-on a) (draw-on b) (draw-on c))
    (fade-in m))
  (label 'draw'))
```

## See also

{doc}`animation`, {doc}`move` and {doc}`on-show`, and in the specification {ref}`the file animations <spec:animations-file>`.

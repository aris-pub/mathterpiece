# `on-drag`

Changes a value while the reader drags a shape. Mostly it is the position of the shape itself. With a mouse, only the main button drags.

```{mtp-signature} on-drag
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.3) (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-drag c c.pos))
```

## Arguments

```{mtp-arguments} on-drag
SOURCE: The shape or the group that is dragged.
MOVEMENT: What the drag changes: an attribute of the shape, such as `c.pos`, `c.x` or `g.shift`, or a {doc}`move` with no duration, which can read the pointer with `(as p)`.
tap-to-move: On a touch screen, a tap on the shape selects it, and the next tap moves it there. With `false`, a tap does not select it. Then give readers who cannot drag another way to move it.
```

## Nice examples

```{mtp-example}
:title: A point that stays on the circle
(angle a 50)
(scene s
  (circle_ (r 1) (fill none) (stroke #'gray'))
  (polygon_ (fill #'mediumslateblue')
      (fill-opacity 0.4)
      (points {(polar 1 180) (polar 1 0)
               (polar 1 a)}))
  (circle p (pos (polar 1 a)) (r 0.1)
      (fill #'crimson')))
(canvas v (x -1.3) (y -1.3)
    (width 2.6) (height 2.6)
  s
  (on-drag p (as q)
    (move a (to (or? q.arg a)))))
```

```{mtp-example}
:title: Four corners
(scene s
  (circle a (pos [-1 -1]) (r 0.12))
  (circle b (pos [1 -0.7]) (r 0.12))
  (circle c (pos [0.8 1]) (r 0.12))
  (circle d (pos [-0.9 0.6]) (r 0.12))
  (polygon_ (fill none) (stroke #'silver')
      (points {a.pos b.pos c.pos d.pos}))
  (polygon_ (fill #'orange')
      (pointer-events false)
      (points {(lerp a.pos b.pos 0.5)
               (lerp b.pos c.pos 0.5)
               (lerp c.pos d.pos 0.5)
               (lerp d.pos a.pos 0.5)})))
(canvas v (x -1.6) (y -1.6)
    (width 3.2) (height 3.2)
  s
  (foreach k {a b c d} (on-drag k k.pos)))
```

## See also

{doc}`on-dragstart`, {doc}`on-pointermove` and {doc}`on-click`, and in the specification {ref}`dragged shapes <spec:dragged-shape>`.

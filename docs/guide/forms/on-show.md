# `on-show`, `on-hide`

Play a movement when a canvas starts to draw a shape, and when it stops: a shape can fade in and out.

```{mtp-signature} on-show
```

```{mtp-signature} on-hide
```

## Example

```{mtp-example}
:title: Example 1
(bool on true)
(scene s (circle c (r 1)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  (when on c)
  (on-show c (at-once (jump c.drawn 1)
    (move c.opacity (from 0) (to 1) (duration 0.4))))
  (on-hide c (in-order
    (move c.opacity (to 0) (duration 0.4))
    (jump c.drawn 0))))
(toggle t on (label 'on'))
```

## Arguments

```{mtp-arguments} on-show
SOURCE: The shape.
MOVEMENT: The movement. It sets both `drawn` and `opacity` of the shape, and may move its other attributes.
```

## Nice examples

```{mtp-example}
:title: A line that draws itself
(bool on true)
(scene s
  (polyline p (stroke #'mediumslateblue')
      (stroke-width 3)
      (points (map (range 0 1800 (num 300))
        (fn a (polar (/ a 1800) a))))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2)
  (when on p)
  (on-show p (at-once (jump p.opacity 1)
    (move p.drawn (from 0) (to 1) (duration 1.5))))
  (on-hide p (in-order
    (move p.drawn (to 0) (duration 0.8))
    (jump p.opacity 0))))
(toggle t on (label 'spiral'))
```

```{mtp-example}
:title: In and out through the side
(int k 0)
(animation enter ((shape q))
  (at-once (jump q.drawn 1)
    (move q.opacity (from 0) (to 1) (duration 0.5))
    (move q.shift-x (from 2) (to 0) (duration 0.5))))
(animation leave ((shape q))
  (at-once (defaults (duration 0.5))
    (jump q.drawn 0)
    (move q.opacity (to 0))
    (move q.shift-x (to -2))))
(scene s
  (circle a (r 0.8) (fill #'crimson'))
  (rect b (width 1.5) (height 1.5)
      (fill #'seagreen'))
  (triangle c (a [-0.9 -0.7]) (b [0.9 -0.7])
      (c [0 0.9]) (fill #'steelblue')))
(canvas v (x -1.5) (y -1.2)
    (width 3) (height 2.4)
  {a b c}[k]
  (foreach q {a b c}
    (on-show q (enter q))
    (on-hide q (leave q))))
(select pick k (kind 'buttons')
  (opt 0 'circle') (opt 1 'square')
  (opt 2 'triangle'))
```

## See also

{doc}`exists-when`, {doc}`if` and {doc}`on-view`, and in the specification {ref}`shapes that come and go <spec:show-and-hide>`.

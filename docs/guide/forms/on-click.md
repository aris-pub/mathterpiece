# `on-click`

Starts a movement when the reader clicks or taps a shape, a term of a formula, or anywhere on the canvas.

```{mtp-signature} on-click
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.8) (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-click c (jump c.fill #'crimson')))
```

With no shape, a click anywhere on the canvas counts, on a shape or beside it:

```{mtp-example}
:title: Example 2
(real k 0)
(scene s
  (rect_ (width 1.2) (height 1.2)
      (rotate (* 45 k))
      (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-click
    (move k (to (+ k 1)) (duration 0.2))))
```

## Arguments

```{mtp-arguments} on-click
SOURCE: The shape, the group or the term that is clicked. Left out, the whole canvas.
MOVEMENT: The movement that starts.
stop-propagation: With `true`, a click on the shape is not a click on the groups that hold it, nor on the canvas.
```

A drag or a pan that ends on the canvas also counts as a click on the canvas. A finger that scrolls the page does not.

## Nice examples

```{mtp-example}
:title: Pop the bubbles
(scene s
  (foreach k 24
    (circle @'b-{k}' (r 0.32)
        (pos [(mod k 6) (floor (/ k 6))])
        (fill (mix #'deepskyblue' #'violet'
                   (/ k 23))))))
(canvas v (x -0.5) (y -0.5)
    (width 6) (height 4)
  s
  (foreach k 24
    (on-click @'b-{k}'
      (at-once (defaults (duration 0.25))
        (move @'b-{k}'.r (to 0.6))
        (move @'b-{k}'.opacity (to 0))))))
```

```{mtp-example}
:title: Where was the click
(point p [0 0])
(scene s
  (rect board (width 4) (height 3)
      (fill #'aliceblue'))
  (circle_ (pos p) (r 0.12) (fill #'crimson')
      (pointer-events false)))
(canvas v s
  (on-click board (as q)
    (move p (to q) (duration 0.4))))
```

## See also

{doc}`on-release`, {doc}`on-drag` and {doc}`on-enter`, and in the specification {ref}`what triggers each listener <spec:listener-triggers>`.

# `on-dragstart`, `on-dragend`

Start a movement when a drag of a shape begins, and when it ends.

```{mtp-signature} on-dragstart
```

```{mtp-signature} on-dragend
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.3) (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-drag c c.pos)
  (on-dragstart c (jump c.fill #'orange'))
  (on-dragend c (jump c.fill #'steelblue')))
```

## Arguments

```{mtp-arguments} on-dragstart
SOURCE: The shape or the group that is dragged.
MOVEMENT: The movement that starts.
stop-propagation: With `true`, a drag of the shape is not one of the groups that hold it.
```

## Nice examples

```{mtp-example}
:title: It snaps to the grid
(scene s
  (foreach i 5
    (foreach j 5
      (circle_ (pos [i j]) (r 0.05)
          (fill #'silver'))))
  (circle c (pos [2 2]) (r 0.3)
      (fill #'crimson')))
(canvas v (x -0.6) (y -0.6)
    (width 5.2) (height 5.2)
  s
  (on-drag c c.pos)
  (on-dragend c
    (move c.pos (to [(round c.x) (round c.y)])
      (duration 0.15))))
```

```{mtp-example}
:title: On a spring
(import eases elastic-out)
(scene s
  (circle ball (r 0.3) (pos [0 0])
      (fill #'seagreen'))
  (line_ (to ball.pos) (stroke #'gray')
      (stroke-width 3)
      (pointer-events false)))
(canvas v (x -1.5) (y -1.5)
    (width 3) (height 3)
  s
  (on-drag ball ball.pos)
  (on-dragend ball
    (move ball.pos (to [0 0]) (duration 1)
      (ease elastic-out))))
```

## See also

{doc}`on-drag` and {doc}`on-release`, and in the specification {ref}`what triggers each listener <spec:listener-triggers>`.

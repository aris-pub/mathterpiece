# `on-release`

Starts a movement when the reader lets go of the pointer over a shape, wherever the press began. With a mouse, only the main button counts.

```{mtp-signature} on-release
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.8) (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-release c (jump c.fill #'crimson')))
```

## Arguments

```{mtp-arguments} on-release
SOURCE: The shape or the group.
MOVEMENT: The movement that starts.
stop-propagation: With `true`, a release over the shape is not one over the groups that hold it.
```

## Nice examples

```{mtp-example}
:title: Drop it in the box
(scene s
  (rect goal (x 1.2) (width 1) (height 1)
      (fill #'whitesmoke') (stroke #'gray'))
  (circle ball (x -1) (r 0.25)
      (fill #'crimson')))
(canvas v (x -2) (y -1)
    (width 4) (height 2)
  s
  (on-drag ball ball.pos)
  (on-dragend ball
    (move ball.pos
      (to (if (< (dist ball.pos goal.pos) 0.5)
              goal.pos [-1 0]))
      (duration 0.3))))
```

```{mtp-example}
:title: Press here, release there
(int n 0)
(scene s
  (foreach k 5
    (circle @'c-{k}' (x k) (r 0.4)
        (fill (if (= k n) #'orange'
                  #'gainsboro')))))
(canvas v s
  (foreach k 5
    (on-release @'c-{k}' (jump n k))))
```

## See also

{doc}`on-click` and {doc}`on-dragstart`, and in the specification {ref}`what triggers each listener <spec:listener-triggers>`.

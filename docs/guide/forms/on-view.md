# `on-view`, `on-ready`

Play a movement once: `on-view` when the canvas first comes into view on the page, and `on-ready` right after that.

```{mtp-signature} on-view
```

```{mtp-signature} on-ready
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (r 0)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-view (move c.r (to 1) (duration 1))))
```

## Arguments

```{mtp-arguments} on-view
MOVEMENT: The movement. The declarations hold the values before it, and its `to` gives those after it.
```

## Nice examples

```{mtp-example}
:title: The dots fall into place
(import eases bounce-out)
(scene s
  (foreach k 12
    (circle @'d-{k}' (pos [k 8]) (r 0.4)
        (fill (mix #'crimson' #'gold'
                   (/ k 11))))))
(canvas v (x -1) (y -1)
    (width 13) (height 8)
  s
  (on-view (with-lag (defaults (lag 0.13))
    (foreach k 12
      (move @'d-{k}'.y (to 0) (duration 0.9)
        (ease bounce-out))))))
```

```{mtp-example}
:title: A hint that it moves
(scene s
  (line_ (from [-1 0]) (to [1 0])
      (stroke #'silver') (stroke-width 4))
  (circle c (r 0.18) (fill #'crimson')))
(canvas v (x -1.3) (y -0.5)
    (width 2.6) (height 1)
  s
  (on-drag c c.x (>= c.x -1) (<= c.x 1))
  (on-ready (in-order (defaults (duration 0.4))
    (move c.x (to 0.4)) (move c.x (to -0.4))
    (move c.x (to 0)))))
```

## See also

{doc}`on-show` and {doc}`on-live`, and in the specification {ref}`the start of a canvas <spec:on-view-trigger>`.

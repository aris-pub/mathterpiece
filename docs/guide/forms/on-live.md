# `on-live`, `on-quiet`

Play a movement when a view becomes live, and when it becomes quiet again. A view with an `on-live` is a still picture at first, and the reader can change it only after a press on the hand in its corner.

```{mtp-signature} on-live
```

```{mtp-signature} on-quiet
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.8) (fill #'silver')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-live (jump c.fill #'crimson'))
  (on-quiet (jump c.fill #'silver')))
```

## Arguments

```{mtp-arguments} on-live
MOVEMENT: The movement that starts.
```

## Nice examples

```{mtp-example}
:title: A map that wakes up
(scene s (background #'aliceblue')
  (foreach k 60
    (circle @'c-{k}' (r 0.12)
        (pos (polar (sqrt (* 0.15 k))
                    (* 137.5 k)))
        (fill #'lightsteelblue'))))
(canvas v (pan true) (zoom 1 6)
    (x -3.3) (y -3.3)
    (width 6.6) (height 6.6)
  s
  (on-live (with-lag (defaults (lag 0.05)
                       (duration 0.3))
    (foreach k 60
      (move @'c-{k}'.fill (to #'crimson')))))
  (on-quiet (at-once (defaults (duration 0.3))
    (foreach k 60
      (move @'c-{k}'.fill
        (to #'lightsteelblue'))))))
```

## See also

{doc}`on-view` and {doc}`canvas`, and in the specification {ref}`quiet and live views <spec:quiet-and-live>`.

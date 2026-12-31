# `on-enter`, `on-leave`

Start a movement when the pointer comes onto a shape or a term, and when it leaves. On a phone, a tap on the shape and a tap elsewhere.

```{mtp-signature} on-enter
```

```{mtp-signature} on-leave
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.8) (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-enter c (jump c.fill #'crimson'))
  (on-leave c (jump c.fill #'steelblue')))
```

## Arguments

```{mtp-arguments} on-enter
SOURCE: The shape, the group or the term.
MOVEMENT: The movement that starts.
```

## Nice examples

```{mtp-example}
:title: Petals
(scene s
  (foreach k 12
    (ellipse @'p-{k}' (x 0.7) (rx 0.5)
        (ry 0.16) (rotate (* 30 k))
        (fill #'orchid')
        (fill-opacity 0.5))))
(canvas v (x -1.6) (y -1.6)
    (width 3.2) (height 3.2)
  s
  (foreach k 12
    (on-enter @'p-{k}'
      (at-once (defaults (duration 0.2))
        (move @'p-{k}'.rx (to 0.8))
        (move @'p-{k}'.x (to 0.9))))
    (on-leave @'p-{k}'
      (at-once (defaults (duration 0.8))
        (move @'p-{k}'.rx (to 0.5))
        (move @'p-{k}'.x (to 0.7))))))
```

```{mtp-example}
:title: What is this
(string what 'point at a shape')
(scene s
  (circle c (x -1.2) (r 0.5)
      (fill #'crimson'))
  (rect r (width 0.9) (height 0.9)
      (fill #'seagreen'))
  (triangle t (a [0.8 -0.5]) (b [1.8 -0.5])
      (c [1.3 0.5]) (fill #'steelblue')))
(canvas v (x -2) (y -1) (width 4) (height 2)
  c r t
  (on-enter c (jump what 'a circle'))
  (on-enter r (jump what 'a square'))
  (on-enter t (jump what 'a triangle')))
(readout said what)
```

## See also

{doc}`on-click` and {doc}`on-pointermove`, and in the specification {ref}`what triggers each listener <spec:listener-triggers>`.

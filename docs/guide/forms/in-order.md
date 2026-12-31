# `in-order`, `at-once`, `with-lag`

Several movements as one: one after another with `in-order`, together with `at-once`, or each a little after the one before it with `with-lag`.

```mtp-sig
(in-order
  (rounds:(int (>= 1))|none 1)
  (defaults ITEMS:(duration|ease)+)
  MEMBERS:movement*)

(at-once
  (rounds:(int (>= 1))|none 1)
  (defaults ITEMS:(duration|ease)+)
  MEMBERS:movement*)

(with-lag
  (rounds:(int (>= 1))|none 1)
  (defaults ITEMS:(duration|ease|lag)+)
  MEMBERS:movement*)
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (x -1) (r 0.2)))
(canvas v (x -1.4) (y -0.5)
    (width 2.8) (height 1) s)
(button go (in-order (defaults (duration 0.6))
    (move c.x (to 1))
    (move c.r (to 0.4))
    (move c.r (to 0.2))
    (move c.x (to -1)))
  (label 'go'))
```

## Parts

| Part | What it is |
|---|---|
| `rounds` | How often the movements are repeated. `(rounds none)` repeats them without end. |
| `defaults` | Values for the movements that do not set them, such as `(defaults (duration 0.5) (ease cubic-out))`. |
| `lag` | When each movement starts after the one before it, as a share of the duration of that one: 0 is together, 1 is one after another, and 0.2 is a fifth of the way. |
| `MEMBERS` | The movements, also with {doc}`foreach`, or other groups of movements. |

## Nice examples

```{mtp-example}
:title: A wave in a crowd
(scene s
  (foreach k 14
    (circle @'c-{k}' (x k) (r 0.42)
        (fill #'mediumslateblue'))))
(canvas v (x -1) (y -1)
    (width 15) (height 5) s)
(button wave (with-lag (defaults (lag 0.15))
  (foreach k 14
    (in-order (defaults (duration 0.25))
      (move @'c-{k}'.y (to 2.5))
      (move @'c-{k}'.y (to 0)))))
  (label 'wave'))
```

```{mtp-example}
:title: A traffic light
(scene s
  (rect_ (y 1) (width 1.2) (height 3.4)
      (rx 0.3) (ry 0.3) (fill #'black'))
  (circle a (y 2) (r 0.42) (fill #'red'))
  (circle b (y 1) (r 0.42) (fill #'gold')
      (opacity 0.2))
  (circle c (r 0.42) (fill #'limegreen')
      (opacity 0.2)))
(canvas v (x -3) (y -1)
    (width 6) (height 4) s)
(button run (in-order (rounds 3)
  (jump b.opacity 1) (wait 0.5)
  (at-once (jump a.opacity 0.2)
    (jump b.opacity 0.2) (jump c.opacity 1))
  (wait 1.2)
  (at-once (jump c.opacity 0.2)
           (jump b.opacity 1))
  (wait 0.5)
  (at-once (jump b.opacity 0.2)
           (jump a.opacity 1))
  (wait 1))
  (label 'three rounds'))
```

## See also

{doc}`move`, {doc}`animation`, {doc}`play` and {doc}`stepper`, and in the specification {ref}`groups of movements <spec:with-lag-signature>`.

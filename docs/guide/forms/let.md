# `let`

Gives names to values, for the expressions inside it.

```mtp-sig
(let ((NAME VALUE) (NAME VALUE)…) BODY)
```

## Example

```{mtp-example}
:title: Example 1
(readout r
  (let ((a 3) (b (* a a)))
    f'{a} squared is {b}'))
```

## Parts

| Part | What it is |
|---|---|
| `NAME` | A name. The values after it can read it. |
| `VALUE` | Its value. |
| `BODY` | One expression, whose value is that of the `let`. In a scene, a canvas or a group of movements, any number of items. |

## Nice examples

```{mtp-example}
:title: A wheel
(scene s
  (foreach k 10
    (let ((a (* 36 k))
          (c (polar 1 a))
          (next (polar 1 (+ a 36))))
      (line_ (from c) (to next)
          (stroke #'silver'))
      (line_ (from c) (to (* 0.5 next))
          (stroke #'mediumslateblue'))
      (circle_ (pos c) (r 0.08)
          (fill #'mediumslateblue')))))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
```

```{mtp-example}
:title: Pythagoras in a sentence
(scene s
  (circle p (pos [3 2]) (r 0.15)
      (fill #'crimson'))
  (line_ (to p.pos) (stroke #'crimson')))
(canvas v (x -0.5) (y -0.5)
    (width 6) (height 5)
  s (on-drag p p.pos))
(readout r
  (let ((a p.x) (b p.y)
        (c (or? (sqrt (+ (* a a) (* b b)))
                0)))
    f'√({a:.1f}² + {b:.1f}²) = {c:.2f}'))
```

## See also

{doc}`foreach` and {doc}`variables`, and in the specification {ref}`names and scopes <spec:scopes>`.

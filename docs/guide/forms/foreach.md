# `foreach`

Makes a copy of its items for each number, or for each value of a list.

```mtp-sig
(foreach NAME LIST ITEMS…)

(foreach ((NAME LIST) (NAME LIST)…) ITEMS…)
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (foreach k 6
    (circle_ (x k) (r 0.4))))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `NAME` | A name for the number or the value of each copy. |
| `LIST` | A number `n`, for 0 to `n - 1`, or a list such as `{1 3 5}` or `(range 1 10)`. It may change while the reader uses the figure. |
| `ITEMS` | What is copied: shapes, movements, listeners, terms or whole declarations. |

A shape with a name needs another name in each copy, such as `@'dot-{k}'`. A shape written `circle_`, with an underscore, needs no name.

## Nice examples

```{mtp-example}
:title: Sunset on the sea
(scene s
  (foreach k 30
    (ellipse_ (y (* -0.1 k))
        (rx (+ 0.4 (* 0.5 (abs
               (sin (* 5 k))))))
        (ry 0.03)
        (fill (mix #'orange' #'indigo'
                   (/ k 29)))))
  (circle_ (y 0.8) (r 0.7) (fill #'orange')))
(canvas v (x -2) (y -3)
    (width 4) (height 4.8) s)
```

```{mtp-example}
:title: Names made in a loop
(scene s
  (foreach i 8
    (foreach j 8
      (rect @'sq-{i}-{j}' (pos [i j])
          (width 0.9) (height 0.9)
          (rotate 0)
          (fill (mix #'teal' #'khaki'
                     (/ (* i j) 49)))))))
(canvas v s)
(button ripple (at-once
  (foreach i 8
    (foreach j 8
      (in-order (wait (* 0.06 (+ i j)))
        (move @'sq-{i}-{j}'.opacity (to 0)
          (duration 0.2))
        (move @'sq-{i}-{j}'.opacity (to 1)
          (duration 0.4))))))
  (label 'ripple'))
```

## See also

{doc}`let`, {doc}`group` and {doc}`lists`, and in the specification {ref}`copies <spec:foreach-copies>`.

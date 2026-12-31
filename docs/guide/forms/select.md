# `select`

A menu, or a row of buttons, from which the reader chooses one value.

```{mtp-signature} select
```

## Example

```{mtp-example}
:title: Example 1
(color c #'crimson')
(scene s (circle_ (fill c)))
(canvas v s)
(select pick c (label 'color')
  (opt #'crimson' 'red')
  (opt #'seagreen' 'green')
  (opt #'steelblue' 'blue'))
```

## Arguments

```{mtp-arguments} select
TARGET: The variable that the select sets.
kind: A `'menu'` that opens, a row of `'buttons'`, or one line for each option with a `'radio'` mark.
OPTIONS: The options, each `(opt VALUE)`, or `(opt VALUE 'label')` with the text to show.
```

## Nice examples

```{mtp-example}
:title: One curve or another
(string kind 'rose')
(scene s
  (polyline p (stroke #'mediumslateblue')
    (stroke-width 2)
    (points (map (range 0 360 (num 361))
      (fn a (cond
        ((= kind 'rose')
          (polar (sind (* 3 a)) a))
        ((= kind 'heart')
          (polar (/ (- 1 (sind a)) 2) a))
        (else
          [(sind (* 2 a)) (sind (* 3 a))]))
        )))))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(select pick kind (kind 'buttons')
  (opt 'rose') (opt 'heart') (opt 'knot'))
```

```{mtp-example}
:title: Which base
(int b 2)
(int n 77 (>= 1) (<= 255))
(list[int] ds (map (range 7 -1 (gap -1))
  (fn k (or? (floor (mod (/ n (^ b k)) b))
             0))))
(scene s
  (foreach k 8
    (text_ f'{(or? ds[k] 0)}' (x k)
        (halign 'middle')
        (fill #'mediumslateblue'))))
(canvas v (x -1) (y -1)
    (width 9) (height 2.4) s)
(slider number n (from 1) (to 255)
    (label 'n'))
(select base b (kind 'radio') (label 'base')
  (opt 2 'two') (opt 3 'three')
  (opt 10 'ten'))
```

## See also

{doc}`multi-select` and {doc}`toggle`, and in the specification {ref}`the options of a select <spec:select-options>`.

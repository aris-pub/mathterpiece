# `multi-select`

A list from which the reader chooses any number of values.

```{mtp-signature} multi-select
```

## Example

```{mtp-example}
:title: Example 1
(list[int] ks {1 3})
(multi-select pick ks (kind 'checkbox')
  (opt 1 'one') (opt 2 'two') (opt 3 'three'))
(readout r f'sum: {(sum ks)}')
```

## Arguments

```{mtp-arguments} multi-select
TARGET: The list that the multi-select sets. It holds the values of the chosen options.
kind: A `'menu'` that opens, a row of `'buttons'`, or one line for each option with a `'checkbox'`.
OPTIONS: The options, each `(opt VALUE)`, or `(opt VALUE 'label')` with the text to show.
```

## Nice examples

```{mtp-example}
:title: Waves on waves
(list[int] ks {1 3 5})
(func f ((real x))
  (sum (map ks
    (fn k (or? (/ (sin (* k x)) k) 0)))))
(scene s
  (polyline p (stroke #'mediumslateblue')
      (stroke-width 2)
      (points (map (range -6 6 (num 400))
                (fn x [x (f x)])))))
(canvas v (x -6) (y -2)
    (width 12) (height 4) s)
(multi-select pick ks (kind 'buttons')
    (label 'waves')
  (opt 1) (opt 2) (opt 3) (opt 5) (opt 7)
  (opt 9))
```

```{mtp-example}
:title: Light on light
(list[string] on {'red' 'green'})
(scene s
  (rect_ (width 4) (height 3.6)
      (fill #'black'))
  (foreach k 3
    (circle_ (pos (polar 0.7 (+ 90 (* 120 k))))
        (r 0.9)
        (fill {#'red' #'lime' #'blue'}[k])
        (fill-opacity (if (has? on
          {'red' 'green' 'blue'}[k]) 0.6 0)))))
(canvas v (x -2) (y -1.8)
    (width 4) (height 3.6) s)
(multi-select pick on (kind 'checkbox')
  (opt 'red') (opt 'green') (opt 'blue'))
```

## See also

{doc}`select` and {doc}`toggle`, and in the specification {ref}`the options of a select <spec:select-options>`.

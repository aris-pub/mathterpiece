# `column`

A group whose members stand one below the other.

```{mtp-signature} column
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (column c (gap 0.2)
    (rect_ (width 1) (height 1))
    (circle_ (r 0.8))
    (rect_ (width 2) (height 0.4))))
(canvas v s)
```

## Arguments

```{mtp-arguments} column
gap: The space between one member and the next.
align: The side by which the members are lined up, or `'middle'` for their middles.
```

## Nice examples

```{mtp-example}
:title: A column of rows
(scene s
  (column board (gap 0.1)
    (foreach i 6
      (row_ (gap 0.1)
        (foreach j 6
          (rect_ (width 0.5) (height 0.5)
              (fill (if (= (mod (+ i j) 2) 0)
                        #'mediumslateblue'
                        #'lavender'))))))))
(canvas v s)
```

```{mtp-example}
:title: A pyramid
(scene s
  (column c (gap 0.08)
    (foreach k 7
      (rect_ (width (+ 0.4 (* 0.5 k)))
          (height 0.4) (rx 0.1) (ry 0.1)
          (fill (mix #'gold' #'sienna'
                     (/ k 6)))))))
(canvas v s)
```

## See also

{doc}`row` and {doc}`group`, and in the specification {ref}`rows and columns <spec:rows-and-columns>`.

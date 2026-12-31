# `row`

A group whose members stand side by side.

```{mtp-signature} row
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (row r (gap 0.2)
    (rect_ (width 1) (height 1))
    (circle_ (r 0.8))
    (rect_ (width 0.4) (height 2))))
(canvas v s)
```

## Arguments

```{mtp-arguments} row
gap: The space between one member and the next.
align: The side by which the members are lined up, or `'middle'` for their middles.
```

## Nice examples

```{mtp-example}
:title: Squares of growing size
(scene s
  (row r (gap 0.12) (align 'bottom')
    (foreach k 9
      (rect_ (width (* 0.15 (+ k 1)))
          (height (* 0.15 (+ k 1)))
          (fill (mix #'gold' #'crimson'
                     (/ k 8)))))))
(canvas v s)
```

```{mtp-example}
:title: Everyone makes room
(real w 1 (>= 0.2) (<= 3))
(scene s
  (row r (gap 0.1)
    (rect_ (width 0.6) (height 1)
        (fill #'seagreen'))
    (rect_ (width w) (height 1)
        (fill #'orange'))
    (circle_ (r 0.5) (fill #'seagreen'))
    (rect_ (width 0.6) (height 1)
        (fill #'seagreen'))))
(canvas v (x -0.5) (y -1)
    (width 6.4) (height 2) s)
(slider width-of-one w (from 0.2) (to 3)
    (label 'width'))
```

## See also

{doc}`column` and {doc}`group`, and in the specification {ref}`rows and columns <spec:rows-and-columns>`.

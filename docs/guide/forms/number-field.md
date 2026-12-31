# `number-field`

A box with a number, which the reader types, or changes with two buttons.

```{mtp-signature} number-field
```

## Example

```{mtp-example}
:title: Example 1
(int n 5)
(number-field f n (label 'n'))
```

## Arguments

```{mtp-arguments} number-field
TARGET: The number that the field sets.
step: What one press of a button or of an arrow key adds or subtracts. With Shift, ten times as much.
buttons: Whether the buttons − and + are shown.
typing: Whether the reader can type a number. A fraction such as `1/3` is a number too.
```

## Nice examples

```{mtp-example}
:title: A share of the whole
(real p 0.3 (>= 0) (<= 1))
(scene s
  (ring_ (r 1) (width 1) (fill #'gainsboro'))
  (ring_ (r 1) (width 1) (from 90)
      (to (- 90 (* 360 p)))
      (fill #'orange')))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(number-field share p (step 0.05)
    (label 'share'))
```

```{mtp-example}
:title: A grid of any size
(int m 6 (>= 1) (<= 20))
(int n 4 (>= 1) (<= 20))
(scene s
  (foreach i m
    (foreach j n
      (circle_ (pos [(/ (+ i 0.5) m)
                     (/ (+ j 0.5) n)])
          (r (/ 0.4 (max m n)))
          (fill #'mediumslateblue')))))
(canvas v (x 0) (y 0) (width 1) (height 1) s)
(number-field columns m (label 'columns'))
(number-field rows n (label 'rows'))
```

## See also

{doc}`slider` and {doc}`text-field`, and in the specification {ref}`number fields <spec:number-field>`.

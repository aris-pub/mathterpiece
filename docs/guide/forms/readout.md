# `readout`

Shows a value as text, inside a sentence of the page. On the page, it is `<mtp-readout>`.

```{mtp-signature} readout
```

## Example

```{mtp-example}
:title: Example 1
(real a 0.5 (>= 0) (<= 1))
(slider s a (from 0) (to 1) (label 'a'))
(readout r f'a = {a:.2f}')
```

## Arguments

```{mtp-arguments} readout
VALUE: The text. An `f'…'` string holds values that change, each with a format, as in `f'{a:.2f}'`.
font: The font of the text. With `none`, that of the sentence around it.
LISTENERS: The listeners {doc}`on-live and on-quiet <on-live>`.
```

## Nice examples

```{mtp-example}
:title: A number in words
(int n 12 (>= 1) (<= 60))
(func divisors ((int m))
  (where (range 1 (+ m 1))
    (fn d (= (mod m d) 0))))
(slider s n (from 1) (to 60) (label 'n'))
(readout r (let ((k (. (divisors n) 'length')))
  (cond ((= n 1) '1 is neither')
        ((= k 2) f'{n} is prime')
        (else f'{n} has {k} divisors'))))
```

```{mtp-example}
:title: Where the dot is
(scene s
  (circle_ (r 1) (fill none) (stroke #'silver'))
  (circle p (pos [0.6 0.8]) (r 0.08)
      (fill #'crimson')))
(canvas v (x -1.4) (y -1.4)
    (width 2.8) (height 2.8)
  s (on-drag p p.pos))
(readout r f'x² + y² = {(* p.pos.mod
  p.pos.mod):.2f}')
```

## See also

{doc}`display`, {doc}`canvas` and {doc}`font`, and in the specification {ref}`readouts <spec:readout-signature>`.

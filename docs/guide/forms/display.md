# `display`

Shows a formula on the page. On the page, it is `<mtp-display>`.

```{mtp-signature} display
```

## Example

```{mtp-example}
:title: Example 1
(formula f $'\int_0^1 x^2\,dx = \frac{1}{3}')
(display d f)
```

## Arguments

```{mtp-arguments} display
FORMULA: The formula.
kind: `'block'` for a formula on a line of its own, and `'inline'` for one inside a sentence.
LISTENERS: Listeners on the terms of the formula, such as {doc}`on-click` and {doc}`on-enter`.
```

## Nice examples

```{mtp-example}
:title: Click a digit
(int n 3 (>= 0) (<= 9))
(formula f $'\term{a}{}^3 = \term{v}{}'
  (term a f'{n}' (fill #'crimson') (padding 6))
  (term v f'{(* n n n)}'))
(display d f
  (on-click f.a (jump n (mod (+ n 1) 10))))
```

```{mtp-example}
:title: A formula and its figure
(real t 0.5 (>= 0) (<= 1))
(scene s
  (rect all (fill none) (stroke #'gray')
      (width 2) (height 2))
  (rect part (width (* 2 t)) (height (* 2 t))
      (pos [(- t 1) (- t 1)])
      (fill #'mediumslateblue')))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(formula f $'\term{b}{}^2 = \term{a}{}'
  (term b f'{t:.2f}')
  (term a f'{(* t t):.2f}'
      (fill #'mediumslateblue')))
(display d f)
(slider side t (from 0) (to 1) (label 'side'))
```

## See also

{doc}`formula`, {doc}`term` and {doc}`readout`, and in the specification {ref}`displays <spec:display-signature>`.

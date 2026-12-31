# `formula`

A formula in LaTeX, some of whose parts may change. A {doc}`display` shows it on the page.

```{mtp-signature} formula
```

## Example

```{mtp-example}
:title: Example 1
(formula f $'e^{i\pi} + 1 = 0')
(display d f)
```

## Arguments

```{mtp-arguments} formula
TEX: The LaTeX of the formula. `\term{NAME}{…}` marks a part of it, which gets a name.
defaults: Values for the attributes of all the terms, such as `(defaults (padding 3))`.
BODY: A {doc}`term` for each part that changes or has a color, and an {doc}`exists-when` for each part that comes and goes.
```

## Nice examples

```{mtp-example}
:title: A sum that grows
(int n 4 (>= 1) (<= 20))
(formula f
    $'\sum_{k=1}^{\term{top}{}} \frac{1}{k^2}
      = \term{v}{}'
  (term top f'{n}' (fill #'crimson'))
  (term v f'{(sum (map (range 1 (+ n 1))
    (fn k (/ 1 (* k k))))):.4f}'))
(display d f)
(slider s n (from 1) (to 20) (label 'n'))
```

```{mtp-example}
:title: A formula that explains itself
(bool shown true)
(formula f $'\term{a}{(x+1)^2}
    \term{b}{= x^2 + 2x + 1}'
  (exists-when b shown))
(display d f)
(toggle s shown (label 'expand'))
```

## See also

{doc}`term` and {doc}`display`, and in the specification {ref}`formulas <spec:formula-terms>`.

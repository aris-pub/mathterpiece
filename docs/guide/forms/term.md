# `term`

A part of a formula with a value, a color or a box of its own. It is written inside the {doc}`formula`.

```{mtp-signature} term
```

## Example

```{mtp-example}
:title: Example 1
(formula f $'a^2 + \term{b}{b^2} = c^2'
  (term b (fill #'crimson')))
(display d f)
```

## Arguments

```{mtp-arguments} term
TEX: The text shown in place of the marked part. An `f'…'` string holds values that change. Left out, the text that the formula marks.
fill: The color of the text, or `none` for the color of the text around the formula.
opacity: How opaque the term is, from 0 to 1.
background: The color of the box behind the term, or `none` for no box.
outline: The color of the edge of the box, or `none` for no edge.
outline-width: The width of the edge, in pixels.
padding: The space between the text and the edge of the box, in pixels.
rounding: The radius of the corners of the box, in pixels.
```

## Nice examples

```{mtp-example}
:title: Point at a term
(formula f $'\term{lhs}{(a+b)^2} =
    a^2 + \term{mid}{2ab} + b^2'
  (defaults (padding 4) (rounding 6)))
(display d f
  (foreach t {f.lhs f.mid}
    (on-enter t (move t.background
                  (from #'transparent')
                  (to #'khaki')
                  (duration 0.2)))
    (on-leave t (jump t.background none))))
```

```{mtp-example}
:title: A color for each number
(real a 3 (>= 1) (<= 5))
(real b 4 (>= 1) (<= 5))
(formula f $'\sqrt{\term{u}{}^2 + \term{v}{}^2}
    = \term{w}{}'
  (term u f'{a:.1f}' (fill #'crimson'))
  (term v f'{b:.1f}' (fill #'seagreen'))
  (term w f'{(sqrt (+ (* a a) (* b b))):.2f}'
      (outline #'gray') (padding 4)))
(display d f)
(slider sa a (from 1) (to 5) (label 'a'))
(slider sb b (from 1) (to 5) (label 'b'))
```

## See also

{doc}`formula`, {doc}`display` and {doc}`on-enter`, and in the specification {ref}`terms <spec:terms>`.

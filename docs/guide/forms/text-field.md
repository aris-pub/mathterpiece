# `text-field`

A box with a text, which the reader types.

```{mtp-signature} text-field
```

## Example

```{mtp-example}
:title: Example 1
(string who 'Ada')
(text-field f who (label 'name'))
(readout r f'Hello, {who}!')
```

## Arguments

```{mtp-arguments} text-field
TARGET: The string that the field sets, when the reader presses Enter or leaves the box.
```

## Nice examples

```{mtp-example}
:title: A word and its reflection
(string word 'lake')
(font big (size 52) (weight 700))
(scene s
  (rect_ (y -1) (width 6) (height 2)
      (fill #'steelblue'))
  (text_ word (face big) (halign 'middle')
      (y 0.05) (fill #'seagreen'))
  (text_ word (face big) (halign 'middle')
      (y 0.05) (fill #'white') (opacity 0.4)
      (scale-y -0.7)))
(canvas v (x -3) (y -1.6)
    (width 6) (height 3.2) s)
(text-field f word (label 'word'))
```

```{mtp-example}
:title: A word that whirls
(string word 'whirl')
(font big (size 30) (weight 700))
(scene s
  (foreach k 12
    (text_ word (face big) (valign 'middle')
        (x 0.35) (rotate (* 30 k))
        (fill (mix #'crimson' #'gold'
                   (/ k 11))))))
(canvas v (x -1.6) (y -1.6)
    (width 3.2) (height 3.2) s)
(text-field f word (label 'word'))
```

## See also

{doc}`number-field` and {doc}`select`, and in the specification {ref}`text fields <spec:text-field>`.

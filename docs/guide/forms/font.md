# `font`

A font for texts and readouts.

```{mtp-signature} font
```

## Example

```{mtp-example}
:title: Example 1
(font big (size 40) (weight 700))
(scene s
  (text_ 'Aa' (face big)
      (halign 'middle') (valign 'middle')))
(canvas v (x -1) (y -1) (width 2) (height 2) s)
```

## Arguments

```{mtp-arguments} font
family: The names of the family, as in CSS, such as `'Georgia, serif'`. With `none`, the font of the page.
style: Upright, italic or oblique.
weight: How bold the letters are: 400 is normal, and 700 is bold.
size: The size in pixels. With `none`, the size of the text around the canvas or the readout.
```

## Nice examples

```{mtp-example}
:title: From thin to bold
(scene s
  (foreach k 9
    (text_ 'm' (x k) (halign 'middle')
        (face (font_ (size 24)
                (family 'sans-serif')
                (weight (* 100 (+ k 1)))))
        (fill #'mediumslateblue'))))
(canvas v (x -1) (y -1)
    (width 10) (height 3) s)
```

```{mtp-example}
:title: Four families
(font a (size 26) (family 'serif'))
(font b (size 26) (family 'sans-serif'))
(font c (size 26) (family 'monospace'))
(font d (size 26) (family 'cursive')
    (style 'italic'))
(scene s
  (text_ 'Euclid' (y 3) (face a))
  (text_ 'Euclid' (y 2) (face b))
  (text_ 'Euclid' (y 1) (face c))
  (text_ 'Euclid' (face d)))
(canvas v (x -0.5) (y -0.7)
    (width 5) (height 5) s)
```

## See also

{doc}`text` and {doc}`readout`, and in the specification {ref}`fonts <spec:font-parts>`.

# `text`

A line of text at (x, y).

```{mtp-signature} text
```

## Example

```{mtp-example}
:title: Example 1
(scene s (text t 'Hello'))
(canvas v (x -1) (y -2)
    (width 6) (height 5) s)
```

## Arguments

```{mtp-arguments} text
VALUE: The text itself. An `f'…'` string holds values that change.
x, y: The point at which the text is put. `(pos [1 2])` sets both.
halign: The part of the text that is at x: its start, its middle or its end.
valign: The part of the text that is at y: its top, its middle, the line on which the letters sit, or its bottom.
face: The font, declared with `(font …)`.
```

## Nice examples

```{mtp-example}
:title: Letters around a circle
(real turn 0)
(font big (size 26))
(scene s
  (foreach k 16
    (text_ {'e' 'x' 'p' 'l' 'a' 'i' 'n' '·'
            'e' 'x' 'p' 'l' 'o' 'r' 'e'
            '·'}[k]
        (y 0.9) (face big)
        (halign 'middle')
        (rotate (- turn (* 22.5 k)))
        (fill #'mediumslateblue'))))
(canvas v (x -1.4) (y -1.4)
    (width 2.8) (height 2.8) s)
(slider by turn (from -180) (to 180)
    (label 'turn'))
```

```{mtp-example}
:title: An echo
(font big (size 34) (weight 700))
(scene s
  (foreach k 10
    (text_ 'echo' (face big)
        (pos [(* 0.09 (- 9 k))
              (* 0.11 (- 9 k))])
        (halign 'middle') (valign 'middle')
        (fill #'crimson')
        (opacity (^ (/ (+ k 1) 10) 3)))))
(canvas v (x -1) (y -0.5)
    (width 3) (height 2) s)
```

## See also

In the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

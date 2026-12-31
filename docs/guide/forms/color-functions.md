# Colors

A color is written `#'crimson'`, `#'e76f51'` or with another CSS color in the quotes.

## Example

```{mtp-example}
:title: Example 1
(scene s
  (foreach k 9
    (circle_ (x k) (r 0.45)
        (fill (mix #'crimson' #'gold'
                   (/ k 8))))))
(canvas v s)
```

## Functions

```{mtp-functions}
rgb: The color with these amounts of red, green and blue, each from 0 to 1, and the opacity A.
mix: The color between C and D: C at 0, D at 1.
tint: C mixed with white.
shade: C mixed with black.
light-dark: L on a light page, and D on a dark one.
```

## Nice examples

```{mtp-example}
:title: Tints and shades
(scene s
  (foreach i 6
    (let ((c {#'crimson' #'darkorange' #'gold'
              #'seagreen' #'steelblue'
              #'darkorchid'}[i]))
      (foreach j 9
        (rect_ (pos [j (- i)]) (width 0.95)
            (height 0.95)
            (fill (if (< j 4)
              (shade c (/ (- 4 j) 5))
              (tint c (/ (- j 4) 5)))))))))
(canvas v s)
```

```{mtp-example}
:title: Mix your own
(real r 0.4 (>= 0) (<= 1))
(real g 0.2 (>= 0) (<= 1))
(real b 0.8 (>= 0) (<= 1))
(scene s
  (circle_ (fill (rgb r g b)))
  (foreach k 3
    (circle_ (pos (polar 1.45 (+ 90 (* 120
                                     k))))
        (r (+ 0.05 (* 0.4 {r g b}[k])))
        (fill {#'red' #'lime' #'blue'}[k]))))
(canvas v (x -2) (y -1.6)
    (width 4) (height 3.8) s)
(slider sr r (from 0) (to 1) (label 'red'))
(slider sg g (from 0) (to 1) (label 'green'))
(slider sb b (from 0) (to 1) (label 'blue'))
```

## See also

{doc}`colormap`, {doc}`colors` and {doc}`record`, and in the specification {ref}`the functions on colors <spec:color-functions>`.

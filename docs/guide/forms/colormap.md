# `colormap`

A function from a number to a color, made from a list of colors.

```{mtp-signature} colormap
```

## Example

```{mtp-example}
:title: Example 1
(colormap heat
  {#'midnightblue' #'crimson' #'gold'})
(scene s
  (foreach k 20
    (rect_ (x k) (width 1) (height 4)
        (fill (heat (/ k 19))))))
(canvas v s)
```

## Arguments

```{mtp-arguments} colormap
COLORS: The colors, from the one for 0 to the one for 1.
positions: The number of each color. With `none`, they are evenly apart from 0 to 1.
```

`(NAME X)` is the color for the number X, a mix of the two colors next to it. The file {doc}`colors` of the standard library has `viridis`, `magma`, `cividis` and `blue-white-red`.

## Nice examples

```{mtp-example}
:title: Two waves meet
(import colors viridis)
(real d 1)
(scene s
  (foreach i 26
    (foreach j 26
      (let ((p [(/ i 5) (/ j 5)])
            (w (+ (sin (* 4 (dist p
                         [(- 2.5 d) 0])))
                  (sin (* 4 (dist p
                         [(+ 2.5 d) 0]))))))
        (rect_ (pos p) (width 0.21)
            (height 0.21)
            (fill (viridis (/ (+ w 2)
                              4))))))))
(canvas v (x 0) (y 0) (width 5) (height 5) s)
(slider apart d (from 0) (to 2.5)
    (label 'apart'))
```

## See also

{doc}`colors` and {doc}`color-functions`, and in the specification {ref}`colormaps <spec:colormaps>`.

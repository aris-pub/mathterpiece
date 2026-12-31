# The file colors

Palettes for telling things apart, and colormaps for showing a number as a color. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import colors tab10)
(scene s
  (circle_ (fill tab10.blue))
  (circle_ (x 2.2) (fill tab10.orange)))
(canvas v s)
```

## Names

| Name | What it is |
|---|---|
| `okabe-ito` | a palette of eight colors that stay apart under the common kinds of color blindness: `orange`, `sky-blue`, `bluish-green`, `yellow`, `blue`, `vermillion`, `reddish-purple`, `black` |
| `tab10` | a palette of ten colors, those of matplotlib: `blue`, `orange`, `green`, `red`, `purple`, `brown`, `pink`, `gray`, `olive`, `cyan` |
| `viridis` | a colormap from dark purple through green to yellow |
| `magma` | a colormap from black through purple and red to pale yellow |
| `cividis` | a colormap from blue to yellow, readable with the common kinds of color blindness |
| `blue-white-red` | a colormap for values on either side of a middle |

## Nice examples

```{mtp-example}
:title: The four colormaps
(import colors)
(scene s
  (foreach k 64
    (rect_ (x (/ k 16)) (width 1/15)
        (height 0.5)
        (fill (colors.viridis (/ k 63))))
    (rect_ (x (/ k 16)) (y -0.7) (width 1/15)
        (height 0.5)
        (fill (colors.magma (/ k 63))))
    (rect_ (x (/ k 16)) (y -1.4) (width 1/15)
        (height 0.5)
        (fill (colors.cividis (/ k 63))))
    (rect_ (x (/ k 16)) (y -2.1) (width 1/15)
        (height 0.5)
        (fill (colors.blue-white-red
                (/ k 63))))))
(canvas v s)
```

```{mtp-example}
:title: Eight to tell apart
(import colors okabe-ito)
(scene s
  (foreach k 8
    (ring_ (r 1) (width 0.55)
        (from (* 45 k)) (to (* 45 (+ k 1)))
        (stroke #'white') (stroke-width 2)
        (fill {okabe-ito.orange
          okabe-ito.sky-blue
          okabe-ito.bluish-green
          okabe-ito.yellow okabe-ito.blue
          okabe-ito.vermillion
          okabe-ito.reddish-purple
          okabe-ito.black}[k]))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
```

## See also

{doc}`colormap`, {doc}`color-functions` and {doc}`style`, and in the specification {ref}`the file colors <spec:colors-file>`.

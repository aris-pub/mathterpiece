# The file style

Colors that work on a light and on a dark page, and fonts. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import style accent soft)
(scene s
  (circle_ (fill accent))
  (circle_ (r 1.3) (fill none) (stroke soft)))
(canvas v s)
```

## Names

| Name | What it is |
|---|---|
| `red`, `orange`, `yellow`, `green`, `teal`, `blue`, `purple`, `pink` | eight colors, each with a darker one for a light page and a lighter one for a dark page |
| `gray-0` to `gray-1000` | thirteen grays, from that of the page to the strongest: 0, 50, 100, 200, … 900, 950, 1000 |
| `paper`, `ink`, `soft`, `accent` | the colors of the page, of text and lines, of helper lines, and of what matters most |
| `serif`, `sans`, `mono`, `math` | four fonts |
| `label`, `variable`, `number`, `code` | fonts with a size, for labels, names of variables, numbers and source code |

## Nice examples

```{mtp-example}
:title: The eight colors
(import style red orange yellow green teal
        blue purple pink)
(scene s
  (foreach k 8
    (circle_ (r 0.62) (fill-opacity 0.75)
        (pos (polar 1 (* 45 k)))
        (fill {red orange yellow green teal
               blue purple pink}[k]))))
(canvas v (x -1.8) (y -1.8)
    (width 3.6) (height 3.6) s)
```

## See also

{doc}`colors`, {doc}`font` and {doc}`color-functions`, and in the specification {ref}`the file style <spec:style-file>`.

# `record`, `rec`, `palette`

Several values under one name. A `palette` is a record of colors.

```mtp-sig
(record NAME (TYPE ATTRIBUTE VALUE)…)

(rec (TYPE ATTRIBUTE VALUE)…)

(palette NAME (ATTRIBUTE COLOR)…)
```

## Example

```{mtp-example}
:title: Example 1
(record sun (real r const@0.8)
    (color c #'gold'))
(scene s (circle_ (r sun.r) (fill sun.c)))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `ATTRIBUTE` | The name of each value, which is read with a dot: `sun.r`. |
| `TYPE` | The type of the value. |
| `VALUE` | The value. |
| `COLOR` | A color. Every value of a palette is one. |

A `rec` is a record without a name, for a list or for the value of a function.

## Nice examples

```{mtp-example}
:title: A palette
(palette sea
  (deep #'midnightblue') (blue #'steelblue')
  (foam #'aliceblue') (sand #'wheat'))
(scene s (background sea.foam)
  (foreach k 5
    (polyline_ (stroke-width 14)
        (stroke (mix sea.deep sea.blue
                     (/ k 4)))
        (points (map (range -3 3 (num 90))
          (fn x [x (+ (* 0.4 k)
            (* 0.2 (sin (+ k (* 3 x)))))])
          ))))
  (rect_ (y -1) (width 6) (height 1.2)
      (fill sea.sand)))
(canvas v (x -3) (y -1.5)
    (width 6) (height 4) s)
```

```{mtp-example}
:title: A list of records
(record mercury (string of const@'Mercury')
    (nonneg d const@0.39))
(record venus (string of const@'Venus')
    (nonneg d const@0.72))
(record earth (string of const@'Earth')
    (nonneg d const@1))
(record mars (string of const@'Mars')
    (nonneg d const@1.52))
(scene s
  (circle_ (r 0.08) (fill #'gold'))
  (foreach b {mercury venus earth mars}
    (circle_ (r b.d) (fill none)
        (stroke #'silver'))
    (text_ b.of (y (+ b.d 0.03))
        (halign 'middle'))))
(canvas v (x -1.7) (y -1.7)
    (width 3.4) (height 3.6) s)
```

## See also

{doc}`type`, {doc}`colors` and {doc}`variables`, and in the specification {ref}`records <spec:records>`.

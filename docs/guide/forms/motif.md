# `motif`

A shape of your own, made of other shapes. It has parameters, and it is used like any other shape.

```mtp-sig
(motif NAME PARAMETERS
  (doc:string '')
  SHAPES…)
```

## Example

```{mtp-example}
:title: Example 1
(motif house ((color wall #'peru'))
  (rect_ (width 1) (height 1) (fill wall))
  (triangle_ (a [-0.6 0.5]) (b [0.6 0.5])
      (c [0 1.1])))
(scene s
  (house_)
  (house_ (x 1.5) (wall #'seagreen')))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `PARAMETERS` | The parameters, each with its type, and with a default if you like: `((real h 1) (color c))`. |
| `SHAPES` | The shapes of the motif, around `[0 0]`. They read the parameters. |

A shape made with a motif also takes `x` and `y`, `shift`, `rotate`, `scale-x` and `scale-y`, `clip`, and `(defaults …)` for the attributes of the shapes in it.

## Nice examples

```{mtp-example}
:title: A forest
(motif tree ((real h 1) (color leaf #'green'))
  (rect_ (y 0.15) (width 0.12) (height 0.3)
      (fill #'saddlebrown'))
  (foreach k 3
    (triangle_ (a [-0.4 (+ 0.25 (* h 0.3 k))])
        (b [0.4 (+ 0.25 (* h 0.3 k))])
        (c [0 (+ 0.25 (* h (+ 0.5
                             (* 0.3 k))))])
        (fill leaf))))
(scene s
  (foreach k 24
    (tree_ (x (* 5 (- (/ (mod (* 7 k) 24) 24)
                      0.5)))
        (y (- (/ k 16)))
        (h (+ 0.8 (* 0.5 (abs
                    (sin (* 3 k))))))
        (leaf (mix #'palegreen' #'darkgreen'
                   (/ k 23))))))
(canvas v s)
```

```{mtp-example}
:title: Gauges
(motif gauge ((real value 0) (string of ''))
  (arc_ (r 1) (from 180) (to 0)
      (stroke #'gainsboro')
      (stroke-width 12))
  (arc_ (r 1) (from 180)
      (to (- 180 (* 180 value)))
      (stroke #'crimson') (stroke-width 12))
  (text_ of (y -0.1) (halign 'middle')
      (valign 'top')))
(real t 0.6 (>= 0) (<= 1))
(scene s
  (gauge_ (value t) (of 't'))
  (gauge_ (x 2.6) (value (* t t)) (of 't²'))
  (gauge_ (x 5.2) (value (^ t 3))
      (of 't³')))
(canvas v (x -1.3) (y -0.7)
    (width 7.8) (height 2) s)
(slider all t (from 0) (to 1) (label 't'))
```

## See also

{doc}`variant`, {doc}`group` and {doc}`animation`, and in the specification {ref}`motifs <spec:motif-shapes>`.

# `like`

Copies the arguments of another declaration, so that they are written only once.

```mtp-sig
(HEAD NAME (like OTHER) ARGUMENTS…)
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle a (r 0.4) (fill #'crimson')
      (stroke #'black'))
  (circle b (like a) (x 1))
  (circle c (like a) (x 2)
      (fill #'gold')))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `OTHER` | The name of an earlier declaration of the same kind, such as a circle for a circle, or the name of a {doc}`record`. |
| `ARGUMENTS` | The arguments that differ. They take the place of the copied ones. `(like …)` comes before them. |

It works for shapes, for a {doc}`motif` or a {doc}`variant`, for a {doc}`font`, for a {doc}`term` of a formula and for a {doc}`move`. From a {doc}`group`, a {doc}`row` or a {doc}`column` it copies the arguments and not the members. From a record it copies each attribute that the shape has too.

## Nice examples

```{mtp-example}
:title: One look for three shapes
(record look (color fill #'crimson')
    (unit fill-opacity 0.6))
(scene s
  (circle_ (like look) (x -1.3) (r 0.5))
  (rect_ (like look) (width 0.9) (height 0.9))
  (polygon_ (like look)
      (points {[0.8 -0.45] [1.8 -0.45]
               [1.3 0.45]})))
(canvas v (x -2) (y -0.8)
    (width 4) (height 1.6) s)
(select pick look.fill (label 'color')
  (opt #'crimson' 'red')
  (opt #'steelblue' 'blue')
  (opt #'seagreen' 'green'))
```

```{mtp-example}
:title: Two views through one window
(scene s
  (group day (clip (circle_ (r 1)))
      (defaults (stroke none))
    (rect_ (width 2) (height 2)
        (fill #'skyblue'))
    (circle_ (pos [0.35 0.4]) (r 0.22)
        (fill #'gold'))
    (rect_ (y -0.75) (width 2)
        (height 0.8) (fill #'seagreen')))
  (group night (like day) (shift [2.3 0])
    (rect_ (width 2) (height 2)
        (fill #'midnightblue'))
    (circle_ (pos [-0.3 0.45]) (r 0.16)
        (fill #'ivory'))
    (rect_ (y -0.75) (width 2)
        (height 0.8) (fill #'darkslategray'))))
(canvas v (x -1.1) (y -1.1)
    (width 4.5) (height 2.2) s)
```

## See also

{doc}`record`, {doc}`variant` and {doc}`group`, and in the specification {ref}`what like copies <spec:like-copies>`.

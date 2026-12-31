# `exists-when`

Lets a shape, a group or a term exist only while a condition is true. The shape is declared with `|none` after its head.

```mtp-sig
(exists-when SHAPE:shape CONDITION:bool)
```

## Example

```{mtp-example}
:title: Example 1
(bool on true)
(scene s
  (circle|none c (r 1))
  (exists-when c on))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(toggle show on (label 'on'))
```

## Parts

| Part | What it is |
|---|---|
| `SHAPE` | The shape or the group, declared before with `\|none`, such as `(circle\|none c …)`. In a formula, one of its terms. |
| `CONDITION` | The shape exists while this is true. |

A read of a shape that does not exist, or of one of its attributes, is `none`. To fade a shape in and out, let a canvas draw it with `when`, and use {doc}`on-show`.

## Nice examples

```{mtp-example}
:title: Eggs in a box
(int n 7 (>= 0) (<= 12))
(scene s
  (foreach k 12
    (circle_ (pos [(mod k 4) (floor (/ k 4))])
        (r 0.42) (fill #'whitesmoke')
        (stroke #'silver'))
    (circle|none @'egg-{k}' (r 0.36)
        (pos [(mod k 4) (floor (/ k 4))])
        (fill #'peru'))
    (exists-when @'egg-{k}' (< k n))))
(canvas v s)
(slider eggs n (from 0) (to 12) (label 'eggs'))
```

```{mtp-example}
:title: Only near the center
(scene s
  (circle_ (r 1) (fill none) (stroke #'silver'))
  (circle p (pos [0.4 0.3]) (r 0.12)
      (fill #'crimson'))
  (line|none ray (from [0 0]) (to p.pos)
      (stroke #'crimson') (stroke-width 3)
      (pointer-events false))
  (exists-when ray (< p.pos.mod 1)))
(canvas v (x -1.6) (y -1.6)
    (width 3.2) (height 3.2)
  s (on-drag p p.pos))
```

## See also

{doc}`on-show` and {doc}`if`, and in the specification {ref}`shapes that may not exist <spec:exists-when>`.

# `move`, `jump`, `wait`

Changes a value over time, from the one that it has to another. `jump` changes it at once, and `wait` is a pause.

```mtp-sig
(move TARGET:T|none
  (from:T)
  (to:T TARGET)
  (duration:nonneg 0)
  (ease:ease (fn ((unit t)) t))
  (path:func[T T real T] lerp)
  (lag:nonneg 0.5))

(jump TARGET:T VALUE:T)

(wait SECONDS:nonneg)
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (x -1) (r 0.2)))
(canvas v (x -1.4) (y -0.5)
    (width 2.8) (height 1) s)
(button go (move c.x (to 1) (duration 1))
    (label 'go'))
```

## Parts

| Part | What it is |
|---|---|
| `TARGET` | What changes: a variable, or an attribute such as `c.x`, `c.pos` or `g.r`. |
| `from` | The value at the start. Left out, the value that the target has. |
| `to` | The value at the end. Left out, the value that the target has. |
| `duration` | How long it takes, in seconds. |
| `ease` | How the speed changes on the way: a function from 0 to 1, such as `cubic-in-out` of {doc}`eases`. |
| `path` | The way between the two values: a function of both and of the time from 0 to 1. |
| `lag` | In a {doc}`with-lag <in-order>`, how long after the movement before it this one starts. |
| `VALUE` | The value to which a `jump` changes the target at once. |
| `SECONDS` | How long a `wait` lasts. It is written in an {doc}`in-order`. |

## Nice examples

```{mtp-example}
:title: Along an arc
(scene s
  (arc_ (r 1) (to 180) (stroke #'silver'))
  (circle c (pos [-1 0]) (r 0.15)
      (fill #'crimson')))
(canvas v (x -1.4) (y -0.4)
    (width 2.8) (height 1.7) s)
(button hop (move c.pos
    (to [(- c.x) 0]) (duration 0.8)
    (path (fn ((point p) (point q) (real t))
      [(* p.x (cosd (* 180 t)))
       (sind (* 180 t))])))
  (label 'hop'))
```

```{mtp-example}
:title: Colors change too
(scene s
  (foreach k 8
    (rect @'r-{k}' (x k) (width 0.9)
        (height 2) (fill #'gold'))))
(canvas v (x -0.6) (y -1.2)
    (width 8.2) (height 2.4) s)
(button dusk (at-once (defaults (duration 1))
  (foreach k 8
    (move @'r-{k}'.fill
      (to (mix #'crimson' #'indigo'
               (/ k 7))))))
  (label 'dusk'))
(button dawn (at-once (defaults (duration 1))
  (foreach k 8
    (move @'r-{k}'.fill (to #'gold'))))
  (label 'dawn'))
```

## See also

{doc}`in-order`, {doc}`animation`, {doc}`eases` and {doc}`button`, and in the specification {ref}`movements <spec:movement-arguments>`.

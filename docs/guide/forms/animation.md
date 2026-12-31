# `animation`, `movement`

A movement with a name and parameters, to be used many times. `movement` gives a name to one movement without parameters.

```mtp-sig
(animation NAME PARAMETERS
  (doc:string '')
  MEMBERS:movement+)

(movement NAME TARGET:T|none
  (to:T TARGET)
  (duration:nonneg 0)
  (ease:ease (fn ((unit t)) t)))
```

## Example

```{mtp-example}
:title: Example 1
(animation stretch ((shape q))
  (move q.scale-x (to 2) (duration 0.5)))
(scene s (circle c (r 0.4)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(button go (stretch c) (label 'stretch'))
```

## Parts

| Part | What it is |
|---|---|
| `PARAMETERS` | The parameters, each with its type, and with a default if you like: `((shape q) (real h 1))`. |
| `MEMBERS` | The movements, one after another. They read the parameters. |

An animation is used as `(NAME …)` wherever a movement may be written: in a {doc}`button`, a {doc}`play`, a {doc}`listener` or an {doc}`in-order`.

## Nice examples

```{mtp-example}
:title: One hop for everybody
(animation hop ((circle q) (real h))
  (move q.y (to h) (duration 0.3))
  (move q.y (to 0) (duration 0.3)))
(scene s
  (group g
    (foreach k 6
      (circle_ (x k) (r 0.35)
          (fill (mix #'crimson' #'gold'
                     (/ k 5)))))))
(canvas v (x -0.6) (y -0.6)
    (width 6.2) (height 4.4) s
  (foreach q g.members
    (on-click q
      (hop q (+ 1 (* 0.4 q.x))))))
```

```{mtp-example}
:title: Around the block
(animation lap ((circle q))
  (defaults (duration 0.5))
  (move q.x (to 1)) (move q.y (to 1))
  (move q.x (to -1)) (move q.y (to -1)))
(scene s
  (rect_ (width 2) (height 2) (fill none)
      (stroke #'silver') (stroke-width 6))
  (circle a (pos [-1 -1]) (r 0.18)
      (fill #'crimson')))
(canvas v (x -1.4) (y -1.4)
    (width 2.8) (height 2.8) s)
(play go (in-order (rounds none) (lap a)))
```

## See also

{doc}`move`, {doc}`in-order` and {doc}`motif`, and in the specification {ref}`animations <spec:animation-signature>`.

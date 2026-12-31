# `type`, `interface`

Gives a name to a type, mostly to one with conditions.

```mtp-sig
(type NAME TYPE CONDITIONS…)

(interface NAME (TYPE ATTRIBUTE CONDITIONS…)…)
```

## Example

```{mtp-example}
:title: Example 1
(type share real (>= 0) (<= 1))
(share p 0.3)
(slider s p (from 0) (to 1) (label 'p'))
(readout r f'{(* 100 p):.0f} percent')
```

## Parts

| Part | What it is |
|---|---|
| `TYPE` | A type, such as `real`, `string` or `list[point]`. |
| `CONDITIONS` | Limits on its values: `(>= 0)`, `(< 1)`, `(one-of 1 2 5)`, or `(length 3)` for a list. |
| `ATTRIBUTE` | An attribute that every value of an `interface` has. A function with a parameter of that type accepts every shape or record that has them all. |

## Nice examples

```{mtp-example}
:title: The faces of a coin
(type face string (one-of 'heads' 'tails'))
(face up 'heads')
(scene s
  (circle coin (fill (if (= up 'heads')
                         #'gold' #'silver'))
      (stroke #'gray') (stroke-width 4)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-click coin
    (jump up (if (= up 'heads') 'tails'
                                'heads'))))
(readout r up)
```

```{mtp-example}
:title: Anything with a radius
(interface round (real r) (real x) (real y))
(func around ((round q)) (* 2 pi q.r))
(scene s
  (circle a (x -1.2) (fill #'crimson'))
  (ring b (x 1.2) (r 0.8)
      (fill #'steelblue')))
(canvas v s)
(readout r
  f'{(around a):.2f}, {(around b):.2f}')
```

## See also

{doc}`variables`, {doc}`record` and {doc}`func`, and in the specification {ref}`types <spec:what-a-type-is>`.

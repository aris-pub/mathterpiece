# `variant`

A shape with some of its arguments already given, under a name of its own.

```mtp-sig
(variant NAME PARAMETERS
  (SHAPE_ ARGUMENTS…))
```

## Example

```{mtp-example}
:title: Example 1
(variant dot ()
  (circle_ (r 0.2) (fill #'crimson')))
(scene s
  (dot_)
  (dot_ (x 1))
  (dot_ (x 2)))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `PARAMETERS` | The parameters, each with its type, as in a {doc}`motif`, or `()` for none. |
| `SHAPE_` | The kind of shape, such as `circle`, or a motif, with an underscore: `(circle_ …)`. |
| `ARGUMENTS` | The arguments that are given. They may read the parameters. Every other argument is given where the variant is used. |

## Nice examples

```{mtp-example}
:title: Three kinds of line
(variant axis ()
  (line_ (stroke #'gray') (stroke-width 2)
      (head-end 'dart')))
(variant guide ()
  (line_ (stroke #'silver') (dash {2 5})))
(variant vector ((color k))
  (line_ (stroke k) (stroke-width 4)
      (head-end 'dart')))
(scene s
  (axis_ (from [-0.4 0]) (to [3.4 0]))
  (axis_ (from [0 -0.4]) (to [0 3.2]))
  (guide_ (from [2 1]) (to [3 3]))
  (guide_ (from [1 2]) (to [3 3]))
  (vector_ (to [2 1]) (k #'crimson'))
  (vector_ (to [1 2]) (k #'steelblue'))
  (vector_ (to [3 3]) (k #'seagreen')))
(canvas v (x -0.6) (y -0.6)
    (width 4.2) (height 4) s)
```

## See also

{doc}`motif` and {doc}`shape`, and in the specification {ref}`variants <spec:variant-shapes>`.

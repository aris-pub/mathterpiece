# `none`, `or?`

`none` stands for a value that is not there, such as 1 divided by 0. `or?` gives another value in its place.

```mtp-sig
(or? VALUE:T|none OTHERWISE:T):T

(none? VALUE):bool

(some? VALUE):bool
```

## Example

```{mtp-example}
:title: Example 1
(real a 0)
(slider s a (from -1) (to 1) (step 0.5)
    (label 'a'))
(readout r (or? f'1/a = {(/ 1 a):.1f}'
                'no value'))
```

## Parts

| Part | What it is |
|---|---|
| `VALUE` | A value that may be `none`. An expression that reads `none` is itself `none`. |
| `OTHERWISE` | The value of an `or?` when VALUE is `none`. |

A type such as `real|none` accepts `none`, and `real` does not: the compiler refuses a source in which a `real` may become `none`. A shape declared with `|none`, such as `(circle|none c …)`, does not exist while one of its values is `none`.

## Nice examples

```{mtp-example}
:title: Where the lines meet
(real a 0.5)
(scene s
  (line_ (from [-3 1]) (to [3 1])
      (stroke #'steelblue') (stroke-width 2))
  (line_ (from [-3 (* -3 a)])
      (to [3 (* 3 a)])
      (stroke #'seagreen') (stroke-width 2))
  (circle|none meet (r 0.12) (fill #'crimson')
      (pos [(/ 1 a) 1])))
(canvas v (x -3) (y -2)
    (width 6) (height 4) s)
(slider slope a (from -1.5) (to 1.5)
    (step 0.25) (ticks 0.5) (label 'slope'))
(readout r (or? f'they meet at {(/ 1 a):.2f}'
                'they never meet'))
```

## See also

{doc}`if`, {doc}`exists-when` and {doc}`variables`, and in the specification {ref}`how none spreads <spec:none-propagates>`.

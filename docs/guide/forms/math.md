# The file math

More functions on numbers. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import math factorial gcd)
(readout r f'{(factorial 10)}, {(gcd 84 36)}')
```

## Names

| Call | Value |
|---|---|
| `(clamped x lo hi)` | x, kept between lo and hi |
| `(rescaled x a b c d)` | x moved from the interval a to b onto the interval c to d |
| `(smoothstep a b x)` | 0 up to a, 1 from b on, and a smooth curve between |
| `(sigmoid x)` | from 0 far left to 1 far right, and 1/2 at 0 |
| `(mean xs)` | the mean of a list, and `none` for an empty one |
| `(factorial n)` | 1 · 2 · … · n |
| `(binomial n k)` | the number of ways to choose k things out of n |
| `(gcd a b)` | the greatest common divisor |

## Nice examples

```{mtp-example}
:title: The S-shaped curves
(import math sigmoid)
(scene s
  (foreach k 8
    (polyline_ (stroke (mix #'crimson' #'gold'
                            (/ k 7)))
        (stroke-width 2)
        (points (map (range -4 4 (num 160))
          (fn x [x (* 4 (sigmoid
                     (* (+ k 0.5) x)))]))))))
(canvas v s)
```

```{mtp-example}
:title: Which fractions are in lowest terms
(import math gcd)
(scene s
  (foreach i (range 1 31)
    (foreach j (range 1 31)
      (rect_ (pos [i j]) (width 1) (height 1)
          (fill (if (= (gcd i j) 1)
                    #'mediumslateblue'
                    #'lavender'))))))
(canvas v s)
```

## See also

{doc}`arithmetic` and {doc}`geometry`, and in the specification {ref}`the file math <spec:math-file>`.

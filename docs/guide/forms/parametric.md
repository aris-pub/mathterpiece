# `parametric`

A curve, drawn through the points that a function gives for many values.

```mtp-sig
(parametric NAME VALUES FUNCTION ARGUMENTS…)
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (parametric c (range 0 360 (num 90))
      (fn t (polar 1 t))
      (stroke #'mediumslateblue')))
(canvas v s)
```

## Parts

| Part | What it is |
|---|---|
| `VALUES` | The numbers for which the curve has a point, such as `(range 0 360 (num 90))`. |
| `FUNCTION` | A function from a number to a point. |
| `ARGUMENTS` | Those of a {doc}`polyline`, such as its `stroke`. |

## Nice examples

```{mtp-example}
:title: A butterfly
(scene s
  (parametric c (range 0 12.57 (num 900))
      (fn t (* (- (exp (cos t))
                  (* 2 (cos (* 4 t)))
                  (^ (sin (/ t 12)) 5))
               [(sin t) (cos t)]))
      (stroke #'darkorchid')
      (stroke-width 2)))
(canvas v s)
```

```{mtp-example}
:title: The figures of Lissajous
(int a 3)
(int b 2)
(real d 45)
(scene s
  (parametric c (range 0 360 (num 721))
      (fn t [(sind (+ d (* a t)))
             (sind (* b t))])
      (stroke #'crimson') (stroke-width 2)))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider sa a (from 1) (to 7) (label 'a'))
(slider sb b (from 1) (to 7) (label 'b'))
```

## See also

{doc}`polyline`, {doc}`func` and {doc}`lists`, and in the specification {ref}`shorter ways to write a form <spec:sugar-rewrites>`.

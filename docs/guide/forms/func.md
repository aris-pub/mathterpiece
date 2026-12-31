# `func`, `fn`

A function: a value that is worked out from others. `func` declares one with a name, and `fn` is one without a name.

```mtp-sig
(func NAME PARAMETERS BODY)

(func[TYPE] NAME PARAMETERS BODY)

(fn PARAMETERS BODY)
```

## Example

```{mtp-example}
:title: Example 1
(func square ((real x)) (* x x))
(readout r f'{(square 12)}')
```

## Parts

| Part | What it is |
|---|---|
| `TYPE` | The type of the value. A function that calls itself needs it. |
| `PARAMETERS` | The parameters, each with its type, and with a default if you like: `((real x) (real k 1))`. In a `fn` that is given to another function, a bare name is enough: `(fn x (* x x))`. |
| `BODY` | One expression. |

## Nice examples

```{mtp-example}
:title: Any curve you can write
(real k 3)
(func f ((real x)) (* x (sin (* k x))))
(scene s
  (foreach m 7
    (polyline_ (stroke-width 2)
        (stroke (mix #'crimson' #'gold'
                     (/ m 6)))
        (points (map (range -4 4 (num 160))
          (fn x [x (+ (f x)
                      (* 0.4 m))]))))))
(canvas v (x -4) (y -4)
    (width 8) (height 10) s)
(slider wave k (from 0) (to 6) (label 'k'))
```

```{mtp-example}
:title: A function of a function
(func f ((real x)) (sin (* x x)))
(func slope ((func[real real] g) (real x))
  (* 50 (- (g (+ x 0.01)) (g (- x 0.01)))))
(real a 1)
(scene s
  (polyline_ (stroke #'mediumslateblue')
      (stroke-width 2)
      (points (map (range -3 3 (num 240))
                (fn x [x (f x)]))))
  (line_ (stroke #'crimson') (stroke-width 2)
      (from [(- a 1) (- (f a) (slope f a))])
      (to [(+ a 1) (+ (f a) (slope f a))]))
  (circle_ (pos [a (f a)]) (r 0.08)
      (fill #'crimson')))
(canvas v (x -3) (y -2)
    (width 6) (height 4) s)
(slider place a (from -3) (to 3) (label 'x'))
```

## See also

{doc}`lists`, {doc}`let` and {doc}`animation`, and in the specification {ref}`functions <spec:functions>`.

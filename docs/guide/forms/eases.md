# The file eases

Ways in which a movement speeds up and slows down. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import eases bounce-out)
(scene s (circle c (x -1) (r 0.2)))
(canvas v (x -1.4) (y -0.5)
    (width 2.8) (height 1) s)
(button go (move c.x (from -1) (to 1)
             (duration 1) (ease bounce-out))
    (label 'go'))
```

## Names

| Name | How it moves |
|---|---|
| `linear` | at one speed |
| `cubic-in`, `cubic-out`, `cubic-in-out` | slowly at the start, at the end, or at both |
| `back-in`, `back-out`, `back-in-out` | a little too far, and back |
| `spring-in`, `spring-out`, `spring-in-out` | like a spring that settles |
| `elastic-in`, `elastic-out`, `elastic-in-out` | like a plucked string |
| `bounce-in`, `bounce-out`, `bounce-in-out` | like a ball that lands and bounces |

A name that ends in `-in` has its effect at the start of the movement, one in `-out` at the end, and one in `-in-out` at both. An ease of your own is a {doc}`func` from 0 to 1 whose value is 0 at 0 and 1 at 1.

## Nice examples

```{mtp-example}
:title: The great race
(import eases)
(real t 0 (>= 0) (<= 1))
(scene s
  (foreach (( k 6))
    (circle_ (r 0.2) (y (- (* 0.5 k)))
        (x (* 5 (cond
          ((= k 0) t)
          ((= k 1) (eases.cubic-in t))
          ((= k 2) (eases.cubic-out t))
          ((= k 3) (eases.cubic-in-out t))
          ((= k 4) (eases.back-out t))
          (else (eases.bounce-out t)))))
        (fill (mix #'crimson' #'gold'
                   (/ k 5))))))
(canvas v (x -0.5) (y -2.9)
    (width 6.4) (height 3.3) s)
(play race (move t (from 0) (to 1)
             (duration 2)))
```

```{mtp-example}
:title: The shape of a spring
(import eases)
(real t 0.3 (>= 0) (<= 1))
(scene s
  (line_ (from [0 1]) (to [1 1])
      (stroke #'silver'))
  (polyline_ (stroke #'mediumslateblue')
      (stroke-width 3)
      (points (map (range 0 1 (num 160))
        (fn x [x (eases.spring-out
                    (min 1 (max 0 x)))]))))
  (circle_ (r 0.04) (fill #'crimson')
      (pos [t (eases.spring-out t)])))
(canvas v (x -0.1) (y -0.1)
    (width 1.2) (height 1.4) s)
(slider st t (from 0) (to 1) (label 't'))
```

## See also

{doc}`move` and {doc}`import`, and in the specification {ref}`the file eases <spec:eases-file>`.

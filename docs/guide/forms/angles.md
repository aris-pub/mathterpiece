# Angles

Sine, cosine and the other functions of an angle. An angle is in radians in `sin`, and in degrees in `sind` and every other name that ends in `d`.

## Example

```{mtp-example}
:title: Example 1
(angle a 30)
(dial d a (label 'angle'))
(readout r f'sine {(sind a):.3f}')
```

## Functions

```{mtp-functions}
sin: The sine of an angle in radians.
cos: The cosine.
tan: The tangent.
sec: 1 over the cosine.
csc: 1 over the sine.
cot: 1 over the tangent.
sind: The sine of an angle in degrees.
cosd: The cosine.
tand: The tangent.
secd: 1 over the cosine.
cscd: 1 over the sine.
cotd: 1 over the tangent.
asin: The angle with the sine X, in radians.
acos: The angle with the cosine X.
atan: The angle with the tangent X.
asind: The angle with the sine X, in degrees.
acosd: The angle with the cosine X.
atand: The angle with the tangent X.
rad: X radians in degrees.
turn: X full turns in degrees.
to-rad: X degrees in radians.
to-turn: X degrees in full turns.
unwrap: The number of an `angle`, or of another type that starts again after a turn.
```

## Nice examples

```{mtp-example}
:title: A circle and its wave
(real t 60 (>= 0) (<= 360))
(scene s
  (circle_ (x -1.4) (fill none)
      (stroke #'silver'))
  (polyline_ (stroke #'crimson')
      (stroke-width 2)
      (points (map (range 0 t (num 200))
        (fn a [(/ a 100) (sind a)]))))
  (line_ (from [(- (cosd t) 1.4) (sind t)])
      (to [(/ t 100) (sind t)])
      (stroke #'silver'))
  (circle_ (r 0.08) (fill #'crimson')
      (pos [(- (cosd t) 1.4) (sind t)])))
(canvas v (x -2.6) (y -1.3)
    (width 6.4) (height 2.6) s)
(play p (move t (from 0) (to 360)
          (duration 4)))
```

```{mtp-example}
:title: Gears
(real a 0)
(scene s
  (foreach k 2
    (group_ (shift-x (* 2.05 k))
        (rotate (if (= k 0) a (- 9 a)))
      (polygon_ (fill (if (= k 0) #'peru'
                          #'slategray'))
        (points (map (range 0 360 (num 361))
          (fn t (polar (+ 1 (* 0.05
            (lerp -1 1 (min 1 (max 0
              (+ 0.5 (* 3 (sind (* 20
                t))))))))) t)))))
      (circle_ (r 0.15) (fill #'white')))))
(canvas v (x -1.2) (y -1.2)
    (width 4.5) (height 2.4) s)
(slider turn a (from -180) (to 180)
    (label 'turn'))
```

## See also

{doc}`points`, {doc}`arithmetic` and {doc}`dial`, and in the specification {ref}`the functions of angles <spec:angle-functions>`.

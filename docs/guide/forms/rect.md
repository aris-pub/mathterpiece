# `rect`

A rectangle with its center at (x, y).

```{mtp-signature} rect
```

## Example

```{mtp-example}
:title: Example 1
(scene s (rect r (width 2) (height 1)))
(canvas v s)
```

## Arguments

```{mtp-arguments} rect
width, height: The width and the height.
rx, ry: The radii of the round corners, across and up. The corners are round when both are above 0.
x, y: The center. `(pos [1 2])` sets both.
```

## Nice examples

```{mtp-example}
:title: Squares inside squares
(real turn 8 (>= 0) (<= 45))
(real f (or? (/ 1 (+ (cosd turn)
                     (sind turn))) 1))
(scene s
  (foreach k 24
    (rect_ (width 2) (height 2)
        (rotate (* turn k))
        (scale-x (^ f k)) (scale-y (^ f k))
        (fill (if (= (mod k 2) 0)
                  #'mediumslateblue'
                  #'lavender')))))
(canvas v (x -1.1) (y -1.1)
    (width 2.2) (height 2.2) s)
(slider by turn (from 0) (to 45)
    (label 'rotate'))
```

```{mtp-example}
:title: From squares to disks
(scene s
  (foreach i 6
    (foreach j 6
      (rect_ (pos [i j])
          (width 0.8) (height 0.8)
          (rx (* 0.08 i)) (ry (* 0.08 j))
          (fill (mix #'crimson' #'orange'
                     (/ (+ i j) 10)))))))
(canvas v s)
```

```{mtp-example}
:title: A wave of bars
(real t 0)
(scene s
  (foreach k 30
    (rect_ (x (* 0.1 k)) (width 0.06)
        (height (+ 0.2 (abs (sind
                         (+ t (* 12 k))))))
        (rx 0.03) (ry 0.03)
        (fill #'seagreen'))))
(canvas v (x -0.2) (y -0.9)
    (width 3.3) (height 1.8) s)
(play run
    (in-order (rounds none)
      (move t (from 0) (to 180)
        (duration 2)))
    (label 'wave'))
```

## See also

{doc}`polygon` and {doc}`triangle`, and in the specification {ref}`the signatures of the shapes <spec:shape-signatures>`.

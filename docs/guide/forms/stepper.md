# `stepper`

Two arrows, with which the reader moves through the steps of an animation, one at a time.

```{mtp-signature} stepper
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (r 0.3)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(stepper t (in-order
  (jump c.r 0.3)
  (move c.r (to 0.6) (duration 0.4))
  (move c.r (to 1) (duration 0.4))))
```

## Arguments

```{mtp-arguments} stepper
EFFECT: The movement. Each member of an {doc}`in-order` is a step.
```

Write a `jump` to the values at the start as the first step, as in these examples. The reader then begins at step 1 and can come back to it.

## Nice examples

```{mtp-example}
:title: Build a house
(real n 1 (>= 0) (<= 4))
(func shown ((int k))
  (min 1 (max 0 (- n k))))
(scene s
  (rect_ (width 2) (height 1.6)
      (fill #'burlywood'))
  (triangle_ (a [-1.3 0.8]) (b [1.3 0.8])
      (c [0 1.9]) (fill #'firebrick')
      (opacity (shown 1)))
  (rect_ (y -0.4) (width 0.5) (height 0.8)
      (fill #'saddlebrown')
      (opacity (shown 2)))
  (foreach side {-1 1}
    (rect_ (pos [(* 0.6 side) 0.3])
        (width 0.4) (height 0.4)
        (fill #'lightskyblue')
        (opacity (shown 3)))))
(canvas v (x -1.8) (y -1.1)
    (width 3.6) (height 3.3) s)
(stepper build (in-order
  (jump n 1)
  (move n (to 2) (duration 0.5))
  (move n (to 3) (duration 0.5))
  (move n (to 4) (duration 0.5))))
```

```{mtp-example}
:title: Halves of halves
(int n 1 (>= 0) (<= 7))
(scene s
  (rect_ (pos [1 1]) (width 2) (height 2)
      (fill none) (stroke #'gray'))
  (foreach k 7
    (let ((w (^ 0.5 (floor (/ (+ k 1) 2))))
          (h (^ 0.5 (floor (/ k 2)))))
      (rect_ (width (* 2 w (if (= (mod k 2) 0)
                               0.5 1)))
          (height (* 2 h 0.5
            (if (= (mod k 2) 0) 2 1)))
          (pos [(- 2 (* w (if (= (mod k 2) 0)
                              1.5 1)))
                (- 2 (* h (if (= (mod k 2) 0)
                              1 1.5)))])
          (fill (mix #'mediumslateblue'
                     #'orange' (/ k 6)))
          (opacity (if (< k n) 1 0))))))
(canvas v s)
(stepper cut (in-order
  (jump n 1) (jump n 2) (jump n 3) (jump n 4)
  (jump n 5) (jump n 6) (jump n 7)))
```

## See also

{doc}`play`, {doc}`button` and {doc}`in-order`, and in the specification {ref}`steppers <spec:stepper-inputs>`.

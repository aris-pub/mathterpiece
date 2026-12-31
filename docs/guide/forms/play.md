# `play`

A player with a play button and a bar, on which the reader plays an animation, pauses it, or moves through it.

```{mtp-signature} play
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (x -1) (r 0.2)))
(canvas v (x -1.4) (y -0.5)
    (width 2.8) (height 1) s)
(play p (move c.x (from -1) (to 1)
          (duration 2)))
```

## Arguments

```{mtp-arguments} play
EFFECT: The movement that is played. Each member of an {doc}`in-order` is a step.
buttons: Whether each step has a bar of its own, with the number of the step and its label.
rest: A pause after each step, in seconds.
labels: A text for each step, such as `(labels 'first' 'second')`.
```

## Nice examples

```{mtp-example}
:title: A proof in three steps
(real t 0 (>= 0) (<= 2))
(scene s
  (foreach k 4
    (rect_ (x k) (y (/ (+ k 1) 2)) (width 0.94)
        (height (+ k 1))
        (fill #'mediumslateblue'))
    (rect_ (x k) (width 0.94) (height (- 4 k))
        (y (+ 1 k (/ (- 4 k) 2)
              (max 0 (- 2 t))))
        (fill #'orange') (opacity (min 1 t)))))
(canvas v (x -2) (y -0.2)
    (width 7) (height 6.4) s)
(play p (in-order
    (jump t 0)
    (move t (to 1) (duration 0.6))
    (move t (to 2) (duration 0.8)))
  (buttons true)
  (labels 'the sum' 'the sum, twice'
          '4 times 5'))
```

```{mtp-example}
:title: An orbit
(real t 0)
(scene s
  (circle_ (r 0.25) (fill #'gold'))
  (ellipse_ (rx 1.4) (ry 0.9) (fill none)
      (stroke #'silver'))
  (group planet (shift [(* 1.4 (cosd t))
                        (* 0.9 (sind t))])
    (circle_ (r 0.12) (fill #'steelblue'))
    (circle_ (pos (polar 0.25 (* 12 t)))
        (r 0.05) (fill #'gray'))))
(canvas v (x -1.8) (y -1.3)
    (width 3.6) (height 2.6) s)
(play p (in-order (rounds none)
    (move t (from 0) (to 360)
      (duration 6))))
```

## See also

{doc}`stepper`, {doc}`button` and {doc}`in-order`, and in the specification {ref}`plays <spec:play-button>`.

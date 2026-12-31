# `button`

Starts a movement when the reader presses it.

```{mtp-signature} button
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle c (r 0.3)))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4) s)
(button grow (move c.r (to 1) (duration 0.5))
    (label 'grow'))
```

## Arguments

```{mtp-arguments} button
EFFECT: The movement that the button starts, such as a {doc}`move`, a {doc}`jump <move>` or an {doc}`in-order`.
```

## Nice examples

```{mtp-example}
:title: A quarter turn
(import eases back-out)
(scene s
  (group g (rotate 0)
    (foreach k 4
      (rect_ (x 0.5) (y 0.5) (width 0.9)
          (height 0.9) (rotate (* 90 k))
          (fill {#'crimson' #'orange'
                 #'seagreen'
                 #'steelblue'}[k])))))
(canvas v (x -1.6) (y -1.6)
    (width 3.2) (height 3.2) s)
(button turn (move g.rotate
               (to (+ g.rotate 90))
               (duration 0.6)
               (ease back-out))
    (label 'turn'))
```

```{mtp-example}
:title: Roll the dice
(import rand)
(int n (rand.rand-int 1 6))
(list[point] spots {[0 0] [-1 1] [1 -1] [1 1]
                    [-1 -1] [-1 0] [1 0]})
(scene s
  (rect_ (width 3.4) (height 3.4) (rx 0.5)
      (ry 0.5) (fill #'crimson'))
  (foreach k 7
    (circle_ (pos (or? spots[k] [0 0]))
        (r 0.32) (fill #'white')
        (opacity (if (cond
          ((= k 0) (= (mod n 2) 1))
          ((<= k 2) (>= n 2))
          ((<= k 4) (>= n 4))
          (else (= n 6))) 1 0)))))
(canvas v s)
(button roll (rand.dice-roll) (label 'roll'))
```

## See also

{doc}`play`, {doc}`stepper` and {doc}`move`, and in the specification {ref}`a press on a button <spec:button-press>`.

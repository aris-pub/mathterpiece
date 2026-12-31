# The file rand

Random values. They stay the same until the seed changes, so a figure looks the same each time that the page opens. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import rand rand-int dice-roll)
(int n (rand-int 1 6))
(readout r f'{n}')
(button roll (dice-roll) (label 'roll'))
```

## Functions

```{mtp-functions}
rand: A number from LO to HI, or from 0 to 1.
rand-int: A whole number from LO to HI, both included.
choice: One item of a list.
shuffled: The items of a list in a random order.
next-seed: The seed after S.
```

`(dice-roll)` is a movement that changes the seed, and with it every random value: a {doc}`button` can start it. Each function takes `(seed S)`, for a seed of your own that is declared `(rand-seed S 0)`.

## Nice examples

```{mtp-example}
:title: A walk
(import rand)
(scene s
  (foreach k 200
    (point @'p-{k}' (if (= k 0) [0 0]
      (+ (name f'p-{(- k 1)}')
         (polar 1 (rand.rand 0 360))))))
  (foreach k (range 1 200)
    (line_ (from (name f'p-{(- k 1)}'))
        (to (name f'p-{k}')) (stroke-width 2)
        (line-cap 'round')
        (stroke (mix #'slateblue' #'orange'
                     (/ k 200))))))
(canvas v (x -16) (y -16)
    (width 32) (height 32) s)
(button again (rand.dice-roll) (label 'walk'))
```

```{mtp-example}
:title: Pi from the rain
(import rand)
(scene s
  (rect_ (width 2) (height 2)
      (fill #'aliceblue'))
  (circle_ (fill none) (stroke #'steelblue'))
  (foreach k 400
    (let ((q [(rand.rand -1 1)
              (rand.rand -1 1)]))
      (circle_ (pos q) (r 0.02)
          (fill (if (< q.mod 1) #'crimson'
                    #'gray'))))))
(canvas v s)
(button again (rand.dice-roll) (label 'rain'))
```

## See also

{doc}`button`, {doc}`lists` and {doc}`import`, and in the specification {ref}`random values <spec:random-signatures>`.

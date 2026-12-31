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

## Many random values

A random call may be written in a function. Each call of the function with other arguments gives a new value, and a call with the same arguments gives the same value again. So `map` over a range makes a list of independent values:

```{mtp-example}
:title: 200 coin tosses
(import rand rand-int dice-roll)
(int n 200 (>= 1) (<= 200))
(list[int] tosses
  (map (range 0 n) (fn k (rand-int 0 1))))
(scene s
  (foreach k n
    (rect_ (x (mod k 20)) (y (floor (/ k 20)))
        (width 0.9) (height 0.9)
        (fill (if (= tosses[k] 1)
                  #'orange' #'slateblue')))))
(canvas v (x -1) (y -1)
    (width 21) (height 11) s)
(slider count n (from 1) (to 200)
    (label 'tosses'))
(readout r
  f'{(sum tosses)} heads in {n} tosses')
(button again (dice-roll) (label 'toss again'))
```

The slider adds and removes tosses at the end, and the others stay as they are.

Only the parameters of the functions in which the random call itself is written count. With `(func toss () (rand-int 0 1))`, the list `(map (range 0 10) (fn i (toss)))` is one value ten times, since `toss` has no parameter. Give it one: with `(func toss ((int i)) (rand-int 0 1))`, `(map (range 0 10) (fn i (toss i)))` is ten independent values.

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

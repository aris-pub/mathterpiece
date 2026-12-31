# Lists

A list is written `{1 2 3}`. `xs[0]` is its first item, `xs[-1]` its last, `xs[1:3]` a part of it, and `xs.length` the number of its items.

## Example

```{mtp-example}
:title: Example 1
(list xs {3 1 2})
(readout r f'{(sum xs)},
  {(map xs (fn x (* x x)))}')
```

## Functions

```{mtp-functions}
range: The numbers from LO up to HI, without HI, one apart, or `gap` apart. With `(num N)`, N numbers evenly apart, HI included.
map: The value of F for each item.
where: The items for which F is true.
first: The first item for which F is true, or `none`.
count: The number of items for which F is true.
any: Whether F is true for an item, or whether an item is true.
all: Whether F is true for every item, or whether every item is true.
sum: The sum of the items.
reduce: START combined with each item in turn: F takes the value so far and the item.
sorted: The items from the smallest value of F to the largest.
reversed: The items from the last to the first.
joined: The items of several lists, one list after another.
flattened: The items of a list of lists.
slice: The items from the place FROM up to the place TO.
distinct: The items without repetitions.
repeated: A list with X, N times.
has?: Whether X is an item.
index: The place of X, or `none`.
somes: The items that are not `none`.
```

`(collect x xs BODY)` is a list with the value of BODY for each item `x` of `xs`, and `(collect x xs (where TEST) BODY)` one for the items that meet the test.

## Nice examples

```{mtp-example}
:title: The primes stay
(func prime? ((int n))
  (= 2 (count (range 1 (+ n 1))
         (fn d (= (mod n d) 0)))))
(scene s
  (foreach n (where (range 1 145) prime?)
    (circle_ (r 0.4)
        (pos [(mod (- n 1) 12)
              (- (floor (/ (- n 1) 12)))])
        (fill #'crimson')))
  (foreach n (range 1 145)
    (circle_ (r 0.1) (fill #'silver')
        (pos [(mod (- n 1) 12)
          (- (floor (/ (- n 1) 12)))]))))
(canvas v s)
```

```{mtp-example}
:title: Sorted by the distance
(list ps (map (range 0 40)
  (fn k [(* 3 (sin (* 91 k)))
         (* 2 (cos (* 57 k)))])))
(scene s
  (circle p (r 0.14) (fill #'crimson'))
  (foreach q ps
    (circle_ (pos q) (r 0.07)
        (fill #'steelblue')))
  (foreach q (slice (sorted ps
               (fn q (dist q p.pos))) 0 8)
    (line_ (from p.pos) (to q)
        (stroke #'crimson')
        (pointer-events false))))
(canvas v (x -3.3) (y -2.3)
    (width 6.6) (height 4.6)
  s (on-drag p p.pos))
```

## See also

{doc}`foreach`, {doc}`func` and {doc}`arithmetic`, and in the specification {ref}`the functions on lists <spec:list-functions>`.

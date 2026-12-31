# Numbers

Arithmetic, comparisons and rounding.

## Example

```{mtp-example}
:title: Example 1
(readout r f'{(+ 1 2 3)}, {(/ 22 7):.3f},
  {(^ 2 10)}, {(mod 17 5)}')
```

## Functions

```{mtp-functions}
abs: The number without its sign.
sqrt: The square root, and `none` for a number below 0.
exp: e to the power of X.
log: The logarithm of X, and `none` when X is not above 0.
sign: 1 above 0, −1 below 0, and 0 for 0.
round: The nearest whole number.
floor: The whole number at or below X.
ceil: The whole number at or above X.
places: X rounded to K decimal places.
min: The smallest of the numbers, or the item of a list with the smallest key.
max: The largest of the numbers, or the item of a list with the largest key.
clamped: X, kept between LO and HI. For points, X is kept in the rectangle whose corners are LO and HI.
lerp: The value between A and B at T: A at 0, B at 1. It works for numbers, points, colors and lists.
fmt: The value as text, with a format such as `'.2f'` for two decimals.
```

The operators are written before the numbers, and `+`, `-` and `*` take any number of them: `(+ 1 2 3)`, `(- 5 2)`, `(* 2 3 4)`. `/` and `^` take two: `(/ 1 2)`, `(^ 2 10)`. `(mod A B)` is the remainder of A divided by B, and `(- X)` is minus X. A division by 0 is `none`.

The comparisons are `=`, `!=`, `<`, `<=`, `>` and `>=`, and `(not B)` is true when B is false. Two constants are `pi` and `euler`, and `tau` is 2π.

## Nice examples

```{mtp-example}
:title: Staircases
(scene s
  (foreach (( f {(fn ((real x)) (floor x))
                 (fn ((real x)) (round x))
                 (fn ((real x)) (ceil x))}))
    (polyline_ (stroke #'mediumslateblue')
        (stroke-width 2)
        (points (map (range -3 3 (num 400))
                  (fn x [x (f x)])))))
  (line_ (from [-3 -3]) (to [3 3])
      (stroke #'silver')))
(canvas v s)
```

```{mtp-example}
:title: Remainders
(int m 7 (>= 2) (<= 12))
(scene s
  (foreach i 24
    (foreach j 24
      (rect_ (pos [i j]) (width 1) (height 1)
          (fill (mix #'midnightblue' #'gold'
            (min 1 (/ (mod (* i j) m) m))))))))
(canvas v s)
(slider sm m (from 2) (to 12) (label 'm'))
```

## See also

{doc}`angles`, {doc}`lists` and {doc}`math`, and in the specification {ref}`the operators <spec:operators>`.

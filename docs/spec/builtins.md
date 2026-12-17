# Built-in functions

This page defines every {term}`built-in` function and constant ({numref}`built-ins`). The built-in
types are defined in {doc}`types`, and the files of the {term}`standard library` in {doc}`stdlib`.

## How to read this page

Each built-in function is defined by its signature ({ref}`signatures`) and by the rule of this page
that lists it. The signature ends with the result type of the function, except where the rule states
the result type in words. The rule's table holds the value of a call and its range
({numref}`ranges`):

- A range written as "its type" is the range of the result type ({numref}`range-rules`).
- An empty cell of a Range column stands for a result that has no range.
- An end of a range written with π is the binary64 number nearest to its exact value.

The arguments for which a call evaluates to `none` are listed in
{numref}`expressions-that-evaluate-to-none`, and the type of a call includes `none` as
{numref}`none-only-where-allowed`, {numref}`may-evaluate-to-none` and {numref}`none-without-ranges`
state.

This rule exists to fix the type that each letter in the signature of a built-in function stands for
in a call.

```{rule} signature-letters
`T`, `U` and `A`, written as a type or within a type in the signature of a built-in function, each
stand for any one type, which is the same type everywhere in the signature and the table row of the
function. `N` stands in the same way for one of the number types `int`, `ratio`, `real` and
`complex`. A call is a {term}`compile error` unless some choice of types for the letters makes the
type of each argument a {term}`subtype` of the type of its parameter, and each letter is then the
narrowest such type. A letter is never a union that no type of an argument already holds.
```

So `(joined {1} {2.5})` is a `list[real]`, since an `int` is a `real`, and `(joined {1} {'a'})` is a
compile error, since no argument has the type `int|string`.

## Operators

This rule exists to define the values of the built-in functions whose names are
{term}`operators <operator>`.

```{rule} operators
| Function | Arguments | Its value |
|---|---|---|
| `+`, `*` | one number or more | the sum of the numbers, and their product |
| `-` | one number or more | minus the number when there is one, and otherwise the first number minus the others |
| `/` | two numbers A and B | A divided by B |
| `^` | two numbers A and B | A to the power B |
| `mod` | two ints, ratios or reals A and B | A - B × ⌊A / B⌋, which has the sign of B |
| `<`, `<=`, `>`, `>=` | two ints, ratios or reals A and B | `true` exactly when A is below B, at most B, above B, or at least B |
| `=`, `!=` | two values | {numref}`equality-operands`, {numref}`equality-by-content` |
| `not` | one bool | `true` for `false`, and `false` for `true` |

The result type of `+`, `-`, `*`, `/`, `^` and `mod` is stated in {numref}`number-result-types`,
and its range in {numref}`range-rules`. The arguments of `+` and `-` may also be points, and the
arguments of `*` and `/` may be a point and a real ({numref}`point-arithmetic`). A call of `<`,
`<=`, `>`, `>=` or `not` evaluates to a `bool`.
```

So `(mod -1 360)` is 359, and `(< a b c)` is a compile error, since a call of `<` has two arguments.

This rule exists to define `+`, `-` and `*` on lists of numbers.

```{rule} list-arithmetic
A call of `+`, `-` or `*` whose arguments are lists of numbers that all have the same
{term}`known length` evaluates to the list of the results for the items at each index. A call of `*`
whose arguments are reals and one list of numbers with a known length evaluates to the list of the
items of the list, each multiplied by every real. Any other call of `+`, `-` or `*` that has a list
among its arguments is a compile error.
```

So `(+ {1 2} {10 20})` is `{11 22}`, and `(* 2 {1 2})` is `{2 4}`. `(+ 2 {1 2})` is a compile error.

## Colors

This rule exists to define the light value and the dark value of a color, which each built-in
function on colors computes separately.

```{rule} light-and-dark-values
A color has two sets of the channels `r`, `g`, `b` and `a`: its light value and its dark value. The
runtime draws a color as CSS `light-dark(L, D)`, with L its light value and D its dark value, so the
browser shows the light value where the used color scheme of the element is light, and the dark
value where it is dark. A built-in function on colors computes the light value of its result
from the light values of its arguments, and its dark value from their dark values. Reading a channel
of a color that is known when compiling ({numref}`known-when-compiling`) is a compile error when the
light value and the dark value of that channel differ. Reading a channel of any other color
evaluates to the channel of its light value.
```

So `(color k const@(light-dark #'red' #'blue')) (real v const@k.r)` is a compile error, since `k.r`
is 1 in the light value and 0 in the dark value.
`(color k const@(light-dark #'ff0000' #'ff00ff')) (real v const@k.r)` declares a `v` that holds 1,
since both values of `k` have the red channel 1.

This rule exists to define the built-in functions that make colors.

````{rule} color-functions
```mtp-sig
(rgb R:unit G:unit B:unit A:unit?1):color

(mix C:color D:color T:unit):color

(tint C:color T:unit):color

(shade C:color T:unit):color

(light-dark L:color D:color):color
```

| Call | Its value |
|---|---|
| `(rgb R G B A)` | the color whose channels `r`, `g`, `b` and `a` are R, G, B and A in both its light value and its dark value |
| `(mix C D T)` | the color that lies the fraction T of the way from C to D, which, for p = 100 × T, is the color of CSS `color-mix(in srgb, C, D p%)` with premultiplied alpha, each channel rounded by {numref}`mixed-color-channels` |
| `(tint C T)` | `(mix C #'ffffff' T)` |
| `(shade C T)` | `(mix C #'000000' T)` |
| `(light-dark L D)` | the color whose light value is the light value of L, and whose dark value is the dark value of D |
````

So `(mix c d 0.5)`, for two colors `c` and `d`, is halfway between the light values of `c` and `d`
where the page is light, and halfway between their dark values where it is dark, and
`(light-dark #'red' #'ff0000')` is the color `#'red'`.

## Numbers

This rule exists to list the built-in functions on numbers.

````{rule} number-functions
```mtp-sig
(abs X:N):N

(abs X:complex):real

(sqrt X:real):real

(exp X:real):real

(log X:real BASE:real?euler):real

(sign X:real):int

(round X:real):int

(floor X:real):int

(ceil X:real):int

(places X:real K:int):real

(unwrap X:modular):T

(lerp A:real B:real T:real):real

(lerp A:point B:point T:real):point

(lerp A:color B:color T:real):color

(lerp A:list[U] B:list[U] T:real):list[U]
```

| Call | Its value | Range |
|---|---|---|
| `(abs X)` | the absolute value of X, for a complex its modulus. In the first signature, N is `int`, `ratio` or `real` | {numref}`range-rules` |
| `(sqrt X)` | the square root of X | from the square root of the lower end of X to the square root of its upper end, each end below 0 taken as 0 |
| `(exp X)` | e to the power X | from e to the power of the lower end of X to e to the power of its upper end |
| `(log X BASE)` | the logarithm of X to the base BASE | from the smallest to the largest of ln x / ln b, for x each end of X and b each end of BASE, or b = e when BASE is left out, when the ranges of X and BASE hold no value for which `log` evaluates to `none`, and otherwise the whole number limit |
| `(sign X)` | -1 when X is below 0, 0 when X is 0, and 1 when X is above 0 | from the sign of the lower end of X to the sign of its upper end |
| `(round X)`, `(floor X)`, `(ceil X)` | the int nearest X ({numref}`rounding`), the largest int at most X, and the smallest int at least X | the ends of X, each rounded in the same way |
| `(places X K)` | X rounded to K decimal places ({numref}`rounding`), which for K below 0 is the nearest multiple of 10 to the power -K | from the smallest to the largest of the ends of X, each rounded to each int of the range of K, and the whole number limit when the range of K holds more than 21 ints |
| `(unwrap X)`, for X of a type `(modular T lo hi)` | {numref}`modular-types` | from lo to hi |
| `(lerp A B T)` | with t the value of T clamped to the range 0 to 1: A + (B - A) × t for two numbers or two points, `(mix A B t)` ({numref}`color-functions`) for two colors, and for two lists of one length the list of `(lerp a b t)` for the items a and b at each index. U is a type that `lerp` takes | its type |
````

So `(places 2.675 2)` is 2.68, and `(places 1234 -2)` is 1200. The range of `(sign (- k 1))` is -1
to 1, and the range of `(floor (* 1.5 k))` is 0 to 4, with `(real k 1 (>= 0) (<= 3))`. `(sqrt j)` is
a `real` whose range is 1 to 3, with `(real j 4 (>= 1) (<= 9))`. `(lerp 0 10 2)` is 10.

:::{admonition} Code differs
:class: note
`(list[real] v (lerp xs ys 0.5))` compiles for two free lists `xs` and `ys` whose lengths may
differ, though the call may evaluate to `none` ({numref}`expressions-that-evaluate-to-none`). Bead
mtp-ydd4.7.110.
:::

## Angles

This rule exists to list the trigonometric functions, in radians and in degrees.

````{rule} angle-functions
```mtp-sig
(sin X:real):real

(cos X:real):real

(tan X:real):real

(sec X:real):real

(csc X:real):real

(cot X:real):real

(sind X:real|angle):real

(cosd X:real|angle):real

(tand X:real|angle):real

(secd X:real|angle):real

(cscd X:real|angle):real

(cotd X:real|angle):real

(asin X:real):real

(acos X:real):real

(atan X:real):real

(acot X:real):real

(asec X:real):real

(acsc X:real):real

(asind X:real):angle

(acosd X:real):angle

(atand X:real):angle

(acotd X:real):angle

(asecd X:real):angle

(acscd X:real):angle
```

| Call | Its value | Range |
|---|---|---|
| `(sin X)`, `(cos X)`, `(tan X)`, `(sec X)`, `(csc X)`, `(cot X)` | the sine, the cosine, the tangent, the secant, the cosecant and the cotangent of X radians | -1 to 1 for `sin` and `cos`, and its type for the others |
| `(sind X)`, `(cosd X)`, `(tand X)`, `(secd X)`, `(cscd X)`, `(cotd X)` | the same functions of X degrees | -1 to 1 for `sind` and `cosd`, and its type for the others |
| `(asin X)`, `(atan X)`, `(acsc X)` | the inverse sine, the inverse tangent and the inverse cosecant of X, in radians | from -π/2 to π/2 |
| `(acos X)`, `(acot X)`, `(asec X)` | the inverse cosine, the inverse cotangent and the inverse secant of X, in radians | from 0 to π |
| `(asind X)`, `(acosd X)`, `(atand X)`, `(acotd X)`, `(asecd X)`, `(acscd X)` | the inverse sine, cosine, tangent, cotangent, secant and cosecant of X, in degrees | its type |
````

So `(asind -0.5)` is the angle 330, since an `angle` lies from 0 up to 360 ({numref}`the-types`),
and `(sind 30)` is exactly 0.5 ({numref}`correctly-rounded-reals`).

This rule exists to list the conversions between degrees, radians and turns.

````{rule} angle-conversions
```mtp-sig
(rad X:real):real

(turn X:real):real

(deg X:real):real

(to-rad X:real|angle):real

(to-turn X:real|angle):real
```

| Call | Its value | Range |
|---|---|---|
| `(rad X)` | the number of degrees in X radians, X × 180 / π | its type |
| `(turn X)` | the number of degrees in X turns, 360 × X | its type |
| `(deg X)` | X, a number of degrees | its type |
| `(to-rad X)` | the number of radians in X degrees, X × π / 180 | its type |
| `(to-turn X)` | the number of turns in X degrees, X / 360 | its type |
````

## Points

This rule exists to define `polar` and `dist`, the built-in functions on points.

````{rule} point-functions
```mtp-sig
(polar R:real A:real|angle):point

(dist P:point Q:point):real
```

| Call | Its value | Range |
|---|---|---|
| `(polar R A)` | the point whose x is R × cos A° and whose y is R × sin A° | |
| `(dist P Q)` | the distance between P and Q | from 0 to the upper end of the number limit |
````

So `(polar 2 90)` is the point `[0 2]`, and `(polar -2 90)` is `[0 -2]`. There is no `to-polar`: a
point has the attributes `mod` and `arg` ({doc}`data-model`).

## Points on the box of a shape

This rule exists to define the built-in functions that evaluate to a point on the box of a shape, so
that one shape can be placed against another.

````{rule} box-points
```mtp-sig
(box-point S:shape GAP:real?0)

(top (like box-point)):point

(bottom (like box-point)):point

(left (like box-point)):point

(right (like box-point)):point

(top-left (like box-point)):point

(top-right (like box-point)):point

(bottom-left (like box-point)):point

(bottom-right (like box-point)):point
```

`(like box-point)` stands for the arguments S and GAP that these functions share, and `box-point` is
not a function. The top of the box of a shape ({numref}`shape-box`) is its side toward the larger y.
`(top S)`, `(bottom S)`, `(left S)` and `(right S)` evaluate to the middle of the side of the box of
S that is in the name of the function, and `(top-left S)`, `(top-right S)`, `(bottom-left S)` and
`(bottom-right S)` to the corner of that box that is in the name of the function. Each result is
then moved out from the box by GAP, past each side in the name of the function. Each result is a
`point` in the frame of the expression that holds the call ({numref}`evaluation-is-pure`).
````

So `(top-right p 0.05)` is 0.05 to the right of the box of `p` and 0.05 above it.

## Lists

This rule exists to define `range`, which makes a list of numbers from its ends.

````{rule} range-function
```mtp-sig
(range LO:N HI:N
  (gap:N 1)):list[N]

(range LO:N HI:N
  (num:int)):list[N]
```

`(range LO HI (gap G))` is the list of the numbers LO, LO + G, LO + 2 × G and so on that are below
HI when G is above 0, and above HI when G is below 0. `(range LO HI (num K))` is the list of K
numbers evenly apart from LO to HI, both included, and the list of LO alone when K is 1. N is `int`
or `real`. A call of `range` whose arguments are all known in the prove step has the type
`list[int]` exactly when its items are all whole and either LO, HI and G are ints, or LO and HI are
ints and the call has `num`. Every other call of `range` has the type `list[int]` when LO, HI and G
are ints and the call has no `num`, and `list[real]` otherwise. The range of the items is from the
smaller of the lower ends of LO and HI to the larger of their upper ends.
````

So `(range 0 5)` is `{0 1 2 3 4}`, `(range 5 0 (gap -2))` is `{5 3 1}`, and `(range 0 1 (num 5))`
is `{0 0.25 0.5 0.75 1}`.

This rule exists to define the built-in functions that call a function on each item of a list.

````{rule} list-functions
```mtp-sig
(map XS:list[T] F:func[T U]):list[U]

(where XS:list[T] F:func[T bool]):list[T]

(first XS:list[T] F:func[T bool]):T|none

(sorted XS:list[T] F:func[T real]):list[T]

(reduce XS:list[T] START:A F:func[A T A]):A

(count XS:list[T] F:func[T bool]):int

(any XS:list[bool]):bool

(any XS:list[T] F:func[T bool]):bool

(all XS:list[bool]):bool

(all XS:list[T] F:func[T bool]):bool
```

| Call | Its value | Range |
|---|---|---|
| `(map XS F)` | the list of `(F x)` for each item x of XS, in order. Its items have the type U with `none` added when T includes `none` and the parameter of F does not | the range of the body of F |
| `(where XS F)` | the items x of XS for which `(F x)` is true, in order | |
| `(first XS F)` | the first item x of XS for which `(F x)` is true, and `none` when there is none | the range of the items of XS |
| `(sorted XS F)` | the items x of XS in the order of `(F x)`, smallest first, and items with equal values of `(F x)` in their order in XS | |
| `(reduce XS START F)` | `(F … (F (F START x₀) x₁) … xₙ₋₁)`, for the items x₀ to xₙ₋₁ of XS, and START when XS is empty | its type |
| `(count XS F)` | the number of items x of XS for which `(F x)` is true | from 0 to the known length of XS when XS has one, and otherwise from 0 to the upper end of the number limit |
| `(any XS F)` | `true` exactly when `(F x)` is true for at least one item x of XS, and with F left out, exactly when at least one item is `true` | |
| `(all XS F)` | `true` exactly when `(F x)` is true for every item x of XS, and with F left out, exactly when every item is `true` | |
````

So `(map {1 2 3} (fn k (* 2 k)))` is `{2 4 6}`, a list whose items have the range 2 to 6, and
`(first {1 4 9} (fn ((int k)) (> k 3)))` is 4.

This rule exists to define the built-in functions that make a list from other lists.

````{rule} list-building
```mtp-sig
(reversed XS:list[T]):list[T]

(somes XS:list[T|none]):list[T]

(joined XS:list[T]+):list[T]

(flattened XS:list[list[T]]):list[T]

(slice XS:list[T] FROM:int TO:int):list[T]

(distinct XS:list[T]):list[T]

(distinct XS:list[T] (key:func[T U])):list[T]

(repeated X:T N:(int (>= 0))):list[T]
```

| Call | Its value | Range |
|---|---|---|
| `(reversed XS)` | the items of XS in the opposite order | |
| `(somes XS)` | the items of XS that are not `none`, in order | |
| `(joined XS…)` | the items of each list, the lists in order | |
| `(flattened XS)` | the items of each list that is an item of XS, in order | |
| `(slice XS FROM TO)` | the items of XS from the index FROM up to TO, TO left out, where a negative index counts back from the end as in `xs[i]`, and an index past an end is taken as that end | |
| `(distinct XS)` | the items of XS, each item that equals an item before it left out, in order | |
| `(distinct XS (key F))` | the items of XS, each item x for which `(F x)` equals `(F y)` for an item y before it left out, in order | |
| `(repeated X N)` | the list of N items, each X | |
````

So `(joined {1 2} {3})` is `{1 2 3}`, `(slice {5 6 7 8} 1 3)` is `{6 7}`, `(slice xs -2 xs.length)`
is the last two items of `xs`, `(distinct {1 2 1 3})` is `{1 2 3}`, and
`(distinct ps (key (fn p p.x)))` is the list of the first point of `ps` at each x.

This rule exists to define the built-in functions that read the items of a list without calling a
function on them.

````{rule} list-reading
```mtp-sig
(sum XS:list[N]):N

(has? XS:list[T] X:T):bool

(index XS:list[T] X:T):int|none
```

| Call | Its value | Range |
|---|---|---|
| `(sum XS)` | the sum of the items, and 0 when XS is empty | its type |
| `(has? XS X)` | `true` exactly when an item of XS equals X ({numref}`equality-by-content`) | |
| `(index XS X)` | the index of the first item of XS that equals X, and `none` when there is none | from 0 to the known length of XS minus 1 when XS has one, and otherwise from 0 to the upper end of the number limit |
````

So `(has? {1 2 3} 2)` is `true`, and `(index {5 6 7} 7)` is 2.

This rule exists to define `min` and `max`, which evaluate to the smallest and the largest of
several numbers, or to the item of a list with the smallest or the largest key.

````{rule} min-and-max
```mtp-sig
(min ITEMS:N|list[N]+):N|none

(max ITEMS:N|list[N]+):N|none

(min XS:list[T] (key:func[T real])):T|none

(max XS:list[T] (key:func[T real])):T|none
```

| Call | Its value | Range |
|---|---|---|
| `(min ITEMS…)`, `(max ITEMS…)` | the smallest and the largest of the items, each list among the items counting as its own items, and `none` when there are no items. N is `int`, `ratio` or `real` | from the smallest lower end to the smallest upper end of the items for `min`, and from the largest lower end to the largest upper end for `max` |
| `(min XS (key F))`, `(max XS (key F))` | the first item x of XS with the smallest or the largest `(F x)`, and `none` when XS is empty | the range of the items of XS |
````

So `(max g.r)` is the largest radius of the members of a group `g`, and
`(min ps (key (fn p (dist p q))))` is the point of `ps` nearest to `q`. `(min 1+2i 3)` is a compile
error, since complex numbers have no order.

:::{admonition} Code differs
:class: note
The compiler accepts `(min 1+2i 3)`, with the type `complex`. Bead mtp-ydd4.7.129.
:::

This rule exists so that the {term}`prover` can work out the ranges of the parameters of a function
that is passed to a built-in function.

```{rule} list-function-parameter-ranges
The built-in functions `map`, `where`, `first`, `sorted`, `reduce`, `count`, `any` and `all` take a
list XS and a function F, and `distinct`, `min` and `max` take a list XS and a function F in their
`key`. The parameter of F that is passed each item of XS has the range of the items of XS: from the
smallest to the largest item when XS is known in the prove step, and otherwise the range of the item
type of XS ({numref}`range-rules`). The first parameter of the F of a `reduce` has the range of the
type A, since it is passed START and then each result of F.
```

This rule exists because the runtime cannot order the items of a list by a key that is `none`.

```{rule} keys-without-none
A function in the `key` of `distinct`, `min` or `max` is a compile error when its result type
includes `none`.
```

So `(min ps (key (fn ((real p)) (/ 1 p))))` is a compile error, and
`(min ps (key (fn ((real p)) (or? (/ 1 p) 0))))` compiles.

:::{admonition} Code differs
:class: note
The compiler cites {numref}`list-function-parameter-ranges` in this error, and
{numref}`operators` in the errors of {numref}`list-arithmetic` (mathterpiece/middle/prove.py). Bead
mtp-ydd4.7.129.
:::

This rule exists to state which calls of built-in functions evaluate to lists of a known length.

```{rule} builtin-known-lengths
A call `(map XS F)`, `(sorted XS F)` or `(reversed XS)` has the known length of XS when XS has one,
and a call of `range` whose arguments are all known in the prove step has the number of its items as
its known length. A call of `+`, `-` or `*` on lists has the known length of those lists when they
have one. A call of `joined` has the sum of the known lengths of its lists when each has one, a call
`(repeated X N)` whose N is known in the prove step has the known length N, and a call `(slice XS
FROM TO)` whose XS has a known length and whose FROM and TO are known in the prove step has the
number of its items as its known length. No other call of a built-in function has a known length.
```

So `(map {1 2 3} (fn k (* 2 k)))` has the known length 3.

## Strings

This rule exists to define the two built-in functions into which every
{term}`interpolated string` is rewritten, so that the {term}`compiler` and the {term}`runtime` write
the same text for each value.

````{rule} string-functions
```mtp-sig
(concat PARTS:string*):string

(fmt X:complex|bool|string|point|list[T]):string

(fmt X:complex|string FORMAT:string):string
```

| Call | Its value |
|---|---|
| `(concat PARTS…)` | the strings of PARTS, joined in order, and `''` when there are none |
| `(fmt X)` | the text of X: an int in decimal digits, a ratio with numerator N and denominator D in lowest terms as `N/D`, a real as the shortest decimal that converts back to it, in the form of Python's `repr` of a float, a complex with real part A and imaginary part B as `A+Bi`, or as `A-Ci` when B is -C below 0, a bool as `true` or `false`, a string as itself, a point with coordinates x and y as `[x y]`, and a list as `{…}` with its items written in the same way. The parts of a complex and the coordinates of a point are each written as a real. T is one of the types of X |
| `(fmt X FORMAT)` | X formatted by the {term}`format spec` FORMAT as Python 3.12 formats it, except that a number is rounded by {numref}`rounding` |
````

So `f'x = {x:.2f}!'`, which is `(concat 'x = ' (fmt x '.2f') '!')` ({numref}`parser-sugar`), is
`'x = 0.33!'` when `x` is 1/3, and `f'{p}'` is `'[1.0 2.5]'` for the point `[1 2.5]`.

## Eases

This rule exists to define `steps`, which evaluates to an ease.

````{rule} steps-ease
```mtp-sig
(steps N:(int (>= 1))
  (at:unit 1)):ease
```

`(steps N (at P))` evaluates to the `ease` ({numref}`the-types`) whose value at a time t is the
number of the N times P / N, (1 + P) / N, and so on up to (N - 1 + P) / N, that are at t or before
it, divided by N. A call of `steps` whose N or P is not known when compiling is a compile error.
````

So `(steps 1 (at 0.5))` is 0 before the time 0.5 and 1 from 0.5 on.

:::{admonition} Code differs
:class: note
A call of `steps` that is not the ease of a movement compiles with an N that is not known when
compiling, or that is not an int: `(real w ((steps n) 0.5))` with `(real n 2)`. Bead
mtp-ydd4.7.110.
:::

## Constants

This rule exists to list the built-in constants.

```{rule} constants
| Constant | Its value | Type |
|---|---|---|
| `pi` | π, the ratio of the circumference of a circle to its diameter | `real` |
| `tau` | 2π | `real` |
| `euler` | e, the base of the natural logarithm | `real` |

The value of each constant is the binary64 number nearest to the number in its row.
```


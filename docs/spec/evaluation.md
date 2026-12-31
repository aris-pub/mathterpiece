(evaluation)=
# Evaluation

This page defines how an {term}`expression` is computed: the order in which its parts are
{term}`evaluated <evaluation>`, the {term}`forms <form>` of which only some parts are evaluated, the
arguments for which an expression evaluates to `none`, how `none` propagates, the numbers and their
limits, random values, equality, and how deep a chain of {term}`calls <call>` can go.

The {term}`compiler` computes each expression that is known when compiling
({numref}`known-when-compiling`) in the fold step ({numref}`compile-steps`). This is
{term}`folding`. The {term}`runtime` computes every other expression while drawing, and computes it
again each time a value that it reads changes ({doc}`reactivity`). Every rule on this page applies
when folding and while drawing, unless the rule is stated for one of them.

## Reads and writes of points

This rule exists to fix the coordinates in which a read of a point evaluates.

```{rule} point-reads
The frames of a container are the frame of the scene, the frame of each group and of each shape
declared with a motif that holds the container, and, for an attribute of a shape, the frame of that
shape ({numref}`frames`). The frames of an expression are the frame of the scene, the frame of each
group and of each shape declared with a motif that holds the expression, and, for an expression in
an argument of a shape, the frame of that shape. An expression in the `shift`, `shift-x`, `shift-y`,
`rotate`, `scale-x` or `scale-y` of a shape does not count the frame of that shape. For what the body of a
motif holds, the `x` and the `y` of the shape declared with the motif count as one more shift, inside its
frame, and the parameters of the motif are in the coordinates of its body. An expression in the body of a
function has the frames of the expression that calls the function. A read of a container that holds a point, a list
of points or a coordinate of a point evaluates to the value that it holds, with each frame of the
container that is not a frame of the expression applied, from the nearest out, and then each frame
of the expression that is not a frame of the container undone, from the outermost in. No other read
is converted, and a `shift`, a `shift-x` and a `shift-y` are no coordinates of a point.
```

So with `(group g (shift-x 5) (circle p (x 1)))`, `p.x` is 6 when read at the top level and 1 when
read in the body of `g`. With `(circle o (x 1))` in the scene, `o.x` is -4 when read in the body of
`g`, so `(circle q (pos o.pos))` in `g` is drawn where `o` is, and so is `(circle q (shift-x 3) (pos
o.pos))`. The radius `p.r` is the same everywhere.

This rule exists so that a value that is written to a position is the value that is read back.

```{rule} point-writes
A {term}`writer` writes to a container that holds a point, a list of points or a coordinate of a point
in the coordinates in which an expression of the writer reads it ({numref}`point-reads`). The runtime
stores the value for which that read evaluates to the value written: it undoes the frames of the
container that are not frames of the writer, from the outermost in. The `to` of a movement, the points
of its `path`, the ends of a control and the limit of a guard are in the same coordinates. These also
hold:

- A write to one coordinate leaves the other one, read by the writer, as it was. With a `rotate`
  among the frames, the runtime changes both of the numbers that the shape holds.
- The frames are those at the moment when the movement starts, or when the control writes. For a
  state of a play or a stepper ({numref}`step-states`), they are those at the moment when the movement
  that gives the value starts.
- The place that a row or a column gives to a member is not undone.
- A write to a container in a group with `(fixed-size true)` is not converted: it is in the pixels of
  the group ({numref}`fixed-size-positions`).
- A write through a frame whose `scale-x` or `scale-y` is 0 changes nothing.

No other write is converted, and neither is a write to `shift`, `shift-x`, `shift-y`, `rotate`, `scale-x` or
`scale-y`.
```

So with `(group g (shift [5 0]) (circle c))` and `(circle d (x 1))`, both in the scene, a button with
`(jump c.pos d.pos)` puts `c` where `d` is: `c` holds the x -4, and `c.x`, read in a view, is 1. A
slider on `c.x` from 0 to 5 moves `c` between the x 0 and the x 5 of the scene, and its thumb stands
at 1.

## Evaluation changes nothing

This rule exists so that the compiler and the runtime may compute an expression at any time and get
the same value.

```{rule} evaluation-is-pure
An expression evaluates to a {term}`value`, and evaluating it has no
{term}`side effects <side effect>`. The value depends only on what the expression reads:
{term}`containers <container>`, {term}`bindings <binding>`, and, for a read of a point, the frames
of the container and of the expression ({numref}`point-reads`).
```

A {term}`seed` is a variable, so a random value depends only on containers too
({numref}`seed-variable`), and on the parameters of the functions in which its call is written
({numref}`random-in-function`).

## What a name means

This rule exists so that the place where a name is written determines whether it declares, evaluates
to a value or names a container.

```{rule} what-a-name-means
A {term}`name` has one of three meanings, by where it is written.

- A name written as the name of a {term}`declaration` names what the declaration creates
  ({numref}`declarations-and-bindings`).
- A name written as the target of a {term}`writer` or of a {term}`movement`, or as the left side A
  of a {term}`guard` `(OP A B)` ({numref}`writer-guards`), means the container, not the value that
  it holds ({numref}`writable-targets`).
- A name written in any other expression evaluates to what it refers to ({numref}`name-lookup`):
  the value that a {term}`variable` holds, the value that a {term}`binding` names, or an
  {term}`object`. A name never evaluates to a name.
```

So `a` in `(r a)` evaluates to 1, `c` in `c.r` evaluates to the circle, and `a` in
`(slider s a (from 0) (to 2))` means the container `a`, with `(real a 1)` and `(circle c (r a))`.
`k` in `(real k 1)` is the name of a declaration, and declares the variable `k`. The guard
`(<= t-3 1)` compares the container `t-3`, with `(int n 4 (>= 0) (<= 5))` and
`(foreach i n (real @'t-{i}' 0))`, so the guard is accepted even though `t-3` is `none` while `n`
is below 4.

## Evaluation order

This rule exists so that a part that is not evaluated, such as the branch of an `if` that is not
taken, never results in an error or in `none`.

```{rule} forms-evaluate-some-parts
Only some of the parts of these {term}`special forms <special form>` are evaluated:

| Form | The parts that are evaluated |
|---|---|
| `(if c a b)` | `c`, then `a` when `c` is true, or `b` when it is false |
| `(or? x d)` | `x`, then `d` only when `x` is `none` |
| `(let ((n1 v1) (n2 v2) …) body)` | the expression of each binding that the {term}`body` or a later expression reads, once, in order, then the body. An expression that is read is evaluated before the body, even when the branch of the body that reads it is not taken |
| `(fn params body)` | nothing, until the function is called |
```

So `walk` is called in `(let ((s (walk k))) (if c s 0))` whether `c` is true or not, and is not
called in `(let ((s (walk k))) 0)`. The `X` of `(type-of X)` is not evaluated either
({numref}`form-types`).

`cond`, `and`, `or` and `when` are {term}`syntactic sugar` for `if` forms
({numref}`sugar-rewrites`). So the tests of a `cond` are evaluated in order, up to the first that is
true, and then only the value of that branch. The parts of an `and` are evaluated up to the first
that is false, and those of an `or` up to the first that is true.

A {term}`built-in` function that takes a {term}`list` and a function, such as `map`, `where` or
`reduce` ({numref}`list-functions`), calls the function on the items of the list in order. `any` and
`all` with a function may stop once the result is known: the value is the same
({numref}`evaluation-is-pure`).

This rule exists to fix the order of evaluation, so that every compiler and runtime compute a call
the same way.

```{rule} arguments-before-call
A {term}`call` evaluates every argument, then computes its result from their values.
```

The order in which the arguments of one call are evaluated does not change the value
({numref}`evaluation-is-pure`), since every argument is evaluated.

### Which parts the prove step checks

This rule exists so that a branch that can never run does not stop a source from compiling.

```{rule} known-condition-takes-one-branch
The prove step checks only the branch taken of an `if` whose test is known in the prove step
({numref}`check-bodies-once`), and the fold step folds only that branch. The prove step checks every
other part of every form, whether or not the part is evaluated
({numref}`forms-evaluate-some-parts`).
```

So the prove step checks both branches of an `if` that is inside the body of a `foreach` or a
{term}`motif` and whose test reads the binding of the `foreach` or a parameter of the motif, since
the body is checked once for all their values. Each branch is checked for the values for which it
runs ({numref}`if-narrowing`). The same holds for the tests of a `cond` and the parts of an `and` or
an `or` ({numref}`sugar-rewrites`). Every part of an `or?`, a `let` and a `type-of` is checked, even
a part that is not evaluated:

```mtp
(real x const@0)
(real a (if (= x 0) 0 (/ 1 x)))              ; compiles, and a is 0
(real b (cond ((= x 0) 0) (else (/ 1 x))))   ; compiles, and b is 0
(bool c (and (> x 0) (> (/ 1 x) 2)))         ; compiles, and c is false
(real d (let ((u (/ 1 x))) 0))               ; a compile error at (/ 1 x), which nothing reads
(real e (if (= x 0) 0 'not a number'))       ; compiles: the string is never checked
```

A folded call is computed by evaluating its body, not by checking it again, so a folded call of a
function that calls itself ends at its base case.

## How none propagates

This rule exists so that the runtime never stops because a value is `none`.

```{rule} none-propagates
A {term}`call` with an argument that is `none` is `none`, and the body of a function is not
evaluated in such a call. A {term}`point` with a coordinate that is `none` is `none` too. An `if` is
`none` only when the branch taken is `none`. A `(list-of …)` with an item that is `none` is a list
that holds `none` as that item. The first sentence does not apply to these forms:

- `(or? X D)`, which is X when X is not `none`, and D otherwise
- `(none? X)`, which is true when X is `none` and false otherwise, and `(some? X)`, which is false
  when X is `none` and true otherwise
- `(= A B)` and `(!= A B)`, which are never `none`
- a call that passes `none` to a parameter whose type includes `none`, which evaluates the body of
  the function with `none` for that parameter. A built-in function has no body, so a call of one, such as
  `(has? xs none)`, is `none`
```

So with `(func f ((real x)) (/ 1 x))`, `(+ (f 0) 1)` and `[1 (f 0)]` are `none`, and `(or? (f 0) 5)`
is 5. `{1 (f 0)}` is a list of two items, and its item 1 is `none`. `(map {1 0} f)` is `{1 none}`,
and `(reversed {1 (f 0)})` is `{none 1}`. `(h (f 0))` is `none`, with `(func h ((real x)) 5)`, and
`(g (f 0))` is 5, with `(func g ((real|none x)) (or? x 5))`. An {term}`interpolated string` is a
call of `concat` whose arguments are strings and calls of `fmt` ({numref}`parser-sugar`), so
`f'y = {(f 0)}'` is `none`.

So with `(bool|none c none)`, `(if c 1 2)` is a compile error, and `(if (or? c false) 1 2)`
compiles.

This rule exists because the runtime cannot combine or order the items of a list when one of them is
`none`.

```{rule} no-none-in-combined-lists
The list passed to `sum`, `count`, `min`, `max`, `any`, `all` or `reduce` is a compile error when
the type of its items includes `none`. `(sorted XS F)` is a compile error when the type of the items
of XS includes `none` and the type of the parameter of F does not, since `(F x)` is then `none` for
an item x that is `none` ({numref}`none-propagates`).
```

So `(sum {1 (f 0)})` is a compile error, and `(sum (somes {1 (f 0)}))` is 1. With `xs` of type
`list[real|none]`, `(sorted xs (fn ((real x)) x))` is a compile error, and `(sorted (somes xs) (fn
((real x)) x))` compiles.

## Expressions that result in none

This rule exists to list the arguments for which a built-in function, an index or a
{term}`condition` evaluates to `none`, so that the compiler and the runtime agree on them.

```{rule} expressions-that-evaluate-to-none
Each expression in the table below evaluates to `none` for the arguments that the table lists. It
also evaluates to `none` for an argument that is `none` ({numref}`none-propagates`), and for no
other arguments.

| Expression | Evaluates to `none` for |
|---|---|
| `/` | a divisor of 0 |
| `mod` | a divisor of 0 |
| `^` | 0 to a negative power, and a negative base to a power that is not an {term}`int` |
| `sqrt` | an argument below 0 |
| `log` | an argument of 0 or below, and a base of 0 or below or of 1 |
| `min`, `max` | no items at all |
| `tand`, `secd` | 90 + 180k degrees, for every int k |
| `cscd`, `cotd` | 180k degrees, for every int k |
| `csc`, `cot` | 0 |
| `asin`, `acos`, `asind`, `acosd` | an argument below -1 or above 1 |
| `asec`, `acsc`, `asecd`, `acscd` | an argument strictly between -1 and 1 |
| `.arg`, the argument of a point or a complex number | the point `[0 0]` and the complex number 0 |
| `(rand LO HI)`, `(rand-int LO HI)` | an LO above HI, whatever the seed |
| `(choice XS)` | an XS with no items |
| `(first XS F)` | an XS in which no item x makes `(F x)` true |
| `(index XS X)` | an XS in which no item equals X |
| `lerp` | two lists of different lengths |
| `range` | a `gap` of 0, a `num` below 0, and more than 1,000,000 items |
| `xs[i]` | an index outside -n to n - 1, on a list of n items |
| `g[k]` | a member that the group does not have |
| a bound {term}`container` with a {term}`condition` | a value that breaks the condition ({doc}`types`) |
```

So `tan` and `sec` evaluate to `none` for no argument, since no {term}`real` is exactly π/2. The
table lists functions, indexes and conditions only. These reads evaluate to `none` by other rules: a
read of a shape or of a term that does not exist ({numref}`exists-when`, {numref}`term-exists`), a
read of a copy of a `foreach` past the length of its list ({numref}`foreach-bounded-length`), an
item of a spread for a member that lacks the attribute ({numref}`spreads`), and a `(color-of S)`
whose text names no color ({numref}`color-literals`).

This rule exists so that the compiler reports an expression that can never have a value, instead of
the runtime drawing nothing in its place.

```{rule} none-for-known-arguments
An expression of the table of {numref}`expressions-that-evaluate-to-none` is a compile error when
its arguments are known when compiling and are arguments for which the table lists `none`. A call
`(rand LO HI)`, `(rand-int LO HI)` or `(choice XS)` is a compile error when its LO and HI, or its
XS, are known when compiling and the table lists `none` for them, whatever its seed.
```

So `(sqrt -1)`, `(/ 1 0)`, `(or? (sqrt -1) 0)`, `(rand-int 10 3)` and `(choice {})` are compile
errors. `(sqrt (f 0))` is `none` and compiles, with `(func f ((real x)) (/ 1 x))`, since the table
lists no argument that is `none` ({numref}`none-propagates`). `(/ 1 i)`
in `(scene s (foreach i 3 (circle_ (r (/ 1 i)))))` results in `none` when `i` is 0, so its type
includes `none`, and the type of `r` does not include `none`: this is a compile error at `(/ 1 i)`
in the body. The scene compiles with `(r (or? (/ 1 i) 1))`, and the copy for `i` = 0 has a radius of
1.

A call whose arguments are all known when compiling is folded: the fold step computes the body with
those arguments, and an expression in the body that results in `none` for those arguments results in
`none` there too ({numref}`expressions-that-evaluate-to-none`). So an `or?` in the body may replace
the `none` with a default. `(f -1)` is 1 with
`(func[real] f ((real t)) (let ((b (or? (sqrt t) 0))) (if (> t 0) b 1)))`. The result type of
`(func f ((real x)) (/ 1 x))` includes `none`, and `(f 0)` is `none`.
`(func[real] f ((real x)) (/ 1 x))` is a compile error at `(/ 1 x)`
({numref}`check-bodies-once`), since its body results in `none` when `x` is 0 and its declared
result type does not include `none`.

```{mtp-example}
; sec θ has no value at 90°, and there the readout holds its default text
(real theta 60 (>= 0) (<= 180))
(slider turn theta (from 0) (to 180) (label 'θ'))
(readout r (or? f'sec θ = {(secd theta):.3f}' 'sec θ has no value at 90°'))
```

## Numbers

This rule exists so that the compiler and the runtime hold every number the same way.

```{rule} number-types
A value of each of the four types of number ({numref}`the-types`) is held as the table states:

| Type | Held as |
|---|---|
| `int` | an exact whole number |
| `ratio` | an exact fraction |
| `real` | an IEEE 754 binary64 number that is finite: not an infinity and not NaN |
| `complex` | two binary64 numbers | A value that goes into a container, a parameter or a function result of type `real` is held as a real.
No number is -0.0: a result that would be -0.0 is 0.0.
```

```{mtp-example}
; for n = 1 the sum is exactly 3/10, when folded and while drawing
(int n 1 (>= 0) (<= 10))
(slider pick n (from 0) (to 10) (label 'n'))
(readout r f'n/10 + 1/5 = 3/10 is {(= (+ (/ n 10) 1/5) 3/10)}')
```

This rule exists to define arithmetic on points, which the runtime uses for positions.

```{rule} point-arithmetic
`+` and `-` of points compute the x coordinate of the result from the x coordinates of their
arguments, and the y coordinate from the y coordinates. `(* r p)` and `(* p r)` multiply both
coordinates of a point p by a real r, and `(/ p r)` divides both by r.
```

So `(+ [1 2] [3 4])` is `[4 6]`, and `(- p)` is the point whose coordinates are minus those of p.
The points form a vector space over the reals, whose zero is `[0 0]`.

This rule exists so that the compiler can assign a type to every arithmetic result before it is
computed.

```{rule} number-result-types
The arithmetic functions are the built-in functions `+`, `-`, `*`, `/`, `^`, `mod` and `abs`. An
arithmetic function of numbers evaluates to a result of the broadest type of its arguments, in the
order `int`, `ratio`, `real`, `complex`, except that:

- `/` evaluates to a {term}`ratio` for two ints
- `^` evaluates to an int for an int to an int power whose {term}`range` holds no negative int, a
  ratio for an int to any other int power, a {term}`complex` when an argument is a complex, and a
  real otherwise
- `abs` evaluates to a real for a complex
```

So `(+ 1 1/2)` is a ratio, `(+ 1/2 0.5)` is a real, and `(/ 1 2)` is the ratio 1/2.

This rule exists so that every compiler and runtime convert an int or a ratio to the same real.

```{rule} exact-numbers-to-reals
An int or a ratio in a call of an arithmetic function ({numref}`number-result-types`) is first
converted to the nearest real when another argument of the call is a real or a complex, ties going
to the real whose last bit is 0.
```

So `(+ 9007199254740993 0.0)` is 9007199254740992.0, since the int is halfway between two reals.

### Rounding

This rule exists so that every compiler and runtime round a number to the same result.

```{rule} rounding
`(round X)` rounds X to the nearest int, `(places X K)` rounds X to the nearest number with K
decimal places, and a {term}`format spec` of an {term}`interpolated string` rounds a number to the
nearest number with the digits that the format spec names. A number exactly halfway between the two
nearest such values is rounded to the one farther from 0. A real is rounded by the decimal with the
fewest digits that converts back to the same real, and not by its exact binary value.
```

So `(round 2.5)` is 3, `(round -2.5)` is -3, and `(places 2.675 2)` is 2.68, although the binary64
number nearest to 2.675 is below 2.675.

This rule exists so that a color holds the same channels in mtp as in CSS.

```{rule} color-channel-values
Each channel `r`, `g`, `b` and `a` of a color is a real from 0 to 1, as CSS keeps the channels of a
color as numbers. A built-in function on colors clamps each channel of its result to that range, and
rounds no channel.
```

So `(rgb 0.5 0 0).r` is 0.5, `(= (rgb 0.5 0 0) (rgb 0.501 0 0))` is false, and each of the channels
`r`, `g` and `b` of `(mix #'000000' #'050505' 0.5)` is 2.5 / 255. The hex digits `80` of `#'800000'`
stand for the channel 128 / 255.

### Colormaps

This rule exists to fix the arguments of a colormap and the position of each of its colors.

````{rule} colormaps
A colormap has this signature:

```mtp-sig
(colormap NAME COLORS:list[color]
  (positions:list[real]|none none)
  (doc:string ''))
```

`(colormap NAME COLORS)` declares the function `NAME`, of type `colormap` ({numref}`the-types`).
Each color of `COLORS` has a position: the item of `positions` at the index of the color. The colors
of a colormap whose `positions` is `none` are evenly apart from 0 to 1, and a single color is at 0.
A
`positions` that is not known when compiling, whose length is not the length of `COLORS`, or that
has an item below the item before it, is a compile error. A `COLORS` that has no {term}`known
length <known length>` of at least 1 is a compile error.
````

This rule exists to fix the color that a call of a colormap evaluates to.

```{rule} colormap-colors
`(NAME X)`, for a colormap `NAME` ({numref}`colormaps`) and a real X, is the first color of the
colormap for an X at or below the first position, and otherwise the last color for an X at or above
the last position. `(NAME X)` for any other X is `(mix C D T)`, with P the last position at or below
X, C the last color at P, D the color after C, Q the position of D, and T the fraction
(X - P) / (Q - P).
```

So with `(colormap heat {#'blue' #'white' #'red'})`, `(heat 0.25)` is the color halfway between
blue and white, and with `(positions {-1 0 1})`, `(heat 0)` is white. Two neighboring colors at one
position make an edge: the color of `(colormap land {#'navy' #'skyblue' #'tan'} (positions {-1 0
0}))` goes from navy to sky blue below 0 and is tan from 0 up. An edge at the first position does
not show at that position: with `(positions {0 0 1})`, `(heat 0)` is blue, and `(heat 0.5)` is
halfway between white and red.

## Randomness

This rule exists so that the runtime can compute every random value again from the value of a seed.

```{rule} seed-variable
A random value is the value of a call of `rand`, `rand-int`, `choice` or `shuffled`, by any name
that an import makes usable for them ({numref}`rand-module`). A seed is a free variable of the
{term}`built-in type` `rand-seed`. Each random value is computed from the value of one seed: the
seed S of the call's named argument `(seed S)`, or the {term}`default seed` of the file that holds
the call when the call has no `(seed …)`. An S that is not a seed is a compile error.
```

So a const variable of type `rand-seed` is not a seed, and neither is a parameter of a function.

This rule exists so that a call with no `(seed …)` still has exactly one seed.

```{rule} default-seed
The default seed of a file is the seed to which the names of its {term}`file scope` refer
({numref}`scopes`), when they refer to exactly one seed. It is the seed `seed` of the file rand
({numref}`rand-module`) when they refer to no variable of type `rand-seed` and the source imports
the file rand, directly or not. The file has no default seed in every other case. A call of `rand`,
`rand-int`, `choice` or `shuffled` with no `(seed …)`, or a `(dice-roll)` with no argument, in a
file that has no default seed is a compile error.
```

For example, the names of a file that holds `(import rand rand-int)` and `(rand-seed dots 7)` refer
to one seed, `dots`, since the import makes only the name `rand-int` usable, and no name for the
seed of the file rand. A file that holds `(import rand)` may use the name `rand.seed`, so with
`(rand-seed dots 7)` its names refer to two seeds. A seed that is declared after a call is still the
default seed, and the call is then a compile error by {numref}`declare-before-use`.

This rule exists so that two calls that use the same seed evaluate to different random values,
except by chance.

```{rule} random-site
Each call of `rand`, `rand-int`, `choice` or `shuffled` ({numref}`seed-variable`) has a
{term}`site`, a whole number. The sites are counted from 0, in the order of
{numref}`declare-before-use`, with the source read with these changes too:

- Each `(import …)` is read as the declarations of the imported file, in their order in that file.
- Each declaration `(M …)` of an `M`, for a motif `M`, and each `(A …)` for an animation `A`, is
  read as itself, followed by the body of `M` or of `A`. The body of a `motif` or an `animation`
  declaration is read only in this way.
- An argument in the `(defaults …)` of a group is read once for each member that takes it, all of them
  where the `(defaults …)` is written.
- The body of a `func` or a `fn` is read once, where the function is written, however many calls of the
  function there are.
```

So a call in a branch that is not taken has a site too. A call that is written in the arguments of
another call starts after it, and so has a greater site. The calls in each copy of a `foreach` and
in each shape declared with a motif have sites of their own, and so does each copy of a call that a
{term}`rewrite` makes. The sites in

```mtp
(import rand rand)
(motif dot ((real k 0)) (circle c (r (rand 1 2))))
(scene s
  (circle c (r (rand 1 2)) (x (rand (rand 0 1) 5)))
  (foreach i 2 (circle_ (r (rand 0 1))))
  (dot d (k (rand 0 1))))
```

are 0 for the `r` of `c`, 1 and 2 for the outer and the inner call in its `x`, 3 and 4 for the
copies of the `foreach`, 5 for the `k` of `d`, and 6 for the `rand` in the body of `dot`. With
`(animation go () (move z (to (rand 0 1))))`, the `rand` of each of two buttons that hold `(go)` has
a site of its own.

This rule exists so that every runtime computes the same random value from the same seed and site.

```{rule} random-hash
The hash h(x₁, …, xₙ) of whole numbers x₁ to xₙ is a whole number from 0 to 2³² - 1, computed by
the steps below. Each product is taken modulo 2³², each xor and each shift acts on 32-bit numbers,
`>>` is the right shift that fills with zeros, and x mod 2³² is the whole number from 0 to 2³² - 1
that differs from x by a multiple of 2³².

    h = 0x811c9dc5
    for each x, in order:
        h = (h xor (x mod 2³²)) × 0x01000193
        h = h xor (h >> 15)
        h = h × 0x2c1b3c6d
        h = h xor (h >> 12)
        h = h × 0x297a2d39
        h = h xor (h >> 15)
```

This rule exists so that every runtime turns the same hash into the same random value.

```{rule} random-values
The number u(s, p, k) is h(s, p, k) / 2³² ({numref}`random-hash`), from 0 up to 1, never 1, for a
seed value s, a site p and a whole number k. A call that does not evaluate to `none` by
{numref}`expressions-that-evaluate-to-none` has the value below, with s the value of the seed that
the call uses, or of S for `next-seed`, p the site of the call, lo and hi the values of LO and HI,
xs the value of XS, and n the length of xs:

- `(rand)` is u(s, p, 0), and `(rand LO HI)` is lo + u(s, p, 0) × (hi - lo).
- `(rand-int LO HI)` is lo + ⌊u(s, p, 0) × (hi - lo + 1)⌋.
- `(choice XS)` is the item of xs at index ⌊u(s, p, 0) × n⌋.
- `(shuffled XS)` is the list that results from xs when the items at indices i and
  ⌊u(s, p, i) × (i + 1)⌋ are swapped, for each i from n - 1 down to 1, in that order.
- `(next-seed S)` is h(s, 0x9e3779b9).
```

So two seed values that are equal modulo 2³², such as 0, 2³² and -2³², result in the same random
values, since h depends only on each x mod 2³².

This rule exists because a random call in the body of a function has one site, and the calls of the
function with different arguments still need different random values.

```{rule} random-in-function
A call of `rand`, `rand-int`, `choice` or `shuffled` reads each parameter of each `func` and each `fn`
in whose body it is written, whether or not its arguments name the parameter. When there is such a
parameter, the value of the call is that of {numref}`random-values` with h(p, w₁, …, wₘ)
({numref}`random-hash`) in place of the site p. Here w₁ to wₘ are the numbers of the values of these
parameters ({numref}`random-argument-numbers`), one value after another: the parameters of the
outermost function first, and those of one function in their order. The call is a compile error when
the value of such a parameter may be a function or a movement, or may be a list that holds one.
```

So a call of a function with the same arguments and the same seeds has the same random values,
wherever it is written. In the source

```mtp
(import rand rand rand-int)
(list[int] tosses (map (range 0 200) (fn k (rand-int 0 1))))
(list[list[real]] rows (map (range 0 10) (fn i (map (range 0 5) (fn j (rand))))))
(func toss () (rand))
(func toss-of ((int i)) (rand))
(list[real] equal (map (range 0 10) (fn i (toss))))
(list[real] different (map (range 0 10) (fn i (toss-of i))))
```

`tosses` holds 200 independent values, and `rows` 50, since the inner `rand` is written in the body of
`(fn i …)` too. The items of `equal` are one value ten times: the `rand` in `toss` is not written in
the body of `(fn i …)`, and `toss` has no parameter. The items of `different` are ten independent
values. With `(map (range 0 n) (fn k (rand-int 0 1)))`, a new `n` adds or removes values at the end and
changes no other one, since `n` is no parameter. With
`(func[real] walk ((int n)) (if (<= n 0) 0 (+ (walk (- n 1)) (rand -1 1))))`, `(walk 5)` is the
sum of five independent values, and `(walk 6)` adds one more to it.

`(func apply ((func[real real] g) (int k)) (g (rand)))` is a compile error, since `g` is a function. It
compiles with `(g (toss-of k))` in place of `(g (rand))`, since the `rand` in `toss-of` is not written
in the body of `apply`.

This rule exists so that every runtime computes the same numbers from the same argument.

```{rule} random-argument-numbers
The numbers of a value are the whole numbers in its row, in order. The bits of a real are two numbers:
the first 32 bits and the last 32 bits of the binary64 number, each read as a whole number, the bit of
the sign first. The bits of an int or a ratio are those of the nearest real
({numref}`exact-numbers-to-reals`).

| Value | Its numbers |
|---|---|
| `none` | 0 |
| a bool | 1, then 1 for `true` and 0 for `false` |
| an int, a ratio or a real, also of a modular type, and a complex whose imaginary part is 0 | 2, then the bits of the number or of the real part |
| any other complex | 3, then the bits of the real part and of the imaginary part |
| a string | 4, the number of its characters, then the Unicode code point of each |
| a list | 5, its length, then the numbers of each item |
| a point | the numbers of the list of its `x` and its `y` |
| a color | 6, then the bits of its channels `r`, `g`, `b` and `a` where the page is light, and then those where it is dark |
| a font | 7, then the numbers of its family, its style, its weight and its size |
| a record made by `(rec …)` | 9, the number of its attributes, then the numbers of the name, a string, and of the value of each, in the order in which they are declared |
| any other object | 8, then its id in the .mtpc ({numref}`mtpc-objects`) |
```

So two values that are equal ({numref}`equality-by-content`) have the same numbers, such as 2, 2.0 and
`2+0i`, and a value has the same numbers whether it is folded or computed while drawing
({numref}`correctly-rounded-reals`). Two ints beyond 2⁵³ with the same nearest real have the same
numbers too, and so do two records made by `(rec …)` whose attributes have the same names and equal
values. A function and a movement have no numbers, since each evaluation of `(fn …)` or `(move …)`
creates a new object ({numref}`identity`).

The same values of the seeds result in the same random values of one {term}`.mtpc`, on every
refresh and in every browser ({numref}`random-values`). A change to the source that adds or removes
a call of `rand`, `rand-int`, `choice` or `shuffled` before another such call changes the site of
the later call ({numref}`random-site`), and so its value, since the compiler counts the sites.

A roll is a write of `(next-seed s)` to a seed `s`, such as the write by the movement of a
`(dice-roll s)` ({numref}`rand-module`). So a roll changes the random values that are computed from
`s`, and no others.

```{mtp-example}
; the position of every dot is computed from the seed dots and the sites of its two calls of rand
(import rand rand dice-roll)
(rand-seed dots 7)
(scene s
  (foreach i 12
    (circle_ (pos [(rand 0 10) (rand 0 4)]) (r 0.2) (fill #'teal'))))
(canvas v (x 0) (y 0) (width 10) (height 4) s)
(button roll (dice-roll dots) (label 'Roll'))
```

## Equality

This rule exists so that the compiler rejects an `=` or a `!=` whose arguments can never be equal.

```{rule} equality-operands
`(= a b)` and `(!= a b)` are a compile error when neither the type of `a` nor the type of `b` is a
{term}`subtype` of the other, and neither of the two types is `none`.
```

So `(= p xs)`, with `p` a point and `xs` a list of ints, is a compile error, since a list of two
numbers is not converted to a point.

This rule exists to fix when two values are equal, so that every compiler and runtime reach the same
result.

```{rule} equality-by-content
`(!= a b)` is true exactly when `(= a b)` is false. `(= a b)` is true for two values `a` and `b` in these cases, and false in every other case:

| Type | `(= a b)` is true when |
|---|---|
| `none` | both are `none` |
| `int`, `ratio`, `real` | the two are the same number, exactly. 0 and -0 are the same number. An int or a ratio compared with a real is first converted to a real by {numref}`exact-numbers-to-reals` |
| `complex` | their real parts are equal, and their imaginary parts are equal. A complex whose imaginary part is 0 equals the real that is its real part, and an int or a ratio compared with a complex is first converted to a real |
| `bool` | both are `true`, or both are `false` |
| `string` | the two have the same characters in the same order |
| `point` | their `x` coordinates are equal, and their `y` coordinates are equal |
| `list[T]` | they have the same length, and the items at each index are equal |
| `color` | their channels `r`, `g`, `b` and `a` are equal where the page is light, and also where it is dark ({numref}`light-and-dark-values`) |
| `font` | their family, style, weight and size are equal |
| every other object | the two are the same object ({numref}`identity`) |
```

So `(= 1/3 0.3333333333333333)` is true, and an int or a ratio equals a real exactly when their
difference is 0. `(= (+ 0.1 0.2) 0.3)` is false, since `=` on reals is exact: the sum is
0.30000000000000004. `(= ink #'000080')` is true with `(color ink #'navy')`. Two circles with the
same attributes are not equal, since they are two objects.

### Matching

This rule exists so that the runtime can recognize a value that a play or a stepper reached, even
after small errors of rounding.

```{rule} matching
Only the runtime matches values, and no form evaluates to whether two values match. Two values
{term}`match` when they are equal, and also in these cases:

- Two reals match when they differ by at most 10⁻¹², or by at most a millionth of the larger of
  their absolute values.
- Two points match when their `x` coordinates match and their `y` coordinates match.
- Two lists of the same length match when the items at each index match.
```

The runtime matches values to read the step of a play or a stepper from the containers
({numref}`step-read`), and to decide whether to trigger the `on-view` of a canvas
({numref}`on-view-trigger`).

(termination)=
## Termination

A function may call itself, directly, through other functions, or through a function value
({numref}`self-reference`). mtp has no other loops: the number of copies of a `foreach` is known
when compiling, and `range` results in at most 1,000,000 items
({numref}`expressions-that-evaluate-to-none`). So a chain of calls is the only computation that
could go on without end.

This rule exists so that folding a call of a function that calls itself always ends.

```{rule} call-depth-limit
The depth of a call of a function declared with `func` or written with `fn` is 1 plus the number of
such calls that are still being computed when it starts. The {term}`call depth limit`,
`max-call-depth`, is 256. A call that is known in the prove step ({numref}`check-bodies-once`) is a
compile error of the prove step ({numref}`step-rejects-or-passes`) when folding it would start a
call whose depth is above `max-call-depth`.
```

So `(down 255)` is folded to 255 with
`(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)))))`, and `(down 256)` is a compile
error, since its innermost call has a depth of 257.

This rule exists so that no call goes deeper than the limit while the reader uses the page.

```{rule} call-depth-proof
The {term}`prover` works out the greatest depth of each call of a function declared with `func` or
written with `fn`. The greatest depth is 1 plus the largest of the greatest depths of the calls that
run in the body of the function, and 1 when no call runs there. The range of each parameter in that
body is the range of its argument ({numref}`range-rules`), and a call in a branch that never runs
with those ranges is left out ({numref}`if-narrowing`). A function passed to a {term}`built-in`
function counts as called there. A function is recursive when its name is used in its body, or in
the body of a function whose name is used there, at any depth.

A call that is written outside the body of every recursive function, and that is not known in the
prove step, is a {term}`compile error` when its greatest depth is above `max-call-depth`. A call in
the body of a recursive function is checked only as a part of the calls from outside. A call of a
parameter whose argument is not known where the body is checked ({numref}`check-bodies-once`) has
the greatest depth 1.
```

So with `(int n 3 (>= 0) (<= 200))`, `(down n)` compiles, and its greatest depth is 201. With `(int
n 3 (>= 0) (<= 2000))` or `(int n 3)`, `(down n)` is a compile error, whatever value the reader
would choose for `n`.

The spec sets no limit on the time that a computation takes.

(folding-and-drawing)=
## The same value when folded and while drawing

This rule exists so that the {term}`reader` sees the same page whether or not the compiler folds an
expression.

```{rule} same-value-at-both-times
An expression evaluates to the same value when it is folded as when it is computed while drawing,
for the same values of everything that it reads ({numref}`evaluation-is-pure`). The type of an expression may be narrower when it is
folded: an `if` whose test is known has the type of the branch taken. So `(fmt (if on 1 2.5))` is `1` for
a const `on` that is `true`, and `1.0` for a free one.
```

This rule exists so that the compiler and every runtime compute the result of each built-in function
to the same bits.

```{rule} correctly-rounded-reals
Each binary64 number in the result of a call of a built-in function is the binary64
number nearest to its exact value for the arguments of the call, as
{numref}`exact-numbers-to-reals` converts them, ties going to the one whose last bit is 0.
```

For example, this rule applies to `+`, `-`, `*`, `/`, `sqrt`, the trigonometric functions in radians
and in degrees, `exp`, `log`, `^`, `mod`, `dist`, `polar`, `lerp`, `sum`, `rand`, and the
conversions between degrees and radians. So `(sind 30)` is exactly 0.5, the functions in degrees
result in exact values for multiples of 90 degrees, and `sum` results in the exact sum rounded once,
not in the result of adding its items one at a time.

Rounding to the nearest binary64 number never puts two numbers in the opposite order, and neither
does clamping to the {term}`number limit` ({numref}`number-limit`). So a value computed when folding
or while drawing lies within the range that the {term}`prover` works out, when the prover computes
each bound of the range in one of these two ways:

- with the same function, for an end of an interval on which the exact function only rises or only
  falls
- as an exact value that is a binary64 number, such as 1 for the largest value of `sin`

The prover therefore does not widen the ranges that it works out ({numref}`prover-finds-ranges`).

## The number limit

This rule exists so that no number ever overflows.

```{rule} number-limit
Every number lies within the {term}`number limit`, -10¹⁵⁰ to 10¹⁵⁰. The numbers in
a value are the value itself when it is an int, a ratio or a real, the two parts of a complex, the
two coordinates of a point, and the numbers in each item of a list. The number limit holds because
of the following:

- Each number in the value of a call of a built-in function, of a read of the `mod` or the `arg`
  of a point or a complex, and of a read of a point, a list of points or a coordinate of a point
  ({numref}`point-reads`) is computed exactly, rounded by {numref}`correctly-rounded-reals` when
  it is a binary64 number, then clamped to the limit.
- A {term}`literal` beyond the limit is a compile error.
- An int or a ratio is clamped to exactly -10¹⁵⁰ or 10¹⁵⁰, and a binary64 number to `-1e150` or
  `1e150`, the binary64 number nearest to 10¹⁵⁰, just below it.
```

So no call overflows, and no call results in `none` because of the size of its result. An
int or a ratio inside the number limit stays exact. `(* 1e100 1e100)` is `1e150`, and
`(* (^ 10 100) (^ 10 100))` is exactly 10¹⁵⁰. A call with several arguments is one
call, so `(* 1e150 1e150 1e-200)` is `1e100`, since the exact product of the three is
clamped once.

A starting value that is known when compiling is a literal or the result of a call, so a starting
value beyond the number limit is always a literal: `(real k 1e200)` is a compile error, and
`(real k (* 1e100 1e100))` and `(real k free@(* 1e100 1e100))` start at `1e150`. A literal is not
clamped, because a literal is not the result of a call. With `(real big 1e150)` and
`(point p [big big])`, `p.mod` is `1e150`.


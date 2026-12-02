(evaluation)=
# Evaluation

This page defines how an {term}`expression` is computed: the order in which its parts are
{term}`evaluated <evaluation>`, the {term}`forms <form>` of which only some parts are evaluated,
the arguments for which an expression evaluates to `none`, how `none` propagates, the numbers and their
limits, random values, equality, and how deep a chain of calls can go.

An expression is computed at one of two times ({doc}`binding-time`). The {term}`compiler` computes
an expression in the fold step when every value that it reads is known when compiling, and writes
the value into the {term}`.mtpc` in place of the expression. This is {term}`folding`. Otherwise the
{term}`runtime` computes it while drawing, again each time a value that it reads changes
({doc}`reactivity`). Every rule on this page applies when folding and while drawing, unless the rule
is stated for one of them.

## Evaluation changes nothing

This rule exists so that the compiler may compute an expression ahead of time, and the runtime again at any time, and get the same value with no side effects.

```{rule} evaluation-is-pure
An expression evaluates to a value, and evaluating it has no {term}`side effects <side effect>`. The value depends only on what the
expression reads: containers, {term}`bindings <binding>`, random {term}`seeds <seed>`, and, for a read
of a position, the frames that apply to that position ({doc}`scene`).
```

## What a name means

This rule exists so that the place where a name is written determines whether it declares, evaluates to a value or names a container.

```{rule} what-a-name-means
A name means one of three things, by where it is written.

- A name written as the name of a declaration declares the variable,
  the object or the function.
- A name written as the target of a writer or of a movement means the container, not the value that
  it holds ({numref}`writable-targets`).
- A name written in any other expression evaluates to what it refers to: the value that a variable
  holds, the value bound to a `let` or `foreach` name, the object, or the function. A name never
  evaluates to a name.
```

So `a` in `(r a)` evaluates to 1, `c` in `c.r` evaluates to the circle, and `a` in
`(slider s a (from 0) (to 2))` means the container `a`, with `(real a 1)` and `(circle c (r a))`. `k` in `(real k 1)` is the name of
a declaration, and declares the variable `k`.

## Evaluation order

This rule exists so that a part that is not evaluated, such as the untaken branch of an `if`, can never make an error or a `none`.

```{rule} forms-evaluate-some-parts
Only some of the parts of these special forms are evaluated:

| Form | The parts that are evaluated |
|---|---|
| `(if c a b)` | `c`, then `a` when `c` is true, or `b` when it is false |
| `(or? x d)` | `x`, then `d` only when `x` is `none` |
| `(let ((n1 v1) (n2 v2) …) body)` | the expression of each binding that the {term}`body` or a later expression reads, once, in order, then the body. An expression that nothing reads is not evaluated. An expression that is read is evaluated before the body, even when the branch of the body that reads it is not taken |
| `(fn params body)` | nothing, until the function is called |
| `(type-of X)` | nothing: `X` is not evaluated ({numref}`form-types`) |
```

So `walk` is called in `(let ((s (walk k))) (if c s 0))` whether `c` is true or not.

`cond`, `and` and `or` are {term}`syntactic sugar` for `if` forms ({numref}`sugar-rewrites`). So the
tests of a `cond` are evaluated in order, up to the first that is true, and then only the value of
that branch. The parts of an `and` are evaluated up to the first that is false, and those of an
`or` up to the first that is true. `(when c x)` is `(if c x none)` ({numref}`rewrite-when`), and its
parts are evaluated in the same way.

A built-in function that takes a list and a function, such as `map`, `where` or `reduce`
({numref}`list-functions`), calls the function on the items of the list in order. `any` and `all` with a
function may stop at the first item at which the result is known: the value is the same
({numref}`evaluation-is-pure`).

This rule exists to fix the order of evaluation, so that every compiler and runtime compute a call the same way.

```{rule} arguments-before-call
A {term}`call` evaluates every argument, then computes its result from their values.
```

The order in which the arguments of one call are evaluated does not change the value
({numref}`evaluation-is-pure`), since every argument is evaluated.

### Which parts the prove step checks

This rule exists so that a branch that can never run does not stop a source from compiling.

```{rule} known-condition-takes-one-branch
Only the branch taken is checked and folded when the test of an `if` is known in the prove step
({numref}`check-bodies-once`).
```

So the prove step checks both branches of an `if` that is inside the body of a `foreach` or a motif
and whose test reads the binding of the `foreach` or a parameter of the motif, since the body is
checked once for all their values. Each branch is checked for the values for which it runs
({numref}`if-narrowing`). The same holds for the tests of a `cond` and the parts of an `and` or an
`or` ({numref}`sugar-rewrites`). `or?` and `let` are checked whole: every part is checked, even a
part that would not be evaluated because a value before it is known when compiling. An expression
that evaluates to `none` for known arguments in such a part is a {term}`compile error`
({numref}`none-for-known-arguments`):

```mtp
(real x 0 (const))
(real a (if (= x 0) 0 (/ 1 x)))              ; compiles, and a is 0
(real b (cond ((= x 0) 0) (else (/ 1 x))))   ; compiles, and b is 0
(bool c (and (> x 0) (> (/ 1 x) 2)))         ; compiles, and c is false
(real d (let ((u (/ 1 x))) 0))               ; division by zero, at (/ 1 x)
(real e (if (= x 0) 0 'not a number'))       ; compiles: the string is never checked
```

A folded call is computed by evaluating its body, not by checking it again, so a folded call of a
function that calls itself ends at its base case. The copies of a `foreach` can form a chain, in
which copy k reads copy k - 1 through `(name …)`, as in `(if (= k 0) 1 (* 2 (. (name
f'd-{(- k 1)}') x)))`. {numref}`names-from-values` defines how the prover checks such a name when
the body is checked once.

:::{admonition} Code differs
:class: note
`cond`, `and` and `or` are compiled whole: every part is compiled, even a part that would not be
evaluated (mathterpiece/compiler.py, lines 6519 to 6531 for `and` and `or`, and 6608 to 6662
for `cond`). So `b` and `c` in the example above are rejected with "division by zero". `cond`
stops at the first test that is known to be true only while a call is folded (line 6614).
mtp-08wd.2.
:::

## How none propagates

This rule exists so that the runtime never stops because a value is `none`: each call that uses the value is `none` too, up to an `or?` that replaces it with a default.

```{rule} none-propagates
A {term}`call` with an argument that is `none` is `none`, and
the body of a function is not evaluated in such a call. A point with a coordinate that is `none`
and an {term}`interpolated string` with a part that is `none` are `none` too. An `if` is `none`
only when the branch taken is `none`. A `(list-of …)` with an item that is `none` is a list that
holds `none` as that item. The first sentence does not apply to these forms:

- `(or? X D)`, which is X when X is not `none`, and D otherwise
- `(none? X)`, which is true when X is `none` and false otherwise, and `(some? X)`, which is false
  when X is `none` and true otherwise
- `(= A B)` and `(!= A B)`, which are never `none`
- a call that passes `none` to a parameter whose type includes `none`, which evaluates the body of
  the function with `none` for that parameter
```

So with `(func f ((real x)) (/ 1 x))`, `(+ (f 0) 1)` and `[1 (f 0)]` are `none`, and `(or? (f 0) 5)`
is 5. `{1 (f 0)}` is a list of two items, and its item 1 is `none`. `(map {1 0} f)` is
`{1 none}`, and `(reversed {1 (f 0)})` is `{none 1}`. A call of `h` with `none` is `none`, with
`(func h ((real x)) 5)`, and a call of `g` with `none` is 5, with `(func g ((real|none x)) (or? x 5))`.

:::{admonition} Code differs
:class: note
- `_Compiler.call` (mathterpiece/compiler.py, lines 1962 to 1973) folds the body with an argument
  that is `none`, also for a parameter whose type does not include `none`. So a call of `h` with
  `none` results in 5, with `(func h ((real x)) 5)`. Bug mtp-ydd4.7.50.
- `(reversed {1 (f 0)})`, with `(f 0)` known to be `none`, stops the compiler with a Python
  `TypeError`, since `_Compiler.collection` uses the smallest and the largest known item to compute
  the range of the items (line 2679). Bug mtp-ydd4.7.51.
- A built-in function of {numref}`list-functions` with a list whose type includes `none` is a compile error, "the
  collection given to map may be none" (`collection_items`, line 2820), so
  `(map (if (= 1 2) {1} none) (fn ((int x)) x))` is rejected. Bug mtp-ydd4.7.52.
:::

This rule exists because the runtime cannot choose a branch, decide whether a writer is active, or combine the items of a list, when the test, the `(active …)` or an item is `none`.

```{rule} none-never-a-condition
The test of an `if` and the `(active …)` of a {term}`writer` are a compile error when their type
includes `none` ({numref}`none-only-where-allowed`). The list passed to `sum`, `count`, `min`, `max`,
`any`, `all` or `reduce` is a compile error when the type of its items includes `none`.
```

So with `(bool|none c none)`, `(if c 1 2)` is a compile error, and `(if (or? c false) 1 2)` compiles.
`(sum {1 (f 0)})` is a compile error, and `(sum (somes {1 (f 0)}))` is 1.

## Expressions that result in none

This rule exists to list where an expression has no value, so that the compiler and the runtime evaluate an expression to `none` for the same arguments.

```{rule} expressions-that-evaluate-to-none
Each expression in the table below evaluates to `none` for the arguments that the table lists, when folded
and while drawing. It also evaluates to `none` for an argument that is `none` ({numref}`none-propagates`),
and for no other arguments.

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
| `csc`, `cot` | 0. No {term}`real` is exactly π/2, so `tan` and `sec` evaluate to `none` for no argument |
| `asin`, `acos`, `asind`, `acosd` | an argument below -1 or above 1 |
| `asec`, `acsc`, `asecd`, `acscd` | an argument strictly between -1 and 1 |
| `.arg`, the argument of a point or a complex number | the point `[0 0]` and the complex number 0 |
| `rand`, `rand-int` | a `lo` above `hi`, whatever the seed |
| `choice` | an empty {term}`list` |
| `first` | a list in which no item x makes `(F x)` true |
| `index` | a list in which no item equals X |
| `lerp` | two lists of different lengths |
| `range` | a gap of 0, a negative count `num`, and more than 1,000,000 items |
| `xs[i]` | an index outside -n to n - 1, on a list of n items |
| `g[k]` | a member that the group does not have |
| a bound variable or attribute with a {term}`condition` | a value that breaks the condition ({doc}`types`) |
```

:::{admonition} Code differs
:class: note
- A folded call whose body results in `none` by this rule is a compile error for `min` and `max` of an
  empty list, `range` with more than 1,000,000 items, and `xs[i]` outside -n to n - 1.
  `(f (as list[real] {}))` is rejected with `(func f ((list[real] x)) (min x))`, for example, and so
  is `(f 3)` with `(func f ((int x)) (. {1 2 3} x))`. `min` and `max` of a known empty list
  (mathterpiece/compiler.py, line 2435) and a known position outside a list (line 6369) raise the
  error directly, and not through `known_or_none` (line 2217), which returns `none` while a call is
  folded. `range` results in `none` there, but the type of the body of `f` does not include `none`, so
  `fold_call` raises the error again (lines 2527 to 2529). Bug mtp-ydd4.7.48.
- `choice` always has a type that includes `none` (mathterpiece/compiler.py, line 2281), so
  `(rand-seed sd 1) (real v (choice {1 2}))` is rejected with "v may be none". Bug mtp-ydd4.7.49.
:::

So no expression results in an infinity or NaN: a real is always finite ({numref}`number-types`).
The functions of the {term}`standard library` are written in mtp, and result in `none` where the
built-in functions that they call result in `none` ({doc}`builtins`).

This rule exists so that the compiler reports an expression that can never have a value, instead of the runtime drawing nothing in its place.

```{rule} none-for-known-arguments
An expression is a compile error when all of its arguments are known when compiling and it evaluates to
`none` for them ({numref}`expressions-that-evaluate-to-none`). That sentence never applies to `rand` and
`rand-int`, because their seed is never known when compiling. A call of either one is a compile error
when its `lo` and `hi` are known when compiling and `lo` is above `hi`, since it then evaluates to `none`
whatever its seed.
```

So `(sqrt -1)`, `(/ 1 0)`, `(or? (sqrt -1) 0)` and `(rand-int 10 3)` are compile errors. `(/ 1 i)` in
`(scene s (foreach i 3 (circle_ (r (/ 1 i)))))` results in `none` when `i` is 0, so its type
includes `none`, and the type of `r` does not include `none`: this is a compile error at
`(/ 1 i)` in the body. The scene compiles with `(r (or? (/ 1 i) 1))`, and the copy for `i` = 0
has a radius of 1.

:::{admonition} Code differs
:class: note
- The compiler checks each copy of a `foreach` with the value of its variable, so
  `(r (or? (/ 1 i) 1))` is rejected with "division by zero" at copy 0. mtp-08wd.1.
- Neither `rand` nor `rand-int` checks that `lo` is at most `hi`. `(rand-int 10 3)` evaluates to an
  int from 4 to 10 while drawing, by the formula of {numref}`random-values`. The compiler sets the
  {term}`range` of the result from `lo` to `hi` (mathterpiece/compiler.py, lines 2262 and 2273), here
  from 10 to 3, so it accepts `((int (>= 3) (<= 5)) b (rand-int 5 3))`. Bug mtp-y7vp.
:::

A function body is checked once, with each parameter ranging over its declared type
({numref}`check-bodies-once`). A call whose arguments are all known when compiling is folded: the
fold step computes the body with those arguments, and an expression in the body that results in
`none` at those arguments results in `none` there too ({numref}`expressions-that-evaluate-to-none`). So an
`or?` in the body may replace the `none` with a default. `(f -1)` is 1 with
`(func[real] f ((real t)) (let ((b (or? (sqrt t) 0))) (if (> t 0) b 1)))`. The result type of
`(func f ((real x)) (/ 1 x))` includes `none`, and `(f 0)` is `none`.
`(func[real] f ((real x)) (/ 1 x))` is a compile error at `(/ 1 x)`, since its body results in
`none` when `x` is 0 and its declared result type does not include `none`.

The prover works out, from the ranges of their arguments, which expressions can result in `none`, and
the type of each such expression includes `none` ({numref}`may-evaluate-to-none`).

```{mtp-example}
; sec θ has no value at 90°, and there the readout holds its default text
(real theta 60 (>= 0) (<= 180))
(slider turn theta (from 0) (to 180) (label 'θ'))
(readout r (or? f'sec θ = {(secd theta):.3f}' 'sec θ has no value at 90°'))
```

## Numbers

This rule exists so that the compiler and the runtime hold every number the same way, and so compute the same results.

```{rule} number-types
A value of each of the four types of number ({doc}`types`) is held as follows, when folded and while
drawing:

| Type | Held as |
|---|---|
| `int` | an exact whole number |
| `ratio` | an exact fraction |
| `real` | an IEEE 754 binary64 number that is finite: not an infinity and not NaN |
| `complex` | two binary64 numbers |
```

:::{admonition} Code differs
:class: note
The runtime divides the two numbers of a ratio when it loads the .mtpc (web/src/runtime.ts, lines
934 to 937), and computes ints and ratios as binary64 numbers (web/src/builtins.ts). The compiler
computes them exactly, with Python's `Fraction` and ints (mathterpiece/compiler.py, `_fold`, line
7913). So while drawing, `(= (+ (/ n 10) 1/5) 3/10)` is false when n is 1, and the readout of the
example below holds False when a slider writes 1 to n. `(+ (^ 2 60) 1)` is folded to
1152921504606846977, and the runtime reads that value from the .mtpc as 1152921504606846976.
mtp-ydd4.7.13.
:::

```{mtp-example}
; for n = 1 the sum is exactly 3/10, when folded and while drawing
(int n 1 (>= 0) (<= 10))
(slider pick n (from 0) (to 10) (label 'n'))
(readout r f'n/10 + 1/5 = 3/10 is {(= (+ (/ n 10) 1/5) 3/10)}')
```

This rule exists to define arithmetic on points, which the runtime uses for positions.

```{rule} point-arithmetic
The points form a vector space over the reals. `+` and `-` of points compute the x coordinate of
the result from the x coordinates of their arguments, and the y coordinate from the y coordinates.
`(* r p)` and `(* p r)` multiply both coordinates of a point p by a real r, and `(/ p r)` divides
both by r.
```

So `(+ [1 2] [3 4])` is `[4 6]`, `(- p)` is the point whose coordinates are minus those of p, and
the zero of the vector space is `[0 0]`.

This rule exists so that the compiler can assign a type to every arithmetic result before it is computed.

```{rule} number-result-types
The arithmetic functions are the built-in functions `+`, `-`, `*`, `/`, `^`, `mod` and `abs`. An
int or a ratio in a call of an arithmetic function is first converted to the nearest real when
another argument of the call is a real or a {term}`complex`, ties going to the real whose last bit
is 0. An arithmetic function of numbers evaluates to a result of the broadest type of its arguments, in
the order `int`, `ratio`, `real`, `complex`, except that:

- `/` evaluates to a ratio for two ints
- `^` evaluates to an int for an int to an int power whose {term}`range` holds no negative int, a ratio for
  an int to any other int power, a complex when an argument is a complex, and a real otherwise
- `abs` evaluates to a real for a complex
```

### Rounding

This rule exists so that every compiler and runtime round a number to the same result.

```{rule} rounding
`round` rounds a number to the nearest int, `places` to the nearest number with K decimal places, and
the {term}`format spec` of an {term}`interpolated string` to the nearest number with the digits that it
names. A number exactly halfway between the two nearest such values
is rounded to the one farther from 0. A real is rounded by the decimal with the fewest digits that
converts back to the same real, and not by its exact binary value.
```

So `(round 2.5)` is 3, `(round -2.5)` is -3, and `(places 2.675 2)` is 2.68, although the binary64
number nearest to 2.675 is below 2.675.

:::{admonition} Code differs
:class: note
`_round` quantizes a `Decimal` in the default context, whose precision is 28 digits, so
`(int r (round 1e28))` raises `decimal.InvalidOperation`, which is not a compile error and has no
position. Bug mtp-6yga.
:::

This rule exists so that a call of `mix` evaluates to the same color when folded as the color that a browser computes for CSS `color-mix()`.

```{rule} mixed-color-channels
`mix` rounds each channel of its result to a whole number with halves up, as
browsers round the channels of CSS `color-mix()`.
```

So `(mix #'000000' #'050505' 0.5)` is `#030303ff`, since each channel of the exact mix is 2.5.

:::{admonition} Code differs
:class: note
The compiler rounds halves to even (Python's `round`, mathterpiece/colors.py, line 237), and the
runtime rounds halves up (`Math.round`, web/src/builtins.ts, line 389). So
`(mix '#000000' '#050505' 0.5)` is `#020202ff` when folded and `#030303ff` while drawing. Bug
mtp-nk2w.
:::

### Colormaps

This rule exists to define the function from a real to a color that a colormap declares.

````{rule} colormaps
```mtp-sig
(colormap NAME COLORS:list[color]
  (positions:list[real]|none none)
  (doc:string ''))
```

`(colormap NAME COLORS)` declares the function `NAME`, of type `colormap`, that takes a real X and
evaluates to a color. Each color of `COLORS` has a position, the item of `positions` at the same
index, and with no `positions` the colors are evenly apart from 0 to 1. `(NAME X)` is the first
color for an X at or below the first position, the last color for an X at or above the last
position, and `(mix C D T)` for an X between the positions P and Q of two neighboring colors C and
D, with T the fraction (X - P) / (Q - P). Two neighboring colors at the same position make an edge:
at that position and above it, the color is the later one. A `positions` whose length is not the
length of `COLORS`, or that has an item below the item before it, is a compile error.
````

So with `(colormap heat {#'blue' #'white' #'red'})`, `(heat 0.25)` is the color halfway between
blue and white, and with `(positions {-1 0 1})`, `(heat 0)` is white. With
`(colormap land {#'navy' #'skyblue' #'tan'} (positions {-1 0 0}))`, the color goes from navy to sky
blue below 0 and is tan from 0 up.

## Randomness

This rule exists so that the runtime can compute every random value again from the value of a seed.

```{rule} seed-variable
A random value is the value of a call of `rand`, `rand-int`, `choice` or `shuffled`, by any name that
an import makes usable for them ({numref}`rand-module`). A seed is a free variable of the
{term}`built-in type` `rand-seed`. Each random value is computed from the value of one seed: the
seed S of the call's named argument `(seed S)`, or the {term}`default seed` of the file that holds
the call when the call has no `(seed …)`. An S that is not a seed is a compile error.
```

So a const variable of type `rand-seed` is not a seed.

This rule exists so that a call with no `(seed …)` still has exactly one seed.

```{rule} default-seed
The default seed of a file is the seed to which the names of its {term}`file scope` refer
({numref}`scopes`), when they refer to exactly one seed. It is the seed `seed` of the file rand
({ref}`stdlib-rand`) when they refer to no variable of type `rand-seed` and the source imports the
file rand, directly or not. The file has no default seed in every other case. A call of `rand`,
`rand-int`, `choice` or `shuffled` with no `(seed …)`, or a `(dice-roll)` with no argument, in a
file that has no default seed is a compile error.
```

For example, the names of a file that holds `(import rand rand-int)` and `(rand-seed dots 7)` refer
to one seed, `dots`, since the import makes only the name `rand-int` usable, and no name for the
seed of the file rand. A file that holds `(import rand)` may use the name `rand.seed`, so with
`(rand-seed dots 7)` its names refer to two seeds. A seed that is declared after a call is still the
default seed, and the call is then a compile error by {numref}`declare-before-use`.

This rule exists so that two calls that use the same seed evaluate to different random values, except by chance.

```{rule} random-site
Each call of `rand`, `rand-int`, `choice` or `shuffled` ({numref}`seed-variable`) has a
{term}`site`, a whole number. The sites are counted from 0, in the order of
{numref}`declare-before-use`, with the source read with these changes too:

- Each `(import …)` is read as the declarations of the imported file, in their order in that file.
- Each declaration `(M …)` of an `M`, for a motif `M`, is read as itself, followed by the body of
  `M`. The body of a `motif` declaration is read only in each `M` that the source declares.
```

So a call in a branch that is not taken has a site too. A call that is written in the arguments of
another call starts after it, and so has a greater site. The calls in each copy of a `foreach` and
in each shape declared with a motif have sites of their own, and so does each copy of a call that a
{term}`rewrite` makes. The sites in

```mtp
(import rand rand)
(motif dot ((real k 0)) (circle c (r 1)))
(scene s
  (circle c (r (rand 1 2)) (x (rand (rand 0 1) 5)))
  (foreach i 2 (circle_ (r (rand 0 1))))
  (dot d (k (rand 0 1))))
```

are 0 for the `r` of `c`, 1 and 2 for the outer and the inner call in its `x`, 3 and 4 for the
copies of the `foreach`, 5 for the `k` of `d`, and 6 for the `rand` in the body of `dot`, where
`dot` is a motif whose body holds one `rand`.

:::{admonition} Code differs
:class: note
The compiler counts the sites in the order in which it compiles the calls (`_Compiler.random`,
mathterpiece/compiler.py, line 2255). It compiles the attributes within a shape in the order of
the shape's table of attributes (`SHAPE_ATTRS`, line 268), with `pos` last, and not in the order in
which they are written. So it assigns the sites 0 and 1 to the `x` of `c` in the example above,
and the site 2 to the `r` of `c`. It also reads every `import` before any other form (line 745). Bead
mtp-ydd4.7.39 makes the compiler follow the rule.
:::

This rule exists because a call in the body of a function has one site, which every call of the function would share.

```{rule} random-not-in-function
A call of `rand`, `rand-int`, `choice` or `shuffled` in the body of a function is a compile error.
```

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
{numref}`expressions-that-evaluate-to-none` has the value below, with s the value of the seed that the
call uses, or of S for `next-seed`, p the site of the call, lo and hi the values of LO and HI, xs
the value of XS, and n the length of xs:

- `(rand)` is u(s, p, 0), and `(rand LO HI)` is lo + u(s, p, 0) × (hi - lo).
- `(rand-int LO HI)` is lo + ⌊u(s, p, 0) × (hi - lo + 1)⌋.
- `(choice XS)` is the item of xs at index ⌊u(s, p, 0) × n⌋.
- `(shuffled XS)` is the list that results from xs when the items at indices i and
  ⌊u(s, p, i) × (i + 1)⌋ are swapped, for each i from n - 1 down to 1, in that order.
- `(next-seed S)` is h(s, 0x9e3779b9).
```

So two seed values that are equal modulo 2³², such as 0, 2³² and -2³², result in the same random
values, since h depends only on each x mod 2³².

This rule exists because a seed may change while drawing, so the compiler must never compute a random value ahead of time.

```{rule} random-never-folded
A random value is known only while drawing ({doc}`binding-time`).
```

So the same values of the seeds result in the same random values of one .mtpc, on every refresh and
in every browser ({numref}`random-values`). Each random value is computed again when its seed holds
a new value ({doc}`reactivity`). A change to the source that adds or removes a call of `rand`,
`rand-int`, `choice` or `shuffled` before another such call changes the site of the later call
({numref}`random-site`), and so its value, since the compiler counts the sites.

A roll is a write of `(next-seed s)` to a seed `s`, such as the write by the movement of a
`(dice-roll s)` ({ref}`stdlib-rand`). So a roll changes the random values that are computed from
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

:::{admonition} Code differs
:class: note
The compiler names `dice-roll` `roll-dice`, `choice` `pick` and `shuffled` `shuffle`, as the live example
above does, and writes a control's movement as `(animation …)`.

The type `rand-seed` is an int of at least 0 (`RAND_SEED`, mathterpiece/types.py, line 143), so a
seed that is below 0 is a compile error. mtp-ydd4.7.30.
:::

## Equality

`(!= a b)` is true exactly when `(= a b)` is false, for any two expressions `a` and `b`.

This rule exists so that the compiler rejects an `=` or a `!=` whose arguments can never be equal.

```{rule} equality-operands
`(= a b)` and `(!= a b)` are a compile error when neither the type of `a` nor the type of `b` is a
{term}`subtype` of the other, and neither of the two types is `none`.
```

So `(= p xs)`, with `p` a point and `xs` a list of ints, is a compile error, since a list of two
numbers is not converted to a point.

This rule exists to fix when two values are equal, so that every compiler and runtime reach the same result.

```{rule} equality-by-content
`=` and `!=` never result in `none`. A variable of type `color` or `font` is compared by the value
that it holds in the {term}`live model`, never by a value that the page's CSS sets for it. `(= a b)` is
true for two values `a` and `b` in these cases:

| Type | `(= a b)` is true when |
|---|---|
| `none` | both are `none`. `(= none x)` is false for every `x` that is not `none` |
| `int`, `ratio`, `real` | the two are the same number, exactly. 0 and -0 are the same number. An int or a ratio compared with a real is first converted to a real by {numref}`number-result-types` |
| `complex` | their real parts are equal, and their imaginary parts are equal. A complex whose imaginary part is 0 equals the real that is its real part, and an int or a ratio compared with a complex is first converted to a real |
| `bool` | both are `true`, or both are `false` |
| `string` | the two have the same characters in the same order |
| `point` | their `x` coordinates are equal, and their `y` coordinates are equal |
| `list[T]` | they have the same length, and the items at each index are equal |
| `color` | their channels `r`, `g`, `b` and `a` are equal where the page is light, and also where it is dark ({numref}`color-functions`) |
| `font` | their family, style, weight and size are equal |
| every other object | the two are the same object ({numref}`identity`) |
```

So `(= 1/3 0.3333333333333333)` is true, and an int or a ratio equals a real exactly when their
difference is 0. `(= (+ 0.1 0.2) 0.3)` is false, since `=` on reals is exact: the sum is
0.30000000000000004. `(= ink #'000080')` is true with `(color ink #'navy')`. Two circles with the
same attributes are not equal, since they are two objects.

:::{admonition} Code differs
:class: note
`equal` (web/src/builtins.ts, line 258) compares functions with `===` while drawing, and the runtime makes a new
JavaScript function for each read of a function (web/src/runtime.ts, `functionValue` and
`builtinValue`), so `(= f f)` is false. mtp-08wd.4.
:::

### Matching

This rule exists so that the runtime can recognize a value that a play or a stepper reached, even after small errors of rounding.

```{rule} matching
Only the runtime matches values, and no form evaluates to whether two values match. Two values
{term}`match` when they are equal, and also in these cases:

- Two reals match when they differ by at most 10⁻¹², or by at most a millionth of the larger of
  their absolute values.
- Two points match when their `x` coordinates match and their `y` coordinates match.
- Two lists of the same length match when the items at each index match.
```

The runtime matches values to read the step of a play or a stepper from the containers
({doc}`concurrency`), and to decide whether to trigger the `on-view` of a canvas
({numref}`on-view-trigger`).

(termination)=
## Termination

A function may call itself, directly, through other functions, or through a function value
({numref}`self-reference`). mtp has no other loops: the number of copies of a `foreach` is known
when compiling, and `range` results in at most 1,000,000 items
({numref}`expressions-that-evaluate-to-none`). So a chain of calls is the only computation that could go on
without end.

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

A function is recursive when its name is used in its body, or in the body of a function whose name
is used there, at any depth. The spec does not yet define what the runtime does with a call of a
recursive function whose depth would go above `max-call-depth` while drawing:

:::{admonition} Open question Q-evaluation-13
:class: warning
A call of a recursive function whose arguments are known only while drawing may reach a depth
above `max-call-depth`, and an error while drawing breaks {numref}`no-errors-after-loading`. A call
in the body of a `foreach` or a motif that reads the binding of the `foreach` or a parameter of the
motif has the same problem. Such a call is not known in the prove step ({numref}`check-bodies-once`),
so it is never a compile error by {numref}`call-depth-limit`, and its arguments are known only after
the expand step makes the copies and the shapes declared with each motif. The options:

- (a) The compiler rejects a recursive function unless the {term}`prover` can prove that every call
  of it stays within `max-call-depth`.
- (b) mtp has no recursion: a function may not call itself, directly or through other functions,
  and the depth limit goes away.
:::

The spec sets no limit on the time that a computation takes.

:::{admonition} Code differs
:class: note
- **When compiling.** A call with known arguments is folded by compiling its body again with those
  arguments. The compiler catches the `RecursionError` when the nesting is too deep for Python, at a
  depth of about 80, and leaves the call to the runtime (mathterpiece/compiler.py, `fold_call`,
  line 2530). The compiler does the same when it works out the range of a call (line 2013). So
  `(down 80)` above is folded, while `(down 81)` is not, and `(down 256)` compiles.
- **While drawing.** There is no limit on the depth of calls (web/src/runtime.ts, `call`, line
  1282). Each call uses the JavaScript call stack, and a call that is too deep throws `RangeError:
  Maximum call stack size exceeded`, which is drawn in place of the {term}`view` or the control
  (web/src/elements.ts, `guard`, line 324). This happens past a depth of about 1740 in Node 26,
  and the depth depends on the browser. This breaks {numref}`no-errors-after-loading`.

mtp-ydd4.7.15.
:::

(folding-and-drawing)=
## The same value when folded and while drawing

This rule exists so that the reader sees the same page whether or not the compiler folds an expression.

```{rule} same-value-at-both-times
An expression evaluates to the same value when it is folded as when it is computed while drawing,
for the same values of everything that it reads ({numref}`evaluation-is-pure`).
```

This rule exists so that the compiler and every runtime compute the result of each built-in function to the same bits.

```{rule} correctly-rounded-reals
Each binary64 number in the result of a call of a built-in function is the binary64
number nearest to its exact value for the arguments of the call, ties going to the one whose last
bit is 0.
```

For example, this rule applies to `+`, `-`, `*`, `/`, `sqrt`, the trigonometric functions in radians
and in degrees, `exp`, `log`, `^`, `mod`, `dist`, `polar`, `lerp`, `sum`, `rand`, and the
conversions between degrees and radians. So `(sind 30)` is exactly 0.5, the functions in degrees
result in exact values for multiples of 90 degrees, and `sum` results in the exact sum rounded once,
not in the result of adding its items one at a time.

Rounding to the nearest binary64 number never puts two numbers in the opposite order, and neither
does clamping to the number limit ({numref}`number-limit`). So a value computed when folding or while drawing lies
within the range that the prover works out, when the prover computes each bound of the range in one
of these two ways:

- with the same function, for an end of an interval on which the exact function only rises or only
  falls
- as an exact value that is a binary64 number, such as 1 for the largest value of `sin`

The prover therefore does not widen the ranges that it works out ({numref}`prover-finds-ranges`).

:::{admonition} Code differs
:class: note
The compiler and the runtime differ in these places, which the rules above do not allow:

| Where | When compiling | While drawing | Bead |
|---|---|---|---|
| ratios, and ints beyond 2⁵³ | exact | binary64 | mtp-ydd4.7.13 |
| `round` of 10²⁸ or more | the compiler stops | rounds | mtp-6yga |
| the channels of a mixed color | halves to even | halves up | mtp-nk2w |
| the functions on reals other than `+`, `-`, `*`, `/` and `sqrt` | Python's `math` module, which is not correctly rounded | ECMAScript `Math`, which is not correctly rounded | mtp-ydd4.7.38 |
| `sum` of reals | adds the items one at a time | adds the items one at a time | mtp-ydd4.7.38 |
| recursion | folded up to a depth of about 80 | computed up to the stack of the browser | mtp-ydd4.7.15 |
| `mod` of reals | Python's `%`, which is exact | `a - b × ⌊a / b⌋`, so `(mod 5.5 0.1)` is 0 and not 0.0999999999999997 | mtp-ydd4.7.38 |
| the functions in degrees, for large angles | converted to radians first, so `(cosd (+ 1e15 90))` is 0.98478… | `(x × π) / 180` first, so it is 0.98512… | mtp-ydd4.7.38 |

The exact value of `(cosd (+ 1e15 90))` is the cosine of 10 degrees, 0.98481…, so the value at
each time is wrong in the fourth digit. Other values are wrong in the last bits, which breaks
{numref}`correctly-rounded-reals`: `(sind 30)` is 0.49999999999999994 when folded and while drawing. The compiler and
the runtime differ for `sind` on 776 of 2,885 angles from -360 to 360 degrees, a quarter of a degree
apart, and for `sin`, `cos`, `tan`, `exp`, `log`, `atan`, `asin`, `acos` and `dist` in the last bit
on 1 to 41 percent of 1,031 values from -8 to 8. Formatting with a format spec, `round` and `sqrt`
gave the same result when folded and while drawing for every value tried.
:::

## The number limit

This rule exists so that no number ever overflows.

```{rule} number-limit
Every number lies within the {term}`number limit`, -10¹⁵⁰ to 10¹⁵⁰. The numbers in
a value are the value itself when it is an int, a ratio or a real, the two parts of a complex, the
two coordinates of a point, and the numbers in each item of a list. The number limit holds because
of the following:

- Each number in the value of a call of a built-in function is computed exactly, rounded by
  {numref}`correctly-rounded-reals` when it is a binary64 number, then clamped to the limit.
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
clamped, because a literal is not the result of a call.

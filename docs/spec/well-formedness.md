(well-formedness)=
# Well-formedness

A source whose {term}`names <name>` resolve ({ref}`scope`) and whose
{term}`expressions <expression>` have types ({doc}`types`) must also meet the rules of this page:
its dependencies make no cycle, its writers write only to containers that may be written to, the movements
that run together do not write to the same container ({numref}`movements-at-once`, in {doc}`concurrency`),
and every {term}`condition` is proved. The
compiler checks all of them in the prove step ({numref}`compile-steps`), and a source that breaks
one is a {term}`compile error`. The last section defines the {term}`prover`: exactly what it
proves, and the {term}`ranges <range>` that it uses to prove it.



## No cycles

This rule exists because the runtime computes a bound container from the containers that it reads, and a cycle leaves that computation no place to start.

```{rule} no-dependency-cycles
The value of every bound or const container is computed from the values that its expression reads
({doc}`reactivity`). These reads make no cycle: no bound or const container reads itself, directly or
through other bound or const containers. Whether a shape declared with `H|none` exists is a bound container that reads
its `exists-when` ({numref}`exists-when`), and every read of that shape, or of an attribute of it, also
reads that container.
```

By {numref}`declare-before-use`, an expression reads only declarations and bindings that come
before it, so a cycle could only come from a read inside the {term}`form` of the declaration or the
binding that is read. The rule below lists such reads. A call of a function is not a read of a
container, so a function that calls itself makes no cycle. The depth of a chain of calls is limited
by {numref}`call-depth-limit`.

This rule exists because a form that reads what it declares could need a value before there is one, and the compiler must reject those cases before the page opens.

```{rule} self-reference
These rules hold for a use of a name inside the form that declares or binds it:

1. A function may call itself in its own {term}`body`.
2. A variable, a `let` name and a parameter may not read themselves.
3. A shape in a group, at any depth, may not read the whole group in its own form. A read of the
   whole group is a read of an attribute of all the members, a built-in function on lists
   ({doc}`builtins`) over `g.members`, a call of a function with `g.members` as an argument, or a
   member chosen by an index known only while drawing. It may
   read `g.members.length`, and a member chosen by its name or by an index known in the prove step.
   The count and the {term}`list` of a `foreach` inside the group may not read the whole group.
4. The `clip` and the `(defaults …)` of a collection may not read the whole collection, as item 3
   defines it, also after the defaults are applied to its members ({numref}`collection-defaults`).
5. A shape may read its own attributes, by its name or through the name that the `(as N)` of its
   motif binds, as long as {numref}`no-dependency-cycles` holds.
```

So `(real k (+ k 1))` is a compile error. `g.x` is an attribute of all the members of a group `g`,
so a shape in `g` may not read it in its own form.

Every other read of a declaration in its own form, or of its collection, such as an `exists-when`
that reads its own shape or a member that reads the `shift` of its group, is limited only by
{numref}`no-dependency-cycles`.

## What a writer may write to

The {term}`controls <control>` and the {term}`listeners <listener>` are the writers
({doc}`concurrency`). A writer writes to its target and to the targets of its movements.

This rule exists because the runtime keeps a bound container equal to its expression, so a write to one would have no effect, and because a const container rejects every attempted write.

```{rule} writable-targets
The target of a writer or of a movement is a free container ({numref}`variables`), written as a
name, as a qualified name ({numref}`what-a-name-means`), or as `(. X K)` with a `K` that is a string
known when compiling ({numref}`known-when-compiling`). Every other target is a compile error, and
these also hold:

- A target that stands for several containers ({doc}`concurrency`, the part "Containers") may be
  written to only when each of them is free. Such targets are a `pos`, a `shift`, an attribute of a group that
  stands for the attributes of its members, and the `x`, the `y` and the `pos` of a line, a
  triangle, a polyline, a polygon and a bezier. An attribute of a collection with no members may not
  be a target.
- An item of a list, and a member of a group chosen by its index, must be chosen by an index
  known when compiling. Writing to an item puts a new list into the container that holds the list.
- A movement of an `on-show` or an `on-hide` writes to the stand-in of its shape, so it may write to an
  attribute of that shape that is bound ({doc}`lifecycle`).
```

So `(slider s m (from 0) (to 1))` with `(real m (* 2 k))` is a compile error, and so is a movement whose
target is a const variable. `(slider s (. g (concat 'shift-' 'x')) (from 0) (to 1))` is the same as
`(slider s g.shift-x (from 0) (to 1))`. With a free variable `(string k 'x')`,
`(slider s (. g (concat 'shift-' k)) (from 0) (to 1))` is a compile error. Two writers may write to the same container, and
{doc}`concurrency` defines what happens then.

This rule exists to specify which part of a write the compiler checks, and which part the runtime enforces.

```{rule} written-values
When a written value is known when compiling, the compiler checks it against the type of its target
with its conditions, so a value that breaks them is a compile error. Otherwise the compiler checks
it against the type without its conditions, and each write of it enforces the conditions while
drawing ({numref}`writes-to-conditions`). A real that a movement or a control writes to a `ratio` is
held as the exact fraction of its binary64 number.
```

So with `(real k 1 (>= 0) (<= 2))` and a free variable `a`, `(move k (to (* 3 a)))` compiles, and a
value below 0 is written as 0, and a value above 2 as 2. `(move k (to 5))`, `(jump k 5)`,
`(move k (from 5) (to 1))` and `(select s k (opt 1) (opt 5))` are compile errors, since 5 breaks
`(<= 2)`. With `(animation go ((real v)) (jump k v))`, `(go 5)` is a compile error, and `(go a)`
compiles. With an {term}`int` `n`, `(move n (to 2.5))` is a compile error, since 2.5 is not an int,
and the values between the ends of a movement to `n` are rounded. With `(ratio q 1/2)`, a movement
of `q` to 1 holds 3/4 when it writes the real 0.75. A movement to a list declared `(length 2)` with
a `to` of length 3 is a compile error when the `to` is known when compiling. When the `to` reads a
free variable, it compiles, and no list of length 3 is written.

This rule exists because the runtime clamps each write to the guards of its writer, which is possible only when each guard bounds the written container.

(writer-conditions)=
```{rule} writer-guards
Each guard of a control or a listener ({numref}`bodies-table`) is a comparison `(OP A B)`, with OP one
of `<`, `<=`, `>` and `>=`. A is the target of the writer, or a container that the target stands for
({numref}`target-containers`). B is the limit, which must not depend on A, directly or through bound
containers. Any other guard is a compile error. An attribute of a group that
stands for the attributes of its members is a list, so no guard limits it.
```

What a guard does to a write is defined in {doc}`reactivity`. A writer that writes to the `pos` of a
circle writes to its `x` and its `y` ({numref}`target-containers`), so its guards may limit either,
as in `(on-drag c c.pos (<= c.x 5) (>= c.y 0))`, and `c.pos.x` and `c.pos[0]` are the same as `c.x`.
The `x` and the `y` of a line, a triangle, a polyline, a polygon or a bezier are not containers, so
a guard may limit them only when they are the target of the writer, as in `(slider w p.x (from 0)
(to 5) (<= p.x 1))`.

## The prover

This rule exists to fix exactly what the prover proves, so that every conforming compiler accepts and rejects the same sources.

```{rule} prover-proves
For numbers, the prover uses only the ranges of {numref}`ranges` and {numref}`range-rules` and the
narrowing of {numref}`if-narrowing`, and it checks each body once ({numref}`check-bodies-once`). It
proves exactly the following, and nothing else:

1. That every expression, except a clause, is accepted where it is written: its type without
   conditions is a subtype of the expected type without conditions ({numref}`form-types`), and its
   value meets each condition of the expected type ({numref}`constraint-proof`).
2. That the type of every expression that may evaluate to `none` includes `none` ({numref}`may-evaluate-to-none`,
   {numref}`none-without-ranges`),
   and that no expression whose arguments are all known while compiling evaluates to
   `none` ({numref}`none-for-known-arguments`).
3. That the length of each `foreach` that is known only while drawing has an upper bound below
   10¹⁵⁰, the {term}`number limit` ({numref}`foreach-bounded-length`).
4. That for every value of `S`, an object named by `S` is declared before each `(name S)`
   ({numref}`names-from-values`).
5. That each call stays within the {term}`call depth limit` ({numref}`call-depth-limit`,
   {numref}`call-depth-proof`).
6. That every clause has a head that the form around it takes: as a named argument
   ({numref}`named-arguments-first`), or as an item of its body ({numref}`contexts`).
7. That the source meets {numref}`no-dependency-cycles` to {numref}`writer-guards` and
   {numref}`movements-at-once`.
8. That the `step` and the `ticks` of each slider, range slider and dial are above 0
   ({numref}`slider-and-dial`).
```

So the prover never uses a relation between two values: the range of the divisor of
`(/ 1 (- k k))` holds values other than 0, although the divisor is always 0. The prover
counts nothing but the depth of calls, and never searches for a value. `(sqrt -1)` is a compile error, since its argument is known
while compiling and it evaluates to `none`.

This rule exists to define the ranges that the prover works with, which the rules after it use.

```{rule} ranges
A range is a closed interval of {term}`reals <real>`, its ends each an int, a {term}`ratio` or a
binary64 number, the lower at most the upper. The prover works out a range for every expression of
type `int`, `ratio` or `real`, or a union of one with `none`, holding every value but `none` that the
expression can take, folded or while drawing.
```

The prover works out each end of a range with the functions that {term}`evaluation` uses: exactly
for ints and ratios ({numref}`number-types`), and with the functions of
{numref}`correctly-rounded-reals` for reals. So by the argument after
{numref}`correctly-rounded-reals`, a range worked out at the ends of the ranges of the arguments holds
every value that is computed when folding and while drawing. By the row for the range of a type in
{numref}`range-rules`, the range of `(real k (> 0))` is from the smallest binary64 number above 0
to `1e150`, so `(/ 1 k)` is a `real`, and the range of `(int n (> 0))` is from 1 to 10¹⁵⁰. A ratio
has no smallest value above a number, so for a ratio, the end of `(> c)` is c, as for `(>= c)`.

This rule exists so that every compiler works out the same range for each expression.

```{rule} range-rules
Where the table below lists several ranges for an expression, its range is the part that they
share. Every range is clamped to the number limit, as the values of the expression are
({numref}`number-limit`): an end beyond it is replaced by the end of the number limit, 10¹⁵⁰ or
-10¹⁵⁰ for an int or a ratio, and `1e150` or `-1e150` for a real. The whole number limit is the
range from the lower end to the upper end of the number limit. Each end in the table that is worked
out from several ends is one call of the same function on those
ends, and is clamped once. The range of each expression is the following:

| Expression | Its range |
|---|---|
| a number known in the prove step | from the number to the number |
| the range of a type | the ends set by its comparisons: c for a `(>= c)` and a `(<= c)`, and for a `(> c)` and a `(< c)` the nearest value past c that the type holds, which is the next int for an int, the next binary64 number for a real, and c for a ratio. From lo to hi for a modular type `(modular T lo hi)`, and the end of the {term}`number limit` for a side with no bound ({numref}`number-limit`) |
| a read of a free container | the range of its type |
| a read of a bound or const container | the range of its expression, and the range of the conditions of its declared type, each side with no bound left out. For a list, the same holds for the range of its items |
| a parameter, in its body | the range of its type ({numref}`check-bodies-once`), and for a parameter of an `fn` passed to a {term}`built-in` function, the range that {doc}`builtins` lists for it |
| a `let` name | the range of its value |
| the name of a `foreach` over a count X | from 0 to the upper end of the range of X, minus 1 |
| the name of a `foreach` over a list | the range of the items of the list |
| an item of a list | the range of the item type of the list |
| `(- A)` | from minus the upper end of A to minus its lower end |
| `(+ A B …)` | from the sum of the lower ends to the sum of the upper ends |
| `(- A B …)` | from the lower end of A minus the upper ends of the others to the upper end of A minus their lower ends |
| `(* A B …)` | the smallest and the largest of the products of one end of the range of each argument |
| `(/ A B)` | when the range of B does not hold 0, the smallest and the largest of the four quotients of the ends. When it holds 0, the whole number limit |
| `(mod A B)` | for two ints with the lower end of B above 0, from 0 to the upper end of B minus 1. Otherwise from the smaller of 0 and the lower end of B to the larger of 0 and the upper end of B |
| `(^ A B)` | when the lower end of A is above 0, or is 0 while the range of B holds no number below 0, the smallest and the largest of the four powers of the ends. When B is known in the prove step and is an int n, the smallest and the largest of the powers n of the ends of A, with 0 added when the range of A holds 0 and n is above 0, and the whole number limit when the range of A holds 0 and n is below 0. Otherwise the whole number limit |
| `(abs A)` | from 0 to the larger of minus the lower end and the upper end, when the range of A holds 0, and otherwise from the smaller to the larger of the absolute values of the ends |
| `(if C A B)`, `(or? A D)` | from the smaller of the lower ends to the larger of the upper ends. With C known in the prove step, the range of the branch taken. The range of each branch of an `if` is worked out with the ranges that {numref}`if-narrowing` sets, and a branch that never runs by that rule is left out |
| a call of a function declared with `func`, outside its own body, not folded | the range of its body worked out again with the range of each parameter being the range of its argument, and the range of its result type. This row sets only a range: the body is checked once |
| a call of a function inside its own body | the range of its result type |
| a call of another built-in function | the range that {doc}`builtins` lists for it |
| any other expression | the range of its type |
```

So `(map g (fn p (dist o p)))` is a `list[nonneg]` ({doc}`builtins`). The sum of the lower ends
in the row for `(+ A B …)` is worked out from several ends, so it is one call of `+` and is clamped
once.

With `(real k 1 (>= 0) (<= 10))`, the range of `(* 2 k)` is 0 to 20, and of `(- 5 k)`, -5 to 5. With
`(func clamped ((real x) (real lo) (real hi)) (min hi (max lo x)))`, `(clamped x 0 1)` has the range 0
to 1 whatever `x` is, by the row for a call.

This rule exists so that the prover knows the range of the items of a list whose items are not all known while compiling.

```{rule} list-item-ranges
The item type of a `(list-of …)` whose items are not all known in the prove step, and whose items
all have ranges, holds `(>= lo)` and `(<= hi)`, lo and hi being the smallest lower end and the
largest upper end of the items. An item that is `none` does not count.
```

So with `(nonneg j 1)`, the items of `{none 2 j}` that are not `none` are at least 0, and
`(list[nonneg] v (somes {none 2 j}))` compiles.

This rule exists to determine which expressions may result in `none`, and so which types must include `none`.

```{rule} may-evaluate-to-none
The type of an expression that is not folded, and whose arguments are all numbers, includes `none`
when the ranges of its arguments, each taken on its own, hold values at which the expression
evaluates to `none` by {numref}`expressions-that-evaluate-to-none`.
```

So with `(real k 1)`, `(/ 1 k)` is a `real|none`, and with `(real k 1 (>= 1))`, a `real`.

```{mtp-example}
; k is at least 1, so the prover proves that 1/k is never none
(real k 2 (>= 1) (<= 5))
(scene s (circle c (r (/ 1 k)) (fill #'teal')))
(canvas v (x -1.2) (y -1.2) (width 2.4) (height 2.4) s)
(slider size k (from 1) (to 5) (label 'k'))
```

This rule exists because an argument that is not a number has no range, so the prover decides whether such an expression may evaluate to `none` from the length of a list or the members of a group.

```{rule} none-without-ranges
The type of an expression that is not folded, that has an argument that is not a number, and that
{numref}`expressions-that-evaluate-to-none` lists, includes `none`, except in these cases:

| Expression | Its type does not include `none` when |
|---|---|
| `(choice xs)`, and `(min xs (key f))` and `(max xs (key f))` | the length of `xs` is known ({numref}`known-lengths`) and is above 0 |
| `(rand LO HI)` and `(rand-int LO HI)` | the ranges of LO and HI, each taken on its own, never put LO above HI |
| `(min …)` and `(max …)` without `key` | one of the items is a number, or a list whose length is known and is above 0 |
| `xs[i]`, an item of a list | the length n of `xs` is known ({numref}`known-lengths`), and the range of `i` lies within -n to n - 1 |
| `g[k]`, a member of a group by an int | the range of `k` lies within -n to n - 1, n being the number of members |
| `g[k]`, a member of a group by a {term}`string` | the type of `k` is a {term}`choice type` whose choices are all names of members of `g` |
```

So with `(int f 0 (>= 0) (<= 3))`, `xs[f]` on a bound list of four items is never `none`. With
`(type side string (one-of 'left' 'right'))` and a group `arms` whose members are named `left` and
`right`, `arms[s]` is never `none` for a `side` `s`.

This rule exists to specify when the prover counts a value as meeting a condition.

```{rule} constraint-proof
The prover counts a value as meeting a condition C of the type expected where the value is written
when one of these holds:

- The value is known in the prove step and meets C.
- The type of the value is a subtype of the expected type with C as its only condition ({numref}`subtypes`).
- C is a comparison `(OP c)`, with OP one of `>=`, `>`, `<=` and `<` and c a number, and the range of
  the value ({numref}`ranges`) lies inside it: its lower end is at least c for `(>= c)` and above c
  for `(> c)`, and its upper end is at most c for `(<= c)` and below c for `(< c)`.
```

So with `(real k 2 (>= 1) (<= 5))`, `(+ k 1)` meets `(> 0)`, since its range is 2 to 6.

This rule exists to specify what the compiler does with a value that the prover cannot count as meeting a condition, which depends on where the value is written.

```{rule} unproved-conditions
When the prover cannot count a value as meeting a condition C ({numref}`constraint-proof`), the
compiler does the following:

| The value | Then |
|---|---|
| a value known in the prove step | a compile error |
| a value known in a copy of a `foreach`, which breaks C there | a compile error, as with the copies written by hand |
| the value of a bound or const container | when the type of the container includes `none`, the container is `none` where its value breaks C, and the .mtpc holds a `check` for it ({numref}`prover-finds-ranges`). Otherwise a compile error |
| an argument of a call, or of `(M …)` or `(A …)` for a motif `M` or an animation `A` | a compile error |
| an argument of `(M\|none …)` for a motif or a variant `M` | the shape does not exist while the value breaks C ({numref}`exists-when`), as a `(circle\|none …)` does not while its `r` is below 0 |
| the body of a function declared with a result type R | when R includes `none`, a call evaluates to `none` where the value of the body breaks C, and the .mtpc holds a `check` for it. Otherwise a compile error |
| an item of a list `{X…}`, where the expected type is a list type and C is a condition of its item type | a compile error |
| a value that a writer writes, and that is known only while drawing | nothing: each write enforces C while drawing ({numref}`written-values`) |

The starting value of a free container is brought into its conditions as a value that a writer writes
({numref}`writes-to-conditions`).
```

So `(real k 5 (<= 3))` is a compile error. With `(real a 1)` and
`(func g (((real (>= 0)) x)) (* 2 x))`, `(g a)` is a compile error, and `(g (abs a))` is not. With
`(func[(real|none (>= 0))] h ((real x)) x)`, `(h a)` is `none` while `a` is below 0.

### Narrowing in an `if`

This rule exists so that the prover accepts a branch of an `if` that is safe only because of the test of the `if`.

```{rule} if-narrowing
A branch of an `if` is checked only for the values for which it runs. In `(if (OP N c) A B)`, where
N is a name whose range the prover works out, c is a number known in the prove step, and OP is one
of `=`, `!=`, `<`, `<=`, `>` and `>=`, the range of N in A is the part of its range for which the
comparison holds, and in B the part for which it fails. `(OP c N)` narrows as the comparison with N
first that holds for the same values. `(is X T)` narrows the range of X to the part of it in T in A,
and to the part outside T in B ({numref}`membership`). `(none? X)` and `(= X none)` narrow as
`(is X none)`, and `(some? X)` and `(!= X none)` narrow A as `(is X none)` narrows B, and B as it
narrows A. These conditions narrow through their own conditions C and D:

- `(and C D)` narrows A by C and by D, which both hold there, and does not narrow B.
- `(or C D)` narrows B by C and by D, which both fail there, and does not narrow A.
- `(not C)` narrows A as C narrows B, and B as C narrows A.

`cond` and `when` narrow through their {term}`rewrites <rewrite>` into `if` ({numref}`sugar-rewrites`).
No other condition narrows a range. With lo and hi the ends of the range of N:

- For an int N, the part in A is from the smallest to the largest of the ints from lo to hi for
  which the comparison holds, and the part in B is the same for the ints for which it fails.
- For a real N, a part in which N is at most c is from lo to the smaller of hi and c, and a part in
  which N is at least c is from the larger of lo and c to hi. A part in which N is below c is from
  lo to the smaller of hi and the largest binary64 number below c, and a part in which N is above c
  is from the larger of lo and the smallest binary64 number above c to hi. The part in which N is c is from c to c, and the part in which N
  is not c is the range of N with an end that equals c moved to the next binary64 number inside it.
- For a ratio N, a part in which N is below c, or at most c, is from lo to the smaller of hi and c,
  and a part in which N is above c, or at least c, is from the larger of lo and c to hi. The part in
  which N is c is from c to c, and the part in which N is not c is from lo to hi.
- When a part holds no int, for an int N, when its lower end is above its upper end, when lo
  and hi are both c in the part in which N is not c, or when c lies outside the range of N in the
  part in which N is c, the branch never runs, and the prover checks
  nothing in it.
```

So `(< c N)` narrows as `(> N c)`, and `(= c N)` as `(= N c)`. `(< N c)`, for an int N and an int c
from lo + 1 to hi, sets the upper end of the range in A to c - 1, and `(!= N c)` changes the range
only when c is lo or hi. The range of N in A does not hold 0 with `(> N 0)`, for a real N.

This rule exists to specify which reads of N get the narrowed range.

```{rule} narrowed-reads
The range of N changes only for the reads of N in A and in B that read the same declaration or
binding as the N of the condition. A name whose value is computed from N outside the `if` keeps its range. In an `if` inside A or B, the range of N is the part set by the outer
`if`.
```

For example, a `let` name whose value is computed from N outside the `if` keeps its range.

In the source below, the body of the `foreach` is checked for `k` from 0 to 59
({numref}`check-bodies-once`). So `k` in the second branch of `(if (= k 0) …)` is from 1 to 59,
and `@'dot-{(- k 1)}'` refers to one of the copies `dot-0` to `dot-58` ({numref}`names-from-values`).

```mtp
(int n 24 (>= 1) (<= 60))
(scene s
  (foreach k n
    (circle @'dot-{k}' (r 0.1)
      (pos (if (= k 0) [3 0] (* 0.9 @'dot-{(- k 1)}'.pos))))))
```

With `(real|none v 2)`, `(if (some? v) (* v 2) 0)` is a `real`, since `v` is not `none` in the first
branch.

With `(int k 1 (>= 0) (<= 5))`, `(if (< k 3) A B)` sets the range of `k` to 0 to 2 in A and to 3 to
5 in B, and `(if (> k 7) A B)` never runs A. With `(real x 1)`, `(if (> x 0) (sqrt x) 0)` is a
`real`, since `x` in the first branch is from the smallest binary64 number above 0 to `1e150`. In
`(if (> x 0) (/ 1 x) 0)`, `x` in the first branch has the same range, which does not hold 0, so
`(/ 1 x)` is a `real` there. In `(if (and (> k 0) (< k 3)) A B)`, `k` is from 1 to 2 in A and from 0
to 5 in B, since B runs for 0 and for 3 to 5. In `(if (or (< k 1) (> k 3)) A B)`, `k` is from 1 to 3
in B.


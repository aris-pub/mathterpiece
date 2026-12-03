(core)=
# Core and derived forms

On this page, every {term}`form` that the {term}`compiler` accepts is either a {term}`core form` or
{term}`syntactic sugar`. Each syntactic sugar form is defined as a {term}`rewrite` into core forms.
Every head, with its kind and the page that defines it, is listed in {doc}`heads`.



(core-kinds)=
## Kinds of form

The head of a form is its first item ({numref}`form-template`): `if` in `(if c a b)`, `circle` in
`(circle p (r 1))`. An item of a form is also called by its head, so `(r 1)` is an `r` item.

This rule exists so that the rewrite step can tell, for each form, whether it has to rewrite it.

```{rule} kinds-of-form
Every form is either syntactic sugar ({numref}`sugar-form`) or a core form, by the whole form and not
only its head.
```

So `(foreach ((a s) (b t)) …)` is sugar, and `(foreach a s …)` is core.

This rule exists to define which forms the rewrite step may rewrite, so that it never needs a value or a type, which the prove step works out only later.

```{rule} sugar-form
A form is syntactic sugar exactly when it can be rewritten into core forms without computing a value
or using a type. A rewrite may resolve a {term}`name` and read the text of what the name refers to,
since lexical scope is fixed by the text. Every other form is core, and is rewritten, if at all, in
the expand step ({numref}`compile-steps`).
```

This rule exists so that the compiler treats a built-in or a function of the standard library like any other function, with no form of its own.

```{rule} built-ins
A {term}`built-in` is a function, constant or type that every source has without declaring or
importing it. The {term}`standard library` is the set of files that come with mtp, imported like any
other file ({doc}`imports`). Neither adds a form: a call of either is a call, a core form.
```

By {numref}`declaration-names`, a declared function may take the name of a built-in function that is
not an operator: after `(func max ((real a) (real b)) b)`, `(max 1 2)` is 2.

The compiler rewrites every syntactic sugar form before the prove step ({numref}`compile-steps`), so
the {term}`prover` receives only core forms. The prover checks the {term}`body` of each `foreach`,
motif and animation only once, before any copies are made ({numref}`check-bodies-once`). At that point
the names of a `foreach` and the parameters of a motif or an animation have no value yet, so a form
whose rewrite would need one of their values is core ({numref}`names-from-values`).

(core-rewrites)=
## Rewrite rules

The {term}`parser` rewrites some syntactic sugar while it reads the source:
a prefixed form `H@X`, a {term}`name string` `@'…'`, an {term}`interpolated string` `f'…'`, a part
after a {term}`list` written in braces, `{…}[X]` ({numref}`parser-sugar`), and a head that ends with `_` ({numref}`unnamed-head`). Every
other syntactic sugar form is in the table of the rule below.

This rule exists so that every compiler rewrites each sugar form into the same core forms.

(rewrite-when)=
```{rule} sugar-rewrites
Each form in the first column of this table is syntactic sugar, and means exactly the core forms in the
second column, when the conditions in the third column hold. A syntactic sugar form whose conditions do not
hold is a {term}`compile error`. A rewrite may move text or copy it, and each name in the moved or
copied text refers to what it referred to where it was written. A rewrite may produce
syntactic sugar forms, which are rewritten in turn, until no syntactic sugar form is left. In the table, a name in capitals stands for any text that its row allows, and `…` after it for
any number of such texts.

| Written | Means exactly | Conditions |
|---|---|---|
| `N[A:B]`, `N[A:]`, `N[:B]` | `(slice N A B)`, `(slice N A N.length)`, `(slice N 0 B)` | `N` does not name a type |
| `N.A`, `N[X]`, where `N` does not name a type | `(. N 'A')`, `(. N X)`. A chain is rewritten from left to right: `p.pos.x` is `(. (. p 'pos') 'x')`, and `g[0].r` is `(. (. g 0) 'r')` | The name is written as an expression, as the target of a writer or as a head: `(marks.grid g …)` is `((. marks 'grid') g …)`. The name of a declaration is not rewritten |
| `T[X…]`, where `T` names a type | `(type-apply T X…)`: `list[int]` is `(type-apply list int)`, and `func[real real]` is `(type-apply func real real)` | |
| `T1\|T2…` | `(type-union T1 T2…)`: `real\|none` is `(type-union real none)` | |
| `T1&T2…` | `(type-intersect T1 T2…)`: `shape&positioned` is `(type-intersect shape positioned)` | |
| `{X…}` | `(list-of X…)`: `{0 1 2}` is `(list-of 0 1 2)` | |
| `[X Y]` | `(point-of X Y)`: `[0 1]` is `(point-of 0 1)` | Exactly two items |
| `(when C X)` | `(if C X none)` | Exactly two arguments |
| `(cond (C1 V1) MORE… (else V))`, `(cond (else V))` | `(if C1 V1 (cond MORE… (else V)))`, `V` | |
| `(and A B MORE…)`, `(and A)` | `(if A (and B MORE…) false)`, `A` | |
| `(or A B MORE…)`, `(or A)` | `(if A true (or B MORE…))`, `A` | |
| `(collect X XS BODY)`, `(collect X XS (where TEST) BODY)` | `(map XS (fn X BODY))`, `(map (where XS (fn X TEST)) (fn X BODY))` | X is a name |
| `(collect ((X XS)) ARGS… BODY)` | `(collect X XS ARGS… BODY)` | |
| `(collect ((X I XS)) ARGS… BODY)` | `(collect I (range 0 XS.length) ARGS… (let ((X XS[I])) BODY))`, where the `TEST` of a `(where TEST)` in `ARGS…` is read as `(let ((X XS[I])) TEST)` | X and I are names |
| `(collect (B1 B2 MORE…) ARGS… BODY)` | `(flattened (collect (B1) (collect (B2 MORE…) ARGS… BODY)))` | B1, B2 and each of MORE… is `(X XS)` or `(X I XS)` |
| `(jump V X)` | `(move V (to X) (duration 0))` | Exactly two arguments |
| `(move V (from F) ARGS…)` | `(in-order (jump V F) (move V ARGS…))` | A `(move …)` has no `from` of its own: it starts from the current value of `V` |
| `(palette N (M C)…)` | `(record N (color M C)…)` | Each item is `(M C)` |
| `(parametric N XS F ARGS…)` | `(polyline N (points (map XS F)) ARGS…)`: the polyline through the points of the curve `F` at the values of `XS`, in order | `F` is a `curve` ({numref}`the-types`), and `XS` a list of reals |
| `(pos [X Y])`, `(pos free@[X Y])` | `(x X) (y Y)`, `(x free@X) (y free@Y)` | |
| `(pos P)`, `(pos free@P)` | `(x (. P 0)) (y (. P 1))`, `(x free@(. P 0)) (y free@(. P 1))` | `P` is not written `[X Y]`, and holds no call of `rand`, `rand-int`, `choice` or `shuffled` |
| `(foreach ((N1 S1) (N2 S2) MORE…) ITEMS…)`, `(foreach ((N S)) ITEMS…)` | `(foreach N1 S1 (foreach ((N2 S2) MORE…) ITEMS…))`, `(foreach N S ITEMS…)` | The names are all different |
| `(wait T)`, in a movement group | `(move none (duration T))` | |
| `(animation N (P…) A B MORE…)` | `(animation N (P…) (in-order A B MORE…))` | |
| `(in-order ARGS… ITEMS…)`, `(at-once ARGS… ITEMS…)` | `(with-lag ARGS… ITEMS…)`, with `(lag 1)` for `in-order`, or `(lag 0)` for `at-once`, added to its `(defaults …)`, which is added when it has none | Its `(defaults …)` has no `lag` |
| `(on-drag S S.pos ITEMS…)`, `(on-drag S S.x ITEMS…)`, `(on-drag S S.y ITEMS…)` | `(on-drag S (as P) (move S.pos (to P) (duration 0)) ITEMS…)`, `(on-drag S (as P) (move S.x (to P.x) (duration 0)) ITEMS…)`, `(on-drag S (as P) (move S.y (to P.y) (duration 0)) ITEMS…)` | `P` is a name that the source does not use ({numref}`pointer-binding`) |
| `(on-drag S S.shift ITEMS…)`, `(on-drag S S.shift-x ITEMS…)`, `(on-drag S S.shift-y ITEMS…)` | `(on-drag S (as P) (move S.shift (to P) (duration 0)) ITEMS…)`, `(on-drag S (as P) (move S.shift-x (to P.x) (duration 0)) ITEMS…)`, `(on-drag S (as P) (move S.shift-y (to P.y) (duration 0)) ITEMS…)` | `P` is a name that the source does not use |
| `(on-pointermove T ITEMS…)`, where `T` is a target | `(on-pointermove (as P) (move T (to P) (duration 0)) ITEMS…)` | `P` is a name that the source does not use |
```

So `(parametric p (range -2 2 (num 361)) (fn t [t (* t t)]) (stroke #'teal'))` is the parabola
through 361 points from [-2 4] to [2 4], and `(parametric p (range 0 1 (num 50)) f)` draws a
declared function `f`.

`(collect x xs (where (> x 0)) (^ x 2))` is the list of the squares of the positive items of `xs`,
as {x² | x ∈ xs, x > 0}. `(collect ((x xs) (y ys)) (where (!= x y)) (* x y))` is the list of the
products of every item of `xs` with every item of `ys` that differs from it, the items of `xs` outermost.
`(collect ((x i xs)) (* i x))` multiplies each item by its index, and `(collect ((x i xs)) (+ x ys[i]))`
adds the items of two lists of one length, pair by pair. `xs[1:3]` is `(slice xs 1 3)`, the items at the
indices 1 and 2, `xs[2:]` all the items from index 2, and `xs[:-1]` all but the last.

Since a copied random call is a {term}`site` of its own ({numref}`random-site`),
`(pos (choice corners))` would draw `x` and `y` at two sites, so it is an error. A body `let` holds
the point once: in `(let ((q (choice corners))) (circle c (pos q)))`, `(pos q)` is `(x (. q 0)) (y (. q 1))`, which
reads one value.

:::{admonition} Code differs
:class: note
The parser does not read `T1&T2…`: `(func f ((shape&positioned p)) 1)` is the syntax error "a name
holds only ASCII letters, digits and hyphens" (mathterpiece/parse.py). The grammar
(docs/spec/mtp.lark) has no `&` either. Bead mtp-rk1i.1.
:::

So a qualified name as the target of an `on-drag` is the position of the dragged shape, its `x` or its
`y`, and any other name there is a compile error: `(on-drag p k)` must be written with a
`(move …)`, such as `(on-drag p (as ptr) (move k (to ptr.x)))`.

### Copies with `like`

This rule exists to specify exactly which items the compiler copies for a `(like …)`.

```{rule} like-copies
`(K N (like M) ARGS…)` is syntactic sugar for `(K N ARGS… COPIED…)`, where `COPIED…` is each item of
the declaration of `M`, as written, whose head is not among those of `ARGS…`. The `(like …)` of `M`
is rewritten first, and a `(like …)` before any other rewrite of the declaration that holds it.
```

For example, after `(circle a (r 1) (fill #'red') (stroke #'black'))`, the form
`(circle b (like a) (r 2))` is syntactic sugar for `(circle b (r 2) (fill #'red') (stroke #'black'))`:
`b` has every item of `a` but its radius, and a radius of 2.

`M` is a plain name, and the form is one of these, or it is a {term}`compile error`:

- `K` is a shape head other than `group`, `row` and `column`, and `M` is a shape of kind `K`.
- `K` is a motif or a variant, and `M` is a `K`.
- `K` is `font`, and `M` is a font.
- `K` is `term`, and `M` is a term of the same formula whose `(term …)` form comes before.
- The form is a `move` or a `movement`, and `M` is a movement declared at the top level.
- `K` is a shape head or a motif, and `M` is a record. Then `COPIED…` holds, for each attribute `A`
  of `M` that `K` takes and that `ARGS…` does not have, the item `(A M.A)`, bound to the attribute of
  the record. An attribute of `M` that `K` does not take is left out.

So after `(record style (color fill #'red') (real stroke-width 1))`, `(circle_ (r 1) (like style))`
is `(circle_ (r 1) (fill style.fill) (stroke-width style.stroke-width))`, and writing to `style.fill`
changes the fill of every shape that has `(like style)`. A text with `(like style)` takes the same
two attributes. A circle with `(like M)` takes the `r` of a record `M` that has one, and a text does
not.

Two kinds of item are copied in a way of their own. The string of a text is copied too, though it
is a positional argument and has no head. A `(pos P)` of `M` sets both `x` and `y`, so when
`ARGS…` has exactly one of them, `COPIED…` holds the other, `(x (. P 0))` or `(y (. P 1))`.

Since `(like M)` copies the items that are written in the declaration of `M`, a copy does not get the defaults
of `M`'s collection: `(circle b (like a))` outside the group of `a` has only the items that are written in the declaration of `a`. When an attribute of `M` is bound, the same attribute of the copy is bound to the same expression: if the radius
of `M` is bound to `(* 2 k)`, so is the radius of the copy, and both update when `k` changes. When an attribute of `M`
is free, the same attribute of the copy is a different free attribute with the same starting value: with `(r free@2)`
in `M`, the copy's radius starts at 2, and a writer of `M`'s radius does not write to it. When `K` is a motif, the defaults of `M`, `pointer-events` among them, and its `clip` are items of it,
so `(like M)` copies them.

:::{admonition} Code differs
:class: note
The compiler accepts a `(clip …)` on a shape declared with a motif, but writes nothing of it in the
.mtpc: `_Lowerer.instance` (mathterpiece/middle/lower.py) never writes the clip. So `(like M)` has no
clip to copy. Beads mtp-08wd.50 and mtp-ydd4.7.20.
:::

### Dragging a group

This rule exists because a group has no position of its own, so a drag of a group needs a stated target.

```{rule} drag-group-shift
A group is dragged by its `shift`, `shift-x` or `shift-y`. In an `on-drag` whose
target is one of these, the name that `(as …)` binds is the `shift` at the press plus the pointer's
motion since, in the frame of the collection's own collection. A target that is the collection's
`pos`, `x` or `y` is a {term}`compile error`, "a group has no x of its own: drag its shift, as
(on-drag g g.shift)".
```

By {numref}`sugar-rewrites`, `(on-drag g g.shift)` is
`(on-drag g (as P) (move g.shift (to P) (duration 0)))`, with a name `P` that the source does not use.
No member is written to: the members are drawn in the frame of the group, so they move with it and keep
their own positions. `(on-drag g g.x)` is an error twice over: `g.x` of a group is the list of the
`x` of its members, and a drag writes one number.

:::{admonition} Code differs
:class: note
A drag of a group's `shift` follows the rule, but a drag of its `shift-x` or `shift-y` does not: for
`(on-drag g g.shift-x)`, `Drags.grab` (web/src/drag.ts) starts from the `pos` of the group, which a
group does not have, and the {term}`runtime` throws "no variable or attribute" at the press. Bead
mtp-67wi.
:::

### `foreach` over a count or a list whose length is known only while drawing

This rule exists so that the compiler handles a `foreach` over a count as a `foreach` over a range, with nothing else to specify.

```{rule} foreach-count
`(foreach N X ITEMS…)`, with `X` an {term}`int`, is `(foreach N (range 0 X) ITEMS…)`.
```

So the two spellings mean the same, at all times, and every rule about the second applies to the
first. The first is core, and not syntactic sugar, only because an int and a list are told apart by the type
of `X` ({numref}`sugar-form`).

This rule exists because the compiler must write out every copy of a `foreach` before the page opens, while the length of its list may change while drawing.

```{rule} foreach-bounded-length
A `foreach` over a list whose length is known only while drawing makes as many copies as the upper
bound of that length that the prover proves ({numref}`prover-finds-ranges`), and is a compile error
when no bound below the {term}`number limit` is proved. Copy k, from 0, is `none` while k is not below
the length. A copy that becomes `none` and comes back is the same object, with its attributes as
they were.
```

So with `(int n 3 (>= 0) (<= 5))` and a slider that writes to `n`, `(foreach k n …)` and
`(foreach k (range 0 n) …)` both make 5 copies, and copies 3 and 4 are `none` while `n` is 3. When `n` goes
back to 5, copies 3 and 4 come back as they were.

### The form `.`

This rule exists to specify what `(. X K)` evaluates to for each kind of `K`, since one form reads attributes, items and members.

```{rule} dot-name-part
In `(. X K)`, `K` is any expression. A string `K` chooses the attribute of `X` with that label, or the
member of the group `X` with that name. A number `K` chooses the item or the member at that index. A
`K` that chooses an attribute is known when compiling. A member named like an attribute of its group
is a compile error.
```

So `p.r` is `(. p 'r')`, the attribute `r` of a circle `p`, `(. g (concat 'shift-' 'x'))` is the
attribute `shift-x` of a group `g`, and with `(let ((k 1)) xs[k])`, `xs[k]` is item 1 of the list
`xs`. The text after a dot is a label and not a name, so it chooses the attribute or the member
even when another declaration or a binding has the same name: the attributes of a record, the terms of a
formula, and the members of a shape whose type is a motif. A palette is a record
({numref}`sugar-rewrites`), so with `(color yellow #'ffd700')` and
`(palette marks (yellow #'e6c200') (blue #'0072b2'))` at the top level, `marks.yellow` is the
attribute `yellow` of the record `marks`, and not the color `yellow`.

:::{admonition} Code differs
:class: note
A `K` that is not a string literal is read only as the name of a member: with a group `g`,
`(. g (concat 'shift-' 'x'))` is the error "the group has no member 'shift-x'" (`_Prover.member_by`
in mathterpiece/middle/prove.py). A member named like an attribute of its group, as
`(group g (circle shift-x (r 1)))`, compiles. Bead mtp-08wd.49.
:::

### A movement group written as a step

This rule exists to specify how the runtime plays a movement group inside another one.

```{rule} animation-step
A movement group inside another one is one step of it. It plays its members with its own `rounds`, and the
`(defaults …)` of the outer group do not apply inside it.
```

### Names built from values

This rule exists so that a source can declare and refer to names built from values, such as one name for each copy of a `foreach`.

```{rule} names-from-values
`(name S)`, with `S` a string, stands for the name that `S` spells: written as the name of a
declaration, it declares that name, and in an expression it is the object of that name declared
before it.
The prover proves, for every value of `S`, that such an object exists
and that its type is a subtype of the type expected there.
```

So `(name obj.name)` is `obj`.

For example, take this `foreach`:

```mtp
(circle d-0 (pos [0 0]) (r 1))
(foreach k (range 1 5)
  (let ((prev @'d-{(- k 1)}'))
    (circle @'d-{k}' (pos [k 0]) (r (/ prev.r 2)))))
```

Each circle has half the radius of the one before it, which `prev` names. The prover checks the
body once, for k from 1 to 4, so `prev` names one of `d-0` to `d-3`, each a circle that comes
before.

:::{admonition} Code differs
:class: note
The compiler checks a name built from values only while it writes the copies, and not for every
value of `S`:

- A `let` that binds such a name reads `none`. The example above compiles, and the `r` of `d-1` to
  `d-4` in the .mtpc reads the attribute `r` of `none`. Written in place of `prev`, the name works.
- The type is not checked: when `d-0` is a rect, `@'d-{(- k 1)}'.r` compiles, and reads an `r`
  that a rect does not have.
- A copy may declare a name that a declaration before it has, so `(circle @'d-{k}' …)` with `k`
  from 0 makes a second `d-0`.
- A name that names nothing is rejected by `_Lowerer._expr` (mathterpiece/middle/lower.py), in the
  expand step, and not by the prover.

Bead mtp-08wd.51.
:::

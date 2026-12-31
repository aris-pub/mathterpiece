# Compiled format

This page defines version 1 of the format of the {term}`.mtpc`: the parts of the file, and what each
part means. A compiler and a runtime that follow this page work together, whoever wrote each of them
({numref}`any-compiler-any-runtime`).

Two files go with this page:

- The schema
  [mtpc.schema.json](https://github.com/aris-pub/mathterpiece/blob/main/docs/spec/mtpc.schema.json)
  is part of this spec, and holds every rule of this page that a JSON schema can express
  ({numref}`schema-strength`).
- The file
  [example.mtpc](https://github.com/aris-pub/mathterpiece/blob/main/docs/spec/example.mtpc) is a
  complete .mtpc of the source at the end of this page.

In the listings of this page, t is the index of a type in `types`, `id` is the index of an entry in
`objects`, e is an expression, C is a container, V is a value, and s is a number of seconds.

## The file

This rule exists so that a program can read a .mtpc with any reader of JSON, and check it against
one schema.

```{rule} mtpc-json
A .mtpc is a JSON text in UTF-8 that matches the schema of its version. Its value is an object with
these members, and no others:

| Member | What it holds |
|---|---|
| `mtpc` | 1, the version of this spec that its compiler implements ({numref}`spec-version`) |
| `types` | the types that the rest of the file names ({numref}`mtpc-types`) |
| `defaults` | the containers that many entries share ({numref}`mtpc-defaults`) |
| `functions` | the functions that the runtime may call ({numref}`mtpc-functions`) |
| `objects` | the entries: the variables and the objects of the world model ({numref}`mtpc-objects`) |
```

This rule exists so that every part of the file can refer to a variable or an object by a number.

```{rule} mtpc-objects
`objects` holds one entry for each object that a declaration creates, except a function, and one for
each variable that is not an attribute of an object. A binding of a `let` whose body holds
declarations is such a variable. The id of an entry is its index in `objects`, counted from 0. Every
reference to an entry is its id, and an entry may refer to an entry that comes after it. The entries
come in the order of their declarations in the source, after the expand step
({numref}`compile-steps`). The entries of an imported file come right after the entry that is the
first to refer to one of them.
```

This rule exists so that a .mtpc holds no more than its page can use.

```{rule} mtpc-imported-declarations
A .mtpc holds, of the declarations that its source imports ({numref}`import-puts-in`), only those
that the source uses, directly or through other declarations.
```

## Types

This rule exists so that the runtime knows how to read each value, and which values each container
may hold.

```{rule} mtpc-types
`types` lists each type that the file names, once. The rest of the file writes a type as its index
in `types`, and a type inside another type is the index of a type that comes before it. A type that
the source declares with `type` is written as the type that it stands for. Each type is written as
its row states:

| Type | Written |
|---|---|
| `none`, `bool`, `string`, `color`, `point`, `int`, `ratio`, `real`, `complex` | its name, as a string |
| `rand-seed` | `"int"` |
| `list[T]` | `["list", t]` |
| `(modular T lo hi)` | `["modular", t, lo, hi]` |
| `(T C…)` | `["where", t, [c, …]]`, each c a condition ({numref}`mtpc-conditions`) |
| a union | `["union", t, t, …]`, with no member that is a union or a subtype of another member |
| `func[T1 … Tn R]` | `["function", [t, …], t]`, the last t the type R |
| a type of objects | `["object", K]`, with K the class of the type ({numref}`mtpc-classes`) |
```

This rule exists so that the runtime can bring a written value into the conditions of its target.

```{rule} mtpc-conditions
A condition ({numref}`constraints`) is written as `[OP, c]`, with OP one of `">="`, `">"`, `"<="` and
`"<"`, as `["length", n]`, or as `["one-of", [v, …]]`. The c and each v are values of the type that
has the condition, written by {numref}`mtpc-values`. A {term}`known length` is written as a
`["length", n]`.
```

This rule exists so that the runtime can work out whether an object is in a type without knowing
what the source declares.

```{rule} mtpc-classes
A class is a string that stands for one type of objects: a kind of object, a motif, a variant, an
animation, or an interface. The compiler chooses the string, a different one for each such type.
`classes` of an entry lists the class of each type in `types` that holds the object. An object is in
the type `["object", K]` exactly when K is one of its classes.
```

So the text of a class has no meaning of its own. In the example at the end of this page, the circles
have the class `circle`, since the type of the attribute `face` names it. The shape `d1` has no class,
since no type of the file names the motif `dot`.

## Values

This rule exists so that every value has one way of being written, which its type tells the runtime
how to read.

```{rule} mtpc-values
A value is written as JSON, by the type that is written with it:

| Type | Written |
|---|---|
| `none` | `null` |
| `bool`, `string` | a JSON bool, a JSON string |
| `int` | a number when its absolute value is below 2⁵³, and otherwise a string of its decimal digits, with `-` before them when it is negative |
| `ratio` | `[numerator, denominator]` in lowest terms, each written as an int, the denominator above 0 |
| `real` | a number |
| `complex` | `[re, im]` |
| `point` | `[x, y]` |
| `color` | `[r, g, b, a]`, its channels ({numref}`color-channel-values`), or `[r, g, b, a, r, g, b, a]`, the light value and then the dark value, when the two differ ({numref}`light-and-dark-values`) |
| `list[T]` | an array of values of type T |
| `(modular T lo hi)`, `(T C…)` | as a value of T |
| a union of `none` and one other type | `null` for `none`, and otherwise as a value of the other type |
| a union with two members or more besides `none` | `null` for `none`, and otherwise `[i, v]`, with i the index of the member in the union, counted from 0 with `none` included, and v the value written as a value of that member |
| a type of objects | the id of the object |
| an {term}`interface`, for a value that is no object | `[t, v]`, with t the type of the value and v the value written as a value of t |
```

So with `(var p positioned [0 7])`, the value of `p` is written as `[t, [0, 7]]`, with t the index of
`"point"` in `types`, since the type `positioned` holds points as well as shapes.

No value is a function, since no container holds one ({numref}`function-types`). An expression may
still evaluate to a function ({numref}`mtpc-expressions`).

## Containers

This rule exists so that the runtime knows, for each container, whether a writer may write to it and
how its value is computed.

```{rule} mtpc-containers
A container is written as an object with its type and one more member, which its row names:

| Container | Written |
|---|---|
| free, with a starting value known when compiling | `{"type": t, "free": V}` |
| free, with any other starting value | `{"type": t, "free-from": e}` |
| const, with a value known when compiling | `{"type": t, "const": V}` |
| any other const container | `{"type": t, "const-from": e}` |
| bound | `{"type": t, "bound": e}` |

The type is the declared type of the container, with its conditions, and with `none` when the
container may hold `none` ({numref}`unproved-conditions`). The runtime evaluates the e of a
`free-from` and of a `const-from` once, when it builds the live model. A container also has `"doc"`,
the text of its {term}`docstring`, when its declaration has one and is not an entry of its own.
```

So the container of `(real k 1 (>= 0) (<= 3))` is `{"type": t, "free": 1}`, with t the index of
`["where", t, [[">=", 0], ["<=", 3]]]`. The runtime works out which containers an expression reads
from the expression itself, so the file does not list them ({numref}`dependencies`).

This rule exists so that the runtime never computes a value that the compiler has already computed.

```{rule} mtpc-folded
An expression known when compiling ({numref}`known-when-compiling`) is written as `["value", t, V]`,
or as `["object", t, id]` when it evaluates to an object. The bound form holds no expression known
when compiling: such a container is const ({numref}`variables`).
```

## Expressions

This rule exists so that the runtime can turn each expression into a function once, when the .mtpc
loads.

```{rule} mtpc-expressions
An expression is an array: the string that names its form, the index of its type, and its parts. The
type is the type that the {term}`prover` worked out, so it includes `none` exactly when the
expression may evaluate to `none`. Each expression is written as its row states, after the rewrites
of {numref}`sugar-rewrites`:

| Expression | Written |
|---|---|
| a value known when compiling | `["value", t, V]` |
| a read of a variable | `["read", t, id, null]` |
| a read of an attribute A of the object `id` | `["read", t, id, "A"]` |
| an object, named by the source | `["object", t, id]` |
| a parameter, a `let` name, or the name of an `(as N)` | `["local", t, "N"]` |
| `(let ((N e) …) B)` | `["let", t, [["N", e], …], e]` |
| `(if C A B)` | `["if", t, e, e, e]` |
| `(or? X D)` | `["or?", t, e, e]` |
| `(list-of X…)` | `["list", t, e, …]` |
| `(point-of X Y)` | `["point", t, e, e]` |
| an interpolated string | `["text", t, [part, …]]`, each part a string, or `[e, "F"]` with F the {term}`format spec`, `""` when it has none |
| `(rec …)` | `["rec", t, [class, …], {"A": C, …}]`, each C const or bound |
| `(. X K)`, for an X that is not one object known when compiling | `["part", t, e, "A"]` for an attribute, a member or a channel named by a string A known when compiling, and `["part", t, e, e]` for every other K |
| a spread `g.A` ({numref}`spreads`) | `["spread", t, e, "A"]` |
| `(is X T)` | `["is", t, e, t]`, the last t the type T |
| a value that the prover cannot prove to be in the type t without `none` | `["check", t, e]`: the value of e when it is in t, and `none` otherwise |
| a number that goes into a modular type | `["wrap", t, e]`, with t the modular type ({numref}`modular-types`), or the union of it and `none` when e may evaluate to `none` |
| a `func`, or a built-in function, as a value | `["function", t, i]`, with i the index of one entry of it in `functions`, the same for every reference, or `["function", t, "F"]`, with F its name in {doc}`builtins` |
| `(fn PARAMS B)` | `["fn", t, [["N", t], …], e]` |
| a call | {numref}`mtpc-calls` |
| a random value | {numref}`mtpc-random-values` |
| a movement | {numref}`mtpc-movements` |
```

So `(name S)` with a string S known only while drawing is written as a chain of `if` expressions, one
for each name that S may spell ({numref}`names-from-values`), and a call of a `colormap` as the
expression of {numref}`colormap-colors`.

This rule exists so that a name in an expression always means one binding.

```{rule} mtpc-locals
A `["local", t, "N"]` reads the nearest binding of N around it: a `let`, the parameters of an `fn`
or of an entry of `functions`, or the `"as"` of a listener. Its t is the type of that binding, or a
type with only some of its members where an `is` around it leaves only those. No expression binds a name that a binding
around it already binds.
```

This rule exists so that the runtime knows which function each call calls, and with which arguments.

```{rule} mtpc-calls
A call is written `["call", t, F, [e, …], {"N": e, …}]`. F is the name of a built-in function, the
index of an entry of `functions`, or an expression that evaluates to a function. The array holds the
positional arguments, in order. The object holds the named arguments, and is empty when there are
none. A call of an entry of `functions` has every argument, the defaults included.
```

So `(square k)` is `["call", t, 0, [["read", t, 0, null]], {}]`, and `(range 0 5 (num 3))` is a call
with two positional arguments and the named argument `num`.

This rule exists so that every runtime computes each random value from the same seed and site.

```{rule} mtpc-random-values
A call of `rand`, `rand-int`, `choice` or `shuffled` is written
`["random", t, "F", site, [id, attr], [e, …]]`. F is the name of the function, site is the
{term}`site` of the call ({numref}`random-site`), `[id, attr]` is the container that is the seed of
the call ({numref}`mtpc-targets`), and the last array holds the arguments but the seed. A call that
reads the parameters of the functions around it has one more array after that one, `[e, …]`, with an
expression for the value of each parameter, in the order of {numref}`random-in-function`. The runtime
computes the value by {numref}`random-values` and {numref}`random-in-function`.
```

So the `(rand-int 0 1)` of `(fn k (rand-int 0 1))` is written
`["random", t, "rand-int", 0, [id, null], [["value", t, 0], ["value", t, 1]], [["local", t, "k"]]]`,
with id the entry of the seed. Every place of the file that holds the body of one function has the same
site.

This rule exists so that the runtime can convert each point that an expression reads.

```{rule} mtpc-frames
An expression is written in the entry that holds it, and in each entry reached from that one through
`parent` ({numref}`mtpc-entries`). A container that is an attribute is written in the same entries. The
frames of the expression and of the container ({numref}`point-reads`) are the frames of the scene, the
groups and the shapes of kind `motif` among those entries, and the frame of a shape that holds the
expression or the container itself. The value of a target ({numref}`mtpc-targets`) is written in the
file as the source has it, and the runtime converts it ({numref}`point-writes`).
```

So the file holds no matrix and no frame beside the attributes `shift-x`, `shift-y`, `rotate`,
`scale-x` and `scale-y`.

## Entries

This rule exists to list the members that every entry has.

```{rule} mtpc-entries
Every entry has these members, and the members of its kind ({numref}`mtpc-kinds`):

| Member | What it holds |
|---|---|
| `kind` | the kind of the entry, a string |
| `name` | the string of its name, or `null` for an entry with no name |
| `full-name` | the name that a page uses for the entry, or `null` for an entry with no name. It is the qualified name of the entry, with the name of its file first for an imported declaration |
| `classes` | its classes ({numref}`mtpc-classes`) |
| `parent` | the id of the entry whose body, whose `(clip …)` or whose `(let …)` holds the declaration of the entry, and `null` at the top level |
| `attrs` | its attributes, each a container ({numref}`mtpc-attributes`) |
| `exists`, only on some entries | {numref}`mtpc-exists` |
| `doc`, only with a docstring | the text of its {term}`docstring` |
```

So `<mtp-canvas model="m" name="v">` places the entry of kind `canvas` whose `full-name` is `v`
({numref}`component-elements`). The parent of a term is the term that holds it, or its formula, and
the parent of a listener is its view.

This rule exists so that the runtime reads every attribute from the file, and has no table of
defaults of its own.

```{rule} mtpc-attributes
`attrs` of an entry holds a container for each attribute of the entry, under the label of the
attribute. The attributes are the arguments with a value in the signature of the kind, the `value` of
a text and of a readout, the `tex` of a formula and of a term, the parameters of a motif or a
variant, and the variables and the named shapes declared in the body of the entry. An attribute left
out of `attrs` has its container in `defaults` ({numref}`mtpc-defaults`).

`attrs` holds none of these, which the runtime works out: `name`, `members`, `pos`, `shift`, the `x`
and the `y` of a shape whose position is worked out from its points ({numref}`positions`), and the
`step` and the `playing` of a play or a stepper ({numref}`step-read`). A canvas that draws its fitted
box ({numref}`canvas-fit`) has no `x`, `y`, `width` and `height`.
```

This rule exists so that a container that many entries have is written once, which keeps the file
small.

```{rule} mtpc-defaults
`defaults` maps a kind of entry to an object that maps the label of an attribute to a container. An
entry of that kind whose `attrs` does not hold the attribute has a container of its own that is a copy
of that one. `defaults` holds only attributes that every entry of the kind has.
```

This rule exists so that a shape, a term or a copy of a `foreach` can stop existing while the page
is open.

```{rule} mtpc-exists
`exists` is a const or bound container of type `bool`. An entry has one when an `exists-when` names it
({numref}`exists-when`, {numref}`term-exists`), when it is made by a copy of a `foreach` whose
number of copies is known only while drawing ({numref}`foreach-bounded-length`), or when it is a
shape declared `H|none` with an attribute that may evaluate to `none`
({numref}`none-only-where-allowed`). The container is false while the test of the `exists-when` is
false, the copy does not exist, or such an attribute evaluates to `none`. Every read of the entry
or of one of its attributes evaluates to `none` while `exists` is false, and the runtime makes no write
to the entry and triggers nothing by it.
```

This rule exists to list what each kind of entry holds beside the members of every entry.

```{rule} mtpc-kinds
The kind of an entry is `variable`, `scene`, `record`, `font`, `formula`, `term`, `movement`, the kind
of a shape, or the head of the declaration of a component or a listener. A shape declared with a motif
has the kind `motif`, and a shape declared with a variant has the kind of the shape of the variant.
These kinds have members of their own:

| Kind | Its own members |
|---|---|
| `variable` | `value`: its container |
| `scene` | `members`: the ids of its members, in the order in which the runtime draws them ({numref}`members`) |
| `group`, `row`, `column`, `motif` | `members`, as for the scene, and for a `motif` the shapes of its body. `clip`: the id of the shape of its `(clip …)`, or `null` |
| `formula` | `terms`: the ids of its terms, in the order of its `tex` |
| `term` | `replaces`: `true` when its `(term N S …)` has a string S, so that the runtime shows its `tex` in place of the marked text, and `false` otherwise ({numref}`term-text`) |
| `movement` | `value`: its movement, an expression ({numref}`mtpc-movements`) |
| `canvas` | `items`: the expressions whose values it draws, in order. `zoom`: `[LO, HI]`, and `[1, 1]` when the source has none |
| `display` | `formula`: an expression that evaluates to a formula |
| a control | {numref}`mtpc-controls` |
| a listener | {numref}`mtpc-listeners` |
```

This rule exists to list what each control holds.

```{rule} mtpc-controls
Every control has `priority` and `guards` ({numref}`mtpc-writers`), `views`, the ids of the views of its
`(in …)`, in order, and `canvases`, the ids of the canvases that show a container to which the control
writes ({numref}`controls-before-ready`). A control also has the members of its row:

| Kind | Its own members |
|---|---|
| a jumper other than a range slider | `target`: a target ({numref}`mtpc-targets`) |
| `range-slider` | `low` and `high`: its two targets |
| `select`, `multi-select` | `options`: one object for each option, in order, with `value`, a container, `label`, a container or `null`, and `exists` for an option made by a copy of a `foreach`, as for an entry ({numref}`mtpc-exists`) |
| a mover | `effect`: its movement, an expression |
| `play` | `labels`: the strings of its `(labels …)`, in order |
```

This rule exists to list what each listener holds.

```{rule} mtpc-listeners
Every listener has `movement`, its movement, an expression. A listener other than `on-view`,
`on-ready`, `on-live` and `on-quiet` has `source`, the id of its source, or `null` for an
`on-pointermove` or an `on-click` without one. A listener other than `on-show` and `on-hide` has
`priority` and `guards` ({numref}`mtpc-writers`). A listener of {numref}`listener-signatures` has
`as`, the name N of its `(as N)`, or `null`. The movement reads the position of the pointer as the
binding N ({numref}`pointer-binding`).
```

## Writers and movements

This rule exists so that the runtime can decide each write by priority and limit it by its guards.

```{rule} mtpc-writers
`priority` of a writer is the int of its `(priority n)`, or `null`, and the priority is then the
default of the writer ({numref}`priorities`, {numref}`default-priorities`). `guards` lists its guards
({numref}`writer-guards`), each written `{"container": [id, attr, key…], "op": OP, "limit": e}`, with OP
one of `">="`, `">"`, `"<="` and `"<"`. A guard made by a copy of a `foreach` also has `exists`, as an
entry has ({numref}`mtpc-exists`), and limits nothing while it is false.
```

This rule exists so that the runtime knows each container to which a write goes.

```{rule} mtpc-targets
A target is a list of one or more `[id, attr, key…]`, each a container or a part of the value that a
container holds. The attr is `null` for a variable, and otherwise the label of an attribute. Each key
is the index of an item, or the label of a part of a primitive, such as `"x"`. The runtime writes to a
part by putting a new value, with only that part changed, into the container, and makes no write when
there is no such item. A spread is written as the list of the containers that it stands for, in the
order of {numref}`group-target-start`, and `pos` and `shift` are written as attributes
({numref}`target-containers`).
```

So `k` is `[[0, null]]`, `c.pos` is `[[id, "pos"]]`, and the y of the first point of a polyline `p` is
`[[id, "points", 0, "y"]]`.

This rule exists so that the runtime can execute each movement as the rules of {doc}`time` state it.

```{rule} mtpc-movements
A movement made by `(movement …)` or `(move …)` is written `["move", t, M]`, and a movement group
`["with-lag", t, G]`, with the members below. A `null` stands for an argument that the source does
not have, and {numref}`movement-defaults` then sets its value.

| Member | What it holds |
|---|---|
| `classes` of M and of G | the classes of the movement ({numref}`mtpc-classes`) |
| `target` of M | a target ({numref}`mtpc-targets`), or `null` for a movement to `none` |
| `to`, `ease` and `path` of M | an expression, or `null` |
| `duration` of M | s, or `null` |
| `lag` of M and of G | a number, or `null` |
| `rounds` of G | the number of rounds, or `null` for rounds without end |
| `defaults` of G | `{"duration": s, "ease": e, "lag": n}`, the arguments of its `(defaults …)`, each `null` when it has none |
| `members` of G | its members, in order, each an expression that evaluates to a movement or to `none` |
```

So `(when t (move …))` as a member is an `["if", …]` expression, and the name of a declared movement is
an `["object", t, id]`. A member made by a copy of a `foreach` whose number of copies is known only
while drawing is an `["if", …]` that is `none` while the copy does not exist.

## Functions

This rule exists so that the runtime can call each function that the compiler could not fold.

```{rule} mtpc-functions
`functions` lists each function declared with `func` or `colormap` that an expression of the file
calls or names, in the order of the source. Each is written
`{"name": "N", "params": [["N", t], …], "result": t, "body": e}`, and has `"doc"` when the function has
a docstring. The body may call the function itself ({numref}`call-depth-proof`).

When the movement of a function that calls itself writes to a shape given by a parameter, or has a
duration, a lag or rounds given by a parameter, the function has one entry for each combination of
shapes and of these times with which it is called. When the function lasts a different time with
another number of steps, it has one entry for each step instead. When a function written with `fn` is
passed to a function that calls itself, and reads parameters of the functions around it, the entry
has one more parameter for each of these, after its own. More than 1,000,000 entries for one function
are a compile error.
```

## A complete example

This source uses most parts of the format:

```{literalinclude} example.mtp
:language: mtp
```

This is its .mtpc. The type of each expression is the second item of its array, an index in `types`:

```{literalinclude} example.mtpc
:language: json
```

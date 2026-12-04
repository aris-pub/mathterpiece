(data-model)=
# Data model

This page defines what the compiler builds from a source and the runtime holds in memory and
manipulates: values, variables and attributes. A {term}`value` is a
{term}`primitive` or an {term}`object`. Variables and attributes are
{term}`containers <container>`: each holds one value.
The expressions that the parser produces, {term}`literals <literal>` among them, are defined in {doc}`grammar`.

```{diagram} values-containers-types
:file: diagrams/values-containers-types.svg
:max-width: 44rem

Which expressions result in primitives and which in objects, and which values a container holds.
```

The kinds of {term}`expression` are defined in {doc}`grammar` ({numref}`kinds-of-expression`). Evaluating
each kind results in the following.

A literal evaluates to a primitive. A name refers to a type, a variable, an object or a binding,
and evaluates to what it refers to.

Evaluating a compound results in one of these: a primitive, a type, an object or an attribute
that already exists, or a new object. The only compounds that result in a new object are those
with the heads `fn`, `rec`, `move` and `with-lag`, and `(A …)` for an animation `A`. No writer can write
to that new object: every attribute of a record that results from `rec` is bound or const, and no writer
may write to an attribute of a function or of a movement ({numref}`functions`, {numref}`records`,
{numref}`writable-targets`). So evaluating a compound never writes to a variable or an
attribute, and never creates a variable or an object that a writer can write to.

A declaration creates something new in the model: a variable, a type or an object. An `import` is
a declaration too: it makes the names of another file usable.

A {term}`clause` has no result of its own, and neither has a `let` or a `foreach` written in a body ({doc}`grammar`).

## Primitives

This rule exists to define the primitives, which the rest of the spec tells apart from objects.

```{rule} values
A primitive is a value that never changes and has no identity: two equal primitives are the same
value. The primitives are the numbers, the bools, the strings, the colors, the points, the lists and
`none`.
```

Each of these evaluates to a primitive:

| Written | The value | Its type |
|---|---|---|
| `3` | the number 3 | `int` |
| `(+ 1 2)` | the number 3, the same value as `3` | `int` |
| `2.5` | the number 2.5 | `real` |
| `'hi'` | the string hi | `string` |
| `true` | true | `bool` |
| `{1 2 3}` | the list of 1, 2 and 3 | `list[int]` |
| `[0 1]` | the point at x 0 and y 1 | `point` |
| `none` | `none` | `none` |

Numbers, bools, strings and `none` are written as literals. Colors, lists and points result from
compounds: `(color-of S)` evaluates to the color that the string `S` names ({numref}`color-literals`), `(list-of X…)` evaluates to the list of the values of its items, in order, and
`(point-of X Y)` evaluates to the point with the coordinates `X` and `Y` ({numref}`lists` states how
they are written). Since a primitive never
changes, nothing writes to one: a writer writes to a variable or an attribute, which then holds a
different value. When a slider writes 2 to the variable `a` of `(real a 1)`, `a` holds 2, and 1 is still 1.

## Variables

This rule exists to define the three kinds of variable, which decide what a writer may write to and what the runtime computes again.

```{rule} variables
A variable is a named holder of one value, and is free, bound or const. A free variable holds its
value until a writer writes a new one, and a bound variable always holds the value of its
expression. A const variable rejects every attempted write. A variable whose expression is written
`const@X` is const ({numref}`const-value`), and so is a variable whose expression is known when
compiling ({numref}`known-when-compiling`) and reads const containers, or the built-in constants
({numref}`constants`), and no other container. Any other variable whose expression reads another
variable is bound. A variable whose expression is written with `free@` is free, and so is every other
variable. A variable with no name is a {term}`compile error`.
```

For example:

| Declared | What the variable is |
|---|---|
| `(real a 1)` | free: it holds 1 when the page opens, and a slider or a movement may write to it |
| `(real b (* 2 a))` | bound: it always holds twice the value of `a`, and updates when `a` changes |
| `(real c const@3)` | const: it holds 3, and a slider that writes to it is a compile error |
| `(real d (* 2 pi))` | const: its expression reads only the constant `pi` |
| `(real e const@a)` | const: it holds the value that `a` has when the page opens |
| `(real f (* 2 e))` | bound: it reads `e`, which is not known when compiling |
| `(real_ 1)` | a compile error: a variable has a name |

`(var NAME TYPE DEFAULT)` declares a variable that holds an object, with its declared type after its
name: `(var sel shape c)` declares a variable `sel` that holds a shape, at first the circle `c`. `var`
with a type of primitives, such as `(var p point [3 4])`, is a {term}`compile error`: such a variable
is declared with its type as the head, `(point p [3 4])`. A variable is not an object: it
has no attributes, only what it holds.

:::{admonition} Code differs
:class: note
The compiler accepts `(var NAME TYPE DEFAULT)`, but writes nothing of it in the .mtpc: `_Lowerer`
(mathterpiece/middle/lower.py) has no case for `var`, so each read of such a variable is `none`.
`(var p point [3 4])` compiles. Bead mtp-wppk.
:::

## Objects

This rule exists to define objects, which keep their identity while their attributes change.

```{rule} objects
An object is a value with an identity and attributes. Each attribute is like a variable: it holds one
value, and is free, bound or const. An object stays the same object while its attributes change.
Every object has the const attribute `name`, the string of its name or `none`. What the compiler and
the runtime do with an object beyond holding its attributes is its behavior:

| Object | Behavior |
|---|---|
| the scene and its shapes | drawn |
| formulas and their terms | typeset |
| views | laid out on the page |
| controls and listeners | trigger movements, when the reader acts |
| movements | executed: the runtime writes to their targets over time |
| functions | called |
| records | none |
```

:::{admonition} Code differs
:class: note
A movement and a record have no attribute `name`: with a movement `t`, `t.name` is the error "a
movement has no attribute 'name'". `f.name` of a function `f` compiles, but to a read of the part
`name` of the function value, with the type `real`, and it is not folded to `'f'`. Bead mtp-teu1.
:::

```{diagram} kinds-of-object
:file: diagrams/kinds-of-object.svg

The kinds of object, and what the compiler and the runtime do with each.
```

The objects are the scene and its shapes, the movements, the formulas and
their terms, the page objects (views, controls and listeners), the functions and the records. A shape whose
type is a motif or a variant is a shape like any other: only its type differs. It is not a
collection. Each shape declared in the body of a motif is a const attribute of every shape of that
motif, labelled with its name, and each variable declared in the body is an attribute of the same
kind, bound or const: with `(motif dot ((real size 1)) (circle c (r size)))` and `(dot d1)`, `d1.c`
holds the circle of `d1`, whose `name` is `'c'`. A movement group,
which `(with-lag …)` makes, is a movement that holds movements, as a group is a shape that holds shapes: each member is placed
in time by its own `lag`, the fraction of the member before it that has run when it starts, as each
member of a group is placed in space by its own position. `(in-order …)` is a movement group whose
members have the lag 1, so each starts when the one before it ends, and `(at-once …)` is one whose
members have the lag 0, so all start together. An animation is a template of movements, as
a motif is a template of shapes: with an animation `A`, `(A …)` creates an `A`, which is a movement. For example, in

```mtp
(real a 1 (>= 0) (<= 2))
(scene sc
  (circle c (r 1) (x (* 2 a)))
  (circle d (r 1) (x (* 2 a)))
  (circle_ (r 3)))
```

- `c` is an object with the attributes `r`, `x`, `y`, `fill` and the others of a circle. Its `r`
  is free, so a slider may write to `c.r`, and its `x` is bound to `(* 2 a)`.
- `c` and `d` are two objects, though they are declared with the same attributes. Writing to `c.r`
  leaves `d.r` as it is.
- The third circle has no name, and is an object all the same.
- `a` is a variable, not an object.
- `c.name` is the string `'c'`, and the `name` of the third circle is `none`.

A shape's frame, which places it in its collection, is not a value of its own: it is a set of the
shape's attributes with a joint meaning, `shift-x`, `shift-y`, `rotate`, `scale-x` and `scale-y`,
as `pos` is the joint meaning of `x` and `y`. `shift` is the joint meaning of `shift-x` and
`shift-y` in the same way. Each is free, bound or const on its own, so a slider
may write to `c.rotate` while `c.shift-x` is bound to an expression. There is no transform value. A frame
is reused through a group, whose frame applies to every member, through `(defaults …)`, or through
`(like …)`.

:::{admonition} Code differs
:class: note
A shape takes its frame by the attributes of the rule, but the compiler also gives every shape and
the scene the attributes `translate` and `transform`, and a source may read them: with a circle
`c`, `(point v c.translate)` compiles. Bead mtp-1vyc.
:::

## Identity

This rule exists so that the compiler and the runtime agree on when two values are the same object.

```{rule} identity
An object is the same object only as itself. Each declaration, each copy that a `foreach` makes, and
each evaluation of `(fn …)`, `(rec …)`, `(move …)`, `(with-lag …)` or `(A …)` for an animation `A`
creates an object of its own, however alike two such objects are.
```

So `[1 2]` written twice is one primitive, while `(circle c (r 1))` and `(circle d (r 1))` are two
objects, and so are the copies `c-0` and `c-1` of `(foreach k 2 (circle @'c-{k}' (r 1)))`.

An illustrator usually uses an object through its attributes, as `c.r` or `style.width`, and a
primitive by itself, as `3` or `'hi'`. A primitive may have attributes too: a point has `x` and `y`, which are also its attributes `0`
and `1`, and `mod` and `arg`, its distance from `[0 0]` and its angle in degrees, as a complex number
has, a color its channels `r`, `g`, `b` and `a`, a list and a string a `length`, and a complex number `re`,
`im`, `mod`, its modulus, and `arg`, its argument, an `angle` in degrees. Writing to `c.arg` puts into
the container a complex number, or a point, with the same modulus and the new argument. Each item of a list is an attribute whose label is its index, so `xs[0]` is an attribute
of `xs`. Reading an attribute of a primitive results in a primitive. Writing to one puts a new value into the
container that holds the primitive, and the old value does not change. Reading a channel of a color
that is known when compiling is a compile error when the light value and the dark value of the
color have different values in that channel ({numref}`light-and-dark-values`).

## Functions

This rule exists to define what a function is in the data model, and that it has no attribute that can change.

```{rule} functions
A function is an object whose only attribute is `name`, and whose behavior is to be called. `(func f …)`
declares one, and each evaluation of `(fn …)` creates a new one.
```

So `(func twice ((real x)) (* 2 x))` declares the function `twice`, whose `name` is `'twice'`, and
`(map xs (fn ((real x)) (* 2 x)))` passes a function with no name to `map`. No variable holds a
function ({numref}`function-types`), so `(var f func twice)` is a compile error. Since a function has
no attribute that a writer may write to, nothing is lost when `(fn …)` makes a new function each time
that it is evaluated.

## Records

This rule exists to define the record, an object that holds named values and is not drawn.

```{rule} records
A record is an object with only the attributes that it is declared with. `(record n …)` declares one,
and each evaluation of `(rec …)` creates a new one, whose attributes are all bound or const.
```

A font is a record: `(font serif (family 'serif') (style 'normal') (weight 400) (size 12))`
declares a record with the four attributes `family`, `style`, `weight` and `size`. A text applies
it with `(face serif)`. Every attribute of a font is bound to the page: it holds its declared value,
or the value that the page's CSS sets for it, so no writer may write to it.

For example, `(record style (real width 2 (>= 0) (<= 5)) (color ink #'navy'))` declares an object with
the two attributes `width` and `ink`, read as `style.width` and `style.ink`. Like any attribute,
`style.width` may be written to: `(slider s style.width (from 0) (to 5))` writes to it. A shape takes the attributes of a record as a style with
`(like style)` ({numref}`like-copies`). Unlike a shape, a record is not drawn, and the compiler does nothing with it beyond holding its
attributes.

`(rec …)` is to `(record …)` as `(fn …)` is to `(func …)`. Since every attribute of a record
that results from `(rec …)` is bound or const, no writer writes to it, and nothing is lost when `(rec …)` makes a new record
each time that it is evaluated. So `(var s record (rec (real height k)))` declares a variable `s` that holds a record
whose `height` updates when `k` changes, and `(var s record (rec (real width 1)))` is a compile error, since
`width` is free.

:::{admonition} Code differs
:class: note
The compiler accepts `(rec …)`, but writes it in the .mtpc as a call of `none`: `_Lowerer._expr`
(mathterpiece/middle/lower.py) has no case for `rec`. A free attribute in a `(rec …)`, as in
`(var s record (rec (real width 1)))`, is not a compile error. Bead mtp-h732.
:::

(grammar)=
# Grammar

This page defines how the {term}`parser` puts the {term}`words <word>`, {term}`string`
{term}`literals <literal>` and other pieces of text of {doc}`lexical` together into the
{term}`expressions <expression>` that the parser produces, {term}`forms <form>` among them. It also defines the template
that every form follows, and the kinds of form that may be written in each {term}`body`. The
signatures of the forms, which list the arguments of each {term}`head`, are not part of this page.



## The grammar of the parser

The rules below and the definitions of {doc}`lexical` are one grammar, [mtp.lark](https://github.com/aris-pub/mathterpiece/blob/main/docs/spec/mtp.lark). An
alternative written `a -> free` puts its result in the tree under the name `free`, and `!` before
the name of a rule keeps the quoted text of that rule in the tree.

### Forms and sources

```{mtp-grammar} forms
```

This rule exists to define the form, from which the parser builds every source.

```{rule} forms
A form is `(`, any number of expressions (its items), then `)`. An expression is a form, a `[…]`, a
`{…}`, a word, a {term}`broadened type`, a string literal, a color string or an
{term}`interpolated string`. The first item is the form's head, which may end with `_`
({numref}`unnamed-head`). The form `()` has no items and no head.
```

So `(circle c (r 1))` is a form with three items, whose head is `circle` and whose third item is
the form `(r 1)`, and `(motif m () …)` holds the form `()`, an empty list of parameters.

```{mtp-grammar} file
```

This rule exists to specify what the parser accepts at the top level of a source.

```{rule} top-level-forms
A source is any number of forms, with {term}`whitespace` and {term}`comments <comment>` between them,
and nothing else.
```

This rule exists so that the parser can always tell where one item of a form ends and the next begins.

```{rule} adjacent-items
Within a form, a `[…]`, a `{…}` or brackets, two expressions are separated by whitespace or a
comment unless one of them is a form. More exactly, an expression that ends with a form's `)` may be
followed directly by any expression that does not start with `.` or `[`, and any other expression
may be followed directly only by a form.
```

So `(f a(b)c)` holds three items after `f`, and `(f 'a''b')` is an error.

### Lists and brackets

```{mtp-grammar} lists
```

This rule exists to specify how the parser reads a list and a point, which are written in brackets and not as forms.

```{rule} lists
A {term}`list` is written in braces, and is syntactic sugar for `(list-of …)` with the same
items. A point is written in square brackets with two items, and is sugar for
`(point-of …)` ({numref}`sugar-rewrites`). A `[` right after a list's `}` starts brackets holding
one expression.
```

So `{0 1}` is a list, `[0 1]` is a point, and `{a b c}[h]` is a list followed by brackets that hold
`h`.

This rule exists to specify how the parser reads an item or an attribute written after a name.

```{rule} name-brackets
A `[` right after a {term}`name` starts brackets holding one expression or more, or a slice: two
expressions with `:` between them, either of which may be left out. Brackets may follow brackets, and `.` and more
{term}`name parts <name part>` may follow them. A `[` after whitespace starts a point.
```

So `xs[0]`, `func[real real]` and `a[0].b[1]` are names with brackets, and `xs [0 1]` is the name
`xs` and the point `[0 1]`.

### Words

```{mtp-grammar} words
```

```{mtp-grammar} literals
```

This rule exists to specify how the parser reads a type written with `|`.

```{rule} broadened-types
A broadened type is two or more words joined by `|` with no whitespace, each a
name, a name with brackets, a number, a {term}`bool` literal or an {term}`operator <operator>`. It is
syntactic sugar for `(type-union …)` of its words ({numref}`sugar-rewrites`).
```

For example, `real|none` is a broadened type.

### Heads

```{mtp-grammar} heads
```

A {token}`mtp:head` is the head of a form that has no name: a name that ends with `_`, or a
broadened type whose last word is such a name. The `_` at the end of a head stands for the missing
name. {numref}`unnamed-head` defines its meaning.

### Strings

```{mtp-grammar} strings
```

A {token}`mtp:string` is a plain string or a {term}`TeX string`. An {term}`interpolated string`
and a {term}`name string` hold text and expressions in braces, each expression with an optional
{term}`format spec` after a colon, and a name string holds at least one expression.
{numref}`string-literals` and {numref}`interpolated-strings` list the characters and the escapes
inside each kind.

## The expressions after syntactic sugar is rewritten

This rule exists to list every kind of expression that the parser passes on, so that later steps have no other kind to handle.

```{rule} parser-expressions
After every syntactic sugar is rewritten ({numref}`parser-sugar`, {numref}`sugar-rewrites`), each
expression of a source is one of these:

| Expression | Written | Holds |
|---|---|---|
| form | `(…)` | its items, in order. The head of a compound or a declaration is a name, or a form that evaluates to a type |
| name | `p`, `real` | its text |
| string literal | `'…'`, `$'…'` | its text |
| {term}`int`, {term}`ratio`, {term}`real` or {term}`complex` literal | `3`, `1/3`, `2.5`, `1+2i` | the value ({numref}`number-literals`) |
| bool literal | `true`, `false` | the value |
| none | `none` | nothing |
```

An operator and the {term}`dot` are each a name with one name part ({numref}`literal-words`).

This rule exists to define which expressions are literals, which several later rules refer to.

```{rule} literals
A literal is a number literal, a string literal, `true`, `false` or `none`, and it evaluates to a
primitive.
```

{numref}`form-types` states the type of a literal. Values are
defined in {doc}`data-model`.

Each expression is a literal, a name or a form. Each form is a {term}`compound`, a declaration, a
{term}`clause`, or a `let` or a `foreach` written in a body, by its head and where it is written
({doc}`heads`). Each compound is a {term}`call` or a {term}`special form`. A call is a compound
whose head evaluates to a function, built-in or not, and a call of an operator is a call of a
built-in function. A special form is a compound that is not a call: its head determines how its parts
are evaluated ({doc}`evaluation`).

So `(+ 1 2)` and `(f x)` are calls, and `(if c a b)`, `(let ((k 2)) k)` and `(. p 'r')` are
special forms.

A clause, such as a named argument, `exists-when` in a scene or a formula, or a {term}`binding` and the
list that holds it, as `(k 2)` and `((k 2))` in `(let ((k 2)) …)`, is part of the form around it
and has no result of its own. The names of a `let` and of a `foreach`, and the parameters of a
function, a motif, a variant or an animation, are bindings ({numref}`declarations-and-bindings`).

The signature of each head lists which kinds of expression each of its arguments and its body
may hold ({ref}`signatures`, {numref}`contexts`). A `let` or a `foreach` written in a body is
replaced by its items, which may be of any kind that the body holds ({numref}`body-let-foreach`). A
`let` written in an argument holds one expression and is a special form.

```{diagram} kinds-of-expression
:file: diagrams/kinds-of-expression.svg
:max-width: 35rem

The six kinds of expression after syntactic sugar is rewritten. Compounds, declarations, clauses, and a `let` or a `foreach` written in a body are forms. Each compound is a call or a special form.
```

This rule exists so that every compiler turns each short spelling into the same form.

```{rule} parser-sugar
The parser produces each spelling on the left as the form on the right. The form has the position
of the first character of its spelling. A `(. X Y)` that follows a name string has the position of
its `.` or `[`.

| Written | Is the form |
|---|---|
| `H@X`, such as `r@1` | `(H X)`, such as `(r 1)` ({numref}`prefix-forms`) |
| `@'dot-{k}'` | `(name f'dot-{k}')` |
| `#'red'`, `#'#{h}'` | `(color-of f'red')`, `(color-of f'#{h}')` ({numref}`color-literals`) |
| `@'dot-{k}'.a.b` | `(. (. (name f'dot-{k}') 'a') 'b')` |
| `@'dot-{k}'[i]` | `(. (name f'dot-{k}') i)` |
| `{a b c}[h]` | `(. {a b c} h)` |
| `f'x = {x:.2f}!'` | `(concat 'x = ' (fmt x '.2f') '!')`. Each piece of text, as long as possible, is a string literal, each `{X}` is `(fmt X)`, and each `{X:S}` is `(fmt X 'S')`, in the order of the text |
```

This rule exists to specify the form that the parser makes from a head that ends with `_`.

```{rule} unnamed-head
When a form's head ends with `_`, the parser removes the `_` and puts `none` in as the second item.
For a broadened type, this applies to its last word. The head `none_` is a {term}`compile error`, since a variable
of type `none` could only hold `none`.
```

So `(circle_ (r 1))` is `(circle none (r 1))`, and `(line|none_ …)` is `(line|none none …)`.

The parser produces a qualified name, such as `p.r` or `xs[0].y`, as one name
({numref}`parser-expressions`). The rewrite step rewrites it into `(. X Y)` forms: `p.r` is
`(. p 'r')`, and `xs[0].y` is `(. (. xs 0) 'y')` ({numref}`sugar-rewrites`). {numref}`dot-name-part` defines the meaning
of `(. X K)`.

## The form template

This rule exists so that the parts of every form come in the same order, and the compiler can tell each part by its place.

```{rule} form-template
Every form is written `(head name? positional… named… docstring? body…)`, and its head's signature
says which of these it has ({ref}`signatures`):

- The name, for a declaration that takes one, is the second item ({numref}`declared-names`).
- The {term}`positional arguments <positional argument>` come next, in the head's order, a fixed number
  of them. One that is not required may be left out only with every one after it.
- The {term}`named arguments <named argument>` come next ({numref}`named-arguments-first`). Each is a form
  whose head means something only inside the form that holds it, and which
  holds at most two positional arguments and a body, never a named argument.
- The {term}`docstring` comes next ({numref}`docstrings`).
- The body comes last ({numref}`contexts`). Whatever a form takes in a varying number goes in its body,
  and the head says whether the body's order matters.
```

For example, the head `r` means something only inside a circle.

Some forms, taken apart by the template:

```{table}
:class: form-parts

| Form | Head | Name | Positional | Named | Docstring | Body |
|---|---|---|---|---|---|---|
| `(circle c (r 1) (fill #'crimson'))` | `circle` | `c` |  | `(r 1)`, `(fill #'crimson')` |  | no |
| `(real k 1 (>= 0) (<= 3))` | `real` | `k` | `1` |  |  | yes |
| `(real k 1 doc@'the count' (>= 0))` | `real` | `k` | `1` |  | `doc@'the count'` | yes |
| `(list[color] cs {#'red' #'blue'})` | `list[color]` | `cs` | `{#'red' #'blue'}` |  |  | no |
| `((real (>= 0)) r 1)` | `(real (>= 0))` | `r` | `1` |  |  | no |
| `(line\|none l (from a) (to b))` | `line\|none` | `l` |  | `(from a)`, `(to b)` |  | no |
| `(func f ((real x)) (* 2 x))` | `func` | `f` | `((real x))` |  |  | yes |
| `(group g (defaults (fill #'red')) (circle_ (r 1)))` | `group` | `g` |  | `(defaults (fill #'red'))` |  | yes |
| `(canvas v (x -2) (width 4) s)` | `canvas` | `v` |  | `(x -2)`, `(width 4)` |  | yes |
| `(slider s (label 'k') (animation (move k (from 0) (to 1) (duration 0))))` | `slider` | `s` |  | `(label 'k')`, `(animation (move k (from 0) (to 1)))` |  | no |
| `(if c a b)` | `if` |  | `c`, `a`, `b` |  |  | no |
```

This rule exists so that the compiler can find the name of every declaration in the same place.

```{rule} declared-names
Almost every declaration has a name as its second item, a listener being the exception
({numref}`forms-with-no-name`). The name is a name, never a qualified name, or `(name s)` with `s` known
when compiling ({numref}`names-from-values`), or `none`, which means the declaration has no name
({numref}`unnamed-head`). A scene, a formula, a {term}`view` and a {term}`control` must have a name. A name in
quotes is an error ("a name is written bare, not in quotes"), and so is a name that
{numref}`declaration-names` does not allow.
```

A scene is named because a canvas holds its name, a formula because a display holds its
name, and a view and a control because the author places each one on the page by its name, as
`<mtp-canvas name="v">`. Inside the compiler and the runtime, a declaration with no name still creates its own variable,
type or object, so no other declaration needs a name.

So `(circle c (r 1))` has the name `c`, and `(circle none (r 1))` and `(circle_ (r 1))` have no
name. Inside `(foreach k 3 …)`, `(circle @'dot-{k}' (r 1))` declares the circles `dot-0`, `dot-1`
and `dot-2`, and `(circle (name s) (r 1))` takes its name from the string `s`, which is known when
compiling. `(real none 1)`, `(animation_ (move k (to 2)))` and `(func_ ((real x)) (* 2 x))` are
allowed, and nothing can refer to them. `(canvas none s)`, `(slider_ (animation (move k (from 0) (to 1))))`,
`(scene_ (circle c (r 1)))` and `(formula none $'x')` are errors, since those must have a name.
`(circle 'c' (r 1))` is an error, since the name is in quotes, and so is `(circle p.r (r 1))`, since
its name has two name parts.

This rule exists so that the compiler does not read the first argument of these forms as a name.

```{rule} forms-with-no-name
These forms have no name, so their second item is their first argument: a {term}`listener`, `(move …)`,
`(jump …)`, `(foreach …)`, `(let …)`, `(exists-when …)`, `(import …)`, `(term …)`, `(like …)`,
every named argument and every other compound.
```

So the second item of each of these is not a name:

- `(on-drag p (as ptr) (move k (to ptr)))`: `p`, the shape that is dragged.
- `(move k (to 1) (duration 0.5))`: `k`, the target that the movement writes to.
- `(foreach k 3 (circle_ (r k)))`: `k`, the name that the foreach binds, and then `3`.
- `(let ((h (/ w 2))) (rect_ (width h)))`: `((h (/ w 2)))`, the bindings.
- `(import math clamp)`: `math`, the file that the import reads.
- `(term a (fill #'crimson'))`: `a`, the term that gets the attributes of the form.
- `(r 1)`, a named argument: `1`, its value.


This rule exists so that the compiler can tell named arguments from the body by their place.

```{rule} named-arguments-first
A named argument is a form whose head names one of the named arguments that the form allows. Named arguments come after the positional arguments and before the
body, in any order, except that `(like …)` comes first. A named argument in the body is an error.
```

So `(r 1)` in `(circle c (r 1))` is a named argument, `(circle c (r 1) (fill #'red'))` and
`(circle c (fill #'red') (r 1))` are the same form, and
`(circle d (like c) (r 2))` is allowed. `(circle d (r 2) (like c))` is an error, since its
`(like …)` is not first. `(canvas v s (x 0))` and `(group g (circle_ (r 1)) (defaults (fill #'red')))`
are errors, since a named argument comes after the first item of the body. One error message that a
compiler may report for `(canvas v s (x 0))` is "(x …) is a named argument, so it comes before the
canvas's body".

This rule exists because a form with two values for one named argument would have no single meaning.

```{rule} named-arguments-once
A named argument appears at most once in a form: a second is an error.
```

So `(circle c (fill #'red') (fill #'blue'))` and `(circle c (r 1) (r 2))` are errors, and
`(circle c (x 1) (y 2))` is allowed. One error message that a compiler may report for the first is "'fill'
appears twice".

Since `(pos P)` is `(x …) (y …)` ({numref}`sugar-rewrites`), a form that has `pos` and also `x`
or `y` has `x` or `y` twice, and is an error. {numref}`like-copies` lists the forms that allow a
`(like …)`.

This rule exists to fix where a docstring goes, so that the compiler can tell it from the other items.

```{rule} docstrings
A declaration may have one docstring, `doc@'text'`, after its arguments and before its body. A source
and a file to import may each have one at the top level, for the whole file. A docstring is a plain
string literal: an interpolated string is an error.
```

So a docstring comes after the name, the positional arguments, the parameters of a function or a
motif included, and the named arguments. A variable in the body of a motif may have one, as any
other declaration. `(real k 1 doc@'d' (>= 0))`, `(func f ((real x)) doc@'d' (* 2 x))` and
`(circle c (r 1) doc@'d')` are allowed. `(real k 1 (>= 0) doc@'d')`,
`(func f ((real x)) (* 2 x) doc@'d')`, `(circle c doc@'d' (r 1))` and
`(button b doc@'d' (move a (to 1)))` are errors.
`(button b (move a (to 1)) doc@'d')` and `(on-click p (move a (to 1)) doc@'d')` are allowed, and so is
`(motif m ((real k 1)) doc@'d' (circle_ (r k)))`, whose docstring comes after its parameters and
before its body. A second docstring, as in `(circle c doc@'d' doc@'e')`, is an error, and so is
`(circle c doc@f'r = {r}')`, whose string is interpolated.

## Bodies

This rule exists so that the compiler can reject an item that has no meaning in the body where it is written.

```{rule} contexts
The head says what the body of a form may hold ({numref}`bodies-table`). A head that the table does not
list has no body, and an item that the head does not allow in the body is an error.
```

This rule exists to specify what `let` and `foreach` become when written in a body, and where they may be written.

```{rule} body-let-foreach
A `let` or a `foreach` written in a body is replaced by its items, with its names bound: once for `let`, and once for
each value for `foreach`. They may be written in every body that {numref}`bodies-table` marks "yes",
the top level of a source and of a file to import included, and nowhere else. Their items are of the
kinds that the body around them holds, except that a `foreach` holds no scene, motif or function.
```

For example, `(let ((name value) …) item…)` and `(foreach i n item…)` are a `let` and a `foreach`
written in a body.

:::{admonition} Code differs
:class: note
The compiler accepts a scene, a motif and a function in a `foreach` at the top level. Bead mtp-8qeb makes
each a compile error.
:::

So a `let` and a `foreach` that are replaced by their items may never be written among the positional arguments or the
named arguments of a form, or in the body of a function, which holds one expression: there a `let`
is a special form, and a `foreach` is an error. `(let ((k 2)) (real a k))` may be written at the top level, a `let` may be
written among the steps of an animation, and `(circle c (let ((k 2)) (r k)))` is an error, because
`(r k)` is a named argument of the circle.

:::{admonition} Code differs
:class: note
- A `let` is an error in the body of an animation, a choreo, an `at-once` and an `in-order`
  (`compiler.py:3018`, `steps`), though a `let` inside a `foreach` there compiles. `let` and
  `foreach` are errors in a namespace and a formula, and the body of a canvas, a readout or a
  display allows them only around listeners. Bead mtp-ydd4.7.8 allows them in every body marked
  "yes" in {numref}`bodies-table`.
- `compiler.py:5158` (`shape_here`) expands every item of a shape, so
  `(circle c (let ((k 2)) (r k)))` and `(circle c (foreach i 1 (r 2)))` compile, and the circle
  in each has a radius of 2. Bead mtp-ydd4.7.9 makes a `let` or a `foreach` among the arguments of a
  form an error.
:::

## Imports

An `import` is written only at the top level of a source or of a file to import, and never inside
a `let` or a `foreach`. Everything else about imports is in {doc}`imports`.

## An example

This file has each form in a body that allows it: a variable, its docstring and its conditions at
the top level, the named arguments of the scene before its shapes, a `foreach` of shapes in the
scene, and a canvas and a slider at the top level.

```{mtp-example}
(real k 1 doc@'The radius of the circle.' (>= 0.2) (<= 2))
(scene s
  (background (light-dark #'ffffff' #'13181b'))
  (circle c (r k) (fill #'crimson'))
  (foreach i 3
    (circle @'dot-{i}' (x (+ 3 i)) (r 0.2) (fill #'gray'))))
(canvas v (x -3) (y -3) (width 9) (height 6) s)
(slider size (animation (move k (from 0.2) (to 2) (duration 0))) (label 'radius'))
```

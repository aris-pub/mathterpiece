# Errors

This page lists every rule by which the {term}`compiler` rejects a source, with the error for each
case that the rule rejects. The parse step rejects a source with a {term}`syntax error`, and the
rewrite and prove steps with a {term}`compile error` ({numref}`step-rejects-or-passes`). The column
"Step" names the step that rejects the source ({numref}`compile-steps`).

Each error carries the label of at least one rule that the source breaks ({numref}`conformance`),
and its wording is free ({numref}`what-is-normative`). So the messages below are the wording of
this spec, and a compiler need not use them. A word in capitals in a message stands for text of
the source: N for a name, H for a head, A for an attribute, T and U for types, C for a condition, V
for a value, and L:C for the line and the column of a declaration. A row with an empty message has
no message in this spec yet.

## Lexical syntax

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`source-text` | parse | a byte order mark (U+FEFF) is outside string literals and {term}`comments <comment>`, and is not the first character of the source | "a byte order mark (U+FEFF) may only be the first character of a source" |
| {numref}`whitespace-and-comments` | parse | a space character that is not {term}`whitespace`, such as U+00A0 (no-break space) or a form feed, is outside string literals and comments | "U+00A0 (no-break space) is not whitespace: whitespace is only space, tab and newline" |
| {numref}`reserved-characters` | parse | a `"` is outside a string literal | |
| {numref}`reserved-characters` | parse | a `$` outside a string literal is not followed by `'` | "'$' must be followed by a quote" |
| {numref}`reserved-characters` | parse | a `#` outside a string literal is not followed by `'` | "'#' starts a color: #'red'" |
| {numref}`reserved-characters` | parse | a `:` is outside a {term}`format spec` | "':' may only start the format spec in the braces of an interpolated string, as in f'{x:.2f}'" |
| {numref}`word-ends` | parse | the text up to the end of a word is not one word, such as `1x` | "invalid number 'V'" |
| {numref}`no-name-part-after-form` | parse | a `.` or a `[` follows the `)` of a form | |
| {numref}`name-characters` | parse | a `?` does not end a {term}`name part` | "'?' may only end a part of a name: 'N'" |
| {numref}`name-characters` | parse | a name part does not start with an ASCII {term}`letter`, such as `-x` | "a name starts with an ASCII letter: 'N'" |
| {numref}`name-characters` | parse | a name part has a character other than an ASCII letter, a {term}`digit`, a hyphen and a last `?`, such as `a!b` | "a name holds only ASCII letters, digits and hyphens: 'V'" |
| {numref}`name-characters` | parse | a name part is `true`, `false` or `none`, such as the `true` of `p.true` | "'N' cannot be a part of a name: 'N'" |
| {numref}`name-characters` | parse | no name part follows a `.` in a name, such as `p.` | "each '.' in a name is followed by a name part: 'N'" |
| {numref}`name-underscore` | parse | an underscore is anywhere but at the end of a head | "an underscore may only end the head of a form, as in (circle_ (r 1))" |
| {numref}`literal-words` | parse | an {term}`operator` other than `not` and `mod`, or the {term}`dot`, is followed directly by `[` | |
| {numref}`number-literals` | parse | a {term}`ratio` literal has a denominator of 0 | "zero denominator in 'V'" |
| {numref}`string-literals` | parse | a backslash in a string literal starts no escape | "invalid escape 'V'" |
| {numref}`string-literals` | parse | a string literal has no closing quote | "unterminated string" |
| {numref}`color-literals` | prove | the text of a color, known when compiling, names no color | "'V' is not a color: write a CSS color name or hex digits" |
| {numref}`prefix-forms` | parse | the X of `H@X` is a prefixed form | "a prefixed form cannot follow H@: write (H …)" |
| {numref}`prefix-forms` | parse | the H of `H@X` is an operator, the dot, `true`, `false` or `none`, or ends with `_` | "'@' cannot follow 'H', only the name of a head" |
| {numref}`prefix-forms` | parse | no expression follows the `@` of `H@X` directly, such as in `r@ 1` | "H@ is followed directly by its item, as in H@1" |
| {numref}`prefix-forms` | parse | an `@` is neither in `H@X` nor in a {term}`name string` | "'@' follows the name of a head, as in r@1" |
| {numref}`interpolated-strings` | parse | an {term}`interpolated string` holds a stray `}` | |
| {numref}`interpolated-strings` | parse | the braces of an interpolated string hold no expression | "expected an expression inside braces" |
| {numref}`interpolated-strings` | parse | the braces of an interpolated string hold more than one expression | "expected a single expression and '}' inside braces" |
| {numref}`interpolated-strings` | parse | a comment is in the braces of an interpolated string, before or after the expression | |
| {numref}`interpolated-strings` | parse | a format spec has a `{`, a `[` or a `]` | "a format spec cannot hold braces or brackets" |
| {numref}`interpolated-strings` | parse | a name string holds no braces | "a name string fills values into a name: with none, write the name itself, or (name 'text')" |

## Grammar

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`forms` | parse | a `(` has no `)` that closes it | "unclosed '('" |
| {numref}`forms` | parse | a `)` closes no `(` | "unexpected ')'" |
| {numref}`forms` | parse | a `]` closes no `[`, or a `}` closes no `{` | "unexpected 'V'" |
| {numref}`top-level-forms` | parse | an item at the top level is not a form | "expected a form at the top level" |
| {numref}`adjacent-items` | parse | two items of a form have nothing between them and neither is a form, such as `'a''b'` | "expected whitespace, '(', ')' or ';' after a string" |
| {numref}`lists` | parse | a `{`, or a `[` that starts a {term}`point`, is not closed | "unclosed 'V'" |
| {numref}`lists` | parse | a list is closed by a `)` or a `]`, or a point by a `)` or a `}` | "expected 'V' to close the list" |
| {numref}`lists` | parse | the {term}`brackets` right after a list, a point or a {term}`name string` hold no expression, or more than one | "brackets after a list hold one position" |
| {numref}`name-brackets` | parse | the brackets after a name are empty | "empty index" |
| {numref}`name-brackets` | parse | the brackets after a name are not closed by a `]` | "expected ']' after '['" |
| {numref}`broadened-types` | parse | one {term}`word` holds both `\|` and `&` | "a type joins its words with \| or with &, not both" |
| {numref}`broadened-types` | parse | no word comes right after a `\|` or a `&` | "expected a type after 'V'" |
| {numref}`parser-expressions` | prove | the head of a form is an expression that evaluates to a value other than a function, such as the `3` of `(3 4)` | "the head of a call is a function" |
| {numref}`unnamed-head` | prove | a head is `none_` | |
| {numref}`form-template` | prove | a {term}`call` of a built-in function or of a random function, or a {term}`special form` such as `if`, has more or fewer {term}`positional arguments <positional argument>` than a form with its head may have, such as `(sqrt 1 2)` or `(if c a)` | "(H …) takes V arguments" |
| {numref}`form-template` | prove | a `func`, a `motif`, a `variant` or an {term}`animation` has no list of parameters, a `type` or a `var` has no type, or a `movement` has no target | |
| {numref}`form-template` | prove | a named argument has no value, or has more values than the signature of the form allows, such as `(r)` or `(r 1 2)` | "(A …) holds one value" |
| {numref}`form-template` | prove | `()` is written where a value is expected | "() is an empty list of parameters or of bindings, and no value" |
| {numref}`form-template` | prove | a shape declared with a motif or a variant has a positional argument, such as `(m d 3)` | "a shape declared with a motif or a variant takes named arguments only, written (P X)" |
| {numref}`form-template` | prove | a `let` that is written as an argument holds no expression, or more than one | "a let where a value is expected holds one expression" |
| {numref}`declared-names` | rewrite | the name of a declaration is in quotes | "a name is written bare, not in quotes" |
| {numref}`declared-names` | rewrite | a scene, a formula, a {term}`view` or a {term}`control` has no name | "a H needs a name" |
| {numref}`declared-names` | rewrite | the name of a declaration is a {term}`qualified name`, such as `p.r` | "expected the name of the declaration here" |
| {numref}`declared-names` | rewrite | a shape has neither a name nor `none`, such as `(circle)` or `(circle (r 1))`, or another declaration that takes a name has no second item | "a H takes a name, or none for no name" |
| {numref}`declared-names` | prove | the name of a declaration is `(name S)`, and S is not known when compiling | "the string of a (name …) is known when compiling" |
| {numref}`declared-names` | prove | the name of a declaration is `(name S)`, and the string S is not a name that the declaration may have, such as `'x y'` | "'N' is no name that a declaration may take" |
| {numref}`named-arguments-first` | prove | a {term}`named argument` is in the body | "(H …) is a named argument, so it comes before the canvas's body" |
| {numref}`named-arguments-first` | prove | a positional argument comes after a named argument | "the positional arguments come before the named arguments" |
| {numref}`named-arguments-first` | prove | a `(like …)` comes after another named argument | "(like …) comes first among the named arguments" |
| {numref}`named-arguments-once` | prove | a named argument is passed twice in one form | "'A' is given twice" |
| {numref}`docstrings` | prove | a {term}`docstring` is an interpolated string | "a doc is plain text, known when compiling: doc@'text'" |
| {numref}`docstrings` | prove | a declaration has two docstrings, or the top level of a file has two | "a declaration has at most one docstring" |
| {numref}`docstrings` | prove | the docstring of a declaration comes before one of its arguments, or after an item of its body | |
| {numref}`docstrings` | prove | an item of an {term}`interface` has a docstring | "an item of an interface is no declaration, and has no docstring" |
| {numref}`contexts` | prove | the body of a form holds an item that its head does not allow, such as a canvas in a scene | "a canvas is declared only at the top level" |
| {numref}`contexts` | prove | a variable in the body of a motif is free | "a variable in the body of a motif is never free: write const@X, or make it a parameter of the motif" |
| {numref}`contexts` | prove | the body of a canvas holds nothing that evaluates to a shape, the scene, `none` or a list of shapes | |
| {numref}`contexts` | prove | the body of a `func` is not exactly one expression | "the body of a func is one expression" |
| {numref}`contexts` | prove | a movement group holds `step` | "use (labels …) and (in-order …)" |
| {numref}`contexts` | prove | a control holds `autoplay` | "use a canvas's (on-ready …)" |
| {numref}`contexts` | prove | a {term}`writer` holds `exclusive` | "use (priority n)" |
| {numref}`contexts` | prove | a control or a {term}`listener` holds `when` | "use (active bool)" |
| {numref}`contexts` | prove | a toggle holds `value` | "give the bool its start where it is declared" |
| {numref}`contexts` | prove | a stepper holds `buttons` | "a stepper stops after each step" |
| {numref}`contexts` | prove | a body holds `dash-offset` | "write (dash {4 2} 1)" |
| {numref}`contexts` | prove | a canvas holds `move` | "a canvas takes no (move …)" |
| {numref}`contexts` | prove | the top level holds `term` | "a term is given inside its formula" |
| {numref}`contexts` | prove | a group or a shape of a motif holds `pointer-events` | "write (defaults (pointer-events B))" |
| {numref}`body-let-foreach` | prove | a `let` or a `foreach` is in a body that may not hold one, or a `foreach` holds a scene, a motif or a function | |
| {numref}`body-let-foreach` | prove | a `foreach` is written as an argument, and not in a body | "a foreach is written only in a body, where it is replaced by its items" |

## Core and derived forms

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`sugar-rewrites` | rewrite | a point `[…]` holds other than two items | "a point is two numbers, [x y]" |
| {numref}`sugar-rewrites` | rewrite | a `when` has other than two arguments | |
| {numref}`sugar-rewrites` | rewrite | a `jump` has other than two arguments | |
| {numref}`sugar-rewrites` | rewrite | a `(move …)` has a `from` and no `to` | "a move with a from takes a to as well" |
| {numref}`sugar-rewrites` | rewrite | an item of a `palette` is not `(M C)` | "a palette's member is (name color)" |
| {numref}`sugar-rewrites` | rewrite | the `F` of a `parametric` is not a `curve`, or its `XS` is not a list of reals | |
| {numref}`sugar-rewrites` | rewrite | the `P` of `(pos P)` holds a call of `rand`, `rand-int`, `choice` or `shuffled` | |
| {numref}`sugar-rewrites` | rewrite | a `foreach` has one name twice | "foreach gives 'N' twice" |
| {numref}`sugar-rewrites` | rewrite | the `(defaults …)` of an `in-order` or an `at-once` has a `lag` | |
| {numref}`sugar-rewrites` | rewrite | a slice follows the name of a type, such as `list[1:2]` | "a type takes no slice" |
| {numref}`sugar-rewrites` | rewrite | the brackets after a name that does not name a type hold more than one expression, such as `xs[0 1]` | "an item is chosen by one expression in brackets" |
| {numref}`sugar-rewrites` | rewrite | a clause of a `cond` is not `(C V)` | "each clause of a cond is (test value)" |
| {numref}`sugar-rewrites` | rewrite | the last clause of a `cond` is not `(else V)`, or an earlier one is | "a cond ends with (else value), and has one else" |
| {numref}`sugar-rewrites` | rewrite | an `and` or an `or` has no argument | "H takes one argument or more" |
| {numref}`sugar-rewrites` | rewrite | a `collect` is not written in one of the ways that the rule lists | "collect takes a name, a list and a body" |
| {numref}`sugar-rewrites` | rewrite | a `parametric` has no name, no `XS` or no `F` | "parametric takes a name, a list and a curve" |
| {numref}`sugar-rewrites` | rewrite | one of the pairs of a `foreach` that binds several names is not `(N S)`, such as the `(i)` of `(foreach ((i)) …)` | "each binding of a foreach is (NAME LIST)" |
| {numref}`sugar-rewrites` | rewrite | a `wait` in a movement group does not have exactly one argument | "wait takes one duration" |
| {numref}`sugar-rewrites` | rewrite | the second item of an `on-drag` is a name, and is not the `pos`, `x`, `y`, `shift`, `shift-x` or `shift-y` of the first | "the target of an on-drag written as a name is the position, x, y or shift of the dragged shape: write a (move …) for any other target" |
| {numref}`like-copies` | rewrite | the `M` of a `(like M)` is not a name, or is a {term}`qualified name` | "like takes the name of a declaration" |
| {numref}`like-copies` | rewrite | the `M` of a `(like M)` is of a kind that the form with the `(like M)` may not copy, such as a circle in the `(like …)` of a rect | "(like N) copies a declaration of another kind" |
| {numref}`drag-group-shift` | prove | the target of an `on-drag` is the `pos`, the `x` or the `y` of a group | "a group has no x of its own: drag its shift, as (on-drag g g.shift)" |
| {numref}`foreach-count` | prove | a `foreach` has no name `N`, or neither a count nor a list after it | "a foreach takes a name and a list or a count" |
| {numref}`foreach-count` | prove | the `X` of a `(foreach N X ITEMS…)` is neither an {term}`int` nor a list | "a foreach runs over an int or a list, not a T" |
| {numref}`foreach-bounded-length` | prove | the prover proves no upper bound below the {term}`number limit` for the length of a `foreach` | "the count of a foreach is known when compiling, or has an upper bound, so the copies can be made then: declare it with (<= …)" |
| {numref}`dot-name-part` | prove | the `K` of a `(. X K)` is neither a string nor an int | "a part is chosen by a name, a string or an int" |
| {numref}`dot-name-part` | prove | the `K` of a `(. X K)` is a string that chooses an attribute, and is not known when compiling | "a string that chooses an attribute must be known when compiling" |
| {numref}`dot-name-part` | prove | the `K` of a `(. X K)` is a string that is the label of no attribute of `X`, and `X` is neither a group nor a shape declared with a motif, such as `c.foo` for a circle `c` | "a T has no attribute 'A'" |
| {numref}`dot-name-part` | prove | the `K` of a `(. X K)` is a number, and `X` has neither items nor members, such as `t[0]` for a string `t`, `c[0]` for a circle `c`, or `p[0]` for a palette `p` | "a T has no items" |
| {numref}`dot-name-part` | prove | a member of a group is named like an attribute of the group | |
| {numref}`names-from-values` | prove | for some value of `S`, no object named by `S` is declared before `(name S)` | "unknown name 'N'" |

## Data model

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`variables` | rewrite | a variable has no name | |
| {numref}`variables` | prove | the type of a `var` is a type of {term}`primitives <primitive>`, such as in `(var p point [3 4])` | "a var holds an object: write (T N …)" |
| {numref}`records` | prove | an attribute of a `(rec …)` is free, such as the `u` of `(rec (real u 1))` | "an attribute of a rec is bound or const: write const@X" |

## World model

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`the-scene` | prove | the source declares two scenes | "a file has exactly one scene" |
| {numref}`members` | prove | the `members` of a shape declared with a motif are read, or one of its shapes is chosen by an index | "a shape declared with a motif has no members" |
| {numref}`font-parts` | prove | a `(font …)` has an item that is not in its signature, such as `(width 1)` | |
| {numref}`shape-signatures` | prove | a shape that is neither a group nor declared with a motif or a variant has an item that is not in its signature, such as `(r 1)` in a `rect` | |
| {numref}`shape-signatures` | prove | a `text` has no `VALUE` | "a text takes its value, a string" |
| {numref}`shape-kinds` | prove | the `controls` of a bezier are neither one point nor two, or their number is not known when compiling | "a bezier has one control or two, a number known when compiling" |
| {numref}`frames` | prove | a form has both `shift` and `shift-x`, or both `shift` and `shift-y` | |
| {numref}`spreads` | prove | the attribute `A` of a group is read or written to, and neither the group nor a shape in it, at any depth, has an `A` | "no member of the collection has the attribute 'A'" |
| {numref}`collection-defaults` | prove | an `A` of a `(defaults …)` on a collection is not an attribute that a collection may set on its members | |
| {numref}`rows-and-columns` | prove | a row or a column holds a text, at any depth | "a H holds no text, at any depth" |
| {numref}`clips` | prove | the shape in a `(clip …)` is not a circle, a rect, an ellipse, a triangle, a polygon or a ring | "the shape of a clip is a circle, a rect, an ellipse, a triangle, a polygon or a ring" |
| {numref}`clips` | prove | the shape in a `(clip …)` is declared with `H\|none` | "the shape of a clip always exists, so it is not declared H\|none" |
| {numref}`fixed-size-groups` | prove | the value of the `fixed-size` of a group is not known when compiling | "fixed-size takes a bool known when compiling" |
| {numref}`fixed-size-groups` | prove | a group with `(fixed-size true)` is in another group with `(fixed-size true)`, at any depth | "a fixed-size group holds no fixed-size group, at any depth" |
| {numref}`exists-when` | prove | an `exists-when` outside a formula is not written `(exists-when S C)`, or its `S` is not a shape declared with `H\|none` | "exists-when names a shape declared H\|none" |
| {numref}`exists-when` | prove | one shape has two `exists-when` | "a shape has one exists-when" |
| {numref}`motif-shapes` | prove | the head of a declaration is the name of a shape, such as `(d e)` for a shape `d` | "'N' is a shape, not a motif or a variant" |
| {numref}`motif-shapes` | prove | a shape declared with a motif has an argument that the rule does not list, such as `(k 1)` for a motif with no parameter `k` | "A is not a parameter of the motif" |
| {numref}`motif-shapes` | prove | a shape declared with a motif is read through a name that is neither one of its attributes nor an attribute that a collection may set, such as `d.r` for a motif with no parameter `r` | "A is no attribute of a shape declared with a motif" |
| {numref}`motif-shapes` | prove | a shape declared with a motif or a variant has no name, and the body reads its name in a place that does not allow `none`, such as `(dot_)` for `(motif dot () (as self) (text_ self.name))` | "N shows its own name, so a shape declared with it needs a name: (N NAME)" |
| {numref}`variant-shapes` | prove | a shape declared with a variant has an argument that is neither a parameter of the variant nor a named argument of the kind of its shape | "A is not a parameter of the variant" |
| {numref}`formula-terms` | prove | the string of a formula is not known when compiling | "a formula's LaTeX is known when compiling" |
| {numref}`formula-terms` | prove | a formula has no string | "the string of a formula is a string known when compiling" |
| {numref}`formula-terms` | prove | the string of a formula marks two terms with one name | "the string of a formula marks the term 'N' twice" |
| {numref}`formula-terms` | prove | the `N` of a `\term{N}{…}` is not a name | "'N' is not a name, so no term has it: a name is a letter, then letters, digits and hyphens, and is not true, false or none" |
| {numref}`formula-latex` | prove | the string of a formula, or a `tex` known when compiling, cannot be typeset with the commands of the rule | |
| {numref}`terms` | prove | a formula has two `(term N …)` forms for one term N | |
| {numref}`terms` | prove | the `N` of a `(term N …)` is not a term that the string of the formula marks | "a term in a formula names a term that the string of the formula marks" |
| {numref}`term-exists` | prove | a formula has two `(exists-when N C)` for one term N | |
| {numref}`term-text` | prove | the `(term N …)` form of a term that holds other terms has a string | |
| {numref}`formula-defaults` | prove | a `(defaults …)` in a formula sets an `A` that is not a named argument of a term | "A is not an argument of a term" |
| {numref}`display-signature` | prove | the `kind` of a display is not known when compiling | "the kind of a display is known when compiling" |
| {numref}`display-signature` | prove | the `kind` of a display is not `'block'` or `'inline'` | "the kind of a display is 'block' or 'inline'" |
| {numref}`display-signature` | prove | a display has no `FORMULA` | "a display takes its formula" |
| {numref}`display-signature` | rewrite | a form in a display has a head that is not an argument of a display and names no declaration, such as `(label …)` | "a display has no argument 'label'" |
| {numref}`display-signature` | prove | a second formula or another value follows the `FORMULA` of a display | "after its FORMULA, a display holds only listeners" |
| {numref}`canvas-signature` | rewrite | a form in a canvas has a head that is not an argument of a canvas and names no declaration, such as `(label …)` | "a canvas has no argument 'label'" |
| {numref}`readout-signature` | prove | a readout has no `VALUE` | "a readout takes its value, a string" |
| {numref}`readout-signature` | rewrite | a form in a readout has a head that is not an argument of a readout and names no declaration, such as `(label …)` | "a readout has no argument 'label'" |
| {numref}`readout-signature` | prove | a second string or another value follows the `VALUE` of a readout | "after its VALUE, a readout holds only listeners" |

## Names and scope

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`name-lookup` | rewrite | a name refers to no declaration, no binding and no built-in | "unknown name 'N'" |
| {numref}`name-lookup` | rewrite | the name is one that the file rand defines | "N comes from the standard library: (import rand N)" |
| {numref}`name-lookup` | rewrite | the name is `rand.N`, for a name N that the file rand defines | "rand.N comes from the standard library: (import rand)" |
| {numref}`declare-before-use` | rewrite | a name is used before its declaration, its binding or its import | "unknown name 'N'" |
| {numref}`declare-before-use` | rewrite | a {term}`motif`, a variant, an {term}`animation` or an interface uses its own name in its parameters, in its items or in its body | "the body of a H holds no shape of its own type" |
| {numref}`one-declaration-per-scope` | rewrite | one scope declares, binds or imports a name twice | "'N' is already declared" |
| {numref}`one-declaration-per-scope` | rewrite | two copies of a `foreach` declare one name, such as in `(foreach i 2 (real x i))` | "each copy of the foreach declares the same name" |
| {numref}`motif-names-hide-nothing` | rewrite | a shape or a variable in the body of a motif takes a name that the file declares or imports before the motif | "H 'N' would hide the top-level T 'N' (L:C): give it another name" |
| {numref}`declaration-names` | rewrite | a declaration or a binding takes as its name a {term}`keyword`, a {term}`built-in type` or an {term}`operator` | |
| {numref}`declaration-names` | rewrite | a declaration or a binding takes `concat` or `fmt` as its name | |

## Imports

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`import-form` | rewrite | an `import` is neither `(import F)` nor `(import F N1 N2…)` | "import is (import file name…)" |
| {numref}`import-form` | rewrite | an `Ni` of `(import F N1 N2…)` is not a name of `F.mtp` | "F.mtp has no name 'Ni'" |
| {numref}`import-file-name` | rewrite | no folder holds `F.mtp` | "no F.mtp next to S.mtp or in the standard library" |
| {numref}`import-same-file` | rewrite | two different files of the same name are imported into one source | "two different files named F.mtp are imported" |
| {numref}`import-same-file` | rewrite | a file imports itself, directly or not | "F.mtp imports itself, through the files it imports" |
| {numref}`import-file-holds` | rewrite | the top level of a {term}`file to import` holds a form that it may not hold | |
| {numref}`import-puts-in` | rewrite | the `N` of a qualified name `F.N` is not a name of the imported file `F.mtp` | "F.mtp has no name 'N'" |
| {numref}`import-puts-in` | rewrite | the name `F` of a file that is imported whole is written where a value is expected | "F is a file: write F.NAME for a name in it" |

## Types

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`the-types` | prove | `none` is the declared type of a declaration or of a parameter | |
| {numref}`the-types` | prove | a coordinate of a point is not a real, such as in `[1 'x']` | "a coordinate of a point is a real, not T" |
| {numref}`the-types` | prove | an attribute of a value whose type is `record` is read | "a value of type record need not have the attribute 'A': declare an interface that lists it, and use that as the type" |
| {numref}`where-types-are-written` | prove | a type is written where a value is expected | |
| {numref}`where-types-are-written` | prove | a value is written where a type is expected | "expected a type" |
| {numref}`type-forms` | prove | a type other than `list` and `func` has brackets | "T takes no item type" |
| {numref}`type-forms` | prove | `list` has other than one item type | "list takes one item type" |
| {numref}`type-forms` | prove | `list` with no item type is the head of a variable with no value, or is written anywhere else | "a plain list needs a value to take its item type from" |
| {numref}`constraints` | prove | a comparison is a condition of a type that is not a number type | "only numbers can be compared, not T" |
| {numref}`constraints` | prove | a {term}`condition` is not one of the forms of the rule, or is on a type outside its row | |
| {numref}`constraints` | prove | a value in a condition is not known when compiling | |
| {numref}`constraints` | prove | a choice in a `(one-of …)` is not a value of the type that has the condition | "a choice of one-of is a value of T" |
| {numref}`modular-types` | prove | a value of a modular type is compared with `<`, `>`, `<=` or `>=` | |
| {numref}`modular-types` | prove | the `T` of a `(modular T lo hi)` is neither `int` nor `real` | "a modular type is of int or of real" |
| {numref}`modular-types` | prove | the `lo` of a `(modular T lo hi)` is not below its `hi` | "the lo of a modular type is below its hi" |
| {numref}`modular-types` | prove | the `lo` or the `hi` of a `(modular T lo hi)` is not a number known when compiling | "the ends of a modular type are numbers known when compiling" |
| {numref}`modular-types` | prove | a number that is not an int is added to a value of a type `(modular int lo hi)`, or subtracted from it | "(H …) of a modular int takes ints, not T" |
| {numref}`modular-types` | prove | the argument of `unwrap` is not of a modular type | "unwrap takes a modular number, not T" |
| {numref}`type-values` | prove | a variable of a number type has no value, and its type has no default value | "N needs a value: 0 breaks C, and there is no lower bound to use instead" |
| {numref}`type-values` | prove | a parameter with no default, whose type has no default value, is left out | "a T needs a value" |
| {numref}`form-types` | prove | the type of an expression is not a {term}`subtype` of the type expected there, an `(as T X)` included | "expected T, got U" |
| {numref}`form-types` | prove | a `(list-of …)` has no items, or only `none` items, and no list type is expected | "an empty list needs its type: write list[T]" |
| {numref}`form-types` | prove | the type of the `X` of a `(. X K)` is a union, and one of its types has no attribute `K` | "not every shape has the attribute 'A'" |
| {numref}`none-only-where-allowed` | prove | a value whose type includes `none` goes to a variable whose type does not | "N may be none: give it a default with (or? value default), or declare it T\|none" |
| {numref}`none-only-where-allowed` | prove | a value whose type includes `none` goes to an attribute of a shape that is not declared `T\|none` | "the argument A may be none, and none is not allowed here: give it a default with (or? value default), or declare N as T\|none" |
| {numref}`none-only-where-allowed` | prove | an argument of a view, a control, a listener or a {term}`movement`, other than `active`, has a type that does not include `none`, and the type of its value includes `none` | "the argument A may be none, and none is not allowed here: give it a default with (or? value default)" |
| {numref}`none-only-where-allowed` | prove | a function that may evaluate to `none` is passed where a function that never does is expected | "the function passed here may evaluate to none" |
| {numref}`interfaces` | prove | a value whose type is an {term}`interface` is read through an attribute that the interface does not list | "a T has no attribute 'A'" |
| {numref}`interfaces` | prove | an item of an `interface` is not `(T A C…)` | "each item of an interface is (TYPE ATTRIBUTE CONDITION…)" |
| {numref}`motif-and-variant-types` | prove | a `V`, for a variant `V`, sets an attribute that the shape of `V` sets | "a T's A is fixed" |
| {numref}`motif-and-variant-types` | prove | the shape of a variant does not read one of its parameters | |
| {numref}`motif-and-variant-types` | prove | a parameter of a variant is named like an attribute of the type of its shape | "a T already has 'A'" |
| {numref}`motif-and-variant-types` | prove | the body of a `variant` is not exactly one shape | "the body of a variant is one shape" |
| {numref}`function-types` | prove | a variable holds a function, or a function evaluates to a function or to a value that holds one | |
| {numref}`parameters` | prove | the default of a parameter is not known when compiling | "a parameter's default must be known when compiling, or be a function" |
| {numref}`parameters` | prove | a parameter is not written `(T N DEFAULT?)`, or the parameters are not in a list | "each parameter is (TYPE NAME DEFAULT?)" |
| {numref}`parameters` | prove | a call has more arguments than the function has parameters | "the function takes V arguments, not V" |
| {numref}`parameters` | prove | a call of a function that is not declared with `func`, such as a parameter, has fewer arguments than the function has parameters | "the function takes V arguments, not V" |
| {numref}`parameters` | prove | a parameter of an `fn` is a bare name, and no function type is expected there | "a parameter of a fn may be a bare name only where a function is expected" |
| {numref}`function-result-type` | prove | a function that calls itself declares no result type | |

## Evaluation

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`none-for-known-arguments` | prove | an expression whose arguments are known in the prove step evaluates to `none` | |
| {numref}`none-for-known-arguments` | prove | a `rand` or a `rand-int` has both bounds known and `lo` above `hi` | |
| {numref}`none-only-where-allowed` | prove | an expression that can be `none` is the test of an `if` or an `(active …)` | "this value may be none: give it a default with (or? value default)" |
| {numref}`no-none-in-combined-lists` | prove | an expression that can be `none` is an item of the list passed to `sum`, `count`, `min`, `max`, `any`, `all` or `reduce`, or of the list passed to `sorted` with an F whose parameter is not of a type that includes `none` | "this value may be none: give it a default with (or? value default)" |
| {numref}`point-arithmetic` | prove | a `+`, a `-`, a `*`, a `/`, a `^` or a `mod` has a point among its arguments, and is not one of the calls that the rule lists, such as `(+ [0 0] 1)` | "a point is added to points, subtracted from points, multiplied by reals, and divided by a real" |
| {numref}`colormaps` | prove | a colormap has no `COLORS`, or its `COLORS` have no {term}`known length` or the length 0 | "the colors of a colormap are a list of known length, of at least 1" |
| {numref}`colormaps` | prove | the `positions` of a colormap are not known when compiling | "the positions of a colormap are known when compiling" |
| {numref}`colormaps` | prove | a colormap has more or fewer `positions` than colors | "a colormap has one position for each color" |
| {numref}`colormaps` | prove | a position of a colormap is below the position before it | "no position of a colormap is below the one before it" |
| {numref}`number-limit` | prove | a {term}`literal` is beyond the number limit | "V is beyond ±10^150, the limit of every number" |
| {numref}`seed-variable` | prove | the body of a motif uses a parameter of type `rand-seed` as a seed, and its argument or its default is const or reads a container without `free@` | "S is used as a seed in the body of M, so it must be free: give it a number, or free@X (a seed is a free variable of type rand-seed)" |
| {numref}`seed-variable` | prove | the S of a `(seed S)` is not a {term}`seed` | "a seed is a free variable of type rand-seed" |
| {numref}`default-seed` | prove | a random function has no `(seed …)` in a file with several seeds | "this file declares several seeds: name the one this uses, as (rand 0 1 (seed dots))" |
| {numref}`default-seed` | prove | the {term}`default seed` is declared after a random function that uses it | "the seed N is declared after this: a random value uses a seed declared before it" |
| {numref}`default-seed` | prove | the only variables of type `rand-seed` are const | "N is const, so it is not a seed: a random value uses a seed that is not const" |
| {numref}`default-seed` | prove | the file has no variable of type `rand-seed`, and does not import the file rand | "a random value uses a seed: declare one, (rand-seed dots 0), or import the standard one, (import rand seed)" |
| {numref}`random-in-function` | prove | a call of `rand`, `rand-int`, `choice` or `shuffled` is written in the body of a function with a parameter whose value may be a function or a movement | "a random value depends on the parameters of the functions around it, and N is a function: write the random call in a function of its own, as (func draw ((int k)) (rand 0 1)), and call that function here" |
| {numref}`equality-operands` | prove | neither side of `=` or `!=` has a type that is a subtype of the type of the other, and neither side is `none` | "expected T, got U" |
| {numref}`call-depth-limit` | prove | a call known in the prove step would go deeper than the {term}`call depth limit` when folded | |
| {numref}`call-depth-proof` | prove | a call that is not known in the prove step may go deeper than the {term}`call depth limit` | |

## Binding time and access

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`const-value` | prove | an argument of a const parameter, or its default, is not known when compiling | "the parameter N is const, so its argument is known when compiling" |
| {numref}`listener-signatures` | prove | the source of a listener is known only while drawing | "the source of an on-click is known when compiling" |
| {numref}`listener-signatures` | prove | two listeners of the same kind with the same source are in the body of one view | |
| {numref}`listener-signatures` | prove | a listener that the reader triggers with the pointer has no `MOVEMENT`, or something else in its place | "an H takes a movement" |
| {numref}`listener-signatures` | prove | the `MOVEMENT` of a listener that the reader triggers with the pointer may be `none` | "the movement of an H is a movement, not none" |
| {numref}`listener-signatures` | prove | the duration of the `MOVEMENT` of an `on-drag` or an `on-pointermove` is not 0 | "the movement of an H is an instant, of duration 0" |
| {numref}`const-value` | prove | an argument of a const parameter is `free@X` | "the parameter N is const, so its argument is not free@X" |
| {numref}`const-value` | rewrite | `free@X` or `const@X` is anywhere but at the value of a variable or of an attribute of a record, at a named argument or at the default of a parameter | "free@X and const@X are written only as the value of a variable or of an attribute of a record, as a named argument, or as the default of a parameter" |
| {numref}`what-reads-what` | prove | an expression that is in no view, control or listener reads a view, a control or a listener | "only a view, a control or a listener reads a view, a control or a listener" |

## Well-formedness

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`check-bodies-once` | prove | the body of a function, a `foreach`, a motif or an animation is safe for only some of the values of its parameters or variables | "this value may be none: give it a default with (or? value default)" |
| {numref}`no-dependency-cycles` | prove | a bound or const container reads itself, directly or through other bound or const containers | |
| {numref}`self-reference` | prove | a variable, a `let` name or a parameter reads itself | "unknown name 'N'" |
| {numref}`self-reference` | prove | a shape in a group reads the whole group in its own form, or the count or the list of a `foreach` in the group reads the group | |
| {numref}`self-reference` | prove | the `clip` or the `(defaults …)` of a collection reads the collection | "N cannot read its own attributes in its own declaration: give the value a name with (let ((name value)) …) around N, and read that name instead" |
| {numref}`writable-targets` | prove | the target of a writer or of a movement is not a name, a qualified name or a `(. X K)` | |
| {numref}`writable-targets` | prove | the target is a `(. X K)`, and the string `K` is not known when compiling | "what a writer writes to is chosen by a string known when compiling" |
| {numref}`writable-targets` | prove | the target is a `(name S)`, and the string `S` is not known when compiling | "the name of the target of a movement is known when compiling" |
| {numref}`writable-targets` | prove | the target is a bound container | "N is bound: only a free variable or attribute can be written" |
| {numref}`writable-targets` | prove | the target is a const container | |
| {numref}`writable-targets` | prove | the target stands for several containers, and one of them is not free | "N is bound: only a free variable or attribute can be written" |
| {numref}`writable-targets` | prove | the target is an item of a list, or a member of a group, chosen by an index that is not known when compiling | "the index of a member to write must be known when compiling" |
| {numref}`writable-targets` | prove | the target is an attribute of a collection with no members | "N.A cannot be written: the group is empty" |
| {numref}`writable-targets` | prove | the target is a shape, and not an attribute of one | "'N' is a shape, and a writer writes to its attributes" |
| {numref}`writable-targets` | prove | the target is a {term}`binding`, such as a name of a `let` or the `N` of an `(as N)` | "N stands for a value, and a writer writes to a container" |
| {numref}`writable-targets` | prove | the target is an item or an attribute of a value that no container holds, such as `{1 2}[0]` | "a value that no container holds cannot be written to" |
| {numref}`writable-targets` | prove | the target of a control is `none` | "a H writes to a container, and none is no container" |
| {numref}`written-values` | prove | a value that a movement or a control writes is known when compiling, and breaks a condition of its target: the `to` or the `from` of a movement, a `jump`, the value of an option of a select or a multi-select, or an argument of `(A …)` that the body of the animation `A` writes | "the value V is written to N, and breaks the condition C of N" |
| {numref}`writer-guards` | prove | a {term}`guard` is not a comparison with `<`, `<=`, `>` or `>=` of the target of the writer, or of a container that the target stands for | |
| {numref}`writer-guards` | prove | the limit of a guard depends on the container that the guard compares | |
| {numref}`unproved-conditions` | prove | a value known in the prove step breaks a condition of the type expected there | "V breaks C" |
| {numref}`unproved-conditions` | prove | the prover cannot count an argument of a call, or of `(M …)` or `(A …)`, as meeting a condition | "the argument A of H may be V, and H needs it C" |
| {numref}`unproved-conditions` | prove | the prover cannot count the body of a function as meeting a condition of its result type, which does not include `none` | "N's result may break C: constrain what it reads so this can be proved, or declare it T\|none" |
| {numref}`unproved-conditions` | prove | the prover cannot count an item of a list `{X…}` as meeting a condition of the item type of the expected list type | |

## Reactivity

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`pointer-binding` | prove | the `N` of an `(as N)` is not a name | "(as N) takes a name, which stands for the pointer" |
| {numref}`pointer-binding` | prove | an `on-click`, an `on-enter` or an `on-leave` whose source is a term of a formula has an `(as N)` | "an on-click, an on-enter or an on-leave on a term has no (as N)" |

## Time and animation

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`movement-arguments` | prove | a movement whose target is `none` has a `to`, an `ease` or a `path` | "a movement of none takes no (H …)" |
| {numref}`movement-signatures` | prove | a `(move …)` or a `(movement …)` has an item that is not in its signature, such as a second target | |
| {numref}`none-ends` | prove | a movement whose duration is above 0 has a `to` that may be `none`, or a list with an item that may be `none` | "a movement with a duration may not end at none: move to a value such as #'transparent', and then jump to none" |
| {numref}`none-ends` | prove | a movement whose duration is above 0 may start at `none`, or at a list with an item that is `none`: it has no `from` that is not `none`, and a container of its target holds `none`, or may be written `none` | "a movement with a duration may not start at none: give the movement a from, such as (from #'transparent')" |
| {numref}`discrete-targets` | prove | a movement whose duration is not 0 has a target whose type, with `none` left out, holds a value that is not a number, a point, a color or a list of these | "a movement of a T changes it at once, so its duration is 0" |
| {numref}`with-lag-signature` | prove | the `(defaults …)` of a movement group holds no item | "the defaults of a movement group hold at least one item" |
| {numref}`with-lag-signature` | prove | the `(defaults …)` of a movement group holds an item other than `duration`, `ease` and `lag` | "the defaults of a movement group hold only a duration, an ease and a lag" |
| {numref}`known-durations` | prove | the duration of a movement is not known when compiling | |
| {numref}`known-durations` | prove | the lag of a movement is not known when compiling | |
| {numref}`known-durations` | prove | the `rounds` of a movement group is not known when compiling | "the rounds of a movement group is known when compiling" |
| {numref}`known-durations` | prove | an `if` that is a movement has a test that is known only while drawing, and its two branches have different durations | "the two branches of an if whose test is known only while drawing last the same time, not V and V seconds" |
| {numref}`known-durations` | prove | an `if` that is a member of a movement group has a test that is known only while drawing, and its two branches have different lags | "the two branches of an if whose test is known only while drawing have the same lag, not V and V" |
| {numref}`group-rounds` | prove | a movement group with `(rounds none)`, or with `(rounds n)` for an n above 1, has a round that lasts 0 seconds | "a movement group that plays its rounds again lasts more than 0 seconds a round" |
| {numref}`animation-signature` | prove | an animation has no `BODY` | "an animation takes a body, which is a movement" |
| {numref}`animation-movements` | prove | an `(A X1 … Xk)` has fewer arguments than the position of the last parameter of `A` with no default, and `A` is not `dice-roll` | |
| {numref}`animation-movements` | prove | an `(A X1 … Xk)` has more arguments than `A` has parameters | |
| {numref}`animation-movements` | prove | the type of an argument of an `(A …)` is not a subtype of the type of its parameter | |
| {numref}`animation-movements` | prove | an argument of an `(A …)` is written as a named argument, such as `(x 1)` for a parameter `x` | "an animation takes its arguments in the order of its parameters, with no label: (A …) is not one" |
| {numref}`animation-parameters` | prove | a movement in the body of an animation writes to a parameter of the animation | "a movement writes to no parameter of its animation" |
| {numref}`seed-parameters` | rewrite | the argument of a parameter of type `rand-seed` of an animation is not the name of a seed | "the argument of a parameter of type rand-seed is the name of a seed" |
| {numref}`movement-names` | prove | the name of an animation is written where a movement may be written | "N is an animation: write (N …)" |
| {numref}`play-rest` | prove | the `rest` of a play is not known when compiling | "the rest of a play must be known when compiling" |
| {numref}`play-labels` | prove | a string in the `labels` of a play is not known when compiling | "the labels of a play must be known when compiling" |

## Concurrency model

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`priorities` | prove | the `priority` of a {term}`writer` is not known when compiling | "the priority of a writer is known when compiling" |
| {numref}`movements-at-once` | prove | two movements of one movement group write to the same container at times that overlap | |

## Lifecycle of a view

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`view-listener-signatures` | prove | an `on-view`, an `on-ready`, an `on-live`, an `on-quiet`, an `on-show` or an `on-hide` has no `MOVEMENT`, or something else in its place | "an H takes a movement" |
| {numref}`view-listener-signatures` | prove | an `on-show` or an `on-hide` has an item that is not in its signature, such as `(active true)` | |
| {numref}`on-quiet-needs-on-live` | prove | the body of a view holds an `on-quiet` and no `on-live` | "an on-quiet is in a view whose body holds an on-live" |
| {numref}`one-on-view` | prove | the body of a canvas holds two `on-view` | "a canvas has one on-view" |
| {numref}`on-view-movement` | prove | the movement of an `on-view` never ends, such as a movement group with `(rounds none)` | "the movement of an on-view ends, since the canvas is ready when it does: play a loop from an on-ready" |
| {numref}`on-view-reads-no-target` | prove | the `to` of a movement in an `on-view` reads the target of that movement, directly or through other containers | "the to of a movement in an on-view reads its target" |
| {numref}`one-show-and-hide-per-shape` | prove | the body of a canvas holds two `on-show`, or two `on-hide`, with the same source | "a canvas has one H for each shape" |
| {numref}`show-and-hide-movements` | prove | the movement of an `on-show` or an `on-hide` does not write to both the `drawn` and the `opacity` of its source, and of every shape that the source holds | "the movement of an H writes to the drawn and the opacity of its source and of every shape that it holds" |
| {numref}`show-and-hide-targets` | prove | the movement of an `on-show` or an `on-hide` writes to something other than an attribute of its source or of a shape that the source holds | "the movement of an H writes only to attributes of its source and of the shapes that it holds" |

## Standard library

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`string-functions` | prove | a `fmt` has a FORMAT and an X that is neither a number nor a string | |
| {numref}`string-functions` | prove | the FORMAT of a `fmt` is not known when compiling | "a format spec is known when compiling" |
| {numref}`string-functions` | prove | the FORMAT of a `fmt` is not a {term}`format spec` for the type of its X, such as `'d'` for a string | "'V' is no format spec for T" |
| {numref}`string-functions` | prove | the X of a `fmt` is not a number, a bool, a string, a point or a list of these, such as a color | |
| {numref}`random-signatures` | prove | a call of `rand` has a LO and no HI | "(rand LO HI) takes both LO and HI, or neither" |

## Page interface

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`listeners-in-views` | prove | a listener on a view is written with the name of that view, such as `(on-view v …)` in the body of `v` | |
| {numref}`listeners-in-views` | prove | the body of a view holds a listener that the rule does not list for that view, such as an `on-click` on a circle in a display | "a listener on a T is written only in the body of a H" |
| {numref}`listeners-in-views` | prove | an `on-click` without a source is in the body of a display | "an on-click without a source is written only in the body of a canvas" |
| {numref}`canvas-view-box` | prove | a canvas has one, two or three of the named arguments `x`, `y`, `width` and `height` | |
| {numref}`canvas-view-box` | prove | the `width` or the `height` of a canvas is known when compiling, and is not above 0 | "the A of a canvas is above 0" |
| {numref}`canvas-view-box` | prove | the `x`, the `y`, the `width` or the `height` of a canvas that has none of them is read or written to | "a canvas with none of x, y, width and height has no attribute 'A'" |
| {numref}`canvas-pan-and-zoom` | prove | the LO or the HI of a `(zoom LO HI)` is not known when compiling, LO is not above 0, or HI is below LO | "a canvas zooms with (zoom LO HI), two numbers known when compiling with 0 < LO <= HI" |

## Controls

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`jumper-signatures` | prove | the type of the target of a dial is not a modular type | |
| {numref}`jumper-signatures` | prove | a jumper has no TARGET, LOW or HIGH, no `from` or `to`, or no option, where its signature has one with no default | |
| {numref}`jumper-signatures` | prove | the type of the target of a multi-select is not a list type | "the target of a multi-select is a list, not of type T" |
| {numref}`mover-signatures` | prove | a mover has no EFFECT | |
| {numref}`mover-signatures` | prove | the EFFECT of a mover is not a movement, or may be `none` | "the effect of a H is a movement, not T" |
| {numref}`mover-signatures` | prove | the value of `buttons` of a play is known only while drawing | |
| {numref}`slider-and-dial` | prove | the compiler cannot prove the `step` or the `ticks` of a slider or a dial to be above 0 | |
| {numref}`slider-and-dial` | prove | the `step` of a slider, a range slider, a dial or a number field is known when compiling and is no whole number, and a target is an {term}`int` | "the target of the H is an int, so its step is a whole number" |
| {numref}`select-options` | prove | the value of an option is not of a subtype of the type of the target, or, in a multi-select, of its item type | |
| {numref}`select-options` | prove | the value of an option is known when compiling, and breaks a condition of the target, or, in a multi-select, of its items ({numref}`written-values`) | "the value V is written to N, and breaks the condition C of N" |
| {numref}`select-options` | prove | an option is not written `(opt V)` or `(opt V L)` | "an option is (opt V L), a value with an optional label" |

## Compiled format

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`mtpc-functions` | prove | a function that calls itself is called with more than 1,000,000 combinations of shapes and times | "a function has at most 1000000 combinations of shapes and times" |

## Built-ins and the standard library

| Rule | Step | The source is rejected when | Message |
|---|---|---|---|
| {numref}`random-calls` | rewrite | a name that refers to a random function is written other than as the head of a call | "N is only called, as (N …)" |
| {numref}`signature-letters` | prove | the type of an argument of a built-in function is not a {term}`subtype` of the type of its parameter, whatever types the letters in the signature of the function stand for | "an argument of type U where T is expected" |
| {numref}`operators` | prove | an argument of `+`, `-`, `*`, `/` or `^` is not a number, and neither {numref}`point-arithmetic` nor {numref}`list-arithmetic` allows the call | "H takes numbers, not T" |
| {numref}`operators` | prove | an argument of `mod`, `<`, `<=`, `>` or `>=` is not an {term}`int`, a ratio or a real | "H compares ints, ratios or reals, not T" |
| {numref}`operators` | prove | the argument of `not` is not a bool | "not takes a bool, not T" |
| {numref}`list-arithmetic` | prove | the lists that are arguments of a `+`, a `-` or a `*` do not all have the same {term}`known length` | "(H …) of lists takes lists of one known length" |
| {numref}`list-arithmetic` | prove | a list that is an argument of a `+`, a `-` or a `*` has an item that is not a number | "(H …) of lists takes lists of numbers" |
| {numref}`list-arithmetic` | prove | a `+` or a `-` has both a list and a number among its arguments, or a `*` has both a number and two lists or more | "a call of +, - or * on lists takes lists, or reals and one list" |
| {numref}`color-channels` | prove | a channel A of a color known when compiling has one value in the light value of the color and another in its dark value | "the channel 'A' of this color differs between its light value and its dark value, so it has no single value" |
| {numref}`number-functions` | prove | a `lerp` has two lists with items that are not reals, points, colors or lists of these, such as strings | "lerp takes lists of ints, ratios, reals, points, colors or lists of these, and not a T" |
| {numref}`range-function` | prove | the type of an argument of a `range` is not a subtype of `real`, such as `complex` | "range takes ints and reals, not T" |
| {numref}`min-and-max` | prove | an item of a `min` or a `max` is a complex number | "H takes no complex number, since complex numbers have no order" |
| {numref}`keys-without-none` | prove | the result type of the function in the `key` of a `distinct`, a `min` or a `max` includes `none` | "the function in a key may evaluate to none" |
| {numref}`steps-ease` | prove | the N or the P of a `steps` is not known when compiling | "the arguments of steps are known when compiling" |


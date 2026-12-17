(formulas-page)=
# Formulas

This page defines formulas, their terms and displays. A display is a {term}`view`, and the
{term}`runtime` shows its formula on the page.

## Formulas and terms

This rule exists to fix the arguments of a formula, and the terms that its string marks.

````{rule} formula-terms
A formula has this signature ({ref}`signatures`):

```mtp-sig
(formula NAME TEX:string
  (defaults ITEMS:(A V)+)
  (doc:string '')
  BODY:(term|exists-when|variable|let|foreach)*)
```

`TEX`, the string of the formula, is any {term}`expression` that evaluates to a string known when
compiling. The formula has a term `N` for each `\term{N}{…}` in `TEX`, and terms may nest. A string
that marks one name twice is a {term}`compile error`.
````

So `\term{all}{\frac{\term{top}{a}}{b}}` marks the term `all` and, inside it, the term `top`.

This rule exists so that every runtime typesets a formula the same way.

```{rule} formula-latex
The string of a formula and the `tex` of each term are LaTeX, which the runtime typesets as
mathematics. Its commands are `\term{N}{…}` ({numref}`formula-terms`) and those that the packages
base, ams, newcommand, configmacros, html, boldsymbol, braket, cancel, color and mathtools of
MathJax 3.2.2 define. A string of a formula, or a `tex` known when compiling, that cannot be typeset
with these commands is a {term}`compile error`. A `tex` known only while drawing that cannot be
typeset is shown as plain text, as written.
```

So `(formula f $'\frac{x')` is a compile error, since its brace is not closed.

:::{admonition} Code differs
:class: note
The compiler does not check the LaTeX of a formula, and the runtime shows what MathJax shows for a
string that it cannot typeset. Bead mtp-ydd4.7.114.
:::

This rule exists to fix the attributes of a term, so that a {term}`writer` may change how a display
shows part of a formula.

````{rule} terms
A term is an {term}`object` whose {term}`attributes <attribute>` are set by its `(term N …)`
{term}`form`, with this signature, and have their defaults when the formula has no such form for the
term. A formula has at most one `(term N …)` form for each term N:

```mtp-sig
(term N TEX:string?
  (fill:color|none none)
  (opacity:unit 1)
  (background:color|none none)
  (outline:color|none none)
  (outline-width:nonneg 1)
  (padding:nonneg 0)
  (rounding:nonneg 0))
```
````

:::{admonition} Code differs
:class: note
Two `(term N …)` forms for one term compile, and the later one replaces the earlier one. Bead
mtp-ydd4.7.115.
:::

This rule exists to fix the text that the runtime shows for a term.

```{rule} term-text
`TEX` is the attribute `tex`, which the runtime shows in place of the text that `\term{N}{…}` marks,
and which is that text when it is left out. A `TEX` in the form of a term that holds other terms is
a {term}`compile error`. The runtime shows the text of a term in the color `fill`, and a `fill` of
`none` is the color of the text around the term.
```

So with `\term{v}{}` in the string of a formula `f` and `(real q 1)` in its body, `(term v f'{(* 2
q):.2f}')` shows the value of `2q`, typeset again when `q` changes.

:::{admonition} Code differs
:class: note
A read of `tex` for a term with no `TEX` stops the runtime, and a `TEX` on a term that holds other
terms compiles. The runtime typesets a formula again at most once each 100 ms. Bead mtp-ydd4.7.115.
:::

This rule exists to fix the box of a term, which the runtime draws and which the pointer reaches.

```{rule} term-box
The box of a term is the smallest rectangle around its text, grown by `padding` on each side, with
corners of radius `rounding`. The runtime fills the box with `background` behind the text, and draws
`outline` along its edge, `outline-width` wide. Neither moves the text around the term. The pointer
is on a term while it is inside its box. `outline-width`, `padding` and `rounding` are in screen
pixels.
```

So `(move f.v.background (from #'transparent') (to #'yellow') (duration 0.2))` fades a box in behind
the term `v`.

This rule exists so that a formula can show a term only while a condition holds.

```{rule} term-exists
A formula has at most one `(exists-when N C)` for each term N, and C is a `bool`. While C is false,
the term N does not exist: the runtime shows the formula without it, the pointer does not reach it,
and every read of N or of an attribute of N evaluates to `none`, so the type of such a read includes
`none`. A term inside a term that does not exist does not exist either.
```

:::{admonition} Code differs
:class: note
A read of an attribute of a term that has an `exists-when` has a type without `none`. Bead
mtp-ydd4.7.115.
:::

This rule exists so that a formula can set an attribute once for all its terms.

```{rule} formula-defaults
A `(defaults (A V)…)` in a formula sets `A` to `V` on each term whose `(term …)` form does not set
`A`, or that has no `(term …)` form.
```

So by {numref}`named-arguments-first`, `(formula f $'\term{a}{x}' (defaults (padding 3)) (term a
(fill #'red')))` is allowed, and the same formula with the string after the `(defaults …)`, or after
a `(term …)`, is a compile error.

:::{admonition} Code differs
:class: note
The {term}`compiler` rejects a formula string known when compiling that is an
{term}`interpolated string` with a term in it: with `(real m const@2)`,
`(formula f f'x^{m} + \\term{a}{y}')` is the error "the string of a formula is a string known when
compiling" (`_Prover.object` in mathterpiece/middle/prove.py). `(formula f f'x^{m} + y')` compiles.
Bead mtp-33l1.
:::

## Displays

This rule exists to fix the arguments of a display, so that the compiler can check every display in
a source.

````{rule} display-signature
A display has this signature:

```mtp-sig
(display NAME FORMULA:formula
  (kind:(string (one-of 'block' 'inline')) 'block')
  (doc:string '')
  LISTENERS:(on-click|on-drag|on-enter|on-leave|on-live|on-quiet|let|foreach)*)
```

`FORMULA` is the formula that the runtime shows, and a display with no `FORMULA` is a compile
error. The `kind` must be known when compiling ({numref}`known-when-compiling`), and a `kind` that
is not known when compiling is a compile error. The runtime shows the formula on its own line with
`'block'`, and inside the sentence around the display with `'inline'`. `LISTENERS` are the
{term}`listeners <listener>` of the display ({numref}`listeners-in-views`). A form whose
{term}`head` is not an argument of a display, and does not name a {term}`declaration`, is a compile
error that names the head.
````

So with `(display d f (kind 'inline'))`, the runtime shows `f` inside a sentence. With
`(string k 'block')` and a text field that writes to `k`, `(display d f (kind k))` is a compile
error. `(display d)` and `(display d f (label 'f'))` are compile errors too, the second with the
message "a display has no argument 'label'".

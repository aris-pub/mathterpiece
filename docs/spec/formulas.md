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

:::{admonition} Code differs
:class: note
The {term}`compiler` rejects a formula string known when compiling that is an
{term}`interpolated string` with a term in it: with `(real m const@2)`,
`(formula f f'x^{m} + \\term{a}{y}')` is the error "the string of a formula is a string known when
compiling" (`_Prover.object` in mathterpiece/middle/prove.py). `(formula f f'x^{m} + y')` compiles.
Bead mtp-33l1. A formula whose string is read from a const variable, and that has no `(term N …)`
form for a term that the string marks, compiles with no such term in its .mtpc. Bead
mtp-ydd4.7.117.
:::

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
A form `(term N S …)` with a string S sets the attribute `tex` of the term N to S. A term with no
such string has, as its `tex`, the text that `\term{N}{…}` marks in the string of the formula
({numref}`formula-terms`), with each `\term{M}{…}` inside it replaced by the `tex` of the term M.
The runtime shows the `tex` of a term in place of the marked text. A string in the form of a term
that holds other terms is a {term}`compile error`. The runtime shows the text of a term in the color
of its attribute `fill` ({numref}`terms`), and a `fill` of `none` is the color of the text around
the term.
```

So in a formula `f` with the string `$'x + \term{a}{y}'`, `(term a 'z')` makes the runtime show x +
z, and `f.a.tex` is `'z'`. With no `(term a …)` form, the runtime shows x + y, and `f.a.tex` is
`'y'`. With `\term{v}{}` in the string and `(real q 1)` in the body, `(term v f'{(* 2 q):.2f}')`
shows the value of 2q, typeset again when `q` changes.

In a formula `g` with the string `$'\term{area}{(\term{side}{a + b})^2}'`, `g.area.tex` is `'(a +
b)^2'`, and with `(term side 'c')` in the body it is `'(c)^2'`.

:::{admonition} Code differs
:class: note
A read of `tex` for a term whose form has no string stops the runtime, and a string in the form of a
term that holds other terms compiles. The runtime typesets a formula again at most once each 100
ms. Bead mtp-ydd4.7.115.
:::

This rule exists to fix the box of a term, which the runtime draws and which the pointer reaches.

```{rule} term-box
The box of a term is the smallest rectangle around its text, grown on each side by the attribute
`padding` of the term ({numref}`terms`), and its corners have the radius in the attribute
`rounding`. The runtime fills the box with the attribute `background` of the term, behind the text,
and draws the attribute `outline` along its edge, as wide as the attribute `outline-width`. A
`background` of `none` fills nothing, and an `outline` of `none` draws nothing. `outline-width`,
`padding` and `rounding` are in screen pixels. A box does not change where the runtime shows the
text of the formula. The pointer is on a term while it is inside the box of the term, or the box of
a term that the term holds.
```

So `(move f.v.background (from #'transparent') (to #'yellow') (duration 0.2))` fades a box in behind
the term `v`. With `\term{all}{\term{top}{a} + b}` in the string of a formula, the pointer is on
`all` wherever it is on `top`, even where the `padding` of `top` puts its box outside the box of
`all`.

This rule exists to fix what the `opacity` of a term fades.

```{rule} term-opacity
The attribute `opacity` of a term ({numref}`terms`) is how opaque the runtime shows the text and the
box of the term ({numref}`term-box`) as a whole, with every term that it holds.
```

So `(move f.v.opacity (to 0.3) (duration 0.2))` fades the text of the term `v`, its background and
its outline together.

This rule exists so that a formula can show a term only while a condition holds.

```{rule} term-exists
A formula has at most one `(exists-when N C)` for each term N, and C is a `bool`. The term N does
not exist while C is false, and neither does a term that N holds. The runtime shows the formula
without a term that does not exist, the pointer is never on such a term, and every read of the term
or of one of its attributes evaluates to `none`. The type of a read of N, of a term that N holds, or
of an attribute of either, includes `none`.
```

So with `(bool on true)` and `(exists-when a on)` in a formula `f`, `f.a.opacity` has the type
`unit|none`, and `(real o f.a.opacity)` is a compile error ({numref}`none-only-where-allowed`).

:::{admonition} Code differs
:class: note
A read of an attribute of a term that has an `exists-when`, or of a term inside it, has a type
without `none`. Bead mtp-ydd4.7.115.
:::

This rule exists so that a formula can set an attribute once for all its terms.

```{rule} formula-defaults
A `(defaults (A V)…)` in a formula sets `A` to `V` on each term whose `(term …)` form does not set
`A`, or that has no `(term …)` form. Each `A` must be a named argument of a term
({numref}`terms`), or it is a compile error.
```

So in `(formula f $'\term{a}{x} + \term{b}{y}' (defaults (padding 3)) (term a (padding 1)))`, the
padding of `a` is 1 and the padding of `b` is 3. `(defaults (width 3))` in a formula is a compile
error, since a term has no `width`.

:::{admonition} Code differs
:class: note
A `(defaults)` with no items compiles in a formula. Bead mtp-ydd4.7.117.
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
  LISTENERS:(on-click|on-enter|on-leave|on-live|on-quiet|let|foreach)*)
```

`FORMULA` is the formula that the runtime shows. A `kind` that is not known when compiling
({numref}`known-when-compiling`) is a compile error. The runtime shows the formula on its own line
with `'block'`, and inside the sentence around the display with `'inline'`. `LISTENERS` are the
{term}`listeners <listener>` of the display ({numref}`listeners-in-views`).
````

So with `(display d f (kind 'inline'))`, the runtime shows `f` inside a sentence. With `(string k
'block')` and a text field that writes to `k`, `(display d f (kind k))` is a compile error.
`(display d)` is a compile error, since `FORMULA` has no `?` in the signature and so may not be left
out ({numref}`form-template`), and `(display d f (label 'f'))` is one, since the body of a display
holds no `(label …)` ({numref}`contexts`). With two formulas `f` and `g` and `(bool on true)`,
`(display d (if on f g))` shows `f` while `on` is true and `g` while it is false.

:::{admonition} Code differs
:class: note
The .mtpc of `(display d (if on f g))` holds no formula for the display, so the runtime has nothing
to show. `(display d f g)` compiles, though a display has one positional argument
({numref}`form-template`), and `g` is not used. Bead mtp-ydd4.7.116.
:::

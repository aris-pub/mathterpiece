(formulas-page)=
# Formulas

This page defines formulas, their terms and displays. A display is a view, and the runtime shows
its formula on the page.

## Formulas and terms

This rule exists so that every term of a formula is known when compiling.

```{rule} formula-terms
A formula's string is its positional argument, any expression that evaluates to a string known when
compiling. The formula has a term `N` for each `\term{N}{…}` in it, and terms may nest. A string
that marks one name twice is a compile error.
```

So `\term{all}{\frac{\term{top}{a}}{b}}` marks the term `all` and, inside it, the term `top`.

This rule exists to fix the attributes of a term, so that a writer may change how a display shows part of a formula.

````{rule} terms
A term is an object whose attributes are set by its `(term N …)` form, with this signature, and
have their defaults when the formula has no such form for the term:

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

`TEX` is the attribute `tex`, which the runtime shows in place of the text that `\term{N}{…}` marks,
and which is that text when it is left out. A `fill` of `none` is the color of the page around the
formula. `background` is a box drawn behind the term, and `outline` a line drawn around it, of width
`outline-width`, each reaching `padding` past the term with corners of radius `rounding`, and
neither moves the text around the term. `outline-width`, `padding` and `rounding` are in screen
pixels. While an `(exists-when N C)` of the formula is false, the runtime shows the formula without
the term N.
````

So with `\term{v}{}` in the string of a formula `f` and `(real q 1)` in its body,
`(term v f'{(* 2 q):.2f}')` shows the value of `2q`, typeset again when `q` changes, and
`(move f.v.background (from #'transparent') (to #'yellow') (duration 0.2))` fades a box in behind
it.

This rule exists so that a formula can set an attribute once for all its terms.

```{rule} formula-defaults
A `(defaults (A V)…)` in a formula sets `A` to `V` on each term whose `(term …)` form does not set `A`,
or that has no `(term …)` form.
```

The `(defaults …)` of a formula is a named argument, so it must come after the string and before
the body ({numref}`named-arguments-first`). The body may hold `(term …)` forms, `exists-when` forms
and variables. So `(formula f $'\term{a}{x}' (defaults (padding 3)) (term a (fill #'red')))` is
allowed, and the same formula with the string after the `(defaults …)`, or after a `(term …)`, is a
compile error.

:::{admonition} Code differs
:class: note
The compiler rejects a formula string known when compiling that is an interpolated string with a
term in it: with `(real m const@2)`, `(formula f f'x^{m} + \\term{a}{y}')` is the error "the
string of a formula is a string known when compiling" (`_Prover.object` in
mathterpiece/middle/prove.py). `(formula f f'x^{m} + y')` compiles. Bead mtp-33l1.
:::

## Displays

This rule exists to fix the arguments of a display, so that the compiler can check every display in a source.

````{rule} display-signature
A display has this signature:

```mtp-sig
(display NAME FORMULA:formula
  (kind:(string (one-of 'block' 'inline')) 'block')
  (doc:string '')
  LISTENERS:(on-click|on-drag|on-enter|on-leave|on-live|on-quiet|let|foreach)*)
```

`FORMULA` is the formula that the runtime shows, and a display with no `FORMULA` is a compile
error. The `kind` must be known when compiling
({numref}`known-when-compiling`), and a `kind` that is not known when compiling is a compile error.
With `'block'`, the runtime shows the formula on its own line, and with `'inline'`, inside the
sentence around the display. `LISTENERS` are the listeners of the display
({numref}`listeners-in-views`). A form whose head is not an argument of a display, and does not
name a declaration, is a compile error that names the head.
````

So with `(display d f (kind 'inline'))`, the runtime shows `f` inside a sentence. With
`(string k 'block')` and a text field that writes to `k`, `(display d f (kind k))` is a compile
error. `(display d)` and `(display d f (label 'f'))` are compile errors too, the second with the
message "a display has no argument 'label'".

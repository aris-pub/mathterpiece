# Every form, with an example

Each table has one row for each form. The last column is an example that compiles in the place
named above the table. The examples use these names:

<!-- names -->

```mtp
(real a 1 (>= 0) (<= 5))
(real b 2 (>= 0) (<= 5))
(int n 3 (>= 1) (<= 8))
(bool on true)
(string word 'sum')
(point p [1 1])
(angle t 30)
(list xs const@{3 1 2})
(func f ((real x)) (* x x))
(formula eq $'x = \term{v}{}' (term v f'{a:.1f}'))
```

<!-- shapes -->

```mtp
(scene s
  (circle c (r 1) (fill #'teal'))
  (circle d (pos [3 0]))
  (line l (from [0 0]) (to [2 1]) (stroke #'gray'))
  (group g (circle_ (r 0.2)) (circle_ (x 1) (r 0.3))))
```

Contents: [names that are taken](#names-that-are-taken), [values](#values), [the top level](#the-top-level), [variables](#variables),
[types](#types), [shapes](#shapes), [arguments of every shape](#arguments-of-every-shape),
[groups](#groups-and-what-else-holds-shapes), [views](#views), [controls](#controls),
[listeners](#listeners), [movements](#movements), [conditions and none](#conditions-and-none),
[functions](#functions), [numbers](#numbers), [angles](#angles), [points](#points),
[colors](#colors), [lists](#lists), [strings](#strings),
[the standard library](#the-standard-library).

## Names that are taken

No variable, shape, control, function, parameter or `let` name may have one of these names. Add a
second word, as in `curve-1`, `gear-ratio` or `unit-length`. A name that you import is taken too, for
each declaration at the top level.

<!-- taken -->

```text
and angle animation arc as at-once bezier bool button canvas circle collect color color-of
colormap column complex component concat cond const control curve display doc ease ellipse
exists-when false fmt fn font foreach formula free func group if import in-order instant int
interface jump jumper lag let line list list-of listener mod motif move movement movement-group
mover name none nonneg not on-click on-drag on-dragend on-dragstart on-enter on-hide on-leave
on-live on-pointermove on-quiet on-ready on-release on-show on-view or or? page-object palette
parametric play point point-of polygon polyline positioned rand-seed ratio readout real rec record
rect ring row scene shape slider stepper string term text toggle triangle true type type-of unit
variant view wait when with-lag writer zero-duration
```

Argument names such as `x`, `r`, `size`, `step`, `from` and `label` are free.

## Values

Anywhere that a value is expected:

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| number | an int, a real, or an exact fraction | `3` `-0.5` `1e-3` `2/3` |
| bool | `true` or `false` | `true` |
| string | text in single quotes, with `\'` for a quote | `'it\'s'` |
| string with values | `f'…'`, with each value in braces, and a format after `:` | `f'a = {a:.2f}'` `f'{(* 2 a):.0f}'` |
| string for LaTeX | `$'…'`, in which a backslash is a plain character | `$'\frac{1}{2}'` |
| color | a CSS color name or hex digits | `#'crimson'` `#'e76f51'` |
| point | `[x y]`, exactly two numbers, no comma | `[1 (* 2 a)]` |
| list | `{…}`, no commas | `{1 2 3}` `{[0 0] [1 1]}` |
| item of a list | brackets after a name, the first index is 0, and -1 is the last item | `xs[0]` `xs[-1]` `xs[0:2]` |
| attribute | a dot after a name | `c.r` `c.pos.x` `xs.length` `p.y` |
| a value that is not there | `none` | `none` |

## The top level

A source holds only these forms at its top level, and at most one `scene`. Each name is declared
before it is used.

<!-- check: top -->

| Form | What it is | Example |
|---|---|---|
| comment | from `;` to the end of the line | `; a comment` |
| `import` | names from a file of the library, or the whole file, whose names are then written `math.gcd` | `(import math gcd)` `(import math)` |
| variable | a value with a type and a name | `(real k 2 (>= 0) (<= 4))` |
| `func` | a function: name, parameters with types, one expression | `(func twice ((real x)) (* 2 x))` |
| `type` | a name for a type with conditions | `(type share real (>= 0) (<= 1))` |
| `interface` | the attributes that a parameter must have | `(interface round (real r))` |
| `record` | several values under one name | `(record sun (real r const@0.8) (color paint #'gold'))` |
| `palette` | several colors under one name | `(palette sea (deep #'navy') (foam #'azure'))` |
| `colormap` | a function from 0 to 1 to a color | `(colormap heat {#'navy' #'crimson' #'gold'})` |
| `font` | a font, with its size in pixels | `(font big (size 24) (weight 700))` |
| `motif` | a shape of your own, made of other shapes | `(motif dot ((nonneg size 0.1)) (circle_ (r size)))` |
| `variant` | a shape with some arguments already set | `(variant guide () (line_ (stroke #'gray') (dash {4 4})))` |
| `animation` | a movement with parameters | `(animation hop ((circle q)) (move q.y (to 1) (duration 0.3)))` |
| `movement` | one movement with a name | `(movement grow a (to 5) (duration 1))` |
| `formula` | LaTeX with parts that may change | `(formula area $'\pi r^2')` |
| `scene` | all the shapes, the first one at the bottom | `(scene plane (background #'ivory') (circle_ (r a)))` |
| `foreach` | a copy of its items for each number | `(foreach k 3 (bool @'lit-{k}' false))` |

The views and the controls are at the top level too. They have their own tables below.

## Variables

<!-- check: top -->

| Form | What it is | Example |
|---|---|---|
| free | the value is a plain number, string or point: a control or a drag may change it | `(real k 2)` |
| bound | the value is computed from other variables, and follows them: nothing may write to it | `(real k (* 2 a))` |
| `const@` | the value never changes | `(real k const@4)` |
| `free@` | computed from others at the start, and free after that | `(real k free@(* 2 a))` |
| condition on a number | the smallest and the largest value | `(real k 1 (>= 0) (<= 4))` `(real k 1 (> 0))` |
| `one-of` | the only values allowed | `(string side 'left' (one-of 'left' 'right'))` |
| `length` | the length of a list | `(list[real] ys {1 2} (length 2))` |
| angle | degrees that start again at 0 after 360 | `(angle turn-by 40)` |
| number that starts again | an interval of your own | `((modular int 0 12) hour 3)` |

## Types

As the head of a variable or of a parameter:

<!-- check: type -->

| Type | Its values | Example |
|---|---|---|
| numbers | `int` whole, `real` any, `nonneg` from 0, `unit` from 0 to 1 | `int` `real` `nonneg` `unit` |
| with conditions | a type in parentheses with its conditions | `(real (>= 0) (<= 1))` |
| others | | `bool` `string` `color` `point` `angle` |
| list | a list whose items have one type | `list[real]` `list[point]` |
| function | the types of the parameters, then the type of the result | `func[real real]` `curve` |
| shape | any shape, or one kind | `shape` `circle` `group` |

`none` is a value of a type only when the type is written with `|none`:

```mtp
(real a 1)
(real|none inverse (/ 1 a))
(readout r (or? f'{inverse:.2f}' 'not defined'))
```

## Shapes

In the `scene`, or in a `group`. Write a name after the head, or an underscore at the end of the
head for a shape with no name: `(circle c …)` or `(circle_ …)`.

<!-- check: scene -->

| Form | What it is | Example |
|---|---|---|
| `circle` | center at `pos`, radius `r` | `(circle e (pos [1 2]) (r 0.5))` |
| `ellipse` | radius `rx` across and `ry` up | `(ellipse_ (rx 2) (ry 1))` |
| `rect` | its center is at `pos`. Set both `rx` and `ry` for round corners | `(rect_ (pos [1 0.5]) (width 2) (height 1))` |
| `line` | from one point to another | `(line_ (from [0 0]) (to p) (stroke #'gray'))` |
| `polyline` | an open path through a list of points | `(polyline_ (points {[0 0] [1 2] [2 0]}) (stroke #'gray'))` |
| `polygon` | the region inside a closed path | `(polygon_ (points {[0 0] [1 2] [2 0]}) (fill #'gold'))` |
| `triangle` | corners `a`, `b` and `c` | `(triangle_ (a [0 0]) (b [2 0]) (c p))` |
| `bezier` | a curve bent by one or two controls | `(bezier_ (from [0 0]) (to [2 0]) (controls {[1 2]}) (stroke #'gray'))` |
| `arc` | a part of a circle, from one angle in degrees to another | `(arc_ (r 1) (from 0) (to 90) (stroke #'gray'))` |
| `ring` | the region between two circles, or a sector of it | `(ring_ (r 1) (width 0.3) (from 0) (to 120))` |
| `text` | one line of plain text, no LaTeX | `(text_ f'{a:.1f}' (pos [0 1]) (halign 'middle'))` |
| `parametric` | a curve through the points that a function gives | `(parametric_ (range -2 2 (num 100)) (fn x [x (f x)]) (stroke #'gray'))` |

## Arguments of every shape

Lengths and positions are in the units of the scene. A stroke width, a dash and a font size are in
pixels of the screen.

<!-- check: shape -->

| Argument | What it is | Example |
|---|---|---|
| `pos`, `x`, `y` | the position. Lines and polygons have none: they have points | `(pos [1 2])` `(x a)` |
| `fill` | the color inside, black on a light page and white on a dark one when left out | `(fill #'gold')` `(fill none)` |
| `stroke`, `stroke-width` | the outline, which is `none` when left out | `(stroke #'gray') (stroke-width 2)` |
| `opacity`, `fill-opacity`, `stroke-opacity` | from 0 to 1 | `(opacity 0.5)` `(fill-opacity 0.2)` |
| `dash` | lengths of the dashes and the gaps, in pixels | `(dash {6 4})` |
| `line-cap`, `line-join` | the ends and the corners of the outline | `(line-cap 'round')` `(line-join 'round')` |
| `drawn` | the share of the outline that is drawn | `(drawn 0.5)` |
| `shift` | a move, after the turn | `(shift [1 0])` `(shift-x a)` |
| `rotate` | a turn in degrees around `[0 0]`, not around the center of the shape | `(rotate 45)` |
| `scale-x`, `scale-y` | a stretch from `[0 0]` | `(scale-x 2)` |
| `pointer-events` | with `false`, a press goes to the shape under this one | `(pointer-events false)` |
| `doc` | a note, always the last argument | `(fill none) doc@'the frame'` |

On a line, a polyline, a bezier and an arc:

<!-- check: line -->

| Argument | What it is | Example |
|---|---|---|
| `head-start`, `head-end` | an arrow head: `'dart'`, `'curved'`, `'open'`, `'bar'` or `'dot'` | `(stroke #'gray') (head-end 'dart')` |
| `head-size` | its size, which also grows with the stroke width | `(stroke #'gray') (head-end 'dart') (head-size 1.5)` |

On a text:

<!-- check: text -->

| Argument | What it is | Example |
|---|---|---|
| `halign` | `'start'`, `'middle'` or `'end'` | `(halign 'middle')` |
| `valign` | `'top'`, `'middle'`, `'baseline'` or `'bottom'` | `(valign 'middle')` |
| `face` | the font | `(face (font_ (size 20)))` |

## Groups and what else holds shapes

<!-- check: scene -->

| Form | What it is | Example |
|---|---|---|
| `group` | shapes that move and turn together. It has a `shift`, and no `pos` | `(group h (shift [2 0]) (rotate 30) (rect_) (circle_))` |
| `defaults` | arguments for each shape in the group that does not set them | `(group_ (defaults (stroke #'gray') (fill none)) (circle_) (rect_))` |
| `clip` | the group is drawn only inside this shape | `(group_ (clip (circle_ (r 1))) (rect_ (width 3) (height 0.5)))` |
| `fixed-size` | one unit in the group is one pixel, at each size of the canvas | `(group_ (shift [1 1]) (fixed-size true) (circle_ (r 6)))` |
| `row`, `column` | shapes side by side, or one below the other. No text in them | `(row_ (gap 0.1) (rect_) (rect_))` `(column_ (gap 0.1) (rect_) (rect_))` |
| `foreach` | a copy for each number from 0 up to the count, or for each item of a list | `(foreach k 5 (circle_ (x k) (r 0.3)))` `(foreach q xs (circle_ (r q)))` |
| `foreach`, several names | each combination | `(foreach ((i 3) (j 4)) (circle_ (pos [i j]) (r 0.2)))` |
| name made from a value | needed when copies have names | `(foreach k 3 (circle @'dot-{k}' (x k) (r 0.1)))` |
| `let` | names for values, for the items inside | `(let ((h (* 2 a)) (q [h h])) (circle_ (pos q)))` |
| variable in the scene | computed from shapes, such as points that the reader drags. A readout may read it too | `(real gap-between (dist c.pos d.pos))` |
| `like` | the arguments of an earlier shape of the same kind | `(circle e (like c) (x 2))` |

A shape that exists only while a condition is true has `|none` after its head:

```mtp
(bool on true)
(scene s
  (circle|none c (r 1))
  (exists-when c on))
(canvas v (x -2) (y -2) (width 4) (height 4) s)
(toggle show on (label 'show the circle'))
```

The `|none` alone hides nothing: the shape is drawn until its `exists-when` is false or one of its
arguments is `none`.

## Views

<!-- check: top -->

| Form | What it is | Example |
|---|---|---|
| `canvas` | a drawing of the scene. `x` and `y` are its lower left corner. Write all four of `x`, `y`, `width` and `height`, or none to fit the shapes | `(scene s (circle_)) (canvas v (x -2) (y -2) (width 4) (height 4) s)` |
| `canvas` of some shapes | names of shapes in place of the scene, also with `when` | `(scene s (circle e) (rect h)) (canvas v e (when on h))` |
| `pan`, `zoom` | whether and how far the reader may move the view | `(scene s (circle_)) (canvas v (pan true) (zoom 1 8) s)` |
| `readout` | text inside a sentence of the page | `(readout r f'{a:.2f}')` |
| `display` | a formula on the page | `(display shown eq)` `(display shown eq (kind 'inline'))` |
| `term` | a part of a formula that has a value or a color | `(formula sq $'\term{w}{a^2} = \term{u}{}' (term w (fill #'crimson')) (term u f'{(* a a):.1f}'))` |

## Controls

<!-- check: top -->

| Form | What it is | Example |
|---|---|---|
| `slider` | sets a free number. It needs `from` and `to` | `(slider by a (from 0) (to 5) (step 0.5) (label 'a'))` |
| `range-slider` | sets the two ends of an interval | `(range-slider ends a b (from 0) (to 5) (label 'from a to b'))` |
| `dial` | sets an `angle` | `(dial turning t (step 15) (label 'angle'))` |
| `number-field` | a box with a number | `(number-field count n (label 'n'))` |
| `text-field` | a box with a text | `(text-field typed word (label 'word'))` |
| `toggle` | a checkbox for a `bool` | `(toggle shown on (label 'show'))` |
| `select` | one value of several. `kind` is `'menu'`, `'buttons'` or `'radio'` | `(select pick n (kind 'buttons') (label 'n') (opt 1 'one') (opt 2 'two'))` |
| `multi-select` | any number of values, in a list | `(list[int] ks {1}) (multi-select pick ks (kind 'checkbox') (opt 1) (opt 2))` |
| `button` | starts a movement | `(button go (move a (to 5) (duration 1)) (label 'go'))` |
| `play` | a movement with a play button and a bar | `(play run (move a (from 0) (to 5) (duration 3)) (label 'run'))` |
| `play` with steps | a bar with a label for each member of the `in-order` | `(play run (in-order (jump n 1) (jump n 2)) (buttons true) (labels 'one' 'two'))` |
| `stepper` | two arrows that go through the members of an `in-order` | `(stepper steps (in-order (jump n 1) (jump n 2)) (label 'steps'))` |

Arguments of every control:

<!-- check: control -->

| Argument | What it is | Example |
|---|---|---|
| `label` | the text beside the control, also for a screen reader. On a play and a stepper, only for a screen reader | `(label 'radius')` |
| `active` | while it is false, the control is turned off | `(active on)` |
| guard | a limit at the end, which a write never passes | `(label 'a') (<= a b)` |

## Listeners

In the body of a canvas, after the scene:

<!-- check: canvas -->

| Form | When it starts, and what it does | Example |
|---|---|---|
| `on-drag` its own position | a drag moves the shape | `(on-drag c c.pos)` `(on-drag c c.x)` `(on-drag g g.shift)` |
| `on-drag` with a guard | the shape stays within limits | `(on-drag c c.pos (>= c.x 0) (<= c.x 4))` |
| `on-drag` a variable | `(as q)` names the place to which the drag brings the shape | `(on-drag c (as q) (jump a q.x))` |
| `on-drag` around a center | drag a small shape on the circle, not the disk itself. Subtract a center that is not `[0 0]` | `(on-drag d (as q) (jump t (or? q.arg t)))` `(on-drag d (as q) (jump t (or? (. (- q [2 0]) 'arg') t)))` |
| `on-dragstart`, `on-dragend` | when a drag starts, and when it ends | `(on-dragend c (move c.pos (to [0 0]) (duration 0.3)))` |
| `on-click` | a click or a tap on the shape, or anywhere on the canvas | `(on-click c (jump on (not on)))` `(on-click (jump n (+ n 1)))` `(on-click (as q) (jump p q))` |
| `on-release` | the pointer is let go over the shape | `(on-release c (jump n 1))` |
| `on-enter`, `on-leave` | the pointer comes onto the shape, and leaves it. On a phone: a tap on it, and a tap elsewhere | `(on-enter c (jump on true)) (on-leave c (jump on false))` |
| `on-pointermove` | the pointer moves over the shape, or over the whole canvas | `(on-pointermove p)` `(on-pointermove c (as q) (jump p q))` |
| `on-view` | once, when the canvas first comes into view | `(on-view (move a (to 5) (duration 1)))` |
| `on-ready` | once, right after that. It may repeat without end | `(on-ready (move a (to 5) (duration 1)))` |
| `on-live`, `on-quiet` | the reader presses the hand in the corner. The figure is a still picture before | `(on-live (jump on true)) (on-quiet (jump on false))` |

`on-show` and `on-hide` start when a `(when …)` in the canvas starts and stops drawing a shape. Each
one has to write both `drawn` and `opacity`:

```mtp
(bool on true)
(scene s (circle c (fill #'teal')))
(canvas v (x -2) (y -2) (width 4) (height 4)
  (when on c)
  (on-show c (at-once (jump c.drawn 1)
    (move c.opacity (from 0) (to 1) (duration 0.4))))
  (on-hide c (in-order (move c.opacity (to 0) (duration 0.4))
    (jump c.drawn 0))))
(toggle show on (label 'show'))
```

In a `display`, a listener is on a term of the formula:

<!-- check: display -->

| Form | When it starts | Example |
|---|---|---|
| `on-click`, `on-enter`, `on-leave` | as on a shape | `(on-click eq.v (jump on true))` |

## Movements

In a button, a play, a stepper or a listener:

<!-- check: movement -->

| Form | What it is | Example |
|---|---|---|
| `move` | changes a free value over a number of seconds. With no `duration`, it changes at once | `(move a (to 5) (duration 1))` `(move c.pos (to [1 1]) (duration 0.5))` |
| `move` with `from` | first jumps to `from` | `(move a (from 0) (to 5) (duration 1))` |
| `jump` | changes a value at once. The only way for a `bool` or a string | `(jump on (not on))` `(jump word 'product')` |
| `in-order` | one after another | `(in-order (move a (to 5) (duration 1)) (wait 0.5) (move a (to 0) (duration 1)))` |
| `at-once` | together | `(at-once (move a (to 5) (duration 1)) (move b (to 0) (duration 1)))` |
| `with-lag` | each one a share of the duration after the one before | `(with-lag (defaults (lag 0.2) (duration 1)) (move a (to 5)) (move b (to 0)))` |
| `wait` | a pause in seconds, inside one of these groups | `(in-order (wait 1) (jump on false))` |
| `defaults` | a duration and an ease for the members | `(in-order (defaults (duration 0.5)) (move a (to 5)) (move b (to 0)))` |
| `rounds` | how often it repeats, `none` for without end | `(in-order (rounds none) (move a (from 0) (to 5) (duration 2)))` |
| `foreach` | one movement for each copy | `(at-once (foreach q g.members (move q.r (to 0.1) (duration 1))))` |
| `ease` | how the speed changes: a function, mostly from the file `eases` | `(move a (to 5) (duration 1) (ease (fn ((unit u)) (* u u))))` |

## Conditions and none

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `if` | always three parts | `(if (> a 1) 'big' 'small')` |
| `cond` | the last clause is `else` | `(cond ((< a 1) 'low') ((< a 3) 'middle') (else 'high'))` |
| `when` | the value, or `none` | `(when on 3)` |
| `and`, `or`, `not` | on bools | `(and on (> a 1))` `(or on (not on))` |
| comparison | exactly two values | `(= n 3)` `(!= n 3)` `(<= a b)` |
| `or?` | the first value, or the second when the first is `none` | `(or? (/ 1 a) 0)` |
| `none?`, `some?` | whether a value is `none`, or is not. As the test of an `if`, it helps the compiler only for a name, not for a part such as `p.arg` | `(none? (/ 1 a))` `(some? (/ 1 a))` |
| `let` | names for values inside one expression | `(let ((h (* 2 a)) (k (+ h 1))) (* h k))` |

## Functions

<!-- check: top -->

| Form | What it is | Example |
|---|---|---|
| `func` | each parameter is `(TYPE NAME)`, or `(TYPE NAME DEFAULT)` | `(func line-at ((real x) (real slope 1)) (* slope x))` |
| `func` that calls itself | needs the type of its result | `(func[int] fact ((int k)) (if (<= k 1) 1 (* k (fact (- k 1)))))` |
| `func` that may give `none` | allowed: the reader of the value handles it with `or?` | `(func inverse ((real x)) (/ 1 x)) (real k (or? (inverse a) 0))` |
| `fn` | a function with no name, for `map` and others. Its parameter needs no type there | `(list ys (map xs (fn x (* 2 x))))` |

## Numbers

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `+` `-` `*` | any number of values | `(+ a b 1)` `(- a)` `(* 2 a b)` |
| `/` `^` `mod` | exactly two values | `(/ a 2)` `(^ a 2)` `(mod n 2)` |
| rounding | `round`, `floor` and `ceil` give an int, `places` keeps decimals | `(round a)` `(floor a)` `(ceil a)` `(places a 2)` |
| roots and powers | `log` has the base as its second value | `(sqrt a)` `(exp a)` `(or? (log a 10) 0)` |
| others | | `(abs a)` `(sign a)` `(min a b)` `(max 0 a)` |
| `lerp` | the value between two others at a share from 0 to 1. Also for points and colors | `(lerp 0 10 0.3)` `(lerp [0 0] [2 2] 0.5)` |
| `clamped` | a value kept between two others. Also for points: kept in a rectangle with these two corners | `(clamped a 0 1)` `(clamped [5 0] [-1 -1] [1 1])` |
| constants | | `pi` `tau` `euler` |

## Angles

An angle that is drawn is always in degrees.

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `sind`, `cosd`, `tand` | of degrees | `(sind 90)` `(cosd t)` |
| `sin`, `cos`, `tan` | of radians | `(sin pi)` `(cos a)` |
| `asind`, `acosd`, `atand` | the angle in degrees | `(atand 1)` |
| `asin`, `acos`, `atan` | the angle in radians | `(atan a)` |
| `rad`, `to-rad` | radians to degrees, and degrees to radians | `(rad pi)` `(to-rad 180)` |
| `unwrap` | the plain number of an `angle`, which `<`, `/` and `(to …)` need | `(unwrap t)` `(< (unwrap t) 90)` |

## Points

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `polar` | the point at a distance from `[0 0]`, in a direction in degrees | `(polar 1 t)` |
| arithmetic | sums of points, and a point times a number | `(+ p [1 0])` `(* 2 p)` `(- p c.pos)` |
| `dist` | the distance between two points | `(dist p [0 0])` |
| `.mod`, `.arg` | the distance from `[0 0]`, and the direction from 0 to 360, an `angle` that is `none` for `[0 0]`. As a number: `unwrap` first, then `or?` | `p.mod` `(or? (unwrap p.arg) 0)` `(or? p.arg t)` |
| box of a shape | `top`, `bottom`, `left`, `right`, `top-left` and so on, with a gap | `(top c 0.1)` `(bottom-right c)` |

## Colors

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `mix` | between two colors | `(mix #'crimson' #'gold' 0.5)` |
| `tint`, `shade` | mixed with white, or with black | `(tint #'crimson' 0.3)` `(shade #'crimson' 0.3)` |
| `light-dark` | the first on a light page, the second on a dark one | `(light-dark #'navy' #'skyblue')` |
| `rgb` | each channel from 0 to 1, and an opacity | `(rgb 0.2 0.4 0.9)` `(rgb 0.2 0.4 0.9 0.5)` |

## Lists

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `range` | from the first number up to the second, without it | `(range 0 5)` `(range 0 1 (gap 0.1))` |
| `range` with `num` | this many numbers, with both ends | `(range 0 1 (num 50))` |
| `map` | the list first, then the function | `(map xs (fn x (* x x)))` |
| `where`, `first` | the items for which the function is true, and the first of them | `(where xs (fn x (> x 1)))` `(first xs (fn x (> x 1)))` |
| `sum`, `count`, `any`, `all` | | `(sum xs)` `(count xs (fn x (> x 1)))` `(any xs (fn x (= x 2)))` |
| `reduce` | the list, the start, and a function of the result so far and an item | `(reduce xs 1 (fn (so-far x) (* so-far x)))` |
| `sorted`, `reversed` | | `(sorted xs (fn x x))` `(reversed xs)` |
| `joined`, `slice`, `repeated`, `distinct` | | `(joined xs {4 5})` `(slice xs 0 2)` `(repeated 0 4)` `(distinct xs)` |
| `has?`, `index` | whether a value is an item, and its place | `(has? xs 2)` `(index xs 2)` |
| `min` and `max` with `key` | the item with the smallest or the largest value | `(min xs (key (fn x (abs (- x 2)))))` |
| `somes` | the items that are not `none` | `(somes {1 none 2})` |
| `collect` | a list comprehension | `(collect x xs (where (> x 1)) (* x x))` |

## Strings

<!-- check: value -->

| Form | What it is | Example |
|---|---|---|
| `concat` | strings only, joined | `(concat 'a' word)` |
| `fmt` | a number as text, with a format as in Python | `(fmt a '.2f')` |

## The standard library

Import each name that you use.

<!-- check: source -->

| File | Its names | Example |
|---|---|---|
| `marks` | `axes`, `grid`, `angle-mark`, `measure`: motifs. `tick-gap`: a function | `(import marks axes) (scene s (axes_ (left -3) (right 3) (bottom -2) (top 2) (ticks 1)))` `(import marks grid) (scene s (grid_ (left -3) (right 3) (bottom -2) (top 2)))` `(import marks angle-mark) (scene s (angle-mark_ (pos [0 0]) (from 0) (to 60) (label '60°')))` `(import marks measure) (scene s (measure_ (from [0 0]) (to [2 0]) (label '2')))` |
| `style` | colors with a light and a dark value: `red`, `orange`, `yellow`, `green`, `teal`, `blue`, `purple`, `pink`, `paper`, `ink`, `soft`, `accent`, `gray-0` to `gray-1000`. Fonts: `label`, `variable`, `number`, `code`, `serif`, `sans`, `mono`, `math` | `(import style ink accent variable) (scene s (circle_ (fill accent)) (text_ 'x' (face variable) (fill ink)))` |
| `colors` | palettes `okabe-ito` (safe for color blindness) and `tab10`, colormaps `viridis`, `magma`, `cividis`, `blue-white-red` | `(import colors okabe-ito) (scene s (circle_ (fill okabe-ito.vermillion)))` `(import colors viridis) (scene s (circle_ (fill (viridis 0.4))))` |
| `eases` | `linear`, and `cubic-`, `back-`, `spring-`, `elastic-`, `bounce-` with `in`, `out` or `in-out` | `(import eases cubic-in-out) (real k 0) (button go (move k (to 1) (duration 1) (ease cubic-in-out)) (label 'go'))` |
| `animations` | `fade-in`, `fade-out`, `draw-on`, `pulse` | `(import animations pulse) (scene s (circle c)) (button go (pulse c) (label 'pulse'))` |
| `math` | `rescaled`, `smoothstep`, `sigmoid`, `mean`, `factorial`, `binomial`, `gcd` | `(import math sigmoid) (real a 1) (real k (sigmoid a))` |
| `geometry` | `midpoint`, `rotated`, `dot`, `cross`, `normalized`, `line-meet`, `line-circle-meet`, `circle-meet`, `segment-box-meet`, `projection`, `nearest-point-on-segment`, `angle-bisector`, `circumcenter`, `has-point?`, `snapped`, `snapped-to-grid` | `(import geometry snapped) (point m (snapped [1 1] {[0 0] [1 1.05]} 0.1))` `(import geometry midpoint) (point m (midpoint [0 0] [2 2]))` `(import geometry rotated) (point m (rotated [1 0] 90))` |
| `strings` | `superscript`, `subscript`, for plain text | `(import strings superscript) (readout r f'2{(superscript 10)}')` |
| `rand` | `rand`, `rand-int`, `choice`, `shuffled`, and the movement `dice-roll`, which draws every random value of the source again. A call is never in a `func` or a `fn`: see [patterns.md](patterns.md#many-random-values) | `(import rand rand-int dice-roll) (int n (rand-int 1 6)) (button roll (dice-roll) (label 'roll'))` |

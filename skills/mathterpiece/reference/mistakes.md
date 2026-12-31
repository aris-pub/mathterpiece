# Mistakes from other languages

Each row was found by writing figures from habit and running `mtp check`. In the tables of the
first part, the left column is an error and the right column compiles. In
[the second part](#sources-that-compile-and-draw-something-else), both compile, and the left one
draws something that you did not want: no command finds these mistakes, so read that part before you
look at your figure.

The examples use the names declared at the top of [forms.md](forms.md).

## From Lisp, Clojure and Scheme

At the top level:

<!-- wrong: top -->

| Not this | But this | Why |
|---|---|---|
| `(def k 1)` | `(real k 1)` | a declaration starts with its type |
| `(define k 1)` | `(real k 1)` | |
| `(let k 1)` | `(real k 1)` | `let` only names values inside another form |
| `(var k 1)` | `(real k 1)` | `var` is for objects, not for numbers |
| `(defn sq [x] (* x x))` | `(func sq ((real x)) (* x x))` | parameters are in `((TYPE NAME) …)`, and `[…]` is always a point |
| `(func sq (x) (* x x))` | `(func sq ((real x)) (* x x))` | each parameter has a type |
| `(func sq (real x) (* x x))` | `(func sq ((real x)) (* x x))` | two pairs of parentheses |
| `(func sq ((x real)) (* x x))` | `(func sq ((real x)) (* x x))` | the type comes first |
| `(func fact ((int k)) (if (<= k 1) 1 (* k (fact (- k 1)))))` | `(func[int] fact ((int k)) (if (<= k 1) 1 (* k (fact (- k 1)))))` | a function that calls itself declares the type of its result |
| `(list ys (1 2 3))` | `(list ys {1 2 3})` | a list is written in braces |
| `(real j (* 2 later)) (real later 1)` | `(real later 1) (real j (* 2 later))` | declare before use |
| `(bool shown #t)` | `(bool shown true)` | |

Where a value is expected:

<!-- wrong: value -->

| Not this | But this | Why |
|---|---|---|
| `(let [h 1] (* h 2))` | `(let ((h 1)) (* h 2))` | parentheses, as in Scheme |
| `(list 1 2 3)` | `{1 2 3}` | `list` is a type and makes nothing |
| `[1 2 3]` | `{1 2 3}` | `[…]` is a point and has exactly two numbers |
| `'(1 2 3)` | `{1 2 3}` | there is no quote |
| `(map (fn x (* x x)) xs)` | `(map xs (fn x (* x x)))` | the list comes first |
| `(map xs (fn [x] (* x x)))` | `(map xs (fn x (* x x)))` | |
| `(nth xs 0)` | `xs[0]` | |
| `(x p)` | `p.x` | a part is read with a dot |
| `(str 'a = ' a)` | `f'a = {a:.1f}'` | |
| `(if (> a 1) 2)` | `(when (> a 1) 2)` | an `if` has three parts |
| `(cond (> a 1) 2 :else 3)` | `(cond ((> a 1) 2) (else 3))` | each clause is in parentheses |
| `(< 0 a 2)` | `(and (< 0 a) (< a 2))` | a comparison has two values |
| `(expt a 2)` | `(^ a 2)` | |
| `(/ 8 2 2)` | `(/ 8 (* 2 2))` | `/` and `^` have two values |

There is no macro, no `do`, no `set!`, no atom and no loop. Values change only through controls,
listeners and movements.

## From Python

<!-- wrong: value -->

| Not this | But this | Why |
|---|---|---|
| `"text"` | `'text'` | only single quotes |
| `(/ a, 2)` | `(/ a 2)` | no commas anywhere |
| `(a + 1)` | `(+ a 1)` | the operator comes first |
| `f'{a + 1}'` | `f'{(+ a 1)}'` | also inside a string |
| `(** a 2)` | `(^ a 2)` | |
| `(pow a 2)` | `(^ a 2)` | |
| `(% n 2)` | `(mod n 2)` | |
| `(== n 2)` | `(= n 2)` | |
| `(range 5)` | `(range 0 5)` | both ends |
| `(range 0 1 0.1)` | `(range 0 1 (gap 0.1))` | |
| `(linspace 0 1 50)` | `(range 0 1 (num 50))` | both ends included |
| `(len xs)` | `xs.length` | |
| `(+ 'n = ' n)` | `f'n = {n}'` | `+` is for numbers and points |
| `(sum 1 2 3)` | `(+ 1 2 3)` | `sum` has one list |
| `-a` | `(- a)` | |
| `(atan2 p.y p.x)` | `(or? (unwrap p.arg) 0)` | `.arg` is the direction in degrees, and `none` for `[0 0]` |
| `(random)` | `0.5` | random values need `(import rand rand)`, then `(rand 0 1)` |

<!-- wrong: top -->

| Not this | But this | Why |
|---|---|---|
| `# a comment` | `; a comment` | |
| `(real my_value 1)` | `(real my-value 1)` | hyphens in names, no underscores |
| `(real line 2)` | `(real line-length 2)` | many plain words are taken, `curve`, `ratio` and `term` too: see [the list](forms.md#names-that-are-taken) |
| `(import math pi)` | `(real half-turn pi)` | `pi`, `sin` and `sqrt` need no import |
| `(scene s (axes_ (left -3) (right 3)))` | `(import marks axes) (scene s (axes_ (left -3) (right 3)))` | each name of the standard library needs an import |
| `(import eases) (button go (move a (to 1) (duration 1) (ease cubic-out)))` | `(import eases cubic-out) (button go (move a (to 1) (duration 1) (ease cubic-out)))` | with a file imported whole, write `eases.cubic-out` |
| `(int half (/ n 2))` | `(int half (floor (/ n 2)))` | a quotient is no int |

## From JavaScript, D3, SVG and CSS

In the scene:

<!-- wrong: scene -->

| Not this | But this | Why |
|---|---|---|
| `(circle_ (cx 1) (cy 2) (r 1))` | `(circle_ (pos [1 2]) (r 1))` | |
| `(circle_ (radius 1))` | `(circle_ (r 1))` | |
| `(circle (r 1))` | `(circle_ (r 1))` | a name, or an underscore after the head |
| `(circle_ (fill red))` | `(circle_ (fill #'red'))` | a bare word is a name of yours |
| `(circle_ (fill 'red'))` | `(circle_ (fill #'red'))` | a string is no color |
| `(circle_ (fill #ff0000))` | `(circle_ (fill #'ff0000'))` | |
| `(circle_ (fill (rgb 255 0 0)))` | `(circle_ (fill (rgb 1 0 0)))` | from 0 to 1 |
| `(circle_ (fill #'rgba(255,0,0,0.5)'))` | `(circle_ (fill (rgb 1 0 0 0.5)))` | |
| `(rect_ (radius 0.1))` | `(rect_ (rx 0.1) (ry 0.1))` | |
| `(line_ (x1 0) (y1 0) (x2 1) (y2 1))` | `(line_ (from [0 0]) (to [1 1]) (stroke #'gray'))` | |
| `(line_ (stroke #'gray') (stroke-dasharray {4 4}))` | `(line_ (stroke #'gray') (dash {4 4}))` | |
| `(line_ (stroke #'gray') (marker-end 'arrow'))` | `(line_ (stroke #'gray') (head-end 'dart'))` | |
| `(path_ (d 'M 0 0 L 1 1'))` | `(polyline_ (points {[0 0] [1 1]}) (stroke #'gray'))` | |
| `(polygon_ [0 0] [1 0] [0 1])` | `(polygon_ (points {[0 0] [1 0] [0 1]}))` | |
| `(text_ (pos [0 1]) 'hi')` | `(text_ 'hi' (pos [0 1]))` | the text comes before the arguments |
| `(text_ a)` | `(text_ f'{a}')` | a text is a string |
| `(text_ 'hi' (font-size 20))` | `(text_ 'hi' (face (font_ (size 20))))` | |
| `(text_ 'hi' (halign 'center'))` | `(text_ 'hi' (halign 'middle'))` | |
| `(circle_ (stroke-width 1px))` | `(circle_ (stroke-width 1))` | numbers have no units |
| `(circle_ (transform 'rotate(45)'))` | `(circle_ (rotate 45))` | |
| `(group_ (fill #'red') (circle_))` | `(group_ (defaults (fill #'red')) (circle_))` | |
| `(group_ (pos [1 0]) (circle_))` | `(group_ (shift [1 0]) (circle_))` | a group has no position, it has a shift |
| `(group_ (circle_) (rotate 45))` | `(group_ (rotate 45) (circle_))` | arguments come before the shapes |
| `(for k (range 0 3) (circle_ (x k)))` | `(foreach k 3 (circle_ (x k)))` | |
| `(foreach k 3 (circle dot (x k)))` | `(foreach k 3 (circle_ (x k)))` | each copy needs a name of its own, or none |
| `(foreach k 3 (circle dot-{k} (x k)))` | `(foreach k 3 (circle @'dot-{k}' (x k)))` | |
| `(circle_ (visible on))` | `(circle_ (opacity (if on 1 0)))` | or `(when on e)` in the canvas |
| `(when on (circle_))` | `(circle_ (opacity (if on 1 0)))` | a scene holds only declarations |

At the top level:

<!-- wrong: top -->

| Not this | But this | Why |
|---|---|---|
| `// a comment` | `; a comment` | |
| `(circle_ (r 1)) (canvas v)` | `(scene s (circle_ (r 1))) (canvas v s)` | shapes are in the scene |
| `(scene s (circle_)) (canvas v (viewBox '0 0 4 4') s)` | `(scene s (circle_)) (canvas v (x 0) (y 0) (width 4) (height 4) s)` | |
| `(scene s (circle_)) (canvas v (width 4) (height 4) s)` | `(scene s (circle_)) (canvas v s)` | all four of `x`, `y`, `width` and `height`, or none |
| `(canvas v s) (scene s (circle_))` | `(scene s (circle_)) (canvas v s)` | declare before use |
| `(scene s (circle_)) (canvas v s (label 'my figure'))` | `(scene s (circle_)) (canvas v doc@'my figure' s)` | only controls have a label |
| `(scene s (circle e (on-click (jump n 1)))) (canvas v s)` | `(scene s (circle e)) (canvas v s (on-click e (jump n 1)))` | listeners are in the body of the canvas |
| `(import marks axes) (scene s (axes_ (x -3 3) (y -2 2)))` | `(import marks axes) (scene s (axes_ (left -3) (right 3) (bottom -2) (top 2)))` | |
| `(slider by a (min 0) (max 5))` | `(slider by a (from 0) (to 5))` | |
| `(slider a (from 0) (to 5))` | `(slider by a (from 0) (to 5))` | the slider has a name of its own, then its target |
| `(slider by (label 'a') a (from 0) (to 5))` | `(slider by a (from 0) (to 5) (label 'a'))` | the target comes before the arguments |
| `(real k 1 (min 0) (max 5))` | `(real k 1 (>= 0) (<= 5))` | |
| `(real k 2) (real m (* 2 k)) (slider by m (from 0) (to 5))` | `(real k 2) (real m (* 2 k)) (slider by k (from 0) (to 5))` | a control writes to a free variable, not to a computed one |
| `(slider by t (from 0) (to 360))` | `(dial by t)` | an `angle` has a dial, a `real` has a slider |
| `(checkbox shown on)` | `(toggle shown on)` | |
| `(stepper steps n)` | `(number-field steps n)` | a stepper goes through movements. For a number, use a `number-field` or a `slider` |
| `(select pick n (options 1 2))` | `(select pick n (opt 1) (opt 2))` | |
| `(readout r a)` | `(readout r f'{a:.2f}')` | a readout holds a string |
| `(readout r f'{a}' (label 'a'))` | `(readout r f'a = {a}')` | |
| `(display shown $'x^2')` | `(formula sq $'x^2') (display shown sq)` | |
| `(formula sq f'x = {a}')` | `(formula sq $'x = \term{u}{}' (term u f'{a:.1f}'))` | a value in a formula is a `term` |

In a canvas:

<!-- wrong: canvas -->

| Not this | But this | Why |
|---|---|---|
| `(on-drag c a)` | `(on-drag c (as q) (jump a q.x))` | a bare target is only the `pos`, `x`, `y` or `shift` of the shape |
| `(on-drag c (as q) (jump p q.pos))` | `(on-drag c (as q) (jump p q))` | `q` is the point itself |
| `(on-drag d (as q) (jump t q.arg))` | `(on-drag d (as q) (jump t (or? q.arg t)))` | `.arg` may be `none` |
| `(on-click c (jump a 1) (jump b 1))` | `(on-click c (at-once (jump a 1) (jump b 1)))` | one movement |
| `(on-hover c (jump on true))` | `(on-enter c (jump on true))` | |

## From Manim and other animation tools

<!-- wrong: movement -->

| Not this | But this | Why |
|---|---|---|
| `(set a 1)` | `(jump a 1)` | |
| `(move a 1)` | `(move a (to 1))` | |
| `(move c (to [1 1]))` | `(move c.pos (to [1 1]) (duration 1))` | a movement changes an attribute, not a shape |
| `(move a (to 1) (duration 1s))` | `(move a (to 1) (duration 1))` | a number of seconds |
| `(move a (to 1) (dur 1))` | `(move a (to 1) (duration 1))` | |
| `(move a (from 0) (duration 1))` | `(move a (from 0) (to 1) (duration 1))` | |
| `(move a (to 1) (duration b))` | `(move a (to 1) (duration 2))` | a duration is a constant |
| `(seq (jump a 1) (jump b 1))` | `(in-order (jump a 1) (jump b 1))` | |
| `(par (jump a 1) (jump b 1))` | `(at-once (jump a 1) (jump b 1))` | |
| `(in-order (duration 1) (move a (to 1)))` | `(in-order (defaults (duration 1)) (move a (to 1)))` | |
| `(at-once (move a (to 1) (duration 1)) (move a (to 0) (duration 1)))` | `(in-order (move a (to 1) (duration 1)) (move a (to 0) (duration 1)))` | two movements never write to one value at one time |
| `(move on (to true) (duration 1))` | `(jump on true)` | |
| `(move c.stroke (to #'red') (duration 1))` | `(move c.stroke (from #'transparent') (to #'red') (duration 1))` | there is no way from `none` to a color |

<!-- wrong: top -->

| Not this | But this | Why |
|---|---|---|
| `(animation go (move a (to 1)))` | `(animation go () (move a (to 1)))` | the list of parameters comes first, also when it is empty |
| `(animation go () (move a (to 1))) (play run go)` | `(animation go () (move a (to 1))) (play run (go))` | |
| `(button go (label 'go') (jump a 1))` | `(button go (jump a 1) (label 'go'))` | the movement comes before the label |
| `(play run (move a (to 1) (duration 1)) (loop true))` | `(play run (in-order (rounds none) (move a (from 0) (to 1) (duration 1))))` | |

## Ranges, `none` and motifs

The compiler has to prove that no value ever breaks a condition, such as a radius below 0. It
computes the smallest and the largest value of each expression from the conditions of the variables.

At the top level:

<!-- wrong: top -->

| Not this | But this | Why |
|---|---|---|
| `(real k 1) (scene s (circle_ (r k)))` | `(real k 1 (>= 0)) (scene s (circle_ (r k)))` | give each variable its conditions |
| `(real k 1) (scene s (circle_ (r k)))` | `(real k 1) (scene s (circle_ (r (abs k))))` | or bring the value into the range |
| `(real k 0) (scene s (circle_ (opacity (min 1 k))))` | `(real k 0) (scene s (circle_ (opacity (clamped k 0 1))))` | from 0 to 1 needs both sides |
| `(scene s (circle_ (pos [(/ 1 a) 0])))` | `(scene s (circle_ (pos [(or? (/ 1 a) 0) 0])))` | `a` may be 0, and 1/0 is `none` |
| `(scene s (circle_ (pos [(/ 1 a) 0])))` | `(real k 1 (>= 0.1)) (scene s (circle_ (pos [(/ 1 k) 0])))` | or exclude 0 |
| `(int k 3) (scene s (foreach i k (circle_ (x i))))` | `(int k 3 (>= 0) (<= 9)) (scene s (foreach i k (circle_ (x i))))` | the number of copies needs a largest value |
| `(list[real] ys {1 2}) (scene s (foreach y ys (circle_ (x y))))` | `(list[real] ys const@{1 2}) (scene s (foreach y ys (circle_ (x y))))` | a list that never changes is `const@` |
| `(scene s (circle_ (rotate t)))` | `(scene s (circle_ (rotate (unwrap t))))` | an `angle` is not a `real` |
| `(real k (- (or? p.arg 0) 30))` | `(real k (- (or? (unwrap p.arg) 0) 30))` | the same for the direction of a point: first `unwrap`, then `or?` |
| `(real k (if (none? p.arg) 0 (unwrap p.arg)))` | `(real k (or? (unwrap p.arg) 0))` | the compiler uses the test of an `if` only for a name, not for a part such as `p.arg` |
| `(motif dot ((real size 1)) (circle_ (r size)))` | `(motif dot ((nonneg size 1)) (circle_ (r size)))` | a parameter needs its range too |
| `(func inverse ((real x)) (/ 1 x)) (scene s (circle_ (x (inverse (+ a 1)))))` | `(func inverse (((real (> 0)) x)) (/ 1 x)) (scene s (circle_ (x (inverse (+ a 1)))))` | the same for a function: its body is checked for every value that the type of the parameter allows, not only for the values that you pass |
| `(func total ((int m)) (sum (range 0 m))) (real k (total n))` | `(func total (((int (>= 0) (<= 99)) m)) (sum (range 0 m))) (real k (total n))` | a `range` of more than a million numbers is `none`, so its end needs a largest value |
| `(motif comb ((int m)) (foreach k m (circle_ (x k))))` | `(motif comb ((int m const@6)) (foreach k m (circle_ (x k))))` | the number of copies in a motif is `const@`, or has a largest value: `((int (<= 40)) m)` |
| `(motif dot () (real k 1) (circle_ (x k)))` | `(motif dot () (real k const@1) (circle_ (x k)))` | no free variable in a motif |
| `(motif dot () (circle_)) (scene s (dot_ (fill #'red')))` | `(motif dot () (circle_)) (scene s (dot_ (defaults (fill #'red'))))` | |
| `(motif dot ((nonneg size 1)) (circle_ (r size))) (scene s (dot_ 2))` | `(motif dot ((nonneg size 1)) (circle_ (r size))) (scene s (dot_ (size 2)))` | the arguments of a shape are named |

The compiler knows ranges of single values, and no relation between two values. For two variables
`lo` and `hi`, it does not know that `(- hi lo)` is at least 0, whatever your controls do: write
`(max 0 (- hi lo))`.

In a motif that draws itself, `(tree_ …)` inside `tree` is an error. Compute the points of a
recursive figure with a `func[…]` that calls itself, and draw them with one `polygon` or a
`foreach`.

## Messages that do not name the cause

| Message | Usual cause |
|---|---|
| a point has two items, not 1 | `[x]` around parameters, as in Clojure |
| a point has two items, not 3 | `[1 2 3]` for a list. Write `{1 2 3}` |
| a type is written where a value is expected | `(list 1 2 3)` for a list. Write `{1 2 3}` |
| no declaration of 'x' comes before this use, for a form such as `(x …)`, `(fill …)` or `(from …)` | the form around it has no such argument: a group has no `x` and no `fill`, a dial and a number field have no `from` |
| circle takes no item like this one | the argument at that column has another name in mtp. Look it up in [forms.md](forms.md) |
| a docstring comes before the body of a declaration | `doc@'…'` stands before an argument. Write it after all of them |
| points is of a list type with `none` in it, where a list of points is expected | one y may be `none`. Look in the function: a division by a parameter without `(>= 1)`, or a `range` up to a parameter without `(<= …)` |
| the head of a call is a function | `(0 0)` for a point, or `(1 2 3)` for a list |
| the body of a button holds no declaration, for `(play go)` | `play` is a control. In a button, write the animation itself: `(go)` |

## Sources that compile and draw something else

In the scene:

<!-- silent: scene -->

| This compiles | You probably meant | What happens |
|---|---|---|
| `(line_ (from [0 0]) (to [1 1]))` | `(line_ (from [0 0]) (to [1 1]) (stroke #'gray'))` | with no `stroke`, a line, a polyline, a bezier and an arc are invisible |
| `(polygon_ (points {[0 0] [1 0] [0 1]}))` | `(polygon_ (points {[0 0] [1 0] [0 1]}) (fill none) (stroke #'gray'))` | with no `fill`, a shape is filled with black |
| `(line_ (stroke #'gray') (stroke-width 0.02))` | `(line_ (stroke #'gray') (stroke-width 2))` | stroke widths are in pixels, not in units of the scene |
| `(rect_ (x 0) (y 0) (width 2) (height 1))` | `(rect_ (x 1) (y 0.5) (width 2) (height 1))` | the position of a rect is its center, not a corner |
| `(rect_ (rx 0.2))` | `(rect_ (rx 0.2) (ry 0.2))` | corners are round only with both |
| `(rect_ (pos [3 2]) (rotate 45))` | `(group_ (shift [3 2]) (rotate 45) (rect_))` | `rotate` turns around `[0 0]`, so the rect goes elsewhere. Draw it at `[0 0]` in a group, turn the group and shift it |
| `(circle_ (pos [(cos 90) (sin 90)]))` | `(circle_ (pos (polar 1 90)))` | `sin` is in radians, `sind`, `polar` and `rotate` in degrees |
| `(circle_ (y -3))` | `(circle_ (y 3))` | y grows up, not down as in SVG |
| `(text_ $'\frac{1}{2}')` | `(text_ '½')` | a text is plain. LaTeX is only in a `formula`, which a `display` puts on the page, outside the canvas |
| `(text_ 'one\ntwo')` | `(text_ 'one') (text_ 'two' (y -0.5))` | a text has one line |
| `(circle_ (fill #'teal')) (circle_ (r 0.5))` | `(circle_ (r 0.5)) (circle_ (fill #'teal') (fill-opacity 0.3))` | what comes later is drawn on top, and also gets the press |

At the top level:

<!-- silent: top -->

| This compiles | You probably meant | What happens |
|---|---|---|
| `(import marks axes) (scene s (axes_ (left 0) (right 3) (bottom 0) (top 1.8) (ticks 1)))` | `(import marks axes) (scene s (axes_ (left 0) (right 3) (bottom 0) (top 2) (ticks 1)))` | an axis may get a tick past its end. End each axis at a tick, or less than half a gap after one |
| `(import rand rand-int) (list[int] ys (repeated (rand-int 1 6) 9))` | `(import rand rand-int) (list[int] ys (map (range 0 9) (fn k (rand-int 1 6))))` | one call is one value, so the list has the same number nine times |
| `(import rand rand-int) (func roll () (rand-int 1 6)) (list[int] ys (map (range 0 9) (fn k (roll))))` | `(import rand rand-int) (func roll ((int k)) (rand-int 1 6)) (list[int] ys (map (range 0 9) (fn k (roll k))))` | each call of a `func` with the same arguments has the same random value, so the list has the same number nine times. Give the `func` a parameter |
| `(button go (move a (to 5)))` | `(button go (move a (to 5) (duration 1)))` | with no `duration`, the value jumps |
| `(button go (move a (to 5) (duration 1000)))` | `(button go (move a (to 5) (duration 1)))` | seconds, not milliseconds |
| `(slider by a (from 0) (to 50))` | `(slider by a (from 0) (to 5))` | `a` stops at its condition `(<= 5)`, and most of the track does nothing |
| `(scene s (circle_)) (canvas v s)` | `(scene s (circle_)) (canvas v (x -2) (y -2) (width 4) (height 4) s)` | a canvas with no box fits the shapes once, at the start, so shapes that grow or move leave it |
| `(readout r f'{(/ a 3)}')` | `(readout r f'{(/ a 3):.2f}')` | with no format, all the decimals |
| `(stepper steps (in-order (jump n 2) (jump n 3)))` | `(stepper steps (in-order (jump n 1) (jump n 2) (jump n 3)))` | the first step is the state at the start, or the reader cannot come back to it |

Two more, about shapes:

- A drag on a large disk around `[0 0]` with `(jump t (or? q.arg t))` turns it to a wrong angle. `q` is
  where the drag brings the center of the disk, not where the pointer is. Drag a small shape on the rim.
- A shape declared with `|none` and no `exists-when` is always drawn.

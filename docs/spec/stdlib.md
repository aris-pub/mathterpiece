# Standard library

This page defines every file of the {term}`standard library`. The built-in functions and constants
are defined in {doc}`builtins`.

## The files

This rule exists to name the files that come with mtp, so that every compiler assigns the same
names to an import of one of them.

```{rule} library-files
The standard library has the files `style`, `colors`, `eases`, `marks`, `math`,
`geometry`, `strings`, `animations` and `rand`, and no others. Each of these files but `rand` is a
{term}`file to import` written in mtp. A source has none of the names of these files without an
import ({numref}`import-puts-in`).
```

So `(import math mean)` makes the name `mean` usable, and `(import eases)` makes
`eases.cubic-in-out` and the other eases usable.

(stdlib-style)=
### The file style

This rule exists to list the colors of the default look of mtp, each with a value for a light page
and one for a dark page, and its fonts.

````{rule} style-file
The file `style` holds exactly these declarations:

```mtp
(color red const@(light-dark #'ac2e2b' #'f26b6c'))
(color orange const@(light-dark #'c0522b' #'f79a41'))
(color yellow const@(light-dark #'d57a01' #'ffd31b'))
(color green const@(light-dark #'71a05b' #'98df96'))
(color teal const@(light-dark #'158c7f' #'39cbb5'))
(color blue const@(light-dark #'0561b3' #'6aa2ce'))
(color purple const@(light-dark #'8b3be2' #'a37cff'))
(color pink const@(light-dark #'e54393' #'c16291'))

(color gray-0 const@(light-dark #'ffffff' #'13181b'))
(color gray-50 const@(light-dark #'fcfefe' #'1c242a'))
(color gray-100 const@(light-dark #'edf0f2' #'2a3740'))
(color gray-200 const@(light-dark #'dae1e5' #'38454f'))
(color gray-300 const@(light-dark #'c2ccd3' #'475662'))
(color gray-400 const@(light-dark #'b3bfc7' #'566877'))
(color gray-500 const@(light-dark #'a9b7c1' #'67798a'))
(color gray-600 const@(light-dark #'8b9fad' #'7a8a99'))
(color gray-700 const@(light-dark #'5f7186' #'8c9ba8'))
(color gray-800 const@(light-dark #'51636f' #'a0acb7'))
(color gray-900 const@(light-dark #'3c4952' #'b5bfc8'))
(color gray-950 const@(light-dark #'13181b' #'ced6dc'))
(color gray-1000 const@(light-dark #'000000' #'e8edf0'))

(color paper gray-0 doc@'The page.')
(color ink gray-900 doc@'Text and lines.')
(color soft gray-700 doc@'Guides and helper lines, the lightest gray that passes 3:1 on both pages.')
(color accent blue doc@'The one color for what matters most in a figure.')

(font serif (family '"Source Serif 4", Georgia, serif'))
(font sans (family '"Source Sans 3", system-ui, sans-serif'))
(font mono (family '"Source Code Pro", ui-monospace, monospace'))
(font math (family '"Latin Modern Math", "STIX Two Math", "Cambria Math", math'))

(font label (like sans) (size 16) doc@'Labels and running text.')
(font variable (like serif) (style 'italic') (size 18) doc@'Names of variables, such as x.')
(font number (like mono) (size 14) doc@'Numbers in readouts and on axes.')
(font code (like mono) (size 13) doc@'Source code.')
```
````

Each of the eight colors from `red` to `pink` has a contrast of at least 3:1 with `paper`, on a
light page and on a dark page. The grays are listed from `gray-0`, which is the color of `paper`,
to `gray-1000`, which has the most contrast with it: black on a light page and a near-white on a
dark one.

(stdlib-colors)=
### The file colors

This rule exists to list palettes for telling series and categories apart, and colormaps for
showing a number as a color.

````{rule} colors-file
The file `colors` holds exactly these declarations:

```mtp
(palette okabe-ito
  doc@'Okabe and Ito\'s eight colors, made to be told apart from each other under the common kinds of
color blindness, which makes them a good choice for plots. They are not made for contrast with the
page: on a light page, orange, sky-blue and yellow are faint. On a dark page black becomes a
near-white, and the others are as published.'
  (orange #'e69f00')
  (sky-blue #'56b4e9')
  (bluish-green #'009e73')
  (yellow #'f0e442')
  (blue #'0072b2')
  (vermillion #'d55e00')
  (reddish-purple #'cc79a7')
  (black (light-dark #'000000' #'e8edf0')))

(palette tab10
  doc@'Matplotlib\'s ten default colors, made to look distinct to readers with typical color vision,
on both pages. They are not made for color blindness: under protanopia orange and green look the
same. They are not made for contrast with the page either: on a light page, orange, pink, olive
and cyan are faint.'
  (blue #'1f77b4')
  (orange #'ff7f0e')
  (green #'2ca02c')
  (red #'d62728')
  (purple #'9467bd')
  (brown #'8c564b')
  (pink #'e377c2')
  (gray #'7f7f7f')
  (olive #'bcbd22')
  (cyan #'17becf'))

(colormap viridis
    {#'440154' #'48186a' #'472d7b' #'424086' #'3b528b' #'33638d' #'2c728e' #'26828e' #'21918c'
     #'1fa088' #'28ae80' #'3fbc73' #'5ec962' #'84d44b' #'addc30' #'d8e219' #'fde725'}
  doc@'Dark purple through blue and green to yellow, from 0 to 1.')
(colormap magma
    {#'000004' #'0a0822' #'1d1147' #'36106b' #'51127c' #'6a1c81' #'832681' #'9c2e7f' #'b73779'
     #'d0416f' #'e75263' #'f56b5c' #'fc8961' #'fea772' #'fec488' #'fde2a3' #'fcfdbf'}
  doc@'Black through purple and red to pale yellow, from 0 to 1.')
(colormap cividis
    {#'00224e' #'002e6a' #'1a386f' #'32436d' #'434e6c' #'535a6d' #'61656f' #'6f7073' #'7d7c78'
     #'8c8878' #'9b9476' #'aba072' #'bcae6c' #'cdbb63' #'dec958' #'f0d846' #'fee838'}
  doc@'Blue to yellow, readable with the common kinds of color blindness.')
(colormap blue-white-red
    {#'053061' #'2166ac' #'4393c3' #'92c5de' #'d1e5f0' #'f7f7f7' #'fddbc7' #'f4a582' #'d6604d'
     #'b2182b' #'67001f'}
  doc@'For values on either side of a middle: ColorBrewer\'s eleven, blue to white to red.')
```
````

The colors of `viridis`, `magma` and `cividis` are 17 colors evenly apart, taken from the colormaps
of matplotlib of the same names.

(stdlib-eases)=
### The file eases

This rule exists to list the eases that are used most in {term}`movements <movement>`.

````{rule} eases-file
The file `eases` holds exactly these declarations:

```mtp
(func linear ((unit t))
  doc@'Moves in a straight line: t itself.'
  t)

(func cubic-in ((unit t))
  doc@'Starts slowly and speeds up: t cubed.'
  (* t t t))
(func cubic-out ((unit t))
  doc@'Starts fast and slows down to a stop.'
  (- 1 (cubic-in (- 1 t))))
(func cubic-in-out ((unit t))
  doc@'Starts slowly, speeds up, and slows down to a stop.'
  (if (< t 0.5) (/ (cubic-in (min 1 (* 2 t))) 2) (/ (+ 1 (cubic-out (max 0 (- (* 2 t) 1)))) 2)))

(func spring-out ((unit t))
  doc@'Like a spring released from rest: past the end once, then settling there.'
  (- 1 (* (^ (- 1 t) 3) (+ (cos (* 8 t)) (* 0.375 (sin (* 8 t)))))))
(func spring-in ((unit t))
  doc@'spring-out turned around: the spring is at the start.'
  (- 1 (spring-out (- 1 t))))
(func spring-in-out ((unit t))
  doc@'spring-in over the first half and spring-out over the second.'
  (if (< t 0.5) (/ (spring-in (min 1 (* 2 t))) 2) (/ (+ 1 (spring-out (max 0 (- (* 2 t) 1)))) 2)))

(func bounce-out ((unit t))
  doc@'Like a ball landing: three bounces, each smaller, before it rests.'
  (cond ((< t (/ 1 2.75)) (* 7.5625 t t))
        ((< t (/ 2 2.75)) (+ (* 7.5625 (- t (/ 1.5 2.75)) (- t (/ 1.5 2.75))) 0.75))
        ((< t (/ 2.5 2.75)) (+ (* 7.5625 (- t (/ 2.25 2.75)) (- t (/ 2.25 2.75))) 0.9375))
        (else (+ (* 7.5625 (- t (/ 2.625 2.75)) (- t (/ 2.625 2.75))) 0.984375))))
(func bounce-in ((unit t))
  doc@'bounce-out turned around: the bounces are at the start.'
  (- 1 (bounce-out (- 1 t))))
(func bounce-in-out ((unit t))
  doc@'bounce-in over the first half and bounce-out over the second.'
  (if (< t 0.5)
      (/ (bounce-in (min 1 (* 2 t))) 2)
    (/ (+ 1 (bounce-out (max 0 (- (* 2 t) 1)))) 2)))

(func elastic-out ((unit t))
  doc@'Like a plucked string: past the end and back, each swing smaller.'
  (cond ((<= t 0) 0)
        ((>= t 1) 1)
        (else (+ 1 (* (^ 2 (* -10 t)) (sin (* (- (* 10 t) 0.75) (/ (* 2 pi) 3))))))))
(func elastic-in ((unit t))
  doc@'elastic-out turned around: the swings are at the start.'
  (- 1 (elastic-out (- 1 t))))
(func elastic-in-out ((unit t))
  doc@'elastic-in over the first half and elastic-out over the second.'
  (if (< t 0.5) (/ (elastic-in (min 1 (* 2 t))) 2) (/ (+ 1 (elastic-out (max 0 (- (* 2 t) 1)))) 2)))

(func back-out ((unit t))
  doc@'Past the end by about 10% and back.'
  (let ((u (- t 1)))
    (+ 1 (* 2.70158 u u u) (* 1.70158 u u))))
(func back-in ((unit t))
  doc@'back-out turned around: back by about 10% before it moves on.'
  (- 1 (back-out (- 1 t))))
(func back-in-out ((unit t))
  doc@'back-in over the first half and back-out over the second.'
  (if (< t 0.5)
      (/ (back-in (min 1 (* 2 t))) 2)
    (/ (+ 1 (back-out (max 0 (- (* 2 t) 1)))) 2)))
```
````

Each ease takes the progress t of a movement, a `unit`, and evaluates to how far along the movement
is: 0 at its start and 1 at its end. An ease E whose name ends in `-out` has its effect at the end
of the movement. The ease whose name ends in `-in` in place of `-out` is `(- 1 (E (- 1 t)))`, and
the one whose name ends in `-in-out` is made of the `-in` ease over the first half of the movement
and the `-out` ease over the second. The `min` and the `max` in each `-in-out` ease change no
value. They make the range of the argument of each half lie within 0 to 1
({numref}`range-rules`), as the type `unit` of the parameter of the ease requires.

So `(move k (to 1) (ease cubic-in-out))`, after `(import eases cubic-in-out)`, starts and ends
slowly.

(stdlib-marks)=
### The file marks

This rule exists to list the marks that are most common in figures, each of which can be declared
with no arguments.

````{rule} marks-file
The file `marks` holds exactly `(import style ink)`, the function `tick-gap`, and the
{term}`motifs <motif>`
`axes`, `grid`, `angle-mark` and `measure`. `tick-gap` is declared as follows:

```mtp
(func tick-gap ((real span))
  doc@'A round spacing for the ticks of an axis span long: 1, 2 or 5 times a power of ten,
giving about five ticks.'
  (let ((raw (/ span 5))
        (p (^ 10 (floor (or? (log raw 10) 0)))))
    (first {p (* 2 p) (* 5 p) (* 10 p)} (fn ((real s)) (>= s raw)))))
```

The parameters of the motifs are these:

```mtp-sig
(axes NAME
  (left:real -10)
  (right:real 10)
  (bottom:real -10)
  (top:real 10)
  (ticks:real|none none)
  (numbers:bool true)
  (stroke:color|none none)
  (arrows:bool false))

(grid NAME
  (left:real -10)
  (right:real 10)
  (bottom:real -10)
  (top:real 10)
  (step:(real (> 0)) 1)
  (stroke:color|none none)
  (stroke-opacity:unit 0.25))

(angle-mark NAME
  (from:real 0)
  (to:real 90)
  (r:nonneg 22)
  (label:string '')
  (stroke:color|none none))

(measure NAME
  (from:point [0 0])
  (to:point [1 0])
  (label:string '')
  (stroke:color|none none))
```
````

Each of these motifs also takes the named arguments of every shape declared with a motif, such as
`x`, `y` and `defaults` ({numref}`motif-shapes`).

This rule exists to define the shapes of each motif of the file marks, whose source is not on this
page.

```{rule} marks-shapes
| Motif | Its shapes |
|---|---|
| `axes` | the x-axis from `left` to `right` and the y-axis from `bottom` to `top`, through `[0 0]`, with a head of kind `'dart'` at the upper end of each when `arrows` is true. A tick at every multiple of `ticks` but 0 along each axis when `ticks` is a number, each with its number v beside it when `numbers` is true, written by `(fmt v 'g')`: `2` and `0.3`. Each tick is 8 pixels long, and its number is 8 pixels from the axis. The parameters `left`, `right`, `bottom`, `top` and `ticks` are const |
| `grid` | a horizontal line at every multiple of `step` from `bottom` to `top`, and a vertical line at every multiple of `step` from `left` to `right`, with the stroke opacity `stroke-opacity`. The parameters `left`, `right`, `bottom`, `top` and `step` are const |
| `angle-mark` | an arc of radius `r`, centered at the position of the mark, counterclockwise from the direction `from` to the direction `to`, and `label` 12 pixels outside the middle of the arc. A square with sides of 0.7 × `r` in place of the arc when the angle from `from` to `to` is 90 degrees |
| `measure` | a line from `from` to `to` with a bar at each end, and `label` 6 pixels above the middle of the line |

The lines and the text of each mark are in the color `stroke`, and in `ink` when `stroke` is
`none`, with a stroke width of 1 for `axes` and `grid` and 1.5 for the others. The ticks and the
numbers of `axes`, the whole of `angle-mark` and the label of `measure` are in groups of fixed size,
so their lengths are in pixels and keep their size when the reader zooms.
```

So `(axes_ (ticks 1))` and `(grid_ (step 2))` in a scene, after `(import marks axes grid)`,
declare axes with a tick at every whole number and a grid with a line every 2.

(stdlib-math)=
### The file math

This rule exists to list the functions on numbers that the standard library defines.

````{rule} math-file
The file `math` holds exactly these declarations:

```mtp
(func smoothstep ((real a) (real b) (real x))
  doc@'0 up to a, 1 from b on, and a smooth S between, flat at both ends. none when a is b.'
  (let ((t (clamped (/ (- x a) (- b a)) 0 1)))
    (* t t (- 3 (* 2 t)))))

(func mean ((list[real] xs))
  doc@'The mean of the items of a list, and none for an empty list.'
  (/ (sum xs) xs.length))

(func sigmoid ((real x))
  doc@'The logistic curve: 1 / (1 + e^−x), from 0 far left to 1 far right, 1/2 at 0.'
  (/ 1 (+ 1 (exp (- x)))))

(func rescaled ((real x) (real a) (real b) (real c) (real d))
  doc@'x moved from the interval a to b onto the interval c to d, in proportion: a gives c and b
gives d. none when a is b.'
  (+ c (* (- d c) (/ (- x a) (- b a)))))

; 200! is above the number limit, so every n from 200 on gives the limit itself.
(func[(int (>= 1))] factorial (((int (>= 0)) n))
  doc@'n! = 1 · 2 · … · n, and 0! = 1.'
  (max 1 (reduce (range 1 (+ (min n 200) 1)) 1 (fn ((int p) (int k)) (* p k)))))

; A product of m factors that never falls below 1. With m from 500 on it is above the number limit.
(func[int] binomial (((int (>= 0)) n) ((int (>= 0)) k))
  doc@'The number of ways to choose k things out of n, n! / (k! (n − k)!), and 0 when k is above n.'
  (if (> k n) 0
    (let ((m (max 0 (min k (- n k) 500))))
      (floor (reduce (range 1 (+ m 1)) 1/1
                     (fn ((ratio p) ((int (>= 1)) i)) (* p (/ (+ (- n m) i) i))))))))

; Euclid's algorithm. It takes at most 720 steps for two numbers within the number limit, and each
; call of gcd-of takes four of them, so that no chain of calls is longer than 181.
(type int-pair list[int] (length 2))
(func[int-pair] euclid ((int-pair p))
  (if (= p[1] 0) p {(abs p[1]) (mod p[0] (max 1 (abs p[1])))}))
(func[int] gcd-of ((int-pair p) ((int (>= 0)) left))
  (cond ((<= left 0) (abs p[0]))
        ((= p[1] 0) (abs p[0]))
        (else (gcd-of (euclid (euclid (euclid (euclid p)))) (- left 1)))))
(func[int] gcd ((int a) (int b))
  doc@'The greatest common divisor of a and b. (gcd 0 0) is 0.'
  (gcd-of {a b} 180))
```
````

(stdlib-geometry)=
### The file geometry

This rule exists to list the functions on points, segments and circles that are used most in
figures.

````{rule} geometry-file
The file `geometry` holds exactly these declarations:

```mtp
(interface segment (point from) (point to))
(interface sized (real width) (real height))

(func dot ((point a) (point b))
  doc@'The dot product of two points read as vectors.'
  (+ (* a.x b.x) (* a.y b.y)))

(func cross ((point a) (point b))
  doc@'The 2D cross product, the signed area of the parallelogram: positive when b turns left of a.'
  (- (* a.x b.y) (* a.y b.x)))

(func normalized ((point p))
  doc@'The point in the same direction as p at distance 1, and none for [0 0].'
  (* p (/ 1 p.mod)))

(func midpoint ((point a) (point b))
  doc@'The point halfway between a and b.'
  (* (+ a b) 0.5))

(func rotated ((point p) (real a) (point center [0 0]))
  doc@'p turned counterclockwise by a degrees around the point center.'
  (let ((d (- p center)))
    (+ center [(- (* d.x (cosd a)) (* d.y (sind a))) (+ (* d.x (sind a)) (* d.y (cosd a)))])))

(func line-meet ((segment a) (segment b))
  doc@'Where the lines through a and b meet, and none when they are parallel.'
  (let ((r (- a.to a.from))
        (s (- b.to b.from)))
    (+ a.from (* (/ (cross (- b.from a.from) s) (cross r s)) r))))

(func line-circle-meet ((segment a) (circle c))
  doc@'Where the line through a meets the circle c: two points, the same point twice when the
line touches it, and an empty list when it misses.'
  (let ((d (- a.to a.from))
        (f (- a.from [c.x c.y]))
        (k (/ (dot f d) (dot d d)))
        (h (sqrt (- (* k k) (/ (- (dot f f) (* c.r c.r)) (dot d d))))))
    (somes {(+ a.from (* (- (- k) h) d))
            (+ a.from (* (+ (- k) h) d))})))

(func circle-meet ((circle c) (circle d))
  doc@'Where the circles c and d meet: two points, the same point twice when they touch, and
an empty list when they do not meet or share a center.'
  (let ((p [c.x c.y])
        (q [d.x d.y])
        (n (dist p q))
        (a (/ (+ (- (* c.r c.r) (* d.r d.r)) (* n n)) (* 2 n)))
        (h (sqrt (- (* c.r c.r) (* a a))))
        (m (+ p (* (/ a n) (- q p))))
        (u (* (/ 1 n) [(- (- q.y p.y)) (- q.x p.x)])))
    (somes {(+ m (* h u)) (- m (* h u))})))

(func segment-box-meet ((segment a) (point lo) (point hi))
  doc@'Where the segment a crosses the edge of the box with the corners lo and hi, in the order
from a.from to a.to: two points, one, or none.'
  (let ((d (- a.to a.from))
        ; Where on a, from 0 to 1, the lines of the four sides are. A segment parallel to two of
        ; them has no such places for these two, and is between them or outside the box.
        (x0 (/ (- lo.x a.from.x) d.x))
        (x1 (/ (- hi.x a.from.x) d.x))
        (y0 (/ (- lo.y a.from.y) d.y))
        (y1 (/ (- hi.y a.from.y) d.y))
        (outside (or (and (= d.x 0) (or (< a.from.x lo.x) (> a.from.x hi.x)))
                     (and (= d.y 0) (or (< a.from.y lo.y) (> a.from.y hi.y)))))
        (enter (max (somes {(min x0 x1) (min y0 y1)})))
        (leave (min (somes {(max x0 x1) (max y0 y1)}))))
    (if (or outside (or? (> enter leave) true))
        {}
        (map (where (somes {enter leave}) (fn t (and (>= t 0) (<= t 1))))
             (fn t (+ a.from (* t d)))))))

(func projection ((point p) (segment a))
  doc@'The point of the line through a nearest to p, and none when a has no length.'
  (let ((d (- a.to a.from)))
    (+ a.from (* (/ (dot (- p a.from) d) (dot d d)) d))))

(func angle-bisector ((point p) (point vertex) (point q))
  doc@'The segment from vertex that halves the angle from p to q, as long as the shorter arm, and
none when an arm has no length or the two arms point in opposite directions.'
  (let ((u (- p vertex))
        (v (- q vertex))
        (w (normalized (+ (normalized u) (normalized v)))))
    (if (is w point)
        (rec (point from vertex)
             (point to (+ vertex (* (min u.mod v.mod) w))))
        none)))

(func circumcenter ((point p) (point q) (point r))
  doc@'The center of the circle through p, q and r, and none when the three lie on one line.'
  (let ((d (* 2 (+ (* p.x (- q.y r.y)) (* q.x (- r.y p.y)) (* r.x (- p.y q.y)))))
        (sp (dot p p)) (sq (dot q q)) (sr (dot r r)))
    [(/ (+ (* sp (- q.y r.y)) (* sq (- r.y p.y)) (* sr (- p.y q.y))) d)
     (/ (+ (* sp (- r.x q.x)) (* sq (- p.x r.x)) (* sr (- q.x p.x))) d)]))

(func nearest-point-on-segment ((point p) (segment a))
  doc@'The point of the segment a nearest to p: its projection onto the line through a, kept
between the two ends. none when a has no length.'
  (let ((d (- a.to a.from))
        (t (clamped (/ (dot (- p a.from) d) (dot d d)) 0 1)))
    (+ a.from (* t d))))

(func has-point? ((list[point] ps) (point p))
  doc@'Whether p is one of the points of ps, as on a grid: points are equal only when both of their
numbers are.'
  (any (map ps (fn ((point q)) (= q p)))))

(func snapped ((point p) (point|list[point] to) ((real (>= 0)) distance))
  doc@'The point of to nearest to p when it is at most distance away from p, and p otherwise. to
is a point or a list of points.'
  (let ((points (if (is to point) {to} to))
        (near (where points (fn ((point q)) (<= (dist p q) distance)))))
    (or? (min near (key (fn ((point q)) (dist p q)))) p)))

(func snapped-to-grid ((point p) ((real (> 0)) step) ((real (>= 0)) distance 1e150))
  doc@'The point nearest to p whose x and y are multiples of step, when it is at most distance away
from p, and p otherwise.'
  (snapped p [(* step (round (/ p.x step))) (* step (round (/ p.y step)))] distance))
```
````

The source above reads `p.mod`, which is the distance of a point `p` from `[0 0]`
({doc}`data-model`).

(stdlib-strings)=
### The file strings

This rule exists to list the functions that evaluate to an int written in subscript or superscript
digits, for plain text, which is not typeset.

````{rule} strings-file
The file `strings` holds exactly these declarations:

```mtp
(list[string] subscript-digits const@{'₀' '₁' '₂' '₃' '₄' '₅' '₆' '₇' '₈' '₉'})

(func[string] subscript ((int n))
  doc@'n written in subscript digits, as the index in C₁₂, with a minus sign before a negative n.'
  (cond ((< n 0) (concat '₋' (subscript (- n))))
        ((< n 10) (or? subscript-digits[n] ''))
        (else (concat (subscript (floor (/ n 10))) (subscript (mod n 10))))))

(list[string] superscript-digits const@{'⁰' '¹' '²' '³' '⁴' '⁵' '⁶' '⁷' '⁸' '⁹'})

(func[string] superscript ((int n))
  doc@'n written in superscript digits, as the power in x², with a minus sign before a negative n.'
  (cond ((< n 0) (concat '⁻' (superscript (- n))))
        ((< n 10) (or? superscript-digits[n] ''))
        (else (concat (superscript (floor (/ n 10))) (superscript (mod n 10))))))
```
````

So `(subscript 12)` is `'₁₂'`, and `f'x{(superscript 2)}'` is `'x²'`.

(stdlib-animations)=
### The file animations

This rule exists to list the {term}`animations <animation>` that are used most in figures, each of
which moves attributes of one shape.

````{rule} animations-file
The file `animations` holds exactly these declarations:

```mtp
(animation fade-in ((shape s) ((real (>= 0)) duration 0.4))
  doc@'s comes into view: its opacity goes from 0 to 1.'
  (move s.opacity (from 0) (to 1) (duration duration)))

(animation fade-out ((shape s) ((real (>= 0)) duration 0.4))
  doc@'s goes out of view: its opacity goes to 0.'
  (move s.opacity (to 0) (duration duration)))

(animation draw-on ((shape s) ((real (>= 0)) duration 0.8))
  doc@'s is drawn along its outline from its start, as if by a pen.'
  (move s.drawn (from 0) (to 1) (duration duration)))

(animation pulse ((shape s) (real size 1.2) ((real (>= 0)) duration 0.5))
  doc@'s grows to size and back, once, to draw the eye to it.'
  (in-order
    (at-once (move s.scale-x (to size) (duration (/ duration 2)))
             (move s.scale-y (to size) (duration (/ duration 2))))
    (at-once (move s.scale-x (to 1) (duration (/ duration 2)))
             (move s.scale-y (to 1) (duration (/ duration 2))))))
```
````

So `(button show (fade-in c))`, after `(import animations fade-in)`, is a button whose press starts
a movement that raises the opacity of the shape `c` from 0 to 1 over 0.4 seconds.

(stdlib-rand)=
### The file rand

This rule exists to state the arguments, the result type and the range of each random function.

````{rule} random-signatures
```mtp-sig
(rand LO:real? HI:real?
  (seed:rand-seed|none none)):real

(rand-int LO:int HI:int
  (seed:rand-seed|none none)):int

(choice XS:list[T]
  (seed:rand-seed|none none)):T

(shuffled XS:list[T]
  (seed:rand-seed|none none)):list[T]

(next-seed S:rand-seed):rand-seed
```

| Call | Its value ({numref}`random-values`) | Range |
|---|---|---|
| `(rand LO HI)` | a real from LO up to HI, and from 0 up to 1 when both are left out | from LO to HI when both are known in the prove step, from 0 to 1 when both are left out, and otherwise the whole number limit |
| `(rand-int LO HI)` | an int from LO to HI, both included | from LO to HI when both are known in the prove step, and otherwise the whole number limit |
| `(choice XS)` | one item of XS | the range of the items of XS |
| `(shuffled XS)` | the items of XS in a new order, in a list that has the {term}`known length` of XS when XS has one | |
| `(next-seed S)` | the next value of the seed S | its type |

A call of `rand` has both LO and HI or neither.
````

This rule exists to list the names of the file rand, which has no .mtp file because random
functions need a {term}`seed` and a {term}`site` that the compiler provides.

```{rule} rand-module
The file `rand` of the standard library has no .mtp file. The compiler provides its names,
which are these and only these:

| Name | What it is |
|---|---|
| `rand`, `rand-int`, `choice`, `shuffled`, `next-seed` | the random functions ({numref}`random-signatures`) |
| `seed` | a {term}`seed`, as if declared `(rand-seed seed 0)` ({numref}`default-seed`) |
| `dice-roll` | an animation, as if declared `(animation dice-roll ((rand-seed s)) (jump s (next-seed s)))`. The `s` of a `(dice-roll)` with no argument is the {term}`default seed` of the file that holds the `(dice-roll)` |
```

`(dice-roll s)` creates a `dice-roll`, which is a movement ({ref}`animation-uses`) of one step: a
write of `(next-seed s)` to the seed `s`.

```mtp
(import rand rand-int dice-roll)
(scene table (circle die (r (rand-int 1 6))))
(canvas v (x -6) (y -6) (width 12) (height 12) table)
(button roll (dice-roll) (label 'roll'))
```

This source declares no seed, so `(rand-int 1 6)` uses the seed `seed` of the file rand, which
starts at 0, and the button `roll` writes the next value of that seed to it.

This rule exists so that each use of a random function is a call with a site of its own
({numref}`random-site`).

```{rule} random-calls
A name N that refers to a random function is a compile error anywhere but as the head of a call,
with the message "N is only called, as (N …)".
```

For example, `(map xs rand)` is a compile error after `(import rand rand)`.

# Forms

Every form of the language has a page with its signature, a plain example, its arguments and a few nice examples.

## Shapes

| Page | What it is |
|---|---|
| {doc}`shape` | What the shapes have in common |
| {doc}`circle` | A circle with its center at (x, y) and radius r |
| {doc}`ellipse` | An ellipse with its center at (x, y) and radii rx across and ry up |
| {doc}`rect` | A rectangle with its center at (x, y) |
| {doc}`line` | A line segment from one point to another |
| {doc}`triangle` | A triangle with the corners a, b and c |
| {doc}`polyline` | A path of line segments through a list of points, open at both ends |
| {doc}`polygon` | The region inside a closed path through a list of points |
| {doc}`bezier` | A Bézier curve from one point to another, bent by one or two controls |
| {doc}`arc` | A part of the circle of radius r around (x, y), from one angle to another |
| {doc}`ring` | The region between two circles around (x, y), or a part of it between two angles |
| {doc}`text` | A line of text at (x, y) |
| {doc}`parametric` | A curve, drawn through the points that a function gives for many values |

## What holds shapes

| Page | What it is |
|---|---|
| {doc}`scene` | Holds the shapes of a figure |
| {doc}`group` | Several shapes that are moved, turned, clipped or styled together |
| {doc}`row` | A group whose members stand side by side |
| {doc}`column` | A group whose members stand one below the other |
| {doc}`exists-when` | Lets a shape, a group or a term exist only while a condition is true |
| {doc}`motif` | A shape of your own, made of other shapes |
| {doc}`variant` | A shape with some of its arguments already given, under a name of its own |

## What the page shows

| Page | What it is |
|---|---|
| {doc}`canvas` | Draws the scene, or some of its shapes, on the page |
| {doc}`readout` | Shows a value as text, inside a sentence of the page |
| {doc}`display` | Shows a formula on the page |
| {doc}`formula` | A formula in LaTeX, some of whose parts may change |
| {doc}`term` | A part of a formula with a value, a color or a box of its own |

## Controls

| Page | What it is |
|---|---|
| {doc}`control` | What the controls have in common |
| {doc}`slider` | A thumb on a track, with which the reader sets a number |
| {doc}`range-slider` | Two thumbs on one track, with which the reader sets the two ends of an interval |
| {doc}`dial` | A thumb on a ring, with which the reader sets a number that starts again after a full turn, such as an angle |
| {doc}`number-field` | A box with a number, which the reader types, or changes with two buttons |
| {doc}`text-field` | A box with a text, which the reader types |
| {doc}`toggle` | A checkbox, with which the reader sets a value to true or false |
| {doc}`select` | A menu, or a row of buttons, from which the reader chooses one value |
| {doc}`multi-select` | A list from which the reader chooses any number of values |
| {doc}`button` | Starts a movement when the reader presses it |
| {doc}`play` | A player with a play button and a bar, on which the reader plays an animation, pauses it, or moves through it |
| {doc}`stepper` | Two arrows, with which the reader moves through the steps of an animation, one at a time |

## Listeners

| Page | What it is |
|---|---|
| {doc}`listener` | What the listeners have in common |
| {doc}`on-click` | Starts a movement when the reader clicks or taps a shape, a term of a formula, or anywhere on the canvas |
| {doc}`on-release` | Starts a movement when the reader lets go of the pointer over a shape, wherever the press began |
| {doc}`on-drag` | Changes a value while the reader drags a shape |
| {doc}`on-dragstart` | Start a movement when a drag of a shape begins, and when it ends |
| {doc}`on-enter` | Start a movement when the pointer comes onto a shape or a term, and when it leaves |
| {doc}`on-pointermove` | Changes a value while the pointer moves over a shape, or over the whole canvas, without a press |
| {doc}`on-show` | Play a movement when a canvas starts to draw a shape, and when it stops |
| {doc}`on-view` | Play a movement once |
| {doc}`on-live` | Play a movement when a view becomes live, and when it becomes quiet again |

## Movements

| Page | What it is |
|---|---|
| {doc}`move` | Changes a value over time, from the one that it has to another |
| {doc}`in-order` | Several movements as one |
| {doc}`animation` | A movement with a name and parameters, to be used many times |

## Values and names

| Page | What it is |
|---|---|
| {doc}`variables` | A variable |
| {doc}`let` | Gives names to values, for the expressions inside it |
| {doc}`if` | Chooses between values |
| {doc}`none` | `none` stands for a value that is not there, such as 1 divided by 0 |
| {doc}`foreach` | Makes a copy of its items for each number, or for each value of a list |
| {doc}`func` | A function |
| {doc}`type` | Gives a name to a type, mostly to one with conditions |
| {doc}`record` | Several values under one name |
| {doc}`like` | Copies the arguments of another declaration |
| {doc}`font` | A font for texts and readouts |
| {doc}`colormap` | A function from a number to a color, made from a list of colors |
| {doc}`import` | Makes the names of another file usable |

## Functions

| Page | What it is |
|---|---|
| {doc}`arithmetic` | Arithmetic, comparisons and rounding |
| {doc}`angles` | Sine, cosine and the other functions of an angle |
| {doc}`points` | A point is written `[x y]` |
| {doc}`color-functions` | A color is written `#'crimson'`, `#'e76f51'` or with another CSS color in the quotes |
| {doc}`lists` | A list is written `{1 2 3}` |
| {doc}`strings` | A string is written `'text'` |

## The standard library

| Page | What it is |
|---|---|
| {doc}`eases` | Ways in which a movement speeds up and slows down |
| {doc}`marks` | Axes, a grid, a mark for an angle and a mark for a length |
| {doc}`colors` | Palettes for telling things apart, and colormaps for showing a number as a color |
| {doc}`style` | Colors that work on a light and on a dark page, and fonts |
| {doc}`math` | More functions on numbers |
| {doc}`geometry` | Functions on points, segments and circles |
| {doc}`animations` | Four animations that many figures need |
| {doc}`rand` | Random values |

```{toctree}
:maxdepth: 1
:hidden:

shape
circle
ellipse
rect
line
triangle
polyline
polygon
bezier
arc
ring
text
parametric
scene
group
row
column
exists-when
motif
variant
canvas
readout
display
formula
term
control
slider
range-slider
dial
number-field
text-field
toggle
select
multi-select
button
play
stepper
listener
on-click
on-release
on-drag
on-dragstart
on-enter
on-pointermove
on-show
on-view
on-live
move
in-order
animation
variables
let
if
none
foreach
func
type
record
like
font
colormap
import
arithmetic
angles
points
color-functions
lists
strings
eases
marks
colors
style
math
geometry
animations
rand
```

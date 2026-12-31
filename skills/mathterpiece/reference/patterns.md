# Whole figures to start from

Each block is a whole source that compiles. Copy the one nearest to your figure, and change it.

1. [A graph with a point to drag](#a-graph-with-a-point-to-drag)
2. [A construction with corners to drag](#a-construction-with-corners-to-drag)
3. [An argument in steps](#an-argument-in-steps)
4. [A motion that repeats](#a-motion-that-repeats)
5. [Parts that the reader shows and hides](#parts-that-the-reader-shows-and-hides)
6. [A formula whose colors match the figure](#a-formula-whose-colors-match-the-figure)

## A graph with a point to drag

The function is written once, with `func`, and everything else calls it. The drag and the slider
change the same variable, so a reader who uses the keyboard can do all that a drag does.

```mtp
; The slope of a curve: drag the point along the graph, and the tangent follows it.
(import marks axes)
(import style ink soft accent red number)

(func f ((real x)) (- (^ x 3) (* 2 x)))
; the derivative, worked out by hand
(func slope ((real x)) (- (* 3 x x) 2))

(real a -0.5 (>= -1.8) (<= 1.8))

(scene plane
  (axes_ (left -2) (right 2) (bottom -2.5) (top 2.5) (ticks 1) (stroke soft))
  (parametric graph (range -2 2 (num 160)) (fn x [x (f x)])
      (stroke accent) (stroke-width 3))
  (line tangent (from [(- a 1) (- (f a) (slope a))]) (to [(+ a 1) (+ (f a) (slope a))])
      (stroke red) (stroke-width 2) (pointer-events false))
  (group point-on-graph (shift [a (f a)]) (fixed-size true)
    (circle_ (r 9) (fill red)))
  (text_ f'slope {(slope a):.2f}' (pos [-1.9 2.2]) (face number) (fill ink)))

(canvas v (x -2.2) (y -2.7) (width 4.4) (height 5.4)
  doc@'The graph of x³ − 2x with its tangent at a point that the reader drags.'
  plane
  (on-drag point-on-graph (as q) (jump a q.x)))
(slider place a (from -1.8) (to 1.8) (label 'x'))
```

## A construction with corners to drag

A shape whose `pos` is a plain point is free, so `(on-drag A A.pos)` moves it, and every other shape
reads `A.pos`. The guards keep the corners inside the canvas. What is drawn over a corner has
`(pointer-events false)`, so that the press reaches the corner.

```mtp
; The three medians of a triangle meet in one point, wherever its corners are.
(import style ink soft accent red variable)
(import geometry midpoint)

(scene plane
  (circle A (pos [-3 -2]) (r 0.18) (fill ink))
  (circle B (pos [3 -1.5]) (r 0.18) (fill ink))
  (circle C (pos [0.5 2.5]) (r 0.18) (fill ink))
  (group lines (defaults (pointer-events false) (stroke-width 2))
    (triangle_ (a A.pos) (b B.pos) (c C.pos) (fill none) (stroke ink))
    (line_ (from A.pos) (to (midpoint B.pos C.pos)) (stroke accent))
    (line_ (from B.pos) (to (midpoint A.pos C.pos)) (stroke accent))
    (line_ (from C.pos) (to (midpoint A.pos B.pos)) (stroke accent))
    (circle_ (pos (/ (+ A.pos B.pos C.pos) 3)) (r 0.12) (fill red)))
  (group names (defaults (face variable) (fill ink) (halign 'middle') (pointer-events false))
    (text_ 'A' (pos (bottom A 0.1)) (valign 'top'))
    (text_ 'B' (pos (bottom B 0.1)) (valign 'top'))
    (text_ 'C' (pos (top C 0.1)) (valign 'bottom'))))

(canvas v (x -4) (y -3.2) (width 8) (height 6.8)
  doc@'A triangle with its three medians, which meet in one red point.'
  plane
  (foreach k {A B C}
    (on-drag k k.pos (>= k.x -3.7) (<= k.x 3.7) (>= k.y -2.5) (<= k.y 2.9))))
```

## An argument in steps

One variable, here `step`, holds how far the argument is. Each shape computes from it how much of
it is there, with `(max 0 (min 1 …))`. The stepper starts with a `jump` to the first state.

```mtp
; 1 + 3 + 5 + 7 = 4²: each odd number is an L that makes the square one larger.
(import style ink soft accent orange number)
(import eases cubic-in-out)

(real step 1 (>= 1) (<= 4))
; how much of the L number k is there, from 0 to 1
(func share ((int k)) (max 0 (min 1 (- step k))))

(scene plane
  (foreach ((i 4) (j 4))
    (let ((k (max i j)))
      (rect_ (pos [i j]) (width 0.92) (height 0.92) (fill none) (stroke soft) (opacity 0.4))
      (rect_ (pos [i j]) (width 0.92) (height 0.92)
          (fill (if (= (mod k 2) 0) accent orange))
          (opacity (share k)))))
  (text_ f'{(round step)}² = {(^ (round step) 2)}' (pos [-0.4 3.8]) (face number) (fill ink)))

(canvas v (x -0.8) (y -0.8) (width 5) (height 5.2)
  doc@'Small squares that form a larger square, which grows by one L in each step.'
  plane)
(stepper build (in-order
    (jump step 1)
    (move step (to 2) (duration 0.6) (ease cubic-in-out))
    (move step (to 3) (duration 0.6) (ease cubic-in-out))
    (move step (to 4) (duration 0.6) (ease cubic-in-out)))
  (label 'add the next odd number'))
```

The faint outlines stand for the whole square, so that the canvas is not empty at step 1. For steps
with a text for each one, use a `play` with `(buttons true)` and `(labels 'first' 'second' …)` in place
of the stepper. The `label` of a play or a stepper is only for a screen reader, and the page shows no
text beside it.

## A motion that repeats

A play moves one variable, the time, from its start to its end at one speed, and every position is
computed from it. `(rounds none)` repeats without end. The slider on the same variable stops the play
and lets the reader go through the motion by hand.

Give the variable the value at the end of the movement as its start value, here 720. The reader then
sees the whole picture before pressing play. With any other start value, the bar of the play has the
word "Exploring" on it, because the figure is at no step of the play.

```mtp
; A wheel rolls along a line, and a point on its rim draws a cycloid.
(import style ink soft accent red)

; the angle in degrees by which the wheel has turned
(real turned 720 (>= 0) (<= 720))
(func rim ((real u)) (+ [(to-rad u) 1] (polar 1 (- -90 u))))

(scene plane
  (line_ (from [-1.2 0]) (to [13.8 0]) (stroke soft))
  (polyline trace (points (map (range 0 turned (num 200)) (fn u (rim u))))
      (stroke red) (stroke-width 3))
  (circle wheel (pos [(to-rad turned) 1]) (r 1) (fill none) (stroke accent) (stroke-width 2))
  (line_ (from wheel.pos) (to (rim turned)) (stroke accent) (stroke-width 2))
  (circle_ (pos (rim turned)) (r 0.16) (fill red)))

(canvas v (x -1.3) (y -0.6) (width 15.2) (height 3.2)
  doc@'A wheel that rolls to the right, with the curve that a point of its rim draws.'
  plane)
(play roll
  (in-order (rounds none)
    (move turned (from 0) (to 720) (duration 6))
    (wait 1))
  (label 'roll'))
(slider by-hand turned (from 0) (to 720) (label 'angle'))
```

A duration is a constant, so a slider for the speed cannot change it. Let the slider change a factor
in the formula of the position.

## Parts that the reader shows and hides

A toggle writes to a `bool`, and `(when …)` in the canvas draws the part. The two animations fade it.

```mtp
; The unit circle, with the sine and the cosine of an angle, each with a toggle.
(import style ink soft red green)

(angle t 50)
(bool sine-shown true)
(bool cosine-shown false)

(animation appear ((shape q))
  (at-once (jump q.drawn 1) (move q.opacity (from 0) (to 1) (duration 0.3))))
(animation vanish ((shape q))
  (in-order (move q.opacity (to 0) (duration 0.3)) (jump q.drawn 0)))

(scene plane
  (group base (defaults (fill none) (stroke soft))
    (circle_ (r 1))
    (line_ (from [-1.2 0]) (to [1.2 0]))
    (line_ (from [0 0]) (to (polar 1 t)) (stroke ink)))
  (line sine (from [(cosd t) 0]) (to (polar 1 t)) (stroke red) (stroke-width 4))
  (line cosine (from [0 0]) (to [(cosd t) 0]) (stroke green) (stroke-width 4))
  (group handle (shift (polar 1 t)) (fixed-size true)
    (circle_ (r 9) (fill ink))))

(canvas v (x -1.3) (y -1.3) (width 2.6) (height 2.6)
  doc@'The unit circle with a point to drag, and the lines of its sine and cosine.'
  base (when sine-shown sine) (when cosine-shown cosine) handle
  (foreach q {sine cosine}
    (on-show q (appear q))
    (on-hide q (vanish q)))
  (on-drag handle (as q) (jump t (or? q.arg t))))
(toggle show-sine sine-shown (label 'sine'))
(toggle show-cosine cosine-shown (label 'cosine'))
(dial turn t (label 'angle'))
(readout values f'sin = {(sind t):.2f}, cos = {(cosd t):.2f}')
```

## A formula whose colors match the figure

Each `\term{NAME}{…}` in the LaTeX is a part with a name. A `(term NAME …)` sets its color or, with a
string, a value that changes. A term with no text of its own is written `\term{NAME}{}`.

```mtp
; (a + b)² as four areas, in the colors of the formula.
(import style ink accent orange green)

(real a 2 (>= 0.5) (<= 3))
(real b 1 (>= 0.5) (<= 3))

(motif area ((real left) (real low) (nonneg w) (nonneg h) (color paint))
  (rect_ (pos [(+ left (/ w 2)) (+ low (/ h 2))]) (width w) (height h)
      (fill paint) (fill-opacity 0.6) (stroke ink)))

(scene plane
  (area_ (left 0) (low 0) (w a) (h a) (paint accent))
  (area_ (left a) (low a) (w b) (h b) (paint orange))
  (area_ (left a) (low 0) (w b) (h a) (paint green))
  (area_ (left 0) (low a) (w a) (h b) (paint green)))
(canvas v (x -0.2) (y -0.2) (width 6.4) (height 6.4)
  doc@'A square of side a + b, cut into a square on a, a square on b and two rectangles.'
  plane)

(formula square $'(a+b)^2 = \term{aa}{a^2} + \term{ab}{2ab} + \term{bb}{b^2} = \term{all}{}'
  (term aa (fill accent))
  (term ab (fill green))
  (term bb (fill orange))
  (term all f'{(^ (+ a b) 2):.1f}'))
(display shown square)
(slider side-a a (from 0.5) (to 3) (label 'a'))
(slider side-b b (from 0.5) (to 3) (label 'b'))
```

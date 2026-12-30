# Examples

These are ten short figures, each with its whole source. To use one, copy the source into a `.mtp`
file and follow the [quickstart](quickstart.md) from step 3. The repository has
[36 longer sources](https://github.com/aris-pub/mathterpiece/tree/main/examples).

## A slider and a number in the text

The slider sets `n`, and the polygon and the readout follow it. The conditions `(>= 3)` and `(<= 12)` keep `n` from 3 to 12.

```{mtp-example}
(int n 5 (>= 3) (<= 12))
(scene s
  (polygon sides (fill #'mediumslateblue')
      (points (map (range 0 n) (fn k (polar 1 (/ (* 360 k) n)))))))
(canvas v (x -1.2) (y -1.2) (width 2.4) (height 2.4) s)
(slider count n (from 3) (to 12) (label 'sides'))
(readout total f'{n} sides, each angle {(* 180 (- 1 (/ 2 n))):.1f}°')
```

## Points to drag

Each `on-drag` writes the position of one point. The red point is always halfway between the two.

```{mtp-example}
(scene s
  (circle a (r 0.1) (pos [-1 -0.5]) (fill #'mediumslateblue'))
  (circle b (r 0.1) (pos [1 0.5]) (fill #'mediumslateblue'))
  (line_ (from a.pos) (to b.pos) (stroke #'gray') (pointer-events false))
  (circle_ (r 0.06) (pos (lerp a.pos b.pos 1/2)) (fill #'crimson')))
(canvas v (x -2) (y -1.5) (width 4) (height 3) s
  (on-drag a a.pos)
  (on-drag b b.pos))
```

## Buttons

Each button changes `size` over 0.6 seconds.

```{mtp-example}
(real size 0.3 (>= 0.2) (<= 1))
(scene s (circle_ (r size) (fill #'darkcyan')))
(canvas v (x -1.2) (y -1.2) (width 2.4) (height 2.4) s)
(button grow (move size (to 1) (duration 0.6)) (label 'grow'))
(button shrink (move size (to 0.2) (duration 0.6)) (label 'shrink'))
```

## Show and hide a shape

The line is drawn only while `shown` is true. Its type is `line|none`, because it may be absent.

```{mtp-example}
(bool shown true)
(scene s
  (circle rim (r 1) (fill none) (stroke #'gray'))
  (line|none radius (from [0 0]) (to (polar 1 40))
      (stroke #'crimson') (stroke-width 3))
  (exists-when radius shown))
(canvas v (x -1.2) (y -1.2) (width 2.4) (height 2.4) s)
(toggle with-radius shown (label 'show the radius'))
```

## An animation with a play button

The steps in `in-order` run one after another. The `ease` comes from the standard library.

```{mtp-example}
(import eases cubic-in-out)
(real t 0 (>= 0) (<= 1))
(scene s
  (line_ (from [-1 0]) (to [1 0]) (stroke #'gray'))
  (circle_ (r 0.12) (pos [(- (* 2 t) 1) 0]) (fill #'crimson')))
(canvas v (x -1.3) (y -0.5) (width 2.6) (height 1) s)
(play run
    (in-order (move t (from 0) (to 1) (duration 1.5) (ease cubic-in-out))
      (wait 0.5)
      (move t (to 0) (duration 1.5) (ease cubic-in-out)))
    (label 'there and back'))
```

## Many shapes from one line

The `foreach` makes one circle for each `k` from 0 up to `n`, each with its own place and color.

```{mtp-example}
(int n 12 (>= 1) (<= 24))
(scene s
  (foreach k n
    (circle @'dot-{k}' (r 0.08) (pos (polar 1 (/ (* 360 k) n)))
        (fill (mix #'crimson' #'dodgerblue' (min 1 (/ k n)))))))
(canvas v (x -1.2) (y -1.2) (width 2.4) (height 2.4) s)
(slider count n (from 1) (to 24) (label 'dots'))
```

## The graph of a function

The `axes_` come from the file `marks` of the standard library. The curve goes through 61 points.

```{mtp-example}
(import marks)
(real a 1 (>= -2) (<= 2))
(scene s
  (marks.axes_ (left -3) (right 3) (bottom -2) (top 4) (stroke #'gray'))
  (parametric graph (range -3 3 (num 61)) (fn x [x (* a x x)])
      (stroke #'crimson') (stroke-width 3)))
(canvas v (x -3) (y -2) (width 6) (height 6) s)
(slider factor a (from -2) (to 2) (label 'a'))
```

## A formula with a live value

The formula is written in LaTeX. `\term{value}{}` marks the place of the value that changes.

```{mtp-example}
(real x 3 (>= 0) (<= 10))
(formula square $'x^2 = \term{value}{}'
  (term value f'{(* x x):.2f}'))
(display shown square)
(slider input x (from 0) (to 10) (label 'x'))
```

## A shape of your own

A `motif` is a shape made of other shapes. This one has a parameter, `petals`, and is used twice.

```{mtp-example}
(motif flower ((int petals const@5 (>= 1)))
  (foreach k petals
    (circle_ (r 0.3) (pos (polar 0.5 (/ (* 360 k) petals)))
        (fill #'mediumslateblue') (fill-opacity 0.4)))
  (circle_ (r 0.2) (fill #'gold')))
(scene s
  (flower_ (petals 5) (shift [-1.2 0]))
  (flower_ (petals 8) (shift [1.2 0])))
(canvas v (x -2.4) (y -1.2) (width 4.8) (height 2.4) s)
```

## A shape that reacts to the pointer

The red bar is darker while the pointer is over it. The slider sets the width of both bars.

```{mtp-example}
(real p 0.3 (>= 0) (<= 1))
(bool lit false)
(scene s
  (rect yes (width p) (height 0.4) (pos [(/ p 2) 0])
      (fill #'crimson') (fill-opacity (if lit 1 0.5)))
  (rect no (width (- 1 p)) (height 0.4) (pos [(/ (+ 1 p) 2) 0])
      (fill #'dodgerblue') (fill-opacity 0.5)))
(canvas v (x -0.1) (y -0.4) (width 1.2) (height 0.8) s
  (on-enter yes (jump lit true))
  (on-leave yes (jump lit false)))
(slider chance p (from 0) (to 1) (label 'p'))
```

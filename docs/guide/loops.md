# Figures that run by themselves

A ball that bounces, planets that pull on each other, or a small game go on without the reader. In mtp, such a figure takes one small step again and again. This page builds one in three examples.

## One step, repeated without end

```{mtp-example}
:title: A ball that bounces
(real dt const@0.02)
(real y 2)
(real v 0)
(real next-v
  (if (and (< y 0.2) (< v 0))
      (- v)
      (- v (* 9 dt))))
(real next-y (+ y (* dt next-v)))
(scene s
  (line_ (from [-1 0]) (to [1 0])
      (stroke #'gray') (stroke-width 2))
  (circle_ (y y) (r 0.2)
      (fill #'crimson')))
(canvas c (x -1.6) (y -0.2)
    (width 3.2) (height 2.6) s)
(button run (in-order (rounds none)
    (at-once (jump v next-v)
             (jump y next-y))
    (wait dt))
  (label 'run'))
(button stop (jump y y) (label 'stop'))
```

- `y` and `v` hold what is true now: how high the ball is, and how fast it rises.
- `next-v` and `next-y` are worked out from them, so they always hold the values of the next step.
- The loop is an {doc}`in-order <forms/in-order>` with `(rounds none)`. In each round, it writes the next values and waits.
- The jumps stand in one `at-once`, so all of them read the values from before the step.

The button `stop` writes to `y`, which the loop writes too. When two writers write to one value, the one that started later takes over and the other one ends. So `stop` ends the loop, and the ball stays where it is.

## What the reader does

The same rule means that a tap must not write to `v` or `y`: the loop would end. So the tap writes to a variable of its own, and the loop reads it.

```{mtp-example}
:title: Tap to kick the ball
(real dt const@0.02)
(real y 0.2)
(real v 0)
(int taps 0)
(int used 0)
(real next-v
  (cond ((> taps used) 4)
        ((and (<= y 0.2) (<= v 0)) 0)
        (else (- v (* 9 dt)))))
(real next-y
  (max 0.2 (+ y (* dt next-v))))
(scene s
  (group all
    (rect_ (pos [0 1.1]) (width 3.2)
        (height 2.6) (fill #'aliceblue')
        (stroke none))
    (line_ (from [-1 0]) (to [1 0])
        (stroke #'gray') (stroke-width 2))
    (circle_ (y y) (r 0.2)
        (fill #'crimson'))))
(canvas c (x -1.6) (y -0.2)
    (width 3.2) (height 2.6)
  s
  (on-click all (jump taps (+ taps 1)))
  (on-ready (in-order (rounds none)
    (at-once (jump v next-v)
             (jump y next-y)
             (jump used taps))
    (wait dt))))
```

- `taps` counts the taps. Only the {doc}`on-click <forms/on-click>` writes to it.
- `used` is the number of taps that the loop has seen. Only the loop writes to it.
- While `taps` is larger than `used`, there is a new tap, and the next step kicks the ball.
- The loop starts with {doc}`on-ready <forms/on-view>`, as soon as the reader sees the canvas.

## A small game

The game has the same parts, with more variables. Tap to start, and tap to hop over the block. The block gets faster with each point.

```{mtp-example}
:title: Hop
(real dt const@0.02)
(real y 0)
(real v 0)
(real x 6)
(int score 0)
(bool over true)
(int taps 0)
(int used 0)

; what is true now
(bool tapped (> taps used))
(bool hit (and (< (abs x) 0.5) (< y 0.6)))
(bool passed (< x -1.5))
(bool still (and over (not tapped)))

; what comes next
(bool next-over
  (or still (and hit (not over))))
(real next-v
  (cond (over 0)
        ((and tapped (= y 0)) 6)
        ((and (= y 0) (<= v 0)) 0)
        (else (- v (* 16 dt)))))
(real next-y
  (if still y
      (max 0 (+ y (* dt next-v)))))
(real next-x
  (cond (still x)
        ((or over passed) 6)
        (else (- x
          (* dt (+ 3 (* 0.2 score)))))))
(int next-score
  (cond ((and over tapped) 0)
        ((and passed (not over))
          (+ score 1))
        (else score)))

(scene s
  (group all
    (rect_ (pos [2 1.4]) (width 7)
        (height 3.6) (fill #'aliceblue')
        (stroke none))
    (line_ (from [-1.5 0]) (to [5.5 0])
        (stroke #'gray') (stroke-width 2))
    (rect_ (pos [0 (+ y 0.3)])
        (width 0.5) (height 0.6)
        (fill #'mediumslateblue'))
    (rect_ (pos [x 0.3])
        (width 0.5) (height 0.6)
        (fill #'crimson'))
    (text_ f'{score}' (pos [2 2.6])
        (halign 'middle'))
    (text|none_ (when over 'tap to run')
        (pos [2 1.6]) (halign 'middle'))))
(canvas c (x -1.5) (y -0.4)
    (width 7) (height 3.6)
  s
  (on-click all (jump taps (+ taps 1)))
  (on-ready (in-order (rounds none)
    (at-once
      (jump y next-y) (jump v next-v)
      (jump x next-x) (jump used taps)
      (jump score next-score)
      (jump over next-over))
    (wait dt))))
```

- `y` is the height of the runner, and `x` is the place of the block.
- While the game is `over`, each next value is the value that holds now, so the picture stands still. The loop goes on and waits for a tap.

## Good to know

- A figure that moves by itself for longer than five seconds distracts readers from the text beside it. Start it with a button or a tap, as here, or give the reader a button that stops it.
- A {doc}`play <forms/play>` fits a movement with a beginning and an end, since its bar lets the reader go back and forth in time. For a loop, the bar stands for one round, which is only one small step here.
- [The three-body problem](https://github.com/aris-pub/mathterpiece/blob/main/examples/three-body.mtp) is a longer example, which takes several steps in each round.

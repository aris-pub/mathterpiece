# `listener`

What the listeners have in common. A listener starts a movement when the reader does something in a view: a click, a drag, a tap. It is written in the body of the {doc}`canvas` or the {doc}`display`.

```mtp-sig
(listener
  (as:NAME none)
  (active:bool true)
  (priority:(int (>= 1) (<= 1000)) D)
  (doc:string '')
  CONDITIONS:bool*)
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle c (r 0.4) (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  s
  (on-click c (move c.r (to 1) (duration 0.4))))
```

## Arguments

```{mtp-arguments} listener
as: A name for the position of the pointer: with `(as p)`, the movement can read `p`.
active: While this is false, the listener does nothing.
priority: Which of two writers wins when both write to one variable at one moment: the one with the higher number. The default D is 700 for a drag and 500 for a click.
CONDITIONS: Conditions at the end, such as `(<= c.x 1)`. The listener never writes a value that breaks one of them.
```

## Nice examples

```{mtp-example}
:title: Color by touch
(scene s
  (foreach i 9
    (foreach j 9
      (rect @'cell-{i}-{j}' (pos [i j])
          (width 0.95) (height 0.95)
          (fill #'gainsboro')))))
(canvas v s
  (foreach i 9
    (foreach j 9
      (on-enter @'cell-{i}-{j}'
        (jump @'cell-{i}-{j}'.fill
              (mix #'crimson' #'gold'
                   (/ (+ i j) 16)))))))
```

```{mtp-example}
:title: Not past the wall
(scene s
  (line_ (from [1 -1.2]) (to [1 1.2])
      (stroke #'gray') (stroke-width 6))
  (circle c (r 0.25) (fill #'crimson')))
(canvas v (x -1.6) (y -1.3)
    (width 3.2) (height 2.6)
  s
  (on-drag c c.pos (<= c.x 0.7)
                   (>= c.x -1.3)))
```

## See also

{doc}`on-click`, {doc}`on-drag`, {doc}`on-enter`, {doc}`on-pointermove`, {doc}`on-show`, {doc}`on-view` and {doc}`on-live`, and in the specification {ref}`what the listeners share <spec:listener-arguments>`.

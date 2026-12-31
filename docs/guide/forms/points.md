# Points

A point is written `[x y]`. Points can be added, subtracted and multiplied by numbers.

## Example

```{mtp-example}
:title: Example 1
(scene s
  (rect r (width 2) (height 1)
      (fill #'lavender'))
  (circle_ (pos (top r 0.3)) (r 0.1))
  (circle_ (pos (bottom-right r)) (r 0.1)))
(canvas v s)
```

## Functions

```{mtp-functions}
polar: The point at the distance R from `[0 0]`, in the direction A, in degrees.
dist: The distance between two points.
top: The middle of the top side of the box around a shape, or GAP above it.
bottom: The middle of the bottom side.
left: The middle of the left side.
right: The middle of the right side.
top-left: The top left corner.
top-right: The top right corner.
bottom-left: The bottom left corner.
bottom-right: The bottom right corner.
```

For a point `p`, `p.x` and `p.y` are its two numbers, `p.mod` is its distance from `[0 0]`, and `p.arg` is its direction, an `angle`, which is `none` for `[0 0]`.

## Nice examples

```{mtp-example}
:title: Multiply by a point
(scene s
  (circle z (pos [0.85 0.35]) (r 0.07)
      (fill #'crimson'))
  (foreach k 40
    (circle_ (r 0.04)
        (fill #'mediumslateblue')
        (pointer-events false)
        (pos (polar (^ z.pos.mod k)
          (* k (or? (unwrap z.pos.arg)
                    0)))))))
(canvas v (x -1.4) (y -1.4)
    (width 2.8) (height 2.8)
  s (on-drag z z.pos (<= z.pos.mod 1)))
```

```{mtp-example}
:title: Labels that follow
(real w 2 (>= 0.5) (<= 4))
(scene s
  (rect r (width w) (height (/ 3 w))
      (fill #'lightsteelblue'))
  (text_ f'{w:.1f}' (pos (bottom r 0.1))
      (halign 'middle') (valign 'top'))
  (text_ f'{(/ 3 w):.1f}' (pos (right r 0.1))
      (valign 'middle')))
(canvas v (x -2.8) (y -3.6)
    (width 5.8) (height 7) s)
(slider sw w (from 0.5) (to 4)
    (label 'width'))
```

## See also

{doc}`angles`, {doc}`geometry` and {doc}`lists`, and in the specification {ref}`points and distances <spec:point-functions>`.

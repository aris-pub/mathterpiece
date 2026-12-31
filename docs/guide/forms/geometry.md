# The file geometry

Functions on points, segments and circles. The file is part of the standard library.

## Example

```{mtp-example}
:title: Example 1
(import geometry midpoint)
(scene s
  (line l (from [0 0]) (to [3 1])
      (stroke #'gray'))
  (circle_ (pos (midpoint l.from l.to))
      (r 0.1)))
(canvas v s)
```

## Names

| Call | Value |
|---|---|
| `(midpoint a b)` | the point halfway between two points |
| `(rotated p a)`, `(rotated p a center)` | p turned counterclockwise by a degrees, around `[0 0]` or around another point |
| `(dot a b)`, `(cross a b)` | the dot product and the cross product of two points |
| `(normalized p)` | the point in the direction of p at distance 1 |
| `(line-meet a b)` | where two lines meet, and `none` when they are parallel |
| `(line-circle-meet a c)` | the points where a line meets a circle, in a list |
| `(circle-meet c d)` | the points where two circles meet, in a list |
| `(segment-box-meet a lo hi)` | the points where a segment crosses the edge of the box with the corners lo and hi, in a list |
| `(projection p a)` | the point of a line nearest to p |
| `(nearest-point-on-segment p a)` | the point of a segment nearest to p |
| `(angle-bisector p vertex q)` | the segment that halves an angle |
| `(circumcenter p q r)` | the center of the circle through three points |
| `(has-point? ps p)` | whether p is one of the points of a list |
| `(snapped p q distance)` | q when it is at most that far from p, and p otherwise. q can be a list of points: then the nearest one counts |
| `(snapped-to-grid p step)`, `(snapped-to-grid p step distance)` | the nearest point of a grid, and with a distance only when it is that near |

A line or a segment is any value with a `from` and a `to`, such as a {doc}`line`.

## Nice examples

```{mtp-example}
:title: The circle through three points
(import geometry circumcenter)
(scene s
  (circle a (pos [-1 -0.5]) (r 0.09))
  (circle b (pos [1.1 -0.4]) (r 0.09))
  (circle c (pos [0.2 1]) (r 0.09))
  (point|none m
    (circumcenter a.pos b.pos c.pos))
  (circle|none_ (pos m) (r (dist m a.pos))
      (fill none) (stroke #'crimson')
      (stroke-width 2)))
(canvas v (x -2.2) (y -1.8)
    (width 4.4) (height 3.8)
  s
  (foreach k {a b c} (on-drag k k.pos)))
```

```{mtp-example}
:title: Where circles meet
(import geometry circle-meet)
(scene s
  (circle a (x -0.5) (r 1) (fill #'steelblue')
      (fill-opacity 0.3))
  (circle b (x 0.6) (r 0.8) (fill #'orange')
      (fill-opacity 0.3))
  (let ((ps (circle-meet a b)))
    (foreach k 2
      (circle|none_ (pos ps[k]) (r 0.07)
          (fill #'crimson')))))
(canvas v (x -2.2) (y -1.6)
    (width 4.4) (height 3.2)
  s (on-drag a a.pos) (on-drag b b.pos))
```

```{mtp-example}
:title: A corner that finds the right spots
(import geometry snapped)
(list[point] spots
  const@{[0 0] [2 0] [1 1.732]})
(scene s
  (foreach q spots
    (circle_ (pos q) (r 0.12) (fill none)
        (stroke #'crimson')))
  (circle c (pos [0.7 0.6]) (r 0.12)
      (fill #'steelblue')))
(canvas v (x -0.6) (y -0.5)
    (width 3.2) (height 2.8)
  s
  (on-drag c (as q)
    (jump c.pos (snapped q spots 0.3))))
```

```{mtp-example}
:title: An arrow to a dot that is out of view
(import geometry segment-box-meet)
(real far 3 (>= 0.5) (<= 4))
(real turned 25 (>= 0) (<= 360))
(scene s
  (circle dot (pos (polar far turned)) (r 0.12)
      (fill #'crimson'))
  (line ray (to dot.pos) (stroke #'gray')
      (dash {4 4}))
  (let ((ps (segment-box-meet
              ray [-1.9 -1.1] [1.9 1.1])))
    (line|none_ (from (* 0.8 ps[0])) (to ps[0])
        (stroke #'crimson') (stroke-width 3)
        (head-end 'dart'))))
(canvas v (x -2) (y -1.2) (width 4) (height 2.4)
  s)
(slider sf far (from 0.5) (to 4)
    (label 'distance'))
(slider st turned (from 0) (to 360)
    (label 'direction'))
```

## See also

{doc}`points` and {doc}`math`, and in the specification {ref}`the file geometry <spec:geometry-file>`.

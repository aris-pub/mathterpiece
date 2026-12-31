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
| `(projection p a)` | the point of a line nearest to p |
| `(nearest-point-on-segment p a)` | the point of a segment nearest to p |
| `(angle-bisector p vertex q)` | the segment that halves an angle |
| `(circumcenter p q r)` | the center of the circle through three points |
| `(has-point? ps p)` | whether p is one of the points of a list |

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

## See also

{doc}`points` and {doc}`math`, and in the specification {ref}`the file geometry <spec:geometry-file>`.

# `scene`

Holds the shapes of a figure. A source has at most one scene, and each canvas draws it or a part of it.

```{mtp-signature} scene
```

## Example

```{mtp-example}
:title: Example 1
(scene s
  (circle_ (r 1)))
(canvas v s)
```

## Arguments

```{mtp-arguments} scene
background: The color behind the shapes, or `none` for the color of the page.
ITEMS: The shapes, the groups and the variables of the scene. The first one is drawn at the bottom.
```

A variable that is declared in a scene is an attribute of it: with `(scene s (real k 2))`, `s.k` is 2.

## Nice examples

```{mtp-example}
:title: A sky full of stars
(scene night (background #'midnightblue')
  (foreach k 120
    (circle_ (fill #'white')
        (pos [(mod (* 3.708 k) 6)
              (mod (* 2.31 k k) 4)])
        (r (+ 0.01 (* 0.03 (abs
                        (sin (* 13 k)))))))))
(canvas v (x 0) (y 0)
    (width 6) (height 4) night)
```

```{mtp-example}
:title: The whole scene turns
(scene s
  (foreach i 7
    (foreach j 7
      (rect_ (pos [(- i 3) (- j 3)])
          (width 0.5) (height 0.5)
          (fill (mix #'mediumslateblue'
                     #'crimson'
                     (/ (+ i j) 12)))))))
(canvas v (x -4.5) (y -4.5)
    (width 9) (height 9) s)
(slider angle-of-s s.rotate
    (from 0) (to 90) (label 'rotate'))
```

## See also

{doc}`group` and {doc}`canvas`, and in the specification {ref}`the scene <spec:the-scene>`.

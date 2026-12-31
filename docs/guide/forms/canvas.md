# `canvas`

Draws the scene, or some of its shapes, on the page. A source may have several canvases of one scene. On the page, it is `<mtp-canvas>`.

```{mtp-signature} canvas
```

## Example

```{mtp-example}
:title: Example 1
(scene s (circle_ (r 1)))
(canvas v s)
```

## Arguments

```{mtp-arguments} canvas
x, y, width, height: The box of the scene that the canvas draws: its lower-left corner and its size. With none of the four, the box fits the shapes.
pan: With `true`, the reader can move the box by dragging.
zoom: How far the reader can zoom, from LO to HI times the first size: `(zoom 1 8)`. With no `zoom`, not at all.
ITEMS: What is drawn, from the bottom to the top: the scene, or some of its shapes and groups, also with `(when C X)`. Listeners go here too.
```

## Nice examples

```{mtp-example}
:title: Two canvases, one scene
(scene s
  (foreach k 40
    (circle_ (r 0.1) (fill #'steelblue')
        (pos (polar (* 0.1 k) (* 47 k)))))
  (circle eye (r 1) (fill #'crimson')
      (fill-opacity 0.1)
      (stroke #'crimson') (stroke-width 3)))
(canvas whole (x -4.4) (y -4.4)
    (width 8.8) (height 8.8)
  s (on-drag eye (as p) (move eye.pos (to p))))
(canvas close (x (- eye.x 1)) (y (- eye.y 1))
    (width 2) (height 2) s)
```

```{mtp-example}
:title: A map to pan and zoom
(scene s
  (foreach i 21
    (foreach j 21
      (rect_ (pos [i j]) (width 0.9)
          (height 0.9)
          (fill (mix #'seagreen' #'khaki'
            (abs (* (sin (* 0.6 i))
                    (cos (* 0.4 j))))))))))
(canvas v (pan true) (zoom 1 8)
    (x 0) (y 0) (width 20) (height 20) s)
```

## See also

{doc}`scene`, {doc}`readout`, {doc}`display` and {doc}`listener`, and in the specification {ref}`canvases <spec:canvas-signature>`.

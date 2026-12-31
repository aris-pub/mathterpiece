# Quickstart

This page has four steps. At the end you have a live figure on your own web page.

## 1. Install mtp

You need [uv](https://docs.astral.sh/uv/), which installs Python for you if you do not have it.

```sh
uv tool install mathterpiece
```

You now have the `mtp` command. If you use pip, run `pip install mathterpiece` instead, with
Python 3.13 or later.

## 2. Write a figure

Save this as `circle.mtp` in a new folder:

```{mtp-example}
; a point on the unit circle, with its cosine in red and its sine in green
(angle theta 40)
(scene plane
  (circle rim (r 1) (fill none) (stroke #'gray'))
  (line cos (from [0 0]) (to [(cosd theta) 0])
      (stroke #'crimson') (stroke-width 4))
  (line sin (from [(cosd theta) 0]) (to (polar 1 theta))
      (stroke #'seagreen') (stroke-width 4))
  (circle p (r 0.07) (pos (polar 1 theta)) (fill #'mediumslateblue')))
(canvas v (x -1.25) (y -1.25) (width 2.5) (height 2.5) plane
  (on-drag p (as q) (move theta (to (or? q.arg theta)))))
(dial turn theta (label 'angle'))
```

The figure is live: drag the point, or turn the dial.

- `(angle theta 40)` declares a variable. An angle starts again at 0 after 360.
- The `scene` holds the shapes: a circle, two lines and a point. Their positions are written with
  `theta`, so they follow it.
- The `canvas` draws the scene. Its `on-drag` sets `theta` to the direction of the pointer.
- The `dial` sets `theta` too.

## 3. Check it and see it

```sh
mtp check circle.mtp
mtp serve circle.mtp
```

`mtp check` prints the first error with its line and column, or `no errors`. `mtp serve` prints an
address. Open it in a browser to see the figure. The page reloads each time that you save the file.

## 4. Put it on a page

```sh
mtp compile circle.mtp
```

This writes `circle.mtpc`, the compiled figure. Save this page as `index.html` in the same folder:

```html
<!doctype html>
<meta charset="utf-8">
<script type="module" src="https://cdn.jsdelivr.net/npm/mathterpiece@0.3.0/dist/mathterpiece.js"></script>

<mtp-model id="circle" src="circle.mtpc"></mtp-model>
<mtp-canvas model="circle" name="v" style="display: block; max-width: 400px"></mtp-canvas>
<p>Turn the point: <mtp-dial model="circle" name="turn"></mtp-dial></p>
```

The script is the runtime, from npm. `<mtp-model>` loads the figure. `<mtp-canvas>` and
`<mtp-dial>` place its canvas and its dial, by the names `v` and `turn` in the source. You can
place them anywhere in your text.

A browser loads `circle.mtpc` only from a web server, not from a file on your disk. To try the
page, run this in the folder, and open <http://localhost:8000>:

```sh
uv run --no-project python -m http.server
```

## Next

- Copy one of the [examples](examples.md) and change it.
- If you use Emacs, the repository has
  [a mode for `.mtp` files](https://github.com/aris-pub/mathterpiece/blob/main/editors/mtp-mode.el).

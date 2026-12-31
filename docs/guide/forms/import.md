# `import`

Makes the names of another file usable: one of the standard library, or one of your own.

```mtp-sig
(import FILE NAMES…)
```

## Example

```{mtp-example}
:title: Example 1
(import eases cubic-in-out)
(scene s (circle c (x -1) (r 0.2)))
(canvas v (x -1.4) (y -0.5)
    (width 2.8) (height 1) s)
(button go (move c.x (to 1) (duration 1)
             (ease cubic-in-out))
    (label 'go'))
```

## Parts

| Part | What it is |
|---|---|
| `FILE` | The file, without its `.mtp`: `eases`, or `house` for a file `house.mtp` in the same folder. |
| `NAMES` | The names to use on their own. Left out, every name of the file is usable with the name of the file before it: `eases.cubic-out`. |

The standard library has the files {doc}`eases`, {doc}`marks`, {doc}`colors`, {doc}`style`, {doc}`math`, {doc}`geometry`, {doc}`strings`, {doc}`animations` and {doc}`rand`.

## Nice examples

```{mtp-example}
:title: Three files at work
(import eases)
(import marks grid)
(import colors okabe-ito)
(scene s
  (grid_ (left -1) (right 5) (bottom -1)
      (top 5))
  (rect r (pos [0 0]) (width 0.9)
      (height 0.9)
      (fill okabe-ito.vermillion)))
(canvas v s)
(button go (in-order (defaults (duration 0.6)
             (ease eases.back-in-out))
    (move r.x (to 4)) (move r.y (to 4))
    (move r.x (to 0)) (move r.y (to 0)))
  (label 'go'))
```

## See also

{doc}`eases`, {doc}`marks` and {doc}`colors`, and in the specification {ref}`imports <spec:import-form>`.

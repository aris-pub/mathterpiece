# Variables

A variable: a name for a value. Its type is the head of the form. The reader changes a variable whose value is a plain number, and a variable that is worked out from others follows them.

```mtp-sig
(TYPE NAME VALUE CONDITIONS…)

(TYPE NAME const@VALUE)

(TYPE NAME free@VALUE)
```

## Example

```{mtp-example}
:title: Example 1
(real a 3)
(real b (* 2 a))
(slider s a (from 0) (to 5) (label 'a'))
(readout r f'b is {b:.1f}')
```

## Parts

| Part | What it is |
|---|---|
| `TYPE` | The type of the values: `real`, `int`, `bool`, `string`, `color`, `point`, `angle`, `list[real]`, `real\|none`, or `var` for that of the value. |
| `NAME` | The name. |
| `VALUE` | The value. When it reads other variables, the variable follows them. |
| `CONDITIONS` | Limits, such as `(>= 0)`, `(<= 10)` or `(one-of 1 2 5)`. The compiler checks that no value ever breaks them. |
| `const@` | Before a value that never changes. |
| `free@` | Before a value that is worked out from others only at the start, and that the reader changes afterwards. |

## Nice examples

```{mtp-example}
:title: Hot and cold
(real c 20 (>= -10) (<= 40))
(real f (+ 32 (* 9/5 c)))
(color k (mix #'royalblue' #'crimson'
              (/ (+ c 10) 50)))
(scene s
  (rect_ (y 1) (width 0.5) (height 4)
      (rx 0.25) (ry 0.25) (fill #'whitesmoke')
      (stroke #'gray'))
  (rect_ (y (- (/ (+ c 10) 30) 1))
      (width 0.3)
      (height (/ (+ c 10) 15)) (fill k))
  (circle_ (y -1.2) (r 0.5) (fill k)))
(canvas v (x -2) (y -2)
    (width 4) (height 5.4) s)
(slider t c (from -10) (to 40) (label '°C'))
(readout r f'{f:.0f} °F')
```

```{mtp-example}
:title: Limits that hold
(real w 2 (>= 1) (<= 4))
(real h (/ 4 w))
(scene s
  (rect_ (pos [(/ w 2) (/ h 2)]) (width w)
      (height h) (fill #'seagreen'))
  (circle p (pos [w h]) (r 0.12)))
(canvas v (x -0.3) (y -0.3)
    (width 4.8) (height 4.8)
  s (on-drag p (as q) (move w (to q.x))))
(readout r f'{w:.2f} × {h:.2f} = {(* w h)}')
```

## See also

{doc}`type`, {doc}`control` and {doc}`func`, and in the specification {ref}`variables <spec:variables>`.

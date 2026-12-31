# `toggle`

A checkbox, with which the reader sets a value to true or false.

```{mtp-signature} toggle
```

## Example

```{mtp-example}
:title: Example 1
(bool on true)
(toggle t on (label 'on'))
(readout r (if on 'yes' 'no'))
```

## Arguments

```{mtp-arguments} toggle
TARGET: The `bool` that the toggle sets.
```

## Nice examples

```{mtp-example}
:title: Lights
(foreach k 5
  (bool @'lit-{k}' free@(= (mod k 2) 0)))
(scene s
  (foreach k 5
    (circle_ (x k) (r 0.4) (stroke #'gray')
        (fill (if (name f'lit-{k}') #'gold'
                  #'darkslategray')))))
(canvas v s)
(foreach k 5
  (toggle @'light-{k}' (name f'lit-{k}')
      (label f'{(+ k 1)}')))
```

```{mtp-example}
:title: Day and night
(bool night false)
(real n (if night 1 0))
(scene s
  (rect_ (width 6) (height 4)
      (fill (if night #'midnightblue'
                #'skyblue')))
  (circle_ (pos [1 0.6]) (r 0.6)
      (fill (if night #'ivory' #'gold')))
  (circle_ (pos [(+ 1.25 (- 9 (* 9 n))) 0.75])
      (r 0.5) (fill #'midnightblue')))
(canvas v (x -3) (y -2)
    (width 6) (height 4) s)
(toggle t night (label 'night'))
```

## See also

{doc}`select` and {doc}`exists-when`, and in the specification {ref}`toggles <spec:toggle>`.

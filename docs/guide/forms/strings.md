# Strings

A string is written `'text'`. An `f'…'` string holds values, each in braces and with a format if you like: `f'{a:.2f}'`.

## Example

```{mtp-example}
:title: Example 1
(import strings superscript)
(int n 3)
(slider s n (from 1) (to 12) (label 'n'))
(readout r f'2{(superscript n)} = {(^ 2 n)}')
```

## Functions

```{mtp-functions}
concat: The parts one after another.
fmt: The value as text, with a format such as `'.2f'`.
```

`word.length` is the number of characters of a string. The file `strings` of the standard library has two functions for plain text: `(superscript 12)` is `'¹²'`, and `(subscript 12)` is `'₁₂'`.

## Nice examples

```{mtp-example}
:title: Every power of two
(import strings superscript)
(scene s
  (foreach k 16
    (rect_ (pos [(mod k 4) (- (floor
                                (/ k 4)))])
        (width 0.94) (height 0.94)
        (fill (mix #'khaki' #'crimson'
                   (/ k 15))))
    (text_ f'2{(superscript k)}'
        (pos [(mod k 4) (- (floor
                             (/ k 4)))])
        (halign 'middle') (valign 'middle'))))
(canvas v s)
```

## See also

{doc}`text`, {doc}`readout` and {doc}`text-field`, and in the specification {ref}`strings that hold values <spec:interpolated-strings>`.

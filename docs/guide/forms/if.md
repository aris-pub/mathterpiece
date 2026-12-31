# `if`, `when`, `cond`, `and`, `or`

Chooses between values. `cond` chooses among several, `when` is a value or `none`, and `and` and `or` combine conditions.

```mtp-sig
(if TEST VALUE OTHERWISE)

(when TEST VALUE)

(cond (TEST VALUE)… (else VALUE))

(and TEST…)

(or TEST…)
```

## Example

```{mtp-example}
:title: Example 1
(int n 4)
(slider s n (from 0) (to 9) (label 'n'))
(readout r (if (= (mod n 2) 0) 'even' 'odd'))
```

## Parts

| Part | What it is |
|---|---|
| `TEST` | A `bool`, such as `(< a 1)`. |
| `VALUE` | The value when the test is true. In a `cond`, that of the first test that is true. |
| `OTHERWISE` | The value when the test is false. A `when` is `none` then. |

## Nice examples

```{mtp-example}
:title: Fizz and buzz
(scene s
  (foreach k 30
    (let ((n (+ k 1))
          (c (cond
            ((= (mod n 15) 0) #'crimson')
            ((= (mod n 3) 0) #'orange')
            ((= (mod n 5) 0) #'gold')
            (else #'gainsboro'))))
      (rect_ (x (mod k 6))
          (y (- (floor (/ k 6))))
          (width 0.95) (height 0.95)
          (fill c)))))
(canvas v s)
```

```{mtp-example}
:title: One shape or another
(bool round true)
(scene s
  (circle a (fill #'crimson'))
  (rect b (width 1.8) (height 1.8)
      (fill #'steelblue')))
(canvas v (x -1.2) (y -1.2)
    (width 2.4) (height 2.4)
  (when round a) (when (not round) b))
(toggle t round (label 'round'))
```

## See also

{doc}`exists-when`, {doc}`none` and {doc}`arithmetic`, and in the specification {ref}`which parts are evaluated <spec:forms-evaluate-some-parts>`.

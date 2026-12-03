;;; mtp-mode-test.el --- Tests for mtp-mode -*- lexical-binding: t -*-
;; Run with: emacs --batch -l editors/mtp-mode.el -l editors/mtp-mode-test.el -f ert-run-tests-batch-and-exit

(require 'ert)
(require 'mtp-mode)

(defun mtp-mode-test--face-at (source word)
  "The face mtp-mode gives the first WORD in SOURCE."
  (with-temp-buffer
    (insert source)
    (mtp-mode)
    (font-lock-ensure)
    (goto-char (point-min))
    (search-forward word)
    (get-text-property (match-beginning 0) 'face)))

(ert-deftest mtp-mode-highlights-keyword-arguments ()
  (let ((src "(animation rise-up () (move rise (to 0)))\n(canvas view (x -8) (y -8) (width 16) (height 16) (pan false)\n  pond\n  (on-view (move rise (to 0) (duration 0.8) (ease ease-out))))"))
    (dolist (word '("x" "pan" "to 0" "duration" "ease"))
      (should (eq (mtp-mode-test--face-at src word) 'mtp-mode-keyword-face)))
    (should (eq (mtp-mode-test--face-at src "canvas") 'mtp-mode-form-head-face))
    (should (eq (mtp-mode-test--face-at src "animation") 'mtp-mode-form-head-face))))

(ert-deftest mtp-mode-highlights-shape-attributes ()
  (let ((src "(scene s (circle c (r 1) (fill teal) (stroke-width 2) (dash [4 2])))"))
    (dolist (word '("(r 1" "fill" "stroke-width" "dash"))
      (should (eq (mtp-mode-test--face-at src (string-trim-left word "(")) 'mtp-mode-keyword-face)))))

(ert-deftest mtp-mode-highlights-the-views-a-control-is-in ()
  (let ((src "(slider sl k (from 0) (to 1) (in view-1))\n(button b (in-order (wait 1)))"))
    (should (eq (mtp-mode-test--face-at src "in ") 'mtp-mode-keyword-face))
    (should (eq (mtp-mode-test--face-at src "in-order") 'mtp-mode-form-head-face))))

(ert-deftest mtp-mode-highlights-quiet-mode-listeners ()
  (let ((src "(canvas view s\n  (on-live (move k (to 1)))\n  (on-quiet (move k (to 0))))"))
    (should (eq (mtp-mode-test--face-at src "on-live") 'mtp-mode-form-head-face))
    (should (eq (mtp-mode-test--face-at src "on-quiet") 'mtp-mode-form-head-face))))

(ert-deftest mtp-mode-leaves-function-calls-alone ()
  (let ((src "(real v (sind (max 3 4)))"))
    (should-not (eq (mtp-mode-test--face-at src "sind") 'mtp-mode-keyword-face))
    (should-not (eq (mtp-mode-test--face-at src "max") 'mtp-mode-keyword-face))))

(ert-deftest mtp-mode-leaves-a-name-alone ()
  ;; (circle r …) names a circle r: r there is a name, not the attribute.
  (should-not (eq (mtp-mode-test--face-at "(circle fill (r 1))" "fill") 'mtp-mode-keyword-face)))

(ert-deftest mtp-mode-sets-a-docstring-apart ()
  (let ((src "(motif dot ((real r 1))\n  doc@'A dot.'\n  (circle c (r r) (fill 'red')))"))
    (should (eq (mtp-mode-test--face-at src "doc") 'mtp-mode-keyword-face))
    (should (eq (mtp-mode-test--face-at src "A dot") 'mtp-mode-doc-face))
    (should (eq (mtp-mode-test--face-at src "red") 'mtp-mode-string-face))))

(ert-deftest mtp-mode-indents-a-docstring-with-the-body ()
  (dolist (src '("(motif dot ((real r 1))\ndoc@'A dot.'\n(circle c (r r)))"
                 "(slider s (move k (from 0) (to 1))\ndoc@'Sets k.')"))
    (with-temp-buffer
      (insert src)
      (mtp-mode)
      (indent-region (point-min) (point-max))
      (goto-char (point-min))
      (search-forward "doc@")
      (should (= (current-indentation) 2)))))

(defun mtp-mode-test--indent (src)
  "SRC as mtp-mode indents it."
  (with-temp-buffer
    (insert src)
    (mtp-mode)
    (indent-region (point-min) (point-max))
    (buffer-string)))

(ert-deftest mtp-mode-reads-a-type-in-brackets-as-part-of-the-head ()
  (dolist (pair
           '(("(func[real] next\n((real s))\ns)"
              . "(func[real] next\n    ((real s))\n  s)")
             ("(func[list[real]] next\n((list[real] s) (int k))\ns)"
              . "(func[list[real]] next\n    ((list[real] s) (int k))\n  s)")
             ("(func[real]\nnext\n((real s))\ns)"
              . "(func[real]\n    next\n    ((real s))\n  s)")
             ("(func[real] next ((real s))\ns)"
              . "(func[real] next ((real s))\n  s)")
             ("(func next\n((real s))\ns)"
              . "(func next\n    ((real s))\n  s)")
             ("(func\nnext\n((real s))\ns)"
              . "(func\n    next\n    ((real s))\n  s)")
             ("(motif m\n((real v))\n(circle c))"
              . "(motif m\n    ((real v))\n  (circle c))")
             ("(list[real] xs\n[1 2])"
              . "(list[real] xs\n    [1 2])")
             ("(animation go\n((real d 1))\n(move k (to d)))"
              . "(animation go\n    ((real d 1))\n  (move k (to d)))")))
    (should (equal (mtp-mode-test--indent (car pair)) (cdr pair)))))

(ert-deftest mtp-mode-sets-a-name-string-apart ()
  (let ((src "(scene s (circle @'dot-{k}' (fill #'red')))"))
    (should (eq (mtp-mode-test--face-at src "dot") 'mtp-mode-name-string-face))
    (should (eq (mtp-mode-test--face-at src "red") 'mtp-mode-string-face))))

(ert-deftest mtp-mode-reads-a-tex-string ()
  (let ((src "(formula f $'\\frac{(a}{b} f\\'(x) \\\\' (term t (fill #'red')))"))
    (should (eq (mtp-mode-test--face-at src "$") 'mtp-mode-keyword-face))
    (should (eq (mtp-mode-test--face-at src "frac") 'mtp-mode-string-face))
    (should (eq (mtp-mode-test--face-at src "red") 'mtp-mode-string-face))))

(ert-deftest mtp-mode-highlights-the-heads-of-the-spec ()
  (let ((src "(record r (real k 1))\n(movement t k (to 1))\n(button b (with-lag (jump k 0) (wait 1)))\n(scene s (bezier c (from [0 0]) (to [1 1])))\n(real v (choreo 1))"))
    (dolist (word '("record" "movement" "with-lag" "jump" "wait" "bezier"))
      (should (eq (mtp-mode-test--face-at src word) 'mtp-mode-form-head-face)))
    (should (eq (mtp-mode-test--face-at src "choreo") 'mtp-mode-call-face))))

(ert-deftest mtp-mode-highlights-const-at-the-value ()
  (let ((src "(real c const@3)\n(real r free@(* 2 c))"))
    (should (eq (mtp-mode-test--face-at src "const") 'mtp-mode-const-face))
    (should (eq (mtp-mode-test--face-at src "free") 'mtp-mode-free-face))))

(ert-deftest mtp-mode-highlights-rounds-and-lag ()
  (let ((src "(button b (in-order (rounds 2) (lag 1) (move k (to 1))))"))
    (dolist (word '("rounds" "lag"))
      (should (eq (mtp-mode-test--face-at src word) 'mtp-mode-keyword-face)))))

(ert-deftest mtp-mode-highlights-the-built-in-types-in-brackets ()
  (let ((src "(func[nonneg] f ((list[unit] xs)) 1)"))
    (should (eq (mtp-mode-test--face-at src "nonneg") 'mtp-mode-type-face))
    (should (eq (mtp-mode-test--face-at src "unit") 'mtp-mode-type-face))))

(ert-deftest mtp-mode-reads-an-intersection-as-one-word ()
  (with-temp-buffer
    (insert "(func f ((shape&positioned p)) 1)")
    (mtp-mode)
    (goto-char (point-min))
    (search-forward "shape")
    (should (equal (thing-at-point 'symbol t) "shape&positioned"))))

;;; mtp-mode-test.el ends here

(ert-deftest mtp-mode-highlights-declared-names ()
  (let ((src "(func[bool] done ((list[real] s)) (>= (part s 0) 1))\n(real k 1)\n(scene s (circle dot (r 1)))"))
    (should (eq (mtp-mode-test--face-at src "done") 'mtp-mode-function-name-face))
    (should (eq (mtp-mode-test--face-at src "k 1") 'mtp-mode-variable-name-face))
    (should (eq (mtp-mode-test--face-at src "dot") 'mtp-mode-variable-name-face))))

(ert-deftest mtp-mode-highlights-types-in-brackets ()
  (let ((src "(func[bool] done ((list[real] s)) s)"))
    (should (eq (mtp-mode-test--face-at src "bool") 'mtp-mode-type-face))
    (should (eq (mtp-mode-test--face-at src "real") 'mtp-mode-type-face))))

(ert-deftest mtp-mode-highlights-calls ()
  (let ((src "(real v (next (part s 0) (+ 1 2)))"))
    (dolist (word '("next" "part" "+ 1"))
      (should (eq (mtp-mode-test--face-at src word) 'mtp-mode-call-face)))))

(ert-deftest mtp-mode-highlights-what-let-binds ()
  (let ((src "(let ((i (part s 0)) (j 2)) (+ i j))"))
    (should (eq (mtp-mode-test--face-at src "i (") 'mtp-mode-variable-name-face))
    (should (eq (mtp-mode-test--face-at src "j 2") 'mtp-mode-variable-name-face))
    (should (eq (mtp-mode-test--face-at src "part") 'mtp-mode-call-face))))

(ert-deftest mtp-mode-highlights-numbers ()
  (should (eq (mtp-mode-test--face-at "(real k -12.5)" "-12.5") 'mtp-mode-number-face)))

(ert-deftest mtp-mode-highlights-nested-types-and-bindings-named-like-arguments ()
  (let ((src "(func[list[real]] step ((real s)) (let ((c 2)) c))"))
    (should (eq (mtp-mode-test--face-at src "real]") 'mtp-mode-type-face))
    (should (eq (mtp-mode-test--face-at src "c 2") 'mtp-mode-variable-name-face))))

(ert-deftest mtp-mode-sets-free-starts-apart ()
  ;; free@ declares a free value though an expression follows it, so it must stand out.
  (should (eq (mtp-mode-test--face-at "(real k free@(* 2 a))" "free@") 'mtp-mode-free-face))
  (should (eq (mtp-mode-test--face-at "(real k (free (* 2 a)))" "free") 'mtp-mode-free-face)))

(ert-deftest mtp-mode-draws-nothing-in-italic ()
  ;; The author's rule: no italic. Every face the mode uses is its own, upright whatever the
  ;; theme's face it takes its color from.
  (let ((faces (seq-filter (lambda (f) (string-prefix-p "mtp-mode-" (symbol-name f))) (face-list))))
    (should (> (length faces) 5))
    (dolist (f faces) (should (eq (face-attribute f :slant) 'normal)))))

(ert-deftest mtp-mode-draws-heads-heavier-than-calls ()
  ;; Bold, which every font has: a weight the font lacks is drawn regular (seen 2026-11-07).
  (should (eq (face-attribute 'mtp-mode-form-head-face :weight) 'bold))
  (should (eq (face-attribute 'mtp-mode-call-face :weight) 'normal))
  (should (eq (mtp-mode-test--face-at "(real v (next 1))" "next") 'mtp-mode-call-face)))

(ert-deftest mtp-mode-reapplies-its-faces-when-loaded-again ()
  ;; defface leaves a face that exists as it is, so a reloaded mode kept old weights.
  (face-spec-set 'mtp-mode-form-head-face '((t :weight light)) 'face-defface-spec)
  (load (symbol-file (quote mtp-mode) (quote defun)) nil t)
  (should (eq (face-attribute 'mtp-mode-form-head-face :weight) 'bold)))

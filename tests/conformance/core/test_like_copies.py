"""Conformance tests of the rule like-copies (docs/spec/core.md)."""

from ..live import live
from ._shared import accepted, compile_error, pytest, rule, same_meaning

CLIP = "(motif m () (circle c (r 1))) (scene s (m a (clip ({clip} (width 1)))) {more})"


@rule("like-copies")
class TestLikeCopies:
    def test_like_on_a_shape(self):
        same_meaning(
            "(scene s (circle a (r 2) (fill #'red')) (circle b (like a) (fill #'blue')))",
            "(scene s (circle a (r 2) (fill #'red')) (circle b (fill #'blue') (r 2)))",
        )

    def test_like_copies_what_the_items_read(self):
        src = "(real k 1 (>= 0)) (scene s (circle a (r (* 2 k))) (circle b (like a)))"
        same_meaning(
            src, "(real k 1 (>= 0)) (scene s (circle a (r (* 2 k))) (circle b (r (* 2 k))))"
        )

    def test_like_splits_pos(self):
        same_meaning(
            "(scene s (circle a (pos [1 2]) (r 1)) (circle b (like a) (x 5)))",
            "(scene s (circle a (pos [1 2]) (r 1)) (circle b (x 5) (y (. {1 2} 1)) (r 1)))",
        )

    def test_like_on_a_text_copies_its_string(self):
        same_meaning(
            "(scene s (text a 'hi' (halign 'start')) (text b (like a) (x 1)))",
            "(scene s (text a 'hi' (halign 'start')) (text b 'hi' (x 1) (halign 'start')))",
        )

    BUILT = (
        "(motif (name 'm') ((real u 0)) (circle c (x u)))"
        " (foreach i 2 (variant @'v-{i}' ((real u 0)) (circle_ (x u)))) "
        " (record r (real u 7)) "
    )

    @pytest.mark.parametrize("start", ["", "(import lib) "])
    @pytest.mark.parametrize(("m", "x"), [("m", "b.c.x"), ("v-1", "b.x")])
    def test_a_template_whose_name_a_string_builds(self, tmp_path, start, m, x):
        (tmp_path / "lib.mtp").write_text(self.BUILT.replace(" 7)", " const@7)"), encoding="utf-8")
        before, m = (start, f"lib.{m}") if start else (self.BUILT, m)
        r = "lib.r" if start else "r"
        path = tmp_path / "main.mtp"
        src = f"{before}(scene s ({m} a (u 5) (y 1)) ({m} b LIKE)) (real v {x})"
        for like, held in (("(like a)", 5), ("(like a) (u 3)", 3)):
            assert live(src.replace("LIKE", like), path)["v"] == held
        if not start:
            assert live(src.replace("LIKE", f"(like {r})"), path)["v"] == 7

    @pytest.mark.parametrize(
        "shapes",
        [
            "(circle a) (m b (like a))",
            "(m a) (circle b (like a))",
            "(m a) (v-1 b (like a))",
            "(v-0 a) (v-1 b (like a))",
            "(m b (like zz))",
        ],
    )
    def test_what_a_template_whose_name_a_string_builds_may_not_copy(self, shapes):
        compile_error(self.BUILT + f"(scene s {shapes})")

    def test_like_of_a_shape_of_another_kind_is_an_error(self):
        compile_error("(scene s (circle a (r 1)) (rect b (like a)))")

    @pytest.mark.parametrize(
        "items",
        [
            "(shift [1 2])",
            "(rotate 0.5) (scale-x 2)",
            "(fixed-size true)",
            "(defaults (fill #'red') (stroke none))",
            "(clip (rect_ (width 1) (height 1)))",
        ],
    )
    @pytest.mark.parametrize("head", ["group", "row", "column"])
    def test_like_of_a_group_copies_its_arguments_and_not_its_members(self, head, items):
        a = f"({head} a {items} (circle in-a (r 1)))"
        same_meaning(
            f"(scene s {a} ({head} b (like a) (circle in-b (r 2))))",
            f"(scene s {a} ({head} b {items} (circle in-b (r 2))))",
        )

    def test_an_argument_of_the_copy_of_a_group_replaces_the_copied_one(self):
        a = "(group a (shift [1 2]) (rotate 0.5) (circle_ (r 1)))"
        same_meaning(
            f"(scene s {a} (group b (like a) (rotate 1) (circle_ (r 2))))",
            f"(scene s {a} (group b (rotate 1) (shift [1 2]) (circle_ (r 2))))",
        )

    def test_like_of_a_row_copies_its_gap_and_its_align(self):
        a = "(row a (gap 2) (align 'top') (circle_ (r 1)))"
        same_meaning(
            f"(scene s {a} (row b (like a) (circle_ (r 2))))",
            f"(scene s {a} (row b (gap 2) (align 'top') (circle_ (r 2))))",
        )

    def test_the_members_in_a_let_or_a_foreach_of_a_group_are_not_copied(self):
        a = "(group a (rotate 1) (let ((k 1)) (circle_ (r k))) (foreach i 2 (circle_ (r (+ i 1)))))"
        same_meaning(
            f"(scene s {a} (group b (like a) (circle_ (r 2))))",
            f"(scene s {a} (group b (rotate 1) (circle_ (r 2))))",
        )

    def test_a_copied_argument_that_is_bound_stays_bound(self):
        a = "(group a (rotate (* 2 k)) (circle_ (r 1)))"
        same_meaning(
            f"(real k 1) (scene s {a} (group b (like a) (circle_ (r 2))))",
            f"(real k 1) (scene s {a} (group b (rotate (* 2 k)) (circle_ (r 2))))",
        )

    @pytest.mark.parametrize(
        ("one", "other"), [("group", "row"), ("row", "column"), ("column", "group")]
    )
    def test_like_of_a_collection_of_another_kind_is_an_error(self, one, other):
        compile_error(f"(scene s ({one} a (circle_ (r 1))) ({other} b (like a) (circle_ (r 1))))")

    def test_like_on_a_font(self):
        same_meaning(
            "(font a (size 12) (weight 700)) (font b (like a) (size 14))",
            "(font a (size 12) (weight 700)) (font b (size 14) (weight 700))",
        )

    def test_like_on_a_term(self):
        same_meaning(
            "(formula f $'\\term{a}{x}\\term{b}{y}' (term a (fill #'red')) (term b (like a)))",
            "(formula f $'\\term{a}{x}\\term{b}{y}' (term a (fill #'red')) (term b (fill #'red')))",
        )

    def test_like_on_a_move(self):
        same_meaning(
            "(real k 0) (movement t k (to 1) (duration 2)) (button b (move k (like t) (to 3)))",
            "(real k 0) (movement t k (to 1) (duration 2)) (button b (move k (to 3) (duration 2)))",
        )

    def test_like_on_an_instance_copies_its_defaults(self):
        motif = "(motif m () (circle_ (r 1)))\n"
        same_meaning(
            motif + "(scene s (m a (defaults (pointer-events false))) (m b (like a)))",
            motif
            + "(scene s (m a (defaults (pointer-events false))) "
            + "(m b (defaults (pointer-events false))))",
        )

    def test_like_declares_the_name_of_a_clip_again(self):
        compile_error(CLIP.format(clip="rect w", more="(m b (like a))"))
        compile_error(CLIP.format(clip="rect @'w-{1}'", more="(m b (like a))"))

    def test_like_copies_a_clip_with_no_name(self):
        accepted(CLIP.format(clip="rect_", more="(m b (like a))"))
        accepted(CLIP.format(clip="rect_", more="(foreach k 2 (m @'b-{k}' (like a)))"))

    def test_like_does_not_copy_a_clip_that_the_form_has(self):
        accepted(CLIP.format(clip="rect w", more="(m b (like a) (clip (rect_ (width 2))))"))

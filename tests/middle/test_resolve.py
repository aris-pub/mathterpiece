"""Tests of name resolution in the new compiler (mathterpiece/middle/resolve.py), by the rules of
docs/spec/scope.md."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import Def, Ref, resolve
from mathterpiece.middle.rewrite import rewrite
from mathterpiece.parse import parse


def resolved(src: str):
    return resolve(rewrite(parse(src)))


def error(src: str) -> None:
    with pytest.raises(CompileError):
        resolved(src)


def refs(node, out=None):
    """Each Ref and Def in a node, in order."""
    out = [] if out is None else out
    if isinstance(node, (Ref, Def)):
        out.append(node)
    for child in getattr(node, "items", ()) or ():
        refs(child, out)
    return out


def target(src: str, text: str, k: int = -1):
    """The declaration that the k-th use of a name refers to."""
    r = resolved(src)
    uses = [x for f in r.forms for x in refs(f) if isinstance(x, Ref) and x.text == text]
    return r.decls[uses[k].decl]


class TestDeclarationsAndBindings:
    def test_a_use_refers_to_its_declaration(self):
        r = resolved("(real a 1) (real b (* 2 a))")
        a_def = r.forms[0].items[1]
        assert isinstance(a_def, Def)
        assert [x for x in refs(r.forms[1]) if isinstance(x, Ref) and x.text == "a"][
            0
        ].decl == a_def.decl

    def test_a_built_in_function(self):
        assert target("(real b (sqrt 2))", "sqrt").kind == "builtin"

    def test_the_language_binds_no_self_and_no_pointer(self):
        error("(motif m () (circle c (r 1)) (text_ self.name))")
        error(
            "(scene s (circle c (r 1))) (real k 1) (canvas v s (on-drag c (move k (to pointer.x))))"
        )


class TestScopes:
    def test_a_let_binds_its_names_for_the_names_after_it_and_its_items(self):
        assert target("(real v (let ((a 1) (b (* 2 a))) (+ a b)))", "a").kind == "binding"
        error("(real v (let ((b (* 2 a)) (a 1)) b))")

    def test_a_foreach_binds_its_name_in_its_items(self):
        assert target("(scene s (foreach k 3 (circle_ (r k))))", "k").kind == "binding"
        error("(scene s (foreach k 3 (circle_ (r 1))) (circle c (r k)))")

    def test_a_declaration_in_a_body_foreach_belongs_to_the_body(self):
        assert target("(scene s (foreach k 1 (circle c (r k)))) (real v c.r)", "c").kind == "circle"

    def test_the_shapes_of_the_scene_are_names_of_the_file(self):
        assert target("(scene s (group g (circle c (r 1)))) (real v c.r)", "c").kind == "circle"

    def test_a_parameter_is_used_only_in_its_body(self):
        assert target("(func f ((real x)) (* 2 x))", "x").kind == "binding"
        error("(func f ((real x)) x) (real v x)")

    def test_a_default_never_reads_another_parameter(self):
        error("(func f ((real x) (real y x)) y)")

    def test_the_as_of_a_listener_is_bound_in_its_movement_only(self):
        scene = "(scene s (circle c (r 1))) (real k 1) "
        assert (
            target(scene + "(canvas v s (on-drag c (as p) (move k (to p.x))))", "p").kind
            == "binding"
        )
        error(scene + "(canvas v s (on-drag c (as p) (move k (to 1)) (< p.x 1)))")

    def test_the_as_of_a_motif_is_bound_in_its_body(self):
        assert (
            target("(motif m () (as self) (circle c (r 1)) (text_ self.name))", "self").kind
            == "binding"
        )

    def test_a_formula_declares_its_terms_by_its_string(self):
        src = "(formula f $'\\term{a}{x}' (term a (fill #'ff0000')))"
        assert target(src, "a").kind == "term"
        error("(formula f $'x' (term a (fill #'ff0000')))")

    def test_a_record_attribute_is_used_inside_the_record_only(self):
        assert target("(record r (real a 1) (real b (* 2 a)))", "a").kind == "variable"
        error("(record r (real a 1)) (real v a)")

    def test_a_later_binding_of_collect_reads_an_earlier_name(self):
        assert target("(real v (sum (collect ((xs {{1}}) (x xs)) x)))", "xs").kind == "binding"


class TestDeclareBeforeUse:
    def test_a_name_used_before_its_declaration_is_an_error(self):
        error("(real b (* 2 a)) (real a 1)")

    def test_two_functions_may_not_call_each_other(self):
        error("(func f ((real x)) (g x)) (func g ((real x)) (f x))")

    def test_a_function_may_call_itself(self):
        assert target("(func f ((int n)) (if (= n 0) 1 (* n (f (- n 1)))))", "f").kind == "func"

    def test_a_variable_may_not_read_itself(self):
        error("(real a (* 2 a))")

    def test_a_shape_may_read_its_own_attributes(self):
        assert target("(scene s (circle c (r 1) (stroke-width (/ c.r 10))))", "c").kind == "circle"

    def test_a_name_from_an_import_comes_after_the_import(self):
        error("(real v (cubic-out 0.5)) (import eases cubic-out)")
        assert (
            target("(import eases cubic-out) (real v (cubic-out 0.5))", "cubic-out").kind == "func"
        )


class TestNameLookup:
    def test_an_inner_name_hides_an_outer_one(self):
        assert target("(real x 1) (func f ((real x)) (* 10 x))", "x").kind == "binding"

    def test_a_declaration_hides_a_built_in_function(self):
        assert target("(func max ((real a) (real b)) a) (real v (max 1 2))", "max").kind == "func"

    def test_a_random_function_comes_from_the_standard_library(self):
        with pytest.raises(CompileError, match=r"\(import rand rand-int\)"):
            resolved("(int v (rand-int 1 6))")

    def test_an_unknown_name(self):
        error("(real v (* 2 nothing))")

    def test_the_label_after_a_dot_is_not_looked_up(self):
        assert [
            x.text for x in refs(resolved("(scene s (circle c (r 1))) (real v c.r)").forms[1])
        ] == ["v", "c"]


class TestOneDeclarationPerScope:
    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (real a 2)",
            "(type unit2 real (>= 0)) (real unit2 1)",
            "(func f ((real x) (real x)) x)",
            "(real v (let ((a 1) (a 2)) a))",
            "(scene s (group g (circle c (r 1))) (group h (circle c (r 2))))",
        ],
    )
    def test_a_second_declaration_is_an_error(self, src):
        error(src)

    def test_a_motif_may_not_take_a_top_level_name(self):
        error("(real c 1) (motif m () (circle c (r 1)))")

    def test_two_motifs_may_each_have_a_member_c(self):
        resolved(
            "(motif m () (circle c (r 1))) (motif n () (circle c (r 2))) (scene s (circle c (r 3)))"
        )


class TestDeclarationNames:
    @pytest.mark.parametrize(
        "name", ["if", "circle", "real", "scene", "+", "concat", "fmt", "nonneg"]
    )
    def test_a_keyword_a_type_an_operator_concat_and_fmt_name_nothing(self, name):
        error(f"(real {name} 1)")

    def test_the_name_of_a_built_in_function_may_be_taken(self):
        resolved("(real pi 3) (real v (* 2 pi))")


def test_names_built_from_strings_are_left_for_the_prove_step():
    r = resolved("(scene s (foreach k 2 (circle @'c-{k}' (r 1)))) (real v c-1.r)")
    assert not any(isinstance(x, Ref) and x.text == "c-1" for x in refs(r.forms[1]))


class TestImports:
    def files(self, tmp_path, files: dict[str, str], main: str):
        for name, text in files.items():
            (tmp_path / name).write_text(text)
        path = tmp_path / "main.mtp"
        path.write_text(main)
        return resolve(rewrite(parse(main)), path=path)

    def test_an_imported_name_refers_to_the_declaration_in_its_file(self, tmp_path):
        r = self.files(tmp_path, {"lib.mtp": "(real k const@3)"}, "(import lib k) (real v (* 2 k))")
        assert r.decls[[x for x in refs(r.forms[1]) if x.text == "k"][0].decl].kind == "variable"

    def test_a_file_imported_whole_is_read_through_its_name(self, tmp_path):
        r = self.files(tmp_path, {"lib.mtp": "(real k const@3)"}, "(import lib) (real v lib.k)")
        k = [x for x in refs(r.forms[1]) if isinstance(x, Ref)][0]
        assert (k.text, r.decls[k.decl].kind) == ("k", "variable")

    def test_a_name_that_the_file_does_not_have(self, tmp_path):
        with pytest.raises(CompileError, match="has no name"):
            self.files(tmp_path, {"lib.mtp": "(real k const@3)"}, "(import lib j)")
        with pytest.raises(CompileError, match="has no name"):
            self.files(tmp_path, {"lib.mtp": "(real k const@3)"}, "(import lib) (real v lib.j)")

    def test_a_file_that_no_folder_holds(self, tmp_path):
        with pytest.raises(CompileError, match="no nothing.mtp"):
            self.files(tmp_path, {}, "(import nothing)")

    def test_the_name_must_match_its_case(self, tmp_path):
        with pytest.raises(CompileError):
            self.files(tmp_path, {"lib.mtp": "(real k const@3)"}, "(import Lib)")

    def test_a_file_next_to_the_source_comes_before_the_library(self, tmp_path):
        r = self.files(tmp_path, {"math.mtp": "(real mine const@1)"}, "(import math mine)")
        assert r.forms[0].items[2].text == "mine"

    def test_the_standard_library(self, tmp_path):
        r = self.files(tmp_path, {}, "(import math clamped) (real v (clamped 2 0 1))")
        assert r.decls[[x for x in refs(r.forms[1]) if x.text == "clamped"][0].decl].kind == "func"

    def test_the_file_rand_has_no_mtp_file(self, tmp_path):
        r = self.files(tmp_path, {}, "(import rand rand-int) (int v (rand-int 1 6))")
        assert r.decls[[x for x in refs(r.forms[1]) if x.text == "rand-int"][0].decl].kind == "func"

    def test_a_file_imported_twice_is_read_once(self, tmp_path):
        files = {"a.mtp": "(import c k)", "b.mtp": "(import c k)", "c.mtp": "(real k const@1)"}
        r = self.files(tmp_path, files, "(import a k) (import b)")
        assert r.forms[0].items[2].decl == [d for d in r.decls.values() if d.text == "k"][0].key

    def test_a_file_that_imports_itself(self, tmp_path):
        with pytest.raises(CompileError, match="imports itself"):
            self.files(tmp_path, {"a.mtp": "(import b)", "b.mtp": "(import a)"}, "(import a)")

    def test_an_imported_file_uses_only_its_own_names(self, tmp_path):
        with pytest.raises(CompileError):
            self.files(tmp_path, {"lib.mtp": "(real v const@(* 2 k))"}, "(real k 1) (import lib)")

    def test_a_file_imported_whole_is_not_a_name_of_the_importing_file(self, tmp_path):
        files = {"house.mtp": "(import colors)", "colors.mtp": "(real k const@1)"}
        with pytest.raises(CompileError, match="has no name"):
            self.files(tmp_path, files, "(import house colors)")

    # The prove step refuses a free variable (tests/conformance/imports/test_import_file_holds.py).
    @pytest.mark.parametrize("held", ["(scene s (circle c (r 1)))", "(slider s k)"])
    def test_what_a_file_to_import_may_not_hold(self, tmp_path, held):
        with pytest.raises(CompileError, match="may not hold"):
            self.files(tmp_path, {"lib.mtp": held}, "(import lib)")

    def test_an_import_makes_its_names_usable_from_its_place_on(self, tmp_path):
        with pytest.raises(CompileError):
            self.files(tmp_path, {"lib.mtp": "(real k const@3)"}, "(real v lib.k) (import lib)")


def _labels(form):
    return [x.items[0].parts[0] for x in form.items[2:] if hasattr(x, "items") and x.items]


class TestLike:
    def test_a_shape_copies_the_items_that_it_does_not_have(self):
        r = resolved(
            "(scene s (circle a (r 1) (fill #'ff0000') (stroke #'000000'))"
            " (circle b (like a) (r 2)))"
        )
        b = r.forms[0].items[3]
        assert sorted(_labels(b)) == ["fill", "r", "stroke"]
        assert [x for x in b.items[2:] if x.items[0].parts[0] == "r"][0].items[1].value == 2

    def test_copied_names_refer_to_what_they_referred_to_in_the_declaration(self):
        r = resolved(
            "(real k 1) (scene s (circle a (r k)))"
            " (func f ((real k)) (* 2 k))"
            " (motif m ((real k 1)) (circle c (like a)))"
        )
        k_decl = r.forms[0].items[1].decl
        copied_r = [x for x in r.forms[3].items[3].items if hasattr(x, "items")][-1]
        assert copied_r.items[1].decl == k_decl

    def test_pos_of_the_copied_shape_and_one_of_x_and_y(self):
        r = resolved("(scene s (circle a (pos [1 2])) (circle b (like a) (x 5)))")
        b = r.forms[0].items[3]
        assert sorted(_labels(b)) == ["x", "y"]

    def test_the_string_of_a_text_is_copied(self):
        r = resolved("(scene s (text t 'hi' (x 1)) (text u (like t) (x 2)))")
        assert r.forms[0].items[3].items[2].value == "hi"

    def test_a_record_gives_the_attributes_that_the_shape_takes(self):
        r = resolved(
            "(record style (color fill #'ff0000') (real stroke-width 1) (real size 3))"
            " (scene s (circle c (like style) (r 1)))"
        )
        c = r.forms[1].items[2]
        assert sorted(_labels(c)) == ["fill", "r", "stroke-width"]

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (rect a (width 1)) (circle b (like a)))",
            "(scene s (group g (circle a (r 1))) (group h (like g)))",
            "(scene s (circle b (like a)))",
            "(real k 1) (scene s (circle b (like k)))",
        ],
    )
    def test_a_like_of_another_kind_is_an_error(self, src):
        error(src)

    def test_an_instance_copies_an_instance_of_the_same_motif(self):
        r = resolved(
            "(motif dot ((real size 1)) (circle c (r size)))"
            " (scene s (dot d1 (size 2) (x 1)) (dot d2 (like d1) (x 3)))"
        )
        assert sorted(_labels(r.forms[1].items[3])) == ["size", "x"]

    def test_an_instance_is_not_a_motif(self):
        error("(motif dot () (circle c (r 1))) (scene s (dot d1) (d1 d2))")


class TestDefaultSeed:
    def seed_of(self, src: str) -> str:
        r = resolved(src)
        calls = [x for f in r.forms for x in _forms(f) if _label(x) == "seed"]
        return calls[-1].items[1].text

    def test_the_only_seed_of_the_file(self):
        assert (
            self.seed_of("(import rand rand-int) (rand-seed dots 7) (int v (rand-int 1 6))")
            == "dots"
        )

    def test_the_seed_of_rand_when_the_file_has_none(self):
        assert self.seed_of("(import rand rand-int) (int v (rand-int 1 6))") == "seed"

    def test_two_seeds_leave_no_default(self):
        error("(import rand) (rand-seed dots 7) (int v (rand.rand-int 1 6))")

    def test_a_seed_declared_after_the_call(self):
        error("(import rand rand-int) (int v (rand-int 1 6)) (rand-seed dots 7)")

    def test_a_call_with_its_own_seed_is_left_as_it_is(self):
        assert (
            self.seed_of(
                "(import rand rand-int) (rand-seed a 1) (rand-seed b 2)"
                " (int v (rand-int 1 6 (seed b)))"
            )
            == "b"
        )


def _forms(node):
    if hasattr(node, "items"):
        yield node
        for x in node.items:
            yield from _forms(x)


def _label(node):
    first = node.items[0] if node.items else None
    return first.parts[0] if hasattr(first, "parts") else None


def test_an_on_pointermove_with_no_source_binds_its_as_in_its_movement():
    r = resolved("(real q 0) (scene s) (canvas v s (on-pointermove (as p) (move q (to p.x))))")
    assert (
        target(
            "(real q 0) (scene s) (canvas v s (on-pointermove (as p) (move q (to p.x))))", "p"
        ).kind
        == "binding"
    )
    assert r

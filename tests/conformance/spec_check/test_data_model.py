"""Tests of docs/spec/data-model.md, written from the spec alone."""

import pytest

from ..live import live
from ..support import in_folder, mtpc

rule = pytest.mark.rule


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


RECORDS = "(record f (real a 1)) (record g (real a 2)) "
K = "(real k 1) "


@rule("identity", "equality-by-content")
class TestIdentity:
    @pytest.mark.parametrize(
        "decls, x, y",
        [
            (RECORDS, "f", "g"),
            ("(record f (real a 1)) (record g (string a 'x'))", "f", "g"),
            ("", "(rec (real a const@1))", "(rec (real a const@1))"),
            (K, "(rec (real a k))", "(rec (real a k))"),
            (K + "(movement m k (to 1)) (movement n k (to 1))", "m", "n"),
            (K, "(move k (to 1))", "(move k (to 1))"),
            (K + "(animation go () (jump k 1))", "(go)", "(go)"),
        ],
    )
    @fault(10, "= is true for two records and for two movements, whatever they hold")
    def test_two_objects_are_never_equal(self, decls, x, y):
        assert live(f"{decls} (bool same (= {x} {y}))")["same"] is False

    @fault(10, "= on two items of a list[record] stops the compiler with a KeyError")
    def test_two_items_of_a_list_of_records(self):
        assert live(RECORDS + "(list[record] l {f g}) (bool same (= l[0] l[1]))")["same"] is False

    @pytest.mark.parametrize(
        "decls, x",
        [
            (RECORDS, "f"),
            (K + "(movement m k (to 1))", "m"),
            ("(motif m () (circle c)) (scene s (m a))", "a.c"),
        ],
    )
    def test_an_object_equals_itself(self, decls, x):
        assert live(f"{decls} (bool same (= {x} {x}))")["same"] is True

    @pytest.mark.parametrize(
        "decls, x, y",
        [
            ("(motif m () (circle c)) (scene s (m a) (m b))", "a.c", "b.c"),
            ("(formula f $'\\term{a}{x}\\term{b}{x}')", "f.a", "f.b"),
            ("(func f ((real x)) x) (func g ((real x)) x)", "f", "g"),
        ],
    )
    def test_two_shapes_terms_or_functions(self, decls, x, y):
        assert live(f"{decls} (bool same (= {x} {y}))")["same"] is False

    @fault(40, "= is false for two fonts with the same family, style, weight and size")
    def test_two_fonts_with_the_same_parts(self):
        assert live("(font f (size 20)) (font g (size 20)) (bool same (= f g))")["same"] is True


@rule("objects")
class TestNames:
    @pytest.mark.parametrize(
        "src, held",
        [
            ("(func f ((shape q)) (or? q.name 'none')) (scene s (circle c)) (string n (f c))", "c"),
            (
                "(func f ((shape q)) (or? q.name 'none')) (scene s (group g (circle_)))"
                " (string n (f g[0]))",
                "none",
            ),
            ("(motif m () (circle c)) (scene s (m a)) (string n a.c.name)", "c"),
            (
                "(motif m () (circle c)) (scene s (foreach i 2 (m @'a-{i}'))) (string n a-1.name)",
                "a-1",
            ),
        ],
    )
    def test_the_string_of_its_name(self, src, held):
        assert live(src)["n"] == held

    @pytest.mark.parametrize(
        "src, held",
        [
            ("(formula f $'\\term{a}{x}') (string|none n f.a.name)", "a"),
            ("(record r (record q (real y 2))) (string|none n r.q.name)", "q"),
        ],
    )
    def test_the_name_of_a_term_and_of_a_record_in_a_record(self, src, held):
        assert live(src)["n"] == held

    def test_the_name_of_an_imported_record(self, tmp_path):
        main = "(import lib theme) (string n theme.name)"
        in_folder(tmp_path, {"lib.mtp": "(record theme (real a 1))"}, main)
        assert live(main, tmp_path / "main.mtp")["n"] == "theme"


@rule("records")
class TestRecords:
    def test_an_attribute_of_a_rec_updates(self):
        page = live(
            K + "(interface height (real h)) (var t height (rec (real h (* 2 k)))) (real q t.h)"
            " (button b (jump k 4))"
        )
        page.press("b")
        assert page["q"] == 8


@rule("what-a-world-model-holds", "compiled-model")
class TestTheWorldModel:
    def test_the_copies_and_the_imported_declarations_that_the_source_uses(self, tmp_path):
        lib = "(record used (real a 1)) (record unused (real a 2)) (motif m () (circle c))"
        main = "(import lib) (real k (* 2 lib.used.a)) (scene s (foreach i 2 (lib.m @'c-{i}')))"
        in_folder(tmp_path, {"lib.mtp": lib}, main)
        held = [o["full-name"] for o in mtpc(main, tmp_path / "main.mtp")["objects"]]
        assert sorted(held) == ["c-0", "c-0.c", "c-1", "c-1.c", "k", "lib.used", "s"]

    def test_the_name_of_a_record_as_a_function_reads_it(self, tmp_path):
        lib = "(record theme (real a 1)) (func own ((record r)) (or? r.name '?'))"
        main = "(import lib) (string n (lib.own lib.theme)) (string m lib.theme.name)"
        in_folder(tmp_path, {"lib.mtp": lib}, main)
        assert live(main, tmp_path / "main.mtp").values("n", "m") == ["theme", "theme"]

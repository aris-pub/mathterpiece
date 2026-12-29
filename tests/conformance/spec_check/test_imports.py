"""Tests of docs/spec/imports.md, written from the spec alone."""

import pytest

from ..live import live
from ..support import compile_error, in_folder

rule = pytest.mark.rule


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


def page_of(folder, files: dict[str, str], main: str):
    in_folder(folder, files, main)
    return live(main, folder / "main.mtp")


def refused(folder, files: dict[str, str], main: str) -> None:
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    compile_error(main, folder / "main.mtp")


@rule("import-file-holds")
class TestWhatAFileToImportHolds:
    @pytest.mark.parametrize(
        "free",
        [
            "(list[int] l {1 2})",
            "(list[int] l (range 0 3))",
            "(list[int] l free@{1 2})",
            "(list[int] l)",
            "(real a)",
            "(angle a)",
        ],
    )
    def test_a_free_variable_is_refused(self, tmp_path, free):
        refused(tmp_path, {"lib.mtp": free}, "(import lib)")

    @pytest.mark.parametrize(
        "free", ["(real a 1)", "(point p [1 2])", "(color c #'red')", "(real a free@1)"]
    )
    def test_a_free_variable_of_another_type_is_refused(self, tmp_path, free):
        refused(tmp_path, {"lib.mtp": free}, "(import lib)")

    def test_a_variable_that_reads_a_constant_is_const(self, tmp_path):
        page = page_of(tmp_path, {"lib.mtp": "(real a (* 2 pi))"}, "(import lib) (real b lib.a)")
        assert page["b"] == 6.283185307179586


@rule("import-puts-in", "import-files")
class TestNamesOfAnImport:
    LIB = """(real k const@3) (func f ((real x)) (* k x)) 
        (motif dot ((nonneg r 1)) (circle c (r r)))
        (record th (real w 2)) (type side string (one-of 'a' 'b')) (interface round (real r))
        (animation go ((real v)) (jump th.w v))"""

    def test_each_kind_of_declaration(self, tmp_path):
        main = """(import lib) (real b (lib.f 2)) (scene s (lib.dot d (r 4))) (lib.side q 'b')
            (func g ((lib.round o)) o.r) (real h (g d)) (button z (lib.go 9))"""
        page = page_of(tmp_path, {"lib.mtp": self.LIB}, main)
        page.press("z")
        assert page.values("b", "d.c.r", "q", "h", "lib.th.w") == [6, 4, "b", 4, 9]

    def test_a_name_of_the_source_never_changes_the_file(self, tmp_path):
        files = {"lib.mtp": "(func f () (max 1 2))"}
        main = "(func max ((real a) (real b)) 7) (import lib) (real c (lib.f)) (real d (max 1 2))"
        assert page_of(tmp_path, files, main).values("c", "d") == [2, 7]

    def test_a_name_that_the_file_imports_is_a_name_of_the_file(self, tmp_path):
        files = {"a.mtp": "(import b x)", "b.mtp": "(real x const@1)"}
        assert page_of(tmp_path, files, "(import a) (real q a.x)")["q"] == 1
        files["a.mtp"] = "(import b)"
        refused(tmp_path, files, "(import a) (real q a.b.x)")


@rule("import-same-file")
class TestOneFileOnce:
    def test_two_files_share_the_record_of_a_third(self, tmp_path):
        files = {
            "a.mtp": "(import c r) (real y (* 2 r.v))",
            "b.mtp": "(import c r) (real y (* 3 r.v))",
            "c.mtp": "(record r (real v 1))",
        }
        main = """(import a) (import b) (import c) (real p a.y) (real q b.y)
            (button z (jump c.r.v 5))"""
        page = page_of(tmp_path, files, main)
        page.press("z")
        assert page.values("p", "q") == [10, 15]


@rule("import-file-holds", "contexts")
class TestVariablesThatAFileMayHold:
    @pytest.mark.parametrize(
        "file, name, held",
        [
            ("(record r (real a 1)) (func f () (* 2 r.a)) (real b (f))", "b", 2),
            ("(type side string (one-of 'a')) (side b const@'a')", "b", "a"),
            ("(foreach w {'a' 'b'} (real @'{w}' const@5)) (real c (* 2 a))", "c", 10),
        ],
    )
    def test_a_bound_or_a_const_variable(self, tmp_path, file, name, held):
        main = f"(import lib) (bool same (= lib.{name} {held!r}))"
        assert page_of(tmp_path, {"lib.mtp": file}, main)["same"] is True

    @pytest.mark.parametrize(
        "file",
        [
            "(foreach i 2 (real @'a-{i}' i))",
            "(let ((q 2)) (real a q))",
            "(func f () 2) (real a (f))",
            "(record r (real a 1)) (var v record r)",
            "(motif dot () (circle c)) (dot d)",
            "(func f () 1) (f)",
            "(type t real) (t a 1)",
        ],
    )
    def test_any_other_form(self, tmp_path, file):
        refused(tmp_path, {"lib.mtp": file}, "(import lib)")

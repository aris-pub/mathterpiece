"""Conformance tests of the names that an imported file builds in a let or a foreach
(docs/spec/imports.md): the page holds their values, and the compiler checks them as any other."""

import json

import pytest

from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write

from ..live import live
from ..support import because

rule = pytest.mark.rule
COPIES = "(foreach i 3 (let ((k (* 2 i))) (real @'v{i}' const@k)))"


def page(folder, lib: str, main: str):
    (folder / "lib.mtp").write_text(lib, encoding="utf-8")
    return live(main, folder / "main.mtp")


def refused(folder, lib: str, main: str) -> None:
    with pytest.raises(Exception) as found:
        page(folder, lib, main)
    because(found.value)


@rule("import-puts-in")
class TestNamesThatAForeachBuilds:
    @pytest.mark.parametrize(
        ("lib", "main", "held"),
        [
            (COPIES, "(import lib) (real w (+ lib.v2 1))", 5),
            (COPIES, "(import lib v2) (real w (+ v2 1))", 5),
            (COPIES + " (func f ((real x)) (+ x v1))", "(import lib) (real w (lib.f 1))", 3),
            ("(let ((k 2)) (real v const@k))", "(import lib) (real w lib.v)", 2),
            ("(let ((k 2)) (real v const@k))", "(import lib v) (real w v)", 2),
            ("(foreach i 3 (record @'v{i}' (real a i)))", "(import lib) (real w lib.v2.a)", 2),
        ],
    )
    def test_their_values_on_the_page(self, tmp_path, lib, main, held):
        assert page(tmp_path, lib, main)["w"] == held

    def test_a_name_of_the_wrong_type(self, tmp_path):
        with pytest.raises(Exception, match="of type real, where color is expected"):
            page(tmp_path, COPIES, "(import lib) (color w lib.v2)")


@rule("import-declares-names")
class TestNamesThatTheFileDoesNotBuild:
    @pytest.mark.parametrize(
        "main", ["(import lib) (real w lib.v3)", "(import lib v3) (real w 1)", "(import lib k)"]
    )
    def test_a_missing_name(self, tmp_path, main):
        refused(tmp_path, COPIES, main)


@rule("mtpc-imported-declarations")
class TestOnlyWhatIsUsedIsWritten:
    @pytest.mark.parametrize(
        ("main", "names"),
        [
            ("(import lib) (real w lib.v2)", ["lib.v2", "w"]),
            ("(import lib v0) (real w v0)", ["lib.v0", "w"]),
            ("(import lib) (real w 1)", ["w"]),
            ("(import lib) (real w (lib.f 1))", ["lib.v1", "w"]),
        ],
    )
    def test_the_objects_of_the_mtpc(self, tmp_path, main, names):
        lib = COPIES + " (func f ((real x)) (+ x v1))"
        (tmp_path / "lib.mtp").write_text(lib, encoding="utf-8")
        doc = json.loads(write(compile_source(main, path=tmp_path / "main.mtp")))
        assert sorted(o["full-name"] for o in doc["objects"]) == names

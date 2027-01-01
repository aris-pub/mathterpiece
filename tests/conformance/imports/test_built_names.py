"""Conformance tests of the names that an imported file builds in a let or a foreach
(docs/spec/imports.md): the page holds their values, and the compiler checks them as any other."""

import json

import pytest

from mathterpiece.errors import CompileError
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


MAPS = "(foreach i 2 (colormap @'v-{i}' {(if (= i 0) #'red' #'lime') #'blue'}))"
MOTIF = "(let ((k 2)) (motif (name 'm') ((real u (>= 0))) (circle c (r (+ u k)))))"
VARIANTS = "(foreach i 2 (variant @'m-{i}' ((real u (>= 0))) (circle_ (r (+ u i 1)))))"


@rule("import-puts-in", "names-from-values")
class TestFunctionsAndMotifsWithABuiltName:
    @pytest.mark.parametrize("start, f", [("(import lib)", "lib.v-1"), ("(import lib v-1)", "v-1")])
    def test_a_colormap(self, tmp_path, start, f):
        read = f"(real t 0) (color a ({f} 0)) (color b ({f} t)) (list[color] c (map {{t 1}} {f}))"
        held = page(tmp_path, MAPS, f"{start} {read}")
        assert held["a"] == held["b"] == held["c"][0] == "#00ff00ff"
        assert held["c"][1] == "#0000ffff"

    @pytest.mark.parametrize("start, f", [("(import lib)", "lib.f"), ("(import lib f)", "f")])
    @pytest.mark.parametrize("k", ["2", "(let ((j 1)) (+ j 1))"])
    def test_a_function(self, tmp_path, start, f, k):
        lib = f"(let ((k {k})) (func (name 'f') ((real x)) (* k x)))"
        held = page(tmp_path, lib, f"{start} (real t 5) (real a ({f} 3)) (real b ({f} t))")
        assert (held["a"], held["b"]) == (6, 10)

    @pytest.mark.parametrize("start, m", [("(import lib)", "lib.m"), ("(import lib m)", "m")])
    @pytest.mark.parametrize(
        "lib", [MOTIF, MOTIF.replace("(let ((k 2)) ", "").replace("k)))))", "2))))")]
    )
    def test_a_motif(self, tmp_path, start, m, lib):
        shapes = (
            f"({m} a) ({m} b (u 1)) ({m}_ (u 2)) (foreach i 2 ({m} @'d-{{i}}' (u i)))"
            f" (group g ({m} e (u 3))) ({m}|none h (u (if (> t 1) 1 none)))"
            f" (let ((q 4)) ({m} o (u q)))"
        )
        main = (
            f"{start} (real t 0) (scene s {shapes}) (list[real] rs {{a.c.r b.c.r d-1.c.r o.c.r}})"
        )
        held = page(
            tmp_path, lib, main + " (real y g.e.c.r) (bool z (none? s.h)) (button x (jump t 2))"
        )
        assert (held["rs"], held["y"], held["z"]) == ([2, 3, 3, 6], 5, True)
        held.press("x")
        assert held["z"] is False

    def test_a_motif_in_a_motif(self, tmp_path):
        main = "(import lib) (motif big () (lib.m a (u 1))) (scene s (big b)) (real v b.a.c.r)"
        assert page(tmp_path, MOTIF, main)["v"] == 3

    @pytest.mark.parametrize("start, m", [("(import lib)", "lib.m"), ("(import lib m-0 m-1)", "m")])
    def test_a_variant(self, tmp_path, start, m):
        shapes = f"({m}-1 a) ({m}-0 b (u 5)) (foreach i 2 ({m}-1 @'d-{{i}}' (u i))) ({m}-0_ (x 1))"
        main = f"{start} (scene s {shapes}) (list[real] rs {{a.r b.r d-1.r s.members[4].r}})"
        assert page(tmp_path, VARIANTS, main)["rs"] == [2, 6, 3, 1]

    @pytest.mark.parametrize("item", ["(lib.m a (u -1))", "(lib.m a (w 1))", "(lib.z a)"])
    def test_an_argument_that_is_wrong(self, tmp_path, item):
        with pytest.raises(CompileError):
            page(tmp_path, MOTIF, f"(import lib) (scene s {item})")

    @pytest.mark.parametrize("own", ["", "(real v2 7)", "(foreach i 3 (real @'v{i}' (+ 7 i)))"])
    def test_a_variable_in_the_body_of_a_motif_of_the_file(self, tmp_path, own):
        lib = COPIES + " (motif dot () (circle c (r v2))) (variant big () (circle_ (r v1)))"
        lib = lib.replace("(variant big", "(foreach j 1 (variant @'big-{j}'").replace(
            "v1)))", "v1))))"
        )
        main = f"(import lib) {own} (scene s (lib.dot d) (lib.big-0 e))"
        held = page(tmp_path, lib, main + " (real a d.c.r) (real b e.r)")
        assert held.values("a", "b") == [4, 2]

    def test_the_names_of_two_files(self, tmp_path):
        lib = MAPS + " (motif dot () (circle c (fill (v-1 0)))) (func f ((real x)) (v-1 x))"
        main = (
            "(import lib) (foreach i 2 (colormap @'v-{i}' {#'black'})) (scene s (lib.dot d))"
            " (color a (v-1 0)) (color b (or? d.c.fill #'white')) (color c (lib.f 0))"
            " (color e (lib.v-1 0))"
        )
        held = page(tmp_path, lib, main)
        lime = "#00ff00ff"
        assert held.values("a", "b", "c", "e") == ["#000000ff", lime, lime, lime]


@rule("names-from-values")
class TestATemplateWithABuiltNameInOneFile:
    @pytest.mark.parametrize(
        "item, read",
        [
            ("(m a (u 1))", "a.c.r"),
            ("(m_ (u 1))", "s.members[0].c.r"),
            ("(foreach i 2 (m @'a-{i}' (u i)))", "a-1.c.r"),
            ("(m|none a (u 1))", "(or? a.c.r 0)"),
            ("(m|none none (u 1))", "(or? s.members[0].c.r 0)"),
            ("(foreach i 2 (m|none none (u i)))", "(or? s.members[1].c.r 0)"),
            ("(group g (m a (u 1)))", "g.a.c.r"),
        ],
    )
    def test_each_place_of_a_shape(self, item, read):
        assert live(f"{MOTIF} (scene s {item}) (real v {read})")["v"] == 3

    @pytest.mark.parametrize("item", ["(zz|none none)", "(int|none none)", "(t|none none 5)"])
    def test_what_takes_a_name(self, item):
        types = MOTIF + " (type (name 't') real) "
        for src in (types + item, types + f"(scene s {item})"):
            with pytest.raises(CompileError):
                compile_source(src)

    def test_a_shape_in_the_let_that_holds_the_motif(self):
        inside = MOTIF.removesuffix(")") + " (scene s (m a (u 1)) (m b (like a))))"
        assert live(inside + " (real v b.c.r)")["v"] == 3


@rule("form-template", "named-arguments-once")
class TestTheArgumentsOfAShapeWithABuiltTemplate:
    @pytest.mark.parametrize("items", ["(m a 3)", "(m a (u 1) (u 2))"])
    def test_arguments_that_are_wrong(self, items):
        with pytest.raises(CompileError) as e:
            compile_source(f"{MOTIF} (scene s {items})")
        because(e.value)


@rule("mtpc-variable-entries", "scopes")
class TestATemplateInALetThatReadsAContainer:
    """The body of the template reads the name of the let where a shape is declared with it."""

    @pytest.mark.parametrize("name", ["m", "(name 'm')"])
    @pytest.mark.parametrize(
        "template, use, read",
        [
            ("(motif N () (circle c (r k)))", "(scene s (m a))", "a.c.r"),
            ("(variant N () (circle_ (r k)))", "(scene s (m a))", "a.r"),
            ("(animation N () (jump w k))", "(button b (m))", "w"),
        ],
    )
    def test_its_value(self, name, template, use, read):
        template = template.replace("N", name)
        src = f"(real t 2 (>= 0)) (real w 6) (let ((k (* 3 t))) {template}) {use} (real v {read})"
        held = live(src)
        if "button" in use:
            held.press("b")
        assert held["v"] == 6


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


@rule("names-from-values", "type-notation")
class TestABuiltNameInThePlaceOfAType:
    INTERFACES = "(foreach i 2 (interface @'t-{i}' (real r))) "

    def test_an_interface_in_its_own_file(self):
        compile_source(self.INTERFACES + "(scene s (circle c)) (t-1 x c) (real y x.r)")

    def test_an_interface_that_the_value_does_not_meet(self):
        with pytest.raises(CompileError) as found:
            compile_source(self.INTERFACES + "(scene s (rect c)) (t-1 x c)")
        because(found.value)

    @pytest.mark.parametrize("use", ["(func f ((v-1 a)) a)", "(list[v-1] a {})"])
    def test_a_variable_is_no_type(self, use):
        with pytest.raises(CompileError) as found:
            compile_source("(foreach i 2 (real @'v-{i}' const@i)) " + use)
        because(found.value)

    def test_an_imported_variable_is_no_type(self, tmp_path):
        lib = "(foreach i 2 (real @'v-{i}' const@i))"
        refused(tmp_path, lib, "(import lib v-1) (func f ((v-1 a)) a)")
        refused(tmp_path, lib, "(import lib) (func f ((lib.v-1 a)) a)")

"""Conformance tests of the rule import-puts-in (docs/spec/imports.md)."""

from mathterpiece.errors import CompileError

from ..live import live
from ._shared import REJECTION, in_folder, pytest, rejected_in, rule


@rule("import-puts-in")
class TestImportPutsIn:
    def test_import(self, tmp_path):
        lib = {"lib.mtp": "(func twice ((real x)) (* 2 x))\n"}
        a = in_folder(tmp_path, lib, "(import lib)\n(real v (lib.twice 2))\n")
        assert a.get("v").value.value == 4

    def test_import_and_the_dot_form(self, tmp_path):
        lib = {"lib.mtp": "(real k const@3)\n"}
        m = in_folder(tmp_path, lib, "(import lib)\n(real v (. lib 'k'))\n")
        assert m.get("v").value.value == 3

    def test_import_of_names(self, tmp_path):
        lib = {"lib.mtp": "(func twice ((real x)) (* 2 x))\n"}
        m = in_folder(tmp_path, lib, "(import lib twice)\n(real v (twice 2))\n")
        assert m.get("v").value.value == 4

    def test_import_of_names_gives_no_qualified_name(self, tmp_path):
        # Rule default-seed: (import rand rand-int) makes only the name rand-int usable.
        lib = {"lib.mtp": "(real k const@3)\n"}
        m = in_folder(tmp_path, lib, "(import lib k)\n(real v k)\n")
        assert m.get("v").value.value == 3
        rejected_in(tmp_path, lib, "(import lib k)\n(real w lib.k)\n")

    def test_import_of_a_whole_file_gives_no_name_on_its_own(self, tmp_path):
        rejected_in(tmp_path, {"lib.mtp": "(real k const@3)\n"}, "(import lib)\n(real v k)\n")

    def test_import_of_a_name_that_the_file_does_not_declare(self, tmp_path):
        lib = {"lib.mtp": "(func twice ((real x)) (* 2 x))\n"}
        with pytest.raises(REJECTION):
            in_folder(tmp_path, lib, "(import lib thrice)\n")

    def test_import_of_a_name_that_the_source_declares(self, tmp_path):
        lib = {"lib.mtp": "(func twice ((real x)) (* 2 x))\n"}
        with pytest.raises(REJECTION):
            in_folder(tmp_path, lib, "(import lib twice)\n(func twice ((real x)) x)\n")

    def test_a_file_imported_twice_is_put_in_once(self, tmp_path):
        files = {
            "lib.mtp": "(color ink const@#'navy')\n",
            "other.mtp": "(import lib)\n(color pen const@lib.ink)\n",
        }
        m = in_folder(tmp_path, files, "(import lib)\n(import other)\n(color v lib.ink)\n")
        assert [o.name for o in m.objects].count("lib.ink") == 1


LOW = {"lib.mtp": "(foreach i 3 (type @'low-{i}' real (>= i)))"}


@rule("import-puts-in")
class TestATypeWhoseNameIsBuiltFromAString:
    """A name built from a string is a name of the file as any other (Rule names-from-values)."""

    @pytest.mark.parametrize(
        "src",
        [
            "(import lib low-2) (low-2 v 3)",
            "(import lib) (lib.low-2 v 3)",
            "(import lib low-2) (low-2|none v 3)",
            "(import lib) (lib.low-2|none v 3)",
            "(import lib low-2) (list[low-2] xs {3}) (real|none v xs[0])",
            "(import lib) (list[lib.low-2] xs {3}) (real|none v xs[0])",
            "(import lib low-2) (func f ((low-2 a)) a) (real v (f 3))",
            "(import lib) (func f ((lib.low-2 a)) a) (real v (f 3))",
            "(import lib low-2) (record q (low-2 a 3)) (real v q.a)",
            "(import lib low-2) (foreach i 2 (low-2 @'v-{i}' 3)) (real v v-1)",
            "(import lib low-2) (type mine low-2) (mine v 3)",
        ],
    )
    def test_it_is_a_type_where_the_file_is_imported(self, tmp_path, src):
        in_folder(tmp_path, LOW, src)
        assert live(src, tmp_path / "main.mtp")["v"] == 3

    @pytest.mark.parametrize(
        "declared", ["(import lib low-2) (low-2 v)", "(import lib) (lib.low-2 v)"]
    )
    def test_a_variable_with_no_value_holds_the_default_value_of_the_type(self, tmp_path, declared):
        assert in_folder(tmp_path, LOW, declared).get("v").value.value == 2

    def test_in_a_file_that_imports_the_file(self, tmp_path):
        files = LOW | {"mid.mtp": "(import lib low-2) (type mine low-2) (low-2 k (* 1 pi))"}
        m = in_folder(tmp_path, files, "(import mid mine k) (mine v 3) (real w k)")
        assert m.get("v").value.value == 3

    @pytest.mark.parametrize(
        "src",
        [
            "(import lib low-2) (low-2 v 1)",
            "(import lib) (lib.low-2 v 1)",
            "(import lib low-7) (low-7 v 1)",
            "(import lib) (lib.low-7 v 1)",
            "(import lib) (func f ((lib.low-7 a)) a)",
        ],
    )
    def test_a_value_or_a_name_that_the_type_does_not_allow(self, tmp_path, src):
        with pytest.raises(REJECTION):
            in_folder(tmp_path, LOW, src)

    def test_a_name_that_is_no_type_heads_no_variable(self, tmp_path):
        lib = {"lib.mtp": "(foreach i 2 (real @'k-{i}' const@i))"}
        for src in (
            "(import lib k-1) (k-1 v 1)",
            "(import lib) (lib.k-1 v 1)",
            "(import lib) (func f ((lib.k-1 a)) a)",
        ):
            with pytest.raises(REJECTION):
                in_folder(tmp_path, lib, src)


@rule("import-puts-in")
class TestAConstOfAnImportedType:
    """const@X means the same after a type of another file as after a type of this file."""

    LIB = {"lib.mtp": "(type low real (>= 2))\n(type whole int)\n"}

    @pytest.mark.parametrize(
        ("src", "expected"),
        [
            ("(import lib low) (low y const@4)", 4),
            ("(import lib) (lib.low y const@4)", 4),
            ("(import lib low) (low y const@(+ 1 3))", 4),
            ("(import lib low) (low y (<= 9) const@4)", 4),
            ("(import lib low) (low y const@4 (<= 9))", 4),
            ("(import lib low) (low|none y const@4)", 4),
            ("(import lib whole) (whole y const@7)", 7),
            ("(import lib low) (func f ((low p const@4)) p) (real y (f))", 4),
        ],
    )
    def test_its_value(self, tmp_path, src, expected):
        assert in_folder(tmp_path, self.LIB, src).get("y").value.value == expected

    @pytest.mark.parametrize(
        "src",
        [
            "(low y const@1)",
            "(low y const@4 (<= 3))",
            "(low y const@4) (slider s y (from 2) (to 5))",
            "(low y const@4 5)",
            "(low y (const (const 4)))",
            "(low y (const (free 4)))",
        ],
    )
    def test_the_same_error_as_with_a_type_of_this_file(self, tmp_path, src):
        with pytest.raises(CompileError) as here:
            in_folder(tmp_path, {}, "(type low real (>= 2)) " + src)
        with pytest.raises(CompileError) as there:
            in_folder(tmp_path, self.LIB, "(import lib low) " + src)
        assert (there.value.msg, there.value.rules) == (here.value.msg, here.value.rules)

    def test_a_parameter_of_a_motif(self, tmp_path):
        src = "(import lib low) (motif m ((low p const@4)) (circle c (r p))) (scene s (m a))"
        d = in_folder(tmp_path, self.LIB, src + " (real y a.p)")
        assert d.get("y").value.value == 4


SHAPES = {
    "lib.mtp": "(motif m ((real p 1)) (circle c (x p) (y p)))\n"
    "(variant v ((real p 1)) (circle_ (x p) (y p)))\n"
    "(variant w ((real p 1)) (circle|none_ (x (/ 1 p)) (y p)))\n"
}


@rule("import-puts-in")
class TestAnImportedVariant:
    @pytest.mark.parametrize("head", ["v", "w", "lib.v", "lib.w"])
    def test_a_shape_declared_with_it(self, tmp_path, head):
        what = "(import lib)" if "." in head else f"(import lib {head})"
        src = f"{what} (scene s ({head} d (p 2))) (real|none o d.y) (bool there (is d circle))"
        in_folder(tmp_path, SHAPES, src)
        page = live(src, tmp_path / "main.mtp")
        assert page.exists("d") and page.values("o", "there") == [2, True]


@rule("import-puts-in")
class TestAShapeDeclaredWithNoneThroughTheNameOfTheFile:
    @pytest.mark.parametrize("name", ["m", "v", "w"])
    @pytest.mark.parametrize("head", ["lib.{}|none", "none|lib.{}"])
    def test_it_is_a_shape_as_with_the_name_alone(self, tmp_path, name, head):
        rest = " (exists-when d on)) (real|none o d.y)"
        start = "(real|none r 2) (bool on true) "
        src = f"(import lib) {start} (scene s ({head.format(name)} d (p r))" + rest
        in_folder(tmp_path, SHAPES, src)
        page = live(src, tmp_path / "main.mtp")
        assert page.exists("d")
        page["on"] = False
        assert not page.exists("d") and page["o"] is None
        page["on"], page["r"] = True, None
        assert not page.exists("d")

    @pytest.mark.parametrize("shape", ["(lib.m|none_)", "(lib.v|none none (p 1))"])
    def test_with_no_name(self, tmp_path, shape):
        in_folder(tmp_path, SHAPES, f"(import lib) (scene s (group g {shape}))")

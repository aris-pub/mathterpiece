"""Conformance tests of the rule form-types (docs/spec/types.md)."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source

from ..support import because, value
from ._shared import accepted, compile_error, pytest, rule


@rule("form-types")
class TestFormTypes:
    @pytest.mark.parametrize(
        "src",
        [
            "(bool on true) (int v (if on 1 2.5))",
            "(real v (as int 2.5))",
            "(list v {})",
            "(real v (type-of 3))",
            "(real a 1) (real v (= a 2))",
            "(real|none r none) (string v f'{r}')",
            "(list[int] xs {1 2}) (string|none v (. xs 0))",
        ],
    )
    def test_an_expression_whose_type_is_not_a_subtype_of_the_expected_type(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(int n 1) (real v n)",
            "(list[real] v (as list[real] {}))",
            "(list[real] v {})",
            "(string v (type-of 3))",
            "(real a 1) (bool v (= a 2))",
            "(func f ((real x)) (/ 1 x)) (real v (or? (f 0) 5))",
            "(real|none r none) (string|none v f'{r}')",
            "(point p [1 2]) (real v p.x)",
            "(list[int] xs {1 2}) (int|none v (. xs 0))",
            "(real a 1) (real v (free (* 2 a)))",
        ],
    )
    def test_an_expression_whose_type_is_a_subtype_of_the_expected_type(self, src):
        accepted(src)

    @pytest.mark.parametrize("src", ["(list z {none})", "(list z {none none})"])
    def test_a_list_of_only_none_items_with_no_list_type_expected(self, src):
        compile_error(src)

    def test_a_list_of_only_none_items_with_a_list_type_expected(self):
        accepted("(list[real|none] z {none none})")

    def test_color_of(self):
        accepted("(color v (color-of 'red'))")
        accepted("(string s 'red') (color|none v (color-of s))")
        compile_error("(string s 'red') (color v (color-of s))")


SHAPES = (
    "(motif dot ((real q 1)) (circle_ (r 1)))"
    " (bool t true) (scene s (circle c (r 1)) (circle d (r 2)) (rect w) (dot m))"
    " (record a (real r 1)) (record b (int r 2) (real q 3)) (list[real] xs {1 2}) "
)


@rule("form-types")
class TestAnAttributeOfAUnion:
    @pytest.mark.parametrize(
        "src",
        [
            "(real v (. (if t c d) 'r'))",
            "(real v (. (if t c w) 'x'))",
            "(real v (. (if t c m) 'x'))",
            "(real v (. (if t c [1 2]) 'x'))",
            "(real v (. (if t a b) 'r'))",
            "(real v (. {c w}[0] 'x'))",
            "(real v (. (if t [1 2] 1i) 'mod'))",
            "(func f ((circle|rect p)) p.x)",
            "(func f ((circle|none p)) p.r)",
            "(func f ((point|circle p)) (if (is p circle) p.r 0))",
        ],
    )
    def test_an_attribute_of_every_type_of_the_union(self, src):
        accepted(SHAPES + src)

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (. (if t c w) 'r'))",
            "(real v (. (if t w c) 'r'))",
            "(real v (. (if t c m) 'q'))",
            "(real v (. (if t c [1 2]) 'r'))",
            "(real v (. (if t a b) 'q'))",
            "(real v (. {c w}[0] 'r'))",
            "(real v (. (if t [1 2] 1i) 'x'))",
            "(func f ((circle|rect p)) p.r)",
            "(func f ((point|circle p)) p.r)",
        ],
    )
    def test_an_attribute_that_one_type_of_the_union_does_not_have(self, src):
        compile_error(SHAPES + src)

    def test_the_type_is_the_union_of_the_types_of_the_attribute(self):
        read = " v (. (if t a b) 'r'))"
        accepted(SHAPES + "(real" + read)
        compile_error(SHAPES + "(int" + read)
        compile_error(SHAPES + "(string v (. (if t c w) 'x'))")


@rule("form-types")
class TestAttributesOfAKind:
    @pytest.mark.parametrize("read", ["c.foo", "(. c 'foo')", "c.width", "c.length", "c.members"])
    def test_an_attribute_that_the_kind_of_a_shape_does_not_have(self, read):
        compile_error(f"(scene s (circle c (r 1))) (real v {read})")

    def test_an_attribute_that_the_kind_of_a_parameter_does_not_have(self):
        compile_error("(func f ((circle z)) z.foo) (scene s (circle c (r 1))) (real v (f c))")

    def test_an_attribute_that_a_term_does_not_have(self):
        compile_error("(formula f $'\\term{a}{x}' (term a)) (real v f.a.foo)")
        accepted("(formula f $'\\term{a}{x}' (term a)) (real v f.a.opacity)")

    def test_the_attributes_of_every_kind_of_shape(self):
        kinds = "(circle c (r 1))", "(line c (from [0 0]) (to [1 1]))", "(text c 'a')"
        for shape in kinds:
            accepted(
                f"(scene s {shape}) (real x c.x) (point p c.pos) (point q c.shift)"
                " (real r c.rotate) (color|none w c.stroke)"
            )


@rule("form-types")
class TestPartsThatAValueDoesNotHave:
    @pytest.mark.parametrize("x", ["[1 2]", "3", "2.5", "1/2", "1i", "true", "'ab'", "#'red'"])
    def test_a_primitive(self, x):
        compile_error(f"(real|none v (. {x} 'width'))")
        compile_error(f"(real|none v (let ((p {x})) p.width))")

    def test_a_point_and_a_complex(self):
        accepted("(real|none v (. [1 2] 'x')) (real|none w (. [1 2] 'mod'))")
        accepted("(real|none v (. 1i 're')) (angle|none w (. 1i 'arg'))")
        compile_error("(point p [1 2]) (real v p.r)")
        compile_error("(point p [1 2]) (real v p.re)")

    def test_a_color_and_a_string(self):
        accepted("(color c #'red') (real v c.g) (real w c.a)")
        accepted("(string s 'ab') (int n s.length)")
        compile_error("(color c #'red') (real v c.x)")
        compile_error("(string s 'ab') (int n s.size)")

    def test_a_shape_of_any_kind(self):
        src = "(func f ((shape p)) p.A) (scene s (rect w)) (T v (f w))"
        for label, t in (
            ("x", "real"),
            ("opacity", "real"),
            ("name", "string|none"),
            ("pos", "point"),
        ):
            accepted(src.replace("A", label).replace("T", t))
        compile_error(src.replace("A", "name").replace("T", "string"))
        for label in ("r", "width", "qq"):
            compile_error(src.replace("A", label).replace("T", "real"))
        compile_error("(animation an ((shape p)) (move p.r (to 2)))")


@rule("form-types")
class TestAShapeWrittenAsAValue:
    @pytest.mark.parametrize("x", ["(m 1)", "(m_)", "(v_)", "(circle_ (r 1))"])
    def test_its_type_is_the_type_of_what_it_declares(self, x):
        src = "(motif m () (circle_ (r 1))) (variant v ((real k 1)) (circle_ (x k))) "
        compile_error(src + f"(real q {x})")


@rule("form-types")
class TestAttributesOfAVariant:
    SRC = "(variant v ((int face 1)) (circle_ (x face))) (scene s (v d0)) "

    def test_a_parameter(self):
        accepted(self.SRC + "(int q d0.face)")
        compile_error(self.SRC + "(string q d0.face)")

    @pytest.mark.parametrize("label, t", [("r", "real"), ("x", "real"), ("pos", "point")])
    def test_an_attribute_of_its_shape(self, label, t):
        accepted(self.SRC + f"({t} q d0.{label})")
        compile_error(self.SRC + f"(string q d0.{label})")

    def test_an_attribute_that_it_does_not_have(self):
        compile_error(self.SRC + "(real q d0.width)")

    def test_a_variant_of_a_motif(self):
        src = (
            "(motif m ((real k 1)) (circle c (r 1))) (variant v ((int face 1)) (m_ (x face)))"
            " (scene s (v d0)) "
        )
        accepted(src + "(real a d0.k) (real b d0.c.r) (int c d0.face) (real d d0.x)")
        compile_error(src + "(string a d0.k)")
        compile_error(src + "(string a d0.face)")

    def test_a_movement(self):
        src = self.SRC + "(button b (move d0.face (to X)))"
        accepted(src.replace("X", "2"))
        compile_error(src.replace("X", "'a'"))


@rule("form-types")
class TestTheHeadOfACall:
    def test_a_function_written_in_place(self):
        accepted("(real v ((fn ((real x)) (* 2 x)) 3))")
        compile_error("(real v ((fn ((real x)) x) 'a'))")
        compile_error("(string v ((fn ((real x)) x) 3))")

    @pytest.mark.parametrize("head", ["3", "2.5", "'a'", "true", "((steps 3) 0.5)"])
    def test_a_value_that_is_not_a_function(self, head):
        compile_error(f"(real v ({head} 4))")


def refusal(src: str, path=None) -> str:
    """The text of the error for a source that the rules of the test refuse, without its place."""
    with pytest.raises(CompileError) as e:
        compile_source(src, path=path)
    because(e.value)
    return e.value.msg


TYPES = (
    "(motif m () (circle c)) (motif n () (circle c)) (variant v () (circle none))"
    " (interface i (real x)) (type both m&i) (scene s (m a) (n b) (v d)) (record r (real y 1)) "
)
LIB = (
    "(motif t () (circle c)) (interface i (real x))"
    " (foreach k 2 (variant @'v-{k}' () (circle none)) (interface @'i-{k}' (real x))) "
)


@rule("form-types", "type-values", "type-forms", "variables", "operators", "motif-shapes")
class TestADeclaredTypeInAnError:
    """An error gives the name of a declared type as the source writes it."""

    @pytest.mark.parametrize(
        ("src", "message"),
        [
            ("(var x m s.b)", "is of type n, where m is expected"),
            ("(var x rect s.d)", "is of type v, where rect is expected"),
            ("(list[real] x {s.a})", "is of type list[m], where list[real] is expected"),
            ("(func f ((list[m|n] x)) 1) (int k (f 1))", "is of type int, where list[m|n] is"),
            ("(real x (+ 1 s.a))", "+ takes numbers, not m"),
            ("(i p)", "the type i has no default value"),
            ("(positioned p)", "the type positioned has no default value"),
            ("(type u i&int)", "no value is of both types i and int"),
            ("(interface j (i q)) (var x j r)", "has no attribute q of type i"),
            ("(var x i|int 1)", "a var holds an object: write (i|int x …)"),
            (
                "(interface j (int z)) (type w shape&j) (w p)",
                "the type shape&j has no default value",
            ),
        ],
    )
    def test_the_name_of_its_declaration(self, src, message):
        assert message in refusal(TYPES + src)

    @pytest.mark.parametrize(
        ("src", "message"),
        [
            (
                "(foreach k 2 (variant @'v-{k}' () (circle none))) (scene s (v-1 b))"
                " (var a rect s.b)",
                "is of type v-1, where rect is expected",
            ),
            (
                "(let ((k 2)) (motif (name 'm') () (circle c (r k)))) (scene s (m b))"
                " (var a rect s.b)",
                "is of type m, where rect is expected",
            ),
            (
                "(foreach k 2 (interface @'i-{k}' (real x))) (func f ((i-1|int p)) 1)"
                " (int q (f 'a'))",
                "is of type string, where i-1|int is expected",
            ),
        ],
    )
    def test_a_name_that_a_string_builds(self, src, message):
        assert message in refusal(src)

    @pytest.mark.parametrize(
        ("src", "message"),
        [
            ("(import lib) (scene s (lib.t b)) (var a rect s.b)", "is of type lib.t, where"),
            ("(import lib t) (scene s (t b)) (var a rect s.b)", "is of type t, where"),
            ("(import lib) (lib.i p)", "the type lib.i has no default value"),
            ("(import lib i) (i p)", "the type i has no default value"),
            ("(import lib) (lib.i-1 p)", "the type lib.i-1 has no default value"),
            ("(import lib i-1) (i-1 p)", "the type i-1 has no default value"),
            ("(import more) (more.w p)", "the type more.w has no default value"),
        ],
    )
    def test_a_type_of_another_file(self, tmp_path, src, message):
        (tmp_path / "lib.mtp").write_text(LIB, encoding="utf-8")
        (tmp_path / "more.mtp").write_text(LIB.replace(" i ", " w "), encoding="utf-8")
        assert message in refusal(src, tmp_path / "main.mtp")

    def test_a_type_in_an_error_of_the_imported_file(self, tmp_path):
        (tmp_path / "lib.mtp").write_text(LIB + "(i p)", encoding="utf-8")
        found = refusal("(import lib)", tmp_path / "main.mtp")
        assert "the type i has no default value" in found

    def test_type_of(self):
        assert value(TYPES + "(string k (type-of s.a))", "k") == "m"
        assert value(TYPES + "(string k (type-of (if true s.a s.b)))", "k") == "m"


@rule(
    "form-types",
    "string-functions",
    "constraint-proof",
    "foreach-count",
    "none-for-known-arguments",
)
class TestAValueInAnError:
    """An error gives a value as the source writes it."""

    @pytest.mark.parametrize(
        ("src", "choices"),
        [
            ("(real k 1/2 (one-of 1 1/3))", "(real (one-of 1 1/3))"),
            ("(bool k true (one-of false))", "(bool (one-of false))"),
            ("(point k [1 1/2] (one-of [1 1/3]))", "(point (one-of [1 1/3]))"),
            ("(complex k 1+2i (one-of 1.0+3i -2.5i))", "(complex (one-of 1+3i 0-2.5i))"),
            ("(color k #'red' (one-of #'blue'))", "(color (one-of #'0000ffff'))"),
            ("(string k 'a' (one-of 'b' 'it\\'s'))", "(string (one-of 'b' 'it\\'s'))"),
        ],
    )
    def test_a_choice(self, src, choices):
        assert f"may break the conditions of {choices}" in refusal(src)

    @pytest.mark.parametrize(
        ("src", "shown"),
        [
            (
                "(func g ((int k)) (mix #'red' #'blue' (/ (* (- k 5) (- k 5)) 25)))",
                "(its range is -4e+148 to 4e+148)",
            ),
            ("(unit u (* 12 (^ 10 148)))", "(its range is 1.2e+149 to 1.2e+149)"),
            ("(unit u (/ -1 (^ 10 60)))", "(its range is -1e-60 to -1e-60)"),
            ("(unit u 12345678901234567)", "(its range is 12345678901234567 to 12345678901234567)"),
            ("(unit u -1/12345678)", "(its range is -1/12345678 to -1/12345678)"),
            ("(scene s (circle c (opacity (^ 10 40))))", "is 1e+40, and circle needs it in 0 to 1"),
            ("(int k 5 (one-of 1 (^ 10 40)))", "(int (one-of 1 1e+40))"),
        ],
    )
    def test_a_number_with_many_digits(self, src, shown):
        assert shown in refusal(src)

    def test_a_count_and_an_index_with_many_digits(self):
        found = refusal("(foreach i (^ 10 40) (real @'x{i}' 1))")
        assert "a count of 1e+40 has no range" in found
        assert "the index 1e+40 is outside a list" in refusal("(real x (. {1 2} (^ 10 40)))")

    def test_a_text_with_a_quote(self):
        assert refusal("(string v (fmt 1 'it\\'s'))") == "'it\\'s' is no format spec for int"

    def test_a_range(self):
        assert "(its range is 1/2 to 1/2)" in refusal("(real k 1/2 (one-of 1 1/3))")
        assert "range" not in refusal("(real k 0.5) (unit u (* 2 k))")
        assert "(its range is 0 to 2)" in refusal("(unit k 0.5) (unit u (* 2 k))")

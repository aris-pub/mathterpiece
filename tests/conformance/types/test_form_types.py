"""Conformance tests of the rule form-types (docs/spec/types.md)."""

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
        for label, t in (("x", "real"), ("opacity", "real"), ("name", "string"), ("pos", "point")):
            accepted(src.replace("A", label).replace("T", t))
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

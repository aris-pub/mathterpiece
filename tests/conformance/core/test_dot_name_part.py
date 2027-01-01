"""Conformance tests of the rule dot-name-part (docs/spec/core.md)."""

from ._shared import SCENE, accepted, compile_error, pytest, rule, value


@rule("dot-name-part")
class TestDotPart:
    def test_an_attribute(self):
        m = accepted(SCENE + "(real v (. q 'r'))")
        assert m.get("v").value.expr.args[:2] == (m.id("q"), "r")

    def test_a_position(self):
        assert value("(list[real] xs const@{3 4}) (real v (. xs 1))", "v") == 4

    def test_a_member_of_a_group_by_its_position(self):
        m = accepted(SCENE + "(real v (. (. g 0) 'r'))")
        assert m.get("v").value.expr.args[:2] == (m.id("q"), "r")

    def test_k_is_any_expression(self):
        # N.A is (. N 'A') whatever names are in scope (Rule sugar-rewrites), so an index held
        # by a name is written (. N K).
        assert value("(list[real] xs const@{3 4}) (real v (let ((r 1)) (. xs r)))", "v") == 4
        compile_error("(list[real] xs const@{3 4}) (real v (let ((r 1)) xs.r))")

    def test_a_member_is_read_by_its_name(self):
        assert (
            value(
                "(color yellow #'red') (record n (color yellow const@#'gold'))"
                " (color v (. n 'yellow'))",
                "v",
            )
            == "#ffd700ff"
        )

    def test_a_known_string_chooses_an_attribute_of_a_group(self):
        m = accepted(SCENE + "(real v (. g (concat 'shift-' 'x')))")
        assert m.get("v").value == accepted(SCENE + "(real v g.shift-x)").get("v").value

    def test_a_known_string_chooses_an_attribute_of_a_shape(self):
        m = accepted(SCENE + "(string k const@'r') (real v (. p k))")
        assert m.get("v").value.expr.args[:2] == (m.id("p"), "r")

    def test_a_known_string_chooses_a_member_by_its_name(self):
        m = accepted(SCENE + "(real v (. (. g (concat 'q')) 'r'))")
        assert m.get("v").value.expr.args[:2] == (m.id("q"), "r")

    def test_a_known_string_that_names_no_attribute_of_a_list(self):
        compile_error("(list[real] xs const@{3 4}) (real v (. xs (concat 'wid' 'th')))")

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (group g (circle shift-x (r 1))))",
            "(scene s (group g (circle rotate (r 1))))",
            "(scene s (group g (circle clip (r 1))))",
            "(scene s (group g (circle members (r 1))))",
            "(scene s (group g (circle name (r 1))))",
            "(scene s (row g (circle gap (r 1))))",
            "(scene s (column g (circle align (r 1))))",
            "(scene s (group g (circle|none rotate (r 1))))",
            "(scene s (group g (foreach a {'x'} (circle @'shift-{a}' (r 1)))))",
            "(scene s (row g (foreach a {'g'} (circle @'{a}ap' (r 1)))))",
            "(motif m () (circle c)) (scene s (group g (foreach a {'x'} (m @'shift-{a}'))))",
        ],
    )
    def test_a_member_named_like_an_attribute_of_its_group(self, src):
        compile_error(src)

    def test_a_clip_is_not_a_member(self):
        accepted("(scene s (group g (clip (rect rotate (width 1) (height 1))) (circle c)))")

    def test_a_member_named_like_an_attribute_of_another_kind_of_collection(self):
        # gap is an attribute of a row and of a column, and not of a group.
        accepted("(scene s (group g (circle gap (r 1))))")


THINGS = (
    "(scene s (group g (circle a (r 1)) (circle b (r 2)))) (point p [1 2]) (complex c 1i)"
    " (record rr (real m 1)) (string k 'x') (string fx const@'x') "
)


@rule("dot-name-part")
class TestAnAttributeIsChosenWhenCompiling:
    """A K that chooses an attribute is known when compiling."""

    @pytest.mark.parametrize("whole", ["a", "p", "rr", "c", "(. g 0)", "#'red'", "'ab'", "{1 2}"])
    @pytest.mark.parametrize("key", ["k", "(concat k '')", "(if true k 'x')"])
    def test_a_string_known_only_while_drawing(self, whole, key):
        compile_error(THINGS + f"(real|none v (. {whole} {key}))")

    def test_a_let_name(self):
        compile_error(THINGS + "(real v (let ((j k)) (. a j)))")
        accepted(THINGS + "(real v (let ((j fx)) (. a j)))")

    @pytest.mark.parametrize("whole", ["a", "p", "(. g 0)"])
    def test_a_const_string(self, whole):
        accepted(THINGS + f"(real v (. {whole} fx))")

    def test_the_name_of_a_foreach(self):
        accepted(THINGS + "(foreach j {'x' 'y'} (real @'v-{j}' (. a j)))")
        src = "(string k V) (scene s (circle a (r 1)) (foreach j {k 'y'} (circle_ (x (. a j)))))"
        accepted(src.replace("V", "const@'x'"))
        compile_error(src.replace("V", "'x'"))

    def test_a_member_of_a_group_may_be_chosen_while_drawing(self):
        accepted(THINGS + "((string (one-of 'a' 'b')) which 'a') (real v (. (. g which) 'r'))")

    def test_a_parameter(self):
        # The body of a function is checked once, for every value of its parameters (Rule
        # check-bodies-once), so a parameter that chooses an attribute is const, and each value
        # of its type names an attribute.
        before = "(scene s (circle a (r 1))) (string d 'r') "
        compile_error(before + "(func f ((string k)) (. a k)) (real v (f d))")
        compile_error(before + "(func f ((string k)) (. a k)) (real v (f 'r'))")
        compile_error(before + "(func f ((string k const@'r')) (. a k)) (real v (f 'r'))")
        compile_error(before + "(func f (((string (one-of 'r' 'zzz')) k const@'r')) (. a k))")
        accepted(
            before + "(func f (((string (one-of 'r' 'x')) k const@'r')) (. a k)) (real v (f 'x'))"
        )


@rule("dot-name-part")
class TestAnIndexOnWhatHasNoItems:
    PALETTE = "(palette p (a #'red') (b #'blue')) (color k #'red') "

    @pytest.mark.parametrize(
        "src",
        [
            PALETTE + "(color c p[1])",
            PALETTE + "(color c (if (= k #'red') p[1] k))",
            PALETTE + "(int n 1) (scene s (circle d (fill p[n])))",
            "(import colors) (color c colors.okabe-ito[1])",
            "(record r (real a 1)) (real c r[0])",
            SCENE + "(real c p[0])",
        ],
    )
    def test_a_record_and_a_shape(self, src):
        compile_error(src)

    def test_the_colors_of_a_palette_in_a_list(self):
        accepted(self.PALETTE + "(color c (if (= k #'red') {p.a p.b}[1] k))")

"""Conformance tests of the rule none-only-where-allowed (docs/spec/types.md)."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source

from ..support import because
from ._shared import accepted, compile_error, pytest, rule


@rule("none-only-where-allowed")
class TestNoneOnlyWhereAllowed:
    SECANT = "(real theta 90) (real|none s (secd theta)) "
    NONE = "(real|none r none) "

    def test_an_argument_of_a_call(self):
        accepted(self.SECANT + "(real|none v (* 2 s))")
        compile_error(self.SECANT + "(real v (* 2 s))")

    @pytest.mark.parametrize("op", ["+", "-", "*", "/", "^", "mod"])
    def test_the_literal_none_is_an_argument_of_a_call(self, op):
        accepted(f"(real k 1) (real|none v ({op} k none))")
        compile_error(f"(real k 1) (real v ({op} k none))")
        compile_error(f"(real|none v ({op} 'a' none))")

    def test_an_attribute_of_a_shape_declared_with_none(self):
        accepted(self.NONE + "(scene s (circle|none c (pos [0 0]) (r r)))")
        compile_error(self.NONE + "(scene s (circle k (pos [0 0]) (r r)))")

    @pytest.mark.parametrize("src", [NONE + "(real v r)", "(bool|none c none) (real v (if c 1 2))"])
    def test_nowhere_else(self, src):
        compile_error(src)

    @pytest.mark.parametrize("items", ["1 none", "k none", "k (* 2 k) none"])
    def test_an_item_that_is_none_in_a_list(self, items):
        src = "(real k 1) (list[real|none] v {" + items + "})"
        accepted(src)
        compile_error(src.replace("real|none", "real"))


@rule("none-only-where-allowed")
class TestNoneAsACondition:
    def test_the_condition_of_an_if(self):
        compile_error("(bool|none c none) (real v (if c 1 2))")

    def test_active(self):
        compile_error(
            "(bool|none c none) (real k 0) (button b (move k (to 1) (duration 1)) (active c))"
        )


def refusal(src: str, path=None) -> str:
    """The text of the error for a source that this rule refuses."""
    with pytest.raises(CompileError) as e:
        compile_source(src, path=path)
    because(e.value)
    return str(e.value)


@rule("none-only-where-allowed")
class TestTheFixesInTheError:
    """The error for a shape with an argument that may be none names each fix that compiles: a
    default for the value, and the shape declared H|none."""

    R = "(real|none r none) "
    U = "(unit|none r none) "
    DOT = "(motif dot ((real p 1)) (circle c (x p))) "
    VAR = "(variant v ((real p 1)) (circle_ (x p))) "

    @pytest.mark.parametrize(
        ("src", "head", "shown"),
        [
            (R + "(scene s (circle|none c (pos [(- r) 0])))", "circle", "c"),
            (R + "(scene s (circle|none c (x r)))", "circle", "c"),
            ("(real k 1) (scene s (circle|none c (r (/ 1 k))))", "circle", "c"),
            (R + "(scene s (rect|none b (width r)))", "rect", "b"),
            (R + "(scene s (line|none l (dash {1} r)))", "line", "l"),
            ("(string|none t none) (scene s (text|none a t))", "text", "a"),
            (R + "(scene s (circle|none_ (x r)))", "circle", "the circle"),
            (R + "(scene s (circle|none none (x r)))", "circle", "the circle"),
            (R + "(scene s (foreach k 3 (circle|none @'c-{k}' (x r))))", "circle", "the circle"),
            (R + "(scene s (let ((k r)) (circle|none c (x k))))", "circle", "c"),
            (R + "(scene s (group g (circle|none c (x r))))", "circle", "c"),
            (R + "(scene s (row g (circle|none c (x r))))", "circle", "c"),
            (R + "(scene s (group|none g (rotate r) (circle c)))", "group", "g"),
            (R + "(motif m ((real p 1)) (circle|none c (x r))) (scene s (m d))", "circle", "c"),
            ("(motif m ((real|none p 1)) (circle|none c (x p))) (scene s (m d))", "circle", "c"),
            (R + DOT + "(scene s (dot|none d (p r)))", "dot", "d"),
            (R + DOT + "(scene s (dot|none_ (p r)))", "dot", "the dot"),
            (R + DOT + "(scene s (dot|none d (rotate r)))", "dot", "d"),
            (R + DOT + "(motif m ((real q 1)) (dot|none e (p r))) (scene s (m d))", "dot", "e"),
            (
                "(variant v ((real|none p 1)) (group_ (circle|none c (x p)))) (scene s (v d))",
                "circle",
                "c",
            ),
            (R + VAR + "(scene s (v|none d (p r)))", "v", "d"),
            (R + VAR + "(scene s (v|none d (dash {1} r)))", "v", "d"),
            (R + "(variant v ((real p 1)) (circle|none_ (x (+ p r))))", "circle", "the circle"),
            (
                R + "(motif m (((modular real 0 9) p 1)) (circle c (x (unwrap p))))"
                " (scene s (m|none d (p r)))",
                "m",
                "d",
            ),
            (
                "(interface i (real r)) (motif m ((i p)) (circle c (x p.r)))"
                " (scene s (circle|none e) (m|none d (p e)))",
                "m",
                "d",
            ),
        ],
    )
    def test_a_shape_that_may_be_declared_with_none(self, src, head, shown):
        accepted(src)
        before, after = src.rsplit(f"{head}|none", 1)
        assert refusal(before + head + after).endswith(
            f"give it a default with (or? value default), or declare {shown} as {head}|none"
        )

    def test_a_shape_of_an_imported_motif(self, tmp_path):
        (tmp_path / "lib.mtp").write_text(self.DOT, encoding="utf-8")
        main = tmp_path / "main.mtp"
        by_name = "(import lib dot) " + self.R + "(scene s (dot|none d (p r)))"
        accepted(by_name, main)
        assert "declare d as dot|none" in refusal(by_name.replace("dot|none", "dot"), main)
        by_file = "(import lib) " + self.R + "(scene s (lib.dot|none d (p r)))"
        accepted(by_file, main)
        whole = refusal(by_file.replace("dot|none", "dot"), main)
        assert whole.endswith("or declare d as lib.dot|none")

    @pytest.mark.parametrize(
        "src",
        [
            # The shape of a clip always exists (Rule clips).
            U + "(scene s (group g (clip (circle w (r VALUE))) (circle c)))",
            U + "(scene s (group|none g (clip (circle_ (r VALUE))) (circle c)))",
            U + DOT + "(scene s (dot d (clip (circle w (r VALUE)))))",
            # A row and a column are of the type group (Rule the-types).
            U + "(scene s (row g (gap VALUE) (circle c)))",
            U + "(scene s (column g (gap VALUE) (circle c)))",
            U + "(scene s (group g (defaults (stroke-width VALUE)) (circle c)))",
            U + "(scene s (rotate VALUE) (circle c))",
            U + r"(formula f $'\term{a}{x}' (term a (opacity VALUE)))",
            U + "(real x 0) (slider k x (from 0) (to VALUE))",
            U + "(scene s (circle c)) (canvas v (x VALUE) (y 0) (width 1) (height 1) s)",
        ],
    )
    def test_what_may_not_be_declared_with_none(self, src):
        accepted(src.replace("VALUE", "(or? r 0.5)"))
        assert refusal(src.replace("VALUE", "r")).endswith("(or? value default)")

    @pytest.mark.parametrize("head", ["circle", "circle|none"])
    def test_a_free_argument_is_never_none(self, head):
        src = self.R + f"(scene s ({head} c (x free@VALUE)))"
        accepted(src.replace("VALUE", "(or? r 0)"))
        assert refusal(src.replace("VALUE", "r")).endswith("(or? value default)")

    @pytest.mark.parametrize("arg", ["(x free@VALUE)", "(dash {1} free@VALUE)"])
    def test_a_free_argument_of_a_variant_is_never_none(self, arg):
        src = self.R + "(variant v ((real p 1)) (circle_ (y p))) " + f"(scene s (v|none d {arg}))"
        accepted(src.replace("VALUE", "(or? r 0)"))
        assert refusal(src.replace("VALUE", "r")).endswith("(or? value default)")

    @pytest.mark.parametrize(
        ("src", "head"),
        [
            ("(string|none t none) (scene s (circle c (x t)))", "circle"),
            (R + "(motif m (((modular int 0 9) p 1)) (circle c)) (scene s (m c (p r)))", "m"),
            (
                "(interface i (real q)) (motif m ((i p)) (circle c))"
                " (scene s (circle|none e) (m c (p e)))",
                "m",
            ),
        ],
    )
    def test_a_shape_with_a_value_of_another_type(self, src, head):
        assert "|none" not in refusal(src)
        with pytest.raises(CompileError):
            compile_source(src.replace(f"({head} c (", f"({head}|none c ("))

    @pytest.mark.parametrize(
        "src",
        [
            R + "(real|none d r)",
            R + "(real|none d (+ r 1) (>= 0))",
            "(scene s (circle|none e)) (var c circle|none e)",
        ],
    )
    def test_a_variable(self, src):
        accepted(src)
        before, after = src.rsplit("|none", 1)
        assert "or declare it " in refusal(before + after)

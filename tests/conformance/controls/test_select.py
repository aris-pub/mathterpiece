"""Conformance tests of the rules select-options and select-kinds (docs/spec/controls.md): the
options of a select, which the compiler checks and writes."""

from ._shared import (
    CompileError,
    accepted,
    broken_rule,
    control,
    given,
    parse,
    prove_forms,
    pytest,
    rule,
)

M = "(string m 'x') "


def values(src: str) -> list:
    return [given(o["value"]) for o in control(src)["options"]]


@rule("select-options")
class TestSelectOptions:
    def test_the_options_in_the_order_of_the_source(self):
        o = control(M + r"(select f m (opt 'x' $'\frac{a}{b}') (opt 'y' 'why') (opt 'z'))")
        assert o["target"] == [[0, None]]
        first, second, third = o["options"]
        assert given(first["value"]) == "x" and given(first["label"]) == r"\frac{a}{b}"
        assert given(second["label"]) == "why"
        assert third["label"] is None and given(third["value"]) == "z"

    def test_its_attributes(self):
        assert set(control(M + "(select f m (opt 'x'))")["attrs"]) == {"active", "label", "kind"}

    def test_a_value_and_a_label_that_read_variables(self):
        o = control(M + "(string n 'y') (select f m (opt n (concat n '!')))")
        read = ["read", "string", 1, None]
        assert o["options"][0]["value"]["bound"] == read
        assert str(read) in str(o["options"][0]["label"]["bound"])

    def test_the_options_of_a_foreach_and_of_a_let(self):
        assert values(M + "(select f m (foreach v {'a' 'b'} (opt v)) (opt 'c'))") == ["a", "b", "c"]
        assert values("(int m 0) (select f m (foreach i 3 (opt (* 2 i))))") == [0, 2, 4]
        assert values(M + "(select f m (let ((a 'q')) (opt a) (opt 'r')))") == ["q", "r"]

    def test_the_labels_of_a_foreach(self):
        o = control("(int m 0) (select f m (foreach i 2 (opt i f'no. {i}')))")
        assert [given(x["label"]) for x in o["options"]] == ["no. 0", "no. 1"]

    def test_guards_may_be_among_the_options(self):
        o = control("(int m 1) (select f m (opt 1) (<= m 3) (foreach i 2 (opt i) (>= m i)))")
        assert [given(x["value"]) for x in o["options"]] == [1, 0, 1]
        assert [c["op"] for c in o["guards"]] == ["<=", ">=", ">="]

    @pytest.mark.parametrize(
        "src",
        [
            "(real m 1) (select f m (opt 1) (opt 1/2) (opt 2.5))",
            "(complex m 1i) (select f m (opt 1) (opt 2+1i))",
            "(bool m true) (select f m (opt true) (opt false))",
            "(color m #'red') (select f m (opt #'red') (opt #'blue' 'b'))",
            "(point m [0 0]) (select f m (opt [0 0]) (opt [1 2]))",
            "(list[int] m {1}) (select f m (opt {1 2}) (opt {}))",
            "(string|none m none) (select f m (opt none) (opt 'x'))",
            "(angle m 0) (select f m (opt 30) (opt 400))",
            "(string m 'x' (one-of 'x' 'y')) (select f m (opt 'x') (opt 'y'))",
            "(scene s (circle c (r 1))) (select f c.fill (opt #'red') (opt none))",
        ],
    )
    def test_a_target_of_any_type(self, src):
        assert control(src)["options"]

    @pytest.mark.parametrize(
        "src",
        [
            M + "(select f m (opt 'x') (opt 3))",
            "(int m 1) (select f m (opt 2.5))",
            M + "(select f m (opt none))",
            M + "(string|none q none) (select f m (opt q))",
            M + "(select f m (foreach i 2 (opt i)))",
            "(color m #'red') (select f m (opt 'red'))",
            "(list[int] m {1}) (select f m (opt 1))",
        ],
    )
    def test_a_value_of_another_type_is_an_error(self, src):
        broken_rule(src, "select-options")

    @pytest.mark.parametrize(
        "src",
        [
            "(int m 1 (>= 0) (<= 3)) (select f m (opt 1) (opt 5))",
            "(int m 1 (>= 0) (<= 3)) (select f m (foreach i 5 (opt i)))",
            "(int m 1 (>= 0) (<= 3)) (int k const@-1) (select f m (opt k))",
            "(string m 'x' (one-of 'x' 'y')) (select f m (opt 'x') (opt 'z'))",
            "(scene s (circle c (r 1))) (select f c.opacity (opt 1) (opt 2))",
        ],
    )
    def test_a_known_value_that_breaks_the_conditions_of_the_target_is_an_error(self, src):
        broken_rule(src, "select-options")

    def test_the_error_names_the_value_the_target_and_the_condition(self):
        with pytest.raises(CompileError, match=r"\b5\b.*\bm\b.*\(<= 3\)"):
            prove_forms(parse("(int m 1 (>= 0) (<= 3)) (select f m (opt 1) (opt 5))"))

    @pytest.mark.parametrize(
        "src",
        [
            "(int a 5) (int m 1 (>= 0) (<= 3)) (select f m (opt 1) (opt a))",
            "(int m 1 (>= 0) (<= 3)) (select f m (foreach i 4 (opt i)))",
        ],
    )
    def test_a_value_known_only_while_drawing_or_inside_the_conditions(self, src):
        assert control(src)["options"]

    @pytest.mark.parametrize("opt", ["(opt)", "(opt 'x' 'y' 'z')", "(opt 'x' 3)", "(opt 'x' none)"])
    def test_an_option_is_a_value_and_an_optional_string(self, opt):
        broken_rule(M + f"(select f m {opt})", "select-options")

    @pytest.mark.parametrize("body", ["", "(label 'l')", "(foreach v 0 (opt 'x'))"])
    def test_a_select_with_no_options_is_an_error(self, body):
        broken_rule(M + f"(select f m {body})", "jumper-signatures")

    @pytest.mark.parametrize("item", ["'y'", "m", "(circle c (r 1))"])
    def test_another_item_in_the_body_is_an_error(self, item):
        broken_rule(M + f"(select f m (opt 'x') {item})", "contexts")

    def test_a_target_that_is_a_shape_is_an_error(self):
        broken_rule("(scene s (circle c (r 1))) (select f c (opt c))", "jumper-signatures")

    def test_a_bound_target_is_an_error(self):
        broken_rule("(int a 1) (int m (+ a 1)) (select f m (opt 1))", "writable-targets")

    def test_the_named_arguments_and_the_docstring_come_before_the_options(self):
        o = control(M + "(select f m (kind 'radio') (label 'l') doc@'d' (opt 'x'))")
        assert o["doc"] == "d"
        broken_rule(M + "(select f m (opt 'x') (kind 'radio'))", "named-arguments-first")
        broken_rule(M + "(select f m (opt 'x') doc@'d')", "docstrings")


@rule("select-kinds")
class TestSelectKinds:
    def test_the_kind_is_menu_when_the_source_has_none(self):
        o = control(M + "(select f m (opt 'x'))")
        assert given(o["attrs"]["kind"]) == "menu" and "as" not in o

    @pytest.mark.parametrize("kind", ["menu", "buttons", "radio"])
    def test_the_kind_that_is_given(self, kind):
        assert (
            given(control(M + f"(select f m (kind '{kind}') (opt 'x'))")["attrs"]["kind"]) == kind
        )

    def test_a_kind_known_when_compiling(self):
        src = M + "(string k const@'radio') (select f m (kind k) (opt 'x'))"
        assert control(src)["attrs"]["kind"]["const"] == "radio"

    def test_a_kind_of_a_multi_select_is_an_error(self):
        broken_rule(M + "(select f m (kind 'checkbox') (opt 'x'))", "form-types")

    # The signature types the kind as a string, and no rule asks for it to be known when
    # compiling, so the .mtpc holds it as an attribute that the page reads while drawing.
    @pytest.mark.parametrize(
        "src",
        [
            "(string k 'menu' (one-of 'menu' 'radio')) (select f m (kind k) (opt 'x'))",
            "(bool b true) (select f m (kind (if b 'menu' 'buttons')) (opt 'x'))",
        ],
    )
    def test_a_kind_known_only_while_drawing(self, src):
        kind = control(M + src)["attrs"]["kind"]
        assert "bound" in kind and "1, None]" in str(kind["bound"])

    def test_a_kind_known_only_while_drawing_that_may_be_no_kind_is_an_error(self):
        broken_rule(M + "(string k 'menu') (select f m (kind k) (opt 'x'))", "form-types")


def test_the_options_of_a_select_with_a_target_that_is_a_spread():
    accepted(
        "(scene s (group g (circle c (r 1)) (circle d (r 1)))) (select f g.r (opt 1) (opt 2.5))"
    )

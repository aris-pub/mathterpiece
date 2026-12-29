"""Conformance tests of the rules multi-select, select-options and select-kinds
(docs/spec/controls.md): a multi-select, which the compiler checks and writes."""

from ._shared import broken_rule, control, given, pytest, rule

C = "(list[string] c {'x'}) "
GROUP = "(scene s (group g (circle a (r 1)) (circle b (r 1)))) "


@rule("multi-select")
class TestMultiSelect:
    def test_what_the_compiler_writes(self):
        o = control(
            C + "(multi-select f c (label 'l') (kind 'checkbox') (opt 'x') (opt 'y' 'why'))"
        )
        assert o["target"] == [[0, None]] and given(o["attrs"]["kind"]) == "checkbox"
        assert set(o["attrs"]) == {"active", "label", "kind"} and "as" not in o
        assert [given(x["value"]) for x in o["options"]] == ["x", "y"]
        assert given(o["options"][1]["label"]) == "why"

    @pytest.mark.parametrize(
        "src",
        [
            "(list[real] c {1}) (multi-select f c (opt 1) (opt 1/2))",
            "(list[int] c {}) (multi-select f c (foreach i 3 (opt i)))",
            "(list[list[int]] c {}) (multi-select f c (opt {1 2}) (opt {}))",
            "(list[string|none] c {}) (multi-select f c (opt 'x') (opt none 'no'))",
            "(list[string] c {'x'} (length 1)) (multi-select f c (opt 'x') (opt 'y'))",
            "(scene s (circle a (r 1) (dash {1 2}))) (multi-select f a.dash (opt 1) (opt 2))",
            "(scene s (group g (polyline p (points {[0 0] [1 1]}))))"
            " (multi-select f g.points (opt [0 0]) (opt [1 1]))",
        ],
    )
    def test_a_target_that_is_a_list(self, src):
        assert len(control(src)["options"]) > 1

    @pytest.mark.parametrize(
        "src",
        [
            "(string c 'x') (multi-select f c (opt 'x'))",
            "(real c 1) (multi-select f c (opt 1))",
            "(point c [0 0]) (multi-select f c (opt 1))",
            "(list[int]|none c none) (multi-select f c (opt 1))",
            GROUP + "(multi-select f g.r (opt 1))",
        ],
    )
    def test_a_target_that_is_no_list_is_an_error(self, src):
        broken_rule(src, "jumper-signatures")

    @pytest.mark.parametrize(
        "src",
        [
            C + "(multi-select f c (opt 3))",
            C + "(multi-select f c (opt 'x') (opt {'y'}))",
            C + "(multi-select f c (opt none))",
            "(list[int] c {1}) (multi-select f c (opt 2.5))",
        ],
    )
    def test_a_value_that_is_no_item_of_the_target_is_an_error(self, src):
        broken_rule(src, "select-options")

    @pytest.mark.parametrize(
        "src",
        [
            "(list[(int (<= 3))] c {1}) (multi-select f c (opt 1) (opt 5))",
            "(list[(string (one-of 'x' 'y'))] c {}) (multi-select f c (opt 'x') (opt 'z'))",
        ],
    )
    def test_a_known_value_that_breaks_the_conditions_of_the_items_is_an_error(self, src):
        broken_rule(src, "select-options")

    def test_a_multi_select_with_no_options_is_an_error(self):
        broken_rule(C + "(multi-select f c)", "jumper-signatures")

    @pytest.mark.parametrize("kind", ["menu", "buttons", "checkbox"])
    def test_the_kind_that_is_given(self, kind):
        o = control(C + f"(multi-select f c (kind '{kind}') (opt 'x'))")
        assert given(o["attrs"]["kind"]) == kind

    def test_a_kind_of_a_select_is_an_error(self):
        broken_rule(C + "(multi-select f c (kind 'radio') (opt 'x'))", "form-types")

    def test_the_kind_is_menu_when_the_source_has_none(self):
        assert given(control(C + "(multi-select f c (opt 'x'))")["attrs"]["kind"]) == "menu"

    def test_a_kind_known_only_while_drawing(self):
        src = "(bool b true) (multi-select f c (kind (if b 'menu' 'checkbox')) (opt 'x'))"
        assert "bound" in control(C + src)["attrs"]["kind"]

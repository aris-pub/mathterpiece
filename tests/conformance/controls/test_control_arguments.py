"""Conformance tests of the rule control-arguments (docs/spec/controls.md)."""

from ._shared import free, mtpc, pytest, rule

DECLARED = "(real k 0) (real j 1) (angle t 0) (string w 'a') (bool b true) (list[string] ws {}) "

# A control of each kind, with its required arguments.
CONTROLS = {
    "slider": "k (from 0) (to 1)",
    "range-slider": "k j (from 0) (to 1)",
    "dial": "t",
    "number-field": "k",
    "text-field": "w",
    "toggle": "b",
    "select": "w LABEL (opt 'a')",
    "multi-select": "ws LABEL (opt 'a')",
    "button": "(move k (to 1))",
    "play": "(move k (to 1))",
    "stepper": "(move k (to 1))",
}


def label(kind: str, given: str):
    """The label of a control of this kind in the .mtpc, with (label …) as given."""
    args = CONTROLS[kind]
    args = args.replace("LABEL", given) if "LABEL" in args else f"{args} {given}"
    return free(mtpc(f"{DECLARED}({kind} named {args})"), "named", "label")


@rule("control-arguments")
class TestTheLabel:
    @pytest.mark.parametrize("kind", CONTROLS)
    def test_the_default_is_the_empty_string(self, kind):
        assert label(kind, "") == ""

    @pytest.mark.parametrize("kind", CONTROLS)
    def test_a_label_that_is_given(self, kind):
        assert label(kind, "(label 'the label')") == "the label"

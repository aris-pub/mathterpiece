"""Conformance tests of the rule control-arguments (docs/spec/controls.md)."""

from ._shared import accepted, free, mtpc, pytest, refused, rule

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


# The named arguments of each kind of control that hold one value, and that value.
OWN = {
    "slider": ["from 0", "to 1", "step 1", "ticks 1"],
    "range-slider": ["from 0", "to 1", "step 1", "ticks 1"],
    "dial": ["step 1", "ticks 1"],
    "number-field": ["step 1", "buttons true", "typing true"],
    "select": ["kind 'menu'"],
    "multi-select": ["kind 'menu'"],
    "play": ["buttons true", "rest 1"],
}
ARGUMENTS = [
    (kind, each)
    for kind in CONTROLS
    for each in [*OWN.get(kind, []), "label 'a'", "active true", "priority 3"]
]


@rule("control-arguments")
class TestOneValueEach:
    @pytest.mark.parametrize("kind, argument", ARGUMENTS)
    def test_the_values_of_a_named_argument(self, kind, argument):
        name, value = argument.split()

        def source(given: str) -> str:
            args = CONTROLS[kind].replace(f"({name} {value})", "")
            args = args.replace("LABEL", given) if "LABEL" in args else f"{args} {given}"
            return f"{DECLARED}({kind} named {args})"

        accepted(source(f"({name} {value})"))
        label = "mover-signatures" if kind in ("button", "play", "stepper") else "jumper-signatures"
        for wrong in (f"({name})", f"({name} {value} {value})"):
            refused(source(wrong), label)

    @pytest.mark.parametrize("kind", [k for k in CONTROLS if "select" not in k])
    @pytest.mark.parametrize("item", ["(opt 'a')", "(foreach i 2 (opt 'a'))"])
    def test_an_option_is_in_the_body_of_a_select_only(self, kind, item):
        refused(f"{DECLARED}({kind} named {CONTROLS[kind]} {item})", "contexts")

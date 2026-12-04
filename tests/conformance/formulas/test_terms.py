"""Conformance tests of the rule terms (docs/spec/formulas.md)."""

from ._shared import accepted, compile_error, free, mtpc, obj, pytest, rule

DEFAULTS = {
    "fill": None,
    "opacity": 1,
    "background": None,
    "outline": None,
    "outline-width": 1,
    "padding": 0,
    "rounding": 0,
}

SET = {
    "fill": "#'red'",
    "opacity": "0.5",
    "background": "#'yellow'",
    "outline": "#'blue'",
    "outline-width": "2",
    "padding": "3",
    "rounding": "4",
}


def stored(written: str):
    """The value that the .mtpc holds for a value as written in a source."""
    t = "color" if written.startswith("#") else "real"
    return free(mtpc(f"({t} v {written})"), "v")


def attrs(src: str, term: str = "f.a") -> dict:
    o = obj(mtpc(src), term)
    assert o["kind"] == "term"
    return {name: slot.get("free") for name, slot in o["attrs"].items()}


@rule("terms")
class TestTerms:
    def test_a_term_with_no_term_form_has_the_defaults(self):
        got = attrs("(formula f $'\\term{a}{x}+\\term{b}{y}' (term b (fill #'red')))")
        assert {k: got[k] for k in DEFAULTS} == DEFAULTS

    def test_a_term_form_with_no_arguments_leaves_the_defaults(self):
        got = attrs("(formula f $'\\term{a}{x}' (term a))")
        assert {k: got[k] for k in DEFAULTS} == DEFAULTS

    @pytest.mark.parametrize("name", sorted(SET))
    def test_a_term_form_sets_an_attribute(self, name):
        got = attrs(f"(formula f $'\\term{{a}}{{x}}' (term a ({name} {SET[name]})))")
        assert got[name] == stored(SET[name])
        assert {k: got[k] for k in DEFAULTS if k != name} == {
            k: v for k, v in DEFAULTS.items() if k != name
        }

    def test_a_fill_of_none(self):
        assert attrs("(formula f $'\\term{a}{x}' (term a (fill none)))")["fill"] is None

    @pytest.mark.parametrize(
        "arg",
        [
            "(opacity 2)",
            "(opacity -0.5)",
            "(padding -1)",
            "(outline-width -1)",
            "(rounding -1)",
            "(fill 'red')",
            "(background 1)",
            "(width 2)",
        ],
    )
    def test_an_argument_outside_the_signature(self, arg):
        compile_error(f"(formula f $'\\term{{a}}{{x}}' (term a {arg}))")

    def test_the_tex_of_a_term(self):
        assert attrs("(formula f $'\\term{a}{x}' (term a 'y' (fill #'red')))")["tex"] == "y"

    def test_the_tex_of_a_term_may_follow_a_variable(self):
        d = mtpc("(formula f $'\\term{v}{}' (real q 1) (term v f'{(* 2 q):.2f}'))")
        assert "bound" in obj(d, "f.v")["attrs"]["tex"]

    def test_the_tex_of_a_term_is_a_string(self):
        compile_error("(formula f $'\\term{a}{x}' (term a 3))")

    def test_the_tex_of_a_term_after_its_named_arguments(self):
        compile_error("(formula f $'\\term{a}{x}' (term a (fill #'red') 'y'))")

    @pytest.mark.parametrize("name", sorted(DEFAULTS))
    def test_a_writer_writes_to_an_attribute_of_a_term(self, name):
        to = {"opacity": "0.5", "outline-width": "2", "padding": "2", "rounding": "2"}.get(
            name, "(from #'transparent') (to #'yellow')"
        )
        if not to.startswith("("):
            to = f"(to {to})"
        # A color of a term is none by default, so a movement with a duration needs a from that
        # is not none (Rule none-ends).
        accepted(
            f"(formula f $'\\term{{v}}{{x}}') (button b (move f.v.{name} {to} (duration 0.2)))"
        )

    def test_an_exists_when_of_a_term(self):
        accepted("(formula f $'\\term{a}{x}' (bool show true) (exists-when a show))")

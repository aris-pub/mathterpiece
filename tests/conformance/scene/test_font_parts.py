"""Conformance tests of the rule font-parts (docs/spec/scene.md)."""

import pytest

from ..support import reads
from ._shared import (
    accepted,
    compile_error,
    examples,
    given,
    mtpc,
    obj,
    rule,
    same_meaning,
    st,
)

DEFAULT_FONT = {"family": None, "style": "normal", "weight": 400, "size": 16}


def parts(d: dict, name: str) -> dict:
    """The value of each part of a font."""
    attrs = obj(d, name)["attrs"]
    return {part: c.get("const", c.get("free")) for part, c in attrs.items()}


@rule("font-parts")
class TestFontParts:
    def test_the_defaults(self):
        same_meaning("(font f)", "(font f (family none) (style 'normal') (weight 400) (size 16))")
        assert parts(mtpc("(font f)"), "f") == DEFAULT_FONT

    def test_the_parts_given(self):
        d = mtpc("(font f (family 'Georgia') (style 'italic') (weight 700) (size 20))")
        assert parts(d, "f") == {"family": "Georgia", "style": "italic", "weight": 700, "size": 20}

    def test_the_styles(self):
        for style in ("normal", "italic", "oblique"):
            accepted(f"(font f (style '{style}'))")
        compile_error("(font f (style 'bold'))")

    @examples(50)
    @given(st.floats(min_value=1, max_value=1000))
    def test_a_weight_from_1_to_1000(self, w):
        accepted(f"(font f (weight {w!r}))")

    @examples(50)
    @given(
        st.one_of(
            st.floats(min_value=-1e6, max_value=0.999999),
            st.floats(min_value=1000.000001, max_value=1e6),
        )
    )
    def test_a_weight_outside_1_to_1000(self, w):
        compile_error(f"(font f (weight {w!r}))")

    def test_a_doc(self):
        accepted("(font f (size 12) (doc 'the font of the labels'))")

    def test_the_parts_are_read_as_attributes(self):
        accepted("(font f (size 20)) (real|none v f.size) (string|none w f.family)")

    def test_a_size_of_none(self):
        assert parts(mtpc("(font f (size none))"), "f") == DEFAULT_FONT | {"size": None}
        accepted("(font f (size none)) (real|none v f.size)")
        compile_error("(font f (size none)) (real v f.size)")

    def test_the_type_of_a_part(self):
        compile_error("(font f) (string v f.family)")
        accepted("(font f) (string|none v f.family) (real w f.weight)")
        compile_error("(font f) (real v f.width)")

    def test_a_font_with_no_name_in_an_expression_is_a_value(self):
        src = "(real a 1) (readout r 'a' (font (if (> a 2) (font_ (size 3)) (font_ (size 4)))))"
        d = mtpc(src)
        form, _, _, small, large = obj(d, "r")["attrs"]["font"]["bound"]
        assert form == "if"
        sizes = [d["objects"][e[2]]["attrs"]["size"]["const"] for e in (small, large)]
        assert sizes == [3, 4]


def _id(d: dict, name: str) -> int:
    return next(i for i, o in enumerate(d["objects"]) if o.get("name") == name)


@rule("font-parts")
class TestAPartKnownOnlyWhileDrawing:
    # Every attribute of a font holds its declared value (Rule records), so a part that reads a
    # free variable follows it.
    @pytest.mark.parametrize(
        "decl, part",
        [("(real s 12)", "(size s)"), ("(string s 'serif')", "(family s)")],
    )
    def test_a_part_that_reads_a_free_variable(self, decl, part):
        d = mtpc(f"{decl} (font f {part})")
        assert reads(obj(d, "f")["attrs"]) == [(_id(d, "s"), None)]

    def test_a_font_with_no_name(self):
        d = mtpc("(real s 12) (scene sc (text t 'hi' (face (font_ (size s)))))")
        assert reads(obj(d, "t")["attrs"]["face"]) == [(_id(d, "s"), None)]

    def test_a_const_part(self):
        size = obj(mtpc("(real s 12) (font f (size const@s))"), "f")["attrs"]["size"]
        assert "const-from" in size

    def test_a_size_that_may_break_its_conditions_is_checked(self):
        size = obj(mtpc("(real s -3) (font f (size s))"), "f")["attrs"]["size"]
        assert size["bound"][0] == "check"

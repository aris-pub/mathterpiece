"""Conformance tests of the .mtpc that the compiler writes (docs/spec/compiled-format.md): which
containers are free, const and bound, and how fonts, terms and shapes of several kinds are
written."""

import pytest

from ..support import compile_error, moves, mtpc, obj

rule = pytest.mark.rule


def held(src: str, name: str = "v", attr: str | None = None) -> dict:
    """The container of a variable, or of an attribute, in the .mtpc of a source."""
    d = mtpc(src)
    found = next(o for o in d["objects"] if o["name"] == name)
    return found["value"] if attr is None else found["attrs"][attr]


@rule("mtpc-containers")
class TestContainers:
    def test_an_argument_that_is_an_entry(self):
        d = mtpc(
            """(interface inky (color ink) (color paper))
(record day (color ink #'#1f2a44') (color paper #'#f6f1e7'))
(motif card ((inky colors)) (circle face (r 1) (fill colors.paper) (stroke colors.ink)))
(scene s (card fixed (colors day)))"""
        )
        colors = obj(d, "fixed")["attrs"]["colors"]
        assert colors["free"] == d["names"]["day"]

    def test_a_list_of_entries(self):
        d = mtpc(
            """(scene s (circle c (r 1)) (circle e (r 2)))
(list[circle] both {c e})"""
        )
        both = obj(d, "both")["value"]
        assert next(v for k, v in both.items() if k != "type") == [d["names"]["c"], d["names"]["e"]]

    def test_an_attribute_that_reads_only_constants_is_const(self):
        src = "(real k const@1)\n(scene s (circle c (r (* 3 k)) (x 2)))"
        assert held(src, "c", "r")["const"] == 3
        assert held(src, "c", "x")["free"] == 2

    def test_an_attribute_of_a_copy_that_a_writer_writes_to_is_free(self):
        d = mtpc(
            """(real start const@-2.6)
(scene s (foreach i 2 (circle @'c-{i}' (x free@start) (y start) (r 1))))
(canvas v s (on-ready (move c-0.x (to 2) (duration 1))))"""
        )
        for name in ("c-0", "c-1"):
            attrs = obj(d, name)["attrs"]
            assert "free" in attrs["x"] and "const" in attrs["y"]

    def test_the_first_copy_of_a_chain_is_free(self):
        d = mtpc(
            """(real k 1)
(scene s (foreach i 2 (circle @'c-{i}' (r 1) (x (if (= i 0) 3 (* k @'c-{(- i 1)}'.x))))))
(canvas v s (on-drag c-0 c-0.pos))"""
        )
        assert obj(d, "c-0")["attrs"]["x"]["free"] == 3
        assert "bound" in obj(d, "c-1")["attrs"]["x"]

    def test_an_attribute_that_a_variant_sets_is_const(self):
        src = "(variant v () (circle_ (opacity 0.5)))\n(scene s (v a (r 2)))"
        assert held(src, "a", "opacity")["const"] == 0.5
        assert held(src, "a", "r")["free"] == 2

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (* 2 pi))",
            "(real v pi)",
            "(angle v (* 100 tau))",
            "(func f ((real x)) (* x pi))\n(real v (f 2))",
            "(real k const@3)\n(func f ((real x)) (* x k))\n(real v (f 2))",
        ],
    )
    def test_a_variable_that_reads_only_constants_is_const(self, src):
        assert "const" in held(src)

    def test_a_field_of_a_record_that_reads_only_constants_is_const(self):
        assert "const" in held("(record p (real v euler))", "p", "v")

    @pytest.mark.parametrize(
        "src",
        ["(real v (* 2 3))", "(real v free@pi)", "(func f ((real x)) (* 2 x))\n(real v (f 2))"],
    )
    def test_a_variable_that_reads_no_constant_is_free(self, src):
        assert "free" in held(src)


@rule("mtpc-movements")
class TestMovements:
    def test_a_move_with_a_from_is_an_in_order_of_two_moves(self):
        d = mtpc(
            "(int m 1) (play film (in-order (move m (from 2) (to 12) (duration 30)) (wait 1)))"
        )
        first = obj(d, "film")["effect"][2]["members"][0]
        assert first[0] == "with-lag"
        assert [(m["to"][2], m["duration"]) for m in moves(first)] == [(2, 0), (12, 30)]


@rule("mtpc-kinds")
class TestTerms:
    @pytest.mark.parametrize(
        "given, before",
        [
            ("(if (< q 0.5) '=' '<')", "(real q 1)"),
            ("(cond ((< q 0.5) '=') (else '<')) (fill #'red')", "(real q 1)"),
            ("(g q)", "(real q 1)\n(func g ((real x)) (if (< x 0) '=' '<'))"),
            ("ss[k]", "(int k 0 (>= 0) (<= 1))\n(list[string] ss const@{'=' '<'})"),
        ],
    )
    def test_the_tex_of_a_term_may_be_any_expression(self, given, before):
        src = f"{before}\n(formula f $'a \\term{{rel}}{{=}} b' (term rel {given}))"
        assert "bound" in held(src, "rel", "tex")


@rule("mtpc-kinds")
class TestFonts:
    SRC = "(font f (family 'serif')) (bool b true) (readout r 'a' (font {}))"

    def font(self, given):
        d = mtpc(self.SRC.format(given))
        return d, obj(d, "r")["attrs"]["font"]

    def test_a_font(self):
        d, font = self.font("f")
        assert d["names"]["f"] in font.values()

    def test_a_font_with_no_name(self):
        d, font = self.font("(font_ (family 'mono'))")
        entry = d["objects"][next(v for k, v in font.items() if k != "type")]
        assert entry["name"] is None and entry["attrs"]["family"]["const"] == "mono"

    def test_an_if_of_fonts(self):
        assert self.font("(if b f (font_))")[1]["bound"][0] == "if"

    def test_a_value_that_is_no_font(self):
        compile_error("(readout r 'a' (font 3))")


@rule("mtpc-types")
class TestShapesOfSeveralKinds:
    SRC = "(bool t true) (scene s (circle c (r 1)) (rect w (width 1) (height 1)))"

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (. (if t c w) 'x'))",
            "(int i 0 (>= 0) (<= 1)) (real v (. (. {c w} i) 'x'))",
            "(real|none v (. (cond (t c) ((not t) w) (else none)) 'x'))",
        ],
    )
    def test_a_value_that_may_be_one_of_two_shapes(self, src):
        assert "{'object': 'positioned'}" in str(held(self.SRC + src)["bound"]) or (
            "{'object': 'shape'}" in str(held(self.SRC + src)["bound"])
        )

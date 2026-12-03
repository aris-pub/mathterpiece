"""The .mtpc that the compiler writes follows docs/spec/compiled-format.md."""

import json

from helpers import doc


def _types(x):
    """Every type written in a part of a document whose types are put back in place."""
    if isinstance(x, dict):
        for key in ("type", "result", "base"):
            if key in x and isinstance(x[key], (str, dict)):
                yield x[key]
        for v in x.values():
            yield from _types(v)
    elif isinstance(x, list):
        if len(x) >= 2 and isinstance(x[0], str) and isinstance(x[1], (str, dict)):
            yield x[1]
        for v in x:
            yield from _types(v)


def _named(t):
    """The names of declared types inside a type."""
    if isinstance(t, dict):
        if "named" in t:
            yield t["named"]
        for v in t.values():
            yield from _named(v)
    elif isinstance(t, list):
        for v in t:
            yield from _named(v)


class TestDeclaredTypes:
    """Rules mtpc-types and mtpc-declared-types."""

    def names(self, d):
        return {n for t in _types(d) for n in _named(t)}

    def test_a_shape_known_only_while_drawing_has_the_interface_shape(self):
        d = doc(
            """(bool b true)
(scene s (circle c (r 1)) (rect q (width 1) (height 1)))
(canvas v s (when b (if b c q)))"""
        )
        assert "shape" not in self.names(d)
        assert '{"interface": "shape"}' in json.dumps(d)

    def test_a_variant_is_declared_as_a_variant(self):
        d = doc(
            """(motif dot ((real size 1 (>= 0))) (circle c (r size)))
(variant big-dot () (dot_ (size 3)))
(scene s (big-dot b))"""
        )
        declared = {t["name"]: t for t in d["types"]}
        assert declared["big-dot"]["kind"] == "variant"
        assert declared["big-dot"]["base"] == {"named": "dot"}
        assert "size" in declared["big-dot"]["fixed"]

    def test_a_variant_of_a_shape_kind(self):
        d = doc(
            """(variant faint-dot () (circle_ (opacity 0.5)))
(scene s (faint-dot b (r 2)))"""
        )
        declared = {t["name"]: t for t in d["types"]}
        assert declared["faint-dot"]["kind"] == "variant"
        assert declared["faint-dot"]["base"] == {"shape": "circle"}
        assert declared["faint-dot"]["fixed"] == ["opacity"]

    def test_a_seed_is_of_type_rand_seed(self):
        for src, seed in (
            ("(import rand rand)\n(rand-seed dots 7)\n(real a (rand 0 1 (seed dots)))", "dots"),
            ("(import rand rand)\n(real a (rand))", "rand.seed"),
        ):
            d = doc(src)
            assert self.names(d) <= {t["name"] for t in d["types"]}
            assert d["objects"][d["names"][seed]]["value"]["type"] == "rand-seed"
            read = d["objects"][d["names"]["a"]]["value"]["bound"][3]
            assert read[:3] == ["read", "rand-seed", d["names"][seed]]


def _holds_none(t, declared):
    while isinstance(t, dict) and ("refine" in t or "named" in t):
        t = t["refine"] if "refine" in t else declared[t["named"]]
    return t == "none" or isinstance(t, dict) and "union" in t


def _nones(x, declared, where=""):
    """Each place where null is written with a type that does not hold none."""
    if isinstance(x, dict):
        if "free" in x and x["free"] is None and not _holds_none(x["type"], declared):
            yield where
        for k, v in x.items():
            yield from _nones(v, declared, f"{where}/{k}")
    elif isinstance(x, list):
        if len(x) == 3 and x[0] == "lit" and x[2] is None and not _holds_none(x[1], declared):
            yield where
        for k, v in enumerate(x):
            yield from _nones(v, declared, f"{where}/{k}")


class TestNoneOnlyInTypesThatHoldIt:
    """Rules mtpc-values and mtpc-types: null is written only with a type that holds none."""

    def nones(self, src):
        d = doc(src)
        declared = {t["name"]: t.get("type") for t in d["types"]}
        return list(_nones(d["objects"], declared)) + list(_nones(d["functions"], declared))

    def test_a_readout_with_no_font(self):
        assert self.nones("(real x 1)\n(readout r f'{x}')") == []

    def test_the_duration_of_an_animation_with_no_end(self):
        src = """(real x 3)
(animation forever () (in-order (rounds none) (move x (to 4) (duration 1))))
(real|none d forever.duration)
(bool known (some? forever.duration))
(real|none sum (+ x forever.duration))"""
        assert self.nones(src) == []
        value = {o["name"]: o.get("value") for o in doc(src)["objects"]}
        assert value["d"]["free"] is None
        assert value["known"]["free"] is False


def _const(t) -> bool:
    return isinstance(t, dict) and ["const"] in t.get("constraints", [])


class TestFolded:
    """Rule mtpc-folded: a container whose value is known when compiling is written free."""

    def test_an_argument_that_is_an_entry(self):
        d = doc(
            """(interface inky (color ink) (color paper))
(record day (color ink #'#1f2a44') (color paper #'#f6f1e7'))
(motif card ((inky colors)) (circle face (r 1) (fill colors.paper) (stroke colors.ink)))
(scene s (card fixed (colors day)))"""
        )
        colors = d["objects"][d["names"]["fixed"]]["attrs"]["colors"]
        assert colors["free"] == {"ref": d["names"]["day"]}

    def test_a_list_of_entries(self):
        d = doc(
            """(scene s (circle c (r 1)) (circle e (r 2)))
(list[circle] both {c e})"""
        )
        both = d["objects"][d["names"]["both"]]["value"]
        assert both["free"] == [{"ref": d["names"]["c"]}, {"ref": d["names"]["e"]}]

    def test_a_bound_variable_that_is_folded_is_const(self):
        d = doc("(real k const@1)\n(real m (* 2 k))\n(real a 1)")
        value = {o["name"]: o.get("value") for o in d["objects"]}
        assert value["m"]["free"] == 2 and _const(value["m"]["type"])
        assert value["a"]["free"] == 1 and not _const(value["a"]["type"])

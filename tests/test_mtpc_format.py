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

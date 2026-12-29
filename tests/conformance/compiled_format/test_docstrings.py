"""Conformance tests of the member doc of each entry (docs/spec/compiled-format.md, rule
mtpc-objects) and of the attribute doc of each declaration (docs/spec/grammar.md, rule
docstrings)."""

import json

import pytest

from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write

from ..live import live

rule = pytest.mark.rule
BEFORE = "(real k 0) (formula x 'x') (motif m () (circle c)) "
DECLARATIONS = {
    "variable": "(real a 1 doc@'d')",
    "record": "(record a doc@'d' (real b 1))",
    "font": "(font a doc@'d')",
    "movement": "(movement a k (to 1) doc@'d')",
    "formula": "(formula a 'x' doc@'d')",
    "scene": "(scene a doc@'d')",
    "circle": "(scene s (circle a doc@'d'))",
    "group": "(scene s (group a doc@'d' (circle b)))",
    "motif": "(scene s (m a doc@'d'))",
    "canvas": "(scene s) (canvas a doc@'d' s)",
    "readout": "(readout a 'x' doc@'d')",
    "display": "(display a x doc@'d')",
    "slider": "(slider a k (from 0) (to 1) doc@'d')",
    "button": "(button a (jump k 1) doc@'d')",
    "on-click": "(scene s (circle c)) (canvas v s (on-click c (jump k 1) doc@'d'))",
    "on-live": "(scene s (circle c)) (canvas v s (on-live (jump k 1) doc@'d'))",
}


@rule("mtpc-objects")
@pytest.mark.parametrize("kind", DECLARATIONS)
def test_the_entry_of_a_declaration_holds_its_docstring(kind):
    doc = json.loads(write(compile_source(BEFORE + DECLARATIONS[kind])))
    entry = next(
        o for o in reversed(doc["objects"]) if o["kind"] == kind and o["name"] in ("a", None)
    )
    assert entry["doc"] == "d"


@rule("docstrings")
@pytest.mark.parametrize("kind", ["font", "formula", "scene", "circle", "group"])
def test_a_read_of_the_docstring(kind):
    page = live(BEFORE + DECLARATIONS[kind] + " (string v a.doc)")
    assert page["v"] == "d"


@rule("docstrings")
@pytest.mark.parametrize("kind", ["canvas", "readout", "display", "slider", "button"])
def test_a_read_from_a_view(kind):
    page = live(BEFORE + DECLARATIONS[kind] + " (readout v a.doc)")
    assert page.text("v") == "d"

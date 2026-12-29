"""One number of a source moved to a free variable: the page then works out what the compiler
folded, and each container must hold the same value (Rule same-value-at-both-times)."""

import json
import random
import re

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write
from mathterpiece.parse import ParseError

from ..live import _worker
from .test_changed_sources import SOURCES
from .test_same_meaning import NUMBER

CHANGES, RUNS = 1500, 8
# A random value depends on its place in the source, a formula holds its text, and a font that is
# worked out while drawing is no object of its own. The type of an expression and the number of
# copies of a foreach may depend on what is known when compiling.
LEFT_OUT = re.compile(r"rand|formula|type-of|foreach|font_")


def values(src: str) -> dict:
    """The value of each container with a name, as the page holds it before any write."""
    doc = json.loads(write(compile_source(src)))
    found = _worker.ask(op="load", doc=doc)
    assert not found, f"the page does not load the source: {found}"
    got = _worker.ask(op="containers", doc=doc, writes=[])
    names = [o["full-name"] for o in doc["objects"]]
    return {
        (names[i], a): re.sub(r'"object": \d+|, "name": ""', "", json.dumps([there, v]))
        for i, a, there, v in got["values"]
        if names[i]
    }


@pytest.mark.parametrize("seed", range(RUNS))
def test_the_page_computes_what_the_compiler_folds(seed):
    r = random.Random(seed)
    wrong = []
    for _ in range(CHANGES):
        src = r.choice(SOURCES)
        places = list(NUMBER.finditer(src))
        if not places or LEFT_OUT.search(src):
            continue
        m = r.choice(places)
        kind, n = "real" if "." in m[1] else "int", m[1]
        new = f"({kind} zz {n} (>= {n}) (<= {n})) {src[: m.start()]}zz{src[m.end() :]}"
        try:
            folded, drawn = values(src), values(new)
        except (CompileError, ParseError):
            continue
        same = {k for k in folded if folded[k] == drawn.get(k, folded[k])}
        wrong += [
            f"{k}: {folded[k]}, and on the page {drawn[k]}: {new}" for k in folded if k not in same
        ]
    assert not wrong, "\n".join(wrong)

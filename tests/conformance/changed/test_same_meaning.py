"""One number of a source written another way that means the same: the compiler gives the same .mtpc
or refuses both (docs/spec/evaluation.md and well-formedness.md)."""

import json
import random
import re

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write
from mathterpiece.parse import ParseError

from .test_changed_sources import SOURCES

NUMBER = re.compile(r"(?<![\w.{'\[#@:/^+-])(\d+(?:\.\d+)?)(?![\w.'/e:%\[-]|[+-]\d*\.?\d*i)")
WAYS = {
    "a sum": "(+ N 0)",
    "an if": "(if (<= 1 1) N 7)",
    "a let": "(let ((zz N)) zz)",
    "an item": "(let ((zz {7 N})) zz[1])",
    "a call": "((fn ((T zz)) zz) N)",
}
CHANGES = 1500


def verdict(src: str):
    """The objects and the functions of the .mtpc, or the rules of the error."""
    try:
        doc = json.loads(write(compile_source(src)))
    except (CompileError, ParseError) as e:
        return set(e.rules)
    # The names that the compiler gives to locals count the names before them.
    text = json.dumps([doc["objects"], doc["functions"]])
    return re.sub(r"#\d+", "", text)


@pytest.mark.rule("same-value-at-both-times")
@pytest.mark.parametrize("way", WAYS)
def test_a_number_written_another_way(way):
    r = random.Random(way)
    wrong = {}
    for _ in range(CHANGES):
        src = r.choice(SOURCES)
        places = list(NUMBER.finditer(src))
        if not places:
            continue
        m = r.choice(places)
        text = WAYS[way].replace("T", "real" if "." in m[1] else "int").replace("N", m[1])
        new = src[: m.start()] + text + src[m.end() :]
        a, b = verdict(src), verdict(new)
        if type(a) is not type(b) or isinstance(a, str) and a != b:
            wrong.setdefault(str(b)[:200], f"{src}\n    {new}")
    assert not wrong, "\n".join(f"{why}\n    {src}" for why, src in wrong.items())

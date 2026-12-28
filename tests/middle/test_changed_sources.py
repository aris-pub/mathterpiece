"""Valid sources changed at random: the compiler gives a .mtpc that follows the format, or an error
with a place and the label of a rule, and never stops in another way."""

import json
import random
import re
from pathlib import Path

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write
from mathterpiece.parse import ParseError
from scripts import check_mtpc

HERE = Path(__file__).parent.parent
TOKEN = re.compile(r"\s+|[()\[\]{}]|'(?:[^'\\]|\\.)*'|[^\s()\[\]{}']+")
# What a part of a source is replaced by.
PARTS = """none|0|-1|1/2|'a'|{}|()|[0 0]|true|#'red'|c|s|k|(fn x x)|{1 2}|(when true 1)|$'x'|*|
(real k 1)|(circle_)|(as p)|(to 1)|(from 0)|(defaults (r 1))|(let ((q 1)) q)|(foreach i 2 i)"""
# The numbers of changed sources in each run, and of runs.
CHANGES, RUNS = 1000, 20


def sources() -> list[str]:
    """The sources that the conformance tests hold as strings of one line."""
    found = set()
    for f in sorted((HERE / "conformance").rglob("test_*.py")):
        for m in re.finditer(r'"((?:\(|doc@)[^"\n]{8,200})"', f.read_text(encoding="utf-8")):
            text = m[1].replace("\\\\", "\\").replace("\\'", "'")
            # A foreach over a count of many digits makes that many copies.
            if not re.search(r"\d{4}|1e\d|\^", text):
                found.add(text)
    return sorted(found)


SOURCES = sources()


def spans(tokens: list[str]) -> list[tuple[int, int]]:
    """Where each form, list and word starts and ends."""
    out, open_ = [], []
    for i, t in enumerate(tokens):
        if t in "([{":
            open_.append(i)
        elif t in ")]}":
            if open_:
                out.append((open_.pop(), i + 1))
        elif not t.isspace():
            out.append((i, i + 1))
    return out


def changed(src: str, r: random.Random) -> str:
    """The source with one part left out, written twice, or replaced."""
    tokens = TOKEN.findall(src)
    at = spans(tokens)
    a, b = r.choice(at)
    how = r.randrange(4)
    if how == 0:
        tokens[a:b] = []
    elif how == 1:
        tokens[b:b] = [" ", *tokens[a:b]]
    elif how == 2:
        tokens[a:b] = [r.choice(PARTS.replace("\n", "").split("|"))]
    else:
        c, d = r.choice(at)
        tokens[a:b] = tokens[c:d]
    return "".join(tokens)


def problem(src: str) -> str | None:
    """What is wrong with how the compiler takes a source, or None."""
    try:
        text = write(compile_source(src))
    except ParseError as e:
        return None if e.pos.line > 0 and e.rules else f"an error with no place or no rule: {e}"
    except CompileError as e:
        return None if e.pos.line > 0 and e.rules else f"an error with no place or no rule: {e}"
    except Exception as e:
        return f"{type(e).__name__}: {e}"
    errors = check_mtpc.errors(json.loads(text))
    return errors[0] if errors else None


@pytest.mark.parametrize("seed", range(RUNS))
def test_a_changed_source_compiles_or_is_a_compile_error(seed):
    r = random.Random(seed)
    wrong = {}
    for _ in range(CHANGES):
        src = changed(r.choice(SOURCES), r)
        found = problem(src)
        if found is not None:
            wrong.setdefault(found, src)
    assert not wrong, "\n".join(f"{why}\n    {src}" for why, src in wrong.items())

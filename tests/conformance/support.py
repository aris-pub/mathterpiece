"""Helpers for the conformance tests of the spec (docs/spec).

These tests check only what the spec makes normative (rule what-is-normative): which sources are
accepted and which are rejected, the meaning of the .mtpc, and what the runtime does. A rejection
test checks that compiling fails, and the kind of the error (a syntax error of the parse step, or
a compile error of a later step) and the rule that the error cites, and never its wording."""

import json
from pathlib import Path

import pytest
from helpers import doc as _doc
from hypothesis import settings

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_forms, compile_source
from mathterpiece.middle.contract import write
from mathterpiece.model import Expr, Model
from mathterpiece.nodes import Form, Name
from mathterpiece.parse import ParseError, parse
from scripts import check_mtpc

from .live import sound
from .reasons import SEEN_THROUGH

ROOT = Path(__file__).parent.parent.parent
SPEC = ROOT / "docs" / "spec"
# What a step of compiling raises when it rejects a source.
REJECTION = (ParseError, CompileError)


def examples(n: int) -> settings:
    """Hypothesis settings for a property test that tries n generated inputs.

    There is no deadline, since the first compile of a run also imports the compiler. Failing
    examples are not saved, so that a run writes nothing into the repository: each test that
    fails today names its smallest failing example with @example instead."""
    return settings(max_examples=n, deadline=None, database=None)


def forms(src: str) -> tuple:
    """The expressions that the parser produces for a source."""
    return parse(src)


def items(src: str) -> tuple:
    """The items after the head of the one form of a source such as (f a b)."""
    (form,) = parse(src)
    return form.items[1:]


# The labels of the rules that the running test cites (conftest.py).
cited: set[str] = set()


def because(error: Exception) -> None:
    """The error comes from a rule that the test cites, or from one through which that rule is seen
    (reasons.py), so that the test does not pass for a source that breaks another rule."""
    carried = set(error.rules)
    allowed = cited.union(*(SEEN_THROUGH.get(label, ()) for label in cited))
    assert not cited or carried & allowed, (
        f"the source is rejected by {sorted(carried)}, and not by {sorted(cited)}: {error}"
    )


def syntax_error(src: str) -> None:
    """The parse step rejects the source."""
    with pytest.raises(ParseError) as e:
        parse(src)
    because(e.value)


def compile_error(src: str, path: Path | None = None) -> None:
    """The parse step passes the source, and a later step rejects it."""
    forms = parse(src)
    with pytest.raises(CompileError) as e:
        compile_forms(forms, path)
    because(e.value)


def rejected(src: str, path: Path | None = None) -> None:
    """The compiler rejects the source."""
    with pytest.raises((ParseError, CompileError)) as e:
        compile_forms(parse(src), path)
    because(e.value)


def accepted(src: str, path: Path | None = None) -> Model:
    """The compiler accepts the source, and what it proved of it holds on the page: whatever values
    the writers write, each container holds a value of its declared type."""
    model = compile_source(src, path=path)
    sound(json.loads(write(model)))
    return model


def mtpc(src: str, path: Path | None = None) -> dict:
    """The .mtpc of a source, as JSON, with each type in its place (helpers.readable)."""
    return _doc(src, path=path)


def raw_mtpc(src: str, path: Path | None = None) -> dict:
    """The .mtpc of a source, as JSON, as the compiler writes it."""
    return json.loads(write(compile_source(src, path=path)))


def same_meaning(written: str, rewrite: str, path: Path | None = None) -> None:
    """The two sources give the same .mtpc, read as JSON, and a page that runs it."""
    accepted(written, path)
    assert mtpc(written, path) == mtpc(rewrite, path)


def value(src: str, name: str, path: Path | None = None):
    """The folded value of a variable known when compiling."""
    attribute = compile_source(src, path=path).get(name).value
    assert not attribute.bound, f"{name} is not known when compiling"
    return attribute.value


def dependencies(model: Model, name: str = "v") -> set:
    """The containers that the expression of a variable reads, each as (id, attribute)."""

    def walk(x):
        if isinstance(x, Expr):
            if x.op == "read":
                yield x.args[:2]
            yield from walk(x.args)
        elif isinstance(x, tuple):
            for y in x:
                yield from walk(y)

    return set(walk(model.get(name).value.expr))


def is_bound(src: str, name: str) -> bool:
    return compile_source(src).get(name).value.bound


def obj(d: dict, name: str) -> dict:
    """The object of a .mtpc by its name."""
    return d["objects"][d["names"][name]]


def moves(part) -> list[dict]:
    """The parts of each move in a part of a .mtpc, in the order in which they are written."""
    if isinstance(part, dict):
        return [m for v in part.values() for m in moves(v)]
    if not isinstance(part, list):
        return []
    if part[:1] == ["move"]:
        return [part[2]]
    return [m for x in part for m in moves(x)]


def reads(part) -> list[tuple]:
    """The containers that a part of a .mtpc reads, each as (id, attribute)."""
    if isinstance(part, dict):
        return [r for v in part.values() for r in reads(v)]
    if not isinstance(part, list):
        return []
    if part[:1] == ["read"]:
        return [(part[2], part[3])]
    return [r for x in part for r in reads(x)]


def format_errors(d: dict) -> list[str]:
    """What breaks the format in a .mtpc as the compiler writes it."""
    return check_mtpc.errors(d)


def free(d: dict, name: str, attr: str | None = None):
    """The free value of a variable, or of an attribute of an object, in a .mtpc."""
    o = obj(d, name)
    slot = o["value"] if attr is None else o["attrs"][attr]
    assert "free" in slot, f"{name} {attr or ''} is bound"
    return slot["free"]


def in_folder(folder: Path, files: dict[str, str], main: str) -> Model:
    """Writes each file into the folder, then compiles the source main from a file there."""
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    path = folder / "main.mtp"
    path.write_text(main, encoding="utf-8")
    return accepted(main, path)


def name(*parts) -> Name:
    return Name(tuple(parts))


def form(*items) -> Form:
    return Form(tuple(items))

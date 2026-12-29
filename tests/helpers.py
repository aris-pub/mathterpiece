"""Helpers shared by the compiler tests."""

import json

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write
from mathterpiece.nodes import Form, Name, StrLit


def field(expr, spec):
    """{expr:spec} in an interpolated string, as the parser produces it: (fmt expr 'spec')."""
    return Form((Name(("fmt",)), expr, StrLit(spec)))


def interp(parts):
    """f'…' as the parser produces it, (concat PIECE…), from its parts: each text a string
    literal, each field (fmt X 'S') as it is, and each other expression X (fmt X)."""
    pieces = []
    for p in parts:
        if isinstance(p, str):
            pieces.append(StrLit(p))
        elif isinstance(p, Form) and p.items and p.items[0] == Name(("fmt",)):
            pieces.append(p)
        else:
            pieces.append(Form((Name(("fmt",)), p)))
    return Form((Name(("concat",)), *pieces))


def model(src):
    return compile_source(src)


def error(src, match):
    with pytest.raises(CompileError, match=match):
        compile_source(src)


def value(src, name="v"):
    """The folded value of a variable known when compiling."""
    attribute = model(src).get(name).value
    assert not attribute.bound, f"{name} is not known when compiling"
    return attribute.value


def bound(src, name="v"):
    """The expression of a variable known only while drawing."""
    attribute = model(src).get(name).value
    assert attribute.bound
    return attribute.expr


def typ(src, name="v"):
    attribute = model(src).get(name).value
    return attribute.expr.type if attribute.bound else attribute.type


def doc(src, path=None):
    """The .mtpc of a source, as JSON, in the form that readable gives it."""
    return readable(json.loads(write(compile_source(src, path=path))))


def readable(d: dict) -> dict:
    """A .mtpc with each type written in its place, each entry with every attribute of its kind,
    and under names the position of each entry that has a full name."""
    types: list = []
    for t in d.pop("types"):
        types.append(_type(t, types))
    d = _in_place(d, types)
    for o in d["objects"]:
        o["attrs"] = {**d["defaults"].get(o["kind"], {}), **o["attrs"]}
    d["names"] = {o["full-name"]: i for i, o in enumerate(d["objects"]) if o["full-name"]}
    return d


def _type(t, types: list):
    if isinstance(t, str):
        return t
    head, *parts = t
    if head == "list":
        return {"list": types[parts[0]]}
    if head == "function":
        return {"func": [types[p] for p in parts[0]], "result": types[parts[1]]}
    if head == "union":
        return {"union": [types[p] for p in parts]}
    if head == "object":
        return {"object": parts[0]}
    if head == "modular":
        return {"modular": types[parts[0]], "from": parts[1], "to": parts[2]}
    return {"where": types[parts[0]], "conditions": parts[1]}


# The expression forms, whose second item is always the type of the expression (Rule
# mtpc-expressions).
FORMS = {
    "value", "read", "object", "local", "let", "if", "or?", "list", "point", "text", "rec", "part",
    "spread", "is", "check", "wrap", "function", "fn", "call", "random", "move", "with-lag",
}  # fmt: skip


def _in_place(x, types: list):
    if isinstance(x, dict):
        out = {k: _in_place(v, types) for k, v in x.items()}
        for key in ("type", "result"):
            if isinstance(x.get(key), int):
                out[key] = types[x[key]]
        if "params" in x and "body" in x:
            out["params"] = [[name, types[t]] for name, t in x["params"]]
        return out
    if not isinstance(x, list):
        return x
    if len(x) < 2 or not isinstance(x[0], str) or x[0] not in FORMS or not _is_index(x[1]):
        return [_in_place(v, types) for v in x]
    form, t, *parts = x
    if form == "value":
        return [form, types[t], *parts]
    if form == "fn":
        params = [[name, types[p]] for name, p in parts[0]]
        return [form, types[t], params, _in_place(parts[1], types)]
    if form == "is":
        return [form, types[t], _in_place(parts[0], types), types[parts[1]]]
    return [form, types[t], *(_in_place(p, types) for p in parts)]


def _is_index(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)

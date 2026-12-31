"""Writes docs/spec/mtpc.schema.json, the schema of the .mtpc (docs/spec/compiled-format.md). The
attributes of each kind of entry come from the signatures of the spec, so the two cannot differ.

tests/test_mtpc_contract.py checks that the file equals what this script writes.

Run: uv run python scripts/mtpc_schema.py
"""

from __future__ import annotations

import json
from pathlib import Path

from mathterpiece.middle.signatures import SIGNATURES

OUT = Path(__file__).resolve().parents[1] / "docs" / "spec" / "mtpc.schema.json"

FRAME = ["shift-x", "shift-y", "rotate", "scale-x", "scale-y"]
POSITION = ["x", "y"]
# Arguments that an entry holds in members of their own, or that the compiler uses up.
NOT_ATTRIBUTES = {"doc", "defaults", "clip", "in", "priority", "as", "zoom", "labels"}
SHAPES = ["circle", "rect", "ellipse", "line", "triangle", "polyline", "polygon", "bezier"]
SHAPES += ["arc", "ring", "text"]
GROUPS = ["group", "row", "column"]
JUMPERS = ["slider", "dial", "number-field", "text-field", "toggle", "select", "multi-select"]
MOVERS = ["button", "play", "stepper"]
POINTER = ["on-drag", "on-pointermove", "on-click", "on-release", "on-dragstart", "on-dragend"]
POINTER += ["on-enter", "on-leave"]
OF_VIEW = ["on-view", "on-ready", "on-live", "on-quiet"]
OF_SHAPE = ["on-show", "on-hide"]
# Attributes that are written as positional arguments.
POSITIONAL = {"text": ["value"], "readout": ["value"], "formula": ["tex"], "term": ["tex"]}


def signature(head: str) -> dict:
    """The signature of a head, and not the shortened one that the Overview page shows."""
    return next(s for s in SIGNATURES[head] if s["page"] != "overview")


def attributes(kind: str) -> list[str]:
    """The attributes that every entry of a kind has."""
    if kind in ("variable", "record", "movement"):
        return []
    if kind == "motif":
        return sorted(FRAME + POSITION)
    names = set(POSITIONAL.get(kind, []))
    todo = [kind]
    while todo:
        head = todo.pop()
        if head == "positioned":
            names |= set(POSITION)
            continue
        found = signature(head)
        names |= set(found["named"])
        names |= {"dash-offset"} if "dash" in found["named"] else set()
        todo += found["like"]
    if kind == "canvas":
        names -= {"x", "y", "width", "height"}
    return sorted(names - NOT_ATTRIBUTES)


def ref(name: str) -> dict:
    return {"$ref": f"#/$defs/{name}"}


def closed(properties: dict, optional: tuple[str, ...] = ()) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": [k for k in properties if k not in optional],
        "additionalProperties": False,
    }


def array(*items: dict, rest: dict | None = None, least: int | None = None) -> dict:
    return {
        "type": "array",
        "prefixItems": list(items),
        "items": rest if rest is not None else False,
        "minItems": len(items) if least is None else least,
    }


def many(items: dict, least: int = 0) -> dict:
    return {"type": "array", "items": items, "minItems": least}


def by_first_item(forms: list[dict]) -> dict:
    """An array whose first item chooses the form that it has. An if for each form, and not a
    oneOf, lets a validator look at one form only, so that its work does not double at each level
    of an expression."""
    names = [f["prefixItems"][0] for f in forms]
    return {
        "type": "array",
        "prefixItems": [{"enum": [n["const"] for n in names]}],
        "minItems": 2,
        "allOf": [
            {"if": {"type": "array", "prefixItems": [n]}, "then": f}
            for n, f in zip(names, forms, strict=True)
        ],
    }


def by_member(member: str, choices: dict[str, dict]) -> dict:
    """An object whose member chooses the form that it has, as by_first_item does for an array."""
    return {
        "type": "object",
        "required": [member],
        "properties": {member: {"enum": list(choices)}},
        "allOf": [
            {
                "if": {"type": "object", "required": [member], "properties": {member: const(k)}},
                "then": v,
            }
            for k, v in choices.items()
        ],
    }


def by_present(forms: dict[str, dict]) -> dict:
    """An object that has exactly one of the members that name its forms."""
    return {
        "type": "object",
        "oneOf": [{"required": [k]} for k in forms],
        "allOf": [{"if": {"required": [k]}, "then": v} for k, v in forms.items()],
    }


def maybe(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


def const(value) -> dict:
    return {"const": value}


ANY: dict = {}
STRING = {"type": "string"}
BOOL = {"type": "boolean"}
NUMBER = {"type": "number"}
SECONDS = {"type": "number", "minimum": 0}
INDEX = {"type": "integer", "minimum": 0}
EXPR = ref("expression")


def expressions() -> list[dict]:
    t = ref("type")

    def e(head: str, *items: dict, rest: dict | None = None) -> dict:
        return array(const(head), t, *items, rest=rest)

    return [
        e("value", ANY),
        e("read", ref("id"), maybe(STRING)),
        e("object", ref("id")),
        e("local", STRING),
        e("let", many(array(STRING, EXPR), 1), EXPR),
        e("if", EXPR, EXPR, EXPR),
        e("or?", EXPR, EXPR),
        e("list", rest=EXPR),
        e("point", EXPR, EXPR),
        e("text", many({"anyOf": [STRING, array(EXPR, STRING)]})),
        e("rec", ref("classes"), ref("attributes")),
        e("part", EXPR, {"anyOf": [STRING, EXPR]}),
        e("spread", EXPR, STRING),
        e("is", EXPR, t),
        e("check", EXPR),
        e("wrap", EXPR),
        e("function", {"anyOf": [STRING, INDEX]}),
        e("fn", ref("parameters"), EXPR),
        e(
            "call",
            {"anyOf": [STRING, INDEX, EXPR]},
            many(EXPR),
            {"type": "object", "additionalProperties": EXPR},
        ),
        array(
            const("random"),
            t,
            {"enum": ["rand", "rand-int", "choice", "shuffled"]},
            INDEX,
            ref("container-ref"),
            many(EXPR),
            many(EXPR, 1),
            least=6,
        ),
        e("move", ref("movement")),
        e("with-lag", ref("movement-group")),
    ]


def entry(kind: str, own: dict, optional: tuple[str, ...] = (), extra: bool = False) -> dict:
    """An entry of a kind, with the members of its own that it has beside those of every entry."""
    allowed = {a: ref("container") for a in attributes(kind)}
    attrs: dict = {"type": "object", "properties": allowed}
    if kind == "canvas":
        box = ["x", "y", "width", "height"]
        attrs["properties"] = {**allowed, **{a: ref("container") for a in box}}
        attrs["dependentRequired"] = {a: [b for b in box if b != a] for a in box}
    attrs["additionalProperties"] = ref("container") if extra else False
    return closed(
        {
            "kind": const(kind),
            "name": maybe(STRING),
            "full-name": maybe(STRING),
            "classes": ref("classes"),
            "parent": maybe(ref("id")),
            "attrs": attrs,
            "exists": ref("container"),
            "doc": STRING,
            **own,
        },
        ("exists", "doc", *optional),
    )


def entries() -> list[dict]:
    ids = many(ref("id"))
    writer = {"priority": maybe({"type": "integer", "minimum": 1, "maximum": 1000})}
    writer["guards"] = many(ref("guard"))
    control = {**writer, "views": ids, "canvases": ids}
    target = ref("target")
    options = many(ref("option"), 1)
    out = [
        entry("variable", {"value": ref("container")}),
        entry("scene", {"members": ids}, extra=True),
        entry("motif", {"members": ids, "clip": maybe(ref("id"))}, extra=True),
        entry("record", {}, extra=True),
        entry("font", {}),
        entry("movement", {"value": EXPR}),
        entry("formula", {"terms": ids}, extra=True),
        entry("term", {"replaces": BOOL}),
        entry("canvas", {"items": many(EXPR), "zoom": array(NUMBER, NUMBER)}),
        entry("readout", {}),
        entry("display", {"formula": EXPR}),
        entry("range-slider", {**control, "low": target, "high": target}),
        entry("play", {**control, "effect": EXPR, "labels": many(STRING)}),
    ]
    out += [entry(k, {}, extra=True) for k in SHAPES]
    out += [entry(k, {"members": ids, "clip": maybe(ref("id"))}, extra=True) for k in GROUPS]
    for k in JUMPERS:
        more = {"options": options} if k in ("select", "multi-select") else {}
        out.append(entry(k, {**control, "target": target, **more}))
    out += [entry(k, {**control, "effect": EXPR}) for k in MOVERS if k != "play"]
    for k in POINTER:
        source = maybe(ref("id")) if k in ("on-pointermove", "on-click") else ref("id")
        own = {**writer, "source": source, "as": maybe(STRING), "movement": EXPR}
        out.append(entry(k, own))
    out += [entry(k, {**writer, "movement": EXPR}) for k in OF_VIEW]
    out += [entry(k, {"source": ref("id"), "movement": EXPR}) for k in OF_SHAPE]
    return out


KINDS = [e["properties"]["kind"]["const"] for e in entries()]


def types() -> list[dict]:
    t = ref("type")
    plain = ["none", "bool", "string", "color", "point", "int", "ratio", "real", "complex"]
    return [
        {"enum": plain},
        array(const("list"), t),
        array(const("modular"), t, NUMBER, NUMBER),
        array(const("where"), t, many(ref("condition"), 1)),
        array(const("union"), t, t, rest=t),
        array(const("function"), many(t), t),
        array(const("object"), STRING),
    ]


def schema() -> dict:
    forms = ["free", "free-from", "const", "const-from", "bound"]
    known = [k for k in KINDS if attributes(k)]
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "mtpc.schema.json",
        "title": "The .mtpc, version 1",
        "description": "Written by scripts/mtpc_schema.py: do not edit by hand.",
        **closed(
            {
                "mtpc": const(1),
                "types": many(ref("type-entry")),
                "defaults": closed(
                    {
                        k: closed(
                            {a: ref("container") for a in attributes(k)}, tuple(attributes(k))
                        )
                        for k in known
                    },
                    tuple(known),
                ),
                "functions": many(ref("function")),
                "objects": many(by_member("kind", {k: ref(f"entry-{k}") for k in KINDS})),
            }
        ),
        "$defs": {
            "id": {**INDEX, "description": "The index of an entry of objects."},
            "type": {**INDEX, "description": "The index of an entry of types."},
            "type-entry": {"oneOf": types()},
            "condition": {
                "oneOf": [
                    array({"enum": [">=", ">", "<=", "<"]}, ANY),
                    array(const("length"), INDEX),
                    array(const("one-of"), many(ANY, 1)),
                ]
            },
            "classes": {"type": "array", "items": STRING, "uniqueItems": True},
            "container": by_present(
                {
                    f: closed(
                        {
                            "type": ref("type"),
                            f: ANY if f in ("free", "const") else EXPR,
                            "doc": STRING,
                        },
                        ("doc",),
                    )
                    for f in forms
                }
            ),
            "attributes": {"type": "object", "additionalProperties": ref("container")},
            "parameters": many(array(STRING, ref("type"))),
            "expression": by_first_item(expressions()),
            "container-ref": array(ref("id"), maybe(STRING), rest={"type": ["string", "integer"]}),
            "target": many(ref("container-ref"), 1),
            "movement": closed(
                {
                    "classes": ref("classes"),
                    "target": maybe(ref("target")),
                    "to": maybe(EXPR),
                    "duration": maybe(SECONDS),
                    "ease": maybe(EXPR),
                    "path": maybe(EXPR),
                    "lag": maybe(SECONDS),
                }
            ),
            "movement-group": closed(
                {
                    "classes": ref("classes"),
                    "lag": maybe(SECONDS),
                    "rounds": maybe({"type": "integer", "minimum": 1}),
                    "defaults": closed(
                        {"duration": maybe(SECONDS), "ease": maybe(EXPR), "lag": maybe(SECONDS)}
                    ),
                    "members": many(EXPR),
                }
            ),
            "guard": closed(
                {
                    "container": ref("container-ref"),
                    "op": {"enum": [">=", ">", "<=", "<"]},
                    "limit": EXPR,
                    "exists": ref("container"),
                },
                ("exists",),
            ),
            "option": closed(
                {
                    "value": ref("container"),
                    "label": maybe(ref("container")),
                    "exists": ref("container"),
                },
                ("exists",),
            ),
            "function": closed(
                {
                    "name": STRING,
                    "params": ref("parameters"),
                    "result": ref("type"),
                    "body": EXPR,
                    "doc": STRING,
                },
                ("doc",),
            ),
            **{f"entry-{k}": e for k, e in zip(KINDS, entries(), strict=True)},
        },
    }


def main() -> None:
    OUT.write_text(json.dumps(schema(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()

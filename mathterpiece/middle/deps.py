"""The deps of each bound or started container (Rules mtpc-deps and dependencies): every container
that its expression can read, through the functions that it calls and the frames of the positions
that it reads, and no other.

A part of an entry known only while drawing, such as g[k].r, reads one of the entries that the
whole may be. These are found by following the whole through lists, conditions, variables, and the
arguments of each call. Where they cannot be found, as for an entry that a writer may put into a
variable, the part may read every entry of its type."""

from __future__ import annotations

import dataclasses

from mathterpiece import types as old
from mathterpiece.model import Attribute, Expr, ObjRef

# The attributes of every kind that hold positions, which a read converts through frames (Rule
# mtpc-frames), as those of PLACED_BY do.
POSITIONS = frozenset({"pos", "x", "y"})
# The attributes that place a shape that has no x and y of its own (Rule mtpc-shape-attributes).
PLACED_BY = {
    "line": ("from", "to"),
    "triangle": ("a", "b", "c"),
    "polyline": ("points",),
    "polygon": ("points",),
    "curve": ("from", "to", "controls"),
}
SHAPES = frozenset((*old.SHAPES, "instance"))
NOTHING: frozenset = frozenset()


def complete(lowerer) -> None:
    """Gives every container of the model its deps, once all the entries are written out."""
    _Deps(lowerer).run()


def written(model) -> set:
    """The containers that a movement or a control writes to."""
    out = set()

    def steps(step):
        if step[0] == "move":
            out.add(tuple(step[1]))
        for x in step[1:]:
            if isinstance(x, tuple) and x and isinstance(x[0], str):
                steps(x)

    for obj in model.objects:
        if "steps" in obj.data:
            steps(obj.data["steps"])
        for key in ("target", "low", "high"):
            if obj.data.get(key) is not None:
                out.add(tuple(obj.data[key]))
    return {t for t in out if t[0] is not None}


class _Deps:
    def __init__(self, lowerer):
        self.low = lowerer
        self.model = lowerer.model
        self.objects = lowerer.model.objects
        self.targets = written(self.model)
        self.made: dict = {}
        self.held: dict = {}
        self.reading: set = set()
        self.candidates: dict = {}

    def run(self) -> None:
        for obj in self.objects:
            # The variables of the body of a motif read in the frame of their shape. The frame
            # around that shape shares fewer frames with any entry, so its deps hold theirs.
            frame = self.around(obj.parent)
            # The ease and the path of a movement are containers held as values.
            held = [a.value for a in obj.attrs.values()]
            for attr in (*obj.attrs.values(), *_attributes(held), *_attributes(obj.data)):
                for slot in ("expr", "start"):
                    e = getattr(attr, slot)
                    if e is not None:
                        deps = frozenset(self.of(e, {}, frame))
                        setattr(attr, slot, dataclasses.replace(e, deps=deps))

    def around(self, i: int | None) -> int | None:
        while i is not None and self.objects[i].kind not in ("group", "instance"):
            i = self.objects[i].parent
        return i

    # What an expression reads.

    def of(self, e, env: dict, frame) -> set:
        """The containers that an expression reads, with the entries that each name in env may
        be, in a frame."""
        if isinstance(e, (tuple, list)):
            return set().union(*(self.of(x, env, frame) for x in e))
        if not isinstance(e, Expr) or e.known:
            return set()
        if e.op == "read":
            i, label, at = e.args
            if label is None:
                return {(i, None)}
            return {(i, label)} | self.attribute(i, label, frame if at == "caller" else at)
        if e.op == "let":
            out = set()
            inner = dict(env)
            for name, x in e.args[0]:
                out |= self.of(x, inner, frame)
                inner[name] = self.entries(x, inner)
            return out | self.of(e.args[1], inner, frame)
        if e.op == "call":
            return self.of(e.args[1:], env, frame) | self.call(e.args[0], e.args[1:], env, frame)
        if e.op == "func":
            # A function whose arguments and caller are not known here.
            return self.function(e.args[0], {n: env.get(n) for n in e.args[1]}, None)
        out = set()
        if e.op == "part" and isinstance(e.args[1], str):
            for i in self.entries_or_candidates(e.args[0], env):
                out |= self.attribute(i, e.args[1], frame)
        if e.op == "anchor":
            at = frame if e.args[3] == "caller" else e.args[3]
            for i in self.entries_or_candidates(e.args[1], env):
                if self.objects[i].kind in SHAPES:
                    out |= self.low.box_deps(i) | self.low.moves(i, at)
        # A built-in function calls the functions that it is given with items of its lists.
        items = self.union(x for x in e.args if not _is_func(x))
        items = items(env) if any(_is_func(x) for x in e.args) else None
        for x in e.args:
            if _is_func(x) and e.op not in ("if", "or?", "list", "apply"):
                out |= self.function(x.args[0], self.params(x, items, env), frame)
            else:
                out |= self.of(x, env, frame)
        return out

    def params(self, f: Expr, items, env: dict) -> dict:
        """The entries that each name of a function may be when a built-in function calls it."""
        names = {p.name: items for p in self.model.functions[f.args[0]].params}
        return {**{n: env.get(n) for n in f.args[1]}, **names}

    def call(self, fid: int, args, env: dict, frame) -> set:
        names = [p.name for p in self.model.functions[fid].params]
        given = {n: self.entries(x, env) for n, x in zip(names, args, strict=False)}
        return self.function(fid, given, frame)

    def function(self, fid: int, env: dict, frame) -> set:
        """The containers that the body of a function reads."""
        key = (fid, tuple(sorted(env.items(), key=lambda kv: kv[0])), frame)
        if key not in self.made:
            # A call inside its own body reads what the body reads.
            self.made[key] = set()
            body = self.model.functions[fid].body
            self.made[key] = self.of(body, env, frame) if body is not None else set()
        return self.made[key]

    def attribute(self, i: int, label: str, frame) -> set:
        """The containers that a read of an attribute of an entry reads."""
        obj = self.objects[i]
        if label in ("name", "doc", "members", "length"):
            return set()
        if obj.kind == "namespace":
            named = (self.objects[m] for m in obj.members)
            return {
                (m, None)
                for m, field in zip(obj.members, named, strict=True)
                if field.kind == "variable" and field.name == f"{obj.name}.{label}"
            }
        if obj.kind not in SHAPES:
            return {(i, label)} if label in obj.attrs else set()
        if label == "shift" and "shift-x" in obj.attrs:
            return {(i, "shift-x"), (i, "shift-y")}
        if label == "pos" and obj.data.get("fixed-size"):
            return {(i, "shift-x"), (i, "shift-y")} | self.low.moves(i, frame)
        if label in obj.attrs:
            out = {(i, label)}
        elif label in ("pos", "x", "y") and obj.kind in PLACED_BY:
            out = {(i, a) for a in PLACED_BY[obj.kind]}
        elif label == "pos" and "x" in obj.attrs:
            out = {(i, "x"), (i, "y")}
        else:
            # A spread, or a part of a shape of a motif.
            return set().union(*(self.attribute(m, label, frame) for m in obj.members))
        placed = label in POSITIONS or label in PLACED_BY.get(obj.kind, ())
        return out | self.low.moves(i, frame) if placed else out

    # The entries that an expression may be, or None where they are not known.

    def entries_or_candidates(self, e, env: dict):
        found = self.entries(e, env)
        if found is not None:
            return found
        t = _core(e.type)
        if t not in self.candidates:
            self.candidates[t] = frozenset(
                i
                for i, obj in enumerate(self.objects)
                if obj.kind != "variable" and self.low.may_be(i, t)
            )
        return self.candidates[t]

    def union(self, es):
        es = [x for x in es if isinstance(x, Expr)]

        def of(env: dict):
            out: frozenset = NOTHING
            for x in es:
                found = self.entries(x, env)
                if found is None:
                    return None
                out |= found
            return out

        return of

    def entries(self, e, env: dict) -> frozenset | None:
        """The entries that a value may be, or that a list may hold, or None."""
        if e.known:
            return _refs(e.value)
        if _core(e.type) in VALUES:
            return NOTHING
        match e.op:
            case "obj":
                return frozenset((e.args[0],))
            case "local":
                return env.get(e.args[0])
            case "read":
                return self.container(e.args[0], e.args[1])
            case "let":
                inner = dict(env)
                for name, x in e.args[0]:
                    inner[name] = self.entries(x, inner)
                return self.entries(e.args[1], inner)
            case "call":
                names = [p.name for p in self.model.functions[e.args[0]].params]
                given = {n: self.entries(x, env) for n, x in zip(names, e.args[1:], strict=False)}
                return self.result(e.args[0], given)
            case "if":
                return self.union(e.args[1:])(env)
            case "cond":
                return self.union((*(v for _, v in e.args[0]), e.args[1]))(env)
            case "check" | "wrap":
                return self.entries(e.args[0], env)
            case "part":
                return self.part(e, env)
            case "apply" | "func" | "spread":
                return None
        # A built-in function gives only entries that it is given, or that a function gives it.
        found = self.union(x for x in e.args if not _is_func(x))(env)
        for x in e.args:
            if _is_func(x) and found is not None:
                more = self.result(x.args[0], self.params(x, found, env))
                found = None if more is None else found | more
        return found

    def part(self, e: Expr, env: dict) -> frozenset | None:
        whole, key = e.args
        found = self.entries(whole, env)
        if found is None:
            return None
        if isinstance(key, Expr):
            if isinstance(_core(whole.type), old.ListT):
                return found
            # A member of a group chosen by its index or its name.
            return frozenset(m for i in found for m in self.objects[i].members)
        out: frozenset = NOTHING
        for i in found:
            obj = self.objects[i]
            if key == "members":
                out |= frozenset(obj.members)
            elif key == "clip":
                out |= frozenset(x for x in (obj.data.get("clip"),) if x is not None)
            elif key in obj.attrs:
                more = self.container(i, key)
                if more is None:
                    return None
                out |= more
            else:
                names = (key, f"{obj.name}.{key}")
                out |= frozenset(m for m in obj.members if self.objects[m].name in names)
        return out

    def result(self, fid: int, env: dict) -> frozenset | None:
        """The entries that a call of a function may give."""
        key = (fid, tuple(sorted(env.items(), key=lambda kv: kv[0])))
        if key not in self.held:
            # A call inside its own body, whose result is not worked out yet.
            self.held[key] = None
            body = self.model.functions[fid].body
            self.held[key] = self.entries(body, env) if body is not None else NOTHING
        return self.held[key]

    def container(self, i: int, label: str | None) -> frozenset | None:
        """The entries that a container may hold."""
        attr = self.objects[i].attrs.get("value" if label is None else label)
        if attr is None or (i, label) in self.targets:
            return None
        if _core(attr.type) in VALUES:
            return NOTHING
        e = attr.expr if attr.expr is not None else attr.start
        if e is None:
            return _refs(attr.value)
        if (i, label) in self.reading:
            return None
        self.reading.add((i, label))
        try:
            return self.entries(e, {})
        finally:
            self.reading.discard((i, label))


# The types whose values are no entries and hold none.
VALUES = frozenset(
    (old.INT, old.RATIO, old.COMPLEX, old.BOOL, old.STRING, old.COLOR, old.FONT, old.POINT)
) | {old.TRANSFORM, old.Prim("rand-seed")}


def _core(t: old.Type) -> old.Type:
    while isinstance(t, (old.Maybe, old.Refine)):
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return t


def _is_func(x) -> bool:
    return isinstance(x, Expr) and x.op == "func"


def _refs(v) -> frozenset:
    if isinstance(v, ObjRef):
        return frozenset((v.id,))
    if isinstance(v, (list, tuple)):
        return frozenset().union(*(_refs(x) for x in v))
    return NOTHING


def _attributes(x):
    """The containers inside the data of an entry, such as the limits of its guards."""
    if isinstance(x, Attribute):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _attributes(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _attributes(v)

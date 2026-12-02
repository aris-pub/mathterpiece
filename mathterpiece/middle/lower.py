"""The expand, fold and write steps of Rule compile-steps (docs/spec/compiler-runtime.md): the
checked core forms become the world model (mathterpiece/model.py) that the .mtpc writer
(mathterpiece/mtpc.py) writes and the runtime reads.

Each value known when compiling is folded by the evaluator (evaluate.py). This module grows kind by
kind: what it does not lower yet is left out of the model."""

from __future__ import annotations

from fractions import Fraction

from mathterpiece import types as old
from mathterpiece.middle import types as new
from mathterpiece.middle.evaluate import Closure, Evaluator, NotKnown, TooDeep
from mathterpiece.middle.prove import _label, _Prover
from mathterpiece.middle.resolve import Def, Ref, Resolved
from mathterpiece.model import Attribute, Model, Obj
from mathterpiece.nodes import Form, IntLit, Name, Node, NoneLit, RatioLit, RealLit


def lower(resolved: Resolved, prover: _Prover) -> Model:
    return _Lowerer(resolved, prover).run()


def old_type(t: new.Type) -> old.Type:
    """A type of the prove step as a type of the model."""
    if isinstance(t, new.NoRange):
        return old_type(t.base)
    if isinstance(t, new.Unknown):
        return old.REAL
    if isinstance(t, new.Prim):
        return old.PRIMS.get(t.name, old.Prim(t.name))
    if isinstance(t, new.Refined):
        constraints = []
        if t.lo is not None:
            constraints.append((">" if t.lo_open else ">=", _plain(t.lo)))
        if t.hi is not None:
            constraints.append(("<" if t.hi_open else "<=", _plain(t.hi)))
        if t.one_of is not None:
            constraints.append(("one-of", tuple(t.one_of)))
        inner = old_type(t.base)
        if isinstance(inner, old.Maybe):
            return old.Maybe(
                old.Refine(inner.inner, tuple(constraints)) if constraints else inner.inner
            )
        return old.Refine(inner, tuple(constraints)) if constraints else inner
    if isinstance(t, new.ListT):
        return old.ListT(old_type(t.item))
    if isinstance(t, new.FuncT):
        params = tuple(old_type(p) for p in (t.params or ()))
        return old.FuncT(params, old_type(t.result))
    if isinstance(t, new.Union):
        if new.NONE in t.members:
            rest = new.without_none(t)
            return old.Maybe(old_type(rest))
        return old_type(sorted(t.members, key=str)[0])
    if isinstance(t, new.Modular):
        return old.Refine(old_type(t.base), (("wrap", _plain(t.lo), _plain(t.hi)),))
    if isinstance(t, new.Obj):
        if t.kind in old.SHAPES or t.kind in ("shape",):
            return old.ShapeT(t.kind)
        return old.ComponentT(t.kind) if t.kind in COMPONENTS else old.Prim(t.kind)
    return old.REAL


COMPONENTS = frozenset(
    """canvas readout display slider range-slider dial number-field text-field toggle select
    multi-select button play stepper""".split()
)


def _plain(x):
    if isinstance(x, Fraction) and x.denominator == 1:
        return int(x)
    return x


class _Lowerer:
    def __init__(self, resolved: Resolved, prover: _Prover):
        self.resolved = resolved
        self.prover = prover
        self.model = Model()
        self.ids: dict[int, int] = {}
        self.values: dict[int, object] = {}
        functions = {}
        for forms in (*resolved.imported, resolved.forms):
            for f in forms:
                if (
                    _label(f) == "func"
                    or isinstance(f, Form)
                    and _label(f.items[0]) == "type-apply"
                ):
                    if isinstance(f, Form) and len(f.items) > 3 and isinstance(f.items[1], Def):
                        params = [
                            p.items[1].decl if isinstance(p, Form) else p.decl
                            for p in f.items[2].items
                        ]
                        body = [x for x in f.items[3:] if _label(x) != "doc"][0]
                        functions[f.items[1].decl] = (params, body)
        self.evaluator = Evaluator(resolved.decls, functions)

    def run(self) -> Model:
        for f in self.resolved.forms:
            self.item(f, top=True)
        return self.model

    def add(self, obj: Obj, key: int | None) -> int:
        i = len(self.model.objects)
        self.model.objects.append(obj)
        if key is not None:
            self.ids[key] = i
            if obj.name is not None:
                self.model.names[obj.name] = i
        return i

    def known(self, node: Node):
        try:
            return self.evaluator.evaluate(node, self.values)
        except (NotKnown, TooDeep, RecursionError):
            raise NotKnown from None

    def item(self, node: Node, top: bool = False) -> None:
        if not isinstance(node, Form) or not node.items:
            return
        label = _label(node)
        if label in ("let",):
            for pair in node.items[1].items:
                try:
                    self.values[pair.items[0].decl] = self.known(pair.items[1])
                except NotKnown:
                    pass
            for x in node.items[2:]:
                self.item(x)
            return
        if len(node.items) > 1 and isinstance(node.items[1], Def):
            decl = self.resolved.decls[node.items[1].decl]
            if decl.kind == "variable":
                self.variable(node)
                return
            if label == "scene" or label in old.SHAPES or decl.kind in old.SHAPES:
                self.add(Obj(label or decl.kind, decl.text, old.Prim(label or decl.kind)), decl.key)
            for x in node.items[2:]:
                self.item(x)

    def variable(self, node: Form) -> None:
        name: Def = node.items[1]
        t = self.prover.types.get(name.decl, new.UNKNOWN)
        declared = self.declared_type(node)
        values = [x for x in node.items[2:] if not _condition(x)]
        conditions = [x for x in node.items[2:] if _condition(x)]
        attr = Attribute(old_type(declared))
        if values:
            value = values[0]
            if _label(value) == "free":
                value = value.items[1]
            try:
                attr.value = self.known(value)
                if any(_label(c) == "const" for c in conditions) or not _reads(value):
                    self.values[name.decl] = attr.value
            except NotKnown:
                attr.value = None
        self.add(Obj("variable", name.text, old_type(t), attrs={"value": attr}), name.decl)

    def declared_type(self, node: Form) -> new.Type:
        t = self.prover.type_(node.items[0])
        conditions = [x for x in node.items[2:] if _condition(x) and _label(x) != "doc"]
        return self.prover.refined(t, conditions) if conditions else t


def _condition(x: Node) -> bool:
    label = _label(x)
    if label in (">=", ">", "<=", "<", "length"):
        return len(x.items) == 2
    return label in ("one-of", "const", "doc")


def _reads(node: Node) -> bool:
    """Whether an expression reads a container, and so is bound (Rule variables)."""
    if isinstance(node, Ref):
        return True
    if isinstance(node, Form):
        return (
            any(_reads(x) for x in node.items[1:])
            or isinstance(node.items[0], Form)
            and _reads(node.items[0])
        )
    return False


__all__ = ["lower", "old_type", "Closure", "IntLit", "Name", "NoneLit", "RatioLit", "RealLit"]

"""The expand, fold and write steps of Rule compile-steps (docs/spec/compiler-runtime.md): the
checked core forms become the world model (mathterpiece/model.py) that the .mtpc writer
(mathterpiece/mtpc.py) writes and the runtime reads.

Each expression whose value is known when compiling is folded by the evaluator (evaluate.py) and
written as its value. The model is today's: where the spec's attributes differ from what the
runtime reads, the attributes that the runtime reads are worked out from the spec's (transform and
translate from rotate, scale-x, scale-y, shift-x and shift-y)."""

from __future__ import annotations

import copy
import dataclasses
import math
from fractions import Fraction

from mathterpiece import builtins as old_builtins
from mathterpiece import types as old
from mathterpiece.errors import CompileError
from mathterpiece.middle import deps
from mathterpiece.middle import numbers as num
from mathterpiece.middle import types as new
from mathterpiece.middle.evaluate import (
    CONSTANTS,
    BadColor,
    Closure,
    Evaluator,
    NotKnown,
    TooDeep,
    holds_object,
    wrap,
)
from mathterpiece.middle.prove import (
    COLLECTION_ATTRIBUTES,
    NOT_KNOWN,
    RANGE_ITEMS,
    SHAPE_ATTRIBUTES,
    _is_condition,
    _label,
    _members,
    _Prover,
    _split,
    _strip,
    _substituted,
    _value_is,
    _verdict,
    _walk_nodes,
    signature_type,
)
from mathterpiece.middle.resolve import Decl, Def, Ref, Resolved, _merged
from mathterpiece.middle.signatures import SIGNATURES
from mathterpiece.middle.writers import SELECTS, holds_guards, holds_options
from mathterpiece.middle.writers import SHAPES as WRITER_SHAPES
from mathterpiece.model import (
    Attribute,
    BuiltinRef,
    Expr,
    FuncDef,
    Model,
    MotifDef,
    Obj,
    ObjRef,
    Param,
    VariantDef,
)
from mathterpiece.nodes import NOPOS, ColorLit, Form, IntLit, Name, Node, NoneLit, RealLit, StrLit
from mathterpiece.parse import parse

COMPONENTS = frozenset(
    """canvas readout display slider range-slider dial number-field text-field toggle select
    multi-select button play stepper""".split()
)
SHAPE_KINDS = frozenset(
    """circle rect ellipse line triangle polyline polygon bezier curve arc ring text group
    row column""".split()
)
# The names under which the runtime evaluates the built-in functions that the spec renamed.
RUNTIME_NAMES = {"sorted": "sort", "reversed": "reverse", "tint": "lighten", "shade": "darken"}
# The spec's attributes of a frame, which the runtime reads as transform and translate.
FRAME = ("rotate", "scale-x", "scale-y", "shift-x", "shift-y")
FRAME_DEFAULTS = {"rotate": 0.0, "scale-x": 1.0, "scale-y": 1.0, "shift-x": 0.0, "shift-y": 0.0}
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
RAND_SEED = old.Prim("rand-seed")


def lower(resolved: Resolved, prover: _Prover, written: set | None = None) -> Model:
    return _Lowerer(resolved, prover, written or set()).run()


# The name in the model of each motif and variant, by the key of its declaration, which the
# lowering fills before it writes any type.
TYPE_NAMES: dict[int, str] = {}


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
        if t.length is not None:
            constraints.append(("length", t.length))
        inner = old_type(t.base)
        if isinstance(inner, old.Maybe):
            refined = old.Refine(inner.inner, tuple(constraints)) if constraints else inner.inner
            return old.Maybe(refined)
        return old.Refine(inner, tuple(constraints)) if constraints else inner
    if isinstance(t, new.ListT):
        if t.length is not None:
            # A list of a known length holds the condition (length n) (Rule mtpc-types).
            return old.Refine(old.ListT(old_type(t.item)), (("length", t.length),))
        return old.ListT(old_type(t.item))
    if isinstance(t, new.FuncT):
        params = tuple(old_type(p) for p in (t.params or ()))
        return old.FuncT(params, old_type(t.result))
    if isinstance(t, new.Union):
        if new.NONE in t.members:
            return old.Maybe(old_type(new.without_none(t)))
        shapes = {*SHAPE_ATTRIBUTES, "shape", "motif", "variant"}
        if all(isinstance(m, new.Obj) and m.kind in shapes for m in t.members):
            # A shape of one of several kinds (Rule mtpc-types).
            return old.ShapeT("shape")
        tagged = _tagged(t)
        if tagged is not None:
            return tagged
        # The older .mtpc writes one member for such a union. The new one writes them all.
        ordered = sorted(t.members, key=str)
        first = copy.copy(old_type(ordered[0]))
        object.__setattr__(first, "union", tuple(old_type(m) for m in ordered))
        return first
    if isinstance(t, new.Modular):
        return old.Refine(old_type(t.base), (("wrap", _plain(t.lo), _plain(t.hi)),))
    if isinstance(t, new.Obj):
        if t.kind == "record":
            # A record is held as a namespace object.
            return old.Prim("namespace")
        if t.kind == "interface":
            name = t.key if isinstance(t.key, str) else TYPE_NAMES.get(t.key, "shape")
            return old.Interface(name)
        if t.kind in ("motif", "variant") and t.key in TYPE_NAMES:
            # A shape declared with a motif or a variant has the type that the motif names.
            return old.ShapeT(TYPE_NAMES[t.key])
        if t.kind in old.SHAPES or t.kind == "shape" or t.kind in ("motif", "variant"):
            return old.ShapeT("shape" if t.kind in ("motif", "variant") else t.kind)
        return old.ComponentT(t.kind) if t.kind in COMPONENTS else old.Prim(t.kind)
    return old.REAL


def _tagged(t: new.Union) -> old.Type | None:
    """A union, none left out, as a Tagged type when the runtime holds the values of two of its
    members the same way: a string and a color, or a point and a list of numbers. The lists of the
    union are written as one list of the union of their items when those items are tagged, so that
    each item has its kind (Rule mtpc-types). None when no value needs a tag."""
    members = sorted(t.members, key=str)
    lists = [m for m in members if isinstance(_strip(m), new.ListT)]
    written = [old_type(m) for m in members]
    if len(lists) > 1:
        item = old_type(new.union(*(_strip(m).item for m in lists)))
        if _holds_tags(item):
            written = [old_type(m) for m in members if m not in lists] + [old.ListT(item)]
    kinds = [_kind(w) for w in written]
    alike = {"string", "color"} <= set(kinds) or (
        "point" in kinds
        and any(isinstance(_strip(m), new.ListT) and _may_be_real(_strip(m).item) for m in lists)
    )
    if not alike and not any(_holds_tags(w) for w in written):
        return None
    return written[0] if len(written) == 1 else old.Tagged(tuple(written))


def _may_be_real(t: new.Type) -> bool:
    """Whether a value of t may be a real, as an item of a list that may look like a point."""
    t = _strip(t)
    if isinstance(t, new.Union):
        return any(_may_be_real(m) for m in t.members)
    return isinstance(t, (new.Modular, new.Unknown)) or new._number_rank(t) in (0, 1, 2)


def _kind(t: old.Type) -> str | None:
    """The kind of the values of a member of a Tagged type that the runtime cannot tell from
    others by the value alone, None for every other type."""
    while isinstance(t, old.Refine):
        t = t.base
    if isinstance(t, old.ListT):
        return "list"
    if t in (old.STRING, old.COLOR, old.POINT):
        return t.name
    return None


def _holds_tags(t: old.Type) -> bool:
    """Whether a value of t is written with a tag, or holds one in a list."""
    while isinstance(t, (old.Refine, old.Maybe)):
        t = t.base if isinstance(t, old.Refine) else t.inner
    if isinstance(t, old.ListT):
        return _holds_tags(t.item)
    return isinstance(t, old.Tagged)


def _kinded(v, given: old.Type, t: old.Type):
    """A value known when compiling, of the type given, as a value of the type t: with its kind
    where t is a Tagged type, since a string and a color are both held as a Python str."""
    while isinstance(t, (old.Refine, old.Maybe)):
        t = t.base if isinstance(t, old.Refine) else t.inner
    while isinstance(given, (old.Refine, old.Maybe)):
        given = given.base if isinstance(given, old.Refine) else given.inner
    if v is None or isinstance(v, old.KindedValue):
        return v
    if isinstance(t, old.Tagged):
        kind = _kind(given)
        if kind is None:
            return v
        member = next((m for m in t.members if _kind(m) == kind), None)
        return old.KindedValue(kind, _kinded(v, given, member) if member is not None else v)
    if isinstance(t, old.ListT) and isinstance(given, old.ListT) and isinstance(v, list):
        return [_kinded(x, given.item, t.item) for x in v]
    return v


def _tests(t: new.Type, wanted: new.Type, outside: new.Type) -> list:
    """The tests of (is X T) while drawing, for X of type t and T wanted, with outside the part of t
    outside T. Each lists a kind of value in T that X may hold, with its type in T when that has
    conditions (Rule mtpc-expressions). The runtime tells a list of one type from a list of another
    only by its items, so a list is tested item by item unless every item of every list in t is in
    the item type of T."""
    out_members = list(outside.members) if isinstance(outside, new.Union) else [outside]
    numbers_outside = any(new._number_rank(_strip(m)) is not None for m in out_members)
    lists = [_strip(m) for m in _members(t) if isinstance(_strip(m), new.ListT)]
    items = new.union(*(m.item for m in lists)) if lists else None
    pairs = []
    for m in _members(t):
        for w in _members(wanted):
            if _verdict(m, w) != "out":
                pairs.append((m if new.subtype(_strip(m), _strip(w)) else w, w))
    tests: list = []

    def add(kind, w: new.Type) -> None:
        test = {"test": kind, "type": old_type(w)} if _has_conditions(w) else kind
        if test not in tests:
            tests.append(test)

    for m, w in pairs:
        m = _strip(m)
        rank = new._number_rank(m)
        if rank is not None:
            add("int" if numbers_outside and rank == 0 else "number", w)
        elif m == new.NONE:
            add("none", w)
        elif m == new.BOOL:
            add("bool", w)
        elif m == new.COLOR:
            add("color", w)
        elif m == new.STRING:
            add("string", w)
        elif m == new.POINT:
            add("point", w)
        elif isinstance(m, new.FuncT):
            add("function", w)
        elif isinstance(m, new.ListT):
            item = _strip(w).item if isinstance(_strip(w), new.ListT) else new.UNKNOWN
            point = any(_strip(x) == new.POINT for x in _members(t))
            add(_list_test(items, item, point), w)
        elif isinstance(m, new.Obj) and m.kind in ("motif", "variant") and m.key in TYPE_NAMES:
            add({"of": TYPE_NAMES[m.key]}, w)
        elif isinstance(m, new.Obj) and m.kind in old.SHAPES:
            add({"kind": m.kind}, w)
        else:
            add("object", w)
    return tests


def _list_test(items: new.Type, wanted: new.Type, point: bool) -> object:
    """The test of a list whose items are of type items, to be a list of the type wanted: "list"
    when every such item is in wanted, and otherwise a test of each item. Where X may also be a
    point, which the runtime holds as a list too, each item is tested, since no item of such a list
    is a number (Rule mtpc-types)."""
    if items == new.UNKNOWN or wanted == new.UNKNOWN:
        return "list"
    inside, outside = _split(items, wanted)
    if outside is None and point:
        return {"list": _tests(items, items, new.NONE)}
    if outside is None:
        return "list"
    return {"list": [] if inside is None else _tests(items, wanted, outside)}


def _const_type(t: old.Type) -> old.Type:
    """t with the condition const, which the .mtpc writes on a const container."""
    if isinstance(t, old.Refine):
        return old.Refine(t.base, (*t.constraints, ("const",)), t.name)
    return old.Refine(t, (("const",),))


def _has_conditions(t: new.Type) -> bool:
    if isinstance(t, new.ListT):
        return t.length is not None or _has_conditions(t.item)
    if isinstance(t, new.Union):
        return any(_has_conditions(m) for m in t.members)
    return isinstance(t, new.Refined)


def _plain(x):
    if isinstance(x, Fraction) and x.denominator == 1:
        return int(x)
    return x


def _lit(t: old.Type, v) -> Expr:
    return Expr("lit", t, (), frozenset(), None, True, v)


def _holds_none(t: old.Type) -> bool:
    while isinstance(t, old.Refine):
        t = t.base
    return isinstance(t, old.Maybe) or t == old.NONE


def _deps(*es: Expr) -> frozenset:
    out: frozenset = frozenset()
    for e in es:
        out = out | e.deps
    return out


class _Lowerer:
    def __init__(self, resolved: Resolved, prover: _Prover, written: set):
        self.resolved = resolved
        self.written = written
        # The names built from strings in the copies of a foreach, by their text.
        self.built: dict[str, int] = {}
        # For each variable of a copy of a foreach that may be none, the tests for whether the
        # copy is there (Rule foreach-bounded-length).
        self.below: dict[int, list[Node]] = {}
        # The references that read such a variable from outside its copy, each with the key of
        # the variable.
        self.maybe_absent: dict[int, int] = {}
        # For a motif declared inside a let or a foreach, the values of the names of that copy.
        self.captured: dict[int, dict] = {}
        self.prover = prover
        self.model = Model()
        self.ids: dict[int, int] = {}
        # Inside the body of a motif: the names of its members start with the instance's, and
        # its parameters and variables are read through the instance.
        self.prefix = ""
        self.base_env: dict = {}
        self.fids: dict[int, int] = {}
        self.values: dict[int, object] = {}
        functions = {}
        defaults = {}
        for forms in (*resolved.imported, resolved.forms):
            for f in _nested(forms):
                if self.is_function(f):
                    params = [_param_key(p) for p in f.items[2].items]
                    body = [x for x in f.items[3:] if _label(x) != "doc"][0]
                    functions[f.items[1].decl] = (params, body)
                    defaults[f.items[1].decl] = {
                        **{
                            _param_key(p): (
                                "value",
                                _default_value(prover.types.get(_param_key(p), new.UNKNOWN)),
                            )
                            for p in f.items[2].items
                        },
                        **_param_defaults(f.items[2].items),
                    }
        self.evaluator = Evaluator(resolved.decls, functions, type_name=self.type_name)
        self.evaluator.defaults = defaults
        self.evaluator.modular = self.modular_ends
        self.evaluator.refuses_none = self.prover.refuses_none
        self.evaluator.type_at = self.prover.type_of_node
        self.evaluator.value_is = self.prover.value_is
        self.evaluator.attribute = self.attribute_value
        # The movements and animations declared at the top level, by the keys of their names.
        self.movements: dict[int, Node] = {}
        # The types declared with (type …) as rand-seed, or as another such type.
        self.seed_types: set[int] = set()
        self.motifs: dict[int, Form] = {}
        # The names of the file rand by their keys, and the site of the next random call.
        self.rand_names = {k: t for t, k in resolved.rand.items()}
        self.lazy: dict[int, tuple] = {}
        self.palette_members: dict[tuple, int] = {}
        # The file that declares each name of an imported file, for the names through the file.
        self.file_of: dict[int, str] = {}
        for stem, forms in zip(resolved.stems, resolved.imported, strict=False):
            for f in _nested(forms):
                if isinstance(f, Form) and len(f.items) > 1 and isinstance(f.items[1], Def):
                    self.file_of[f.items[1].decl] = stem
        self.sites = 0
        self.exists_conditions: dict[int, Node] = {}
        for forms in (*resolved.imported, resolved.forms):
            for f in forms:
                for x in _walk_forms(f):
                    if (
                        _label(x) == "exists-when"
                        and len(x.items) == 3
                        and isinstance(x.items[1], Ref)
                    ):
                        self.exists_conditions[x.items[1].decl] = x.items[2]
        self.animations: dict[int, Form] = {}
        self.evaluator.animations = self.animations
        self.evaluator.font_value = self.font_value
        self.frame: int | str | None = None
        # The parameters of motifs and variants that hold const attributes in the shape whose body
        # is written out.
        self.const_keys: set[int] = set()
        self.steps_fids: dict[tuple, int] = {}
        for forms in (*resolved.imported, resolved.forms):
            for f in _nested(forms):
                if _label(f) == "movement" and len(f.items) > 2 and isinstance(f.items[1], Def):
                    self.movements[f.items[1].decl] = Form(
                        (Name(("move",), f.pos), *f.items[2:]), f.pos
                    )
                    if f.items[1].decl in prover.values:
                        # Its duration, known when compiling (Rule movement-duration).
                        self.values[f.items[1].decl] = prover.values[f.items[1].decl]
                if _label(f) == "animation" and len(f.items) > 3 and isinstance(f.items[1], Def):
                    self.animations[f.items[1].decl] = f
                if _label(f) == "motif" and len(f.items) > 2 and isinstance(f.items[1], Def):
                    self.motifs[f.items[1].decl] = f
                if _label(f) == "type" and len(f.items) > 2 and isinstance(f.items[1], Def):
                    base = f.items[2]
                    if (
                        isinstance(base, Name)
                        and base.parts == ("rand-seed",)
                        or (isinstance(base, Ref) and base.decl in self.seed_types)
                    ):
                        self.seed_types.add(f.items[1].decl)
        TYPE_NAMES.clear()
        TYPE_NAMES.update({key: f.items[1].text for key, f in self.motifs.items()})
        TYPE_NAMES.update({k: d.text for k, d in resolved.decls.items() if d.kind == "interface"})

    def is_function(self, f: Node) -> bool:
        return (
            isinstance(f, Form)
            and len(f.items) > 3
            and isinstance(f.items[1], Def)
            and (_label(f) == "func" or _label(f.items[0]) == "type-apply" and _is_func_head(f))
        )

    def type_name(self, node: Node) -> str:
        """The name of the type of an expression, without its conditions, as type-of writes it."""
        t = _strip(self.prover.type_of_node(node))
        if isinstance(t, new.Union):
            rest = sorted(str(m) for m in t.members if m != new.NONE)
            return "|".join(rest + (["none"] if new.NONE in t.members else []))
        return str(t)

    def run(self) -> Model:
        stems = self.resolved.stems or ("",) * len(self.resolved.imported)
        for stem, forms in zip(stems, self.resolved.imported, strict=False):
            self.prefix = f"{stem}." if stem else ""
            for f in forms:
                if self.is_function(f):
                    self.function(f)
                elif _label(f) == "colormap":
                    self.colormap(f)
                elif (
                    self.is_variable(f)
                    or _label(f) in ("record", "font")
                    and isinstance(f.items[1], Def)
                ):
                    # A variable or a palette of a file to import is in the model only when the
                    # source reads it, named through the file, as lib.hs.
                    self.lazy[f.items[1].decl] = (f, self.prefix)
                elif _label(f) in ("let", "foreach"):
                    self.item(f, None)
        self.prefix = ""
        for f in self.resolved.forms:
            self.item(f, None)
        deps.complete(self)
        self.mark_folded()
        self.mark_canvases()
        for key, attrs in self.prover.interfaces.items():
            name = key if isinstance(key, str) else TYPE_NAMES.get(key)
            if name is not None:
                self.model.interfaces[name] = {k: old_type(t) for k, t in attrs.items()}
        return self.model

    def mark_folded(self) -> None:
        """Gives const to each container whose value is known when compiling (Rule mtpc-folded):
        one folded from an expression that reads a container, and one that the body of a variant
        sets."""
        for obj in self.model.objects:
            for attr in obj.attrs.values():
                known = not attr.bound and attr.start is None
                if not known or not (attr.folded or attr.fixed):
                    continue
                if not _is_font(attr.type) and not _is_const(attr.type):
                    attr.type = _const_type(attr.type)

    def may_be(self, i: int, t: old.Type) -> bool:
        """Whether entry i, or the namespace that holds it, may be a value of type t."""
        obj = self.model.objects[i]
        if obj.kind == "variable" and obj.parent is not None:
            obj = self.model.objects[obj.parent]
        while isinstance(t, (old.Maybe, old.Refine)):
            t = t.inner if isinstance(t, old.Maybe) else t.base
        if isinstance(t, old.Prim) and t.name in ("namespace", "palette"):
            return obj.kind == "namespace"
        if not isinstance(t, old.ShapeT) or t.name == "shape":
            return True
        if t.name in old.SHAPES:
            return obj.kind == t.name or t.name == "group" and obj.kind in ("row", "column")
        name = obj.of
        for _ in range(100):
            if name is None:
                return False
            if name == t.name:
                return True
            variant = self.model.variants.get(name)
            name = variant.base if variant is not None else None
        return False

    def mark_canvases(self) -> None:
        """Each control's canvases: those that show a shape that depends on a value that the
        control writes. Until such a canvas is ready, the control takes no input (Rule
        mtpc-objects)."""
        objects = self.model.objects

        def closure(deps) -> set:
            seen: set = set()
            todo = list(deps)
            while todo:
                dep = todo.pop()
                if dep in seen:
                    continue
                seen.add(dep)
                obj = objects[dep[0]]
                attr = obj.attrs.get(
                    "value" if dep[1] is None and obj.kind == "variable" else dep[1]
                )
                if attr is not None and attr.bound:
                    todo.extend(attr.deps)
            return seen

        def shown(canvas: int) -> tuple[set, set]:
            ids: set = set()
            deps: set = set()
            todo: list = []
            for item in objects[canvas].data.get("shows", []):
                if isinstance(item, int):
                    todo.append(item)
                elif item.bound:
                    deps |= closure(item.deps)
                    todo.extend(_objects_of(item.expr))
            while todo:
                i = todo.pop()
                if i in ids:
                    continue
                ids.add(i)
                o = objects[i]
                todo.extend(o.members)
                if o.data.get("clip") is not None:
                    todo.append(o.data["clip"])
                for attr in o.attrs.values():
                    if attr.bound:
                        deps |= closure(attr.deps)
            return ids, deps

        def values_of(target: tuple) -> set:
            i, attr = target[:2]
            o = objects[i]
            out = {(i, attr)}
            if attr == "pos":
                out |= {(i, "x"), (i, "y")}
            if attr in ("x", "y"):
                out.add((i, "pos"))
            if o.kind in ("group", "instance") and attr is not None and attr not in o.attrs:
                for m in o.members:
                    out |= values_of((m, attr))
            return out

        canvases = {i: shown(i) for i, o in enumerate(objects) if o.kind == "canvas"}
        for o in objects:
            if o.kind not in CONTROLS_WITH_TARGET and o.kind not in ("button", "play", "stepper"):
                continue
            writes: set = set()
            animation = o.data.get("animation")
            targets = (
                _move_targets(objects[animation].data["steps"]) if animation is not None else []
            )
            for key in ("target", "low", "high"):
                target = o.data.get(key)
                if target is not None and target[0] is not None:
                    targets.append(tuple(target))
            for t in targets:
                if t[0] is not None:
                    writes |= values_of(t)
            found = [
                c
                for c, (ids, deps) in canvases.items()
                if any(w in deps or w[0] in ids for w in writes)
            ]
            if found:
                o.data["canvases"] = found

    def moves(self, i: int, frame) -> set:
        """What a read of an attribute of shape i converts through, from its own frame to the
        frame of the reading expression: the translate and transform of the shape and of its
        containers, the places that a row or a column gives its members, and the x and y of an
        instance (Rule mtpc-frames)."""
        shared = set()
        j = frame if isinstance(frame, int) else None
        while j is not None:
            shared.add(j)
            j = self.model.objects[j].parent
        out: set = set()
        j = i
        while j is not None and j not in shared and self.model.objects[j].kind != "scene":
            obj = self.model.objects[j]
            out |= {(j, "translate"), (j, "transform")}
            parent = obj.parent
            if parent is not None and "layout" in self.model.objects[parent].data:
                out |= self.layout_deps(parent)
            if obj.kind == "instance":
                out |= {(j, "x"), (j, "y")}
            j = parent
        return out

    def layout_deps(self, row: int) -> set:
        """What the places that a row or a column gives its members read: every attribute of its
        members and of what is inside them, at any depth, and the gap and the align of each row
        or column at any depth."""
        obj = self.model.objects[row]
        deps: set = set()
        inside = [*obj.members, *([obj.data["clip"]] if "clip" in obj.data else [])]
        for m in inside:
            member = self.model.objects[m]
            deps |= {(m, a) for a in member.attrs}
            if member.kind in ("group", "instance"):
                deps |= self.layout_deps(m)
        layout = obj.data.get("layout")
        if layout is not None:
            deps |= set(layout["gap"].deps) | set(layout["align"].deps)
        return deps

    def add(self, obj: Obj, key: int | None) -> int:
        i = len(self.model.objects)
        self.model.objects.append(obj)
        if key is not None:
            self.ids[key] = i
        if obj.name is not None:
            # A member of a shape declared with a motif is named through it, as d1.c.
            self.model.names[self.prefix + obj.name] = i
        return i

    def known(self, node: Node, env: dict | None = None):
        node = self.relink(node)
        for key in _refs(node) & self.lazy.keys():
            self.lower_lazy(key)
        if env:
            for x in _refs(node):
                if x in env:
                    raise NotKnown
        try:
            v = self.evaluator.evaluate(node, self.values)
        except (
            NotKnown,
            TooDeep,
            BadColor,
            RecursionError,
            TypeError,
            ValueError,
            ZeroDivisionError,
        ):
            # A call that reads the name of a foreach or a parameter of a motif is not known in
            # the prove step, so it is no compile error when it goes deeper than the call depth
            # limit (Rule call-depth-limit): the runtime computes it.
            raise NotKnown from None
        if holds_object(v):
            # The .mtpc refers to an object by its id, which lowering writes from the expression.
            raise NotKnown
        return v

    def attribute_value(self, node: Form, env: dict, owner: int | None):
        """The value of a read of a const attribute, which the prove step found known when
        compiling (Rule known-when-compiling)."""
        key = self.evaluator.evaluate(node.items[2], env)
        i = self.ids.get(owner) if owner is not None else self.object_id(node.items[1])
        if i is None or not isinstance(key, str):
            raise NotKnown
        if new.has_none(self.prover.type_of_node(node.items[1])):
            raise NotKnown
        return self.attribute_held(i, key)

    def attribute_held(self, i: int, key: str):
        obj = self.model.objects[i]
        kind = "bezier" if obj.kind == "curve" else obj.kind
        if not self.prover.holds_what_is_read(new.Obj(kind), key):
            raise NotKnown
        j: int | None = i
        while j is not None:
            if isinstance(self.model.objects[j].type, old.Maybe):
                # Whether the shape exists is known only while drawing (Rule exists-when).
                raise NotKnown
            j = self.model.objects[j].parent
        attr = obj.attrs.get(key)
        own = key in COLLECTION_ATTRIBUTES["group"] or self.member_named(i, key) is not None
        if obj.kind == "group" and attr is None and not own:
            lack = [not self.has(m, key) for m in obj.members]
            if all(lack):
                raise NotKnown
            # A spread, with none for a member of a kind that has no such attribute (Rule spreads).
            pairs = zip(obj.members, lack, strict=True)
            return [None if lacks else self.attribute_held(m, key) for m, lacks in pairs]
        if attr is None or attr.bound or attr.start is not None:
            raise NotKnown
        if not (attr.folded or attr.fixed or _is_const(attr.type)):
            raise NotKnown
        return attr.value

    def type_of(self, node: Node) -> old.Type:
        return old_type(_strip_ranges(self.prover.type_of_node(node)))

    # Items of bodies.

    def item(self, node: Node, parent: int | None, defaults: dict | None = None) -> None:
        # An expression reads positions in the frame of the innermost collection, or shape
        # declared with a motif, that holds it (Rule mtpc-frames).
        saved = self.frame
        if parent is not None:
            kind = self.model.objects[parent].kind
            self.frame = parent if kind in ("group", "row", "column", "instance") else None
        try:
            self._item(node, parent, defaults)
        finally:
            self.frame = saved

    def _item(self, node: Node, parent: int | None, defaults: dict | None = None) -> None:
        defaults = defaults or {}
        if not isinstance(node, Form) or not node.items:
            return
        label = _label(node)
        if label == "exists-when" and len(node.items) == 3:
            self.exists_when_built(node)
            return
        if label == "let":
            saved = self.base_env
            bound = {}
            keys = [pair.items[0].decl for pair in node.items[1].items]
            before = {k: self.values[k] for k in keys if k in self.values}
            for pair in node.items[1].items:
                try:
                    self.values[pair.items[0].decl] = self.known(pair.items[1])
                except NotKnown:
                    # A binding known only while drawing is held by a variable that the items of
                    # the let read, and one that names entries stands for its expression.
                    e = self.expr(pair.items[1], {})
                    if not _is_object_value(e):
                        e = self.let_variable(pair.items[0], e, parent)
                    bound[pair.items[0].decl] = e
                    self.base_env = {**self.base_env, **bound}
            try:
                for x in node.items[2:]:
                    self.item(x, parent, defaults)
            finally:
                self.base_env = saved
                # The next copy of a foreach around the let builds its names before it reaches the
                # let, so it must not find the values of this copy.
                for k in keys:
                    self.values.pop(k, None)
                self.values.update(before)
            return
        if label == "foreach":
            self.foreach(node, parent, defaults)
            return
        if len(node.items) > 1 and _label(node.items[1]) == "name":
            node = self.instantiate(node)
        if self.is_function(node):
            self.function(node)
            return
        if label == "colormap":
            self.colormap(node)
            return
        if label == "record" and len(node.items) > 1 and isinstance(node.items[1], Def):
            self.record(node, parent)
            return
        if label == "font" and len(node.items) > 1 and isinstance(node.items[1], Def):
            self.font(node, parent)
            return
        if label in WRITER_KINDS and not (len(node.items) > 1 and isinstance(node.items[1], Def)):
            self.writer(node, label, None)
            return
        kind = _shape_kind(node)
        if label == "scene":
            self.scene(node)
            return
        if label == "formula":
            self.formula(node)
            return
        if kind is not None:
            self.shape(node, kind, parent, defaults)
            return
        node = self.relink(node)
        motif = self.motif_of(node)
        if motif is not None:
            self.instance(node, motif, parent, defaults)
            return
        if label in ("motif", "variant") and len(node.items) > 2 and isinstance(node.items[1], Def):
            self.motifs[node.items[1].decl] = node
            self.captured[node.items[1].decl] = dict(self.values)
            return
        if label == "animation" and len(node.items) > 3 and isinstance(node.items[1], Def):
            # An animation of a copy of a foreach or of the body of a let, under the name built
            # for it.
            params = {_param_key(x) for x in node.items[2].items}
            saved = {k: self.values.pop(k) for k in params if k in self.values}
            self.animations[node.items[1].decl] = self.with_values(node)
            self.values.update(saved)
            return
        if label in ("motif", "variant", "animation", "type", "interface", "import", "doc"):
            return
        if len(node.items) > 1 and isinstance(node.items[1], Def):
            decl = self.resolved.decls[node.items[1].decl]
            if decl.kind == "variable":
                self.variable(node, parent)
                return
            if label in ("canvas", "readout", "display"):
                self.view(node, label)
                return
            if label in WRITER_KINDS:
                self.writer(node, label, None)
                return
            if label == "movement":
                # A movement of a copy of a foreach or of the body of a let, under the name
                # built for it, whose duration is known when compiling.
                move = Form((Name(("move",), node.pos), *node.items[2:]), node.pos)
                self.movements[node.items[1].decl] = move
                name = node.items[1].text
                self.model.movements[node.items[1].decl] = {
                    "name": name,
                    "full-name": self.prefix + name,
                    "at": len(self.model.objects),
                    "tree": self.again(self.movement, move, {}),
                }
                try:
                    self.values[node.items[1].decl] = self.known(move)
                except NotKnown:
                    pass
                return
            for x in node.items[2:]:
                self.item(x, parent)

    def let_variable(self, name: Def, e: Expr, parent: int | None) -> Expr:
        """The variable that holds the value of a binding of a let whose body holds
        declarations, and a read of it (Rule mtpc-variable-entries)."""
        obj = Obj("variable", None, e.type, attrs={"value": Attribute(e.type, None, e)})
        obj.data["let"] = f"{name.text}#{name.decl}"
        obj.parent = parent
        i = self.add(obj, None)
        return Expr("read", e.type, (i, None, None), frozenset({(i, None)}), e.range)

    def foreach(self, node: Form, parent: int | None, defaults: dict | None = None) -> None:
        """Each copy of a foreach over a list or a count known when compiling, in order (Rule
        foreach-copies)."""
        name: Def = node.items[1]
        bound = None
        try:
            over = self.known(node.items[2])
        except NotKnown:
            listed = self.expr(node.items[2], {})
            if listed.op == "list" and all(
                isinstance(x, Expr) and x.op == "obj" for x in listed.args
            ):
                # A list of objects known when compiling, as the members of a group: one copy for
                # each object, which names it (Rule foreach-copies).
                for item in listed.args:
                    saved = self.base_env
                    self.base_env = {**saved, name.decl: item}
                    try:
                        for x in node.items[3:]:
                            self.item(self.instantiate(x), parent, defaults)
                    finally:
                        self.base_env = saved
                return
            whole = new.without_none(self.prover.type_of_node(node.items[2]))
            if isinstance(whole, new.ListT) and whole.length is not None:
                # A list of a known length whose items are known only while drawing: one copy
                # for each item, which reads the item (Rule foreach-copies).
                for k in range(whole.length):
                    item = Form(
                        (Name((".",), node.pos), node.items[2], IntLit(k, node.pos)), node.pos
                    )
                    saved = self.base_env
                    self.base_env = {**saved, name.decl: self.expr(item, {})}
                    try:
                        for x in node.items[3:]:
                            self.item(self.instantiate(x), parent, defaults)
                    finally:
                        self.base_env = saved
                return
            if isinstance(whole, new.ListT):
                self.bounded_list(node, parent, defaults)
                return
            # A count known only while drawing makes as many copies as its upper bound, and
            # copy k is none while k is not below the count (Rule foreach-bounded-length).
            r = self.prover_range(node.items[2])
            if r is None:
                return
            over, bound = min(int(r[1]), RANGE_ITEMS), node.items[2]
        items = list(range(over)) if isinstance(over, int) and not isinstance(over, bool) else over
        if not isinstance(items, list):
            return
        for k, v in enumerate(items):
            self.values[name.decl] = v
            first = len(self.model.objects)
            for x in node.items[3:]:
                self.item(self.instantiate(x), parent, defaults)
            if bound is not None:
                self.exists_below(first, k, bound, parent)
        self.values.pop(name.decl, None)

    def bounded_list(self, node: Form, parent: int | None, defaults: dict | None) -> None:
        """A foreach over a list whose length is known only while drawing: as many copies as the
        upper bound of the length, copy k none while k is not below the length (Rule
        foreach-bounded-length). An item of a range whose start and gap are known is known in
        each copy, and any other item is read while drawing."""
        name: Def = node.items[1]
        listed = node.items[2]
        bound, start, gap = self.prover.list_bound(listed, self.known_or_not)
        if bound is None:
            # The prove step has proved a bound for each foreach that needs one.
            return
        count = Form((Name((".",), listed.pos), listed, StrLit("length", listed.pos)), listed.pos)
        for k in range(bound):
            first = len(self.model.objects)
            saved = self.base_env
            if start is not None:
                self.values[name.decl] = num.add(start, num.mul(gap, k))
            else:
                item = Form((Name((".",), node.pos), listed, IntLit(k, node.pos)), node.pos)
                self.base_env = {**saved, name.decl: self.expr(item, {})}
            try:
                for x in node.items[3:]:
                    self.item(self.instantiate(x), parent, defaults)
            finally:
                self.base_env = saved
            self.exists_below(first, k, count, parent)
        self.values.pop(name.decl, None)

    def known_or_not(self, node: Node):
        try:
            return self.known(node)
        except NotKnown:
            return NOT_KNOWN

    def object_named(self, text: str) -> int | None:
        """The object that a name built from values names: one of the shape declared with the
        motif whose body is written out, or one of the scopes around the motif (Rule scopes)."""
        for prefix in dict.fromkeys((self.prefix, "")):
            if prefix + text in self.model.names:
                return self.model.names[prefix + text]
        return None

    def with_values(self, node: Node) -> Node:
        """The node with each name of a let or a foreach whose number is known here written as
        that number, so that it keeps the value of its copy where it is used later."""
        if isinstance(node, Ref):
            d = self.resolved.decls.get(node.decl)
            v = self.values.get(node.decl)
            if d is not None and d.kind == "binding" and type(v) in (int, float):
                return IntLit(v, node.pos) if isinstance(v, int) else RealLit(v, node.pos)
            return node
        if isinstance(node, Form):
            items = tuple(self.with_values(x) for x in node.items)
            return Form(items, node.pos) if items != node.items else node
        return node

    def membership(self, node: Form, env: dict) -> Expr:
        """(is X T): a bool known when compiling where the type of X lies wholly inside or wholly
        outside T, and otherwise a test of the value while drawing (Rule membership). The test
        lists the kinds of value that are in T, among those that X may hold, each with its type
        in T when that has conditions."""
        t = self.prover.type_of_node(node.items[1])
        wanted = self.prover.type_(node.items[2])
        e = self.expr(node.items[1], env)
        inside, outside = _split(t, wanted, e.value if e.known else None)
        if outside is None or inside is None:
            return _lit(old.BOOL, outside is None)
        told = _value_is(e.value, t, wanted) if e.known else None
        if told is not None:
            return _lit(old.BOOL, told)
        tests = _tests(t, wanted, outside)
        return Expr("is", old.BOOL, (e, tuple(tests), old_type(wanted)), e.deps)

    def exists_when_built(self, node: Form) -> None:
        """The exists-when of a shape whose name a copy of a foreach built from a string, which
        the scan of the source before the copies could not find (Rule exists-when)."""
        target = node.items[1]
        key = None
        if isinstance(target, Name) and len(target.parts) == 1:
            key = self.built.get(target.parts[0])
        elif isinstance(target, Ref) and target.decl not in self.exists_conditions:
            key = target.decl
        i = self.ids.get(key) if key is not None else None
        if i is None:
            return
        obj = self.model.objects[i]
        here = self.attribute(node.items[2], old.BOOL)
        old_exists = obj.attrs.get("exists")
        if old_exists is not None and (old_exists.bound or old_exists.value is not True):
            other = old_exists.expr or _lit(old.BOOL, old_exists.value)
            mine = here.expr or _lit(old.BOOL, here.value)
            here = Attribute(
                old.BOOL, None, Expr("and", old.BOOL, (mine, other), _deps(mine, other))
            )
        obj.attrs["exists"] = here
        if not isinstance(obj.type, old.Maybe):
            obj.type = old.Maybe(obj.type)

    def exists_below(self, first: int, k: int, count: Node, parent: int | None) -> None:
        """The shapes of copy k of a bounded foreach exist while k is below the count."""
        test = Form((self.builtin_ref("<"), IntLit(k, count.pos), count), count.pos)
        for i in range(first, len(self.model.objects)):
            obj = self.model.objects[i]
            if obj.kind == "variable":
                self.below.setdefault(i, []).append(test)
            if obj.parent != parent and obj.kind != "variable":
                continue
            # The page writes nothing to an object of a copy that does not exist, so that the
            # copy holds what it had when it comes back (Rules foreach-bounded-length and
            # movement-arguments). An exists-when does not stop a write.
            obj.data["copy-exists"] = self.both(test, obj.data.get("copy-exists"))
            if obj.kind == "variable":
                continue
            obj.attrs["exists"] = self.both(test, obj.attrs.get("exists"))
            obj.type = old.Maybe(obj.type) if not isinstance(obj.type, old.Maybe) else obj.type

    def both(self, test: Node, other: Attribute | None) -> Attribute:
        """The attribute that holds while test holds and other does too."""
        here = self.attribute(test, old.BOOL)
        if other is None or not (other.bound or other.value is not True):
            return here
        was = other.expr or _lit(old.BOOL, other.value)
        return Attribute(
            old.BOOL, None, Expr("and", old.BOOL, (here.expr, was), _deps(here.expr, was))
        )

    def written_name(self, text: str, node: Form) -> Name:
        """The name that a (name S) spells, with the type that the prove step found for it."""
        built = Name((text,), node.pos)
        self.prover.name_types[id(built)] = (built, self.prover.type_of_node(node))
        return built

    def instantiate(self, node: Node) -> Node:
        """A copy of a form of a foreach, with each (name S) known for this copy written as the
        name that S spells (Rule names-from-values)."""
        if isinstance(node, Form) and node.items:
            if _label(node) == "name" and len(node.items) == 2:
                s = node.items[1]
                try:
                    text = self.known_or_not(s)
                    if text is NOT_KNOWN:
                        # The name of a shape is known when compiling, as p.name in a foreach.
                        text = self.known(self.with_known_parts(s, None))
                    return self.written_name(text, node)
                except NotKnown:
                    return node
            items = [self.instantiate(x) for x in node.items]
            if (
                _label(node) == "."
                and len(items) == 3
                and isinstance(items[2], Name)
                and len(items[2].parts) == 1
            ):
                # The part of a name built from a string, which the resolve step left as a name.
                items[2] = StrLit(items[2].parts[0], items[2].pos)
            if (
                len(items) > 1
                and isinstance(items[1], Name)
                and self.prover.declares_built_name(node)
            ):
                # (name S) where a declaration's name goes declares the name that S spells, as a
                # declaration of its own in each copy.
                items[1] = self.built_name(items[1].parts[0], node)
            if all(a is b for a, b in zip(items, node.items, strict=True)):
                return node
            return Form(tuple(items), node.pos)
        return node

    def built_name(self, text: str, form: Form) -> Def:
        key = max(self.resolved.decls) + 1
        head = form.items[0]
        kind = (
            "variable"
            if self.prover.is_type_node(head) and _shape_kind(form) is None
            else (_shape_kind(form) or _label(form) or "instance")
        )
        self.resolved.decls[key] = Decl(key, text, kind, form.pos)
        self.built[text] = key
        proved = self.prover.built_keys.get(id(form))
        if proved is not None:
            self.prover.types[key] = self.prover.types.get(proved[1], new.UNKNOWN)
        return Def(text, key, form.pos)

    def variable(self, node: Form, parent: int | None) -> None:
        name: Def = node.items[1]
        declared = self.declared_type(node)
        if isinstance(declared, new.ListT) and declared.item == new.UNKNOWN:
            # list with no item type takes the type of its value (Rule type-forms).
            values = [x for x in node.items[2:] if not _is_condition(x)]
            have = new.without_none(self.prover.type_of_node(values[0])) if values else None
            if isinstance(have, new.ListT):
                declared = new.ListT(_strip_ranges(have.item))
        named = self.named_type(node.items[0], declared)
        values = [x for x in node.items[2:] if not _is_condition(x)]
        conditions = [x for x in node.items[2:] if _is_condition(x)]
        attr = Attribute(named or old_type(declared))
        if _label(node) == "rand-seed" or (
            isinstance(node.items[0], Ref) and node.items[0].decl in self.seed_types
        ):
            # The prove step reads rand-seed as int, and the .mtpc writes it as its own type, so
            # that a random value can be checked to read a seed (Rule mtpc-random-values).
            attr.type = _as_seed(attr.type)
        const = any(_label(c) == "const" for c in conditions)
        if values:
            value = values[0]
            starting = _label(value) == "free"
            if starting:
                value = value.items[1]
            try:
                attr.value = new.held(self.known(value), declared)
                # A free variable holds its value until a writer writes another, so only a const
                # variable, and a bound one whose inputs are all known, has a known value (Rule
                # variables).
                if const or _reads(value) and not starting:
                    self.values[name.decl] = attr.value
            except NotKnown:
                e = self.expr(value, {})
                if starting:
                    attr.start = e
                elif const and not e.known and not _is_object_value(e):
                    # The runtime computes X once, when the page opens (Rule const-value).
                    attr.start = self.checked(e, value, declared)
                elif e.known or _is_object_value(e):
                    # Known only once the objects are written out, as the members of a group are.
                    attr.value = _object_value(e)
                    if e.known:
                        attr.value = new.held(attr.value, declared)
                        self.values[name.decl] = attr.value
                else:
                    attr.expr = self.checked(e, value, declared)
        else:
            attr.value = _default_value(declared)
        ends = _modular_ends(declared)
        if ends is not None:
            # Rule modular-types: the variable brings the number that it holds into its interval.
            if not attr.bound and attr.value is not None:
                attr.value = wrap(attr.value, *ends)
                if name.decl in self.values:
                    self.values[name.decl] = attr.value
            elif attr.bound and self.prover.modular_ends(values[0]) != ends:
                attr.expr = self.wrapped(attr.expr, ends)
            elif attr.start is not None and self.prover.modular_ends(value) != ends:
                attr.start = self.wrapped(attr.start, ends)
        if (
            values
            and not const
            and not attr.bound
            and _label(values[0]) != "free"
            and (self.reads(values[0]) or self.reads_const(values[0]))
        ):
            attr.folded = True
        if values and attr.value is not None and _holds_tags(attr.type):
            given = old_type(self.prover.type_of_node(value))
            attr.value = _kinded(attr.value, given, attr.type)
        if const and not attr.bound and isinstance(attr.type, old.Refine):
            attr.type = old.Refine(attr.type.base, (*attr.type.constraints, ("const",)))
        elif const and not attr.bound:
            attr.type = old.Refine(attr.type, (("const",),))
        obj = Obj("variable", _text(name), attr.type, attrs={"value": attr})
        doc = _doc(node)
        if doc is not None:
            obj.data["doc"] = doc
        obj.parent = parent
        self.add(obj, name.decl)

    def wrapped(self, e: Expr, ends: tuple) -> Expr:
        """e brought into the interval of a modular type (Rule mtpc-expressions)."""
        if e.known:
            return dataclasses.replace(e, value=wrap(e.value, *ends))
        lo, hi = (_plain(x) for x in ends)
        return Expr("wrap", e.type, (e, lo, hi), e.deps)

    def modular_ends(self, x) -> tuple | None:
        """The ends of the modular type of a sum, or of a parameter by its key."""
        if isinstance(x, int):
            return self.prover.modular_ends(x)
        ends = self.prover.modular_ends(x)
        if ends is None and _label(x) in ("+", "-"):
            ends = _modular_ends(self.prover.type_of_node(x))
        return ends

    def checked(self, e: Expr, node: Node, declared: new.Type) -> Expr:
        """A bound value that the prover cannot count as meeting the conditions of a type that
        includes none, held in a check that makes it none where it breaks them (Rule
        unproved-conditions)."""
        target = new.without_none(declared)
        if not new.has_none(declared) or not isinstance(target, (new.Refined, new.ListT)):
            return e
        if self.prover.meets(self.prover.type_of_node(node), target):
            return e
        kept = old_type(target)
        constraints = kept.constraints if isinstance(kept, old.Refine) else ()
        if not constraints:
            return e
        t = old_type(_strip_ranges(declared))
        return Expr("check", t, (e, tuple(constraints)), e.deps)

    def declared_type(self, node: Form) -> new.Type:
        t = self.prover.type_(node.items[0])
        conditions = [x for x in node.items[2:] if _is_condition(x) and _label(x) != "doc"]
        conditions = self.prover.body_copies(conditions)
        return self.prover.refined(t, conditions) if conditions else t

    def function(self, node: Form) -> int:
        name: Def = node.items[1]
        if name.decl in self.fids:
            return self.fids[name.decl]
        # A function body reads positions in the frame of the expression that calls it (Rule
        # mtpc-frames).
        saved, self.frame = self.frame, "caller"
        try:
            return self._function(node)
        finally:
            self.frame = saved

    def _function(self, node: Form) -> int:
        name: Def = node.items[1]
        t = self.prover.types.get(name.decl, new.UNKNOWN)
        params = []
        env = {}
        for p, pt in zip(node.items[2].items, getattr(t, "params", None) or (), strict=False):
            key = _param_key(p)
            local = f"{self.resolved.decls[key].text}#{key}"
            env[key] = local
            params.append(Param(local, old_type(_strip_ranges(pt))))
        if name.decl not in self.evaluator.functions:
            # A function of a copy of a foreach, under the name built for that copy.
            body_node = [x for x in node.items[3:] if _label(x) != "doc"][0]
            self.evaluator.functions[name.decl] = (
                [_param_key(p) for p in node.items[2].items],
                body_node,
            )
        self.evaluator.captured[name.decl] = dict(self.values)
        fid = len(self.model.functions)
        self.fids[name.decl] = fid
        result = old_type(_strip_ranges(getattr(t, "result", new.UNKNOWN)))
        f = FuncDef(_text(name), tuple(params), result, None, frozenset(), node.pos)
        self.model.functions.append(f)
        self.model.funcs[_text(name)] = fid
        body = [x for x in node.items[3:] if _label(x) != "doc"][0]
        f.body = self.expr(body, env)
        declared = self.prover.bodies.get(name.decl, (None, None, None))[2]
        if declared is not None and new.has_none(declared):
            # A body that may break the conditions of a result type that includes none is none
            # there (Rule unproved-conditions).
            f.body = self.checked(f.body, body, declared)
            self.evaluator.results[name.decl] = new.without_none(declared)
        f.deps = f.body.deps
        return fid

    def font_value(self, node: Form, part_value) -> dict:
        """The value of (font_ …): each part given, or its default (Rule font-parts)."""
        named = _merged("font")["named"]
        given = {_label(x): x for x in node.items[2:] if _label(x)}
        return {
            part: part_value(given[part].items[1])
            if part in given
            else self.default(named[part], "font", part)
            for part in FONT_PARTS
        }

    def font_part(self, part: str, x: Node | None, env: dict) -> Expr:
        """A part of a font as an expression, held in a check where it may break the conditions
        of the part, or its default when x is None (Rules font-parts and unproved-conditions)."""
        spec = _merged("font")["named"][part]
        if x is None:
            return _lit(_attr_type(part, spec), self.default(spec, "font", part))
        return self.checked(self.expr(x, env), x, signature_type(spec["value"]))

    def font_expr(self, parts: list[Expr]) -> Expr:
        """A font made from its family, its style, its weight and its size while drawing."""
        return Expr("font", old.FONT, tuple(parts), _deps(*parts))

    def font_attribute(
        self, node: Form, given: dict, parts: dict, value: dict, parent: int | None
    ) -> Attribute:
        """The value of a font declared with a part known only while drawing (Rule records: each
        part holds its declared value). It is const when every such part is const."""
        named = _merged("font")["named"]
        bound = any(a.expr is not None for a in parts.values())
        exprs = []
        for part in FONT_PARTS:
            a = parts.get(part)
            if a is None or (a.expr is None and a.start is None):
                exprs.append(_lit(_attr_type(part, named[part]), value[part]))
            elif a.expr is not None:
                x = given[part].items[1]
                exprs.append(self.checked(a.expr, x, signature_type(named[part]["value"])))
            elif bound:
                # A const part is computed once, when the page opens (Rule const-value), so it is
                # held in a variable of its own, which the font reads.
                held = Obj("variable", None, a.type, attrs={"value": a})
                held.data["let"] = f"{node.items[1].text}.{part}"
                held.parent = parent
                i = self.add(held, None)
                exprs.append(Expr("read", a.type, (i, None, None), frozenset({(i, None)})))
            else:
                exprs.append(a.start)
        e = self.font_expr(exprs)
        if bound:
            return Attribute(old.FONT, None, e)
        return Attribute(_const_type(old.FONT), None, start=e)

    def font(self, node: Form, parent: int | None) -> None:
        """A font: a record of its family, style, weight and size (Rule font-parts)."""
        named = _merged("font")["named"]
        given = {_label(x): x for x in node.items[2:] if _label(x)}
        value = {}
        links = {}
        for part in FONT_PARTS:
            if part in given:
                x = given[part].items[1]
                value[part] = self.safe_known(x)
                if (
                    _label(x) == "."
                    and isinstance(x.items[1], Ref)
                    and isinstance(x.items[2], StrLit)
                    and x.items[2].value == part
                ):
                    # The same part of another font: the page that restyles that font restyles
                    # this one too.
                    self.lower_lazy(x.items[1].decl)
                    other = self.ids.get(x.items[1].decl)
                    if other is not None and self.model.objects[other].type == old.Prim("font"):
                        links[part] = other
            else:
                value[part] = self.default(named[part], "font", part)
        attr = Attribute(old.Prim("font"), value)
        parts = {p: self.attribute(given[p].items[1], _attr_type(p, named[p])) for p in given}
        if any(a.expr is not None or a.start is not None for a in parts.values()):
            attr = self.font_attribute(node, given, parts, value, parent)
        obj = Obj("variable", node.items[1].text, attr.type, attrs={"value": attr})
        if links:
            obj.data["links"] = links
        obj.parent = parent
        self.add(obj, node.items[1].decl)

    def record(self, node: Form, parent: int | None) -> None:
        """A record, a palette included: each field a variable named through the record, as
        p.a."""
        name = node.items[1]
        saved = self.prefix
        # The record is a namespace object, so that a value that holds it reads its fields, and
        # their tokens, while drawing (Rule mtpc-objects).
        full = f"{saved}{name.text}"
        ns = Obj("namespace", name.text, old.Prim("namespace"))
        ns_id = self.add(ns, name.decl)
        ns.name = full
        self.prefix = f"{full}."
        known: dict = {}
        try:
            for x in node.items[2:]:
                if not (isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def)):
                    continue
                if _label(x) == "record":
                    # A record in a record is a namespace of its own, named through the outer
                    # one, as n.m.
                    self.record(x, ns_id)
                    i = self.ids[x.items[1].decl]
                    ns.members.append(i)
                    self.model.objects[i].parent = ns_id
                    self.palette_members[(name.decl, x.items[1].text)] = i
                    known[x.items[1].text] = self.values.get(x.items[1].decl, {})
                    continue
                self.variable(x, ns_id)
                i = self.ids.get(x.items[1].decl)
                if i is not None:
                    ns.members.append(i)
                    self.model.objects[i].name = f"{full}.{x.items[1].text}"
                    self.palette_members[(name.decl, x.items[1].text)] = i
                    attr = self.model.objects[i].attrs["value"]
                    const = any(_label(c) == "const" for c in x.items[2:])
                    reads = len(x.items) > 2 and any(k in self.ids for k in _refs(x.items[2]))
                    if not attr.bound and attr.start is None and (const or reads):
                        # A const field, and a bound one whose expression is known, are known
                        # when compiling. A writer may change a free one (Rule
                        # known-when-compiling).
                        known[x.items[1].text] = attr.value
        finally:
            self.prefix = saved
        # A record whose fields hold known values is a value known when compiling, so a palette
        # can give the colors of a colormap.
        self.values[name.decl] = known

    def colormap(self, node: Form) -> None:
        """A colormap, as the function from a real to a color that it is (docs/spec/types.md):
        the first color up to the first position, the last color from the last position, and
        between two positions the mix of their colors."""
        name = node.items[1]
        if not isinstance(name, Def) or name.decl in self.fids:
            return
        listed = next((x for x in node.items[2:] if _label(x) not in ("positions", "doc")), None)
        if listed is None:
            return
        if _label(listed) == "list-of":
            # Each color as written, so that a color variable stays a token that the colormap
            # reads while drawing.
            colors = list(listed.items[1:])
        else:
            try:
                colors = [ColorLit(c, node.pos) for c in self.known(listed)]
            except NotKnown:
                return
        given = next((x for x in node.items[2:] if _label(x) == "positions"), None)
        n = len(colors)
        try:
            positions = (
                self.known(given.items[1])
                if given is not None
                else [num.div(k, max(n - 1, 1)) for k in range(n)]
            )
        except NotKnown:
            return
        key = max(self.resolved.decls) + 1
        self.resolved.decls[key] = Decl(key, "at", "binding", node.pos)
        self.prover.types[key] = new.REAL
        at = Ref("at", key, node.pos)

        def call(head, *args):
            return Form((self.builtin_ref(head), *args), node.pos)

        def real(v):
            return RealLit(float(v), node.pos)

        def color(v):
            return v

        body: Node = color(colors[-1])
        for k in range(n - 1, 0, -1):
            p0, p1 = positions[k - 1], positions[k]
            width = num.sub(p1, p0)
            share = (
                call(
                    "min",
                    real(1),
                    call("max", real(0), call("/", call("-", at, real(p0)), real(width))),
                )
                if width
                else real(1)
            )
            mixed = call("mix", color(colors[k - 1]), color(colors[k]), share)
            # Below each position, and not at it, so that at an edge the later color holds.
            body = Form((Name(("if",), node.pos), call("<", at, real(p1)), mixed, body), node.pos)
        body = Form(
            (Name(("if",), node.pos), call("<=", at, real(positions[0])), color(colors[0]), body),
            node.pos,
        )
        self.evaluator.functions[name.decl] = ([key], body)
        fid = len(self.model.functions)
        self.fids[name.decl] = fid
        local = f"at#{key}"
        f = FuncDef(name.text, (Param(local, old.REAL),), old.COLOR, None, frozenset(), node.pos)
        self.model.functions.append(f)
        self.model.funcs[self.prefix + name.text] = fid
        # The body of a function reads in the frame of the expression that calls it (Rule
        # mtpc-frames).
        saved, self.frame = self.frame, "caller"
        try:
            f.body = self.expr(body, {key: local})
        finally:
            self.frame = saved
        f.deps = f.body.deps

    def builtin_ref(self, text: str) -> Ref:
        if not hasattr(self, "_builtins"):
            self._builtins = {
                d.text: d.key for d in self.resolved.decls.values() if d.kind == "builtin"
            }
        if text not in self._builtins:
            # Resolve makes a declaration for a built-in name only where the source uses it.
            key = max(self.resolved.decls) + 1
            self.resolved.decls[key] = Decl(key, text, "builtin", NOPOS)
            self._builtins[text] = key
        return Ref(text, self._builtins[text], NOPOS)

    def scene(self, node: Form) -> None:
        name = node.items[1]
        attrs = {
            "background": Attribute(old.Maybe(old.COLOR), None),
            "transform": Attribute(old.TRANSFORM, IDENTITY),
        }
        i = self.add(Obj("scene", _text(name), old.SCENE, attrs=attrs), _key(name))
        frame = {}
        for x in node.items[2:]:
            label = _label(x)
            if label == "background" and len(x.items) == 2:
                attrs["background"] = self.attribute(x.items[1], old.Maybe(old.COLOR))
            elif label in FRAME and len(x.items) == 2:
                frame[label] = x.items[1]
            elif label == "doc" and self.safe_known(x.items[1]):
                self.model.objects[i].data["doc"] = self.safe_known(x.items[1])
            else:
                self.item(x, i)
        attrs.update(self.frame_attributes(i, _key(name), frame))

    def shape(
        self, node: Form, kind: str, parent: int | None, defaults: dict | None = None
    ) -> None:
        defaults = defaults or {}
        name = node.items[1]
        named = _merged(kind)["named"]
        # The compiled format names a bezier curve (docs/spec/compiled-format.md).
        written = "curve" if kind == "bezier" else kind
        obj = Obj(
            written, _text(name), old.ShapeT(written if kind not in ("row", "column") else "group")
        )
        obj.parent = parent
        i = self.add(obj, _key(name))
        if parent is not None:
            self.model.objects[parent].members.append(i)
        given: dict[str, Node] = {}
        own_defaults: dict = {}
        rest = []
        positional = [x for x in node.items[2:] if not (isinstance(x, Form) and _label(x) in named)]
        for x in node.items[2:]:
            label = _label(x)
            if label in named and len(x.items) >= 2 and label not in ("defaults",):
                given[label] = x
            elif label == "defaults":
                own_defaults = {_label(d): d for d in x.items[1:] if _label(d)}
            else:
                rest.append(x)
        if kind == "text" and positional:
            # A text holds no shapes, so its one positional item is its value, whatever
            # expression it is.
            given["value"] = Form((Name(("value",)), positional[0]))
            rest = [x for x in rest if x is not positional[0]]
        attrs = {}
        frame = {}
        for label, spec in named.items():
            if label in ("doc", "defaults", "clip", "fixed-size", "gap", "align"):
                continue
            if label in FRAME:
                frame[label] = given[label].items[1] if label in given else None
                continue
            if label == "dash":
                if (
                    "dash" not in given
                    and "dash" in defaults
                    and "dash" in default_attributes(kind)
                ):
                    given["dash"] = defaults["dash"]
                attrs["dash"], attrs["dash-offset"] = self.dash(given.get("dash"))
                continue
            t = _attr_type(label, spec)
            if label not in given and label in defaults and label in default_attributes(kind):
                # A default of a group around the shape, the nearest one (Rule
                # collection-defaults).
                given[label] = defaults[label]
            if label in given:
                attrs[label] = self.attribute(given[label].items[1], t)
                if attrs[label].expr is not None and "value" in spec:
                    # An attribute that may break its conditions is none there when its type
                    # includes none, and makes a shape declared H|none none (Rule
                    # unproved-conditions).
                    sig_t = signature_type(spec["value"])
                    if _nullable(node):
                        sig_t = new.union(sig_t, new.NONE)
                    attrs[label].expr = self.checked(
                        attrs[label].expr, given[label].items[1], sig_t
                    )
            else:
                attrs[label] = Attribute(t, self.default(spec, kind, label))
            if label == "face":
                attrs["font"] = attrs.pop("face")
        if _nullable(node):
            # A shape declared H|none exists while the condition of its exists-when holds, and
            # always when it has none (Rule exists-when).
            cond = self.exists_conditions.get(_key(name))
            attrs["exists"] = (
                self.attribute(cond, old.BOOL) if cond is not None else Attribute(old.BOOL, True)
            )
        if kind == "text":
            attrs["value"] = (
                self.attribute(given["value"].items[1], old.STRING)
                if "value" in given
                else Attribute(old.STRING, "")
            )
        if kind in ("group", "row", "column"):
            attrs = {k: v for k, v in attrs.items() if k == "exists"}
        if kind in ("row", "column"):
            # The runtime places the members of a row or a column: it is a group with a layout.
            obj.kind = "group"
            layout = {"axis": kind}
            for label in ("gap", "align"):
                t = _attr_type(label, named[label])
                attrs[label] = (
                    self.attribute(given[label].items[1], t)
                    if label in given
                    else Attribute(t, self.default(named[label], kind, label))
                )
                # gap and align are attributes of the row, which reads and writes reach, so the
                # layout reads them from there (Rule collection-signatures).
                layout[label] = Attribute(
                    t, None, Expr("read", t, (i, label, None), frozenset({(i, label)}))
                )
            obj.data["layout"] = layout
        attrs.update(self.frame_attributes(i, _key(name), frame))
        obj.attrs = attrs
        if "clip" in given and not isinstance(given["clip"].items[1], NoneLit):
            self.clip(given["clip"], i)
        fixed = given.get("fixed-size")
        if fixed is None and kind in ("group", "row", "column"):
            # A (defaults (fixed-size B)) around the group (Rule collection-defaults).
            fixed = defaults.get("fixed-size")
        if fixed is not None and self.safe_known(fixed.items[1]) is True:
            # The runtime draws a fixed-size group in pixels (Rule fixed-size-groups).
            obj.data["fixed-size"] = True
        doc = _doc(node)
        if doc is not None:
            obj.data["doc"] = doc
        inner_defaults = {**defaults, **own_defaults}
        for x in rest:
            if isinstance(x, Form):
                self.item(x, i, inner_defaults)

    def clip(self, node: Form, i: int) -> None:
        """The shape of a (clip …): in the frame of the collection, and not a member (Rule
        clips)."""
        shape = node.items[1]
        kind = _shape_kind(shape)
        if kind is None:
            return
        j = len(self.model.objects)
        saved, self.frame = self.frame, i
        try:
            self.shape(shape, kind, i)
        finally:
            self.frame = saved
        self.model.objects[i].members.remove(j)
        self.model.objects[i].data["clip"] = j
        self.model.objects[j].data["clips"] = i

    def dash(self, node: Form | None) -> tuple[Attribute, Attribute]:
        """The lengths of a dash and its offset, which the runtime reads as two attributes."""
        lengths_type = old.ListT(old.Refine(old.REAL, ((">=", 0),)))
        if node is None:
            return Attribute(lengths_type, []), Attribute(old.REAL, 0)
        lengths = self.attribute(node.items[1], lengths_type)
        offset = (
            self.attribute(node.items[2], old.REAL)
            if len(node.items) > 2
            else Attribute(old.REAL, 0)
        )
        return lengths, offset

    @staticmethod
    def default(spec: dict, kind: str, label: str):
        text = spec.get("default")
        if text is None:
            return 0 if label in ("x", "y") else None
        if text == "(font_)":
            # A font with no name, of the defaults of a font (Rule font-parts).
            return _default_font()
        try:
            (form,) = parse(f"(f {text})")
        except Exception:
            return None
        from mathterpiece.middle.rewrite import rewrite

        (form,) = rewrite((form,))
        try:
            builtin = {-1: Decl(-1, "", "builtin")}
            return Evaluator(builtin, {}).evaluate(_builtin_refs(form.items[1]), {})
        except Exception:
            return None

    def attribute(self, node: Node, t: old.Type) -> Attribute:
        if _label(node) == "const" and len(node.items) == 2:
            held = _const_type(t)
            try:
                return Attribute(held, self.known(node.items[1]))
            except NotKnown:
                e = self.expr(node.items[1], {})
                if e.known or _is_object_value(e):
                    return Attribute(held, _object_value(e))
                # The runtime computes X once, when the page opens (Rule const-value).
                return Attribute(held, None, start=e)
        starting = _label(node) == "free"
        if starting:
            node = node.items[1]
        try:
            v = self.known(node)
            core = t
            while isinstance(core, (old.Maybe, old.Refine)):
                core = core.inner if isinstance(core, old.Maybe) else core.base
            if isinstance(v, dict) and core != old.FONT:
                # A record stays the namespace object whose fields it reads. A font is a value.
                raise NotKnown
            folded = self.reads(node) or self.reads_const(node)
            if _holds_tags(t):
                v = _kinded(v, old_type(self.prover.type_of_node(node)), t)
            return Attribute(t, v, folded=not starting and folded)
        except NotKnown:
            e = self.expr(node, {})
            if (e.known or _is_object_value(e)) and not starting:
                # Known only once the objects are written out, as the members of a group are.
                return Attribute(t, _object_value(e), folded=self.reads(node))
            return Attribute(t, None, start=e) if starting else Attribute(t, None, e)

    def reads(self, node: Node) -> bool:
        """Whether an expression reads a variable or a shape, which makes a container bound
        (Rule variables), as the check of the writers counts it."""
        if isinstance(node, Ref):
            d = self.resolved.decls.get(node.decl)
            return d is not None and d.kind in ("variable", "instance", *WRITER_SHAPES)
        if not isinstance(node, Form):
            return False
        items = node.items
        if _label(node) == "if" and len(items) == 4:
            test = self.known_or_not(items[1])
            if isinstance(test, bool):
                # The other branch is not evaluated (Rule known-condition-takes-one-branch).
                items = (items[1], items[2] if test else items[3])
        return any(self.reads(x) for x in items)

    def reads_const(self, node: Node, seen: frozenset = frozenset()) -> bool:
        """Whether an expression reads a built-in constant, or a parameter of a motif that holds a
        const attribute, or calls a function that reads one or a container, so that a known value
        of it is const (Rule variables)."""
        for x in _walk_nodes(node):
            if isinstance(x, Ref):
                d = self.resolved.decls.get(x.decl)
                if x.decl in self.const_keys:
                    return True
                if d is not None and d.kind == "builtin" and x.text in CONSTANTS:
                    return True
                if x.decl in self.evaluator.functions and x.decl not in seen:
                    body = self.evaluator.functions[x.decl][1]
                    if self.reads(body) or self.reads_const(body, seen | {x.decl}):
                        return True
        return False

    def frame_attributes(self, i: int, key: int | None, frame: dict) -> dict:
        """The frame attributes of a shape, a group or the scene (Rule frames), and the translate
        and transform that the runtime draws with, which read them wherever one of them is not
        known when compiling or is written."""
        written = {label for label in FRAME if ("a", key, label) in self.written}
        out = {}
        for label in FRAME:
            node = frame.get(label)
            out[label] = (
                self.attribute(node, old.REAL)
                if node is not None
                else Attribute(old.REAL, FRAME_DEFAULTS[label])
            )

        def read(label: str, t=old.REAL) -> Expr:
            return Expr("read", t, (i, label, self.frame), frozenset({(i, label)}))

        def drawn(label: str) -> bool:
            return out[label].bound or out[label].start is not None or label in written

        if any(drawn(label) for label in ("shift-x", "shift-y")):
            xy = (read("shift-x"), read("shift-y"))
            out["translate"] = Attribute(old.POINT, None, Expr("list", old.POINT, xy, _deps(*xy)))
        else:
            out["translate"] = Attribute(
                old.POINT, (float(out["shift-x"].value), float(out["shift-y"].value))
            )
        turns = ("rotate", "scale-x", "scale-y")
        if any(drawn(label) for label in turns):
            r, sx, sy = (read(label) for label in turns)
            scale = Expr("scale", old.TRANSFORM, (sx, sy), _deps(sx, sy))
            rotate = Expr("rotate", old.TRANSFORM, (r,), r.deps)
            out["transform"] = Attribute(
                old.TRANSFORM,
                None,
                Expr("transform", old.TRANSFORM, (scale, rotate), _deps(r, sx, sy)),
            )
        else:
            out["transform"] = self.transform(frame)
        return out

    def transform(self, frame: dict) -> Attribute:
        """The transform that the runtime reads, from the spec's rotate, scale-x and scale-y."""
        nodes = [frame.get("rotate"), frame.get("scale-x"), frame.get("scale-y")]
        if all(n is None for n in nodes):
            return Attribute(old.TRANSFORM, IDENTITY)
        try:
            r, sx, sy = (
                0 if n is None else self.known(n) for n, d in zip(nodes, (0, 1, 1), strict=True)
            )
            r = 0 if nodes[0] is None else r
            sx = 1 if nodes[1] is None else sx
            sy = 1 if nodes[2] is None else sy
            matrix = old_builtins.compose((sx, 0, 0, sy, 0, 0), old_builtins._rotate(float(r)))
            return Attribute(old.TRANSFORM, tuple(float(v) for v in matrix))
        except NotKnown:
            parts = [
                self.expr(n, {}) if n is not None else _lit(old.REAL, d)
                for n, d in zip(nodes, (0, 1, 1), strict=True)
            ]
            scale = Expr("scale", old.TRANSFORM, (parts[1], parts[2]), _deps(*parts))
            rotate = Expr("rotate", old.TRANSFORM, (parts[0],), _deps(*parts))
            return Attribute(
                old.TRANSFORM,
                None,
                Expr("transform", old.TRANSFORM, (scale, rotate), _deps(*parts)),
            )

    def canvas_transform(self, frame: dict, i: int, attrs: dict) -> Attribute:
        """The transform of a canvas from its frame: scale, then rotate, then shift (Rule
        frames)."""
        turned = self.transform(frame)
        shift = self.translate(frame)
        if not turned.bound and not shift.bound:
            dx, dy = shift.value
            m = old_builtins.compose(tuple(turned.value), (1, 0, 0, 1, dx, dy))
            return Attribute(old.TRANSFORM, tuple(float(v) for v in m))
        unknown = [_label(x) == "const" for x in frame.values() if self.safe_known(x) is None]
        if any(unknown) and not all(unknown):
            # A const part is computed once, when the page opens, and a bound part each time
            # that it changes (Rule const-value). So each part is an attribute of the canvas,
            # and the transform reads those attributes.
            parts = self.frame_attributes(i, None, frame)
            attrs.update({label: parts[label] for label in FRAME})
            turned, shift = parts["transform"], parts["translate"]
        a = turned.expr if turned.bound else _lit(old.TRANSFORM, turned.value)
        b = shift.expr if shift.bound else _lit(old.POINT, shift.value)
        xs = [Expr("part", old.REAL, (b, _lit(old.INT, k)), b.deps) for k in (0, 1)]
        moved = Expr("translate", old.TRANSFORM, tuple(xs), _deps(*xs))
        e = Expr("transform", old.TRANSFORM, (a, moved), _deps(a, moved))
        if all(_label(x) == "const" or self.safe_known(x) is not None for x in frame.values()):
            # The runtime computes each X once, when the page opens (Rule const-value).
            return Attribute(_const_type(old.TRANSFORM), None, start=e)
        return Attribute(old.TRANSFORM, None, e)

    def translate(self, frame: dict) -> Attribute:
        nodes = [frame.get("shift-x"), frame.get("shift-y")]
        if all(n is None for n in nodes):
            return Attribute(old.POINT, (0.0, 0.0))
        try:
            xy = tuple(float(self.known(n)) if n is not None else 0.0 for n in nodes)
            return Attribute(old.POINT, xy)
        except NotKnown:
            parts = [self.expr(n, {}) if n is not None else _lit(old.REAL, 0.0) for n in nodes]
            return Attribute(old.POINT, None, Expr("list", old.POINT, tuple(parts), _deps(*parts)))

    def view(self, node: Form, kind: str) -> None:
        name = node.items[1]
        if kind == "canvas":
            # A canvas neither pans nor zooms unless it says so, and (zoom LO HI) is the only
            # form of zoom (the author, 2026-11-18, mtp-ff0r).
            attrs = {
                "pan": Attribute(old.BOOL, False),
                "transform": Attribute(old.TRANSFORM, IDENTITY),
                "zoom": Attribute(old.BOOL, False),
                "zoom-max": Attribute(old.Refine(old.REAL, (("const",),)), 1),
                "zoom-min": Attribute(old.Refine(old.REAL, (("const",),)), 1),
            }
        else:
            attrs = {}
        obj = Obj(kind, _text(name), old.ComponentT(kind), access="page", attrs=attrs)
        i = self.add(obj, _key(name))
        shows = []
        box = {}
        frame: dict = {}
        listeners = []
        for x in node.items[2:]:
            label = _label(x)
            if label in WRITER_KINDS:
                listeners.append(x)
            elif label in ("foreach", "let"):
                # Listeners written in a foreach or a let of the body, made once all is declared.
                listeners.append(x)
            elif label in ("x", "y", "width", "height") and kind == "canvas":
                box[label] = self.attribute(x.items[1], old.REAL)
            elif label in FRAME and kind == "canvas":
                frame[label] = x.items[1]
            elif label == "pan" and kind == "canvas":
                attrs["pan"] = self.attribute(x.items[1], old.BOOL)
            elif label == "zoom" and kind == "canvas":
                lo, hi = (float(self.known(v)) for v in x.items[1:3])
                const = old.Refine(old.REAL, (("const",),))
                attrs["zoom-min"] = Attribute(const, lo)
                attrs["zoom-max"] = Attribute(const, hi)
                attrs["zoom"] = Attribute(old.BOOL, lo != hi)
            elif label == "font" and kind == "readout":
                attrs["font"] = self.attribute(x.items[1], old.FONT)
            elif label in ("doc", "kind"):
                continue
            elif kind == "readout" and "value" not in attrs:
                attrs["value"] = self.attribute(x, old.STRING)
            elif kind == "display" and "formula" not in obj.data:
                obj.data["formula"] = self.ids.get(x.decl) if isinstance(x, Ref) else None
                given = next((y for y in node.items[2:] if _label(y) == "kind"), None)
                obj.data["as"] = self.known(given.items[1]) if given is not None else "block"
                obj.data["shown"] = self.expr(x, {})
            elif isinstance(x, Ref) and x.decl in self.ids:
                shows.append(self.ids[x.decl])
            elif kind == "canvas":
                shows.append(self.attribute(x, old.Maybe(old.ShapeT("shape"))))
        if kind == "canvas":
            obj.data = {"shows": shows, "frame": self.again(self.frame_parts, frame)}
            if frame:
                attrs["transform"] = self.canvas_transform(frame, i, attrs)
            if len(box) == 4:
                attrs.update(box)
            else:
                obj.data["fit"] = True
        if kind == "readout":
            attrs.setdefault("value", Attribute(old.STRING, ""))
            # The font of a readout with no (font …) is none, and its type holds none (Rule
            # mtpc-values).
            attrs.setdefault("font", Attribute(old.Maybe(old.FONT), None))
        for x in listeners:
            self.view_item(x, i)

    def again(self, lowering, *args):
        """What lowering makes of a part of the source that is lowered a second time, for the
        older .mtpc, with the same sites for its random calls both times (Rule random-site)."""
        sites = self.sites
        try:
            return lowering(*args)
        finally:
            self.sites = sites

    def frame_parts(self, frame: dict) -> dict:
        return {label: self.attribute(x, old.REAL) for label, x in frame.items()}

    def view_item(self, x: Form, view: int) -> None:
        """A listener of a view, or the listeners in a foreach or a let of its body, each copy
        with the values of its names."""
        label = _label(x)
        if label in WRITER_KINDS:
            self.writer(x, label, view)
            return
        if label == "let":
            saved = (self.base_env, dict(self.values))
            for pair in x.items[1].items:
                try:
                    self.values[pair.items[0].decl] = self.known(pair.items[1])
                except NotKnown:
                    self.base_env = {
                        **self.base_env,
                        pair.items[0].decl: self.expr(pair.items[1], {}),
                    }
            try:
                for y in x.items[2:]:
                    self.view_item(y, view)
            finally:
                self.base_env, self.values = saved
            return
        if label != "foreach":
            return
        name = x.items[1]
        try:
            over = self.known(x.items[2])
            copies = [("value", v) for v in (range(over) if isinstance(over, int) else over)]
        except NotKnown:
            listed = self.expr(x.items[2], {})
            if listed.op != "list":
                return
            copies = [("expr", e) for e in listed.args]
        for how, v in copies:
            saved = (self.base_env, dict(self.values))
            if how == "value":
                self.values[name.decl] = v
            else:
                self.base_env = {**self.base_env, name.decl: v}
            try:
                for y in x.items[3:]:
                    self.view_item(self.instantiate(y), view)
            finally:
                self.base_env, self.values = saved

    # Writers and movements.

    def writer(self, node: Form, kind: str, view: int | None) -> None:
        """A control or a listener, with its movement as an animation of transitions."""
        items = list(node.items[1:])
        name = items.pop(0) if items and isinstance(items[0], (Def, NoneLit)) else None
        data: dict = {"conditions": [], "active": None}
        attrs: dict = {}
        env: dict = {}
        positional = []
        options: list = []
        for x in items:
            label = _label(x)
            if label == "as" and len(x.items) == 2:
                # The pointer's position, which the runtime gives the map as the local pointer.
                env[x.items[1].decl] = "pointer"
                data["as"] = self.resolved.decls[x.items[1].decl].text
            elif label == "priority":
                data["priority"] = self.known(x.items[1])
            elif label == "active":
                data["active"] = self.attribute(x.items[1], old.BOOL)
            elif label == "stop-propagation":
                data["stop-propagation"] = self.attribute(x.items[1], old.BOOL)
            elif label == "label":
                attrs["label"] = self.attribute(x.items[1], old.STRING)
            elif label == "in":
                data["in"] = [
                    self.ids[v.decl]
                    for v in x.items[1:]
                    if isinstance(v, Ref) and v.decl in self.ids
                ]
            elif label in (
                "from",
                "to",
                "step",
                "ticks",
                "buttons",
                "typing",
                "kind",
                "rest",
                "labels",
            ):
                data.setdefault("named", {})[label] = x
            elif label == "doc":
                data["doc"] = self.known(x.items[1])
            elif kind in SELECTS and holds_options(x):
                around: list = []
                ys = self.with_copy_values(self.prover.option_copies([x], self.values, around))
                for y, here in zip(ys, around, strict=True):
                    (options if _label(y) == "opt" else data["conditions"]).append((y, here))
            elif holds_guards(x):
                around = []
                ys = self.prover.body_copies([x], values=self.values, copies=around)
                data["conditions"] += zip(self.with_copy_values(ys), around, strict=True)
            else:
                positional.append(x)
        obj = Obj(kind, _text(name), old.ComponentT(kind), access="page", attrs=attrs)
        self.add(obj, _key(name))
        movement = next((x for x in positional if _is_movement(x, self)), None)
        others = [x for x in positional if x is not movement]
        if movement is not None:
            data["effect"] = self.again(self.movement, movement, env)
        if kind in LISTENERS_ON_VIEWS or kind in ("on-pointermove",) and not others:
            data["view"] = view
        if kind in (
            "on-drag",
            "on-pointermove",
            "on-click",
            "on-release",
            "on-dragstart",
            "on-dragend",
            "on-enter",
            "on-leave",
            "on-show",
            "on-hide",
        ):
            data["shape"] = self.object_id(others[0], env) if others else None
            if view is not None and kind not in LISTENERS_ON_VIEWS:
                data["in"] = [view]
            if kind == "on-pointermove" and data["shape"] is not None:
                data["view"] = None
            elif kind == "on-pointermove":
                # One without a source hears the whole canvas, named by its view alone.
                data["view"] = view
                data.pop("in", None)
        if kind in ("on-drag", "on-pointermove"):
            one = self.drag_target(movement, env)
            if one is not None or movement is None:
                target, to = one or ((None, None), None)
                data["target"] = target
                if to is not None:
                    data["map"] = to
            else:
                # Any other instant, such as a group of moves, is executed whole at each motion
                # of the pointer (Rule listener-signatures).
                data["animation"] = self.animation(movement, env)
        elif kind in CONTROLS_WITH_TARGET:
            if kind == "range-slider":
                for key, x in zip(("low", "high"), others, strict=False):
                    data[key] = self.target(x)
            else:
                target_node = others[0] if others else None
                written = self.target(target_node) if target_node is not None else (None, None)
                data["target"] = written
            named = data.pop("named", {})
            for label, (t, *default) in CONTROL_ATTRIBUTES.get(kind, {}).items():
                if label in named:
                    attrs[label] = self.attribute(named[label].items[1], t)
                elif default:
                    attrs[label] = Attribute(t, default[0])
            if kind in SELECTS:
                data["options"] = [
                    self.option(x, kind, data["target"], here) for x, here in options
                ]
            data["animation"] = None
            if kind == "toggle":
                # The value of a toggle reads its target, so that the box shows the bool.
                tid, tattr = data["target"][:2]
                if len(data["target"]) > 2:
                    attrs["value"] = self.attribute(target_node, old.BOOL)
                elif tid is not None and self.model.objects[tid].kind != "group":
                    read = Expr("read", old.BOOL, (tid, tattr, None), frozenset({(tid, tattr)}))
                    attrs["value"] = Attribute(old.BOOL, None, read)
                else:
                    attrs["value"] = Attribute(old.BOOL, False)
        else:
            data["animation"] = self.animation(movement, env) if movement is not None else None
            named = data.pop("named", {})
            if kind in ("play", "stepper"):
                # The attributes that the reader's actions write to (Rule mtpc-objects): step
                # counts from 1, and is 0 in explore mode.
                attrs["playing"] = Attribute(old.BOOL, False)
                attrs["step"] = Attribute(old.INT, 0)
            if kind == "play":
                buttons = named.get("buttons")
                attrs["buttons"] = (
                    self.attribute(buttons.items[1], old.BOOL)
                    if buttons is not None
                    else Attribute(old.BOOL, False)
                )
                if "labels" in named:
                    data["labels"] = [self.known(x) for x in named["labels"].items[1:]]
                if "rest" in named:
                    data["rest"] = self.known(named["rest"].items[1])
        attrs.setdefault("label", Attribute(old.STRING, ""))
        if kind not in COMPONENTS:
            obj.attrs = {}
        data["conditions"] = [self.guard(g, env, here) for g, here in data["conditions"]]
        data.setdefault("stop-propagation", None)
        obj.data = data

    def with_copy_values(self, copies: list) -> list:
        """The items that a foreach makes, once the names that hold its values, which are made for
        these copies, are known."""
        for y in copies:
            for key in _refs(y) & self.prover.values.keys():
                self.values.setdefault(key, self.prover.values[key])
        return copies

    def option(self, node: Form, kind: str, target: tuple, around: tuple = ()) -> dict:
        """An option of a select (Rule mtpc-control-entries). around is as for copy_exists."""
        value = node.items[1]
        t = self.type_of(value)
        held = self.container_type(target)
        if kind == "multi-select" and isinstance(held, old.ListT):
            held = _without_conditions(held.item)
        if held is not None and _without_conditions(t) not in (old.INT, old.RATIO, old.REAL):
            # A number is shown as it is written, also where the target holds another kind of
            # number. Every other value, such as {} or none, has the type of its target.
            t = old.Maybe(held) if new.has_none(self.prover.type_of_node(value)) else held
        out: dict = {"value": self.attribute(value, t)}
        if len(node.items) > 2:
            out["label"] = self.attribute(node.items[2], old.STRING)
        self.copy_exists(out, around)
        return out

    def guard(self, g: Form, env: dict, around: tuple = ()) -> dict:
        op = g.items[0].text
        out = {
            "target": self.target(g.items[1]),
            "op": op,
            "limit": self.attribute(g.items[2], old.REAL),
        }
        self.copy_exists(out, around)
        return out

    def copy_exists(self, out: dict, around: tuple) -> None:
        """Adds "copy-exists" to an option or a guard that a foreach makes when its count is known
        only while drawing. around holds one pair (k, count) for each such foreach: copy k is none
        while k is not below the count, so it is then no option and no guard (Rule
        foreach-bounded-length)."""
        for k, count in around:
            test = Form((self.builtin_ref("<"), IntLit(k, count.pos), count), count.pos)
            out["copy-exists"] = self.both(test, out.get("copy-exists"))

    def container_type(self, target: tuple) -> old.Type | None:
        """The type of a written container, without none and without its conditions. For a
        target with indices, the type of the item that they choose."""
        i, attr, *indices = target
        if i is None:
            return None
        obj = self.model.objects[i]
        attribute = obj.attrs.get("value" if attr is None and obj.kind == "variable" else attr)
        if attribute is None:
            return None
        t = _plain_type(attribute.type)
        for _ in indices:
            if isinstance(t, old.ListT):
                t = _plain_type(t.item)
            elif t == old.POINT:
                t = old.REAL
            else:
                return None
        return t

    def item_target(self, inner: tuple, key) -> tuple | None:
        """One item of the list or the point that a target holds, chosen by an index or by x
        or y known when compiling, as that target with the index added (Rule
        writable-targets)."""
        t = self.container_type(inner)
        if t == old.POINT:
            index = {"x": 0, "y": 1, 0: 0, 1: 1, -2: 0, -1: 1}.get(key)
        elif isinstance(t, old.ListT) and isinstance(key, int) and not isinstance(key, bool):
            index = key
        else:
            index = None
        return None if index is None else (*inner, index)

    def object_id(self, node: Node, env: dict | None = None) -> int | None:
        """The id of the object that an expression refers to, such as a name that a foreach of a
        canvas binds to a member, a parameter of an animation, or a member of a group."""
        if isinstance(node, Ref) and node.decl in self.ids:
            return self.ids[node.decl]
        try:
            e = self.expr(node, env or {})
        except (NotKnown, CompileError):
            return None
        return self.object_of(e)

    def object_of(self, e: Expr) -> int | None:
        """The id of the object that an expression stands for, with a member of a group at a
        known index or under a known name taken out of the group."""
        if e.op == "obj":
            return e.args[0]
        if e.op == "let":
            bound, body = dict(e.args[0]), e.args[1]
            if body.op == "local" and body.args[0] in bound:
                return self.object_of(bound[body.args[0]])
            return self.object_of(body)
        if e.op == "if" and e.args[0].known:
            return self.object_of(e.args[1] if e.args[0].value else e.args[2])
        if e.op == "or?":
            first = next((x for x in e.args if not x.known or x.value is not None), None)
            i = self.object_of(first) if first is not None else None
            # A shape that may be none is not the value of the or? while it is none.
            return None if i is not None and "exists" in self.model.objects[i].attrs else i
        if e.op == "part" and len(e.args) == 2 and isinstance(e.args[1], Expr) and e.args[1].known:
            whole = self.object_of(e.args[0])
            key = e.args[1].value
            members = self.model.objects[whole].members if whole is not None else ()
            n = len(members)
            if isinstance(key, int) and not isinstance(key, bool) and -n <= key < n:
                return members[key]
            if isinstance(key, str):
                return next((m for m in members if self.model.objects[m].name == key), None)
        return None

    def target(self, node: Node, env: dict | None = None) -> tuple:
        """A written container as [id, attr]: a variable is [id, null]."""
        node = self.relink(self.with_known_keys(node, env))
        if _label(node) == "name" and len(node.items) == 2:
            text = self.known_or_not(node.items[1])
            if isinstance(text, str):
                node = self.relink(self.written_name(text, node))
        if isinstance(node, Ref) and node.decl in self.maybe_absent:
            # A target means the container, and not a read of it, which may be none (Rule
            # what-a-name-means).
            return (self.ids[self.maybe_absent[node.decl]], None)
        if isinstance(node, Ref) and env and isinstance(env.get(node.decl), Expr):
            bound = env[node.decl]
            if bound.op == "read":
                # A parameter that stands for the container that is its argument.
                return (bound.args[0], bound.args[1])
        if self.object_id(node, env) is not None:
            return (self.object_id(node, env), None)
        if isinstance(node, Name) or _label(node) == "name":
            # A name built from values (Rule names-from-values).
            e = self.expr(node, env or {})
            if e.op == "read":
                return (e.args[0], e.args[1])
        if (
            _label(node) == "."
            and isinstance(node.items[1], Ref)
            and isinstance(node.items[2], StrLit)
            and (node.items[1].decl, node.items[2].value) in self.palette_members
        ):
            # A field of a record, which is a variable of its own.
            return (self.palette_members[(node.items[1].decl, node.items[2].value)], None)
        if _label(node) == "." and self.object_id(node.items[1], env) is not None:
            key = node.items[2]
            i = self.object_id(node.items[1], env)
            if isinstance(key, StrLit) and self.model.objects[i].kind == "variable":
                # The x or the y of a point variable is its item 0 or 1.
                item = self.item_target((i, None), key.value)
                if item is not None:
                    return item
            if isinstance(key, StrLit):
                return (i, key.value)
        if _label(node) == ".":
            try:
                e = self.expr(node, env or {})
            except (NotKnown, CompileError):
                e = None
            if e is not None and e.op == "read":
                # A field of a record, which is a variable of its own.
                return (e.args[0], e.args[1])
        if _label(node) == ".":
            inner = self.target(node.items[1], env)
            try:
                key = self.known(node.items[2], env)
            except NotKnown:
                key = None
            # p.x and p[0] of a pos are its x, and p.y and p[1] its y.
            axis = {"x": "x", "y": "y", 0: "x", 1: "y", -1: "y", -2: "x"}.get(key)
            if axis is not None and len(inner) == 2 and inner[1] == "pos":
                return (inner[0], axis)
            if axis is not None and len(inner) == 2 and inner[1] == "shift":
                # The x of the shift is shift-x, and its y is shift-y.
                return (inner[0], f"shift-{axis}")
            item = self.item_target(inner, key)
            if item is not None:
                return item
        return (None, None)

    def with_known_parts(self, node: Node, env: dict | None) -> Node:
        """A node with each attribute in it that is a string known here written as that string,
        such as the name of the shape that a foreach name stands for."""
        if not isinstance(node, Form):
            return node
        if _label(node) == "." and len(node.items) == 3:
            e = self.expr(node, env or {})
            return StrLit(e.value, node.pos) if e.known and isinstance(e.value, str) else node
        return Form(tuple(self.with_known_parts(x, env) for x in node.items), node.pos)

    def with_known_keys(self, node: Node, env: dict | None) -> Node:
        """A target with the string itself in place of each K that is a string known when
        compiling (Rule writable-targets)."""
        if _label(node) != "." or len(node.items) != 3:
            return node
        whole, key = self.with_known_keys(node.items[1], env), node.items[2]
        if not isinstance(key, (StrLit, IntLit)):
            try:
                text = self.known(self.with_known_parts(key, env))
            except NotKnown:
                text = None
            key = StrLit(text, key.pos) if isinstance(text, str) else key
        if whole is node.items[1] and key is node.items[2]:
            return node
        return Form((node.items[0], whole, key), node.pos)

    def drag_target(self, movement: Node | None, env: dict):
        """The target and the to of the movement of an on-drag or an on-pointermove when that
        movement is one move, and None for any other movement."""
        if (
            isinstance(movement, Form)
            and isinstance(movement.items[0], Ref)
            and movement.items[0].decl in self.animations
        ):
            # A use of an animation is its body (Rule animation-movements).
            return self.drag_target(*self.animation_body(movement, env))
        if movement is None or _label(movement) != "move":
            return None
        target = self.target(movement.items[1], env)
        to = next((x.items[1] for x in movement.items[2:] if _label(x) == "to"), None)
        return target, self.attribute_in(to, env) if to is not None else None

    def attribute_in(self, node: Node, env: dict) -> Attribute:
        e = self.expr(node, env)
        if e.known:
            return Attribute(e.type, e.value)
        return Attribute(e.type, None, e)

    def animation(self, movement: Node, env: dict) -> int:
        steps = self.step(movement, env, {})
        obj = Obj("animation", None, old.Prim("animation"))
        obj.data = {"steps": steps}
        return self.add(obj, None)

    def movement(self, node: Node, env: dict, of: tuple = ()) -> tuple:
        """A movement as the source writes it, with each argument that it leaves out as None (Rule
        mtpc-movements): ("move", parts), ("with-lag", parts), ("if", test, a, b), ("named", key)
        or ("none",). of names the animations that it is a use of."""
        label = _label(node)
        if label == "let" and len(node.items) == 3:
            return self.movement(_let_body(node), env, of)
        if label == "move":
            return ("move", {**self.move_parts(node, env), "of": of})
        if label == "with-lag":
            return ("with-lag", {**self.group_parts(node, env), "of": of})
        if label == "if" and len(node.items) == 4:
            test = self.expr(node.items[1], env)
            if test.known:
                # Only the branch taken is written (Rule known-condition-takes-one-branch).
                return self.movement(node.items[2] if test.value else node.items[3], env, of)
            branches = (self.movement(x, env, of) for x in node.items[2:4])
            return ("if", test, *branches)
        if isinstance(node, Ref) and node.decl in self.movements:
            return ("named", node.decl)
        if isinstance(node, Ref) and node.decl in self.animations:
            node = Form((node,), node.pos)
        if (
            isinstance(node, Form)
            and isinstance(node.items[0], Ref)
            and node.items[0].decl in self.animations
        ):
            body, inner = self.animation_body(node, env)
            name = self.qualified(node.items[0])
            return self.movement(body, inner, (*of, name)) if body is not None else ("none",)
        if _is_dice_roll(node, self) and len(node.items) > 1:
            # (dice-roll s) moves s to (next-seed s) at once (docs/spec/stdlib.md).
            seed = self.expr(node.items[1], env)
            to = Expr("next-seed", RAND_SEED, (seed,), seed.deps)
            parts = dict.fromkeys(("duration", "ease", "path", "lag"))
            target = self.target(node.items[1], env)
            return ("move", {**parts, "target": target, "to": to, "of": (*of, "dice-roll")})
        return ("none",)

    def move_parts(self, node: Form, env: dict) -> dict:
        named = {_label(x): x for x in node.items[2:] if _label(x)}

        def written(label: str) -> Expr | None:
            return self.expr(named[label].items[1], env) if label in named else None

        target = None if isinstance(node.items[1], NoneLit) else self.target(node.items[1], env)
        to = written("to")
        held = self.container_type(target) if target is not None else None
        if to is not None and to.known and to.value is not None and held is not None:
            # A known end is a value of the type of what the move writes.
            end = _strip_const(held)
            to = _lit(end, _kinded(to.value, to.type, end))
        return {
            "target": target,
            "to": to,
            "duration": self.number_of(named.get("duration"), None, None),
            "ease": written("ease"),
            "path": written("path"),
            "lag": self.number_of(named.get("lag"), None, None),
        }

    def group_parts(self, node: Form, env: dict) -> dict:
        named = {_label(x): x for x in node.items[1:] if _label(x) in ("lag", "rounds", "defaults")}
        given = {_label(d): d for d in named["defaults"].items[1:]} if "defaults" in named else {}
        members: list = []
        for x in node.items[1:]:
            if _label(x) == "foreach":
                members += self.movement_copies(x, env, lambda y, inner: self.movement(y, inner))
            elif _label(x) not in ("lag", "rounds", "defaults", "doc"):
                members.append(self.movement(x, env))
        return {
            "lag": self.number_of(named.get("lag"), None, None),
            "rounds": self.known(named["rounds"].items[1]) if "rounds" in named else 1,
            "defaults": {
                "duration": self.number_of(given.get("duration"), None, None),
                "ease": self.expr(given["ease"].items[1], env) if "ease" in given else None,
                "lag": self.number_of(given.get("lag"), None, None),
            },
            "members": members,
        }

    def step(self, node: Node, env: dict, defaults: dict):
        """A movement as a step of an animation (docs/mtpc.md, Steps)."""
        label = _label(node)
        if label == "let" and len(node.items) == 3:
            return self.step(_let_body(node), env, defaults)
        if label == "move":
            return self.move_step(node, env, defaults)
        if label == "if" and len(node.items) == 4:
            test = self.expr(node.items[1], env)
            if test.known:
                # Only the branch taken is written (Rule known-condition-takes-one-branch).
                return self.step(node.items[2] if test.value else node.items[3], env, defaults)
            # The defaults of a group reach both branches, since the if is the member and its
            # value is the movement of one branch (Rule movement-defaults).
            return (
                "if",
                Attribute(test.type, None, test),
                self.step(node.items[2], env, defaults),
                self.step(node.items[3], env, defaults),
            )
        if label == "with-lag":
            # The defaults of a group reach its members, and not the members of its members
            # (Rule movement-defaults).
            return self.group_step(node, env, {})
        if isinstance(node, Ref) and node.decl in self.movements:
            return self.step(self.movements[node.decl], env, defaults)
        if (
            isinstance(node, Form)
            and isinstance(node.items[0], Ref)
            and node.items[0].decl in self.animations
        ):
            return self.animation_use(node, env, defaults)
        if isinstance(node, Ref) and node.decl in self.animations:
            return self.animation_use(Form((node,), node.pos), env, defaults)
        if _is_dice_roll(node, self) and len(node.items) > 1:
            # (dice-roll s) moves s to (next-seed s) at once (docs/spec/stdlib.md).
            seed = self.expr(node.items[1], env)
            to = Expr("next-seed", RAND_SEED, (seed,), seed.deps)
            attrs = {
                "duration": Attribute(old.REAL, 0.0),
                "ease": Attribute(old.Prim("ease"), "linear"),
                "to": Attribute(RAND_SEED, None, to),
            }
            tid = self.add(Obj("transition", None, old.Prim("transition"), attrs=attrs), None)
            return ("move", self.target(node.items[1], env), tid, 0.0, "linear")
        return ("wait", 0)

    def move_step(self, node: Form, env: dict, defaults: dict):
        target = node.items[1]
        named = {_label(x): x for x in node.items[2:] if _label(x)}
        duration = self.number_of(named.get("duration"), defaults.get("duration"), 0)
        ease = self.ease_of(named.get("ease") or defaults.get("ease"), env)
        if isinstance(target, NoneLit):
            return ("wait", duration)
        attrs = {
            "duration": Attribute(old.REAL, duration),
            "ease": Attribute(old.Prim("ease"), ease),
        }
        where = self.target(target, env)
        if "to" in named:
            attrs["to"] = self.attribute_in(named["to"].items[1], env)
            t = self.container_type(where)
            if t is not None and not attrs["to"].bound and attrs["to"].value is not None:
                # A known end is a value of the type of what the move writes.
                given = attrs["to"]
                attrs["to"] = Attribute(t, _kinded(given.value, given.type, t))
            elif t is not None and attrs["to"].bound and _holds_tags(t):
                # The runtime gives the end its kind as it computes it (Rule mtpc-values).
                attrs["to"] = Attribute(t, None, attrs["to"].expr)
        path = self.function_value(named["path"].items[1], env) if "path" in named else None
        if path is not None and not (
            isinstance(path, Attribute) and path.value == BuiltinRef("lerp")
        ):
            # A path of null is lerp, so only a path that is another function is written (Rule
            # mtpc-transitions).
            attrs["path"] = Attribute(old.Prim("path"), path)
        tr = Obj("transition", None, old.Prim("transition"), attrs=attrs)
        tid = self.add(tr, None)
        return ("move", where, tid, duration, ease)

    def number_of(self, node: Form | None, default: Form | None, fallback):
        for x in (node, default):
            if x is not None:
                try:
                    v = self.known(x.items[1])
                    return float(v) if v is not None else fallback
                except NotKnown:
                    return fallback
        return fallback

    def function_value(self, e: Node, env: dict):
        """A function given as an ease or as a path, as the model holds it: ("func", id) for a
        function that reads no name from around it, and otherwise a container, which the runtime
        evaluates when the movement starts (Rule mtpc-transitions)."""
        if isinstance(e, Ref) and e.decl in self.fids:
            return ("func", self.fids[e.decl])
        if isinstance(e, Ref) and e.decl in self.evaluator.functions:
            for forms in self.resolved.imported:
                for f in forms:
                    if self.is_function(f) and f.items[1].decl == e.decl:
                        return ("func", self.function(f))
        ex = self.expr(e, env)
        while ex.op == "if" and ex.args[0].known:
            ex = ex.args[1] if ex.args[0].value else ex.args[2]
        if ex.op == "func" and not ex.args[1]:
            return ("func", ex.args[0])
        if ex.op == "builtinfunc":
            return Attribute(ex.type, BuiltinRef(ex.args[0]))
        if ex.known:
            return Attribute(ex.type, ex.value)
        return Attribute(ex.type, None, ex)

    def ease_of(self, node: Form | None, env: dict):
        if node is None:
            return "linear"
        e = node.items[1]
        if (
            isinstance(e, Form)
            and isinstance(e.items[0], Ref)
            and self.resolved.decls.get(e.items[0].decl) is not None
            and self.resolved.decls[e.items[0].decl].kind == "builtin"
            and e.items[0].text == "steps"
        ):
            return ("func", self.steps_ease(e))
        return self.function_value(e, env)

    def steps_ease(self, node: Form) -> int:
        """(steps N (at P)) as the function that it is (Rule steps-ease): the number of the N
        times P / N, (1 + P) / N, and so on, that are at t or before it, divided by N."""
        n = self.known(next(x for x in node.items[1:] if not _named(x)))
        at = next((x for x in node.items[1:] if _label(x) == "at"), None)
        p = self.known(at.items[1]) if at is not None else 1
        if (n, p) in self.steps_fids:
            return self.steps_fids[(n, p)]
        key = max(self.resolved.decls) + 1
        self.resolved.decls[key] = Decl(key, "t", "binding", node.pos)
        self.prover.types[key] = new.REAL
        t = Ref("t", key, node.pos)

        def call(head, *args):
            return Form((self.builtin_ref(head), *args), node.pos)

        def real(v):
            return RealLit(float(v), node.pos)

        # k / N <= t - P / N for k from 0 to N - 1, so the count is floor(N t - P) + 1, kept
        # from 0 to N.
        count = call("+", call("floor", call("-", call("*", real(n), t), real(p))), real(1))
        body = call("/", call("min", real(n), call("max", real(0), count)), real(n))
        fid = len(self.model.functions)
        self.steps_fids[(n, p)] = fid
        local = f"t#{key}"
        f = FuncDef(
            f"steps-{n}-{p}", (Param(local, old.REAL),), old.REAL, None, frozenset(), node.pos
        )
        self.model.functions.append(f)
        f.body = self.expr(body, {key: local})
        f.deps = f.body.deps
        return fid

    def group_step(self, node: Form, env: dict, defaults: dict):
        lag = 0.5
        rounds = 1
        inner_defaults = dict(defaults)
        members = []
        for x in node.items[1:]:
            label = _label(x)
            if label == "lag":
                lag = self.number_of(x, None, 0.5)
            elif label == "rounds":
                try:
                    rounds = self.known(x.items[1])
                except NotKnown:
                    rounds = 1
            elif label == "defaults":
                for d in x.items[1:]:
                    inner_defaults[_label(d)] = d
            elif label == "doc":
                continue
            elif label == "foreach":
                members.append(("foreach", x))
            else:
                members.append(x)
        if "lag" in inner_defaults:
            lag = self.number_of(inner_defaults["lag"], None, lag)
        steps = []
        for m in members:
            if isinstance(m, tuple):
                steps.extend(
                    self.movement_copies(
                        m[1], env, lambda y, inner: self.step(y, inner, inner_defaults)
                    )
                )
            else:
                steps.append(self.step(m, env, inner_defaults))
        if lag == 0:
            step = ("at-once", *steps)
        elif lag >= 1:
            step = ("in-order", *steps)
        else:
            # A lag between 0 and 1: each member starts after a wait of the lag times the
            # duration of the member before it, added up (Rule lag-starts).
            start, timed = 0.0, []
            for s in steps:
                timed.append(("in-order", ("wait", start), s) if start else s)
                start += lag * _duration(s)
            step = ("at-once", *timed)
        if rounds is None:
            return ("loop", None, step)
        if rounds != 1:
            return ("loop", int(rounds), step)
        return step

    def movement_copies(self, node: Form, env: dict, make) -> list:
        """What make returns for each member of each copy of a foreach in a movement group, in the
        order of the copies, each lowered with its own value (Rule with-lag-signature)."""
        name = node.items[1]
        try:
            over = self.known(node.items[2], env)
            copies = [("value", v) for v in (range(over) if isinstance(over, int) else over)]
        except NotKnown:
            listed = self.expr(node.items[2], env)
            if listed.op != "list":
                return []
            copies = [("expr", e) for e in listed.args]
        out = []
        for how, v in copies:
            inner = dict(env)
            saved = dict(self.values)
            if how == "value":
                self.values[name.decl] = v
            else:
                inner[name.decl] = v
            try:
                for x in node.items[3:]:
                    if _label(x) != "doc":
                        out.append(make(self.instantiate(x), inner))
            finally:
                self.values = saved
        return out

    def animation_use(self, node: Form, env: dict, defaults: dict):
        """A use of an animation, written out as its body with each parameter replaced by its
        argument (Rule animation-movements)."""
        body, inner = self.animation_body(node, env)
        return self.step(body, inner, defaults) if body is not None else ("wait", 0)

    def animation_body(self, node: Form, env: dict) -> tuple:
        """The body of the animation of a use, and the names that its parameters stand for."""
        decl = node.items[0].decl
        form = self.animations[decl]
        params = form.items[2].items
        args = [x for x in node.items[1:]]
        inner = dict(env)
        for k, p in enumerate(params):
            key = _param_key(p)
            seed = (
                isinstance(p, Form)
                and isinstance(p.items[0], Name)
                and p.items[0].parts == ("rand-seed",)
            )
            if k < len(args) and seed:
                # The seed itself, which a movement of the body writes to (Rule
                # seed-parameters).
                inner[key] = self.expr(args[k], env)
            elif k < len(args):
                try:
                    self.values[key] = self.known(args[k], env)
                except NotKnown:
                    inner[key] = self.expr(args[k], env)
            elif isinstance(p, Form) and len(p.items) > 2:
                try:
                    self.values[key] = self.known(p.items[2])
                except NotKnown:
                    # A shape, which the .mtpc refers to by its id.
                    inner[key] = self.expr(p.items[2], {})
        body = [x for x in form.items[3:] if _label(x) != "doc"]
        return (body[0] if body else None), inner

    # Expressions.

    def formula(self, node: Form) -> None:
        """A formula and its terms (docs/spec/formulas.md): each term of its string is an object,
        named through the formula, with the attributes of the term signature."""
        name = node.items[1]
        tex_node = node.items[2] if len(node.items) > 2 else None
        tex = self.safe_known(tex_node) or ""
        obj = Obj("formula", _text(name), old.Prim("formula"))
        i = self.add(obj, _key(name))
        named = _merged("term")["named"]
        defaults: dict = {}
        forms: dict = {}
        exists: dict = {}
        rest = []
        for x in node.items[3:]:
            label = _label(x)
            if label == "defaults":
                defaults.update({_label(d): d for d in x.items[1:] if _label(d)})
            elif label == "term" and len(x.items) > 1 and isinstance(x.items[1], Ref):
                forms[x.items[1].decl] = x
            elif label == "exists-when" and len(x.items) == 3 and isinstance(x.items[1], Ref):
                exists[x.items[1].decl] = x.items[2]
            elif label != "doc":
                rest.append(x)
        members = {}
        # The tex of each term is lowered after the variables of the body, which it may read.
        texts = []
        saved = self.prefix
        self.prefix = f"{saved}{obj.name}." if obj.name else saved
        try:
            for decl in self.term_keys(node):
                text = self.resolved.decls[decl].text
                given = {
                    _label(a): a
                    for a in (forms[decl].items[2:] if decl in forms else ())
                    if _label(a)
                }
                attrs = {}
                for label, spec in named.items():
                    t = _attr_type(label, spec)
                    if label in given:
                        attrs[label] = self.attribute(given[label].items[1], t)
                    elif label in defaults:
                        attrs[label] = self.attribute(defaults[label].items[1], t)
                    else:
                        attrs[label] = Attribute(t, self.default(spec, "term", label))
                attrs["exists"] = (
                    self.attribute(exists[decl], old.BOOL)
                    if decl in exists
                    else Attribute(old.BOOL, True)
                )
                tex_arg = [
                    a
                    for a in (forms[decl].items[2:] if decl in forms else ())
                    if _label(a) not in named and _label(a) != "doc"
                ]
                if tex_arg:
                    texts.append((attrs, tex_arg[0]))
                term = Obj("term", text, old.Prim("term"), attrs=attrs)
                term.parent = i
                term.data = {"term": text}
                j = self.add(term, decl)
                # A term is named through its formula, as f.a.
                term.name = f"{obj.name}.{text}" if obj.name else text
                obj.members.append(j)
                members[text] = j
            for x in rest:
                self.item(x, i)
            for attrs, node in texts:
                attrs["tex"] = self.attribute(node, old.STRING)
        finally:
            self.prefix = saved
        for x in rest:
            if isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def):
                members[x.items[1].text] = self.ids.get(x.items[1].decl)
        obj.data = {"tex": tex, "members": members}

    def term_keys(self, node: Form) -> list[int]:
        """The keys of the terms of a formula, in the order of its string."""
        keys = []
        for d in self.resolved.decls.values():
            if d.kind == "term" and d.pos == node.items[2].pos:
                keys.append(d.key)
        return keys

    def motif_of(self, node: Form) -> Form | None:
        """The declaration of the motif that a shape is declared with, if it is."""
        head = node.items[0]
        if _label(head) == "type-union":
            head = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
        if isinstance(head, Ref) and head.decl in self.motifs:
            return self.motifs[head.decl]
        return None

    def instance(self, node: Form, motif: Form, parent: int | None, defaults: dict) -> None:
        """A shape declared with a motif, written out in full (the expand step): its parameters
        and the variables of the motif's body are its attributes, and the shapes of the body its
        members, named through it, as d1.c."""
        name = node.items[1]
        head = node.items[0]
        if _label(head) == "type-union":
            head = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
        motif_name = self.qualified(head) if isinstance(head, Ref) else motif.items[1].text
        if isinstance(head, Ref):
            TYPE_NAMES[head.decl] = motif_name
        obj = Obj("instance", _text(name), old.ShapeT(motif_name), of=motif_name)
        obj.parent = parent
        i = self.add(obj, _key(name))
        if parent is not None:
            self.model.objects[parent].members.append(i)
        given = {_label(x): x for x in node.items[2:] if _label(x)}
        attrs: dict = {}
        env: dict = {}
        params = []
        folded: dict = {}
        saved_values = self.values
        # A parameter of this motif may be const in one shape and free in another.
        self.const_keys = self.const_keys - {_param_key(p) for p in motif.items[2].items}
        self.values = {**self.values, **self.captured.get(motif.items[1].decl, {})}
        for p in motif.items[2].items:
            key = _param_key(p)
            label = self.resolved.decls[key].text
            t = old_type(_strip_ranges(self.prover.types.get(key, new.UNKNOWN)))
            default = (
                p.items[2]
                if isinstance(p, Form) and len(p.items) > 2 and not _is_condition(p.items[2])
                else None
            )
            params.append(Param(label, t, default, self.safe_known(default)))
            const = key in self.prover.const_params
            if label in given and not const:
                arg = given[label].items[1]
                const = _label(arg) == "const" or _label(arg) != "free" and self.reads(arg)
                const = const and self.safe_known(arg) is not None
            if const:
                self.const_keys = self.const_keys | {key}
            source = given[label].items[1] if label in given and const else default
            known = source is not None
            try:
                value = self.known(source) if known else None
            except NotKnown:
                known, value = False, None
            if (
                (label not in given or const)
                and known
                and ("at", node.pos, label) not in self.written
            ):
                # A parameter that holds its default, known when compiling, and that no writer
                # writes to is folded into the body, none included.
                folded[key] = value
            if const and known:
                # A const parameter fills a const attribute (Rule const-value).
                attrs[label] = Attribute(_const_type(t), value)
            elif label in given:
                attrs[label] = self.attribute(given[label].items[1], t)
            elif default is not None:
                attrs[label] = Attribute(t, self.safe_known(default))
            else:
                attrs[label] = Attribute(t, _default_value(self.prover.types.get(key, new.UNKNOWN)))
            ends = self.prover.modular_ends(key)
            if ends is not None:
                # Rule modular-types: the parameter brings the number that it receives into its
                # interval.
                if folded.get(key) is not None:
                    folded[key] = wrap(folded[key], *ends)
                if params[-1].value is not None:
                    brought_in = wrap(params[-1].value, *ends)
                    params[-1] = dataclasses.replace(params[-1], value=brought_in)
                held = attrs[label]
                arg = given[label].items[1] if label in given else None
                inner = arg.items[1] if _label(arg) == "free" else arg
                if held.bound and self.prover.modular_ends(inner) != ends:
                    held.expr = self.wrapped(held.expr, ends)
                elif held.start is not None and self.prover.modular_ends(inner) != ends:
                    held.start = self.wrapped(held.start, ends)
                elif not held.bound and held.value is not None:
                    held.value = wrap(held.value, *ends)
            if key not in folded:
                env[key] = Expr("read", t, (i, label, None), frozenset({(i, label)}))
        self.values.update(folded)
        if _label(motif) == "variant":
            self.variant_shape(
                node, motif, i, attrs, env, parent, defaults, saved_values, tuple(params)
            )
            return
        self.model.motifs.setdefault(motif_name, MotifDef(motif_name, tuple(params), ()))
        self.model.types.setdefault(motif_name, old.ShapeT(motif_name))
        frame = {}
        for label in FRAME:
            frame[label] = given[label].items[1] if label in given else None
        for label in ("x", "y"):
            attrs[label] = (
                self.attribute(given[label].items[1], old.REAL)
                if label in given
                else Attribute(old.REAL, 0)
            )
        attrs.update(self.frame_attributes(i, _key(name), frame))
        obj.attrs = attrs
        if "clip" in given and not isinstance(given["clip"].items[1], NoneLit):
            # Before the prefix of the body is set, since S is declared where the shape is.
            self.clip(given["clip"], i)
        for x in motif.items[3:]:
            if _label(x) == "as" and len(x.items) == 2:
                env[x.items[1].decl] = Expr("obj", obj.type, (i,))
        if "defaults" in given:
            # Its own (defaults …) come before those of the collections around it (Rule
            # collection-defaults).
            own = {_label(d): d for d in given["defaults"].items[1:] if _label(d)}
            defaults = {**defaults, **own}
        saved = (self.prefix, self.base_env)
        self.prefix = f"{saved[0]}{obj.name}." if obj.name else saved[0]
        self.base_env = {**saved[1], **env}
        try:
            for x in motif.items[3:]:
                if _label(x) in ("as", "doc"):
                    continue
                if (
                    isinstance(x, Form)
                    and len(x.items) > 1
                    and isinstance(x.items[1], Def)
                    and self.resolved.decls[x.items[1].decl].kind == "variable"
                ):
                    # A variable of the body is held by the shape declared with the motif, so
                    # it reads in the frame of that shape (Rule mtpc-frames).
                    saved_frame, self.frame = self.frame, i
                    try:
                        self.body_variable(x, i)
                    finally:
                        self.frame = saved_frame
                    continue
                self.item(x, i, defaults)
        finally:
            self.prefix, self.base_env = saved
            self.values = saved_values

    def variant_shape(
        self, node, variant, i, params, env, parent, defaults, saved_values, declared=()
    ):
        """A shape declared with a variant: one shape of the variant's kind, with the attributes
        that the variant's body gives it, then those of the declaration, and its parameters as
        attributes (docs/spec/scene.md, variants)."""
        try:
            body = next(x for x in variant.items[3:] if _label(x) not in ("doc", "as"))
            kind = _label(body)
            given = [x for x in node.items[2:] if _label(x) and _label(x) not in params]
            labels = {_label(x) for x in given}
            merged = [x for x in body.items[2:] if _label(x) not in labels] + given
            # The shape takes the place of the object that instance() made for the variant.
            self.model.objects.pop(i)
            if parent is not None:
                self.model.objects[parent].members.remove(i)
            if _text(node.items[1]) is not None:
                self.model.names.pop(self.prefix + _text(node.items[1]), None)
            saved = self.base_env
            self.base_env = {**saved, **env}
            try:
                head = body.items[0]
                if isinstance(head, Ref) and head.decl in self.motifs:
                    # A variant of a motif: a shape declared with the motif, with the arguments
                    # of the variant's body and then those of the declaration.
                    shape = Form((head, node.items[1], *merged), node.pos)
                    self.instance(shape, self.motifs[head.decl], parent, defaults)
                else:
                    shape = Form((Name((kind,), body.pos), node.items[1], *merged), node.pos)
                    self.shape(shape, kind, parent, defaults)
            finally:
                self.base_env = saved
            obj = self.model.objects[i]
            name = variant.items[1].text
            fixed = set()
            named = {"pos", *obj.attrs, *(_merged(kind)["named"] if kind in SHAPE_KINDS else ())}
            for x in body.items[2:]:
                label = _label(x)
                if label in named:
                    fixed |= (
                        {"x", "y"} if label == "pos" else {"font" if label == "face" else label}
                    )
                elif label != "doc" and kind == "text":
                    # The one positional item of a text is its value.
                    fixed.add("value")
            fixed &= obj.attrs.keys()
            for label in fixed:
                obj.attrs[label].fixed = True
            obj.of = name
            obj.type = old.ShapeT(name)
            obj.attrs.update(params)
            self.model.types.setdefault(name, old.ShapeT(name))
            if isinstance(head, Ref) and head.decl in self.motifs:
                base = self.qualified(head)
            else:
                base = "group" if kind in ("row", "column") else kind
            self.model.variants.setdefault(
                name, VariantDef(name, declared, base, variant, frozenset(fixed), variant.pos)
            )
        finally:
            self.values = saved_values

    def body_variable(self, node: Form, instance: int) -> None:
        """A variable of a motif's body, which is an attribute of each shape of the motif."""
        name: Def = node.items[1]
        declared = self.declared_type(node)
        values = [x for x in node.items[2:] if not _is_condition(x)]
        t = old_type(_strip_ranges(declared))
        if values and any(_label(c) == "const" for c in node.items[2:]):
            values[0] = Form((Name(("const",), node.pos), values[0]), node.pos)
        attr = self.attribute(values[0], t) if values else Attribute(t, _default_value(declared))
        attr.doc = _doc(node)
        obj = self.model.objects[instance]
        obj.attrs[name.text] = attr
        read = Expr("read", t, (instance, name.text, None), frozenset({(instance, name.text)}))
        self.base_env[name.decl] = read

    def member_named(self, i: int, label: str) -> int | None:
        """The member of a group or of a shape declared with a motif that has a name."""
        for m in self.model.objects[i].members:
            member = self.model.objects[m]
            # A term is named through its formula, as f.a, and found by its own name. A field of
            # a record is named through the record, as n.a.
            if (
                member.name == label
                or member.data.get("term") == label
                or member.name == f"{self.model.objects[i].name}.{label}"
            ):
                return m
        return None

    def named_type(self, head: Node, t: new.Type) -> old.Type | None:
        """A type declared with (type …) that the source uses, under the name used for it (Rule
        what-a-world-model-holds)."""
        if not isinstance(head, Ref):
            return None
        d = self.resolved.decls.get(head.decl)
        if d is None or d.kind != "type":
            return None
        ot = old_type(t)
        name = self.qualified(head)
        if isinstance(ot, old.Refine):
            ot = old.Refine(ot.base, ot.constraints, name)
        self.model.types.setdefault(name, ot)
        return ot

    def lower_lazy(self, key: int) -> None:
        """An imported variable, the first time that the source reads it."""
        if key not in self.lazy or key in self.ids:
            return
        form, prefix = self.lazy.pop(key)
        saved, self.prefix = self.prefix, prefix
        try:
            self.item(form, None)
        finally:
            self.prefix = saved
        if key in self.ids:
            # An imported variable has the name through its file (Rule import-puts-in).
            obj = self.model.objects[self.ids[key]]
            obj.name = prefix + obj.name

    def qualified(self, ref: Ref) -> str:
        """The name of a declaration through the file that declares it, as lib.small."""
        stem = self.file_of.get(ref.decl)
        return f"{stem}.{self.resolved.decls[ref.decl].text}" if stem else ref.text

    def is_variable(self, f: Node) -> bool:
        return (
            isinstance(f, Form)
            and len(f.items) > 1
            and isinstance(f.items[1], Def)
            and self.resolved.decls[f.items[1].decl].kind == "variable"
        )

    def random(self, name: str, node: Form, args: list, t: old.Type, env: dict) -> Expr:
        """A call of a random function: its site, the seed that it reads, and its arguments
        (Rule mtpc-random-values)."""
        seed_node = next(
            (x.items[1] for x in node.items[1:] if _label(x) == "seed" and len(x.items) == 2),
            None,
        )
        seed = self.expr(seed_node, env) if seed_node is not None else _lit(RAND_SEED, None)
        if name == "next-seed":
            s = self.expr(args[0], env)
            return Expr("next-seed", RAND_SEED, (s,), s.deps)
        site, self.sites = self.sites, self.sites + 1
        parts = [self.expr(x, env) for x in args]
        op = {"rand": "rand", "rand-int": "rand-int", "choice": "pick", "shuffled": "shuffle"}[name]
        return Expr(op, t, (site, seed, *parts), _deps(seed, *parts))

    def seed_object(self, key: int) -> int:
        """The variable seed of the file rand, made the first time that the source reads it."""
        if key not in self.ids:
            attr = Attribute(RAND_SEED, 0)
            prefix, self.prefix = self.prefix, ""
            self.add(Obj("variable", "rand.seed", RAND_SEED, attrs={"value": attr}), key)
            self.prefix = prefix
        return self.ids[key]

    def safe_known(self, node: Node | None):
        if node is None:
            return None
        try:
            return self.known(node)
        except NotKnown:
            return None

    def relink(self, node: Node) -> Node:
        """The node with each name built from a string in a copy of a foreach written as a
        reference to its declaration (Rule names-from-values)."""
        if not self.built:
            return node
        if isinstance(node, Name) and len(node.parts) == 1 and node.parts[0] in self.built:
            ref = Ref(node.parts[0], self.built[node.parts[0]], node.pos)
            t = self.prover.types.get(ref.decl, new.UNKNOWN)
            if new.has_none(self.prover.type_of_node(node)) and not new.has_none(t):
                # The copy may be none where it is read here (Rule foreach-bounded-length).
                d = self.resolved.decls[ref.decl]
                if d.kind == "variable":
                    # A key of its own, which has no value, so that the read is not folded.
                    key = max(self.resolved.decls) + 1
                    self.resolved.decls[key] = Decl(key, ref.text, "binding", node.pos)
                    self.maybe_absent[key] = ref.decl
                    ref = Ref(ref.text, key, node.pos)
                self.prover.name_types[id(ref)] = (ref, new.union(t, new.NONE))
            return ref
        if isinstance(node, Form):
            items = tuple(self.relink(x) for x in node.items)
            if any(a is not b for a, b in zip(items, node.items, strict=True)):
                return Form(items, node.pos)
        return node

    def expr(self, node: Node, env: dict) -> Expr:
        """An expression of the model, folded to its value when it is known when compiling, with
        the range that the prover gives it."""
        node = self.relink(node)
        if self.frame is not None:
            return _framed(self._expr_checked(node, env), self.frame)
        return self._expr_checked(node, env)

    def _expr_checked(self, node: Node, env: dict) -> Expr:
        e = self._expr(node, env)
        if e.range is None and not e.known:
            r = self.prover_range(node)
            if r is not None:
                e = dataclasses.replace(e, range=(float(r[0]), float(r[1])))
        return e

    def prover_range(self, node: Node):
        from mathterpiece.middle.prove import _rng

        try:
            return _rng(self.prover.expr(node))
        except Exception:
            return None

    def _expr(self, node: Node, env: dict) -> Expr:
        if self.base_env:
            env = {**self.base_env, **env}
        t = self.type_of(node)
        try:
            v = self.known(node, env)
            # A record is not folded: it stays the namespace object whose fields it reads.
            if not _has_closure(v) and not isinstance(v, dict):
                if v is None and not _holds_none(t):
                    # A value is written with a type that holds it (Rule mtpc-values).
                    t = old.NONE
                return _lit(t, v)
        except NotKnown:
            pass
        if _label(node) == "font" and len(node.items) > 1 and isinstance(node.items[1], NoneLit):
            # A font with no name is a value, which the check above leaves out with the records
            # (Rule font-parts).
            try:
                return _lit(old.FONT, self.known(node, env))
            except NotKnown:
                given = {_label(x): x.items[1] for x in node.items[2:] if _label(x) in FONT_PARTS}
                return self.font_expr([self.font_part(p, given.get(p), env) for p in FONT_PARTS])
        if isinstance(node, Ref):
            return self.ref(node, t, env)
        i = None
        if isinstance(node, Name) and len(node.parts) == 1:
            # A name built from a string, which the expand step finds by its text.
            i = self.object_named(node.parts[0])
        if i is not None:
            obj = self.model.objects[i]
            if obj.kind == "variable":
                return Expr("read", obj.value.type, (i, None, None), frozenset({(i, None)}))
            return Expr("obj", obj.type, (i,))
        if not isinstance(node, Form) or not node.items:
            return _lit(t, None)
        label = _label(node)
        items = node.items
        root = self.drawn_root(node)
        if root is not None:
            return self.name_while_drawing(node, root, t, env)
        if label == "name" and len(items) == 2:
            # (name S) that no copy of a foreach wrote out: S is known when compiling, and
            # (name obj.name) is obj (Rule names-from-values).
            saved = self.evaluator.object_name
            self.evaluator.object_name = self.prover.object_name
            try:
                text = self.known(items[1])
            except NotKnown:
                text = None
            finally:
                self.evaluator.object_name = saved
            if isinstance(text, str):
                return self.expr(self.written_name(text, node), env)
        if label == "if":
            parts = [self.expr(x, env) for x in items[1:4]]
            if len(parts) == 3 and parts[1].type == parts[2].type == old.FONT:
                # The prove step gives a font with no name no type.
                t = old.FONT
            return Expr("if", t, tuple(parts), _deps(*parts))
        if label == "list-of":
            parts = [self.expr(x, env) for x in items[1:]]
            return Expr("list", t, tuple(parts), _deps(*parts))
        if label == "point-of":
            parts = [self.expr(x, env) for x in items[1:3]]
            return Expr("list", t, tuple(parts), _deps(*parts))
        if label == "color-of":
            # Written as a call of a built-in, as or? is (Rule mtpc-expressions).
            part = self.expr(items[1], env)
            return Expr("color-of", t, (part,), part.deps)
        if label == "let":
            inner = dict(env)
            bound = []
            saved = dict(self.values)
            for pair in items[1].items:
                key = pair.items[0].decl
                local = f"{pair.items[0].text}#{key}"
                e = self.expr(pair.items[1], inner)
                inner[key] = local
                bound.append((local, e))
                # The string of a (name S) in the body may read it.
                value = self.safe_known(pair.items[1])
                if value is not None:
                    self.values[key] = value
            body = self.expr(items[2], inner)
            for pair in items[1].items:
                self.values.pop(pair.items[0].decl, None)
            self.values.update(saved)
            return Expr("let", t, (tuple(bound), body), _deps(body, *(e for _, e in bound)))
        if label == "fn":
            return self.fn(node, t, env)
        if label == ".":
            return self.part(node, t, env)
        if label in ("free", "as", "const"):
            return self.expr(items[-1], env)
        if label == "is" and len(items) == 3:
            return self.membership(node, env)
        if label == "or?":
            parts = [self.expr(x, env) for x in items[1:]]
            return Expr("or?", t, tuple(parts), _deps(*parts))
        fn = items[0]
        args = [x for x in items[1:] if not _named(x)]
        if isinstance(fn, Ref) and fn.decl in self.rand_names:
            return self.random(self.rand_names[fn.decl], node, args, t, env)
        if isinstance(fn, Ref):
            decl = self.resolved.decls.get(fn.decl)
            if decl is not None and decl.kind == "builtin" and fn.text == "unwrap" and args:
                # The prove step has shown that the value is never none, so the call does
                # nothing while drawing.
                inner = self.expr(args[0], env)
                return dataclasses.replace(inner, type=t)
            if decl is not None and decl.kind == "builtin":
                return self.builtin(fn.text, node, args, t, env)
            if fn.decl in self.fids or fn.decl in self.evaluator.functions:
                fid = self.fids.get(fn.decl)
                if fid is None:
                    return _lit(t, None)
                f = self.model.functions[fid]
                parts = [
                    self.argument(x, f.params[k].type if k < len(f.params) else None, env)
                    for k, x in enumerate(args)
                ]
                parts += self.defaults_of(fn.decl, f, len(parts))
                return Expr("call", t, (fid, *parts), _deps(*parts) | f.deps)
        f = self.expr(fn, env)
        parts = [self.expr(x, env) for x in args]
        return Expr("apply", t, (f, *parts), _deps(f, *parts))

    def argument(self, node: Node, t: old.Type | None, env: dict) -> Expr:
        """An argument of a call. A font written in place is a value (Rule font-parts)."""
        if t is not None and _is_font(t) and _label(node) == "font":
            try:
                return _lit(t, self.known(node, env))
            except NotKnown:
                pass
        return self.expr(node, env)

    def defaults_of(self, key: int, f: FuncDef, given: int) -> list[Expr]:
        """The default of each parameter that a call with given arguments leaves out, since a call
        is written with every argument (Rule mtpc-expressions)."""
        keys = self.evaluator.functions.get(key, ((), None))[0]
        defaults = self.evaluator.defaults.get(key, {})
        out = []
        for k, p in list(zip(keys, f.params, strict=False))[given:]:
            d = defaults[k]
            if isinstance(d, tuple):
                v = d[1]
            else:
                e = self.argument(d, p.type, {})
                if not e.known:
                    out.append(e)
                    continue
                v = new.held(e.value, self.prover.types[k])
            ends = self.modular_ends(k)
            if ends is not None:
                v = wrap(v, *ends)
            out.append(_lit(p.type if v is not None else old.NONE, v))
        return out

    def drawn_root(self, node: Node) -> Form | None:
        """The (name S) of which an expression is a part, when S is known only while drawing."""
        while _label(node) == "." and len(node.items) == 3:
            node = node.items[1]
        if _label(node) != "name" or node.pos not in self.prover.name_choices:
            return None
        return node if self.known_or_not(node.items[1]) is NOT_KNOWN else None

    def name_while_drawing(self, node: Form, root: Form, t: old.Type, env: dict) -> Expr:
        """A part of (name S), with S known only while drawing, by the name that S spells: S is
        worked out once and compared with each name that it may spell (Rule mtpc-expressions)."""
        key = max(self.resolved.decls) + 1
        self.resolved.decls[key] = Decl(key, "name", "binding", root.pos)
        local = f"name#{key}"
        texts = [
            text
            for fixed, text in self.prover.name_choices[root.pos]
            if all(self.values.get(k, v) == v for k, v in fixed.items())
        ]
        parts = []
        for text in dict.fromkeys(texts):
            first, *rest = text.split(".")
            whole: Node = self.named_by(first, root)
            for part in rest:
                whole = Form((Name((".",), root.pos), whole, StrLit(part, root.pos)), root.pos)
            parts.append((text, self.expr(_with_root(node, root, whole), env)))
        if not parts:
            return _lit(t, None)
        if len(parts) == 1:
            return parts[0][1]
        string = self.expr(root.items[1], env)
        here = Expr("local", string.type, (local,))
        clauses = tuple(
            (Expr("=", old.BOOL, (here, _lit(old.STRING, text))), e) for text, e in parts[:-1]
        )
        deps = _deps(*(e for _, e in parts))
        chosen = Expr("cond", t, (clauses, parts[-1][1]), deps)
        return Expr("let", t, (((local, string),), chosen), deps | string.deps)

    def named_by(self, text: str, root: Form) -> Node:
        """A reference to the declaration that a name refers to where (name S) is written."""
        key = self.prover.name_keys.get((root.pos, text))
        if key is not None and key > 0:
            return Ref(text, key, root.pos)
        name = Name((text,), root.pos)
        t = self.prover.types.get(key, new.UNKNOWN)
        if new.has_none(self.prover.type_of_node(root)):
            t = new.union(t, new.NONE)
        self.prover.name_types[id(name)] = (name, t)
        return name

    def ref(self, node: Ref, t: old.Type, env: dict) -> Expr:
        if node.decl in env:
            bound = env[node.decl]
            if isinstance(bound, Expr):
                return bound
            if bound == "pointer":
                return Expr("local", old.POINT, (bound,))
            return Expr("local", t, (bound,))
        if node.decl in self.maybe_absent:
            return self.read_of_copy(node, t)
        decl = self.resolved.decls.get(node.decl)
        if decl is not None and decl.kind == "builtin":
            if node.text in CONSTANTS:
                return _lit(old.REAL, CONSTANTS[node.text])
            return Expr("builtinfunc", t, (RUNTIME_NAMES.get(node.text, node.text),))
        if node.decl in self.fids:
            return Expr("func", t, (self.fids[node.decl], ()))
        if self.rand_names.get(node.decl) == "seed":
            self.seed_object(node.decl)
        self.lower_lazy(node.decl)
        i = self.ids.get(node.decl)
        if i is None and isinstance(self.values.get(node.decl), Closure):
            return self.closure(self.values[node.decl], t, node)
        if i is None:
            v = self.values.get(node.decl)
            if isinstance(v, tuple) and v[:1] == ("builtin",):
                return Expr("builtinfunc", t, (RUNTIME_NAMES.get(v[1], v[1]),))
            return _lit(t, None)
        obj = self.model.objects[i]
        if obj.kind == "variable":
            if _seed_core(obj.value.type):
                t = obj.value.type
            return Expr("read", t, (i, None, None), frozenset({(i, None)}))
        return Expr("obj", obj.type, (i,))

    def read_of_copy(self, node: Ref, t: old.Type) -> Expr:
        """A read of a variable of a copy of a foreach from where the copy may be none, which is
        none while it is (Rule foreach-bounded-length)."""
        i = self.ids[self.maybe_absent[node.decl]]
        obj = self.model.objects[i]
        out = Expr("read", obj.value.type, (i, None, None), frozenset({(i, None)}))
        for test in reversed(self.below.get(i, ())):
            here = self.expr(test, {})
            out = Expr("if", t, (here, out, _lit(t, None)), _deps(here, out))
        return out

    def closure(self, f: Closure, t: old.Type, node: Node) -> Expr:
        """A function known when compiling that a name holds, such as a parameter of an
        animation, as an entry of functions."""
        if f.decl in self.fids:
            return Expr("func", t, (self.fids[f.decl], ()))
        saved = self.values
        self.values = {**saved, **f.env}
        for key in f.params:
            self.values.pop(key, None)
        try:
            return self.function_of(f.params, f.body, t, {}, node)
        finally:
            self.values = saved

    def part(self, node: Form, t: old.Type, env: dict) -> Expr:
        whole_node, key = node.items[1], node.items[2]
        if not isinstance(key, StrLit):
            try:
                known = self.known(key, env)
            except NotKnown:
                known = None
            if isinstance(known, str):
                # A string known when compiling chooses an attribute or a member by name, as a
                # string literal does (Rule dot-name-part).
                key = StrLit(known, key.pos)
                node = Form((*node.items[:2], key), node.pos)
        if isinstance(whole_node, Ref) and isinstance(key, StrLit):
            self.lower_lazy(whole_node.decl)
            member = self.palette_members.get((whole_node.decl, key.value))
            if member is not None and self.model.objects[member].kind == "namespace":
                return Expr("obj", self.model.objects[member].type, (member,))
            if member is not None:
                return Expr("read", t, (member, None, None), frozenset({(member, None)}))
        i = self.object_id(whole_node, env) if isinstance(key, StrLit) else None
        if i is not None and (fixed := self.fixed_position(i, key.value, t)) is not None:
            return fixed
        if i is not None:
            obj = self.model.objects[i]
            member = self.member_named(i, key.value)
            if member is not None and self.model.objects[member].kind == "variable":
                # A field of a record holds a value.
                return Expr("read", t, (member, None, None), frozenset({(member, None)}))
            if member is not None:
                return Expr("obj", self.model.objects[member].type, (member,))
            if obj.kind != "variable":
                label = key.value
                if label == "name":
                    return _lit(t, obj.name)
                if label == "doc":
                    # The docstring of a shape or of the scene, known when compiling.
                    return _lit(t, obj.data.get("doc") or "")
                if obj.kind == "group" and label == "fixed-size":
                    # Known when compiling (Rule fixed-size-groups).
                    return _lit(t, bool(obj.data.get("fixed-size")))
                if obj.kind == "group" and label == "clip":
                    clip = obj.data.get("clip")
                    if clip is None:
                        return _lit(t, None)
                    return Expr("obj", self.model.objects[clip].type, (clip,))
                if (
                    label == "pos"
                    and "x" in obj.attrs
                    and "y" in obj.attrs
                    and "pos" not in obj.attrs
                ):
                    parts = [
                        Expr("read", old.REAL, (i, c, None), frozenset({(i, c)}))
                        for c in ("x", "y")
                    ]
                    return Expr("list", old.POINT, tuple(parts), _deps(*parts))
                if obj.kind == "instance" and label not in obj.attrs and self.has(i, label):
                    # An attribute that a collection may set, read on each shape of the body
                    # (Rule spreads).
                    return self.spread(i, label, t)
                if label == "shift" and "shift-x" in obj.attrs:
                    return self.shift(i)
                if (
                    obj.kind in ("group", "row", "column")
                    and label not in obj.attrs
                    and label not in ("members", "name")
                ):
                    return self.spread(i, label, t)
                if label == "members" and obj.kind in ("scene", "group", "row", "column"):
                    # The members of a container are known when compiling (Rule members).
                    parts = [Expr("obj", self.model.objects[m].type, (m,)) for m in obj.members]
                    return Expr("list", t, tuple(parts))
                if label == "pos":
                    parts = [
                        Expr("read", old.REAL, (i, c, None), frozenset({(i, c)}))
                        for c in ("x", "y")
                    ]
                    return Expr("list", old.POINT, tuple(parts), _deps(*parts))
                return Expr("read", t, (i, label, None), frozenset({(i, label)}))
        whole = self.expr(whole_node, env)
        if isinstance(key, StrLit):
            if key.value == "name" and whole.op == "obj":
                return _lit(t, self.model.objects[whole.args[0]].name)
            if (
                whole.op == "obj"
                and (fixed := self.fixed_position(whole.args[0], key.value, t)) is not None
            ):
                return fixed
            if whole.op == "obj" and key.value not in ("name",):
                member = self.member_named(whole.args[0], key.value)
                if member is not None and self.model.objects[member].kind == "variable":
                    return Expr("read", t, (member, None, None), frozenset({(member, None)}))
                if member is not None:
                    return Expr("obj", self.model.objects[member].type, (member,))
                i = whole.args[0]
                if key.value == "shift" and "shift-x" in self.model.objects[i].attrs:
                    return self.shift(i)
                if key.value == "pos":
                    parts = [
                        Expr("read", old.REAL, (i, c, None), frozenset({(i, c)}))
                        for c in ("x", "y")
                    ]
                    return Expr("list", old.POINT, tuple(parts), _deps(*parts))
                return Expr("read", t, (i, key.value, None), frozenset({(i, key.value)}))
            if key.value == "length" and whole.op == "list" and not whole.known:
                return _lit(t, len(whole.args))
            if key.value in ("x", "y") and whole.type in (old.POINT, old.Maybe(old.POINT)):
                return Expr(
                    "part", t, (whole, _lit(old.INT, 0 if key.value == "x" else 1)), whole.deps
                )
            return Expr("part", t, (whole, key.value), whole.deps)
        k = self.expr(key, env)
        return Expr("part", t, (whole, k), _deps(whole, k))

    def fn(self, node: Form, t: old.Type, env: dict) -> Expr:
        params_node = node.items[1]
        keys = (
            [params_node.decl]
            if isinstance(params_node, Def)
            else [_param_key(p) for p in params_node.items]
        )
        return self.function_of(keys, node.items[2], t, env, node)

    def function_of(self, keys: list, body_node: Node, t: old.Type, env: dict, node: Node) -> Expr:
        inner = dict(env)
        params = []
        ft = t if isinstance(t, old.FuncT) else None
        for k, key in enumerate(keys):
            local = f"{self.resolved.decls[key].text}#{key}"
            inner[key] = local
            pt = ft.params[k] if ft is not None and k < len(ft.params) else old.REAL
            params.append(Param(local, pt))
        # The body of a function reads in the frame of the expression that calls it (Rule
        # mtpc-frames).
        saved, self.frame = self.frame, "caller"
        try:
            body = self.expr(body_node, inner)
        finally:
            self.frame = saved
        fid = len(self.model.functions)
        f = FuncDef(None, tuple(params), body.type, body, body.deps, node.pos)
        self.model.functions.append(f)
        own = {p.name for p in params}
        captured = tuple(sorted(_locals(body) - own))
        return Expr("func", t, (fid, captured), body.deps)

    def builtin(self, name: str, node: Form, args: list, t: old.Type, env: dict) -> Expr:
        if name in BOX_POINTS:
            return self.anchor(name, args, t, env)
        parts = [self.expr(x, env) for x in args]
        named = [x for x in node.items[1:] if _named(x)]
        if name == "concat":
            return self.format(parts, t)
        if name == "fmt":
            spec = parts[1].value if len(parts) > 1 and parts[1].known else None
            return Expr("format", old.STRING, ((parts[0], spec or ""),), parts[0].deps)
        if name == "range":
            # The runtime takes range as LO, HI, how the list is spaced, and by how much: (gap G)
            # by default with G 1, or (num K).
            given = {_label(x): x for x in named}
            by = "num" if "num" in given else "gap"
            step = self.expr(given[by].items[1], env) if by in given else _lit(old.INT, 1)
            parts = [*parts[:2], _lit(old.STRING, by), step]
            return Expr("range", t, tuple(parts), _deps(*parts))
        if name in ("min", "max") and any(_label(x) == "key" for x in named):
            # The item with the smallest or the largest key, a function of the runtime's own.
            key = next(x for x in named if _label(x) == "key")
            parts = [*parts, self.expr(key.items[1], env)]
            return Expr(f"{name}-by", t, tuple(parts), _deps(*parts))
        for x in named:
            parts.append(self.expr(x.items[1], env))
        op = RUNTIME_NAMES.get(name, name)
        out = Expr(op, t, tuple(parts), _deps(*parts))
        ends = self.modular_ends(node) if name in ("+", "-") else None
        return self.wrapped(out, ends) if ends is not None else out

    def has(self, i: int, label: str) -> bool:
        """Whether a shape has an attribute, of its own or as a spread (Rule spreads)."""
        obj = self.model.objects[i]
        if label in obj.attrs:
            return True
        if obj.kind in COLLECTION_ATTRIBUTES or obj.kind == "instance" and label in ANY_DEFAULT:
            return any(self.has(m, label) for m in obj.members)
        return label == "pos" and "x" in obj.attrs and "y" in obj.attrs

    def spread(self, i: int, label: str, t: old.Type) -> Expr:
        """The attribute of each member, or none for a member that has no such attribute. That of
        a group among them is a spread too (Rule spreads)."""
        item = t.item if isinstance(t, old.ListT) else t
        inner = item.inner if isinstance(item, old.Maybe) else item
        nested = inner if isinstance(inner, old.ListT) else old.ListT(inner)
        groups = any(
            self.model.objects[m].members and self.has(m, label)
            for m in self.model.objects[i].members
        )
        parts = []
        for m in self.model.objects[i].members:
            attrs = self.model.objects[m].attrs
            if label in attrs:
                # Beside a group, the item type is not the type of the attribute of a shape.
                one = attrs[label].type if groups else item
                parts.append(Expr("read", one, (m, label, None), frozenset({(m, label)})))
            elif not self.has(m, label):
                parts.append(_lit(old.NONE if hasattr(old, "NONE") else t, None))
            elif self.model.objects[m].members:
                parts.append(self.spread(m, label, nested))
            else:
                # A shape holds its position as x and y.
                xy = [Expr("read", old.REAL, (m, c, None), frozenset({(m, c)})) for c in ("x", "y")]
                parts.append(Expr("list", old.POINT, tuple(xy), _deps(*xy)))
        return Expr("list", t, tuple(parts), _deps(*parts))

    def shift(self, i: int) -> Expr:
        """The shift of a shape, the point of its shift-x and its shift-y
        (docs/spec/data-model.md, the part "Objects")."""
        parts = [
            Expr("read", old.REAL, (i, c, None), frozenset({(i, c)}))
            for c in ("shift-x", "shift-y")
        ]
        return Expr("list", old.POINT, tuple(parts), _deps(*parts))

    def fixed_position(self, i: int, label: str, t: old.Type) -> Expr | None:
        """The position, x or y of a member of a fixed-size group, read in an expression written
        outside the group: the position of the group, at its shift (Rule fixed-size-positions).
        None for any other read."""
        if label not in ("pos", "x", "y"):
            return None
        inside = set()
        j = self.frame if isinstance(self.frame, int) else None
        while j is not None:
            inside.add(j)
            j = self.model.objects[j].parent
        group = None
        j = self.model.objects[i].parent
        while j is not None:
            if self.model.objects[j].data.get("fixed-size") and j not in inside:
                group = j
            j = self.model.objects[j].parent
        if group is None:
            return None
        deps = frozenset({(group, "shift-x"), (group, "shift-y")})
        pos = Expr("read", old.POINT, (group, "pos", None), deps)
        if label == "pos":
            return pos
        return Expr("part", t, (pos, _lit(old.INT, 0 if label == "x" else 1)), deps)

    def anchor(self, side: str, args: list, t: old.Type, env: dict) -> Expr:
        """A point on the box of a shape (Rule box-points), which the runtime works out from the
        shape's attributes and those of its members."""
        target = self.expr(args[0], env)
        gap = self.expr(args[1], env) if len(args) > 1 else _lit(old.INT, 0)
        deps = set(target.deps) | set(gap.deps)
        if target.op == "obj":
            deps |= self.box_deps(target.args[0])
        return Expr("anchor", t, (side, target, gap, None), frozenset(deps))

    def box_deps(self, i: int) -> set:
        obj = self.model.objects[i]
        deps = {(i, a) for a in obj.attrs}
        if obj.data.get("fixed-size"):
            # Its members are measured in pixels, so its box is its position, of no size.
            return deps
        for m in obj.members:
            deps |= self.box_deps(m)
        if obj.data.get("clip") is not None:
            # A clip cuts the box of its container.
            deps |= self.box_deps(obj.data["clip"])
        if "layout" in obj.data:
            deps |= self.layout_deps(i)
        return deps

    def format(self, parts: list[Expr], t: old.Type) -> Expr:
        pieces = []
        for p in parts:
            if p.known and isinstance(p.value, str):
                pieces.append(p.value)
            elif p.op == "format":
                pieces.extend(p.args)
            else:
                pieces.append((p, ""))
        deps = _deps(*parts)
        return Expr("format", old.STRING, tuple(pieces), deps)


BOX_POINTS = frozenset("top bottom left right top-left top-right bottom-left bottom-right".split())
WRITER_KINDS = frozenset(
    """slider range-slider dial number-field text-field toggle select multi-select button play
    stepper on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter on-leave
    on-show on-hide on-view on-ready on-live on-quiet""".split()
)
LISTENERS_ON_VIEWS = frozenset({"on-view", "on-ready", "on-live", "on-quiet"})
FONT_PARTS = ("family", "style", "weight", "size")

CONTROLS_WITH_TARGET = frozenset(
    "slider range-slider dial number-field text-field toggle select multi-select".split()
)
_STEP_AND_TICKS = {"step": (old.Maybe(old.REAL), None), "ticks": (old.Maybe(old.REAL), None)}
_TRACK = {"from": (old.REAL,), "to": (old.REAL,), **_STEP_AND_TICKS}
# The attributes of each control with a target, beside its label: their types, and the default of
# each that has one (Rule mtpc-control-entries).
CONTROL_ATTRIBUTES = {
    "slider": _TRACK,
    "range-slider": _TRACK,
    "dial": _STEP_AND_TICKS,
    "number-field": {
        "step": (old.REAL, 1),
        "buttons": (old.BOOL, True),
        "typing": (old.BOOL, True),
    },
    "select": {
        "kind": (old.Refine(old.STRING, (("one-of", ("menu", "buttons", "radio")),)), "menu")
    },
    "multi-select": {
        "kind": (old.Refine(old.STRING, (("one-of", ("menu", "buttons", "checkbox")),)), "menu")
    },
}


def _without_conditions(t: old.Type) -> old.Type:
    """A type without none and without its conditions."""
    while isinstance(t, (old.Maybe, old.Refine)):
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return t


def _is_dice_roll(x: Node, lowerer) -> bool:
    return (
        isinstance(x, Form)
        and isinstance(x.items[0], Ref)
        and lowerer.rand_names.get(x.items[0].decl) == "dice-roll"
    )


def _let_body(x: Form) -> Node:
    """The body of a let, with the value of each of its names in place of the name."""
    body = x.items[-1]
    for pair in reversed(x.items[1].items):
        body = _substituted(body, pair.items[0].decl, pair.items[1])
    return body


def _is_movement(x: Node, lowerer) -> bool:
    if _label(x) == "let" and len(x.items) == 3:
        return _is_movement(_let_body(x), lowerer)
    if _label(x) in ("move", "with-lag") or _is_dice_roll(x, lowerer):
        return True
    if _label(x) == "if" and len(x.items) == 4:
        # A guard is never an if (Rule writer-guards), so an if here has movements as branches.
        return _is_movement(x.items[2], lowerer) or _is_movement(x.items[3], lowerer)
    if isinstance(x, Ref):
        return x.decl in lowerer.movements or x.decl in lowerer.animations
    return (
        isinstance(x, Form)
        and isinstance(x.items[0], Ref)
        and x.items[0].decl in lowerer.animations
    )


def _duration(step) -> float:
    """The seconds of a step whose durations are all known."""
    if step[0] == "move":
        return float(step[3])
    if step[0] == "wait":
        return float(step[1])
    if step[0] == "in-order":
        return sum(_duration(s) for s in step[1:])
    if step[0] == "at-once":
        return max((_duration(s) for s in step[1:]), default=0.0)
    if step[0] == "loop":
        return _duration(step[2]) * (step[1] or 1)
    if step[0] == "if":
        # Both branches last the same time (Rule known-durations).
        return _duration(step[2])
    return 0.0


def default_attributes(kind: str) -> frozenset:
    """The attributes that a (defaults …) may set on a shape of a kind (Rule default-attributes)."""
    out = set(_merged("shape")["named"]) - set(FRAME) - {"doc"}
    if kind == "text":
        out -= {"stroke", "stroke-width", "dash", "dash-offset", "line-cap", "line-join", "drawn"}
        out |= {"halign", "valign", "face"}
    if kind in ("line", "polyline", "bezier", "arc"):
        out |= {"head-start", "head-end", "head-size"}
    if kind in ("group", "row", "column"):
        out |= {"fixed-size"}
    return frozenset(out)


ANY_DEFAULT = frozenset().union(*(default_attributes(k) for k in SHAPE_KINDS))


def _doc(node: Form) -> str | None:
    """The docstring of a declaration, from its (doc S)."""
    for x in node.items[2:]:
        if _label(x) == "doc" and len(x.items) == 2 and isinstance(x.items[1], StrLit):
            return x.items[1].value
    return None


def _has_closure(v) -> bool:
    if (
        isinstance(v, Closure)
        or isinstance(v, tuple)
        and v[:1]
        in (
            ("builtin",),
            ("steps",),
            ("movement",),
        )
    ):
        return True
    if isinstance(v, (list, tuple)):
        return any(_has_closure(x) for x in v)
    return False


def _with_root(node: Form, root: Form, whole: Node) -> Node:
    """A part of root as the same part of whole."""
    if node is root:
        return whole
    return Form((node.items[0], _with_root(node.items[1], root, whole), node.items[2]), node.pos)


def _walk_forms(node: Node):
    if isinstance(node, Form):
        yield node
        for x in node.items:
            yield from _walk_forms(x)


def _nullable(node: Form) -> bool:
    """Whether a shape is declared H|none."""
    head = node.items[0]
    return _label(head) == "type-union" and any(
        isinstance(t, NoneLit) or _text(t) == "none" for t in head.items[1:]
    )


def _param_defaults(params) -> dict:
    """The default of each parameter that has one, by the parameter's key."""
    out = {}
    for p in params:
        if isinstance(p, Form) and len(p.items) > 2 and not _is_condition(p.items[2]):
            out[_param_key(p)] = p.items[2]
    return out


def _nested(forms):
    """The forms, and the forms inside each let and foreach among them, at any depth."""
    for f in forms:
        yield f
        if _label(f) in ("let", "foreach"):
            yield from _nested(f.items[2 if _label(f) == "let" else 3 :])


def _is_func_head(f: Form) -> bool:
    head = f.items[0]
    return isinstance(head.items[1], Name) and head.items[1].parts[0] == "func"


def _param_key(p: Node) -> int:
    return p.decl if isinstance(p, Def) else p.items[1].decl


def _key(name: Node) -> int | None:
    return name.decl if isinstance(name, Def) else None


def _text(name: Node) -> str | None:
    if isinstance(name, Def):
        return name.text
    if isinstance(name, Name):
        return name.parts[0]
    return None


def _shape_kind(node: Form) -> str | None:
    label = _label(node)
    if label in SHAPE_KINDS:
        return label
    head = node.items[0]
    if _label(head) == "type-union":
        for t in head.items[1:]:
            if isinstance(t, Name) and t.parts[0] in SHAPE_KINDS:
                return t.parts[0]
    return None


def _attr_type(label: str, spec: dict) -> old.Type:
    t = signature_type(spec.get("value"))
    return old_type(t) if t is not None else old.REAL


def _named(x: Node) -> bool:
    return (
        isinstance(x, Form)
        and bool(x.items)
        and isinstance(x.items[0], Name)
        and _label(x)
        not in (
            "if",
            "let",
            "fn",
            "list-of",
            "point-of",
            ".",
            "name",
            "free",
            "or?",
            "as",
            "type-of",
            "rec",
            "color-of",
            "move",
            "with-lag",
            "foreach",
            # A font with no name, which is a value.
            "font",
        )
    )


def _reads(node: Node) -> bool:
    """Whether an expression reads a container, and so is bound (Rule variables)."""
    if isinstance(node, Ref):
        return True
    if isinstance(node, Form) and node.items:
        rest = any(_reads(x) for x in node.items[1:])
        return rest or isinstance(node.items[0], Form) and _reads(node.items[0])
    return False


def _refs(node: Node) -> set:
    if isinstance(node, Ref):
        return {node.decl}
    if isinstance(node, Form):
        out = set()
        for x in node.items:
            out |= _refs(x)
        return out
    return set()


def _locals(e: Expr) -> set:
    if e.op == "local":
        return {e.args[0]}
    out = set()
    for a in e.args:
        if isinstance(a, Expr):
            out |= _locals(a)
        elif isinstance(a, tuple):
            for b in a:
                if isinstance(b, Expr):
                    out |= _locals(b)
                elif isinstance(b, tuple):
                    out |= {x for y in b if isinstance(y, Expr) for x in _locals(y)}
    if e.op == "func":
        out |= set(e.args[1])
    if e.op == "let":
        # Every let name ends in the key of its own declaration, so none of them is also bound
        # outside this let.
        out -= {name for name, _ in e.args[0]}
    return out


def _plain_type(t: old.Type) -> old.Type:
    """A type without none and without its conditions."""
    while isinstance(t, (old.Maybe, old.Refine)):
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return t


def _move_targets(step) -> list:
    """The targets of the moves of a step of an animation."""
    if not isinstance(step, (tuple, list)) or not step:
        return []
    if step[0] == "move":
        return [tuple(step[1])]
    out = []
    for x in step[1:]:
        out += _move_targets(x)
    return out


def _objects_of(e) -> list:
    """The objects that an expression names by id."""
    if not isinstance(e, Expr):
        return []
    out = [e.args[0]] if e.op == "obj" else []
    for a in e.args:
        out += _objects_of(a)
    return out


def _framed(e, frame):
    """e with each read and each box point that has no frame read in the given frame."""
    if not isinstance(e, Expr) or e.known:
        return e
    args = tuple(_framed(a, frame) if isinstance(a, Expr) else a for a in e.args)
    if e.op == "read" and len(args) == 3 and args[2] is None:
        args = (args[0], args[1], frame)
    elif e.op == "anchor" and len(args) == 4 and args[3] is None:
        args = (*args[:3], frame)
    return dataclasses.replace(e, args=args) if args != e.args else e


def _modular_ends(t: new.Type) -> tuple | None:
    t = new.without_none(t)
    while isinstance(t, (new.Refined, new.NoRange)):
        t = t.base
    return (t.lo, t.hi) if isinstance(t, new.Modular) else None


def _strip_ranges(t: new.Type) -> new.Type:
    """A type without the ranges that the prover worked out, which the model does not hold."""
    if isinstance(t, (new.Refined, new.NoRange)):
        return _strip_ranges(t.base)
    if isinstance(t, new.ListT):
        return new.ListT(_strip_ranges(t.item))
    if isinstance(t, new.Union):
        return new.union(*(_strip_ranges(m) for m in t.members))
    if isinstance(t, new.FuncT):
        params = None if t.params is None else tuple(_strip_ranges(p) for p in t.params)
        return new.FuncT(params, _strip_ranges(t.result))
    return t


def _default_value(t: new.Type):
    """The default value of a type (Rule type-values)."""
    base = new.without_none(t)
    if new.has_none(t):
        return None
    if isinstance(base, new.Refined):
        if base.one_of:
            # The first choice that meets the other conditions (Rule type-values).
            for c in base.one_of:
                above = base.lo is None or (c > base.lo if base.lo_open else c >= base.lo)
                below = base.hi is None or (c < base.hi if base.hi_open else c <= base.hi)
                if above and below and (base.length is None or len(c) == base.length):
                    return c
            return base.one_of[0]
        if _strip(base) == new.STRING:
            return ""
        v = new.default_number(base)
        if v is None:
            return 0
        return float(v) if _strip(base) == new.REAL else _plain(v)
    core = _strip(base)
    if core == new.Obj("font"):
        return _default_font()
    return {
        new.INT: 0,
        new.RATIO: 0,
        new.REAL: 0.0,
        new.COMPLEX: 0j,
        new.BOOL: False,
        new.STRING: "",
        new.COLOR: "#000000ff",
        new.POINT: (0.0, 0.0),
    }.get(core, _default_list(base) if isinstance(base, new.ListT) else None)


def _default_font() -> dict:
    """The font of the defaults of a font (Rule type-values)."""
    named = _merged("font")["named"]
    return {part: _Lowerer.default(named[part], "font", part) for part in FONT_PARTS}


def _default_list(t: new.ListT) -> list:
    """A list of a known length holds that many default items, and any other list is empty."""
    if t.length is None:
        return []
    return [_default_value(t.item) for _ in range(t.length)]


def _builtin_refs(node: Node) -> Node:
    """A default written in a signature, with the names of built-in functions as Refs that the
    evaluator reads as built-ins."""
    from mathterpiece.middle.resolve import Decl

    if isinstance(node, Name) and len(node.parts) == 1 and isinstance(node.parts[0], str):
        return Ref(node.parts[0], -1, node.pos)
    if isinstance(node, Form):
        head, *rest = node.items
        if _label(node) in ("point-of", "list-of", "color-of"):
            # Forms that the evaluator reads by their head, which stays a name.
            return Form((head, *(_builtin_refs(x) for x in rest)), node.pos)
        return Form(tuple(_builtin_refs(x) for x in node.items), node.pos)
    _ = Decl
    return node


__all__ = ["lower", "old_type", "Closure", "NoneLit", "SIGNATURES", "SHAPE_ATTRIBUTES", "math"]


def _seed_core(t: old.Type) -> bool:
    while isinstance(t, (old.Maybe, old.Refine)):
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return t == RAND_SEED


def _as_seed(t: old.Type) -> old.Type:
    """t, an int with its conditions, as the type rand-seed with the same conditions."""
    if isinstance(t, old.Maybe):
        return old.Maybe(_as_seed(t.inner))
    if isinstance(t, old.Refine):
        return old.Refine(_as_seed(t.base), t.constraints)
    return RAND_SEED


def _strip_const(t: old.Type) -> old.Type:
    """A type without the condition const."""
    if not isinstance(t, old.Refine):
        return t
    kept = tuple(c for c in t.constraints if c != ("const",))
    return dataclasses.replace(t, constraints=kept) if kept else t.base


def _is_const(t: old.Type) -> bool:
    while isinstance(t, old.Maybe):
        t = t.inner
    return isinstance(t, old.Refine) and ("const",) in t.constraints


def _is_font(t: old.Type) -> bool:
    while isinstance(t, (old.Maybe, old.Refine)):
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return t == old.FONT


def _is_object_value(e: Expr) -> bool:
    try:
        _object_value(e)
        return True
    except NotKnown:
        return False


def _object_value(e: Expr):
    """The value of an expression made only of entries and values known when compiling, an entry
    written as its id (Rule mtpc-values)."""
    if e.known:
        return e.value
    if e.op == "obj":
        return ObjRef(e.args[0])
    if e.op == "list":
        return [_object_value(x) for x in e.args]
    if e.op == "if" and e.args[0].known and isinstance(e.args[0].value, bool):
        return _object_value(e.args[1] if e.args[0].value else e.args[2])
    if e.op == "part" and isinstance(e.args[1], Expr) and e.args[1].known:
        items, k = _object_value(e.args[0]), e.args[1].value
        if isinstance(items, list) and isinstance(k, int) and -len(items) <= k < len(items):
            return items[k]
    raise NotKnown

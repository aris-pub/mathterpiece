"""Writes a model as the .mtpc of docs/spec/compiled-format.md, the contract between the compiler
and the runtime."""

from __future__ import annotations

import json
import math
from fractions import Fraction

from mathterpiece import colors
from mathterpiece import types as old
from mathterpiece.middle import shown
from mathterpiece.middle.marks import marks_of
from mathterpiece.middle.signatures import SIGNATURES
from mathterpiece.model import (
    Attribute,
    BuiltinRef,
    Expr,
    Model,
    MovementRef,
    Obj,
    ObjRef,
    SpreadExpr,
)

SPEC_VERSION = 1
FRAME = ("shift-x", "shift-y", "rotate", "scale-x", "scale-y")
# The names that the older runtime has for built-in functions, by the names of the spec.
SPEC_NAMES = {
    "sort": "sorted",
    "reverse": "reversed",
    "lighten": "tint",
    "darken": "shade",
    "pick": "choice",
    "shuffle": "shuffled",
}
KINDS = {"curve": "bezier", "instance": "motif", "namespace": "record"}
CONTROLS = frozenset(
    """slider range-slider dial number-field text-field toggle select multi-select button play
    stepper""".split()
)
MOVERS = frozenset({"button", "play", "stepper"})
OF_VIEW = frozenset({"on-view", "on-ready", "on-live", "on-quiet"})
OF_SHAPE = frozenset({"on-show", "on-hide"})
PROPAGATES = frozenset("on-pointermove on-click on-release on-dragstart on-dragend".split())
SHAPES = frozenset(
    """circle rect ellipse line triangle polyline polygon bezier arc ring text group row column
    motif""".split()
)
MOVEMENT = old.Prim("movement")


def write(model: Model) -> str:
    """The text of the .mtpc: the same bytes for the same model."""
    doc = Contract(model).doc()
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n"


class Contract:
    def __init__(self, model: Model):
        self.model = model
        self.types: list = []
        self.type_ids: dict[str, int] = {}
        self.fonts: dict[str, int] = {}
        self.functions: list[dict] = []
        self.function_ids: dict[int, int] = {}
        # The name that the listener whose movement is written has for the pointer.
        self.pointer: str | None = None
        self.full_names = {i: name for name, i in model.names.items()}
        self.entries: list[dict] = []
        self.plan()

    # The entries, and where the parts of the model go

    def plan(self) -> None:
        """The place of each object of the model in the file: an entry of its own, or, for a
        variable that is an attribute of an object, that attribute (Rule mtpc-objects)."""
        self.place: dict[int, tuple[int, str | None]] = {}
        self.order: list = []
        moved = sorted(self.model.movements.items(), key=lambda kv: kv[1]["at"])
        self.movement_ids: dict[int, int] = {}
        for i, obj in enumerate(self.model.objects):
            while moved and moved[0][1]["at"] <= i:
                self.plan_movement(moved.pop(0)[0])
            if self.is_font_part(obj) or "unused" in obj.data:
                continue
            if self.is_attribute(obj):
                continue
            self.place[i] = (len(self.order), None)
            self.order.append(i)
        for key, _ in moved:
            self.plan_movement(key)
        for i, obj in enumerate(self.model.objects):
            if self.is_attribute(obj) and obj.parent in self.place:
                assert obj.parent is not None
                self.place[i] = (self.place[obj.parent][0], _last(obj.name))

    def plan_movement(self, key: int) -> None:
        self.movement_ids[key] = len(self.order)
        self.order.append(("movement", key))

    def is_attribute(self, obj: Obj) -> bool:
        """Whether a variable is an attribute of the object whose body declares it."""
        if obj.kind != "variable" or obj.parent is None or obj.name is None:
            return False
        if "copy-exists" in obj.data or "font" in obj.data:
            return False
        return self.model.objects[obj.parent].kind in ("scene", "formula", "namespace")

    @staticmethod
    def is_font_part(obj: Obj) -> bool:
        """Whether a variable holds a const part of a font, which is an attribute of the font."""
        return obj.kind == "variable" and "#" not in obj.data.get("let", "#")

    def doc(self) -> dict:
        self.next_id = len(self.order)
        written = [
            self.movement_entry(x[1]) if isinstance(x, tuple) else self.entry(x) for x in self.order
        ]
        self.entries = written + self.entries
        self.write_classes()
        shown.mark(self.entries, self.functions, self.types)
        return {
            "mtpc": SPEC_VERSION,
            "types": self.types,
            "defaults": self.shared(),
            "functions": self.functions,
            "objects": self.entries,
        }

    def new_entry(self, kind: str, attrs: dict, of: tuple = (), **own) -> int:
        """An entry for an object with no declaration of its own, such as (font_)."""
        i = self.next_id
        self.next_id += 1
        self.entries.append(_entry(kind, None, None, None, attrs, own, of))
        return i

    # Types

    def t(self, t: old.Type) -> int:
        return self.intern(self.type(t))

    def intern(self, written) -> int:
        key = json.dumps(written)
        if key not in self.type_ids:
            self.type_ids[key] = len(self.types)
            self.types.append(written)
        return self.type_ids[key]

    def type(self, t: old.Type):
        """A type as Rule mtpc-types writes it."""
        members = self.members(t)
        if len(members) == 1 and members != [t]:
            return self.type(members[0])
        if len(members) > 1:
            return ["union", *(self.t(m) for m in members)]
        if members == [old.NONE]:
            return "none"
        if isinstance(t, old.Prim):
            if t.name in ("rand-seed", "int"):
                return "int"
            if t.name in ("none", "bool", "string", "color", "point", "ratio", "real", "complex"):
                return t.name
            return ["object", KINDS.get(t.name, t.name)]
        if isinstance(t, old.ListT):
            return ["list", self.t(t.item)]
        if isinstance(t, old.FuncT):
            return ["function", [self.t(p) for p in t.params], self.t(t.result)]
        if isinstance(t, (old.ShapeT, old.Interface, old.ComponentT)):
            return ["object", KINDS.get(t.name, t.name)]
        if isinstance(t, old.Refine):
            if t.name == "rand-seed":
                return "int"
            base = self.type(t.base)
            conditions = []
            for c in t.constraints:
                if c[0] == "wrap":
                    base = ["modular", self.intern(base), _number(c[1]), _number(c[2])]
                elif c[0] != "const":
                    conditions.append(self.condition(c, t.base))
            return ["where", self.intern(base), conditions] if conditions else base
        raise TypeError(f"no .mtpc form for the type {t}")

    def members(self, t: old.Type) -> list:
        """The members of a union, each written type once: two records are of one type in the file,
        whatever their attributes are (Rule mtpc-types)."""
        members = _members(t)
        if len(members) < 2:
            return members
        return list({self.t(m): m for m in members}.values())

    def condition(self, c: tuple, base: old.Type) -> list:
        op, x = c[0], c[1]
        if op == "length":
            return ["length", x]
        if op == "one-of":
            return ["one-of", [self.value(base, v) for v in x]]
        if _core(base) == old.INT and Fraction(x).denominator != 1:
            # The nearest int that meets the condition, since c is a value of the type.
            return [">=", _int(math.ceil(x))] if op[0] == ">" else ["<=", _int(math.floor(x))]
        return [op, self.value(base, x)]

    # Values

    def value(self, t: old.Type, v):
        """A value as Rule mtpc-values writes it, by its type."""
        if v is None:
            return None
        members = self.members(t)
        others = [m for m in members if m != old.NONE]
        if len(others) > 1:
            i = _member_of(others, v)
            return [members.index(others[i]), self.value(others[i], v)]
        if len(members) > 1:
            return self.value(others[0], v)
        if isinstance(v, ObjRef):
            return self.place[v.id][0]
        if isinstance(v, MovementRef):
            return self.movement_ids[v.key]
        if isinstance(_core(t), old.Interface):
            # A value of an interface that is no object is written with its own type.
            own = _type_of(v)
            return [self.t(own), self.value(own, v)]
        if isinstance(v, old.KindedValue):
            v = v.value
        t = _core(t)
        if t == old.FONT or isinstance(v, dict):
            return self.font(v)
        if isinstance(t, old.ListT):
            return [self.value(t.item, x) for x in v]
        if t == old.COLOR:
            return _color(v)
        if t == old.RATIO:
            f = Fraction(v)
            return [_int(f.numerator), _int(f.denominator)]
        if t == old.COMPLEX:
            c = complex(v)
            return [_number(c.real), _number(c.imag)]
        if t == old.POINT:
            return [_number(x) for x in v]
        if t in (old.INT, old.RAND_SEED, old.Prim("rand-seed")):
            return _int(int(v))
        if isinstance(v, (int, float, Fraction)) and not isinstance(v, bool):
            return _number(v)
        return v

    def font(self, v: dict) -> int:
        """The entry of a font that has no declaration of its own, one for each value, since two
        fonts with equal parts are equal (Rule equality-by-content)."""
        key = json.dumps({k: str(x) for k, x in v.items()}, sort_keys=True)
        if key not in self.fonts:
            self.fonts[key] = self.new_entry("font", self.font_attributes(v))
        return self.fonts[key]

    def font_attributes(self, v: dict) -> dict:
        return {
            part: {"type": self.t(t), "const": self.value(t, v[part])}
            for part, t in FONT_TYPES.items()
        }

    # Containers

    def container(self, a: Attribute) -> dict:
        """A container as Rule mtpc-containers writes it."""
        const = _is_const(a.type) or a.folded or a.fixed
        out: dict = {"type": self.t(a.type)}
        e = a.expr if a.expr is not None else a.start
        if e is None:
            out["const" if const else "free"] = self.value(a.type, a.value)
        else:
            written = self.expr(e)
            known = written[0] in ("value", "object")
            if known:
                form = "free" if a.expr is None and not const else "const"
                out[form] = self.known_value(a.type, e, written)
            elif a.expr is not None:
                out["bound"] = written
            else:
                out["const-from" if const else "free-from"] = written
        if a.doc is not None:
            out["doc"] = a.doc
        return out

    def known_value(self, t: old.Type, e: Expr, written: list):
        return self.value(t, e.value) if e.known else written[2]

    def flag(self, value: bool) -> dict:
        return {"type": self.t(old.BOOL), "free": value}

    # Expressions

    def typed(self, form: str, t: old.Type, *parts) -> list:
        return [form, self.t(t), *parts]

    def literal(self, t: old.Type, v) -> list:
        if v is None and old.NONE not in _members(t):
            t = old.NONE
        return ["value", self.t(t), self.value(t, v)]

    def exprs(self, es) -> list:
        return [self.expr(e) for e in es]

    def expr(self, e: Expr) -> list:
        """An expression as Rule mtpc-expressions writes it."""
        op, t, a = e.op, e.type, e.args
        if e.known or op == "lit":
            return self.literal(t, e.value)
        if op == "read":
            return self.read(t, a[0], a[1])
        if op == "obj":
            return ["object", self.t(self.object_type(a[0])), self.place[a[0]][0]]
        if op == "local":
            return self.typed("local", t, self.pointer if a[0] == "pointer" else a[0])
        if op == "list" and _core(t) == old.POINT:
            return self.point(t, a)
        if isinstance(e, SpreadExpr):
            i, label = e.spread_of
            return self.typed(
                "spread", t, ["object", self.t(self.object_type(i)), self.place[i][0]], label
            )
        if op == "list" and a and all(x.known or x.op == "obj" for x in a):
            # A list of objects that the source names is known when compiling (Rule mtpc-folded).
            return self.literal(t, [x.value if x.known else ObjRef(x.args[0]) for x in a])
        if op == "list":
            return self.typed("list", t, *self.exprs(a))
        if op == "format":
            parts = [p if isinstance(p, str) else [self.expr(p[0]), p[1]] for p in a]
            return self.typed("text", t, parts)
        if op == "check":
            held = old.Maybe(_refined(t, a[1])) if a[1] else t
            return self.typed("check", held, self.expr(a[0]))
        if op == "wrap":
            modular = _refined(t, (("wrap", a[1], a[2]),))
            return self.typed("wrap", _like(t, modular), self.expr(a[0]))
        if op == "is":
            return self.typed("is", old.BOOL, self.expr(a[0]), self.t(a[2]))
        if op == "let":
            bound = [[name, self.expr(x)] for name, x in a[0]]
            return self.typed("let", t, bound, self.expr(a[1]))
        if op == "if":
            return self.typed("if", t, *self.exprs(a))
        if op == "cond":
            out = self.expr(a[1])
            for test, value in reversed(a[0]):
                out = self.typed("if", t, self.expr(test), self.expr(value), out)
            return out
        if op in ("and", "or"):
            return self.connective(op, list(a))
        if op == "or?":
            out = self.expr(a[-1])
            for x in reversed(a[:-1]):
                out = self.typed("or?", t, self.expr(x), out)
            return out
        if op == "font":
            attrs = {
                part: self.container(Attribute(FONT_TYPES[part], None, x))
                for part, x in zip(FONT_TYPES, a, strict=True)
            }
            return self.typed("rec", old.FONT, ["font"], attrs)
        if op == "rec":
            attrs = {}
            for label, part, x in a[0]:
                written = self.expr(x)
                const = _is_const(part) and written[0] in ("value", "object")
                attrs[label] = {"type": self.t(part)}
                attrs[label] |= (
                    {"const": self.known_value(part, x, written)} if const else {"bound": written}
                )
            return self.typed("rec", t, self.record_classes(a[0]), attrs)
        if op in ("part", "member"):
            return self.expr(a[0]) if a[1] is None else self.part(t, a[0], a[1])
        if op == "spread":
            return self.typed("spread", t, self.expr(a[0]), a[1])
        if op == "movement":
            return self.movement(a[0])
        if op == "func":
            return self.function_value(t, a[0])
        if op == "builtinfunc":
            return self.typed("function", t, SPEC_NAMES.get(a[0], a[0]))
        return self.call(e)

    def call(self, e: Expr) -> list:
        op, t, a = e.op, e.type, e.args
        if op == "call":
            return self.typed("call", t, self.function(a[0]), self.exprs(a[1:]), {})
        if op == "apply":
            return self.typed("call", t, self.expr(a[0]), self.exprs(a[1:]), {})
        if op == "anchor":
            return self.typed("call", t, a[0], self.exprs(a[1:3]), {})
        if op in ("rand", "rand-int", "pick", "shuffle"):
            seed = self.container_ref((a[1].args[0], a[1].args[1]))
            name = SPEC_NAMES.get(op, op)
            args, params = a[2:], []
            if args and args[-1].op == "around":
                args, params = args[:-1], [self.exprs(args[-1].args)]
            return self.typed("random", t, name, a[0].n, seed, self.exprs(args), *params)
        named = {}
        if op == "range":
            named = {a[2].value: self.expr(a[3])}
            a = a[:2]
        elif op in ("min-by", "max-by"):
            op, named, a = op[:3], {"key": self.expr(a[-1])}, a[:-1]
        elif op in NAMED and len(a) > 1:
            named, a = {NAMED[op]: self.expr(a[-1])}, a[:-1]
        return self.typed("call", t, SPEC_NAMES.get(op, op), self.exprs(a), named)

    def connective(self, op: str, parts: list) -> list:
        """An and or an or as the if that it is rewritten to (Rule sugar-rewrites)."""
        out = self.expr(parts[-1])
        for x in reversed(parts[:-1]):
            here = self.expr(x)
            stop = self.literal(old.BOOL, op == "or")
            branches = (out, stop) if op == "and" else (stop, out)
            out = self.typed("if", old.BOOL, here, *branches)
        return out

    def object_type(self, i: int) -> old.Type:
        obj = self.model.objects[i]
        if "font" in obj.data:
            return old.FONT
        t = _without_none(obj.type)
        if obj.kind == "group" and "layout" in obj.data:
            return old.ShapeT("group")
        return t

    def read(self, t: old.Type, i: int, attr: str | None) -> list:
        obj = self.model.objects[i]
        if "font" in obj.data and attr is not None:
            return self.typed("read", t, self.place[i][0], attr)
        if "font" in obj.data:
            return ["object", self.t(old.FONT), self.place[i][0]]
        if obj.kind == "group" and attr == "pos":
            attr = "shift"
        return self.typed("read", t, *self.container_ref((i, attr)))

    def container_ref(self, target: tuple) -> list:
        """A container, or a part of the value that it holds, as Rule mtpc-targets writes it."""
        i, attr, *_ = target
        if attr is not None and attr not in self.model.objects[i].attrs:
            i, attr = self.own_entry(i, attr)
            target = (i, attr, *target[2:])
        place, own = self.place[i]
        kind = self.model.objects[i].kind
        if own is not None:
            attr = own
        elif kind == "text" and attr == "font":
            attr = "face"
        return [place, attr, *self.keys(target)]

    def own_entry(self, i: int, attr: str) -> tuple[int, str | None]:
        """A variable that the body of an object declares and that has an entry of its own, since a
        copy of a foreach that may be none holds it."""
        for j, obj in enumerate(self.model.objects):
            held = obj.kind == "variable" and obj.parent == i and obj.name is not None
            if held and _last(obj.name) == attr and self.place.get(j, (0, ""))[1] is None:
                return j, None
        return i, attr

    def keys(self, target: tuple) -> list:
        """The keys of a part: x or y in a point, and the index of an item in a list."""
        i, attr, *keys = target
        held = self.model.objects[i].attrs.get("value" if attr is None else attr)
        t = held.type if held is not None else old.POINT
        out = []
        for key in keys:
            t = _core(t)
            out.append("xy"[key] if t == old.POINT and isinstance(key, int) else key)
            t = t.item if isinstance(t, old.ListT) else old.REAL
        return out

    def point(self, t: old.Type, a: tuple) -> list:
        """A point made from its coordinates. The x and the y of one shape are read as one point,
        so that the runtime converts them as one (Rule point-reads)."""
        x, y = a
        if x.op == y.op == "read" and x.args[0] == y.args[0]:
            pair = (x.args[1], y.args[1])
            whole = {("x", "y"): "pos", ("shift-x", "shift-y"): "shift"}.get(pair)
            if whole is not None:
                return self.typed("read", t, self.place[x.args[0]][0], whole)
        return self.typed("point", t, *self.exprs(a))

    def part(self, t: old.Type, whole: Expr, key) -> list:
        written = self.expr(whole)
        if isinstance(key, Expr) and key.known and _core(whole.type) == old.POINT:
            key = {0: "x", 1: "y"}.get(key.value, key)
        elif isinstance(key, Expr) and key.known and isinstance(key.value, str):
            key = key.value
        if isinstance(key, str) and written[0] == "object":
            return self.typed("read", t, written[2], key)
        if whole.op == "obj" and isinstance(key, Expr) and type(key.value) is int:
            members = self.model.objects[whole.args[0]].members
            if key.known and -len(members) <= key.value < len(members):
                # A member at a known index is an object named by the source (Rule mtpc-folded).
                i = members[key.value]
                return self.expr(Expr("obj", self.object_type(i), (i,)))
        return self.typed("part", t, written, key if isinstance(key, str) else self.expr(key))

    # Functions

    def function_value(self, t: old.Type, fid: int) -> list:
        f = self.model.functions[fid]
        if f.name is not None:
            return self.typed("function", t, self.function(fid))
        assert f.body is not None
        params = [[p.name, self.t(p.type)] for p in f.params]
        return self.typed("fn", t, params, self.expr(f.body))

    def function(self, fid: int) -> int:
        """The index of a function declared with func or colormap in functions, written there the
        first time that an expression names it."""
        if fid not in self.function_ids:
            f = self.model.functions[fid]
            self.function_ids[fid] = len(self.functions)
            out: dict = {"name": f.name}
            self.functions.append(out)
            assert f.body is not None
            out["params"] = [[p.name, self.t(p.type)] for p in f.params]
            out["result"] = self.t(f.result)
            out["body"] = self.expr(f.body)
            doc = self.model.docs.get(("func", f.name)) if f.name else None
            if doc is not None:
                out["doc"] = doc
        return self.function_ids[fid]

    # Entries

    def entry(self, i: int) -> dict:
        o = self.model.objects[i]
        kind, attrs, own = self.kind_of(o), {}, {}
        name = o.data["term"] if o.kind == "term" else _last(o.name)
        parent = o.parent
        if kind == "font":
            attrs = self.declared_font(i, o)
        elif kind == "variable":
            own["value"] = self.container(o.value)
        elif kind in SHAPES or kind == "scene":
            attrs, own = self.shape(i, o, kind)
        elif kind == "record":
            attrs = self.held_by(i)
        elif kind == "formula":
            attrs, own = self.formula(i, o)
        elif kind == "term":
            attrs, own, parent = self.term(i, o)
        elif kind == "canvas":
            attrs, own = self.canvas(o)
        elif kind == "readout":
            attrs = {k: self.container(a) for k, a in o.attrs.items()}
        elif kind == "display":
            kinds = old.Refine(old.STRING, (("one-of", ("block", "inline")),))
            attrs = {"kind": {"type": self.t(kinds), "const": o.data["as"]}}
            own["formula"] = self.expr(o.data["shown"])
        else:
            attrs, own, parent = self.writer(o)
        attrs.pop("exists", None)
        exists = self.exists(o)
        if exists is not None:
            own["exists"] = exists
        if o.data.get("doc") is not None:
            own["doc"] = o.data["doc"]
        up = None if parent is None else self.place[parent][0]
        of = self.names_of(o)
        return _entry(kind, name, self.full_names.get(i), up, attrs, own, of)

    @staticmethod
    def kind_of(o: Obj) -> str:
        if "font" in o.data:
            return "font"
        if o.kind == "group" and "layout" in o.data:
            return o.data["layout"]["axis"]
        return KINDS.get(o.kind, o.kind)

    def names_of(self, o: Obj) -> tuple:
        """The motif or the variant that a shape is declared with, those that it refines, and the
        interfaces whose attributes an object has (Rule interfaces)."""
        out, name = [], o.of
        while name is not None and name not in out:
            out.append(name)
            variant = self.model.variants.get(name)
            name = variant.base if variant is not None else None
        has = {k: a.type for k, a in o.attrs.items()}
        if o.kind == "namespace":
            has = {
                _last(m.name): m.value.type
                for m in (self.model.objects[j] for j in o.members)
                if m.kind == "variable"
            }
        for name, wanted in self.model.interfaces.items():
            if all(k in has and old.fits(_plain(has[k]), t) for k, t in wanted.items()):
                out.append(name)
        return tuple(out)

    def record_classes(self, attrs: tuple) -> list[str]:
        """The classes of a (rec …): record, and the interfaces whose attributes it has."""
        has = {label: t for label, t, _ in attrs}
        fits = [
            name
            for name, wanted in self.model.interfaces.items()
            if all(k in has and old.fits(_plain(has[k]), t) for k, t in wanted.items())
        ]
        return ["record", *fits]

    def exists(self, o: Obj) -> dict | None:
        for a in (o.attrs.get("exists"), o.data.get("copy-exists")):
            if a is not None and (a.expr is not None or a.value is not True):
                out = self.container(a)
                if "free" in out:
                    out["const"] = out.pop("free")
                return out
        return None

    def held_by(self, i: int) -> dict:
        """The attributes of an object that are variables declared in its body."""
        out = {}
        for j, o in enumerate(self.model.objects):
            if o.parent != i:
                continue
            if self.is_attribute(o):
                assert o.name is not None
                out[_last(o.name)] = self.container(o.value)
            elif o.kind == "namespace":
                assert o.name is not None
                record = {"type": self.t(old.NAMESPACE), "const": self.place[j][0]}
                out[_last(o.name)] = record
        return out

    def declared_font(self, i: int, o: Obj) -> dict:
        a = o.value
        e = a.expr if a.expr is not None else a.start
        if e is None:
            return self.font_attributes(a.value)
        attrs = {}
        for (part, t), x in zip(FONT_TYPES.items(), e.args, strict=True):
            if x.op == "read" and self.is_font_part(self.model.objects[x.args[0]]):
                attrs[part] = self.container(self.model.objects[x.args[0]].value)
            elif a.expr is not None:
                attrs[part] = self.container(Attribute(t, None, x))
            else:
                const = old.Refine(t, (("const",),))
                attrs[part] = self.container(Attribute(const, None, start=x))
        return attrs

    def shape(self, i: int, o: Obj, kind: str) -> tuple[dict, dict]:
        attrs = {}
        for label, a in o.attrs.items():
            if label != "exists":
                name = "face" if kind == "text" and label == "font" else label
                attrs[name] = self.container(a)
        own: dict = {}
        if kind == "scene":
            attrs.update(self.held_by(i))
        if kind in ("group", "row", "column"):
            fixed = bool(o.data.get("fixed-size"))
            attrs["fixed-size"] = {"type": self.t(old.BOOL), "const": fixed}
        if kind in ("scene", "group", "row", "column", "motif"):
            own["members"] = [self.place[m][0] for m in o.members]
        if kind in ("group", "row", "column", "motif"):
            clip = o.data.get("clip")
            own["clip"] = None if clip is None else self.place[clip][0]
        if kind == "motif":
            for m in o.members:
                name = _last(self.model.objects[m].name)
                if name is not None:
                    t = self.object_type(m)
                    if self.exists(self.model.objects[m]) is not None:
                        t = old.Maybe(t)
                    attrs[name] = {"type": self.t(t), "const": self.place[m][0]}
        return attrs, own

    def formula(self, i: int, o: Obj) -> tuple[dict, dict]:
        attrs = {"tex": {"type": self.t(old.STRING), "const": o.data["tex"]}}
        attrs.update(self.held_by(i))
        return attrs, {"terms": [self.place[m][0] for m in o.members]}

    def term(self, i: int, o: Obj) -> tuple[dict, dict, int]:
        assert o.parent is not None
        formula = self.model.objects[o.parent]
        marks = {m.name: m for m in marks_of(formula.data["tex"])}
        attrs = {k: self.container(a) for k, a in o.attrs.items() if k not in ("exists", "tex")}
        attrs["tex"] = self.term_tex(formula, marks, o.data["term"])
        around = marks[o.data["term"]].around if o.data["term"] in marks else None
        parent = o.parent
        if around is not None:
            parent = formula.data["members"][around]
        return attrs, {"replaces": "tex" in o.attrs}, parent

    def term_tex(self, formula: Obj, marks: dict, name: str) -> dict:
        """The tex of a term: its own string, or the text that the string of the formula marks,
        with the tex of each term inside it in place of the text marked for that term (Rule
        term-text)."""
        term = self.model.objects[formula.data["members"][name]]
        if "tex" in term.attrs:
            return self.container(term.attrs["tex"])
        parts: list = []
        for part in marks[name].parts if name in marks else []:
            if isinstance(part, str):
                parts.append(part)
                continue
            inner = self.term_tex(formula, marks, part.name)
            if "const" in inner:
                parts.append(inner["const"])
            else:
                j = self.place[formula.data["members"][part.name]][0]
                parts.append([["read", self.t(old.STRING), j, "tex"], ""])
        t = self.t(old.STRING)
        if all(isinstance(p, str) for p in parts):
            return {"type": t, "const": "".join(parts)}
        return {"type": t, "bound": ["text", t, parts]}

    def canvas(self, o: Obj) -> tuple[dict, dict]:
        attrs = {"pan": self.container(o.attrs["pan"])}
        for label in ("x", "y", "width", "height"):
            if label in o.attrs:
                attrs[label] = self.container(o.attrs[label])
        for label in FRAME:
            attrs[label] = self.container(o.attrs[label])
        items = []
        for x in o.data["shows"]:
            if isinstance(x, int):
                items.append(self.expr(Expr("obj", self.object_type(x), (x,))))
            elif x.expr is not None:
                items.append(self.expr(x.expr))
            elif isinstance(x.value, ObjRef):
                j = x.value.id
                items.append(self.expr(Expr("obj", self.object_type(j), (j,))))
            else:
                listed = old.ListT(old.ShapeT("shape"))
                items.append(self.literal(listed if isinstance(x.value, list) else x.type, x.value))
        ends = [_number(o.attrs[z].value) for z in ("zoom-min", "zoom-max")]
        return attrs, {"items": items, "zoom": ends}

    # Writers and movements

    def writer(self, o: Obj) -> tuple[dict, dict, int | None]:
        kind = o.kind
        attrs: dict = {}
        own: dict = {}
        parent = None
        self.pointer = o.data.get("as")
        if kind not in OF_SHAPE:
            active = o.data["active"]
            attrs["active"] = self.flag(True) if active is None else self.container(active)
            own["priority"] = o.data.get("priority")
            own["guards"] = [self.guard(g) for g in o.data["conditions"]]
        if kind in CONTROLS:
            attrs.update({k: self.container(a) for k, a in o.attrs.items()})
            own["views"] = [self.place[v][0] for v in o.data.get("in") or ()]
            own["canvases"] = []
            self.control(kind, o, attrs, own)
        else:
            own["movement"] = self.movement(o.data.get("effect", ("none",)))
            if kind not in OF_VIEW:
                source = o.data.get("shape")
                own["source"] = None if source is None else self.place[source][0]
            if kind not in OF_VIEW | OF_SHAPE:
                own["as"] = self.pointer
            if kind in PROPAGATES:
                stop = o.data.get("stop-propagation")
                attrs["stop-propagation"] = (
                    self.flag(False) if stop is None else self.container(stop)
                )
            if kind == "on-drag":
                taps = o.data.get("tap-to-move")
                attrs["tap-to-move"] = self.flag(True) if taps is None else self.container(taps)
            view = o.data.get("view")
            parent = o.data["in"][0] if view is None else view
        self.pointer = None
        return attrs, own, parent

    def control(self, kind: str, o: Obj, attrs: dict, own: dict) -> None:
        if kind in MOVERS:
            own["effect"] = self.movement(o.data["effect"])
        elif kind == "range-slider":
            own["low"] = self.target(o.data["low"])
            own["high"] = self.target(o.data["high"])
        else:
            own["target"] = self.target(o.data["target"])
        if kind == "play":
            nonneg = old.Refine(old.REAL, ((">=", 0),))
            attrs["rest"] = {"type": self.t(nonneg), "const": _number(o.data.get("rest") or 0)}
            own["labels"] = list(o.data.get("labels") or ())
        if "options" in o.data:
            own["options"] = [self.option(x) for x in o.data["options"]]

    def option(self, x: dict) -> dict:
        label = x.get("label")
        out = {
            "value": self.container(x["value"]),
            "label": None if label is None else self.container(label),
        }
        return self.with_exists(out, x)

    def guard(self, g: dict) -> dict:
        limit = g["limit"]
        out = {
            "container": self.container_ref(g["target"]),
            "op": g["op"],
            "limit": self.literal(limit.type, limit.value)
            if limit.expr is None
            else self.expr(limit.expr),
        }
        return self.with_exists(out, g)

    def with_exists(self, out: dict, x: dict) -> dict:
        here = x.get("copy-exists")
        if here is not None and here.value is not True:
            out["exists"] = self.container(here)
        return out

    def target(self, target: tuple) -> list:
        """A target as the containers that it stands for (Rule mtpc-targets)."""
        i, attr, *keys = target
        obj = self.model.objects[i]
        own = attr is None or attr in obj.attrs or attr in ("pos", "shift", *FRAME, "x", "y")
        own = own and not (obj.kind == "group" and attr in ("pos", "x", "y"))
        if own or obj.kind not in ("group", "instance"):
            return [self.container_ref(target)]
        out = []
        for m in obj.members:
            if self.has(m, attr):
                out += self.target((m, attr, *keys))
        return out

    def has(self, i: int, attr: str) -> bool:
        obj = self.model.objects[i]
        if attr in obj.attrs:
            return True
        if obj.members:
            return any(self.has(m, attr) for m in obj.members)
        return attr in ("pos", "x", "y")

    def movement(self, m: tuple) -> list:
        """A movement as Rule mtpc-movements writes it. m is what _Lowerer.movement made."""
        form, x = m[0], m[1] if len(m) > 1 else None
        if form == "none":
            return self.literal(old.NONE, None)
        if form == "expr":
            return self.expr(x)
        if form == "named":
            return ["object", self.t(MOVEMENT), self.movement_ids[x]]
        if form == "if":
            branches = [self.movement(b) for b in m[2:4]]
            t = old.Maybe(MOVEMENT) if _may_be_none(m) else MOVEMENT
            return self.typed("if", t, self.expr(x), *branches)
        ease = None if x.get("ease") is None else self.expr(x["ease"])
        if form == "move":
            to, path = x["to"], x["path"]
            written = {
                "classes": ["movement", *x["of"]],
                "target": None if x["target"] is None else self.target(x["target"]),
                "to": None if to is None else self.expr(to),
                "duration": _number(x["duration"]),
                "ease": ease,
                "path": None if path is None else self.expr(path),
                "lag": _number(x["lag"]),
            }
        else:
            d = x["defaults"]
            written = {
                "classes": ["movement", "movement-group", *x["of"]],
                "lag": _number(x["lag"]),
                "rounds": x["rounds"],
                "defaults": {
                    "duration": _number(d["duration"]),
                    "ease": None if d["ease"] is None else self.expr(d["ease"]),
                    "lag": _number(d["lag"]),
                },
                "members": [self.movement(y) for y in x["members"]],
            }
        return self.typed(form, MOVEMENT, written)

    def movement_entry(self, key: int) -> dict:
        m = self.model.movements[key]
        value = self.movement(m["tree"])
        own = {"value": value} | ({"doc": m["doc"]} if m.get("doc") else {})
        return _entry("movement", m["name"], m["full-name"], None, {}, own, ())

    # The parts that are written once the entries are

    def write_classes(self) -> None:
        """Keeps, of the classes of each object, those that a type of the file names (Rule
        mtpc-classes)."""
        named = {t[1] for t in self.types if isinstance(t, list) and t[0] == "object"}
        for e in self.entries:
            e["classes"] = self.classes(e, e.pop("of"), named)
        stack: list = [self.entries, self.functions]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if "classes" in x and "kind" not in x:
                    x["classes"] = _named_classes(x["classes"], named)
                stack.extend(x.values())
            elif isinstance(x, list):
                if len(x) == 4 and x[0] == "rec":
                    x[2] = _named_classes(x[2], named)
                stack.extend(x)

    def classes(self, e: dict, of: tuple, named: set) -> list[str]:
        kind = e["kind"]
        mine = {kind, *of}
        if kind in ("row", "column"):
            mine.add("group")
        if kind == "font":
            mine.add("record")
        if kind in SHAPES:
            mine.add("shape")
            placed = {"x", "y"} <= e["attrs"].keys()
            if placed or kind in ("line", "triangle", "polyline", "polygon", "bezier"):
                mine.add("positioned")
        return _named_classes(mine, named)

    def shared(self) -> dict:
        """The containers that most entries of a kind have, taken out of those entries (Rule
        mtpc-defaults)."""
        out: dict = {}
        kinds: dict[str, list[dict]] = {}
        for e in self.entries:
            kinds.setdefault(e["kind"], []).append(e)
        for kind, entries in kinds.items():
            if len(entries) < 2:
                continue
            table = {}
            for attr in attributes_of(kind):
                texts = [json.dumps(e["attrs"].get(attr)) for e in entries]
                if "null" in texts:
                    continue
                most = max(sorted(set(texts)), key=texts.count)
                if texts.count(most) < 2:
                    continue
                table[attr] = json.loads(most)
                for e, text in zip(entries, texts, strict=True):
                    if text == most:
                        del e["attrs"][attr]
            if table:
                out[kind] = table
        return out


def _named_classes(mine, named: set) -> list[str]:
    """Those of the types named that hold an object with the classes mine. An intersection holds
    it when each of its types does."""
    return sorted(c for c in named if all(part in mine for part in c.split("&")))


def _entry(kind, name, full, parent, attrs, own, of) -> dict:
    return {
        "kind": kind,
        "name": name,
        "full-name": full,
        "classes": [],
        "of": of,
        "parent": parent,
        "attrs": attrs,
        **own,
    }


# The arguments that builtin() of the lowering appends after the positional ones.
NAMED = {"distinct": "key", "steps": "at"}
FONT_TYPES: dict[str, old.Type] = {
    "family": old.Maybe(old.STRING),
    "style": old.Refine(old.STRING, (("one-of", ("normal", "italic", "oblique")),)),
    "weight": old.Refine(old.REAL, ((">=", 1), ("<=", 1000))),
    "size": old.Maybe(old.Refine(old.REAL, ((">=", 0),))),
}


def attributes_of(kind: str) -> list[str]:
    """The attributes that every entry of a kind has, from the signature of the kind."""
    if kind in ("variable", "record", "movement"):
        return []
    names: set[str] = set()
    todo = ["frame", "positioned"] if kind == "motif" else [kind]
    while todo:
        head = todo.pop()
        if head == "positioned":
            names |= {"x", "y"}
        elif head == "frame":
            names |= set(FRAME)
        else:
            found = next(s for s in SIGNATURES[head] if s["page"] != "overview")
            names |= set(found["named"])
            names |= {"dash-offset"} if "dash" in found["named"] else set()
            todo += found["like"]
    if kind == "canvas":
        names -= {"x", "y", "width", "height"}
    names -= {"doc", "defaults", "clip", "in", "priority", "as", "zoom", "labels"}
    extra = {"text": "value", "readout": "value", "formula": "tex", "term": "tex"}
    return sorted(names | ({extra[kind]} if kind in extra else set()))


def _last(name: str | None) -> str | None:
    return None if name is None else name.rsplit(".", 1)[-1]


def _members(t: old.Type) -> list:
    """The members of a union, none last, or the type itself."""
    whole = getattr(t, "union", None)
    if whole is not None:
        return list(whole)
    if isinstance(t, old.Tagged):
        return list(t.members)
    if isinstance(t, old.Maybe):
        inner = [m for m in _members(t.inner) if m != old.NONE and not _is_empty(m)]
        return [*inner, old.NONE]
    if isinstance(t, old.Refine) and (
        isinstance(t.base, (old.Maybe, old.Tagged)) or getattr(t.base, "union", None) is not None
    ):
        return _members(t.base)
    return [t]


def _is_empty(t: old.Type) -> bool:
    """Whether a type is a choice type none of whose choices meets its other conditions (Rule
    choice-types). A variable of such a type with none holds none alone."""
    return isinstance(t, old.Refine) and any(c == ("one-of", ()) for c in t.constraints)


def _member_of(members: list, v) -> int:
    """The index of the member of a union that holds a value known when compiling."""
    held = (i for i, m in enumerate(members) if _is_of(m, v) and _meets(m, v))
    alike = (i for i, m in enumerate(members) if _is_of(m, v))
    return next(held, next(alike, 0))


def _is_of(m: old.Type, v) -> bool:
    """Whether a value known when compiling is of a type, its conditions left out."""
    kind = v.kind if isinstance(v, old.KindedValue) else None
    v = v.value if isinstance(v, old.KindedValue) else v
    core = _core(m)
    if isinstance(v, list) and kind in (None, "list"):
        # A union may hold lists of two types.
        return isinstance(core, old.ListT) and all(
            x is None or any(_is_of(t, x) for t in _members(core.item)) for x in v
        )
    if kind is not None:
        return (core.name if isinstance(core, old.Prim) else "list") == kind
    if isinstance(v, bool):
        return core == old.BOOL
    if isinstance(v, str):
        return core == (old.COLOR if colors.is_color(v) else old.STRING)
    if isinstance(v, tuple):
        return core == old.POINT
    if isinstance(v, (int, float, Fraction, complex)):
        return core in old.NUMBERS
    return not isinstance(core, (old.Prim, old.ListT))


def _meets(m: old.Type, v) -> bool:
    """Whether a value of a type without its conditions meets them."""
    v = v.value if isinstance(v, old.KindedValue) else v
    tests = {
        ">=": lambda c: v >= c,
        ">": lambda c: v > c,
        "<=": lambda c: v <= c,
        "<": lambda c: v < c,
        "one-of": lambda c: v in c,
        "length": lambda c: len(v) == c,
    }
    while isinstance(m, old.Refine):
        if not all(tests[c[0]](c[1]) for c in m.constraints if c[0] in tests):
            return False
        m = m.base
    return True


def _type_of(v) -> old.Type:
    """The type of a value known when compiling that is no object."""
    if isinstance(v, old.KindedValue) and v.kind in ("string", "color", "point"):
        return old.Prim(v.kind)
    v = v.value if isinstance(v, old.KindedValue) else v
    if isinstance(v, list):
        items = list(dict.fromkeys(_type_of(x) for x in v))
        numbers = [t for t in old.NUMBERS if t in items]
        if len(items) == len(numbers) and numbers:
            return old.ListT(numbers[-1])
        if not items:
            # Any item type holds the items of an empty list.
            return old.ListT(old.INT)
        return old.ListT(items[0] if len(items) == 1 else old.Tagged(tuple(items)))
    if isinstance(v, tuple):
        return old.POINT
    if isinstance(v, str):
        return old.COLOR if colors.is_color(v) else old.STRING
    if isinstance(v, bool):
        return old.BOOL
    if isinstance(v, Fraction):
        return old.RATIO
    return {int: old.INT, float: old.REAL, complex: old.COMPLEX}.get(type(v), old.NONE)


def _core(t: old.Type) -> old.Type:
    while isinstance(t, (old.Maybe, old.Refine)):
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return t


def _without_none(t: old.Type) -> old.Type:
    return t.inner if isinstance(t, old.Maybe) else t


def _like(t: old.Type, inner: old.Type) -> old.Type:
    return old.Maybe(inner) if old.NONE in _members(t) else inner


def _refined(t: old.Type, conditions: tuple) -> old.Refine:
    inner = _without_none(t)
    if isinstance(inner, old.Refine):
        known = tuple(c for c in inner.constraints if c not in conditions)
        return old.Refine(inner.base, (*known, *conditions))
    return old.Refine(inner, tuple(conditions))


def _plain(t: old.Type) -> old.Type:
    """A type without the condition const, which narrows no value."""
    if not isinstance(t, old.Refine):
        return t
    kept = tuple(c for c in t.constraints if c != ("const",))
    return old.Refine(t.base, kept, t.name) if kept else t.base


def _is_const(t: old.Type) -> bool:
    while isinstance(t, (old.Maybe, old.Refine)):
        if isinstance(t, old.Refine) and ("const",) in t.constraints:
            return True
        t = t.inner if isinstance(t, old.Maybe) else t.base
    return False


def _may_be_none(m: tuple) -> bool:
    if m[0] == "expr":
        return isinstance(m[1].type, old.Maybe)
    return m[0] == "none" or m[0] == "if" and any(_may_be_none(b) for b in m[2:4])


def _color(text: str) -> list:
    """The channels of a color, or those of its light value and then of its dark value."""
    values = [
        [_number(c) for c in colors.channels(x)] for x in (colors.light(text), colors.dark(text))
    ]
    if values[0] != values[1]:
        return values[0] + values[1]
    return values[0]


def _number(v):
    """A number in its shortest form that reads back exactly."""
    if v is None:
        return None
    if isinstance(v, Fraction):
        v = v.numerator if v.denominator == 1 else float(v)
    if isinstance(v, int) and abs(v) >= 2**53:
        v = float(v)
    if isinstance(v, float) and v.is_integer() and abs(v) < 2**53:
        return int(v)
    return v


def _int(n: int) -> int | str:
    return n if abs(n) < 2**53 else str(n)


__all__ = ["BuiltinRef", "Contract", "write"]

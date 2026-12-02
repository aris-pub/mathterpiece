"""The prove step of Rule compile-steps (docs/spec/compiler-runtime.md): each expression except a
clause gets a type (docs/spec/types.md), and each condition and range is proved
(docs/spec/well-formedness.md).

This first part gives types and checks them against the types that are expected (Rule
expected-types and Rule form-types), with conditions left out: the ranges and conditions are
proved in a later part. An expression that it does not type yet gets the type Unknown, which is
accepted everywhere, so that it never rejects a source for a form that it does not check."""

from __future__ import annotations

from fractions import Fraction

from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import Decl, Def, Ref, Resolved, _merged
from mathterpiece.middle.rewrite import rewrite
from mathterpiece.middle.signatures import SIGNATURES
from mathterpiece.middle.types import (
    ANGLE,
    BOOL,
    COLOR,
    COMPLEX,
    INT,
    NONE,
    NONNEG,
    NUMBERS,
    POINT,
    RATIO,
    REAL,
    STRING,
    UNIT,
    UNKNOWN,
    FuncT,
    ListT,
    Modular,
    Obj,
    Prim,
    Refined,
    Type,
    Union,
    has_none,
    subtype,
    union,
    without_none,
)
from mathterpiece.nodes import (
    BoolLit,
    ColorLit,
    ComplexLit,
    Form,
    IntLit,
    Name,
    Node,
    NoneLit,
    Pos,
    RatioLit,
    RealLit,
    StrLit,
)
from mathterpiece.parse import parse

BUILTIN_TYPE_NAMES: dict[str, Type] = {
    "int": INT,
    "ratio": RATIO,
    "real": REAL,
    "complex": COMPLEX,
    "unit": UNIT,
    "nonneg": NONNEG,
    "angle": ANGLE,
    "bool": BOOL,
    "string": STRING,
    "color": COLOR,
    "point": POINT,
    "none": NONE,
    "rand-seed": INT,
    "func": FuncT(None, UNKNOWN),
    "list": ListT(UNKNOWN),
    "ease": FuncT((UNIT,), REAL),
    "curve": FuncT((REAL,), POINT),
    "colormap": FuncT((REAL,), COLOR),
}
OBJECT_TYPE_NAMES = frozenset(
    """shape circle rect ellipse line triangle polyline polygon bezier arc ring text group scene
    formula term record font movement movement-group page-object component view control listener
    writer jumper mover canvas readout display slider button play stepper toggle""".split()
)
CONSTANTS = {"pi": REAL, "tau": REAL, "euler": REAL}
LETTERS = frozenset({"T", "U", "A", "N"})
ARITHMETIC = frozenset({"+", "-", "*", "/", "^", "mod"})
COMPARISONS = frozenset({"<", "<=", ">", ">="})


class Letter(Type):
    """A type letter of a signature (docs/spec/builtins.md, How to read this page)."""

    def __init__(self, name: str):
        self.name = name

    def __repr__(self) -> str:
        return self.name

    def __eq__(self, other) -> bool:
        return isinstance(other, Letter) and other.name == self.name

    def __hash__(self) -> int:
        return hash(("letter", self.name))


def prove(resolved: Resolved) -> dict[int, Type]:
    """The type of each declaration and binding, by its key. Raises CompileError for a source that
    breaks a rule that this step checks."""
    p = _Prover(resolved.decls)
    for forms in resolved.imported:
        for f in forms:
            p.item(f)
    for f in resolved.forms:
        p.item(f)
    return p.types


def _strip(t: Type) -> Type:
    """The type with its conditions left out, also inside lists and unions."""
    if isinstance(t, Refined):
        return _strip(t.base)
    if isinstance(t, ListT):
        return ListT(_strip(t.item), t.length)
    if isinstance(t, Union):
        return union(*(_strip(m) for m in t.members))
    if isinstance(t, Modular):
        return t
    return t


def _label(node: Node) -> str | None:
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Name):
        first = node.items[0]
        if len(first.parts) == 1 and isinstance(first.parts[0], str):
            return first.parts[0]
    return None


def _number(t: Type) -> int | None:
    t = _strip(t)
    if isinstance(t, Prim) and t.name in NUMBERS:
        return NUMBERS.index(t.name)
    return None


_SIGNATURE_TYPES: dict[str, Type] = {}


def signature_type(text: str | None) -> Type:
    """A type written in a signature, with its type letters as Letter."""
    if text is None:
        return UNKNOWN
    if text not in _SIGNATURE_TYPES:
        try:
            (form,) = rewrite(parse(f"(f {text})"))
            _SIGNATURE_TYPES[text] = _sig_type(form.items[1])
        except Exception:
            _SIGNATURE_TYPES[text] = UNKNOWN
    return _SIGNATURE_TYPES[text]


def _sig_type(node: Node) -> Type:
    if isinstance(node, NoneLit):
        return NONE
    if isinstance(node, Name) and len(node.parts) == 1:
        text = node.parts[0]
        if text in LETTERS:
            return Letter(text)
        if text in BUILTIN_TYPE_NAMES:
            return BUILTIN_TYPE_NAMES[text]
        if text in OBJECT_TYPE_NAMES:
            return Obj(text)
        return UNKNOWN
    head = _label(node)
    if head == "type-union":
        return (
            union(*(_sig_type(x) for x in node.items[1:]))
            if not any(isinstance(_sig_type(x), Letter) for x in node.items[1:])
            else Union(frozenset(_sig_type(x) for x in node.items[1:]))
        )
    if head == "type-apply":
        what = node.items[1].parts[0] if isinstance(node.items[1], Name) else None
        args = [_sig_type(x) for x in node.items[2:]]
        if what == "list" and len(args) == 1:
            return ListT(args[0])
        if what == "func" and args:
            return FuncT(tuple(args[:-1]), args[-1])
        return UNKNOWN
    if isinstance(node, Form) and node.items:
        return _sig_type(node.items[0])
    return UNKNOWN


class _Prover:
    def __init__(self, decls: dict[int, Decl]):
        self.decls = decls
        self.types: dict[int, Type] = {}
        # The types that the declared types (type, motif, variant, animation) stand for.
        self.named_types: dict[int, Type] = {}
        # The attributes of each record, by the key of its name.
        self.fields: dict[int, dict[str, Type]] = {}

    def fail(self, msg: str, node: Node) -> None:
        raise CompileError(msg, getattr(node, "pos", Pos(0, 0)))

    # Types written in the source.

    def type_(self, node: Node) -> Type:
        if isinstance(node, NoneLit):
            return NONE
        if isinstance(node, Name) and len(node.parts) == 1:
            text = node.parts[0]
            if text in BUILTIN_TYPE_NAMES:
                return BUILTIN_TYPE_NAMES[text]
            if text in OBJECT_TYPE_NAMES:
                return Obj(text)
            return UNKNOWN
        if isinstance(node, Ref):
            return self.named_types.get(node.decl, UNKNOWN)
        head = _label(node)
        if head == "type-union":
            return union(*(self.type_(x) for x in node.items[1:]))
        if head == "type-apply":
            what = node.items[1].parts[0] if isinstance(node.items[1], Name) else None
            args = [self.type_(x) for x in node.items[2:]]
            if what == "list" and len(args) == 1:
                return ListT(args[0])
            if what == "func" and args:
                return FuncT(tuple(args[:-1]), args[-1])
            self.fail("a type in brackets is list[T] or func[P… R]", node)
        if head == "modular":
            return UNKNOWN
        if isinstance(node, Form) and node.items:
            return self.refined(self.type_(node.items[0]), node.items[1:])
        return UNKNOWN

    def refined(self, t: Type, conditions) -> Type:
        lo = hi = None
        lo_open = hi_open = False
        for c in conditions:
            head = _label(c)
            value = (
                self.known_number(c.items[1]) if isinstance(c, Form) and len(c.items) == 2 else None
            )
            if head in (">=", ">") and value is not None:
                lo, lo_open = value, head == ">"
            elif head in ("<=", "<") and value is not None:
                hi, hi_open = value, head == "<"
        if lo is None and hi is None:
            return t
        return Refined(t, lo, hi, lo_open, hi_open)

    def known_number(self, node: Node):
        if isinstance(node, IntLit):
            return Fraction(node.value)
        if isinstance(node, RatioLit):
            return node.value
        if isinstance(node, RealLit):
            return node.value
        if _label(node) == "-" and len(node.items) == 2:
            v = self.known_number(node.items[1])
            return -v if v is not None else None
        return None

    # Items of bodies.

    def item(self, node: Node) -> None:
        if not isinstance(node, Form) or not node.items:
            self.expr(node)
            return
        head = node.items[0]
        label = _label(node)
        if (
            label in ("func",)
            or _label(head) == "type-apply"
            and isinstance(head.items[1], Name)
            and head.items[1].parts[0] == "func"
        ):
            self.function(node)
            return
        if label == "colormap" and len(node.items) >= 2 and isinstance(node.items[1], Def):
            self.types[node.items[1].decl] = FuncT((REAL,), COLOR)
            for x in node.items[2:]:
                self.expr(x) if not _label(x) else None
            return
        if label == "type" and len(node.items) >= 3 and isinstance(node.items[1], Def):
            self.named_types[node.items[1].decl] = self.refined(
                self.type_(node.items[2]), node.items[3:]
            )
            return
        if label in ("motif", "variant", "animation") and isinstance(node.items[1], Def):
            self.named_types[node.items[1].decl] = Obj(label, node.items[1].decl)
            self.types[node.items[1].decl] = UNKNOWN
            return
        if label in ("let", "foreach"):
            self.binder(node, self.item)
            return
        if label in ("import", "doc", "interface"):
            return
        if label == "record" and len(node.items) > 1 and isinstance(node.items[1], Def):
            key = node.items[1].decl
            self.types[key] = Obj("record", key)
            fields = {}
            for x in node.items[2:]:
                self.item(x)
                if isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def):
                    fields[x.items[1].text] = self.types.get(x.items[1].decl, UNKNOWN)
            self.fields[key] = fields
            return
        shape = _nullable_shape(head)
        if shape is not None:
            self.object(node, shape, nullable=True)
            return
        if label in SIGNATURES and label not in OBJECT_TYPE_NAMES and self.decls_kind(head) is None:
            self.object(node, label)
            return
        if isinstance(head, Name) and len(head.parts) == 1 and head.parts[0] in OBJECT_TYPE_NAMES:
            self.object(node, head.parts[0])
            return
        if len(node.items) >= 2 and isinstance(node.items[1], Def) and self.is_type_node(head):
            self.variable(node)
            return
        for x in node.items[1:]:
            if isinstance(x, Form) and x.items:
                self.item(x) if self.is_declaration(x) else None

    def is_type_node(self, node: Node) -> bool:
        if isinstance(node, Name):
            return len(node.parts) == 1 and node.parts[0] in BUILTIN_TYPE_NAMES
        if isinstance(node, Ref):
            return node.decl in self.named_types and self.decls[node.decl].kind == "type"
        return _label(node) in ("type-apply", "type-union", "type-intersect") or (
            isinstance(node, Form) and bool(node.items) and self.is_type_node(node.items[0])
        )

    def is_declaration(self, node: Form) -> bool:
        return len(node.items) > 1 and isinstance(node.items[1], Def)

    def decls_kind(self, node: Node) -> str | None:
        return (
            self.decls[node.decl].kind
            if isinstance(node, Ref) and node.decl in self.decls
            else None
        )

    def object(self, node: Form, kind: str, nullable: bool = False) -> None:
        """A declaration whose head has a signature: each named argument and each positional
        argument is checked against the type that the signature gives it (Rule expected-types)."""
        sig = _merged(kind) if kind in SIGNATURES else {"named": {}, "positional": []}
        named, slots = sig["named"], sig["positional"]
        start = 1
        if len(node.items) > 1 and isinstance(node.items[1], Def):
            t = Obj(kind) if kind in OBJECT_TYPE_NAMES else UNKNOWN
            self.types[node.items[1].decl] = union(t, NONE) if nullable else t
        k = 0
        for x in node.items[start:]:
            label = _label(x)
            if (
                isinstance(x, Def)
                or isinstance(x, NoneLit)
                and k == 0
                and slots
                and slots[0]["name"] == "NAME"
            ):
                k += 1
                continue
            if isinstance(x, Form) and self.is_declaration(x):
                self.item(x)
            elif label in ("let", "foreach"):
                self.item(x)
            elif label in named and isinstance(x.items[0], Name):
                spec = named[label]
                values = [self.expr(v) for v in x.items[1:]]
                expected = signature_type(spec.get("value")) if "value" in spec else UNKNOWN
                if values and not _has_letter(expected):
                    self.check(values[0], expected, x.items[1], f"the argument {label}")
            else:
                t = self.expr(x)
                slot = slots[min(k, len(slots) - 1)] if slots else None
                if slot is not None and slot["name"] != "NAME":
                    expected = signature_type(slot["type"])
                    if not _has_letter(expected) and not (
                        isinstance(expected, Obj)
                        and expected.kind in ("movement", "movement-group")
                    ):
                        self.check(t, expected, x, f"the argument {slot['name']}")
                if slot is not None and slot["mult"] not in ("*", "+"):
                    k += 1

    def variable(self, node: Form) -> None:
        declared = self.type_(node.items[0])
        name = node.items[1]
        values = [x for x in node.items[2:] if not _is_condition(x)]
        conditions = [x for x in node.items[2:] if x not in values]
        declared = self.refined(declared, conditions) if conditions else declared
        if values:
            value = self.expr(values[0])
            if (
                isinstance(declared, ListT)
                and isinstance(declared.item, type(UNKNOWN))
                and declared.item == UNKNOWN
            ):
                declared = value
            self.check(value, declared, values[0], "the value of a variable")
        self.types[name.decl] = declared

    def function(self, node: Form) -> None:
        head = node.items[0]
        declared = (
            self.type_(head.items[2])
            if _label(head) == "type-apply" and len(head.items) > 2
            else None
        )
        name, params = node.items[1], node.items[2]
        param_types = self.params(params)
        if isinstance(name, Def):
            self.types[name.decl] = FuncT(tuple(param_types), declared or UNKNOWN)
        body = [x for x in node.items[3:] if _label(x) != "doc"]
        result = self.expr(body[0]) if body else UNKNOWN
        if declared is not None:
            self.check(result, declared, body[0] if body else node, "the body of a function")
        elif isinstance(name, Def):
            self.types[name.decl] = FuncT(tuple(param_types), result)

    def params(self, params: Node) -> list[Type]:
        out = []
        for p in getattr(params, "items", ()):
            if isinstance(p, Def):
                self.types[p.decl] = UNKNOWN
                out.append(UNKNOWN)
            elif isinstance(p, Form) and len(p.items) >= 2 and isinstance(p.items[1], Def):
                t = self.type_(p.items[0])
                conditions = [c for c in p.items[2:] if _label(c) in (">=", ">", "<=", "<")]
                t = self.refined(t, conditions) if conditions else t
                self.types[p.items[1].decl] = t
                out.append(t)
                for d in p.items[2:]:
                    if d not in conditions:
                        self.check(self.expr(d), t, d, "the default of a parameter")
        return out

    def binder(self, node: Form, then) -> Type:
        label = _label(node)
        if label == "let":
            for pair in node.items[1].items:
                self.types[pair.items[0].decl] = self.expr(pair.items[1])
        else:
            over = self.expr(node.items[2])
            name = node.items[1]
            if _number(over) == 0:
                self.types[name.decl] = INT
            elif isinstance(_strip(over), ListT):
                self.types[name.decl] = over.item if isinstance(over, ListT) else UNKNOWN
            else:
                self.types[name.decl] = UNKNOWN
        result = UNKNOWN
        for x in node.items[2 if label == "let" else 3 :]:
            result = then(x)
        return result

    # Checks.

    def check(self, actual: Type, expected: Type, node: Node, what: str) -> None:
        """A value of type actual where expected is expected (Rule form-types), with the conditions
        left out: those are proved by the ranges."""
        # Whether a value that may be none is allowed is proved with the ranges and lengths
        # (Rule none-without-ranges), so here none is left out.
        a, e = _strip(actual), _strip(expected)
        if not subtype(without_none(a), e):
            self.fail(f"{what} is of type {a}, where {e} is expected", node)

    # Expressions.

    def expr(self, node: Node) -> Type:
        if isinstance(node, IntLit):
            return INT
        if isinstance(node, RatioLit):
            return RATIO
        if isinstance(node, RealLit):
            return REAL
        if isinstance(node, ComplexLit):
            return COMPLEX
        if isinstance(node, StrLit):
            return STRING
        if isinstance(node, BoolLit):
            return BOOL
        if isinstance(node, NoneLit):
            return NONE
        if isinstance(node, ColorLit):
            return COLOR
        if isinstance(node, Ref):
            decl = self.decls.get(node.decl)
            if decl is not None and decl.kind == "builtin":
                return CONSTANTS.get(node.text, UNKNOWN)
            return self.types.get(node.decl, UNKNOWN)
        if not isinstance(node, Form) or not node.items:
            return UNKNOWN
        label = _label(node)
        items = node.items
        if label == "if" and len(items) == 4:
            test = self.expr(items[1])
            if has_none(_strip(test)):
                self.fail("the test of an if may be none", items[1])
            if not subtype(_strip(test), BOOL):
                self.fail(
                    f"the test of an if is of type {_strip(test)}, where bool is expected", items[1]
                )
            a, b = self.expr(items[2]), self.expr(items[3])
            both = union(a, b)
            if (
                isinstance(both, Union)
                and not any(both == t for t in (a, b))
                and NONE not in both.members
            ):
                # Two branches of unrelated types: when the test is known in the prove step only
                # one of them is taken (Rule known-condition-takes-one-branch), which the fold
                # part decides.
                return UNKNOWN
            return both
        if label in ("let", "foreach"):
            return self.binder(node, self.expr)
        if label == "list-of":
            ts = [self.expr(x) for x in items[1:]]
            return ListT(union(*ts), len(ts)) if ts else ListT(UNKNOWN, 0)
        if label == "point-of":
            ts = [self.expr(x) for x in items[1:]]
            for t, x in zip(ts, items[1:], strict=False):
                if not subtype(_strip(without_none(t)), REAL):
                    self.fail(f"a coordinate of a point is a real, not {_strip(t)}", x)
            return union(POINT, NONE) if any(has_none(t) for t in ts) else POINT
        if label == "fn":
            params = items[1]
            ps = self.params(params) if isinstance(params, Form) else self.params(Form((params,)))
            body = self.expr(items[2]) if len(items) > 2 else UNKNOWN
            return FuncT(tuple(ps), body)
        if label == "as" and len(items) == 3:
            t = self.type_(items[1])
            self.check(self.expr(items[2]), t, items[2], "the expression of an as")
            return t
        if label in ("name", ".", "free", "or?", "type-of", "rec", "color-of", "move", "with-lag"):
            for x in items[1:]:
                if isinstance(x, Form) and _label(x) in (
                    "to",
                    "duration",
                    "ease",
                    "path",
                    "lag",
                    "doc",
                ):
                    for v in x.items[1:]:
                        self.expr(v)
                elif not isinstance(x, (StrLit,)):
                    self.expr(x)
            if label == ".":
                return self.dot(node)
            if label == "move":
                self.move(node)
                return Obj("movement")
            if label == "with-lag":
                return Obj("movement-group")
            if label == "free" and len(items) == 2:
                return self.expr(items[1])
            return UNKNOWN
        fn = items[0]
        if isinstance(fn, Ref):
            decl = self.decls.get(fn.decl)
            if decl is not None and decl.kind == "builtin":
                return self.builtin_call(fn.text, node)
            if decl is not None and decl.pos.line == 0 and fn.text in SIGNATURES:
                return self.signed_call(fn.text, node)
            t = self.types.get(fn.decl, UNKNOWN)
            args = [
                self.expr(x)
                for x in items[1:]
                if not (
                    isinstance(x, Form)
                    and _label(x)
                    and not isinstance(x.items[0], Ref)
                    and _label(x) in ("seed",)
                )
            ]
            if isinstance(t, FuncT) and t.params is not None:
                return self.call(t, args, node)
            return UNKNOWN
        for x in items[1:]:
            self.expr(x)
        return UNKNOWN

    def dot(self, node: Form) -> Type:
        """The type of (. X K) (Rule form-types)."""
        if len(node.items) != 3:
            return UNKNOWN
        whole = _strip(without_none(self.expr(node.items[1])))
        key = node.items[2]
        label = key.value if isinstance(key, StrLit) else None
        nullable = has_none(self.expr(node.items[1]))
        t = UNKNOWN
        if whole == POINT and (label in ("x", "y") or isinstance(key, IntLit)):
            t = REAL
        elif isinstance(whole, ListT):
            if label == "length":
                t = INT
            elif label is None and _number(self.expr(key)) == 0:
                t = whole.item
        elif isinstance(whole, Obj) and whole.kind == "record" and whole.key in self.fields:
            if label is not None and label not in self.fields[whole.key]:
                self.fail(f"the record has no attribute {label!r}", key)
            t = self.fields[whole.key].get(label, UNKNOWN)
        elif isinstance(whole, Obj) and whole.kind in SHAPE_ATTRIBUTES and label is not None:
            t = SHAPE_ATTRIBUTES[whole.kind].get(label, UNKNOWN)
        return union(t, NONE) if nullable and t != UNKNOWN else t

    def move(self, node: Form) -> None:
        """The value of the to of a move is of the type of its target, without its conditions
        (Rule expected-types)."""
        if len(node.items) < 2:
            return
        target = self.expr(node.items[1])
        for x in node.items[2:]:
            if _label(x) == "to" and len(x.items) == 2 and not isinstance(node.items[1], NoneLit):
                self.check(self.expr(x.items[1]), _strip(target), x.items[1], "the value of a to")

    def call(self, t: FuncT, args: list[Type], node: Form) -> Type:
        if len(args) > len(t.params):
            self.fail(f"the function takes {len(t.params)} arguments, not {len(args)}", node)
        propagates = False
        for a, p, x in zip(args, t.params, node.items[1:], strict=False):
            if has_none(_strip(a)) and not has_none(_strip(p)):
                propagates = True
                a = without_none(a)
            self.check(a, p, x, "an argument")
        return union(t.result, NONE) if propagates else t.result

    def builtin_call(self, text: str, node: Form) -> Type:
        args = [self.expr(x) for x in node.items[1:] if not self.named_arg(x)]
        for x in node.items[1:]:
            if self.named_arg(x):
                for v in x.items[1:]:
                    self.expr(v)
        if text in ARITHMETIC:
            return self.arithmetic(text, args, node)
        if text in COMPARISONS:
            for a, x in zip(args, node.items[1:], strict=False):
                if (
                    _number(without_none(a)) is None
                    and a != UNKNOWN
                    or _number(without_none(a)) == 3
                ):
                    self.fail(f"{text} compares ints, ratios or reals, not {_strip(a)}", x)
            return self.propagate(BOOL, args)
        if text in ("=", "!="):
            return BOOL
        if text == "not":
            for a, x in zip(args, node.items[1:], strict=False):
                if not subtype(_strip(without_none(a)), BOOL):
                    self.fail(f"not takes a bool, not {_strip(a)}", x)
            return self.propagate(BOOL, args)
        if text in ("none?", "some?"):
            return BOOL
        if text in SIGNATURES:
            return self.signed_call(text, node, args)
        return UNKNOWN

    def named_arg(self, x: Node) -> bool:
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
            )
        )

    def propagate(self, result: Type, args: list[Type]) -> Type:
        return union(result, NONE) if any(has_none(_strip(a)) for a in args) else result

    def arithmetic(self, text: str, args: list[Type], node: Form) -> Type:
        stripped = [_strip(without_none(a)) for a in args]
        if any(t == UNKNOWN for t in stripped):
            return self.propagate(UNKNOWN, args)
        if all(isinstance(t, ListT) for t in stripped) or any(
            isinstance(t, ListT) for t in stripped
        ):
            return self.propagate(UNKNOWN, args)
        if any(t == POINT for t in stripped):
            return self.propagate(POINT, args)
        if any(isinstance(t, Modular) for t in stripped):
            return self.propagate(UNKNOWN, args)
        ranks = []
        for t, x in zip(stripped, node.items[1:], strict=False):
            r = _number(t)
            if r is None:
                self.fail(f"{text} takes numbers, not {t}", x)
            ranks.append(r)
        top = max(ranks) if ranks else 0
        if text == "/" and top == 0:
            top = 1
        if text == "^":
            if top == 3:
                result = COMPLEX
            elif ranks and ranks[0] == 0 and len(ranks) > 1 and ranks[1] == 0:
                result = UNKNOWN
            else:
                result = REAL if top >= 1 else UNKNOWN
            return self.propagate(result, args)
        return self.propagate(Prim(NUMBERS[top]), args)

    def signed_call(self, text: str, node: Form, args: list[Type] | None = None) -> Type:
        if args is None:
            args = [self.expr(x) for x in node.items[1:] if not self.named_arg(x)]
        named = {
            _label(x): [self.expr(v) for v in x.items[1:]]
            for x in node.items[1:]
            if self.named_arg(x)
        }
        last_error = None
        # A signature that takes no type letter is tried first, so that (abs X:complex):real is
        # chosen for a complex over (abs X:N):N.
        results = []
        for sig in _expanded(text):
            try:
                results.append(self.match(sig, args, named, node))
            except CompileError as e:
                last_error = e
        if not results:
            if last_error is not None:
                raise last_error
            return UNKNOWN
        # When several signatures take the arguments, the narrowest result is the call's type: so
        # (abs 3+4i) is a real by (abs X:complex):real, and (abs 2) an int by (abs X:N):N.
        for r in results:
            if all(subtype(r, other) for other in results):
                return r
        return results[0]

    def match(self, sig: dict, args: list[Type], named: dict, node: Form) -> Type:
        slots = sig["positional"]
        params: list[Type] = []
        k = 0
        for _ in args:
            if k >= len(slots):
                self.fail("too many arguments", node)
            slot = slots[k]
            params.append(signature_type(slot["type"]))
            if slot["mult"] not in ("*", "+"):
                k += 1
        needed = [s for s in slots[k:] if s["mult"] in ("", "+")]
        if needed and not (len(slots) > 0 and k < len(slots) and slots[k]["mult"] == "+" and args):
            if any(s["mult"] == "" for s in slots[k:]):
                self.fail("too few arguments", node)
        for label in named:
            if label not in sig["named"]:
                self.fail(f"no argument ({label} …) here", node)
        bindings: dict[str, list[Type]] = {}
        propagates = False
        pairs = list(zip(args, params, strict=False))
        for label, values in named.items():
            if values:
                pairs.append((values[0], signature_type(sig["named"][label].get("value"))))
        for a, p in pairs:
            if has_none(_strip(a)) and not _allows_none(p):
                propagates = True
                a = without_none(a)
            self.bind(p, _strip(a), bindings)
        chosen = {}
        for letter, candidates in bindings.items():
            known = [c for c in candidates if c != UNKNOWN]
            if not known:
                chosen[letter] = UNKNOWN
                continue
            u = union(*known)
            if isinstance(u, Union) and u not in known:
                self.fail("the arguments mix types that no one type of the signature holds", node)
            if letter == "N" and _number(u) is None:
                self.fail(f"a number is expected, not {u}", node)
            chosen[letter] = u
        for a, p in pairs:
            expected = _subst(p, chosen)
            if not subtype(_strip(without_none(a)), _strip(expected)) and not isinstance(
                expected, FuncT
            ):
                self.fail(
                    f"an argument of type {_strip(a)} where {_strip(expected)} is expected", node
                )
        result = _subst(signature_type(sig.get("result")), chosen)
        return union(result, NONE) if propagates else result

    def bind(self, p: Type, a: Type, bindings: dict) -> None:
        if isinstance(p, Letter):
            bindings.setdefault(p.name, []).append(a)
        elif isinstance(p, ListT) and isinstance(a, ListT):
            self.bind(p.item, a.item, bindings)
        elif (
            isinstance(p, Union)
            and NONE in p.members
            and any(isinstance(m, Letter) for m in p.members)
        ):
            # T|none: T is the type without none.
            letter = next(m for m in p.members if isinstance(m, Letter))
            bindings.setdefault(letter.name, []).append(without_none(a))
        elif isinstance(p, Union):
            letters = [
                m
                for m in p.members
                if isinstance(m, Letter) or isinstance(m, ListT) and isinstance(m.item, Letter)
            ]
            if isinstance(a, ListT):
                for m in letters:
                    if isinstance(m, ListT):
                        self.bind(m, a, bindings)
                        return
            for m in letters:
                if isinstance(m, Letter):
                    bindings.setdefault(m.name, []).append(a)
                    return
        elif (
            isinstance(p, FuncT)
            and isinstance(a, FuncT)
            and p.params
            and a.params
            and len(p.params) == len(a.params)
        ):
            for q, b in zip(p.params, a.params, strict=True):
                if isinstance(q, Letter) and b != UNKNOWN:
                    bindings.setdefault(q.name, []).append(b)
            if isinstance(p.result, Letter) and a.result != UNKNOWN:
                bindings.setdefault(p.result.name, []).append(_strip(a.result))


def _nullable_shape(head: Node) -> str | None:
    """The shape kind of a head written H|none."""
    if _label(head) == "type-union":
        for t in head.items[1:]:
            if isinstance(t, Name) and len(t.parts) == 1 and t.parts[0] in SHAPE_ATTRIBUTES:
                return t.parts[0]
    return None


def _has_letter(t: Type) -> bool:
    if isinstance(t, Letter):
        return True
    if isinstance(t, ListT):
        return _has_letter(t.item)
    if isinstance(t, Union):
        return any(_has_letter(m) for m in t.members)
    if isinstance(t, FuncT):
        return any(_has_letter(p) for p in (t.params or ())) or _has_letter(t.result)
    return False


def _shape_attributes() -> dict[str, dict[str, Type]]:
    """The attributes of each kind of shape and their types, from the signatures of the spec,
    with x, y and pos, which every shape has (docs/spec/scene.md), and its name."""
    out = {}
    for kind in (
        "circle rect ellipse line triangle polyline polygon bezier arc ring text group row column"
    ).split():
        named = _merged(kind)["named"]
        attrs = {
            label: signature_type(spec["value"]) for label, spec in named.items() if "value" in spec
        }
        attrs.update({"x": REAL, "y": REAL, "pos": POINT, "name": STRING})
        out[kind] = {k: v for k, v in attrs.items() if not _has_letter(v)}
    return out


def _is_condition(x: Node) -> bool:
    """A condition or a doc among the items of a variable: (>= c) and the others take one value,
    while a comparison such as (< a b) is a call."""
    label = _label(x)
    if label in (">=", ">", "<=", "<", "length"):
        return len(x.items) == 2
    return label in ("one-of", "const", "doc")


def _expanded(head: str) -> list[dict]:
    """The signatures of a head, each with the arguments of its (like X) put in."""
    out = []
    for sig in SIGNATURES[head]:
        sig = dict(sig, positional=list(sig["positional"]), named=dict(sig["named"]))
        for like in sig.get("like", []):
            for inner in _expanded(like) if like in SIGNATURES else []:
                sig["positional"] += inner["positional"]
                sig["named"].update(inner["named"])
        out.append(sig)
    return out


def _has_letters(sig: dict) -> bool:
    types = [s["type"] for s in sig["positional"]] + [n.get("value") for n in sig["named"].values()]
    return any(
        t
        and any(
            letter in t.replace("[", " ").replace("]", " ").replace("|", " ").split()
            for letter in LETTERS
        )
        for t in types
    )


def _allows_none(t: Type) -> bool:
    return (
        has_none(t)
        or isinstance(t, Union)
        and any(isinstance(m, Letter) for m in t.members)
        and NONE in t.members
    )


def _subst(t: Type, chosen: dict) -> Type:
    if isinstance(t, Letter):
        return chosen.get(t.name, UNKNOWN)
    if isinstance(t, ListT):
        return ListT(_subst(t.item, chosen), t.length)
    if isinstance(t, FuncT):
        return FuncT(
            None if t.params is None else tuple(_subst(p, chosen) for p in t.params),
            _subst(t.result, chosen),
        )
    if isinstance(t, Union):
        return union(*(_subst(m, chosen) for m in t.members))
    return t


SHAPE_ATTRIBUTES = _shape_attributes()

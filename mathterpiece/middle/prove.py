"""The prove step of Rule compile-steps (docs/spec/compiler-runtime.md): each expression except a
clause gets a type (docs/spec/types.md), and each condition and range is proved
(docs/spec/well-formedness.md).

This first part gives types and checks them against the types that are expected (Rule
expected-types and Rule form-types), with conditions left out: the ranges and conditions are
proved in a later part. An expression that it does not type yet gets the type Unknown, which is
accepted everywhere, so that it never rejects a source for a form that it does not check."""

from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import partial

from mathterpiece import colors
from mathterpiece.colors import is_color as holds_color
from mathterpiece.errors import CompileError
from mathterpiece.middle import correct
from mathterpiece.middle import numbers as num
from mathterpiece.middle import ranges as rg
from mathterpiece.middle.counts import check_counts
from mathterpiece.middle.depth import Depths, greatest_depth, is_fn
from mathterpiece.middle.evaluate import SPECIAL_FORMS, BadColor, ObjectValue, fmt, known_color
from mathterpiece.middle.latex import latex_problem
from mathterpiece.middle.marks import marks_of
from mathterpiece.middle.resolve import (
    BUILTIN_FUNCTIONS,
    FUNCTION_ARGUMENTS,
    FUNCTION_LABELS,
    KEYWORDS,
    LISTENER_HEADS,
    NO_NAME,
    SHAPE_HEADS,
    TYPE_KINDS,
    Decl,
    Def,
    Ref,
    Resolved,
    _let_foreach_items,
    _merged,
    is_name,
)
from mathterpiece.middle.rewrite import BUILTIN_TYPES, rewrite
from mathterpiece.middle.signatures import SIGNATURES
from mathterpiece.middle.sites import RANDOM, parameters_around
from mathterpiece.middle.types import (
    ANGLE,
    BASE,
    BOOL,
    COLOR,
    COMPLEX,
    FUNC,
    HOLDS,
    INT,
    LISTED,
    LISTENER_KINDS,
    NAMES,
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
    NoRange,
    Obj,
    Prim,
    Refined,
    Type,
    Union,
    default_number,
    has_length,
    has_none,
    held,
    subtype,
    union,
    without_none,
)
from mathterpiece.middle.types import shown as _shown
from mathterpiece.middle.writers import JUMPERS, SELECTS, WRITERS, holds_guards, holds_options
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
    plain_variant,
)
from mathterpiece.parse import parse, valid_name_part

EASE = FuncT((UNIT,), REAL)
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
    "func": FUNC,
    "list": ListT(UNKNOWN),
    "ease": EASE,
    "curve": FuncT((REAL,), POINT),
    "colormap": FuncT((REAL,), COLOR),
}
OBJECT_TYPE_NAMES = frozenset(
    """shape circle rect ellipse line triangle polyline polygon bezier arc ring text group scene
    formula term record font movement movement-group page-object component view control listener
    writer jumper mover canvas readout display slider button play stepper toggle""".split()
) | frozenset(LISTENER_KINDS)
# Each kind of declaration of a group, whose type is group (Rule the-types).
GROUP_KINDS = ("group", "row", "column")


def _object_type(kind: str | None, other: Type = UNKNOWN) -> Type:
    """The type of an object declared with a form, or other when the form declares no object."""
    if kind in GROUP_KINDS:
        return Obj("group")
    return Obj(kind) if kind in OBJECT_TYPE_NAMES else other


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


@dataclass(frozen=True)
class _Member:
    """A member of a collection after the expand step: its name, or None when it has none or the
    prove step does not know it, whether a value builds its name, its declaration, the values of
    the foreach names of its copy, and its type."""

    name: str | None
    built: bool
    form: Form
    env: dict
    type: Type


def prove(resolved: Resolved) -> dict[int, Type]:
    """The type of each declaration and binding, by its key. Raises CompileError for a source that
    breaks a rule that this step checks."""
    return prover(resolved).types


class NameFound(Exception):
    """A string spells a name for a declaration that changes how the forms after it are read: the
    name of a built-in function or constant, which from there on refers to what is declared (Rule
    declaration-names), a name of a scope around the declaration, or the name of a type, which is
    the head of variables. The rewrite step cannot know it, so the names are resolved again. within
    is the place of the form whose body declares the name, or None for the scope of a file."""

    def __init__(self, text: str, pos: Pos, within: Pos | None = None):
        super().__init__(text)
        self.text, self.pos, self.within = text, pos, within or pos.file


class TemplatesFound(Exception):
    """A shape is declared with a motif or a variant whose name a string builds in the same file.
    The rewrite step cannot know what such a name stands for, so the names are resolved again.
    kinds has the kind and the place of each such motif and variant, by its name and its file."""

    def __init__(self, kinds: dict[tuple, tuple]):
        super().__init__()
        self.kinds = kinds


def prover(
    resolved: Resolved,
    hidden: frozenset = frozenset(),
    built: frozenset = frozenset(),
    nameless: frozenset = frozenset(),
) -> _Prover:
    """The prover after it has checked the source, for the steps after it to read the types. hidden
    has the names of NameFound that are resolved already, and built those of TemplatesFound.
    nameless has the keys of the motifs and the variants with a shape that has no name."""
    for forms in (*resolved.imported, resolved.forms):
        check_counts(forms, resolved.decls, ARITY)
    p = _Prover(resolved.decls)
    p.left_ids = {id(n) for n in resolved.left}
    p.through_scene = {id(n) for n in resolved.through_scene}
    p.hidden, p.built, p.nameless = hidden, built, nameless
    stems = resolved.stems or ("",) * len(resolved.imported)
    imported = []
    for stem, forms in zip(stems, resolved.imported, strict=True):
        # Each file has its own names (Rule names-from-values).
        p.name_scopes, p.scene_names = [{}], set()
        imported.append([])
        for f in forms:
            f = p.with_templates(f)
            p.listener_places(f)
            p.item(f)
            imported[-1].append(p.as_proved(f))
            p.no_free_variable(f, stem)
        p.file_names[stem] = p.name_scopes[0]
    p.name_scopes, p.scene_names = [{}], set()
    written = []
    for f in resolved.forms:
        f = p.with_templates(f)
        p.top_level(f)
        p.listener_places(f)
        p.item(f)
        written.append(p.as_proved(f))
    # The later steps read the same forms, since the types are kept by the ids of their parts.
    resolved.forms, resolved.imported = tuple(written), tuple(map(tuple, imported))
    p.finished = True
    return p


def _strip(t: Type) -> Type:
    """The type with its conditions left out, also inside lists and unions."""
    if isinstance(t, (Refined, NoRange)):
        return _strip(t.base)
    if isinstance(t, ListT):
        return ListT(_strip(t.item))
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


def _gradual(t: Type) -> bool:
    """Whether a value of a type can change gradually: a number, a point, a color or a list of
    these (Rule discrete-targets)."""
    t = _strip(t)
    if t == UNKNOWN or isinstance(t, Modular):
        return True
    if isinstance(t, ListT):
        return _gradual(without_none(t.item))
    if isinstance(t, Union):
        return all(_gradual(m) for m in t.members if m != NONE)
    return _number(t) is not None or t in (POINT, COLOR)


def _holds_function(t: Type) -> bool:
    """Whether a type is a function, or a list or a union that holds one."""
    t = _strip(t)
    if isinstance(t, FuncT):
        return True
    if isinstance(t, ListT):
        return _holds_function(t.item)
    if isinstance(t, Union):
        return any(_holds_function(m) for m in t.members)
    return False


def _uncounted(t: Type) -> str | None:
    """What a value of a type may be that has no whole numbers of its own for a hash (Rule
    random-argument-numbers), and None when each value has some."""
    t = _strip(without_none(t))
    if isinstance(t, FuncT):
        return "a function"
    if isinstance(t, ListT):
        return _uncounted(t.item)
    if isinstance(t, Union):
        return next(filter(None, map(_uncounted, sorted(t.members, key=str))), None)
    if not isinstance(t, Obj):
        return None
    movement = Obj("movement")
    if t.kind in MOVEMENT_KINDS or t.kind == "interface" and _may_have(movement, t.key):
        return "a movement"
    return None


def _modular_ends(t: Type) -> tuple | None:
    """lo and hi of a modular type, refined or not, or None for any other type."""
    t = without_none(t)
    while isinstance(t, (Refined, NoRange)):
        t = t.base
    if isinstance(t, Union):
        # Two values of one modular type with different ranges.
        found = {_modular_ends(m) for m in t.members}
        return found.pop() if len(found) == 1 else None
    return (t.lo, t.hi) if isinstance(t, Modular) else None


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
        base = _sig_type(node.items[0])
        return _refine_literal(base, node.items[1:])
    return UNKNOWN


def _of_both(a: Type, b: Type) -> Type:
    """The type of an if whose branches have the types a and b."""
    ra, rb = _rng(a), _rng(b)
    out = None
    if ra is not None and rb is not None and None not in (_number(a), _number(b)):
        # From the smaller of the lower ends to the larger of the upper ends, in the broader of the
        # two number types (Rule range-rules).
        out = _ranged(Prim(NUMBERS[max(_number(a), _number(b))]), rg.hull(ra, rb))
    else:
        x, y = without_none(a), without_none(b)
        if isinstance(x, ListT) and isinstance(y, ListT) and UNKNOWN not in (x.item, y.item):
            # Two branches of one known length have that length together (Rule known-lengths).
            out = ListT(_of_both(x.item, y.item), x.length if x.length == y.length else None)
    if out is None:
        return union(a, b)
    return union(out, NONE) if has_none(a) or has_none(b) else out


def _has_text(t: Type) -> bool:
    """Whether fmt takes the values of a type, and those of the items of a list (Rule
    string-functions)."""
    for m in t.members if isinstance(t, Union) else (t,):
        m = _strip(m)
        if isinstance(m, ListT):
            if not _has_text(m.item):
                return False
        elif m not in (UNKNOWN, BOOL, STRING, POINT, COMPLEX) and _number(m) is None:
            return False
    return True


def _lerp_type(t: Type) -> Type | None:
    """The type of a lerp of two values of a type, which is a type that lerp takes, or None for any
    other type (Rule number-functions)."""
    core = _strip(without_none(t))
    if isinstance(core, ListT):
        item = _lerp_type(core.item)
        out = None if item is None else ListT(item, core.length)
    elif _number(core) in (0, 1, 2):
        out = REAL
    else:
        out = core if core in (POINT, COLOR, UNKNOWN) else None
    return union(out, NONE) if out is not None and has_none(t) else out


def _term_form(x: Node) -> bool:
    """Whether an item of the body of a formula is the form of a term or its exists-when."""
    return (
        _label(x) == "term" and len(x.items) > 1 or _label(x) == "exists-when" and len(x.items) == 3
    )


def _all_forms(items):
    for x in items:
        if isinstance(x, Form):
            yield x
            if _label(x) in ("let", "foreach"):
                yield from _all_forms(x.items[2 if _label(x) == "let" else 3 :])


def _body_declarations(items):
    """The declarations of a body, and those of each let and foreach in it, which declare into
    the body (Rule scopes)."""
    for x in _all_forms(items):
        if len(x.items) > 1 and isinstance(x.items[1], Def):
            yield x


def _members(t: Type) -> list[Type]:
    """The types of a union, each with the conditions on the union."""
    if isinstance(t, Refined) and has_none(t):
        return [*_members(without_none(t)), NONE]
    if isinstance(t, Union):
        return [m for u in sorted(t.members, key=str) for m in _members(u)]
    return [t]


def _conditions(t: Type) -> Refined:
    """A type as a Refined with the conditions that it has."""
    return t if isinstance(t, Refined) else Refined(_strip(t))


def _meets_all(t: Refined, v) -> bool:
    """Whether a value of the base of t meets the conditions of t."""
    return _Prover.meets(t.base, t, held(v, t.base))


def _interfaces_of(t: Type) -> tuple:
    """The interfaces of a type of objects, by their keys."""
    if not isinstance(t, Obj):
        return ()
    return (*t.also, t.key) if t.kind == "interface" else t.also


def _of_both_objects(a: Type, b: Type) -> Obj | None:
    """The intersection of two types of objects one of which is an interface or has one, or None
    for any other two types (Rule type-forms)."""
    if not isinstance(a, Obj) or not isinstance(b, Obj):
        return None
    if a.kind == "interface":
        a, b = b, a
    whole, other = replace(a, also=()), replace(b, also=())
    if b.kind == "interface":
        also = (*a.also, *b.also, b.key)
    elif subtype(whole, other) or subtype(other, whole):
        whole = whole if subtype(whole, other) else other
        also = (*a.also, *b.also)
    else:
        return None
    if not also:
        return None
    return replace(whole, also=tuple(k for k in dict.fromkeys(also) if k != whole.key))


# The types of objects that do not decide which attributes an object has.
OPEN_KINDS = frozenset(
    """shape record interface page-object component view control listener writer jumper
    mover""".split()
)


def _may_have(m: Type, key) -> bool:
    """Whether some value of m has the attributes that an interface lists."""
    if HOLDS[0](m, key):
        return True
    if not isinstance(m, Obj):
        return False
    # The duration of a movement is a part of its value and not of its type.
    timed = m.kind in MOVEMENT_KINDS and LISTED[0].get(key, {}).keys() == {"duration"}
    return timed or m.key is None and m.kind in OPEN_KINDS or m.kind == "interface"


def _verdict(m: Type, w: Type, v=None) -> str:
    """Whether the values of m, or the value v of m when it is known, are all in w ("in"), all not
    in w ("out"), or neither as far as the prover tells ("part"). Neither is a union."""
    a, b = _strip(m), _strip(w)
    narrower = not subtype(a, b)
    if narrower and _interfaces_of(b):
        whole = replace(b, also=()) if b.kind != "interface" else a
        meets = subtype(a, whole) or subtype(whole, a)
        return "part" if meets and all(_may_have(a, k) for k in _interfaces_of(b)) else "out"
    if narrower and not subtype(b, a):
        return "out"
    if isinstance(m, ListT) and isinstance(w, ListT):
        if v is not None and not narrower:
            return "in" if _Prover.meets(m, w, held(v, b)) else "out"
        if w.length is not None and m.length not in (None, w.length):
            return "out"
        inside, outside = _split(m.item, w.item) if m.item != UNKNOWN else (m.item, None)
        if inside is None and m.length:
            return "out"
        known_length = w.length is None or m.length is not None
        return "in" if not narrower and outside is None and known_length else "part"
    if not isinstance(w, Refined):
        return "part" if narrower else "in"
    choices = [v] if v is not None else m.one_of if isinstance(m, Refined) else None
    if choices is None and a == BOOL:
        choices = (False, True)
    if choices is not None:
        met = [_meets_all(w, c) for c in choices]
        if not any(met):
            return "out"
        return "in" if all(met) and not narrower else "part"
    if not narrower and _Prover.meets(m, w):
        return "in"
    r = _rng(m)
    if r is None or _number(b) not in (0, 1, 2):
        return "part"
    if w.one_of is not None:
        return "part" if any(rg.holds(r, c) for c in w.one_of) else "out"
    lo, hi = Fraction(r[0]), Fraction(r[1])
    if w.lo is not None and (hi < w.lo or hi == w.lo and w.lo_open):
        return "out"
    if w.hi is not None and (lo > w.hi or lo == w.hi and w.hi_open):
        return "out"
    return "part"


def _both(m: Type, w: Type) -> Type:
    """The type of a value that is in m and in w, which overlap in part."""
    a, b = _strip(m), _strip(w)
    if isinstance(m, ListT) and isinstance(w, ListT):
        inside = _split(m.item, w.item)[0] if m.item != UNKNOWN else None
        item = inside if inside is not None else w.item
        return ListT(item, w.length if w.length is not None else m.length)
    base = a if subtype(a, b) else b
    if not isinstance(m, Refined) and not isinstance(w, Refined):
        return m if subtype(a, b) else _of_both_objects(a, b) or w
    p, q = _conditions(m), _conditions(w)
    ends = [(x.lo, x.lo_open) for x in (p, q) if x.lo is not None]
    lo, lo_open = max(ends, key=lambda e: (Fraction(e[0]), e[1]), default=(None, False))
    ends = [(x.hi, x.hi_open) for x in (p, q) if x.hi is not None]
    hi, hi_open = min(ends, key=lambda e: (Fraction(e[0]), not e[1]), default=(None, False))
    one_of = p.one_of if p.one_of is not None else q.one_of
    if one_of is not None:
        one_of = tuple(c for c in one_of if _meets_all(p, c) and _meets_all(q, c))
    length = p.length if p.length is not None else q.length
    return Refined(base, lo, hi, lo_open, hi_open, one_of, length)


def _without(m: Type, w: Type) -> Type:
    """The type of a value that is in m and not in w, which overlap in part, as far as one type
    with conditions can hold it."""
    if not isinstance(w, Refined) or not subtype(_strip(m), _strip(w)):
        return m
    p = _conditions(m)
    if p.one_of is not None:
        kept = tuple(c for c in p.one_of if not _meets_all(w, c))
        return Refined(p.base, p.lo, p.hi, p.lo_open, p.hi_open, kept, p.length)
    r = _rng(m)
    if w.one_of is not None or w.length is not None or _number(m) not in (0, 1, 2):
        return m
    below = w.lo is not None and (
        r is None or Fraction(r[0]) < w.lo or Fraction(r[0]) == w.lo and w.lo_open
    )
    above = w.hi is not None and (
        r is None or Fraction(r[1]) > w.hi or Fraction(r[1]) == w.hi and w.hi_open
    )
    if below == above:
        # The values not in w lie on both sides of it, which no one range holds.
        return m
    rest = (
        Refined(p.base, None, w.lo, False, not w.lo_open)
        if below
        else Refined(p.base, w.hi, None, not w.hi_open, False)
    )
    return _both(m, rest)


def _split(t: Type, wanted: Type, v=None) -> tuple[Type | None, Type | None]:
    """The parts of t inside the type wanted and outside it, each None when empty, with v the value
    when it is known. A member of t that holds wanted, such as shape for circle, is wanted inside
    and itself outside."""
    members = _members(t)
    if v is not None:
        members = [m for m in members if m != NONE]
    if len(members) != 1:
        v = None
    inside, outside = [], []
    for m in members:
        verdicts = [(w, _verdict(m, w, v)) for w in _members(wanted)]
        if any(x == "in" for _, x in verdicts):
            inside.append(m)
            continue
        parts = [w for w, x in verdicts if x == "part"]
        inside.extend(_both(m, w) for w in parts)
        outside.append(_without(m, parts[0]) if len(parts) == 1 else m)
    return (union(*inside) if inside else None), (union(*outside) if outside else None)


def _is_function_value(v) -> bool:
    """Whether a value that is not none is a function: every value of another kind is a number, a
    text, a list, a dict of the attributes of a record, or a tuple of a point or a movement."""
    if isinstance(v, tuple):
        return isinstance(v[0], str) and v[0] != "movement"
    return not isinstance(v, (bool, int, float, Fraction, complex, str, list, dict))


def _kind_of_value(v) -> Type:
    """The type of a primitive, without conditions."""
    if isinstance(v, bool):
        return BOOL
    if isinstance(v, str):
        return COLOR if holds_color(v) else STRING
    if isinstance(v, list):
        return ListT(REAL)
    return COMPLEX if isinstance(v, complex) else POINT if isinstance(v, tuple) else REAL


def _value_in(v, w: Type) -> bool | None:
    """Whether a known value is in a type that is not a union, None when the value does not tell."""
    b = _strip(w)
    number = isinstance(v, (int, float, Fraction)) and not isinstance(v, bool)
    if b == NONE or v is None:
        return b == NONE and v is None
    plain = isinstance(v, (bool, complex, str, list)) or number
    if _interfaces_of(b) and (plain or isinstance(v, tuple) and v[:1] != ("movement",)):
        if b.kind != "interface":
            return False
        return all(HOLDS[0](_kind_of_value(v), k) for k in _interfaces_of(b))
    if b == BOOL or isinstance(v, bool):
        base = b == BOOL and isinstance(v, bool)
    elif isinstance(b, ListT) or isinstance(v, list):
        if not isinstance(b, ListT) or not isinstance(v, list):
            return False
        whole = w if isinstance(w, ListT) else b
        if whole.length is not None and len(v) != whole.length:
            return False
        items = [_value_decides(x, whole.item) for x in v]
        base = False if False in items else None if None in items else True
    elif _number(b) is not None and number:
        base = v == int(v) if _number(b) == 0 else True
    elif b in (STRING, COLOR) and isinstance(v, str):
        base = (b == COLOR) == holds_color(v)
    elif isinstance(b, FuncT):
        return b.params is None or None if _is_function_value(v) else False
    elif isinstance(v, tuple) and v[:1] == ("movement",):
        # The value of a movement holds its duration alone, so the runtime tells its type.
        listed = [LISTED[0].get(k, {}) for k in _interfaces_of(w)]
        told = v[1] is not None and listed and w.kind in ("movement", "interface")
        if not told or any(x.keys() != {"duration"} for x in listed):
            return None
        return all(_value_in(v[1], x["duration"]) for x in listed)
    elif b == POINT and isinstance(v, tuple):
        base = True
    elif number or isinstance(v, (str, tuple)):
        base = False
    else:
        return None
    if base and isinstance(w, Refined):
        return _meets_all(w, v)
    return base


def _value_decides(v, wanted: Type) -> bool | None:
    found = [_value_in(v, w) for w in _members(wanted)]
    return True if True in found else None if None in found else False


def _value_is(v, wanted: Type) -> bool | None:
    """(is X T) for a known value v, None when it is worked out while drawing (Rule membership)."""
    return _value_decides(v, wanted)


def _range_in_words(t: Type) -> str:
    """The range of a type for an error, or nothing when it has no lower or no upper end."""
    r = _rng(t)
    known = r is not None and -num.REAL_LIMIT < r[0] and r[1] < num.REAL_LIMIT
    return f" (its range is {_shown(r[0])} to {_shown(r[1])})" if known else ""


def _limits(t: Refined) -> str:
    """The comparisons of a number type, as they are written in a source."""
    out = []
    if t.lo is not None:
        out.append(f"({'>' if t.lo_open else '>='} {_shown(t.lo)})")
    if t.hi is not None:
        out.append(f"({'<' if t.hi_open else '<='} {_shown(t.hi)})")
    return " ".join(out)


def _limits_in_words(t: Type) -> str | None:
    """What a type whose only conditions are comparisons needs of a number, or None for any other
    type."""
    if not isinstance(t, Refined) or t.one_of is not None or t.length is not None:
        return None
    if None not in (t.lo, t.hi) and not t.lo_open and not t.hi_open:
        return f"in {_shown(t.lo)} to {_shown(t.hi)}"
    parts = []
    if t.lo is not None:
        parts.append(f"{'above' if t.lo_open else 'at least'} {_shown(t.lo)}")
    if t.hi is not None:
        parts.append(f"{'below' if t.hi_open else 'at most'} {_shown(t.hi)}")
    return "to be " + " and ".join(parts) if parts else None


def _broken_message(v, name: Node, broken: tuple[str, bool]) -> str:
    """The error for a written value known when compiling that breaks a condition of its target
    (Rule written-values)."""
    target = _target_text(name)
    condition, items = broken
    whose = f"the items of {target}" if items else target
    return (
        f"the value {_shown(v)} is written to {target}, and breaks the condition {condition}"
        f" of {whose}"
    )


def _target_text(node: Node) -> str:
    """The name of a target, as it is written in a source."""
    if isinstance(node, Ref):
        return node.text
    if _label(node) == "." and len(node.items) == 3:
        k = node.items[2]
        if isinstance(k, StrLit):
            return f"{_target_text(node.items[1])}.{k.value}"
        if isinstance(k, IntLit):
            return f"{_target_text(node.items[1])}[{k.value}]"
    return "its target"


def _walk_nodes(node: Node):
    yield node
    if isinstance(node, Form):
        for x in node.items:
            yield from _walk_nodes(x)


def _has_default(t: Type) -> bool:
    """Whether a type has a default value (Rule type-values): an object type has none, and nor
    does a number type that 0 is not of and that holds no (>= c) and no (<= c), nor a string whose
    length is not that of the empty string."""
    if has_none(t):
        return True
    core = without_none(t)
    if core == Obj("font"):
        return True
    if isinstance(core, (Obj, FuncT, Union)):
        return False
    if isinstance(core, ListT):
        return not core.length or _has_default(core.item)
    if isinstance(core, Refined) and core.one_of == ():
        return False
    if isinstance(core, Refined) and core.length is not None:
        choices = core.one_of if core.one_of is not None else ("",)
        return any(len(c) == core.length for c in choices)
    if isinstance(core, Refined) and core.one_of is None:
        return default_number(core) is not None
    return True


def _common(choices: tuple, others: tuple) -> tuple:
    """The choices that are among the others too."""
    from mathterpiece.middle.evaluate import _equal

    return tuple(v for v in choices if any(_equal(v, w) for w in others))


def _every_shape_type(label: str) -> Type:
    """The type of an attribute that every shape has."""
    if label in ("x", "y"):
        return REAL
    if label in ("pos", "shift"):
        return POINT
    if label in ("name", "doc"):
        return STRING
    spec = _merged("shape")["named"].get(label, {})
    return signature_type(spec["value"]) if "value" in spec else UNKNOWN


def _is_plain_number(v) -> bool:
    return isinstance(v, (int, Fraction, float)) and not isinstance(v, bool)


def _is_seed_type(p: Node, seed_types: set) -> bool:
    """Whether a parameter is of type rand-seed, or of a type declared as rand-seed, whose argument
    is a seed (Rule seed-parameters)."""
    if not isinstance(p, Form):
        return False
    t = p.items[0]
    return (
        isinstance(t, Name)
        and t.parts == ("rand-seed",)
        or isinstance(t, Ref)
        and t.decl in seed_types
    )


def _param_key(p: Node) -> int:
    return p.decl if isinstance(p, Def) else p.items[1].decl


def _owner(node: Form):
    """What stands for a declared object among the owners of attributes: the key of its name, or
    its node when it has no name. None for a form that declares nothing."""
    name = node.items[1] if len(node.items) > 1 else None
    if isinstance(name, Def) or _label(node) == "term" and isinstance(name, Ref):
        return name.decl
    return ("no name", id(node)) if isinstance(name, NoneLit) else None


def _empty_list(node: Node) -> Node | None:
    """The list with no items, or only none items, that an expression may evaluate to."""
    label = _label(node)
    if label == "list-of":
        items = node.items[1:]
        if all(isinstance(x, NoneLit) for x in items):
            return node
        # An empty list among its items, whose type _lacks_items finds missing.
    elif label == "if" and len(node.items) == 4:
        items = node.items[2:]
    elif label in ("let", "or?"):
        items = node.items[2 if label == "let" else 1 :]
    else:
        return None
    return next((e for x in items if (e := _empty_list(x)) is not None), None)


def _lacks_items(t: Type) -> bool:
    """Whether a type holds a list whose items have no type."""
    t = without_none(t)
    if isinstance(t, Union):
        return any(_lacks_items(m) for m in t.members)
    return isinstance(t, ListT) and (t.item in (UNKNOWN, NONE) or _lacks_items(t.item))


def _reads_container(node: Node, decls, bound: frozenset = frozenset()) -> bool:
    """Whether an expression reads a variable, an attribute or a shape (Rule variables). bound
    holds the names that a let or an fn inside the expression binds: such a name reads what its
    value reads, which is a part of the expression too."""
    if isinstance(node, Ref):
        d = decls.get(node.decl)
        return node.decl not in bound and (
            d is None
            or d.kind
            not in (
                "builtin",
                "func",
                "colormap",
                "type",
                "motif",
                "variant",
                "animation",
                "interface",
                "file",
            )
        )
    if isinstance(node, Form) and node.items:
        if _label(node) in ("let", "fn") and len(node.items) > 2:
            bound |= {x.decl for x in _walk_nodes(node.items[1]) if isinstance(x, Def)}
        return any(_reads_container(x, decls, bound) for x in node.items)
    return False


def _parameters_of_fns(node: Node) -> set[int]:
    """The keys of the parameters of each fn inside an expression, which the expression does not
    read from outside."""
    return {
        d.decl
        for x in _walk_nodes(node)
        if _label(x) == "fn" and len(x.items) > 2
        for d in _walk_nodes(x.items[1])
        if isinstance(d, Def)
    }


def _literal_value(node: Node):
    if isinstance(node, (IntLit, RealLit)):
        return node.value
    if isinstance(node, RatioLit):
        return node.value
    if isinstance(node, (StrLit, BoolLit, ColorLit)):
        return node.value
    if _label(node) == "-" and len(node.items) == 2:
        v = _literal_value(node.items[1])
        return -v if v is not None else None
    return None


def _refine_literal(base: Type, conditions) -> Type:
    """A type with the conditions written in a signature: comparisons with numbers, and one-of
    with literal values."""
    lo = hi = None
    lo_open = hi_open = False
    one_of = None
    for c in conditions:
        head = _label(c)
        if head in (">=", ">", "<=", "<") and len(c.items) == 2:
            v = _literal_value(c.items[1])
            if v is None:
                continue
            if head in (">=", ">"):
                lo, lo_open = Fraction(v), head == ">"
            else:
                hi, hi_open = Fraction(v), head == "<"
        elif head == "one-of":
            one_of = tuple(_literal_value(x) for x in c.items[1:])
    if lo is None and hi is None and one_of is None:
        return base
    return Refined(base, lo, hi, lo_open, hi_open, one_of)


class _Prover:
    def __init__(self, decls: dict[int, Decl]):
        self.decls = decls
        self.types: dict[int, Type] = {}
        # The types that the declared types (type, motif, variant, animation) stand for.
        self.named_types: dict[int, Type] = {}
        # The types that the copies of a (type (name S) …) in a foreach declare, each by the key of
        # the form and the text of S, when the type reads the name of the foreach.
        self.copy_types: dict[tuple, Type] = {}
        # The attributes of each record, by the key of its name.
        self.fields: dict[int, dict[str, Type]] = {}
        # The parameters, body and declared result type of each function, by the key of its name,
        # for the range of a call (Rule range-rules), and the functions whose body is being
        # worked out again, so that a function that calls itself takes its result type.
        self.bodies: dict[int, tuple] = {}
        self.calling: set[int] = set()
        # The types of the calls worked out again within the outermost of them, by what they depend
        # on.
        self.ranges_given: dict | None = None
        # The parameters of functions that have a default (Rule parameters).
        self.with_default: set[int] = set()
        # The parameters whose default is written const@D (Rule const-value).
        self.const_params: set[int] = set()
        # The values known in the prove step: of const variables and of let names bound to them.
        self.values: dict[int, object] = {}
        self.clips: set[int] = set()
        # The shape of each clip, which may not be declared H|none (Rule clips), and that of each
        # variant, by their ids.
        self.always_there: dict[int, Node] = {}
        self.animation_params: set = set()
        # The functions declared with func that evaluate to a movement, by the keys of their names.
        self.movement_functions: dict[int, Form] = {}
        self.seed_params: set = set()
        # The types declared with (type …) as rand-seed, or as another such type.
        self.seed_types: set = set()
        self.node_types: dict[int, tuple] = {}
        self.modular_nodes: dict[int, tuple] = {}
        # The declaration of each collection by the key of its name, the ids of those whose body
        # is proved, and the members of those.
        self.collections: dict[int, Form] = {}
        self.proved_collections: set[int] = set()
        self.members_seen: dict[int, tuple] = {}
        self.counting: set[int] = set()
        self.hints_seen: dict = {}
        # The types that the parameters of each fn are written with, by the id of its node, and
        # those of the parameters that were read last.
        self.written_params: dict[int, list] = {}
        self.written: list = []
        self.interfaces: dict = {
            "positioned": {"x": REAL, "y": REAL},
            "zero-duration": {"duration": Refined(REAL, None, None, one_of=(0,))},
        }
        HOLDS[0] = self.holds
        LISTED[0] = self.interfaces
        BASE[0] = self.variant_base
        NAMES[0] = self.declared_name
        # Whether the body being proved holds expressions, as those of a canvas and of an
        # animation, and not declarations (Rule contexts).
        self.holds_values = False
        # The shapes with no name that are items of a body, which are no expressions.
        self.unnamed: set[int] = set()
        # The template that the name from an (as N) stands for a shape of, by the key of the name.
        self.selves: dict[int, Form] = {}
        # Each shape with no name whose motif or variant reads the name of its shape, with the key
        # of that template, and the templates for which that name may be none.
        self.shapes_with_no_name: list[tuple[int, Form]] = []
        self.shape_of_variant: Node | None = None
        self.nameless: frozenset = frozenset()
        # The key under which each (rec …) keeps the types of its attributes.
        self.rec_keys: dict[int, tuple] = {}
        self.evaluator = None
        self.in_page = 0
        # The duration that the movement group around an expression gives to a move with none.
        self.group_duration = 0
        # The same for the lag, and None outside every movement group, where a lag has no effect.
        self.group_lag = None
        # The view whose body is being proved.
        self.view: Form | None = None
        # Each attribute that a declaration sets, by the key of the object and the label.
        self.attributes_set: dict[tuple, Node] = {}
        # The values of the foreach names in the copy that builds a name, by the key and
        # the name of the declaration.
        self.copy_values_of: dict[tuple, dict] = {}
        # The keys of the names that a foreach with no copies declares.
        self.no_copies: set[int] = set()
        # The branches of an if that never run, by their ids, each kept so that its id stays its
        # own. The body of a function is proved again for the arguments of a call, for which more
        # of its branches never run, so the branches that run in some proof are kept too.
        self.never_run: dict[int, Node] = {}
        self.some_run: dict[int, Node] = {}
        # The keys of the names that an (as N) of a listener binds.
        self.pointers: set[int] = set()
        # The keys of the canvases that draw their fitted box (Rule canvas-fit).
        self.fitted: set[int] = set()
        # The attributes whose range is being worked out from their expressions.
        self.ranging: set[tuple] = set()
        # The declared type of each such attribute, by the read, which is that of its stand-in too.
        self.declared_reads: dict[int, tuple] = {}
        # The members of each collection, and the shapes of the body of each motif, as pairs of a
        # name, or None, and a key.
        self.parts_of: dict = {}
        # The kind of each object.
        self.kind_of: dict = {}
        # The motif or the variant that each object is declared with.
        self.template_of: dict = {}
        # The attributes whose values are being worked out, so that a cycle ends.
        self.working_out: set = set()
        # The key of each variable that a formula declares, by its name.
        self.formula_vars: dict[int, dict] = {}
        # The names of the terms of each formula, for those whose string the prove step knows.
        self.formula_marks: dict[int, set] = {}
        # The terms of each formula that may not exist (Rule term-exists).
        self.absent_terms: dict[int, set] = {}
        self.scenes = 0
        self.absent = 0
        self.nullable_shapes: set[int] = set()
        # The condition C of each (exists-when S C), by the key of S.
        self.exists_conditions: dict[int, Node] = {}
        self.decided: set[int] = set()
        self.template_attrs: dict[int, dict] = {}
        self.templates: dict[int, Form] = {}
        # The variants whose shape, or the shape of the variant below, is declared H|none.
        self.nullable_variants: set[int] = set()
        # The reads (. X name) that a test of an if around the node being checked found not none.
        self.names_there: list[Node] = []
        self.in_fn = False
        self.fn_hint = None
        # The names declared so far, for (name S) (Rule names-from-values). Each scope maps the
        # text of a name to its entries (key, params, place): the key whose type is the type of
        # the declaration, the values of the parameters for which it is declared, and its place
        # among the copies of the foreach being proved, or None for a name declared before them.
        self.name_scopes: list[dict[str, list]] = [{}]
        # The place of the form whose body each scope belongs to, None for the scope of a file.
        self.scope_places: list[Pos | None] = [None]
        # The names of each imported file, by the name of the file.
        self.file_names: dict[str, dict[str, list]] = {}
        # The names N that an (import F N) gives to names built from values, by F.N.
        self.imported_names: dict[str, str] = {}
        # The names among those of the top level that the scene declares, and whether the body of
        # a motif or a variant is being proved.
        self.scene_names: set[str] = set()
        self.in_motif = False
        self.motif_params: set[int] = set()
        # While the body of a foreach is proved: the path to each node inside it, and the names
        # that its copies declare.
        self.plan: dict | None = None
        self.let_values: dict[int, Node] = {}
        self.foreach_of: dict[int, Form] = {}
        # The test of each if around the node being checked, and whether it holds there.
        self.tests_around: list[tuple[Node, bool]] = []
        self.built_keys: dict[int, tuple] = {}
        # The declarations around the node being proved whose names strings build: the string, the
        # key, and how many scopes are around the declaration.
        self.declaring: list[tuple[Node, int, int]] = []
        self.left_ids: set[int] = set()
        # The values of the names of the foreach forms around in the copy whose types are read.
        self.copy_env: dict | None = None
        # Which end of the range of a const parameter a condition takes (end_of_const).
        self.const_end: str | None = None
        # The type that each name of left_ids in the place of a type stands for, by its id.
        self.left_types: dict[int, Type] = {}
        # The expression of each const variable that names an object, by the key of its name.
        self.const_objects: dict[int, Node] = {}
        self.hidden: frozenset = frozenset()
        self.built: frozenset = frozenset()
        # Whether the form being proved is one of the top level or of a let there, and the form
        # that each item of such a let is proved as, by the id of the item.
        self.at_top = True
        self.proved_as: dict[int, tuple] = {}
        self.through_scene: set[int] = set()
        # The names of the top level when the scene starts, while its body is proved.
        self.before_scene: set | None = None
        # The values known when compiling of the copies of declarations whose names are built
        # from values, by the key of the declaration and the name of the copy.
        self.text_values: dict[tuple, object] = {}
        self.text_keys: dict[tuple, int] = {}
        # The strings of declarations whose names the prover cannot list, a list for each scope
        # and for the foreach being proved: the string, the key and the path in the foreach.
        self.same_strings: list[list] = [[]]
        # The keys of the declarations that each name known only in the prove step refers to.
        self.keys_read: dict[int, tuple] = {}
        # The same with the name of each copy, and the values of the foreach names of each copy.
        self.copies_read: dict[int, tuple] = {}
        self.copy_values_of: dict[tuple, dict] = {}
        # For each copy that may be none, by the key of its declaration and its name: each foreach
        # that may have too few items for it, as (the foreach, the index of the copy in it, the
        # indices in the foreach forms around it that its list reads).
        self.absent_copies: dict[tuple, list] = {}
        # Each (name S) whose S is known only while drawing, by its id. By its position: the names
        # that S may spell, each with the values of the foreach names for which it does. By its
        # position and the name: the key of the declaration.
        self.finished = False
        self.drawn_names: dict[int, Node] = {}
        self.name_choices: dict[Pos, list] = {}
        self.name_keys: dict[tuple, int] = {}
        self.name_params: set[int] = set()
        # The parameters of animations that choose what a movement writes to.
        self.key_params: set[int] = set()
        # The keys of members whose names are built from values, as values of a foreach name.
        self.member_keys: set[int] = set()
        # The type of each name that the expand step writes for a (name S), with the name.
        self.name_types: dict[int, tuple] = {}
        self.built_count = 0
        # The kind of the collection that each member whose name is built from values is in, by
        # the node of the name.
        self.collection_of: dict[int, tuple] = {}
        # The value of each variable that is not free, and the keys of the fields of each record.
        self.variable_values: dict[int, Node] = {}
        self.const_variables: set[int] = set()
        # The argument of each parameter of an fn that is called where it is written, and so only
        # there.
        self.arguments_of_fns: dict[int, Node] = {}
        # The declared type of each name that the test of an if around the node being checked
        # narrows. A write checks its value against the declared conditions of its target.
        self.before_narrowing: dict[int, Type] = {}
        self.field_keys: dict[int, dict] = {}
        self.calling_back: set[int] = set()
        # The functions whose calls may nest as deep as the call depth limit.
        self.deep: set[int] = set()
        self.in_recursive = False
        # The greatest depth of each call of a function that evaluates to a movement, by the
        # position of the call.
        self.depth_at: dict[Pos, int] = {}
        # The search for the greatest depth of a call that this copy of the prover works for.
        self.depths: Depths | None = None

    def fail(self, msg: str, node: Node, rules: tuple[str, ...] = ()) -> None:
        raise CompileError(msg, getattr(node, "pos", Pos(0, 0)), rules)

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
            if text in self.interfaces:
                return Obj("interface", text)
            if text == "instant":
                # The movements whose duration is 0 (Rule interfaces).
                return Obj("movement", None, ("zero-duration",))
            if id(node) in self.left_ids:
                # The expand step asks for the type again, after the scopes are closed.
                if id(node) in self.left_types:
                    return self.left_types[id(node)]
                keys = self.keys_named(text)
                if not keys:
                    self.fail(
                        f"no declaration of {text!r} comes before this use",
                        node,
                        rules=("declare-before-use",),
                    )
                if self.decls[keys[0]].kind not in TYPE_KINDS:
                    self.fail(f"{text!r} is not a type", node, rules=("type-notation",))
                # The name of a type of a file is written F.N, and its declaration N.
                t = self.named_type(keys[0], text.rpartition(".")[2])
                if isinstance(t, Obj) and t.key == keys[0]:
                    t = replace(t, name=self.imported_names.get(text, text))
                self.left_types[id(node)] = t
                return t
            return UNKNOWN
        if isinstance(node, Ref) and node.decl < 0 and node.decl in self.templates:
            return self.template_type(node)
        if isinstance(node, Ref):
            return self.named_types.get(node.decl, UNKNOWN)
        head = _label(node)
        if head == "type-union":
            return union(*(self.type_(x) for x in node.items[1:]))
        if head == "var-type":
            return self.type_(node.items[1])
        if head == "type-intersect":
            out = self.type_(node.items[1])
            for x in node.items[2:]:
                out = self.intersection(out, self.type_(x), node)
            return out
        if head == "type-apply":
            what = node.items[1].parts[0] if isinstance(node.items[1], Name) else None
            args = [self.type_(x) for x in node.items[2:]]
            if what == "list" and len(args) == 1:
                return ListT(args[0])
            if what == "func" and args:
                return FuncT(tuple(args[:-1]), args[-1])
            self.fail("a type in brackets is list[T] or func[P… R]", node, rules=("type-forms",))
        if head == "modular":
            # (modular T lo hi), with T int or real and lo below hi (Rule modular-types).
            if len(node.items) != 4:
                self.fail("a modular type is (modular T lo hi)", node, rules=("modular-types",))
            base = self.type_(node.items[1])
            if base not in (INT, REAL):
                self.fail(
                    "a modular type is of int or of real", node.items[1], rules=("modular-types",)
                )
            ends = node.items[2:4]
            found = [[self.known(x) for x in ends]]
            loops = self.loops_read(ends) if NOT_KNOWN in found[0] else []
            if self.copy_env is not None:
                envs = [self.copy_env]
            else:
                envs = list(self.loop_copies(loops, {})) if loops else []
            if NOT_KNOWN in found[0] and envs:
                found = [[self.evaluate_in(x, self.with_lets(x, e)) for x in ends] for e in envs]
            return union(*(self.modular(base, each, node) for each in found))
        if isinstance(node, Form) and node.items:
            for c in node.items[1:]:
                if _label(c) == "const":
                    # (const) is not a condition, so a type holds none (Rule constraints).
                    self.fail(
                        "(const) is not a condition, so a type cannot hold it",
                        c,
                        rules=("constraints",),
                    )
            conditions = self.body_copies(node.items[1:])
            for c in conditions:
                head = _label(c)
                takes_one = head in (">=", ">", "<=", "<", "length")
                condition = takes_one and len(c.items) == 2 or head == "one-of"
                if not condition:
                    # Checked before the conditions are read, since another form there may not
                    # take the number of items that a condition takes.
                    self.fail(
                        "a condition is (>= c), (> c), (<= c), (< c), (length n) or (one-of v …)",
                        c,
                        rules=("constraints",),
                    )
            return self.refined(self.type_(node.items[0]), conditions)
        return UNKNOWN

    def intersection(self, a: Type, b: Type, node: Node) -> Type:
        """The values that two types share (Rule type-forms)."""
        if UNKNOWN in (a, b):
            return UNKNOWN
        if subtype(a, b):
            return a
        if subtype(b, a):
            return b
        if isinstance(a, Union) or isinstance(b, Union):
            pairs = [(m, n) for m in _members(a) for n in _members(b)]
            shared = [t for m, n in pairs if (t := self.shared(m, n)) is not None]
            if shared:
                return union(*shared)
        elif (t := self.shared(a, b)) is not None:
            return t
        self.fail(f"no value is of both types {a} and {b}", node, rules=("type-forms",))

    def shared(self, a: Type, b: Type) -> Type | None:
        """The values that two types share, neither of them a union, or None for none."""
        if subtype(a, b):
            return a
        if subtype(b, a):
            return b
        if (both := _of_both_objects(a, b)) is not None:
            return both
        ranks = _number(a), _number(b)
        if None in ranks or max(ranks) > 2:
            return None
        lower = INT if 0 in ranks else RATIO if 1 in ranks else REAL
        x, y = _conditions(a), _conditions(b)
        lo = max(((t.lo, t.lo_open) for t in (x, y) if t.lo is not None), default=(None, False))
        hi = min(((t.hi, not t.hi_open) for t in (x, y) if t.hi is not None), default=(None, True))
        empty = lo[0] is not None and hi[0] is not None and lo[0] > hi[0]
        return None if empty else Refined(lower, lo[0], hi[0], lo[1], not hi[1])

    def holds(self, t: Type, key) -> bool:
        """Whether each value of a type has the attributes that an interface lists, each of a
        subtype of its listed type (Rule interfaces)."""
        for label, listed in self.interfaces.get(key, {}).items():
            have = self.held_attribute(t, label)
            if have is None:
                return False
            if not subtype(_strip(have), _strip(listed)) or not self.meets(have, listed):
                return False
        return True

    def held_attribute(self, t: Type, label: str) -> Type | None:
        """The type of an attribute that each value of a type has, or None."""
        core = _strip(without_none(t))
        if isinstance(core, Union):
            found = [self.held_attribute(m, label) for m in core.members]
            return None if None in found else union(*found)
        if label == "length" and (isinstance(core, ListT) or core == STRING):
            return _ranged(INT, (0, num.LIMIT))
        if core in PRIMITIVE_PARTS:
            if label not in PRIMITIVE_PARTS[core]:
                return None
            if label == "arg":
                return union(ANGLE, NONE)
            return UNIT if core == COLOR else NONNEG if label == "mod" else REAL
        if not isinstance(core, Obj):
            return None
        for key in (*core.also, core.key if core.kind == "interface" else None):
            if label in self.interfaces.get(key, {}):
                return self.interfaces[key][label]
        if core.kind == "record":
            return self.fields.get(core.key, {}).get(label)
        if core.kind in MOVEMENT_KINDS:
            return union(NONNEG, NONE) if label == "duration" else None
        if core.kind == "font":
            named = _merged("font")["named"]
            return signature_type(named[label]["value"]) if label in named else None
        if core.kind in GROUP_KINDS:
            # The position of a group is a spread over its members, and no attribute of its own.
            own = SHAPE_ATTRIBUTES[core.kind]
            return POINT if label == "shift" else own.get(label) if label not in SPREAD else None
        return POINT if label == "shift" else self.attribute_of(core, label)

    def modular(self, base: Type, ends: list, node: Form) -> Modular:
        """The modular type with these values of its ends (Rule modular-types)."""
        if not all(_is_plain_number(v) for v in ends):
            self.fail(
                "the ends of a modular type are numbers known when compiling",
                node,
                rules=("modular-types",),
            )
        lo, hi = (Fraction(v) for v in ends)
        if base == INT and not lo.denominator == hi.denominator == 1:
            self.fail(
                "the ends of a modular type of ints are ints",
                node.items[2],
                rules=("modular-types",),
            )
        if not lo < hi:
            self.fail(
                "the lo of a modular type is below its hi",
                node.items[2],
                rules=("modular-types",),
            )
        return Modular(base, lo, hi)

    def refined(self, t: Type, conditions) -> Type:
        # ((T C) D) is (T C D), so the conditions that T has already hold too (Rule
        # what-a-type-is).
        of = without_none(t)
        core = _strip(of)
        have = of if isinstance(of, Refined) else Refined(of)
        of = have.base
        lo, hi, lo_open, hi_open = have.lo, have.hi, have.lo_open, have.hi_open
        one_of, length = have.one_of, have.length
        empty = False
        for c in conditions:
            head = _label(c)
            if (
                head in (">=", ">", "<=", "<")
                and _number(core) not in (0, 1, 2)
                and core != UNKNOWN
            ):
                # A comparison is a condition on int, ratio and real only (Rule constraints).
                self.fail(f"({head} …) is not a condition on {core}", c, rules=("constraints",))
            if head == "length" and not (isinstance(core, ListT) or core in (STRING, UNKNOWN)):
                self.fail(f"(length …) is not a condition on {core}", c, rules=("constraints",))
            value = (
                self.known_number(c.items[1]) if isinstance(c, Form) and len(c.items) == 2 else None
            )
            if value is None and self.const_end is not None and head in (">=", ">", "<=", "<"):
                value = self.end_of_const(head, c.items[1])
            if head in (">=", ">", "<=", "<") and value is None and isinstance(c, Form):
                # Rule constraints: the number of a comparison is known when compiling.
                self.fail(
                    f"the number of ({head} …) is known when compiling", c, rules=("constraints",)
                )
            if head == "length" and isinstance(c, Form) and len(c.items) == 2:
                n = self.known_condition(c.items[1])
                if not isinstance(n, int) or isinstance(n, bool) or n < 0:
                    self.fail(
                        "the length of (length …) is an int of at least 0, known when compiling",
                        c,
                        rules=("constraints",),
                    )
            if head in (">=", ">") and value is not None:
                if lo is None or value > lo:
                    lo, lo_open = value, head == ">"
                elif value == lo:
                    lo_open = lo_open or head == ">"
            elif head in ("<=", "<") and value is not None:
                if hi is None or value < hi:
                    hi, hi_open = value, head == "<"
                elif value == hi:
                    hi_open = hi_open or head == "<"
            elif head == "length" and len(c.items) == 2 and isinstance(core, ListT):
                n = self.known_condition(c.items[1])
                if isinstance(n, int) and not isinstance(n, bool):
                    # A container whose declared type holds (length n) has the known length n
                    # (Rule known-lengths).
                    empty = empty or of.length not in (None, n)
                    of = ListT(of.item, n)
            elif head == "length" and len(c.items) == 2 and core == STRING:
                n = self.known_condition(c.items[1])
                if isinstance(n, int) and not isinstance(n, bool):
                    empty = empty or length not in (None, n)
                    length = n
            elif head == "one-of":
                choices = tuple(self.known_condition(x) for x in c.items[1:])
                if any(v is NOT_KNOWN for v in choices):
                    self.fail(
                        "the choices of one-of are known when compiling", c, rules=("constraints",)
                    )
                for x in c.items[1:]:
                    if core != UNKNOWN and not subtype(_strip(self.expr(x)), core):
                        self.fail(
                            f"a choice of one-of is a value of {core}", x, rules=("constraints",)
                        )
                one_of = choices if one_of is None else _common(one_of, choices)
        if one_of is not None:
            # The values of a choice type are the choices that meet its other conditions (Rule
            # choice-types).
            rest = Refined(of, lo, hi, lo_open, hi_open, None, length)
            rest = of if rest == Refined(of) else rest
            one_of = tuple(v for v in one_of if self.meets(of, rest, v))
        if empty:
            one_of = ()
        out: Type = Refined(of, lo, hi, lo_open, hi_open, one_of, length)
        if out == Refined(of):
            out = of
        if not has_none(t) or t == NONE:
            return out
        if isinstance(out, Refined):
            return Refined(union(of, NONE), lo, hi, lo_open, hi_open, one_of, length)
        return union(out, NONE)

    def within_the_limit(self, node: Node) -> None:
        """A literal beyond the number limit is an error, and so is a part of a complex (Rule
        number-limit)."""
        v = node.value
        kind = {IntLit: "an int", RatioLit: "a ratio", RealLit: "a real", ComplexLit: "a complex"}
        parts = (v.real, v.imag) if isinstance(v, complex) else (v,)
        limit = num.REAL_LIMIT if isinstance(node, (RealLit, ComplexLit)) else num.LIMIT
        if any(abs(p) > limit for p in parts):
            self.fail(
                f"{kind[type(node)]} literal beyond the number limit, 10^150",
                node,
                rules=("number-limit",),
            )

    def known_condition(self, x: Node):
        """The value in a condition, which may be known only in each copy of a foreach (Rules
        constraints and known-when-compiling)."""
        v = self.known(x)
        if v is NOT_KNOWN and self.copy_env is not None:
            v = self.evaluate_in(x, self.with_lets(x, self.copy_env))
        return v

    def end_of_const(self, head: str, x: Node):
        """An end of the range of a number in a comparison that reads a const parameter, which the
        body of a motif or a function is checked for once (Rule check-bodies-once): with const_end
        "strict" the end that the fewest values meet, and with "loose" the one that the most do."""
        if not self.compile_time(x, frozenset(self.const_params)):
            return None
        r = _rng(self.expr(x))
        upper = (head in (">=", ">")) == (self.const_end == "strict")
        return None if r is None else r[1 if upper else 0]

    def type_with_const(self, node: Form, conditions: list) -> Type:
        """The declared type of a variable whose conditions may read const parameters."""
        head = node.items[0]

        def declared() -> Type:
            t = self.type_(head)
            return self.refined(t, conditions) if conditions else t

        if not self.const_params:
            return declared()
        value = next((x for x in node.items[2:] if not _is_condition(x)), None)
        x = value.items[1] if _label(value) in ("free", "const") else value
        try:
            self.const_end = "strict"
            strict = declared()
            self.const_end = "loose"
            loose = declared()
        finally:
            self.const_end = None
        if strict != loose and x is not None:
            self.check(self.expr(x), self.unless_checked(strict, x), x, "the value of a variable")
        return loose

    def type_in_copies(self, node: Form, conditions: list) -> Type:
        """The declared type of a variable. When its conditions read the name of a foreach, each
        copy has a type of its own: the value is checked against each of them, and the type here is
        one that holds the values of them all."""
        head = node.items[0]
        parts = [x for c in conditions for x in c.items[1:]]
        parts += head.items[1:] if isinstance(head, Form) else ()
        loops = self.loops_read(parts) if self.copy_env is None else []
        if not loops:
            return self.type_with_const(node, conditions)
        value = next((x for x in node.items[2:] if not _is_condition(x)), None)
        x = value.items[1] if _label(value) in ("free", "const") else value
        t = self.expr(x) if x is not None else None
        types = []
        try:
            for env in self.loop_copies(self.loops_read([*parts, *([x] if x else [])]), {}):
                self.copy_env = env
                own = self.type_(head)
                own = self.refined(own, conditions) if conditions else own
                types.append(own)
                if x is None and not _has_default(own):
                    self.fail(f"the type {own} has no default value", node, rules=("type-values",))
                v = self.evaluate_in(x, self.with_lets(x, env)) if x is not None else None
                checked = v is NOT_KNOWN and has_none(own)
                if x is not None and not checked and not self.meets(t, own, v):
                    self.fail(
                        f"the value of a variable may break the conditions of {own} in a copy of"
                        " the foreach",
                        x,
                        rules=("form-types", "unproved-conditions"),
                    )
        finally:
            self.copy_env = None
        whole = _strip(types[0]) if types else UNKNOWN
        ranges = [_rng(own) for own in types]
        if None in ranges or not types:
            return whole
        ranged = _ranged(without_none(whole), rg.hull(*ranges))
        return union(ranged, NONE) if has_none(whole) else ranged

    def named_types_of(self, node: Form) -> None:
        """The type of a (type N T C…). When it reads the name of a foreach, each copy declares a
        type of its own (Rule body-let-foreach)."""
        key = node.items[1].decl
        saved = self.copy_env
        copies = [(t, env) for (k, t), env in self.copy_values_of.items() if k == key]
        if not self.loops_read(node.items[2:]):
            copies = [(None, saved)]
        try:
            for text, env in copies:
                self.copy_env = env
                self.named_types[key] = self.copy_types[(key, text)] = self.refined(
                    self.type_(node.items[2]), self.body_copies(node.items[3:])
                )
        finally:
            self.copy_env = saved

    def named_type(self, key: int, text: str) -> Type:
        """The type that a name built from values stands for."""
        t = self.copy_types.get((key, text), self.named_types.get(key, UNKNOWN))
        return replace(t, copy=text) if isinstance(t, Obj) and t.key == key < 0 else t

    def declared_name(self, key) -> str:
        """The name of a declared type or a built-in interface by its key, as the source being
        proved writes it."""
        d = self.decls.get(key)
        if d is None:
            return str(key)
        text = "|".join(t for k, t in self.copy_values_of if k == key) or d.text
        if any(k == key for k, _, _ in self.name_scopes[0].get(text, ())):
            return text
        for stem, names in self.file_names.items():
            if any(k == key for k, _, _ in names.get(text, ())):
                full = f"{stem}.{text}"
                return self.imported_names.get(full, full)
        return text

    def head_name(self, node: Form) -> str:
        """The head of a form for an error, as the source writes it, without its none."""
        refs = [x for x in _walk_nodes(node.items[0]) if isinstance(x, Ref)]
        if not refs:
            return _nullable_shape(node.items[0]) or _label(node)
        if refs[0].decl < 0:
            # One declaration of a foreach has several names.
            return self.imported_names.get(refs[0].text, refs[0].text)
        return self.declared_name(refs[0].decl)

    def known_number(self, node: Node):
        if isinstance(node, IntLit):
            return Fraction(node.value)
        if isinstance(node, (RatioLit, RealLit)):
            self.within_the_limit(node)
            return node.value
        if _label(node) == "-" and len(node.items) == 2:
            v = self.known_number(node.items[1])
            return -v if v is not None else None
        v = self.known_condition(node)
        if not _is_plain_number(v):
            return None
        return v if isinstance(v, float) else Fraction(v)

    # Items of bodies.

    def item(self, node: Node) -> None:
        if not self.at_top or _label(node) == "let":
            self.item_here(node)
            return
        # An item of a let of the top level may name a motif that the items before it declare.
        linked = self.with_templates(node)
        self.proved_as[id(node)] = (node, linked)
        self.at_top = False
        try:
            self.item_here(linked)
        finally:
            self.at_top = True

    def as_proved(self, node: Node) -> Node:
        """A form of the top level with each item of a let as it was proved."""
        if _label(node) == "let":
            return Form((*node.items[:2], *map(self.as_proved, node.items[2:])), node.pos)
        return self.proved_as.get(id(node), (node, node))[1]

    def item_here(self, node: Node) -> None:
        if self.has_no_name(node):
            self.unnamed.add(id(node))
        if self.declares_built_name(node):
            self.built_item(node)
            return
        if _label(node) == "foreach" and self.plan is None:
            self.plan_copies(node)
            self.item_once(node)
            self.end_copies()
            return
        if self.left_template(node):
            return
        self.item_once(node)
        if isinstance(node, Form) and len(node.items) > 1 and isinstance(node.items[1], Def):
            self.declare_name(node.items[1])
        if _label(node) == "import":
            for x in node.items[1:]:
                if isinstance(x, Def):
                    self.declare_name(x)
                    self.built_import(node.items[1], x)

    def built_import(self, file: Node, name: Def) -> None:
        """Rule import-declares-names, for a name that the file may build from a value."""
        stem = file.parts[0] if isinstance(file, Name) else file.text
        self.imported_names[f"{stem}.{name.text}"] = name.text
        if self.decls[name.decl].kind == "import" and not self.keys_named(f"{stem}.{name.text}"):
            self.fail(
                f"{stem}.mtp has no name {name.text!r}", name, rules=("import-declares-names",)
            )

    @staticmethod
    def has_no_name(node: Node) -> bool:
        """Whether a form is a declaration written with none in place of its name."""
        return isinstance(node, Form) and len(node.items) > 1 and isinstance(node.items[1], NoneLit)

    def with_templates(self, node: Node) -> Node:
        """A form of the top level with a reference to the declaration in place of each head that
        is the name of a motif or a variant that a string builds. The forms before it are proved,
        so these names are known. The form is then proved and written as one whose head is a plain
        name."""
        if not isinstance(node, Form) or not node.items:
            return node
        items = tuple(map(self.with_templates, node.items))
        if len(items) > 1:
            head, name = items[:2]
            if _label(head) == "type-union":
                parts = tuple(map(self.template_ref, head.items))
                same = all(a is b for a, b in zip(parts, head.items, strict=True))
                built = head if same else Form(parts, head.pos)
            else:
                built = self.template_ref(head)
            if built is not head:
                if isinstance(name, Def) and self.decls[name.decl].kind == "variable":
                    # The rewrite step took (M|none N) for a variable. A parameter keeps its kind.
                    self.decls[name.decl].kind = "instance"
                items = (built, *items[1:])
        same = all(a is b for a, b in zip(items, node.items, strict=True))
        return node if same else Form(items, node.pos)

    def template_ref(self, node: Node) -> Node:
        """A reference to the motif or the variant whose name a string builds, or the node."""
        if not isinstance(node, Name) or id(node) not in self.left_ids:
            return node
        for k in self.keys_named(node.parts[0]):
            if _label(self.templates.get(k)) in ("motif", "variant"):
                if "." not in node.parts[0] and (node.parts[0], node.pos.file) not in self.built:
                    raise TemplatesFound(self.templates_built())
                return Ref(node.parts[0], k, node.pos)
        return node

    def templates_built(self) -> dict[tuple, tuple]:
        """The kind and the place of each motif and each variant of the file whose name a string
        builds, by its name and its file."""
        return {
            (text, self.decls[k].pos.file): (_label(self.templates[k]), self.decls[k].pos)
            for text, entries in self.name_scopes[0].items()
            for k, _, _ in entries
            if k < 0 and _label(self.templates.get(k)) in ("motif", "variant")
        }

    def left_template(self, node: Node) -> bool:
        """A declaration whose head is a motif, a variant or a type whose name is built from
        values, as (v1 b) after (foreach i 2 (variant @'v{i}' …)): the rewrite step left the head
        and the name, and the declaration is proved as any other."""
        key = self.left_template_key(node)
        if key is None:
            return False
        head, name = node.items[:2]
        if key not in self.templates:
            raise NameFound(head.parts[0], self.decls[key].pos)
        kind = "instance"
        text = name.parts[0]
        if text in self.name_scopes[-1]:
            self.fail(
                f"{text!r} is declared twice in one scope",
                name,
                rules=("one-declaration-per-scope",),
            )
        new = Def(text, self.new_key(text, kind, name.pos), name.pos)
        self.item_once(Form((Ref(head.parts[0], key, head.pos), new, *node.items[2:]), node.pos))
        self.name_scopes[-1][text] = [(new.decl, {}, None)]
        return True

    def left_template_key(self, node: Node) -> int | None:
        if not isinstance(node, Form) or len(node.items) < 2:
            return None
        head = node.items[0]
        built = isinstance(head, Name) and id(head) in self.left_ids
        if not self.left_pair(node) and not (built and _label(node.items[1]) == "name"):
            return None
        keys = self.keys_named(node.items[0].parts[0])
        types = ("type", "interface")
        kept = (k for k in keys if k in self.templates or self.decls[k].kind in types)
        return next(kept, None)

    def left_pair(self, node: Form) -> bool:
        return len(node.items) > 1 and all(
            isinstance(x, Name) and id(x) in self.left_ids for x in node.items[:2]
        )

    def item_once(self, node: Node) -> None:
        if not isinstance(node, Form) or not node.items:
            self.no_expression(node)
            return
        head = node.items[0]
        label = _label(node)
        if label in ("move", "with-lag") or label == "as" and len(node.items) != 2:
            self.no_expression(node)
            return
        self.docstring(node)
        if label == "movement" and len(node.items) > 2 and isinstance(node.items[1], Def):
            # A declared movement is a move, whose duration is known when compiling (Rule
            # movement-duration).
            move = Form((Name(("move",), node.pos), *node.items[2:]), node.pos)
            self.move(move)
            v = self.known(move)
            if v is not NOT_KNOWN:
                self.values[node.items[1].decl] = v
            self.types[node.items[1].decl] = Obj("movement")
            return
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
            colors = next(
                (x for x in node.items[2:] if _label(x) not in ("positions", "doc")), None
            )
            if colors is None:
                self.fail("a colormap takes a list of colors", node, rules=("colormaps",))
            held = without_none(self.expr(colors))
            if not isinstance(held, ListT) or not held.length:
                self.fail(
                    "the colors of a colormap are a list of known length, of at least 1",
                    colors,
                    rules=("colormaps",),
                )
            self.check(self.expr(colors), ListT(COLOR), colors, "the colors of a colormap")
            given = next((x for x in node.items[2:] if _label(x) == "positions"), None)
            if given is not None and len(given.items) == 2:
                expected = union(ListT(REAL), NONE)
                self.check(self.expr(given.items[1]), expected, given.items[1], "the positions")
                steps = self.place_of(given.items[1])
                chain = tuple(x for x, _ in steps if x is not None) if steps is not None else ()
                lists = [
                    self.evaluate_in(given.items[1], self.with_lets(given.items[1], values))
                    for _, values in self.copies(chain, {}, {})
                ]
                # The colors of a colormap whose positions are none are evenly apart.
                lists = [ps for ps in lists if ps is not None]
                if not all(isinstance(ps, list) for ps in lists):
                    self.fail(
                        "the positions of a colormap are known when compiling",
                        given,
                        rules=("colormaps",),
                    )
                if any(len(ps) != held.length for ps in lists):
                    # Rule colormaps.
                    self.fail(
                        "a colormap has one position for each color", given, rules=("colormaps",)
                    )
                if any(
                    Fraction(a) > Fraction(b)
                    for ps in lists
                    for a, b in zip(ps, ps[1:], strict=False)
                ):
                    self.fail(
                        "no position of a colormap is below the one before it",
                        given,
                        rules=("colormaps",),
                    )
            return
        if label == "type" and len(node.items) >= 3 and isinstance(node.items[1], Def):
            if _is_seed_type(Form(node.items[2:3], node.pos), self.seed_types):
                self.seed_types.add(node.items[1].decl)
            self.named_types_of(node)
            return
        if label in ("motif", "variant", "animation") and isinstance(node.items[1], Def):
            plain, may_be_none = plain_variant(node)
            self.templates[node.items[1].decl] = plain
            body = [x for x in node.items[3:] if _label(x) not in ("as", "doc")]
            if label == "variant" and (
                len(body) != 1 or _label(body[0]) in ("let", "foreach", "exists-when")
            ):
                # Rule contexts: the body of a variant is one shape.
                self.fail("the body of a variant is one shape", node, rules=("contexts",))
            if label == "variant" and isinstance(body[0], Form) and body[0].items:
                if may_be_none or _template_key(body[0].items[0]) in self.nullable_variants:
                    self.nullable_variants.add(node.items[1].decl)
            if label == "motif":
                for x in body:
                    if isinstance(x, Form) and self.declaration_kind(x) in TEMPLATE_KINDS:
                        self.fail(
                            f"the body of a motif holds no {self.declaration_kind(x)}",
                            x,
                            rules=("contexts",),
                        )
            self.named_types[node.items[1].decl] = Obj(label, node.items[1].decl)
            self.types[node.items[1].decl] = UNKNOWN
            # The body is checked once, with each parameter of its type (Rule
            # check-bodies-once).
            self.params(node.items[2])
            if label == "motif":
                self.motif_body(node.items[3:])
            if label != "animation":
                for x in _walk_nodes(Form(tuple(body), node.pos)):
                    if isinstance(x, Ref) and x.decl == node.items[1].decl:
                        self.fail(
                            f"the body of a {label} holds no shape of its own type",
                            x,
                            rules=("no-dependency-cycles",),
                        )
            saved_params = self.animation_params
            saved_plan = self.plan
            self.plan = None
            self.open_scope(node.pos)
            saved_motif = self.in_motif
            self.in_motif = label != "animation"
            saved_values, self.holds_values = self.holds_values, label == "animation"
            if self.in_motif:
                self.motif_params |= {_param_key(p) for p in node.items[2].items}
                # The name from (as N) stands for the shape, which holds the parameters.
                self.selves |= {
                    x.items[1].decl: node
                    for x in node.items[3:]
                    if _label(x) == "as" and len(x.items) == 2 and isinstance(x.items[1], Def)
                }
                for x in node.items[3:]:
                    if _label(x) == "as" and len(x.items) == 2 and isinstance(x.items[1], Def):
                        self.motif_params.add(x.items[1].decl)
                        self.types[x.items[1].decl] = Obj(label, node.items[1].decl)
            for prm in node.items[2].items:
                key = _param_key(prm)
                self.name_scopes[-1][self.decls[key].text] = [(key, {}, None)]
            if label != "animation":
                self.note_body(node)
            if label == "animation":
                from mathterpiece.middle.lower import _default_value

                self.animation_params = {_param_key(p) for p in node.items[2].items}
                self.the_evaluator().defaults[node.items[1].decl] = {
                    k: ("value", _default_value(self.types.get(k, UNKNOWN)))
                    for k in self.animation_params
                }
                self.seed_params |= {
                    _param_key(p) for p in node.items[2].items if _is_seed_type(p, self.seed_types)
                }
                if not body:
                    # (animation NAME PARAMS BODY:movement) (Rule animation-signature).
                    self.fail(
                        "an animation takes a body, which is a movement",
                        node,
                        rules=("animation-signature",),
                    )
                for x in _walk_nodes(Form(tuple(body), node.pos)):
                    if isinstance(x, Ref) and x.decl == node.items[1].decl:
                        # Rule animation-movements: the use would never end being written out.
                        self.fail(
                            "the body of an animation holds no use of the animation",
                            x,
                            rules=("animation-movements",),
                        )
            try:
                for x in node.items[3:]:
                    if _label(x) in ("as", "doc"):
                        continue
                    if label == "animation":
                        if _label(x) == "foreach":
                            self.fail(
                                "the body of an animation is one movement, and a foreach is a body"
                                " item",
                                x,
                                rules=("body-let-foreach", "animation-signature"),
                            )
                        self.movement_member(x, "the body of an animation")
                    else:
                        self.shape_of_variant = x if label == "variant" else None
                        self.item(x)
            finally:
                self.animation_params = saved_params
                self.plan = saved_plan
                self.in_motif = saved_motif
                self.holds_values = saved_values
                built = {
                    text: [k for k, _, _ in entries if k < 0]
                    for text, entries in self.name_scopes[-1].items()
                }
                self.close_scope()
            if label == "variant" and body:
                shape = next(x for x in plain.items[3:] if _label(x) not in ("as", "doc"))
                self.variant_params(node, shape)
            if label in ("motif", "variant"):
                # The attributes of a shape declared with the template: its parameters, and the
                # variables and the shapes of a motif's body (Rule motif-shapes).
                attrs = {}
                for prm in node.items[2].items:
                    key = _param_key(prm)
                    attrs[self.decls[key].text] = self.types.get(key, UNKNOWN)
                if label == "motif":
                    for x in _body_declarations(node.items[3:]):
                        attrs[x.items[1].text] = self.types.get(x.items[1].decl, UNKNOWN)
                    if any(_label(x) == "foreach" for x in _all_forms(node.items[3:])):
                        # Names built in the copies of a foreach are known only once expanded.
                        attrs[None] = UNKNOWN
                    for text, keys in built.items():
                        types = [self.types.get(k, UNKNOWN) for k in keys]
                        if any(self.absent_at(k, text, {}) for k in keys):
                            types.append(NONE)
                        if keys:
                            attrs[text] = union(*types)
                self.template_attrs[node.items[1].decl] = attrs
            return
        if label in ("let", "foreach"):
            self.binder(node, self.item)
            return
        if label == "interface" and len(node.items) > 1 and isinstance(node.items[1], Def):
            # An interface: the attributes that it lists, each with its type (Rule interfaces).
            key = node.items[1].decl
            attrs = {}
            for x in self.body_copies(node.items[2:]):
                if isinstance(x, Form) and len(x.items) >= 2 and _label(x) != "doc":
                    label = x.items[1]
                    if _label(label) == "name":
                        text = self.known(label.items[1])
                    else:
                        text = label.text if isinstance(label, Def) else label.parts[0]
                    conditions = self.body_copies(c for c in x.items[2:] if _is_condition(c))
                    t = self.type_(x.items[0])
                    attrs[text] = self.refined(t, conditions) if conditions else t
            self.interfaces[key] = attrs
            self.named_types[key] = Obj("interface", key)
            return
        if label in ("import", "doc", "interface"):
            return
        if label == "record" and len(node.items) > 1 and isinstance(node.items[1], Def):
            key = node.items[1].decl
            self.types[key] = Obj("record", key)
            fields = {}
            # The fields are known one by one, so a field reads only those before it (Rule
            # declare-before-use).
            self.fields[key] = fields
            self.field_keys[key] = field_keys = {}
            self.open_scope(node.pos)
            for x in node.items[2:]:
                if any(
                    isinstance(y, Form)
                    and (
                        self.declaration_kind(y) not in (None, "variable", "record")
                        or _label(y) == "exists-when"
                        or y.items
                        and _nullable_shape(y.items[0]) is not None
                    )
                    for y in _body_items(x)
                ):
                    # Rule contexts: a record holds variables, records and palettes.
                    self.fail(
                        "the body of a record holds only variables and records",
                        x,
                        rules=("contexts",),
                    )
                self.item(x)
                self.note_fields(x, {}, fields, field_keys)
            self.close_scope()
            self.fields[key] = fields
            return
        template = head
        if _label(head) == "type-union":
            template = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
        if (
            isinstance(template, Ref)
            and template.decl in self.template_attrs
            and len(node.items) > 1
            and isinstance(node.items[1], (Def, NoneLit))
        ):
            self.instance(node, template.decl, nullable=template is not head)
            return
        shape = _nullable_shape(head)
        if shape is not None:
            self.object(node, shape, nullable=True)
            return
        if label in NOT_HEADS:
            # Rule contexts: a type of objects, and a name that several signatures share, declare
            # nothing.
            self.fail(
                f"{label} declares nothing: (var NAME {label} X) declares a variable",
                node,
                rules=("contexts",),
            )
        if label in SIGNATURES and label not in OBJECT_TYPE_NAMES and self.decls_kind(head) is None:
            self.object(node, label)
            return
        if isinstance(head, Name) and len(head.parts) == 1 and head.parts[0] in OBJECT_TYPE_NAMES:
            self.object(node, head.parts[0])
            return
        typed = self.is_type_node(head) or self.is_interface(head)
        if _label(head) == "type-union" and self.has_no_name(node):
            self.type_(head)
            self.fail("a variable takes a name", node, rules=("variables",))
        if len(node.items) >= 2 and isinstance(node.items[1], Def) and typed:
            self.variable(node)
            return
        if label not in ("exists-when", "as", "defaults", "term"):
            self.no_expression(node)

    def no_expression(self, node: Node) -> None:
        """A body that holds declarations holds no expression (Rule contexts)."""
        if self.holds_values:
            self.expr(node)
            return
        self.fail("an expression is no item of this body", node, rules=("contexts",))

    def order(self, node: Form, kind: str) -> None:
        """Rule named-arguments-first: the named arguments come after the positional arguments
        and before the body, with (like …) first."""
        if kind in ("readout", "display"):
            # The font of a readout and the kind of a display come before its listeners.
            own = "font" if kind == "readout" else "kind"
            listener_seen = named_seen = False
            for x in node.items[2:]:
                label = _label(x)
                if named_seen and label not in (own, "doc", "let", "foreach", *LISTENER_HEADS):
                    self.fail(
                        "the positional arguments come before the named arguments",
                        x,
                        rules=("named-arguments-first",),
                    )
                named_seen = named_seen or label == own
                if label in LISTENER_HEADS:
                    listener_seen = True
                elif label == own and listener_seen:
                    self.fail(
                        f"the named argument ({own} …) comes before the body",
                        x,
                        rules=("named-arguments-first",),
                    )
            return
        sig = _merged(kind) if kind in SIGNATURES else None
        if sig is None:
            return
        named = set(sig["named"]) | {"like", "doc", "as", "defaults"}
        # A further item is no positional argument: the checks of the body take it.
        slots = sum(s["mult"] == "" and s["name"] != "NAME" for s in sig["positional"])
        slots = 2 if kind == "term" else slots
        given = 0
        phase = 0
        seen_named = False
        for x in node.items[2:]:
            label = _label(x)
            if label == "doc" or label == "as" and kind in LISTENER_HEADS:
                # The (as N) of a listener comes between its source and its movement (Rule
                # listener-signatures).
                continue
            if label in named and isinstance(x, Form) and isinstance(x.items[0], Name):
                if phase == 2:
                    self.fail(
                        f"the named argument ({label} …) comes before the body",
                        x,
                        rules=("named-arguments-first",),
                    )
                if label == "like" and seen_named:
                    self.fail(
                        "(like …) comes first among the named arguments",
                        x,
                        rules=("named-arguments-first",),
                    )
                seen_named = True
                phase = 1
            elif self.body_item(x, kind) and not (label == "let" and given < slots):
                phase = 2
            elif phase >= 1 and given < slots:
                self.fail(
                    "the positional arguments come before the named arguments",
                    x,
                    rules=("named-arguments-first",),
                )
            else:
                given += 1

    def instance(self, node: Form, key: int, nullable: bool) -> None:
        """A shape declared with a motif or a variant: each argument is one of its parameters,
        its x, its y, an argument of its frame or its clip (Rule motif-shapes)."""
        template = self.templates[key]
        kind = _label(template)
        self.note_attributes(node, kind, template)
        nullable = nullable or key in self.nullable_variants
        if isinstance(node.items[1], Def):
            # The shapes inside a group declared H|none may be none too (Rule exists-when).
            t = self.instance_type(node.items[0], nullable or self.absent > 0)
            self.types[node.items[1].decl] = t
        attrs = self.template_attrs[key]
        given_labels = {_label(x) for x in node.items[2:]}
        for prm in template.items[2].items:
            if isinstance(prm, Form) and len(prm.items) == 2:
                text = self.decls[_param_key(prm)].text
                if text not in given_labels and not _has_default(
                    self.types.get(_param_key(prm), UNKNOWN)
                ):
                    self.fail(
                        f"the parameter {text} has no default, so it needs an argument",
                        node,
                        rules=("motif-shapes",),
                    )
        self.seeds_of_instance(node, template)
        # The shape of a variant takes the name of the shape that is declared with the variant.
        unnamed = isinstance(node.items[1], NoneLit) and node is not self.shape_of_variant
        if unnamed and self.reads_own_name(template):
            self.shapes_with_no_name.append((key, node))
        base = None
        # The attributes of the motifs and the variants of which this is a variant.
        below: dict = {}
        body_sets: set = set()
        inner = template
        while inner is not None and _label(inner) == "variant":
            body = next((x for x in inner.items[3:] if _label(x) not in ("as", "doc")), None)
            if not isinstance(body, Form):
                break
            body_sets |= {_label(y) for y in body.items[1:] if _label(y)} - {"defaults", "clip"}
            base, inner = _label(body), None
            if isinstance(body.items[0], Ref):
                inner = self.templates.get(body.items[0].decl)
                below |= self.template_attrs.get(body.items[0].decl, {})
                if unnamed and self.reads_own_name(inner):
                    self.shapes_with_no_name.append((body.items[0].decl, node))
        for x in node.items[2:]:
            label = _label(x)
            if label in ("doc", "like", "as") or not isinstance(x, Form):
                continue
            if label == "defaults":
                self.object(Form((Name(("group",), x.pos), NoneLit(x.pos), x), x.pos), "group")
                continue
            if label == "clip":
                self.object(Form((Name(("group",), x.pos), NoneLit(x.pos), x), x.pos), "group")
                continue
            for v in x.items[1:]:
                self.expected_function(v, attrs.get(label, UNKNOWN))
            values = [self.expr(v) for v in x.items[1:]]
            own = label in attrs and label in self.param_labels(template)
            if label in body_sets and not own:
                # Rule motif-and-variant-types: the variant's shape sets it.
                self.fail(
                    f"the variant sets {label}, so a shape declared with it may not",
                    x,
                    rules=("motif-and-variant-types",),
                )
            if own:
                expected = attrs[label]
            elif label in ("x", "y") or label in FRAME_LABELS:
                expected = REAL
            elif label in ("pos", "shift"):
                expected = POINT
            elif label in SHAPE_ATTRIBUTES.get(base, {}) and label in _merged(base)["named"]:
                expected = SHAPE_ATTRIBUTES[base][label]
                if label == "dash" and len(values) > 1:
                    # (dash L O) also takes the offset.
                    offset = SHAPE_ATTRIBUTES[base]["dash-offset"]
                    if nullable and _label(x.items[2]) != "free":
                        offset = union(offset, NONE)
                    self.check_argument(node, label, values[1], offset, x.items[2])
            elif label in below:
                # A variant of a motif takes the parameters of the motif too.
                expected = below[label]
            else:
                self.fail(f"{label} is not a parameter of the {kind}", x, rules=("motif-shapes",))
            if values:
                if nullable and _label(x.items[1]) != "free":
                    # The shape is none while an argument of it is (Rule none-only-where-allowed).
                    expected = union(expected, NONE)
                    expected = self.unless_checked(expected, x.items[1])
                self.check_argument(node, label, values[0], expected, x.items[1])
            if values and label in self.const_param_labels(template):
                self.known_argument(x.items[1], label)
        given = {_label(x): x.items[1] for x in node.items[2:] if _label(x) and len(x.items) > 1}
        self.check_colors_of_instance(template, given)

    def reads_own_name(self, template: Form) -> bool:
        """Whether the body of a motif or a variant may read the name of its shape, through the
        name of its (as N)."""
        key = template.items[1].decl
        own = {k for k, t in self.selves.items() if t.items[1].decl == key}

        def reads(x: Node) -> bool:
            if isinstance(x, Ref):
                return x.decl in own
            if not isinstance(x, Form):
                return False
            if _label(x) == "." and len(x.items) == 3 and isinstance(x.items[2], StrLit):
                if isinstance(x.items[1], Ref) and x.items[2].value != "name":
                    return False
            return any(map(reads, x.items))

        return any(map(reads, template.items[3:]))

    def needs_a_name(self, key: int) -> None:
        """The error for the first shape with no name whose template reads that name in a place
        that does not allow none (Rule motif-shapes)."""
        node = next(x for k, x in self.shapes_with_no_name if k == key)
        head = self.head_name(node)
        with_it = "it" if _template_key(node.items[0]) == key else head
        template = head if with_it == "it" else self.declared_name(key)
        self.fail(
            f"{template} shows its own name, so a shape declared with {with_it} needs a name:"
            f" ({head} NAME)",
            node,
            rules=("motif-shapes",),
        )

    def instance_type(self, head: Node, nullable: bool) -> Type:
        """The type of a shape declared with a motif or a variant, which includes none when the
        head is written with |none, or when the shape of the variant is (Rule variant-shapes)."""
        t = self.template_type(next(x for x in _walk_nodes(head) if isinstance(x, Ref)))
        key = t.key
        return union(t, NONE) if nullable or key in self.nullable_variants else t

    def template_type(self, ref: Ref) -> Obj:
        """The type that a motif, a variant or an animation declares, by a reference to it."""
        t = Obj(_label(self.templates[ref.decl]), ref.decl)
        if ref.decl > 0:
            return t
        name = self.imported_names.get(ref.text, ref.text)
        return replace(t, copy=ref.text.rpartition(".")[2], name=name)

    def const_param_labels(self, template: Form) -> set:
        """The labels of the const parameters of a motif, a variant or the motif that a variant
        is of."""
        out = {
            self.decls[_param_key(prm)].text
            for prm in template.items[2].items
            if _param_key(prm) in self.const_params
        }
        body = next((x for x in template.items[3:] if _label(x) not in ("as", "doc")), None)
        head = body.items[0] if isinstance(body, Form) and body.items else None
        if _label(template) == "variant" and isinstance(head, Ref) and head.decl in self.templates:
            out |= self.const_param_labels(self.templates[head.decl])
        return out

    def bad_color(self, e: BadColor) -> None:
        """Rule color-literals: a text known when compiling that names no color."""
        self.fail(
            f"'{e.text}' is not a color: write a CSS color name or hex digits",
            e.node,
            rules=("color-literals",),
        )

    def check_color(self, text: str, node: Node) -> None:
        try:
            known_color(text, node)
        except BadColor as e:
            self.bad_color(e)

    def copied_color(self, node: Form) -> bool:
        """Whether the S of a (color-of S) is known in every copy of the foreach forms around it,
        each text checked (Rule color-literals)."""
        s = node.items[1]
        steps = self.place_of(node)
        chain = tuple(x for x, _ in steps if x is not None) if steps is not None else ()
        if not chain or not self.compile_time(s):
            return False
        direct, indirect = self.names_read(s)
        for _, values in self.copies(chain, {}, {}):
            if not self.reached(chain, values, direct, indirect):
                continue
            v = self.evaluate_in(s, self.with_lets(s, values))
            if not isinstance(v, str):
                return False
            self.check_color(v, s)
        return True

    def seeds_of_instance(self, node: Form, template: Form) -> None:
        """Each parameter that the body of a motif uses as a seed is free in this shape: its
        argument, or its default, is not const and reads no container unless it is free@X. A
        parameter is free, bound or const as a variable whose value is its argument (Rule
        motif-shapes), and a seed is a free variable (Rule seed-variable)."""
        used = {
            n.items[1].decl
            for x in template.items[3:]
            for n in _walk_nodes(x)
            if _label(n) in ("seed", "next-seed") and len(n.items) == 2
            if isinstance(n.items[1], Ref)
        }
        given = {_label(x): x.items[1] for x in node.items[2:] if _label(x) and len(x.items) == 2}
        for prm in template.items[2].items:
            key = _param_key(prm)
            if key not in used or not isinstance(prm, Form):
                continue
            text = self.decls[key].text
            arg = given.get(text, prm.items[2] if len(prm.items) > 2 else None)
            if arg is None or _label(arg) == "free":
                continue
            if key in self.const_params or _label(arg) == "const" or self.reads_container(arg):
                self.fail(
                    f"{text} is used as a seed in the body of {template.items[1].text}, so it must"
                    f" be free: give it a number, or free@X (a seed is a free variable of type"
                    f" rand-seed)",
                    arg,
                    rules=("seed-variable",),
                )

    def check_colors_of_instance(self, template: Form, given: dict) -> None:
        """Each (color-of S) in the body of a motif, with S known in this instance through its
        const parameters (Rules color-literals and const-value)."""
        values = {}
        for prm in template.items[2].items:
            key = _param_key(prm)
            if key not in self.const_params:
                continue
            arg = given.get(self.decls[key].text)
            if arg is None:
                arg = next((d for d in prm.items[2:] if _label(d) == "const"), None)
            v = self.known(arg) if arg is not None else NOT_KNOWN
            if v is not NOT_KNOWN:
                values[key] = v
        for x in template.items[3:] if values else ():
            for n in _walk_nodes(x):
                if _label(n) == "color-of" and len(n.items) == 2:
                    v = self.evaluate_in(n.items[1], values)
                    if isinstance(v, str):
                        self.check_color(v, n.items[1])

    def known_argument(self, arg: Node, label: str) -> None:
        """Each argument of a const parameter, its default included, is known when compiling
        (Rule const-value)."""
        if _label(arg) == "free":
            self.fail(
                f"the parameter {label} is const, so its argument is not free@X",
                arg,
                rules=("const-value",),
            )
        if not self.compile_time(arg):
            self.fail(
                f"the parameter {label} is const, so its argument is known when compiling",
                arg,
                rules=("const-value",),
            )

    def member_by(self, node: Node, key: Node) -> Type:
        """A member of a group by an index or by a name known only while drawing: none unless the
        range of the index lies within the members, or each choice of the name is a member (Rule
        none-without-ranges), and an error when the index is known and names no member (Rule
        none-for-known-arguments)."""
        kt = without_none(self.expr(key))
        v = self.known(key)
        types = []
        for form, env in self.collections_of(node):
            members, exact = self.members(form, env)
            whole = union(*(m.type for m in members)) if members else Obj("shape")
            n = len(members)
            if _number(_strip(kt)) == 0:
                known = exact and isinstance(v, int) and not isinstance(v, bool)
                if known and not -n <= v < n:
                    self.fail(
                        f"the group has no member {_shown(v)}",
                        key,
                        rules=("none-for-known-arguments",),
                    )
                r = _rng(kt)
                if known:
                    self.declared_before(form, [members[v].form], f"g[{v}]", key)
                    types.append(members[v].type)
                elif exact and r is not None and rg.inside(r, (-n, n - 1)):
                    types.append(whole)
                else:
                    types.append(union(whole, NONE))
            elif _strip(kt) == STRING:
                choices = kt.one_of if isinstance(kt, Refined) else None
                named = [[m.type for m in members if m.name == c] for c in choices or ()]
                if named and all(named):
                    types.append(union(*(t for ts in named for t in ts)))
                else:
                    types.append(union(whole, NONE))
            else:
                types.append(UNKNOWN)
        return union(*types)

    def collection_part(self, node: Node, kind: str, label: str, key: Node) -> Type:
        """A part of a collection: a member by its name, an attribute of the collection, or a
        spread over its members (Rule spreads)."""
        found = self.collections_of(node)
        return union(*(self.member_part(form, env, kind, label, key) for form, env in found))

    def member_part(self, form: Form, env: dict, kind: str, label: str, key: Node) -> Type:
        members, exact = self.members(form, env)
        named = [m for m in members if m.name == label]
        if named:
            self.declared_before(form, [m.form for m in named], label, key)
            return union(*(m.type for m in named))
        count = len(members) if exact else None
        if label == "members":
            # The members of a collection, a list of a length known when compiling.
            return ListT(union(*(m.type for m in members)) if members else Obj("shape"), count)
        if kind == "scene" and label == "background":
            return union(COLOR, NONE)
        if kind == "scene" and label in SCENE_FRAME:
            return REAL
        own = _own_attributes(form)
        if kind != "scene" and label in own:
            return own[label]
        if label == "name" or (kind == "scene" and label == "doc"):
            return STRING
        if any(m.name is None and m.built for m in members):
            # A copy whose name the prove step does not know may be the one that is named here.
            return UNKNOWN
        if kind == "scene":
            # A variable of the body is an attribute of the scene (Rule the-scene).
            for x in _body_declarations(form.items[2:]):
                if x.items[1].text == label and self.declaration_kind(x) == "variable":
                    self.declared_before(form, [x], label, key)
                    return self.types.get(x.items[1].decl, UNKNOWN)
            self.fail(f"the scene has no attribute {label!r}", key, rules=("the-scene",))
        t = self.spread_type(members, exact, label)
        if t is None:
            self.fail(
                f"no member of the collection has the attribute {label!r}", key, rules=("spreads",)
            )
        return t

    def declared_before(self, form: Form, found: list, label: str, key: Node) -> None:
        """An item of a collection that reads another item by its name comes after it (Rule
        declare-before-use)."""
        at = (key.pos.line, key.pos.col)
        if any((x.pos.line, x.pos.col) <= at for x in found) or id(form) in self.proved_collections:
            return
        items = (x for x in form.items[2:] if isinstance(x, Form) and len(x.items) > 1)
        inside = next((x for x in items if any(n is key for n in _walk_nodes(x))), None)
        if inside is not None and _label(inside) not in FRAME_LABELS:
            self.fail(
                f"no declaration of {label} comes before this use",
                key,
                rules=("declare-before-use",),
            )

    def spread_type(self, members: list, exact: bool, label: str) -> Type | None:
        """The type of a spread over some members, or None when no shape among them, at any depth,
        has the attribute (Rule spreads)."""
        if any(m.name is None and m.built for m in members):
            return UNKNOWN
        types = [self.member_attribute(m, label) for m in members]
        if all(t is None for t in types):
            return None
        # A member that has no A, or that is none, gives none (Rule spreads).
        item = _union_of([NONE if t is None else t for t in types])
        count = len(members) if exact else None
        return ListT(union(item, NONE) if any(has_none(m.type) for m in members) else item, count)

    def is_let_of_a_value(self, ref: Ref) -> bool:
        """Whether a name is that of a let whose value is a literal, and so no container."""
        v = self.let_values.get(ref.decl)
        if isinstance(v, Ref):
            d = self.decls.get(v.decl)
            held = _strip(without_none(self.types.get(v.decl, UNKNOWN)))
            if d is not None and d.kind == "variable" and not isinstance(held, (Obj, Union)):
                # The name stands for the value of the variable, as it does in an expression.
                return held != UNKNOWN
            return self.is_let_of_a_value(v)
        return isinstance(v, (IntLit, RealLit, RatioLit, ComplexLit, StrLit, BoolLit, ColorLit))

    def member_attribute(self, m: _Member, label: str) -> Type | None:
        """The type of an attribute of a member of a collection, or None when it has none. The
        attribute of a group, and of a shape declared with a motif, may be a spread too."""
        t = _strip(without_none(m.type))
        if t == Obj("group"):
            own = _own_attributes(m.form)
            if label in own:
                return own[label]
            return self.spread_type(*self.members(m.form, m.env), label)
        found = self.attribute_of(m.type, label)
        if found is None and label in SPREAD_ATTRIBUTES:
            body = self.motif_members(t)
            return None if body is None else self.spread_type(*body, label)
        return found

    def motif_members(self, t: Type) -> tuple[list, bool] | None:
        """The shapes of the body of a motif, or of the motif of a variant, as the members of a
        collection are given, and None for another type."""
        while isinstance(t, Obj) and t.kind == "variant" and self.variant_base(t) != t:
            t = _strip(self.variant_base(t))
        if not isinstance(t, Obj) or t.kind != "motif" or t.key not in self.templates:
            return None
        out: list[_Member] = []
        return out, self.add_members(self.templates[t.key].items[3:], {}, False, out)

    def written_types(self, members: list, label: str) -> list[Type]:
        """The types of the attribute on each shape, at any depth, to which a write to a spread
        writes (Rule spreads)."""
        out = []
        for m in members:
            t = _strip(without_none(m.type))
            if t == Obj("group") and label not in _own_attributes(m.form):
                out += self.written_types(self.members(m.form, m.env)[0], label)
            elif (found := self.attribute_of(m.type, label)) is not None:
                out.append(found)
            elif label in SPREAD_ATTRIBUTES and (body := self.motif_members(t)) is not None:
                out += self.written_types(body[0], label)
        return out

    def written_type(self, node: Form, t: Type) -> Type:
        """The type of the value that a write to a spread of type t writes."""
        label = node.items[2].value
        types: list[Type] = []
        for form, env in self.collections_of(node.items[1]):
            types += self.written_types(self.members(form, env)[0], label)
        if not types:
            body = self.motif_members(_strip(without_none(self.expr(node.items[1]))))
            types = self.written_types(body[0], label) if body is not None else []
        return _union_of(types) if types else _strip(t).item

    def attribute_of(self, t: Type, label: str) -> Type | None:
        """The type of an attribute of a member of a collection, or None when the member has no
        such attribute."""
        t = _strip(without_none(t))
        if not isinstance(t, Obj):
            return None
        attrs = self.template_attrs.get(t.key, {}) if t.key is not None else {}
        if label in attrs:
            # A member declared with a motif has the attributes of its motif.
            return attrs[label]
        if t.kind == "motif":
            return {"x": REAL, "y": REAL, "pos": POINT}.get(label)
        if t.kind == "variant":
            base = self.variant_base(t)
            return self.attribute_of(base, label) if base != t else None
        if t.kind == "shape":
            return _every_shape_type(label) if label in SHAPE_LABELS else None
        return SHAPE_ATTRIBUTES.get(t.kind, {}).get(label)

    # The members of a collection.

    def collections_of(self, node: Node) -> list:
        """The declarations of the collections that an expression may name, each with the values
        of the foreach names of the copy that declares it."""
        if isinstance(node, Ref):
            if node.decl in self.let_values:
                return self.collections_of(self.let_values[node.decl])
            return [(self.collections[node.decl], {})] if node.decl in self.collections else []
        seen = self.copies_read.get(id(node))
        if seen is not None and seen[0] is node:
            return [
                (self.collections[k], self.copy_values_of.get((k, text), {}))
                for k, text in seen[1]
                if k in self.collections
            ]
        if _label(node) == "." and len(node.items) == 3:
            key = node.items[2]
            v = key.value if isinstance(key, StrLit) else self.known(key)
            out = []
            for form, env in self.collections_of(node.items[1]):
                members, exact = self.members(form, env)
                for k, m in enumerate(members):
                    here = v in (k, k - len(members)) if exact and type(v) is int else True
                    if isinstance(v, str):
                        here = m.name == v
                    if here and _group_kind(m.form) in GROUP_KINDS:
                        out.append((m.form, m.env))
            body = None
            if not out and isinstance(v, str):
                # A group of the body of a motif is an attribute of each shape declared with the
                # motif (Rule motif-shapes).
                whole = _strip(without_none(self.type_of_node(node.items[1])))
                body = self.motif_members(whole)
            for m in body[0] if body is not None else ():
                if m.name == v and _group_kind(m.form) in GROUP_KINDS:
                    out.append((m.form, m.env))
            return out
        return []

    def members(self, form: Form, env: dict) -> tuple[list, bool]:
        """The members of a collection after the expand step, in order (Rule members), and
        whether their number is known. env holds the values of the foreach names around it."""
        seen = self.members_seen.get(id(form))
        if seen is not None and not env:
            return seen
        if id(form) in self.counting:
            self.fail(
                "the count or the list of a foreach may not read the collection that it fills",
                form,
                rules=("self-reference",),
            )
        out: list[_Member] = []
        self.counting.add(id(form))
        try:
            exact = self.add_members(form.items[2:], env, False, out)
        finally:
            self.counting.discard(id(form))
        if not env and id(form) in self.proved_collections:
            self.members_seen[id(form)] = (out, exact)
        return out, exact

    def add_members(self, items, env: dict, absent: bool, out: list) -> bool:
        exact = True
        for x in items:
            if not isinstance(x, Form) or not x.items:
                continue
            label = _label(x)
            if label == "let":
                self.note_lets(x)
                exact &= self.add_members(x.items[2:], env, absent, out)
                continue
            if label == "foreach" and len(x.items) > 2 and isinstance(x.items[1], Def):
                self.note_foreach(x)
                exact &= self.knows_copies(x, env)
                least = self.sure_copies(x, env)
                for k, v in enumerate(self.copy_values(x, env)):
                    inner = env if v is NOT_KNOWN else {**env, x.items[1].decl: v}
                    exact &= self.add_members(x.items[3:], inner, absent or k >= least, out)
                continue
            t = self.member_type(x)
            if t is None:
                continue
            name, built = None, False
            if isinstance(x.items[1], Def):
                name = x.items[1].text
            elif isinstance(x.items[1], Name):
                name = x.items[1].parts[0]
            elif _label(x.items[1]) == "name":
                s = x.items[1].items[1]
                text = self.evaluate_in(s, self.with_lets(s, env))
                name, built = text if isinstance(text, str) else None, True
            out.append(_Member(name, built, x, env, union(t, NONE) if absent else t))
        return exact

    def member_type(self, x: Form) -> Type | None:
        """The type of a shape among the items of a collection, or None for another item."""
        head = x.items[0]
        if len(x.items) < 2 or not (isinstance(x.items[1], NoneLit) or self.is_declaration(x)):
            return None
        shape = _nullable_shape(head)
        kind = shape or _label(x)
        if kind in SHAPE_ATTRIBUTES:
            t = _object_type(kind, Obj("shape"))
            return t if shape is None else union(t, NONE)
        template = head
        if _label(head) == "type-union":
            template = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
        if isinstance(head, Name) and id(head) in self.left_ids:
            keys = (k for k in self.keys_named(head.parts[0]) if k in self.templates)
            head = template = Ref(head.parts[0], next(keys, 0), head.pos)
        key = template.decl if isinstance(template, Ref) else None
        if key not in self.templates or _label(self.templates[key]) == "animation":
            return None
        return self.instance_type(template, template is not head)

    def note_lets(self, node: Form) -> None:
        """Notes the values of the names of a let before its body is proved."""
        for pair in node.items[1].items if isinstance(node.items[1], Form) else ():
            if isinstance(pair, Form) and len(pair.items) == 2 and isinstance(pair.items[0], Def):
                self.let_values[pair.items[0].decl] = pair.items[1]
                if pair.items[0].decl not in self.types:
                    self.types[pair.items[0].decl] = self.type_of_node(pair.items[1])

    def note_foreach(self, node: Form) -> None:
        """Notes the range of the name of a foreach before its body is proved: the bound of a
        foreach inside it may read it."""
        self.foreach_of[node.items[1].decl] = node
        if node.items[1].decl in self.types:
            return
        over = self.type_of_node(node.items[2])
        r = _rng(over)
        if _number(over) == 0 and r is not None:
            self.types[node.items[1].decl] = _ranged(INT, (0, max(r[1] - 1, 0)))
        elif isinstance(over, ListT):
            self.types[node.items[1].decl] = over.item

    def knows_copies(self, f: Form, env: dict) -> bool:
        """Whether the number of copies that a foreach makes is known."""
        over = f.items[2]
        if self.evaluate_in(over, self.with_lets(over, env)) is not NOT_KNOWN:
            return True
        t = self.type_of_node(over)
        if isinstance(without_none(t), ListT) and without_none(t).length is not None:
            return True
        if self.compile_time(over):
            # Known when compiling, but not in the prove step, as a const parameter is.
            return False
        if _number(t) == 0:
            r = _rng(t)
            return r is not None and r[1] < num.REAL_LIMIT
        return self.list_bound(over)[0] is not None

    def sure_copies(self, f: Form, env: dict) -> float:
        """How many copies of a foreach, from the first, are never none (Rule
        foreach-bounded-length)."""
        over = f.items[2]
        v = self.evaluate_in(over, self.with_lets(over, env))
        if v is not NOT_KNOWN or self.compile_time(over):
            return math.inf
        t = self.type_of_node(over)
        if _number(t) == 0:
            r = _rng(t)
            return r[0] if r is not None else 0
        if isinstance(without_none(t), ListT) and without_none(t).length is not None:
            return math.inf
        return self.list_least(over)

    def variant_params(self, node: Form, shape: Node) -> None:
        """Each parameter of a variant is read by its shape, and has the name of no attribute of
        that shape (Rule motif-and-variant-types)."""
        read = {x.decl for x in _walk_nodes(shape) if isinstance(x, Ref)}
        selves = {x.items[1].decl for x in node.items[3:] if _label(x) == "as"}
        through = {
            x.items[2].value
            for x in _walk_nodes(shape)
            if _label(x) == "."
            and isinstance(x.items[1], Ref)
            and x.items[1].decl in selves
            and isinstance(x.items[2], StrLit)
        }
        taken = set(FRAME_LABELS)
        below: Node | None = shape
        while isinstance(below, Form):
            head = below.items[0]
            taken |= set(SHAPE_ATTRIBUTES.get(_label(below), ()))
            taken |= set(self.template_attrs.get(getattr(head, "decl", None), ()))
            # The shape of a variant has the attributes of the shape of that variant too.
            template = self.templates.get(getattr(head, "decl", None))
            inner = template.items[3:] if _label(template) == "variant" else ()
            below = next((x for x in inner if _label(x) not in ("as", "doc")), None)
        for prm in node.items[2].items:
            key, text = _param_key(prm), self.decls[_param_key(prm)].text
            if text in taken:
                self.fail(
                    f"the parameter {text} of {node.items[1].text} has the name of an attribute of"
                    " its shape",
                    prm,
                    rules=("motif-and-variant-types",),
                )
            if key not in read and text not in through:
                self.fail(
                    f"the shape of {node.items[1].text} does not read its parameter {text}",
                    prm,
                    rules=("motif-and-variant-types",),
                )

    def variant_base(self, t: Type) -> Type:
        """For a variant V, the type of the kind of its shape, of which V is a subtype (Rule
        motif-and-variant-types)."""
        if isinstance(t, Union):
            return union(*(self.variant_base(m) for m in t.members))
        if isinstance(t, Obj) and t.kind == "variant" and t.key in self.templates:
            body = next(
                (x for x in self.templates[t.key].items[3:] if _label(x) not in ("as", "doc")), None
            )
            if isinstance(body, Form) and isinstance(body.items[0], Ref):
                # A variant of a motif, or of another variant, is a subtype of that type.
                return self.template_type(body.items[0])
            if _label(body) is not None:
                return _object_type(_label(body), Obj(_label(body)))
        return t

    def is_spread(self, node: Node) -> bool:
        if _label(node) != "." or len(node.items) != 3 or not isinstance(node.items[2], StrLit):
            return False
        whole = _strip(without_none(self.expr(node.items[1])))
        label = node.items[2].value
        if (
            isinstance(whole, Obj)
            and whole.kind in ("group", "row", "column")
            and (found := self.collections_of(node.items[1]))
        ):
            # A write to a spread writes to each member (Rule spreads).
            names = {m.name for form, env in found for m in self.members(form, env)[0]}
            own = {a for form, env in found for a in SHAPE_ATTRIBUTES[_group_kind(form)]}
            # A group has no position of its own: its x, y and pos are those of its members.
            return label not in names and (label in SPREAD or label not in own)
        return (
            isinstance(whole, Obj)
            and whole.kind == "motif"
            and label in SPREAD_ATTRIBUTES
            and label not in self.template_attrs.get(whole.key, {})
        )

    def param_labels(self, template: Form) -> set:
        return {self.decls[_param_key(prm)].text for prm in template.items[2].items}

    def fixed_size(self, node: Form) -> bool:
        """Whether a collection is fixed-size, by its (fixed-size B) or a (defaults (fixed-size
        B)) on it. B is known when compiling."""
        for x in node.items[2:]:
            parts = [x] if _label(x) == "fixed-size" else []
            if _label(x) == "defaults":
                parts = [d for d in x.items[1:] if _label(d) == "fixed-size"]
            for f in parts:
                v = self.known(f.items[1]) if len(f.items) == 2 else NOT_KNOWN
                if not isinstance(v, bool):
                    self.fail(
                        "fixed-size takes a bool known when compiling",
                        f,
                        rules=("fixed-size-groups",),
                    )
                # A (defaults (fixed-size B)) makes the groups in the collection fixed-size, and
                # not the collection itself.
                if v and f is x:
                    return True
        return False

    def holds_fixed_size(self, node: Form) -> bool:
        label = _label(node)
        head = node.items[0] if node.items else None
        if label in ("group", "row", "column"):
            if self.fixed_size(node):
                return True
            return any(isinstance(x, Form) and self.holds_fixed_size(x) for x in node.items[2:])
        if label == "defaults":
            return any(
                _label(d) == "fixed-size" and len(d.items) == 2 and self.known(d.items[1]) is True
                for d in node.items[1:]
            )
        if isinstance(head, Ref) and head.decl in self.templates:
            return any(
                isinstance(x, Form) and self.holds_fixed_size(x)
                for x in self.templates[head.decl].items[3:]
            )
        if label in ("let", "foreach"):
            return any(isinstance(x, Form) and self.holds_fixed_size(x) for x in node.items[2:])
        return False

    def holds_text(self, node: Node) -> bool:
        """Whether a text is among the shapes of a body, at any depth, through the bodies of
        motifs."""
        if not isinstance(node, Form) or not node.items:
            return False
        for x in node.items[2:]:
            if not isinstance(x, Form) or not x.items:
                continue
            label = _label(x)
            if label == "text":
                return True
            head = x.items[0]
            if isinstance(head, Ref) and head.decl in self.templates:
                if self.holds_text(self.templates[head.decl]):
                    return True
            elif label in ("group", "row", "column", "let", "foreach") and self.holds_text(x):
                return True
        return False

    def exists_when(self, node: Form) -> None:
        """(exists-when S C): S a shape declared with H|none, and C a bool (Rule exists-when)."""
        if len(node.items) != 3:
            self.fail("exists-when names a shape and a condition", node, rules=("exists-when",))
        shape = self.expr(node.items[1])
        self.no_drawn_name(node.items[1], "the shape of an exists-when")
        target = node.items[1]
        if not isinstance(target, Ref) or target.decl not in self.nullable_shapes:
            if (
                isinstance(target, Ref)
                and self.decls.get(target.decl) is not None
                and self.decls[target.decl].kind != "term"
                and not isinstance(_strip(without_none(shape)), Obj)
            ):
                self.fail("exists-when names a shape", target, rules=("exists-when",))
        if isinstance(target, Ref):
            if target.decl in self.decided:
                self.fail("a shape has one exists-when", node, rules=("exists-when",))
            self.decided.add(target.decl)
            self.exists_conditions[target.decl] = node.items[2]
        if isinstance(node.items[1], Ref) and node.items[1].decl in self.clips:
            self.fail(
                "the shape of a clip always exists (Rule clips)", node.items[1], rules=("clips",)
            )
        if shape not in (UNKNOWN, Obj("term")) and not has_none(shape):
            self.fail(
                "exists-when names a shape declared H|none", node.items[1], rules=("exists-when",)
            )
        self.check(self.expr(node.items[2]), BOOL, node.items[2], "the condition of exists-when")

    def motif_body(self, items) -> None:
        """Rule contexts: the body of a motif holds shapes, variables and exists-when."""
        for x in _all_forms(items):
            if _label(x) in ("as", "doc", "let", "foreach", "exists-when") or not x.items:
                continue
            what = self.item_kind(x)
            if what is not None and what not in ("shape", "variable"):
                self.fail(f"the body of a motif does not hold a {what}", x, rules=("contexts",))

    def no_declaration(self, node: Form, kind: str) -> None:
        """Rule contexts: a view holds names and compounds, and declares nothing. A shape is
        declared in the scene, and the canvas holds its name."""
        for x in _all_forms(node.items[2:]):
            if not x.items or _label(x) in ("let", "foreach", "doc", "font"):
                continue
            declares = len(x.items) > 1 and isinstance(x.items[1], (Def, NoneLit))
            what = self.item_kind(x) if declares and _label(x) not in LISTENER_HEADS else None
            if what in ("shape", "variable"):
                self.fail(
                    f"a {kind} declares nothing: declare the {what} elsewhere, and write its name"
                    " here",
                    x,
                    rules=("contexts",),
                )

    def contexts(self, node: Form, kind: str) -> None:
        """Rule contexts: each body holds only the items of the bodies table
        (docs/spec/heads.md)."""
        allowed = BODY_ITEMS.get(kind)
        if allowed is None:
            return
        for x in _all_forms(node.items[2:]):
            if not x.items or not self.body_item(x, kind):
                continue
            what = self.item_kind(x)
            if what is not None and what not in allowed:
                self.fail(f"the body of a {kind} does not hold a {what}", x, rules=("contexts",))

    def item_kind(self, x: Form) -> str | None:
        if _template_key(x.items[0]) in self.template_attrs:
            return "shape"
        label = _label(x)
        if label in ("let", "foreach", "exists-when", "term", "import", "doc"):
            return label
        if label in SHAPE_ATTRIBUTES or _nullable_shape(x.items[0]):
            return "shape"
        kind = self.declaration_kind(x)
        if kind in ("variable",):
            return "variable"
        if kind is not None and label is not None:
            return label
        if isinstance(x.items[0], Ref) and self.decls.get(x.items[0].decl) is not None:
            k = self.decls[x.items[0].decl].kind
            if k in ("motif", "variant"):
                return "shape"
        return None

    def top_level(self, node: Node) -> None:
        """Rule contexts: the top level of a source holds only the forms of the inventory's
        top-level tables (docs/spec/heads.md)."""
        if not isinstance(node, Form) or not node.items:
            return
        label = _label(node)
        if label in ("let", "foreach"):
            for x in node.items[2 if label == "let" else 3 :]:
                self.top_level(x)
            return
        if label in TOP_LEVEL_HEADS:
            return
        head = node.items[0]
        kind = self.declaration_kind(node)
        heads = head.items[1:] if _label(head) == "type-union" else ()
        if any(isinstance(t, Ref) and t.decl in self.template_attrs for t in heads):
            kind = "shape"
        if kind in ("variable", "func"):
            return
        if (
            kind == "shape"
            or label in SHAPE_ATTRIBUTES
            or label in LISTENER_HEADS
            or label in ("term", "exists-when")
            or _nullable_shape(head)
        ):
            self.fail(
                f"the top level of a source does not hold a {label or 'shape of a motif'}",
                node,
                rules=("contexts",),
            )

    def listener_places(self, node: Node, view: str | None = None) -> None:
        """Rule listeners-in-views: a listener is written only in the body of a view, and a readout
        or a display holds only some kinds of listener. view is the kind of the view whose body
        holds the node."""
        if not isinstance(node, Form) or not node.items:
            return
        label = _label(node)
        # A listener has no name, so (on-click N) with a name is a parameter of that type.
        listener = label in LISTENER_HEADS and not (
            len(node.items) > 1 and isinstance(node.items[1], Def)
        )
        if listener and view is None:
            self.fail(
                f"an {label} is written only in the body of a view",
                node,
                rules=("listeners-in-views",),
            )
        if listener and view == "readout" and label not in ("on-live", "on-quiet"):
            self.fail(
                f"a readout holds no {label}: its listeners are on-live and on-quiet",
                node,
                rules=("listeners-in-views",),
            )
        if listener and view == "display" and label not in DISPLAY_LISTENERS:
            self.fail(
                f"a display holds no {label}: its listeners are on-live, on-quiet and those on a"
                " term of its formula",
                node,
                rules=("listeners-in-views",),
            )
        if label in ("canvas", "readout", "display"):
            start, view = 2, label
        elif view is not None and label in ("let", "foreach"):
            start = 2 if label == "let" else 3
        else:
            start = len(node.items)
        for k, x in enumerate(node.items):
            self.listener_places(x, view if k >= start else None)

    def docstring(self, node: Form) -> None:
        """Rule docstrings: one docstring, a plain string literal, after the arguments of a
        declaration and before its body."""
        docs = [k for k, x in enumerate(node.items) if _label(x) == "doc"]
        if not docs:
            return
        if len(docs) > 1:
            self.fail(
                "a declaration has at most one docstring",
                node.items[docs[1]],
                rules=("docstrings",),
            )
        k = docs[0]
        doc = node.items[k]
        if not (len(doc.items) == 2 and isinstance(doc.items[1], StrLit)):
            self.fail("a docstring is a plain string literal", doc, rules=("docstrings",))
        kind = self.declaration_kind(node)
        if kind in LISTENER_HEADS:
            # The source and the movement of a listener are arguments, and its guards its body.
            if any(self.is_movement_node(x) for x in node.items[k + 1 :]):
                self.fail(
                    "a docstring comes after the arguments of a declaration",
                    doc,
                    rules=("docstrings",),
                )
            return
        if kind is None:
            return
        start = 3 if kind in ("func", "motif", "variant", "animation") else 2
        for x in node.items[start:k]:
            if self.body_item(x, kind):
                self.fail(
                    "a docstring comes before the body of a declaration", doc, rules=("docstrings",)
                )
        for x in node.items[k + 1 :]:
            if not self.body_item(x, kind):
                self.fail(
                    "a docstring comes after the arguments of a declaration",
                    doc,
                    rules=("docstrings",),
                )

    def declaration_kind(self, node: Form) -> str | None:
        label = _label(node)
        if (
            label
            in (
                "func",
                "colormap",
                "motif",
                "variant",
                "animation",
                "type",
                "interface",
                "record",
                "font",
                "scene",
                "formula",
                "term",
                "canvas",
                "readout",
                "display",
                "movement",
            )
            or label in SIGNATURES
            and label not in BUILTIN_FUNCTION_NAMES
        ):
            return label
        head = node.items[0]
        if (
            _label(head) == "type-apply"
            and isinstance(head.items[1], Name)
            and head.items[1].parts[0] == "func"
        ):
            return "func"
        if len(node.items) > 1 and isinstance(node.items[1], Def):
            if _template_key(head) in self.template_attrs:
                return "shape"
            if self.is_type_node(head) or self.is_interface(head):
                return "variable"
            return "shape"
        return None

    def body_item(self, x: Node, kind: str) -> bool:
        """Whether an item of a declaration of a kind belongs to its body, and not to its
        arguments."""
        label = _label(x)
        if kind in ("variable", "type"):
            holds = label in ("let", "foreach") and kind == "type"
            return (_is_condition(x) or holds) and label != "doc"
        if kind in ("func", "interface"):
            return True
        if kind in ("motif", "variant", "animation"):
            return label != "as"
        if kind == "canvas":
            # The shapes that a canvas draws, and its listeners, are its body.
            return label not in (
                "x",
                "y",
                "width",
                "height",
                "shift",
                "shift-x",
                "shift-y",
                "rotate",
                "scale-x",
                "scale-y",
                "pan",
                "zoom",
            )
        if kind in SELECTS and holds_options(x):
            return True
        if label in ("let", "foreach", "exists-when", "term"):
            # In a readout, a control or a listener, a let is an expression, its value.
            return kind != "readout" and kind not in WRITER_HEADS
        if label != "as" and isinstance(x, Form) and len(x.items) > 1:
            # A declaration with no name has none in its place. So has an argument such as (fill
            # none), whose head is no keyword (Rule keywords).
            declares = not isinstance(x.items[0], Name) or label in KEYWORDS | WRITER_HEADS
            if isinstance(x.items[1], Def) or isinstance(x.items[1], NoneLit) and declares:
                return True
        if isinstance(x, Form) and isinstance(x.items[0], Ref) and x.items[0].text in COMPARISONS:
            return kind in WRITER_HEADS
        if isinstance(x, Form) and label in LISTENER_HEADS:
            return True
        return False

    def only_names_objects(self, node: Node) -> bool:
        """Whether an expression is the name of an object that always exists, or a list of such
        names, and so reads no container (Rule variables)."""
        if _label(node) == "list-of":
            return all(self.only_names_objects(x) for x in node.items[1:])
        if isinstance(node, Name) and id(node) in self.left_ids:
            keys = self.keys_named(node.parts[0])
            refs = [Ref(node.parts[0], k, node.pos) for k in keys]
            return bool(refs) and all(self.only_names_objects(r) for r in refs)
        d = self.decls.get(node.decl) if isinstance(node, Ref) else None
        if d is None or d.kind not in (*SHAPE_ATTRIBUTES, "instance", "record", "font", "formula"):
            return False
        return not has_none(self.types.get(node.decl, UNKNOWN))

    def is_type_node(self, node: Node) -> bool:
        if isinstance(node, Name):
            if id(node) in self.left_ids:
                return any(
                    self.decls[k].kind in ("type", "interface")
                    for k in self.keys_named(node.parts[0])
                )
            return len(node.parts) == 1 and node.parts[0] in BUILTIN_TYPE_NAMES
        if isinstance(node, Ref):
            return node.decl in self.named_types and self.decls[node.decl].kind == "type"
        if _label(node) in ("type-apply", "type-union", "type-intersect", "modular", "var-type"):
            return True
        return isinstance(node, Form) and bool(node.items) and self.is_type_node(node.items[0])

    def is_interface(self, node: Node) -> bool:
        """Whether a node names an interface, a declared one or a built-in one (Rule interfaces)."""
        if isinstance(node, Name):
            return len(node.parts) == 1 and node.parts[0] in self.interfaces
        return isinstance(node, Ref) and node.decl in self.interfaces

    def is_declaration(self, node: Form) -> bool:
        return len(node.items) > 1 and (
            isinstance(node.items[1], Def) or self.declares_built_name(node) or self.left_pair(node)
        )

    def decls_kind(self, node: Node) -> str | None:
        return (
            self.decls[node.decl].kind
            if isinstance(node, Ref) and node.decl in self.decls
            else None
        )

    def object(self, node: Form, kind: str, nullable: bool = False) -> None:
        """A declaration whose head has a signature: each named argument and each positional
        argument is checked against the type that the signature gives it (Rule expected-types)."""
        if kind in ("scene", "group", "row", "column"):
            self.note_members(node)
        self.note_attributes(node, kind)
        self.docstring(node)
        self.contexts(node, kind)
        self.order(node, kind)
        if kind in ("group", "row", "column") and self.fixed_size(node):
            for x in node.items[2:]:
                if isinstance(x, Form) and self.holds_fixed_size(x):
                    self.fail(
                        "a fixed-size group holds no fixed-size group, at any depth (Rule"
                        " fixed-size-groups)",
                        x,
                        rules=("fixed-size-groups",),
                    )
        if kind in ("row", "column") and self.holds_text(node):
            self.fail(
                f"a {kind} holds no text, at any depth (Rule rows-and-columns)",
                node,
                rules=("rows-and-columns",),
            )
        if kind in CONTROLS:
            for x in node.items[2:]:
                if _label(x) == "as":
                    self.fail("only a listener has an (as N)", x, rules=("pointer-binding",))
        if kind == "font":
            for x in node.items[2:]:
                if _label(x) not in _merged("font")["named"] and _label(x) != "like":
                    self.fail("a font holds named arguments only", x, rules=("form-template",))
        if kind == "term":
            for x in node.items[2:]:
                if _label(x) not in _merged("term")["named"] and _label(x) != "doc":
                    self.check(self.expr(x), STRING, x, "the tex of a term")
        if kind == "formula":
            tex = self.known(node.items[2]) if len(node.items) > 2 else NOT_KNOWN
            if not isinstance(tex, str):
                self.fail(
                    "the string of a formula is a string known when compiling",
                    node,
                    rules=("formula-terms",),
                )
        start = 1
        if kind in NAMED_KINDS and len(node.items) > 1 and not isinstance(node.items[1], Def):
            if not (_label(node.items[1]) == "name"):
                self.fail(f"a {kind} has a name", node, rules=("declared-names",))
        if (
            len(node.items) > 1
            and _label(node.items[1]) == "name"
            and len(node.items[1].items) == 2
        ):
            if any(
                isinstance(x, Ref)
                and self.decls.get(x.decl) is not None
                and self.decls[x.decl].kind == "variable"
                for x in _walk_nodes(node.items[1].items[1])
            ):
                self.fail(
                    "the string of a (name …) is known when compiling",
                    node.items[1],
                    rules=("declared-names", "names-from-values"),
                )
        absent = nullable or self.absent > 0
        if kind in ("group", "row", "column", "scene") and isinstance(node.items[1], Def):
            for x in _all_forms(node.items[2:]):
                if len(x.items) < 2 or not isinstance(x.items[1], Def):
                    continue
                if kind != "scene" and x.items[1].text in COLLECTION_ATTRIBUTES[kind]:
                    # (. g K) would not tell the member from the attribute (Rule dot-name-part).
                    self.fail(
                        f"the member {x.items[1].text} has the name of an attribute of its {kind}",
                        x.items[1],
                        rules=("dot-name-part",),
                    )
            self.collections[node.items[1].decl] = node
        if kind == "canvas":
            for x in node.items[2:]:
                if _label(x) == "zoom":
                    self.zoom(x)
        if kind in ("readout", "display"):
            self.view_value(node, kind)
        if kind in ("canvas", "readout", "display"):
            self.no_declaration(node, kind)
            if kind == "canvas":
                self.canvas_parts(node)
            for x in node.items[2:]:
                if _label(x) in MOVEMENT_HEADS:
                    # Rule live-model-access: a view holds a movement only inside a listener.
                    self.fail(
                        f"a {kind} holds a movement only inside a listener",
                        x,
                        rules=("live-model-access",),
                    )
                if kind == "readout" and _label(x) == "font":
                    self.readout_font(x)
                if kind == "display" and _label(x) == "kind":
                    self.display_kind(x)
        if (
            kind in LISTENER_HEADS
            and self.view is not None
            and len(node.items) > 1
            and isinstance(node.items[1], Ref)
            and isinstance(self.view.items[1], Def)
            and node.items[1].decl == self.view.items[1].decl
        ):
            self.fail(
                f"a listener on the view {node.items[1].text} is written in its body without"
                f" its name, as ({kind} …)",
                node.items[1],
                rules=("listeners-in-views",),
            )
        if kind in MOVING_LISTENERS and len(node.items) > 1:
            self.source_in_view(node)
        if kind in NO_TERM_LISTENERS and len(node.items) > 1:
            source = without_none(self.expr(node.items[1]))
            if isinstance(source, Obj) and source.kind == "term":
                self.fail(
                    f"an {kind} takes no term (Rule listener-signatures)",
                    node.items[1],
                    rules=("listener-signatures",),
                )
        if kind == "formula" and isinstance(node.items[1], Def):
            self.formula_vars[node.items[1].decl] = {
                x.items[1].text: x.items[1].decl for x in _body_declarations(node.items[3:])
            }
            tex = self.known(node.items[2]) if len(node.items) > 2 else NOT_KNOWN
            if isinstance(tex, str):
                marks = [m.name for m in marks_of(tex)]
                twice = next((m for m in marks if marks.count(m) > 1), None)
                if twice is not None:
                    self.fail(
                        f"the string of a formula marks the term {twice!r} twice",
                        node.items[2],
                        rules=("formula-terms",),
                    )
                wrong = next((m for m in marks if not valid_name_part(m)), None)
                if wrong is not None:
                    self.fail(
                        f"{_shown(wrong)} is not a name, so no term has it: a name is a letter,"
                        " then letters, digits and hyphens, and is not true, false or none",
                        node.items[2],
                        rules=("formula-terms", "name-characters"),
                    )
                self.can_be_typeset(tex, node.items[2])
                self.formula_marks[node.items[1].decl] = set(marks)
        if kind == "scene":
            if self.scenes:
                self.fail("a source has one scene (Rule the-scene)", node, rules=("the-scene",))
            self.scenes += 1
        if len(node.items) > 1 and isinstance(node.items[1], Def):
            t = _object_type(kind)
            self.types[node.items[1].decl] = union(t, NONE) if absent else t
            if nullable:
                self.nullable_shapes.add(node.items[1].decl)
        if nullable:
            # The shapes inside a group declared H|none may be none too (Rule exists-when).
            self.absent += 1
        page = kind in PAGE_KINDS
        self.in_page += page
        view = self.view
        if kind in ("canvas", "readout", "display"):
            self.view = node
        if kind == "formula":
            self.open_scope(node.pos)
            if len(node.items) > 2:
                self.formula_terms(node.items[2])
                self.terms_that_may_be_absent(node)
        before = set(self.name_scopes[0])
        if kind == "scene":
            self.before_scene = before
        try:
            self.object_items(node, kind, nullable, sig_start=start)
            if kind == "formula" and len(node.items) > 2:
                self.term_forms(node)
            if kind == "canvas":
                self.shown_items([x for x in node.items[2:] if _label(x) in ("let", "foreach")])
        finally:
            if kind == "scene":
                self.scene_names |= set(self.name_scopes[0]) - before
                self.before_scene = None
            self.in_page -= page
            self.view = view
            if nullable:
                self.absent -= 1
            if kind == "formula":
                self.close_scope()
        self.proved_collections.add(id(node))

    def can_be_typeset(self, tex: str, node: Node) -> None:
        """Rule formula-latex, for a string that is known when compiling."""
        problem = latex_problem(tex)
        if problem is not None:
            self.fail(f"this LaTeX cannot be typeset: {problem}", node, rules=("formula-latex",))

    def term_named(self, node: Node) -> str | None:
        """The name of the term in a (term N …) or an (exists-when N C), written as a name or as a
        name string whose text is known in the copy at hand."""
        if _label(node) == "name" and len(node.items) == 2:
            s = node.items[1]
            text = self.evaluate_in(s, self.with_lets(s, {}))
            return text if isinstance(text, str) else None
        if isinstance(node, Name) and len(node.parts) == 1:
            # A name that the resolve step left, since the prove step declares the terms.
            return node.parts[0]
        return getattr(node, "text", None)

    def marked_terms(self, node: Form) -> dict:
        """The terms that the string of a formula marks, by their names."""
        tex = self.known(node.items[2])
        return {m.name: m for m in marks_of(tex if isinstance(tex, str) else "")}

    def term_form_fails(self, msg: str, label: str, node: Node) -> None:
        if label == "term":
            self.fail(msg, node, rules=("terms",))
        self.fail(msg, node, rules=("term-exists", "exists-when"))

    def term_copies(self, node: Form):
        """The (term N …) and the (exists-when N C) of the body of a formula, each with the name N,
        with each let and foreach replaced by its items (Rule body-let-foreach)."""
        body = [x for x in node.items[3:] if any(map(_term_form, _all_forms([x])))]
        for x in filter(_term_form, self.body_copies(body)):
            yield x, self.term_named(x.items[1])

    def terms_that_may_be_absent(self, node: Form) -> None:
        """The type of a term that has an exists-when, and of each term that it holds, includes none
        (Rule term-exists)."""
        marks = self.marked_terms(node)
        absent = self.absent_terms.setdefault(getattr(node.items[1], "decl", None), set())
        todo = [marks.get(n) for x, n in self.term_copies(node) if _label(x) == "exists-when"]
        while todo:
            mark = todo.pop()
            if mark is not None:
                absent.add(mark.name)
                todo += mark.holds
        for name in absent:
            for key, _, _ in self.name_scopes[-1].get(name, ()):
                self.types[key] = union(Obj("term"), NONE)

    def term_forms(self, node: Form) -> None:
        """A formula has at most one form for each term, and a term that holds other terms takes no
        string (Rules terms and term-text). The forms in each copy of a foreach count too."""
        # A foreach may count with a variable of the body, whose type is known only now.
        self.terms_that_may_be_absent(node)
        marks = self.marked_terms(node)
        seen: set = set()
        for x, name in self.term_copies(node):
            label = _label(x)
            if name not in marks:
                self.term_form_fails(
                    f"a {label} in a formula names a term that the string of the formula marks",
                    label,
                    x.items[1],
                )
            if (label, name) in seen:
                self.term_form_fails(f"the term {name} has two {label} forms", label, x)
            seen.add((label, name))
            if label == "exists-when":
                continue
            named = _merged("term")["named"]
            text = next((y for y in x.items[2:] if _label(y) not in named), None)
            shown = self.known(text) if text is not None else None
            if isinstance(shown, str):
                self.can_be_typeset(shown, text)
            if text is not None and name in marks and marks[name].holds:
                self.fail(
                    f"the term {name} holds other terms, so its form takes no string",
                    text,
                    rules=("term-text",),
                )

    def source_in_view(self, node: Form) -> None:
        """Rule listeners-in-views: a listener on a shape is in a canvas, and one on a term is in a
        display of the formula that holds the term."""
        if self.view is None:
            return
        source, view = node.items[1], _label(self.view)
        if (
            _label(node) == "on-click"
            and view == "display"
            and (_label(source) == "as" or self.is_movement_node(source))
        ):
            self.fail(
                "an on-click without a source is written only in the body of a canvas",
                node,
                rules=("listeners-in-views",),
            )
        t = without_none(self.expr(source))
        if not isinstance(t, Obj) or t.kind in MOVEMENT_KINDS:
            return
        if t.kind == "term":
            allowed, place = view == "display", "a display of its formula"
            shown = next((x for x in self.view.items[2:] if not isinstance(x, Form)), None)
            while isinstance(source, Ref) and source.decl in self.let_values:
                source = self.let_values[source.decl]
            owner = source.items[1] if _label(source) == "." else None
            if isinstance(owner, Ref) and isinstance(shown, Ref):
                allowed = allowed and owner.decl == shown.decl
        else:
            allowed, place = view == "canvas", "a canvas"
        if not allowed:
            self.fail(
                f"a listener on a {t.kind} is written only in the body of {place}",
                node,
                rules=("listeners-in-views",),
            )

    def canvas_parts(self, node: Form) -> None:
        """A canvas draws at least one item (Rule contexts), and has all four of x, y, width and
        height or none of them (Rule canvas-view-box)."""
        named = _merged("canvas")["named"]
        given = {_label(x) for x in node.items[2:]} & {"x", "y", "width", "height"}
        if given and len(given) < 4:
            self.fail(
                "a canvas has all four of x, y, width and height, or none of them",
                node,
                rules=("canvas-view-box",),
            )
        for x in node.items[2:]:
            size = self.known(x.items[1]) if _label(x) in ("width", "height") else None
            if _is_plain_number(size) and size <= 0:
                self.fail(
                    f"the {_label(x)} of a canvas is above 0",
                    x.items[1],
                    rules=("canvas-view-box",),
                )
        if not given:
            name = node.items[1]
            self.fitted.add(name.decl if isinstance(name, Def) else self.built_key(node))
        for x in node.items[2:]:
            if _label(x) == "list-of" and len(x.items) == 1:
                self.fail("a canvas draws no list with no items", x, rules=("contexts",))
        if not any(
            isinstance(x, Ref)
            or isinstance(x, Form)
            and _label(x) not in named
            and _label(x) not in LISTENER_HEADS
            and not (_label(x) in ("let", "foreach") and _all_listeners(x))
            for x in node.items[2:]
        ):
            self.fail("a canvas holds at least one item to draw", node, rules=("contexts",))

    def readout_font(self, x: Form) -> None:
        if len(x.items) != 2:
            self.fail("(font F) of a readout takes one font", x, rules=("form-types",))
        self.in_page += 1
        try:
            self.check(self.expr(x.items[1]), Obj("font"), x.items[1], "the font of a readout")
        finally:
            self.in_page -= 1

    def default_value(self, d: Form) -> None:
        """An item (A V) of the (defaults …) of a collection: V is of the type of A on a shape that
        has A as a default attribute (Rules collection-defaults and expected-types)."""
        label = _label(d)
        ts = [self.expr(v) for v in d.items[1:]]
        wanted = {
            spec["value"]
            for kind in SHAPE_ATTRIBUTES
            if "value" in (spec := _merged(kind)["named"].get(label, {}))
        }
        several = [
            [signature_type(a["type"]) for a in spec["args"]]
            for kind in SHAPE_ATTRIBUTES
            if "args" in (spec := _merged(kind)["named"].get(label, {}))
        ]
        argument = f"the argument {label}", "defaults"
        if several:
            for t, expected, v in zip(ts, several[0], d.items[1:], strict=False):
                self.check(t, expected, v, f"the default {label}", argument)
            return
        if len(ts) != 1 or not wanted:
            return
        expected = union(*(signature_type(w) for w in wanted))
        expected = self.unless_checked(expected, d.items[1])
        self.check(ts[0], expected, d.items[1], f"the default {label}", argument)

    def view_value(self, node: Form, kind: str) -> None:
        """A display has its FORMULA and a readout its VALUE (Rules display-signature and
        readout-signature)."""
        named = _merged(kind)["named"]
        body = LISTENER_HEADS | ({"let", "foreach"} if kind == "display" else set())
        values = [
            x
            for x in node.items[2:]
            if not (isinstance(x, Form) and (_label(x) in named or _label(x) in body))
        ]
        for k, x in enumerate(node.items[2:]):
            if _label(x) != "foreach":
                continue
            # The first argument is the value or the formula. A foreach after it holds listeners,
            # and in a display it may also hold formulas.
            held = _let_foreach_items((x,)) if kind == "readout" else ()
            if k == 0 and values or any(_label(y) not in LISTENER_HEADS for y in held):
                self.fail(
                    "a foreach is written only in a body, where it is replaced by its items",
                    x,
                    rules=("body-let-foreach",),
                )
        if not values:
            if kind == "display":
                self.fail("a display takes its formula", node, rules=("display-signature",))
            self.fail("a readout takes its value, a string", node, rules=("readout-signature",))

    def display_kind(self, x: Form) -> None:
        """(kind K) of a display: 'block' or 'inline', known when compiling (Rule
        display-signature)."""
        value = self.known(x.items[1]) if len(x.items) == 2 else None
        if value is NOT_KNOWN:
            self.fail(
                "the kind of a display is known when compiling",
                x,
                rules=("display-signature", "known-when-compiling"),
            )
        if value not in ("block", "inline"):
            self.fail(
                "the kind of a display is 'block' or 'inline'", x, rules=("display-signature",)
            )

    def formula_terms(self, string: Node) -> None:
        """The terms of a formula, for the names built from strings. The resolve step declares
        those of a string literal, and leaves those of any other string to the prove step (Rule
        formula-terms)."""
        if isinstance(string, StrLit):
            for d in list(self.decls.values()):
                if d.kind == "term" and d.pos == string.pos:
                    self.types.setdefault(d.key, Obj("term"))
                    self.name_scopes[-1][d.text] = [(d.key, {}, None)]
            return
        tex = self.known(string)
        for text in re.findall(r"\\term\{([^}]*)\}", tex if isinstance(tex, str) else ""):
            # The kind is not term: the expand step finds the terms of a literal by that kind.
            key = self.new_key(text, "built-term", string.pos)
            self.types[key] = Obj("term")
            self.name_scopes[-1][text] = [(key, {}, None)]

    def zoom(self, node: Form) -> None:
        """(zoom LO HI): two numbers known when compiling, LO above 0 and HI at least LO (Rule
        canvas-pan-and-zoom)."""
        ends = [self.known(x) for x in node.items[1:]]
        if not (
            len(ends) == 2
            and all(_is_plain_number(v) for v in ends)
            and 0 < Fraction(ends[0]) <= Fraction(ends[1])
        ):
            self.fail(
                "a canvas zooms with (zoom LO HI), two numbers known when compiling with"
                " 0 < LO <= HI",
                node,
                rules=("canvas-pan-and-zoom",),
            )

    def let_source(self, x: Node, kind: str, slots: list, k: int) -> bool:
        """Whether a let is the SOURCE of a listener. A let among the positional arguments of a
        form is an expression, and is not replaced by its items (Rule body-let-foreach)."""
        if _label(x) != "let" or kind not in LISTENER_HEADS or holds_guards(x):
            return False
        if k >= len(slots) or slots[k]["name"] != "SOURCE":
            return False
        body = x.items[2:]
        return len(body) == 1 and not self.is_movement_node(body[0])

    def object_items(self, node: Form, kind: str, nullable: bool, sig_start: int) -> None:
        if kind == "on-drag":
            self.drag_target(node)
        if kind in MOVING_LISTENERS:
            self.listener_movement(node, kind)
        if kind == "canvas":
            self.canvas_listeners(node)
        sig = _merged(kind) if kind in SIGNATURES else {"named": {}, "positional": []}
        named, slots = sig["named"], sig["positional"]
        if kind == "text" and not [
            x
            for x in node.items[2:]
            if not (isinstance(x, Form) and (_label(x) in named or _label(x) in ("doc", "like")))
        ]:
            # (text NAME VALUE:string …): the value is required (Rule shape-signatures).
            self.fail("a text takes its value, a string", node, rules=("shape-signatures",))
        if kind in CONTROLS:
            self.required_arguments(node, kind, sig)
        start = sig_start
        k = 0
        seen: set = set()
        body: list = []
        written: list = []
        for x in node.items[start:]:
            label = _label(x)
            if label in named and isinstance(x, Form) and isinstance(x.items[0], Name):
                if label in seen and label not in ("doc",):
                    # Rule named-arguments-once.
                    self.fail(
                        f"the named argument ({label} …) is given twice",
                        x,
                        rules=("named-arguments-once",),
                    )
                seen.add(label)
            if (
                isinstance(x, Def)
                or isinstance(x, NoneLit)
                and k == 0
                and slots
                and slots[0]["name"] == "NAME"
            ):
                k += 1
                continue
            if kind in SELECTS and k < len(slots) and slots[k]["name"] == "OPTIONS":
                if holds_options(x):
                    body.append(x)
                    continue
                if label not in named and label not in ("doc", "like"):
                    self.fail(
                        f"the body of a {kind} holds only options (opt V L) and guards",
                        x,
                        rules=("contexts", "select-options"),
                    )
            if kind in CONTROLS and any(_label(y) == "opt" for y in _body_items(x)):
                self.fail(f"the body of a {kind} holds no options", x, rules=("contexts",))
            effect = False
            if label in ("let", "foreach") and kind in WRITERS and not holds_guards(x):
                slot = slots[min(k, len(slots) - 1)] if slots else None
                if slot is not None and slot["name"] == "CONDITIONS":
                    self.not_a_guard(x)
                # A let in the place of the effect is an expression, whose value is the effect.
                effect = label == "let" and slot is not None and slot["name"] == "EFFECT"
            elif label == "let" and kind not in WRITERS and k < len(slots):
                # And so is one in the place of any other argument, as the VALUE of a readout.
                taken = slots[k]["type"] or ""
                effect = slots[k]["mult"] not in ("*", "+") and "movement" not in taken
            if label in ("let", "foreach") and kind in WRITERS and holds_guards(x):
                # Each guard of a let or a foreach is proved as a guard written by hand, so that
                # the writer step finds what each name in it names (Rule body-let-foreach).
                for y in self.body_copies([x]):
                    self.check(self.guard_type(y, self.expr(y)), BOOL, y, "a guard")
            elif (
                label not in ("let", "foreach")
                and isinstance(x, Form)
                and self.is_declaration(x)
                and not effect
            ):
                views = kind in ("canvas", "readout", "display", "text")
                declared = views and label not in LISTENER_HEADS
                if (
                    (kind in WRITERS or declared)
                    and label != "as"
                    and (self.item_kind(x) is not None or self.left_template_key(x) is not None)
                ):
                    self.fail(f"the body of a {kind} holds no declaration", x, rules=("contexts",))
                self.item(x)
            elif (
                label in ("let", "foreach")
                and not effect
                and not self.let_source(x, kind, slots, k)
            ):
                saved, self.holds_values = self.holds_values, kind not in HOLD_DECLARATIONS
                self.item(x)
                self.holds_values = saved
            elif label in SIGNATURES and label not in named and label in LISTENER_HEADS:
                # A listener in the body of a view, which has no name.
                self.object(x, label)
            elif label == "term" and kind == "formula":
                self.object(x, "term")
            elif label == "exists-when":
                self.exists_when(x)
            elif label == "defaults" and kind == "formula":
                term = _merged("term")["named"]
                if len(x.items) < 2:
                    self.fail(
                        "a (defaults …) holds at least one item", x, rules=("formula-defaults",)
                    )
                for d in x.items[1:]:
                    if _label(d) not in term:
                        self.fail(f"{_label(d)} is not an argument of a term", d, rules=("terms",))
                    expected = signature_type(term[_label(d)].get("value"))
                    self.check(
                        self.expr(d.items[1]),
                        expected,
                        d.items[1],
                        f"the default {_label(d)}",
                        (f"the argument {_label(d)}", "defaults"),
                    )
            elif label == "clip" and len(x.items) == 2:
                shape = x.items[1]
                if isinstance(shape, NoneLit):
                    # (clip none) is the default: no clip (Rule collection-signatures).
                    continue
                if _label(shape) not in CLIP_KINDS:
                    self.fail(
                        "the shape of a clip is a circle, a rect, an ellipse, a triangle, a polygon"
                        " or a ring",
                        shape,
                        rules=("clips",),
                    )
                self.always_there[id(shape)] = shape
                self.item(shape)
                if (
                    isinstance(shape, Form)
                    and len(shape.items) > 1
                    and isinstance(shape.items[1], Def)
                ):
                    self.clips.add(shape.items[1].decl)
            elif label == "defaults" and kind in ("group", "row", "column", "scene"):
                from mathterpiece.middle.lower import ANY_DEFAULT

                if len(x.items) < 2 and _label(node) in ("group", "row", "column"):
                    self.fail(
                        "a (defaults …) holds at least one item",
                        x,
                        rules=("collection-signatures",),
                    )
                for d in x.items[1:]:
                    if _label(d) not in ANY_DEFAULT:
                        self.fail(
                            f"{_label(d)} is a default attribute of no kind of shape",
                            d,
                            rules=("default-attributes",),
                        )
                    self.default_value(d)
            elif label in named and isinstance(x.items[0], Name) and "args" in named[label]:
                # A named argument that takes several values, as (dash LENGTHS OFFSET).
                arg_specs = named[label]["args"]
                values = x.items[1:]
                needed = sum(1 for a in arg_specs if a["mult"] in ("", "+"))
                most = None if any(a["mult"] in ("+", "*") for a in arg_specs) else len(arg_specs)
                if len(values) < needed or most is not None and len(values) > most:
                    self.fail(
                        f"({label} …) takes at least {needed} values",
                        x,
                        rules=("shape-signatures",),
                    )
                for k, v in enumerate(values):
                    # The values past the last spec are more of the last one, as LABELS:string+.
                    a = arg_specs[min(k, len(arg_specs) - 1)]
                    expected = signature_type(a["type"])
                    t = self.expr(v)
                    expected = union(expected, NONE) if nullable else expected
                    self.check_argument(node, label, t, self.unless_checked(expected, v), v)
                if kind == "play" and label in KNOWN_OF_A_PLAY:
                    self.known_of_a_play(x, label)
            elif label in named and isinstance(x.items[0], Name):
                spec = named[label]
                if kind in CONTROLS and len(x.items) != 2:
                    self.wrong_control(f"({label} …) holds one value", x, kind)
                if kind in WRITERS and label != "as" and len(x.items) != 2:
                    self.one_value(x, kind, label)
                values = [self.expr(v) for v in x.items[1:]]
                if kind == "play" and label in KNOWN_OF_A_PLAY:
                    self.known_of_a_play(x, label)
                if kind == "bezier" and label == "controls" and values:
                    # A bezier has one control or two, a number known when compiling (Rule
                    # shape-kinds).
                    n = without_none(values[0])
                    if not isinstance(n, ListT) or n.length not in (1, 2):
                        self.fail(
                            "a bezier has one control or two, a number known when compiling",
                            x,
                            rules=("shape-signatures",),
                        )
                expected = signature_type(spec.get("value")) if "value" in spec else UNKNOWN
                if values and not _has_letter(expected):
                    # An attribute of a shape declared H|none may break its conditions: the
                    # shape is then none (Rule none-only-where-allowed). A free one never does.
                    if nullable and _label(x.items[1]) != "free":
                        expected = union(expected, NONE)
                    expected = self.unless_checked(expected, x.items[1])
                    self.check_argument(node, label, values[0], expected, x.items[1])
                if label == "priority" and not self.compile_time(x.items[1]):
                    # The .mtpc holds the int of a priority (Rule mtpc-writers).
                    self.fail(
                        "the priority of a writer is known when compiling",
                        x.items[1],
                        rules=("priorities", "known-when-compiling"),
                    )
                if kind in TRACKS and label in ("step", "ticks") and values:
                    self.above_0(x.items[1], values[0], label, kind)
            else:
                if slots and k >= len(slots):
                    self.fail(
                        f"a {kind} takes no more arguments with no label",
                        x,
                        rules=("form-template",),
                    )
                slot = slots[min(k, len(slots) - 1)] if slots else None
                if slot is not None and slot["name"] in ("TARGET", "LOW", "HIGH"):
                    if isinstance(x, NoneLit):
                        self.fail(
                            f"a {kind} writes to a container, and none is no container",
                            x,
                            rules=("writable-targets",),
                        )
                    for y in self.in_copies(x, x):
                        written.append((self.control_target(y, slot, kind), y))
                    k += 1
                    continue
                if kind in WRITERS and slot is not None and slot["name"] == "CONDITIONS":
                    if not holds_guards(x):
                        self.not_a_guard(x)
                if kind in HOLD_DECLARATIONS and not (kind == "formula" and k == 1):
                    if not self.has_no_name(x):
                        self.fail(
                            f"an item of a {kind} declares something",
                            x,
                            rules=("contexts",),
                        )
                    self.item(x)
                    continue
                t = self.expr(x)
                if kind in WRITERS and slot is not None and slot["name"] == "CONDITIONS":
                    t = self.guard_type(x, t)
                while (
                    slot is not None
                    and slot["mult"] == "?"
                    and k + 1 < len(slots)
                    and _is_movement_type(without_none(t))
                ):
                    # An optional argument left out, such as the source of an on-pointermove.
                    k += 1
                    slot = slots[k]
                if slot is not None and slot["name"] == "LISTENERS":
                    msg = f"after its {slots[1]['name']}, a {kind} holds only listeners"
                    if kind == "display":
                        self.fail(msg, x, rules=("display-signature",))
                    self.fail(msg, x, rules=("readout-signature",))
                if slot is not None and slot["name"] == "SOURCE":
                    self.no_drawn_name(x, "the SOURCE of a writer")
                    if not self.compile_time(x):
                        self.fail(
                            f"the source of an {kind} is known when compiling",
                            x,
                            rules=("listener-signatures",),
                        )
                    # A listener on a shape that may not exist hears nothing while it does not.
                    t = without_none(t)
                if slot is not None and slot["name"] == "EFFECT":
                    template = self.templates.get(x.decl) if isinstance(x, Ref) else None
                    if template is not None and _label(template) == "animation":
                        self.fail(
                            f"{x.text} is an animation, and not a movement: write ({x.text} …)",
                            x,
                            rules=("movement-names",),
                        )
                    effect = _strip(t)
                    name = x.items[0] if isinstance(x, Form) else x
                    built = (
                        effect == UNKNOWN
                        and id(name) in self.left_ids
                        and not any(
                            self.decls[k].kind in ("motif", "variant")
                            for k in self.keys_named(name.parts[0])
                        )
                    )
                    if not _is_movement_type(effect) and not built:
                        self.fail(
                            f"the effect of a {kind} is a movement, not {effect}",
                            x,
                            rules=("mover-signatures",),
                        )
                if slot is not None and slot["name"] != "NAME":
                    expected = signature_type(slot["type"])
                    if kind == "canvas" and slot["name"] == "ITEMS":
                        # The listeners in the type of ITEMS are heads, not types, so the
                        # expressions of the body are checked against the types alone (Rule
                        # canvas-signature).
                        expected = signature_type(DRAWN_BY_A_CANVAS)
                    if nullable:
                        # The shape is none while an argument of it is (Rule
                        # none-only-where-allowed).
                        expected = union(expected, NONE)
                    # The N of a term names a term that may not exist, and does not read it (Rule
                    # term-exists).
                    names = kind == "term" and slot["name"] == "N"
                    if (
                        not names
                        and not _has_letter(expected)
                        and not (
                            isinstance(expected, Obj)
                            and expected.kind in ("movement", "movement-group")
                        )
                    ):
                        self.check_argument(node, slot["name"], t, expected, x)
                if slot is not None and slot["mult"] not in ("*", "+"):
                    k += 1
        if kind in SELECTS:
            self.select(node, kind, body, written)
        if kind in CONTROLS:
            self.whole_step(node, kind, written)

    def known_of_a_play(self, x: Form, label: str) -> None:
        """The buttons, the rest and the labels of a play are known when compiling."""
        for v in x.items[1:]:
            if self.compile_time(v):
                continue
            msg = f"the {label} of a play must be known when compiling"
            if label == "buttons":
                self.fail(msg, v, rules=("mover-signatures",))
            if label == "rest":
                self.fail(msg, v, rules=("play-rest",))
            self.fail(msg, v, rules=("play-labels",))

    def required_arguments(self, node: Form, kind: str, sig: dict) -> None:
        """A control has each argument without a default in its signature (Rules jumper-signatures
        and mover-signatures)."""
        named, slots = sig["named"], sig["positional"]
        items = node.items[2:]
        missing = [
            f"({label} …)"
            for label, spec in named.items()
            if "args" not in spec
            and "default" not in spec
            and not any(_label(x) == label and len(x.items) > 1 for x in items)
        ]
        given = [
            x
            for x in items
            if not (
                _label(x) in named
                or _label(x) in ("doc", "opt")
                or holds_guards(x)
                or (kind in SELECTS and holds_options(x))
            )
        ]
        # The first slot is the name.
        needed = [slot["name"] for slot in slots[1:] if slot["mult"] == ""]
        missing += needed[len(given) :]
        if missing:
            self.wrong_control(f"a {kind} takes {missing[0]}", node, kind)

    def one_value(self, node: Form, kind: str, label: str) -> None:
        """A named argument of a listener that does not hold exactly one value, with the rule
        that gives that argument."""
        msg = f"({label} …) holds one value"
        if label in ("stop-propagation", "tap-to-move"):
            self.fail(msg, node, rules=("listener-signatures",))
        if kind in ("on-show", "on-hide"):
            self.fail(msg, node, rules=("view-listener-signatures",))
        if kind in ("on-view", "on-ready", "on-live", "on-quiet"):
            self.fail(msg, node, rules=("view-listener-arguments",))
        self.fail(msg, node, rules=("listener-arguments",))

    def not_a_guard(self, node: Node) -> None:
        """An item of the body of a writer that is not a guard (Rule writer-guards)."""
        self.fail(
            "a guard is a comparison (OP A B), OP one of <, <=, > and >=",
            node,
            rules=("writer-guards",),
        )

    def guard_type(self, x: Node, t: Type) -> Type:
        """The type of a guard (OP A B), whose type t has none only from A. A means the container,
        so a copy or a shape that may be none does not make the guard none (Rule
        what-a-name-means)."""
        if _label(x) in ("let", "foreach") or not holds_guards(x) or not has_none(t):
            return t
        a, b = x.items[1], x.items[2]
        if has_none(self.expr(b)):
            return t
        if has_none(self.container_type(a)) and not self.list_item(a):
            return t
        return without_none(t)

    def list_item(self, x: Node) -> bool:
        """Whether x is an item of a list. An item of a list is not a container, so the writer step
        rejects a guard that compares one (Rule writer-guards), and the guard is not reported here
        as one that may be none."""
        if _label(x) != "." or len(x.items) != 3:
            return False
        whole = self.container_type(x.items[1])
        while isinstance(whole, (Refined, NoRange)):
            whole = whole.base
        return isinstance(whole, ListT)

    def wrong_control(self, msg: str, node: Node, kind: str) -> None:
        if kind in JUMPERS:
            self.fail(msg, node, rules=("jumper-signatures",))
        self.fail(msg, node, rules=("mover-signatures",))

    def above_0(self, node: Node, t: Type, label: str, kind: str) -> None:
        """A step or a ticks that is 0 or below is a compile error (Rule slider-and-dial). The
        prover proves that it is above 0 as it proves any condition (Rule constraint-proof)."""
        above = signature_type("(real (> 0))")
        if self.meets(t, above, self.known(node)) or self.meets_in_each_copy(above, node):
            return
        self.fail(
            f"the {label} of a {kind} must be above 0, and the compiler cannot prove that it is"
            + _range_in_words(t)
            + ": give the variables in it conditions such as (> 0)",
            node,
            rules=("slider-and-dial",),
        )

    def whole_step(self, node: Form, kind: str, written: list) -> None:
        """A step of a control with a target that is an int is a whole number, since the target
        could hold no other stop (Rules slider-and-dial and number-field)."""
        step = next((x for x in node.items[1:] if _label(x) == "step"), None)
        size = self.known(step.items[1]) if step is not None else None
        if not _is_plain_number(size) or size == int(size):
            return
        targets = [_strip(without_none(t)) for t, _ in written]
        if any(_number(t.base if isinstance(t, Modular) else t) == 0 for t in targets):
            self.fail(
                f"the target of the {kind} is an int, so its step is a whole number",
                step.items[1],
                rules=("slider-and-dial", "number-field"),
            )

    def select(self, node: Form, kind: str, body: list, written: list) -> None:
        """The options and the guards of a select or a multi-select. written holds the types that
        an option must have, each with the target that has it (Rules jumper-signatures and
        select-options)."""
        options = 0
        for x in self.option_copies(body):
            if _label(x) != "opt":
                self.check(self.guard_type(x, self.expr(x)), BOOL, x, "a guard")
                continue
            options += 1
            if len(x.items) not in (2, 3):
                self.fail(
                    "an option is (opt V L), a value with an optional label",
                    x,
                    rules=("select-options",),
                )
            for t, target in written:
                self.option_part(x.items[1], _without_conditions(t), "the value of an option")
                msg = self.known_write(x.items[1], t, target, items=kind == "multi-select")
                if msg is not None:
                    self.fail(msg, x.items[1], rules=("select-options", "written-values"))
            for label in x.items[2:]:
                self.option_part(label, STRING, "the label of an option")
        if not options or self.a_copy_has_no_options(body):
            self.fail(
                f"a {kind} has one option or more, (opt V L)", node, rules=("jumper-signatures",)
            )

    def a_copy_has_no_options(self, body: list) -> bool:
        """Whether a select has no options in one of the copies of the foreach forms around it,
        whose names the counts of its own foreach forms read."""
        own = [f for x in body for f in _walk_nodes(x) if _label(f) == "foreach"]
        around = [
            f for f in self.loops_read([f.items[2] for f in own]) if all(f is not g for g in own)
        ]
        return bool(around) and any(
            all(_label(x) != "opt" for x in self.option_copies(body, values))
            for values in self.loop_copies(around, {})
        )

    def option_copies(
        self, body: list, values: dict | None = None, copies: list | None = None
    ) -> list[Node]:
        """The options and the guards of a select, once each let and foreach is replaced. copies
        is as for body_copies."""
        out: list[Node] = []
        for x in body:
            out += self.body_copies([x], not holds_guards(x), values, copies)
        return out

    def option_part(self, node: Node, expected: Type, what: str) -> None:
        t = self.expr(node)
        try:
            self.check(t, expected, node, what)
        except CompileError as e:
            self.fail(e.msg, node, rules=("select-options",))

    def control_target(self, x: Node, slot: dict, kind: str) -> Type:
        """Checks what a control writes to, and gives the type of the values that the reader
        chooses: that of the target, and for a multi-select that of its items."""
        t = self.container_type(x)
        self.no_drawn_name(x, f"the {slot['name']} of a writer")
        if slot["name"] in ("TARGET", "LOW", "HIGH"):
            if self.is_spread(x) and isinstance(_strip(without_none(t)), ListT):
                # A control that writes to a spread writes to each member (Rule spreads).
                t = self.written_type(x, without_none(t))
        if slot["type"] == "modular":
            # Every modular type is meant, and no type is the union of them all.
            if t != UNKNOWN and not isinstance(_strip(t), Modular):
                self.fail(
                    f"the target of a dial is of type {t}, where a modular type is expected",
                    x,
                    rules=("jumper-signatures",),
                )
            return t
        if slot["type"] is None:
            # A select writes to a container of any type (Rule jumper-signatures).
            core = _strip(without_none(t))
            variable = isinstance(x, Ref) and self.decls[x.decl].kind == "variable"
            if isinstance(core, Obj) and not variable:
                self.fail(
                    f"the target of a select is a container, not a {core.kind}",
                    x,
                    rules=("jumper-signatures",),
                )
            if kind == "multi-select" and t != UNKNOWN:
                if not isinstance(_strip(t), ListT):
                    self.fail(
                        f"the target of a multi-select is a list, not of type {t}",
                        x,
                        rules=("jumper-signatures",),
                    )
                core = t
                while isinstance(core, (Refined, NoRange)):
                    core = core.base
                return core.item
            return t
        expected = signature_type(slot["type"])
        if not _has_letter(expected):
            self.check(t, expected, x, f"the argument {slot['name']}")
        return t

    def container_type(self, x: Node) -> Type:
        """The type of the container that a target names. A target means the container, not a read
        of it, so a shape or a copy that may be none does not put none in its type (Rule
        what-a-name-means)."""
        t = self.expr(x)
        t = self.declared_reads.get(id(x), (x, t))[1]
        if not has_none(t):
            return t
        seen = self.keys_read.get(id(x))
        if seen is not None and seen[0] is x:
            return union(*(self.types.get(k, UNKNOWN) for k in seen[1]))
        if _label(x) == "." and len(x.items) == 3 and isinstance(x.items[2], IntLit):
            # An item of a list whose length may change: the page makes no write when the list
            # has no such item (Rule writable-targets), so the container holds an item.
            whole = self.container_type(x.items[1])
            while isinstance(whole, (Refined, NoRange)):
                whole = whole.base
            if isinstance(whole, ListT):
                return whole.item
        if _label(x) == "." and len(x.items) == 3 and has_none(self.expr(x.items[1])):
            whole = self.container_type(x.items[1])
            if whole == POINT:
                # The x and the y of the position of a shape that may be none.
                return without_none(t)
            if isinstance(x.items[2], StrLit):
                held = self.attribute_of(whole, x.items[2].value)
                return held if held is not None and not has_none(held) else t
        return t

    def held_object(self, t: Type, node: Form) -> None:
        """The type of a (var N T X), which holds an object."""
        if _holds_function(t):
            # Rule function-types: no variable holds a function.
            self.fail("no variable holds a function", node, rules=("function-types",))
        members = _members(without_none(t))
        if t != UNKNOWN and not all(isinstance(_strip(m), Obj) for m in members):
            # Rule variables: a variable of a type of primitives is declared with its type as the
            # head.
            name = getattr(node.items[1], "text", "N")
            self.fail(
                f"a var holds an object: write ({_strip(t)} {name} …)",
                node,
                rules=("variables",),
            )

    def variable(self, node: Form) -> None:
        values = [x for x in node.items[2:] if not _is_condition(x)]
        conditions = self.body_copies(x for x in node.items[2:] if x not in values)
        declared = self.type_in_copies(node, conditions)
        name = node.items[1]
        if _label(node.items[0]) == "var-type":
            self.held_object(declared, node)
        if declared == NONE:
            self.fail(
                "none is the type of an expression only: declare T|none",
                node.items[0],
                rules=("the-types",),
            )
        if not values and not _has_default(declared):
            self.fail(
                f"the type {declared} has no default value, so the variable needs one",
                node,
                rules=("type-values",),
            )
        if (
            self.in_motif
            and not any(_label(c) == "const" for c in conditions)
            and (not values or _label(values[0]) == "free" or not self.reads_container(values[0]))
        ):
            self.fail(
                "a variable in the body of a motif is never free: write const@X, or make it a"
                " parameter of the motif",
                node,
                rules=("contexts",),
            )
        bare_list = isinstance(_strip(declared), ListT) and _strip(declared).item == UNKNOWN
        if bare_list and not values:
            # Rule type-forms: list with no item type takes the type of its value.
            self.fail(
                "list with no item type takes the type of its value, and has none",
                node,
                rules=("variables",),
            )
        if values:
            label = _label(values[0])
            if label in ("rounds", "defaults", "doc", "opt", "seed") or (
                label == "as" and len(values[0].items) != 3
            ):
                self.fail(f"({label} …) is no expression", values[0], rules=("contexts",))
            value = self.expr(values[0])
            if bare_list:
                given = declared
                if (
                    not isinstance(without_none(value), ListT)
                    or without_none(value).item == UNKNOWN
                ):
                    self.fail(
                        "list with no item type takes the type of its value",
                        values[0],
                        rules=("variables",),
                    )
                if without_none(value).item == NONE:
                    self.fail(
                        "an empty list needs its type: write list[T]",
                        values[0],
                        rules=("form-types",),
                    )
                declared = value
                if isinstance(given, Refined):
                    # The conditions written after the name hold for the list too.
                    declared = self.refined(ListT(without_none(value).item, None), conditions)
            if (
                declared != UNKNOWN
                and not has_none(declared)
                and isinstance(values[0], Form)
                and self.known(values[0]) is None
            ):
                self.fail(
                    "the value evaluates to none, and the type of the variable holds no none",
                    values[0],
                    rules=("none-for-known-arguments", "form-types"),
                )
            if _holds_function(declared) or _holds_function(self.type_of_node(values[0])):
                # Rule function-types: no variable holds a function, also not in a list that is a
                # value of an interface.
                self.fail("no variable holds a function", node, rules=("function-types",))
            # A variable whose expression reads no other variable is free (Rule variables).
            free = self.starts_free(values[0])
            const = any(_label(c) == "const" for c in conditions)
            if const and self.only_names_objects(values[0]):
                self.const_objects[name.decl] = values[0]
            if const or not free:
                self.variable_values[name.decl] = values[0]
            if const:
                self.const_variables.add(name.decl)
            if not const and not free:
                # A bound variable is known when its expression is (Rule known-when-compiling).
                v = self.known(values[0])
                if v is not NOT_KNOWN and _modular_ends(declared) is None:
                    self.values[name.decl] = v
            if const:
                v = self.known(values[0])
                ends = _modular_ends(declared)
                if v is not NOT_KNOWN and ends is not None:
                    # Rule modular-types: the container brings the number into its interval.
                    from mathterpiece.middle.evaluate import wrap

                    v = wrap(v, *ends)
                if v is not NOT_KNOWN:
                    v = held(v, declared)
                    self.values[name.decl] = v
                    if isinstance(declared, ListT) and isinstance(v, list):
                        # A list known when compiling has the known length of its value.
                        declared = ListT(declared.item, len(v))
            expected = self.unless_checked(declared, values[0])
            if has_none(value) and not has_none(expected) and value != NONE:
                # A variable whose name is built from a string has no plain name here.
                shown = getattr(name, "text", "this variable")
                self.fail(
                    f"{shown} may be none: give it a default with (or? value default), or"
                    f" declare it {_strip(declared)}|none",
                    values[0],
                    rules=("form-types",),
                )
            self.check(value, expected, values[0], "the value of a variable")
            if (
                (not free or const)
                and isinstance(declared, ListT)
                and isinstance(value, ListT)
                and _rng(value.item) is not None
                and _number(without_none(declared.item)) in (0, 1, 2)
            ):
                # The items of a bound list take the range of the items of its value too.
                want = _rng(declared.item)
                item = _ranged(_strip(without_none(declared.item)), rg.meet(_rng(value.item), want))
                item = union(item, NONE) if has_none(declared.item) else item
                declared = ListT(item, value.length if declared.length is None else declared.length)
            elif (not free or const) and isinstance(declared, ListT) and isinstance(value, ListT):
                # A bound or const list has the known lengths of its expression (Rule
                # known-lengths).
                declared = _with_lengths(declared, value)
            if (not free or const) and _number(without_none(declared)) in (0, 1, 2):
                # A bound or const container: the range of its expression and of its declared
                # type (Rule range-rules).
                have, want = _rng(value), _rng(declared)
                base_type = _strip(without_none(declared))
                known = self.values.get(name.decl)
                if const and _is_plain_number(known):
                    # A const container whose value is known when compiling has that value as
                    # its range.
                    have = (known, known)
                if have is None:
                    declared = (
                        NoRange(base_type)
                        if not has_none(declared)
                        else union(NoRange(base_type), NONE)
                    )
                elif want is not None:
                    ranged = _ranged(base_type, rg.meet(have, want))
                    declared = union(ranged, NONE) if has_none(declared) else ranged
        self.types[name.decl] = declared

    def no_free_variable(self, form: Node, stem: str) -> None:
        """A file to import holds no free variable but a seed (Rule import-file-holds)."""
        if _label(form) in ("let", "foreach"):
            for x in form.items[2 if _label(form) == "let" else 3 :]:
                self.no_free_variable(x, stem)
            return
        if not isinstance(form, Form) or _label(form) in ("import", "doc"):
            return
        kind = self.declaration_kind(form)
        built = len(form.items) > 1 and _label(form.items[1]) == "name"
        if kind is None and built:
            kind = "variable" if self.is_type_node(form.items[0]) else "shape"
        if kind in (None, "shape"):
            self.fail(
                f"{stem}.mtp holds a form that a file to import may not hold",
                form,
                rules=("import-file-holds",),
            )
        if kind != "variable":
            return
        values = [x for x in form.items[2:] if not _is_condition(x) and _label(x) != "doc"]
        const = any(_label(x) == "const" for x in form.items[2:])
        if const or _is_seed_type(form, self.seed_types):
            return
        if not values or self.starts_free(values[0]):
            self.fail(
                f"{stem}.mtp declares a free variable, which a file to import may not hold",
                form,
                rules=("import-file-holds",),
            )

    def starts_free(self, value: Node) -> bool:
        """Whether a variable with this value, not written const@X, is free (Rule variables)."""
        return (
            isinstance(value, (IntLit, RatioLit, RealLit))
            or _label(value) == "free"
            or not self.reads_container(value)
            or self.only_names_objects(value)
        )

    def reads_container(
        self, node: Node, seen: set[int] | None = None, params: bool = False
    ) -> bool:
        """Whether an expression reads a container or a built-in constant, also through the body
        of a function, a let name or the name of a foreach, so that a variable with it is bound or
        const (Rule variables). With params, a parameter counts as a container too, as it does in a
        rec that a function makes. seen holds the names already looked at, each of which reads no
        container or is being looked at."""
        seen = set() if seen is None else seen
        own = _parameters_of_fns(node)
        for x in _walk_nodes(node):
            if isinstance(x, Name) and id(x) in self.left_ids:
                # A name that is built from a string elsewhere.
                named = (Ref(x.parts[0], k, x.pos) for k in self.keys_named(x.parts[0]))
                if any(_reads_container(r, self.decls) for r in named):
                    return True
            if not isinstance(x, Ref) or x.decl in seen or x.decl in own:
                continue
            d = self.decls.get(x.decl)
            inner = None
            if d is not None and d.kind == "builtin" and x.text in KNOWN_CONSTANTS:
                return True
            if x.decl in self.bodies:
                inner = self.bodies[x.decl][1]
            elif x.decl in self.let_values:
                inner = self.let_values[x.decl]
            elif x.decl in self.foreach_of:
                # The name stands for an item of the list, and over a count for a number (Rules
                # foreach-count and foreach-copies).
                over = self.foreach_of[x.decl].items[2]
                inner = None if _number(self.type_of_node(over)) == 0 else over
            elif d is not None and d.kind == "binding":
                if params or x.decl in self.motif_params:
                    return True
            elif _reads_container(x, self.decls):
                return True
            if inner is not None:
                seen.add(x.decl)
                if self.reads_container(inner, seen, params):
                    return True
        return False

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
        if len(body) > 1:
            # Rule contexts: the body of a func is one expression.
            self.fail("the body of a func is one expression", body[1], rules=("contexts",))
        if isinstance(name, Def) and body and declared is None:
            if any(isinstance(x, Ref) and x.decl == name.decl for x in _walk_nodes(body[0])):
                # Rule function-result-type.
                self.fail(
                    "a function that calls itself must declare its result type",
                    node,
                    rules=("function-result-type",),
                )
        if isinstance(name, Def) and body:
            from mathterpiece.middle.lower import _default_value, _param_defaults

            keys = [p.items[1].decl if isinstance(p, Form) else p.decl for p in params.items]
            self.bodies[name.decl] = (keys, body[0], declared)
            self.with_default |= set(_param_defaults(params.items))
            self.calling.add(name.decl)
            if len(self.bodies) > CALL_DEPTH or any(
                isinstance(x, Ref) and (x.decl == name.decl or x.decl in self.deep)
                for x in _walk_nodes(body[0])
            ):
                self.deep.add(name.decl)
            # A call known when compiling is known in the prove step too (Rule
            # check-bodies-once), so the prover evaluates calls of the function.
            evaluator = self.the_evaluator()
            evaluator.functions[name.decl] = (keys, body[0])
            evaluator.defaults[name.decl] = {
                **{k: ("value", _default_value(self.types.get(k, UNKNOWN))) for k in keys},
                **_param_defaults(params.items),
            }
        # A call in the body of a recursive function is a part of the calls from outside (Rule
        # call-depth-proof).
        self.in_recursive = isinstance(name, Def) and any(
            isinstance(x, Ref) and x.decl == name.decl for b in body for x in _walk_nodes(b)
        )
        if self.in_recursive and _is_movement_type(without_none(declared)):
            # The duration of a movement is known when compiling (Rule known-durations), so each
            # call lasts as long as one that makes no other call of the function.
            last = self.without_calls(body[0], name.decl)
            v = NOT_KNOWN if last is None else self.known(last)
            if isinstance(v, tuple) and v[:1] == ("movement",):
                evaluator.lasting[name.decl] = v
        try:
            result = self.expr(body[0]) if body else UNKNOWN
            if body and declared is None:
                self.has_items(result, body[0])
        finally:
            self.in_recursive = False
        if isinstance(name, Def):
            self.the_evaluator().lasting.pop(name.decl, None)
            self.calling.discard(name.decl)
            if body and _is_movement_type(without_none(declared or result)):
                self.movement_functions[name.decl] = node
                if any(isinstance(x, Ref) and x.decl == name.decl for x in _walk_nodes(body[0])):
                    from mathterpiece.middle.copies import lasts

                    evaluator.lasting[name.decl] = partial(
                        lasts, evaluator, self.without_calls, name.decl
                    )
                else:
                    evaluator.moving.add(name.decl)
        if _holds_function(result) or declared is not None and _holds_function(declared):
            # Rule function-values: a function is passed and called, and no result holds one.
            self.fail(
                "the result of a function holds no function",
                body[0] if body else node,
                rules=("function-types",),
            )
        if declared is not None:
            # A body that may break the conditions of a result type that includes none makes a
            # call none there (Rule unproved-conditions).
            expected = self.unless_checked(declared, body[0]) if body else declared
            self.check(result, expected, body[0] if body else node, "the body of a function")
            if isinstance(name, Def) and has_none(declared):
                self.the_evaluator().results[name.decl] = without_none(declared)
                self.the_evaluator().calls.clear()
            if isinstance(name, Def) and (ends := _modular_ends(declared)) is not None:
                self.the_evaluator().result_ends[name.decl] = ends
                self.the_evaluator().calls.clear()
        elif isinstance(name, Def):
            self.types[name.decl] = FuncT(tuple(param_types), result)

    def without_calls(self, node: Node, key: int, known=None) -> Node | None:
        """An expression with each if in it replaced by one of its branches, which calls the
        function key nowhere, or None when there is no such branch. known gives the value of a
        test, or NOT_KNOWN."""
        if not isinstance(node, Form):
            return None if isinstance(node, Ref) and node.decl == key else node
        if _label(node) == "if" and len(node.items) == 4:
            test = (known or self.known)(node.items[1])
            taken = [x for x, t in zip(node.items[2:], (False, True), strict=True) if test is not t]
            found = (self.without_calls(x, key, known) for x in taken)
            return next((x for x in found if x is not None), None)
        items = [self.without_calls(x, key, known) for x in node.items]
        return None if None in items else Form(tuple(items), node.pos)

    def expected_function(self, x: Node, want: Type) -> None:
        """Gives each parameter of fn that is a bare name the type that it has in the function
        type expected (Rule parameters)."""
        want = without_none(want)
        if isinstance(want, FuncT) and want.params is not None:
            for f in filter(_untyped, _fns(x)):
                self.hints_seen[id(f)] = list(want.params)

    def with_hint(self, node: Node, hints: list, over_items: bool = False) -> Type:
        """The type of a value passed as a function, whose parameters are passed the types given."""
        for f in _fns(node):
            if over_items or _untyped(f):
                self.hints_seen[id(f)] = hints
            if self.depths is not None:
                self.depths.passed.add(id(f))
        t = self.expr(node)
        if isinstance(node, Ref) or is_fn(node) and self.depths is None:
            self.depth_proof(node, hints, (), node)
        return t

    def depth_proof(self, f: Node, types: list, args, call: Node) -> None:
        """Rule call-depth-proof, for a call of the function f with arguments of the types given."""
        if self.depths is not None:
            self.depths.call(f, types, args)
            return
        if self.in_recursive or not any(
            isinstance(x, Ref) and x.decl in self.deep for x in (f, *_walk_nodes(call))
        ):
            return
        known = self.known(call) is not NOT_KNOWN and f is not call
        result = getattr(self.types.get(getattr(f, "decl", None)), "result", None)
        moves = result is not None and _is_movement_type(without_none(result))
        # The value of a movement is its duration, which may be known without the arguments.
        known = known and (not moves or self.all_known(call.items[1:]))
        if known and not moves:
            return
        depth = greatest_depth(self, CALL_DEPTH, f, types, args)
        if moves and depth is not None and getattr(f, "decl", None) in self.bodies:
            self.depth_at[call.pos] = max(depth, self.depth_at.get(call.pos, 0))
        if depth is None and not known:
            self.fail(
                f"this call may start a chain of more than {CALL_DEPTH} calls: give its arguments"
                " conditions that end the chain sooner",
                call,
                rules=("call-depth-proof",),
            )

    def all_known(self, nodes) -> bool:
        """Whether the value of each expression is known, also when it is an object."""
        from mathterpiece.middle.evaluate import NotKnown, TooDeep

        try:
            for x in nodes:
                self.the_evaluator().evaluate(x, self.values)
        except (NotKnown, TooDeep, BadColor, TypeError, ValueError, AttributeError, IndexError):
            return False
        return True

    def with_range(self, declared: Type | None, given: Type) -> Type:
        """The type of a parameter for one argument: its own, with the range of the argument."""
        if declared is None or given == UNKNOWN:
            return given if declared is None else declared
        a, b = without_none(given), without_none(declared)
        ra, rb = _rng(a), _rng(b)
        if ra is not None and rb is not None and _number(b) is not None:
            return _ranged(_strip(b), rg.meet(ra, rb))
        return a if subtype(a, b) else declared

    def hint_for(self, k: int) -> Type | None:
        """The type of the value that parameter k of an fn is passed (Rule
        list-function-parameter-ranges)."""
        if not self.in_fn or self.fn_hint is None:
            return None
        return self.fn_hint[k] if k < len(self.fn_hint) else None

    def params(self, params: Node) -> list[Type]:
        out = []
        self.written = []
        for p in getattr(params, "items", ()):
            hint = self.hint_for(len(out))
            if isinstance(p, Def):
                if hint is None and (not self.in_fn or self.fn_hint is None):
                    self.fail(
                        "a parameter of a fn may be a bare name only where a function is expected",
                        p,
                        rules=("parameters",),
                    )
                # A parameter past those of the expected type is an error of the number of them.
                t = hint if hint is not None else UNKNOWN
                self.types[p.decl] = t
                self.written.append(UNKNOWN)
                out.append(t)
            elif isinstance(p, Form) and len(p.items) >= 2 and isinstance(p.items[1], Def):
                t = self.type_(p.items[0])
                if isinstance(t, ListT) and t.item == UNKNOWN:
                    self.fail(
                        "a parameter of type list names the type of its items",
                        p,
                        rules=("parameters",),
                    )
                conditions = [c for c in p.items[2:] if _label(c) in (">=", ">", "<=", "<")]
                t = self.refined(t, conditions) if conditions else t
                self.written.append(t)
                if hint is not None and _number(t) in (0, 1, 2):
                    have, own = _rng(hint), _rng(t)
                    if have is not None and own is not None:
                        t = _ranged(_strip(t), rg.meet(have, own))
                elif self.in_fn and not isinstance(t, Refined) and _number(t) in (0, 1, 2):
                    # The parameter of an fn passed to a built-in function has the range that
                    # Built-in functions lists for it, which is not worked out yet.
                    t = NoRange(t)
                self.types[p.items[1].decl] = t
                out.append(t)
                if any(_label(d) == "const" for d in p.items[2:]):
                    # A parameter whose default is const@D is const (Rule const-value).
                    self.const_params.add(p.items[1].decl)
                for d in p.items[2:]:
                    if d not in conditions:
                        if isinstance(d, Form) and not d.items:
                            self.fail(
                                "() is an empty list of parameters or of bindings, and no value",
                                d,
                                rules=("form-template",),
                            )
                        self.expected_function(d, t)
                        self.check(self.expr(d), t, d, "the default of a parameter")
                        if p.items[1].decl in self.const_params and _label(d) != "const":
                            self.known_argument(d, self.decls[p.items[1].decl].text)
                        if any(
                            self.decls.get(k) is not None
                            and self.decls[k].kind == "variable"
                            and k not in self.values
                            for k in set().union(*self.names_read(d))
                        ):
                            self.fail(
                                "the default of a parameter is known when compiling",
                                d,
                                rules=("parameters",),
                            )
        return out

    def has_items(self, t: Type, node: Node, alone: bool = False) -> None:
        """A list with no items, or only none items, has a type only where list[T] is expected
        (Rule form-types)."""
        found = _empty_list(node)
        if found is not None and (alone or _lacks_items(t)):
            self.fail(
                "a list with no items needs its type: write (as list[T] {})",
                found,
                rules=("form-types",),
            )

    def binder(self, node: Form, then) -> Type:
        label = _label(node)
        if label == "let":
            for pair in node.items[1].items:
                self.let_values[pair.items[0].decl] = pair.items[1]
                self.types[pair.items[0].decl] = t = self.expr(pair.items[1])
                self.has_items(t, pair.items[1])
                v = self.known(pair.items[1])
                if v is not NOT_KNOWN:
                    self.values[pair.items[0].decl] = v
        else:
            over = self.expr(node.items[2])
            name = node.items[1]
            self.foreach_of[name.decl] = node
            count = self.known(node.items[2])
            if count == [] or _is_plain_number(count) and count <= 0:
                # What a foreach with no copies declares is not there.
                self.no_copies |= {
                    x.items[1].decl
                    for x in _body_items(node)
                    if isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def)
                }
            if _number(over) == 0 and not self.loops_read([node.items[2]]):
                # A count that is too large is an error also when the body is empty.
                self.copy_values(node, {})
            if _number(over) == 0:
                # From 0 to the upper end of the count, minus 1 (Rule range-rules).
                r = _rng(over)
                # The body of a motif is checked once, for every value of a parameter that is not
                # const (Rule check-bodies-once).
                param = any(
                    isinstance(x, Ref) and x.decl in self.motif_params - self.const_params
                    for x in _walk_nodes(node.items[2])
                )
                if (param or self.read_while_drawing(node.items[2])) and (
                    r is None or r[1] > RANGE_ITEMS
                ):
                    # Rule foreach-bounded-length.
                    self.fail(
                        "a foreach that counts with a parameter of a motif needs the parameter to"
                        " be const, as (int n const@10), or an upper bound"
                        if param
                        else "a foreach over a count known only while drawing needs an upper bound",
                        node.items[2],
                        # A count above 1,000,000 has no range (Rule foreach-count).
                        rules=("foreach-bounded-length", "foreach-count", "check-bodies-once"),
                    )
                self.types[name.decl] = (
                    _ranged(INT, (0, max(r[1] - 1, 0))) if r is not None else NoRange(INT)
                )
            elif isinstance(_strip(over), ListT):
                self.types[name.decl] = over.item if isinstance(over, ListT) else UNKNOWN
                if (
                    not (isinstance(over, ListT) and over.length is not None)
                    and not self.compile_time(node.items[2])
                    and self.list_bound(node.items[2])[0] is None
                ):
                    # Rule foreach-bounded-length.
                    self.fail(
                        "a foreach over a list whose length is known only while drawing needs an"
                        " upper bound",
                        node.items[2],
                        rules=("foreach-bounded-length",),
                    )
            elif over == UNKNOWN:
                self.types[name.decl] = UNKNOWN
            elif (
                isinstance(without_none(over), ListT)
                and not self.compile_time(node.items[2])
                and self.list_bound(node.items[2])[0] is None
            ):
                # A range with no bound may hold too many items, and is then none.
                self.fail(
                    "a foreach over a list whose length is known only while drawing needs an"
                    " upper bound",
                    node.items[2],
                    rules=("foreach-bounded-length",),
                )
            else:
                # Rules foreach-count and foreach-copies: a foreach runs over an int or a list.
                self.fail(
                    f"a foreach runs over an int or a list, not a {_strip(over)}",
                    node.items[2],
                    rules=("foreach-count",),
                )
        result = UNKNOWN
        for x in node.items[2 if label == "let" else 3 :]:
            result = then(x)
        return result

    def note_fields(self, x: Node, env: dict, fields: dict, keys: dict) -> None:
        """The attributes that an item of a record declares, each copy of a foreach included (Rule
        body-let-foreach)."""
        if not isinstance(x, Form) or len(x.items) < 2:
            return
        label = _label(x)
        if label == "let":
            self.note_lets(x)
            for y in x.items[2:]:
                self.note_fields(y, env, fields, keys)
        elif label == "foreach" and isinstance(x.items[1], Def):
            self.note_foreach(x)
            for v in self.copy_values(x, env):
                if v is NOT_KNOWN:
                    self.fail(
                        "the count or the list of a foreach in a record is known when compiling",
                        x.items[2],
                        rules=("body-let-foreach",),
                    )
                for y in x.items[3:]:
                    self.note_fields(y, {**env, x.items[1].decl: v}, fields, keys)
        elif isinstance(x.items[1], Def):
            fields[x.items[1].text] = self.types.get(x.items[1].decl, UNKNOWN)
            keys[x.items[1].text] = x.items[1].decl
        elif _label(x.items[1]) == "name":
            text = self.evaluate_in(x.items[1].items[1], self.with_lets(x.items[1].items[1], env))
            if isinstance(text, str):
                fields[text] = self.type_(x.items[0]) if _label(x) != "record" else UNKNOWN

    def body_copies(
        self,
        items,
        options: bool = False,
        values: dict | None = None,
        copies: list | None = None,
        around: tuple = (),
    ) -> list[Node]:
        """The conditions or the guards of a body, with each let and foreach replaced by its items
        (Rule body-let-foreach): once for each value of a foreach, with that value in place of its
        name. With options, the items are those of a select. values holds the values of the names
        of the foreach forms around the body, in one copy. When copies is a list, it gets one entry
        for each item given: the pairs (k, count) of the foreach forms around the item whose count
        is known only while drawing, since copy k of each is none while k is not below its count
        (Rule foreach-bounded-length)."""
        out: list[Node] = []
        for x in items:
            label = _label(x)
            if label not in ("let", "foreach"):
                out.append(x)
                if copies is not None:
                    copies.append(around)
                continue
            self.binder(x, lambda y: UNKNOWN)
            if label == "let":
                body = x.items[2:]
                for pair in x.items[1].items:
                    body = [_substituted(y, pair.items[0].decl, pair.items[1]) for y in body]
                out += self.body_copies(body, options, values, copies, around)
                continue
            name, over = x.items[1], x.items[2]
            count = None
            if _label(over) == "list-of":
                given = list(over.items[1:])
            else:
                found = self.copy_values(x, values or {})
                shapes = self.loop_objects(over) if NOT_KNOWN in found else None
                if shapes:
                    # Each copy names its shape, as if the copies were written by hand.
                    given = [Ref(self.decls[v.decl].text, v.decl, name.pos) for v in shapes]
                else:
                    given = [self.value_node(v, name) for v in found]
                t = without_none(self.type_of_node(over))
                listed = isinstance(t, ListT)
                fixed = listed and t.length is not None
                unknown = listed and not shapes and NOT_KNOWN in found
                if not self.compile_time(over) and (fixed or unknown):
                    # Each item is known only while drawing.
                    given = [
                        Form((Name((".",), x.pos), over, IntLit(k, x.pos)), x.pos)
                        for k in range(t.length if fixed else len(found))
                    ]
                if not self.compile_time(over) and not fixed:
                    count = over
                    if listed:
                        count = Form((Name((".",), x.pos), over, StrLit("length", x.pos)), x.pos)
            for k, value in enumerate(given):
                copy = [_substituted(y, name.decl, value) for y in x.items[3:]]
                here = around if count is None else (*around, (k, count))
                out += self.body_copies(copy, options, values, copies, here)
        return out

    def value_node(self, value, name: Def) -> Ref:
        """A name that holds the value of a copy of a foreach."""
        key = max(self.decls) + 1
        self.decls[key] = self.decls[name.decl]
        self.types[key] = self.types.get(name.decl, UNKNOWN)
        if value is not NOT_KNOWN:
            self.values[key] = value
        return Ref(name.text, key, name.pos)

    # Names built from values (Rule names-from-values).

    def declares_built_name(self, node: Node) -> bool:
        """Whether a form declares the name that the (name S) in the place of its name spells."""
        if not (isinstance(node, Form) and len(node.items) > 1 and _label(node.items[1]) == "name"):
            return False
        head = node.items[0]
        if isinstance(head, Def):
            # (N (name S)) among the names of a let.
            return False
        if _label(head) == "type-union":
            return True
        if isinstance(head, Ref) and head.decl in self.templates:
            # The items of a use of an animation are its arguments, and none of them is a name.
            return _label(self.templates[head.decl]) != "animation"
        if self.is_type_node(head):
            return True
        label = _label(node)
        if label in NAMING_HEADS:
            return True
        if label in SIGNATURES:
            slots = _merged(label)["positional"]
            return bool(slots) and slots[0]["name"] == "NAME"
        return False

    def new_key(self, text: str, kind: str, pos: Pos) -> int:
        """The key of a declaration that the rewrite step could not resolve. It is below 0, so
        that it is no key of the rewrite step or of the expand step."""
        self.built_count += 1
        self.decls[-self.built_count] = Decl(-self.built_count, text, kind, pos)
        return -self.built_count

    def built_key(self, node: Form) -> int:
        """The key under which a declaration whose name is built from values is proved, with the
        type of the declaration until its body is proved."""
        head = node.items[0]
        template = head
        if _label(head) == "type-union":
            template = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
        shape = _nullable_shape(head)
        label = _label(node)
        if isinstance(template, Ref) and template.decl in self.templates:
            kind = "instance"
            t = self.instance_type(template, template is not head)
        elif shape is not None:
            kind, t = shape, union(_object_type(shape), NONE)
        elif label in NAMING_HEADS:
            kind, t = label, _object_type(label)
        elif self.is_type_node(head):
            kind, t = "variable", self.type_in_copies(node, [])
        else:
            kind = label or "instance"
            t = _object_type(label)
        key = self.new_key("(name …)", kind, node.pos)
        self.types[key] = t
        self.built_keys[id(node)] = (node, key)
        return key

    def built_item(self, node: Form) -> None:
        """A declaration whose name is built from values: its body is proved once, under a key
        of its own, and each name that it may declare is added to the names of its scope."""
        s = node.items[1].items[1]
        seen = self.built_keys.get(id(node))
        self.check(self.expr(s), STRING, s, "the string of a (name …)")
        entries: list = []
        if seen is None:
            # A declaration that no foreach holds.
            key = self.built_key(node)
            found = self.leaves(s, (), False, node.items[1])
            if found is None:
                self.same_strings[-1].append((s, key, None))
            for _, params, text, env in found or ():
                self.check_new_name(text, params, node.items[1])
                entries.append((text, params))
                self.copy_values_of[(key, text)] = env
        else:
            key = seen[1]
        name = Def("(name …)", key, node.items[1].pos)
        self.declaring.append((s, key, len(self.name_scopes)))
        try:
            self.item_once(Form((node.items[0], name, *node.items[2:]), node.pos))
        finally:
            self.declaring.pop()
        for text, params in entries:
            self.name_scopes[-1].setdefault(text, []).append((key, params, None))
            if key in self.values:
                self.text_values[(key, text)] = self.values[key]

    def declare_name(self, name: Def) -> None:
        """Adds a declared name to the names of its scope, which may not hold it already as a
        name built from values (Rule one-declaration-per-scope). The rewrite step has checked the
        names that no value builds."""
        d = self.decls.get(name.decl)
        if d is None or d.kind == "binding" or name.text == NO_NAME:
            return
        self.hides_nothing(name.text, name)
        scope = self.name_scopes[-1]
        if any(k < 0 for k, _, _ in scope.get(name.text, ())):
            self.fail(
                f"{name.text!r} is declared twice in one scope",
                name,
                rules=("one-declaration-per-scope",),
            )
        scope[name.text] = [(name.decl, {}, None)]

    def named_around(self, text: str) -> bool:
        """Whether a name of the scope being proved has another meaning outside it: a built-in
        function or constant, a declaration of a scope around it, or a name of a let or a foreach
        proved so far."""
        bound = (self.decls[k].text for k in (*self.let_values, *self.foreach_of))
        return (
            text in BUILTIN_FUNCTIONS
            or text in CONSTANTS
            or len(self.name_scopes) > 1
            and (any(text in s for s in self.name_scopes[:-1]) or text in bound)
        )

    def open_scope(self, at: Pos) -> None:
        self.scope_places.append(at)
        self.name_scopes.append({})
        self.same_strings.append([])

    def close_scope(self) -> None:
        self.scope_places.pop()
        self.name_scopes.pop()
        self.same_strings.pop()

    def hides_nothing(self, text: str, at: Node) -> None:
        """A shape or a variable in the body of a motif does not take a name declared at the top
        level before it (Rule motif-names-hide-nothing)."""
        top = self.name_scopes[0]
        if self.in_motif and text in top and text not in self.scene_names:
            self.fail(
                f"{text!r} is declared at the top level of the file, so a motif may not declare it",
                at,
                rules=("motif-names-hide-nothing",),
            )

    def check_new_name(self, text: str, params: dict, at: Node) -> None:
        """A name built from values is not declared twice in one scope (Rule
        one-declaration-per-scope), and is no attribute of the collection that its shape is in
        (Rule dot-name-part)."""
        if not is_name(text):
            self.fail(
                f"{_shown(text)} is no name that a declaration may take",
                at,
                rules=("declared-names", "declaration-names", "name-characters"),
            )
        self.hides_nothing(text, at)
        within = self.scope_places[-1]
        if (text, within or at.pos.file) not in self.hidden and self.named_around(text):
            raise NameFound(text, at.pos, within)
        kind = self.collection_of.get(id(at), (None, None))[1]
        if kind is not None and text in COLLECTION_ATTRIBUTES[kind]:
            self.fail(
                f"the member {text} has the name of an attribute of its {kind}",
                at,
                rules=("dot-name-part",),
            )
        entries = list(self.name_scopes[-1].get(text, ()))
        if self.plan is not None:
            entries += self.plan["names"].get(text, ())
        if any(_consistent(ps, params) for _, ps, _ in entries):
            self.fail(
                f"{text!r} is declared twice in one scope",
                at,
                rules=("one-declaration-per-scope",),
            )

    def note_members(self, node: Node) -> None:
        """Notes the collection of each member whose name is built from values, at any depth."""
        for g in _walk_nodes(node):
            kind = _label(g)
            if kind not in ("group", "row", "column"):
                continue
            for x in _all_forms(g.items[2:]):
                if len(x.items) > 1 and _label(x.items[1]) == "name":
                    self.collection_of[id(x.items[1])] = (x.items[1], kind)

    def plan_copies(self, f: Form) -> None:
        """Before the body of a foreach is proved: the place of each node in it, and the names
        that its copies declare, each with its place among the copies."""
        self.note_members(f)
        paths: dict[int, tuple] = {}
        found = []

        def walk(node: Node, steps: tuple, in_record: bool = False) -> None:
            paths[id(node)] = steps
            if not isinstance(node, Form):
                return
            label = _label(node)
            if self.declares_built_name(node):
                found.append((node, steps))
            elif (
                # The names in a record are attributes of the copy of the record.
                not in_record
                and len(node.items) > 1
                and isinstance(node.items[1], Def)
                and label not in ("let", "foreach", "fn", "as")
            ):
                # Each copy declares the name in the scope around the foreach.
                chain = [x for x, _ in steps if x is not None]
                if any(len(self.copy_values(g, {})) > 1 for g in chain):
                    self.fail(
                        "each copy of the foreach declares the same name",
                        node.items[1],
                        rules=("one-declaration-per-scope",),
                    )
            if label in ("motif", "variant", "animation", "func", "fn"):
                return
            if label == "let" and len(node.items) > 1:
                self.note_lets(node)
            if label == "foreach" and len(node.items) > 2 and isinstance(node.items[1], Def):
                self.note_foreach(node)
            for t, x in enumerate(node.items):
                step = (node, t) if label == "foreach" and t >= 3 else (None, t)
                walk(x, (*steps, step), in_record or label in ("record", "rec"))

        # The value of a let is proved here before the copies are known, so a name in it that each
        # copy knows is not yet told apart from one known only while drawing.
        finished, self.finished = self.finished, True
        walk(f, ())
        self.finished = finished
        self.plan = {"paths": paths, "names": {}}
        self.same_strings.append([])
        for node, steps in found:
            key = self.built_key(node)
            chain = tuple(x for x, _ in steps if x is not None)
            s = node.items[1].items[1]
            leaves = self.leaves(s, chain, False, node.items[1])
            if leaves is None:
                self.same_strings[-1].append((s, key, steps))
                direct, indirect = self.names_read(s)
                for g in chain:
                    if g.items[1].decl in direct | indirect:
                        continue
                    if len(self.copy_values(g, {})) > 1:
                        self.fail(
                            "each copy of the foreach declares the same name",
                            node.items[1],
                            rules=("one-declaration-per-scope",),
                        )
            for index, params, text, env in leaves or ():
                self.check_new_name(text, params, node.items[1])
                self.plan["names"].setdefault(text, []).append(
                    (key, params, _place(steps, index, end=True))
                )
                before = self.copy_values_of.get((key, text), env)
                same = {k: v for k, v in env.items() if k in before and before[k] == v}
                self.copy_values_of[(key, text)] = same
                self.absent_copies.setdefault((key, text), []).extend(
                    self.may_be_absent(chain, index, env)
                )
                v = self.copy_value(node, env)
                if v is not NOT_KNOWN:
                    self.text_values[(key, text)] = v

    def may_be_absent(self, chain: tuple, index: dict, env: dict) -> list:
        """Each foreach around a copy whose length may be too small for the copy to exist (Rule
        foreach-bounded-length)."""
        out = []
        for d, f in enumerate(chain):
            k = index[id(f)]
            if k < self.sure_copies(f, env):
                continue
            direct, indirect = self.names_read(f.items[2])
            around = {
                id(g): index[id(g)] for g in chain[:d] if g.items[1].decl in direct | indirect
            }
            out.append((id(f), k, around))
        return out

    def absent_at(self, key: int, text: str, index: dict) -> bool:
        """Whether a copy may be none where it is read, at the copies of index: a copy of a foreach
        exists only while the copies of it before that one do."""
        t = _strip(without_none(self.types.get(key, UNKNOWN)))
        d = self.decls.get(key)
        if not (
            (d is not None and d.kind == "variable")
            or (isinstance(t, Obj) and t.kind in ("motif", "variant", *SHAPE_ATTRIBUTES))
        ):
            return False
        return any(
            index.get(f, -1) < k or any(index.get(g) != i for g, i in around.items())
            for f, k, around in self.absent_copies.get((key, text), ())
        )

    def end_copies(self) -> None:
        """After the body of a foreach is proved: the names of its copies belong to the scope of
        the body around it (Rule scopes)."""
        plan, self.plan = self.plan, None
        scope = self.name_scopes[-1]
        for text, entries in plan["names"].items():
            scope.setdefault(text, []).extend((k, ps, None) for k, ps, _ in entries)
        # A name that the prover cannot list is the same in no other place than its own copy.
        self.same_strings.pop()

    def copy_value(self, node: Form, env: dict):
        """The value of a copy of a declaration when it is known when compiling: the duration of
        a movement, or the value of a const variable."""
        if _label(node) == "movement":
            move = Form((Name(("move",), node.pos), *node.items[2:]), node.pos)
            return self.evaluate_in(move, self.with_lets(move, env))
        if self.is_type_node(node.items[0]) and any(_label(c) == "const" for c in node.items[2:]):
            values = [x for x in node.items[2:] if not _is_condition(x)]
            if values:
                return self.evaluate_in(values[0], self.with_lets(values[0], env))
        return NOT_KNOWN

    def names_read(self, s: Node) -> tuple[set[int], set[int]]:
        """The keys of the names that an expression reads, and of those that it reads only
        through the let names among them."""
        direct = {x.decl for x in _walk_nodes(s) if isinstance(x, Ref)} - _parameters_of_fns(s)
        indirect: set[int] = set()

        def visit(key: int) -> None:
            own = _parameters_of_fns(self.let_values[key])
            for x in _walk_nodes(self.let_values[key]):
                if isinstance(x, Ref) and x.decl not in indirect | own:
                    indirect.add(x.decl)
                    if x.decl in self.let_values:
                        visit(x.decl)

        for k in direct:
            if k in self.let_values:
                visit(k)
        return direct, indirect

    def leaves(self, s: Node, chain: tuple, narrowed: bool, at: Node) -> list | None:
        """For each copy of the foreach forms of chain, outermost first, and each value of what the
        string S reads that is not known in that copy: the index of the copy in each foreach, the
        values of the parameters that S reads, the text that S spells there, and the values of the
        names. With narrowed, only the copies and the values in the ranges that the branches of an
        if around S give to the names that S reads itself (Rule narrowed-reads), and S may be known
        only while drawing. None when the values of a part of S cannot be listed."""
        out = []
        direct, indirect = self.names_read(s)
        for index, values in self.copies(chain, {}, {}):
            if narrowed and not self.reached(chain, values, direct, indirect):
                continue
            for p in self.params_read(s, values):
                if p in self.animation_params:
                    # The argument of each use is known when compiling, since the expand step
                    # writes the name.
                    self.name_params.add(p)
                elif p not in self.const_params and not narrowed:
                    self.fail(
                        "the string of a (name …) is known when compiling, and"
                        f" {self.decls[p].text} may be known only while drawing",
                        at,
                        rules=("names-from-values",),
                    )
            parts = self.unknown_parts(s, values)
            if parts is None and (narrowed or self.compile_time(s)):
                return None
            fixed = self.const_params | self.animation_params
            drawn = parts is None or any(p not in fixed for p in parts)
            if drawn and not narrowed:
                self.fail(
                    "the string of a (name …) is a string known when compiling",
                    at,
                    rules=("names-from-values",),
                )
            if math.prod(len(vs) for vs in parts.values()) > NAME_CHOICES:
                return None
            for combo in itertools.product(*parts.values()):
                chosen = dict(zip(parts, combo, strict=True))
                literals = {p: _literal(v, at.pos) for p, v in chosen.items() if type(p) is not int}
                assigned = {p: v for p, v in chosen.items() if p in fixed}
                env = self.with_lets(
                    s, {**values, **{p: v for p, v in chosen.items() if type(p) is int}}
                )
                if narrowed and not all(
                    _type_holds(self.types.get(k, UNKNOWN), env[k])
                    for k in direct
                    if k in self.let_values and k in env
                ):
                    continue
                text = self.evaluate_in(_replaced(s, literals), env)
                if not isinstance(text, str):
                    self.fail(
                        "the string of a (name …) is a string known when compiling",
                        at,
                        rules=("names-from-values",),
                    )
                out.append((index, assigned, text, env))
                if drawn and not self.finished:
                    # The lower step proves some forms again without their place in a foreach,
                    # where the string may spell the names of other copies too.
                    self.drawn_names[id(at)] = at
                    choices = self.name_choices.setdefault(at.pos, [])
                    if ({**values, **assigned}, text) not in choices:
                        choices.append(({**values, **assigned}, text))
        return out

    # The targets (. X K), with K a string known when compiling (Rule writable-targets).

    def loops_read(self, nodes, known=()) -> list[Form]:
        """The foreach forms whose names the nodes read, outermost first, without those whose
        name has a value in known."""
        out: list[Form] = []

        def visit(node: Node) -> None:
            direct, indirect = self.names_read(node)
            for k in sorted(direct | indirect):
                if k in self.foreach_of and k not in known:
                    f = self.foreach_of[k]
                    visit(f.items[2])
                    if all(f is not g for g in out):
                        out.append(f)

        for node in nodes:
            visit(node)
        return out

    def loop_copies(self, loops: list, values: dict):
        """The values of the names of the foreach forms in each of their copies."""
        if not loops:
            yield values
            return
        f, *rest = loops
        given = self.copy_values(f, values)
        if any(v is NOT_KNOWN for v in given):
            given = self.loop_objects(f.items[2]) or given
        for v in given:
            inner = values if v is NOT_KNOWN else {**values, f.items[1].decl: v}
            yield from self.loop_copies(rest, inner)

    def loop_objects(self, over: Node) -> list | None:
        """The shapes that a foreach runs over, when the prove step knows the name of each, since
        the name of a shape is known when compiling."""
        out = []
        if _label(over) == "list-of":
            for x in over.items[1:]:
                d = self.decls.get(x.decl) if isinstance(x, Ref) else None
                if d is None or d.kind != "instance" and d.kind not in SHAPE_ATTRIBUTES:
                    return None
                out.append(ObjectValue(x.decl))
            return out
        if _label(over) != "." or over.items[2] != StrLit("members"):
            return None
        for form, env in self.collections_of(over.items[1]):
            members, exact = self.members(form, env)
            for m in members:
                if not exact or m.name is None:
                    return None
                name = m.form.items[1]
                out.append(ObjectValue(name.decl if isinstance(name, Def) else self.member_key(m)))
        return out

    def member_key(self, m: _Member) -> int:
        """A key for a member whose name is built from values, which holds its name."""
        key = self.new_key(m.name, "shape", m.form.pos)
        self.member_keys.add(key)
        return key

    def key_envs(self, keys: list) -> list[dict] | None:
        """For each copy of the foreach forms whose names the keys read, and each value of the
        parameters that they read: the values of these names. None when a key is not a string
        known when compiling, or when the values of a parameter cannot be listed."""
        out = []
        loops = self.loops_read(keys)
        fixed = self.const_params | self.animation_params
        direct, indirect = self.names_read(Form(tuple(keys)))
        for values in self.loop_copies(loops, {}):
            if not self.reached(tuple(loops), values, direct, indirect):
                continue
            parts: dict = {}
            for key in keys:
                more = self.unknown_parts(self.with_fields(key), values)
                if more is None or any(p not in fixed for p in more):
                    return None
                parts.update(more)
            if math.prod(len(vs) for vs in parts.values()) > NAME_CHOICES:
                return None
            for combo in itertools.product(*parts.values()):
                env = {**values, **dict(zip(parts, combo, strict=True))}
                if any(not isinstance(self.text_in(key, env), str) for key in keys):
                    return None
                out.append(env)
        return out

    def text_in(self, key: Node, env: dict):
        """The value of the K of a (. X K), with the values of names given, or NOT_KNOWN."""
        key = self.with_fields(key)
        v = self.known(key)
        return v if isinstance(v, str) else self.evaluate_in(key, self.with_lets(key, env))

    def through_const(self, node: Node) -> Node:
        """A target with the object itself in place of each const variable that holds one, whose
        attributes are those of that object."""
        if _label(node) != "." or len(node.items) != 3:
            return node
        whole = node.items[1]
        if isinstance(whole, Ref) and whole.decl in self.const_objects:
            whole = self.const_objects[whole.decl]
        whole = self.through_const(whole)
        return (
            node
            if whole is node.items[1]
            else Form((node.items[0], whole, node.items[2]), node.pos)
        )

    def variable_object(self, node: Node) -> bool:
        """Whether an expression reads an object from a variable, an attribute or an item of a list
        that a variable holds, any of which may hold another object while drawing."""
        t = _strip(without_none(self.type_of_node(node)))
        kinds = t.item if isinstance(t, ListT) else t
        if not all(isinstance(m, Obj) for m in _members(without_none(kinds))):
            return False
        field = self.with_fields(node)
        if isinstance(field, Ref):
            d = self.decls.get(field.decl)
            return d is not None and d.kind == "variable"
        if _label(node) != "." or len(node.items) != 3:
            return False
        if isinstance(_strip(without_none(self.type_of_node(node.items[1]))), ListT):
            return self.variable_object(node.items[1])
        whole = _strip(without_none(self.type_of_node(node.items[1])))
        template = self.templates.get(whole.key) if isinstance(whole, Obj) else None
        label = node.items[2]
        return (
            template is not None
            and isinstance(label, StrLit)
            and label.value in self.param_labels(template) - self.const_param_labels(template)
        )

    def with_fields(self, node: Node) -> Node:
        """A node with the name of the field itself in place of each read of a field of a record,
        whose value the prove step holds under that name."""
        if not isinstance(node, Form):
            return node
        if _label(node) == "." and len(node.items) == 3 and isinstance(node.items[2], StrLit):
            whole = _strip(without_none(self.type_of_node(node.items[1])))
            if isinstance(whole, Obj) and whole.kind == "record":
                label = node.items[2].value
                field = self.field_keys.get(whole.key, {}).get(label)
                return node if field is None else Ref(label, field, node.pos)
        items = tuple(self.with_fields(x) for x in node.items)
        same = all(a is b for a, b in zip(items, node.items, strict=True))
        return node if same else Form(items, node.pos)

    def with_keys(self, node: Node, env: dict) -> Node:
        """A node with the string itself in place of each K whose string is known."""
        if not isinstance(node, Form) or _label(node) == "name":
            return node
        items = tuple(self.with_keys(x, env) for x in node.items)
        if _label(node) == "." and len(items) == 3 and not isinstance(items[2], (StrLit, IntLit)):
            text = self.text_in(node.items[2], env)
            if isinstance(text, str):
                items = (*items[:2], StrLit(text, node.items[2].pos))
        same = all(a is b for a, b in zip(items, node.items, strict=True))
        return node if same else Form(items, node.pos)

    def string_keys(self, target: Node) -> list[Node]:
        """Each K of a target (. X K), or of the X in it, that is a string and not a literal."""
        out = []
        while _label(target) == "." and len(target.items) == 3:
            key = target.items[2]
            if self.is_text(key) and not isinstance(key, StrLit):
                out.append(key)
            target = target.items[1]
        return out

    def is_text(self, key: Node) -> bool:
        return _strip(without_none(self.type_of_node(key))) == STRING

    def in_copies(self, node: Node, target: Node) -> list[Node]:
        """A node that holds a target, once for each copy that has other strings in the target,
        with the strings in place (Rule writable-targets)."""
        keys = self.string_keys(target)
        if not keys:
            return [node]
        envs = self.key_envs(keys)
        for key in keys:
            params = self.animation_params & self.names_through(key)
            self.key_params |= params
            if envs is not None:
                continue
            if not params or not self.compile_time(key, frozenset(self.animation_params)):
                self.fail(
                    "what a writer writes to is chosen by a string known when compiling",
                    key,
                    rules=("writable-targets",),
                )
            self.fail(
                "a parameter that chooses what a movement writes to has a type with (one-of …),"
                " since the movement is checked for each of its values",
                key,
                rules=("check-bodies-once",),
            )
        return list(dict.fromkeys(self.with_keys(node, env) for env in envs))

    def named_copies(self, node: Form) -> list[Node]:
        """A movement whose target is named by a string that names things of several types, once
        for each string, with the string in place, since the value that it writes is of the type
        of the target in the same copy. Empty for any other movement."""
        root = node.items[1]
        while _label(root) == "." and len(root.items) == 3:
            root = root.items[1]
        if _label(root) != "name" or len(root.items) != 2 or isinstance(root.items[1], StrLit):
            return []
        seen = self.keys_read.get(id(root), (None, ()))[1]
        if len({_strip(without_none(self.types.get(k, UNKNOWN))) for k in seen}) < 2:
            return []
        envs = self.key_envs([root.items[1]]) or []
        return list(dict.fromkeys(self.with_names(node, env) for env in envs))

    def with_names(self, node: Node, env: dict) -> Node:
        """A node with the string itself in place of the S of each (name S), when it is known."""
        if not isinstance(node, Form):
            return node
        items = tuple(self.with_names(x, env) for x in node.items)
        if _label(node) == "name" and len(items) == 2:
            text = self.text_in(node.items[1], env)
            if isinstance(text, str):
                items = (items[0], StrLit(text, node.items[1].pos))
        same = all(a is b for a, b in zip(items, node.items, strict=True))
        return node if same else Form(items, node.pos)

    def kinds_copies(self, node: Form, target: Type) -> list[Node]:
        """A movement of an attribute that has several types, since its shape is of another kind in
        each copy of a foreach, once for each copy, with the value of each name of the foreach in
        place. Empty for any other movement, and when one of these values is not known."""
        loops = self.loops_read([node.items[1]]) if isinstance(without_none(target), Union) else []
        copies: list[dict] = [{}] if loops else []
        for f in loops:
            values = self.item_nodes(f)
            if values is None:
                return []
            key = Ref(f.items[1].text, f.items[1].decl, f.items[1].pos)
            copies = [{**copy, key: _with_parts(v, copy)} for copy in copies for v in values]
        out = [_with_parts(node, copy) for copy in copies]
        return list(dict.fromkeys(m for m in out if m != node))

    def item_nodes(self, f: Form) -> list[Node] | None:
        """The item of a foreach over an int or over shapes in each copy, as it would be written,
        or None when an item is not known."""
        if _label(f.items[2]) == "list-of":
            return list(f.items[2].items[1:])
        values = self.copy_values(f, {})
        if any(v is NOT_KNOWN for v in values):
            values = self.loop_objects(f.items[2]) or []
        out: list[Node] = []
        for v in values:
            if isinstance(v, ObjectValue):
                out.append(Ref(self.decls[v.decl].text, v.decl, f.pos))
            elif type(v) is int:
                out.append(IntLit(v, f.pos))
            else:
                return None
        return out or None

    def key_argument(self, node: Node) -> None:
        """The value of a parameter that chooses what a movement writes to is known when
        compiling (Rule writable-targets)."""
        if not self.compile_time(node, frozenset(self.animation_params)):
            self.fail(
                "this argument chooses what a movement writes to, so it is known when compiling",
                node,
                rules=("writable-targets",),
            )
        self.key_params |= self.animation_params & self.names_through(node)

    def names_through(self, node: Node) -> set[int]:
        """The keys of the names that a node reads, also through let names and through the lists
        of foreach forms."""
        out: set[int] = set()
        for x in (node, *(f.items[2] for f in self.loops_read([node]))):
            out = out.union(*self.names_read(x))
        return out

    def unknown_parts(self, node: Node, values: dict) -> dict | None:
        """The parts of an expression that are not known, each with the values that it may have:
        the key of a name, or an expression such as an attribute. None when the values of one of
        them cannot be listed."""
        if self.evaluate_in(node, self.with_lets(node, values)) is not NOT_KNOWN:
            return {}
        if isinstance(node, Ref):
            d = self.decls.get(node.decl)
            if d is None or d.kind not in ("variable", "binding"):
                return {}
            if node.decl in self.let_values:
                parts = self.unknown_parts(self.let_values[node.decl], values)
                if parts is not None and all(type(p) is int for p in parts):
                    return parts
            found = _enumerated(self.types.get(node.decl, UNKNOWN))
            return None if found is None else {node.decl: found}
        if not isinstance(node, Form):
            return {}
        if _label(node) != ".":
            parts = {}
            for x in node.items:
                more = self.unknown_parts(x, values)
                if more is None:
                    break
                parts.update(more)
            else:
                first = {p: vs[0] for p, vs in parts.items() if vs}
                tried = _replaced(
                    node,
                    {p: _literal(v, node.pos) for p, v in first.items() if type(p) is not int},
                )
                env = {**values, **{p: v for p, v in first.items() if type(p) is int}}
                if self.evaluate_in(tried, self.with_lets(node, env)) is not NOT_KNOWN:
                    return parts
        found = _enumerated(self.type_of_node(node))
        return None if found is None else {node: found}

    def drawn_name(self, node: Node) -> bool:
        """Whether an expression is a name whose string is known only while drawing, or a part of
        one."""
        while _label(node) == "." and len(node.items) == 3:
            node = node.items[1]
        if isinstance(node, Ref) and node.decl in self.let_values:
            return self.drawn_name(self.let_values[node.decl])
        if isinstance(node, Ref) and node.decl in self.foreach_of:
            listed = self.foreach_of[node.decl].items[2]
            return _label(listed) == "list-of" and any(self.drawn_name(x) for x in listed.items[1:])
        return self.drawn_names.get(id(node)) is node

    def no_drawn_name(self, node: Node, what: str) -> None:
        if self.drawn_name(node):
            self.fail(
                f"the name of {what} is known when compiling",
                node,
                rules=("names-from-values",),
            )

    def reached(self, chain: tuple, values: dict, direct: set, indirect: set) -> bool:
        """Whether a copy is one for which the branches of the ifs around an expression run, by
        the ranges of the names of the foreach forms. A let name that is computed from such a
        name outside the if keeps its range (Rule narrowed-reads)."""
        for f in chain:
            var = f.items[1].decl
            if var in values and (var in direct or var not in indirect):
                if not _type_holds(self.types.get(var, UNKNOWN), values[var]):
                    return False
        return True

    def copies(self, chain: tuple, values: dict, index: dict):
        if not chain:
            yield index, values
            return
        f = chain[0]
        var = f.items[1].decl
        for k, v in enumerate(self.copy_values(f, values)):
            inner = {**values, var: v} if v is not NOT_KNOWN else values
            yield from self.copies(chain[1:], inner, {**index, id(f): k})

    def copy_values(self, f: Form, values: dict) -> list:
        """The value of the name of a foreach in each of its copies, NOT_KNOWN for a value known
        only while drawing (Rule foreach-copies and Rule foreach-bounded-length)."""
        over = f.items[2]
        v = self.evaluate_in(over, self.with_lets(over, values))
        if isinstance(v, int) and not isinstance(v, bool):
            if v > RANGE_ITEMS:
                self.fail(
                    f"a foreach over a count of {_shown(v)} has no range: a range holds at most"
                    f" {RANGE_ITEMS} items",
                    over,
                    rules=("foreach-count", "none-for-known-arguments"),
                )
            return list(range(max(v, 0)))
        if isinstance(v, list):
            return v
        if v is None:
            self.fail(
                "a foreach over none has no values",
                over,
                rules=("none-for-known-arguments",),
            )
        t = self.type_of_node(over)
        if _number(t) == 0:
            r = _rng(t)
            if r is None or r[1] >= num.REAL_LIMIT:
                return [NOT_KNOWN] * 2
            if r[1] > RANGE_ITEMS:
                # More items than that make a range none (Rule expressions-that-evaluate-to-none).
                self.fail(
                    "a foreach over a count known only while drawing needs an upper bound of at"
                    f" most {RANGE_ITEMS}",
                    over,
                    rules=("foreach-bounded-length", "foreach-count"),
                )
            return list(range(int(r[1])))
        if isinstance(without_none(t), ListT) and without_none(t).length is not None:
            return [NOT_KNOWN] * without_none(t).length

        def known(x: Node):
            return self.evaluate_in(x, self.with_lets(x, values))

        bound, start, gap = self.list_bound(over, known)
        if bound is None:
            return [NOT_KNOWN] * 2
        if start is not None:
            return [num.add(start, num.mul(gap, k)) for k in range(bound)]
        return [NOT_KNOWN] * bound

    def list_bound(self, listed: Node, known=None) -> tuple:
        """The upper bound of the length of a list known only while drawing that the prover
        proves, below the number limit, and for a range whose start and gap are known, that
        start and gap. None for what is not known. known gives the value of a node, or
        NOT_KNOWN."""
        known = known or self.known
        head = listed.items[0] if isinstance(listed, Form) and listed.items else None
        if not (
            isinstance(head, Ref)
            and head.text == "range"
            and self.decls.get(head.decl) is not None
            and self.decls[head.decl].kind == "builtin"
        ):
            return None, None, None
        given = [x for x in listed.items[1:] if not self.named_arg(x)]
        named = {_label(x): x.items[1] for x in listed.items[1:] if self.named_arg(x)}
        if len(given) != 2:
            return None, None, None
        if "num" in named:
            r = _rng(self.type_of_node(named["num"]))
            if r is None or r[1] >= num.REAL_LIMIT:
                return None, None, None
            return min(int(r[1]), RANGE_ITEMS), None, None
        gap = known(named["gap"]) if "gap" in named else 1
        lo, hi = _rng(self.type_of_node(given[0])), _rng(self.type_of_node(given[1]))
        if not _is_plain_number(gap) or gap == 0 or lo is None or hi is None:
            return None, None, None
        span = hi[1] - lo[0] if gap > 0 else hi[0] - lo[1]
        bound = max(0, math.ceil(span / gap))
        if bound >= num.REAL_LIMIT:
            return None, None, None
        start = known(given[0])
        return min(bound, RANGE_ITEMS), (None if start is NOT_KNOWN else start), gap

    def list_least(self, listed: Node) -> float:
        """The lower bound of the length of a list that list_bound bounds."""
        given = [x for x in listed.items[1:] if not self.named_arg(x)]
        named = {_label(x): x.items[1] for x in listed.items[1:] if self.named_arg(x)}
        if "num" in named:
            return _rng(self.type_of_node(named["num"]))[0]
        gap = self.known(named["gap"]) if "gap" in named else 1
        lo, hi = _rng(self.type_of_node(given[0])), _rng(self.type_of_node(given[1]))
        if not _is_plain_number(gap) or gap == 0 or lo is None or hi is None:
            return 0
        span = hi[0] - lo[1] if gap > 0 else hi[1] - lo[0]
        return max(0, math.ceil(span / gap))

    def params_read(self, node: Node, values: dict) -> list[int]:
        """The parameters of the bodies around a node that it reads, through let names too, and
        that have no value here."""
        direct, indirect = self.names_read(node)
        return [
            k
            for k in sorted(direct | indirect)
            if k not in values
            and k not in self.values
            and k not in self.let_values
            and k not in self.foreach_of
            and self.decls.get(k) is not None
            and self.decls[k].kind == "binding"
        ]

    def with_lets(self, node: Node, values: dict) -> dict:
        """The values with the value of each let name that the node reads, at any depth."""
        env = dict(values)
        for x in _walk_nodes(node):
            if (
                isinstance(x, Ref)
                and x.decl in self.let_values
                and x.decl not in env
                and x.decl not in self.values
            ):
                env.update(self.with_lets(self.let_values[x.decl], env))
                v = self.evaluate_in(self.let_values[x.decl], env)
                if v is not NOT_KNOWN:
                    env[x.decl] = v
        return env

    def evaluate_in(self, node: Node, values: dict):
        """The value of a node, with the values of names given, or NOT_KNOWN."""
        from mathterpiece.middle.evaluate import NotKnown, TooDeep, holds_object

        try:
            v = self.the_evaluator().evaluate(node, {**self.values, **values})
        except BadColor as e:
            self.bad_color(e)
        except (
            NotKnown,
            TooDeep,
            RecursionError,
            TypeError,
            ValueError,
            ZeroDivisionError,
            IndexError,
        ):
            return NOT_KNOWN
        return NOT_KNOWN if holds_object(v) else v

    def place_of(self, node: Node) -> tuple | None:
        return self.plan["paths"].get(id(node)) if self.plan is not None else None

    def keys_named(self, text: str, params: dict | None = None, here: tuple | None = None) -> list:
        """The keys of the declarations of a name in the scopes around, for the values of the
        parameters given, and among the copies of the foreach being proved, those that come
        before the place here."""
        params = params or {}
        keys = []
        if self.plan is not None:
            keys = [
                k
                for k, ps, place in self.plan["names"].get(text, ())
                if _consistent(ps, params) and (here is None or place < here)
            ]
        for scope in reversed(self.name_scopes):
            if keys:
                break
            keys = [k for k, ps, _ in scope.get(text, ()) if _consistent(ps, params)]
        if not keys and "." in text:
            # F.N, for a name N that the file F builds from a value (Rule import-puts-in).
            stem, rest = text.split(".", 1)
            entries = self.file_names.get(stem, {}).get(rest, ())
            keys = [k for k, ps, _ in entries if _consistent(ps, params)]
        return list(dict.fromkeys(keys))

    def declared_here(self, text: str, at: Node, values: dict) -> list:
        """The key of the record around a node whose name a string builds, when the string spells
        text in the copy with these values, since the name hides those outside it (Rule
        name-lookup). A variable may not read itself (Rule self-reference)."""
        for s, key, depth in reversed(self.declaring):
            kind = self.decls[key].kind
            if any(text in scope for scope in self.name_scopes[depth:]):
                return []
            if kind not in ("variable", "record"):
                continue
            if self.evaluate_in(s, self.with_lets(s, values)) != text:
                continue
            if kind == "variable" and self.tests_hold(values):
                self.fail(f"{text!r} reads itself", at, rules=("self-reference",))
            return [key] if kind == "record" else []
        return []

    def tests_hold(self, values: dict) -> bool:
        """Whether the tests around the node being checked may hold in a copy of the foreach forms
        with these values."""
        return not any(
            self.evaluate_in(t, self.with_lets(t, values)) is (not holds)
            for t, holds in self.tests_around
        )

    def named(
        self,
        text: str,
        at: Node,
        index: dict,
        params: dict,
        values: dict,
        left: bool = False,
    ) -> Type:
        """The type of the object named text, declared before the node at (Rule
        names-from-values). A text with dots names a member, as d1.c. values has the values of the
        names of the foreach forms in the copy."""
        first, *rest = text.split(".")
        own = [k for k in self.keys_named(first) if self.decls[k].kind != "file"]
        if first in self.file_names and rest and not own:
            first, rest = f"{first}.{rest[0]}", rest[1:]
        steps = self.place_of(at)
        here = _place(steps, index) if steps is not None else None
        keys = self.declared_here(first, at, values) or self.keys_named(first, params, here)
        if not keys and first not in self.name_scopes[-1] and "." in first:
            stem, name = first.split(".", 1)
            self.fail(f"{stem}.mtp has no name {name!r}", at, rules=("import-declares-names",))
        if not keys and left:
            self.fail(
                f"no declaration of {text!r} comes before this use",
                at,
                rules=("declare-before-use",),
            )
        if not keys:
            self.fail(
                f"no declaration of {text!r} comes before this use",
                at,
                rules=("names-from-values",),
            )
        self.keys_read.setdefault(id(at), (at, set()))[1].update(keys)
        if not rest:
            read = self.copies_read.setdefault(id(at), (at, {}))[1]
            read.update({(k, first): None for k in keys})
            types = [self.types.get(k, UNKNOWN) for k in keys]
            absent = any(self.absent_at(k, first, index) for k in keys)
            return union(*types, NONE) if absent else union(*types)
        types = []
        for k in keys:
            if self.absent_at(k, first, index):
                types.append(NONE)
            whole: Node = Ref(first, k, at.pos)
            for part in rest:
                whole = Form((Name((".",), at.pos), whole, StrLit(part, at.pos)), at.pos)
            types.append(self.expr(whole))
        return union(*types)

    def built_reference(self, node: Form) -> Type:
        """(name S) in an expression: for every value of S, the object of that name declared
        before it (Rule names-from-values)."""
        s = node.items[1]
        self.check(self.expr(s), STRING, s, "the string of a (name …)")
        steps = self.place_of(node)
        chain = tuple(x for x, _ in steps if x is not None) if steps is not None else ()
        found = self.leaves(s, chain, True, node)
        if found is not None:
            types = [self.named(text, node, index, ps, env) for index, ps, text, env in found]
            if self.drawn_names.get(id(node)) is node:
                for k, text in self.copies_read.get(id(node), (node, {}))[1]:
                    self.name_keys.setdefault((node.pos, text), k)
                for k in self.keys_read[id(node)][1]:
                    if self.decls[k].kind not in DRAWN_KINDS:
                        self.fail(
                            "a name known only while drawing names a shape, a record or a variable",
                            node,
                            rules=("names-from-values",),
                        )
            return union(*types) if types else UNKNOWN
        # The prover cannot list the names, so it proves the one case in which each of them is
        # declared whatever they are: a declaration with the same string comes before.
        for strings in reversed(self.same_strings):
            for other, key, place in strings:
                before = (
                    place is None
                    or steps is not None
                    and _place(place, {}, True) < _place(steps, {})
                )
                if other == s and before:
                    self.keys_read.setdefault(id(node), (node, set()))[1].add(key)
                    return self.types.get(key, UNKNOWN)
        self.fail(
            "no declaration with this name comes before this use for every value of its string",
            node,
            rules=("names-from-values",),
        )

    def no_page_read(self, node: Node) -> None:
        """A read of a view or of a control is written in a view, a control or a listener (Rule
        what-reads-what)."""
        if not self.in_page and not self.finished:
            self.fail(
                "only a view, a control or a listener reads a view, a control or a listener",
                node,
                rules=("what-reads-what",),
            )

    def left_name(self, node: Name) -> Type:
        """A name that the rewrite step left in a file that builds names from values: one of
        them, declared before it (docs/spec/scope.md)."""
        text = node.parts[0]
        outside = text not in self.scene_names and (
            self.before_scene is None or text in self.before_scene
        )
        if id(node) in self.through_scene and outside:
            self.fail(f"the scene has no attribute {text!r}", node, rules=("the-scene",))
        steps = self.place_of(node)
        chain = tuple(x for x, _ in steps if x is not None) if steps is not None else ()
        kinds = {self.decls[k].kind for k in self.keys_named(text) if k in self.decls}
        if kinds & {"interface", "type", "motif", "variant"}:
            self.fail(
                f"{text} is a type, where a value is expected",
                node,
                rules=("where-types-are-written",),
            )
        if kinds & PAGE_KINDS:
            self.no_page_read(node)
        types = [
            self.named(text, node, index, {}, values, left=True)
            for index, values in self.copies(chain, {}, {})
            if self.reached(chain, values, set(), set())
        ]
        return union(*types) if types else UNKNOWN

    def compile_time(self, node: Node, local: frozenset = frozenset()) -> bool:
        """Whether an expression is known when compiling, in each copy and for each argument of
        the bodies around it (Rule known-when-compiling), though the prove step may not know its
        value. local holds the parameters of the functions inside it."""
        if _label(node) != "fn" and self.known(node) is not NOT_KNOWN:
            return True
        if isinstance(node, Ref):
            return node.decl in local or self.compile_time_name(node.decl, local)
        seen = self.keys_read.get(id(node))
        if seen is not None and seen[0] is node:
            if self.drawn_names.get(id(node)) is node:
                return False
            return all(self.compile_time_name(k, local) for k in seen[1])
        if not isinstance(node, Form) or not node.items:
            return True
        label, items = _label(node), node.items
        if label == "type-of":
            return True
        if label == "is" and len(items) == 3 and self.membership(node) is not NOT_KNOWN:
            return True
        if label == "if" and len(items) == 4 and isinstance(self.known(items[1]), bool):
            return self.compile_time(items[2] if self.known(items[1]) else items[3], local)
        if label == "or?" and len(items) > 2 and not self.exists_known(items[1], local):
            return False
        if label == "fn" and len(items) == 3:
            params = [items[1]] if isinstance(items[1], Def) else items[1].items
            return self.compile_time(items[2], local | {_param_key(p) for p in params})
        if label == "let" and len(items) == 3:
            pairs = items[1].items
            inner = local | {p.items[0].decl for p in pairs if self.compile_time(p.items[1], local)}
            return self.compile_time(items[2], inner)
        if label == "." and len(items) == 3:
            key = items[2].value if isinstance(items[2], StrLit) else None
            whole = _strip(without_none(self.type_of_node(items[1])))
            length = without_none(self.type_of_node(items[1]))
            if key == "length" and isinstance(length, ListT) and length.length is not None:
                return True
            if isinstance(whole, Obj) and whole.kind == "record" and key is not None:
                field = self.field_keys.get(whole.key, {}).get(key)
                return field is not None and self.compile_time_name(field, local)
            if self.attribute_known(node, local):
                return True
            if isinstance(whole, Obj) and not self.drawn_name(items[1]):
                # A member is an object, which is known when compiling, and the name of an
                # object and the list of its members are too.
                part = _strip(without_none(self.type_of_node(node)))
                if key in ("name", "members"):
                    return True
                if isinstance(part, Obj):
                    # A member chosen by a K that is known only while drawing is not.
                    return self.compile_time(items[2], local)
                return False
        return all(self.compile_time(x, local) for x in items)

    def note_attributes(self, node: Form, kind: str, template: Form | None = None) -> None:
        """Notes each attribute that a declaration sets, and the parts of a collection, for the
        reads of const attributes."""
        owner = _owner(node)
        if owner is None:
            return
        self.kind_of[owner] = kind
        labels = _merged(kind)["named"] if kind in SIGNATURES else FRAME_LABELS
        for x in node.items[2:]:
            label = _label(x)
            if label in labels and len(x.items) == 2:
                self.attributes_set[owner, label] = x.items[1]
        if kind == "text" and len(node.items) > 2 and _label(node.items[2]) != "doc":
            self.attributes_set[owner, "value"] = node.items[2]
        if kind in ("scene", "group", "row", "column", "formula"):
            self.parts_of[owner] = self.parts_in(node.items[2:])
        if template is None:
            return
        self.template_of[owner] = template
        given = {_label(x): x.items[1] for x in node.items[2:] if _label(x) and len(x.items) == 2}
        for prm in template.items[2].items:
            key = _param_key(prm)
            label = self.decls[key].text
            arg = given.get(label)
            if arg is None and key in self.const_params:
                arg = prm.items[2]
            if arg is None:
                # A default that is not const fills a free attribute (Rule const-value).
                continue
            if key in self.const_params and _label(arg) != "const":
                # The container that a const parameter fills is const (Rule const-value).
                arg = Form((Name(("const",), arg.pos), arg), arg.pos)
            self.attributes_set[owner, label] = arg
        while _label(template) == "variant":
            body = next((x for x in template.items[3:] if _label(x) not in ("as", "doc")), None)
            own = {_param_key(prm) for prm in template.items[2].items}
            for x in body.items[1:] if isinstance(body, Form) else ():
                if not _label(x) or len(x.items) != 2:
                    continue
                value = x.items[1]
                reads = any(isinstance(y, Ref) and y.decl in own for y in _walk_nodes(value))
                if not reads and _label(value) not in ("const", "free"):
                    # An attribute that reads no parameter of the variant is const (Rule
                    # motif-and-variant-types).
                    value = Form((Name(("const",), value.pos), value), value.pos)
                self.attributes_set.setdefault((owner, _label(x)), value)
            # The shape of a variant may be of another variant.
            template = self.templates.get(getattr(body.items[0], "decl", None)) if body else None

    def note_body(self, node: Form) -> None:
        """Notes the parts of a motif and the const parameters that its (as N) has as
        attributes."""
        self.parts_of[node.items[1].decl] = parts = self.parts_in(node.items[3:])
        for x in node.items[3:]:
            if _label(x) == "as" and len(x.items) == 2 and isinstance(x.items[1], Def):
                self.parts_of[x.items[1].decl] = parts
                for prm in node.items[2].items:
                    key = _param_key(prm)
                    if key in self.const_params:
                        ref = Ref(self.decls[key].text, key, x.pos)
                        value = Form((Name(("const",), x.pos), ref), x.pos)
                        self.attributes_set[x.items[1].decl, self.decls[key].text] = value

    def parts_in(self, items) -> list | None:
        """The name and the key of each object that a body declares, or None when a foreach makes
        some of them, so that their places are not known here."""
        out = []
        for x in _all_forms(items):
            if _label(x) == "foreach":
                return None
            owner = _owner(x)
            shape = _template_key(x.items[0]) in self.templates
            if owner is None or not (
                shape
                or _label(x) in SHAPE_ATTRIBUTES
                or _label(x) == "term"
                or _nullable_shape(x.items[0])
            ):
                continue
            if not isinstance(owner, int):
                # A shape with no name is proved as an expression, so it is noted here.
                template = self.templates[_template_key(x.items[0])] if shape else None
                self.note_attributes(x, _label(template if shape else x) or "", template)
            out.append((getattr(x.items[1], "text", None), owner))
        return out

    def object_read(self, node: Node):
        """For an expression that evaluates to one object, or to one of several by a name built
        from values: their keys, the arguments of the shapes declared with a motif that it reads
        through, by the keys of the parameters, and whether it is one object. None otherwise."""
        if isinstance(node, Ref):
            if node.decl in self.let_values:
                return self.object_read(self.let_values[node.decl])
            return (node.decl,), {}, True
        seen = self.keys_read.get(id(node))
        if seen is not None and seen[0] is node:
            return tuple(seen[1]), {}, False
        if _label(node) == "as" and len(node.items) == 3:
            return self.object_read(node.items[2])
        if _label(node) != "." or len(node.items) != 3:
            return None
        whole, k = self.object_read(node.items[1]), self.known(node.items[2])
        if whole is None or len(whole[0]) != 1 or isinstance(k, bool):
            return None
        (owner,), args, one = whole
        template = self.template_of.get(owner)
        if template is not None:
            keys = [_param_key(prm) for prm in template.items[2].items]
            given = {p: self.attributes_set.get((owner, self.decls[p].text)) for p in keys}
            args, owner = {**args, **given}, template.items[1].decl
        parts = self.parts_of.get(owner) or ()
        if isinstance(k, str):
            found = [key for name, key in parts if name == k]
        else:
            found = [parts[k][1]] if isinstance(k, int) and -len(parts) <= k < len(parts) else []
        return (tuple(found), args, one) if len(found) == 1 else None

    def const_attribute(self, owner, label: str) -> Node | None:
        """X for an attribute that is const when X is known when compiling: one written const@X,
        or with an expression X that reads a container or a built-in constant (Rules const-value
        and variables). None for a free attribute."""
        value = self.attributes_set.get((owner, label))
        if value is None or _label(value) == "free":
            return None
        if _label(value) == "const" and len(value.items) == 2:
            return value.items[1]
        return value if self.reads_container(value) else None

    def holds_what_is_read(self, t: Type, label: str) -> bool:
        """Whether a read of an attribute evaluates to what the attribute holds. A read of a
        position depends on the frames that apply to it too (Rule evaluation-is-pure), and a read
        of a shape that may not exist on whether it exists (Rule exists-when)."""
        whole = _strip(without_none(t))
        kind = whole.kind if isinstance(whole, Obj) else None
        return not has_none(t) and label not in ("x", "y", "pos", *POINTS_OF.get(kind, ()))

    def attribute_known(self, node: Form, local: frozenset) -> bool:
        """Whether a read of an attribute of an object reads a const one (Rule
        known-when-compiling)."""
        label, read = self.known(node.items[2]), self.object_read(node.items[1])
        if read is None or not isinstance(label, str):
            return False
        if not self.holds_what_is_read(self.type_of_node(node.items[1]), label):
            return False
        owners, args, _ = read
        saved = self.let_values
        self.let_values = {**saved, **{k: v for k, v in args.items() if v is not None}}
        try:
            return bool(owners) and all(self.owner_known(o, label, local) for o in owners)
        finally:
            self.let_values = saved

    def with_value_range(self, node: Form, t: Type) -> Type:
        """The type of a read of an attribute, with the range of its expression where the attribute
        is bound or const (Rule ranges)."""
        core = without_none(t)
        listed = isinstance(core, ListT)
        r = _rng(core.item if listed else core)
        if r is None or isinstance(core, Modular):
            return t
        label, read = self.known(node.items[2]), self.object_read(node.items[1])
        if read is None or not read[0] or not isinstance(label, str):
            return t
        if not self.holds_what_is_read(without_none(self.type_of_node(node.items[1])), label):
            return t
        found = []
        for owner in read[0]:
            value = self.const_attribute(owner, label)
            if value is None or (owner, label) in self.ranging:
                return t
            # An attribute that reads itself is an error of its own (Rule no-dependency-cycles).
            self.ranging.add((owner, label))
            try:
                v = without_none(self.type_of_node(value))
            finally:
                self.ranging.discard((owner, label))
            if listed != isinstance(v, ListT):
                return t
            found.append(_rng(v.item if listed else v))
        if None in found:
            return t
        inner = rg.meet(r, rg.hull(*found))
        if inner is None or Fraction(inner[0]) > Fraction(inner[1]):
            return t
        base = _ranged(_strip(core.item if listed else core), inner)
        out = ListT(base, core.length) if listed else base
        self.declared_reads[id(node)] = (node, t)
        return union(out, NONE) if has_none(t) else out

    def spread_over(self, owner, label: str) -> list | None:
        """The keys of the members of a collection whose spread a read of this label is (Rule
        spreads), and None for any other read."""
        whole = _strip(self.types.get(owner, UNKNOWN)) if isinstance(owner, int) else UNKNOWN
        parts = self.parts_of.get(owner)
        if not parts or not isinstance(whole, Obj) or whole.kind not in COLLECTION_ATTRIBUTES:
            return None
        own = COLLECTION_ATTRIBUTES[self.kind_of.get(owner, whole.kind)]
        if label in own or any(name == label for name, _ in parts):
            return None
        return None if all(self.member_lacks(k, label) for _, k in parts) else [k for _, k in parts]

    def member_lacks(self, owner, label: str) -> bool:
        """Whether a member of a collection is of a kind that has no attribute of this label, so
        that a spread holds none for it (Rule spreads)."""
        kind = self.kind_of.get(owner)
        collection = kind in COLLECTION_ATTRIBUTES
        return kind in SHAPE_ATTRIBUTES and not collection and label not in SHAPE_ATTRIBUTES[kind]

    def owner_known(self, owner, label: str, local: frozenset) -> bool:
        members = self.spread_over(owner, label)
        if members is not None:
            return all(
                self.member_lacks(m, label) or self.owner_known(m, label, local) for m in members
            )
        value = self.const_attribute(owner, label)
        if value is None or (owner, label) in self.working_out:
            return False
        self.working_out.add((owner, label))
        try:
            return self.compile_time(value, local)
        finally:
            self.working_out.discard((owner, label))

    def attribute_value(self, node: Form, env: dict, owner=None):
        """The value of a read of a const attribute. With an owner, the object is that one."""
        from mathterpiece.middle.evaluate import NotKnown

        label = self.known(node.items[2])
        read = ((owner,), {}, True) if owner is not None else self.object_read(node.items[1])
        if read is None or not read[2] or not isinstance(label, str):
            raise NotKnown
        (key,), args, _ = read
        members = self.spread_over(key, label)
        if members is not None:
            return [
                None if self.member_lacks(m, label) else self.attribute_value(node, env, m)
                for m in members
            ]
        t = self.types.get(key, UNKNOWN) if owner is not None else self.type_of_node(node.items[1])
        if not self.holds_what_is_read(t, label):
            raise NotKnown
        value = self.const_attribute(key, label)
        if value is None or (key, label) in self.working_out:
            raise NotKnown
        self.working_out.add((key, label))
        try:
            inner = {**self.values, **env}
            for k, arg in args.items():
                inner.pop(k, None)
                if arg is not None and (v := self.evaluate_in(arg, env)) is not NOT_KNOWN:
                    inner[k] = v
            return self.the_evaluator().evaluate(value, inner)
        finally:
            self.working_out.discard((key, label))

    def exists_known(self, node: Node, local: frozenset) -> bool:
        """Whether it is known when compiling if a shape that may not exist exists, for the first
        argument of an or? (Rule exists-when). Any other argument counts as known here."""
        t = self.types.get(node.decl, UNKNOWN) if isinstance(node, Ref) else UNKNOWN
        if not has_none(t) or not isinstance(_strip(without_none(t)), Obj):
            return True
        condition = self.exists_conditions.get(node.decl)
        return condition is not None and self.compile_time(condition, local)

    def compile_time_name(self, key: int, local: frozenset = frozenset()) -> bool:
        if key in self.values:
            return True
        d = self.decls.get(key)
        if d is None or d.kind == "font":
            return False
        if d.pos.line == 0 and d.text in ("rand", "rand-int", "choice", "shuffled"):
            return False
        if key in self.let_values:
            return self.compile_time(self.let_values[key], local)
        if key in self.foreach_of:
            listed = self.foreach_of[key].items[2]
            if _number(self.type_of_node(listed)) == 0 or self.compile_time(listed, local):
                return True
            # An item of a range whose start and gap are known is known in each copy.
            bound, _, gap = self.list_bound(listed)
            return bound is not None and gap is not None and self.compile_time(listed.items[1])
        if key in self.bodies:
            if key in self.calling_back:
                return True
            keys, body, _ = self.bodies[key]
            self.calling_back.add(key)
            try:
                return self.compile_time(body, frozenset(keys))
            finally:
                self.calling_back.discard(key)
        if d.kind == "binding":
            return key in self.const_params
        if d.kind == "variable":
            value = self.variable_values.get(key)
            return value is not None and self.compile_time(value, local)
        return True

    def same_durations(self, then: Node, other: Node) -> None:
        """The two branches of an if whose test is known only while drawing, when both are
        movements: the duration of the if must be known when compiling, so both branches last
        the same time, and have the same lag in a movement group (Rule known-durations)."""
        problem = self.different_times(self.known(then), self.known(other))
        if problem is not None:
            self.fail(problem, then, rules=("known-durations",))

    def different_times(self, a, b) -> str | None:
        """The error for the values of the two branches of such an if, or None."""
        if not (isinstance(a, tuple) and isinstance(b, tuple)):
            return None
        if not a[:1] == b[:1] == ("movement",):
            return None
        # A move with no duration of its own has that of the group around it (Rule
        # movement-defaults).
        first, second = (v[1] if v[3] else self.group_duration for v in (a, b))
        if first != second:
            return (
                "the two branches of an if whose test is known only while drawing last the same"
                f" time, not {_seconds(first)} and {_seconds(second)} seconds"
            )
        first, second = (self.group_lag if v[2] is None else v[2] for v in (a, b))
        if self.group_lag is not None and first != second:
            return (
                "the two branches of an if whose test is known only while drawing have the same"
                f" lag, not {first} and {second}"
            )
        return None

    def runs_never(self, branch: Node) -> bool:
        return id(branch) in self.never_run and id(branch) not in self.some_run

    def branches(self, test: Node, then: Node, other: Node):
        """The types of the two branches of an if, each checked with the range of each name of its
        test narrowed to the values for which it runs, and None for a branch that never runs
        (Rule if-narrowing and Rule narrowed-reads)."""
        out = []
        for holds, branch in ((True, then), (False, other)):

            def prove(holds=holds, branch=branch) -> Type:
                self.some_run[id(branch)] = branch
                self.tests_around.append((test, holds))
                try:
                    return self.expr(branch)
                finally:
                    self.tests_around.pop()

            out.append(self.where(test, holds, prove))
            if out[-1] is None:
                self.never_run[id(branch)] = branch
        return out[0], out[1]

    def where(self, test: Node, holds: bool, then):
        """What then returns with each name of a test narrowed to the values for which the test
        holds, or fails when holds is false, and None when it has no such values."""
        if _label(test) == "if" and len(test.items) == 4:
            # (and A B) is (if A B false), and (or A B) is (if A true B). Only one of its branches
            # may give a value that is not written there, and then both tests are known.
            ways = [
                (known, x)
                for known, x in ((True, test.items[2]), (False, test.items[3]))
                if self.known(x) is not (not holds)
            ]
            if len(ways) != 1:
                return then()
            known, x = ways[0]
            return self.where(test.items[1], known, lambda: self.where(x, holds, then))
        head = test.items[0] if isinstance(test, Form) and test.items else None
        if isinstance(head, Ref) and head.text == "not" and len(test.items) == 2:
            decl = self.decls.get(head.decl)
            if decl is not None and decl.kind == "builtin":
                return self.where(test.items[1], not holds, then)
        if (
            _label(test) == "is"
            and len(test.items) == 3
            and isinstance(test.items[1], Ref)
            and test.items[1].decl in self.types
        ):
            # In the branch taken when (is X T) is true, X has the type T as well as its own,
            # and in the other, X is known not to be in T (Rule membership).
            key = test.items[1].decl
            part = _split(self.types[key], self.type_(test.items[2]))[0 if holds else 1]
        elif (tested := self.none_test(test)) is not None:
            key, is_none = tested
            part = _split(self.types[key], NONE)[0 if holds == is_none else 1]
        elif (name := self.name_that_is_there(test, holds)) is not None:
            self.names_there.append(name)
            try:
                return then()
            finally:
                self.names_there.pop()
        else:
            found = self.narrowing(test)
            if found is None:
                return then()
            key, parts = found
            part = parts[0 if holds else 1]
            if part is not None:
                part = _ranged(_strip(without_none(self.types[key])), part)
        if part is None:
            return None
        saved = self.types[key]
        added = key not in self.before_narrowing
        self.before_narrowing.setdefault(key, saved)
        self.types[key] = part
        try:
            return then()
        finally:
            self.types[key] = saved
            if added:
                del self.before_narrowing[key]

    def membership(self, node: Form):
        """(is X T): true when the type of X lies wholly inside T, false when wholly outside it,
        told by the value of X when that is known, and otherwise NOT_KNOWN, worked out while drawing
        (Rule membership)."""
        wanted = self.type_(node.items[2])
        if is_fn(node.items[1]) and _untyped(node.items[1]):
            return self.built_in_is(node.items[1], wanted)
        t = self.expr(node.items[1])
        if t == UNKNOWN or wanted == UNKNOWN:
            return NOT_KNOWN
        v = self.known(node.items[1])
        inside, outside = _split(t, wanted, None if v is NOT_KNOWN else v)
        if outside is None:
            return True
        if inside is None:
            return False
        told = None if v is NOT_KNOWN else _value_is(v, wanted)
        return NOT_KNOWN if told is None else told

    def built_in_is(self, f: Form, wanted: Type) -> bool:
        """Whether a built-in function is in a type (Rule membership), given as an fn that calls
        it. It is in a function type when it takes its parameters and gives its result."""
        for w in _members(wanted):
            if not isinstance(w, FuncT) or w.params is None:
                continue
            try:
                t = self.with_hint(f, list(w.params), over_items=True)
            except CompileError:
                continue
            if isinstance(t, FuncT) and subtype(t.result, w.result):
                return True
        return False

    def value_is(self, node: Form, v) -> bool | None:
        """(is X T) for a value of X that the evaluator found."""
        if is_fn(node.items[1]) and _untyped(node.items[1]):
            return self.membership(node)
        t, wanted = self.type_of_node(node.items[1]), self.type_(node.items[2])
        if t == UNKNOWN or wanted == UNKNOWN:
            return None
        return _value_is(v, wanted)

    def none_test(self, test: Node) -> tuple[int, bool] | None:
        """For a test of whether a name is none, the key of the name, and whether the test holds
        when it is none."""
        x, is_none = self.tested_for_none(test) or (None, False)
        return (x.decl, is_none) if isinstance(x, Ref) and x.decl in self.types else None

    def name_that_is_there(self, test: Node, holds: bool) -> Node | None:
        """The read (. X name) that is not none when a test holds, or fails when holds is false, and
        None for any other test. The name of an object is const, so it is the same at each read."""
        if _label(test) == "is" and len(test.items) == 3:
            x, t = test.items[1], self.type_(test.items[2])
            there = t not in (NONE, UNKNOWN) and not has_none(t) if holds else t == NONE
        else:
            x, is_none = self.tested_for_none(test) or (None, False)
            there = holds != is_none
        reads = _label(x) == "." and len(x.items) == 3 and x.items[2] == StrLit("name")
        return x if reads and there else None

    def tested_for_none(self, test: Node) -> tuple[Node, bool] | None:
        """What a test compares with none, and whether the test holds when it is none: (none? X),
        (some? X), (= X none) and (!= X none)."""
        if not (isinstance(test, Form) and isinstance(test.items[0], Ref)):
            return None
        decl = self.decls.get(test.items[0].decl)
        if decl is None or decl.kind != "builtin":
            return None
        op, args = test.items[0].text, test.items[1:]
        if op in ("=", "!=") and len(args) == 2 and any(isinstance(x, NoneLit) for x in args):
            args = [x for x in args if not isinstance(x, NoneLit)]
        elif op not in ("none?", "some?"):
            return None
        return (args[0], op in ("none?", "=")) if len(args) == 1 else None

    def narrowing(self, test: Node):
        """For a test (OP N c) or (OP c N), the key of N and the parts of its range for which the
        test holds and fails."""
        if not (isinstance(test, Form) and len(test.items) == 3 and isinstance(test.items[0], Ref)):
            return None
        op = test.items[0].text
        decl = self.decls.get(test.items[0].decl)
        if op not in rg.FLIPPED or decl is None or decl.kind != "builtin":
            return None
        left, right = test.items[1], test.items[2]
        if isinstance(left, Ref) and left.decl in self.types and self.known(right) is not NOT_KNOWN:
            name, c = left, self.known(right)
        elif (
            isinstance(right, Ref)
            and right.decl in self.types
            and self.known(left) is not NOT_KNOWN
        ):
            name, c, op = right, self.known(left), rg.FLIPPED[op]
        else:
            return None
        t = self.types[name.decl]
        r, k = _rng(t), _number(without_none(t))
        if r is None or k not in (0, 1, 2) or not _is_plain_number(c):
            return None
        return name.decl, (rg.narrow(op, r, c, k), rg.narrow(rg.NEGATED[op], r, c, k))

    def known(self, node: Node):
        """The value of an expression known in the prove step, or NOT_KNOWN: literals, const
        variables, and the built-in functions applied to known values."""
        if self.text_values and isinstance(node, (Form, Name)):
            node, extra = self.with_built_values(node)
            if extra:
                saved = self.values
                self.values = {**saved, **extra}
                try:
                    return self.known(node)
                finally:
                    self.values = saved
        v = self.known_here(node)
        if v is not NOT_KNOWN or not isinstance(node, Form):
            return v
        head = node.items[0] if node.items else None
        if isinstance(head, Name) and id(head) in self.left_ids:
            # A call by a name that a copy of a foreach builds.
            found = next(
                (s[head.parts[0]] for s in reversed(self.name_scopes) if head.parts[0] in s), ()
            )
            if len(found) == 1:
                key = found[0][0]
                copy = self.copy_values_of.get((key, head.parts[0]), {})
                ref = Ref(head.parts[0], key, head.pos)
                saved, self.values = self.values, {**self.values, **copy}
                try:
                    return self.known(Form((ref, *node.items[1:]), node.pos))
                finally:
                    self.values = saved
        template = self.templates.get(head.decl) if isinstance(head, Ref) else None
        if template is not None and _label(template) == "animation":
            # A use of an animation is its body with each parameter replaced by its argument
            # (Rule animation-movements).
            params = template.items[2].items
            given = [x for x in node.items[1:] if not self.named_arg(x)]
            saved = dict(self.values)
            try:
                for k, prm in enumerate(params):
                    arg = (
                        given[k]
                        if k < len(given)
                        else (
                            prm.items[2] if isinstance(prm, Form) and len(prm.items) > 2 else None
                        )
                    )
                    value = self.known(arg) if arg is not None else NOT_KNOWN
                    if value is not NOT_KNOWN:
                        self.values[_param_key(prm)] = value
                body = [x for x in template.items[3:] if _label(x) not in ("as", "doc")]
                return self.known(body[0]) if body else NOT_KNOWN
            finally:
                self.values = saved
        from mathterpiece.middle.evaluate import NotKnown, TooDeep, holds_object

        evaluator = self.the_evaluator()
        try:
            v = evaluator.evaluate(node, self.values)
        except BadColor as e:
            self.bad_color(e)
        except TooDeep:
            # Rule call-depth-limit.
            self.fail(
                "a call known when compiling goes deeper than 256 calls",
                node,
                rules=("call-depth-limit",),
            )
        except (
            NotKnown,
            RecursionError,
            TypeError,
            ValueError,
            ZeroDivisionError,
            AttributeError,
            IndexError,
        ):
            # An expression that is evaluated before its type is found may hold values of a wrong
            # type, or too few of them: finding its type then gives the error.
            return NOT_KNOWN
        return NOT_KNOWN if holds_object(v) else v

    def with_built_values(self, node: Node) -> tuple:
        """The node with each name that names a copy whose value is known when compiling
        written as a reference to that value, and the values by the keys of those references."""
        extra: dict = {}

        def sub(x: Node) -> Node:
            text = None
            if isinstance(x, Name) and id(x) in self.left_ids and len(x.parts) == 1:
                text = x.parts[0]
            elif _label(x) == "name" and len(x.items) == 2:
                v = self.known(x.items[1])
                text = v if isinstance(v, str) else None
            if text is not None:
                for k in self.keys_named(text):
                    if (k, text) in self.text_values and not self.absent_at(k, text, {}):
                        ref = self.text_keys.setdefault((k, text), -(10**9) - len(self.text_keys))
                        extra[ref] = self.text_values[(k, text)]
                        return Ref(text, ref, x.pos)
                return x
            if isinstance(x, Form):
                items = tuple(sub(y) for y in x.items)
                if any(a is not b for a, b in zip(items, x.items, strict=True)):
                    return Form(items, x.pos)
            return x

        return sub(node), extra

    def object_name(self, key: int) -> str:
        from mathterpiece.middle.evaluate import NotKnown

        d = self.decls.get(key)
        if d is None or key < 0 and key not in self.member_keys:
            raise NotKnown
        return d.text

    def the_evaluator(self):
        from mathterpiece.middle.evaluate import Evaluator

        if self.evaluator is None:
            self.evaluator = Evaluator(self.decls, {})
            self.evaluator.modular = self.modular_ends
            self.evaluator.refuses_none = self.refuses_none
            self.evaluator.may_be_none = self.may_be_none
            self.evaluator.object_name = self.object_name
            self.evaluator.attribute = self.attribute_value
            self.evaluator.type_at = self.type_seen
            self.evaluator.type_of = self.type_of_node
            self.evaluator.value_is = self.value_is
        self.evaluator.animations = {
            k: t for k, t in self.templates.items() if _label(t) == "animation"
        }
        return self.evaluator

    def may_be_none(self, key: int) -> bool:
        return has_none(self.types.get(key, UNKNOWN))

    def refuses_none(self, key: int) -> bool:
        t = self.types.get(key, UNKNOWN)
        return t != UNKNOWN and not has_none(t)

    def modular_ends(self, x) -> tuple | None:
        """The ends of the modular type of a sum, or of a parameter by its key, or None."""
        if isinstance(x, int):
            return _modular_ends(self.types.get(x, UNKNOWN))
        seen = self.modular_nodes.get(id(x))
        return seen[1] if seen is not None and seen[0] is x else None

    def type_name(self, node: Node) -> str:
        """The name of the type of an expression, without its conditions, as type-of writes it."""
        t = _strip(self.type_of_node(node))
        if isinstance(t, Union):
            rest = sorted(str(m) for m in t.members if m != NONE)
            return "|".join(rest + (["none"] if NONE in t.members else []))
        return str(t)

    def known_here(self, node: Node):
        if isinstance(node, (IntLit, RealLit, ComplexLit)):
            return num.clamp(node.value)
        if isinstance(node, RatioLit):
            return num.clamp(num.ratio(node.value))
        if isinstance(node, (BoolLit, StrLit)):
            return node.value
        if isinstance(node, ColorLit):
            return node.value
        if isinstance(node, NoneLit):
            return None
        if isinstance(node, Ref):
            decl = self.decls.get(node.decl)
            if decl is not None and decl.kind == "builtin" and node.text in KNOWN_CONSTANTS:
                return KNOWN_CONSTANTS[node.text]
            return self.values.get(node.decl, NOT_KNOWN)
        label = _label(node) if isinstance(node, Form) else None
        if label == "is" and len(node.items) == 3:
            return self.membership(node)
        if label in ("list-of", "point-of"):
            items = [self.known(x) for x in node.items[1:]]
            if any(v is NOT_KNOWN for v in items):
                return NOT_KNOWN
            return items if label == "list-of" else tuple(items)
        if not isinstance(node, Form) or not node.items or not isinstance(node.items[0], Ref):
            return NOT_KNOWN
        decl = self.decls.get(node.items[0].decl)
        if decl is None or decl.kind != "builtin":
            return NOT_KNOWN
        label = node.items[0].text
        args = [self.known(x) for x in node.items[1:]]
        if any(a is NOT_KNOWN for a in args):
            return NOT_KNOWN
        numbers = all(
            isinstance(a, (int, Fraction, float, complex)) and not isinstance(a, bool) for a in args
        )
        try:
            if label == "not" and len(args) == 1 and isinstance(args[0], bool):
                return not args[0]
            if label in ("=", "!=") and len(args) == 2:
                same = args[0] == args[1]
                return same if label == "=" else not same
            if not numbers:
                return NOT_KNOWN
            if label in COMPARISONS and len(args) == 2:
                a, b = Fraction(args[0]), Fraction(args[1])
                return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[label]
            ops = {"+": num.add, "-": num.sub, "*": num.mul}
            if label in ops:
                return ops[label](*args)
            if label == "/" and len(args) == 2:
                v = num.div(*args)
                return NOT_KNOWN if v is None else v
        except (TypeError, ValueError, OverflowError):
            return NOT_KNOWN
        return NOT_KNOWN

    # Checks.

    def check(
        self,
        actual: Type,
        expected: Type,
        node: Node,
        what: str,
        argument: tuple[str, str] | None = None,
    ) -> None:
        """A value of type actual where expected is expected (Rule form-types), with the conditions
        left out: those are proved by the ranges. argument has the words for an argument of a call
        and the name of the function."""
        a, e = _strip(actual), _strip(expected)
        if isinstance(without_none(e), Obj) and without_none(e).kind == "interface":
            # Any value with the attributes that the interface lists, each of a subtype of the
            # listed type (Rule interfaces). The attributes of a record are checked here, and the
            # runtime reads those of the other values.
            got = without_none(a)
            if got == UNKNOWN or a == NONE and has_none(e) or self.has_duration(node, a, e):
                return
            if has_none(a) and not has_none(e):
                self.fail(
                    f"{what} may be none, and none is not allowed here: give it a default with"
                    " (or? value default)",
                    node,
                    rules=("form-types",),
                )
            # No list type is expected here, so a list next to it gives an empty one no type.
            self.has_items(actual, node, alone=True)
            wanted = [
                x
                for k in (without_none(e).key, *without_none(e).also)
                for x in self.interfaces.get(k, {}).items()
            ]
            for label, listed in wanted:
                t = self.held_attribute(got, label)
                if t is None or not subtype(_strip(t), _strip(listed)) or not self.meets(t, listed):
                    self.fail(
                        f"{what} has no attribute {label} of type {listed}",
                        node,
                        rules=("form-types",),
                    )
            return
        if self.has_duration(node, a, e):
            return
        if isinstance(without_none(e), Modular) and _number(without_none(a)) in (0, 1, 2):
            if has_none(a) and not has_none(e):
                self.fail(
                    f"{what} may be none, and none is not allowed here: give it a default with"
                    " (or? value default)",
                    node,
                    rules=("form-types",),
                )
            # A container of a modular type never refuses a number of its T: it brings it into
            # its interval (Rule modular-types).
            if not subtype(without_none(a), without_none(e).base):
                self.fail(
                    f"{what} is of type {a}, where {e} is expected",
                    node,
                    rules=("form-types", "modular-types"),
                )
            return
        if has_none(a) and not has_none(e) and a != NONE:
            # A value that may be none goes only where none is allowed (Rule
            # none-only-where-allowed): the callers that allow it pass an expected type with none.
            self.fail(
                f"{what} may be none, and none is not allowed here: give it a default with"
                " (or? value default)",
                node,
                rules=("form-types",),
            )
        if not subtype(without_none(a), e):
            self.fail(f"{what} is of type {a}, where {e} is expected", node, rules=("form-types",))
        if not self.meets(actual, expected, self.known(node)) and not self.meets_in_each_copy(
            expected, node
        ):
            if argument is not None:
                self.fail(
                    self.broken_argument(*argument, node, actual, expected),
                    node,
                    rules=("form-types",),
                )
            self.fail(
                f"{what} may break the conditions of {expected}{_range_in_words(actual)}",
                node,
                rules=("form-types",),
            )

    def check_argument(
        self, form: Form, label: str, actual: Type, expected: Type, node: Node
    ) -> None:
        """The check of an argument of a form. When the argument may be none and the form declares a
        shape, the error also gives the other fix, the shape declared H|none (Rule
        none-only-where-allowed), where that fix compiles."""
        try:
            argument = f"the argument {label}"
            self.check(actual, expected, node, argument, (argument, self.head_name(form)))
        except CompileError as e:
            a = _strip(actual)
            kind = self.kind_with_none(form)
            if a == NONE or not has_none(a) or has_none(expected) or kind is None:
                raise
            if _label(node) == "free":
                # A free argument never makes its shape none.
                raise
            try:
                self.check(a, self.unless_checked(union(expected, NONE), node), node, label)
            except CompileError:
                raise e from None
            name = form.items[1]
            named = isinstance(name, Def) and is_name(name.text)
            shape = name.text if named else f"the {kind}"
            self.fail(f"{e.msg}, or declare {shape} as {kind}|none", node, rules=("form-types",))

    def kind_with_none(self, form: Form) -> str | None:
        """The H of a shape that may be declared H|none, or None for any other form."""
        head = form.items[0]
        if id(form) in self.always_there:
            return None
        if isinstance(head, Ref):
            if head.decl not in self.template_attrs:
                return None
            if head.decl in self.keys_named(head.text):
                return head.text
            # A motif or a variant written through its file, as lib.m.
            file = self.decls[head.decl].pos.file
            return f"{file}.{head.text}" if file and self.keys_named(file) else None
        # A row and a column are of the type group, so row and column are no types (Rule
        # the-types).
        label = _label(form)
        return label if label in SHAPE_HEADS - {"row", "column"} else None

    def broken_argument(
        self, which: str, name: str, node: Node, actual: Type, expected: Type
    ) -> str:
        """The error for an argument of a call that the prover does not count as meeting the
        conditions of its parameter (Rule constraint-proof). It gives the value that breaks them
        only when the prove step knows that value."""
        t = without_none(expected)
        words = _limits_in_words(t)
        value = self.breaking_value(node, actual, expected)
        if value is not None:
            needs = f"needs it {words}" if words else f"takes {expected}"
            return f"{which} of {name} is {value}, and {name} {needs}"
        past = []
        if words and t.lo is not None:
            if not self.meets(actual, Refined(t.base, t.lo, None, t.lo_open)):
                lo = _shown(t.lo)
                past.append(f"{lo} or less" if t.lo_open else f"below {lo}")
        if words and t.hi is not None:
            if not self.meets(actual, Refined(t.base, None, t.hi, False, t.hi_open)):
                hi = _shown(t.hi)
                past.append(f"{hi} or more" if t.hi_open else f"above {hi}")
        if not past:
            return (
                f"{which} of {name} may break the conditions of {expected}: give what it reads"
                " such conditions too"
            )
        either = ", or " if t.lo_open or t.hi_open else " or "
        return (
            f"{which} of {name} may be {either.join(past)}{_range_in_words(actual)}, and"
            f" {name} needs it {words}: give what it reads conditions such as {_limits(t)}"
        )

    def breaking_value(self, node: Node, actual: Type, expected: Type) -> str | None:
        """The value of a node that breaks the conditions of the expected type, as it is written in
        a source, with the first copy of the foreach forms around the node where it has that value.
        None when the prove step knows no such value."""
        v = self.known(node)
        if v is not NOT_KNOWN:
            return None if v is None or self.meets(actual, expected, v) else _shown(v)
        if not self.loops_read([node]):
            return None
        # The tests around the node may read other foreach names than the node does.
        loops = self.loops_read([Form((node, *(t for t, _ in self.tests_around)))])
        direct, indirect = self.names_read(node)
        try:
            for values in self.loop_copies(loops, {}):
                reached = self.reached(tuple(loops), values, direct, indirect)
                if not reached or not self.tests_hold(values):
                    continue
                v = self.evaluate_in(node, self.with_lets(node, values))
                if v is NOT_KNOWN or v is None or self.meets(actual, expected, v):
                    continue
                names = [f.items[1] for f in loops if f.items[1].decl in values]
                copy = ", ".join(f"{n.text} = {self.shown_item(values[n.decl])}" for n in names)
                return f"{_shown(v)} for {copy}"
        except CompileError:
            # Another error of a copy, which the check of its own node gives.
            return None
        return None

    def shown_item(self, v) -> str:
        """The value of the name of a foreach, as it is written in a source."""
        from mathterpiece.middle.evaluate import ObjectValue

        if isinstance(v, ObjectValue):
            return self.decls[v.decl].text
        return _shown(v)

    def has_duration(self, node: Node, actual: Type, expected: Type) -> bool:
        """Whether an expression is a movement of the type expected, whose interfaces list a
        duration, as zero-duration does (Rule interfaces). The duration of a movement is a part of
        its value and not of its type."""
        e, v = _strip(without_none(expected)), self.known(node)
        if not _interfaces_of(e) or not isinstance(v, tuple) or v[:1] != ("movement",):
            return False
        a = _strip(without_none(actual))
        if e.kind != "interface" and not subtype(a, replace(e, also=())):
            return False
        listed = [self.interfaces.get(k, {}) for k in _interfaces_of(e)]
        return v[1] is not None and all(
            x.keys() == {"duration"} and _value_in(v[1], x["duration"]) for x in listed
        )

    def unless_checked(self, expected: Type, node: Node) -> Type:
        """The type that a value must have where expected is declared. Where it includes none, a
        value known only while drawing is none where it breaks the conditions, so it need not
        meet them (Rule unproved-conditions)."""
        if not has_none(expected) or self.known(node) not in (NOT_KNOWN, None):
            return expected
        if _label(node) == "type-of" or self.breaks_in_a_copy(expected, node):
            # The name of a type is known when compiling, and its type holds that string alone.
            return expected
        return _without_conditions(expected)

    def breaks_in_a_copy(self, expected: Type, node: Node) -> bool:
        """Whether the value of a node is known in some copy of the foreach forms around it, and
        breaks the conditions there, as it would with the copies written by hand (Rule
        unproved-conditions)."""
        loops = self.loops_read([node])
        if not loops:
            return False
        t = self.type_of_node(node)
        for values in self.loop_copies(loops, {}):
            v = self.evaluate_in(node, self.with_lets(node, values))
            if v is not NOT_KNOWN and v is not None and not self.meets(t, expected, v):
                return True
        return False

    def meets_in_each_copy(self, expected: Type, node: Node) -> bool:
        """Whether the value of a node is known in each copy of the foreach forms around it, and
        meets the conditions there, as it would with the copies written by hand (Rule
        unproved-conditions)."""
        loops = self.loops_read([node])
        if not loops:
            return False
        t = self.type_of_node(node)
        direct, indirect = self.names_read(node)
        for values in self.loop_copies(loops, {}):
            if not self.reached(tuple(loops), values, direct, indirect):
                continue
            v = self.evaluate_in(node, self.with_lets(node, values))
            if v is NOT_KNOWN or not self.meets(t, expected, v):
                return False
        return True

    @staticmethod
    def meets(actual: Type, expected: Type, value=None) -> bool:
        """Whether the prover counts the value as meeting the conditions of the expected type
        (Rule constraint-proof): a known value that meets them, a type with only those choices,
        or a range that lies inside the comparisons."""
        target = without_none(expected)
        if isinstance(target, Union):
            if actual == NONE:
                return True
            # A value of a union meets the conditions of one of its members (Rule what-a-type-is).
            if all(
                any(subtype(_strip(m), _strip(w)) and _Prover.meets(m, w) for w in _members(target))
                for m in _members(without_none(actual))
            ):
                return True
            known = value is not None and value is not NOT_KNOWN
            return known and _value_is(value, target) is True
        if isinstance(target, ListT) and isinstance(without_none(actual), ListT):
            have_list = without_none(actual)
            if target.length is not None:
                # A list meets (length n) when its known length is n (Rule constraint-proof).
                n = len(value) if isinstance(value, list) else have_list.length
                if n != target.length:
                    return False
            item = have_list.item
            if isinstance(value, list):
                # A list known when compiling meets the conditions when each item does.
                return all(_Prover.meets(item, target.item, v) for v in value)
            return _Prover.meets(item, target.item)
        if isinstance(target, Refined) and target.length is not None:
            # A string meets (length n) when it is known and has n items, or when its type
            # holds only strings of n items (Rule constraint-proof).
            have = without_none(actual)
            if isinstance(value, str):
                if len(value) != target.length:
                    return False
            elif have not in (NONE, UNKNOWN) and not has_length(have, target.length):
                return False
            if target.one_of is None and target.lo is None and target.hi is None:
                return True
        if isinstance(target, Refined) and target.one_of is not None:
            have = without_none(actual)
            if value is not None and value is not NOT_KNOWN:
                from mathterpiece.middle.evaluate import _equal

                return any(_equal(value, c) for c in target.one_of)
            # A value of a wider type, as a free string, is not proved to be a choice (Rule
            # constraint-proof).
            choices = Refined(target.base, one_of=target.one_of)
            return have == NONE or all(subtype(m, choices) for m in _members(have))
        if not isinstance(target, Refined) or (target.lo is None and target.hi is None):
            return True
        if isinstance(without_none(actual), NoRange) and not _is_plain_number(value):
            # A number whose range is not worked out is never counted as meeting a comparison.
            return False
        # A comparison is also met when the type of the value is a subtype of the expected type
        # with that comparison as its only condition (Rule constraint-proof). The range alone
        # cannot prove (> c) for a ratio, since the range of a ratio ends at c (Rule ranges).
        low = Refined(target.base, target.lo, None, target.lo_open, False)
        high = Refined(target.base, None, target.hi, False, target.hi_open)
        low_met = target.lo is None or subtype(without_none(actual), low)
        high_met = target.hi is None or subtype(without_none(actual), high)
        if low_met and high_met:
            return True
        if low_met or high_met:
            target = high if low_met else low
        have = _rng(without_none(actual))
        if _is_plain_number(value):
            # A value known when compiling meets the comparisons when it lies inside them.
            have = (value, value)
        if have is None:
            return True
        k = _number(target.base) or 0
        if k == 2:
            # A real holds an int or a ratio as the nearest real (Rule number-types), and the
            # nearest real to 10^150 is just below it.
            have = (num.to_real(have[0]), num.to_real(have[1]))
        want = rg.of_type(min(k, 2), target.lo, target.hi, target.lo_open, target.hi_open)
        if k in (1, 2):
            # A ratio has no next ratio, and the next real past an end may be clamped back onto
            # it, so an end that the comparison leaves out is met only by a range that stays
            # strictly inside it.
            if target.lo_open and target.lo is not None and Fraction(have[0]) <= target.lo:
                return False
            if target.hi_open and target.hi is not None and Fraction(have[1]) >= target.hi:
                return False
        return rg.inside(have, want)

    # Expressions.

    def expr(self, node: Node) -> Type:
        around = self.group_duration, self.group_lag
        if _label(node) == "with-lag":
            self.group_duration = self.given_default(node, "duration", 0)
            self.group_lag = self.given_default(node, "lag", 0.5)
        try:
            t = self._expr(node)
        finally:
            self.group_duration, self.group_lag = around
        if (
            isinstance(node, Form)
            and node.items
            and isinstance(node.items[0], Ref)
            and self.deep
            and any(isinstance(x, Ref) and x.decl in self.deep for x in _walk_nodes(node))
        ):
            # A call known in the prove step that goes deeper than the limit is an error where it
            # is written, whatever the form around it (Rule call-depth-limit).
            self.known(node)
        t = self.with_known_value(node, t)
        # The type of each node as proved, with the ranges of a narrowed branch, which the
        # lower step reads back instead of proving the node again. The node is kept with its
        # type, so that its id names no other node later.
        self.node_types[id(node)] = (node, t)
        return t

    def given_default(self, group: Form, label: str, usual: float):
        """The duration or the lag that the defaults of a movement group give to a member with none
        of its own (Rule movement-defaults)."""
        given = next((x for x in group.items[1:] if _label(x) == "defaults"), Form(()))
        own = next((d for d in given.items[1:] if _label(d) == label), None)
        known = self.known(own.items[1]) if own is not None and len(own.items) == 2 else usual
        return usual if known is NOT_KNOWN else known

    def with_known_value(self, node: Node, t: Type) -> Type:
        """The type of an item, a let or a call of an fn with the range of its value when that is
        known (Rule ranges). The other expressions have it from the ranges of their parts."""
        if not isinstance(node, Form) or not node.items or _number(t) not in (0, 1, 2):
            return t
        if _label(node) not in (".", "let") and _label(node.items[0]) != "fn":
            return t
        r = _rng(t)
        if r is not None and Fraction(r[0]) == Fraction(r[1]):
            return t
        v = self.known(node)
        if v is NOT_KNOWN or not _is_plain_number(v) or isinstance(_strip(t), Modular):
            return t
        return _ranged(_strip(t), (v, v))

    def type_seen(self, node: Node) -> Type | None:
        """The type of a node that the prove step has found already, or None."""
        seen = self.node_types.get(id(node))
        return seen[1] if seen is not None and seen[0] is node else None

    def type_of_node(self, node: Node) -> Type:
        """The type of a node as the prove step found it, or proved now for a node it never saw."""
        seen = self.node_types.get(id(node))
        if seen is not None and seen[0] is node:
            return seen[1]
        try:
            return self.expr(node)
        except CompileError:
            # A node that the prove step skipped, as a branch that never runs, whose type no
            # later step needs.
            return UNKNOWN

    def _expr(self, node: Node) -> Type:
        head = node.items[0] if isinstance(node, Form) and node.items else None
        # (text|none none …) declares a shape with no name.
        if _nullable_shape(head) is not None and any(
            isinstance(x, NoneLit) for x in node.items[1:2]
        ):
            self.fail(
                "a shape is declared in a body, and used by its name in an expression",
                node,
                rules=("contexts",),
            )
        # The name of a kind of object, such as circle, is a type too (Rule the-types).
        kind_name = isinstance(node, Name) and node.parts[0] in BUILTIN_TYPES
        if self.is_type_node(node) or kind_name and len(node.parts) == 1:
            self.fail(
                "a type is written where a value is expected",
                node,
                rules=("where-types-are-written",),
            )
        if isinstance(node, (IntLit, RatioLit, RealLit, ComplexLit)):
            self.within_the_limit(node)
        if isinstance(node, IntLit):
            return _ranged(INT, (num.clamp(node.value), num.clamp(node.value)))
        if isinstance(node, RatioLit):
            v = num.clamp(num.ratio(node.value))
            return _ranged(RATIO, (v, v))
        if isinstance(node, RealLit):
            v = num.clamp(node.value)
            return _ranged(REAL, (v, v))
        if isinstance(node, ComplexLit):
            return COMPLEX
        if isinstance(node, StrLit):
            # A string literal is of the type that holds its one value, so a choice is proved
            # where it is written (Rule constraint-proof).
            return Refined(STRING, None, None, one_of=(node.value,))
        if isinstance(node, BoolLit):
            return BOOL
        if isinstance(node, NoneLit):
            return NONE
        if isinstance(node, ColorLit):
            return COLOR
        if isinstance(node, Name) and id(node) in self.left_ids:
            return self.left_name(node)
        if isinstance(node, Ref) and node.decl in self.no_copies:
            self.fail(
                f"no declaration of {node.text!r} comes before this use",
                node,
                rules=("declare-before-use",),
            )
        if id(node) in self.name_types:
            return self.name_types[id(node)][1]
        if isinstance(node, Ref):
            decl = self.decls.get(node.decl)
            if decl is not None and decl.kind == "builtin":
                if node.text in KNOWN_CONSTANTS:
                    v = KNOWN_CONSTANTS[node.text]
                    return _ranged(REAL, (v, v))
                if node.text in CONSTANTS:
                    return CONSTANTS[node.text]
                # A built-in function named as a value is a function.
                return FuncT(None, UNKNOWN)
            if decl is not None and decl.kind == "animation":
                self.fail(
                    f"{node.text} is an animation, and not a movement: write ({node.text} …)",
                    node,
                    rules=("movement-names",),
                )
            if decl is not None and decl.kind in ("term", "built-term"):
                return self.types.get(node.decl, Obj("term"))
            if decl is not None and decl.kind in ("motif", "variant", "type", "interface"):
                self.fail(
                    f"{node.text} is a type, where a value is expected",
                    node,
                    rules=("where-types-are-written",),
                )
            if decl is not None and decl.kind in PAGE_KINDS:
                self.no_page_read(node)
            return self.types.get(node.decl, UNKNOWN)
        if not isinstance(node, Form) or not node.items:
            return UNKNOWN
        label = _label(node)
        items = node.items
        if label == "if" and len(items) != 4:
            self.fail("if takes a condition and two branches", node, rules=("forms",))
        if label == "if" and len(items) == 4:
            taken = self.known(items[1])
            if taken is True or taken is False:
                self.expr(items[1])
                # Only the branch taken is proved, and gives the type (Rule
                # known-condition-takes-one-branch), with what the test shows of each name in it.
                branch = items[2] if taken else items[3]
                t = self.where(items[1], taken, lambda: self.expr(branch))
                return self.expr(branch) if t is None else t
            test = self.expr(items[1])
            if has_none(_strip(test)):
                self.fail(
                    "the test of an if may be none", items[1], rules=("none-only-where-allowed",)
                )
            if not subtype(_strip(test), BOOL):
                self.fail(
                    f"the test of an if is of type {_strip(test)}, where bool is expected",
                    items[1],
                    rules=("form-types",),
                )
            a, b = self.branches(items[1], items[2], items[3])
            if a is None:
                return b
            if b is None:
                return a
            if _is_movement_type(a) and _is_movement_type(b):
                self.same_durations(items[2], items[3])
            # A test that is not known in the prove step proves both branches, so the if has
            # the types of both (Rule known-condition-takes-one-branch).
            return _of_both(a, b)
        if label == "foreach":
            return self.movement_copies(node, self.expr)
        if label == "let":
            if len(items) != 3:
                self.fail(
                    "a let where a value is expected holds one expression",
                    node,
                    rules=("form-template",),
                )
            return self.binder(node, self.expr)
        if label == "name" and len(items) == 2:
            return self.built_reference(node)
        if label == "list-of":
            ts = [self.expr(x) for x in items[1:]]
            if not ts:
                return ListT(UNKNOWN, 0)
            item = union(*(_strip(t) for t in ts))
            lengths = {t.length for t in ts if isinstance(t, ListT)}
            if all(isinstance(t, ListT) for t in ts) and len(lengths) == 1:
                # Every item is a list of known length m: the item type has (length m) (Rule
                # known-lengths).
                item = ListT(union(*(t.item for t in ts)), lengths.pop())
            rs = [_rng(t) for t in ts if t != NONE]
            if _number(without_none(item)) in (0, 1, 2) and all(r is not None for r in rs):
                # The item type holds the range of all the items (Rule list-item-ranges). An item
                # none adds only none to the type (Rule form-types).
                ranged = _ranged(without_none(item), rg.hull(*rs))
                item = union(ranged, NONE) if has_none(item) else ranged
            elif _number(without_none(item)) is not None:
                free = NoRange(without_none(item))
                item = union(free, NONE) if has_none(item) else free
            return ListT(item, len(ts))
        if label == "point-of":
            ts = [self.expr(x) for x in items[1:]]
            for t, x in zip(ts, items[1:], strict=False):
                if not subtype(_strip(without_none(t)), REAL):
                    self.fail(
                        f"a coordinate of a point is a real, not {_strip(t)}",
                        x,
                        rules=("coordinates",),
                    )
            return union(POINT, NONE) if any(has_none(t) for t in ts) else POINT
        if label == "fn":
            saved_hint = self.fn_hint
            # The lowering asks for the type of an fn again: it keeps the hint of its call.
            self.fn_hint = self.hints_seen.get(id(node))
            self.in_fn = True
            params = items[1]
            ps = self.params(params) if isinstance(params, Form) else self.params(Form((params,)))
            self.written_params[id(node)] = self.written
            self.in_fn = False
            self.fn_hint = saved_hint
            depths = self.depths
            if depths is not None and id(node) in depths.passed:
                depths.around += 1
                depths.calls.append((depths.around, None))
            elif depths is not None:
                # It is called where the function that receives it calls it, if at all.
                self.depths = depths.at_rest()
            try:
                body = self.expr(items[2]) if len(items) > 2 else UNKNOWN
            finally:
                if depths is not None and id(node) in depths.passed:
                    depths.around -= 1
                self.depths = depths
            return FuncT(tuple(ps), body)
        if label == "const" and len(items) == 2:
            return self.expr(items[1])
        if label == "is" and len(items) == 3:
            if self.membership(node) is NOT_KNOWN:
                self.expr(items[1])
            return BOOL
        if label == "as" and len(items) == 3:
            t = self.type_(items[1])
            self.expected_function(items[2], t)
            given = self.expr(items[2])
            if _modular_ends(t) is not None and _strip(without_none(given)) != _strip(
                without_none(t)
            ):
                # A modular type has no other type as a subtype, and an as changes no value.
                self.fail(
                    f"the expression of an as is of type {_strip(given)}, where {_strip(t)} is"
                    " expected",
                    items[2],
                    rules=("form-types", "modular-types"),
                )
            self.check(given, t, items[2], "the expression of an as")
            return t
        if label == "rec":
            return self.rec(node)
        if label in ("name", ".", "free", "or?", "type-of", "color-of", "move", "with-lag"):
            if label == "move" and len(items) > 1:
                # Before the type of the target, which the string decides.
                self.in_copies(items[1], items[1])
            for x in items[1:]:
                if isinstance(x, Form) and _label(x) in (
                    "to",
                    "duration",
                    "ease",
                    "lag",
                    "rounds",
                    "doc",
                ):
                    for v in x.items[1:]:
                        self.expected_function(v, EASE if _label(x) == "ease" else UNKNOWN)
                        self.expr(v)
                elif isinstance(x, Form) and _label(x) == "path":
                    # The type of the target gives the types of its parameters (move).
                    continue
                elif isinstance(x, Form) and _label(x) == "defaults":
                    for d in x.items[1:]:
                        for v in d.items[1:] if isinstance(d, Form) else ():
                            self.expected_function(v, EASE if _label(d) == "ease" else UNKNOWN)
                            self.expr(v)
                elif not isinstance(x, (StrLit,)):
                    self.expr(x)
            if label == ".":
                self.has_items(self.expr(items[1]), items[1])
                t = self.dot(node)
                t = without_none(t) if node in self.names_there else t
                return self.with_value_range(node, t)
            if label == "type-of":
                self.has_items(self.expr(items[1]), items[1])
                # The name of a type is known when compiling, so its type holds that string alone,
                # as that of a string literal does.
                return Refined(STRING, None, None, one_of=(self.type_name(items[1]),))
            if label == "color-of" and len(items) == 2:
                # A color when S is known when compiling, and color|none otherwise (Rule
                # form-types).
                v = self.known(items[1])
                if isinstance(v, str):
                    self.check_color(v, items[1])
                    return COLOR
                if self.copied_color(node):
                    return COLOR
                return union(COLOR, NONE)
            if label == "move":
                self.move(node)
                return Obj("movement")
            if label == "with-lag":
                self.with_lag(node)
                return Obj("movement-group")
            if label == "free" and len(items) == 2:
                return self.expr(items[1])
            if label == "or?" and len(items) > 2:
                # The first of its arguments that is not none: each argument without none, and
                # the last as it is (Rule range-rules).
                ts = [self.expr(x) for x in items[1:]]
                # The arguments after one that is never none are not used (Rule form-types).
                ts = ts[: next((k for k, t in enumerate(ts) if not has_none(t)), len(ts)) + 1]
                parts = [without_none(t) for t in ts[:-1] if t != NONE] + [ts[-1]]
                if UNKNOWN in parts:
                    return UNKNOWN
                rs = [_rng(without_none(t)) for t in parts]
                kinds = [_number(_strip(without_none(t))) for t in parts]
                if all(r is not None for r in rs) and all(k in (0, 1, 2) for k in kinds):
                    ranged = _ranged(Prim(NUMBERS[max(kinds)]), rg.hull(*rs))
                    return union(ranged, NONE) if has_none(ts[-1]) else ranged
                return union(*parts)
            return UNKNOWN
        fn = items[0]
        if isinstance(fn, Ref):
            decl = self.decls.get(fn.decl)
            if decl is not None and decl.kind == "builtin":
                return self.builtin_call(fn.text, node)
            if decl is not None and decl.pos.line == 0 and decl.text in RANDOM:
                for key in parameters_around(node):
                    what = _uncounted(self.types.get(key, UNKNOWN))
                    if what is not None:
                        self.fail(
                            "a random value depends on the parameters of the functions around it,"
                            f" and {self.decls[key].text} is {what}: write the random call in a"
                            " function of its own, as (func draw ((int k)) (rand 0 1)), and call"
                            " that function here",
                            node,
                            rules=("random-in-function",),
                        )
            if decl is not None and decl.pos.line == 0 and decl.text == "seed":
                self.fail("a seed is no function", node, rules=("form-types",))
            if decl is not None and decl.pos.line == 0 and decl.text == "dice-roll":
                if len(items) > 2:
                    self.fail("(dice-roll S) takes one seed", node, rules=("rand-module",))
                for x in items[1:]:
                    self.expr(x)
                return Obj("movement")
            if decl is not None and decl.pos.line == 0 and fn.text in SIGNATURES:
                result = self.signed_call(fn.text, node)
                if decl.text in ("rand", "rand-int"):
                    # From LO to HI when both are known in the prove step, from 0 to 1 for a rand
                    # with neither, and otherwise the whole number limit (Rule random-signatures).
                    given = [x for x in items[1:] if not self.named_arg(x)]
                    ends = [self.known(x) for x in given]
                    base = INT if decl.text == "rand-int" else REAL
                    if len(given) == 1:
                        self.fail(
                            f"({fn.text} LO HI) takes both LO and HI, or neither",
                            node,
                            rules=("random-signatures",),
                        )
                    if not given and decl.text == "rand":
                        return _ranged(REAL, (0.0, 1.0))
                    if len(ends) == 2 and all(_is_plain_number(v) for v in ends):
                        if ends[0] > ends[1]:
                            self.fail(
                                f"({fn.text} LO HI) evaluates to none for an LO above HI",
                                node,
                                rules=("none-for-known-arguments",),
                            )
                        return _ranged(base, (ends[0], ends[1]))
                    whole = _ranged(base, rg.whole(0 if base == INT else 2))
                    lo, hi = (_rng(without_none(self.type_of_node(x))) for x in given[:2])
                    if lo is None or hi is None or lo[1] > hi[0]:
                        # The ranges of LO and HI let LO be above HI, where the call is none (Rule
                        # none-without-ranges).
                        return union(whole, NONE)
                    return whole
                if decl.text == "choice":
                    # (choice xs) is none for an empty list, so it may be none unless the length
                    # of xs is known and above 0 (Rule none-without-ranges).
                    given = [x for x in items[1:] if not self.named_arg(x)]
                    whole = self.type_of_node(given[0]) if given else UNKNOWN
                    xs = without_none(whole)
                    if isinstance(xs, ListT) and (xs.length or 0) > 0:
                        # The range of the items of XS (Rule random-signatures).
                        return union(xs.item, NONE) if has_none(whole) else xs.item
                    if isinstance(xs, ListT) and xs.length == 0:
                        self.fail(
                            "(choice XS) evaluates to none for an XS with no items",
                            node,
                            rules=("none-for-known-arguments",),
                        )
                    return union(xs.item if isinstance(xs, ListT) else result, NONE)
                if decl.text == "shuffled":
                    given = [x for x in items[1:] if not self.named_arg(x)]
                    whole = self.type_of_node(given[0]) if given else UNKNOWN
                    xs = without_none(whole)
                    if isinstance(xs, ListT):
                        same = ListT(xs.item, xs.length)
                        return union(same, NONE) if has_none(whole) else same
                return result
            template = self.templates.get(fn.decl)
            if template is not None and _label(template) == "animation":
                # (A …): each argument is of the type of its parameter, conditions included.
                given = [x for x in items[1:] if not self.named_arg(x)]
                named = next((x for x in items[1:] if self.named_arg(x)), None)
                if named is not None:
                    self.fail(
                        "an animation takes its arguments in the order of its parameters, with no"
                        f" label: ({_label(named)} …) is not one",
                        named,
                        rules=("animation-movements",),
                    )
                for prm in template.items[2].items[len(given) :]:
                    if isinstance(prm, Form) and len(prm.items) > 2:
                        continue
                    if not _has_default(self.types.get(_param_key(prm), UNKNOWN)):
                        # Rule type-values: only a type with a default value may be left out.
                        self.fail(
                            f"the animation takes a value for its parameter"
                            f" {self.decls[_param_key(prm)].text}, whose type has no default",
                            node,
                            rules=("type-values",),
                        )
                if len(given) > len(template.items[2].items):
                    self.fail(
                        "too many arguments: the animation takes at most"
                        f" {len(template.items[2].items)}",
                        node,
                        rules=("parameters",),
                    )
                for x, prm in itertools.zip_longest(given, template.items[2].items):
                    if _param_key(prm) in self.key_params:
                        if x is not None or len(prm.items) > 2:
                            self.key_argument(prm.items[2] if x is None else x)
                pairs = zip(given, template.items[2].items, strict=False)
                for k, (x, prm) in enumerate(pairs, 1):
                    if _param_key(prm) in self.name_params and not self.compile_time(x):
                        self.fail(
                            f"{self.decls[_param_key(prm)].text} builds a name, so its argument is"
                            " known when compiling",
                            x,
                            rules=("names-from-values",),
                        )
                    expected = self.types.get(_param_key(prm), UNKNOWN)
                    if expected != UNKNOWN and not _is_seed_type(prm, self.seed_types):
                        self.expected_function(x, expected)
                        which = f"argument {k}", self.head_name(node)
                        self.check(self.expr(x), expected, x, "an argument of an animation", which)
                self.use_durations(template, given, node)
                self.use_writes(template, given, node)
                return self.template_type(fn)
            if template is not None and _label(template) in ("motif", "variant"):
                self.fail(
                    f"a shape of {fn.text} is declared in a body, and used by its name in an"
                    " expression",
                    node,
                    rules=("contexts", "form-types"),
                )
            if decl is not None and decl.kind in ("interface", "type"):
                self.fail(
                    f"{fn.text} is a type, where a value is expected",
                    node,
                    rules=("where-types-are-written", "form-types"),
                )
            t = self.types.get(fn.decl, UNKNOWN)
            takes = (t.params or ()) if isinstance(t, FuncT) else ()
            for x, want in zip(items[1:], takes, strict=False):
                self.expected_function(x, want)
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
                result = self.call(t, args, node, fn.decl)
                if fn.decl in self.movement_functions:
                    self.use_durations(self.movement_functions[fn.decl], items[1:], node)
                    deep = self.depth_at.get(node.pos, 1)
                    self.use_writes(self.movement_functions[fn.decl], items[1:], node, deep)
                return result
            if isinstance(t, FuncT) and decl is not None and decl.kind == "binding":
                self.fail(
                    f"{fn.text} is a func with no signature, so its result has no type: write"
                    " func[P… R]",
                    node,
                    rules=("function-types",),
                )
            if t != UNKNOWN and not isinstance(without_none(t), FuncT):
                # Rule form-types: the head of a call is a function.
                self.fail(
                    f"{fn.text!r} is a {_strip(t)}, not a function", node, rules=("form-types",)
                )
            return UNKNOWN
        if isinstance(fn, Form) and not fn.items:
            self.fail("the head of a call is a function", node, rules=("form-types",))
        if isinstance(fn, Form) and not self.is_type_node(fn) and _label(fn) != "type-union":
            if any(_untyped(f) for f in _fns(fn)):
                self.fail(
                    "a parameter of a fn may be a bare name only where a function is expected",
                    fn,
                    rules=("parameters",),
                )
            if _label(fn) == "fn" and isinstance(fn.items[1], Form):
                pairs = zip(fn.items[1].items, items[1:], strict=False)
                self.arguments_of_fns |= {_param_key(p): x for p, x in pairs}
            t = self.expr(fn)
            args = [self.expr(x) for x in items[1:]]
            if isinstance(t, FuncT) and t.params is not None:
                return self.call(t, args, node, None)
            if t != UNKNOWN and not isinstance(without_none(t), FuncT):
                self.fail(
                    f"the head of a call is a function, not {_strip(t)}",
                    node,
                    rules=("form-types",),
                )
            return UNKNOWN
        if isinstance(
            fn, (IntLit, RealLit, RatioLit, StrLit, BoolLit, ComplexLit, ColorLit, NoneLit)
        ):
            self.fail("the head of a call is a function", node, rules=("form-types",))
        if label == "font" and not (len(items) > 1 and isinstance(items[1], (NoneLit, Def))):
            self.fail("a font takes a name, or none", node, rules=("declared-names",))
        if label == "font" and isinstance(items[1], NoneLit):
            # A font with no name is a value (Rule font-parts).
            self.object(node, label)
            return Obj("font")
        for x in items[1:]:
            self.expr(x)
        if id(node) in self.unnamed:
            return _object_type(label)
        if label == "opt":
            self.fail("(opt …) is no expression", node, rules=("contexts",))
        if label in NOT_HEADS or label in DECLARED_ONLY or label in PAGE_KINDS:
            self.fail(f"a {label} is declared, and is no expression", node, rules=("contexts",))
        if label in SHAPE_ATTRIBUTES or label in ("scene", "formula", *DRAWN_VIEWS):
            self.fail(
                f"a {label} is declared in a body, and used by its name in an expression",
                node,
                rules=("contexts",),
            )
        # A head in left_ids is a name that a copy of a foreach may declare.
        built = id(fn) in self.left_ids and self.keys_named(label)
        if label not in (None, "const", "as", "doc") and not built:
            # The rewrite step leaves a (const) beside the value of a const parameter, and the
            # arguments of a listener and of a movement are read here too.
            self.fail(f"({label} …) is no expression", node, rules=("contexts",))
        if built:
            calls = [Form((Ref(label, k, fn.pos), *items[1:]), node.pos) for k in built]
            return union(*(self.expr(x) for x in calls))
        return UNKNOWN

    def declared_attribute(self, node: Form, label: str) -> Type:
        """The type that the signature of a shape gives an attribute, or that of a parameter."""
        kind = _nullable_shape(node.items[0]) or _label(node)
        spec = _merged(kind)["named"].get(label, {}) if kind in SIGNATURES else {}
        if "value" in spec:
            return signature_type(spec["value"])
        own = self.template_attrs.get(_template_key(node.items[0]), {})
        placed = label in ("x", "y") or label in FRAME_LABELS
        return own.get(label, REAL if placed else UNKNOWN)

    def rec(self, node: Form) -> Type:
        """A (rec …): a record whose attributes are all bound or const (Rule records)."""
        key = self.rec_keys.setdefault(id(node), ("rec", len(self.rec_keys)))
        self.fields[key] = fields = {}
        self.field_keys[key] = keys = {}
        self.open_scope(node.pos)
        try:
            for x in self.body_copies(node.items[1:]):
                if not isinstance(x, Form) or _label(x) == "doc":
                    continue
                kind = self.declaration_kind(x)
                if kind not in ("variable", "record"):
                    self.fail(
                        "the body of a rec holds only variables and records",
                        x,
                        rules=("contexts",),
                    )
                self.item(x)
                self.note_fields(x, {}, fields, keys)
                values = [v for v in x.items[2:] if not _is_condition(v)]
                const = any(_label(v) == "const" for v in x.items[2:])
                reads = any(self.reads_container(v, params=True) for v in values[:1])
                free = not reads or _label(values[0]) == "free"
                if kind == "variable" and not const and free:
                    self.fail(
                        "an attribute of a rec is bound or const: write const@X",
                        x,
                        rules=("records",),
                    )
        finally:
            self.close_scope()
        return Obj("record", key)

    def dot(self, node: Form) -> Type:
        """The type of (. X K) (Rule form-types)."""
        if len(node.items) != 3:
            return UNKNOWN
        value = without_none(self.expr(node.items[1]))
        whole = _strip(value)
        if whole == NONE:
            # Rule none-propagates.
            return NONE
        for m in whole.members if isinstance(whole, Union) else ():
            if isinstance(m, FuncT) or _number(m) in (0, 1, 2) or _strip(m) == BOOL:
                self.fail(f"a {_strip(m)} has no parts", node, rules=("form-types",))
        if isinstance(whole, FuncT) or _number(whole) in (0, 1, 2):
            if not isinstance(whole, FuncT) or self.known(node.items[2]) != "name":
                self.fail(f"a {whole} has no parts", node, rules=("form-types",))
        chooser = _strip(without_none(self.expr(node.items[2])))
        if chooser not in (UNKNOWN, STRING, INT):
            self.fail(
                "a part is chosen by a name, a string or an int",
                node.items[2],
                rules=("dot-name-part",),
            )
        if isinstance(value, ListT):
            whole = ListT(value.item, value.length)
        key = node.items[2]
        label = key.value if isinstance(key, StrLit) else None
        if label is None and isinstance(self.known(key), str):
            # A string known when compiling chooses an attribute or a member by name, as a
            # string literal does (Rule dot-name-part).
            label = self.known(key)
        if label is None and _strip(without_none(self.expr(key))) == STRING:
            envs = self.key_envs([key])
            if envs:
                # The string is known in each copy of the foreach forms around the read.
                texts = dict.fromkeys(self.text_in(key, env) for env in envs)
                parts = (StrLit(text, key.pos) for text in texts)
                return union(*(self.dot(Form((*node.items[:2], x), node.pos)) for x in parts))
            params = self.arguments(key)
            if self.chooses_attribute(whole) and not self.compile_time(
                key, params & self.const_params
            ):
                # A string chooses a member of a collection while drawing, but no attribute.
                self.fail(
                    "a string that chooses an attribute must be known when compiling: make the"
                    " parameter const"
                    if params
                    else "a string that chooses an attribute must be known when compiling",
                    key,
                    rules=("dot-name-part",),
                )
            if self.chooses_attribute(whole) and params:
                # A body is checked once, for every value of its parameters (Rule
                # check-bodies-once): each value of the type of the key chooses an attribute.
                t = without_none(self.expr(key))
                if not isinstance(t, Refined) or not t.one_of:
                    self.fail(
                        "a parameter that chooses an attribute takes one of a list of strings,"
                        " such as (string (one-of 'r' 'x'))",
                        key,
                        rules=("dot-name-part", "check-bodies-once"),
                    )
                parts = (StrLit(text, key.pos) for text in t.one_of)
                return union(*(self.dot(Form((*node.items[:2], x), node.pos)) for x in parts))
        # A part is none when the whole or the index is (Rules none-propagates and
        # may-evaluate-to-none).
        nullable = has_none(self.expr(node.items[1])) or has_none(self.expr(key))
        if isinstance(whole, Union):
            # K chooses an attribute only when every type in the union has it (Rule form-types).
            for m in whole.members:
                if label is not None and self.lacks(m, label):
                    self.fail(f"a {m} has no attribute {label!r}", key, rules=("form-types",))
            parts = [self.part_of(node, m, _strip(m), label) for m in value.members]
            t = union(*parts)
            return union(t, NONE) if nullable and t != UNKNOWN else t
        t = self.part_of(node, value, whole, label)
        return union(t, NONE) if nullable and t != UNKNOWN else t

    def check_channel(self, color: Node, label: str, at: Node) -> None:
        """A channel of a color known when compiling is an error when its light value and its
        dark value differ (Rule color-channels). A color known in each copy of a foreach
        is checked in each copy."""
        found = [self.known(color)]
        loops = self.loops_read([color]) if found[0] is NOT_KNOWN else []
        if loops:
            direct, indirect = self.names_read(color)
            found = [
                self.evaluate_in(color, self.with_lets(color, values))
                for values in self.loop_copies(loops, {})
                if self.reached(tuple(loops), values, direct, indirect)
            ]
        k = "rgba".index(label)
        for v in found:
            if not isinstance(v, str) or not v.startswith(colors.LIGHT_DARK):
                continue
            if colors.channels(colors.light(v))[k] == colors.channels(colors.dark(v))[k]:
                continue
            self.fail(
                f"the channel '{label}' of this color differs between its light value and its"
                " dark value, so it has no single value",
                at,
                rules=("color-channels",),
            )

    def chooses_attribute(self, whole: Type) -> bool:
        """Whether a string K of (. X K) always chooses an attribute of X, by the type of X."""
        if isinstance(whole, Obj):
            return whole.kind not in ("group", "row", "column", "scene", "formula")
        return isinstance(whole, ListT) or whole in PRIMITIVE_PARTS

    def arguments(self, node: Node) -> frozenset:
        """The parameters that a node reads, whose arguments are known at each use or call."""
        return frozenset(
            x.decl
            for x in _walk_nodes(node)
            if isinstance(x, Ref)
            and x.decl not in self.let_values
            and x.decl not in self.foreach_of
            and self.decls.get(x.decl) is not None
            and self.decls[x.decl].kind == "binding"
        )

    def lacks(self, t: Type, label: str) -> bool:
        """Whether a type has no attribute with this label."""
        if t in PRIMITIVE_PARTS:
            return label not in PRIMITIVE_PARTS[t]
        if _number(t) is not None:
            return True
        if not isinstance(t, Obj) or t.kind in ("group", "row", "column"):
            # The attributes of a collection depend on its members.
            return False
        if t.kind == "variant" and t.key in self.template_attrs:
            return label not in self.template_attrs[t.key] and self.lacks(
                self.variant_base(t), label
            )
        return (
            t.kind in SHAPE_ATTRIBUTES
            and label not in SHAPE_ATTRIBUTES[t.kind]
            and label not in EVERY_SHAPE
        )

    def has_name(self, node: Node) -> bool:
        """Whether an expression always evaluates to an object that is declared with a name, whose
        attribute name is then a string and never none (Rule objects)."""
        label = _label(node)
        if isinstance(node, Ref):
            given = self.let_values.get(node.decl) or self.arguments_of_fns.get(node.decl)
            if given is not None:
                return self.has_name(given)
            if node.decl in self.foreach_of:
                return self.items_have_names(self.foreach_of[node.decl].items[2])
            moves = _is_movement_type(without_none(self.type_of_node(node)))
            if node.decl in self.const_variables or not moves and node.decl in self.variable_values:
                # A variable that holds a movement may be free with any value.
                return self.has_name(self.variable_values[node.decl])
            d = self.decls.get(node.decl)
            if (own := self.selves.get(node.decl)) is not None:
                return own.items[1].decl not in self.nameless
            return d is not None and d.kind not in ("variable", "binding")
        if isinstance(node, Name) or label == "name":
            keys = self.keys_read.get(id(node), (node, ()))[1]
            return all(self.has_name(Ref("", k, node.pos)) for k in keys)
        if label == "if" and len(node.items) == 4:
            test = self.known(node.items[1])
            if isinstance(test, bool):
                return self.has_name(node.items[2 if test else 3])
            return all(map(self.has_name, node.items[2:]))
        if label == "or?":
            return all(map(self.has_name, node.items[1:]))
        if label in ("let", "as") and len(node.items) == 3:
            return self.has_name(node.items[2])
        if label != "." or len(node.items) != 3:
            return False
        whole, key = node.items[1:]
        part = key.value if isinstance(key, StrLit) else self.known(key)
        if not isinstance(part, str):
            if self.is_text(key):
                # A string chooses a member by its name.
                return bool(self.collections_of(whole))
            return self.items_have_names(whole, _rng(self.type_of_node(key)))
        t = _strip(without_none(self.type_of_node(whole)))
        if not isinstance(t, Obj):
            return False
        if t.kind == "record":
            field = self.field_keys.get(t.key, {}).get(part)
            return field is not None and self.has_name(Ref(part, field, node.pos))
        if t.kind == "formula":
            return True
        found = [m for form, env in self.collections_of(whole) for m in self.members(form, env)[0]]
        found += (self.motif_members(t) or ([], True))[0]
        return any(m.name == part for m in found)

    def items_have_names(self, listed: Node, at: tuple | None = None) -> bool:
        """Whether each object of a list or a collection is declared with a name. at has the range
        of the index, when only the items there are read."""
        if isinstance(listed, Ref) and listed.decl in self.let_values:
            return self.items_have_names(self.let_values[listed.decl], at)
        if _label(listed) == "list-of":
            found = [self.has_name(x) for x in listed.items[1:]]
        else:
            of_all = _label(listed) == "." and listed.items[2] == StrLit("members")
            forms = self.collections_of(listed.items[1] if of_all else listed)
            members = [self.members(form, env) for form, env in forms]
            if not members:
                return False
            found = [m.name is not None or m.built for ms, _ in members for m in ms]
            if len(members) != 1 or not members[0][1]:
                at = None
        n = len(found)
        if at is None or not rg.inside(at, (-n, n - 1)) or at[0] < 0 <= at[1]:
            return all(found)
        return all(found[int(at[0]) : int(at[1]) + 1 or None])

    def own_part(self, template: Form, label: str) -> Type:
        """The type of an attribute of a shape as the body of its motif or variant reads it: a
        parameter, a shape or a variable of the body, or an attribute of every such shape (Rule
        motif-shapes)."""
        for prm in template.items[2].items:
            if self.decls[_param_key(prm)].text == label:
                return self.types.get(_param_key(prm), UNKNOWN)
        for x in _body_declarations(template.items[3:]):
            if x.items[1].text == label:
                return self.types.get(x.items[1].decl, UNKNOWN)
        if label == "name":
            nameless = template.items[1].decl in self.nameless
            return union(STRING, NONE) if nameless else STRING
        if label in ("pos", "shift"):
            return POINT
        return REAL if label in ("x", "y") or label in FRAME_LABELS else UNKNOWN

    def part_of(self, node: Form, value: Type, whole: Type, label: str | None) -> Type:
        """The type of the part of a value of one type that the K of (. X K) chooses, with its
        label when K chooses by a string."""
        key = node.items[2]
        use = node.items[1]
        # The type of K, whose none makes the part none (dot).
        chosen = without_none(self.expr(key))
        template = self.templates.get(use.decl) if isinstance(use, Ref) else None
        own = use
        while isinstance(own, Ref) and own.decl in self.let_values:
            own = self.let_values[own.decl]
        if isinstance(own, Ref) and own.decl in self.selves and label is not None:
            return self.own_part(self.selves[own.decl], label)
        if template is not None and _label(template) == "animation":
            self.fail(
                f"{use.text} is an animation, and not a movement: write ({use.text} …)",
                use,
                rules=("movement-names",),
            )
        shape = isinstance(whole, Obj) and (
            whole.kind in SHAPE_ATTRIBUTES or whole.kind in ("motif", "variant", "shape")
        )
        if label == "name" and shape and not self.is_spread(node):
            return STRING if self.has_name(use) else union(STRING, NONE)
        if label == "name" and (isinstance(whole, FuncT) or _object_kind(whole) in WITH_NAME):
            if not (isinstance(whole, Obj) and "name" in self.fields.get(whole.key, ())):
                # Every object has the const attribute name (Rule objects).
                return STRING if self.has_name(use) else union(STRING, NONE)
        if isinstance(whole, Obj) and whole.kind in MOVEMENT_KINDS:
            if label != "duration":
                self.fail(f"a movement has no attribute {label!r}", key, rules=("form-types",))
            # The const duration of a movement, none when it never ends (Rule
            # movement-duration).
            v = self.known(use)
            if isinstance(v, tuple) and v[:1] == ("movement",):
                d = v[1]
                return NONE if d is None else _ranged(REAL, (d, d))
            return union(NONNEG, NONE)
        if isinstance(whole, Obj) and whole.kind in PAGE_KINDS:
            self.no_page_read(node)
        if isinstance(whole, Obj) and whole.kind in PAGE_KINDS and label is not None:
            if label in ("x", "y", "width", "height") and self.names_of_use(use) & self.fitted:
                self.fail(
                    f"a canvas with none of x, y, width and height has no attribute {label!r}",
                    key,
                    rules=("canvas-view-box",),
                )
            return self.page_attribute(whole.kind, label, key)
        t = UNKNOWN
        if whole == COLOR and label in PRIMITIVE_PARTS[COLOR]:
            self.check_channel(use, label, key)
        if whole == COLOR and label in PRIMITIVE_PARTS[COLOR]:
            t = UNIT
        elif whole == STRING and label == "length":
            t = _ranged(INT, (0, num.LIMIT))
        elif whole == POINT and label in ("x", "y"):
            t = REAL
        elif whole == POINT and label is None and _number(chosen) == 0:
            # An index outside -2 to 1 evaluates to none, as in a list of two reals.
            r = _rng(chosen)
            t = REAL if r is not None and rg.inside(r, (-2, 1)) else union(REAL, NONE)
        elif whole in (POINT, COMPLEX) and label == "mod":
            # The distance from [0 0], or the modulus (docs/spec/data-model.md).
            t = _ranged(REAL, (0.0, num.REAL_LIMIT))
        elif whole in (POINT, COMPLEX) and label == "arg":
            # An angle in degrees, none for [0 0] and 0 (Rule expressions-that-evaluate-to-none).
            t = union(ANGLE, NONE)
            if self.known(node.items[1]) is not None and self.known(node) is None:
                self.fail(
                    "the arg of 0 evaluates to none", node, rules=("none-for-known-arguments",)
                )
        elif whole == COMPLEX and label in ("re", "im"):
            t = REAL
        elif label is None and (whole in (STRING, COLOR, COMPLEX, BOOL) or _has_no_items(whole)):
            # An index chooses an item of a list, a coordinate of a point or a member (Rule
            # dot-name-part).
            self.fail(f"a {whole} has no items", key, rules=("form-types", "dot-name-part"))
        elif label is not None and not isinstance(whole, Obj) and self.lacks(whole, label):
            self.fail(f"a {whole} has no attribute {label!r}", key, rules=("form-types",))
        elif whole == Obj("shape") and label is not None:
            if label not in SHAPE_LABELS:
                # K may choose an attribute of a union only when every type in it has it.
                self.fail(
                    f"not every shape has the attribute {label!r}", key, rules=("form-types",)
                )
            t = _every_shape_type(label)
        elif isinstance(whole, Obj) and whole.kind == "variant" and label is not None:
            params = self.param_labels(self.templates[whole.key])
            base = self.variant_base(whole)
            if label in params:
                t = self.template_attrs[whole.key].get(label, UNKNOWN)
            elif base != whole:
                t = self.part_of(node, base, base, label)
        elif isinstance(whole, ListT):
            if label == "length":
                # A known length is the range of the length (Rule known-lengths).
                n = whole.length
                t = _ranged(INT, (n, n)) if n is not None else _ranged(INT, (0, num.LIMIT))
            elif label is None and _number(chosen) == 0:
                t = whole.item
                # An index outside -n to n - 1 evaluates to none, unless the length n is known
                # and the range of the index lies within it (Rule none-without-ranges).
                n, r = whole.length, _rng(chosen)
                if n == 0:
                    # The item type of an empty literal list is unknown, and a union with an
                    # unknown type drops none, so the type is none itself.
                    t = NONE
                elif n is None or r is None or not rg.inside(r, (-n, n - 1)):
                    t = union(t, NONE)
                xs, i = self.known(node.items[1]), self.known(key)
                if (
                    isinstance(xs, list)
                    and isinstance(i, int)
                    and not isinstance(i, bool)
                    and not -len(xs) <= i < len(xs)
                ):
                    self.fail(
                        f"the index {_shown(i)} is outside a list of {len(xs)} items",
                        key,
                        rules=("none-for-known-arguments",),
                    )
            elif label is not None:
                # A list has the one attribute length (Rule dot-name-part).
                self.fail(f"a list has no attribute {label!r}", key, rules=("dot-name-part",))
        elif whole == Obj("record") and label is not None:
            self.fail(
                f"a value of type record need not have the attribute {label!r}: declare an"
                " interface that lists it, and use that as the type",
                key,
                rules=("form-types",),
            )
        elif isinstance(whole, Obj) and whole.kind == "record" and whole.key in self.fields:
            if label is not None and label not in self.fields[whole.key]:
                self.fail(f"the record has no attribute {label!r}", key, rules=("form-types",))
            t = self.fields[whole.key].get(label, UNKNOWN)
        elif (
            isinstance(whole, Obj)
            and whole.kind in ("group", "row", "column", "scene")
            and label is not None
            and self.collections_of(node.items[1])
        ):
            t = self.collection_part(node.items[1], whole.kind, label, key)
        elif (
            isinstance(whole, Obj)
            and whole.kind in ("group", "row", "column", "scene")
            and label is None
            and self.collections_of(node.items[1])
        ):
            t = self.member_by(node.items[1], key)
        elif isinstance(whole, Obj) and whole.kind == "formula" and label in ("name", "doc"):
            t = STRING
        elif (
            isinstance(whole, Obj)
            and whole.kind == "formula"
            and isinstance(node.items[1], Ref)
            and label in self.formula_vars.get(node.items[1].decl, ())
        ):
            t = self.types.get(self.formula_vars[node.items[1].decl][label], UNKNOWN)
        elif (
            isinstance(whole, Obj)
            and whole.kind == "formula"
            and isinstance(node.items[1], Ref)
            and label is not None
            and label not in self.formula_vars.get(node.items[1].decl, ())
            and label not in ("name", "doc")
        ):
            marks = self.formula_marks.get(node.items[1].decl)
            if marks is not None and label not in marks:
                # A formula has one term for each mark in its string (Rule formula-terms).
                self.fail(
                    f"the formula has no term {label!r}: mark it with \\term{{{label}}}{{…}}",
                    key,
                    rules=("form-types",),
                )
            t = Obj("term")
            if label in self.absent_terms.get(node.items[1].decl, ()):
                t = union(t, NONE)
        elif isinstance(whole, Obj) and any(
            label in self.interfaces.get(k, ()) for k in whole.also
        ):
            t = next(
                self.interfaces[k][label] for k in whole.also if label in self.interfaces.get(k, ())
            )
        elif isinstance(whole, Obj) and whole.kind == "interface" and label is not None:
            attrs = self.interfaces.get(whole.key, {})
            if label not in attrs:
                # A value is read only through the attributes of its interface (Rule interfaces).
                self.fail(f"the interface has no attribute {label!r}", key, rules=("interfaces",))
            t = attrs[label]
        elif (
            isinstance(whole, Obj)
            and whole.kind in ("motif", "variant")
            and label is None
            and _number(_strip(without_none(chosen))) == 0
        ):
            self.fail(
                "a shape declared with a motif has no members, so no index chooses one",
                key,
                rules=("members",),
            )
        elif isinstance(whole, Obj) and whole.kind in ("motif", "variant") and label == "members":
            self.fail(
                "a shape declared with a motif has no members (Rule members)",
                key,
                rules=("members",),
            )
        elif isinstance(whole, Obj) and whole.kind == "motif" and label is not None:
            attrs = self.template_attrs.get(whole.key, {})
            if label in attrs:
                t = attrs[label]
            elif label in ("x", "y") or label in FRAME_LABELS:
                t = REAL
            elif label in ("pos", "shift"):
                # Every shape has a position, and every frame a shift (Rule motif-shapes).
                t = POINT
            elif None in attrs:
                t = UNKNOWN
            elif label in SPREAD_ATTRIBUTES:
                # An attribute that a collection may set is read on each shape of the body
                # (Rule motif-shapes): a list.
                body = self.motif_members(whole)
                t = UNKNOWN if body is None else self.spread_type(*body, label)
                if t is None:
                    self.fail(
                        f"no shape of the motif has the attribute {label!r}",
                        key,
                        rules=("spreads",),
                    )
            else:
                self.fail(
                    f"{label} is no attribute of a shape declared with a motif",
                    key,
                    rules=("form-types",),
                )
        elif (
            isinstance(whole, Obj) and whole.kind in ("group", "row", "column") and label == "shift"
        ):
            # Where the frame of a group moves it (Rule drag-group-shift).
            t = POINT
        elif whole == Obj("group") and label == "members":
            # A group given to a parameter, whose members are not known here (Rule members).
            t = ListT(Obj("shape"))
        elif (
            isinstance(whole, Obj)
            and whole.kind in ("group", "row", "column")
            and label
            in (
                "x",
                "y",
                "pos",
            )
        ):
            # A group has no position of its own: a spread over its members.
            t = ListT(POINT if label == "pos" else REAL)
        elif isinstance(whole, Obj) and whole.kind in SHAPE_ATTRIBUTES and label is not None:
            self.shape_attribute(whole.kind, label, key)
            t = SHAPE_ATTRIBUTES[whole.kind].get(label, POINT if label == "shift" else UNKNOWN)
        elif isinstance(whole, Obj) and whole.kind == "term" and label in ("tex", "name"):
            t = STRING
        elif isinstance(whole, Obj) and whole.kind == "term" and label is not None:
            self.shape_attribute("term", label, key)
            t = signature_type(_merged("term")["named"][label]["value"])
        elif whole == Obj("font") and label is not None:
            named = _merged("font")["named"]
            if label not in named:
                self.fail(f"a font has no attribute {label!r}", key, rules=("font-parts",))
            t = signature_type(named[label]["value"])
        return t

    def names_of_use(self, node: Node) -> set:
        """The keys of the declarations that a name may stand for."""
        if isinstance(node, Ref) and node.decl in self.let_values:
            return self.names_of_use(self.let_values[node.decl])
        if isinstance(node, Ref):
            return {node.decl}
        seen = self.keys_read.get(id(node))
        return set() if seen is None or seen[0] is not node else set(seen[1])

    def page_attribute(self, kind: str, label: str, at: Node) -> Type:
        """The type of an attribute of a view or of a control: its arguments that hold a value, and
        the step and the playing of a play or a stepper (Rule step-read)."""
        if label in ("name", "doc"):
            return STRING
        if kind in ("play", "stepper") and label in ("step", "playing"):
            return _ranged(INT, (0, num.LIMIT)) if label == "step" else BOOL
        spec = _merged(kind)["named"].get(label) if kind in SIGNATURES else None
        if spec is None or "value" not in spec:
            self.fail(f"a {kind} has no attribute {label!r}", at, rules=("form-types",))
        return signature_type(spec["value"])

    def shape_attribute(self, kind: str, label: str, at: Node) -> None:
        """A shape or a term has only the attributes of its kind (Rule form-types)."""
        named = set(_merged(kind)["named"])
        if kind != "term":
            # Those that no named argument sets alone (Rules frames, shape-attributes and
            # shape-signatures).
            named |= {"shift", "dash-offset"} | ({"value"} if kind == "text" else set())
        if label not in named and label not in SHAPE_ATTRIBUTES.get(kind, ()):
            self.fail(f"a {kind} has no attribute {label!r}", at, rules=("form-types",))

    def with_lag(self, node: Form) -> None:
        """Rule with-lag-signature: its lag, rounds and defaults, and members that are each a
        movement."""
        for x in node.items[1:]:
            label = _label(x)
            if label == "lag" and len(x.items) == 2:
                self.check(self.expr(x.items[1]), NONNEG, x.items[1], "the lag")
                self.known_time(x.items[1], "the lag of a movement group")
            elif label == "rounds" and len(x.items) == 2:
                t = self.expr(x.items[1])
                self.known_time(x.items[1], "the rounds of a movement group")
                if t != NONE:
                    self.check(
                        t, union(_ranged(INT, (1, num.LIMIT)), NONE), x.items[1], "the rounds"
                    )
                if self.rounds_take_no_time(node, x, self.known):
                    self.fail(NO_TIME_IN_A_ROUND, x, rules=("group-rounds",))
            elif label == "defaults":
                if len(x.items) < 2:
                    self.fail(
                        "the defaults of a movement group hold at least one item",
                        x,
                        rules=("with-lag-signature",),
                    )
                for d in x.items[1:]:
                    if _label(d) not in ("duration", "ease", "lag"):
                        self.fail(
                            "the defaults of a movement group hold only a duration, an ease and"
                            " a lag",
                            d,
                            rules=("with-lag-signature",),
                        )
                    if isinstance(d, Form) and len(d.items) == 2:
                        t = self.with_hint(d.items[1], [UNIT])
                        if _label(d) == "ease":
                            self.never_none(without_none(t), d.items[1], "an ease")
                        if _label(d) != "ease":
                            self.check(t, NONNEG, d.items[1], f"the {_label(d)}")
                            self.known_time(d.items[1], f"the {_label(d)} of a movement")
            elif label == "doc":
                continue
            elif label == "foreach":
                self.movement_copies(x, self.movement_member)
            else:
                self.movement_member(x)

    def rounds_take_no_time(self, group: Form, rounds: Form, known) -> bool:
        """Whether a movement group plays more than one round, and each lasts 0 seconds, so that
        its rounds would never let time pass (Rule group-rounds). known gives the value of an
        expression, or NOT_KNOWN."""
        n = known(rounds.items[1])
        if n is not None and not (_is_plain_number(n) and n > 1):
            return False
        one = known(Form(tuple(x for x in group.items if x is not rounds), group.pos))
        return isinstance(one, tuple) and one[:1] == ("movement",) and one[1] == 0

    def known_time(self, node: Node, what: str) -> None:
        """Rule known-durations, for an expression of a movement group. One that reads a parameter
        of an animation is checked at each use of the animation."""
        if not self.reads_animation_parameter(node) and self.read_while_drawing(node):
            self.fail(f"{what} is known when compiling", node, rules=("known-durations",))

    def movement_copies(self, node: Form, then) -> Type:
        """A foreach in a movement group. A name built from its name is known in each copy."""
        if self.plan is not None:
            return self.binder(node, then)
        self.plan_copies(node)
        try:
            return self.binder(node, then)
        finally:
            self.end_copies()

    def movement_member(self, x: Node, what: str = "a member of a movement group") -> Type:
        """A member of a movement group, or the body of an animation, which is a movement."""
        if isinstance(x, Form) and _label(x) in SHAPE_ATTRIBUTES:
            self.fail(f"{what} is a movement, not a shape", x, rules=("movement-arguments",))
        template = self.templates.get(x.decl) if isinstance(x, Ref) else None
        if template is not None and _label(template) == "animation":
            self.fail(
                f"{x.text} is an animation, and not a movement: write ({x.text} …)",
                x,
                rules=("movement-names",),
            )
        t = self.expr(x)
        if t != UNKNOWN and not _is_movement_type(without_none(t)):
            self.fail(f"{what} is a movement, not {_strip(t)}", x, rules=("movement-arguments",))
        return t

    def shown_items(self, items: list) -> None:
        """An item that a let or a foreach of the body of a canvas holds is a listener, or evaluates
        to what a canvas draws, as an item of the canvas itself (Rule canvas-signature)."""
        for x in items:
            label = _label(x)
            if label in ("let", "foreach"):
                self.shown_items(x.items[2 if label == "let" else 3 :])
            elif label not in LISTENER_HEADS and label != "doc":
                expected = signature_type(DRAWN_BY_A_CANVAS)
                t = self.type_of_node(x)
                # An item with no type is one that no expression may be, such as a declaration.
                self.check(self.expr(x) if t == UNKNOWN else t, expected, x, "an item of a canvas")

    def canvas_listeners(self, node: Form) -> None:
        """The listeners of a canvas: an on-view and an on-ready each with a movement (Rule
        view-listener-signatures), and an on-view that ends (Rule on-view-movement)."""
        for x in _all_forms(node.items[2:]):
            kind = _label(x)
            if kind in ("on-view", "on-ready", "on-live", "on-quiet"):
                movements = [y for y in x.items[1:] if self.is_movement_node(y)]
                self.no_animation_name(movements)
                if not movements:
                    self.fail(
                        f"an {kind} takes a movement",
                        x,
                        rules=("view-listener-signatures",),
                    )
                if kind == "on-view":
                    v = self.known(movements[0])
                    if isinstance(v, tuple) and v[:1] == ("movement",) and v[1] is None:
                        self.fail(
                            "the movement of an on-view ends, since the canvas is ready when it"
                            " does: play a loop from an on-ready",
                            movements[0],
                            rules=("on-view-movement",),
                        )

    def no_animation_name(self, movements: list) -> None:
        """The name of an animation is no movement (Rule movement-names)."""
        for x in movements:
            template = self.templates.get(x.decl) if isinstance(x, Ref) else None
            if template is not None and _label(template) == "animation":
                self.fail(
                    f"{x.text} is an animation, and not a movement: write ({x.text} …)",
                    x,
                    rules=("movement-names",),
                )

    def listener_movement(self, node: Form, kind: str) -> None:
        """Rule listener-signatures: a listener takes a movement, an instant for an on-drag and
        an on-pointermove, and the name of its (as N) stands for a point (Rule pointer-binding)."""
        for x in node.items[1:]:
            if _label(x) == "as" and len(x.items) == 2 and isinstance(x.items[1], Def):
                self.types[x.items[1].decl] = POINT
                self.pointers.add(x.items[1].decl)
                source = _strip(without_none(self.expr(node.items[1])))
                if isinstance(source, Obj) and source.kind == "term" and kind != "on-drag":
                    self.fail(
                        "an on-click, an on-enter or an on-leave on a term has no (as N)",
                        x,
                        rules=("pointer-binding",),
                    )
        movements = [x for x in node.items[1:] if self.is_movement_node(x)]
        self.no_animation_name(movements)
        if not movements:
            self.fail(
                f"an {kind} takes a movement",
                node,
                rules=("listener-signatures",),
            )
        before = node.items[1 : node.items.index(movements[0])]
        late = next((x for x in before[1:] if _label(x) not in ("as", "like")), None)
        if late is not None:
            # Rule form-template: the positional arguments come before the named ones.
            self.fail(
                f"the movement of an {kind} comes right after its source, before"
                f" ({_label(late)} …)",
                movements[0],
                rules=("form-template",),
            )
        if has_none(self.type_of_node(movements[0])):
            # A when whose test is known only while drawing may be none, which is no movement.
            self.fail(
                f"the movement of an {kind} is a movement, not none",
                movements[0],
                rules=("listener-signatures",),
            )
        if kind in ("on-drag", "on-pointermove"):
            v = self.known(movements[0])
            if isinstance(v, tuple) and v[:1] == ("movement",) and v[1] != 0:
                self.fail(
                    f"the movement of an {kind} is an instant, of duration 0",
                    movements[0],
                    rules=("listener-signatures",),
                )

    def is_movement_node(self, x: Node) -> bool:
        if _label(x) in MOVEMENT_HEADS:
            return True
        if _label(x) == "if" and len(x.items) == 4:
            # An if whose branches are movements is a movement (Rule the-types).
            return self.is_movement_node(x.items[2]) or self.is_movement_node(x.items[3])
        if _label(x) == "let" and len(x.items) == 3:
            return self.is_movement_node(x.items[2])
        if _label(x) == ".":
            return _is_movement_type(without_none(self.type_of_node(x)))
        head = x.items[0] if isinstance(x, Form) and x.items else x
        if x is not head and _label(head) == "fn" and len(head.items) == 3:
            return self.is_movement_node(head.items[2])
        called = self.types.get(head.decl) if isinstance(head, Ref) and x is not head else None
        if isinstance(called, FuncT) and _is_movement_type(without_none(called.result)):
            return True
        if isinstance(head, Ref):
            d = self.decls.get(head.decl)
            if d is not None and d.kind in ("animation", "movement"):
                return True
            return (
                d is not None
                and d.kind == "builtin"
                and head.text == "dice-roll"
                or head.decl in self.templates
                and _label(self.templates[head.decl]) == "animation"
            )
        return False

    def drag_target(self, node: Form) -> None:
        """Rule drag-group-shift: a collection is dragged by its shift, never by its pos, x or y."""
        for m in _all_forms(node.items[1:]):
            if _label(m) != "move" or len(m.items) < 2:
                continue
            for target in self.in_copies(m.items[1], m.items[1]):
                if _label(target) != "." or not isinstance(target.items[2], StrLit):
                    continue
                label = target.items[2].value
                whole = _strip(without_none(self.expr(target.items[1])))
                if (
                    label in ("pos", "x", "y")
                    and isinstance(whole, Obj)
                    and whole.kind in ("group", "row", "column")
                ):
                    self.fail(
                        f"a group has no {label} of its own: drag its shift, as"
                        " (on-drag g g.shift)",
                        target,
                        rules=("drag-group-shift",),
                    )

    def writes_parameter(self, target: Node) -> bool:
        """Whether a target is a parameter of an animation, or a part of the point, the list or
        the color that one holds, and no attribute of an object."""
        while _label(target) == "." and len(target.items) == 3:
            target = target.items[1]
            t = _strip(without_none(self.expr(target)))
            if t not in (POINT, COLOR, COMPLEX) and not isinstance(t, ListT):
                return False
        return (
            isinstance(target, Ref)
            and target.decl in self.animation_params
            and target.decl not in self.seed_params
        )

    def move(self, node: Form) -> None:
        """The value of the to of a move is of the type of its target, without its conditions
        (Rule expected-types)."""
        if len(node.items) < 2:
            return
        if self.writes_parameter(node.items[1]):
            # Rule animation-parameters: a parameter is a value, which no movement writes.
            self.fail(
                "a movement writes to no parameter of its animation",
                node.items[1],
                rules=("animation-parameters",),
            )
        copies = self.in_copies(node, node.items[1])
        if copies != [node]:
            for m in copies:
                self.move(m)
            return
        target = self.expr(node.items[1])
        self.no_drawn_name(node.items[1], "the target of a movement")
        root = node.items[1]
        while _label(root) == "." and len(root.items) == 3:
            root = root.items[1]
        if isinstance(root, Ref) and self.is_let_of_a_value(root):
            self.fail(
                f"{root.text} stands for a value, and a writer writes to a container",
                root,
                rules=("writable-targets",),
            )
        if isinstance(root, Ref) and root.decl in self.pointers:
            self.fail(
                f"{root.text} is the place of the pointer, and no container",
                root,
                rules=("writable-targets", "pointer-binding"),
            )
        d = self.decls.get(node.items[1].decl) if isinstance(node.items[1], Ref) else None
        if d is not None and d.kind in ("instance", *SHAPE_ATTRIBUTES):
            self.fail(
                f"{node.items[1].text!r} is a shape, and a writer writes to its attributes",
                node.items[1],
                rules=("writable-targets",),
            )
        copies = self.named_copies(node) or self.kinds_copies(node, target)
        if copies:
            for m in copies:
                self.move(m)
            return
        if _label(node.items[1]) == ".":
            whole = _strip(without_none(self.expr(node.items[1].items[1])))
            if isinstance(whole, Obj) and whole.kind in MOVEMENT_KINDS:
                # Rule movement-duration: the duration of a movement is const.
                self.fail(
                    "the duration of a movement is const, and no movement writes to it",
                    node.items[1],
                    rules=("movement-duration",),
                )
        if self.is_spread(node.items[1]) and isinstance(_strip(without_none(target)), ListT):
            # A write to a spread writes the value to each shape of the body (Rule spreads).
            target = self.written_type(node.items[1], without_none(target))
        to_none = isinstance(node.items[1], NoneLit)
        duration = next(
            (x.items[1] for x in node.items[2:] if _label(x) == "duration" and len(x.items) == 2),
            None,
        )
        if duration is not None and not to_none and not _gradual(without_none(target)):
            d = self.known(duration)
            if d is not NOT_KNOWN and _is_plain_number(d) and d != 0:
                # Rule discrete-targets: a value with nothing between it and another changes
                # at once.
                self.fail(
                    f"a movement of a {_strip(without_none(target))} changes it at once, so its"
                    " duration is 0",
                    duration,
                    rules=("discrete-targets",),
                )
        for x in node.items[2:]:
            label = _label(x)
            if label in ("to", "ease", "path") and to_none:
                self.fail(
                    f"a movement of none takes no ({label} …) (Rule movement-arguments)",
                    x,
                    rules=("movement-arguments",),
                )
            if not isinstance(x, Form) or len(x.items) != 2:
                continue
            value = x.items[1]
            if label == "to":
                # A target means its container, whose type has no none from a copy or a shape
                # that may be none (Rule what-a-name-means).
                held = self.container_type(node.items[1]) if not to_none else target
                if self.is_spread(node.items[1]) and isinstance(_strip(without_none(held)), ListT):
                    held = target
                self.check(self.expr(value), _strip(held), value, "the value of a to")
                msg = None if to_none else self.known_write(value, held, node.items[1])
                if msg is not None:
                    self.fail(msg, value, rules=("written-values",))
            elif label in ("duration", "lag"):
                # A duration that reads a parameter of an animation is checked here for every
                # value of the parameter (Rule check-bodies-once). Whether it is known when
                # compiling is checked at each use, with the arguments (Rule known-durations).
                if not self.reads_animation_parameter(value) and self.read_while_drawing(value):
                    self.fail(
                        f"the {label} of a movement is known when compiling",
                        value,
                        rules=("known-durations", "known-when-compiling"),
                    )
                self.check(self.expr(value), NONNEG, value, f"the {label}")
            elif label == "ease":
                t = without_none(self.with_hint(value, [UNIT]))
                self.never_none(t, value, "an ease")
                if t != UNKNOWN and not (
                    isinstance(t, FuncT) and (t.params is None or len(t.params) == 1)
                ):
                    self.fail(
                        "an ease is a function of one unit", value, rules=("movement-arguments",)
                    )
            elif label == "path":
                moved = _strip(without_none(target))
                t = without_none(self.with_hint(value, [moved, moved, REAL]))
                if not has_none(target):
                    self.never_none(t, value, "a path")
                if t != UNKNOWN and not isinstance(t, FuncT):
                    self.fail(
                        "a path is a function of two values and a real",
                        value,
                        rules=("movement-arguments",),
                    )
                if (
                    isinstance(t, FuncT)
                    and t.result != UNKNOWN
                    and not subtype(_strip(without_none(t.result)), _strip(without_none(target)))
                ):
                    self.fail(
                        f"a path evaluates to {_strip(t.result)}, not the type of the target",
                        value,
                        rules=("movement-arguments",),
                    )

    def never_none(self, t: Type, node: Node, what: str) -> None:
        if isinstance(t, FuncT) and has_none(t.result):
            self.fail(f"{what} may evaluate to none", node, rules=("none-only-where-allowed",))

    def reads_animation_parameter(self, node: Node) -> bool:
        return bool(self.animation_params) and any(
            isinstance(x, Ref) and x.decl in self.animation_params for x in _walk_nodes(node)
        )

    def values_of_copy(self, use: Form) -> dict:
        """The values of the names of the foreach forms and of the lets around an animation whose
        name a string builds, in the copy that a use names."""
        head = use.items[0]
        if not isinstance(head, Ref) or head.decl not in self.templates or head.decl > 0:
            return {}
        env = self.copy_values_of.get((head.decl, head.text.rpartition(".")[2]), {})
        return self.with_lets(self.templates[head.decl], env)

    def use_durations(self, template: Form, given: list, node: Form) -> None:
        """The durations and lags of the body of an animation, or of a function that evaluates to
        a movement, that read its parameters, with the arguments of one use in place of them: each
        known when compiling, and not below 0 (Rules known-durations and animation-movements)."""
        params = template.items[2].items
        keys = {_param_key(p) for p in params}
        values = self.values_of_copy(node)
        # The parameters whose arguments read a parameter of the body around the use. The expand
        # step checks them, with the arguments of that parameter.
        later = set()
        for k, prm in enumerate(params):
            arg = (
                given[k]
                if k < len(given)
                else (prm.items[2] if isinstance(prm, Form) and len(prm.items) > 2 else None)
            )
            if arg is None:
                from mathterpiece.middle.lower import _default_value

                # A parameter left out holds the default value of its type (Rule type-values).
                v = _default_value(self.types.get(_param_key(prm), UNKNOWN))
            else:
                v = self.known(arg)
                if v is NOT_KNOWN and not self.read_while_drawing(arg) and self.reads_binding(arg):
                    later.add(_param_key(prm))
            values[_param_key(prm)] = v
        for m in self.nodes_of_use(template, values):
            label = _label(m)
            if label not in ("move", "with-lag", "defaults"):
                continue
            for x in m.items[2 if label == "move" else 1 :]:
                times = ("lag", "rounds") if label == "with-lag" else ("duration", "lag")
                if _label(x) not in times or len(x.items) != 2:
                    continue
                if not any(isinstance(r, Ref) and r.decl in keys for r in _walk_nodes(x.items[1])):
                    continue
                if any(isinstance(r, Ref) and r.decl in later for r in _walk_nodes(x.items[1])):
                    continue
                if any(
                    isinstance(r, Ref) and values.get(r.decl) is NOT_KNOWN
                    for r in _walk_nodes(x.items[1])
                ):
                    self.fail(
                        f"the {_label(x)} of a movement is known when compiling, and an argument"
                        " that it reads is not",
                        node,
                        rules=("known-durations",),
                    )
                saved = dict(self.values)
                self.values.update({k: v for k, v in values.items() if v is not NOT_KNOWN})
                try:
                    v = self.known(x.items[1])
                finally:
                    self.values = saved
                if _label(x) == "rounds" and v is None:
                    continue
                if v is NOT_KNOWN or not _is_plain_number(v) or v < 0:
                    self.fail(
                        f"the {_label(x)} of a movement is a number of at least 0",
                        node,
                        rules=("known-durations",),
                    )

    def reads_binding(self, node: Node) -> bool:
        """Whether an expression reads a parameter, or the name of a let or a foreach."""
        refs = (x for x in _walk_nodes(node) if isinstance(x, Ref))
        return any(d.kind == "binding" for r in refs if (d := self.decls.get(r.decl)) is not None)

    def nodes_of_use(self, template: Form, values: dict) -> list[Node]:
        """Each node of the body of an animation, and each node of the body of a function that runs
        for the arguments of one call (Rule known-condition-takes-one-branch). values holds the
        value of each parameter, or NOT_KNOWN."""
        if _label(template) == "animation":
            return list(_walk_nodes(template))
        out: list[Node] = []
        saved = self.values
        self.values = {**saved, **{k: v for k, v in values.items() if v is not NOT_KNOWN}}

        def walk(x: Node) -> None:
            out.append(x)
            items = x.items if isinstance(x, Form) else ()
            if (
                _label(x) == "if"
                and len(items) == 4
                and isinstance(test := self.known(items[1]), bool)
            ):
                items = (items[1], items[2 if test else 3])
            for y in items:
                walk(y)

        try:
            for x in template.items[3:]:
                walk(x)
        finally:
            self.values = saved
        return out

    def known_write(self, value: Node, target: Type, name: Node, items: bool = False) -> str | None:
        """The error for a written value that is known when compiling and breaks a condition of
        its target, or None. The runtime brings into the conditions only the values that it
        learns while drawing (Rule written-values). items is true when the value is written as an
        item of the target."""
        if self.compile_time(name) or isinstance(name, Ref) and name.decl in self.variable_values:
            # A target that is not free is an error of Rule writable-targets, and its type holds
            # the range of its value instead of its declared conditions.
            return None
        if isinstance(name, Ref) and not items:
            target = self.before_narrowing.get(name.decl, target)
        found = [self.known(value)]
        loops = self.loops_read([value]) if found[0] is NOT_KNOWN else None
        if loops:
            # A value known in each copy of a foreach, as with the copies written by hand.
            found = [
                self.evaluate_in(value, self.with_lets(value, c))
                for c in self.loop_copies(loops, {})
            ]
        for v in found:
            if v is NOT_KNOWN or v is None:
                continue
            broken = self.broken_condition(self.expr(value), target, v, items)
            if broken is not None:
                return _broken_message(v, name, broken)
        return None

    def broken_condition(
        self, actual: Type, target: Type, v, items: bool = False
    ) -> tuple[str, bool] | None:
        """The first condition of the target that the known value v breaks, and whether it is a
        condition of the items of the target, or None."""
        t = without_none(target)
        if isinstance(t, ListT):
            if not isinstance(v, list):
                return None
            if t.length is not None and len(v) != t.length:
                return f"(length {t.length})", items
            have = without_none(actual)
            item = have.item if isinstance(have, ListT) else UNKNOWN
            for x in v:
                broken = self.broken_condition(item, t.item, x, True)
                if broken is not None:
                    return broken
            return None
        if isinstance(t, Union):
            if self.meets(actual, t, v):
                return None
            found = (self.broken_condition(actual, m, v, items) for m in _members(t))
            return next((b for b in found if b is not None), None)
        if not isinstance(t, Refined):
            return None
        for text, single in (
            (f"(length {t.length})", Refined(t.base, length=t.length)),
            (
                f"({'>' if t.lo_open else '>='} {_shown(t.lo)})",
                Refined(t.base, lo=t.lo, lo_open=t.lo_open),
            ),
            (
                f"({'<' if t.hi_open else '<='} {_shown(t.hi)})",
                Refined(t.base, hi=t.hi, hi_open=t.hi_open),
            ),
            (
                f"(one-of {' '.join(_shown(c) for c in t.one_of or ())})",
                Refined(t.base, one_of=t.one_of),
            ),
        ):
            if single != Refined(t.base) and not self.meets(actual, single, v):
                return text, items
        return None

    def use_writes(
        self, template: Form, given: list, node: Form, rest: int = 1, seen: set | None = None
    ) -> None:
        """The to of each movement of the body of an animation, or of a function that evaluates to
        a movement, that reads its parameters, with the arguments of one use in place of them: when
        it is known when compiling, it meets the conditions of its target (Rule written-values).
        rest is the greatest depth of a call of a function that calls itself, and seen holds the
        uses already checked."""
        seen = set() if seen is None else seen
        values = self.values_of_copy(node)
        for k, prm in enumerate(template.items[2].items):
            arg = (
                given[k]
                if k < len(given)
                else (prm.items[2] if isinstance(prm, Form) and len(prm.items) > 2 else None)
            )
            v = self.known(arg) if arg is not None else NOT_KNOWN
            if v is not NOT_KNOWN:
                values[_param_key(prm)] = v
        use = (id(template), repr(sorted(values.items(), key=repr)))
        if not values or use in seen or len(seen) == MOST_USES:
            return
        seen.add(use)
        for m in self.nodes_of_use(template, values):
            head = m.items[0] if isinstance(m, Form) and m.items else None
            key = head.decl if isinstance(head, Ref) else None
            inner = self.movement_functions.get(key, self.evaluator.animations.get(key))
            if inner is not None:
                deep = rest - 1 if inner is template else self.depth_at.get(m.pos, 1)
                if deep == 0:
                    continue
                saved = dict(self.values)
                self.values.update(values)
                try:
                    self.use_writes(inner, list(m.items[1:]), node, deep, seen)
                finally:
                    self.values = saved
                continue
            if _label(m) != "move" or len(m.items) < 2 or isinstance(m.items[1], NoneLit):
                continue
            for x in m.items[2:]:
                if _label(x) != "to" or len(x.items) != 2:
                    continue
                if not any(isinstance(r, Ref) and r.decl in values for r in _walk_nodes(x)):
                    continue
                saved = dict(self.values)
                self.values.update(values)
                try:
                    msg = self.known_write(x.items[1], self.container_type(m.items[1]), m.items[1])
                finally:
                    self.values = saved
                if msg is not None:
                    kind = "animation" if _label(template) == "animation" else "function"
                    self.fail(f"{msg} in the body of the {kind}", node, rules=("written-values",))

    def read_while_drawing(self, node: Node) -> bool:
        """Whether an expression reads a variable that is not const, an attribute of a shape, or
        calls a random function, so that its value is known only while drawing."""
        if self.compile_time(node):
            return False
        for x in _walk_nodes(node):
            if not isinstance(x, Ref):
                continue
            d = self.decls.get(x.decl)
            if d is None:
                continue
            if d.kind == "variable" and x.decl not in self.values:
                return True
            if d.kind in SHAPE_ATTRIBUTES or d.kind in ("instance", "record"):
                return True
            if d.pos.line == 0 and d.text in ("rand", "rand-int", "choice", "shuffled"):
                return True
        return False

    def call(self, t: FuncT, args: list[Type], node: Form, key: int | None = None) -> Type:
        value = key is None or self.decls.get(key) is not None and self.decls[key].kind == "binding"
        if len(args) > len(t.params) or value and len(args) != len(t.params):
            # A function value has no defaults, so a call of one passes every argument.
            self.fail(
                f"the function takes {len(t.params)} arguments, not {len(args)}",
                node,
                rules=("parameters",),
            )
        if not value and key in self.bodies:
            for k, p in list(zip(self.bodies[key][0], t.params, strict=False))[len(args) :]:
                if k not in self.with_default and not _has_default(p):
                    self.fail(
                        f"the parameter {self.decls[k].text} has no default, so it needs an"
                        " argument",
                        node,
                        rules=("type-values",),
                    )
        propagates = False
        name = getattr(node.items[0], "text", "the function")
        for k, (a, p, x) in enumerate(zip(args, t.params, node.items[1:], strict=False), 1):
            if has_none(_strip(a)) and not has_none(_strip(p)):
                propagates = True
                a = without_none(a)
            self.check(a, p, x, "an argument", (f"argument {k}", name))
        if key in self.bodies:
            for k, x in zip(self.bodies[key][0], node.items[1:], strict=False):
                if k in self.const_params:
                    self.known_argument(x, self.decls[k].text)
        self.depth_proof(node.items[0], args, node.items[1:], node)
        result = t.result
        if (
            key in self.bodies
            and key not in self.calling
            and _rng(result) is not None
            or (
                key in self.bodies
                and key not in self.calling
                and _number(without_none(result)) is not None
            )
        ):
            result = self.call_range(key, args, t)
        return union(result, NONE) if propagates else result

    def call_range(self, key: int, args: list[Type], t: FuncT) -> Type:
        """The type of a call with the range of its body worked out again, each parameter taking
        the range of its argument, and the range of the result type (Rule range-rules)."""
        if self.ranges_given is not None:
            return self.call_range_once(key, args, t)
        self.ranges_given = {}
        try:
            return self.call_range_once(key, args, t)
        finally:
            self.ranges_given = None

    def call_range_once(self, key: int, args: list[Type], t: FuncT) -> Type:
        """What call_range gives. Each such call is worked out once within the outermost of them,
        since the time would double with each function that calls the one before it twice."""
        keys, body, declared = self.bodies[key]
        saved = {k: self.types.get(k) for k in keys}
        for k, a, p in zip(keys, args, t.params, strict=False):
            ra, rp = _rng(without_none(a)), _rng(p)
            if ra is not None and rp is not None and _number(p) is not None:
                self.types[k] = _ranged(_strip(p), rg.meet(ra, rp))
        evaluator = self.the_evaluator()
        names = (*keys, *(k for k in evaluator.names_read(key) if k in self.before_narrowing))
        called = self.calling & evaluator.functions_named(key)
        call = (key, tuple(self.types.get(k) for k in names), names, frozenset(called))
        self.calling.add(key)
        depths, self.depths = self.depths, self.depths and self.depths.at_rest()
        inside, self.in_recursive = self.in_recursive, True
        try:
            # The body was checked once already (Rule check-bodies-once): working it out again
            # only narrows the range, and never rejects the source.
            again = self.ranges_given.get(call)
            if again is None:
                again = self.expr(body)
        except CompileError:
            again = t.result
        finally:
            self.depths = depths
            self.in_recursive = inside
            self.calling.discard(key)
            for k, v in saved.items():
                if v is None:
                    self.types.pop(k, None)
                else:
                    self.types[k] = v
        self.ranges_given[call] = again
        have, want = _rng(without_none(again)), _rng(without_none(t.result))
        if have is None:
            return t.result
        r = rg.meet(have, want) if want is not None else have
        ranged = _ranged(_strip(without_none(t.result)), r)
        return union(ranged, NONE) if has_none(again) or has_none(t.result) else ranged

    def takes_items(self, x: Node, t: Type, item: Type | None, k: int = -1, of=None) -> None:
        """A function that is passed each item of a list takes values of their type, conditions
        included (Rules form-types and subtypes). The items are passed as its last argument. of is
        the node of the list, whose items may be known."""
        f = without_none(t)
        if item is None or not isinstance(f, FuncT) or not f.params:
            return
        # The type of a parameter of an fn has the range of the items, so the type that is written
        # there is kept apart.
        written = [self.written_params[id(g)][k] for g in _fns(x) if id(g) in self.written_params]
        known = self.known(of) if of is not None else NOT_KNOWN
        for param in written or [f.params[k]]:
            core, want = _strip(without_none(item)), _strip(without_none(param))
            if UNKNOWN in (core, want) or core == NONE:
                continue
            values = [v for v in known if v is not None] if isinstance(known, list) else []
            if subtype(core, want) and (
                self.meets(without_none(item), param)
                or values
                and all(self.meets(without_none(item), param, v) for v in values)
            ):
                continue
            self.fail(
                f"the function takes {param}, and the items of the list are of type {item}",
                x,
                rules=("form-types",),
            )

    def takes_arguments(self, x: Node, t: Type, n: int | None) -> None:
        """A function passed to a built-in function has as many parameters as the signature gives
        it (Rules form-types and function-types)."""
        f = without_none(t)
        if n is None or not isinstance(f, FuncT) or f.params is None or len(f.params) == n:
            return
        self.fail(
            f"a function of {n} argument{'s' * (n != 1)} is expected here, and this one has"
            f" {len(f.params)}",
            x,
            rules=("form-types",),
        )

    def format_spec(self, x: Node, spec: Node) -> None:
        """A format spec is known when compiling, as the .mtpc holds it (Rule mtpc-expressions),
        and formats each value of the type of X (Rule string-functions)."""
        s = self.known(spec)
        if s is NOT_KNOWN:
            self.fail("a format spec is known when compiling", spec, rules=("string-functions",))
        t = _strip(without_none(self.expr(x)))
        rank = _number(t)
        if not isinstance(s, str):
            return
        if t == STRING:
            example = "a"
        elif rank is not None:
            example = (1, Fraction(1, 2), 0.5, 1 + 1j)[rank]
        else:
            return
        value = self.known(x)
        if isinstance(value, (int, float, Fraction, complex)):
            # A known int may have no text by a spec that others have, such as c.
            example = Fraction(value) if rank == 1 else value
        try:
            fmt(example, s)
        except (ValueError, OverflowError, ArithmeticError):
            self.fail(f"{_shown(s)} is no format spec for {t}", spec, rules=("string-functions",))

    def known_items(self, x: Node, item: Type) -> Type:
        """The type of the items of a list, from the smallest to the largest of them when the list
        is known in the prove step (Rule list-function-parameter-ranges)."""
        v = self.known(x) if _number(without_none(item)) in (0, 1, 2) else NOT_KNOWN
        numbers = [y for y in v if y is not None] if isinstance(v, list) else []
        if not numbers or not all(map(_is_plain_number, numbers)):
            return item
        ends = (min(numbers, key=Fraction), max(numbers, key=Fraction))
        ranged = _ranged(_strip(without_none(item)), ends)
        return union(ranged, NONE) if has_none(item) else ranged

    def builtin_call(self, text: str, node: Form) -> Type:
        t = self.typed_builtin(text, node)
        if text in NONE_FOR_SOME:
            self.none_for_known(text, node)
        return t

    def none_for_known(self, text: str, node: Form) -> None:
        """A call of a function that evaluates to none for some arguments is an error for those that
        are known when compiling. An argument that is none itself is no error (Rule
        none-for-known-arguments)."""
        given = [v for x in node.items[1:] for v in (x.items[1:] if self.named_arg(x) else [x])]
        values = [self.known(v) for v in given]
        if any(v is NOT_KNOWN or v is None for v in values):
            return
        if text == "^" and any(isinstance(v, complex) and v.imag for v in values[1:]):
            # The rule lists 0 to a negative power, and not 0 to a power that is no real.
            return
        if self.known(node) is None:
            self.fail(
                f"({text} …) evaluates to none for these arguments",
                node,
                rules=("none-for-known-arguments",),
            )

    def typed_builtin(self, text: str, node: Form) -> Type:
        positional = [x for x in node.items[1:] if not self.named_arg(x)]
        arity = ARITY.get(text)
        if text == "fmt" and positional:
            t = without_none(self.expr(positional[0]))
            if isinstance(_strip(t), ListT) and not _has_text(t):
                self.fail(
                    "fmt takes a list whose items are numbers, bools, strings, points or lists of"
                    f" these, and not a {t}",
                    positional[0],
                    rules=("string-functions",),
                )
        if text == "fmt" and len(positional) == 2:
            self.format_spec(positional[0], positional[1])
        if arity is not None and not arity[0] <= len(positional) <= arity[1]:
            self.fail(f"({text} …) takes {_arity_words(arity)}", node, rules=("built-ins",))
        args = []
        items_type = None
        for x in positional:
            if text in FN_OVER_ITEMS and items_type is not None and _fns(x):
                # The parameter of F that is passed each item of XS has the range of the items,
                # and the first parameter of the F of reduce the range of A (Rule
                # list-function-parameter-ranges).
                if text != "reduce" or len(args) < 2:
                    args.append(self.with_hint(x, [items_type], over_items=True))
                    continue
                # A is the type of START and of each result of F, so its range is the range of the
                # type.
                a = _strip(without_none(args[1]))
                t = self.with_hint(x, [a, items_type], over_items=True)
                result = _strip(without_none(t.result)) if isinstance(t, FuncT) else a
                if None not in (_number(a), _number(result)) and _number(result) > _number(a):
                    args[1] = a = result
                    t = self.with_hint(x, [a, items_type], over_items=True)
                args.append(t)
            else:
                t = self.expr(x)
                start = text == "reduce" and len(args) < 2
                if (
                    text in FN_OVER_ITEMS
                    and items_type is not None
                    and isinstance(x, Ref)
                    and not start
                ):
                    first = [_strip(without_none(args[1]))] if text == "reduce" else []
                    self.depth_proof(x, [*first, items_type][: 2 if first else 1], (), x)
                args.append(t)
                if items_type is None and isinstance(without_none(t), ListT):
                    items_type = self.known_items(x, without_none(t).item)
        for k, (x, t) in enumerate(zip(positional, args, strict=True)):
            self.takes_arguments(x, t, FUNCTION_ARGUMENTS.get((text, k)))
            if text in FN_OVER_ITEMS and k > 0:
                self.takes_items(x, t, items_type, of=positional[0])
            f = without_none(t)
            if text == "reduce" and k == 2 and isinstance(f, FuncT) and len(f.params or ()) == 2:
                # The first argument of F is START, and then each result of F.
                self.takes_items(x, t, self.type_of_node(positional[1]), 0)
                self.takes_items(x, t, f.result, 0)
        named_types: dict = {}
        for x in node.items[1:]:
            if self.named_arg(x):
                values = []
                for v in x.items[1:]:
                    # The F of a (key F) is passed each item too.
                    over = text in FN_OVER_ITEMS and items_type is not None
                    values.append(
                        self.with_hint(v, [items_type], over_items=True) if over else self.expr(v)
                    )
                    f = values[-1]
                    if _label(x) == "key":
                        self.takes_arguments(v, f, FUNCTION_LABELS["key"])
                        self.takes_items(v, f, items_type, of=positional[0])
                    if _label(x) == "key" and isinstance(f, FuncT) and has_none(f.result):
                        self.fail(
                            "the function in a key may evaluate to none",
                            v,
                            rules=("keys-without-none",),
                        )
                if text not in SIGNATURES:
                    self.fail(
                        f"({text} …) takes no ({_label(x)} …)", x, rules=("built-ins", "contexts")
                    )
                named_types[_label(x)] = values
        if text in ("sum", "count", "min", "max", "any", "all", "reduce", "sorted") and args:
            first = without_none(args[0])
            f = args[1] if text == "sorted" and len(args) > 1 else None
            # A function that takes none gives an item that is none its place.
            takes_none = isinstance(f, FuncT) and bool(f.params) and has_none(f.params[0])
            if isinstance(first, ListT) and has_none(first.item) and not takes_none:
                self.fail(
                    f"the items of the list passed to {text} may be none",
                    node,
                    rules=("no-none-in-combined-lists",),
                )
        if text in ("min", "max") and not any(_label(x) == "key" for x in node.items[1:]):
            for a in args:
                one = without_none(a)
                one = without_none(one.item) if isinstance(one, ListT) else one
                if _number(_strip(one)) == 3:
                    self.fail(
                        f"{text} takes no complex number, since complex numbers have no order",
                        node,
                        rules=("min-and-max",),
                    )
        if text == "mod" and any(_number(_strip(without_none(a))) == 3 for a in args):
            # mod takes ints, ratios and reals (Rule operators).
            self.fail("mod takes no complex number", node, rules=("operators",))
        if text == "unwrap" and len(args) == 1:
            # The number of a modular value as an ordinary number (Rule modular-types).
            t = without_none(args[0])
            ends = _modular_ends(t)
            if ends is None and t != UNKNOWN:
                self.fail(
                    f"unwrap takes a modular number, not {_strip(t)}",
                    node.items[1],
                    rules=("modular-types",),
                )
            if ends is None:
                return self.propagate(UNKNOWN, args)
            t = next(iter(t.members)) if isinstance(t, Union) else t
            while isinstance(t, (Refined, NoRange)):
                t = t.base
            base = _ranged(t.base, (ends[0], ends[1]))
            return self.propagate(base, args)
        if text in ARITHMETIC:
            return self.arithmetic(text, args, node)
        if text in COMPARISONS:
            for a, x in zip(args, node.items[1:], strict=False):
                if isinstance(_strip(without_none(a)), Modular):
                    # A modular number has no order (Rule modular-types).
                    self.fail(
                        f"{text} compares no modular number: (unwrap X) is its number",
                        x,
                        rules=("modular-types",),
                    )
                if (
                    _number(without_none(a)) is None
                    and a != UNKNOWN
                    or _number(without_none(a)) == 3
                ):
                    self.fail(
                        f"{text} compares ints, ratios or reals, not {_strip(a)}",
                        x,
                        rules=("operators",),
                    )
            return self.propagate(BOOL, args)
        if text in ("=", "!=", "none?", "some?") and all(_lacks_items(a) for a in args):
            # The arguments of these have no expected type (Rule expected-types).
            for x, a in zip(positional, args, strict=True):
                self.has_items(a, x)
        if text in ("=", "!="):
            a, b = (_strip(without_none(t)) for t in args[:2])
            if (
                len(args) == 2
                and UNKNOWN not in (a, b)
                and a != NONE
                and b != NONE
                and not (subtype(a, b) or subtype(b, a))
                and not (_number(a) is not None and _number(b) is not None)
                and not (_object_kind(a) == _object_kind(b) == "record")
            ):
                # Rule equality-operands: the two sides are of types that fit.
                self.fail(
                    f"= compares values of one type, not {a} and {b}",
                    node,
                    rules=("equality-operands",),
                )
            return BOOL
        if text == "not":
            for a, x in zip(args, node.items[1:], strict=False):
                if not subtype(_strip(without_none(a)), BOOL):
                    self.fail(f"not takes a bool, not {_strip(a)}", x, rules=("operators",))
            return self.propagate(BOOL, args)
        if text in ("none?", "some?"):
            return BOOL
        if text == "steps":
            for x in node.items[1:]:
                parts = x.items[1:] if self.named_arg(x) else [x]
                for v in parts:
                    if not self.compile_time(v):
                        # Rule steps-ease: n and p are known when compiling.
                        self.fail(
                            "the arguments of steps are known when compiling",
                            v,
                            rules=("steps-ease",),
                        )
        if text in SIGNATURES:
            result = self.signed_call(text, node, args, named_types)
            if text == "range":
                result = self.range_type(node, args, result)
            if text == "lerp" and isinstance(without_none(result), ListT):
                item = _lerp_type(without_none(result))
                if item is None:
                    self.fail(
                        "lerp takes lists of ints, ratios, reals, points, colors or lists of these,"
                        f" and not a {_strip(without_none(result))}",
                        node,
                        rules=("number-functions",),
                    )
                result = union(item, NONE) if has_none(result) else item
            result = self.with_item_ranges(text, result, args)
            result = self.with_known_length(text, result, args, node)
            return self.with_builtin_range(text, result, args, node)
        return UNKNOWN

    def range_type(self, node: Form, args: list[Type], result: Type) -> Type:
        """Rule range-function: a call of range is a list of ints when its items are all whole,
        known in the prove step, or when LO, HI and the gap are ints and it has no num, and a list
        of reals otherwise."""
        named = {_label(x): x for x in node.items[1:] if self.named_arg(x)}
        for a, x in zip(args, node.items[1:], strict=False):
            if _number(_strip(without_none(a))) not in (0, 1, 2) and a != UNKNOWN:
                self.fail(
                    f"range takes ints and reals, not {_strip(a)}", x, rules=("range-function",)
                )
        values = [self.known(x) for x in node.items[1:] if not self.named_arg(x)]
        known = all(v is not NOT_KNOWN for v in values) and all(
            self.known(x.items[1]) is not NOT_KNOWN for x in named.values() if len(x.items) == 2
        )
        if known:
            try:
                items = self.known(node)
            except Exception:
                items = None
            if items is None:
                # Every argument is known, and there are too many items (Rule prover-proves).
                self.fail(
                    "(range …) evaluates to none for these arguments",
                    node,
                    rules=("none-for-known-arguments",),
                )
            if isinstance(items, list):
                whole = all(Fraction(v) == int(Fraction(v)) for v in items)
                ints = all(_number(_strip(without_none(a))) == 0 for a in args[:2])
                gap = named.get("gap")
                gap_int = gap is None or isinstance(self.known(gap.items[1]), int)
                item = INT if whole and ints and (gap_int or "num" in named) else REAL
                return ListT(item, len(items))
        ints = all(_number(_strip(without_none(a))) == 0 for a in args[:2])
        gap = named.get("gap")
        gap_int = gap is None or _number(_strip(without_none(self.expr(gap.items[1])))) == 0
        item = INT if ints and gap_int and "num" not in named else REAL
        core = without_none(result)
        length = core.length if isinstance(core, ListT) else None
        out = ListT(item, length)
        return union(out, NONE) if self.range_may_be_none(args, named) else out

    def range_may_be_none(self, args: list[Type], named: dict) -> bool:
        """Whether the ranges of the arguments of a range, each taken on its own, hold values for
        which it evaluates to none: a gap of 0, a num below 0, or too many items (Rules
        may-evaluate-to-none and expressions-that-evaluate-to-none)."""

        def ends(t: Type):
            return _rng(without_none(t))

        if "num" in named:
            r = ends(self.expr(named["num"].items[1]))
            return r is None or r[0] < 0 or r[1] > RANGE_ITEMS
        ranges = [ends(a) for a in args[:2]]
        if len(ranges) < 2 or None in ranges:
            return True
        (lo, lo_end), (hi, hi_end) = ((Fraction(r[0]), Fraction(r[1])) for r in ranges)
        gap = ends(self.expr(named["gap"].items[1])) if "gap" in named else (1, 1)
        if gap is None or rg.holds(gap, 0):
            return True
        # The smallest gap from the first end to the second, away from 0, gives the most items.
        way, least = (
            (hi_end - lo, Fraction(gap[0])) if gap[1] > 0 else (lo_end - hi, -Fraction(gap[1]))
        )
        return way > 0 and (least <= 0 or way > RANGE_ITEMS * least)

    def with_item_ranges(self, text: str, result: Type, args: list[Type]) -> Type:
        """The ranges of the items of the result of a list function (Rule list-functions): the
        range of the body of F for map, and the range of the items of XS for the functions that
        keep items."""
        if text == "range" and len(args) >= 2 and isinstance(without_none(result), ListT):
            # The range of the items is from the smaller of the lower ends of LO and HI to the
            # larger of their upper ends (Rule range-function).
            ends = [_rng(without_none(a)) for a in args[:2]]
            core = without_none(result)
            if all(e is not None for e in ends) and _number(_strip(core.item)) in (0, 1, 2):
                out = ListT(_ranged(_strip(core.item), rg.hull(*ends)), core.length)
                return union(out, NONE) if has_none(result) else out
            return result
        core = without_none(result)
        if text in ITEM_KEEPERS and isinstance(core, ListT):
            item = self.kept_item(text, args, core.item)
            out = ListT(core.item if item is None else item, core.length)
            return union(out, NONE) if has_none(result) else out
        xs = without_none(args[0]) if args else None
        if not isinstance(xs, ListT):
            return result
        if text == "map" and len(args) > 1 and isinstance(args[1], FuncT):
            item = args[1].result
            taken = args[1].params[0] if args[1].params else UNKNOWN
            if isinstance(core, ListT) and has_none(xs.item) and not has_none(taken):
                # An item that is none makes the call of F none (Rule list-functions).
                return ListT(union(item, NONE), core.length) if item != UNKNOWN else result
            if isinstance(core, ListT) and _rng(without_none(item)) is not None:
                out = ListT(item, core.length)
                return union(out, NONE) if has_none(result) else out
            return result
        if text in ITEM_PICKERS and _rng(xs.item) is not None and _number(_strip(core)) is not None:
            return union(xs.item, NONE) if has_none(result) else xs.item
        return result

    def kept_item(self, text: str, args: list[Type], plain: Type) -> Type | None:
        """The T of a call of a list function that gives back items of its arguments: the narrowest
        type that holds each of them, with its conditions, or None when plain, the type without
        conditions, is that type (Rule signature-letters)."""
        items = [without_none(a) for a in (args if text == "joined" else args[:1])]
        if text != "repeated":
            items = [t.item if isinstance(t, ListT) else UNKNOWN for t in items]
        if text == "flattened":
            items = [without_none(t) for t in items]
            items = [t.item if isinstance(t, ListT) else UNKNOWN for t in items]
        if text == "somes":
            items = [without_none(t) for t in items]
        # The items of an empty list are of any type.
        items = [t for t in items if t != UNKNOWN]
        for t in items:
            if all(other == t or subtype(other, t) for other in items):
                return t
        ranges = [_rng(t) for t in items]
        if items and None not in ranges and _number(_strip(plain)) in (0, 1, 2):
            return _ranged(_strip(plain), rg.hull(*ranges))
        return None

    def with_builtin_range(self, text: str, result: Type, args: list[Type], node: Form) -> Type:
        """The result of a call of a built-in function, with the range that Built-in functions
        lists for it, where the prover works that range out already, and with none where the
        ranges of its arguments hold a value for which it evaluates to none (Rule
        may-evaluate-to-none)."""
        result = self.with_none(text, result, args, node)
        if text in WHOLE_RANGE:
            return _with_type_range(result)
        r = _builtin_range(text, args)
        if r is None:
            return result
        core = without_none(result)
        base_type = _strip(core)
        if _number(base_type) not in (0, 1, 2):
            return result
        ranged = _ranged(base_type, r)
        return union(ranged, NONE) if has_none(result) else ranged

    def with_known_length(self, text: str, result: Type, args: list[Type], node: Form) -> Type:
        """The known length of a call of a built-in function (Rule builtin-known-lengths)."""
        if not isinstance(result, ListT) or result.length is not None:
            return result
        lists = [without_none(a) for a in args]
        n = None
        if text in ("map", "sorted", "reversed") and lists and isinstance(lists[0], ListT):
            n = lists[0].length
        elif text == "joined" and all(isinstance(t, ListT) and t.length is not None for t in lists):
            n = sum(t.length for t in lists)
        elif text in ("range", "repeated", "slice"):
            values = [self.known(x) for x in node.items[1:] if not self.named_arg(x)]
            named = {_label(x): self.known(x.items[1]) for x in node.items[1:] if self.named_arg(x)}
            if text in ("repeated", "slice"):
                # The count reads only N, or only FROM and TO: X and XS need not be known.
                values = [0, *values[1:]]
            if all(v is not NOT_KNOWN for v in values) and all(
                v is not NOT_KNOWN for v in named.values()
            ):
                n = _known_count(text, values, named, lists)
        return ListT(result.item, n) if n is not None else result

    def with_none(self, text: str, result: Type, args: list[Type], node: Form) -> Type:
        if NONE in args:
            # An argument is none, and so is the call (Rule none-propagates).
            return NONE
        if text == "lerp" and all(isinstance(without_none(a), ListT) for a in args[:2]):
            given = node.items[1:3]
            if any(self.known(x) is None for x in given):
                return NONE
            if isinstance(given[0], Ref) and given[0] == given[1]:
                return result
            lengths = {without_none(a).length for a in args[:2]}
            if None not in lengths and len(lengths) == 1:
                return result
            values = [self.known(x) for x in given]
            if all(isinstance(v, list) for v in values):
                if len(values[0]) == len(values[1]):
                    return result
                self.fail(
                    "(lerp …) of two lists of different lengths evaluates to none",
                    node,
                    rules=("none-for-known-arguments",),
                )
            return union(result, NONE)
        rs = [_rng(without_none(a)) for a in args]
        if text in NONE_BY_RANGE and rs and all(r is not None for r in rs):
            hit = NONE_BY_RANGE[text](rs)
            values = [self.known(x) for x in node.items[1:] if not self.named_arg(x)]
            folded = all(v is not NOT_KNOWN for v in values)
            if folded and None in values:
                return NONE
            if hit and folded:
                # Every argument is known, and the call evaluates to none (Rule prover-proves,
                # item 2).
                self.fail(
                    f"({text} …) evaluates to none for these arguments",
                    node,
                    rules=("none-for-known-arguments",),
                )
            if hit:
                return union(result, NONE)
            return result
        if text in ("min", "max"):
            keyed = any(self.named_arg(x) and _label(x) == "key" for x in node.items[1:])
            given = [x for x in node.items[1:] if not self.named_arg(x)]
            items = [without_none(a) for a in args][: 1 if keyed else None]
            if items and all(isinstance(t, ListT) and t.length == 0 for t in items):
                # No items at all (Rule expressions-that-evaluate-to-none). The item type of an
                # empty literal list is unknown, and a union with an unknown type drops none,
                # so the type is none itself.
                if all(self.known(x) is not NOT_KNOWN for x in given[: len(items)]):
                    self.fail(
                        f"({text} …) has no items",
                        node,
                        rules=("none-for-known-arguments",),
                    )
                return NONE
        if text in ("min", "max", "choice") and has_none(result):
            # Rule none-without-ranges.
            keyed = any(self.named_arg(x) and _label(x) == "key" for x in node.items[1:])
            items = [without_none(a) for a in args]
            if text == "choice" or keyed:
                known = items and isinstance(items[0], ListT) and (items[0].length or 0) > 0
            else:
                known = any(
                    _number(t) is not None or isinstance(t, ListT) and (t.length or 0) > 0
                    for t in items
                )
            if known and not any(has_none(_strip(a)) for a in args):
                return without_none(result)
        return result

    def named_arg(self, x: Node) -> bool:
        return (
            isinstance(x, Form)
            and bool(x.items)
            and isinstance(x.items[0], Name)
            # No named argument of a call has the name of a type.
            and _label(x) not in BUILTIN_TYPE_NAMES
            and _label(x) not in SPECIAL_FORMS
        )

    def propagate(self, result: Type, args: list[Type]) -> Type:
        return union(result, NONE) if any(has_none(_strip(a)) for a in args) else result

    def point_arithmetic(self, text: str, ts: list, node: Form) -> None:
        """Rule point-arithmetic: + and - take points alone, * takes one point and reals, and /
        takes a point and a real."""
        points = [t == POINT for t in ts]
        reals = all(p or _number(t) in (0, 1, 2) for p, t in zip(points, ts, strict=True))
        if text in ("+", "-") and all(points):
            return
        if text == "*" and sum(points) == 1 and reals:
            return
        if text == "/" and points == [True, False] and reals:
            return
        self.fail(
            "a point is added to points, subtracted from points, multiplied by reals, and divided"
            " by a real",
            node,
            rules=("point-arithmetic",),
        )

    def arithmetic(self, text: str, args: list[Type], node: Form) -> Type:
        stripped = [_strip(without_none(a)) for a in args]
        if any(t == UNKNOWN for t in stripped):
            return self.propagate(UNKNOWN, args)
        if NONE in stripped:
            # A call with an argument that is none evaluates to none, whatever the other arguments
            # are (Rule none-only-where-allowed).
            for t, x in zip(stripped, node.items[1:], strict=False):
                if (
                    t not in (NONE, POINT)
                    and _number(t) is None
                    and not isinstance(t, (ListT, Modular))
                ):
                    self.fail(f"{text} takes numbers, not {t}", x, rules=("operators",))
            return NONE
        if any(isinstance(t, ListT) for t in stripped):
            # Lists of numbers of one known length, item by item, or one list times reals (Rule
            # operators).
            lists = [without_none(a) for a in args if isinstance(without_none(a), ListT)]
            lengths = {t.length for t in lists}
            reals = [a for a in args if not isinstance(without_none(a), ListT)]
            if text not in ("+", "-", "*") or None in lengths or len(lengths) > 1:
                self.fail(
                    f"({text} …) of lists takes lists of one known length",
                    node,
                    rules=("list-arithmetic",),
                )
            items = [_strip(without_none(t.item)) for t in lists]
            if any(t != UNKNOWN and _number(t) is None for t in items):
                self.fail(
                    f"({text} …) of lists takes lists of numbers",
                    node,
                    rules=("list-arithmetic",),
                )
            others = [_number(_strip(without_none(a))) for a in reals]
            if reals and (text != "*" or len(lists) > 1 or not all(k in (0, 1, 2) for k in others)):
                self.fail(
                    "a call of +, - or * on lists takes lists, or reals and one list",
                    node,
                    rules=("list-arithmetic",),
                )
            item = union(*(_strip(t.item) for t in lists), *(_strip(r) for r in reals))
            return self.propagate(ListT(item, lengths.pop()), args)
        if any(t == POINT for t in stripped):
            self.point_arithmetic(text, stripped, node)
            return self.propagate(POINT, args)
        modulars = {t for t in stripped if isinstance(t, Modular)}
        if modulars:
            # Adding or subtracting a number evaluates to a value of the modular type (Rule
            # modular-types).
            if text not in ("+", "-"):
                self.fail(
                    f"({text} …) takes no modular number: (unwrap X) is its number",
                    node,
                    rules=("modular-types",),
                )
            if len(modulars) > 1:
                self.fail(
                    f"({text} …) takes numbers of one modular type", node, rules=("modular-types",)
                )
            result = modulars.pop()
            for t, x in zip(stripped, node.items[1:], strict=False):
                if not isinstance(t, Modular) and _number(t) not in (0, 1, 2):
                    self.fail(
                        f"({text} …) of a modular number takes numbers, not {t}",
                        x,
                        rules=("operators",),
                    )
                if _number(result.base) == 0 and _number(t) in (1, 2):
                    self.fail(
                        f"({text} …) of a modular int takes ints, not {t}",
                        x,
                        rules=("modular-types",),
                    )
            self.modular_nodes[id(node)] = (node, (result.lo, result.hi))
            return self.propagate(result, args)
        ranks = []
        for t, x in zip(stripped, node.items[1:], strict=False):
            r = _number(t)
            if r is None:
                self.fail(f"{text} takes numbers, not {t}", x, rules=("operators",))
            ranks.append(r)
        top = max(ranks) if ranks else 0
        if text == "/" and top == 0:
            top = 1
        result: Type
        if text == "^":
            if top == 3:
                result = COMPLEX
            elif ranks and ranks[0] == 0 and len(ranks) > 1 and ranks[1] == 0:
                # An int to an int power whose range holds no negative int is an int, and a
                # ratio otherwise (Rule number-result-types).
                r1 = _rng(without_none(args[1]))
                result = INT if r1 is not None and Fraction(r1[0]) >= 0 else Prim("ratio")
            else:
                result = REAL if top >= 1 else UNKNOWN
        else:
            result = Prim(NUMBERS[top])
        if top == 3 or result == UNKNOWN:
            return self.propagate(result, args)
        rs = [_rng(without_none(a)) for a in args]
        if any(r is None for r in rs):
            return self.propagate(result, args)
        may_be_none = False
        if text == "+":
            r = rg.add(*rs)
        elif text == "-":
            r = rg.sub(*rs)
        elif text == "*":
            r = rg.mul(*rs)
        elif text == "/" and len(rs) == 2:
            r, may_be_none = rg.div(*rs)
        elif text == "mod" and len(rs) == 2:
            r, may_be_none = rg.mod(*rs)
        elif text == "^" and len(rs) == 2:
            exponent = node.items[2] if len(node.items) > 2 else None
            n = self.known(exponent) if exponent is not None else None
            n = n if isinstance(n, int) and not isinstance(n, bool) else None
            r, may_be_none = rg.power(rs[0], rs[1], n)
        else:
            return self.propagate(result, args)
        out = _ranged(result if isinstance(result, Prim) else REAL, r)
        if may_be_none and any(self.known(x) is None for x in node.items[1:]):
            # An argument is none, and so is the call (Rule none-propagates).
            return NONE
        if may_be_none and self.known(node) is None:
            # Every argument is known, and the call evaluates to none (Rule prover-proves, item 2).
            self.fail(
                f"({text} …) evaluates to none for these arguments",
                node,
                rules=("none-for-known-arguments",),
            )
        return union(self.propagate(out, args), NONE) if may_be_none else self.propagate(out, args)

    def signed_call(
        self, text: str, node: Form, args: list[Type] | None = None, named: dict | None = None
    ) -> Type:
        if args is None:
            args = [self.expr(x) for x in node.items[1:] if not self.named_arg(x)]
        if named is None:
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
        # The arguments fit signatures whose results differ, as an argument whose type the prover
        # does not know yet: numbers give the widest of them, and anything else is not known.
        if all(_number(_strip(without_none(r))) in (0, 1, 2) for r in results):
            widest = max(_number(_strip(without_none(r))) for r in results)
            plain = Prim(NUMBERS[widest])
            return union(plain, NONE) if any(has_none(r) for r in results) else plain
        return UNKNOWN

    def match(self, sig: dict, args: list[Type], named: dict, node: Form) -> Type:
        slots = sig["positional"]
        params: list[Type] = []
        k = 0
        for _ in args:
            if k >= len(slots):
                self.fail("too many arguments", node, rules=("matching",))
            slot = slots[k]
            params.append(signature_type(slot["type"]))
            if slot["mult"] not in ("*", "+"):
                k += 1
        needed = [s for s in slots[k:] if s["mult"] in ("", "+")]
        if needed and not (len(slots) > 0 and k < len(slots) and slots[k]["mult"] == "+" and args):
            if any(s["mult"] == "" for s in slots[k:]):
                self.fail("too few arguments", node, rules=("matching",))
        for label in named:
            if label not in sig["named"]:
                self.fail(f"no argument ({label} …) here", node, rules=("matching",))
        bindings: dict[str, list[Type]] = {}
        taken: dict[str, list[Type]] = {}
        propagates = False
        pairs = list(zip(args, params, strict=False))
        for label, values in named.items():
            if values:
                pairs.append((values[0], signature_type(sig["named"][label].get("value"))))
        for a, p in pairs:
            if has_none(_strip(a)) and not _allows_none(p):
                propagates = True
                a = without_none(a)
            self.bind(p, _strip(a), bindings, taken)
        chosen = {}
        for letter in {**bindings, **taken}:
            wider = taken.get(letter, [])
            known = [c for c in bindings.get(letter, []) if c != UNKNOWN] or wider
            if not known:
                chosen[letter] = UNKNOWN
                continue
            u = union(*known)
            if isinstance(u, Union) and u not in (*known, *wider):
                # Numbers of one type with different ranges, as two ranged ratios, are of that
                # type: the ranges are worked out again after the call is typed.
                plain = [_strip(c) for c in known]
                u = union(*plain)
                if not isinstance(u, Union) or u in plain:
                    chosen[letter] = u
                    continue
                self.fail(
                    "the arguments mix types that no one type of the signature holds",
                    node,
                    rules=("matching",),
                )
            if letter == "N" and _number(u) is None:
                self.fail(f"a number is expected, not {u}", node, rules=("matching",))
            chosen[letter] = u
        for k, (a, p) in enumerate(pairs):
            expected = _subst(p, chosen)
            if isinstance(expected, FuncT) and a not in (UNKNOWN, NONE):
                if not isinstance(without_none(a), FuncT):
                    self.fail(f"a function is expected, not {a}", node, rules=("matching",))
            if a == NONE:
                # An argument that is none makes the call none (Rule none-propagates).
                continue
            if not subtype(_strip(without_none(a)), _strip(expected)) and not isinstance(
                expected, FuncT
            ):
                self.fail(
                    f"an argument of type {_strip(a)} where {_strip(expected)} is expected",
                    node,
                    rules=("matching",),
                )
            if not isinstance(expected, FuncT) and not self.meets(a, expected):
                which, x = self.argument_of(node, k)
                known = self.known(x)
                if known is not NOT_KNOWN and self.meets(a, expected, known):
                    continue
                if self.meets_in_each_copy(expected, x):
                    continue
                self.fail(
                    self.broken_argument(which, node.items[0].text, x, a, expected),
                    node,
                    rules=("constraint-proof",),
                )
            if isinstance(expected, FuncT) and isinstance(a, FuncT) and a.result != UNKNOWN:
                # The function's result is of the result type of its parameter in the signature.
                want = expected.result
                if not isinstance(want, Letter) and want != UNKNOWN:
                    if has_none(a.result) and not has_none(want):
                        self.fail(
                            "the function passed here may evaluate to none",
                            node,
                            rules=("none-only-where-allowed",),
                        )
                    if not subtype(_strip(without_none(a.result)), _strip(want)):
                        self.fail(
                            f"the function passed here evaluates to {_strip(a.result)},"
                            f" where {_strip(want)} is expected",
                            node,
                            rules=("function-types",),
                        )
        result = _subst(signature_type(sig.get("result")), chosen)
        if _number(without_none(result)) is not None and not isinstance(
            without_none(result), Refined
        ):
            # The ranges of the built-in functions that Built-in functions states in words are
            # not worked out yet, so their result has no range rather than the whole limit.
            result = _no_range(result)
        return union(result, NONE) if propagates else result

    def argument_of(self, node: Form, k: int) -> tuple[str, Node]:
        """The words for the argument k of a call of a built-in function, counted from 0 with the
        named arguments last, and its value."""
        given = [x for x in node.items[1:] if not self.named_arg(x)]
        if k < len(given):
            return f"argument {k + 1}", given[k]
        named = {_label(x): x for x in node.items[1:] if self.named_arg(x) and len(x.items) > 1}
        x = list(named.values())[k - len(given)]
        return f"the argument {_label(x)}", x.items[1]

    def bind(self, p: Type, a: Type, bindings: dict, taken: dict) -> None:
        """Adds the types of an argument a that the letters of its parameter p must hold to
        bindings, and to taken the types of the parameters of a function. A function may take more
        than a letter holds, so its parameters make no letter wider (Rule signature-letters)."""
        if isinstance(p, Letter):
            bindings.setdefault(p.name, []).append(a)
        elif isinstance(p, ListT) and isinstance(a, ListT):
            self.bind(p.item, a.item, bindings, taken)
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
                        self.bind(m, a, bindings, taken)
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
                    taken.setdefault(q.name, []).append(b)
            if isinstance(p.result, Letter) and a.result != UNKNOWN:
                bindings.setdefault(p.result.name, []).append(_strip(a.result))


NOT_KNOWN = object()


# The most items that range gives (Rule expressions-that-evaluate-to-none).
RANGE_ITEMS = 1_000_000
# The call depth limit (Rule call-depth-limit).
CALL_DEPTH = 256
# The heads, other than those of a signature, whose second item is the name that they declare.
# The most names that the string of a (name …) known only while drawing may spell, above which the
# prove step does not list them.
NAME_CHOICES = 10_000
# The kinds of declaration that such a name may name.
DRAWN_KINDS = frozenset({"variable", "instance", "record", "font", "import", *SHAPE_HEADS})
NAMING_HEADS = frozenset(
    """canvas readout display record font movement func motif variant animation type interface
    colormap""".split()
)


def _place(steps: tuple, index: dict, end: bool = False) -> tuple:
    """The place of a node among the copies of a foreach, in the order of the expand step: the
    path to it, with the index of the copy before each step into the body of a foreach. A
    declaration comes after its own parts."""
    out: list = []
    for f, t in steps:
        if f is not None:
            out.append(index.get(id(f), 0))
        out.append(t)
    if end:
        out.append(math.inf)
    return tuple(out)


def _consistent(a: dict, b: dict) -> bool:
    return all(b[k] == v for k, v in a.items() if k in b)


def _union_of(types: list) -> Type:
    """The union of types, with the range of them all when they are numbers."""
    rest = [without_none(t) for t in types if t != NONE]
    rs, kinds = [_rng(t) for t in rest], [_number(t) for t in rest]
    if len(rest) > 1 and all(r is not None for r in rs) and all(k in (0, 1, 2) for k in kinds):
        whole = _ranged(Prim(NUMBERS[max(kinds)]), rg.hull(*rs))
        return union(whole, NONE) if any(has_none(t) for t in types) else whole
    return union(*types)


def _literal(v, pos: Pos) -> Node:
    """The literal of an int, a bool, a string or none."""
    if v is None:
        return NoneLit(pos)
    kind = BoolLit if isinstance(v, bool) else IntLit if isinstance(v, int) else StrLit
    return kind(v, pos)


def _replaced(node: Node, nodes: dict) -> Node:
    """A node with each part that is a key of nodes replaced by its value."""
    if not nodes:
        return node
    if node in nodes:
        return nodes[node]
    if isinstance(node, Form):
        return Form(tuple(_replaced(x, nodes) for x in node.items), node.pos)
    return node


def _has_no_items(t: Type) -> bool:
    """Whether a type is a record or a shape without members, which only a string has parts of
    (Rule dot-name-part)."""
    if not isinstance(t, Obj) or t.kind in ("group", "row", "column"):
        return False
    return t.kind == "record" or t.kind in SHAPE_ATTRIBUTES


def _with_parts(node: Node, nodes: dict) -> Node:
    """As _replaced, but a part that holds no key of nodes stays the same node, since the prove
    step notes what a node names by the node itself."""
    if node in nodes:
        return nodes[node]
    if not isinstance(node, Form):
        return node
    items = tuple(_with_parts(x, nodes) for x in node.items)
    same = all(a is b for a, b in zip(items, node.items, strict=True))
    return node if same else Form(items, node.pos)


def _enumerated(t: Type) -> list | None:
    """Each value of a type, when there are few enough to list, and otherwise None."""
    if t != UNKNOWN and t != NONE and has_none(t):
        rest = _enumerated(without_none(t))
        return None if rest is None else [*rest, None]
    base = without_none(t)
    if isinstance(base, Refined) and base.one_of is not None:
        return list(base.one_of)
    if _strip(base) == BOOL:
        return [False, True]
    if _number(base) == 0:
        r = _rng(base)
        if r is None or r[1] - r[0] >= RANGE_ITEMS:
            return None
        return list(range(math.ceil(r[0]), math.floor(r[1]) + 1))
    return None


def _type_holds(t: Type, v) -> bool:
    """Whether a value lies in the range of a type, as far as the range and the choices tell."""
    if v is None:
        return t == UNKNOWN or has_none(t)
    if isinstance(v, (int, float, Fraction)) and not isinstance(v, bool):
        r = _rng(t)
        if r is not None:
            return rg.holds(r, v)
    base = without_none(t)
    if isinstance(base, Refined) and base.one_of is not None:
        return v in base.one_of
    return True


def _with_lengths(declared: Type, value: Type) -> Type:
    if isinstance(declared, ListT) and isinstance(value, ListT):
        n = declared.length if declared.length is not None else value.length
        return ListT(_with_lengths(declared.item, value.item), n)
    return declared


def _known_count(text: str, values: list, named: dict, lists: list) -> int | None:
    """The number of items of a call of range, repeated or slice whose arguments are known."""
    try:
        if text == "repeated" and len(values) == 2 and isinstance(values[1], int):
            return values[1]
        if text == "range" and len(values) == 2:
            lo, hi = Fraction(values[0]), Fraction(values[1])
            if "num" in named:
                return int(named["num"])
            gap = Fraction(named.get("gap", 1))
            if gap == 0:
                return None
            import math as _m

            count = _m.ceil((hi - lo) / gap)
            return max(count, 0)
        if text == "slice" and len(values) == 3 and lists and isinstance(lists[0], ListT):
            n = lists[0].length
            if n is None:
                return None
            a, b = (max(0, min(n, v + n if v < 0 else v)) for v in values[1:])
            return max(b - a, 0)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return None


def _holds_beyond(r, lo, hi) -> bool:
    return Fraction(r[0]) < lo or Fraction(r[1]) > hi


def _holds_inside_open(r, lo, hi) -> bool:
    return Fraction(r[1]) > lo and Fraction(r[0]) < hi


def _holds_step(r, start, step) -> bool:
    """Whether the range holds start + step × k for some int k."""
    import math as _m

    k = _m.ceil((Fraction(r[0]) - start) / step)
    return start + k * step <= Fraction(r[1])


# For each built-in function on numbers that may evaluate to none, whether the ranges of its
# arguments hold a value for which it does (Rule expressions-that-evaluate-to-none).
NONE_BY_RANGE = {
    "sqrt": lambda rs: Fraction(rs[0][0]) < 0,
    "log": lambda rs: (
        Fraction(rs[0][0]) <= 0 or len(rs) > 1 and (Fraction(rs[1][0]) <= 0 or rg.holds(rs[1], 1))
    ),
    "asin": lambda rs: _holds_beyond(rs[0], -1, 1),
    "acos": lambda rs: _holds_beyond(rs[0], -1, 1),
    "asind": lambda rs: _holds_beyond(rs[0], -1, 1),
    "acosd": lambda rs: _holds_beyond(rs[0], -1, 1),
    "asec": lambda rs: _holds_inside_open(rs[0], -1, 1),
    "acsc": lambda rs: _holds_inside_open(rs[0], -1, 1),
    "asecd": lambda rs: _holds_inside_open(rs[0], -1, 1),
    "acscd": lambda rs: _holds_inside_open(rs[0], -1, 1),
    "tand": lambda rs: _holds_step(rs[0], 90, 180),
    "secd": lambda rs: _holds_step(rs[0], 90, 180),
    "cscd": lambda rs: _holds_step(rs[0], 0, 180),
    "cotd": lambda rs: _holds_step(rs[0], 0, 180),
    "csc": lambda rs: rg.holds(rs[0], 0),
    "cot": lambda rs: rg.holds(rs[0], 0),
}
# The built-in constants, each the binary64 number nearest to its value (Rule constants).
KNOWN_CONSTANTS = {"pi": 3.141592653589793, "tau": 6.283185307179586, "euler": 2.718281828459045}


def _rng(t: Type):
    """The range of an expression of a number type (Rule ranges), or None for any other type."""
    t = without_none(t)
    if isinstance(t, NoRange):
        return None
    if isinstance(t, Modular):
        return (t.lo, t.hi)
    k = _number(t)
    if k is None or k == 3:
        return None
    if isinstance(t, Refined):
        return rg.of_type(k, t.lo, t.hi, t.lo_open, t.hi_open)
    return rg.whole(k)


def _no_range(t: Type) -> Type:
    if isinstance(t, Union):
        return Union(frozenset(_no_range(m) for m in t.members))
    return NoRange(t) if _number(t) is not None else t


# The clauses that the prover reads as it reads an expression, each checked by the form around it.
DECLARED_ONLY = frozenset(
    "motif variant animation type interface func import exists-when term record".split()
)
NOT_HEADS = frozenset(
    """shape headed control listener view-listener movement-arguments component page-object view
    writer jumper mover instant movement-group""".split()
)
BODY_ITEMS = {
    "scene": {"shape", "variable", "exists-when", "let", "foreach"},
    "group": {"shape", "exists-when", "let", "foreach"},
    "row": {"shape", "exists-when", "let", "foreach"},
    "column": {"shape", "exists-when", "let", "foreach"},
    "formula": {"term", "exists-when", "variable", "let", "foreach"},
}
KNOWN_OF_A_PLAY = frozenset({"buttons", "rest", "labels"})
# The objects whose attribute name is not among those of a signature.
WITH_NAME = frozenset({"movement", "movement-group", "animation", "record"})
PAGE_KINDS = frozenset(
    """canvas readout display slider range-slider dial number-field text-field toggle select
    multi-select button play stepper on-drag on-pointermove on-click on-release on-dragstart
    on-dragend on-enter on-leave on-view on-ready on-live on-quiet on-show on-hide""".split()
)
TEMPLATE_KINDS = frozenset(
    {"animation", "motif", "variant", "func", "type", "interface", "colormap", "scene"}
)
MOVEMENT_HEADS = frozenset({"move", "with-lag", "in-order", "at-once", "jump", "wait"})
# The listeners that take a movement (Rule listener-signatures).
# The types of the items of a canvas that are no listeners (Rule canvas-signature).
DRAWN_BY_A_CANVAS = "(shape|scene|list[shape]|none)"
MOVING_LISTENERS = frozenset(
    "on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter on-leave".split()
)
DISPLAY_LISTENERS = frozenset("on-click on-drag on-enter on-leave on-live on-quiet".split())
# The controls whose step and ticks Rule slider-and-dial sets: a range slider is a slider with two
# thumbs.
TRACKS = frozenset({"slider", "range-slider", "dial"})
NO_TERM_LISTENERS = frozenset({"on-release", "on-dragstart", "on-dragend", "on-pointermove"})
# The attributes of each kind of shape, beside its position, that are points in its frame.
POINTS_OF = {
    "line": ("from", "to"),
    "bezier": ("from", "to", "controls"),
    "triangle": ("a", "b", "c"),
    "polyline": ("points",),
    "polygon": ("points",),
}
FRAME_LABELS = frozenset({"rotate", "scale-x", "scale-y", "shift-x", "shift-y"})
# The attributes of a collection: the named arguments of its signature but defaults, its name
# and its members (Rule collection-signatures).
_GROUP_ATTRIBUTES = frozenset(
    "shift-x shift-y rotate scale-x scale-y clip fixed-size doc name members".split()
)
COLLECTION_ATTRIBUTES = {
    "group": _GROUP_ATTRIBUTES,
    "row": _GROUP_ATTRIBUTES | {"gap", "align"},
    "column": _GROUP_ATTRIBUTES | {"gap", "align"},
}
# The attributes of the primitives (docs/spec/data-model.md). A number and a bool have none.
SPREAD = ("x", "y", "pos")
HOLD_DECLARATIONS = ("scene", "formula", "group", "row", "column")
DRAWN_VIEWS = ("canvas", "readout", "display")
# The kinds of declarations whose names are no containers.
TEMPLATES = frozenset("func colormap type motif variant animation interface file import".split())
PRIMITIVE_PARTS = {
    POINT: ("x", "y", "mod", "arg"),
    COMPLEX: ("re", "im", "mod", "arg"),
    COLOR: ("r", "g", "b", "a"),
    STRING: ("length",),
    BOOL: (),
}
# The attributes of a shape of any kind.
SHAPE_LABELS = frozenset(
    {*_merged("shape")["named"], "x", "y", "pos", "name", "doc", "shift", "translate", "transform"}
)
# The attributes that every shape has beside those of its signature.
SCENE_FRAME = frozenset({"shift-x", "shift-y", "rotate", "scale-x", "scale-y"})
EVERY_SHAPE = FRAME_LABELS | {"name", "doc", "shift", "translate", "transform"}
SPREAD_ATTRIBUTES = frozenset(
    """fill stroke stroke-width opacity fill-opacity stroke-opacity dash line-cap line-join
    drawn pointer-events""".split()
)
NAMED_KINDS = frozenset(
    """scene formula canvas readout display slider range-slider dial number-field text-field
    toggle select multi-select button play stepper""".split()
)
CONTROLS = JUMPERS | {"button", "play", "stepper"}

# The types of movements: every movement, the movement groups, and the uses of an animation.
MOVEMENT_KINDS = ("movement", "movement-group", "animation")
# The most uses, one in the body of another, whose written values are checked for one use.
MOST_USES = 300
NO_TIME_IN_A_ROUND = (
    "a movement group that plays its rounds again lasts more than 0 seconds a round"
)


def _is_movement_type(t: Type) -> bool:
    """Whether every value of a type is a movement: a movement, a movement group, or a union of
    the two, as the type of an if whose branches are a move and a movement group is."""
    t = _strip(t)
    if isinstance(t, Union):
        return all(_is_movement_type(m) for m in t.members)
    return isinstance(t, Obj) and t.kind in MOVEMENT_KINDS


def _seconds(d) -> str:
    """A duration for a message: none when it never ends."""
    return "none" if d is None else f"{float(d):g}"


CLIP_KINDS = frozenset({"circle", "rect", "ellipse", "triangle", "polygon", "ring"})
TOP_LEVEL_HEADS = frozenset(
    """type interface motif variant animation scene formula record font palette parametric
    movement canvas readout display slider range-slider dial number-field text-field toggle select
    multi-select button play stepper func colormap var import let foreach doc""".split()
)
WRITER_HEADS = (
    frozenset(
        """slider range-slider dial number-field text-field toggle select multi-select button play
    stepper""".split()
    )
    | LISTENER_HEADS
)
BUILTIN_FUNCTION_NAMES = frozenset(
    h for h, sigs in SIGNATURES.items() if all(s["page"] in ("builtins", "stdlib") for s in sigs)
)
ARITY = {
    "none?": (1, 1),
    "some?": (1, 1),
    "+": (1, 99),
    "*": (1, 99),
    "-": (1, 99),
    "/": (2, 2),
    "^": (2, 2),
    "mod": (2, 2),
    "<": (2, 2),
    "<=": (2, 2),
    ">": (2, 2),
    ">=": (2, 2),
    "=": (2, 2),
    "!=": (2, 2),
    "not": (1, 1),
    "min": (1, 99),
    "max": (1, 99),
    "joined": (1, 99),
}
# The functions of the table of Rule expressions-that-evaluate-to-none.
NONE_FOR_SOME = frozenset(
    """/ mod ^ sqrt log min max tand secd cscd cotd csc cot asin acos asind acosd asec acsc asecd
    acscd first index lerp range""".split()
)
ITEM_KEEPERS = frozenset(
    """where sorted reversed distinct shuffled slice somes joined flattened repeated""".split()
)
ITEM_PICKERS = frozenset("first choice".split())
FN_OVER_ITEMS = frozenset("map where first sorted reduce count any all distinct min max".split())
WHOLE_RANGE = frozenset(
    """tan sec csc cot tand secd cscd cotd asind acosd atand acotd asecd acscd rad turn deg to-rad
    to-turn lerp reduce sum""".split()
)


def _all_listeners(x: Form) -> bool:
    """Whether a let or a foreach of a body holds listeners alone."""
    return all(_label(y) in LISTENER_HEADS for y in _all_forms((x,)))


def _object_kind(t: Type) -> str | None:
    return t.kind if isinstance(t, Obj) else None


def _fns(node: Node) -> list[Node]:
    """The fn forms that a value passed as a function may be: itself, or a branch of it."""
    label = _label(node)
    if label == "fn":
        return [node]
    if label == "if" and len(node.items) == 4:
        return _fns(node.items[2]) + _fns(node.items[3])
    return _fns(node.items[-1]) if label == "let" else []


def _untyped(f: Form) -> bool:
    """Whether an fn has a parameter written with no type."""
    params = f.items[1]
    return isinstance(params, Def) or any(isinstance(p, Def) for p in params.items)


def _with_type_range(t: Type) -> Type:
    """A result whose range is the range of its type, not left unknown."""
    if isinstance(t, NoRange):
        return t.base
    if isinstance(t, Union):
        return union(*(_with_type_range(m) for m in t.members))
    return t


def _arity_words(arity) -> str:
    lo, hi = arity
    if lo == hi:
        return f"{lo} argument" + ("s" if lo > 1 else "")
    return f"{lo} argument or more"


def _builtin_range(text: str, args: list[Type]):
    """The range of a call of a built-in function from the ranges of its arguments, by the Range
    columns of Built-in functions, for the functions whose range is worked out so far."""
    import math as _m

    rs = [_rng(without_none(a)) for a in args]
    if text in WHOLE_RANGE:
        # "Its type": the range of the result type, which with_builtin_range keeps.
        return None
    if text == "dist":
        return (0.0, num.REAL_LIMIT)
    if text == "count":
        # At most the number of the items, when that is known (Rule list-functions).
        first = without_none(args[0]) if args else None
        if isinstance(first, ListT) and first.length is not None:
            return (0, first.length)
        return (0, num.LIMIT)
    if text == "index":
        first = without_none(args[0]) if args else None
        if isinstance(first, ListT) and first.length is not None:
            return (0, max(first.length - 1, 0))
        return (0, num.LIMIT)
    if text in ("sin", "cos", "sind", "cosd"):
        return (-1.0, 1.0)
    if text in ("asin", "atan", "acsc"):
        return (-_m.pi / 2, _m.pi / 2)
    if text in ("acos", "acot", "asec"):
        return (0.0, _m.pi)
    if any(r is None for r in rs) or not rs:
        if text in ("min", "max"):
            items = []
            for a in args:
                a = without_none(a)
                r = _rng(a.item) if isinstance(a, ListT) else _rng(a)
                one = _strip(a.item) if isinstance(a, ListT) else _strip(a)
                if r is None and (_number(one) in (0, 1, 2) or one == UNKNOWN):
                    # A number whose range is not worked out counts as the whole number limit.
                    r = rg.whole(2)
                items.append(r)
            if items and all(r is not None for r in items):
                return _min_max(text, items)
        return None
    if text == "abs":
        return rg.absolute(rs[0])
    if text == "clamped" and len(rs) == 3:
        return _min_max("min", [_min_max("max", rs[:2]), rs[2]])
    if text == "places" and len(rs) == 2:
        # Each end of X rounded to each int of the range of K, and the whole number limit when
        # that range holds more than 21 ints (Rule number-functions).
        (lo, hi), (klo, khi) = rs
        if khi - klo + 1 > 21:
            return rg.whole(2)
        from mathterpiece.middle.evaluate import Evaluator

        ev = Evaluator({}, {})
        ends = [
            ev.builtin("places", [float(e), int(k)], {})
            for e in (lo, hi)
            for k in range(int(klo), int(khi) + 1)
        ]
        return (min(ends), max(ends))
    if text == "sqrt":
        lo = max(Fraction(rs[0][0]), 0)
        hi = max(Fraction(rs[0][1]), 0)
        return (num.sqrt(lo), num.sqrt(hi))
    if text == "log" and rs and rs[0] is not None:
        # The logarithm grows with X, and over a base whose range stays on one side of 1 its
        # extremes are at the corners of the ranges.
        lo_x, hi_x = (num.to_real(e) for e in rs[0])
        if lo_x <= 0:
            return rg.whole(2)
        if len(rs) == 1:
            return (correct.log(lo_x), correct.log(hi_x))
        if rs[1] is None:
            return rg.whole(2)
        lo_b, hi_b = (num.to_real(e) for e in rs[1])
        if lo_b <= 0 or lo_b <= 1 <= hi_b:
            return rg.whole(2)
        ends = [correct.log(x, b) for x in (lo_x, hi_x) for b in (lo_b, hi_b)]
        return (min(ends), max(ends))
    if text == "exp":
        return (
            num.clamp(correct.e_to(num.to_real(rs[0][0]))),
            num.clamp(correct.e_to(num.to_real(rs[0][1]))),
        )
    if text == "sign":
        return (_sign(rs[0][0]), _sign(rs[0][1]))
    if text in ("floor", "ceil", "round"):
        f = {"floor": _m.floor, "ceil": _m.ceil, "round": _round_half_away}[text]
        return (f(Fraction(rs[0][0])), f(Fraction(rs[0][1])))
    if text in ("min", "max"):
        items = []
        for a in args:
            a = without_none(a)
            items.append(_rng(a.item) if isinstance(a, ListT) else _rng(a))
        if all(r is not None for r in items):
            return _min_max(text, items)
    return None


def _min_max(text: str, items: list):
    lows = [r[0] for r in items]
    highs = [r[1] for r in items]
    pick = min if text == "min" else max
    return (pick(lows, key=Fraction), pick(highs, key=Fraction))


def _sign(x) -> int:
    return (Fraction(x) > 0) - (Fraction(x) < 0)


def _round_half_away(x: Fraction) -> int:
    import math as _m

    return _m.floor(x + Fraction(1, 2)) if x >= 0 else -_m.floor(-x + Fraction(1, 2))


def _ranged(base: Type, r) -> Type:
    return Refined(base, r[0], r[1])


def _nullable_shape(head: Node) -> str | None:
    """The shape kind of a head written H|none."""
    if _label(head) == "type-union" and any(isinstance(t, NoneLit) for t in head.items[1:]):
        for t in head.items[1:]:
            if isinstance(t, Name) and len(t.parts) == 1 and t.parts[0] in SHAPE_ATTRIBUTES:
                return t.parts[0]
    return None


def _template_key(head: Node) -> int | None:
    """The key of the motif or the variant M that a head M or M|none names, if it names one."""
    if _label(head) == "type-union":
        head = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
    return head.decl if isinstance(head, Ref) else None


def _group_kind(form: Form) -> str | None:
    """The kind of the declaration of a collection, also of one written H|none."""
    return _label(form) or _nullable_shape(form.items[0])


def _body_items(x: Node) -> list[Node]:
    """An item of a body, or the items of a let or a foreach in their place, at any depth."""
    if _label(x) not in ("let", "foreach"):
        return [x]
    return [z for y in x.items[2 if _label(x) == "let" else 3 :] for z in _body_items(y)]


def _own_attributes(form: Form) -> dict[str, Type]:
    """The attributes that a group has itself. A group has no position of its own: its x, y and pos
    are spreads over its members, and its shift is where its frame moves it (Rule
    drag-group-shift)."""
    own = SHAPE_ATTRIBUTES.get(_group_kind(form), {}).items()
    return {k: v for k, v in own if k not in ("x", "y", "pos")} | {"shift": POINT}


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
        if "dash" in named:
            # (dash L O) sets two attributes (Rule shape-attributes).
            lengths, offset = (signature_type(a["type"]) for a in named["dash"]["args"])
            attrs.update({"dash": lengths, "dash-offset": offset})
        attrs.update({"x": REAL, "y": REAL, "pos": POINT, "name": STRING})
        if kind == "text":
            # The VALUE of a text is its attribute value (Rule shape-signatures).
            attrs["value"] = STRING
        out[kind] = {k: v for k, v in attrs.items() if not _has_letter(v)}
    return out


def _without_conditions(t: Type) -> Type:
    """The type without its conditions, and with those of its items, which no check holds."""
    if isinstance(t, Refined):
        return _without_conditions(t.base)
    if isinstance(t, ListT):
        return ListT(t.item)
    if isinstance(t, Union):
        return union(*(_without_conditions(m) for m in t.members))
    return t


def _substituted(node: Node, key: int, value: Node) -> Node:
    """A node with a value in place of each read of a name."""
    if isinstance(node, Ref):
        return value if node.decl == key else node
    if isinstance(node, Form):
        items = tuple(_substituted(x, key, value) for x in node.items)
        if all(x is y for x, y in zip(items, node.items, strict=True)):
            # The prove step notes what a name built from values names by the node itself, so a
            # node that does not change stays the same node.
            return node
        return Form(items, node.pos)
    return node


def _is_condition(x: Node) -> bool:
    """A condition or a doc among the items of a variable: (>= c) and the others take one value,
    while a comparison such as (< a b) is a call."""
    label = _label(x)
    if label in (">=", ">", "<=", "<", "length"):
        return len(x.items) == 2
    if label in ("let", "foreach"):
        # A let or a foreach that holds conditions is replaced by them (Rule body-let-foreach).
        body = x.items[2 if label == "let" else 3 :]
        return bool(body) and all(_is_condition(y) for y in body)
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


def _allows_none(t: Type) -> bool:
    return (
        has_none(t)
        or isinstance(t, Union)
        and any(isinstance(m, Letter) for m in t.members)
        and NONE in t.members
    )


def _subst(t: Type, chosen: dict) -> Type:
    if isinstance(t, Letter):
        # The items of {} have no type, and the narrowest N is then an int (Rule signature-letters).
        found = chosen.get(t.name, UNKNOWN)
        return INT if found == UNKNOWN and t.name == "N" else found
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

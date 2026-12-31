"""The types of the prove step (docs/spec/types.md): each type is a set of values, and a type is a
subtype of another exactly when it is a subset of it (Rule subtypes).

Ranges and other conditions are kept on Refined. Unknown stands for the type of an expression that
the prove step does not type yet: it is a subtype and a supertype of every type, so that a source
is never rejected for a form that the prover does not check."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from fractions import Fraction

from mathterpiece import colors
from mathterpiece.middle import numbers as num

# The number types, each a subset of the next (Rule number-types).
NUMBERS = ("int", "ratio", "real", "complex")


# The length of the longest number that an error gives in full. The text of a real is shorter.
MOST_DIGITS = 25


def shown(v) -> str:
    """A value known when compiling, as it is written in a source."""
    if v is None:
        return "none"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str) and colors.is_color(v):
        return f"#'{v[1:]}'" if v.startswith("#") else str(v)
    if isinstance(v, str):
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if isinstance(v, list):
        return "{" + " ".join(map(shown, v)) + "}"
    if isinstance(v, tuple):
        return "[" + " ".join(map(shown, v)) + "]"
    if isinstance(v, complex):
        return f"{shown(v.real)}{'-' if v.imag < 0 else '+'}{shown(abs(v.imag))}i"
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    text = str(v)
    # An int or a ratio near the number limit has 150 digits, of which the first few tell enough.
    return text if len(text) <= MOST_DIGITS else f"{float(v):.3g}"


class Type:
    pass


# The name of a declared type by the key of its declaration. The prove step sets it to a function
# that knows the names of the source.
NAMES: list = [str]


@dataclass(frozen=True)
class Unknown(Type):
    def __str__(self) -> str:
        return "?"


@dataclass(frozen=True)
class Prim(Type):
    """int, ratio, real, complex, bool, string, color, point, none."""

    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class ListT(Type):
    item: Type
    length: int | None = None

    def __str__(self) -> str:
        n = f" (length {self.length})" if self.length is not None else ""
        return f"list[{self.item}]{n}"


@dataclass(frozen=True)
class FuncT(Type):
    params: tuple[Type, ...] | None
    result: Type

    def __str__(self) -> str:
        if self.params is None:
            return "func"
        return "func[" + " ".join(str(t) for t in (*self.params, self.result)) + "]"


@dataclass(frozen=True)
class Obj(Type):
    """A type of objects: a shape kind, shape, a motif or a variant (by the key of its
    declaration), scene, formula, term, record, font, movement and the rest of Rule the-types."""

    kind: str
    key: int | str | tuple | None = None
    # The interfaces of an intersection, as movement&zero-duration (Rule type-forms).
    also: tuple = ()
    # When a value builds the name of the declaration, the name of the type in its file, since one
    # declaration in a foreach declares several types. None where the copy is not known, which
    # stands for any of them.
    copy: str | None = None
    # The same name for an error, as the source that is proved writes it.
    name: str | None = field(default=None, compare=False)

    def __str__(self) -> str:
        plain = self.key is None or self.kind == "record"
        name = self.kind if plain else self.name or NAMES[0](self.key)
        return "&".join((name, *map(NAMES[0], self.also)))


# Whether each value of a type has the attributes that an interface lists. The prove step sets it
# to a function that knows the interfaces of the source.
HOLDS: list = [lambda t, key: False]
# The attributes that each interface lists, by its key, set by the prover.
LISTED: list = [{}]
# The type of the shape in the body of a variant, of which the variant is a subtype (Rule
# motif-and-variant-types), and any other type as it is. The prove step sets it in the same way.
BASE: list = [lambda t: t]


@dataclass(frozen=True)
class Union(Type):
    members: frozenset

    def __str__(self) -> str:
        return "|".join(sorted(str(m) for m in self.members))


@dataclass(frozen=True)
class Refined(Type):
    """(T C…): a number type with a range, a list or string with a length, or a choice type."""

    base: Type
    lo: Fraction | float | None = None
    hi: Fraction | float | None = None
    lo_open: bool = False
    hi_open: bool = False
    one_of: tuple | None = None
    # The number of items of a string, from (length n). The length of a list is held by ListT.
    length: int | None = None

    def __str__(self) -> str:
        parts = [str(self.base)]
        if self.length is not None:
            parts.append(f"(length {self.length})")
        if self.lo is not None:
            parts.append(f"({'>' if self.lo_open else '>='} {shown(self.lo)})")
        if self.hi is not None:
            parts.append(f"({'<' if self.hi_open else '<='} {shown(self.hi)})")
        if self.one_of is not None:
            parts.append("(one-of " + " ".join(map(shown, self.one_of)) + ")")
        return "(" + " ".join(parts) + ")"


def default_number(t: Refined) -> Fraction | float | None:
    """The default value of a refined number type, None when it has none (Rule type-values)."""
    below = t.lo is not None and (t.lo > 0 or t.lo == 0 and t.lo_open)
    above = t.hi is not None and (t.hi < 0 or t.hi == 0 and t.hi_open)
    if not (below or above):
        return Fraction(0)
    bound = t.lo if t.lo is not None and not t.lo_open else t.hi
    if t.base == INT and bound is not None and bound != int(bound):
        # The bound is not an int, so it is not a value of the type.
        return None
    if t.lo is not None and not t.lo_open:
        # A bound that breaks another condition of the type is refused (Rule unproved-conditions).
        meets = t.hi is None or t.lo < t.hi or t.lo == t.hi and not t.hi_open
        return t.lo if meets else None
    if t.hi is None or t.hi_open:
        return None
    return t.hi if t.lo is None or t.lo < t.hi else None


@dataclass(frozen=True)
class Modular(Type):
    base: Type
    lo: Fraction | float
    hi: Fraction | float

    def __str__(self) -> str:
        return f"(modular {self.base} {shown(self.lo)} {shown(self.hi)})"


@dataclass(frozen=True)
class NoRange(Type):
    """A number type whose range the prover does not work out yet: Rule constraint-proof counts it
    as meeting every condition, so that no source is rejected for it. As a set, it is its base."""

    base: Type

    def __str__(self) -> str:
        return str(self.base)


UNKNOWN = Unknown()
INT, RATIO, REAL, COMPLEX = (Prim(n) for n in NUMBERS)
BOOL, STRING, COLOR, POINT, NONE = (Prim(n) for n in ("bool", "string", "color", "point", "none"))
# The type func, every function (Rule the-types). The type of a built-in function named as a value
# has params None too, but the result Unknown, since its calls are checked by its signature.
FUNC = FuncT(None, Prim("value"))
UNIT = Refined(REAL, Fraction(0), Fraction(1))
NONNEG = Refined(REAL, Fraction(0))
ANGLE = Modular(REAL, Fraction(0), Fraction(360))

# The object types and the types that hold them, from Rule the-types: each maps to the types
# directly above it.
SHAPE_KINDS = (
    "circle rect ellipse line triangle polyline polygon bezier arc ring text group".split()
)
LISTENER_KINDS = """on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter
    on-leave on-view on-ready on-live on-quiet on-show on-hide""".split()
OBJECT_PARENTS: dict[str, tuple[str, ...]] = {
    **{k: ("shape",) for k in SHAPE_KINDS},
    "shape": (),
    "motif": ("shape",),
    "variant": ("shape",),
    "animation": ("movement",),
    "scene": (),
    "formula": (),
    "term": (),
    "record": (),
    "font": ("record",),
    "movement": (),
    "movement-group": ("movement",),
    "page-object": (),
    "component": ("page-object",),
    "view": ("component",),
    "control": ("component", "writer"),
    "listener": ("page-object", "writer"),
    "writer": ("page-object",),
    "jumper": ("control",),
    "mover": ("control",),
    "canvas": ("view",),
    "readout": ("view",),
    "display": ("view",),
    "slider": ("jumper",),
    "toggle": ("jumper",),
    "button": ("mover",),
    "play": ("mover",),
    "stepper": ("mover",),
    **{k: ("listener",) for k in LISTENER_KINDS},
}


def union(*types: Type) -> Type:
    """The union of types, flattened, with each type that another holds left out."""
    flat: list[Type] = []
    for t in types:
        flat.extend(t.members if isinstance(t, Union) else [t])
    if any(isinstance(t, Unknown) for t in flat):
        return UNKNOWN
    flat = _with_known_items(flat)
    kept: list[Type] = []
    for t in flat:
        if any(t is not k and subtype(t, k) for k in kept):
            continue
        kept = [k for k in kept if not subtype(k, t)] + [t]
    return kept[0] if len(kept) == 1 else Union(frozenset(kept))


def _with_known_items(types: list[Type]) -> list[Type]:
    """The types without the type of {}, whose items have no type of their own, when another of them
    is a list: {} is a list of that type too."""
    empty = [t for t in types if isinstance(t, ListT) and isinstance(t.item, Unknown)]
    others = [t for t in types if isinstance(t, ListT) and not isinstance(t.item, Unknown)]
    if not empty or not others:
        return types
    lengths = {t.length for t in empty}
    out = [t for t in types if all(t is not e for e in empty)]
    return [
        ListT(t.item, None) if isinstance(t, ListT) and {t.length} != lengths else t for t in out
    ]


def is_ratio(t: Type) -> bool:
    """Whether the values of a type, but for none, are ratios."""
    while isinstance(t, (Refined, NoRange)):
        t = t.base
    if isinstance(t, Union):
        rest = [m for m in t.members if m != NONE]
        return len(rest) == 1 and is_ratio(rest[0])
    return t == Prim("ratio")


def held(v, t: Type):
    """A value as a value of the type t is held (Rule number-types): an int or a ratio that goes
    where a real is expected is held as the nearest real, also in a list and in a union, and a
    number that goes where a complex is expected as a complex."""
    if isinstance(v, bool) or not isinstance(v, (int, Fraction, float, list)):
        return v
    for m in t.members if isinstance(t, Union) else (t,):
        while isinstance(m, (Refined, NoRange, Modular)):
            m = m.base
        if isinstance(m, Union):
            v = held(v, m)
        elif isinstance(v, list):
            if isinstance(m, ListT):
                v = [held(x, m.item) for x in v]
        elif m == REAL and not isinstance(v, complex):
            v = num.to_real(v)
        elif m == COMPLEX and not isinstance(v, complex):
            v = complex(num.to_real(v), 0.0)
    return v


def has_none(t: Type) -> bool:
    if isinstance(t, Refined):
        return has_none(t.base)
    return t == NONE or isinstance(t, Union) and NONE in t.members


def without_none(t: Type) -> Type:
    if isinstance(t, Refined) and has_none(t.base):
        return Refined(without_none(t.base), t.lo, t.hi, t.lo_open, t.hi_open, t.one_of, t.length)
    if isinstance(t, Union):
        rest = [m for m in t.members if m != NONE]
        return union(*rest) if rest else NONE
    return t


def base(t: Type) -> Type:
    """The type without its conditions."""
    return t.base if isinstance(t, (Refined, NoRange)) else t


def _number_rank(t: Type) -> int | None:
    t = base(t)
    if isinstance(t, Prim) and t.name in NUMBERS:
        return NUMBERS.index(t.name)
    return None


def _obj_above(kind: str, other: str) -> bool:
    if kind == other:
        return True
    return any(_obj_above(p, other) for p in OBJECT_PARENTS.get(kind, ()))


def _within(a: Refined | Type, b: Refined) -> bool:
    """Whether the range of a lies inside the range of b."""
    lo, hi = (a.lo, a.hi) if isinstance(a, Refined) else (None, None)
    lo_open = a.lo_open if isinstance(a, Refined) else False
    hi_open = a.hi_open if isinstance(a, Refined) else False
    if b.lo is not None:
        if lo is None or lo < b.lo or lo == b.lo and b.lo_open and not lo_open:
            return False
    if b.hi is not None:
        if hi is None or hi > b.hi or hi == b.hi and b.hi_open and not hi_open:
            return False
    return True


def has_length(a: Type, n: int) -> bool:
    """Whether every string of a has n items: a has the condition (length n), or holds only
    choices of n items."""
    if isinstance(a, Union):
        return all(has_length(m, n) for m in a.members)
    if not isinstance(a, Refined):
        return False
    if a.length is not None:
        return a.length == n
    return a.one_of is not None and all(isinstance(v, str) and len(v) == n for v in a.one_of)


def _choices(t: Type) -> tuple | None:
    """The values of a type with a (one-of …), of bool, and of a short range of ints, and None for
    any other type."""
    if t == BOOL:
        return (False, True)
    if not isinstance(t, Refined):
        return None
    if t.one_of is not None:
        return t.one_of
    if t.base == INT and None not in (t.lo, t.hi) and t.hi - t.lo <= 1000:
        return tuple(k for k in range(math.ceil(t.lo), math.floor(t.hi) + 1) if _meets(k, t))
    return None


def _meets(v, t: Refined) -> bool:
    """Whether a value of the base of a type meets its conditions."""
    from mathterpiece.middle.evaluate import _equal

    if t.length is not None and (not isinstance(v, str) or len(v) != t.length):
        return False
    if t.one_of is not None and not any(_equal(v, c) for c in t.one_of):
        return False
    if t.lo is not None and (v < t.lo or v == t.lo and t.lo_open):
        return False
    return t.hi is None or v < t.hi or v == t.hi and not t.hi_open


def subtype(a: Type, b: Type) -> bool:
    """Whether every value of a is a value of b (Rule subtypes)."""
    if isinstance(a, Unknown) or isinstance(b, Unknown) or a == b:
        return True
    if isinstance(a, NoRange):
        return subtype(a.base, b)
    if isinstance(b, NoRange):
        return subtype(a, b.base)
    if isinstance(a, Union):
        return all(subtype(m, b) for m in a.members)
    if isinstance(b, Union):
        return any(subtype(a, m) for m in b.members)
    if isinstance(b, Refined):
        if not subtype(base(a), b.base):
            return False
        choices = _choices(a)
        if choices is not None:
            # A type with a known set of values is a subset when each of them meets b.
            return all(_meets(v, b) for v in choices)
        if b.length is not None and not has_length(a, b.length):
            return False
        return b.one_of is None and _within(a, b)
    if isinstance(a, Refined):
        if a.one_of is not None and _number_rank(b) is not None:
            return subtype(a.base, b)
        return subtype(a.base, b)
    if isinstance(a, Modular) or isinstance(b, Modular):
        # A modular type is a subtype only of itself (Rule subtypes).
        return False
    ra, rb = _number_rank(a), _number_rank(b)
    if ra is not None and rb is not None:
        return ra <= rb
    if isinstance(a, ListT) and isinstance(b, ListT):
        length_ok = b.length is None or a.length == b.length
        return length_ok and subtype(a.item, b.item)
    if isinstance(a, FuncT) and isinstance(b, FuncT):
        if b.params is None:
            return True
        if a.params is None:
            # A built-in function named as a value is checked by its signature. A value of the
            # type func may be any function.
            return isinstance(a.result, Unknown)
        if len(a.params) != len(b.params):
            return False
        # A function on more values is also a function on fewer: parameters go the other way.
        return all(subtype(q, p) for p, q in zip(a.params, b.params, strict=True)) and subtype(
            a.result, b.result
        )
    if isinstance(b, Obj) and (b.also or b.kind == "interface"):
        wanted = (*b.also, b.key) if b.kind == "interface" else b.also
        rest = b.kind == "interface" or subtype(a, replace(b, also=()))
        have = (*a.also, a.key) if isinstance(a, Obj) and a.kind == "interface" else ()
        return rest and all(k in have or HOLDS[0](a, k) for k in wanted)
    if isinstance(a, Obj) and a.also:
        return subtype(replace(a, also=()), b)
    if isinstance(a, Obj) and isinstance(b, Obj):
        if a.kind == "variant" and (below := BASE[0](a)) != a and subtype(below, b):
            return True
        if a.key is not None:
            same = (a.kind, a.key) == (b.kind, b.key)
            same = same and (a.copy == b.copy or None in (a.copy, b.copy))
            return same or b.key is None and _obj_above(a.kind, b.kind)
        return b.key is None and _obj_above(a.kind, b.kind)
    return False

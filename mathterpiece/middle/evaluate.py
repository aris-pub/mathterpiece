"""Evaluation of the expressions known when compiling (docs/spec/evaluation.md), for the fold step
(Rule compile-steps) and for the values known in the prove step.

A value is an int, a Fraction (a ratio), a float (a real), a complex, a bool, a str (a string or
a color, "#rrggbbaa" or "light-dark(…)"), a tuple of two floats (a point), a list (a list), a dict
(a record), a Closure (a function), or None (none). evaluate raises NotKnown for an expression
whose value is known only while drawing."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction

from mathterpiece import colors
from mathterpiece.middle import correct
from mathterpiece.middle import numbers as num
from mathterpiece.middle.format import format_complex, format_real
from mathterpiece.middle.resolve import Def, Ref
from mathterpiece.middle.types import (
    ListT,
    Refined,
    Type,
    Union,
    has_none,
    held,
    is_ratio,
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
    RatioLit,
    RealLit,
    StrLit,
)

# The call depth limit (Rule call-depth-limit).
# max-call-depth (Rule call-depth-limit).
CALL_DEPTH_LIMIT = 256
# A function that calls itself once in each step makes at most so many calls, and gains nothing
# from a kept value.
CALLS_BEFORE_KEEPING = CALL_DEPTH_LIMIT
# Each call of the evaluator takes a few frames of Python's stack.
sys.setrecursionlimit(max(sys.getrecursionlimit(), 40_000))
CONSTANTS = {"pi": math.pi, "tau": math.tau, "euler": math.e}
# The functions of one real (Rules number-functions and angle-functions). None is where one is
# undefined.
REAL_FUNCTIONS = {
    **{
        name: getattr(correct, name)
        for name in """sin cos tan sec csc cot sind cosd tand secd cscd cotd asin acos atan asec
        acsc acot asind acosd atand asecd acscd acotd""".split()
    },
    "exp": correct.e_to,
    "rad": correct.to_degrees,
    "turn": lambda x: 360 * x,
    "deg": lambda x: x,
    "to-rad": correct.to_radians,
    "to-turn": lambda x: x / 360,
}


class NotKnown(Exception):
    """The expression's value is known only while drawing."""


class BadColor(Exception):
    """A text known when compiling names no color. The prove step makes it a compile error (Rule
    color-literals)."""

    def __init__(self, text: str, node: Node):
        super().__init__(text)
        self.text = text
        self.node = node


class TooDeep(Exception):
    """A call goes beyond the call depth limit."""


def _meets(v, t: Type) -> bool:
    """Whether a value meets the conditions of a type (Rule constraints)."""
    if isinstance(t, ListT):
        return t.length is None or not isinstance(v, list) or len(v) == t.length
    if isinstance(t, Union):
        from mathterpiece.middle.prove import _value_decides

        return _value_decides(v, t) is not False
    if not isinstance(t, Refined):
        return True
    if t.length is not None and isinstance(v, str) and len(v) != t.length:
        return False
    if t.one_of is not None and not any(_equal(v, c) for c in t.one_of):
        return False
    if _is_number(v) and not isinstance(v, complex):
        x = Fraction(v)
        if t.lo is not None and (x < t.lo or t.lo_open and x == t.lo):
            return False
        if t.hi is not None and (x > t.hi or t.hi_open and x == t.hi):
            return False
    return True


# Stands for an argument that is not known, in a call whose duration may be known without it.
SKIPPED = object()


@dataclass
class Closure:
    params: list[int]
    body: Node
    env: dict
    # The default of each parameter that has one, by its key.
    defaults: dict = field(default_factory=dict)
    # For a result type that includes none, that type without none: a result that breaks its
    # conditions is none (Rule unproved-conditions).
    result: Type | None = None
    # For a declared function, its declaration and the values that it captured there. Each read
    # makes a new Closure, so two Closures with the same of both are the same object (Rule
    # identity).
    decl: int | None = None
    origin: dict | None = None


class Font(dict):
    """A font known when compiling, by its parts."""


@dataclass(frozen=True)
class ObjectValue:
    """An object, by the key of its declaration, as a value known when compiling."""

    decl: int


OBJECT_KINDS = frozenset(
    """circle rect ellipse line triangle polyline polygon bezier curve arc ring text group row
    column parametric scene formula""".split()
)


def holds_object(v) -> bool:
    """Whether a value is an object or holds one, which the .mtpc writes as a reference and not
    as a value."""
    if isinstance(v, ObjectValue):
        return True
    if isinstance(v, (list, tuple)):
        return any(holds_object(x) for x in v)
    if isinstance(v, dict):
        return any(holds_object(x) for x in v.values())
    return False


def _label(node: Node) -> str | None:
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Name):
        first = node.items[0]
        if len(first.parts) == 1 and isinstance(first.parts[0], str):
            return first.parts[0]
    return None


def _between(a: float, b: float, t: float) -> float:
    """The exact value of a + t × (b - a), rounded once."""
    x, y = Fraction(a), Fraction(b)
    return num.clamp(correct.nearest(x + Fraction(t) * (y - x)))


def known_color(text: str, node: Node) -> str:
    """The color that a text known when compiling names (Rule color-literals)."""
    color = colors.color_of(text)
    if color is None:
        raise BadColor(text, node)
    return color


def _channel(color: str, label: str) -> float:
    """A channel of a color. It is not known where the light value and the dark value of the color
    have different channels (Rule color-channels)."""
    k = "rgba".index(label)
    light, dark = (colors.channels(c)[k] for c in (colors.light(color), colors.dark(color)))
    if light != dark:
        raise NotKnown
    return light


def _part_of_key(v):
    """An argument as a part of the key of a call, or None. Numbers that are equal and of different
    types, and 0.0 and -0.0, are different arguments."""
    if isinstance(v, float):
        return (float, v, math.copysign(1, v))
    if isinstance(v, (bool, int, str, Fraction)):
        return (type(v), v)
    if isinstance(v, tuple) and len(v) <= 4:
        parts = tuple(map(_part_of_key, v))
        return None if None in parts else parts
    return None


class _Given:
    """The calls of functions that call functions, while the outermost of them runs: the values of
    those with an argument such as a list, which the evaluator does not keep longer, and the calls
    whose value is not known, which may be known in a later evaluation."""

    def __init__(self):
        self.calls: dict = {}
        self.not_known: dict = {}
        # How many calls ran before the first with such an argument that is kept.
        self.started = 0
        # A number for each list, by its items, and for each function and record, by identity. Each
        # is held with its number, so that no other value takes its id.
        self.numbers: dict = {}

    def part(self, v):
        """An argument as a part of the key of a call. Two arguments that a function can tell apart
        have different parts."""
        part = _part_of_key(v)
        if part is not None or v is None:
            return part
        if isinstance(v, complex):
            return (complex, self.part(v.real), self.part(v.imag))
        if isinstance(v, (list, tuple)):
            items = (type(v), tuple(map(self.part, v)))
            return self.numbers.setdefault(items, (len(self.numbers), None))[0:1]
        if isinstance(v, Closure) and v.decl is not None:
            return (Closure, v.decl, self.part(v.origin))
        return self.numbers.setdefault(id(v), (len(self.numbers), v))[0:1]


def _is_number(v) -> bool:
    return isinstance(v, (int, Fraction, float, complex)) and not isinstance(v, bool)


def _real(v) -> float:
    return num.to_real(v) if not isinstance(v, float) else v


def wrap(v, lo, hi):
    """v brought into the interval from lo up to hi, hi left out (Rule modular-types)."""
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float, Fraction)):
        return v
    start, end = Fraction(lo), Fraction(hi)
    out = start + (Fraction(v) - start) % (end - start)
    if isinstance(v, float):
        # Rounded once. A value just below lo can round up to hi, which is not in the interval.
        near = float(out)
        return near if near < end else float(lo)
    return int(out) if isinstance(v, int) and out.denominator == 1 else out


class Evaluator:
    def __init__(self, decls: dict, functions: dict[int, tuple], type_name=None):
        """decls: the declarations of the resolved source. functions: for each declared
        function, its parameter keys and its body. type_name: the name of the type of an
        expression, for type-of, which does not evaluate its argument."""
        self.decls = decls
        self.functions = functions
        self.type_name = type_name
        self.depth = 0
        # The values of the calls of declared functions, each with the call depth that it needed,
        # and the greatest depth reached since the call that is being evaluated began.
        self.calls: dict = {}
        self.reads: dict[int, tuple] = {}
        self.named: dict[int, frozenset] = {}
        self.given: _Given | None = None
        self.deepest = 0
        # For a function declared inside a foreach, the values of the names that its body reads
        # in that copy.
        self.captured: dict[int, dict] = {}
        self.defaults: dict[int, dict] = {}
        self.results: dict[int, Type] = {}
        # The ends of the modular type that a declared function has as its result type.
        self.result_ends: dict[int, tuple] = {}
        # For an expression node or the key of a parameter, the ends lo and hi of its modular
        # type, or None.
        self.modular = None
        # The declared animations by the keys of their names, whose uses are movements.
        self.animations: dict = {}
        # For a function that calls itself and evaluates to a movement, the value of a call of it,
        # while its body is proved, or a function that gives it for the node of a call and the
        # values of the names.
        self.lasting: dict = {}
        # The values that the functions of lasting gave, by the function and what it read.
        self.durations: dict = {}
        # The declared functions that evaluate to a movement and do not call themselves.
        self.moving: set[int] = set()
        # The value of (font_ …), given its node and a function that evaluates a part.
        self.font_value = None
        # For the key of a parameter, whether its type leaves none out.
        self.refuses_none = None
        # Whether an object, by the key of its declaration, may be none while drawing.
        self.may_be_none = None
        # The name of an object by the key of its declaration, for (name obj.name) in the prove
        # step (Rule names-from-values).
        self.object_name = None
        # The value of a read of a const attribute, given the node of the read, the values of the
        # names, and the key of the object when the evaluator found it.
        self.attribute = None
        # The type of an expression, or None when it is not known.
        self.type_at = None
        # The type of an expression, which the prove step finds now when it has not yet.
        self.type_of = None
        # (is X T) for a value of X, or None when the value does not tell.
        self.value_is = None

    def evaluate(self, node: Node, env: dict):
        v = self.value_of(node, env)
        if self.type_at is None or not isinstance(node, (Ref, Form)):
            return v
        if isinstance(v, (int, float, Fraction, list)) and not isinstance(v, bool):
            t = self.type_at(node)
            return v if t is None else held(v, t)
        return v

    def value_of(self, node: Node, env: dict):
        if isinstance(node, (IntLit, RealLit, ComplexLit)):
            return num.clamp(node.value)
        if isinstance(node, RatioLit):
            return num.clamp(num.ratio(node.value))
        if isinstance(node, (StrLit, BoolLit)):
            return node.value
        if isinstance(node, ColorLit):
            return node.value
        if isinstance(node, NoneLit):
            return None
        if isinstance(node, Ref):
            if node.decl in env:
                return env[node.decl]
            decl = self.decls.get(node.decl)
            if decl is not None and decl.kind == "builtin" and node.text in CONSTANTS:
                return CONSTANTS[node.text]
            if decl is not None and decl.kind == "builtin":
                return ("builtin", node.text)
            if decl is not None and decl.kind in OBJECT_KINDS:
                # A name that refers to an object is known when compiling (Rule
                # known-when-compiling), though its attributes may not be.
                return ObjectValue(node.decl)
            if node.decl in self.functions:
                params, body = self.functions[node.decl]
                return Closure(
                    params,
                    body,
                    {**self.captured.get(node.decl, {}), **env},
                    self.defaults.get(node.decl, {}),
                    self.results.get(node.decl),
                    node.decl,
                    self.captured.get(node.decl),
                )
            if node.decl in self.animations:
                # The name of an animation is a use of it with no arguments, whose duration is
                # known when compiling (Rule movement-duration).
                return self.evaluate(Form((node,), node.pos), env)
            raise NotKnown
        if not isinstance(node, Form) or not node.items:
            raise NotKnown
        label = _label(node)
        items = node.items
        if label == "is" and len(items) == 3 and self.value_is is not None:
            v = self.evaluate(items[1], env)
            told = None if holds_object(v) else self.value_is(node, v)
            if told is None:
                raise NotKnown
            return told
        if label == "if":
            try:
                test = self.evaluate(items[1], env)
            except NotKnown:
                # A movement chosen while drawing has a known duration when both of its
                # branches last the same time (Rule known-durations).
                a, b = self.evaluate(items[2], env), self.evaluate(items[3], env)
                movements = isinstance(a, tuple) and isinstance(b, tuple)
                if movements and a[:1] == b[:1] == ("movement",) and a[1] == b[1]:
                    return (*a[:2], a[2] if a[2] == b[2] else None, a[3] and b[3])
                raise
            if test is None:
                return None
            return self.evaluate(items[2] if test else items[3], env)
        if label == "let":
            if len(items) != 3:
                raise NotKnown
            inner = dict(env)
            for pair in items[1].items:
                # A value that nothing reads is not evaluated (Rule forms-evaluate-some-parts),
                # so one that is not known only matters when it is read.
                try:
                    inner[pair.items[0].decl] = self.evaluate(pair.items[1], inner)
                except NotKnown:
                    inner.pop(pair.items[0].decl, None)
            return self.evaluate(items[2], inner)
        if label in ("move", "with-lag"):
            # A movement is its duration, its own lag or None, and whether its duration is its own.
            # A move with none takes that of the group in which it is a member (Rule
            # movement-defaults).
            named = {_label(x): x for x in items[1:] if _label(x) in ("duration", "lag")}
            lag = self.evaluate(named["lag"].items[1], env) if "lag" in named else None
            given = label == "with-lag" or "duration" in named
            return ("movement", self.movement_duration(node, env, {}), lag, given)
        if label == "list-of":
            return [self.evaluate(x, env) for x in items[1:]]
        if label == "point-of":
            x, y = (self.evaluate(v, env) for v in items[1:3])
            if x is None or y is None:
                return None
            return (_real(x), _real(y))
        if label == "color-of":
            v = self.evaluate(items[1], env)
            return known_color(v, items[1]) if isinstance(v, str) else None
        if label == "fn":
            params = items[1]
            keys = (
                [params.decl]
                if isinstance(params, Def)
                else [p.decl if isinstance(p, Def) else p.items[1].decl for p in params.items]
            )
            return Closure(keys, items[2], dict(env))
        if label == "as" and len(items) == 3:
            return self.evaluate(items[2], env)
        if label == "const" and len(items) == 2:
            return self.evaluate(items[1], env)
        if label == "font" and len(items) > 1 and isinstance(items[1], NoneLit):
            # A font with no name is a value: its parts, each given or its default (Rule
            # font-parts).
            if self.font_value is None:
                raise NotKnown
            return self.font_value(node, lambda x: self.evaluate(x, env))
        if label == "type-of":
            if self.type_name is None:
                raise NotKnown
            return self.type_name(items[1])
        if label == "free":
            return self.evaluate(items[1], env)
        if label == "or?":
            for x in items[1:]:
                v = self.evaluate(x, env)
                if self.may_vanish(v):
                    raise NotKnown
                if v is not None:
                    return v
            return None
        if label == ".":
            return self.read(node, env)
        if label in ("rec",):
            raise NotKnown
        head = items[0]
        if isinstance(head, Ref) and head.decl in self.animations:
            # A use of an animation is its body with each parameter replaced by its argument
            # (Rule animation-movements).
            template = self.animations[head.decl]
            inner = dict(env)
            given = [x for x in items[1:] if _label(x) is None or _label(x) in SPECIAL_FORMS]
            for k, prm in enumerate(template.items[2].items):
                key = prm.decl if isinstance(prm, Def) else prm.items[1].decl
                if k < len(given):
                    try:
                        inner[key] = self.evaluate(given[k], env)
                    except NotKnown:
                        # The duration is known all the same when it does not read this argument.
                        inner.pop(key, None)
                elif isinstance(prm, Form) and len(prm.items) > 2:
                    inner[key] = self.evaluate(prm.items[2], env)
                elif (d := self.defaults.get(head.decl, {}).get(key)) is not None:
                    inner[key] = d[1]
            body = [x for x in template.items[3:] if _label(x) not in ("doc", "as")]
            if not body:
                raise NotKnown
            return self.evaluate(body[0], inner)
        if isinstance(head, Ref) and head.decl in self.lasting:
            lasts = self.lasting[head.decl]
            return lasts(node, env) if callable(lasts) else lasts
        fn = self.evaluate(items[0], env)
        named = {}
        args = []
        for x in items[1:]:
            if (
                isinstance(x, Form)
                and x.items
                and isinstance(x.items[0], Name)
                and _label(x) not in SPECIAL_FORMS
            ):
                named[_label(x)] = [self.evaluate(v, env) for v in x.items[1:]]
            else:
                try:
                    args.append(self.evaluate(x, env))
                except NotKnown:
                    if not self.may_skip(fn, len(args), x):
                        raise
                    args.append(SKIPPED)
        if fn == ("builtin", "fmt") and len(args) == 2 and type(args[0]) is int and self.type_at:
            t = self.type_at(items[1])
            if t is not None and is_ratio(t):
                # A ratio that is whole is formatted as a real is, and not as an int (Rule
                # string-functions).
                args[0] = Fraction(args[0])
        v = self.apply(fn, args, named)
        head = getattr(items[0], "text", None)
        if self.modular is None or head not in ("+", "-"):
            return v
        ends = self.modular(node)
        return wrap(v, *ends) if ends is not None else v

    def may_skip(self, fn, k: int, x: Node) -> bool:
        """Whether the duration of a call may be known though its argument k is not: the call
        evaluates to a movement whatever that argument is."""
        if not isinstance(fn, Closure) or fn.decl not in self.moving or k >= len(fn.params):
            return False
        if self.refuses_none is None or not self.refuses_none(fn.params[k]):
            return True
        # The call is none while the argument is none (Rule none-propagates).
        return self.type_of is not None and not has_none(self.type_of(x))

    def movement_duration(self, node: Form, env: dict, defaults: dict):
        """The duration of a movement: its own or its group's default for a move, and for a
        group the sum of its rounds, none when it never ends (Rule movement-duration)."""
        named = {_label(x): x for x in node.items[1:] if isinstance(x, Form) and _label(x)}
        if _label(node) == "move":
            given = named.get("duration") or defaults.get("duration")
            return 0 if given is None else self.evaluate(given.items[1], env)
        inner = dict(defaults)
        for d in named.get("defaults", Form(())).items[1:]:
            inner[_label(d)] = d
        rounds = self.evaluate(named["rounds"].items[1], env) if "rounds" in named else 1
        members = []
        for x in node.items[1:]:
            label = _label(x)
            if label in ("lag", "rounds", "defaults", "doc"):
                continue
            members.append(self.member_time(x, env, inner))
        end, start, before = 0, 0, None
        for k, (d, lag) in enumerate(members):
            if k > 0:
                if before is None:
                    # After a member that never ends, a later member with a lag starts never.
                    if lag:
                        return None
                else:
                    start = start + lag * before
            if d is None:
                return None
            end = max(end, start + d)
            before = d
        if rounds is None:
            return None
        return end * rounds

    def member_time(self, x: Node, env: dict, defaults: dict) -> tuple:
        """A member of a movement group: its duration, and its lag, its own or the default of
        the group, 0.5 otherwise."""
        if _label(x) == "if" and len(x.items) == 4:
            try:
                test = self.evaluate(x.items[1], env)
            except NotKnown:
                a, b = (self.member_time(y, env, defaults) for y in x.items[2:])
                if a[0] != b[0]:
                    raise
                return a if a == b else (a[0], self.given_time("lag", defaults, env))
            if isinstance(test, bool):
                return self.member_time(x.items[2 if test else 3], env, defaults)
        v = self.evaluate(x, env)
        if not (isinstance(v, tuple) and v[:1] == ("movement",)):
            raise NotKnown
        _, d, lag, given = v
        d = d if given else self.given_time("duration", defaults, env)
        return d, self.given_time("lag", defaults, env) if lag is None else lag

    def given_time(self, label: str, defaults: dict, env: dict):
        """The duration or the lag that the defaults of a movement group give to a member that has
        none of its own (Rule movement-defaults)."""
        if label in defaults:
            return self.evaluate(defaults[label].items[1], env)
        return 0 if label == "duration" else 0.5

    def may_vanish(self, v) -> bool:
        """Whether a value is an object that is none while it does not exist (Rule exists-when)."""
        return (
            isinstance(v, ObjectValue) and self.may_be_none is not None and self.may_be_none(v.decl)
        )

    def read(self, node: Form, env):
        whole_node, key = node.items[1], node.items[2]
        if isinstance(key, StrLit) and key.value == "name" and isinstance(whole_node, Ref):
            d = self.decls.get(whole_node.decl)
            if d is not None and d.kind in ("movement", "func"):
                # The value of a movement or of a function holds no name.
                return d.text
        try:
            whole = self.evaluate(whole_node, env)
        except NotKnown:
            # The value of an attribute can be known where its object is no value here.
            if self.attribute is None:
                raise
            return self.attribute(node, env, None)
        try:
            return self.part(whole, key, env)
        except NotKnown:
            if self.attribute is None or not isinstance(whole, ObjectValue):
                raise
            return self.attribute(node, env, whole.decl)

    def part(self, whole, key, env):
        if whole is None:
            return None
        if isinstance(key, StrLit):
            label = key.value
            if isinstance(whole, tuple) and whole[:1] == ("movement",):
                if label == "duration":
                    return whole[1]
                raise NotKnown
            if isinstance(whole, tuple) and label in ("x", "y"):
                return whole[0 if label == "x" else 1]
            if isinstance(whole, (tuple, complex)) and label in ("mod", "arg"):
                z = whole if isinstance(whole, tuple) else (whole.real, whole.imag)
                # The angle is in degrees, from 0 up to 360 (Rule the-types, angle).
                return num.clamp(correct.hypot(*z)) if label == "mod" else correct.arg(*z)
            if isinstance(whole, complex) and label in ("re", "im"):
                return whole.real if label == "re" else whole.imag
            if isinstance(whole, list) and label == "length":
                return len(whole)
            if isinstance(whole, str) and label == "length":
                return len(whole)
            if isinstance(whole, str) and label in ("r", "g", "b", "a"):
                return _channel(whole, label)
            if isinstance(whole, dict):
                if label not in whole:
                    raise NotKnown
                return whole[label]
            if isinstance(whole, ObjectValue) and label == "name" and self.object_name is not None:
                return self.object_name(whole.decl)
            raise NotKnown
        k = self.evaluate(key, env)
        if isinstance(whole, (list, tuple)) and isinstance(k, int) and not isinstance(k, bool):
            n = len(whole)
            if -n <= k < n:
                return whole[k]
            return None
        raise NotKnown

    def apply(self, fn, args: list, named: dict | None = None):
        """The value of a call, which is kept for the next call with the same arguments. Without
        this, a function that calls itself twice would need a time that doubles with each step, and
        so would a chain of functions that each call the one before twice."""
        if not isinstance(fn, Closure) or fn.decl is None:
            return self.applied(fn, args, named)
        if not self.functions_named(fn.decl):
            return self.apply_once(fn, args, named, None)
        if self.given is not None:
            return self.apply_once(fn, args, named, self.given)
        self.given = _Given()
        try:
            return self.apply_once(fn, args, named, self.given)
        finally:
            self.given = None

    def apply_once(self, fn: Closure, args: list, named: dict | None, given: _Given | None):
        """The value of a call of a declared function. given is None for one that names no other
        function."""
        key, calls = self.call_key(fn, args), self.calls
        if key is None and given is not None:
            given.started += 1
            if given.started > CALLS_BEFORE_KEEPING:
                read = [(k, fn.env[k]) for k in self.names_read(fn.decl) if k in fn.env]
                key, calls = (fn.decl, given.part([args, read])), given.calls
        if key is None:
            return self.applied(fn, args, named)
        found = calls.get(key)
        if found is None and given is not None:
            found = given.not_known.get(key)
        if found is not None:
            v, height = found
            if self.depth + height > CALL_DEPTH_LIMIT:
                raise TooDeep
            self.deepest = max(self.deepest, self.depth + height)
            if v is NotKnown:
                raise NotKnown
            return v
        before, self.deepest = self.deepest, self.depth
        try:
            v = self.applied(fn, args, named)
            if not _is_one_object(v):
                calls[key] = (v, self.deepest - self.depth)
        except NotKnown:
            if given is not None:
                given.not_known[key] = (NotKnown, self.deepest - self.depth)
            raise
        finally:
            self.deepest = max(self.deepest, before)
        return v

    def call_key(self, fn: Closure, args: list):
        """What the value of a call of a declared function depends on, or None when the value is
        kept no longer than the outermost call."""
        parts = tuple(map(_part_of_key, args))
        if None in parts:
            return None
        for k in self.names_read(fn.decl):
            if k in fn.env:
                part = _part_of_key(fn.env[k])
                if part is None:
                    return None
                parts += ((k, part),)
        return (fn.decl, parts)

    def functions_named(self, decl: int) -> frozenset:
        """The declared functions that are named in the body of a declared function, or in that of a
        function named there, at any depth."""
        found = self.named.get(decl)
        if found is None:
            seen: set = set()
            left: list = [self.functions[decl][1]]
            while left:
                x = left.pop()
                if isinstance(x, Form):
                    left += x.items
                elif isinstance(x, Ref) and x.decl in self.functions and x.decl not in seen:
                    seen.add(x.decl)
                    left.append(self.functions[x.decl][1])
            found = self.named[decl] = frozenset(seen)
        return found

    def names_read(self, decl: int) -> tuple:
        """The names, by their keys, that the body of a declared function reads and does not bind,
        with those that the functions named in it read."""
        found = self.reads.get(decl)
        if found is None:
            seen, names, bound = {decl}, set(), set(self.functions[decl][0])
            left = [self.functions[decl][1]]
            left += [d for d in self.defaults.get(decl, {}).values() if isinstance(d, Node)]
            while left:
                x = left.pop()
                if isinstance(x, Form):
                    left += x.items
                elif isinstance(x, Def):
                    bound.add(x.decl)
                elif isinstance(x, Ref):
                    if x.decl not in self.functions:
                        names.add(x.decl)
                    elif x.decl not in seen:
                        seen.add(x.decl)
                        left.append(self.functions[x.decl][1])
            found = self.reads[decl] = tuple(sorted(names - bound))
        return found

    def applied(self, fn, args: list, named: dict | None = None):
        named = named or {}
        if isinstance(fn, Closure):
            if self.depth >= CALL_DEPTH_LIMIT:
                raise TooDeep
            env = dict(fn.env)
            for k, a in zip(fn.params, args, strict=False):
                if a is SKIPPED:
                    env.pop(k, None)
                    continue
                if a is None and self.refuses_none is not None and self.refuses_none(k):
                    # A call evaluates to none when an argument that its parameter does not
                    # allow is none (Rule none-propagates).
                    return None
                # A parameter of a modular type brings the number that it receives into its
                # interval (Rule modular-types).
                ends = self.modular(k) if self.modular is not None else None
                env[k] = wrap(a, *ends) if ends is not None else a
            for k in fn.params[len(args) :]:
                if k not in fn.defaults:
                    raise NotKnown
                d = fn.defaults[k]
                # A parameter with no default holds the default value of its type.
                v = d[1] if isinstance(d, tuple) else self.evaluate(d, env)
                ends = self.modular(k) if self.modular is not None else None
                env[k] = wrap(v, *ends) if ends is not None else v
            self.depth += 1
            self.deepest = max(self.deepest, self.depth)
            try:
                v = self.evaluate(fn.body, env)
            finally:
                self.depth -= 1
            if fn.result is not None and v is not None and not _meets(v, fn.result):
                return None
            ends = self.result_ends.get(fn.decl)
            if ends is not None:
                # A result of a modular type is brought into its interval (Rule modular-types).
                return wrap(v, *ends)
            return v
        if isinstance(fn, tuple) and fn and fn[0] == "builtin":
            return self.builtin(fn[1], args, named)
        if isinstance(fn, tuple) and fn and fn[0] == "steps" and len(args) == 1:
            # The number of the N times (k + P) / N at t or before it, divided by N (Rule
            # steps-ease), counted exactly.
            _, n, at = fn
            # Its parameter is a unit, which holds a real.
            count = math.floor(Fraction(_real(args[0])) * n - Fraction(at)) + 1
            return min(n, max(0, count)) / n
        raise NotKnown

    def builtin(self, name: str, args: list, named: dict):
        if name in ("none?", "some?", "somes", "=", "!=") and any(map(self.may_vanish, args)):
            raise NotKnown
        if any(a is None for a in args) and name not in ("none?", "some?", "somes", "=", "!="):
            # A call evaluates to none when an argument is none (Rule none-propagates).
            return None
        if name == "steps" and args:
            # An ease, a function of a time from 0 to 1 (Rule steps-ease).
            return ("steps", args[0], named.get("at", [1])[0])
        if name == "unwrap" and len(args) == 1:
            # The number of a modular value as an ordinary number (Rule modular-types).
            return args[0]
        if name in ("+", "-", "*"):
            return self.arith(name, args)
        if name == "/":
            if len(args) == 2 and isinstance(args[0], tuple):
                x, y = (num.div(c, _real(args[1])) for c in args[0])
                return None if x is None else (x, y)
            return num.div(*args)
        if name == "mod":
            return num.mod(*args)
        if name == "^":
            return num.power(*args)
        if name in ("<", "<=", ">", ">="):
            a, b = Fraction(args[0]), Fraction(args[1])
            return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[name]
        if name in ("=", "!="):
            same = _equal(args[0], args[1])
            return same if name == "=" else not same
        if name == "not":
            return not args[0]
        if name == "none?":
            return args[0] is None
        if name == "some?":
            return args[0] is not None
        if name == "abs":
            return num.absolute(args[0])
        if name == "sqrt":
            return num.sqrt(args[0])
        if name == "log":
            x = _real(args[0])
            v = correct.log(x, *(_real(b) for b in args[1:]))
            return None if v is None else num.clamp(v)
        if name == "sign":
            return (Fraction(args[0]) > 0) - (Fraction(args[0]) < 0)
        if name in REAL_FUNCTIONS:
            v = REAL_FUNCTIONS[name](_real(args[0]))
            return None if v is None else num.clamp(v)
        if name in ("round", "floor", "ceil"):
            if name != "round":
                # The largest int at most X and the smallest at least X, by its exact value.
                x = Fraction(args[0])
                return num.clamp(math.floor(x) if name == "floor" else math.ceil(x))
            # A real is rounded on its shortest decimal form (Rule rounding).
            x = (
                Fraction(Decimal(repr(args[0])))
                if isinstance(args[0], float)
                else Fraction(args[0])
            )
            return math.floor(x + Fraction(1, 2)) if x >= 0 else -math.floor(-x + Fraction(1, 2))
        if name == "places":
            # On the decimal with the fewest digits that converts back to the real, halves away
            # from 0 (Rule rounding).
            x = (
                Fraction(Decimal(repr(args[0])))
                if isinstance(args[0], float)
                else Fraction(args[0])
            )
            if args[1] > 400:
                # No real has a digit so far after the point.
                return num.clamp(float(x))
            scale = Fraction(10) ** max(args[1], -400)
            y = x * scale
            r = math.floor(y + Fraction(1, 2)) if y >= 0 else -math.floor(-y + Fraction(1, 2))
            return num.clamp(float(Fraction(r) / scale))
        if name in ("min", "max") and not named:
            items = []
            for a in args:
                items.extend(a if isinstance(a, list) else [a])
            if not items:
                return None
            pick = min if name == "min" else max
            return pick(items, key=Fraction)
        if name == "tint":
            return colors.mix(args[0], "#ffffffff", _real(args[1]))
        if name == "shade":
            return colors.mix(args[0], "#000000ff", _real(args[1]))
        if name == "mix":
            return colors.mix(args[0], args[1], min(max(_real(args[2]), 0.0), 1.0))
        if name == "light-dark":
            return colors.light_dark(args[0], args[1])
        if name == "rgb":
            channels = [_real(c) for c in args]
            return colors.from_channels(channels if len(channels) == 4 else [*channels, 1.0])
        if name == "polar":
            # The angle is in degrees: x is R × cos A° and y is R × sin A° (Rule
            # point-functions).
            x, y = correct.polar(_real(args[0]), _real(args[1]))
            return (num.clamp(x), num.clamp(y))
        if name == "dist":
            (ax, ay), (bx, by) = args
            return num.clamp(correct.dist(ax, ay, bx, by))
        if name == "clamped":
            return _clamped(*args)
        if name == "lerp":
            return self.lerp(*args)
        if name == "concat":
            return "".join(args)
        if name == "fmt":
            return fmt(args[0], args[1] if len(args) > 1 else None)
        if name in LIST_FUNCTIONS or name in ("min", "max") and "key" in named:
            return self.list_function(name, args, named)
        raise NotKnown

    def arith(self, name: str, args: list):
        if any(isinstance(a, list) for a in args):
            lists = [a for a in args if isinstance(a, list)]
            if name == "*" and len(lists) == 1:
                out = lists[0]
                for a in args:
                    if not isinstance(a, list):
                        out = [self.arith("*", [x, a]) for x in out]
                return out
            return [self.arith(name, list(xs)) for xs in zip(*lists, strict=True)]
        if any(isinstance(a, tuple) for a in args):
            if name in ("*", "+") and len(args) == 1:
                return args[0]
            if name == "*":
                p = next(a for a in args if isinstance(a, tuple))
                r = next((a for a in args if not isinstance(a, tuple)), None)
                if r is None or len(args) > 2:
                    raise NotKnown
                return (num.clamp(p[0] * _real(r)), num.clamp(p[1] * _real(r)))
            if name == "-" and len(args) == 1:
                return (num.neg(args[0][0]), num.neg(args[0][1]))
            xs = [a[0] for a in args]
            ys = [a[1] for a in args]
            f = num.add if name == "+" else num.sub
            return (f(*xs), f(*ys))
        return {"+": num.add, "-": num.sub, "*": num.mul}[name](*args)

    def lerp(self, a, b, t):
        t = _real(t)
        if a is None or b is None:
            # An item of a list that is none (Rule none-propagates).
            return None
        if isinstance(a, str):
            # A color stops at its ends, and a number or a point goes past them (Rule
            # number-functions).
            return a if t < 0 else b if t > 1 else colors.mix(a, b, t)
        if isinstance(a, list):
            if len(a) != len(b):
                return None
            return [self.lerp(x, y, t) for x, y in zip(a, b, strict=True)]
        if isinstance(a, tuple):
            return tuple(_between(x, y, t) for x, y in zip(a, b, strict=True))
        return _between(_real(a), _real(b), t)

    def list_function(self, name: str, args: list, named: dict):
        call = self.apply
        if name == "range":
            lo, hi = args[0], args[1]
            if "num" in named:
                n = named["num"][0]
                if n < 0:
                    return None
                if n == 1:
                    return [lo]
                if any(isinstance(x, (float, Fraction)) for x in (lo, hi)):
                    # Each item worked out exactly and rounded once (Rule range-function).
                    a, b = Fraction(_real(lo)), Fraction(_real(hi))
                    items = (a + (b - a) * k / (n - 1) for k in range(n))
                    return [num.clamp(correct.nearest(x)) for x in items]
                step = num.div(num.sub(hi, lo), n - 1)
                return [num.add(lo, num.mul(step, k)) for k in range(n)]
            gap = named.get("gap", [1])[0]
            if gap == 0:
                return None
            # The numbers of a range are ints or reals.
            real = any(isinstance(x, (float, Fraction)) for x in (lo, hi, gap))
            start, end, step = (Fraction(_real(x)) if real else x for x in (lo, hi, gap))

            def item(k: int):
                # Exact, and rounded once for a real (Rule correctly-rounded-reals).
                x = start + k * step
                return num.clamp(correct.nearest(x)) if real else num.clamp(x)

            n = max(0, math.ceil(Fraction(end - start) / step))
            if n > 1_000_000:
                return None
            # An item just below HI may round to it.
            while n > 0 and (item(n - 1) >= end if step > 0 else item(n - 1) <= end):
                n -= 1
            return [item(k) for k in range(n)]
        xs = args[0]
        if name == "map":
            return [call(args[1], [x]) for x in xs]
        if name == "where":
            return [x for x in xs if call(args[1], [x])]
        if name == "first":
            return next((x for x in xs if call(args[1], [x])), None)
        if name == "sorted":
            return sorted(xs, key=lambda x: Fraction(call(args[1], [x])))
        if name == "reversed":
            return list(reversed(xs))
        if name == "reduce":
            acc = args[1]
            for x in xs:
                acc = call(args[2], [acc, x])
            return acc
        if name == "sum":
            return num.add(*xs) if xs else 0
        if name == "count":
            return sum(1 for x in xs if call(args[1], [x]))
        if name == "any":
            return any(call(args[1], [x]) for x in xs) if len(args) > 1 else any(xs)
        if name == "all":
            return all(call(args[1], [x]) for x in xs) if len(args) > 1 else all(xs)
        if name == "joined":
            return [x for a in args for x in a]
        if name == "flattened":
            return [x for a in xs for x in a]
        if name == "somes":
            return [x for x in xs if x is not None]
        if name == "has?":
            return any(_equal(x, args[1]) for x in xs)
        if name == "index":
            return next((k for k, x in enumerate(xs) if _equal(x, args[1])), None)
        if name == "repeated":
            return [args[0]] * args[1]
        if name == "slice":
            n = len(xs)
            a, b = (max(0, min(n, v + n if v < 0 else v)) for v in args[1:3])
            return xs[a:b]
        if name == "distinct":
            out, keys = [], []
            key = named.get("key", [None])[0]
            for x in xs:
                k = call(key, [x]) if key is not None else x
                if not any(_equal(k, seen) for seen in keys):
                    keys.append(k)
                    out.append(x)
            return out
        if name in ("min", "max"):
            key = named["key"][0]
            if not xs:
                return None
            pick = min if name == "min" else max
            return pick(xs, key=lambda x: Fraction(call(key, [x])))
        raise NotKnown


SPECIAL_FORMS = frozenset(
    {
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
        "is",
        "type-of",
        "rec",
        "color-of",
        "move",
        "with-lag",
        "foreach",
        # A font with no name, which is a value.
        "font",
    }
)
LIST_FUNCTIONS = frozenset(
    """range map where first sorted reversed reduce sum count any all joined flattened somes has?
    index repeated slice distinct""".split()
)


def _equal(a, b) -> bool:
    """Equality by content (Rule equality-by-content): an int or a ratio compared with a real is
    converted to the nearest real first."""
    if _is_number(a) and _is_number(b):
        if isinstance(a, complex) or isinstance(b, complex):
            return complex(_real(a) if not isinstance(a, complex) else a) == complex(
                _real(b) if not isinstance(b, complex) else b
            )
        if isinstance(a, float) or isinstance(b, float):
            return _real(a) == _real(b)
        return Fraction(a) == Fraction(b)
    if isinstance(a, str) and isinstance(b, str):
        # A color has one text (mathterpiece/colors.py), and a string is equal by its characters.
        return a == b and colors.is_color(a) == colors.is_color(b)
    if any(isinstance(x, tuple) and x[:1] == ("movement",) for x in (a, b)):
        # The value of a movement is its duration alone, which does not tell one from another.
        raise NotKnown
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, Closure) and isinstance(b, Closure) and a.decl is not None:
        return a.decl == b.decl and a.origin is b.origin
    if isinstance(a, Closure) or isinstance(b, Closure):
        return a is b
    if isinstance(a, dict) and isinstance(b, dict):
        # Two fonts are equal by their parts, and a record is equal to itself alone.
        fonts = isinstance(a, Font) and isinstance(b, Font)
        return a is b or fonts and all(_equal(a[part], b[part]) for part in a)
    return a == b


def _clamped(x, lo, hi):
    if isinstance(x, tuple):
        return tuple(map(_clamped, x, lo, hi))
    return min(hi, max(lo, x, key=Fraction), key=Fraction)


def _is_one_object(v) -> bool:
    """Whether a value holds an object that its evaluation made, which no other evaluation makes
    again (Rule identity). The value of a movement is its duration alone, and no two movements are
    compared by it."""
    if isinstance(v, list):
        return any(map(_is_one_object, v))
    return isinstance(v, (Closure, dict))


def fmt(x, spec: str | None = None) -> str:
    """The text of a value (Rule string-functions): as an mtp literal, or by a format spec as
    Python 3.12 formats it, with each number first rounded by Rule rounding."""
    if spec is None or not spec and isinstance(x, Fraction):
        return _literal(x)
    if isinstance(x, str):
        return format(x, spec)
    if isinstance(x, int) and spec[-1:] not in tuple("eEfFgG%"):
        return format(x, spec)
    if isinstance(x, complex):
        # An error where Python has one.
        format(x, spec)
        return format_complex(Decimal(repr(x.real)), Decimal(repr(x.imag)), spec)
    if not isinstance(x, int):
        format(float(x), spec)
        if "." not in spec and spec[-1:] not in tuple("eEfFgGn%"):
            # With neither a type nor a precision, Python gives every digit of a real.
            return format(float(x), spec)
    if isinstance(x, Fraction):
        with localcontext() as exact:
            exact.prec = 1500
            d = Decimal(x.numerator) / Decimal(x.denominator)
    else:
        # The shortest decimal that converts back to the real, which is what a real is rounded by.
        d = Decimal(x) if isinstance(x, int) else Decimal(repr(float(x)))
    return format_real(d, spec)


def _literal(x) -> str:
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, Fraction):
        return str(x)
    if isinstance(x, float):
        return repr(x)
    if isinstance(x, complex):
        sign = "+" if x.imag >= 0 else "-"
        return f"{x.real!r}{sign}{abs(x.imag)!r}i"
    if isinstance(x, str):
        return x
    if isinstance(x, tuple):
        return "[" + " ".join(repr(float(c)) for c in x) + "]"
    if isinstance(x, list):
        return "{" + " ".join(_literal(i) for i in x) + "}"
    if x is None:
        return "none"
    return str(x)

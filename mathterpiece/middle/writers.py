"""The rules of the prove step on writers and on what reads what (docs/spec/well-formedness.md and
docs/spec/concurrency.md): writable-targets, writer-guards, movements-at-once, and
no-dependency-cycles for the attributes of a shape and for exists-when.

Containers are named by tuples: ("v", key) for a variable, and ("a", key, label) for an attribute of
the shape declared with that key."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from mathterpiece.errors import CompileError
from mathterpiece.middle import numbers as num
from mathterpiece.middle.evaluate import CALL_DEPTH_LIMIT, ObjectValue
from mathterpiece.middle.resolve import CONSTANTS, RAND_NAMES, Decl, Def, Ref, Resolved
from mathterpiece.middle.types import (
    COLOR,
    COMPLEX,
    NONE,
    POINT,
    STRING,
    UNKNOWN,
    ListT,
    NoRange,
    Obj,
    Refined,
    Union,
    base,
    has_none,
    subtype,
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
    RatioLit,
    RealLit,
    StrLit,
    plain_variant,
)

# The attributes of a group itself, which its members may read, and its own named arguments.
GROUP_ATTRIBUTES = frozenset(
    """shift shift-x shift-y rotate scale-x scale-y name length gap align fixed-size""".split()
)
# The arguments of a view or a control that must be known when compiling (Rules play-rest,
# mover-signatures and display-signature).
KNOWN_PARTS = frozenset({("play", "rest"), ("play", "buttons"), ("display", "kind")})
# The attributes that stand for two containers each (Rule target-containers): a pos is an x and a
# y, and a shift a shift-x and a shift-y (docs/spec/data-model.md, the part "Objects").
JOINT = {"pos": ("x", "y"), "shift": ("shift-x", "shift-y")}
GROUP_OWN = frozenset(
    {
        "defaults",
        "clip",
        "shift-x",
        "shift-y",
        "rotate",
        "scale-x",
        "scale-y",
        "doc",
        "fixed-size",
        "gap",
        "align",
    }
)
# The parts of a primitive that a writer may write to by a label (docs/spec/data-model.md).
VALUE_PARTS = {
    POINT: ("x", "y", "mod", "arg"),
    COMPLEX: ("re", "im", "mod", "arg"),
    COLOR: ("r", "g", "b", "a"),
}
# The forms that make a value, which no container holds.
MADE_VALUES = frozenset({"list-of", "point-of", "color-of", "rec"})
LITERALS = (IntLit, RatioLit, RealLit, ComplexLit, StrLit, BoolLit, ColorLit, NoneLit)
SHAPES = frozenset(
    """circle rect ellipse line triangle polyline polygon bezier arc ring text group row
    column""".split()
)
# The shapes whose x, y and pos are worked out from their points (Rule writable-targets).
POINT_SHAPES = frozenset({"line", "triangle", "polyline", "polygon", "bezier"})
# The attributes of the shapes of POINT_SHAPES that hold their points.
POINT_LABELS = ("points", "from", "to", "a", "b", "c", "controls")
# The attribute of a shape of POINT_SHAPES that holds some of its points as a list.
LIST_OF_POINTS = {"polyline": "points", "polygon": "points", "bezier": "controls"}
WRITERS = frozenset(
    """slider range-slider dial number-field text-field toggle select multi-select button play
    stepper on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter on-leave
    on-view on-ready on-live on-quiet on-show on-hide""".split()
)
STAND_INS = frozenset({"on-show", "on-hide"})
# The listeners of which the body of a view holds one for each source, and one on-view.
ONE_FOR_A_SOURCE = STAND_INS | frozenset(
    """on-view on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter
    on-leave""".split()
)
# The controls that write their target directly, by jumps (Rule the-types).
JUMPERS = frozenset(
    "slider range-slider dial number-field text-field toggle select multi-select".split()
)
# The controls whose body holds options beside guards (Rule select-options).
SELECTS = frozenset({"select", "multi-select"})
GUARD_OPS = frozenset({"<", "<=", ">", ">="})


# The most copies of a foreach that are compared with each other in a movement group.
MOST_COPIES = 50
# The most calls of functions that call themselves that are followed from one call.
MOST_CALLS = 300
# What timeline gives for a movement that never runs, since no call goes that deep.
NEVER = object()


def _parts(label: str) -> tuple:
    return JOINT.get(label, (label,))


def check(resolved: Resolved, prover=None) -> set:
    """The writer checks. The result holds the containers that some writer writes to: ("at", pos,
    label) for an attribute of the shape declared at pos. prover holds what the prove step found,
    such as the copies that a name built from values names."""
    w = _Writers(resolved.decls)
    if prover is not None:
        w.prover = prover
        w.fields = {k for fields in prover.field_keys.values() for k in fields.values()}
        w.values = prover.values
        w.body_copies = prover.body_copies
    for forms in (*resolved.imported, resolved.forms):
        for f in forms:
            w.collect(f)
    for forms in (*resolved.imported, resolved.forms):
        for f in forms:
            w.stand_in_uses(f)
    for forms in (*resolved.imported, resolved.forms):
        for f in forms:
            w.writers(f)
    if prover is not None:
        # An imported body is checked in its own file (Rule check-bodies-once).
        w.bodies = [
            n
            for f in resolved.forms
            for n in _walk(f)
            if _function_body(n)
            or _label(n) == "animation"
            and len(n.items) > 2
            and isinstance(n.items[2], Form)
            and n.items[2].items
        ]
        w.body_params = {_param(p): p for n in w.bodies for p in _body_params(n)}
        w.check_bodies()
        w.body_ends()
        w.check_ends()
    return w.written


def holds_guards(x: Node) -> bool:
    """Whether an item of a control or a listener is a guard, or a let or a foreach of guards."""
    if _label(x) in ("let", "foreach"):
        body = x.items[2 if _label(x) == "let" else 3 :]
        return bool(body) and all(holds_guards(y) for y in body)
    return _call(x) in GUARD_OPS and len(x.items) == 3


def holds_options(x: Node) -> bool:
    """Whether an item of a select is an option or a guard, or a let or a foreach of them."""
    if _label(x) in ("let", "foreach"):
        body = x.items[2 if _label(x) == "let" else 3 :]
        return bool(body) and all(holds_options(y) for y in body)
    return _label(x) == "opt" or holds_guards(x)


def _label(node: Node) -> str | None:
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Name):
        first = node.items[0]
        if len(first.parts) == 1 and isinstance(first.parts[0], str):
            return first.parts[0]
    return None


def _call(node: Node) -> str | None:
    """The name of the function that a call calls."""
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Ref):
        return node.items[0].text
    return None


def _head_kind(node: Form) -> str | None:
    """The shape kind of a declaration's head, also when written H|none."""
    label = _label(node)
    if label in SHAPES:
        return label
    head = node.items[0] if isinstance(node, Form) and node.items else None
    if _label(head) == "type-union":
        for t in head.items[1:]:
            if isinstance(t, Name) and t.parts[0] in SHAPES:
                return t.parts[0]
    return None


def _shapes_in(x: Node):
    """The keys of the shapes that a body item declares directly, through let and foreach."""
    if not isinstance(x, Form) or not x.items:
        return
    if _label(x) in ("let", "foreach"):
        for y in x.items[2:]:
            yield from _shapes_in(y)
    elif _head_kind(x) is not None and len(x.items) > 1 and isinstance(x.items[1], Def):
        yield x.items[1].decl


BOX_POINTS = frozenset(
    "box-point top bottom left right top-left top-right bottom-left bottom-right".split()
)


# The attributes of a shape that its box leaves out (Rule shape-box).
BOX_LEAVES_OUT = frozenset(
    """fill stroke stroke-width opacity fill-opacity stroke-opacity dash dash-offset line-cap
    line-join drawn pointer-events head-start head-end head-size pos name""".split()
)


def _walk(node: Node):
    yield node
    if isinstance(node, Form):
        for x in node.items:
            yield from _walk(x)


def _replaced(node: Node, given: dict) -> Node:
    """The node with each parameter replaced by what given holds for it."""
    if isinstance(node, Ref):
        return given.get(node.decl, node)
    if isinstance(node, Form):
        items = tuple(_replaced(x, given) for x in node.items)
        # The prove step notes what a node names by the node itself.
        same = all(a is b for a, b in zip(items, node.items, strict=True))
        return node if same else Form(items, node.pos)
    return node


def _known(node: Node):
    if isinstance(node, (IntLit, RealLit)):
        return Fraction(node.value)
    if isinstance(node, RatioLit):
        return node.value
    return None


def _named(items, label: str):
    """The named argument (label X) among items."""
    return next((x for x in items if _label(x) == label and len(x.items) == 2), None)


def _param(prm: Node) -> int:
    """The key of a parameter."""
    return prm.decl if isinstance(prm, Def) else prm.items[1].decl


def _function_body(node: Node) -> tuple:
    """The body of a func or an fn, with or without a result type, and () for any other node."""
    if not isinstance(node, Form) or not node.items:
        return ()
    head = node.items[0]
    if _label(head) == "type-apply" and len(head.items) > 1 and isinstance(head.items[1], Name):
        name = head.items[1].parts
    else:
        name = head.parts if isinstance(head, Name) else ()
    if name == ("func",):
        return node.items[3:]
    if name == ("fn",):
        return node.items[2:]
    return ()


def _body_params(node: Node) -> tuple:
    """The parameters of a func, an fn or an animation, and () for any other node."""
    if _label(node) == "animation":
        params = node.items[2] if len(node.items) > 2 else None
    elif _function_body(node):
        # The parameters come right before the body.
        params = node.items[len(node.items) - len(_function_body(node)) - 1]
    else:
        params = None
    if isinstance(params, Def):
        # (fn k …) has one parameter, written with no list around it.
        return (params,)
    return params.items if isinstance(params, Form) else ()


def _members(items) -> list:
    """The members of a movement group, in order, with the items of each let and foreach in
    place of it."""
    out: list = []
    for x in items:
        label = _label(x)
        if label == "let":
            out += _members(x.items[2:])
        elif label == "foreach":
            out += _members(x.items[3:])
        elif label not in ("defaults", "lag", "rounds", "doc"):
            out.append(x)
    return out


def _of_copy(container: tuple, env: dict) -> tuple:
    """A container of a copy of a foreach, with the values of the foreach names of the copy."""
    return (*container, repr(sorted(env.items(), key=repr))) if env else container


def _named_as(owner, env: dict) -> tuple:
    """A shape declared with a motif, as a container of a shape of its body holds it."""
    return owner, repr(sorted(env.items(), key=repr))


def _around(container: tuple, around: tuple) -> tuple:
    """A container of a shape of the body of a motif, with the shapes declared with a motif that
    hold it, from the outermost in. The shapes of a body have one key for every such shape."""
    if not around:
        return container
    if isinstance(container[-1], tuple):
        return (*container[:-1], around + container[-1])
    return (*container, around)


def _container(shape: tuple, label: str) -> tuple:
    """The container of an attribute of a shape, given as held gives it."""
    key, env, around = shape
    return _around(_of_copy(("a", key, label), env), around)


def _same_container(first: set, second: set) -> bool:
    """Whether two sets of writes share a container. The x and the y of a point are two
    containers (Rule target-containers)."""
    return any(c == d and (k is None or m is None or k == m) for c, k in first for d, m in second)


def _spelled(node: Node) -> str:
    """A target or the first side of a guard as it is written, such as p.x or g[0].r."""
    if isinstance(node, (Ref, Def)):
        return node.text
    if isinstance(node, IntLit):
        return str(node.value)
    if _label(node) == "." and len(node.items) == 3:
        whole, part = _spelled(node.items[1]), node.items[2]
        return f"{whole}.{part.value}" if isinstance(part, StrLit) else f"{whole}[{_spelled(part)}]"
    return f"({_label(node) or _call(node) or '...'} ...)"


def _is_func(head: Node) -> bool:
    """Whether a head is func[R]."""
    f = head.items[1] if isinstance(head, Form) and len(head.items) > 1 else None
    return isinstance(f, Name) and f.parts == ("func",)


def _holds_none(t) -> bool:
    """Whether a value of a type may be none, or a list with an item that may be none."""
    if t == UNKNOWN:
        return False
    if has_none(t):
        return True
    while isinstance(t, (Refined, NoRange)):
        t = t.base
    return isinstance(t, ListT) and _holds_none(t.item)


@dataclass(frozen=True)
class _Sum:
    """A time in seconds that reads durations or lags not known when compiling: const plus the
    sum of factor * unknown for each pair in terms. Each unknown is at least 0, and its range is
    kept by _Writers.ranges."""

    const: Fraction
    terms: tuple = ()

    def __add__(self, other):
        other = other if isinstance(other, _Sum) else _Sum(Fraction(other))
        factors = dict(self.terms)
        for unknown, factor in other.terms:
            factors[unknown] = factors.get(unknown, 0) + factor
        terms = tuple(sorted(((u, f) for u, f in factors.items() if f != 0), key=repr))
        return _Sum(self.const + other.const, terms)

    __radd__ = __add__

    def __mul__(self, number):
        if isinstance(number, _Sum):
            return NotImplemented
        number = Fraction(number)
        if number == 0:
            return _Sum(Fraction(0))
        return _Sum(self.const * number, tuple((u, f * number) for u, f in self.terms))

    __rmul__ = __mul__

    def __sub__(self, other):
        return self + other * -1

    def __rsub__(self, other):
        return self * -1 + other


# Stands for a built-in constant among the reads of an expression.
CONSTANT = ("constant",)


class _Writers:
    def __init__(self, decls: dict[int, Decl]):
        self.written: set = set()
        self.values: dict = {}
        self.body_copies = lambda items, options=False, values=None: list(items)
        self.animations: dict[int, Form] = {}
        self.movements: dict[int, Form] = {}
        self.formulas: dict = {}
        # The keys of the fields of the records.
        self.fields: set[int] = set()
        # The animations used in an on-show or an on-hide.
        self.in_stand_ins: set[int] = set()
        self.functions: dict[int, Form] = {}
        # The shapes that each collection holds directly.
        self.children: dict[int, list] = {}
        self.decls = decls
        # The status of each container: "free", "bound" or "const".
        self.status: dict[tuple, str] = {}
        # The containers that each bound container reads.
        self.reads: dict[tuple, set] = {}
        self.kinds: dict[int, str] = {}
        # The expression and the conditions of each container.
        self.expressions: dict[tuple, tuple] = {}
        self.prover = None
        # The declaration of each shape, and the motif or the variant of each shape declared with
        # one, by the key of the shape. A shape with no name has the key ("at", its position).
        self.nodes: dict = {}
        self.template_of: dict = {}
        self.templates: dict[int, Form] = {}
        # The defaults that a shape declared with a motif gives to the shapes of its body.
        self.body_defaults: dict = {}
        # The defaults that the collections around each shape give it.
        self.inherited: dict = {}
        # The parameters of the motifs and the variants.
        self.params: set[int] = set()
        # The values of the foreach names of the copy of a writer that is checked.
        self.copy: dict = {}
        # The containers to which a writer may write none, and the movements whose duration is
        # above 0, which are checked once every writer is known (Rule none-ends).
        self.none_written: set = set()
        self.ends: dict = {}
        # Each movement of a movement group that comes right after a jump to the same target,
        # with the to of that jump.
        self.after_jump: dict = {}
        # The functions, and the animations with parameters, whose movements the prove step checks
        # once, for every value of each parameter (Rule check-bodies-once), and the keys of their
        # parameters, each with its declaration.
        self.bodies: list = []
        self.body_params: dict = {}
        # Whether timeline is checking a body once, so that a duration or a lag that reads a
        # parameter is an unknown (a _Sum), and the range of each unknown, as (lowest, highest).
        self.symbolic = False
        self.ranges: dict = {}
        # The keys of the variables declared as seeds.
        self.seeds: list[int] = []
        # The functions called in an on-show or an on-hide.
        self.called_in_stand_ins: set[int] = set()
        # The function whose body is checked once, and for each function that calls itself and is
        # followed through its calls, how many of them may still run, one in another.
        self.checked: int | None = None
        self.steps: dict[int, int] = {}
        self.followed = 0

    def fail(self, msg: str, node: Node, rules: tuple[str, ...] = ()) -> None:
        raise CompileError(msg, getattr(node, "pos", None) or Form(()).pos, rules)

    # What each container is, and what it reads.

    def containers_read(self, node: Node) -> set:
        """The containers that an expression reads, directly."""
        out = set()
        for n in _walk(node):
            if isinstance(n, Ref):
                d = self.decls.get(n.decl)
                if d is not None and d.kind in ("variable", "instance", *SHAPES):
                    out.add(("v", n.decl))
            if _label(n) == "." and len(n.items) == 3 and isinstance(n.items[2], StrLit):
                key = self.shape_named(n.items[1])
                if key is not None:
                    for label in _parts(n.items[2].value):
                        out.add(("a", key, label))
        return out

    def shape_named(self, node: Node):
        """The key of what a name stands for, or of a member read by its name or by a known index,
        as g.c and g[0], and None for any other expression."""
        if isinstance(node, Ref):
            return node.decl
        if _label(node) != "." or len(node.items) != 3:
            return None
        members = self.children.get(self.shape_named(node.items[1]), [])
        part = node.items[2]
        if isinstance(part, IntLit):
            k = part.value
            return members[k] if -len(members) <= k < len(members) else None
        if isinstance(part, StrLit):
            named = (m for m in members if m in self.decls and self.decls[m].text == part.value)
            return next(named, None)
        return None

    def status_of(self, value: Node, conditions, env: dict | None = None) -> str:
        """Whether a container with this expression is free, bound or const (Rule variables). env
        holds the values of the foreach names of its copy."""
        value = self.evaluated(value, env or {})
        if any(_label(c) == "const" for c in conditions) or _label(value) == "const":
            return "const"
        if _label(value) == "free" or isinstance(value, LITERALS):
            return "free"
        if self.prover is not None and self.prover.only_names_objects(value):
            return "free"
        reads = self.all_reads(value, set())
        if not reads:
            # A value that reads no container is free, with that starting value.
            return "free"
        # A known value that reads only const containers is const (Rule variables). A random call
        # is never known when compiling.
        const = all(self.known_const(r) for r in reads)
        return "const" if const and not self.calls_random(value) else "bound"

    def known_const(self, container) -> bool:
        """Whether a container is a built-in constant, or const with a value known when compiling
        (Rule known-when-compiling)."""
        if container == CONSTANT:
            return True
        if self.status_at(container) != "const":
            return False
        value = self.const_expression(container)
        return value is None or self.prover is None or self.prover.compile_time(value)

    def all_reads(self, node: Node, seen: set) -> set:
        """The containers that an expression reads, through the functions that it calls too, and
        CONSTANT for a built-in constant. A shape read only for its attributes counts as them."""
        out = self.containers_read(node)
        wholes = {
            id(n.items[1])
            for n in _walk(node)
            if _label(n) == "." and len(n.items) == 3 and isinstance(n.items[2], StrLit)
        }
        bare = {("v", n.decl) for n in _walk(node) if isinstance(n, Ref) and id(n) not in wholes}
        out = {r for r in out if r[0] != "v" or r in bare}
        for n in _walk(node):
            out |= self.copies_reads(n)
            if not isinstance(n, Ref):
                continue
            if n.decl in self.params:
                # A parameter of a motif stands for an attribute of the shape declared with it.
                out.add(("p", n.decl))
            elif n.decl not in seen and (bound := self.bound_to(n.decl)) is not None:
                seen.add(n.decl)
                inner = self.all_reads(bound, seen)
                if not all(self.known_const(r) for r in inner):
                    out |= inner
            d = self.decls.get(n.decl)
            if d is not None and d.kind == "builtin" and n.text in CONSTANTS:
                out.add(CONSTANT)
            elif n.decl in self.functions and n.decl not in seen:
                seen.add(n.decl)
                for x in self.functions[n.decl].items[3:]:
                    out |= self.all_reads(x, seen)
        return out

    def evaluated(self, node: Node, env: dict) -> Node:
        """An expression with only the branch taken of each if whose test is known, since no other
        branch is evaluated (Rule known-condition-takes-one-branch)."""
        if self.prover is None or not isinstance(node, Form):
            return node
        items = node.items
        if _label(node) == "if" and len(items) == 4:
            test = self.prover.evaluate_in(items[1], self.prover.with_lets(items[1], env))
            if isinstance(test, bool):
                items = (*items[:2], items[2] if test else items[3])
        out = tuple(self.evaluated(x, env) for x in items)
        same = len(out) == len(node.items) and all(
            a is b for a, b in zip(out, node.items, strict=True)
        )
        return node if same else Form(out, node.pos)

    def copies_reads(self, node: Node) -> set:
        """The container of a copy of a foreach that an expression reads by its name."""
        if self.prover is None:
            return set()
        if _label(node) == "." and len(node.items) == 3 and isinstance(node.items[2], StrLit):
            whole, part = node.items[1], node.items[2].value
            if not isinstance(whole, Ref):
                return {("a", owner, part) for owner, _ in self.named_copies(whole)}
        return {("v", k) for k in self.keys_read(node) if self.decls[k].kind == "variable"}

    def keys_read(self, node: Node) -> list:
        """The keys of the declarations that a name known only in the prove step may name."""
        seen = self.prover.copies_read.get(id(node)) if self.prover is not None else None
        if seen is None or seen[0] is not node:
            return []
        return list(dict.fromkeys(k for k, _ in seen[1] if k in self.decls))

    def named_copies(self, node: Node) -> list:
        """The key of each shape that such a name may name, with the values of the foreach names
        of its copy."""
        if not self.keys_read(node):
            return []
        values = self.prover.copy_values_of
        return [
            (k, values.get((k, text), {})) for k, text in self.copies_named(node) if k in self.kinds
        ]

    def copies_named(self, node: Node) -> list:
        """Each (key, name) that a name built from values may name. In a copy of a foreach in
        which the string of a (name S) is known, only the declaration of that name."""
        copies = list(self.prover.copies_read[id(node)][1])
        if self.copy and _label(node) == "name" and len(node.items) == 2:
            text = self.prover.text_in(node.items[1], self.copy)
            if isinstance(text, str) and "." not in text:
                return [(k, first) for k, first in copies if first == text]
        return copies

    def copy_containers(self, node: Node) -> list:
        """The containers of the copies of a foreach that a name built from values names, or the
        attribute of such a copy. The copies share the key of their declaration, so each container
        also holds which copy it belongs to."""
        if self.prover is None:
            return []
        if _label(node) == "." and len(node.items) == 3 and isinstance(node.items[2], StrLit):
            if isinstance(node.items[1], Ref):
                return []
            part = node.items[2].value
            return [
                _of_copy(("a", owner, label), env)
                for owner, env in self.named_copies(node.items[1])
                for label in _parts(part)
            ]
        return [
            ("v", k, text)
            for k, text in (self.copies_named(node) if self.keys_read(node) else ())
            if k in self.decls and self.decls[k].kind == "variable"
        ]

    def bound_to(self, key: int) -> Node | None:
        """The value of a let name, or the list of a foreach whose name is known only while
        drawing."""
        if self.prover is None:
            return None
        if key in self.prover.let_values:
            return self.prover.let_values[key]
        if key in self.prover.foreach_of and not self.prover.compile_time_name(key):
            return self.prover.foreach_of[key].items[2]
        return None

    def status_at(self, container: tuple, env: dict | None = None) -> str:
        """Whether a container is free, bound or const, in the copy with the values env."""
        if container in self.status:
            status = self.status[container]
            if status == "free" or not env or container not in self.expressions:
                return status
            return self.status_of(*self.expressions[container], env)
        if container[0] == "p":
            const = self.prover is not None and container[1] in self.prover.const_params
            return "const" if const else "free"
        if container[0] != "a":
            return "free"
        _, owner, label = container
        if owner in self.template_of:
            return self.status_in(self.template_of[owner], label)
        given = self.inherited.get(owner, {}).get(label)
        return self.status_of(given, ()) if given is not None else "free"

    def const_expression(self, container: tuple) -> Node | None:
        """X for a const container whose value the source writes."""
        if container in self.expressions:
            return self.expressions[container][0]
        if container[0] != "a":
            return None
        _, owner, label = container
        if owner not in self.template_of:
            return self.inherited.get(owner, {}).get(label)
        template = self.templates.get(self.template_of[owner])
        for x in _walk(Form(tuple(template.items[3:]))) if template is not None else ():
            if not isinstance(x, Form) or len(x.items) < 2:
                continue
            if _label(template) == "variant" and _label(x) == label:
                return x.items[1]
            if isinstance(x.items[1], Def) and x.items[1].text == label:
                held = self.expressions.get(("v", x.items[1].decl))
                if held is not None:
                    return held[0]
        return None

    def status_in(self, key: int, label: str) -> str:
        """The status of an attribute that a shape declared with a motif or a variant does not
        set itself (Rule motif-shapes)."""
        template = self.templates.get(key)
        if template is None:
            return "free"
        for prm in template.items[2].items:
            decl = prm.decl if isinstance(prm, Def) else prm.items[1].decl
            if self.decls[decl].text != label:
                continue
            if self.prover is not None and decl in self.prover.const_params:
                return "const"
            given = prm.items[2] if isinstance(prm, Form) and len(prm.items) > 2 else None
            return self.status_of(given, ()) if given is not None else "free"
        body = [x for x in template.items[3:] if isinstance(x, Form)]
        if _label(template) == "variant":
            for x in body:
                if any(_label(y) == label for y in x.items[1:]):
                    # Rule motif-and-variant-types: the variant sets the attribute.
                    return "const"
                if isinstance(x.items[0], Ref):
                    return self.status_in(x.items[0].decl, label)
        for x in _walk(Form(tuple(body))):
            if isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def):
                if x.items[1].text == label and ("v", x.items[1].decl) in self.status:
                    return self.status[("v", x.items[1].decl)]
        return "free"

    def const_labels(self, key: int) -> set:
        """The labels of the const parameters of a motif or a variant."""
        template = self.templates.get(key)
        if template is None or self.prover is None:
            return set()
        return self.prover.const_param_labels(template)

    def calls_random(self, node: Node) -> bool:
        for n in _walk(node):
            if isinstance(n, Ref) and n.text in RAND_NAMES:
                d = self.decls.get(n.decl)
                if d is not None and d.pos.line == 0:
                    return True
        return False

    def box_reads(self, body: list, key: int, what: str) -> None:
        """Rule no-dependency-cycles: the box of a collection, or of a shape declared with a
        motif, is worked out from the shapes in it, so no shape in it reads that box."""
        for x in body:
            for n in _walk(x):
                if (
                    isinstance(n, Form)
                    and len(n.items) > 1
                    and isinstance(n.items[0], Ref)
                    and n.items[0].text in BOX_POINTS
                    and self.decls.get(n.items[0].decl) is not None
                    and self.decls[n.items[0].decl].kind == "builtin"
                    and isinstance(n.items[1], Ref)
                    and n.items[1].decl == key
                ):
                    self.fail(
                        f"a shape in {what} reads the box of {what}, which holds it",
                        n,
                        rules=("no-dependency-cycles",),
                    )

    def key_of(self, node: Form):
        """The key of a declaration: that of its name, that under which the prove step proved it
        when its name is built from values, or its position when it has no name."""
        name = node.items[1] if len(node.items) > 1 else None
        if isinstance(name, Def):
            return name.decl
        built = self.prover.built_keys.get(id(node)) if self.prover is not None else None
        if built is not None and built[0] is node:
            return built[1]
        return ("at", node.pos) if isinstance(name, NoneLit) else None

    def collect(self, node: Node, defaults: dict | None = None) -> None:
        if not isinstance(node, Form) or not node.items:
            return
        defaults = defaults or {}
        if _label(node) in ("motif", "variant") and len(node.items) > 2:
            if isinstance(node.items[1], Def):
                self.templates[node.items[1].decl] = plain_variant(node)[0]
            for prm in node.items[2].items:
                self.params.add(prm.decl if isinstance(prm, Def) else prm.items[1].decl)
        if _label(node) == "motif" and len(node.items) > 3:
            for x in node.items[3:]:
                if _label(x) == "as" and len(x.items) == 2 and isinstance(x.items[1], Def):
                    self.box_reads(node.items[3:], x.items[1].decl, "a motif")
        if _label(node) == "animation" and len(node.items) > 2 and isinstance(node.items[1], Def):
            self.animations[node.items[1].decl] = node
        if _label(node) == "movement" and len(node.items) > 2 and isinstance(node.items[1], Def):
            self.movements[node.items[1].decl] = node
        if _label(node) == "formula" and self.key_of(node) is not None:
            self.formulas[self.key_of(node)] = node
        head = node.items[0]
        is_func = _label(node) == "func" or _label(head) == "type-apply" and _is_func(head)
        if is_func and len(node.items) > 3 and isinstance(node.items[1], Def):
            self.functions[node.items[1].decl] = node
        kind = _head_kind(node)
        head = node.items[0]
        if _label(head) == "type-union":
            head = next((t for t in head.items[1:] if isinstance(t, Ref)), head)
        if kind is None and isinstance(head, Ref):
            d = self.decls.get(head.decl)
            if d is not None and d.kind in ("motif", "variant"):
                # The parameters of a shape declared with a motif are free, bound or const as
                # variables whose values are their arguments (Rule motif-shapes).
                kind = "instance"
        key = self.key_of(node)
        if _label(node) == "scene" and key is not None:
            self.children[key] = [y for x in node.items[2:] for y in _shapes_in(x)]
        if kind is not None and key is not None:
            self.kinds[key] = kind
            self.nodes[key] = node
            if kind == "instance":
                self.template_of[key] = head.decl
            else:
                self.inherited[key] = self.defaults_of(kind, defaults)
            own = next((x for x in node.items[2:] if _label(x) == "defaults"), None)
            if own is not None:
                defaults = {**defaults, **{_label(d): d.items[1] for d in own.items[1:]}}
            if kind == "instance":
                self.body_defaults[key] = defaults
            for x in node.items[2:]:
                for y in _shapes_in(x):
                    self.children.setdefault(key, []).append(y)
            if kind in ("group", "row", "column"):
                self.group_reads(node, key)
                self.box_reads(node.items[2:], key, "a collection")
            for x in node.items[2:]:
                label = _label(x)
                if (
                    label
                    and len(x.items) == 2
                    and isinstance(x.items[0], Name)
                    # (circle a) declares a, and is no argument circle.
                    and not isinstance(x.items[1], Def)
                    and not (isinstance(x.items[1], NoneLit) and _head_kind(x) is not None)
                    and label not in ("let", "foreach", "exists-when", "defaults", "like")
                ):
                    if label == "clip":
                        # The shape of a clip has containers of its own, and is no member that takes
                        # the defaults of the collection (Rule clips).
                        self.collect(x.items[1], {})
                    container = ("a", key, label)
                    self.status[container] = self.status_of(x.items[1], ())
                    if kind == "instance" and label in self.const_labels(head.decl):
                        # Each argument of a const parameter is const (Rule const-value).
                        self.status[container] = "const"
                    self.expressions[container] = (x.items[1], ())
                    self.reads[container] = self.containers_read(x.items[1])
                else:
                    self.collect(x, defaults)
            self.shape_cycles(key)
            return
        if (
            _label(node) == "exists-when"
            and len(node.items) == 3
            and isinstance(node.items[1], Ref)
        ):
            shape = node.items[1].decl
            if any(c[1] == shape for c in self.containers_read(node.items[2]) if len(c) > 1):
                self.fail(
                    "an exists-when may not read the shape that it decides: whether the shape"
                    " exists would read itself",
                    node,
                    rules=("no-dependency-cycles",),
                )
            return
        if len(node.items) > 2 and key is not None:
            d = self.decls.get(key)
            if d is not None and d.kind == "variable":
                from mathterpiece.middle.prove import _is_seed_type

                seed_types = self.prover.seed_types if self.prover is not None else set()
                if _is_seed_type(node, seed_types):
                    self.seeds.append(key)
                values = [
                    x
                    for x in node.items[2:]
                    if _label(x) not in ("const", ">=", ">", "<=", "<", "length", "one-of", "doc")
                    or len(x.items) == 3
                ]
                conditions = [x for x in node.items[2:] if x not in values]
                container = ("v", key)
                if values:
                    self.status[container] = self.status_of(values[0], conditions)
                    self.expressions[container] = (values[0], conditions)
                    self.reads[container] = self.containers_read(values[0])
                else:
                    self.status[container] = (
                        "const"
                        if conditions and any(_label(c) == "const" for c in conditions)
                        else "free"
                    )
        for x in node.items[1:]:
            self.collect(x, defaults)

    def defaults_of(self, kind: str, defaults: dict) -> dict:
        """The defaults that a shape of a kind takes from the collections around it (Rule
        collection-defaults)."""
        from mathterpiece.middle.lower import default_attributes

        if not defaults:
            return {}
        return {k: v for k, v in defaults.items() if k in default_attributes(kind)}

    def group_reads(self, node: Form, key: int) -> None:
        """Rule self-reference, items 3 and 4: inside a group, nothing reads the whole group: an
        attribute of all the members, or a member chosen by an index known only while drawing. A
        read of the number of members, and of a member chosen by its name or by a known index, is
        none."""
        members = set()
        for x in node.items[2:]:
            if isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def):
                members.add(x.items[1].text)
        for x in node.items[2:]:
            label = _label(x)
            if label in GROUP_OWN - {"clip", "defaults"} or not isinstance(x, Form):
                continue
            part_of_group = label in ("clip", "defaults")
            whole = f"the {label} of a collection" if part_of_group else "a member of a group"
            # g.members.length, the number of the members, is known when compiling, except in
            # the count or the list of a foreach, which makes the members.
            making = {
                id(m)
                for f in _walk(x)
                if _label(f) == "foreach" and len(f.items) > 2
                for m in _walk(f.items[2])
            }
            allowed = set()
            for n in _walk(x):
                if _label(n) != "." or len(n.items) != 3:
                    continue
                part = n.items[2]
                if isinstance(part, StrLit):
                    if part.value == "length" and id(n) not in making:
                        allowed.add(id(n.items[1]))
                elif _known(part) is not None or self.known_after_expand(part):
                    allowed.add(id(n.items[1]))
            inside = set()
            for n in _walk(x):
                if _label(n) != "." or len(n.items) != 3 or not isinstance(n.items[1], Ref):
                    continue
                if n.items[1].decl != key:
                    continue
                inside.add(id(n.items[1]))
                part = n.items[2]
                if isinstance(part, StrLit):
                    counted = part.value == "members" and id(n) in allowed
                    named = part.value in members or part.value in GROUP_ATTRIBUTES
                    if not counted and not named:
                        self.fail(
                            f"{whole} may not read the whole group", n, rules=("self-reference",)
                        )
                elif id(n.items[1]) not in allowed:
                    self.fail(
                        f"{whole} may not read a member chosen while drawing",
                        n,
                        rules=("self-reference",),
                    )
            for n in _walk(x) if part_of_group else ():
                if isinstance(n, Ref) and n.decl == key and id(n) not in inside:
                    self.fail(f"{whole} may not read the collection", n, rules=("self-reference",))

    def index_known(self, node: Node) -> bool:
        """Whether an index is known when compiling, in each copy and for each argument of an
        animation, which is checked at each use."""
        if self.prover is None:
            return _known(node) is not None
        return self.prover.compile_time(node, frozenset(self.prover.animation_params))

    def drawn_whole(self, node: Node) -> bool:
        """Whether the X of a target (. X K) is an if that chooses its object while drawing, so
        that the target is no one container."""
        if self.prover is None:
            return False
        if isinstance(node, Ref) and node.decl in self.prover.let_values:
            return self.drawn_whole(self.prover.let_values[node.decl])
        if _label(node) == "if" and len(node.items) == 4:
            return not self.prover.compile_time(
                node.items[1], frozenset(self.prover.animation_params)
            ) or any(self.drawn_whole(x) for x in node.items[2:])
        if _label(node) == "or?" and len(node.items) > 2:
            # The or? chooses its object while drawing when that is when its first shape is
            # known to exist or not.
            local = frozenset(self.prover.animation_params)
            return not self.prover.exists_known(node.items[1], local) or any(
                self.drawn_whole(x) for x in node.items[1:]
            )
        if _label(node) in (".", "as") and len(node.items) == 3:
            return self.drawn_whole(node.items[1 if _label(node) == "." else 2])
        return False

    def known_after_expand(self, node: Node) -> bool:
        """Whether an expression reads only literals and the names of a let or a foreach, so that
        it is known in each copy once the expand step has made them."""
        for n in _walk(node):
            if isinstance(n, Ref):
                d = self.decls.get(n.decl)
                if d is not None and d.kind not in ("binding", "builtin"):
                    return False
        return True

    def shape_cycles(self, key: int) -> None:
        """Rule no-dependency-cycles for the attributes of one shape."""
        attrs = {c for c in self.reads if c[0] == "a" and c[1] == key}
        seen: dict[tuple, int] = {}

        def visit(c, stack):
            if c in stack:
                self.fail(
                    f"the attribute {c[2]} of a shape reads itself through its other attributes",
                    self.nodes[key],
                    rules=("no-dependency-cycles",),
                )
            if seen.get(c) == 1:
                return
            for d in self.reads.get(c, ()):
                if d in attrs:
                    visit(d, stack | {c})
            seen[c] = 1

        for c in attrs:
            visit(c, frozenset())

    # Writers.

    def writers(self, node: Node, stand_in: bool = False) -> None:
        if not isinstance(node, Form) or not node.items:
            return
        label = _label(node)
        if label == "interface":
            # Its items (T A) may name the type of a control.
            return
        if label in WRITERS:
            self.writer(node, label)
            return
        if label in ("canvas", "readout", "display"):
            self.view_listeners(node)
        if label == "movement" and len(node.items) > 2:
            self.target(node.items[2], node, False)
            if isinstance(node.items[1], Def):
                # A movement that a writer names is not a move of that writer, so its writes
                # are found here (Rule none-ends).
                self.timeline(Ref(node.items[1].text, node.items[1].decl, node.pos), {}, False)
        if label == "move" and len(node.items) > 1:
            # A move in the body of an animation is checked here, since target() checks only
            # the moves of writers and declared movements.
            self.no_font_target(node.items[1])
        if label == "animation" and len(node.items) > 2 and isinstance(node.items[1], Def):
            # A movement of an on-show or an on-hide may write to a bound attribute, so the body
            # of an animation used in one is checked at each use only.
            self.animation_targets(node, {}, node.items[1].decl in self.in_stand_ins)
            if isinstance(node.items[2], Form) and not node.items[2].items:
                # The body of an animation with no parameters is the same at each use, so it is
                # checked once here, used or not (Rule movements-at-once).
                self.timeline(
                    Ref(node.items[1].text, node.items[1].decl, node.pos),
                    {},
                    node.items[1].decl in self.in_stand_ins,
                )
        for x in node.items[1:]:
            self.writers(x, stand_in)

    def view_listeners(self, view: Form) -> None:
        """The rules on the listeners in the body of one view, in which each copy of a foreach is a
        listener of its own: one on-view (Rule one-on-view), one listener of each kind for each
        source (Rules listener-signatures and one-show-and-hide-per-shape), and an on-live beside
        each on-quiet (Rule on-quiet-needs-on-live)."""
        found: list = []
        self.listeners_in(view.items[2:], {}, {}, found)
        kinds = {_label(x) for x, _, _ in found}
        if "on-quiet" in kinds and "on-live" not in kinds:
            self.fail(
                "an on-quiet is in a view whose body holds an on-live",
                view,
                rules=("on-quiet-needs-on-live",),
            )
        seen: set = set()
        for x, env, places in found:
            kind = _label(x)
            if kind not in ONE_FOR_A_SOURCE:
                continue
            key = (kind, None if kind == "on-view" else self.source_of(x, env, places))
            if key in seen and kind == "on-view":
                self.fail("a canvas has one on-view", x, rules=("one-on-view",))
            if key in seen and kind in STAND_INS:
                self.fail(
                    f"a canvas has one {kind} for each shape",
                    x,
                    rules=("one-show-and-hide-per-shape",),
                )
            if key in seen:
                self.fail(
                    f"the body of one view holds two {kind} listeners with one source",
                    x,
                    rules=("listener-signatures",),
                )
            seen.add(key)

    def listeners_in(self, items, env: dict, places: dict, out: list) -> None:
        """Each listener among the items of the body of a view, with the values of the foreach
        names of its copy, and which copy of each foreach it is in."""
        for x in items:
            if _label(x) == "let":
                self.listeners_in(x.items[2:], env, places, out)
            elif _label(x) == "foreach" and self.prover is not None:
                name = x.items[1].decl
                for k, v in enumerate(self.prover.copy_values(x, env)):
                    self.listeners_in(x.items[3:], {**env, name: v}, {**places, name: k}, out)
            elif _label(x) in WRITERS:
                out.append((x, env, places))

    def source_of(self, listener: Form, env: dict, places: dict):
        """What tells the source of a listener, in one copy, from that of another listener."""
        from mathterpiece.middle.prove import NOT_KNOWN

        source = listener.items[1] if len(listener.items) > 1 else None
        if source is None or self.prover is None or self.prover.is_movement_node(source):
            return None
        if _label(source) == "as":
            # A source would come before the (as N).
            return None
        read = {n.decl for n in _walk(source) if isinstance(n, Ref)} & set(places)
        copy = tuple((k, places[k]) for k in places if k in read)
        outer = self.copy
        self.copy = {k: v for k, v in env.items() if v is not NOT_KNOWN}
        try:
            owners = self.owners(source, {})
            around = self.motifs_around(source, {})
            if isinstance(source, Ref) and source.decl in places:
                # The name of a foreach over shapes stands for one of them in each copy.
                items = self.item_owners(self.prover.foreach_of[source.decl].items[2], {})
                k = places[source.decl]
                owners = items[k : k + 1] if len(items) > k else owners
        finally:
            self.copy = outer
        if len(owners) != 1:
            return source, copy
        key, values = owners[0]
        if isinstance(self.nodes[key].items[1], Def):
            return key, around
        # The copies of a foreach that declares shapes share one key.
        return key, around, repr(sorted(values.items(), key=repr)) if values else copy

    def branch_taken(self, node: Form, args: dict | None = None) -> Node | None:
        """The branch of an if whose test is known when compiling, and None when the test is
        known only while drawing (Rule known-condition-takes-one-branch)."""
        from mathterpiece.middle.prove import NOT_KNOWN

        if self.prover is None or _label(node) != "if" or len(node.items) != 4:
            return None
        test = self.prover.known(_replaced(node.items[1], args or {}))
        if test is NOT_KNOWN or not isinstance(test, bool):
            return None
        return node.items[2] if test else node.items[3]

    def walk(self, node: Node):
        """Each node inside a node, as _walk gives them, but without the branch that is not
        taken of an if whose test is known when compiling (Rule
        known-condition-takes-one-branch)."""
        yield node
        if not isinstance(node, Form):
            return
        taken = self.branch_taken(node)
        for x in node.items if taken is None else (*node.items[:2], taken):
            yield from self.walk(x)

    def is_movement(self, node: Node) -> bool:
        """Whether an item of a writer is a movement, such as an if whose branches are
        movements (Rule the-types)."""
        from mathterpiece.middle.prove import _is_movement_type

        if self.prover is None:
            return False
        t = without_none(self.prover.type_of_node(node))
        return t != UNKNOWN and _is_movement_type(t)

    def uses(self, node: Node) -> list[Form]:
        """Each use of an animation in a node."""
        return [
            x
            for x in self.walk(node)
            if isinstance(x, Form)
            and x.items
            and isinstance(x.items[0], Ref)
            and x.items[0].decl in self.animations
        ]

    def stand_in_uses(self, node: Node) -> None:
        """Notes the animations used in an on-show or an on-hide, directly or in the body of
        another."""
        for x in _walk(node):
            if _label(x) in STAND_INS:
                todo = self.uses(x) + self.calls(x)
                while todo:
                    key = todo.pop().items[0].decl
                    if key in self.functions:
                        if key not in self.called_in_stand_ins:
                            self.called_in_stand_ins.add(key)
                            body = Form(_function_body(self.functions[key]), x.pos)
                            todo += self.uses(body) + self.calls(body)
                    elif key not in self.in_stand_ins:
                        self.in_stand_ins.add(key)
                        todo += self.uses(self.animations[key]) + self.calls(self.animations[key])

    def calls(self, node: Node) -> list[Form]:
        """Each call of a function declared with func in a node."""
        return [
            x
            for x in _walk(node)
            if isinstance(x, Form)
            and x.items
            and isinstance(x.items[0], Ref)
            and x.items[0].decl in self.functions
        ]

    def animation_use(self, use: Form, args: dict, stand_in: bool) -> None:
        """Rule writable-targets for a use of an animation: its body with each parameter replaced
        by its argument, or by its default (Rule animation-movements)."""
        template = self.animations[use.items[0].decl]
        given = {}
        for k, prm in enumerate(template.items[2].items):
            key = prm.decl if isinstance(prm, Def) else prm.items[1].decl
            if k + 1 < len(use.items):
                given[key] = _replaced(use.items[k + 1], args)
            elif isinstance(prm, Form) and len(prm.items) > 2:
                given[key] = prm.items[2]
        self.animation_targets(template, given, stand_in)

    def animation_targets(self, template: Form, given: dict, stand_in: bool) -> None:
        for x in template.items[3:]:
            for m in self.walk(x):
                if _label(m) != "move" or len(m.items) < 2 or isinstance(m.items[1], NoneLit):
                    continue
                for target in self.plain(_replaced(m.items[1], given), {}):
                    if not any(
                        isinstance(r, Ref)
                        and self.decls.get(r.decl) is not None
                        and self.decls[r.decl].kind == "binding"
                        for r in _walk(target)
                    ):
                        # A target that reads a parameter is known only at each use, and one that
                        # reads the name of a foreach or a let only once it is expanded.
                        self.target(target, m, stand_in)
            for use in self.uses(x):
                self.animation_use(use, given, stand_in)

    def plain(self, node: Node, args: dict) -> list:
        """A target, once for each string that a K in it may be, with the string in place (Rule
        writable-targets). args holds the arguments of the animation that the movement is in."""
        if self.prover is None or _label(node) != "." or len(node.items) != 3:
            return [node]
        key = node.items[2]
        key = key if isinstance(key, StrLit) else _replaced(key, args)
        out = []
        for whole in self.plain(node.items[1], args):
            if isinstance(key, StrLit) or not self.prover.is_text(key):
                out.append(Form((node.items[0], whole, key), node.pos))
                continue
            for env in self.copies_inside([key]):
                text = self.prover.text_in(key, env)
                part = StrLit(text, key.pos) if isinstance(text, str) else key
                out.append(Form((node.items[0], whole, part), node.pos))
        out = list(dict.fromkeys(out))
        # The prove step notes what a node names by the node itself.
        return [node] if out == [node] else out

    def copies_inside(self, keys: list) -> list[dict]:
        """The copies of the foreach forms that are inside the writer and whose names the keys
        read, with the values of the copy of the writer."""
        if self.prover is None:
            return [self.copy]
        return list(self.prover.loop_copies(self.prover.loops_read(keys, self.copy), self.copy))

    def copies(self, node: Form) -> list[dict]:
        """The copies of a writer that have other strings in their targets or their guards, each
        with the values of the foreach names of that copy."""
        if self.prover is None:
            return [{}]
        targets = []
        for x in node.items[1:]:
            if _label(x) == ".":
                targets.append(x)
            elif holds_options(x):
                guards = [n for n in _walk(x) if holds_guards(n)]
                targets += [n for g in guards for n in _walk(g) if _label(n) == "."]
            for m in _walk(x):
                if _label(m) == "move" and len(m.items) > 1:
                    targets.append(m.items[1])
        keys = [key for target in targets for key in self.prover.string_keys(target)]
        if len(targets) > 1 or any(holds_guards(x) for x in node.items[1:]):
            # What a guard names, and what two movements write to, is compared in each copy.
            keys += [key for target in targets for key in self.member_keys(target)]
            keys += [x for use in self.uses(node) for x in use.items[1:]]
        if _label(node) in STAND_INS and len(node.items) > 1:
            # What the movement writes to is compared with the source in each copy.
            keys += self.member_keys(node.items[1])
        for use in self.uses(node):
            for prm, x in zip(
                self.animations[use.items[0].decl].items[2].items, use.items[1:], strict=False
            ):
                if (prm.decl if isinstance(prm, Def) else prm.items[1].decl) in (
                    self.prover.key_params
                ):
                    keys.append(x)
        inside = {id(x) for x in _walk(node)}
        loops = [f for f in self.prover.loops_read(keys) if id(f) not in inside]
        return list(self.prover.loop_copies(loops, {}))

    def member_keys(self, target: Node) -> list[Node]:
        """Each foreach name and each K, known only in a copy, by which a target names a shape."""
        out = []
        while _label(target) == "." and len(target.items) == 3:
            if not isinstance(target.items[2], (StrLit, IntLit)):
                out.append(target.items[2])
            target = target.items[1]
        return [*out, target]

    def writer(self, node: Form, kind: str) -> None:
        for copy in self.copies(node):
            self.copy = copy
            self.writer_copy(node, kind)
        self.copy = {}

    def jumper_target(self, x: Node, node: Form, stand_in: bool) -> None:
        """A target of a jumper. A select with an option none writes none to it."""
        containers = self.target(x, node, stand_in)
        if _label(node) in SELECTS and any(
            _label(o) == "opt" and len(o.items) > 1 and self.none_end(o.items[1], {})
            for o in _walk(node)
        ):
            self.none_written |= set(containers)

    def writer_copy(self, node: Form, kind: str) -> None:
        stand_in = kind in STAND_INS
        for use in self.uses(node):
            self.animation_use(use, {}, stand_in)
        guards = []
        targets = []
        for x in node.items[1:]:
            label = _label(x)
            if isinstance(x, (Def, NoneLit)):
                continue
            if holds_guards(x):
                guards += self.body_copies([x], values=self.copy)
            elif kind in SELECTS and holds_options(x):
                copies = self.body_copies([x], values=self.copy)
                guards += [y for y in copies if _label(y) != "opt"]
            elif (
                kind in WRITERS
                and (isinstance(x, BoolLit) or label in ("and", "or", "not", "if", "when", "cond"))
                and not self.is_source(x)
                and not self.is_movement(x)
            ):
                # Rule writer-guards: a guard is one comparison (OP A B).
                self.fail(
                    "a guard is a comparison (OP A B), OP one of <, <=, > and >=",
                    x,
                    rules=("writer-guards",),
                )
            elif self.is_use(x):
                self.use_targets(x, {}, stand_in)
                self.timeline(x, {}, stand_in)
            elif kind not in JUMPERS and self.function_of(x, {}) and self.is_movement(x):
                self.timeline(x, {}, stand_in)
            elif kind in JUMPERS and not targets and x is node.items[2]:
                # A call, or another expression that is not the name of a container.
                targets.append(x)
                self.jumper_target(x, node, stand_in)
            elif isinstance(x, Form) and isinstance(x.items[0], Ref) and kind in WRITERS:
                # A guard must be one of the four comparisons (Rule writer-guards).
                if (
                    self.decls.get(x.items[0].decl) is not None
                    and self.decls[x.items[0].decl].kind == "builtin"
                ):
                    if _call(x) not in GUARD_OPS:
                        self.fail(
                            "a guard is a comparison (OP A B), OP one of <, <=, > and >=",
                            x,
                            rules=("writer-guards",),
                        )
            elif label in ("move", "with-lag", "if") or label == "let" and self.is_movement(x):
                self.timeline(x, {}, stand_in)
            elif kind in JUMPERS and (
                isinstance(x, (Ref, *LITERALS)) or label == "." or self.keys_read(x)
            ):
                targets.append(x)
                self.jumper_target(x, node, stand_in)
        if guards:
            written: list = []
            self.written_by(node, {}, each=written)
            written += [(x, self.stands_for(x)) for x in targets]
            for g in guards:
                self.guard(g, written)
        if kind == "on-view":
            for m in _walk(node):
                if _label(m) == "move" and len(m.items) > 1 and not isinstance(m.items[1], NoneLit):
                    self.reads_no_target(m)
                if self.is_use(m) or self.function_of(m, {}):
                    self.use_reads_no_target(m, {})
        if kind in ("on-show", "on-hide"):
            self.shows(node, kind)

    def is_source(self, node: Node) -> bool:
        """Whether an item of a listener is the shape or the term on which the reader acts."""
        if self.prover is None:
            return False
        t = without_none(self.prover.type_of_node(node))
        return t not in (NONE, UNKNOWN) and subtype(
            t, Union(frozenset({Obj("shape"), Obj("term")}))
        )

    def is_use(self, node: Node) -> bool:
        head = node.items[0] if isinstance(node, Form) and node.items else None
        return isinstance(head, Ref) and head.decl in self.animations

    def given(self, use: Form, args: dict) -> dict:
        """The argument of each parameter of a use of an animation."""
        template = self.animations[use.items[0].decl]
        params = template.items[2].items if len(template.items) > 2 else ()
        given = dict(args)
        for prm in params:
            if isinstance(prm, Form) and len(prm.items) > 2:
                given[prm.items[1].decl] = prm.items[2]
        for prm, arg in zip(params, use.items[1:], strict=False):
            key = prm.decl if isinstance(prm, Def) else prm.items[1].decl
            given[key] = args.get(arg.decl, arg) if isinstance(arg, Ref) else arg
        return given

    def function_of(self, node: Node, args: dict) -> Form | None:
        """The function that a call calls: one declared with func, or an fn, which an argument may
        give. None for any other node."""
        head = node.items[0] if isinstance(node, Form) and node.items else None
        head = args.get(head.decl, head) if isinstance(head, Ref) else head
        f = self.functions.get(head.decl) if isinstance(head, Ref) else head
        return f if _function_body(f) else None

    def given_to(self, f: Form, call: Form, args: dict) -> dict:
        """The argument of each parameter of a function in a call."""
        given = dict(args)
        for k, prm in enumerate(_body_params(f)):
            given.pop(_param(prm), None)
            if k + 1 < len(call.items):
                given[_param(prm)] = _replaced(call.items[k + 1], args)
            elif isinstance(prm, Form) and len(prm.items) > 2:
                given[_param(prm)] = prm.items[2]
        return given

    def recursive(self, f: Form) -> int | None:
        """The key of a function that calls itself, and None for any other function."""
        key = f.items[1].decl if isinstance(f.items[1], Def) and len(f.items) > 3 else None
        named = (n.decl for x in _function_body(f) for n in _walk(x) if isinstance(n, Ref))
        return key if key is not None and key in named else None

    def use_targets(self, use: Form, args: dict, stand_in: bool) -> None:
        """The targets of the movements of a use of an animation that are attributes of its
        arguments (Rules writable-targets and animation-parameters)."""
        given = self.given(use, args)
        # An argument that reads a parameter of the body that holds the use is checked for every
        # value of that parameter (Rule check-bodies-once).
        for choice in self.choices(Form(tuple(given.values()), use.pos)):
            full = {k: _replaced(v, choice) for k, v in given.items()}
            for m in _walk(Form(self.animations[use.items[0].decl].items[3:], use.pos)):
                if _label(m) == "move" and len(m.items) > 1 and _label(m.items[1]) == ".":
                    self.target(m.items[1], use, stand_in, full)
                elif self.is_use(m):
                    self.use_targets(m, full, stand_in)

    def use_reads_no_target(self, use: Form, args: dict, inside: tuple = ()) -> None:
        """Rule on-view-reads-no-target through a use of an animation or a call of a function: its
        body with each parameter replaced by its argument (Rule animation-movements). inside holds
        the functions already entered."""
        f = self.function_of(use, args)
        if any(f is x for x in inside):
            return
        if f is None:
            body, given = self.animations[use.items[0].decl].items[3:], self.given(use, args)
        else:
            body, given = _function_body(f), self.given_to(f, use, args)
            inside = (*inside, f)
        for m in _walk(Form(tuple(body), use.pos)):
            if _label(m) == "move" and len(m.items) > 1 and not isinstance(m.items[1], NoneLit):
                written = self.stands_for(_replaced(m.items[1], given))
                for x in m.items[2:]:
                    if _label(x) != "to" or len(x.items) != 2:
                        continue
                    if _same_container(written, self.limit_depends(_replaced(x.items[1], given))):
                        self.fail(
                            "the to of a movement in an on-view reads its target",
                            use,
                            rules=("on-view-reads-no-target",),
                        )
            if self.is_use(m) or self.function_of(m, given):
                self.use_reads_no_target(m, given, inside)

    def reads_no_target(self, move: Form) -> None:
        """Rule on-view-reads-no-target: the to of a move in an on-view does not read its target,
        or a container that depends on it."""
        outer = self.copy
        keys = self.prover.string_keys(move.items[1]) if self.prover is not None else []
        for copy in self.copies_inside(keys):
            self.copy = copy
            written = self.stands_for(move.items[1])
            for x in move.items[2:]:
                if _label(x) != "to" or len(x.items) != 2:
                    continue
                if _same_container(written, self.limit_depends(x.items[1])):
                    self.fail(
                        "the to of a movement in an on-view reads its target",
                        x,
                        rules=("on-view-reads-no-target",),
                    )
        self.copy = outer

    def shows(self, node: Form, kind: str) -> None:
        """Rule show-and-hide-movements: the movement writes to the drawn and the opacity of the
        source and of every shape that it holds, directly or through a shape that holds it."""
        source = node.items[1] if len(node.items) > 1 else None
        moves = [x for x in node.items[2:] if isinstance(x, Form) and _label(x) not in ("doc",)]
        if not moves:
            self.fail(f"an {kind} takes a movement", node, rules=("listener-signatures",))
        while _label(source) == "if" and len(source.items) == 4 and self.prover is not None:
            test = self.prover.known(source.items[1])
            if not isinstance(test, bool):
                break
            source = source.items[2 if test else 3]
        owners = self.owners(source, {})
        if len(owners) != 1:
            return
        held = self.held(*owners[0], self.motifs_around(source, {}))
        written = {c for c, _ in self.written_by(node, {})}
        for each in held:
            if self.is_collection(each[0]):
                # A write to it is a write to each shape that it holds (Rules spreads and
                # motif-shapes).
                continue
            if not all(_container(each, label) in written for label in ("drawn", "opacity")):
                self.fail(
                    f"the movement of an {kind} writes to the drawn and the opacity of its source"
                    " and of every shape that it holds",
                    node,
                    rules=("show-and-hide-movements",),
                )
        inside = {(c[1], *c[3:]) for c in (_container(each, "") for each in held)}
        for w in written:
            if w[0] != "a" or (w[1], *w[3:]) not in inside:
                # Rule show-and-hide-targets.
                self.fail(
                    f"the movement of an {kind} writes only to attributes of its source and of"
                    " the shapes that it holds",
                    node,
                    rules=("show-and-hide-targets",),
                )

    def is_collection(self, key) -> bool:
        """Whether a shape is a group, or is declared with a motif, so that it holds shapes."""
        template = self.templates.get(self.template_of.get(key))
        return self.kinds[key] in ("group", "row", "column") or _label(template) == "motif"

    def held(self, key, env: dict, around: tuple) -> list:
        """A shape and every shape that it holds, at any depth, each as its key, the values of the
        foreach names of its copy, and the shapes declared with a motif around it."""
        out = [(key, env, around)]
        if self.kinds[key] in ("group", "row", "column"):
            members = self.members(self.nodes[key], env)
        elif self.is_collection(key) and self.prover is not None:
            body: list = []
            template = self.templates[self.template_of[key]]
            self.prover.add_members(template.items[3:], {}, False, body)
            around = (*around, _named_as(key, env))
            members = [(self.key_of(m.form), m.env) for m in body]
        else:
            members = []
        for one, values in members:
            if one in self.kinds:
                out += self.held(one, values, around)
        return out

    def written_by(
        self,
        node: Node,
        args: dict,
        inside: frozenset = frozenset(),
        called: frozenset = frozenset(),
        each: list | None = None,
    ) -> set:
        """What the movements in a node write to, through the animations that it uses, the
        functions that it calls and the movements that it names, as pairs of a container and a
        coordinate. args holds the arguments of the animation or the function whose body holds
        the node, and called holds the functions already entered, so that a function that calls
        itself is entered once. each, when given, gets each target with what it writes to."""
        out = set()
        loops = [n for n in _walk(node) if _label(n) == "foreach" and len(n.items) > 2]
        inside = inside | {f.items[1].decl for f in loops if isinstance(f.items[1], Def)}
        for n in self.walk(node):
            target, found = None, set()
            if _label(n) == "move" and len(n.items) > 1:
                target = _replaced(n.items[1], args)
                found = self.stands_for(target, inside)
            elif isinstance(n, Ref) and n.decl in self.movements:
                target = self.movements[n.decl].items[2]
                found = self.stands_for(target)
            elif self.is_use(n):
                given = {k: _replaced(v, args) for k, v in self.given(n, {}).items()}
                for x in self.animations[n.items[0].decl].items[3:]:
                    out |= self.written_by(x, given, inside, called, each)
            elif (f := self.function_of(n, args)) is not None and id(f) not in called:
                given = self.given_to(f, n, args)
                for x in _function_body(f):
                    out |= self.written_by(x, given, inside, called | {id(f)}, each)
            out |= found
            if target is not None and each is not None:
                each.append((target, found))
        return out

    def stands_for(
        self, node: Node, inside: frozenset = frozenset(), any_member: bool = False
    ) -> set:
        """The containers that a target, the first side of a guard, or a (. X K) in its limit
        stands for, as pairs of a container and a coordinate. Empty for any other expression.
        inside holds the foreach names inside the movement of the writer, each of which stands for
        every item of its list. With any_member, a member that is not known stands for all that it
        may be."""
        out, written = set(), set(self.written)
        for each in self.plain(node, {}):
            for find in (
                lambda x: self.target(x, x, True),
                lambda x: self.parts_of_shapes(x, inside, any_member),
            ):
                try:
                    found = find(each)
                except CompileError:
                    # A guard may name anything, and only what is found here is a container.
                    continue
                for c in found:
                    coordinate = self.coordinate(each, c)
                    item = _label(each) == "." and not isinstance(each.items[2], StrLit)
                    if coordinate is not None or not (item and c[0] == "v"):
                        out.add((c, coordinate))
        # Naming a container in a guard is not writing to it.
        self.written = written
        return out

    def same_item(self, a: Node, b: Node) -> bool:
        """Whether two nodes name one item of a list, or one part of an item."""
        if self.in_list_item(a) != self.in_list_item(b):
            return False
        if not self.in_list_item(a):
            held = self.stands_for(a)
            return bool(held) and held == self.stands_for(b)
        key = self.item_key(a)
        return (
            key is not None and key == self.item_key(b) and self.same_item(a.items[1], b.items[1])
        )

    def item_key(self, node: Form) -> int | str | None:
        """The index by which a node chooses an item of a list or a coordinate of a point, counted
        from the start when the length of the list is known."""
        whole, part = node.items[1], node.items[2]
        key = part.value if isinstance(part, StrLit) else self.prover.known(part)
        if self.held_kind(whole) == "point":
            return {"x": 0, "y": 1, 0: 0, 1: 1, -2: 0, -1: 1}.get(key)
        t = without_none(self.prover.type_of_node(whole))
        if isinstance(key, int) and key < 0 and isinstance(t, ListT) and t.length is not None:
            return key + t.length
        return key if isinstance(key, (int, str)) else None

    def in_list_item(self, node: Node) -> bool:
        """Whether a node names an item of a list, or a part of one, such as l[0] or ps[0].x."""
        while _label(node) == "." and len(node.items) == 3:
            if not isinstance(node.items[2], StrLit) and self.held_kind(node.items[1]) == "list":
                return True
            node = node.items[1]
        return False

    def parts_of_shapes(self, node: Node, inside: frozenset, any_member: bool) -> list:
        """The containers of an attribute of a member, or of a shape that a let or a foreach
        names, which target() leaves to the expand step."""
        node = self.part_of_pos(node, {})
        if _label(node) != "." or len(node.items) != 3 or not isinstance(node.items[2], StrLit):
            return []
        whole, label = node.items[1], node.items[2].value
        owners = self.owners(whole, {})
        out = []
        if isinstance(whole, Ref):
            if whole.decl in self.kinds or self.is_variable(whole):
                return []
            if not isinstance(self.copy.get(whole.decl), ObjectValue):
                # In a copy that is known, the name stands for the shape of that copy.
                out = [("a", whole.decl, each) for each in _parts(label)]
            known = len(owners) == 1 or whole.decl in inside
        else:
            known = len(owners) == 1 or any_member or inside
        for owner, env in owners if known else ():
            out += self.attribute_target(owner, env, label, node, True)
        around = self.motifs_around(whole, {})
        return [_around(c, around) for c in out]

    def timeline(self, node: Node, defaults: dict, stand_in: bool, args: dict | None = None):
        """The writes of a movement, each (start, end, writes, move) relative to the start of the
        movement, and its duration. An end or a duration is None when it never comes. The writes
        are pairs (container, coordinate), with the coordinate None for the whole container. The
        result is None when a duration, a lag or a rounds is not a known number. Rule
        movements-at-once is checked for each movement group inside the movement. args holds the
        arguments of the animation whose body holds the movement."""
        args = args or {}
        if self.is_use(node) or isinstance(node, Ref) and node.decl in self.animations:
            # (A …) is the body of A, with each parameter replaced by its argument (Rule
            # animation-movements).
            use = node if isinstance(node, Form) else Form((node,), node.pos)
            body = [x for x in self.animations[use.items[0].decl].items[3:] if _label(x) != "doc"]
            if len(body) != 1:
                return None
            return self.timeline(body[0], defaults, stand_in, self.given(use, args))
        if isinstance(node, Ref) and node.decl in self.movements:
            form = self.movements[node.decl]
            move = Form((Name(("move",), form.pos), *form.items[2:]), form.pos)
            jump = self.after_jump.get(id(node))
            if jump is not None and jump[0] is node:
                self.after_jump[id(move)] = (move, jump[1])
            return self.timeline(move, defaults, stand_in)
        f = self.function_of(node, args)
        if f is not None:
            return self.call_timeline(node, f, defaults, stand_in, args)
        if _label(node) == "move":
            writes = set()
            if len(node.items) > 1 and not isinstance(node.items[1], NoneLit):
                target = node.items[1]
                if isinstance(target, Ref) and target.decl in args:
                    # A seed that is the argument of a parameter (Rule seed-parameters).
                    target = args[target.decl]
                # A target that reads a parameter of the body that is checked writes to the
                # containers of every value of the parameter (Rule check-bodies-once).
                for given in self.choices(_replaced(target, args)):
                    full = {**{k: _replaced(v, given) for k, v in args.items()}, **given}
                    for each in self.plain(_replaced(target, given), full):
                        containers = self.target(each, node, stand_in, full)
                        writes |= {(c, self.coordinate(each, c)) for c in containers}
            given = _named(node.items[2:], "duration") or defaults.get("duration")
            d = Fraction(0) if given is None else self.time(given.items[1], args)
            to = _named(node.items[2:], "to")
            if to is not None and self.none_end(to.items[1], args):
                self.none_written |= self.end_containers(node, writes, args)
            if d is None:
                return None
            if d != 0 and len(node.items) > 1 and not isinstance(node.items[1], NoneLit):
                key = (id(node), tuple(sorted((k, id(v)) for k, v in args.items())))
                self.ends[key] = (node, writes, args, self.after_jump.get(id(node)))
            # With its arguments in place, so that in_each_copy finds the names of a foreach that
            # its target reads through a parameter.
            return ([(Fraction(0), d, writes, _replaced(node, args))] if writes else []), d
        if _label(node) == "let" and len(node.items) == 3:
            # What a name of the let stands for is found through its expression.
            return self.timeline(node.items[2], defaults, stand_in, args)
        if _label(node) == "if" and len(node.items) == 4:
            taken = self.branch_taken(node, args)
            if taken is not None:
                return self.timeline(taken, defaults, stand_in, args)
            # Either branch may run, so the writes of both are compared with those of the other
            # members of a group. The prove step checks that both branches last the same time.
            first = self.timeline(node.items[2], defaults, stand_in, args)
            second = self.timeline(node.items[3], defaults, stand_in, args)
            if first is NEVER or second is NEVER:
                return second if first is NEVER else first
            if first is None or second is None or first[1] != second[1]:
                return None
            return first[0] + second[0], first[1]
        if _label(node) != "with-lag":
            return None
        inner, rounds, members, known = {}, Fraction(1), [], True
        for x in node.items[1:]:
            label = _label(x)
            if label == "defaults":
                inner.update({_label(d): d for d in x.items[1:] if _label(d) and len(d.items) == 2})
            elif label == "rounds" and len(x.items) == 2:
                if isinstance(x.items[1], NoneLit):
                    rounds = None
                else:
                    rounds = self.time(x.items[1], args)
                    known = rounds is not None
            elif label not in ("lag", "doc"):
                members.append(x)
        # Each member that starts is (start, writes, lag, duration), its writes as timeline gives
        # them (Rule lag-starts).
        placed: list = []
        starts, start = True, Fraction(0)
        members, counted = self.copied_members(members, frozenset(), {})
        found: dict = {}
        previous = None
        for m, names, env in members:
            if self.is_use(m):
                self.use_targets(m, args, stand_in)
            jump = self.jump_to(previous, m, inner)
            if jump is not None:
                self.after_jump[id(m)] = jump
            previous = m
            # The defaults of a group apply to its members only (Rule movement-defaults).
            here = (id(m), repr(sorted(env.items(), key=repr)))
            if here not in found:
                outside = self.copy
                self.copy = {**outside, **env}
                try:
                    result = self.timeline(
                        m, inner if _label(m) != "with-lag" else {}, stand_in, args
                    )
                    own = self.own_lag(m, args)
                    own = inner["lag"].items[1] if own is None and "lag" in inner else own
                    lag = Fraction(1, 2) if own is None else self.time(own, args)
                    if result is not NEVER:
                        result = self.in_each_copy(result, names)
                    found[here] = (result, lag)
                finally:
                    self.copy = outside
            result, lag = found[here]
            if names is None:
                continue
            if result is NEVER:
                return NEVER
            if result is None or lag is None:
                known = False
            if not known or not starts:
                continue
            if placed:
                before = placed[-1][3]
                if before is None and self.lowest(lag) > 0:
                    # A member after a member that never ends, with a lag, never starts, and
                    # neither does any member after it (Rule lag-starts).
                    starts = False
                    continue
                if before is not None:
                    start = start + self.product(lag, before)
            placed.append((start, result[0], lag, result[1]))
        if not known:
            return None
        self.at_once(placed)
        if not counted:
            return None
        if any(d is None for _, _, _, d in placed) or rounds is None:
            # A movement whose duration is none writes from its start on (Rule movements-at-once).
            writes = set().union(*(w for _, entries, _, _ in placed for _, _, w, _ in entries))
            return ([(Fraction(0), None, writes, node)] if writes else []), None
        # Rule group-rounds: each round starts when the round before it ends, at the latest end
        # of its members.
        length = self.latest([s + d for s, _, _, d in placed])
        if isinstance(rounds, _Sum):
            # The number of rounds reads a parameter, so the group is taken to write to all
            # its containers from its start to its end.
            writes = set().union(*(w for _, entries, _, _ in placed for _, _, w, _ in entries))
            total = self.product(rounds, length)
            return ([(Fraction(0), total, writes, node)] if writes else []), total
        entries = [
            (k * length + s + a, k * length + s + b, w, move)
            for k in range(int(rounds))
            for s, each, _, _ in placed
            for a, b, w, move in each
        ]
        return entries, rounds * length

    def call_timeline(self, call: Form, f: Form, defaults: dict, stand_in: bool, args: dict):
        """What timeline gives for a call of a function: the body of the function, with each
        parameter replaced by its argument. A function that calls itself is followed through its
        calls, as deep as the prover proved that they go."""
        body = [x for x in _function_body(f) if _label(x) != "doc"]
        if len(body) != 1 or self.prover is None:
            return None
        given = self.given_to(f, call, args)
        key = self.recursive(f)
        if key is None:
            return self.timeline(body[0], defaults, stand_in, given)
        if key == self.checked:
            # Its body is checked once, so what its own call writes to is not known here.
            v = self.known_movement(call, args)
            return None if v is None or v[1] is None else ([], Fraction(v[1]))
        rest = self.steps.get(key)
        if rest is None:
            rest = self.prover.depth_at.get(call.pos, CALL_DEPTH_LIMIT)
        if rest == 0:
            return NEVER
        self.followed = self.followed + 1 if self.steps else 1
        if self.followed > MOST_CALLS:
            return None
        self.shorten(f, given)
        before, self.steps = self.steps, {**self.steps, key: rest - 1}
        try:
            return self.timeline(body[0], defaults, stand_in, given)
        finally:
            self.steps = before

    def shorten(self, f: Form, given: dict) -> None:
        """Writes the value of each argument that is a known number in its place, and leaves out a
        number that is not known. Otherwise (- n 1) would grow at each step of a function that calls
        itself."""
        from mathterpiece.middle.prove import _number

        for key in map(_param, _body_params(f)):
            x = given.get(key)
            t = self.prover.types.get(key, UNKNOWN)
            while isinstance(t := base(without_none(t)), ListT):
                t = t.item
            if not isinstance(x, Form) or _number(t) is None and t not in VALUE_PARTS:
                continue
            del given[key]
            v = self.prover.known(x)
            for kind, literal in ((int, IntLit), (Fraction, RatioLit), (float, RealLit)):
                if type(v) is kind:
                    given[key] = literal(v, x.pos)

    def known_movement(self, node: Node, args: dict) -> tuple | None:
        """The value of a movement, which holds its duration and its lag, or None when it is not
        known."""
        v = self.prover.known(_replaced(node, args)) if self.prover is not None else None
        return v if isinstance(v, tuple) and v[:1] == ("movement",) else None

    def own_lag(self, node: Node, args: dict) -> Node | None:
        """The lag of a member of a movement group, also of one written as the name of a movement,
        as a use of an animation, whose body it is, or as an if, or None when it has none."""
        if self.is_use(node):
            body = [x for x in self.animations[node.items[0].decl].items[3:] if _label(x) != "doc"]
            given = self.given(node, args)
            lag = self.own_lag(body[0], given) if len(body) == 1 else None
            return _replaced(lag, given) if lag is not None else None
        f = self.function_of(node, args)
        if f is not None and self.recursive(f) is not None:
            v = self.known_movement(node, args)
            return None if v is None or v[2] is None else RatioLit(Fraction(v[2]), node.pos)
        if f is not None:
            body = [x for x in _function_body(f) if _label(x) != "doc"]
            given = self.given_to(f, node, args)
            lag = self.own_lag(body[0], given) if len(body) == 1 else None
            return _replaced(lag, given) if lag is not None else None
        if isinstance(node, Ref) and node.decl in self.movements:
            node = self.movements[node.decl]
        if _label(node) == "if" and len(node.items) == 4:
            taken = self.branch_taken(node, args)
            if taken is not None:
                return self.own_lag(taken, args)
            first, second = (self.own_lag(x, args) for x in node.items[2:])
            return first if first == second else None
        named = _named(node.items[1:], "lag") if isinstance(node, Form) else None
        return named.items[1] if named is not None else None

    def jump_to(self, previous: Node, m: Node, inner: dict) -> tuple | None:
        """The member m and the to of the member before it, when that member is a jump to the
        target of m, as a (from F) is rewritten (Rule sugar-rewrites)."""
        if _label(previous) != "move" or _label(m) != "move":
            return None
        if len(previous.items) < 2 or len(m.items) < 2 or previous.items[1] != m.items[1]:
            return None
        given = _named(previous.items[2:], "duration") or inner.get("duration")
        to = _named(previous.items[2:], "to")
        if to is None or given is not None and self.time(given.items[1], {}) != 0:
            return None
        return m, to.items[1]

    def none_end(self, node: Node, args: dict) -> bool:
        """Whether the value of an end of a movement may be none, or a list with an item that is
        none. A parameter of an animation stands for its argument at the use."""
        if isinstance(node, Ref) and node.decl in args:
            return self.none_end(args[node.decl], {})
        if self.prover is None:
            return False
        return _holds_none(self.prover.type_of_node(node))

    def end_containers(self, move: Form, writes: set, args: dict) -> set:
        """The containers that a movement writes to, with each attribute of a term that it writes
        to as ("term", position of the formula, name of the term, attribute)."""
        out = {c for c, _ in writes}
        target = move.items[1] if len(move.items) > 1 else None
        if _label(target) == "." and len(target.items) == 3 and isinstance(target.items[2], StrLit):
            for form, name in self.terms_of(target.items[1], args):
                out.add(("term", form.pos, name, target.items[2].value))
        return out

    def starts_none(self, c: tuple) -> bool:
        """Whether a container may hold none, or a list with an item that is none, before any
        writer writes to it."""
        from mathterpiece.middle.lower import _merged

        if c[0] == "term":
            form = next((f for f in self.formulas.values() if f.pos == c[1]), None)
            given = self.term_value(form, c[2], c[3]) if form is not None else None
            return given is None or self.none_end(given, {})
        found = self.expressions.get(c[:2] if c[0] == "v" else c[:3])
        if found is not None:
            return self.none_end(found[0], {})
        if c[0] == "v":
            return _holds_none(self.prover.types.get(c[1], UNKNOWN))
        if c[0] != "a":
            return True
        given = self.outer_default(c)
        if given is not None:
            return self.none_end(given, {})
        key, label = c[1], c[2]
        kind = self.kinds.get(key)
        if kind in ("group", "row", "column") and label not in GROUP_ATTRIBUTES:
            # A write to it writes to each shape of the collection, which are containers of the
            # movement too (Rule spreads).
            return False
        template = self.templates.get(self.template_of.get(key))
        if kind == "instance" and template is None:
            return True
        if kind == "instance":
            for prm in template.items[2].items:
                if self.decls[_param(prm)].text == label:
                    return (
                        not isinstance(prm, Form)
                        or len(prm.items) < 3
                        or self.none_end(prm.items[2], {})
                    )
            if _label(template) == "variant":
                inner = [self.key_of(x) for x in template.items[3:] if isinstance(x, Form)]
                inner = [("a", k, label) for k in inner if self.kinds.get(k) == "instance"]
                return len(inner) != 1 or self.starts_none(inner[0])
            # A write to it writes to each shape of the body (Rule motif-shapes).
            body: list = []
            self.body_targets(key, {}, label, Form((), template.pos), True, body)
            given = self.body_defaults.get(key, {}).get(label)
            return not body or any(
                self.none_end(given, {})
                if given is not None and b not in self.expressions
                else self.starts_none(b) or b in self.none_written
                for b in body
            )
        given = self.inherited.get(key, {}).get(label)
        if given is not None:
            return self.none_end(given, {})
        spec = _merged(kind)["named"].get(label) if kind is not None else None
        return spec is None or spec.get("default") == "none"

    def check_bodies(self) -> None:
        """Rules writable-targets and movements-at-once for the movements in the body of each
        function and each animation with parameters, checked once, with each parameter ranging
        over every value of its type (Rule check-bodies-once)."""
        written = set(self.written)
        self.symbolic = True
        try:
            for node in self.bodies:
                if _label(node) == "animation":
                    body, name = node.items[3:], node.items[1]
                    stand_in = isinstance(name, Def) and name.decl in self.in_stand_ins
                else:
                    body = _function_body(node)
                    name = node.items[1]
                    stand_in = isinstance(name, Def) and name.decl in self.called_in_stand_ins
                self.checked = name.decl if isinstance(name, Def) else None
                for x in body:
                    for m in self.walk(x):
                        if _label(m) == "move" and len(m.items) > 1:
                            self.body_target(m, stand_in)
                        elif _label(m) == "with-lag":
                            self.timeline(m, {}, stand_in)
        finally:
            # Writing to a container for one value of a parameter does not make it written.
            self.written = written
            self.symbolic = False
            self.checked = None

    def body_target(self, move: Form, stand_in: bool) -> None:
        if isinstance(move.items[1], NoneLit):
            return
        for given in self.choices(move.items[1]):
            for target in self.plain(_replaced(move.items[1], given), {}):
                if not any(
                    isinstance(r, Ref)
                    and self.decls.get(r.decl) is not None
                    and self.decls[r.decl].kind == "binding"
                    for r in _walk(target)
                ):
                    # A target that reads the name of a foreach or a let is checked once it is
                    # expanded.
                    self.target(target, move, stand_in)

    def choices(self, node: Node) -> list[dict]:
        """Each way to give a value to the parameters of a body that a node reads, as a dict from
        the key of each parameter to its value. A parameter whose values cannot be listed keeps
        its name."""
        import itertools

        keys = list(
            dict.fromkeys(
                r.decl for r in _walk(node) if isinstance(r, Ref) and r.decl in self.body_params
            )
        )
        values = {}
        for key in keys:
            found = self.param_values(key, node.pos)
            if found is not None:
                values[key] = found
        return [
            dict(zip(values, combo, strict=True)) for combo in itertools.product(*values.values())
        ]

    def param_values(self, key: int, pos) -> list | None:
        """Each value of the type of a parameter, as a node, when the values can be listed: each
        shape of the file of that type, or each choice of a type such as (one-of …). None when
        the values cannot be listed."""
        from mathterpiece.middle.prove import _enumerated, _is_seed_type

        if self.prover is None:
            return None
        if _is_seed_type(self.body_params.get(key), self.prover.seed_types):
            # A movement may write to a seed that is the argument of a parameter (Rule
            # seed-parameters), so the values are the seeds.
            return [Ref(self.decls[k].text, k, pos) for k in self.seeds]
        t = without_none(self.prover.types.get(key, UNKNOWN))
        if t == UNKNOWN:
            return None
        if subtype(t, Obj("shape")):
            return [
                Ref(self.decls[k].text, k, pos)
                for k in self.kinds
                if isinstance(k, int)
                and self.prover.types.get(k, UNKNOWN) != UNKNOWN
                and subtype(self.prover.types[k], t)
            ]
        found = _enumerated(t)
        if found is None:
            return None
        out: list = []
        for v in found:
            if isinstance(v, bool):
                out.append(BoolLit(v, pos))
            elif isinstance(v, int):
                out.append(IntLit(v, pos))
            elif isinstance(v, str):
                out.append(StrLit(v, pos))
            else:
                return None
        return out

    def body_ends(self) -> None:
        """Rule none-ends for the movements in the body of a function or an animation. Each
        parameter ranges over every value of its type, and a duration that is not known may be
        above 0 (Rule check-bodies-once)."""
        for node in self.bodies:
            if _label(node) == "animation":
                # The containers to which a use writes none are found at that use, with its
                # arguments.
                for x in node.items[3:]:
                    self.body_moves(x, {}, {}, False)
            else:
                for x in _function_body(node):
                    self.body_moves(x, {}, {}, True)

    def body_moves(self, node: Node, defaults: dict, args: dict, runs: bool) -> None:
        """Notes each movement inside a node of a body, as timeline does for a writer. args holds
        the arguments of the animation whose body holds the node, and runs whether a writer may
        play the movements."""
        if self.is_use(node) or isinstance(node, Ref) and node.decl in self.animations:
            use = node if isinstance(node, Form) else Form((node,), node.pos)
            template = self.animations[use.items[0].decl]
            for x in template.items[3:]:
                self.body_moves(x, defaults, self.given(use, args), runs)
            return
        if _label(node) == "move":
            self.body_move(node, defaults, args, runs)
            return
        if not isinstance(node, Form):
            return
        if _label(node) == "with-lag":
            inner: dict = {}
            for x in node.items[1:]:
                if _label(x) == "defaults":
                    inner.update(
                        {_label(d): d for d in x.items[1:] if _label(d) and len(d.items) == 2}
                    )
            previous = None
            for m in _members(node.items[1:]):
                jump = self.jump_to(previous, m, inner)
                if jump is not None:
                    self.after_jump[id(m)] = jump
                previous = m
                self.body_moves(m, inner if _label(m) != "with-lag" else {}, args, runs)
            return
        passed = defaults if _label(node) in ("if", "let", "foreach") else {}
        for x in node.items[1:]:
            self.body_moves(x, passed, args, runs)

    def body_move(self, node: Form, defaults: dict, args: dict, runs: bool) -> None:
        from mathterpiece.middle.prove import NOT_KNOWN

        if len(node.items) < 2 or isinstance(node.items[1], NoneLit):
            return
        writes: set = set()
        for given in self.choices(_replaced(node.items[1], args)):
            target = _replaced(_replaced(node.items[1], args), given)
            if any(
                isinstance(r, Ref)
                and self.decls.get(r.decl) is not None
                and self.decls[r.decl].kind == "binding"
                for r in _walk(target)
            ):
                continue
            # Only the containers are needed here: check_bodies checks that they are free.
            written = set(self.written)
            try:
                for each in self.plain(target, {}):
                    writes |= {(c, None) for c in self.target(each, node, True)}
            except CompileError:
                pass
            finally:
                self.written = written
        to = _named(node.items[2:], "to")
        if runs and to is not None and self.none_end(to.items[1], args):
            self.none_written |= self.end_containers(node, writes, args)
        given = _named(node.items[2:], "duration") or defaults.get("duration")
        if given is None:
            return
        duration = _replaced(given.items[1], args)
        d = _known(duration)
        if d is None and self.prover is not None:
            d = self.prover.known(duration)
        if d is not NOT_KNOWN and d == 0:
            return
        key = (id(node), tuple(sorted((k, id(v)) for k, v in args.items())))
        self.ends.setdefault(key, (node, writes, args, self.after_jump.get(id(node))))

    def check_ends(self) -> None:
        """Rule none-ends: a movement whose duration is above 0 neither starts nor ends at none,
        nor at a list with an item that is none."""
        for node, writes, args, jump in self.ends.values():
            to = _named(node.items[2:], "to")
            if to is not None and self.none_end(to.items[1], args):
                self.fail(
                    "a movement with a duration may not end at none: move to a value such as"
                    " #'transparent', and then jump to none",
                    to,
                    rules=("none-ends",),
                )
            if jump is not None and jump[0] is node:
                if self.none_end(jump[1], args):
                    self.fail(
                        "a movement with a duration may not start at none: give the movement a"
                        " from, such as (from #'transparent')",
                        jump[1],
                        rules=("none-ends",),
                    )
                continue
            try:
                held = self.prover.container_type(node.items[1])
            except CompileError:
                held = UNKNOWN
            if not _holds_none(held):
                continue
            containers = self.end_containers(node, writes, args)
            if not containers or any(
                c in self.none_written or self.starts_none(c) for c in containers
            ):
                self.fail(
                    "a movement with a duration may not start at none: give the movement a"
                    " from, such as (from #'transparent')",
                    node.items[1],
                    rules=("none-ends",),
                )

    def copied_members(
        self, members: list, names: frozenset | None, env: dict
    ) -> tuple[list, bool]:
        """The members of a movement group with each let and foreach replaced by the copies of its
        items, each with the names of the foreach forms around it and their values in its copy,
        and whether the number of copies is known. names is None for a member that has no copy."""
        from mathterpiece.middle.prove import NOT_KNOWN

        out: list = []
        counted = True
        for m in members:
            label = _label(m)
            if label == "let":
                inner, known = self.copied_members(list(m.items[2:]), names, env)
                out, counted = out + inner, counted and known
            elif label == "foreach" and self.prover is not None:
                inside = None if names is None else names | {m.items[1].decl}
                values = self.prover.copy_values(m, {**self.copy, **env})
                counted = counted and len(values) <= MOST_COPIES
                counted = counted and self.prover.known(m.items[2]) is not NOT_KNOWN
                if not values:
                    inner, _ = self.copied_members(list(m.items[3:]), None, env)
                    out += inner
                for v in values[:MOST_COPIES]:
                    copy = env if v is NOT_KNOWN else {**env, m.items[1].decl: v}
                    inner, known = self.copied_members(list(m.items[3:]), inside, copy)
                    out, counted = out + inner, counted and known
            else:
                out.append((m, names, env))
        return out, counted

    def in_each_copy(self, result, names: frozenset | None):
        """What timeline gives for a member of a foreach with these names, without the writes to a
        target that reads one of them and that names no single container in this copy."""
        if result is None or not names:
            return result
        entries = []
        for start, end, writes, node in result[0]:
            targets = [m.items[1] for m in _walk(node) if _label(m) == "move" and len(m.items) > 1]
            read = set().union(*(set().union(*self.prover.names_read(t)) for t in targets))
            exact = all(self.exact_in_copy(t) for t in targets)
            entries.append((start, end, set() if read & names and not exact else writes, node))
        return entries, result[1]

    def exact_in_copy(self, target: Node) -> bool:
        """Whether each string and each index by which a target names a container is known with
        the values of the foreach names of this copy."""
        from mathterpiece.middle.prove import NOT_KNOWN

        for n in _walk(target):
            if isinstance(n, Ref) and self.prover.foreach_of.get(n.decl) is not None:
                if n.decl not in self.copy:
                    return False
            part = None
            if _label(n) == "name" and len(n.items) == 2:
                part = n.items[1]
            elif _label(n) == "." and len(n.items) == 3:
                part = n.items[2]
            if part is not None and not isinstance(part, (StrLit, IntLit)):
                value = self.prover.text_in(part, self.copy)
                if value is NOT_KNOWN or not isinstance(value, (str, int)):
                    return False
        return True

    def coordinate(self, target: Node, container: tuple) -> str | None:
        """The x or the y of a line, a triangle, a polyline, a polygon or a bezier stands for the
        x or the y of its points (Rule target-containers). The x and the y of a point are also its
        0 and its 1 (Values and objects). Only a point that a variable or an attribute holds has
        an x and a y that are two containers: a write to the x or the y of an item of a list,
        such as the points of a polyline or the controls of a bezier, is a write to the whole
        list."""
        if _label(target) != "." or len(target.items) != 3:
            return None
        part = target.items[2]
        if not isinstance(part, (StrLit, IntLit)):
            return None
        axis = {"x": "x", "y": "y", 0: "x", 1: "y"}.get(part.value)
        if container[0] == "v":
            return axis if self.holds_point(container[1]) else None
        field = self.field_of(target.items[1])
        if field is not None:
            return axis if self.holds_point(field) else None
        if _label(target.items[1]) == "." and self.holds_items(target.items[1]):
            held = target.items[1]
            direct = isinstance(held.items[2], StrLit)
            return axis if direct and self.held_kind(held) == "point" else None
        kind = self.kinds.get(container[1])
        if kind in POINT_SHAPES and container[2] == LIST_OF_POINTS.get(kind):
            return None
        of_points = kind in POINT_SHAPES and container[2] not in ("x", "y")
        return axis if of_points else None

    def field_of(self, node: Node) -> int | None:
        """The key of the field of a record that a node names, or None."""
        field = self.prover.with_fields(node) if self.prover is not None else None
        return field.decl if isinstance(field, Ref) and field.decl in self.fields else None

    def holds_point(self, key: int) -> bool:
        t = self.prover.types.get(key) if self.prover is not None else None
        return t is not None and without_none(t) == POINT

    def value_part(self, node: Node, label: str) -> bool:
        """Whether a label chooses a part of the point, the complex number or the color that a node
        holds, which is no container of its own."""
        if label in ("x", "y") and (self.prover is None or self.holds_items(node)):
            return True
        if self.prover is None:
            return False
        t = base(without_none(self.prover.type_of_node(node)))
        return label in VALUE_PARTS.get(t, ())

    def holds_items(self, node: Node) -> bool:
        """Whether a node holds a point or a list, whose items a writer may write to."""
        return self.held_kind(node) is not None

    def held_kind(self, node: Node) -> str | None:
        """What a node holds: "point" for a point, "list" for a list, and otherwise None."""
        if self.prover is None:
            return None
        t = base(without_none(self.prover.type_of_node(node)))
        return "point" if t == POINT else "list" if isinstance(t, ListT) else None

    def is_variable(self, node: Node) -> bool:
        d = self.decls.get(node.decl) if isinstance(node, Ref) else None
        return d is not None and d.kind == "variable"

    def target(self, node: Node, at: Node, stand_in: bool, args: dict | None = None) -> list:
        """The containers that a target stands for, each checked to be free (Rule
        writable-targets). args holds the arguments of the animation that the movement is in."""
        args = args or {}
        copies = self.plain(node, args)
        if copies != [node]:
            return [c for x in copies for c in self.target(x, at, stand_in, args)]
        node = self.part_of_pos(node, args)
        if self.prover is not None:
            node = self.prover.through_const(node)
        for key in self.keys_read(node):
            if self.decls[key].kind == "variable":
                self.free(("v", key), "this variable", node, stand_in)
        copies = self.copy_containers(node) if _label(node) != "." else []
        if copies:
            self.written.update(("v", key) for _, key, _ in copies)
            return copies
        if isinstance(node, Ref):
            d = self.decls.get(node.decl)
            container = ("v", node.decl)
            if d is None or d.kind not in ("variable", "import"):
                if d is not None and d.kind in ("instance", *SHAPES):
                    return []
                self.fail(
                    f"{node.text!r} is not a container that a writer may write to",
                    node,
                    rules=("writable-targets",),
                )
            self.free(container, repr(node.text), node, stand_in)
            self.written.add(container)
            return [container]
        if _label(node) == "." and len(node.items) == 3:
            whole, part = node.items[1], node.items[2]
            self.no_font_target(node)
            if isinstance(whole, LITERALS) or _label(whole) in MADE_VALUES:
                self.fail(
                    "a value that no container holds cannot be written to",
                    whole,
                    rules=("writable-targets",),
                )
            if isinstance(part, StrLit):
                self.no_const_part(args.get(getattr(whole, "decl", None), whole), part)
            held = self.prover is not None and self.prover.variable_object(whole)
            if held or self.drawn_whole(whole):
                self.fail(
                    "an object whose attribute is written to must be known when compiling",
                    whole,
                    rules=("writable-targets",),
                )
            if not isinstance(part, StrLit):
                if not self.index_known(part):
                    self.fail(
                        "an item of a list or a member of a group that is written to is chosen"
                        " by an index known when compiling",
                        part,
                        rules=("writable-targets",),
                    )
                self.coordinate_index(whole, part)
                if isinstance(whole, Ref) or self.keys_read(whole):
                    return self.target(whole, at, stand_in)
                self.free_field(whole, stand_in)
                if self.field_of(whole) is not None:
                    # An item of a field is a part of the field, as for a variable.
                    return self.target(whole, at, stand_in, args)
                if _label(whole) == "." and self.holds_items(whole):
                    # An item of a list or of a point that an attribute holds is a part of that
                    # attribute.
                    return self.target(whole, at, stand_in, args)
                return []
            if (
                _label(whole) == "."
                and len(whole.items) == 3
                and isinstance(whole.items[1], Ref)
                and self.kinds.get(whole.items[1].decl) in ("group", "row", "column")
                and not isinstance(whole.items[2], StrLit)
                and not self.index_known(whole.items[2])
            ):
                self.fail(
                    "a member of a group that is written to is chosen by an index known when"
                    " compiling",
                    whole.items[2],
                    rules=("writable-targets",),
                )
            if isinstance(whole, Ref) and whole.decl in args and self.prover is not None:
                self.prover.no_drawn_name(args[whole.decl], "the target of a movement")
            self.free_field(node, stand_in)
            in_value = self.value_part(whole, part.value)
            if in_value and self.field_of(whole) is not None:
                # The x or the y of a field is a part of the field, as for a variable (Rule
                # target-containers).
                return self.target(whole, at, stand_in, args)
            terms = self.terms_of(whole, args)
            for form, name in terms:
                given = self.term_value(form, name, part.value)
                status = self.status_of(given, ()) if given is not None else "free"
                if status != "free":
                    self.fail(
                        f"the {part.value} of {name!r} is {status}, and only a free container may"
                        " be written to",
                        node,
                        rules=("writable-targets",),
                    )
            if terms:
                return [("term", form.pos, name, part.value) for form, name in terms]
            out = []
            owners = self.owners(whole, args)
            for owner, env in owners:
                out += self.attribute_target(owner, env, part.value, node, stand_in)
            if isinstance(whole, Ref) and whole.decl in self.kinds or self.named_copies(whole):
                return out
            if len(owners) == 1:
                # A member of a group, a shape of the body of a motif or a name of a let.
                around = self.motifs_around(whole, args)
                out = [_around(c, around) for c in out]
                self.free_of_defaults(out, node, stand_in)
                return out
            if (self.is_variable(whole) or self.keys_read(whole)) and in_value:
                # The x or the y of a point variable is a part of that variable, written with the
                # coordinate that coordinate() gives (Rule target-containers).
                return self.target(whole, at, stand_in)
            if isinstance(whole, Ref) and part.value not in ("pos",):
                # An attribute of a shape that a binding names, as d.value in a foreach over
                # shapes: its container is known only after the expand step.
                return [("a", whole.decl, part.value)]
            if in_value and _label(whole) == ".":
                # The x or the y of a point that an attribute holds is a part of that attribute,
                # written with the coordinate that coordinate() gives (Rule target-containers).
                return self.target(whole, at, stand_in, args)
            return []
        if isinstance(node, NoneLit):
            # A movement to none is a wait.
            return []
        if isinstance(node, LITERALS) or isinstance(node, Form) and _label(node) != "name":
            self.fail(
                "the target of a writer is a name or a qualified name",
                node,
                rules=("writable-targets",),
            )
        return []

    def coordinate_index(self, whole: Node, index: Node) -> None:
        """A point has the indexes -2 to 1, so a target with another one names no container."""
        if self.prover is None:
            return
        i = self.prover.known(index)
        t = base(without_none(self.prover.type_of_node(whole)))
        if t == POINT and isinstance(i, int) and not -2 <= i <= 1:
            self.fail(
                f"a point has no coordinate at the index {i}", index, rules=("writable-targets",)
            )

    def terms_of(self, node: Node, args: dict) -> list:
        """The terms that an expression may name, each as its formula and its name."""
        if isinstance(node, Ref):
            if node.decl in args:
                return self.terms_of(args[node.decl], {})
            if self.prover is not None and node.decl in self.prover.let_values:
                return self.terms_of(self.prover.let_values[node.decl], args)
            return []
        if _label(node) != "." or len(node.items) != 3 or not isinstance(node.items[2], StrLit):
            return []
        whole = node.items[1]
        keys = [whole.decl] if isinstance(whole, Ref) else self.keys_read(whole)
        return [(self.formulas[k], node.items[2].value) for k in keys if k in self.formulas]

    def term_value(self, form: Form, name: str, label: str) -> Node | None:
        """The expression of an attribute of a term: that of its (term N ...) form, or of the
        (defaults ...) of the formula (Rule formula-defaults)."""
        given = None
        for x in _walk(form):
            if _label(x) == "defaults":
                given = next((d.items[1] for d in x.items[1:] if _label(d) == label), given)
        for x in _walk(form):
            if _label(x) != "term" or len(x.items) < 2:
                continue
            at = x.items[1]
            text = at.text if isinstance(at, (Ref, Def)) else None
            if text is None and isinstance(at, Name) and len(at.parts) == 1:
                text = at.parts[0]
            if text != name:
                continue
            for y in x.items[2:]:
                if _label(y) == label and len(y.items) == 2 and isinstance(y.items[0], Name):
                    return y.items[1]
            first = x.items[2] if len(x.items) > 2 else None
            named = isinstance(first, Form) and isinstance(first.items[0], Name)
            if label == "tex" and first is not None:
                if not named or _label(first) in ("free", "const", "if", "let", "or?", "."):
                    return first
        return given

    def motifs_around(self, node: Node, args: dict) -> tuple:
        """The shapes declared with a motif through which an expression names a shape, from the
        outermost in. The shapes of a body have one key for every shape that is declared with that
        motif."""
        if isinstance(node, Ref) and self.prover is not None:
            bound = args.get(node.decl, self.prover.let_values.get(node.decl))
            return self.motifs_around(bound, {}) if bound is not None else ()
        if _label(node) != "." or len(node.items) != 3:
            return ()
        whole = node.items[1]
        here = tuple(_named_as(*x) for x in self.owners(whole, args) if x[0] in self.template_of)
        return self.motifs_around(whole, args) + here

    def outer_default(self, container: tuple) -> Node | None:
        """The value that the defaults on or around a shape declared with a motif give to an
        attribute of a shape of its body, the nearest winning (Rule collection-defaults), or None
        when none does or when the body sets the attribute itself."""
        from mathterpiece.middle.lower import default_attributes

        if container[0] != "a" or not isinstance(container[-1], tuple):
            return None
        _, key, label = container[:3]
        if ("a", key, label) in self.expressions or label in self.inherited.get(key, {}):
            return None
        if self.kinds.get(key) not in SHAPES or label not in default_attributes(self.kinds[key]):
            return None
        for owner, _ in reversed(container[-1]):
            if label in self.body_defaults.get(owner, {}):
                return self.body_defaults[owner][label]
        return None

    def free_of_defaults(self, containers: list, node: Node, stand_in: bool) -> None:
        """Rule writable-targets for an attribute of a shape of the body of a motif that a
        (defaults …) sets on or around the shape declared with the motif."""
        for c in containers:
            given = self.outer_default(c)
            status = self.status_of(given, ()) if given is not None else "free"
            if status == "const" or status == "bound" and not stand_in:
                self.fail(
                    f"the defaults around the shape make its {c[2]} {status}, and only a free"
                    " container may be written to",
                    node,
                    rules=("writable-targets",),
                )

    def part_of_pos(self, node: Node, args: dict) -> Node:
        """c.pos.x and c.pos[0] of a shape c are c.x, and c.pos.y and c.pos[1] are c.y (Rule
        writer-guards). In the same way, c.shift.x is c.shift-x and c.shift.y is c.shift-y
        (docs/spec/data-model.md, Objects)."""
        if _label(node) != "." or len(node.items) != 3 or _label(node.items[1]) != ".":
            return node
        inner, part = node.items[1], node.items[2]
        if len(inner.items) != 3 or inner.items[2] not in (StrLit("pos"), StrLit("shift")):
            return node
        if not isinstance(part, (StrLit, IntLit)) or part.value not in ("x", "y", 0, 1):
            return node
        if not self.owners(inner.items[1], args):
            return node
        axis = "x" if part.value in ("x", 0) else "y"
        if inner.items[2] == StrLit("shift"):
            axis = f"shift-{axis}"
        return Form((node.items[0], inner.items[1], StrLit(axis, part.pos)), node.pos)

    def free_field(self, node: Form, stand_in: bool) -> None:
        """A field of a record is a variable, and so is free, bound or const. The target may also
        be a part of the field, such as its x."""
        field = self.prover.with_fields(node) if self.prover is not None else node
        while _label(field) == "." and len(field.items) == 3:
            field = field.items[1]
        if isinstance(field, Ref) and field.decl in self.fields:
            self.free(("v", field.decl), repr(field.text), node, stand_in)

    def free(
        self, container: tuple, what: str, node: Node, stand_in: bool, env: dict | None = None
    ) -> None:
        status = self.status_at(container, env)
        if status == "const" or status == "bound" and not stand_in:
            self.fail(
                f"{what} is {status}, and only a free container may be written to",
                node,
                rules=("writable-targets",),
            )

    def attribute_target(self, owner, env: dict, label: str, node: Form, stand_in: bool) -> list:
        """The containers that an attribute of a shape stands for as a target, each checked to be
        free. env holds the values of the foreach names of its copy."""
        kind = self.kinds[owner]
        if kind in ("group", "row", "column") and label == "fixed-size":
            # Rule fixed-size-groups: fixed-size is known when compiling, so no writer writes it.
            self.fail(
                "the fixed-size of a group is known when compiling, so no writer writes it",
                node,
                rules=("writable-targets",),
            )
        owners = [(owner, env)]
        if kind in ("group", "row", "column") and label not in GROUP_ATTRIBUTES:
            # A write to a spread writes to that attribute of each shape in the group, which must
            # be free (Rules spreads and writable-targets).
            owners += self.shapes_with(self.nodes[owner], env, label)
        out = []
        for one, values in owners:
            self.body_targets(one, values, label, node, stand_in)
            out += self.body_containers(one, values, label)
        for one, values in owners:
            of_points = self.kinds[one] in POINT_SHAPES and label in ("x", "y", "pos")
            for each in POINT_LABELS if of_points else _parts(label):
                container = ("a", one, each)
                name = isinstance(self.nodes[one].items[1], Def) and self.nodes[one].items[1].text
                what = f"the {each} of {name!r}" if name else f"the {each} of this shape"
                self.free(container, what, node, stand_in, values)
                out.append(_of_copy(container, values))
                self.written.add(("at", self.nodes[one].pos, each))
                self.written.add(container)
        return list(dict.fromkeys(out))

    def body_targets(
        self, owner, env: dict, label: str, node: Form, stand_in: bool, found: list | None = None
    ) -> None:
        """Rules motif-shapes and writable-targets: a write to an attribute that a collection may
        set writes to it on each shape of the body of a motif, so it must be free on each. Each
        such attribute is added to found."""
        from mathterpiece.middle.lower import ANY_DEFAULT, default_attributes

        template = self.templates.get(self.template_of.get(owner))
        if template is None or _label(template) != "motif" or label not in ANY_DEFAULT:
            return
        if any(self.decls[_param(prm)].text == label for prm in template.items[2].items):
            return
        if self.prover is None:
            return
        body: list = []
        self.prover.add_members(template.items[3:], {}, False, body)
        todo = [(self.key_of(m.form), m.env) for m in body]
        for key, values in todo:
            kind = self.kinds.get(key)
            if kind in ("group", "row", "column"):
                todo += self.members(self.nodes[key], values)
            elif kind == "instance":
                self.body_targets(key, values, label, node, stand_in, found)
            elif kind is not None and label in default_attributes(kind):
                what = f"the {label} of a shape of the motif"
                self.free(("a", key, label), what, node, stand_in, values)
                if found is not None:
                    found.append(("a", key, label))
                given = self.body_defaults.get(owner, {}).get(label)
                if given is not None and ("a", key, label) not in self.status:
                    if self.status_of(given, (), env) != "free":
                        self.fail(
                            f"the defaults of the shape set its {label}, and only a free container"
                            " may be written to",
                            node,
                            rules=("writable-targets",),
                        )

    def body_containers(self, owner, env: dict, label: str, around: tuple = ()) -> list:
        """The containers of the shapes of the body of a motif to which a write to an attribute of
        a shape declared with it writes, each with the shapes around it as motifs_around gives them
        (Rule motif-shapes)."""
        from mathterpiece.middle.lower import ANY_DEFAULT
        from mathterpiece.middle.prove import SHAPE_ATTRIBUTES

        template = self.templates.get(self.template_of.get(owner))
        if self.prover is None or label not in ANY_DEFAULT:
            return []
        if template is None or _label(template) != "motif":
            return []
        if any(self.decls[_param(prm)].text == label for prm in template.items[2].items):
            return []
        out = []
        for shape in self.held(owner, env, around):
            one = shape[0]
            if self.is_collection(one):
                continue
            kind = self.kinds[one]
            if kind == "instance":
                t = self.prover.member_type(self.nodes[one])
                has = self.prover.attribute_of(t, label) is not None
            else:
                has = label in SHAPE_ATTRIBUTES[kind]
            if has:
                out.append(_container(shape, label))
        return out

    def shapes_with(self, form: Form, env: dict, label: str) -> list:
        """The shapes in a group, at any depth, that are not collections and that have an
        attribute. The others hold no container to which a write to a spread writes."""
        out = []
        for key, values in self.members(form, env, label):
            if self.kinds[key] in ("group", "row", "column"):
                out += self.shapes_with(self.nodes[key], values, label)
            else:
                out.append((key, values))
        return out

    def members(self, form: Form, env: dict, label: str | None = None) -> list:
        """The key of each member of a collection, in order, with the values of the foreach names
        of its copy. With a label, only the members to which a write to that spread writes (Rule
        spreads)."""
        if self.prover is None:
            return [(k, {}) for k in self.children.get(self.key_of(form), ())]
        found = self.prover.members(form, env)[0]
        if label is not None:
            found = [m for m in found if self.prover.written_types([m], label)]
        members = [(self.key_of(m.form), m.env) for m in found]
        return [(k, e) for k, e in members if k in self.kinds]

    def owners(self, node: Node, args: dict) -> list:
        """The shapes that an expression may name, as far as the prove step tells, each with the
        values of the foreach names of its copy."""
        if isinstance(node, Ref):
            here = self.copy.get(node.decl)
            if isinstance(here, ObjectValue) and here.decl in self.kinds:
                return [(here.decl, {})]
            if node.decl in args:
                return self.owners(args[node.decl], {})
            if node.decl in self.kinds:
                return [(node.decl, {})]
            if self.prover is not None and node.decl in self.prover.let_values:
                return self.owners(self.prover.let_values[node.decl], args)
            if self.prover is not None and node.decl in self.prover.foreach_of:
                return self.item_owners(self.prover.foreach_of[node.decl].items[2], args)
            return []
        if self.prover is None:
            return []
        if self.keys_read(node):
            return self.named_copies(node)
        if _label(node) == "if" and len(node.items) == 4:
            return self.owners(node.items[2], args) + self.owners(node.items[3], args)
        if _label(node) == "or?":
            out = []
            for x in node.items[1:]:
                out += self.owners(x, args)
                if not has_none(self.prover.type_of_node(x)):
                    break
            return out
        if _label(node) != "." or len(node.items) != 3:
            return []
        whole, key = node.items[1], node.items[2]
        if isinstance(whole, Ref) and whole.decl in args:
            whole = args[whole.decl]
        while isinstance(whole, Ref) and whole.decl in self.prover.let_values:
            whole = self.prover.let_values[whole.decl]
        v = key.value if isinstance(key, StrLit) else self.prover.known(key)
        if not isinstance(v, (int, str)) and self.copy:
            v = self.prover.evaluate_in(key, self.prover.with_lets(key, self.copy))
        if _label(whole) == "list-of":
            items = whole.items[1:]
            if type(v) is int:
                items = items[v:][:1] if -len(items) <= v < len(items) else ()
            return [x for item in items for x in self.owners(item, args)]
        if _label(whole) == "." and whole.items[2] == StrLit("members"):
            # g.members[0] is g[0].
            whole = whole.items[1]
        out = []
        for form, env in self.prover.collections_of(whole):
            members, exact = self.prover.members(form, env)
            for k, m in enumerate(members):
                here = m.name == v if isinstance(v, str) else True
                if exact and type(v) is int:
                    here = v in (k, k - len(members))
                if here:
                    out.append((self.key_of(m.form), m.env))
        for owner, _ in self.owners(whole, args) if isinstance(v, str) else ():
            template = self.templates.get(self.template_of.get(owner))
            if template is not None and _label(template) == "motif":
                body: list = []
                self.prover.add_members(template.items[3:], {}, False, body)
                out += [(self.key_of(m.form), m.env) for m in body if m.name == v]
        return [(k, env) for k, env in out if k in self.kinds]

    def item_owners(self, node: Node, args: dict) -> list:
        """The shapes that are the items of a list."""
        if isinstance(node, Ref) and node.decl in self.prover.let_values:
            return self.item_owners(self.prover.let_values[node.decl], args)
        out = []
        if _label(node) == "list-of":
            for x in node.items[1:]:
                out += self.owners(x, args)
        elif _label(node) == "." and node.items[2] == StrLit("members"):
            for form, env in self.prover.collections_of(node.items[1]):
                out += self.members(form, env)
        return out

    def guard(self, g: Form, written: list) -> None:
        """Rule writer-guards: (OP A B), A the target of the writer or a container that the target
        stands for, and B a limit that does not depend on A. written holds each target of the
        writer, with what it writes to as pairs of a container and a coordinate."""
        a, b = g.items[1], g.items[2]
        if self.prover is not None:
            if _label(a) == "name" and id(a) not in self.prover.copies_read:
                # The copy of a foreach of guards made here is a new node, and the prove step
                # notes what a (name S) names by the node itself.
                self.prover.expr(a)
            self.prover.no_drawn_name(a, "the container that a guard limits")
        # An item of a list, and the x or the y of an item, is not a container (Rule
        # target-containers), so a guard may limit it only when it is the target itself.
        if self.in_list_item(a):
            if not any(self.same_item(a, t) for t, _ in written):
                self.fail(
                    "a guard compares a container that the writer writes to with a limit",
                    g,
                    rules=("writer-guards",),
                )
            if _same_container({(c, None) for c in self.target(a, a, True)}, self.limit_depends(b)):
                self.fail(
                    "the limit of a guard may not depend on the container that it limits",
                    b,
                    rules=("writer-guards",),
                )
            return
        limited = self.stands_for(a)
        if self.of_points(a):
            # The x and the y of a shape with points are not containers (Rule target-containers),
            # so a guard on one limits only the target itself.
            same = {c for c, _ in limited}
            ok = any(
                {c for c, _ in s} == same and self.labels(t) == self.labels(a) for t, s in written
            )
        else:
            ok = _same_container(limited, set().union(*(s for _, s in written)))
        if not ok:
            targets = ", ".join(dict.fromkeys(_spelled(t) for t, _ in written)) or "none"
            self.fail(
                f"the guard limits {_spelled(a)}, which is neither the target of the writer"
                f" ({targets}) nor a container that the target stands for",
                g,
                rules=("writer-guards",),
            )
        if _same_container(limited, self.limit_depends(b)):
            self.fail(
                "the limit of a guard may not depend on the container that it limits",
                b,
                rules=("writer-guards",),
            )

    def of_points(self, node: Node) -> bool:
        """Whether a node names the x or the y of a line, a triangle, a polyline, a polygon or a
        bezier, which stands for the x or the y of its points (Rule target-containers)."""
        for each in self.plain(node, {}):
            each = self.part_of_pos(each, {})
            if self.labels(each) not in ({"x"}, {"y"}):
                continue
            owners = self.owners(each.items[1], {})
            if owners and all(self.kinds.get(o) in POINT_SHAPES for o, _ in owners):
                return True
        return False

    def labels(self, node: Node) -> set:
        """The attributes that a target names, such as {'x'} for p.x and for p.pos.x."""
        out = set()
        for each in self.plain(node, {}):
            each = self.part_of_pos(each, {})
            if _label(each) == "." and len(each.items) == 3 and isinstance(each.items[2], StrLit):
                out.add(each.items[2].value)
        return out

    def limit_depends(self, node: Node) -> set:
        """What the limit of a guard, or the to of a movement of an on-view, reads, directly or
        through bound containers, as pairs of a container and a coordinate."""
        if self.prover is not None:
            node = self.prover.with_keys(node, self.copy)
        out, todo = set(), list(self.read_by(node))
        while todo:
            pair = todo.pop()
            if pair in out:
                continue
            out.add(pair)
            shared = pair[0][: 2 if pair[0][0] == "v" else 3]
            if self.status.get(shared) == "bound":
                todo.extend(self.read_by(self.expressions[shared][0]))
        return out

    def read_by(self, node: Node, bound: dict | None = None, calls: tuple = ()) -> set:
        """What an expression reads directly, or through the functions that it calls (Rule
        dependencies), as pairs of a container and a coordinate, so that a limit may read the y of
        a point whose x the guard limits. bound holds the values that each parameter of the
        functions in calls may have."""
        bound = bound or {}
        given = next((n for n in _walk(node) if isinstance(n, Ref) and n.decl in bound), None)
        if given is not None and (node is given or _label(node) == "."):
            return set().union(
                *(
                    self.read_by(_replaced(node, {given.decl: x}), bound, calls)
                    for x in bound[given.decl]
                )
            )
        if self.calls_function(node):
            return self.read_by_call(node, bound, calls)
        if _label(node) == "." and len(node.items) == 3:
            whole, key = node.items[1], node.items[2]
            variables = [("v", whole.decl)] if self.is_variable(whole) else []
            variables += [c for c in self.copy_containers(whole) if c[0] == "v"]
            if variables:
                found = {(c, self.coordinate(node, c)) for c in variables}
                return found | self.read_by(key, bound, calls)
            found = self.stands_for(node, any_member=True)
            found = found or {(c, None) for c in self.containers_read(node)}
            if self.calls_function(whole) or _label(whole) in ("if", "or?", "let"):
                found |= self.read_by(whole, bound, calls)
            return found | self.read_by(key, bound, calls)
        out = {(c, None) for c in self.copy_containers(node)}
        if isinstance(node, Ref):
            out |= {(c, None) for c in self.containers_read(node)}
            value = self.prover.let_values.get(node.decl) if self.prover is not None else None
            if value is not None:
                # The name of a let reads what its value reads.
                out |= self.read_by(value, bound, calls)
        for x in node.items if isinstance(node, Form) else ():
            out |= self.read_by(x, bound, calls)
        return out

    def calls_function(self, node: Node) -> bool:
        """Whether a node is a call of a built-in function or of one declared with func."""
        if _call(node) is None:
            return False
        d = self.decls.get(node.items[0].decl)
        return node.items[0].decl in self.functions or d is not None and d.kind == "builtin"

    def read_by_call(self, node: Form, bound: dict, calls: tuple) -> set:
        head, args = node.items[0], list(node.items[1:])
        out = set().union(*(self.read_by(x, bound, calls) for x in args if _label(x) != "fn"))
        if head.decl in self.functions:
            return out | self.read_by_function(head, [[x] for x in args], bound, calls)
        if head.text in BOX_POINTS and args:
            return out | self.read_by_box(args[0], bound)
        # A function that a built-in function calls may be given each item of each list.
        items = [y for x in args for y in self.items_of(x, bound)]
        for x in args:
            if _label(x) == "fn" or isinstance(x, Ref) and x.decl in self.functions:
                out |= self.read_by_function(x, None, {**bound, None: items}, calls)
        return out

    def read_by_function(self, f: Node, args: list | None, bound: dict, calls: tuple) -> set:
        """What the body of a function reads. args holds the values that each parameter may have,
        and is None when each may have every value of bound[None]."""
        if isinstance(f, Ref):
            if f.decl in calls:
                return set()
            calls = (*calls, f.decl)
            form = self.functions[f.decl]
            params, body = form.items[2], form.items[3:]
        else:
            params, body = f.items[1], f.items[2:]
        inner = dict(bound)
        for k, prm in enumerate(params.items if isinstance(params, Form) else (params,)):
            if args is None:
                values = bound[None]
            elif k < len(args):
                values = args[k]
            else:
                values = list(prm.items[2:3]) if isinstance(prm, Form) else []
            key = prm.decl if isinstance(prm, Def) else prm.items[1].decl
            if values and not any(isinstance(n, Ref) and n.decl == key for n in values):
                inner[key] = values
        return set().union(*(self.read_by(x, inner, calls) for x in body if _label(x) != "doc"))

    def items_of(self, node: Node, bound: dict) -> list:
        """The shapes that the items of a list may be, as far as the prove step tells."""
        if isinstance(node, Ref) and node.decl in bound:
            return [y for x in bound[node.decl] for y in self.items_of(x, {})]
        if isinstance(node, Ref) and self.prover is not None:
            if node.decl in self.prover.let_values:
                return self.items_of(self.prover.let_values[node.decl], bound)
            held = self.expressions.get(("v", node.decl))
            return self.items_of(held[0], bound) if held is not None else []
        if _label(node) == "list-of":
            return list(node.items[1:])
        if _label(node) == "." and node.items[2] == StrLit("members") and self.prover is not None:
            whole = _replaced(node.items[1], {k: v[0] for k, v in bound.items() if v})
            count = sum(len(self.members(f, e)) for f, e in self.prover.collections_of(whole))
            return [Form((node.items[0], whole, IntLit(k)), node.pos) for k in range(count)]
        if _label(node) == "fn" or not isinstance(node, Form) or _label(node) == ".":
            return []
        return [y for x in node.items[1:] for y in self.items_of(x, bound)]

    def read_by_box(self, node: Node, bound: dict) -> set:
        """What the box of a shape depends on: its geometry and its frame (Rule shape-box)."""
        from mathterpiece.middle.prove import SHAPE_ATTRIBUTES

        values = bound.get(node.decl, [node]) if isinstance(node, Ref) else [node]
        owners = [x for each in values for x in self.owners(each, {})]
        out = set()
        for owner, env in owners:
            kind = self.kinds[owner]
            if kind in ("group", "row", "column"):
                owners += self.members(self.nodes[owner], env)
            labels = set(SHAPE_ATTRIBUTES.get(kind, {"x": None, "y": None})) - BOX_LEAVES_OUT
            out |= {(_of_copy(("a", owner, label), env), None) for label in labels}
        return out

    def no_font_target(self, node: Node) -> None:
        """Every attribute of a font is bound to the page, so no writer or movement writes to it
        (Rule records)."""
        if _label(node) != "." or len(node.items) != 3 or not isinstance(node.items[1], Ref):
            return
        d = self.decls.get(node.items[1].decl)
        if d is not None and d.kind == "font":
            self.fail(
                f"every attribute of the font {node.items[1].text!r} is bound to the page, so no"
                " writer may write to it",
                node,
                rules=("records",),
            )

    def no_const_part(self, whole: Node, part: StrLit) -> None:
        """An attribute that no writer may write to, whatever its object is: one that is const, one
        that the runtime works out, and one that the .mtpc holds no container for (Rules objects,
        writable-targets and mtpc-attributes)."""
        label = part.value
        if self.prover is None:
            return
        t = without_none(self.prover.type_of_node(whole))
        why = None
        for each in t.members if isinstance(t, Union) else (t,):
            each = base(each)
            kind = each.kind if isinstance(each, Obj) else None
            if label in ("name", "doc"):
                why = f"the {label} of an object is const"
            elif kind in ("movement", "movement-group"):
                self.fail(
                    "the duration of a movement is const, so no writer writes to it",
                    part,
                    rules=("writable-targets", "movement-duration"),
                )
            elif label == "length" and (isinstance(each, ListT) or each == STRING):
                why = "the length of a list or of a string is the number of its items"
            elif kind in ("play", "stepper") and label in ("step", "playing"):
                why = f"the runtime works out the {label} of a {kind}"
            elif kind in WRITERS and label == "priority" or (kind, label) in KNOWN_PARTS:
                why = f"the {label} of a {kind} is known when compiling"
        if why is not None:
            self.fail(f"{why}, so no writer writes to it", part, rules=("writable-targets",))

    def time(self, node: Node, args: dict):
        """The number of seconds of a duration or a lag, or None when it is not known. While a
        body is checked once, one that reads a parameter is an unknown, whose range is the range
        of its type (Rule check-bodies-once)."""
        from mathterpiece.middle.prove import NOT_KNOWN, _rng

        node = _replaced(node, args)
        known = _known(node)
        if known is not None or self.prover is None:
            return known
        v = self.prover.known(node)
        if v is NOT_KNOWN and self.copy:
            # It reads the name of a foreach around the member, which has a value in this copy.
            v = self.prover.evaluate_in(node, self.prover.with_lets(node, self.copy))
        if v is not NOT_KNOWN:
            plain = isinstance(v, (int, Fraction, float)) and not isinstance(v, bool)
            return Fraction(v) if plain else None
        if not self.symbolic:
            return None
        try:
            r = _rng(self.prover.type_of_node(node))
        except CompileError:
            r = None
        # The prove step checks that a duration and a lag are at least 0.
        lo = max(Fraction(0), Fraction(r[0])) if r is not None else Fraction(0)
        hi = Fraction(r[1]) if r is not None and r[1] < num.REAL_LIMIT else math.inf
        self.ranges[node] = (lo, hi)
        return _Sum(Fraction(0), ((node, Fraction(1)),))

    def lowest(self, t):
        """The lowest value that a time may have."""
        if not isinstance(t, _Sum):
            return t
        ends = [self.ranges[u][0 if f > 0 else 1] * f for u, f in t.terms]
        return t.const + sum(ends, Fraction(0))

    def highest(self, t):
        """The highest value that a time may have, math.inf when it has no limit."""
        if not isinstance(t, _Sum):
            return t
        ends = [self.ranges[u][1 if f > 0 else 0] * f for u, f in t.terms]
        return t.const + sum(ends, Fraction(0))

    def product(self, a, b):
        """a times b, for two times. The product of two unknowns is a new unknown."""
        if not isinstance(a, _Sum) or not isinstance(b, _Sum):
            return a * b
        if not a.terms or not b.terms:
            return a.const * b if not a.terms else b.const * a
        unknown = ("product", a, b)
        highs = (self.highest(a), self.highest(b))
        # Both times are at least 0, so a highest value of 0 makes the product 0, even when the
        # other has no limit.
        high = 0 if 0 in highs else highs[0] * highs[1]
        self.ranges[unknown] = (self.lowest(a) * self.lowest(b), high)
        return _Sum(Fraction(0), ((unknown, Fraction(1)),))

    def latest(self, times: list):
        """The latest of some times: one that is never below any of the others, or a new unknown
        whose range covers all of them."""
        if not times:
            return Fraction(0)
        for t in times:
            if all(self.lowest(t - other) >= 0 for other in times):
                return t
        unknown = ("latest", tuple(times))
        self.ranges[unknown] = (
            max(self.lowest(t) for t in times),
            max(self.highest(t) for t in times),
        )
        return _Sum(Fraction(0), ((unknown, Fraction(1)),))

    def may_be_before(self, a, b) -> bool:
        """Whether a may be before b, for some values of the unknowns."""
        return self.lowest(a - b) < 0

    def may_be_equal(self, a, b) -> bool:
        """Whether a and b may be the same time, for some values of the unknowns."""
        return self.lowest(a - b) <= 0 <= self.highest(a - b)

    def at_once(self, placed: list) -> None:
        """Rule movements-at-once: two movements in two members of one group that write the same
        container may not write at times that overlap. Pairs inside one member are checked with
        that member. Two movements in two rounds of one group are not compared: they overlap only
        when one of them lasts 0 seconds and ends a round, and Rule start-order does not order
        two rounds. The movements of two calls of a function that calls itself are not compared
        either."""
        if self.steps:
            return
        for i in range(len(placed)):
            for j in range(i + 1, len(placed)):
                si, first, _, _ = placed[i]
                sj, second, _, _ = placed[j]
                # A member with a lag of 1 or more starts after the member before it, and so
                # does every movement inside it. It starts after an earlier member only when the
                # member before it does (Rule start-order).
                after = all(self.lowest(placed[m][2]) >= 1 for m in range(i + 1, j + 1))
                for a0, a1, aw, _ in first:
                    for b0, b1, bw, move in second:
                        x0, y0 = si + a0, sj + b0
                        x1 = None if a1 is None else si + a1
                        y1 = None if b1 is None else sj + b1
                        together = self.may_be_equal(x0, y0) and not after
                        if (
                            together
                            or (y1 is None or self.may_be_before(x0, y1))
                            and (x1 is None or self.may_be_before(y0, x1))
                        ) and _same_container(aw, bw):
                            self.fail(
                                "two movements of one group write the same container at the same"
                                " time",
                                move,
                                rules=("movements-at-once",),
                            )

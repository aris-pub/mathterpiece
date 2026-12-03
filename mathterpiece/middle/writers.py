"""The rules of the prove step on writers and on what reads what (docs/spec/well-formedness.md and
docs/spec/concurrency.md): writable-targets, writer-guards, movements-at-once, and
no-dependency-cycles for the attributes of a shape and for exists-when.

Containers are named by tuples: ("v", key) for a variable, and ("a", key, label) for an attribute of
the shape declared with that key."""

from __future__ import annotations

from fractions import Fraction

from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import CONSTANTS, RAND_NAMES, Decl, Def, Ref, Resolved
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

# The attributes of a group itself, which its members may read, and its own named arguments.
GROUP_ATTRIBUTES = frozenset(
    """shift-x shift-y rotate scale-x scale-y x y pos name length gap align fixed-size""".split()
)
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
LITERALS = (IntLit, RatioLit, RealLit, ComplexLit, StrLit, BoolLit, ColorLit, NoneLit)
SHAPES = frozenset(
    """circle rect ellipse line triangle polyline polygon bezier arc ring text group row
    column""".split()
)
# The shapes whose x, y and pos are worked out from their points (Rule writable-targets).
POINT_SHAPES = frozenset({"line", "triangle", "polyline", "polygon", "bezier"})
WRITERS = frozenset(
    """slider range-slider dial number-field text-field toggle select multi-select button play
    stepper on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter on-leave
    on-view on-ready on-live on-quiet on-show on-hide""".split()
)
STAND_INS = frozenset({"on-show", "on-hide"})
# The controls that write their target directly, by jumps (Rule the-types).
JUMPERS = frozenset(
    "slider range-slider dial number-field text-field toggle select multi-select".split()
)
GUARD_OPS = frozenset({"<", "<=", ">", ">="})
VALUE_LABELS = frozenset({"to", "duration", "ease", "path", "lag", "doc", "like"})


def check(resolved: Resolved, values: dict | None = None) -> set:
    """The writer checks. The result holds the containers that some writer writes to. values
    holds the values known in the prove step, as those of const variables."""
    w = _Writers(resolved.decls)
    w.values = values or {}
    for forms in (*resolved.imported, resolved.forms):
        for f in forms:
            w.collect(f)
    for forms in (*resolved.imported, resolved.forms):
        for f in forms:
            w.stand_in_uses(f)
    for forms in (*resolved.imported, resolved.forms):
        for f in forms:
            w.writers(f)
    return w.written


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
        return Form(tuple(_replaced(x, given) for x in node.items), node.pos)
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


def _same_container(first: set, second: set) -> bool:
    """Whether two sets of writes share a container. The x and the y of a point are two
    containers (Rule target-containers)."""
    return any(c == d and (k is None or m is None or k == m) for c, k in first for d, m in second)


def _is_func(head: Node) -> bool:
    """Whether a head is func[R]."""
    f = head.items[1] if isinstance(head, Form) and len(head.items) > 1 else None
    return isinstance(f, Name) and f.parts == ("func",)


# Stands for a built-in constant among the reads of an expression.
CONSTANT = ("constant",)


class _Writers:
    def __init__(self, decls: dict[int, Decl]):
        self.written: set = set()
        self.values: dict = {}
        self.animations: dict[int, Form] = {}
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
            if _label(n) == "." and len(n.items) == 3 and isinstance(n.items[1], Ref):
                key, part = n.items[1].decl, n.items[2]
                if isinstance(part, StrLit):
                    for label in ("x", "y") if part.value == "pos" else (part.value,):
                        out.add(("a", key, label))
            if (
                _label(n) == "."
                and len(n.items) == 3
                and isinstance(n.items[2], StrLit)
                and _label(n.items[1]) == "."
                and isinstance(n.items[1].items[1], Ref)
                and isinstance(n.items[1].items[2], IntLit)
            ):
                # g[k].r: the r of member k of g, when k is known.
                members = self.children.get(n.items[1].items[1].decl, [])
                k = n.items[1].items[2].value
                if -len(members) <= k < len(members):
                    label = n.items[2].value
                    for one in ("x", "y") if label == "pos" else (label,):
                        out.add(("a", members[k], one))
        return out

    def status_of(self, value: Node, conditions) -> str:
        if any(_label(c) == "const" for c in conditions) or _label(value) == "const":
            return "const"
        if _label(value) == "free" or isinstance(value, LITERALS):
            return "free"
        reads = self.all_reads(value, set())
        if not reads:
            # A value that reads no container is free, with that starting value.
            return "free"
        # A known value that reads only const containers is const (Rule variables). A random call
        # is never known when compiling.
        const = all(r == CONSTANT or self.status.get(r) == "const" for r in reads)
        return "const" if const and not self.calls_random(value) else "bound"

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
            if not isinstance(n, Ref):
                continue
            d = self.decls.get(n.decl)
            if d is not None and d.kind == "builtin" and n.text in CONSTANTS:
                out.add(CONSTANT)
            elif n.decl in self.functions and n.decl not in seen:
                seen.add(n.decl)
                for x in self.functions[n.decl].items[3:]:
                    out |= self.all_reads(x, seen)
        return out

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

    def collect(self, node: Node) -> None:
        if not isinstance(node, Form) or not node.items:
            return
        if _label(node) == "motif" and len(node.items) > 3:
            for x in node.items[3:]:
                if _label(x) == "as" and len(x.items) == 2 and isinstance(x.items[1], Def):
                    self.box_reads(node.items[3:], x.items[1].decl, "a motif")
        if _label(node) == "animation" and len(node.items) > 2 and isinstance(node.items[1], Def):
            self.animations[node.items[1].decl] = node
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
        if kind is not None and len(node.items) > 1 and isinstance(node.items[1], Def):
            key = node.items[1].decl
            self.kinds[key] = kind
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
                    and label not in ("let", "foreach", "exists-when", "defaults", "like")
                ):
                    container = ("a", key, label)
                    self.status[container] = self.status_of(x.items[1], ())
                    self.reads[container] = self.containers_read(x.items[1])
                else:
                    self.collect(x)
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
        if len(node.items) > 2 and isinstance(node.items[1], Def):
            d = self.decls.get(node.items[1].decl)
            if d is not None and d.kind == "variable":
                values = [
                    x
                    for x in node.items[2:]
                    if _label(x) not in ("const", ">=", ">", "<=", "<", "length", "one-of", "doc")
                    or len(x.items) == 3
                ]
                conditions = [x for x in node.items[2:] if x not in values]
                container = ("v", node.items[1].decl)
                if values:
                    self.status[container] = self.status_of(values[0], conditions)
                    self.reads[container] = self.containers_read(values[0])
                else:
                    self.status[container] = (
                        "const"
                        if conditions and any(_label(c) == "const" for c in conditions)
                        else "free"
                    )
        for x in node.items[1:]:
            self.collect(x)

    def group_reads(self, node: Form, key: int) -> None:
        """Rule self-reference, items 3 and 4: inside a group, nothing reads the whole group: an
        attribute of all the members, or a member chosen by an index known only while drawing."""
        members = set()
        for x in node.items[2:]:
            if isinstance(x, Form) and len(x.items) > 1 and isinstance(x.items[1], Def):
                members.add(x.items[1].text)
        for x in node.items[2:]:
            label = _label(x)
            if label in ("clip", "defaults") and isinstance(x, Form):
                for n in _walk(x):
                    if isinstance(n, Ref) and n.decl == key:
                        # Rule self-reference: the clip and the defaults never read the collection.
                        self.fail(
                            f"the {label} of a collection may not read the collection",
                            n,
                            rules=("self-reference",),
                        )
            if label in GROUP_OWN or not isinstance(x, Form):
                continue
            # g.members.length, the number of the members, is known when compiling, except in
            # the count or the list of a foreach, which makes the members.
            making = {
                id(m)
                for f in _walk(x)
                if _label(f) == "foreach" and len(f.items) > 2
                for m in _walk(f.items[2])
            }
            counted = {
                id(n.items[1])
                for n in _walk(x)
                if _label(n) == "."
                and len(n.items) == 3
                and isinstance(n.items[2], StrLit)
                and n.items[2].value == "length"
                and id(n) not in making
            }
            for n in _walk(x):
                if id(n) in counted:
                    continue
                if _label(n) != "." or len(n.items) != 3 or not isinstance(n.items[1], Ref):
                    continue
                if n.items[1].decl != key:
                    continue
                part = n.items[2]
                if isinstance(part, StrLit):
                    if part.value not in members and part.value not in GROUP_ATTRIBUTES:
                        self.fail(
                            "a member of a group may not read the whole group",
                            n,
                            rules=("self-reference",),
                        )
                elif _known(part) is None and not self.known_after_expand(part):
                    self.fail(
                        "a member of a group may not read a member chosen while drawing",
                        n,
                        rules=("self-reference",),
                    )

    def known_index(self, node: Node):
        """An index known when compiling: a literal, or a variable whose value the prove step
        knows, as a const one."""
        if isinstance(node, Ref) and node.decl in self.values:
            v = self.values[node.decl]
            return v if isinstance(v, int) and not isinstance(v, bool) else None
        return _known(node)

    def writes_of(self, node: Node, args: dict) -> set:
        """The containers that the moves of a movement write to, through the bodies of the
        animations that it uses, each parameter taken as its argument."""
        out = set()
        for m in _walk(node):
            if _label(m) == "move" and len(m.items) > 1:
                target = m.items[1]
                if _label(target) == "." and isinstance(target.items[1], Ref):
                    whole = args.get(target.items[1].decl, target.items[1])
                    target = Form((target.items[0], whole, target.items[2]), target.pos)
                elif isinstance(target, Ref):
                    target = args.get(target.decl, target)
                out |= set(self.target_ids(target))
            head = m.items[0] if isinstance(m, Form) and m.items else None
            if isinstance(head, Ref) and head.decl in self.animations:
                template = self.animations[head.decl]
                params = template.items[2].items if len(template.items) > 2 else ()
                given = dict(args)
                for prm, arg in zip(params, m.items[1:], strict=False):
                    key = prm.decl if isinstance(prm, Def) else prm.items[1].decl
                    given[key] = args.get(arg.decl, arg) if isinstance(arg, Ref) else arg
                for x in template.items[3:]:
                    out |= self.writes_of(x, given)
        return out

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
                    Form(()),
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
        if label in WRITERS:
            self.writer(node, label)
            return
        if label in ("canvas", "readout", "display"):
            body = {_label(x) for x in node.items[2:]}
            if "on-quiet" in body and "on-live" not in body:
                # Rule on-quiet-needs-on-live.
                self.fail(
                    "an on-quiet is in a view whose body holds an on-live",
                    node,
                    rules=("on-quiet-needs-on-live",),
                )
        if label == "movement" and len(node.items) > 2:
            self.target(node.items[2], node, False)
        if label == "move" and len(node.items) > 1:
            # A move in the body of an animation is checked here, since target() checks only
            # the moves of writers and declared movements.
            self.no_font_target(node.items[1])
        if label == "animation" and len(node.items) > 2 and isinstance(node.items[1], Def):
            # A movement of an on-show or an on-hide may write to a bound attribute, so the body
            # of an animation used in one is checked at each use only.
            self.animation_targets(node, {}, node.items[1].decl in self.in_stand_ins)
        for x in node.items[1:]:
            self.writers(x, stand_in)

    def uses(self, node: Node) -> list[Form]:
        """Each use of an animation in a node."""
        return [
            x
            for x in _walk(node)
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
                todo = self.uses(x)
                while todo:
                    key = todo.pop().items[0].decl
                    if key not in self.in_stand_ins:
                        self.in_stand_ins.add(key)
                        todo += self.uses(self.animations[key])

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
            for m in _walk(x):
                if _label(m) != "move" or len(m.items) < 2 or isinstance(m.items[1], NoneLit):
                    continue
                target = _replaced(m.items[1], given)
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

    def writer(self, node: Form, kind: str) -> None:
        stand_in = kind in STAND_INS
        for use in self.uses(node):
            self.animation_use(use, {}, stand_in)
        targets: list = []
        guards = []
        for x in node.items[1:]:
            label = _label(x)
            if isinstance(x, (Def, NoneLit)):
                continue
            if _call(x) in GUARD_OPS and len(x.items) == 3:
                guards.append(x)
            elif kind in WRITERS and (
                isinstance(x, BoolLit) or label in ("and", "or", "not", "if", "when", "cond")
            ):
                # Rule writer-guards: a guard is one comparison (OP A B).
                self.fail(
                    "a guard is a comparison (OP A B), OP one of <, <=, > and >=",
                    x,
                    rules=("writer-guards",),
                )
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
            elif label in ("move", "with-lag"):
                targets += self.movement(x, stand_in)
            elif kind in JUMPERS and (isinstance(x, Ref) or label == "."):
                targets += self.target(x, node, stand_in)
        for g in guards:
            self.guard(g, targets)
        if kind == "on-view":
            for m in _walk(node):
                if _label(m) == "move" and len(m.items) > 1 and not isinstance(m.items[1], NoneLit):
                    self.reads_no_target(m)
                head = m.items[0] if isinstance(m, Form) and m.items else None
                if isinstance(head, Ref) and head.decl in self.animations:
                    self.use_reads_no_target(m, {})
        if kind in ("on-show", "on-hide"):
            self.shows(node, kind)

    def use_reads_no_target(self, use: Form, args: dict) -> None:
        """Rule on-view-reads-no-target through a use of an animation: its body with each
        parameter replaced by its argument (Rule animation-movements)."""
        template = self.animations[use.items[0].decl]
        params = template.items[2].items if len(template.items) > 2 else ()
        given = dict(args)
        for prm, arg in zip(params, use.items[1:], strict=False):
            key = prm.decl if isinstance(prm, Def) else prm.items[1].decl
            given[key] = args.get(arg.decl, arg) if isinstance(arg, Ref) else arg
        for m in _walk(Form(tuple(template.items[3:]), template.pos)):
            if _label(m) == "move" and len(m.items) > 1 and not isinstance(m.items[1], NoneLit):
                written = self.writes_of(Form((m,), m.pos), given)
                for x in m.items[2:]:
                    if _label(x) != "to" or len(x.items) != 2:
                        continue
                    reads = set(self.depends(x.items[1]))
                    for r in _walk(x.items[1]):
                        if isinstance(r, Ref) and r.decl in given:
                            reads |= set(self.depends(given[r.decl]))
                    if written & reads:
                        self.fail(
                            "the to of a movement in an on-view reads its target",
                            use,
                            rules=("on-view-reads-no-target",),
                        )
            head = m.items[0] if isinstance(m, Form) and m.items else None
            if isinstance(head, Ref) and head.decl in self.animations:
                self.use_reads_no_target(m, given)

    def reads_no_target(self, move: Form) -> None:
        """Rule on-view-reads-no-target: the to of a move in an on-view does not read its target,
        or a container that depends on it."""
        written = set(self.target_ids(move.items[1]))
        for x in move.items[2:]:
            if _label(x) == "to" and len(x.items) == 2 and written & self.depends(x.items[1]):
                self.fail(
                    "the to of a movement in an on-view reads its target",
                    x,
                    rules=("on-view-reads-no-target",),
                )

    def shows(self, node: Form, kind: str) -> None:
        """Rule show-and-hide-movements: the movement writes to the drawn and the opacity of the
        source and of every shape that it holds, directly or through a shape that holds it."""
        source = node.items[1] if len(node.items) > 1 else None
        moves = [x for x in node.items[2:] if isinstance(x, Form) and _label(x) not in ("doc",)]
        if not moves:
            self.fail(f"an {kind} takes a movement", node, rules=("listener-signatures",))
        if not isinstance(source, Ref):
            return
        written = self.writes_of(node, {})

        def covered(key: int, through: bool) -> bool:
            here = all(("a", key, a) in written for a in ("drawn", "opacity"))
            ok = through or here
            children = self.children.get(key, ())
            if not ok and children:
                # A collection that the movement does not write is drawn as its members are.
                return all(covered(c, False) for c in children)
            return ok and all(covered(c, ok) for c in children)

        if not covered(source.decl, False):
            self.fail(
                f"the movement of an {kind} writes to the drawn and the opacity of its source and"
                " of every shape that it holds",
                node,
                rules=("show-and-hide-movements",),
            )
        inside = {source.decl}
        todo = [source.decl]
        while todo:
            for c in self.children.get(todo.pop(), ()):
                if c not in inside:
                    inside.add(c)
                    todo.append(c)
        for w in written:
            if w[0] != "a" or w[1] not in inside:
                # Rule show-and-hide-targets.
                self.fail(
                    f"the movement of an {kind} writes only to attributes of its source and of"
                    " the shapes that it holds",
                    node,
                    rules=("show-and-hide-targets",),
                )

    def movement(self, node: Form, stand_in: bool) -> list:
        out: list = []
        self.timeline(node, {}, stand_in, out)
        return out

    def timeline(self, node: Form, defaults: dict, stand_in: bool, out: list):
        """The writes of a movement, each (start, end, writes, move) relative to the start of the
        movement, and its duration. An end or a duration is None when it never comes. The writes
        are pairs (container, coordinate), with the coordinate None for the whole container. The
        result is None when a duration, a lag or a rounds is not a known number. The containers
        that the movement writes to are added to out, and Rule movements-at-once is checked for
        each movement group inside the movement."""
        if _label(node) == "move":
            writes = set()
            if len(node.items) > 1 and not isinstance(node.items[1], NoneLit):
                containers = self.target(node.items[1], node, stand_in)
                out += containers
                coordinate = self.coordinate(node.items[1])
                writes = {(c, coordinate) for c in containers}
            given = _named(node.items[2:], "duration") or defaults.get("duration")
            d = Fraction(0) if given is None else _known(given.items[1])
            if d is None:
                return None
            return ([(Fraction(0), d, writes, node)] if writes else []), d
        inner, rounds, members, known = {}, Fraction(1), [], True
        for x in node.items[1:]:
            label = _label(x)
            if label == "defaults":
                inner.update({_label(d): d for d in x.items[1:] if _label(d) and len(d.items) == 2})
            elif label == "rounds" and len(x.items) == 2:
                if isinstance(x.items[1], NoneLit):
                    rounds = None
                else:
                    rounds = _known(x.items[1])
                    known = rounds is not None
            elif label not in ("lag", "doc"):
                members.append(x)
        # Each member that starts is (start, writes, lag, duration), its writes as timeline gives
        # them (Rule lag-starts).
        placed: list = []
        starts, start = True, Fraction(0)
        for m in members:
            if _label(m) not in ("move", "with-lag"):
                known = False
                continue
            # The defaults of a group apply to its members only (Rule movement-defaults).
            result = self.timeline(m, inner if _label(m) == "move" else {}, stand_in, out)
            own = _named(m.items[1:], "lag") or inner.get("lag")
            lag = Fraction(1, 2) if own is None else _known(own.items[1])
            if result is None or lag is None:
                known = False
            if not known or not starts:
                continue
            if placed:
                before = placed[-1][3]
                if before is None and lag != 0:
                    # A member after a member that never ends, with a lag, never starts, and
                    # neither does any member after it (Rule lag-starts).
                    starts = False
                    continue
                if before is not None:
                    start += lag * before
            placed.append((start, result[0], lag, result[1]))
        if not known:
            return None
        self.at_once(placed)
        if any(d is None for _, _, _, d in placed) or rounds is None:
            # A movement whose duration is none writes from its start on (Rule movements-at-once).
            writes = set().union(*(w for _, entries, _, _ in placed for _, _, w, _ in entries))
            return ([(Fraction(0), None, writes, node)] if writes else []), None
        # Rule group-rounds: each round starts when the round before it ends, at the latest end
        # of its members.
        length = max((s + d for s, _, _, d in placed), default=Fraction(0))
        entries = [
            (k * length + s + a, k * length + s + b, w, move)
            for k in range(int(rounds))
            for s, each, _, _ in placed
            for a, b, w, move in each
        ]
        return entries, rounds * length

    def coordinate(self, target: Node) -> str | None:
        """The x or the y of a line, a triangle, a polyline, a polygon or a bezier stands for the
        x or the y of its points, and not for the whole points (Rule target-containers)."""
        if (
            _label(target) == "."
            and len(target.items) == 3
            and isinstance(target.items[1], Ref)
            and isinstance(target.items[2], StrLit)
            and target.items[2].value in ("x", "y")
            and (
                self.kinds.get(target.items[1].decl) in POINT_SHAPES
                or self.is_variable(target.items[1])
            )
        ):
            return target.items[2].value
        return None

    def is_variable(self, node: Node) -> bool:
        d = self.decls.get(node.decl) if isinstance(node, Ref) else None
        return d is not None and d.kind == "variable"

    def target(self, node: Node, at: Node, stand_in: bool) -> list:
        """The containers that a target stands for, each checked to be free (Rule
        writable-targets)."""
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
            status = self.status.get(container, "free")
            if status != "free" and not stand_in:
                self.fail(
                    f"{node.text!r} is {status}, and only a free container may be written to",
                    node,
                    rules=("writable-targets",),
                )
            self.written.add(container)
            return [container]
        if _label(node) == "." and len(node.items) == 3:
            whole, part = node.items[1], node.items[2]
            self.no_font_target(node)
            if not isinstance(part, StrLit):
                if self.known_index(part) is None and not (
                    isinstance(part, Form)
                    and _label(part) == "-"
                    and self.known_index(part.items[1]) is not None
                ):
                    self.fail(
                        "an item of a list or a member of a group that is written to is chosen"
                        " by an index known when compiling",
                        part,
                        rules=("writable-targets",),
                    )
                return self.target(whole, at, stand_in) if isinstance(whole, Ref) else []
            if isinstance(whole, Ref) and whole.decl in self.kinds:
                kind = self.kinds[whole.decl]
                if kind in ("group", "row", "column") and part.value == "fixed-size":
                    # Rule fixed-size-groups: fixed-size is known when compiling, so no writer
                    # writes it.
                    self.fail(
                        "the fixed-size of a group is known when compiling, so no writer writes it",
                        node,
                        rules=("writable-targets",),
                    )
                labels = ("x", "y") if part.value == "pos" else (part.value,)
                if kind in POINT_SHAPES and part.value in ("x", "y", "pos"):
                    labels = ("points", "from", "to", "a", "b", "c", "controls")
                out = []
                for label in labels:
                    container = ("a", whole.decl, label)
                    status = self.status.get(container, "free")
                    if status != "free" and not stand_in:
                        self.fail(
                            f"the {label} of {whole.text!r} is {status}, and only a free"
                            " container may be written to",
                            node,
                            rules=("writable-targets",),
                        )
                    out.append(container)
                if kind in ("group", "row", "column") and part.value not in GROUP_ATTRIBUTES:
                    # A write to a spread writes to that attribute of each member, which must be
                    # free (Rule writable-targets).
                    for child in self.children.get(whole.decl, ()):
                        for label in labels:
                            container = ("a", child, label)
                            status = self.status.get(container, "free")
                            if status != "free" and not stand_in:
                                self.fail(
                                    f"the {label} of a member of {whole.text!r} is {status}, and"
                                    " only a free container may be written to",
                                    node,
                                    rules=("writable-targets",),
                                )
                            out.append(container)
                self.written.update(out)
                return out
            if (
                _label(whole) == "."
                and len(whole.items) == 3
                and isinstance(whole.items[1], Ref)
                and self.kinds.get(whole.items[1].decl) in ("group", "row", "column")
                and not isinstance(whole.items[2], StrLit)
                and self.known_index(whole.items[2]) is None
            ):
                self.fail(
                    "a member of a group that is written to is chosen by an index known when"
                    " compiling",
                    whole.items[2],
                    rules=("writable-targets",),
                )
            if self.is_variable(whole) and part.value in ("x", "y"):
                # The x or the y of a point variable is a part of that variable, written with the
                # coordinate that coordinate() gives (Rule target-containers).
                return self.target(whole, at, stand_in)
            if isinstance(whole, Ref) and part.value not in ("pos",):
                # An attribute of a shape that a binding names, as d.value in a foreach over
                # shapes: its container is known only after the expand step.
                return [("a", whole.decl, part.value)]
            return []
        if isinstance(node, Form):
            self.fail(
                "the target of a writer is a name or a qualified name",
                node,
                rules=("writable-targets",),
            )
        return []

    def guard(self, g: Form, targets: list) -> None:
        """Rule writer-guards: (OP A B), A a container that the writer writes to, and B a limit
        that does not depend on A."""
        a, b = g.items[1], g.items[2]
        written = set(self.target_ids(a))
        if not written or not written & set(targets):
            self.fail(
                "a guard compares a container that the writer writes to with a limit",
                g,
                rules=("writer-guards",),
            )
        if written & self.depends(b):
            self.fail(
                "the limit of a guard may not depend on the container that it limits",
                b,
                rules=("writer-guards",),
            )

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

    def target_ids(self, node: Node) -> list:
        if isinstance(node, Ref):
            return [("v", node.decl)]
        if _label(node) == "." and len(node.items) == 3 and _label(node.items[1]) == ".":
            # c.pos.x and c.pos[0] are the x of c, and c.pos.y and c.pos[1] its y.
            inner, part = node.items[1], node.items[2]
            if (
                isinstance(inner.items[1], Ref)
                and isinstance(inner.items[2], StrLit)
                and inner.items[2].value == "pos"
            ):
                coord = (
                    part.value
                    if isinstance(part, StrLit)
                    else {0: "x", 1: "y"}.get(getattr(part, "value", None))
                )
                if coord in ("x", "y"):
                    return [("a", inner.items[1].decl, coord)]
        if _label(node) == "." and len(node.items) == 3 and isinstance(node.items[1], Ref):
            part = node.items[2]
            if isinstance(part, StrLit):
                return [
                    ("a", node.items[1].decl, p)
                    for p in (("x", "y") if part.value == "pos" else (part.value,))
                ]
        return []

    def depends(self, node: Node) -> set:
        """The containers that an expression reads, directly or through bound containers."""
        out, todo = set(), list(self.containers_read(node))
        while todo:
            c = todo.pop()
            if c in out:
                continue
            out.add(c)
            if self.status.get(c) == "bound":
                todo.extend(self.reads.get(c, ()))
        return out

    def at_once(self, placed: list) -> None:
        """Rule movements-at-once: two movements in two members of one group that write the same
        container may not write at times that overlap. Pairs inside one member are checked with
        that member. Two movements in two rounds of one group are not compared: they overlap only
        when one of them lasts 0 seconds and ends a round, and Rule start-order does not order
        two rounds."""
        for i in range(len(placed)):
            for j in range(i + 1, len(placed)):
                si, first, _, _ = placed[i]
                sj, second, _, _ = placed[j]
                # A member with a lag of 1 or more starts after the member before it, and so
                # does every movement inside it (Rule start-order).
                after = any(placed[m][2] >= 1 for m in range(i + 1, j + 1))
                for a0, a1, aw, _ in first:
                    for b0, b1, bw, move in second:
                        x0, y0 = si + a0, sj + b0
                        x1 = None if a1 is None else si + a1
                        y1 = None if b1 is None else sj + b1
                        together = x0 == y0 and not after
                        if (
                            together or (y1 is None or x0 < y1) and (x1 is None or y0 < x1)
                        ) and _same_container(aw, bw):
                            self.fail(
                                "two movements of one group write the same container at the same"
                                " time",
                                move,
                                rules=("movements-at-once",),
                            )

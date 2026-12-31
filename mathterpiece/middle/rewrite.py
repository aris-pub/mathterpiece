"""The rewrite step of Rule compile-steps (docs/spec/compiler-runtime.md): each syntactic sugar form
is rewritten into core forms, by the table of Rule sugar-rewrites (docs/spec/core.md).

A rewrite may produce sugar forms, so each result is rewritten again until no sugar is left. A form
is matched against the table before its parts are rewritten, since some rows look at the parts as
they were written (the target S.pos of an on-drag, for one)."""

from collections.abc import Iterator

from mathterpiece.errors import CompileError
from mathterpiece.nodes import (
    Amp,
    Bar,
    BoolLit,
    Brackets,
    Form,
    IntLit,
    ListLit,
    Name,
    Node,
    NoneLit,
    PointLit,
    Pos,
    StrLit,
)

# The built-in types of Rule the-types (docs/spec/types.md), and the two type heads of
# Rule type-forms.
# The built-in types whose values a variable holds, and not the heads of objects.
VALUE_TYPES = frozenset(
    """int ratio real complex unit nonneg angle bool string color point none func list ease curve
    colormap rand-seed""".split()
)
BUILTIN_TYPES = frozenset(
    """int ratio real complex unit nonneg angle bool string color point none func list ease curve
    colormap
    rand-seed shape circle rect ellipse line triangle polyline polygon bezier arc ring text group
    scene formula term record font movement movement-group page-object component view control
    listener writer jumper mover canvas readout display slider button play stepper toggle instant
    positioned zero-duration""".split()
) | frozenset(
    # Each listener head is the type of the listeners of that kind (Rule the-types).
    """on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter on-leave
    on-view on-ready on-live on-quiet on-show on-hide""".split()
)
# The heads that declare parameters, each with the index of its list of parameters.
PARAMETERS_AT = {"func": 2, "motif": 2, "variant": 2, "animation": 2, "fn": 1}
# The declarations whose name is the name of a type.
TYPE_DECLARATIONS = frozenset({"motif", "variant", "animation", "interface", "type"})
# The named arguments of with-lag (docs/spec/time.md): the other items of a movement group are
# its members.
GROUP_ARGUMENTS = frozenset({"lag", "rounds", "defaults", "doc"})
MOVEMENT_GROUPS = frozenset({"with-lag", "in-order", "at-once"})
MOVEMENT_HEADS = MOVEMENT_GROUPS | {"move", "jump", "wait"}
CONDITIONS = frozenset({">=", ">", "<=", "<", "length", "one-of"})
# What an on-pointermove may hold beside its target.
BESIDE_A_TARGET = frozenset(
    """< <= > >= and or not foreach active priority stop-propagation doc like""".split()
)
RANDOM_FUNCTIONS = frozenset({"rand", "rand-int", "choice", "shuffled"})
DRAG_PARTS = {"pos": None, "x": "x", "y": "y", "shift": None, "shift-x": "x", "shift-y": "y"}


def rewrite(forms: tuple[Node, ...], built=()) -> tuple[Node, ...]:
    """The core forms that the forms of a source mean. built has the names that the prove step found
    for declarations by a string, any of which may be a type."""
    docs = [f for f in forms if _head(f) == "doc"]
    if len(docs) > 1:
        raise CompileError(
            "a file has one docstring at its top level", docs[1].pos, rules=("docstrings",)
        )
    if docs and not (
        len(docs[0].items) == 2
        and isinstance(docs[0].items[1], StrLit)
        and not docs[0].items[1].tex
    ):
        raise CompileError(
            "a docstring is a plain string literal", docs[0].pos, rules=("docstrings",)
        )
    # The .mtpc holds the docstrings of declarations only (Rule mtpc-entries).
    forms = tuple(f for f in forms if _head(f) != "doc")
    r = _Rewriter(forms, built)
    for form in forms:
        for node in _walk(form):
            if _head(node) == "const" and len(node.items) == 1:
                raise CompileError(
                    "const is not a condition: write const@X at the value",
                    node.pos,
                    rules=("const-value",),
                )
    return r.top(tuple(r.const_variables(f) for f in forms))


def _plain_head(node: Node) -> str | None:
    """The first part of the name at the head of a form, as func in func[real]."""
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Name):
        first = node.items[0].parts[0]
        return first if isinstance(first, str) else None
    return None


def _head(node: Node) -> str | None:
    """The plain name at the head of a form, if it has one."""
    if isinstance(node, Form) and node.items:
        first = node.items[0]
        if isinstance(first, Name) and len(first.parts) == 1 and isinstance(first.parts[0], str):
            return first.parts[0]
    return None


def _beside_a_target(node: Node) -> bool:
    """Whether an item of an on-pointermove is a guard or a named argument, and no movement."""
    if _head(node) == "let":
        return all(map(_beside_a_target, node.items[2:]))
    return not isinstance(node, Form) or _head(node) in BESIDE_A_TARGET


def _plain(node: Node) -> str | None:
    """The text of a plain name, with no parts after it."""
    if isinstance(node, Name) and len(node.parts) == 1 and isinstance(node.parts[0], str):
        return node.parts[0]
    return None


def _name(text: str, pos: Pos) -> Name:
    return Name((text,), pos)


def _form(pos: Pos, head: str, *items: Node) -> Form:
    return Form((_name(head, pos), *items), pos)


def _dot(x: Node, key: Node, pos: Pos) -> Form:
    return _form(pos, ".", x, key)


def _walk(node: Node) -> Iterator[Node]:
    yield node
    children: tuple = ()
    if isinstance(node, (Form, ListLit, PointLit, Bar, Amp, Brackets)):
        children = node.items
    elif isinstance(node, Name):
        children = tuple(p for p in node.parts if not isinstance(p, str))
    for child in children:
        yield from _walk(child)


class _Rewriter:
    def __init__(self, forms: tuple[Node, ...], built=()):
        self.types = {*BUILTIN_TYPES, *built}
        # Whether a type takes its name from a string, which only the prove step finds.
        self.builds_types = False
        self.used: set[str] = set()
        for form in forms:
            for node in _walk(form):
                if _head(node) in TYPE_DECLARATIONS and len(node.items) > 1:
                    declared = _plain(node.items[1])
                    if declared:
                        self.types.add(declared)
                    elif _head(node) == "type" and _head(node.items[1]) == "name":
                        self.builds_types = True
                if isinstance(node, Name):
                    self.used.update(p for p in node.parts if isinstance(p, str))

    def const_variables(self, node: Node) -> Node:
        """Each variable written (T N const@X …) as (T N X … (const)), the form in which the later
        steps read a const variable (Rule const-value)."""
        if isinstance(node, Name):
            parts = tuple(p if isinstance(p, str) else self.const_variables(p) for p in node.parts)
            return Name(parts, node.pos) if parts != node.parts else node
        if isinstance(node, (ListLit, PointLit)):
            items = tuple(self.const_variables(x) for x in node.items)
            return type(node)(items, node.pos) if items != node.items else node
        if not isinstance(node, Form):
            return node
        items = tuple(self.const_variables(x) for x in node.items)
        # (var N T X) has its type after its name.
        k = 3 if _head(node) == "var" else 2
        while k < len(items) and self.is_condition(items[k]):
            k += 1
        if (
            len(items) > k
            and _head(items[k]) == "const"
            and len(items[k].items) == 2
            and (isinstance(items[1], Name) or _head(items[1]) == "name")
            and (k == 3 and _head(node) == "var" or self.is_type(items[0]))
        ):
            mark = Form((_name("const", items[k].pos),), items[k].pos)
            items = (*items[:k], items[k].items[1], *items[k + 1 :], mark)
        return Form(items, node.pos) if items != node.items else node

    def is_condition(self, node: Node) -> bool:
        head = _head(node)
        return head in CONDITIONS and (head == "one-of" or len(node.items) == 2)

    def is_type(self, head: Node) -> bool:
        """Whether the head of a form is a type, so that the form declares a variable."""
        if isinstance(head, (Form, Bar, Amp)):
            return True
        if isinstance(head, Name) and isinstance(head.parts[0], str):
            text = head.parts[0]
            built = self.builds_types and text not in BUILTIN_TYPES
            return text in VALUE_TYPES or text in self.types - BUILTIN_TYPES or built
        return False

    def unused_name(self, pos: Pos) -> Name:
        """A name that the source does not use, for the binding of a pointer (Rule
        pointer-binding)."""
        text, k = "p", 0
        while text in self.used:
            k += 1
            text = f"p-{k}"
        return _name(text, pos)

    def top(self, forms: tuple[Node, ...]) -> tuple[Node, ...]:
        return tuple(self.items(forms, None))

    def items(self, items: tuple[Node, ...], parent: str | None) -> list[Node]:
        """The items of a form, each rewritten. A (pos …) item becomes two items."""
        out: list[Node] = []
        heads = {_head(x) for x in items}
        if parent not in MOVEMENT_GROUPS and "shift" in heads and heads & {"shift-x", "shift-y"}:
            # Rule frames: a form that has shift with shift-x or shift-y.
            at = next(x for x in items if _head(x) == "shift")
            raise CompileError(
                "shift gives the shift-x and the shift-y, so it comes alone",
                at.pos,
                rules=("frames",),
            )
        for item in items:
            if _head(item) == "pos" and len(item.items) == 2 and "pos" not in self.types:
                out.extend(self.node(x, parent) for x in self.pos(item))
            elif _head(item) == "shift" and len(item.items) == 2 and parent not in MOVEMENT_GROUPS:
                # (shift P) is (shift-x …) (shift-y …), as (pos P) is (x …) (y …) (Rule frames).
                x, y = self.pos(item)
                out.append(self.node(_form(item.pos, "shift-x", x.items[1]), parent))
                out.append(self.node(_form(item.pos, "shift-y", y.items[1]), parent))
            elif _head(item) == "wait" and parent in MOVEMENT_GROUPS:
                out.append(self.node(self.wait(item), parent))
            else:
                out.append(self.node(item, parent))
        return out

    def node(self, node: Node, parent: str | None = None) -> Node:
        if isinstance(node, ListLit):
            return self.node(_form(node.pos, "list-of", *node.items))
        if isinstance(node, PointLit):
            if len(node.items) != 2:
                raise CompileError(
                    f"a point has two items, not {len(node.items)}",
                    node.pos,
                    rules=("sugar-rewrites",),
                )
            return self.node(_form(node.pos, "point-of", *node.items))
        if isinstance(node, Bar):
            return self.node(_form(node.pos, "type-union", *node.items))
        if isinstance(node, Amp):
            return self.node(_form(node.pos, "type-intersect", *node.items))
        if isinstance(node, Name):
            return self.name(node)
        if isinstance(node, Form):
            head = _head(node)
            sugar = getattr(self, "sugar_" + head.replace("-", "_"), None) if head else None
            if sugar is not None:
                core = sugar(node)
                if core is not node:
                    return self.node(core, parent)
            if not node.items:
                return node
            first = self.node(node.items[0])
            at = PARAMETERS_AT.get(head if head else _plain_head(node))
            if at is not None and len(node.items) > at and isinstance(node.items[at], PointLit):
                raise CompileError(
                    "parameters stand in parentheses and not in brackets, as in (fn (x) (+ x 1))",
                    node.items[at].pos,
                    rules=("form-template",),
                )
            if at is not None and len(node.items) > at and isinstance(node.items[at], Form):
                # A parameter such as (on-pointermove r) names a type and is not the sugar of a
                # listener (Rule the-types).
                params = node.items[at]
                before = self.items(node.items[1:at], head)
                after = self.items(node.items[at + 1 :], head)
                written = Form(tuple(self.param(p) for p in params.items), params.pos)
                return Form((first, *before, written, *after), node.pos)
            if head in ("if", "let", "foreach") and parent in MOVEMENT_GROUPS:
                # A member of the group that the form chooses or copies is in the group too.
                head = parent
            return Form((first, *self.items(node.items[1:], head)), node.pos)
        return node

    def param(self, node: Node) -> Node:
        """A parameter (T N DEFAULT?), rewritten with no sugar of its own head."""
        if not isinstance(node, Form) or not node.items:
            return self.node(node)
        return Form((self.node(node.items[0]), *(self.node(x) for x in node.items[1:])), node.pos)

    def name(self, node: Name) -> Node:
        first = node.parts[0]
        if isinstance(first, str):
            acc: Node = _name(first, node.pos)
            is_type = first in self.types
        else:
            acc, is_type = self.node(first), False
        for k, part in enumerate(node.parts[1:]):
            if isinstance(part, str):
                acc = _dot(acc, StrLit(part, node.pos), node.pos)
            elif isinstance(part, Form) and _head(part) == ":":
                # N[A:B] is (slice N A B), N[A:] is (slice N A N.length), and N[:B] is
                # (slice N 0 B) (Rule sugar-rewrites).
                if is_type and k == 0:
                    raise CompileError("a type takes no slice", part.pos, rules=("sugar-rewrites",))
                lo, hi = part.items[1], part.items[2]
                lo = IntLit(0, part.pos) if isinstance(lo, NoneLit) else self.node(lo)
                if isinstance(hi, NoneLit):
                    hi = _dot(acc, StrLit("length", part.pos), part.pos)
                else:
                    hi = self.node(hi)
                acc = _form(node.pos, "slice", acc, lo, hi)
            elif isinstance(part, Brackets):
                if not (is_type and k == 0):
                    raise CompileError(
                        "an item is chosen by one expression in brackets",
                        part.pos,
                        rules=("sugar-rewrites",),
                    )
                acc = _form(node.pos, "type-apply", acc, *(self.node(x) for x in part.items))
            elif is_type and k == 0:
                acc = _form(node.pos, "type-apply", acc, self.node(part))
            else:
                acc = _dot(acc, self.node(part), node.pos)
        return acc

    def pos(self, form: Form) -> list[Node]:
        """(pos P) as (x …) (y …)."""
        p = form.items[1]
        mark = _head(p) if _head(p) in ("free", "const") and len(p.items) == 2 else None
        if mark:
            p = p.items[1]
        if isinstance(p, PointLit) and len(p.items) == 2:
            x, y = p.items
        else:
            for node in _walk(p):
                if _head(node) in RANDOM_FUNCTIONS:
                    raise CompileError(
                        "pos would copy a random call into x and y, which then draw two values:"
                        " hold the point in a let first",
                        node.pos,
                        rules=("sugar-rewrites",),
                    )
            x, y = _dot(p, IntLit(0, p.pos), p.pos), _dot(p, IntLit(1, p.pos), p.pos)
        if mark:
            x, y = _form(form.pos, mark, x), _form(form.pos, mark, y)
        return [_form(form.pos, "x", x), _form(form.pos, "y", y)]

    def wait(self, form: Form) -> Form:
        if len(form.items) != 2:
            raise CompileError("wait takes one duration", form.pos, rules=("sugar-rewrites",))
        return _form(
            form.pos, "move", NoneLit(form.pos), _form(form.pos, "duration", form.items[1])
        )

    def sugar_when(self, form: Form) -> Node:
        if len(form.items) != 3:
            raise CompileError(
                "when takes exactly two arguments, a test and a value",
                form.pos,
                rules=("sugar-rewrites",),
            )
        return _form(form.pos, "if", form.items[1], form.items[2], NoneLit(form.pos))

    def sugar_cond(self, form: Form) -> Node:
        clauses = form.items[1:]
        for k, clause in enumerate(clauses):
            last = k == len(clauses) - 1
            if not (isinstance(clause, Form) and len(clause.items) == 2):
                raise CompileError(
                    "each clause of a cond is (test value)", form.pos, rules=("sugar-rewrites",)
                )
            if (_plain(clause.items[0]) == "else") != last:
                raise CompileError(
                    "a cond ends with (else value), and has one else",
                    clause.pos,
                    rules=("sugar-rewrites",),
                )
        if not clauses:
            raise CompileError("a cond ends with (else value)", form.pos, rules=("sugar-rewrites",))
        if len(clauses) == 1:
            return clauses[0].items[1]
        test, value = clauses[0].items
        rest = Form((form.items[0], *clauses[1:]), form.pos)
        return _form(form.pos, "if", test, value, rest)

    def sugar_and(self, form: Form) -> Node:
        return self.chain(
            form, lambda a, rest: _form(form.pos, "if", a, rest, BoolLit(False, form.pos))
        )

    def sugar_or(self, form: Form) -> Node:
        return self.chain(
            form, lambda a, rest: _form(form.pos, "if", a, BoolLit(True, form.pos), rest)
        )

    def chain(self, form: Form, make) -> Node:
        args = form.items[1:]
        if not args:
            raise CompileError(
                f"{_head(form)} takes one argument or more", form.pos, rules=("sugar-rewrites",)
            )
        if len(args) == 1:
            return args[0]
        return make(args[0], Form((form.items[0], *args[1:]), form.pos))

    def sugar_collect(self, form: Form) -> Node:
        pos, items = form.pos, form.items
        if len(items) < 3:
            raise CompileError(
                "collect takes bindings, a list and a body", pos, rules=("sugar-rewrites",)
            )
        bindings = items[1]
        if _plain(bindings):
            if len(items) < 4:
                raise CompileError(
                    "collect takes a name, a list and a body", pos, rules=("sugar-rewrites",)
                )
            x, xs, args, body = bindings, items[2], items[3:-1], items[-1]
            tests = [a for a in args if _head(a) == "where" and len(a.items) == 2]
            if len(tests) != len(args) or len(tests) > 1:
                raise CompileError(
                    "collect takes at most one (where TEST) before its body",
                    pos,
                    rules=("sugar-rewrites",),
                )
            if tests:
                xs = _form(pos, "where", xs, _form(pos, "fn", x, tests[0].items[1]))
            return _form(pos, "map", xs, _form(pos, "fn", x, body))
        if not (isinstance(bindings, Form) and bindings.items):
            raise CompileError(
                "the bindings of a collect are a name or a list of (X XS)",
                pos,
                rules=("sugar-rewrites",),
            )
        for b in bindings.items:
            if not (
                isinstance(b, Form)
                and len(b.items) in (2, 3)
                and all(_plain(n) for n in b.items[:-1])
            ):
                raise CompileError(
                    "each binding of a collect is (X XS) or (X I XS)",
                    b.pos,
                    rules=("sugar-rewrites",),
                )
        rest = items[2:]
        if len(bindings.items) > 1:
            first = Form(bindings.items[:1], bindings.pos)
            others = Form(bindings.items[1:], bindings.pos)
            inner = Form((items[0], others, *rest), pos)
            return _form(pos, "flattened", Form((items[0], first, inner), pos))
        (binding,) = bindings.items
        if len(binding.items) == 2:
            return Form((items[0], *binding.items, *rest), pos)
        x, i, xs = binding.items
        index = i
        reads_index = any(isinstance(n, Name) and n.parts[0] == _plain(i) for n in _walk(xs))
        if reads_index:
            # XS is moved inside the function of the index, where it must still read the i
            # from outside, so the index is bound to a new name first.
            index = self.unused_name(pos)
        item = _dot(xs, index, pos)
        names = [Form((x, item), pos)] + ([Form((i, index), pos)] if reads_index else [])

        def bound(e: Node) -> Node:
            return _form(pos, "let", Form(tuple(names), pos), e)

        args = [
            Form((a.items[0], bound(a.items[1])), a.pos)
            if _head(a) == "where" and len(a.items) == 2
            else a
            for a in rest[:-1]
        ]
        length = _dot(xs, StrLit("length", pos), pos)
        span = _form(pos, "range", IntLit(0, pos), length)
        return Form((items[0], index, span, *args, bound(rest[-1])), pos)

    def sugar_jump(self, form: Form) -> Node:
        if len(form.items) != 3:
            raise CompileError(
                "jump takes exactly two arguments, a target and a value",
                form.pos,
                rules=("sugar-rewrites",),
            )
        pos = form.pos
        target, value = form.items[1:]
        return _form(
            pos, "move", target, _form(pos, "to", value), _form(pos, "duration", IntLit(0, pos))
        )

    def sugar_move(self, form: Form) -> Node:
        froms = [k for k, a in enumerate(form.items) if _head(a) == "from"]
        if not froms:
            return form
        if froms[0] == 1:
            raise CompileError("a move takes a target", form.pos, rules=("form-template",))
        if len(froms) > 1 or len(form.items[froms[0]].items) != 2:
            raise CompileError(
                "a move has at most one (from F)", form.pos, rules=("sugar-rewrites",)
            )
        if not any(_head(a) == "to" for a in form.items):
            # The jump to F comes first, so the move would end where it starts.
            raise CompileError(
                "a move with a from takes a to as well", form.pos, rules=("sugar-rewrites",)
            )
        pos, k = form.pos, froms[0]
        target, start = form.items[1], form.items[k].items[1]
        rest = Form(form.items[:k] + form.items[k + 1 :], pos)
        return _form(pos, "in-order", _form(pos, "jump", target, start), rest)

    def sugar_in_order(self, form: Form) -> Node:
        return self.group(form, 1)

    def sugar_at_once(self, form: Form) -> Node:
        return self.group(form, 0)

    def group(self, form: Form, lag: int) -> Node:
        pos = form.pos
        items = list(form.items[1:])
        args = [a for a in items if _head(a) in GROUP_ARGUMENTS]
        members = [a for a in items if _head(a) not in GROUP_ARGUMENTS]
        added = _form(pos, "lag", IntLit(lag, pos))
        defaults = [a for a in args if _head(a) == "defaults"]
        if defaults:
            if len(defaults[0].items) < 2:
                # The lag added below would hide that the (defaults) as written is empty.
                raise CompileError(
                    "the defaults of a movement group hold at least one item",
                    defaults[0].pos,
                    rules=("with-lag-signature",),
                )
            if any(_head(d) == "lag" for d in defaults[0].items[1:]):
                raise CompileError(
                    f"the defaults of {_head(form)} set no lag: write a with-lag instead",
                    pos,
                    rules=("sugar-rewrites",),
                )
            args = [Form((*a.items, added), a.pos) if a is defaults[0] else a for a in args]
        else:
            args.append(_form(pos, "defaults", added))
        return _form(pos, "with-lag", *args, *members)

    def sugar_animation(self, form: Form) -> Node:
        if len(form.items) < 4:
            return form
        args = [a for a in form.items[3:] if _head(a) == "doc"]
        body = [a for a in form.items[3:] if _head(a) != "doc"]
        if len(body) < 2:
            return form
        return Form((*form.items[:3], *args, _form(form.pos, "in-order", *body)), form.pos)

    def sugar_var(self, form: Form) -> Node:
        """(var NAME TYPE VALUE) as ((var-type TYPE) NAME VALUE), the shape of every other
        variable."""
        if len(form.items) < 3:
            raise CompileError(
                "a variable that holds an object is (var NAME TYPE VALUE)",
                form.pos,
                rules=("variables",),
            )
        name, held, *rest = form.items[1:]
        return _form(form.pos, _form(held.pos, "var-type", held), name, *rest)

    def sugar_palette(self, form: Form) -> Node:
        pos = form.pos
        if len(form.items) < 2:
            raise CompileError("a palette takes a name", pos, rules=("sugar-rewrites",))

        def colors(items) -> list[Node]:
            out = []
            for item in items:
                head = _head(item)
                if head == "doc":
                    out.append(item)
                elif head == "let" and len(item.items) > 1:
                    out.append(Form((*item.items[:2], *colors(item.items[2:])), item.pos))
                elif head == "foreach" and len(item.items) > 2:
                    # (foreach NAME LIST ITEM…), or (foreach ((NAME LIST) …) ITEM…).
                    k = 2 if isinstance(item.items[1], Form) else 3
                    out.append(Form((*item.items[:k], *colors(item.items[k:])), item.pos))
                else:
                    out.append(color(item))
            return out

        def color(item: Node) -> Node:
            named = isinstance(item, Form) and len(item.items) == 2
            if not named or not (_plain(item.items[0]) or _head(item.items[0]) == "name"):
                raise CompileError(
                    "each item of a palette is (NAME COLOR)", item.pos, rules=("sugar-rewrites",)
                )
            return _form(item.pos, "color", *item.items)

        return _form(pos, "record", form.items[1], *colors(form.items[2:]))

    def sugar_parametric(self, form: Form) -> Node:
        pos = form.pos
        if len(form.items) < 4:
            raise CompileError(
                "parametric takes a name, a list and a curve", pos, rules=("sugar-rewrites",)
            )
        name, xs, f = form.items[1:4]
        points = _form(pos, "points", _form(pos, "map", xs, f))
        return _form(pos, "polyline", name, points, *form.items[4:])

    def sugar_foreach(self, form: Form) -> Node:
        pos = form.pos
        if len(form.items) < 2:
            return form
        bindings = form.items[1]
        if not (
            isinstance(bindings, Form)
            and bindings.items
            and all(isinstance(b, Form) for b in bindings.items)
        ):
            return form
        for b in bindings.items:
            if not (len(b.items) == 2 and _plain(b.items[0])):
                raise CompileError(
                    "each binding of a foreach is (NAME LIST)", b.pos, rules=("sugar-rewrites",)
                )
        names = [_plain(b.items[0]) for b in bindings.items]
        if len(set(names)) != len(names):
            raise CompileError(
                "the names of a foreach are all different", bindings.pos, rules=("sugar-rewrites",)
            )
        first, *others = bindings.items
        if not others:
            return Form((form.items[0], *first.items, *form.items[2:]), pos)
        inner = Form((form.items[0], Form(tuple(others), bindings.pos), *form.items[2:]), pos)
        return Form((form.items[0], *first.items, inner), pos)

    def sugar_on_drag(self, form: Form) -> Node:
        if len(form.items) < 3:
            return form
        shape, target = form.items[1], form.items[2]
        if (
            _head(target) == "."
            and len(target.items) == 3
            and target.items[1] == shape
            and isinstance(target.items[2], StrLit)
            and target.items[2].value in DRAG_PARTS
        ):
            return self.short_drag(form, target.items[2].value)
        if not isinstance(target, Name):
            return form
        parts = target.parts
        if not (
            isinstance(shape, Name)
            and parts[:-1] == shape.parts
            and isinstance(parts[-1], str)
            and parts[-1] in DRAG_PARTS
        ):
            raise CompileError(
                "the target of an on-drag written as a name is the position, x, y or shift of"
                " the dragged shape: write a (move …) for any other target",
                target.pos,
                rules=("sugar-rewrites",),
            )
        return self.short_drag(form, parts[-1])

    def short_drag(self, form: Form, label: str) -> Form:
        shape, target, pos = form.items[1], form.items[2], form.pos
        p = self.unused_name(pos)
        part = DRAG_PARTS[label]
        to = p if part is None else _dot(p, StrLit(part, pos), pos)
        move = self.instant_move(target, to, pos)
        return Form((form.items[0], shape, _form(pos, "as", p), move, *form.items[3:]), pos)

    def sugar_on_pointermove(self, form: Form) -> Node:
        if len(form.items) < 2:
            return form
        first = form.items[1]
        # A target is a name, a qualified name or a (. X K) (Rule writable-targets).
        if not isinstance(first, Name) and not (_head(first) == "." and len(first.items) == 3):
            return form
        if not all(map(_beside_a_target, form.items[2:])):
            # The name is the source of a listener that has its own movement, not a target.
            return form
        pos = form.pos
        p = self.unused_name(pos)
        move = self.instant_move(form.items[1], p, pos)
        return Form((form.items[0], _form(pos, "as", p), move, *form.items[2:]), pos)

    def instant_move(self, target: Node, to: Node, pos: Pos) -> Form:
        return _form(
            pos, "move", target, _form(pos, "to", to), _form(pos, "duration", IntLit(0, pos))
        )

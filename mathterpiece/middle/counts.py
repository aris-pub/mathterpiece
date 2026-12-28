"""The number of parts that each form takes (Rules form-template, named-arguments-once and
constraints), checked on the resolved source before its types are."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import LISTENER_HEADS, Def, Ref, _merged
from mathterpiece.middle.signatures import SIGNATURES
from mathterpiece.nodes import Form, Name, Node, NoneLit

CONTROLS = frozenset(
    """slider range-slider dial number-field text-field toggle select multi-select button play
    stepper""".split()
)
# The parts of each special form, with how a source writes it.
SPECIAL = {
    "if": (3, "(if C A B)"),
    "type-of": (1, "(type-of X)"),
    "name": (1, "(name S)"),
    "color-of": (1, "(color-of S)"),
    "point-of": (2, "(point-of X Y)"),
    "is": (2, "(is X T)"),
}
# Where the body of each head that is no signature starts.
BODIES = {"motif": 3, "variant": 3, "animation": 3, "func": 3, "let": 2, "foreach": 3, "record": 2}
# The arguments of (A V) that take more than one value, each with the most that it takes.
SEVERAL = {"dash": 2}


def check_counts(forms, decls: dict) -> None:
    for form in forms:
        _check(form, decls)


def _label(node: Node) -> str | None:
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Name):
        parts = node.items[0].parts
        return parts[0] if len(parts) == 1 and isinstance(parts[0], str) else None
    return None


def _fail(msg: str, node: Node) -> None:
    raise CompileError(msg, node.pos, rules=("form-template",))


def _head_kind(node: Form) -> str | None:
    """The head whose signature a form follows: its label, or the shape of H|none."""
    label = _label(node)
    if label is not None:
        return label if label in SIGNATURES else None
    head = node.items[0]
    if _label(head) == "type-union" and any(isinstance(x, NoneLit) for x in head.items[1:]):
        names = [x for x in head.items[1:] if isinstance(x, Name) and x.parts[0] in SIGNATURES]
        return names[0].parts[0] if len(names) == 1 else None
    return None


def _check(node: Node, decls: dict) -> None:
    if not isinstance(node, Form):
        for x in getattr(node, "items", ()):
            _check(x, decls)
        return
    if node.items:
        label = _label(node)
        if label == "or?" and len(node.items) < 3:
            _fail("or? is written (or? X D)", node)
        if label in SPECIAL and len(node.items) - 1 != SPECIAL[label][0]:
            _fail(f"{label} is written {SPECIAL[label][1]}", node)
        kind = _head_kind(node)
        # (func[R] N PARAMS BODY) has its result type at its head.
        typed = _label(node.items[0]) == "type-apply" and _declares(node)
        for x in node.items[3 if typed else BODIES.get(label, 1) :]:
            if isinstance(x, Form) and not x.items and label not in ("fn", "rec"):
                _fail("() is an empty list of parameters or of bindings, and no value", x)
        # The prove step checks the arguments of a control and of a listener, by the rules of each.
        page = kind in CONTROLS or kind in LISTENER_HEADS
        if kind is not None and not page and (label is not None or _declares(node)):
            _named(node, _merged(kind)["named"])
        elif _is_instance(node, decls):
            _parameters(node)
    for x in node.items:
        _check(x, decls)


def _declares(node: Form) -> bool:
    return len(node.items) > 1 and isinstance(node.items[1], (Def, NoneLit))


def _is_instance(node: Form, decls: dict) -> bool:
    """Whether a form declares a shape with a motif or a variant."""
    head = node.items[0]
    if _label(head) == "type-union":
        head = next((x for x in head.items[1:] if isinstance(x, Ref)), head)
    decl = decls.get(head.decl) if isinstance(head, Ref) else None
    return decl is not None and decl.kind in ("motif", "variant") and _declares(node)


def _named(node: Form, named: dict) -> None:
    """Each named argument holds the number of values that the signature gives it, and is written
    once."""
    seen: set = set()
    for x in node.items[1:]:
        label = _label(x)
        if label == "defaults":
            _defaults(x)
        if label not in named or label == "doc":
            continue
        if label in seen:
            raise CompileError(
                f"the named argument ({label} …) is given twice",
                x.pos,
                rules=("named-arguments-once",),
            )
        seen.add(label)
        n = len(x.items) - 1
        args = named[label].get("args")
        if args is None:
            if n != 1:
                _fail(f"({label} …) holds one value", x)
            continue
        least = sum(a["mult"] in ("", "+") for a in args)
        most = None if any(a["mult"] in ("*", "+") for a in args) else len(args)
        if n < least or most is not None and n > most:
            _fail(f"({label} {' '.join(a['name'] + a['mult'] for a in args)}) holds {n} values", x)


def _parameters(node: Form) -> None:
    """The arguments of a shape that is declared with a motif or a variant: each is (P X)."""
    for x in node.items[2:]:
        label = _label(x)
        if label == "defaults":
            _defaults(x)
        elif label is not None and label not in ("doc", "let", "foreach"):
            _one(x, label)


def _defaults(node: Form) -> None:
    """The items (A V) of a (defaults …), also in a let and in a foreach."""
    for x in node.items[1:]:
        label = _label(x)
        if label in ("let", "foreach"):
            _defaults(Form((node.items[0], *x.items[2 if label == "let" else 3 :]), x.pos))
        elif label is not None:
            _one(x, label)


def _one(x: Form, label: str) -> None:
    n = len(x.items) - 1
    if not 1 <= n <= SEVERAL.get(label, 1):
        _fail(f"({label} …) holds one value", x)

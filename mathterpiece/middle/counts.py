"""The number of parts that each form takes (Rules form-template, named-arguments-once and
constraints), checked on the resolved source before its types are."""

import itertools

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
    ".": (2, "(. X K)"),
}
# Where the body of each head that is no signature starts.
BODIES = {"motif": 3, "variant": 3, "animation": 3, "func": 3, "let": 2, "record": 2, "fn": 2}
# Where the parameters of each head that has them are.
PARAMETERS = {"motif": 2, "variant": 2, "animation": 2, "func": 2, "fn": 1}
# The arguments of (A V) that take more than one value, each with the most that it takes.
SEVERAL = {"dash": 2}


def check_counts(forms, decls: dict, arity: dict) -> None:
    """arity holds the least and the most positional arguments of each built-in function that has
    no signature, or whose signature repeats an argument."""
    for form in forms:
        _check(form, decls, arity)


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


def _check(node: Node, decls: dict, arity: dict, params: bool = False) -> None:
    """params: whether the node is a parameter (T N DEFAULT?), which only looks like a declaration
    when T is a type that is also a head."""
    if not isinstance(node, Form):
        for x in getattr(node, "items", ()):
            _check(x, decls, arity)
        return
    if node.items and not params:
        label = _label(node)
        if label == "move" and len(node.items) < 2:
            _fail("a move takes a target", node)
        built = len(node.items) > 1 and _label(node.items[1]) == "name"
        if label == "movement" and (_declares(node) or built) and len(node.items) < 3:
            _fail("a movement takes a target", node)
        if label == "term" and len(node.items) < 2:
            _fail("a term takes the name of a term of the formula", node)
        if label == "fn" and len(node.items) != 3:
            _fail("a fn is written (fn PARAMS BODY)", node)
        if label == "or?" and len(node.items) < 3:
            _fail("or? is written (or? X D)", node)
        if label in SPECIAL and len(node.items) - 1 != SPECIAL[label][0]:
            _fail(f"{label} is written {SPECIAL[label][1]}", node)
        kind = _head_kind(node)
        # (func[R] N PARAMS BODY) has its result type at its head.
        first = node.items[0]
        typed = _label(first) == "type-apply" and first.items[1] == Name(("func",))
        for x in node.items[3 if typed else BODIES.get(label, 1) :]:
            if isinstance(x, Form) and not x.items:
                _fail("() is an empty list of parameters or of bindings, and no value", x)
        # The prove step checks the arguments of a control and of a listener, by the rules of each.
        page = kind in CONTROLS or kind in LISTENER_HEADS
        if kind is not None and not page and (label is not None or _declares(node)):
            _named(node, _merged(kind)["named"])
        elif _is_instance(node, decls):
            _parameters(node)
        elif isinstance(first, Ref):
            _call(node, decls.get(first.decl), arity)
    for k, x in enumerate(node.items):
        decl = decls.get(x.decl) if isinstance(x, Ref) else None
        if decl is not None and decl.kind == "file" and not (k == 1 and _label(node) == "."):
            raise CompileError(
                f"{x.text} is a file: write {x.text}.NAME for a name in it",
                x.pos,
                rules=("import-puts-in",),
            )
        # (func[R] N DEFAULT) as a parameter has a default where a declaration has parameters.
        listed = isinstance(x, Form) and not params
        listed = listed and k == PARAMETERS.get(_label(node) or _typed_label(node))
        if listed:
            for y in x.items:
                _check(y, decls, arity, params=True)
        elif k == 1 and _label(node) == "is" and _label(x) == "fn" and isinstance(x.items[1], Form):
            # A built-in function in (is F T) is written as an fn that calls it with the arguments
            # of T. It is not in T when it takes others, and that is no error.
            if not all(isinstance(p, Def) for p in x.items[1].items):
                _check(x, decls, arity)
        else:
            _check(x, decls, arity)


def _typed_label(node: Form) -> str | None:
    """func for (func[R] N PARAMS BODY)."""
    head = node.items[0] if node.items else None
    if _label(head) == "type-apply" and head.items[1] == Name(("func",)):
        return "func"
    return None


def _call(node: Form, decl, arity: dict) -> None:
    """The arguments of a call of a built-in function or of a random function."""
    text = node.items[0].text
    if decl is not None and decl.kind == "colormap" and len(node.items) != 2:
        raise CompileError(
            "a colormap takes one number", node.pos, rules=("form-types", "colormaps")
        )
    if decl is None or decl.kind != "builtin" and decl.pos.line != 0:
        return
    sig = _merged(text) if text in SIGNATURES else {"named": {}, "positional": []}
    given = [x for x in node.items[1:] if _label(x) not in sig["named"]]
    _named(node, sig["named"])
    for x, y in itertools.pairwise(node.items[1:]):
        if _label(x) in sig["named"] and _label(y) not in sig["named"]:
            raise CompileError(
                "the positional arguments come before the named arguments",
                getattr(y, "pos", node.pos),
                rules=("named-arguments-first",),
            )
    least, most = arity.get(text, (None, None))
    if least is None and decl.kind == "builtin" and text in SIGNATURES:
        # A function with several signatures takes the arguments of any of them.
        slots = [
            [*s["positional"], *(x for name in s["like"] for x in _merged(name)["positional"])]
            for s in SIGNATURES[text]
        ]
        least = min(sum(x["mult"] in ("", "+") for x in s) for s in slots)
        many = any(x["mult"] in ("*", "+") for s in slots for x in s)
        most = 99 if many else max(len(s) for s in slots)
    if least is not None and not least <= len(given) <= max(most, 99 * (most >= 99)):
        words = (
            f"{least}"
            if least == most
            else f"{least} or more"
            if most >= 99
            else f"{least} to {most}"
        )
        raise CompileError(
            f"({text} …) takes {words} argument{'s' * (words != '1')}",
            node.pos,
            rules=("built-ins",),
        )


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
    seen: set = set()
    for x in node.items[1:]:
        label = _label(x)
        if label in seen and label not in ("let", "foreach"):
            raise CompileError(
                f"the default ({label} …) is given twice", x.pos, rules=("named-arguments-once",)
            )
        seen.add(label)
        if label in ("let", "foreach"):
            _defaults(Form((node.items[0], *x.items[2 if label == "let" else 3 :]), x.pos))
        elif label is not None:
            _one(x, label)


def _one(x: Form, label: str) -> None:
    n = len(x.items) - 1
    if not 1 <= n <= SEVERAL.get(label, 1):
        _fail(f"({label} …) holds one value", x)

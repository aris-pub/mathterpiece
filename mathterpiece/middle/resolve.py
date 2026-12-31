"""Name resolution, the second half of the rewrite step (Rule compile-steps): each use of a name in
the core forms is replaced by a Ref to the declaration or binding that it refers to, and each name
that a form declares or binds by a Def, by the rules of docs/spec/scope.md.

The heads, their positional arguments and their named arguments come from the signatures of the
spec (signatures.py). The forms that have no signature block are handled by hand below, from the
inventory of heads (docs/spec/heads.md)."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from difflib import get_close_matches
from functools import cache
from pathlib import Path

from mathterpiece.errors import CompileError, FileError
from mathterpiece.middle.rewrite import BUILTIN_TYPES, _walk
from mathterpiece.middle.signatures import SIGNATURES
from mathterpiece.nodes import NOPOS, Bar, Form, Name, Node, NoneLit, Pos, StrLit
from mathterpiece.parse import ParseError, parse

# The standard library of the spec (docs/spec/stdlib.md).
LIBRARY = Path(__file__).resolve().parents[1] / "stdlib"
# The names of the file rand, which has no .mtp file (Rule rand-module), and their kinds.
RAND_FILE = {
    "rand": "func",
    "rand-int": "func",
    "choice": "func",
    "shuffled": "func",
    "next-seed": "func",
    "seed": "variable",
    "dice-roll": "animation",
}
# The top-level forms that a file to import may hold (Rule import-file-holds): imports, let,
# foreach, and declarations of types, functions, records, seeds and variables that are not free.
IMPORTABLE_HEADS = frozenset(
    {
        "import",
        "let",
        "foreach",
        "doc",
        "type",
        "interface",
        "motif",
        "variant",
        "animation",
        "func",
        "colormap",
        "record",
        "font",
    }
)


@dataclass(frozen=True, slots=True)
class Ref:
    """A use of a name: decl is the key of what it refers to in the Resolved table."""

    text: str
    decl: int
    pos: Pos = field(default=NOPOS, compare=False)


@dataclass(frozen=True, slots=True)
class Def:
    """A name that a form declares or binds."""

    text: str
    decl: int
    pos: Pos = field(default=NOPOS, compare=False)


@dataclass
class Decl:
    key: int
    text: str
    # What the name is: a head such as "circle", "func" or "motif" for a declaration, "binding"
    # for a let, foreach, parameter or (as N) name, "import" for a name that an import makes
    # usable, and "builtin" for a built-in function or constant.
    kind: str
    pos: Pos = NOPOS


@dataclass
class Resolved:
    forms: tuple
    decls: dict[int, Decl]
    # The resolved forms of each imported file, in the order in which they were read, so that each
    # file comes after the files that it imports.
    imported: tuple = ()
    # The name of each imported file, in the same order.
    stems: tuple = ()
    # The names of the file rand, when the source imports it, with their keys.
    rand: dict = field(default_factory=dict)
    # The names that the resolve step left for the copies of a foreach to build, which are errors
    # when no copy builds them.
    left: tuple = ()
    # Those of them that are written through the scene, as s.k-1.
    through_scene: tuple = ()


# The keywords of Rule keywords (docs/spec/lexical.md).
# The heads of the conditions of a type (Rule constraints).
LIMITS = frozenset({">=", ">", "<=", "<", "length", "one-of"})
# The heads of the forms of the language that are expressions, and no named arguments.
EXPRESSION_HEADS = frozenset(
    """if let fn is as or? rec name type-of list-of point-of color-of move with-lag""".split()
)
KEYWORDS = frozenset(
    """scene formula record palette movement circle rect ellipse line triangle polyline polygon
    bezier arc ring text group row column parametric canvas readout display slider button play
    stepper toggle on-drag on-click on-release on-dragstart on-dragend on-enter on-leave
    on-pointermove on-show on-hide on-view on-ready on-live on-quiet func colormap type interface
    motif variant animation import let foreach exists-when term doc . name if when cond and or or?
    fn rec type-of as free const list-of color-of point-of collect move wait jump with-lag lag
    at-once in-order""".split()
)
OPERATORS = frozenset("+ - * / ^ < <= > >= = != not mod".split())
CONSTANTS = frozenset({"pi", "tau", "euler"})
BUILTIN_FUNCTIONS = (
    frozenset(
        head
        for head, sigs in SIGNATURES.items()
        if all(s["page"] == "builtins" for s in sigs) and head != "box-point"
    )
    | OPERATORS
    # Defined in Rule may-evaluate-to-none (docs/spec/evaluation.md), which has no signature block.
    | frozenset({"none?", "some?"})
)
# The names of the file rand, which Rule name-lookup names in its message.
RAND_NAMES = frozenset({"rand", "rand-int", "choice", "shuffled", "next-seed", "seed", "dice-roll"})
# The names of the standard library that have a signature. A source has them only through an
# import, unlike the other names with a signature.
LIBRARY_HEADS = frozenset(
    h for h, sigs in SIGNATURES.items() if all(s["page"] == "stdlib" for s in sigs)
)
# The kinds of declaration whose names hold no value that a writer may change.
NOT_CONTAINERS = frozenset(
    """builtin binding func colormap type interface motif variant animation""".split()
)
SHAPE_HEADS = frozenset(
    """circle rect ellipse line triangle polyline polygon bezier arc ring text group row
    column""".split()
)
VIEW_HEADS = frozenset({"canvas", "readout", "display"})
# The text of a declaration written with none in place of its name.
NO_NAME = "(none)"
NAME = re.compile(r"(?!(?:true|false|none)$)[A-Za-z][A-Za-z0-9-]*\??")


def _is_taken(text: str) -> bool:
    """Whether a name is one that no declaration takes (Rule declaration-names)."""
    words = (KEYWORDS, BUILTIN_TYPES, OPERATORS, ("concat", "fmt"))
    return any(text in w for w in words)


def is_name(text: str) -> bool:
    """Whether a declaration may take a text as its name (Rules name-characters and
    declaration-names)."""
    return NAME.fullmatch(text) is not None and not _is_taken(text)


TEMPLATE_KINDS = frozenset("func colormap motif variant animation type interface".split())
SCENE_ATTRIBUTES = frozenset(
    "background shift-x shift-y shift rotate scale-x scale-y doc name members".split()
)
LISTENER_HEADS = frozenset(
    h for h, sigs in SIGNATURES.items() if any("listener" in s["like"] for s in sigs)
) | frozenset({"on-view", "on-ready", "on-live", "on-quiet", "on-show", "on-hide"})
# The labels of all named arguments. A form with one of them as its head that names nothing else is
# an argument in the wrong place.
ARGUMENT_LABELS = frozenset(k for sigs in SIGNATURES.values() for s in sigs for k in s["named"])
# What other languages call some arguments.
OTHER_NAMES = {
    "radius": "r",
    "center": "pos",
    "centre": "pos",
    "position": "pos",
    "cx": "x",
    "cy": "y",
    "color": "fill",
    "colour": "fill",
    "thickness": "stroke-width",
}
# Forms whose body is a scope of its own (Rule scopes).
CONDITION_HEADS = frozenset({">=", ">", "<=", "<", "length", "one-of", "const"})
# (like positioned) stands for (x:real 0) (y:real 0) (docs/spec/scene.md).
EXTRA_LIKES = {"positioned": {"x": {"value": "real"}, "y": {"value": "real"}}}
# Named arguments that a rule states but no signature block lists.
EXTRA_NAMED: dict = {}


def resolve(
    forms: tuple[Node, ...],
    path: Path | None = None,
    library: Path = LIBRARY,
    hides: dict[tuple, Pos] | None = None,
    looked: Callable[[Path], None] | None = None,
    built: dict[tuple, tuple] | None = None,
) -> Resolved:
    """Each name of the core forms of a source resolved, by Rule name-lookup. path is the source's
    file, next to which its imports are looked for first (Rule compiler-reads-files). hides has the
    names that a declaration takes by a string and that mean something else around it, each with the
    place of the form whose body declares it, or the name of its file, as its key, and the place of
    the declaration, which the prove step found. looked is called with each place where an import is
    looked for, whether a file is there or not, before anything is read from it. built has the kind
    and the place of each motif and each variant whose name a string builds, which the prove step
    found, by its name and its file."""
    r = _Resolver(library)
    r.built = built or {}
    r.looked = looked
    r.hides = hides or {}
    out = r.file(forms, path)
    return Resolved(
        out,
        r.decls,
        tuple(r.imported),
        tuple(r.stems),
        r.files.get(Path("rand"), {}),
        tuple(r.left),
        tuple(r.through_scene),
    )


def _head(node: Node) -> str | None:
    if isinstance(node, Form) and node.items:
        first = node.items[0]
        if isinstance(first, Name) and len(first.parts) == 1 and isinstance(first.parts[0], str):
            return first.parts[0]
    return None


def _movement_form(node: Node) -> bool:
    """Whether a form is written as a movement: a move, a group of movements, or an if with a
    branch that is one (Rule the-types)."""
    if _head(node) == "if" and len(node.items) == 4:
        return _movement_form(node.items[2]) or _movement_form(node.items[3])
    return _head(node) in ("move", "jump", "wait", "with-lag", "in-order", "at-once")


def _guard_form(node: Node) -> bool:
    """Whether a form is written as a guard, or as a let or a foreach of guards (Rule
    writer-guards)."""
    if _head(node) in ("let", "foreach"):
        body = node.items[2 if _head(node) == "let" else 3 :]
        return bool(body) and all(map(_guard_form, body))
    return _head(node) in ("<", "<=", ">", ">=")


def of_files(hides: dict[tuple, Pos]) -> set[str]:
    """The names of hides that belong to the scope of a file."""
    return {text for text, within in hides if not isinstance(within, Pos)}


def _before(a: Pos, b: Pos) -> bool:
    """Whether a comes before b in one file."""
    return a.file == b.file and (a.line, a.col) < (b.line, b.col)


def _head_label(node: Node) -> str | None:
    """The label of a named argument, written as a name at the head of a form."""
    if isinstance(node, Form) and node.items and isinstance(node.items[0], Name):
        first = node.items[0]
        if len(first.parts) == 1 and isinstance(first.parts[0], str):
            return first.parts[0]
    return None


def _text(node: Node) -> str | None:
    if isinstance(node, Name) and len(node.parts) == 1 and isinstance(node.parts[0], str):
        return node.parts[0]
    return None


def _merged(head: str) -> dict:
    """The signature of a head, with each (like X) put in, and alternatives joined."""
    out: dict = {"positional": None, "named": {}}
    for sig in SIGNATURES.get(head, []):
        if sig["page"] == "overview" and len(SIGNATURES[head]) > 1:
            continue
        if out["positional"] is None or len(sig["positional"]) > len(out["positional"]):
            out["positional"] = list(sig["positional"])
        out["named"].update(sig["named"])
        for like in sig["like"]:
            if like in EXTRA_LIKES:
                out["named"].update(EXTRA_LIKES[like])
                continue
            inner = _merged(like)
            out["named"].update(inner["named"])
            out["positional"] = out["positional"] + [
                p for p in inner["positional"] if p not in out["positional"]
            ]
    if out["positional"] is None:
        out["positional"] = []
    out["named"].update(EXTRA_NAMED.get(head, {}))
    return out


def _is_condition(node: Node) -> bool:
    """Whether an item is a condition: (< c) is one, and (< a b) is a comparison, which takes two
    numbers. (const) marks a const variable, and (const X) is a value."""
    head = _head(node)
    if head == "const":
        return len(node.items) == 1
    return head in CONDITION_HEADS and (head not in (">=", ">", "<=", "<") or len(node.items) == 2)


def _const_apart(items: tuple) -> tuple:
    """The items of a variable with its const@X as X and (const). The rewrite step does this for
    each type that it knows, and it does not know the types of another file (Rule const-value)."""
    at = next((k for k, x in enumerate(items) if not _is_condition(x)), None)
    done = any(_head(x) == "const" and len(x.items) == 1 for x in items)
    if at is None or done or _head(items[at]) != "const" or len(items[at].items) != 2:
        return items
    mark = Form((items[at].items[0],), items[at].pos)
    return (*items[:at], items[at].items[1], *items[at + 1 :], mark)


def _holds_conditions(node: Node) -> bool:
    """Whether an item of a declaration is a condition, a let or a foreach of conditions, or the
    docstring."""
    if _head(node) in ("let", "foreach"):
        return all(_is_condition(x) for x in _let_foreach_items((node,)))
    return _is_condition(node) or _head(node) == "doc"


def _let_foreach_items(items):
    """The items of a body, with those of each let and foreach in it, at any depth."""
    for x in items:
        if _head(x) == "let" and isinstance(x, Form) and len(x.items) > 2:
            yield from _let_foreach_items(x.items[2:])
        elif _head(x) == "foreach" and isinstance(x, Form) and len(x.items) > 3:
            yield from _let_foreach_items(x.items[3:])
        else:
            yield x


def _unwrapped(item: Node, let: Form) -> list[Node]:
    """The items (A V) that a let of a (defaults …) holds, each with the let around its V."""
    if _head(item) == "let":
        return [q for y in item.items[2:] for p in _unwrapped(y, item) for q in _unwrapped(p, let)]
    if not isinstance(item, Form) or len(item.items) != 2:
        return [item]
    value = Form((*let.items[:2], item.items[1]), let.pos)
    return [Form((item.items[0], value), item.pos)]


def _with_defaults(group: Form) -> Form:
    """A movement group in which each member written (move V (from F) ...) has the duration and the
    ease of the (defaults ...) of the group, when it has none of its own (Rule movement-defaults).
    The rewrite step made such a member a group of a jump and a move, which the defaults do not
    reach. They are put in once names are resolved, so that a name in them means the same."""
    given = [
        d
        for x in group.items[1:]
        if _head(x) == "defaults"
        for d in x.items[1:]
        if _head(d) in ("duration", "ease")
    ]

    def member(x: Node) -> Node:
        first = {"if": 2, "let": 2, "foreach": 3}.get(_head(x) or "")
        if first is not None:
            return Form((*x.items[:first], *(member(y) for y in x.items[first:])), x.pos)
        moves = [y for y in x.items[1:] if _head(y) == "move"] if _head(x) == "with-lag" else []
        # The two movements of a from have the place of the form that the rewrite step took apart.
        if len(moves) != 2 or any(y.pos != x.pos for y in moves):
            return x
        own = {_head(a) for a in moves[1].items[1:]}
        put = [d for d in given if _head(d) not in own]
        moved = Form((*moves[1].items, *put), moves[1].pos)
        return Form(tuple(moved if y is moves[1] else y for y in x.items), x.pos)

    if not given:
        return group
    return Form((group.items[0], *(member(x) for x in group.items[1:])), group.pos)


class _Scope:
    """A scope of Rule scopes. A let or foreach scope holds only its own bindings: the declarations
    in its items go to the body scope around it."""

    def __init__(
        self,
        parent: _Scope | None,
        resolver: _Resolver,
        *,
        body: bool = True,
        at: Pos | None = None,
    ):
        self.parent = parent
        self.r = resolver
        # The place of the form whose body the scope belongs to, where the body may hold a
        # declaration whose name is built from a string.
        self.at = at
        self.names: dict[str, int] = {}
        self.body: _Scope = self if body or parent is None else parent.body
        self.file: _Scope = self if parent is None else parent.file

    def add(self, text: str, kind: str, pos: Pos) -> Def:
        if _is_taken(text):
            raise CompileError(
                f"{text!r} is a keyword or a built-in type and names nothing else",
                pos,
                rules=("declaration-names",),
            )
        if text in self.names:
            raise CompileError(
                f"{text!r} is declared twice in one scope",
                pos,
                rules=("one-declaration-per-scope",),
            )
        key = self.r.new(text, kind, pos)
        self.names[text] = key
        return Def(text, key, pos)

    def alias(self, text: str, key: int, pos: Pos) -> Def:
        """A name that an import makes usable, for the declaration of another file."""
        if text in self.names:
            raise CompileError(
                f"{text!r} is declared twice in one scope",
                pos,
                rules=("one-declaration-per-scope",),
            )
        self.names[text] = key
        return Def(text, key, pos)

    def lookup(self, text: str, pos: Pos) -> Ref | Name:
        scope: _Scope | None = self
        while scope is not None:
            if text in scope.names:
                key = scope.names[text]
                if key in self.r.open and self.r.decls[key].kind not in (
                    "func",
                    *SHAPE_HEADS,
                    "instance",
                    "motif",
                    "scene",
                ):
                    raise CompileError(f"{text!r} reads itself", pos, rules=("self-reference",))
                if key in self.r.built_imports:
                    return self.r.left_name(self.r.built_imports[key], pos)
                return Ref(text, key, pos)
            if scope.at is not None or scope.parent is None:
                built = self.r.hides.get((text, scope.at or pos.file))
                if built is not None and _before(built, pos):
                    # A declaration whose name is built from a string hides a name of a scope
                    # around it, or a built-in function or constant, from there on (Rule
                    # name-lookup).
                    return self.r.left_name(text, pos)
            scope = scope.parent
        if text in BUILTIN_FUNCTIONS or text in CONSTANTS or text in ("concat", "fmt"):
            return Ref(text, self.r.builtin(text), pos)
        if text in RAND_NAMES:
            raise CompileError(
                f"{text} comes from the standard library: (import rand {text})",
                pos,
                rules=("name-lookup",),
            )
        if self.r.built_names:
            # A name built from a string, (name S), is known only once S is: the prove step
            # resolves the names that may be among them (docs/spec/scope.md).
            return self.r.left_name(text, pos)
        message = f"no declaration of {text!r} comes before this use"
        file = _library_names(self.r.library).get(text)
        if file is not None:
            message += f", and the standard library has one: (import {file} {text})"
        raise CompileError(message, pos, rules=("declare-before-use",))


@cache
def _library_names(library: Path) -> dict[str, str]:
    """The file of each name that the standard library declares."""
    return {
        name: path.stem
        for path in sorted(library.glob("*.mtp"))
        for form in parse(path.read_text(encoding="utf-8"), path.stem)
        if _head(form) != "import" and (name := _text(form.items[1])) is not None
    }


# The number of arguments of each argument that is a function, by the function that takes it and the
# place of the argument, and by the label of a named argument.
FUNCTION_ARGUMENTS = {
    (f, k): slot["type"].count(" ")
    for f in BUILTIN_FUNCTIONS
    for sig in SIGNATURES.get(f, ())
    for k, slot in enumerate(sig["positional"])
    if slot["type"].startswith("func[")
}
FUNCTION_LABELS = {"key": 1, "ease": 1, "path": 3}


# The kinds of declaration whose name is, or may be, the name of a type.
TYPE_KINDS = frozenset({"type", "interface", "motif", "variant", "animation", "import", "file"})
# The heads whose second item is a name (Rule declared-names).
NAMED_HEADS = frozenset(
    """func colormap motif variant animation type interface record scene formula font movement
    canvas readout display slider range-slider dial number-field text-field toggle select
    multi-select button play stepper""".split()
)


class _Resolver:
    def __init__(self, library: Path = LIBRARY):
        self.library = library
        self.looked: Callable[[Path], None] | None = None
        # Each file read so far, by its path on disk: the names that it makes usable.
        self.files: dict[Path, dict[str, int]] = {}
        self.file_names: dict[str, Path] = {}
        self.reading: list[Path] = []
        self.path: Path | None = None
        # The names of a file imported whole, by the key of the name of the file.
        self.exports: dict[int, dict[str, int]] = {}
        # The files that declare names built from strings, whose names are known only after the
        # expand step.
        self.built_files: set[Path] = set()
        self.built_exports: set[int] = set()
        # The names imported from such a file by (import F N), as F.N, by their keys.
        self.built_imports: dict[int, str] = {}
        # The kinds of the declarations of such a file, by the name of the file.
        self.built_kinds: dict[str, dict[str, str]] = {}
        self.imported: list[tuple] = []
        self.stems: list[str] = []
        self.decls: dict[int, Decl] = {}
        # Each declaration resolved so far, by the key of its name, for (like …) to copy.
        self.declared: dict[int, Form] = {}
        # The motif or variant of each shape declared with one, by the key of the shape's name.
        self.instance_of: dict[int, int | str] = {}
        # The seeds (free variables of type rand-seed), the types declared as rand-seed, and
        # whether the file rand is imported, directly or not (Rule default-seed).
        self.seeds: set[int] = set()
        self.seed_typed: set[int] = set()
        self.seed_params: set[int] = set()
        # Those of functions, which hold the value of a seed and are no seed of a random call.
        self.seed_values: set[int] = set()
        self.seed_types: set[int] = set()
        # The places of the parameters of type rand-seed of each animation, by its key.
        self.seed_places: dict[int, list[int]] = {}
        # The number of arguments of each type, parameter and variable that is a function, by the
        # key of its name, and of each parameter of a function or a template that is one.
        self.arities: dict[int, int] = {}
        self.param_arities: dict[int, list[tuple[str, int | None]]] = {}
        self.rand_imported = False
        self.builtins: dict[str, int] = {}
        self.open: set[int] = set()
        # Whether a declaration so far takes its name from a string, by (name S) or as a term of a
        # formula whose string is not known before the fold step.
        self.built_names = False
        self.hides: dict[tuple, Pos] = {}
        self.built: dict[tuple, tuple] = {}
        # The keys of the names that the scene declares, and whether its body is being resolved.
        self.in_scene: set[int] = set()
        self.before_scene: set[int] = set()
        # The names left for the prove step that are written through the scene, as s.k-1.
        self.through_scene: list = []
        self.scene = False
        self.left: list = []

    def file(self, forms: tuple[Node, ...], path: Path | None) -> tuple:
        """The forms of one file resolved in a file scope of its own (Rule import-files)."""
        outer = (self.path, self.built_names)
        self.path, self.built_names = path, False
        scope = _Scope(None, self)
        out = tuple(self.item(f, scope) for f in forms)
        out = self.with_default_seeds(out, scope)
        self.last_built = self.built_names
        self.path, self.built_names = outer
        self.last_scope = scope
        return out

    def seed_through_file(self, node: Node) -> bool:
        """Whether node reads a seed through the name of an imported file, as rand.seed."""
        if not (
            isinstance(node, Form)
            and _head(node) == "."
            and len(node.items) == 3
            and isinstance(node.items[1], Ref)
            and isinstance(node.items[2], StrLit)
        ):
            return False
        names = self.exports.get(node.items[1].decl, {})
        return names.get(node.items[2].value) in self.seeds

    def with_default_seeds(self, forms: tuple, scope: _Scope) -> tuple:
        """Each call of a random function with no (seed …), and each (dice-roll) with no argument,
        given the default seed of the file (Rule default-seed)."""
        rand = self.files.get(Path("rand"), {})
        takers = {rand[n] for n in ("rand", "rand-int", "choice", "shuffled") if n in rand}
        roll = rand.get("dice-roll")
        if not takers:
            return forms
        seeds = {k for k in scope.names.values() if k in self.seeds}
        for k in scope.names.values():
            if k in self.exports and rand.get("seed") in self.exports[k].values():
                seeds.add(rand["seed"])
        default = None
        typed = any(k in self.seed_typed for k in scope.names.values())
        if len(seeds) == 1:
            default = next(iter(seeds))
        elif not seeds and not typed and self.rand_imported:
            # A const variable of type rand-seed is no seed, but the names of the file still
            # refer to it, so the seed of the file rand is not the default either.
            default = rand["seed"]

        called = takers | {rand["next-seed"]}

        def random_function(node) -> str | None:
            """The name of the random function to which a node refers, also as rand.N."""
            if isinstance(node, Ref) and node.decl in called:
                return node.text
            if _head_label(node) == "." and len(node.items) == 3:
                whole, part = node.items[1:]
                if isinstance(whole, Ref) and whole.decl in self.exports:
                    key = self.exports[whole.decl].get(getattr(part, "value", None))
                    if key in called:
                        return part.value
            return None

        def fix(node, head=False):
            text = None if head else random_function(node)
            if text is not None:
                raise CompileError(
                    f"{text} is only called, as ({text} …)", node.pos, rules=("random-calls",)
                )
            if self.seed_through_file(node):
                # rand.seed: the file rand has no .mtp file, so its seed is referred to directly.
                key = self.exports[node.items[1].decl][node.items[2].value]
                return Ref(node.items[2].value, key, node.pos)
            if isinstance(node, Form) and node.items:
                items = tuple(fix(x, k == 0) for k, x in enumerate(node.items))
                first = items[0]
                needs = (
                    isinstance(first, Ref)
                    and first.decl in takers
                    and not any(_head_label(x) == "seed" for x in items[1:])
                ) or (isinstance(first, Ref) and first.decl == roll and len(items) == 1)
                given = None
                if isinstance(first, Ref) and first.decl == roll and len(items) == 2:
                    given = items[1]
                elif isinstance(first, Ref) and (
                    first.decl in takers or first.decl == rand.get("next-seed")
                ):
                    named = [x for x in items[1:] if _head_label(x) == "seed"]
                    given = named[0].items[1] if named and len(named[0].items) == 2 else None
                    if first.decl == rand.get("next-seed") and len(items) == 2:
                        given = items[1]
                if given is not None and not (
                    isinstance(given, Ref)
                    and (given.decl in self.seeds or given.decl in self.seed_params)
                    and not (first.decl in takers and given.decl in self.seed_values)
                    or self.seed_through_file(given)
                ):
                    raise CompileError(
                        "a seed is a free variable of type rand-seed (Rule seed-variable)",
                        given.pos,
                        rules=("seed-variable",),
                    )
                if needs:
                    if default is None:
                        raise CompileError(
                            "this random call has no (seed …), and the file has no default seed",
                            node.pos,
                            rules=("default-seed",),
                        )
                    seed_decl = self.decls[default]
                    if seed_decl.pos is not NOPOS and _before(node.pos, seed_decl.pos):
                        raise CompileError(
                            f"the default seed {seed_decl.text!r} is declared after this call",
                            node.pos,
                            rules=("declare-before-use",),
                        )
                    seed = Ref(seed_decl.text, default, node.pos)
                    if first.decl == roll:
                        return Form((*items, seed), node.pos)
                    return Form(
                        (*items, Form((Name(("seed",), node.pos), seed), node.pos)), node.pos
                    )
                return Form(items, node.pos)
            return node

        return tuple(fix(f) for f in forms)

    def exported(self, path: Path, pos: Pos) -> dict[str, int]:
        """The names of the file at path, read and resolved once (Rule import-same-file)."""
        real = path.resolve()
        if real in self.files:
            return self.files[real]
        if real in self.reading:
            raise CompileError(
                f"{path.name} imports itself, through the files it imports",
                pos,
                rules=("import-same-file",),
            )
        seen = self.file_names.get(path.name)
        if seen is not None and seen != real:
            raise CompileError(
                f"two different files named {path.name} are imported",
                pos,
                rules=("import-same-file",),
            )
        self.file_names[path.name] = real
        self.reading.append(real)
        stem = path.stem
        try:
            forms = parse(real.read_text(encoding="utf-8"), stem)
        except ParseError as e:
            raise CompileError(f"{path.name}: {e.msg}", e.pos, rules=("import-files",)) from e
        except UnicodeDecodeError as e:
            raise CompileError(
                f"{path.name} is not a text in UTF-8", pos, rules=("source-text",)
            ) from e
        except OSError as e:
            raise FileError(path, "read", e) from e
        from mathterpiece.middle.rewrite import rewrite

        forms = rewrite(forms, of_files(self.hides))
        for f in forms:
            if not self.importable(f):
                raise CompileError(
                    f"{path.name} holds a form that a file to import may not hold",
                    f.pos,
                    rules=("import-file-holds",),
                )
        self.imported.append(self.file(forms, real))
        self.stems.append(stem)
        scope = self.last_scope
        if self.last_built:
            self.built_files.add(real)
        self.reading.pop()
        names = {t: k for t, k in scope.names.items() if self.decls[k].kind != "file"}
        self.files[real] = names
        return names

    def left_name(self, text: str, pos: Pos) -> Name:
        """A name that the prove step looks up among those built from values."""
        left = Name((text,), pos)
        self.left.append(left)
        return left

    def importable(self, form: Node) -> bool:
        """Whether a file to import may hold a form, by its head (Rule import-file-holds)."""
        head = _head(form)
        if head in ("let", "foreach") and isinstance(form, Form) and len(form.items) > 2:
            # The items of a let or foreach in a file to import are held to the same rule.
            return all(self.importable(x) for x in form.items[2 if head == "let" else 3 :])
        if head in IMPORTABLE_HEADS:
            return True
        if head in KEYWORDS or head in VIEW_HEADS or head in SIGNATURES:
            return False
        # A variable or a function, whose type may be declared in the file. The prove step refuses
        # every other form with such a head, and a variable that is free, since whether one is
        # depends on what its value reads.
        if not isinstance(form, Form) or not form.items:
            return False
        declared = head is not None and head not in BUILTIN_FUNCTIONS and head not in OPERATORS
        through_file = _head(form.items[0]) == "."
        return declared or through_file or self.is_type(form.items[0], None)

    def find(self, name: str, pos: Pos) -> Path | None:
        """The file name.mtp, next to the importing file and then in the standard library, found
        only when its name matches character for character (Rule import-file-name)."""
        folders = ([self.path.parent] if self.path is not None else []) + [self.library]
        for folder in folders:
            if self.looked is not None:
                self.looked(folder / f"{name}.mtp")
            try:
                entries = os.listdir(folder)
            except OSError:
                continue
            if f"{name}.mtp" in entries:
                return folder / f"{name}.mtp"
        return None

    def new(self, text: str, kind: str, pos: Pos) -> int:
        key = len(self.decls) + 1
        self.decls[key] = Decl(key, text, kind, pos)
        return key

    def builtin(self, text: str) -> int:
        if text not in self.builtins:
            self.builtins[text] = self.new(text, "builtin", NOPOS)
        return self.builtins[text]

    def kind_of(self, node: Node, scope: _Scope) -> str | None:
        """The kind of the declaration that a name refers to, without failing when it has none."""
        if _head(node) == "." and len(node.items) == 3 and isinstance(node.items[2], StrLit):
            # A name through a file, as lib.small.
            file = self.kind_key(node.items[1], scope)
            if file in self.exports and node.items[2].value in self.exports[file]:
                return self.decls[self.exports[file][node.items[2].value]].kind
            if file in self.built_exports:
                return self.built_kind(f"{self.decls[file].text}.{node.items[2].value}")
            return None
        text = _text(node)
        s: _Scope | None = scope
        while text is not None and s is not None:
            if text in s.names:
                key = s.names[text]
                if key in self.built_imports:
                    return self.built_kind(self.built_imports[key])
                return self.decls[key].kind
            s = s.parent
        kind, pos = self.built.get((text, getattr(node, "pos", NOPOS).file), (None, None))
        return kind if pos is not None and _before(pos, node.pos) else None

    def built_kind(self, name: str) -> str | None:
        """The kind of the declaration N of an imported file F, for a name F.N that F builds from a
        string, which only the prove step of F finds."""
        from mathterpiece.middle.compile import proved

        stem, text = name.split(".", 1)
        if stem not in self.built_kinds:
            path = self.file_names[f"{stem}.mtp"]
            _, p = proved(parse(path.read_text(encoding="utf-8"), stem), path)
            self.built_kinds[stem] = {
                t: p.decls[entries[0][0]].kind for t, entries in p.name_scopes[0].items() if entries
            }
        return self.built_kinds[stem].get(text)

    def kind_key(self, node: Node, scope: _Scope) -> int | None:
        text = _text(node)
        s: _Scope | None = scope
        while text is not None and s is not None:
            if text in s.names:
                return s.names[text]
            s = s.parent
        return None

    # Items of bodies: declarations, let, foreach, exists-when and the rest.

    def item(self, node: Node, scope: _Scope) -> Node:
        if not isinstance(node, Form) or not node.items:
            return self.expr(node, scope)
        head = _head(node)
        first = node.items[0]
        self.no_none_head(node)
        if (
            _head(first) == "type-apply"
            and len(first.items) < 3
            or (_head(first) == "." and len(first.items) != 3)
        ):
            raise CompileError(
                "a type is written T[…], and a part (. X K)", node.pos, rules=("form-template",)
            )
        if head in RAND_NAMES:
            # A call of a random function, which the file rand gives, is an expression.
            return self.expr(node, scope)
        if len(node.items) < 2 and (head in NAMED_HEADS or head in SHAPE_HEADS):
            raise CompileError(
                f"a {head} takes a name, or none for no name", node.pos, rules=("declared-names",)
            )
        if head == "scene" and not self.scene:
            self.scene, before = True, set(scope.file.names.values())
            self.before_scene = before
            try:
                return self.item(node, scope)
            finally:
                self.scene = False
                self.in_scene |= set(scope.file.names.values()) - before
        if head == "import":
            return self.import_(node, scope)
        if head == "let":
            return self.let(node, scope, self.item)
        if head == "foreach":
            return self.foreach(node, scope, self.item)
        if head in ("exists-when", "doc", "opt"):
            return Form((first, *(self.expr(x, scope) for x in node.items[1:])), node.pos)
        if (
            head in ("func", "colormap")
            or _head(first) == "type-apply"
            and _text(first.items[1]) == "func"
        ):
            return self.function(node, scope)
        if head in ("motif", "variant", "animation"):
            return self.template(node, scope, head)
        if head == "type":
            return self.type_decl(node, scope)
        if head == "interface":
            return self.interface(node, scope)
        if head in ("record", "rec"):
            return self.record(node, scope)
        if head in VIEW_HEADS:
            return self.view(node, scope, head)
        if head not in SHAPE_HEADS and self.kind_of(first, scope) in ("motif", "variant"):
            # A motif of the standard library, as measure, has a signature on its page, but a
            # shape declared with it is a shape declared with a motif.
            return self.instance(node, scope, self.kind_of(first, scope))
        if (head in SIGNATURES and head not in LIBRARY_HEADS) or head in SHAPE_HEADS:
            return self.signed(node, scope, head)
        # Only a variable written with const@X ends with (const), also one whose type takes its
        # name from a string.
        marked = any(_head(x) == "const" and len(x.items) == 1 for x in node.items[2:])
        if self.is_type(first, scope) or marked:
            return self.variable_or_shape(node, scope)
        kind = self.kind_of(first, scope)
        if kind in ("motif", "variant"):
            return self.instance(node, scope, kind)
        if kind == "instance":
            raise CompileError(
                f"{_text(first)!r} is a shape, not a motif or a variant",
                node.pos,
                rules=("motif-shapes",),
            )
        if _head(first) == "." and self.kind_of(first.items[1], scope) == "file":
            # A motif or a variant of an imported file, written through the file's name.
            return self.instance(node, scope, "import")
        return self.expr(node, scope)

    def define(self, node: Node, scope: _Scope, kind: str) -> Node:
        """The name of a declaration: a Def, none for a declaration with no name, or (name S)."""
        if isinstance(node, NoneLit):
            if kind in TEMPLATE_KINDS:
                # Nothing can name it, and its body is checked as any other (Rule declared-names).
                return Def(NO_NAME, self.new(NO_NAME, kind, node.pos), node.pos)
            return node
        if _head(node) == "name":
            self.built_names = True
            return Form((node.items[0], *(self.expr(x, scope) for x in node.items[1:])), node.pos)
        text = _text(node)
        if text is None:
            raise CompileError(
                "expected the name of the declaration here",
                getattr(node, "pos", NOPOS),
                rules=("declared-names",),
            )
        target = scope.body
        # A shape of the scene is not declared at the top level.
        top = {t for t, key in target.file.names.items() if key not in self.in_scene}
        if getattr(target, "motif", False) and text in top:
            raise CompileError(
                f"{text!r} is declared at the top level of the file, so a motif may not declare it",
                node.pos,
                rules=("motif-names-hide-nothing",),
            )
        return target.add(text, kind, node.pos)

    def let(self, node: Form, scope: _Scope, then) -> Form:
        if len(node.items) < 2 or not isinstance(node.items[1], Form):
            raise CompileError("a let takes a list of (NAME VALUE)", node.pos, rules=("forms",))
        inner = _Scope(scope, self, body=False)
        pairs = []
        for x in _let_foreach_items(node.items[2:]):
            if _head(x) == "import":
                raise CompileError(
                    "an import is written at the top level, and not in a let",
                    x.pos,
                    rules=("import-form",),
                )
        for pair in node.items[1].items:
            if not (isinstance(pair, Form) and len(pair.items) == 2 and _text(pair.items[0])):
                raise CompileError(
                    "each binding of a let is (NAME VALUE)", pair.pos, rules=("forms",)
                )
            value = self.expr(pair.items[1], inner)
            pairs.append(
                Form(
                    (inner.add(_text(pair.items[0]), "binding", pair.items[0].pos), value), pair.pos
                )
            )
        body = [then(x, inner) for x in node.items[2:]]
        return Form((node.items[0], Form(tuple(pairs), node.items[1].pos), *body), node.pos)

    def foreach(self, node: Form, scope: _Scope, then) -> Form:
        if len(node.items) < 3 or not _text(node.items[1]):
            raise CompileError(
                "a foreach takes a name and a list or a count", node.pos, rules=("foreach-count",)
            )
        for x in _let_foreach_items(node.items[3:]):
            head = x.items[0] if isinstance(x, Form) and x.items else None
            if _head(head) == "type-apply":
                # func[R] is a func with its result type.
                head = head.items[1]
            if _text(head) in ("scene", "motif", "func"):
                # Rule body-let-foreach: a foreach holds no scene, motif or function.
                raise CompileError(
                    "a foreach holds no scene, motif or function",
                    x.pos,
                    rules=("body-let-foreach",),
                )
        over = self.expr(node.items[2], scope)
        inner = _Scope(scope, self, body=False)
        name = inner.add(_text(node.items[1]), "binding", node.items[1].pos)
        body = [then(x, inner) for x in node.items[3:]]
        return Form((node.items[0], name, over, *body), node.pos)

    def import_(self, node: Form, scope: _Scope) -> Form:
        if (
            len(node.items) < 2
            or not _text(node.items[1])
            or not all(_text(n) for n in node.items[2:])
        ):
            raise CompileError("import is (import file name…)", node.pos, rules=("import-form",))
        file = _text(node.items[1])
        path = self.find(file, node.pos)
        built = False
        if path is not None:
            exported = self.exported(path, node.pos)
            built = path.resolve() in self.built_files
        elif file == "rand":
            exported = self.rand_file()
        else:
            where = self.path.name if self.path is not None else "the source"
            raise CompileError(
                f"no {file}.mtp next to {where} or in the standard library",
                node.items[1].pos,
                rules=("import-files",),
            )
        names = node.items[2:]
        if not names:
            name = scope.add(file, "file", node.items[1].pos)
            self.exports[name.decl] = exported
            if built:
                # The file may declare more names with (name S): the prove step checks them.
                self.built_exports.add(name.decl)
            return Form((node.items[0], name), node.pos)
        out = []
        for n in names:
            text = _text(n)
            if text in exported:
                out.append(scope.alias(text, exported[text], n.pos))
            elif built:
                # The file may declare this name with (name S): the prove step checks it.
                out.append(scope.add(text, "import", n.pos))
                self.built_imports[out[-1].decl] = f"{file}.{text}"
            else:
                raise CompileError(
                    f"{file}.mtp has no name {text!r}", n.pos, rules=("import-declares-names",)
                )
        return Form((node.items[0], node.items[1], *out), node.pos)

    def rand_file(self) -> dict[str, int]:
        self.rand_imported = True
        if "rand" not in self.file_names:
            self.file_names["rand"] = Path("rand")
            self.files[Path("rand")] = {t: self.new(t, k, NOPOS) for t, k in RAND_FILE.items()}
            self.seeds.add(self.files[Path("rand")]["seed"])
        return self.files[Path("rand")]

    def params(self, node: Node, outer: _Scope, inner: _Scope, bare: bool = False) -> Node:
        """A list of parameters (T N DEFAULT?). The types and defaults are read in the scope
        around the form, so a default never reads another parameter. bare is true for a fn, whose
        parameters may be bare names."""
        if not isinstance(node, Form):
            raise CompileError(
                "expected a list of parameters", getattr(node, "pos", NOPOS), rules=("parameters",)
            )
        out = []
        for p in node.items:
            if _text(p) and not bare:
                raise CompileError(
                    "each parameter is (TYPE NAME DEFAULT?)", p.pos, rules=("parameters",)
                )
            if _text(p):
                out.append(inner.add(_text(p), "binding", p.pos))
                continue
            if not (isinstance(p, Form) and len(p.items) >= 2 and _text(p.items[1])):
                raise CompileError(
                    "each parameter is (TYPE NAME DEFAULT?)", p.pos, rules=("parameters",)
                )
            type_ = self.type_(p.items[0], outer)
            if isinstance(type_, NoneLit):
                raise CompileError(
                    "none is the type of an expression only: write T|none",
                    p.pos,
                    rules=("the-types",),
                )
            arity = self.arity(type_)
            default = self.values(p.items[2:], outer)
            default = [self.as_function(x, arity, outer) for x in default]
            name = inner.add(_text(p.items[1]), "binding", p.items[1].pos)
            if (
                _text(p.items[0]) == "rand-seed"
                or isinstance(type_, Ref)
                and type_.decl in self.seed_types
            ):
                # A parameter of type rand-seed stands for the seed that is its argument (Rule
                # seed-parameters).
                self.seed_params.add(name.decl)
                self.seed_values.add(name.decl)
            # The conditions written after the name are conditions of the type.
            limits = [x for x in default if _is_condition(x) and _head(x) in LIMITS]
            if limits:
                type_ = Form((type_, *limits), p.pos)
            rest = [x for x in default if all(x is not y for y in limits)]
            out.append(Form((type_, name, *rest), p.pos))
        return Form(tuple(out), node.pos)

    def arity(self, type_: Node) -> int | None:
        """The number of arguments of the functions of a type, or None for any other type."""
        if _text(type_) in ("ease", "curve", "colormap"):
            return 1
        if isinstance(type_, Ref):
            return self.arities.get(type_.decl)
        if _head(type_) == "type-apply" and _text(type_.items[1]) == "func":
            return len(type_.items) - 3
        if _head(type_) == "type-union":
            return next((n for t in type_.items[1:] if (n := self.arity(t)) is not None), None)
        return None

    def keep_arities(self, name: Node, params: Node) -> None:
        if isinstance(name, Def) and isinstance(params, Form):
            self.param_arities[name.decl] = [
                (p.items[1].text, self.arity(p.items[0])) if isinstance(p, Form) else (p.text, None)
                for p in params.items
            ]

    def as_function(self, node: Node, arity: int | None, scope: _Scope) -> Node:
        """A built-in function f named as a value, where a function of arity arguments is expected,
        as (fn a b (f a b)), so that the prove step finds its type from its arguments."""
        if arity is None:
            return node
        if isinstance(node, Ref):
            builtin = self.decls[node.decl].kind == "builtin" and node.text in BUILTIN_FUNCTIONS
            if not builtin or node.text in RAND_NAMES:
                return node
            inner = _Scope(scope, self)
            params = [inner.add(f"x{k + 1}", "binding", node.pos) for k in range(arity)]
            call = Form((node, *(Ref(p.text, p.decl, node.pos) for p in params)), node.pos)
            return Form((Name(("fn",), node.pos), Form(tuple(params), node.pos), call), node.pos)
        head = _head(node)
        if head in ("free", "const") and len(node.items) == 2 or head == "let":
            last = self.as_function(node.items[-1], arity, scope)
            return Form((*node.items[:-1], last), node.pos)
        if head == "if" and len(node.items) == 4:
            branches = (self.as_function(x, arity, scope) for x in node.items[2:])
            return Form((*node.items[:2], *branches), node.pos)
        return node

    def function(self, node: Form, scope: _Scope) -> Form:
        head = node.items[0]
        kind = "colormap" if _head(node) == "colormap" else "func"
        if kind == "colormap":
            name = self.define(node.items[1], scope, kind)
            items = [self.named_or_expr(x, scope, {"positions", "doc"}) for x in node.items[2:]]
            return Form((head, name, *items), node.pos)
        if len(node.items) < 4:
            raise CompileError(
                "a func takes a name, parameters and a body", node.pos, rules=("functions",)
            )
        head = head if isinstance(head, Name) else self.type_(head, scope)
        name = self.define(node.items[1], scope, kind)
        if isinstance(name, Def):
            self.open.add(name.decl)
        body = _Scope(scope, self)
        if isinstance(name, Def):
            for p in node.items[2].items if isinstance(node.items[2], Form) else ():
                for x in _walk(Form(p.items[2:], p.pos)) if isinstance(p, Form) else ():
                    if _text(x) == name.text:
                        raise CompileError(
                            f"the default of a parameter of {name.text} does not read it",
                            p.pos,
                            rules=("declare-before-use",),
                        )
        params = self.params(node.items[2], scope, body)
        self.keep_arities(name, params)
        if not any(_head(x) != "doc" for x in node.items[3:]):
            raise CompileError(
                "a func takes a name, parameters and a body", node.pos, rules=("functions",)
            )
        rest = [
            self.expr(x, body) if _head(x) != "doc" else self.item(x, scope) for x in node.items[3:]
        ]
        if isinstance(name, Def):
            self.open.discard(name.decl)
        return Form((head, name, params, *rest), node.pos)

    def template(self, node: Form, scope: _Scope, head: str) -> Form:
        """A motif, a variant or an animation: a name, parameters and a body."""
        if len(node.items) < 3:
            raise CompileError(
                f"a {head} takes a name, parameters and a body", node.pos, rules=("form-template",)
            )
        name = self.define(node.items[1], scope, head)
        body = _Scope(scope, self, at=node.pos)
        body.motif = head in ("motif", "variant")
        params = self.params(node.items[2], scope, body)
        self.no_own_type(name, params.items)
        self.keep_arities(name, params)
        if head == "animation":
            self.seed_values -= {p.items[1].decl for p in params.items if isinstance(p, Form)}
        else:
            # Only an animation stands for its parameter's argument, a seed: a parameter of a motif
            # is an attribute of the shape (Rule seed-variable).
            self.seed_params -= {p.items[1].decl for p in params.items if isinstance(p, Form)}
        if head == "animation" and isinstance(name, Def):
            self.seed_places[name.decl] = [
                k
                for k, p in enumerate(params.items)
                if isinstance(p, Form) and p.items[1].decl in self.seed_params
            ]
        items = []
        for x in node.items[3:]:
            if _head(x) == "as" and len(x.items) == 2 and _text(x.items[1]):
                items.append(
                    Form(
                        (x.items[0], body.add(_text(x.items[1]), "binding", x.items[1].pos)), x.pos
                    )
                )
            elif head == "animation":
                items.append(self.named_or_expr(x, body, {"doc"}))
            else:
                items.append(self.item(x, body))
        return Form((node.items[0], name, params, *items), node.pos)

    def type_decl(self, node: Form, scope: _Scope) -> Form:
        if len(node.items) < 3:
            raise CompileError("a type takes a name and a type", node.pos, rules=("type-forms",))
        self.only_conditions(
            [node.items[1], *(x for x in node.items[3:] if not _holds_conditions(x))][1:],
            node.items[3:],
        )
        # The base comes first, since a type does not read its own name.
        base = self.type_(node.items[2], scope)
        name = self.define(node.items[1], scope, "type")
        if isinstance(name, Def) and (
            _text(base) == "rand-seed" or isinstance(base, Ref) and base.decl in self.seed_types
        ):
            self.seed_types.add(name.decl)
        arity = self.arity(base)
        if isinstance(name, Def) and arity is not None:
            self.arities[name.decl] = arity
        return Form(
            (
                node.items[0],
                name,
                base,
                *(self.condition(c, scope) for c in node.items[3:]),
            ),
            node.pos,
        )

    def interface(self, node: Form, scope: _Scope) -> Form:
        name = self.define(node.items[1], scope, "interface")

        def item(a: Node, scope: _Scope) -> Node:
            if _head(a) == "let":
                return self.let(a, scope, item)
            if _head(a) == "foreach":
                return self.foreach(a, scope, item)
            if _head(a) == "doc":
                return a
            if not (isinstance(a, Form) and len(a.items) >= 2):
                raise CompileError(
                    "each item of an interface is (TYPE ATTRIBUTE CONDITION…)",
                    a.pos,
                    rules=("interfaces",),
                )
            label = a.items[1]
            doc = next((c for c in a.items[2:] if _head(c) == "doc"), None)
            if doc is not None:
                raise CompileError(
                    "an item of an interface is no declaration, and has no docstring",
                    doc.pos,
                    rules=("docstrings",),
                )
            if _text(label) is None and _head(label) != "name":
                raise CompileError(
                    "each item of an interface is (TYPE ATTRIBUTE CONDITION…)",
                    a.pos,
                    rules=("interfaces",),
                )
            self.only_conditions([x for x in a.items[2:] if not _holds_conditions(x)], a.items[2:])
            return Form(
                (
                    self.type_(a.items[0], scope),
                    label if isinstance(label, Name) else self.expr(label, scope),
                    *(self.condition(c, scope) for c in a.items[2:]),
                ),
                a.pos,
            )

        body = _Scope(scope, self)
        items = tuple(item(a, body) for a in node.items[2:])
        self.no_own_type(name, items)
        return Form((node.items[0], name, *items), node.pos)

    def no_own_type(self, name: Node, items: tuple) -> None:
        """An interface, and the parameters of a motif, a variant or an animation, may not name the
        type that they declare, which comes after them (Rule declare-before-use)."""
        left = [y for x in items if isinstance(x, Form) for y in (x.items[0], *x.items[2:])]
        while left:
            x = left.pop()
            if isinstance(x, Form):
                left += x.items
            elif isinstance(x, Ref) and isinstance(name, Def) and x.decl == name.decl:
                raise CompileError(
                    f"no declaration of {x.text!r} comes before this use",
                    x.pos,
                    rules=("declare-before-use", "self-reference"),
                )

    def record(self, node: Form, scope: _Scope) -> Form:
        rec = _head(node) == "rec"
        name = None if rec else self.define(node.items[1], scope, "record")
        body = _Scope(scope, self, at=node.pos)
        items = [self.item(x, body) for x in node.items[(1 if rec else 2) :]]
        result = Form((node.items[0], *([name] if name is not None else []), *items), node.pos)
        if isinstance(name, Def):
            self.declared[name.decl] = result
        return result

    def view(self, node: Form, scope: _Scope, head: str) -> Form:
        labels = set(_merged(head)["named"])
        name = self.define(node.items[1], scope, head)
        out = []
        for x in node.items[2:]:
            h = _head(x)
            if h in LISTENER_HEADS:
                out.append(self.item(x, scope))
            elif h is not None and h not in labels and not self.known_head(x, scope):
                message = f"a {head} has no argument {h!r}"
                if head == "canvas":
                    raise CompileError(message, x.pos, rules=("canvas-signature",))
                if head == "readout":
                    raise CompileError(message, x.pos, rules=("readout-signature",))
                raise CompileError(message, x.pos, rules=("display-signature",))
            else:
                out.append(self.named_or_expr(x, scope, labels))
        return Form((node.items[0], name, *out), node.pos)

    def no_such_item(self, x: Node, head: str, named, scope: _Scope) -> str:
        """The message for an item that a form does not take, which names the argument that was
        meant when there is one."""
        h = _head(x)
        if h is None or self.known_head(x, scope):
            return f"{head} takes no item like this one"
        message = f"{'an' if head[0] in 'aeiou' else 'a'} {head} has no argument {h!r}"
        meant = OTHER_NAMES.get(h)
        if meant not in named and not (meant == "pos" and "x" in named):
            meant = next(iter(get_close_matches(h, named, 1)), None)
        if meant is not None:
            return f"{message}, and it has {meant!r}"
        if h in ("x", "y", "pos") and "shift-x" in named:
            return f"{message}, and (shift [1 0]) moves it"
        return message

    def known_head(self, x: Form, scope: _Scope) -> bool:
        """Whether the head of a form names a declaration, a built-in or a form of the language,
        so that the form is an expression and not a named argument."""
        h = _head(x)
        return (
            self.kind_of(x.items[0], scope) is not None
            or h in KEYWORDS
            or h in OPERATORS
            or h in BUILTIN_FUNCTIONS
            or h in CONSTANTS
            or h in RAND_NAMES
            or h in SIGNATURES
            or h in ("concat", "fmt")
            or self.built_names
        )

    def named_or_expr(self, x: Node, scope: _Scope, labels) -> Node:
        if _head(x) in labels:
            return self.named_argument(x, scope)
        return self.body_expr(x, scope)

    def named_argument(self, x: Form, scope: _Scope, arity: int | None = None) -> Form:
        if _head(x) == "clip":
            # The shape of a clip declares its name in the scope around it (Rule clips).
            return Form((x.items[0], *(self.item(v, scope) for v in x.items[1:])), x.pos)
        if arity is None:
            arity = FUNCTION_LABELS.get(_head(x))
        values = (self.as_function(self.value(v, scope), arity, scope) for v in x.items[1:])
        return Form((x.items[0], *values), x.pos)

    def value(self, node: Node, scope: _Scope) -> Node:
        """An expression in a place where free@X and const@X may be written (Rule const-value)."""
        if _head(node) in ("free", "const") and len(node.items) == 2:
            return Form((node.items[0], self.expr(node.items[1], scope)), node.pos)
        return self.expr(node, scope)

    def only_conditions(self, others: list, items) -> None:
        """Rule constraints: a declaration holds at most one value and its docstring beside its
        conditions, so any other item stands in the place of a condition. Each condition has the
        number of values that the table of the rule gives it."""
        for x in others:
            if _head(x) in ("free", "const"):
                raise CompileError(
                    "free@X and const@X are written in the place of the value only",
                    x.pos,
                    rules=("const-value",),
                )
            raise CompileError(
                "a condition is (>= c), (> c), (<= c), (< c), (length n) or (one-of v …)",
                x.pos,
                rules=("constraints",),
            )
        for x in _let_foreach_items(items):
            head = _head(x)
            if head == "length" and len(x.items) != 2 or head == "one-of" and len(x.items) < 2:
                raise CompileError(
                    "a length holds one int" if head == "length" else "one-of holds its choices",
                    x.pos,
                    rules=("constraints",),
                )

    def values(self, items, scope: _Scope) -> list[Node]:
        """The items of a variable or of a parameter after its name: its value or its default, and
        its conditions. The rewrite step has put (const) among the conditions of a const variable,
        so its value is X, which holds no free@ or const@."""
        items = _const_apart(items)
        self.only_conditions([x for x in items if not _holds_conditions(x)][1:], items)
        at = next((k for k, x in enumerate(items) if not _is_condition(x)), None)
        if at is None or any(_head(x) == "const" and len(x.items) == 1 for x in items):
            return [self.condition(x, scope) for x in items]
        return [
            self.value(x, scope)
            if k == at and _head(x) in ("free", "const")
            else self.condition(x, scope)
            for k, x in enumerate(items)
        ]

    def body_expr(self, x: Node, scope: _Scope) -> Node:
        """An item of a body that holds expressions, such as the shapes of a canvas, the movements
        of an at-once or the guards of a slider. Only there is a foreach replaced by its items,
        and anywhere else that an expression is expected it is an error (Rule
        body-let-foreach)."""
        if _head(x) == "foreach":
            return self.foreach(x, scope, self.body_expr)
        if _head(x) == "let":
            return self.let(x, scope, self.body_expr)
        return self.expr(x, scope)

    @staticmethod
    def no_none_head(node: Form) -> None:
        if isinstance(node.items[0], NoneLit):
            # A variable of type none could only hold none, and none is no function.
            raise CompileError("none heads no form", node.pos, rules=("unnamed-head", "form-types"))

    def is_type(self, node: Node, scope: _Scope) -> bool:
        """Whether a head is a type, so that the form declares a variable or a shape."""
        if isinstance(node, Bar):
            return True
        text = _text(node)
        if text is not None:
            kind = self.kind_of(node, scope)
            free = kind is None and text not in BUILTIN_FUNCTIONS
            built = self.hides.get((text, node.pos.file)) if free else None
            if built is not None and _before(built, node.pos):
                # A type whose name is built from a string.
                return True
            return text in BUILTIN_TYPES or kind in ("type", "interface")
        h = _head(node)
        if h in ("type-apply", "type-union", "type-intersect", "modular", "var-type"):
            return True
        if h == ".":
            return self.kind_of(node, scope) in ("type", "interface")
        return isinstance(node, Form) and bool(node.items) and self.is_type(node.items[0], scope)

    def shape_head(self, node: Node, scope: _Scope) -> Node | None:
        """The shape head of a head such as circle|none, or the motif of M|none or lib.M|none."""
        if _head(node) == "type-union":
            for t in node.items[1:]:
                if _text(t) in SHAPE_HEADS or self.kind_of(t, scope) in ("motif", "variant"):
                    return t
        return None

    def variable_or_shape(self, node: Form, scope: _Scope) -> Form:
        first = node.items[0]
        shape = self.shape_head(first, scope)
        if _text(shape) in SHAPE_HEADS:
            return self.signed(node, scope, _text(shape), head_node=self.type_(first, scope))
        if shape is not None:
            return self.instance(
                node, scope, self.kind_of(shape, scope), head_node=self.type_(first, scope)
            )
        named = len(node.items) > 1 and not isinstance(node.items[1], NoneLit)
        # The prove step finds whether M of M|none is a motif, when a string builds the name M.
        found_later = len(node.items) > 1 and _head(first) == "type-union" and self.built_names
        if not named and not found_later:
            # Only a shape may go without a name (Rule variables).
            raise CompileError("a variable takes a name", node.pos, rules=("variables",))
        type_ = first if _text(first) == "list" else self.type_(first, scope)
        name = self.define(node.items[1], scope, "variable")
        if isinstance(name, Def):
            self.open.add(name.decl)
            seed_type = (
                _text(type_) == "rand-seed"
                or isinstance(type_, Ref)
                and type_.decl in self.seed_types
            )
            const = any(_head(c) == "const" for c in node.items[2:])
            if seed_type:
                self.seed_typed.add(name.decl)
            if seed_type and any(_text(x) in self.random_names(scope) for x in _walk(node)):
                raise CompileError(
                    "the value of a seed is no random value", node.pos, rules=("seed-variable",)
                )
        rest = self.values(node.items[2:], scope)
        if rest:
            rest[0] = self.as_function(rest[0], self.arity(type_), scope)
        if isinstance(name, Def):
            self.open.discard(name.decl)
            value = rest[0] if rest else None
            if seed_type and not const and (_head(value) == "free" or not self.reads(value)):
                # A variable whose expression reads another variable is bound, so it is no seed
                # (Rule variables, Rule seed-variable).
                self.seeds.add(name.decl)
        return Form((type_, name, *rest), node.pos)

    def random_names(self, scope: _Scope) -> set:
        """The names of the random functions that a source imports by name."""
        rand = self.files.get(Path("rand"), {})
        functions = {rand[n] for n in ("rand", "rand-int", "choice", "shuffled") if n in rand}
        return {t for t, k in scope.file.names.items() if k in functions}

    def reads(self, node: Node | None) -> bool:
        """Whether a resolved expression reads a variable or an object."""
        if isinstance(node, Ref):
            decl = self.decls.get(node.decl)
            return decl is not None and decl.kind not in NOT_CONTAINERS
        if isinstance(node, Form):
            return any(self.reads(x) for x in node.items)
        return False

    def instance(self, node: Form, scope: _Scope, kind: str, head_node: Node | None = None) -> Form:
        """(M N ARG…) for a motif or a variant M: its arguments are named, by its parameters and
        by the arguments of a shape, so each is (LABEL VALUE)."""
        head = head_node if head_node is not None else self.expr(node.items[0], scope)
        name = self.define(node.items[1], scope, "instance") if len(node.items) > 1 else None
        motif = self.motif_key(head)
        if isinstance(name, Def):
            self.open.add(name.decl)
            if motif is not None:
                self.instance_of[name.decl] = motif
        out = []
        likes = []
        for x in node.items[2:]:
            if _head(x) == "like" and len(x.items) == 2:
                likes.append(x)
            elif _head(x) == "defaults":
                out.append(self.defaults(x, scope))
            elif _head(x) in ("let", "foreach", "exists-when"):
                out.append(self.item(x, scope))
            elif isinstance(x, Form) and _head(x):
                arities = dict(self.param_arities.get(motif, ()))
                out.append(self.named_argument(x, scope, arities.get(_head(x))))
            else:
                raise CompileError(
                    "a shape declared with a motif or a variant takes named arguments only,"
                    " written (P X)",
                    getattr(x, "pos", node.pos),
                    rules=("form-template",),
                )
        self.given_once(out)
        self.one_like(likes)
        for x in likes:
            out.extend(self.copies(x, scope, "instance", motif, out, None))
        if isinstance(name, Def):
            self.open.discard(name.decl)
        result = Form((head, *([name] if name is not None else []), *out), node.pos)
        if isinstance(name, Def):
            self.declared[name.decl] = result
        return result

    @staticmethod
    def given_once(items: list) -> None:
        """No named argument is given twice (Rule named-arguments-once)."""
        seen = set()
        for x in items:
            label = _head_label(x)
            if label in seen and label is not None and label not in ("let", "foreach"):
                raise CompileError(
                    f"the named argument ({label} …) is given twice",
                    x.pos,
                    rules=("named-arguments-once",),
                )
            seen.add(label)

    @staticmethod
    def one_like(likes: list) -> None:
        if len(likes) > 1:
            raise CompileError(
                "the named argument (like …) is given twice",
                likes[1].pos,
                rules=("named-arguments-once",),
            )

    def motif_key(self, head: Node) -> int | str | None:
        """The key of the motif or variant that the head of an instance names, or its name when a
        string builds it."""
        if isinstance(head, Ref):
            return head.decl
        if _head(head) == "type-union":
            return next((k for t in head.items[1:] if (k := self.motif_key(t)) is not None), None)
        return _text(head)

    def copies(
        self, like: Form, scope: _Scope, head: str, motif: int | str | None, out: list, value
    ) -> list:
        """The items that (like M) copies into a form, by Rule like-copies: each item of the
        declaration of M, as written, whose head the form does not have. Names in the copied items
        were resolved where M is declared, so they still refer to what they referred to there."""
        m = like.items[1]
        if _text(m) is None:
            raise CompileError(
                "like takes the name of a declaration", like.pos, rules=("like-copies",)
            )
        ref = scope.lookup(_text(m), m.pos)
        if not isinstance(ref, Ref) or ref.decl not in self.declared:
            raise CompileError(
                f"like copies a declaration, and {_text(m)!r} is not one",
                m.pos,
                rules=("like-copies",),
            )
        source = self.declared[ref.decl]
        kind = self.decls[ref.decl].kind
        have = {_head_label(x) for x in out} - {None}
        if kind == "record" and (head in SHAPE_HEADS or head == "instance"):
            labels = set(_merged(head)["named"]) if head in SHAPE_HEADS else None
            copied = []
            for item in source.items[2:]:
                if (
                    isinstance(item, Form)
                    and len(item.items) > 1
                    and isinstance(item.items[1], Def)
                ):
                    attr = item.items[1].text
                    if attr not in have and (labels is None or attr in labels):
                        dot = Form((Name((".",), like.pos), ref, StrLit(attr, like.pos)), like.pos)
                        copied.append(Form((Name((attr,), like.pos), dot), like.pos))
            return copied
        same = (
            kind == head
            and head != "instance"
            or head == "instance"
            and kind == "instance"
            and self.instance_of.get(ref.decl) == motif
            or head in ("font", "term", "movement", "move")
            and kind in (head, "movement" if head == "move" else head)
        )
        if not same:
            raise CompileError(
                f"(like {_text(m)}) copies a declaration of another kind",
                m.pos,
                rules=("like-copies",),
            )
        copied = []
        # The members of a group are not copied, only its named arguments.
        only = _merged(head)["named"] if head in ("group", "row", "column") else None
        for item in source.items[1:]:
            label = _head_label(item)
            if only is not None and label not in only:
                continue
            if label is not None and label not in have and label != "like":
                copied.append(self.copy_of_clip(item, scope, like) if label == "clip" else item)
        if head == "text" and value is None:
            strings = [x for x in source.items[2:3] if _head_label(x) is None]
            copied = strings + copied
        return copied

    def copy_of_clip(self, node: Node, scope: _Scope, like: Form) -> Node:
        """A copy of a (clip S), in which S is a declaration of its own with the name of the S
        that it copies (Rule like-copies)."""
        if not isinstance(node, Form):
            return node
        items = [self.copy_of_clip(x, scope, like) for x in node.items]
        declares = _head(node) in SHAPE_HEADS and len(items) > 1 and isinstance(items[1], Def)
        if declares:
            name = items[1]
            kind = self.decls[name.decl].kind
            items[1] = self.define(Name((name.text,), like.pos), scope, kind)
        copy = Form(tuple(items), node.pos)
        if declares:
            self.declared[items[1].decl] = copy
        return copy

    def defaults(self, x: Form, scope: _Scope) -> Form:

        def pairs(p: Node) -> list[Node]:
            if _head(p) != "let":
                return [pair(p)]
            # Each item of the let reads its names in its own value (Rule body-let-foreach).
            out = []
            for y in p.items[2:]:
                for q in _unwrapped(y, p):
                    out.append(pair(q))
            return out

        def pair(p: Node) -> Node:
            if not (isinstance(p, Form) and len(p.items) >= 2 and _head(p)):
                raise CompileError(
                    "each item of defaults is (ATTRIBUTE VALUE)",
                    getattr(p, "pos", x.pos),
                    rules=("collection-defaults",),
                )
            return self.named_argument(p, scope)

        return Form((x.items[0], *(q for p in x.items[1:] for q in pairs(p))), x.pos)

    def signed(self, node: Form, scope: _Scope, head: str, head_node: Node | None = None) -> Form:
        """A form whose head has a signature: its items are matched to the named arguments by
        their heads, and the rest to the positional arguments in order."""
        sig = _merged(head)
        named, slots = sig["named"], sig["positional"]
        outer = scope
        if head == "formula":
            # A formula makes a scope of its own, for its terms and variables (Rule scopes), and
            # its string declares its terms (Rule formula-terms).
            scope = _Scope(scope, self, at=node.pos)
            strings = [x for x in node.items[2:3] if isinstance(x, StrLit)]
            if strings:
                for term in re.findall(r"\\term\{([^}]*)\}", strings[0].value):
                    scope.add(term, "term", strings[0].pos)
            else:
                self.built_names = True
        as_scope = scope
        for x in node.items[1:]:
            if _head(x) == "as" and "as" in named and not (len(x.items) == 2 and _text(x.items[1])):
                # Rule pointer-binding: (as N) takes one name.
                raise CompileError(
                    "(as N) takes a name, which stands for the pointer",
                    x.pos,
                    rules=("pointer-binding",),
                )
            if _head(x) == "as" and "as" in named and len(x.items) == 2 and _text(x.items[1]):
                as_scope = _Scope(scope, self, body=False)
                as_scope.add(_text(x.items[1]), "binding", x.items[1].pos)
        out: list[Node] = []
        k = 0
        name_def = None
        likes = []
        value = None
        named_seen = False
        last = None
        if head in LISTENER_HEADS:
            # The last argument of a listener is its movement, whatever expression it is, so a
            # listener with one argument has no source.
            arguments = [
                x
                for x in node.items[1:]
                if _head(x) not in named and _head(x) != "like" and not _guard_form(x)
            ]
            last = arguments[-1] if arguments else None
        for x in node.items[1:]:
            h = _head(x)
            if h == "like" and len(x.items) == 2:
                if named_seen:
                    # Rule named-arguments-first: (like …) comes first.
                    raise CompileError(
                        "(like …) comes first among the named arguments",
                        x.pos,
                        rules=("named-arguments-first",),
                    )
                likes.append(x)
                continue
            if h in named and h not in ("doc",):
                named_seen = True
            if h in named or h in ("let", "foreach") and k >= len(slots):
                out.append(self.named(x, h, named.get(h), scope, as_scope))
                continue
            slot = slots[min(k, len(slots) - 1)] if slots else None
            while (
                slot is not None
                and slot["mult"] == "?"
                and slot["type"] not in ("movement", "instant")
                and k + 1 < len(slots)
                and (_movement_form(x) or x is last)
            ):
                # An optional argument left out, such as the source of an on-pointermove, before
                # the movement.
                k += 1
                slot = slots[k]
            if slot is None or (k >= len(slots) and slot["mult"] not in ("*", "+")):
                pos = getattr(x, "pos", node.pos)
                message = self.no_such_item(x, head, named, scope)
                if head in SHAPE_HEADS:
                    raise CompileError(message, pos, rules=("shape-signatures", "shape-arguments"))
                if head in ("on-show", "on-hide", "on-view", "on-ready", "on-live", "on-quiet"):
                    raise CompileError(message, pos, rules=("view-listener-signatures",))
                if head in LISTENER_HEADS:
                    raise CompileError(message, pos, rules=("listener-signatures",))
                if head in ("move", "movement"):
                    raise CompileError(
                        message, pos, rules=("movement-signatures", "movement-arguments")
                    )
                raise CompileError(message, pos, rules=("form-template",))
            if (
                h in ARGUMENT_LABELS
                and len(x.items) > 1
                and slot["name"] != "NAME"
                and not self.known_head(x, scope)
            ):
                # A call of a name that no declaration has.
                raise CompileError(
                    self.no_such_item(x, head, named, scope), x.pos, rules=("declare-before-use",)
                )
            if slot["mult"] not in ("*", "+"):
                k += 1
            if slot["name"] == "N" and head == "term":
                out.append(scope.lookup(_text(x), x.pos) if _text(x) else self.expr(x, scope))
            elif slot["name"] == "NAME":
                name_def = self.define(x, outer, head)
                if isinstance(name_def, Def):
                    self.open.add(name_def.decl)
                out.append(name_def)
            elif (
                slot["type"]
                and slot["type"].startswith("(")
                and (
                    "shape" in slot["type"] or "variable" in slot["type"] or "term" in slot["type"]
                )
            ):
                out.append(self.item(x, scope))
            elif slot["type"] in ("movement", "instant") and slot["mult"] in ("*", "+"):
                out.append(self.body_expr(x, as_scope))
            elif slot["type"] in ("movement", "instant"):
                out.append(self.expr(x, as_scope))
            else:
                if slot["name"] == "VALUE":
                    value = x
                body = slot["name"] in ("CONDITIONS", "OPTIONS")
                out.append(self.body_expr(x, scope) if body else self.expr(x, scope))
        if name_def is None and head in SHAPE_HEADS:
            raise CompileError(
                f"a {head} takes a name, or none for no name", node.pos, rules=("declared-names",)
            )
        self.one_like(likes)
        for x in likes:
            for item in self.copies(x, scope, head, None, out, value):
                if _head_label(item) is None or head in ("group", "row", "column"):
                    # The string of a text is positional: it goes right after the name. The
                    # arguments of a group come before its members (Rule named-arguments-first).
                    out.insert(1 if isinstance(name_def, (Def, NoneLit)) else 0, item)
                else:
                    # Copied arguments go with the other arguments, before a docstring.
                    docs = [k for k, o in enumerate(out) if _head_label(o) == "doc"]
                    out.insert(docs[0], item) if docs else out.append(item)
        if isinstance(name_def, Def):
            self.open.discard(name_def.decl)
        first = head_node if head_node is not None else node.items[0]
        result = Form((first, *out), node.pos)
        if isinstance(name_def, Def):
            self.declared[name_def.decl] = result
        elif head == "term" and out and isinstance(out[0], Ref):
            self.declared.setdefault(out[0].decl, result)
        return result

    def named(
        self, x: Form, label: str, spec: dict | None, scope: _Scope, as_scope: _Scope
    ) -> Node:
        if label == "as" and as_scope is not scope:
            if _text(x.items[1]) not in as_scope.names:
                raise CompileError(
                    "a listener has one (as N) at most", x.pos, rules=("named-arguments-once",)
                )
            return Form(
                (
                    x.items[0],
                    Def(_text(x.items[1]), as_scope.names[_text(x.items[1])], x.items[1].pos),
                ),
                x.pos,
            )
        if label in ("let", "foreach"):
            return self.item(x, scope)
        if label == "defaults":
            return self.defaults(x, scope)
        held = x.items[1] if label == "clip" and len(x.items) == 2 else None
        if (
            isinstance(held, Form)
            and held.items
            and self.shape_head(held.items[0], scope) is not None
        ):
            nullable = any(isinstance(t, NoneLit) for t in getattr(held.items[0], "items", ()))
            if nullable:
                raise CompileError(
                    "the shape of a clip always exists, so it is not declared H|none",
                    held.pos,
                    rules=("clips",),
                )
        return self.named_argument(x, scope)

    # Types and conditions.

    def type_(self, node: Node, scope: _Scope) -> Node:
        text = _text(node)
        if text is not None:
            if text == "list":
                raise CompileError(
                    "list with no item type is only the head of a variable: write list[T]",
                    node.pos,
                    rules=("type-forms",),
                )
            if text in BUILTIN_TYPES:
                return node
            found = scope.lookup(text, node.pos)
            decl = self.decls.get(found.decl) if isinstance(found, Ref) else None
            if decl is not None and decl.kind not in TYPE_KINDS:
                raise CompileError(f"{text!r} is not a type", node.pos, rules=("type-notation",))
            return found
        if isinstance(node, NoneLit):
            return node
        if isinstance(node, Bar):
            return Form(
                (Name(("type-union",), node.pos), *(self.type_(t, scope) for t in node.items)),
                node.pos,
            )
        h = _head(node)
        if h == ".":
            # A type through a file, as lib.small.
            found = self.expr(node, scope)
            if self.kind_of(node, scope) not in TYPE_KINDS:
                raise CompileError("expected a type", node.pos, rules=("type-notation",))
            return found
        if h == "type-apply" and len(node.items) > 1 and _text(node.items[1]) in ("list", "func"):
            args = (self.type_(t, scope) for t in node.items[2:])
            return Form((*node.items[:2], *args), node.pos)
        if h in ("type-apply", "type-union", "type-intersect", "var-type"):
            return Form((node.items[0], *(self.type_(t, scope) for t in node.items[1:])), node.pos)
        if h == "modular" and len(node.items) != 4:
            raise CompileError(
                "a modular type is (modular T LO HI)", node.pos, rules=("modular-types",)
            )
        if h == "modular":
            return Form(
                (
                    node.items[0],
                    self.type_(node.items[1], scope),
                    *(self.expr(v, scope) for v in node.items[2:]),
                ),
                node.pos,
            )
        if isinstance(node, Form) and node.items:
            return Form(
                (
                    self.type_(node.items[0], scope),
                    *(self.condition(c, scope) for c in node.items[1:]),
                ),
                node.pos,
            )
        raise CompileError("expected a type", getattr(node, "pos", NOPOS), rules=("type-notation",))

    def condition(self, node: Node, scope: _Scope) -> Node:
        head = _head(node)
        if head in ("let", "foreach") and all(
            _is_condition(x) for x in _let_foreach_items((node,))
        ):
            # A let or a foreach that holds conditions is replaced by them (Rule
            # body-let-foreach). One that holds a value is not among the conditions.
            then = self.foreach if head == "foreach" else self.let
            return then(node, scope, self.condition)
        if _is_condition(node) or head == "doc":
            return Form((node.items[0], *(self.expr(v, scope) for v in node.items[1:])), node.pos)
        return self.expr(node, scope)

    # Expressions.

    def expr(self, node: Node, scope: _Scope) -> Node:
        text = _text(node)
        if text is not None:
            if text in BUILTIN_TYPES:
                return node
            return scope.lookup(text, node.pos)
        if isinstance(node, Name):
            raise CompileError(
                "a name with parts is left after the rewrite step",
                node.pos,
                rules=("sugar-rewrites",),
            )
        if not isinstance(node, Form) or not node.items:
            return node
        head = _head(node)
        items = node.items
        self.no_none_head(node)
        if head == "." and len(items) != 3:
            raise CompileError(". is written (. X K)", node.pos, rules=("form-template",))
        if head == ".":
            key = items[2]
            key = key if isinstance(key, StrLit) else self.expr(key, scope)
            whole = self.expr(items[1], scope)
            if isinstance(whole, Ref) and whole.decl in self.exports and isinstance(key, StrLit):
                # F.N for a file F imported whole is the name N of that file (Rule import-puts-in).
                exported = self.exports[whole.decl]
                if key.value in exported:
                    return Ref(key.value, exported[key.value], node.pos)
                if whole.decl not in self.built_exports:
                    raise CompileError(
                        f"{whole.text}.mtp has no name {key.value!r}",
                        key.pos,
                        rules=("import-declares-names",),
                    )
                return self.left_name(f"{whole.text}.{key.value}", node.pos)
            if isinstance(whole, Ref) and self.decls[whole.decl].kind == "scene":
                k = scope.file.names.get(key.value) if isinstance(key, StrLit) else None
                inside = k in self.in_scene or self.scene and k not in self.before_scene
                if k is not None and inside and self.decls[k].kind == "variable":
                    # A variable of the scene, read or written as by its name (Rule the-scene).
                    return scope.file.lookup(key.value, node.pos)
                if k is None and self.built_names and isinstance(key, StrLit):
                    if key.value not in SCENE_ATTRIBUTES:
                        # The prove step finds the names built from values.
                        left = Name((key.value,), node.pos)
                        self.left.append(left)
                        self.through_scene.append(left)
                        return left
            return Form((items[0], whole, key), node.pos)
        if head == "let":
            return self.let(node, scope, self.expr)
        if head == "foreach":
            raise CompileError(
                "a foreach is written only in a body, where it is replaced by its items",
                node.pos,
                rules=("body-let-foreach",),
            )
        if head == "fn":
            if len(items) < 3:
                raise CompileError(
                    "fn takes parameters and a body", node.pos, rules=("function-types",)
                )
            inner = _Scope(scope, self)
            params = items[1]
            if _text(params):
                p = inner.add(_text(params), "binding", params.pos)
            else:
                p = self.params(params, scope, inner, bare=True)
            return Form((items[0], p, *(self.expr(x, inner) for x in items[2:])), node.pos)
        if head in ("type-apply", "type-union", "type-intersect", "modular"):
            return self.type_(node, scope)
        if head == "as" and len(items) == 3:
            type_ = self.type_(items[1], scope)
            value = self.as_function(self.expr(items[2], scope), self.arity(type_), scope)
            return Form((items[0], type_, value), node.pos)
        if head == "is" and len(items) == 3 and scope.r.kind_of(items[0], scope) is None:
            # (is X T) takes a type as its second argument (Rule membership).
            type_, value = self.type_(items[2], scope), self.expr(items[1], scope)
            if isinstance(value, Ref):
                value = self.as_function(value, self.arity(type_), scope)
            return Form((items[0], value, type_), node.pos)
        if head == "rec":
            return self.record(node, scope)
        if head == "with-lag":
            return _with_defaults(self.signed(node, scope, head))
        if head == "move":
            return self.signed(node, scope, head)
        if head in ("free", "const"):
            raise CompileError(
                "free@X and const@X are written only as the value of a variable or of an attribute"
                " of a record, as a named argument, or as the default of a parameter",
                node.pos,
                rules=("const-value",),
            )
        if head in (
            "if",
            "name",
            "list-of",
            "point-of",
            "color-of",
            "or?",
            "type-of",
            "opt",
        ):
            return Form((items[0], *(self.expr(x, scope) for x in items[1:])), node.pos)
        if (
            head in SIGNATURES
            and head not in BUILTIN_FUNCTIONS
            and head not in LIBRARY_HEADS
            and scope.r.kind_of(items[0], scope) is None
        ):
            # A declaration in an expression is an error, except in a branch that is not taken,
            # where it declares nothing for what follows.
            return self.item(node, _Scope(scope, self))
        fn = self.expr(items[0], scope)
        kind = self.decls[fn.decl].kind if isinstance(fn, Ref) else None
        rand = self.files.get(Path("rand"), {})
        provided = kind == "builtin" or isinstance(fn, Ref) and fn.decl in rand.values()
        labels = _merged(head)["named"] if head in SIGNATURES and provided else {}
        args = []
        positional = []
        params = self.param_arities.get(fn.decl, []) if isinstance(fn, Ref) else []
        by_label = dict(params)
        for x in items[1:]:
            if (
                _head(x) in labels
                or kind == "animation"
                and _head(x)
                and (_head(x) in by_label or not self.callable(x, scope))
            ):
                args.append(self.named_argument(x, scope, by_label.get(_head(x))))
            else:
                k = len(positional)
                arity = FUNCTION_ARGUMENTS.get((head, k)) if provided else None
                if k < len(params):
                    arity = params[k][1]
                args.append(self.as_function(self.expr(x, scope), arity, scope))
                positional.append(args[-1])
        for k in self.seed_places.get(fn.decl, []) if kind == "animation" else []:
            given = positional[k] if k < len(positional) else None
            if given is not None and not (
                isinstance(given, Ref)
                and (given.decl in self.seeds or given.decl in self.seed_params)
                or self.seed_through_file(given)
            ):
                raise CompileError(
                    "the argument of a parameter of type rand-seed is the name of a seed",
                    given.pos,
                    rules=("seed-parameters",),
                )
        return Form((fn, *args), node.pos)

    def callable(self, x: Form, scope: _Scope) -> bool:
        return (
            self.kind_of(x.items[0], scope) is not None
            or _head(x) in BUILTIN_FUNCTIONS
            or _head(x) in EXPRESSION_HEADS
        )

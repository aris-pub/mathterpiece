"""The world model the compiler builds: objects, their attributes, and typed expressions
(docs/data-model.md; docs/spec/compiled-format.md describes how it is written out)."""

from dataclasses import dataclass, field
from typing import Any

from mathterpiece.nodes import NOPOS, Form, Node, Pos
from mathterpiece.types import Type


@dataclass(frozen=True)
class Expr:
    """A typed expression. known holds its value when it is known when compiling; then the
    expression is never written out, only the value."""

    op: str
    type: Type
    args: tuple = ()
    known: bool = False
    value: Any = None


@dataclass(frozen=True)
class SpreadExpr(Expr):
    """A spread of one collection, as the list of the attribute of each member. spread_of holds the
    id of the collection and the label, as the .mtpc writes it (Rule mtpc-expressions)."""

    spread_of: tuple = ()


@dataclass(frozen=True)
class MovementRef:
    """A movement declared with a name, by the key of its declaration."""

    key: int


@dataclass(frozen=True)
class ObjRef:
    """An entry as a value known when compiling, written {"ref": id} (Rule mtpc-values)."""

    id: int


@dataclass(frozen=True)
class BuiltinRef:
    """A built-in function as a value, written {"builtin": name} (Rule mtpc-values)."""

    name: str


@dataclass
class Attribute:
    """A variable's value or an object's attribute: free (it holds value) or bound (it always
    equals expr)."""

    type: Type
    value: object = None
    expr: Expr | None = None
    # A value that the compiler folded from an expression that reads a container (Rule
    # mtpc-folded).
    folded: bool = False
    # Set by a variant's body: no instance and no writer may change it.
    fixed: bool = False
    # free@expr or (free expr): free, starting at expr's value when the live model is built, never
    # following it.
    start: Expr | None = None
    # A variable in a motif's body becomes an attribute of each instance, and keeps its doc.
    doc: str | None = None

    @property
    def bound(self) -> bool:
        return self.expr is not None


@dataclass
class Obj:
    kind: str
    name: str | None
    type: Type
    access: str = "scene"
    attrs: dict[str, Attribute] = field(default_factory=dict)
    members: list[int] = field(default_factory=list)
    parent: int | None = None
    pos: Pos = NOPOS
    # The motif or variant an instance is of.
    of: str | None = None
    # What its kind needs besides attributes: an animation's steps, a writer's animation and
    # conditions, a transition's ends before they are typed.
    data: dict = field(default_factory=dict)

    @property
    def value(self) -> Attribute:
        """A variable's one attribute."""
        return self.attrs["value"]


@dataclass(frozen=True)
class Param:
    """A parameter: its default is the source it is compiled from, in each instance or call,
    and value is that default's value, which is always known when compiling."""

    name: str
    type: Type
    default: Node | None = None
    value: object = None


@dataclass(frozen=True)
class MotifDef:
    name: str
    params: tuple[Param, ...]
    body: tuple[Node, ...]
    pos: Pos = NOPOS
    # The names of a let or a foreach around the declaration, which every instance reads.
    scope: dict = field(default_factory=dict, compare=False)


@dataclass
class FuncDef:
    """A function: declared with func (with a name) or written in place with fn."""

    name: str | None
    params: tuple[Param, ...]
    result: Type
    body: Expr | None = None
    pos: Pos = NOPOS
    # What the body reads through each parameter that holds shapes: attribute names, with
    # "[]." before one read on each item of a collection ("[].r").
    reads: dict[str, frozenset[str]] = field(default_factory=dict)
    # The result type written on the head, (func[T] name …), or None when it is worked out.
    declared: Type | None = None
    # Its body's source and the names around it, so a call with known arguments can be folded
    # by compiling the body again with them.
    source: Node | None = None
    scope: dict = field(default_factory=dict)
    # A colormap's function: each call compiles its body in place, so the colors it mixes stay
    # the tokens they read, which the page restyles.
    inline: bool = False


@dataclass(frozen=True)
class VariantDef:
    name: str
    params: tuple[Param, ...]
    base: str
    body: Form
    # The attributes its body sets, x and y for pos.
    fixed: frozenset[str]
    pos: Pos = NOPOS
    # The names of a let or a foreach around the declaration, which every instance reads.
    scope: dict = field(default_factory=dict, compare=False)


@dataclass
class Model:
    objects: list[Obj] = field(default_factory=list)
    names: dict[str, int] = field(default_factory=dict)
    types: dict[str, Type] = field(default_factory=dict)
    motifs: dict[str, MotifDef] = field(default_factory=dict)
    variants: dict[str, VariantDef] = field(default_factory=dict)
    functions: list[FuncDef] = field(default_factory=list)
    funcs: dict[str, int] = field(default_factory=dict)
    # Each interface an author declares, by its name: the attributes it lists, with their types
    # (mtp-ateh). Its type, Interface(name), is in types.
    interfaces: dict[str, dict[str, Type]] = field(default_factory=dict)
    # The docstrings of what is not an object, by kind and name: ('func', 'clamp') (mtp docstrings).
    docs: dict[tuple[str, str], str] = field(default_factory=dict)
    # Each movement declared with a name, by the key of its declaration: its name, the number of
    # objects before it, and its movement as _Lowerer.movement makes it (Rule mtpc-movements).
    movements: dict[int, dict] = field(default_factory=dict)

    # Each read of a member of a group that is not among the members before it: the name that it
    # reads and its position.
    early: list[tuple] = field(default_factory=list)
    # Each error that only the copies of a function show: the rule, the message and the position.
    refused: list[tuple] = field(default_factory=list)

    def id(self, name: str) -> int:
        return self.names[name]

    def get(self, name: str) -> Obj:
        return self.objects[self.names[name]]

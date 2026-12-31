"""Rule call-depth-proof (docs/spec/evaluation.md): the greatest depth of a call, worked out from
the ranges of its arguments."""

from __future__ import annotations

import copy

from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import Def, Ref
from mathterpiece.middle.types import UNKNOWN
from mathterpiece.nodes import Form, Name, Node

# The most bodies that one search proves again.
MOST_STEPS = 5000


class TooDeep(Exception):
    """A call may start a chain of calls that is longer than the limit."""


def is_fn(node: Node) -> bool:
    """Whether a node is a function written in place, with or without a result type."""
    head = node.items[0] if isinstance(node, Form) and node.items else None
    if isinstance(head, Form) and len(head.items) > 1:
        head = head.items[1]
    return isinstance(head, Name) and head.parts == ("fn",)


def _keys(params: Node) -> list[int]:
    if isinstance(params, Def):
        return [params.decl]
    return [p.decl if isinstance(p, Def) else p.items[1].decl for p in params.items]


class Depths:
    """Works on a copy of the prover, since proving a body again with other ranges must leave what
    the prover has found as it is."""

    def __init__(self, prover, limit: int, exact: bool = False):
        self.p = copy.copy(prover)
        for name, value in vars(prover).items():
            if type(value) in (dict, set, list):
                setattr(self.p, name, copy.copy(value))
        self.p.depths = self
        # The type of each parameter as it is declared.
        self.declared = prover.types
        self.limit = limit
        # A function that no recursive function is reached from has a depth of its own, whatever its
        # arguments are. Only when a chain is too long with that depth are the ranges of its
        # arguments followed too, which takes much longer.
        self.exact = exact
        self.steps = 0
        # The calls that the body being proved runs, each with the number of functions written in
        # place around it, and None in place of the call for such a function alone.
        self.calls: list | None = None
        self.around = 0
        # The functions that the parameters of the body being proved hold.
        self.held: dict[int, tuple] = {}
        self.found: dict[tuple, int] = {}
        self.decide: dict[int, set] = {}
        # The functions written in place that are passed to a built-in function, which calls them.
        self.passed: set[int] = set()

    def deciding(self, key: int) -> set:
        """The places of the parameters of a function whose ranges decide which calls its body runs.
        The others keep the range of their type, so that calls that differ only in them are one."""
        if not self.exact and key not in self.p.deep:
            return set()
        if key in self.decide:
            return self.decide[key]
        self.decide[key] = found = set()
        keys, body, _ = self.p.bodies[key]
        while True:
            names = self.deciding_names(body)
            now = {k for k, prm in enumerate(keys) if prm in names}
            if now <= found:
                return found
            found |= now

    def matters(self, node: Node) -> bool:
        """Whether an argument is a function that a chain of calls may go through."""
        if self.value(node) is None:
            return False
        return self.exact or any(x.decl in self.p.deep or x.decl in self.held for x in _refs(node))

    def deciding_names(self, body: Node) -> set:
        names: set = set()
        lets: dict = {}

        def walk(node: Node) -> None:
            if not isinstance(node, Form) or not node.items:
                return
            head = node.items[0]
            if isinstance(head, Name) and head.parts == ("let",):
                for pair in node.items[1].items:
                    lets[pair.items[0].decl] = {x.decl for x in _refs(pair.items[1])}
            if isinstance(head, Name) and head.parts == ("if",):
                names.update(x.decl for x in _refs(node.items[1]))
            if isinstance(head, Ref):
                args = node.items[1:]
                if head.decl in self.p.bodies:
                    chosen = self.deciding(head.decl)
                    args = [x for k, x in enumerate(args) if k in chosen or self.value(x)]
                elif not any(map(self.matters, args)) and head.decl not in lets:
                    d = self.p.decls.get(head.decl)
                    args = () if d is not None and d.kind == "builtin" else args
                names.update(x.decl for y in (head, *args) for x in _refs(y))
            for x in node.items:
                walk(x)

        walk(body)
        while more := {y for x in names for y in lets.get(x, ())} - names:
            names |= more
        return names

    # What the prover tells of the body that it proves.

    def value(self, node: Node) -> tuple | None:
        """The function that an expression names or writes, or None."""
        if isinstance(node, Ref):
            if node.decl in self.held:
                return self.held[node.decl]
            return ("func", node.decl) if node.decl in self.p.bodies else None
        if not is_fn(node):
            return None
        # What it reads of the body around it, as it is now.
        reads = {x.decl for x in _refs(node) if x.decl in self.p.types}
        types = tuple(sorted(((k, self.p.types[k]) for k in reads), key=lambda kv: kv[0]))
        held = tuple(sorted((k, f) for k, f in self.held.items() if k in reads))
        return ("fn", id(node), node, types, held)

    def at_rest(self) -> Depths:
        """This search with no body to note calls of, for an expression that is proved again only
        for its range."""
        other = copy.copy(self)
        other.calls, other.passed = [], set()
        return other

    def call(self, node: Node, types: list, args: tuple = ()) -> None:
        f = self.value(node) if self.calls is not None else None
        if f is not None:
            self.calls.append((self.around, self.state(f, types, args)))

    def state(self, f: tuple, types: list, args: tuple = ()) -> tuple:
        if f[0] == "func":
            chosen = self.deciding(f[1])
            types = [t if k in chosen else None for k, t in enumerate(types)]
        return f, tuple(types), tuple(map(self.value, args))

    # The search.

    def runs(self, state: tuple) -> list:
        """The calls that the body of a call runs with the ranges of its arguments."""
        f, types, functions = state
        self.steps += 1
        if self.steps > MOST_STEPS:
            raise TooDeep
        if f[0] == "func":
            keys, body, _ = self.p.bodies[f[1]]
            self.held = {}
        else:
            node = f[2]
            keys, body = _keys(node.items[1]), node.items[2]
            self.p.types.update(f[3])
            self.held = dict(f[4])
        for k, t, g in zip(keys, types, functions + (None,) * len(types), strict=False):
            self.p.types[k] = self.p.with_range(self.declared.get(k), t or UNKNOWN)
            if g is not None:
                self.held[k] = g
        self.calls, self.around = [], 0
        try:
            self.p.expr(body)
        except CompileError:
            # The body was proved once already, so this is no error of the source.
            pass
        calls, self.calls = self.calls, None
        return calls

    def depth(self, first: tuple) -> int:
        """The greatest depth of a call. A chain that comes back to the same call with the same
        ranges has no end that the ranges show."""
        path: list = []
        on_path: set = set()

        def enter(state: tuple, level: int) -> None:
            key = _key(state)
            if key in on_path or level > self.limit:
                raise TooDeep
            on_path.add(key)
            path.append([key, level, iter(self.runs(state)), 0, 0])

        enter(first, 1)
        while True:
            entry = path[-1]
            key, level, calls, best, _ = entry
            call = next(calls, None)
            if call is None:
                path.pop()
                on_path.discard(key)
                self.found[key] = 1 + best
                if not path:
                    return 1 + best
                path[-1][3] = max(path[-1][3], path[-1][4] + 1 + best)
                continue
            around, state = call
            known = 0 if state is None else self.found.get(_key(state))
            if known is None:
                entry[4] = around
                enter(state, level + around + 1)
                continue
            if level + around + known > self.limit:
                raise TooDeep
            entry[3] = max(best, around + known)


def greatest_depth(prover, limit: int, f: Node, types: list, args) -> int | None:
    """The greatest depth of a call of the function f, or None when the call may start a chain of
    more calls than the limit."""
    for exact in (False, True):
        depths = Depths(prover, limit, exact)
        value = depths.value(f)
        try:
            return 1 if value is None else depths.depth(depths.state(value, types, args))
        except TooDeep:
            pass
    return None


def _refs(node: Node):
    if isinstance(node, Ref):
        yield node
    elif isinstance(node, Form):
        for x in node.items:
            yield from _refs(x)


def _key(state: tuple) -> tuple:
    f, types, functions = state
    names = tuple(g and (g[0], g[1]) for g in functions)
    return (f[0], f[1], f[3:] if f[0] == "fn" else (), types, names)

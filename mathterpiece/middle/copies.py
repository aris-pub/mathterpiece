"""The entries of a function that calls itself and evaluates to a movement (Rule mtpc-functions).

A call of any other such function is replaced by the body of the function. This one is written as a
call, and the .mtpc has no form for a target or a time that reads a parameter. So the function is
written once for each combination of shapes and times with which it is called."""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import partial

from mathterpiece import types as old
from mathterpiece.middle import types as new
from mathterpiece.middle.evaluate import CALL_DEPTH_LIMIT, Closure, NotKnown, TooDeep, wrap
from mathterpiece.middle.prove import NOT_KNOWN, RANGE_ITEMS
from mathterpiece.middle.resolve import Ref
from mathterpiece.model import Expr, FuncDef
from mathterpiece.nodes import Form, Node, Pos

SHAPE = "shape"


@dataclass(eq=False)
class Repeated:
    """A function that calls itself and evaluates to a movement, with what its body is written
    with."""

    key: int
    keys: list[int]
    body: Node
    f: FuncDef
    fid: int
    declared: new.Type
    values: dict
    base_env: dict
    prefix: str
    path: tuple
    seen: dict
    # For each call of itself in its body, the parameters that each argument reads.
    calls: list[list[set]] = field(default_factory=list)
    # The place of each parameter that a target or a time depends on, with SHAPE or the name of the
    # time. None while the body is written for the first time.
    read: dict[int, str] | None = None
    count: int = 0


class Copies:
    def __init__(self, lowerer):
        self.low = lowerer
        self.repeated: dict[int, Repeated] = {}
        # The functions that evaluate to a movement and have a target or a time that depends on a
        # parameter.
        self.needs: set[int] = set()
        # While a function is written for every value of its parameters: the parameters that its
        # targets and its times read.
        self.noted: dict[str, str] | None = None
        # While a copy is written: the function, the position of the argument of each parameter, and
        # the greatest number of calls that may follow in its body, one in another.
        self.current: Repeated | None = None
        self.arguments: dict[str, Pos] = {}
        self.rest = 0
        # The greatest depth of a call that is replaced by the body around what is written.
        self.greatest = CALL_DEPTH_LIMIT
        self.left: deque = deque()
        # The entry of each copy, and the greatest number of calls that may follow in it.
        self.made: dict[tuple, tuple] = {}
        # The place of the argument of each parameter in a call that is replaced by the body.
        self.given_at: dict[int, Pos] = {}
        # The parameters of the functions written in place around what is written, those that a
        # target or a time reads, and for each function with such a target or time, by its place in
        # the model, its parameters, its body and the names around it.
        self.own: frozenset[str] = frozenset()
        self.own_read: list[str] = []
        self.placed: dict[int, tuple] = {}

    def first_body(self, key: int, keys: list, f: FuncDef, fid: int, body: Node, env: dict) -> Expr:
        """The body of a declared function that evaluates to a movement, written for every value of
        its parameters, or none when only the copies have a body."""
        low, again = self.low, None
        if key in low.recursive:
            declared = low.prover.bodies.get(key, (None, None, new.UNKNOWN))[2]
            context = (dict(low.values), low.base_env, low.prefix, low.sites.path)
            again = Repeated(key, keys, body, f, fid, declared, *context, dict(low.sites.seen))
            self.repeated[key] = again
        self.noted = {}
        try:
            if again is not None:
                e = Expr("movement", f.result, (low.movement(body, env),))
            else:
                e = low.expr(body, env)
        finally:
            noted, self.noted = self.noted, None
        if again is not None:
            again.read = _depends(again, noted)
            low.evaluator.lasting[key] = partial(
                lasts, low.evaluator, low.prover.without_calls, key
            )
        if not noted:
            return e
        self.needs.add(key)
        return Expr("lit", old.NONE, (), known=True, value=None)

    def call(self, node: Form, key: int, fid: int, parts: list[Expr], env: dict) -> int:
        """The entry of functions that a call of a declared function names."""
        again = self.repeated.get(key)
        if again is not None and again.read is None:
            again.calls.append([self.names(x, env) for x in node.items[1:]])
            return fid
        if key not in self.needs and not any(map(self.passes, parts)):
            return fid
        if again is None:
            self.refuse_function(node.pos)
            return fid
        return self.copy(node, again, parts, env)

    def copy(self, node: Form, again: Repeated, parts: list[Expr], env: dict) -> int:
        """The entry for the shapes and the times of a call."""
        from mathterpiece.middle.lower import _is_object_value

        low, args = self.low, node.items[1:]
        fixed: dict = {}
        # The functions written in place that are arguments, which tell how long a call lasts.
        lasting: dict = {}
        where: dict = {}
        for k, (param, e) in enumerate(zip(again.keys, parts, strict=True)):
            x = args[k] if k < len(args) else None
            label = again.read.get(k)
            names = self.names(x, env)
            own = sorted(names & self.arguments.keys())
            pos = self.arguments[own[0]] if own else node.pos if x is None else x.pos
            where[again.f.params[k].name] = pos
            v = e.value if e.known else self.known(x, env)
            declared = isinstance(v, Closure) and v.decl is not None
            if not e.known and e.op != "movement" and _is_object_value(e):
                fixed[param] = e
            elif e.op == "func" and e.args[0] in self.placed and not names:
                fixed[param] = e
                held = low.known_or_not(x)
                if isinstance(held, Closure):
                    lasting[param] = held
            elif label == SHAPE and e.op == "read":
                # A seed, which a movement of the body may write to (Rule seed-parameters).
                fixed[param] = e
            elif self.passes(e) and self.noted is None and (names or v is NOT_KNOWN):
                # A function chosen while drawing, or one written in place that reads a parameter of
                # the function around it.
                self.refuse_function(pos)
            elif v is not NOT_KNOWN and (label or v is None or declared):
                fixed[param] = new.held(v, low.prover.types[param])
            elif label and names and self.noted is not None:
                self.noted.update(dict.fromkeys(names, label))
            elif label and names & self.own:
                self.own_read += names & self.own
                return again.fid
            elif label not in (None, SHAPE):
                self.refuse(label, pos)
        if self.noted is not None:
            # Which steps of this function run is known only where it is called from outside, so its
            # copies are made there. The name stands for no parameter.
            self.noted.setdefault("", SHAPE)
        if self.noted is not None or low.model.refused:
            return again.fid
        if self.current is None:
            rest = self.depth(node) - 1
        else:
            rest = self.rest - 1
        if rest < 0:
            # The prover has shown that no call goes this deep (Rule call-depth-proof).
            return again.fid
        same = (again.key, tuple((k, _identity(v)) for k, v in fixed.items()))
        fid, most = self.made.get(same, (None, -1))
        if fid is not None and most >= rest:
            return fid
        if fid is None:
            if again.count == RANGE_ITEMS:
                message = f"a function has at most {RANGE_ITEMS} combinations of shapes and times"
                low.model.refused.append(("mtpc-functions", message, node.pos))
                return again.fid
            fid = again.fid
            if again.count > 0:
                # A reference to the function as a value names the first entry.
                fid = len(low.model.functions)
                f = again.f
                low.model.functions.append(FuncDef(f.name, f.params, f.result, None, f.pos))
            again.count += 1
        self.made[same] = (fid, rest)
        self.left.append((fid, again, fixed, lasting, where, rest))
        if self.current is None:
            self.write()
        return fid

    def depth(self, node: Form) -> int:
        """The greatest depth that the prover has proved for a call."""
        return min(self.greatest, self.low.prover.depth_at.get(node.pos, CALL_DEPTH_LIMIT))

    @contextmanager
    def within(self, node: Form):
        """What is written for the body of a function that replaces a call of it, where each call
        is one step deeper."""
        saved, self.greatest = self.greatest, self.depth(node) - 1
        try:
            yield
        finally:
            self.greatest = saved

    def write(self) -> None:
        """Writes the body of each copy, and of the copies that those bodies call."""
        low, sites = self.low, self.low.sites
        here = (low.values, low.base_env, low.prefix, sites.path, sites.seen)
        own, self.own = self.own, frozenset()
        # The defaults of a group around the call are none of the body.
        prover = low.prover
        around = prover.group_duration, prover.group_lag
        prover.group_duration, prover.group_lag = 0, None
        try:
            while self.left and not low.model.refused:
                fid, again, fixed, lasting, self.arguments, self.rest = self.left.popleft()
                self.current = again
                env = {k: p.name for k, p in zip(again.keys, again.f.params, strict=True)}
                low.values = {**here[0], **again.values, **lasting}
                for k, v in fixed.items():
                    if isinstance(v, Expr):
                        env[k] = v
                    else:
                        low.values[k] = v
                        if not isinstance(v, tuple):
                            # Of a movement, only the duration is known here.
                            del env[k]
                low.base_env, low.prefix, sites.path = again.base_env, again.prefix, again.path
                # A call of a random function has the same site in every copy.
                sites.seen = dict(again.seen)
                f = low.model.functions[fid]
                f.body = Expr("movement", f.result, (low.movement(again.body, env),))
                f.body = low.checked(f.body, again.body, again.declared)
        finally:
            low.values, low.base_env, low.prefix, sites.path, sites.seen = here
            prover.group_duration, prover.group_lag = around
            self.own, self.arguments, self.current = own, {}, None
            self.left.clear()

    # Targets and times.

    def time(self, x: Form | None, env: dict):
        """The value of a (duration X), a (lag X) or a (rounds X), and None for one left out."""
        if x is None:
            return None
        v = self.known(x.items[1], env)
        if v is NOT_KNOWN:
            self.unknown(x.items[1], env, x.items[0].parts[0])
            return None
        return v

    def unknown(self, node: Node, env: dict, label: str) -> None:
        """Notes the parameters that a target or a time reads, or refuses one that is not known when
        compiling (Rules writable-targets and known-durations)."""
        names = self.names(node, env)
        own = sorted(names & self.arguments.keys())
        if names and self.noted is not None:
            self.noted.update(dict.fromkeys(names, label))
        elif names & self.own:
            self.own_read += names & self.own
        else:
            self.refuse(label, self.arguments[own[0]] if own else self.place(node, env))

    def place(self, node: Node, env: dict) -> Pos:
        """The place of the argument that an expression reads in the body of an animation or a
        function, or that of the expression itself when it reads none."""
        keys = sorted(_refs(node) & self.given_at.keys() & env.keys())
        return self.given_at[keys[0]] if keys else node.pos

    def refuse(self, label: str, pos: Pos) -> None:
        if label == SHAPE:
            message = "an object whose attribute is written to must be known when compiling"
            self.low.model.refused.append(("writable-targets", message, pos))
        else:
            message = (
                f"the {label} of a movement is known when compiling, and an argument that it reads"
                " is not"
            )
            self.low.model.refused.append(("known-durations", message, pos))

    def refuse_function(self, pos: Pos) -> None:
        message = (
            "a function whose movement writes to a shape that a parameter gives, or has a time that"
            " reads a parameter, must be known when compiling where it is called"
        )
        self.low.model.refused.append(("writable-targets", message, pos))

    def known(self, node: Node | None, env: dict):
        """The value of an expression, also of one that reads the duration of a parameter."""
        # A let gives a name both the value of a movement, which is its duration, and an expression
        # that evaluates to the movement.
        lets = self.low.base_env
        bound = {
            k: e
            for k, e in env.items()
            if isinstance(e, Expr)
            and e is not lets.get(k)
            and not (e.op == "local" and e.args[0].endswith(f"#{k}"))
        }
        try:
            return NOT_KNOWN if node is None else self.low.known(node, bound)
        except NotKnown:
            return NOT_KNOWN

    def names(self, node: Node | None, env: dict) -> set[str]:
        """The parameters that an expression reads, by their names in the .mtpc."""
        if isinstance(node, Form):
            return {name for x in node.items for name in self.names(x, env)}
        held = env.get(node.decl) if isinstance(node, Ref) else None
        return {held} if isinstance(held, str) else _locals_in(held)

    def same_times(self, then: Node, other: Node) -> None:
        """Rule known-durations for an if whose times read a parameter, so that the prove step did
        not know them."""
        prover, values = self.low.prover, []
        for x in (then, other):
            if self.current is not None and self.rest == 0:
                # No call of the function runs here, so a branch that needs one never runs.
                x = prover.without_calls(x, self.current.key, self.low.known_or_not)
            values.append(NOT_KNOWN if x is None else self.low.known_or_not(x))
        problem = prover.different_times(*values)
        if problem is not None:
            self.low.model.refused.append(("known-durations", problem, then.pos))

    # Functions as values.

    def named(self, node: Form, env: dict) -> Form:
        """A call of a parameter that holds a function declared with func, as a call of that
        function when its movement depends on the arguments."""
        head = node.items[0]
        held = self.low.values.get(head.decl) if isinstance(head, Ref) else None
        if not isinstance(held, Closure) or held.decl not in self.needs or head.decl in env:
            return node
        return Form((Ref(head.text, held.decl, head.pos), *node.items[1:]), node.pos)

    def passes(self, e: Expr) -> bool:
        """Whether an expression evaluates to a function that has no body for every value of its
        parameters."""
        needs = {self.low.fids[k] for k in self.needs} | self.placed.keys()
        return isinstance(e.type, old.FuncT) and not needs.isdisjoint(_functions_in(e))

    @contextmanager
    def in_place(self, names: set[str]):
        """What is written for the body of a function written in place, whose parameters have the
        names given. Gives a list, which holds those that a target or a time reads."""
        saved, self.own, self.own_read = (self.own, self.own_read), self.own | names, []
        try:
            yield self.own_read
        finally:
            self.own, self.own_read = saved

    def written_out(self, node: Form, f: Expr, parts: list[Expr], env: dict) -> tuple | None:
        """The body of a function written in place whose targets or times read its parameters, with
        the arguments of a call in their places. None for a call of any other function value."""
        if not any(map(self.passes, (f, *parts))):
            return None
        low = self.low
        if f.op != "func" or f.args[0] not in self.placed:
            self.refuse_function(node.pos)
            return None
        params, body, around, held = self.placed[f.args[0]]
        inner, values = {**env, **around}, {**low.values, **held}
        for k, x, e in zip(params, node.items[1:], parts, strict=True):
            v = e.value if e.known else self.known(x, env)
            inner.pop(k, None)
            if v is NOT_KNOWN or isinstance(v, tuple) and v[:1] == ("movement",):
                values.pop(k, None)
                inner[k] = e
            else:
                values[k] = v
        saved, low.values = low.values, values
        try:
            return low.movement(body, inner)
        finally:
            low.values = saved


def lasts(evaluator, without_calls, key: int, node: Form, env: dict):
    """The value of a call of a function that calls itself, which holds its duration: that of a call
    that makes no other call when a test on the way is known only while drawing, since the branches
    of an if last the same time (Rule known-durations)."""
    keys, body = evaluator.functions[key]
    args = node.items[1:]
    inner = {k: v for k, v in env.items() if k not in keys}
    for k, param in enumerate(keys):
        x = args[k] if k < len(args) else evaluator.defaults[key][param]
        try:
            v = x[1] if isinstance(x, tuple) else evaluator.evaluate(x, env)
        except NotKnown:
            continue
        ends = evaluator.modular(param)
        inner[param] = wrap(v, *ends) if ends is not None and v is not None else v

    def value(x: Node):
        try:
            return evaluator.evaluate(x, inner)
        except NotKnown:
            return NOT_KNOWN

    durations = evaluator.durations
    read = (*keys, *evaluator.names_read(key))
    same = (key, tuple((k, _identity(inner[k])) for k in read if k in inner))
    if same not in durations:
        if evaluator.depth >= CALL_DEPTH_LIMIT:
            raise TooDeep
        durations[same] = NOT_KNOWN
        evaluator.depth += 1
        try:
            last = without_calls(body, key, value)
            durations[same] = value(body if last is None else last)
        finally:
            evaluator.depth -= 1
    if durations[same] is NOT_KNOWN:
        raise NotKnown
    return durations[same]


def _depends(again: Repeated, noted: dict) -> dict[int, str]:
    """The place of each parameter that is in noted, or that a call of the function in its own body
    passes in such a place."""
    places = {p.name: k for k, p in enumerate(again.f.params)}
    out = {places[name]: label for name, label in noted.items() if name in places}
    left = list(out)
    while left:
        k = left.pop()
        for call in again.calls:
            for name in call[k] if k < len(call) else ():
                if name in places and places[name] not in out:
                    out[places[name]] = out[k]
                    left.append(places[name])
    return out


def _identity(v):
    """What two values have in common when a function called with them is written once."""
    if isinstance(v, Closure) and v.decl is None:
        # A function written in place, with the values that it reads around it.
        return (id(v.body), *(repr(v.env.get(k)) for k in sorted(_refs(v.body))))
    return ("func", v.decl) if isinstance(v, Closure) else repr(v)


def _refs(node: Node) -> set[int]:
    from mathterpiece.middle.lower import _refs

    return set(_refs(node))


def _locals_in(x) -> set[str]:
    """The parameters that a part of an expression reads, also inside a movement."""
    if isinstance(x, Expr):
        return {x.args[0]} if x.op == "local" else _locals_in(x.args)
    if isinstance(x, dict):
        x = x.values()
    elif not isinstance(x, (tuple, list)):
        return set()
    return {name for y in x for name in _locals_in(y)}


def _functions_in(e: Expr) -> set[int]:
    if e.op == "func":
        return {e.args[0]}
    return {fid for x in e.args if isinstance(x, Expr) for fid in _functions_in(x)}

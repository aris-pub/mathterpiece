"""The site of each call of a random function (docs/spec/evaluation.md, rule random-site): its
number in the order of the source, with the copies of each foreach, the body of each shape declared
with a motif and the body of each use of an animation in their places. A call in a part that is not
evaluated has a site too.

number_places gives each call, each foreach, each such shape and each such use a number in the order
of the source, held in its position, so that it stays with the copies that the later steps make.
While the lower step writes the copies, a call is known by its path: the number of each foreach,
shape or use around it, each with the index of the copy, and then its own number. One path comes
before another in the order of the source exactly when it is smaller.

The lower step may write the body of a function several times, such as once for each call of it. A
call in that body has the same path each time."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field

from mathterpiece.nodes import Form, Name, Node, Pos

RANDOM = ("rand", "rand-int", "choice", "shuffled")


@dataclass(frozen=True, slots=True)
class Place(Pos):
    """A position in the source, with its number among the places that sites depend on."""

    number: int = 0
    # For a call of a random function, the keys of the parameters of the functions written around
    # it, the outermost function first (Rule random-in-function).
    around: tuple[int, ...] = ()


@dataclass(eq=False)
class Site:
    """The site of one call that the .mtpc holds. n is known once every copy is written."""

    path: tuple
    n: int = 0


@dataclass
class Body:
    """Where the body of a function is written: its path, and for each path in it, how many copies
    have the same path."""

    path: tuple
    seen: dict[tuple, int] = field(default_factory=dict)

    def again(self) -> Body:
        return Body(self.path, dict(self.seen))


@dataclass
class Sites:
    # The paths of the calls written, and for each, how many copies have the same path.
    written: list[Site] = field(default_factory=list)
    seen: dict[tuple, int] = field(default_factory=dict)
    # How many copies of each foreach are written, by its path.
    copies: dict[tuple, int] = field(default_factory=dict)
    path: tuple = ()
    # The body of the function in whose text the lower step is, and None outside functions.
    body: Body | None = None
    # The place of the body of each function declared with func, by the key of its name, and of each
    # function written in place, by its index in the model.
    declared: dict[int, Body] = field(default_factory=dict)
    placed: dict[int, Body] = field(default_factory=dict)
    # Where the values of a let whose names are replaced by their values are written, by the numbers
    # of the calls in them.
    held: dict[int, tuple] = field(default_factory=dict)

    def of(self, call: Form) -> Site:
        at, seen = (self.body.path, self.body.seen) if self.body else (self.path, self.seen)
        if _number(call) in self.held:
            self.written.append(Site((*self.held[_number(call)], _number(call))))
            return self.written[-1]
        path = (*at, _number(call))
        k = seen[path] = seen.get(path, -1) + 1
        # A call that another rule copies, such as a default of a group, has a site for each copy.
        self.written.append(Site((*path, k) if k else path))
        return self.written[-1]

    @contextmanager
    def within(self, body: Body | None):
        """What the lower step writes for the text of a function whose body is at a place."""
        outer, self.body = self.body, body
        try:
            yield
        finally:
            self.body = outer

    def here(self) -> Body:
        """The place of a function written in place where the lower step is."""
        return self.body or Body(self.path, self.seen)

    def hold(self, let: Form) -> None:
        """Notes the calls in the values of a let that the lower step replaces by its body with each
        name replaced by its value. A let evaluates each value once (Rule
        forms-evaluate-some-parts), so each copy of a value has the site of the one call that the
        source has."""
        at = self.body.path if self.body else self.path
        calls = {_number(x) for pair in let.items[1].items for x in _forms(pair)}
        self.held |= dict.fromkeys(calls - {0}, at)

    @contextmanager
    def copy(self, node: Node, k: int = 0):
        """What the lower step writes for the copy k of a foreach, or for the body of a shape or of
        a use of an animation."""
        outer, body = self.path, self.body
        here = (*outer, _number(node))
        self.copies[here] = max(self.copies.get(here, 0), k + 1)
        self.path = (*here, k)
        if body is not None and _text(node.items[0]) == "foreach":
            here = (*body.path, _number(node))
            self.copies[here] = max(self.copies.get(here, 0), k + 1)
            self.body = Body((*here, k), body.seen)
        else:
            # The body of a motif or an animation is not in the text of the function that uses it.
            self.body = None
        try:
            yield
        finally:
            self.path, self.body = outer, body

    @contextmanager
    def outside(self):
        """What the lower step writes for a declaration that no copy holds."""
        outer, self.path = self.path, ()
        try:
            with self.within(None):
                yield
        finally:
            self.path = outer

    def settle(self, resolved) -> None:
        """Numbers the sites, once every copy is written."""
        if not self.written:
            return
        bodies, random = _bodies(resolved), _random_functions(resolved)
        paths = {s.path for s in self.written}

        def walk(node: Node, path: tuple, inside: bool = False) -> None:
            if not isinstance(node, Form) or not node.items:
                if _number(node) and not inside:
                    # The name of an animation alone is a use of it.
                    each(bodies[node.decl], (*path, _number(node), 0))
                return
            head = _text(node.items[0])
            if _declares_only(node):
                return
            inside = inside or _is_function(node)
            if getattr(node.items[0], "decl", None) in random:
                paths.add((*path, _number(node)))
            if head == "foreach":
                each(node.items[:3], path, inside)
                here = (*path, _number(node))
                for k in range(self.copies.get(here, 0)):
                    each(node.items[3:], (*here, k), inside)
                return
            each(node.items, path, inside)
            # The uses of animations in functions have only the sites that the lower step wrote.
            if not inside and (body := _body(node, bodies)) is not None:
                each(body, (*path, _number(node), 0))

        def each(nodes, path: tuple, inside: bool = False) -> None:
            for x in nodes:
                walk(x, path, inside)

        each(_in_order(resolved), ())
        n = {path: k for k, path in enumerate(sorted(paths))}
        for site in self.written:
            site.n = n[site.path]


def number_places(resolved) -> None:
    """Numbers the places of a source that calls a random function."""
    if not resolved.rand:
        return
    bodies, random = _bodies(resolved), _random_functions(resolved)
    animations = {key for key in bodies if resolved.decls[key].kind == "animation"}
    count = 0

    def mark(node: Node, around: tuple[int, ...] = ()) -> None:
        nonlocal count
        count += 1
        p = node.pos
        object.__setattr__(node, "pos", Place(p.line, p.col, p.file, count, around))

    def walk(node: Node, around: tuple[int, ...] = ()) -> None:
        if not isinstance(node, Form) or not node.items:
            if getattr(node, "decl", None) in animations:
                mark(node)
            return
        if getattr(node.items[0], "decl", None) in random:
            mark(node, around)
        head = _text(node.items[0])
        if _is_function(node):
            around = (*around, *_parameters(node))
        for k, x in enumerate(node.items):
            if head == "foreach" and k == 3:
                # Its count or its list comes before its copies.
                mark(node)
            if k > 0 or isinstance(x, Form):
                walk(x, around)
        if _body(node, bodies) is not None:
            mark(node)

    for form in _in_order(resolved):
        walk(form)


def _number(node: Node) -> int:
    return node.pos.number if isinstance(node.pos, Place) else 0


def _text(head: Node) -> str | None:
    return head.parts[0] if isinstance(head, Name) and len(head.parts) == 1 else None


def parameters_around(call: Node) -> tuple[int, ...]:
    """The keys of the parameters on which a call of a random function depends (Rule
    random-in-function)."""
    return call.pos.around if isinstance(call.pos, Place) else ()


def _forms(node: Node):
    if isinstance(node, Form):
        yield node
        for x in node.items:
            yield from _forms(x)


def _declares_only(node: Form) -> bool:
    """Whether a form declares a motif or a type, whose parts are read only where it is used."""
    return _declared(node) in ("motif", "variant", "animation", "interface", "type")


def _is_function(node: Form) -> bool:
    return _declared(node) in ("func", "fn")


def _declared(node: Form) -> str | None:
    head = node.items[0]
    if isinstance(head, Form) and len(head.items) > 1 and _text(head.items[0]) == "type-apply":
        head = head.items[1]
    return _text(head)


def _parameters(node: Form) -> list[int]:
    """The keys of the parameters of a (func N PARAMS …) or a (fn PARAMS …)."""
    k = 1 if _declared(node) == "fn" else 2
    params = node.items[k] if len(node.items) > k else None
    given = params.items if isinstance(params, Form) else (params,)
    names = (p.items[1] if isinstance(p, Form) and len(p.items) > 1 else p for p in given)
    return [name.decl for name in names if hasattr(name, "decl")]


def _random_functions(resolved) -> set:
    """The keys of the names of the random functions that have a site."""
    return {resolved.rand[name] for name in RANDOM if name in resolved.rand}


def _bodies(resolved) -> dict:
    """The body of each motif and of each animation, by the key of its name."""
    return {
        form.items[1].decl: form.items[3:]
        for forms in (*resolved.imported, resolved.forms)
        for form in _nested(forms)
        if _text(form.items[0]) in ("motif", "animation") and hasattr(form.items[1], "decl")
    }


def _nested(forms):
    for x in forms:
        if isinstance(x, Form) and x.items:
            if len(x.items) > 2:
                yield x
            if _text(x.items[0]) in ("let", "foreach"):
                yield from _nested(x.items[2:])


def _body(node: Form, bodies: dict):
    """The body that a form (M …) or (A …) is read with, and None for any other form."""
    head = node.items[0]
    if isinstance(head, Form) and head.items and _text(head.items[0]) == "type-union":
        head = next((x for x in head.items[1:] if getattr(x, "decl", None) in bodies), head)
    return bodies.get(getattr(head, "decl", None))


def _in_order(resolved):
    """The forms of the source, each import read as the declarations of its file."""
    stems = resolved.stems or ("",) * len(resolved.imported)
    files = dict(zip(stems, resolved.imported, strict=False))

    def of(forms):
        for form in forms:
            if isinstance(form, Form) and form.items and _text(form.items[0]) == "import":
                # The name of a file that is imported whole is a declaration.
                file = form.items[1]
                yield from of(files.pop(_text(file) or getattr(file, "text", None), ()))
            else:
                yield form

    yield from of(resolved.forms)
    # A file that the forms do not name, such as one that the compiler reads for itself.
    for stem in list(files):
        yield from of(files.pop(stem, ()))

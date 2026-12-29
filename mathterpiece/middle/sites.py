"""The site of each call of a random function (docs/spec/evaluation.md, rule random-site): its
number in the order of the source, with the copies of each foreach, the body of each shape declared
with a motif and the body of each use of an animation in their places. A call in a part that is not
evaluated has a site too.

number_places gives each call, each foreach, each such shape and each such use a number in the order
of the source, held in its position, so that it stays with the copies that the later steps make.
While the lower step writes the copies, a call is known by its path: the number of each foreach,
shape or use around it, each with the index of the copy, and then its own number. One path comes
before another in the order of the source exactly when it is smaller."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field

from mathterpiece.nodes import Form, Name, Node, Pos

RANDOM = ("rand", "rand-int", "choice", "shuffled")


@dataclass(frozen=True, slots=True)
class Place(Pos):
    """A position in the source, with its number among the places that sites depend on."""

    number: int = 0


@dataclass(eq=False)
class Site:
    """The site of one call that the .mtpc holds. n is known once every copy is written."""

    path: tuple
    n: int = 0


@dataclass
class Sites:
    # The paths of the calls written, and for each, how many copies have the same path.
    written: list[Site] = field(default_factory=list)
    seen: dict[tuple, int] = field(default_factory=dict)
    # How many copies of each foreach are written, by its path.
    copies: dict[tuple, int] = field(default_factory=dict)
    path: tuple = ()

    def of(self, call: Form) -> Site:
        path = (*self.path, _number(call))
        k = self.seen[path] = self.seen.get(path, -1) + 1
        # A call that another rule copies, such as a default of a group, has a site for each copy.
        self.written.append(Site((*path, k) if k else path))
        return self.written[-1]

    @contextmanager
    def copy(self, node: Node, k: int = 0):
        """What the lower step writes for the copy k of a foreach, or for the body of a shape or of
        a use of an animation."""
        outer = self.path
        here = (*outer, _number(node))
        self.copies[here] = max(self.copies.get(here, 0), k + 1)
        self.path = (*here, k)
        try:
            yield
        finally:
            self.path = outer

    @contextmanager
    def outside(self):
        """What the lower step writes for a declaration that no copy holds."""
        outer, self.path = self.path, ()
        try:
            yield
        finally:
            self.path = outer

    def settle(self, resolved) -> None:
        """Numbers the sites, once every copy is written."""
        if not self.written:
            return
        bodies, random = _bodies(resolved), _random_functions(resolved)
        paths = {s.path for s in self.written}

        def walk(node: Node, path: tuple) -> None:
            if not isinstance(node, Form) or not node.items:
                if _number(node):
                    # The name of an animation alone is a use of it.
                    each(bodies[node.decl], (*path, _number(node), 0))
                return
            head = _text(node.items[0])
            if _declares_only(node):
                return
            if getattr(node.items[0], "decl", None) in random:
                paths.add((*path, _number(node)))
            if head == "foreach":
                each(node.items[:3], path)
                here = (*path, _number(node))
                for k in range(self.copies.get(here, 0)):
                    each(node.items[3:], (*here, k))
                return
            each(node.items, path)
            if (body := _body(node, bodies)) is not None:
                each(body, (*path, _number(node), 0))

        def each(nodes, path: tuple) -> None:
            for x in nodes:
                walk(x, path)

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

    def mark(node: Node) -> None:
        nonlocal count
        count += 1
        p = node.pos
        object.__setattr__(node, "pos", Place(p.line, p.col, p.file, count))

    def walk(node: Node) -> None:
        if not isinstance(node, Form) or not node.items:
            if getattr(node, "decl", None) in animations:
                mark(node)
            return
        if getattr(node.items[0], "decl", None) in random:
            mark(node)
        head = _text(node.items[0])
        for k, x in enumerate(node.items):
            if head == "foreach" and k == 3:
                # Its count or its list comes before its copies.
                mark(node)
            if k > 0 or isinstance(x, Form):
                walk(x)
        if _body(node, bodies) is not None:
            mark(node)

    for form in _in_order(resolved):
        walk(form)


def _number(node: Node) -> int:
    return node.pos.number if isinstance(node.pos, Place) else 0


def _text(head: Node) -> str | None:
    return head.parts[0] if isinstance(head, Name) and len(head.parts) == 1 else None


def _declares_only(node: Form) -> bool:
    """Whether a form declares a function, a motif or a type, whose parts are read only where it is
    used. A function holds no call of a random function."""
    head = node.items[0]
    if isinstance(head, Form) and len(head.items) > 1 and _text(head.items[0]) == "type-apply":
        head = head.items[1]
    return _text(head) in ("motif", "variant", "animation", "func", "fn", "interface", "type")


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

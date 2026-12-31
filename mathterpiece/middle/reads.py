"""The checks of the reads of a source that need the model, where each copy of a foreach and of a
motif is written out and each read names the container that it reads."""

from mathterpiece.errors import CompileError
from mathterpiece.model import Expr, Model


def check_reads(model: Model) -> None:
    if model.early:
        name, pos = model.early[0]
        raise CompileError(
            f"no declaration of {name!r} comes before this use", pos, rules=("declare-before-use",)
        )
    if model.refused:
        rule, message, pos = model.refused[0]
        if rule == "writable-targets":
            raise CompileError(message, pos, rules=("writable-targets",))
        if rule == "known-durations":
            raise CompileError(message, pos, rules=("known-durations",))
        if rule == "group-rounds":
            raise CompileError(message, pos, rules=("group-rounds",))
        raise CompileError(message, pos, rules=("mtpc-functions",))
    check_cycles(model)


def check_cycles(model: Model) -> None:
    """Rule no-dependency-cycles: no container reads itself."""
    exprs = {}
    for i, obj in enumerate(model.objects):
        for label, a in obj.attrs.items():
            # The start of a free container is read when the page loads, so it makes a cycle too.
            e = a.expr if a.expr is not None else a.start
            if e is not None:
                exprs[(i, None if obj.kind == "variable" else label)] = e

    # The shapes in the body of a shape declared with a motif, which are attributes of it, and
    # which an argument of that shape reads before they are written out.
    inner = {
        (obj.parent, obj.name.rsplit(".", 1)[-1]): i
        for i, obj in enumerate(model.objects)
        if obj.parent is not None and obj.name is not None and obj.kind != "variable"
    }

    def reads(x, called: set):
        """What an expression reads, with the reads of each function that it calls once."""
        if isinstance(x, Expr):
            if x.op == "part" and isinstance(x.args[0], Expr) and x.args[0].op == "read":
                member = inner.get(tuple(x.args[0].args[:2]))
                if member is not None and isinstance(x.args[1], str):
                    yield (member, x.args[1])
            if x.op == "read":
                yield tuple(x.args[:2])
                if (x.args[0], "exists") in exprs:
                    # A shape that does not exist has no attributes (Rule exists-when).
                    yield (x.args[0], "exists")
                return
            if x.op == "obj" and (x.args[0], "exists") in exprs:
                # A read of a shape reads whether it exists (Rule no-dependency-cycles).
                yield (x.args[0], "exists")
            if x.op in ("call", "func") and isinstance(x.args[0], int):
                if x.args[0] not in called:
                    called.add(x.args[0])
                    yield from reads(model.functions[x.args[0]].body, called)
            yield from reads(x.args, called)
        elif isinstance(x, (tuple, list)):
            for y in x:
                yield from reads(y, called)

    done: set = set()
    for first in exprs:
        if first in done:
            continue
        # A long chain of reads would pass the depth that Python allows for its own calls.
        path, within = [(first, reads(exprs[first], set()))], {first}
        while path:
            container, rest = path[-1]
            d = next(rest, None)
            if d is None:
                path.pop()
                within.discard(container)
                done.add(container)
            elif d in within:
                obj = model.objects[d[0]]
                name = obj.name or f"a {obj.kind}"
                what = name if d[1] is None else f"{name}.{d[1]}"
                raise CompileError(
                    f"{what} reads itself through the values that it reads",
                    obj.pos,
                    rules=("no-dependency-cycles",),
                )
            elif d in exprs and d not in done:
                within.add(d)
                path.append((d, reads(exprs[d], set())))

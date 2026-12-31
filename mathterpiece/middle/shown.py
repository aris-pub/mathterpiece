"""The canvases of each control: those that show a container to which the control writes (Rules
mtpc-controls and controls-before-ready), found in the written entries of a .mtpc.

A container counts as shown when it is an attribute of a shape that the canvas may draw, or when the
value of such an attribute depends on it. An expression that names an entry counts as reading every
attribute of the entry, so a canvas may be found for a control that changes nothing in it, and none
is ever missed."""

from __future__ import annotations

from collections.abc import Iterator

# The attributes of a scene, a group or a shape declared with a motif that change how it is drawn.
PLACES = "shift-x shift-y rotate scale-x scale-y x y gap align fixed-size background".split()


def mark(entries: list[dict], functions: list[dict], types: list) -> None:
    """Gives every control its canvases."""
    shows = _Shown(entries, functions, types)
    canvases = {i: shows.of(o) for i, o in enumerate(entries) if o["kind"] == "canvas"}
    for o in entries:
        if "canvases" not in o:
            continue
        written = [ref for m in ("target", "low", "high") for ref in o.get(m, [])]
        written += shows.written(o.get("effect"), set())
        o["canvases"] = [
            c for c, seen in canvases.items() if any(shows.has(seen, ref) for ref in written)
        ]


class _Shown:
    def __init__(self, entries: list[dict], functions: list[dict], types: list):
        self.entries = entries
        self.functions = functions
        self.types = types

    def of(self, canvas: dict) -> set:
        """The containers that a canvas shows, each as (id, attribute)."""
        seen: set = set()
        whole: set = set()
        called: set = set()
        # The frame and the box of the canvas are no shape and no item (Rule controls-before-ready).
        todo = [canvas["items"]]
        while todo:
            for kind, x in self.parts(todo.pop()):
                if kind == "function" and x not in called:
                    called.add(x)
                    todo.append(self.functions[x]["body"])
                elif kind == "entry" and x not in whole:
                    whole.add(x)
                    o = self.entries[x]
                    todo += [["object", None, m] for m in (*o.get("members", ()), o.get("clip"))]
                    # The scene also has the variables that its body declares, which are drawn
                    # only where a shape reads them.
                    drawn = PLACES if o["kind"] == "scene" else o["attrs"]
                    todo += [["read", None, x, attr] for attr in drawn if attr in o["attrs"]]
                    todo += [o.get("value"), o.get("exists")]
                    if o["parent"] is not None:
                        # The frame of a group places its members, and its exists-when may hide
                        # them.
                        up = self.entries[o["parent"]]
                        places = [attr for attr in PLACES if attr in up["attrs"]]
                        todo += [["read", None, o["parent"], attr] for attr in places]
                        todo.append(up.get("exists"))
                elif kind == "read" and x not in seen:
                    seen.add(x)
                    i, attr = x
                    o = self.entries[i]
                    held = o.get("value") if attr is None else o["attrs"].get(attr)
                    # pos and shift stand for other attributes of the same entry.
                    todo.append(["object", None, i] if held is None else held)
        return seen

    def parts(self, x) -> Iterator[tuple]:
        """The containers, entries and functions that a part of an entry names."""
        if isinstance(x, dict):
            t = x.get("type")
            for form in ("free", "const"):
                if isinstance(t, int) and form in x and self.holds_entries(t):
                    yield from (("entry", i) for i in _ids(x[form]))
            for key, v in x.items():
                if key not in ("free", "const", "type"):
                    yield from self.parts(v)
            return
        if not isinstance(x, list) or not x:
            return
        if x[0] == "read" and len(x) == 4:
            yield "read", (x[2], x[3])
        elif x[0] == "object" and len(x) == 3:
            if x[2] is not None:
                yield "entry", x[2]
        elif x[0] == "value" and len(x) == 3 and isinstance(x[1], int):
            if self.holds_entries(x[1]):
                yield from (("entry", i) for i in _ids(x[2]))
        elif x[0] == "spread" and x[2][0] == "object":
            yield from (("read", ref) for ref in self.spread(x[2][2], x[3]))
        elif x[0] == "random" and len(x) in (6, 7):
            # The seed, and then the arguments and the parameters.
            yield "read", tuple(x[4])
            yield from self.parts(x[5:])
        elif x[0] in ("call", "function") and len(x) > 2 and isinstance(x[2], int):
            yield "function", x[2]
            yield from self.parts(x[3:])
        else:
            for v in x:
                yield from self.parts(v)

    def spread(self, i: int, label: str) -> Iterator[tuple]:
        """The containers that a spread over an entry reads (Rule spreads)."""
        for m in self.entries[i]["members"]:
            inner = self.entries[m]
            if label not in inner["attrs"] and "members" in inner:
                yield from self.spread(m, label)
            else:
                yield m, label

    def holds_entries(self, t: int) -> bool:
        """Whether a value of a type is an entry, or holds one."""
        written = self.types[t]
        if isinstance(written, str):
            return False
        head, *rest = written
        if head == "object":
            return True
        inner = rest if head == "union" else rest[:1] if head in ("list", "where") else []
        return any(self.holds_entries(i) for i in inner)

    def written(self, movement, called: set) -> list:
        """The targets of the moves of a movement. called holds the functions whose bodies were
        looked through already."""
        if not isinstance(movement, list) or not movement:
            return []
        if movement[0] == "object":
            return self.written(self.entries[movement[2]]["value"], called)
        if movement[0] == "move" and isinstance(movement[2], dict):
            return list(movement[2]["target"] or ())
        if movement[0] == "with-lag":
            return [ref for m in movement[2]["members"] for ref in self.written(m, called)]
        if movement[0] == "call" and isinstance(movement[2], int) and self.moves(movement[1]):
            if movement[2] in called:
                return []
            called.add(movement[2])
            return self.written(self.functions[movement[2]]["body"], called)
        if movement[0] == "if":
            # Its test may name a shape, which is no movement.
            movement = movement[3:]
        return [ref for x in movement for ref in self.written(x, called)]

    def moves(self, t: int) -> bool:
        """Whether a value of a type is a movement, or may be one."""
        head, *rest = self.types[t]
        if head == "union":
            return any(map(self.moves, rest))
        return head == "object" and rest[0] in ("movement", "movement-group")

    def has(self, seen: set, ref: list) -> bool:
        i, attr = ref[:2]
        if attr is None or attr in self.entries[i]["attrs"]:
            return (i, attr) in seen
        return any(j == i for j, _ in seen)


def _ids(v) -> Iterator[int]:
    if isinstance(v, list):
        for x in v:
            yield from _ids(x)
    elif isinstance(v, int) and not isinstance(v, bool):
        yield v

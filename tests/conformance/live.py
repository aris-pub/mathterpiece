"""The live model of a source, in the page's own runtime, for the conformance tests.

live(src) compiles a source and loads its .mtpc in the runtime of the page (web/src), with one
element for each view and each control. The tests then read the values that the page holds, write to
them, use the controls and let time pass:

    page = live("(real k 1) (real j (* 2 k)) (button b (jump k 5))")
    assert page["j"] == 2
    page.press("b")
    assert page["j"] == 10

One process of node (web/test/live-worker.mjs) serves every test of a run."""

import atexit
import json
import random
import subprocess
from fractions import Fraction
from pathlib import Path

from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write

WEB = Path(__file__).parent.parent.parent / "web"


class PageError(Exception):
    """An error of the runtime."""


class _Worker:
    def __init__(self):
        self.process = None

    def ask(self, **request):
        if self.process is None or self.process.poll() is not None:
            self.process = subprocess.Popen(
                ["node", "test/live-worker.mjs"],
                cwd=WEB,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )
            atexit.register(self.process.kill)
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise PageError("the runtime stopped")
        answer = json.loads(line)
        if "error" in answer:
            raise PageError(answer["error"])
        return answer.get("ok")


_worker = _Worker()


def _read(v):
    if isinstance(v, list):
        return [_read(x) for x in v]
    if isinstance(v, dict):
        if "complex" in v:
            return complex(*v["complex"])
        if "int" in v:
            return int(v["int"])
        if "ratio" in v:
            return Fraction(int(v["ratio"][0]), int(v["ratio"][1]))
        if "object" in v:
            return Object(v["name"])
        raise PageError(f"the runtime holds {v}")
    return v


class Object(str):
    """An object that a container holds, by its full name."""


class Page:
    def __init__(self, src: str, path: Path | None = None):
        doc = json.loads(write(compile_source(src, path=path)))
        found = _worker.ask(op="load", doc=doc)
        if found:
            raise PageError(str(found))

    def __getitem__(self, name: str):
        """The value of a variable, or of an attribute written OBJECT.ATTRIBUTE."""
        return _read(_worker.ask(op="get", name=name))

    def __setitem__(self, name: str, value) -> None:
        """Writes a value, as a writer with no guard does."""
        if isinstance(value, complex):
            value = {"complex": [value.real, value.imag]}
        _worker.ask(op="write", name=name, value=value)

    def values(self, *names: str) -> list:
        return [self[n] for n in names]

    def exists(self, name: str) -> bool:
        return _worker.ask(op="exists", name=name)

    def press(self, control: str, part: str = "button") -> None:
        """Clicks one input of a control, by its data-mtp-input name."""
        _worker.ask(op="press", name=control, input=part)

    def pointer(self, shape: str, kind: str, x: float = 0, y: float = 0, **init) -> None:
        """An event of the pointer on a shape as a canvas draws it. One pixel is one unit."""
        _worker.ask(op="pointerOn", shape=shape, type=f"pointer{kind}", x=x, y=y, init=init)

    def click(self, shape: str) -> None:
        self.pointer(shape, "down")
        self.pointer(shape, "up")

    def wait(self, seconds: float, step: float = 0.05) -> None:
        """Lets time pass, frame by frame."""
        _worker.ask(op="pass", seconds=seconds, step=step)

    def see(self, view: str) -> None:
        """The view comes into view for the first time."""
        _worker.ask(op="seen", name=view)

    def text(self, view: str) -> str | None:
        """The text that a readout or a display shows."""
        return _worker.ask(op="text", name=view)

    def drawn(self, shape: str) -> bool:
        """Whether a canvas draws a shape."""
        return _worker.ask(op="drawn", shape=shape)


def live(src: str, path: Path | None = None) -> Page:
    return Page(src, path)


class _Types:
    """The values of the types of a .mtpc, by Rule mtpc-types and Rule mtpc-conditions."""

    def __init__(self, doc: dict, r: random.Random):
        self.types, self.objects, self.r = doc["types"], doc["objects"], r

    def show(self, t: int):
        kind = self.types[t]
        if isinstance(kind, str):
            return kind
        inside = [self.show(x) if isinstance(x, int) else x for x in kind[1:2]]
        return [kind[0], *inside, *kind[2:]]

    def core(self, t: int):
        kind = self.types[t]
        return self.core(kind[1]) if kind[0] in ("where", "modular") else kind

    def number(self, v):
        """A value that the worker gives, as a number, or None when it is none."""
        if isinstance(v, bool):
            return None
        if isinstance(v, dict):
            v = _read(v) if "int" in v or "ratio" in v else None
        return v if isinstance(v, (int, float, Fraction)) else None

    def constant(self, c, t: int):
        """The c of a condition, as a number."""
        return Fraction(int(c[0]), int(c[1])) if self.core(t) == "ratio" else _whole(c)

    def holds(self, v, t: int) -> bool:
        kind = self.types[t]
        if isinstance(kind, str):
            n = self.number(v)
            pair = isinstance(v, list) and len(v) == 2 and None not in map(self.number, v)
            return {
                "none": v is None,
                "bool": isinstance(v, bool),
                "string": isinstance(v, str),
                "int": n is not None and n == int(n),
                "ratio": n is not None and not isinstance(n, float) or n == 0,
                "real": n is not None and abs(n) <= 1e150,
                "complex": isinstance(v, dict) and "complex" in v or n is not None,
                "point": pair,
                "color": isinstance(v, str) and v.startswith(("#", "color(", "light-dark(")),
            }[kind]
        head, *rest = kind
        if head == "list":
            return isinstance(v, list) and all(self.holds(x, rest[0]) for x in v)
        if head == "modular":
            return self.holds(v, rest[0]) and rest[1] <= self.number(v) < rest[2]
        if head == "where":
            return self.holds(v, rest[0]) and all(self.meets(v, c, rest[0]) for c in rest[1])
        if head == "union":
            return any(self.holds(v, m) for m in rest)
        if head == "object":
            # A record that a (rec …) makes is no entry of the file.
            # A value of an interface may also be a point, a color, a string or a list.
            made = isinstance(v, (list, str)) or isinstance(v, dict) and "other" in v
            entry = isinstance(v, dict) and "object" in v
            return made or entry and rest[0] in self.objects[v["object"]]["classes"]
        return isinstance(v, dict) and "function" in v

    def meets(self, v, condition: list, base: int) -> bool:
        op, c = condition
        if op == "length":
            return len(v) == c
        if op == "one-of":
            n = self.number(v)
            # A color, a point and a list are written in the .mtpc in another form than the page
            # holds them.
            return not isinstance(c[0], str | int | float | bool) or (
                n in [_whole(x) for x in c]
                if n is not None
                else v in c or self.core(base) == "color"
            )
        a, b = self.number(v), self.constant(c, base)
        return {">=": a >= b, ">": a > b, "<=": a <= b, "<": a < b}[op]

    def some(self, t: int):
        """A value of a type to write, or NOTHING for a type of which none is made here."""
        kind, r = self.types[t], self.r
        if kind == "ratio":
            n, d = r.choice([(0, 1), (1, 2), (-1, 3), (7, 1), (-40, 1), (355, 113)])
            return {"ratio": [str(n), str(d)]}
        if kind == "int":
            return r.choice([0, 1, -1, 2, 3, 7, -40, 1000, 10**9])
        if kind == "real":
            return r.choice([0, 1, -1, 0.5, 2, -3.25, 1e-9, 1e6, -1e12, 1e150, r.uniform(-9, 9)])
        if kind == "bool":
            return r.random() < 0.5
        if kind == "string":
            return r.choice(["", "a", "x", "some text", "\u00e9"])
        if kind == "none":
            return None
        if kind == "point":
            return [r.choice([0, 1, -2.5, 1e6]), r.choice([0, 1, 3, -1e6])]
        if kind == "complex":
            return {"complex": [r.choice([0, 1, -2.5]), r.choice([0, 1, 3])]}
        if kind == "color":
            return r.choice(["#ff0000ff", "#00000000", "light-dark(#000000ff, #ffffffff)"])
        head, *rest = kind
        if head == "list":
            items = [self.some(rest[0]) for _ in range(r.choice([0, 1, 2, 3, 5]))]
            return NOTHING if NOTHING in items else items
        if head == "modular":
            return (
                r.uniform(rest[1], rest[2]) if self.types[rest[0]] == "real" else r.choice([0, 5])
            )
        if head == "where":
            return NOTHING if self.empty(rest[0], rest[1]) else self.within(rest[0], rest[1])
        if head == "union":
            return self.some(r.choice(rest))
        if head == "object":
            ids = [i for i, o in enumerate(self.objects) if rest[0] in o["classes"]]
            return {"object": r.choice(ids)} if ids else NOTHING
        return NOTHING

    def empty(self, t: int, conditions: list) -> bool:
        """Whether no number meets the conditions. The spec does not state what a write to such a
        container does."""
        above = [self.constant(c, t) for op, c in conditions if op in (">=", ">")]
        below = [self.constant(c, t) for op, c in conditions if op in ("<=", "<")]
        return bool(above) and bool(below) and max(above) >= min(below)

    def within(self, t: int, conditions: list):
        """A value that a writer writes to a container with conditions: often an end of its range,
        and sometimes a value outside, which the runtime brings into the conditions."""
        for op, c in conditions:
            if op == "one-of":
                plain = isinstance(c[0], str | int | float | bool)
                return self.r.choice(c) if plain and self.core(t) != "color" else NOTHING
            if op == "length" and self.types[t][0] == "list":
                items = [self.some(self.types[t][1]) for _ in range(c)]
                return NOTHING if NOTHING in items else items
            if op not in ("length",) and self.r.random() < 0.6:
                v = self.constant(c, t) + self.r.choice([0, 1, -1])
                if self.core(t) == "ratio":
                    return {"ratio": [str(Fraction(v).numerator), str(Fraction(v).denominator)]}
                return {"int": str(v)} if isinstance(v, int) and abs(v) >= 2**53 else v
        return self.some(t)


NOTHING = object()
PAGE_KINDS = frozenset(
    """canvas readout display slider range-slider dial number-field text-field toggle select
    multi-select button play stepper""".split()
)
# How often a source is written to at random.
ROUNDS = 25


def _whole(c):
    return int(c) if isinstance(c, str) and c.lstrip("-").isdigit() else c


def sound(doc: dict) -> None:
    """Loads a .mtpc and writes values at random to its free containers, as any control may do.
    After each write every container holds a value of its type, or none while its shape does not
    exist, and no view and no control shows an error."""
    found = _worker.ask(op="load", doc=doc)
    assert not found, f"the page does not load the source: {found}"
    r = random.Random(json.dumps(doc["objects"], sort_keys=True))
    types = _Types(doc, r)
    containers = {
        (i, a): c
        for i, o in enumerate(doc["objects"])
        for a, c in [(None, o.get("value")), *o.get("attrs", {}).items()]
        if isinstance(c, dict)
    }
    free = [at for at, c in containers.items() if "free" in c or "free-from" in c]
    page = any(o["kind"] in PAGE_KINDS for o in doc["objects"])
    # A figure with thousands of containers takes seconds a round.
    rounds = min(ROUNDS, max(3, 5000 // max(len(containers), 1))) if free or page else 1
    for k in range(rounds):
        chosen = r.sample(free, r.randint(1, len(free))) if k and free else []
        used = None
        if k > rounds // 2:
            # The controls and the shapes of the page are used, and the movements run for a while.
            used = _worker.ask(op="use", pick=r.random(), x=r.randint(-9, 9), y=r.randint(-9, 9))
            _worker.ask(op="pass", seconds=r.choice([0, 0.1, 0.7]), step=0.05)
        writes = [
            (i, a, v)
            for i, a in chosen
            if (v := types.some(containers[i, a]["type"])) is not NOTHING
        ]
        got = _worker.ask(op="containers", doc=doc, writes=writes)
        said = f" after the writes {writes}" if writes else ""
        said += f" and a use of {used}" if used else ""
        assert not got["errors"], f"the page shows an error{said}: {got['errors']}"
        for i, a, there, read in got["values"]:
            name = f"{doc['objects'][i]['full-name'] or i}{'.' + a if a else ''}"
            assert "error" not in read, f"a read of {name} fails{said}: {read}"
            v, t = read["value"], containers[i, a]["type"]
            assert types.holds(v, t) or v is None and not there, (
                f"{name} holds {v}, which is not of its type {types.show(t)}{said}"
            )

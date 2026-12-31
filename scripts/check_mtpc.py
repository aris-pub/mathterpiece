"""Checks a .mtpc against docs/spec/compiled-format.md: the schema first, and then the rules that a
JSON schema cannot express. A compiler can run it on the files that it writes, and a runtime on the
files that its tests read.

Run: uv run python scripts/check_mtpc.py FILE.mtpc
"""

from __future__ import annotations

import json
import re
import sys
from math import gcd
from pathlib import Path

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.mtpc_schema import attributes  # noqa: E402

SCHEMA = Path(__file__).resolve().parents[1] / "docs" / "spec" / "mtpc.schema.json"
EXPRESSIONS = {"value", "read", "object", "local", "let", "if", "or?", "list", "point", "text"}
EXPRESSIONS |= {"rec", "part", "spread", "is", "check", "wrap", "function", "fn", "call"}
EXPRESSIONS |= {"random", "move", "with-lag"}
MADE_BY_RUNTIME = {"name", "members", "pos", "shift", "x", "y", "step", "playing"}


def is_expression(x) -> bool:
    return isinstance(x, list) and len(x) > 1 and isinstance(x[0], str) and x[0] in EXPRESSIONS


class Check:
    def __init__(self, doc: dict):
        self.doc = doc
        self.types = doc["types"]
        self.objects = doc["objects"]
        self.found: list[str] = []

    def fail(self, where: str, what: str) -> None:
        self.found.append(f"{where}: {what}")

    # Types and values

    def check_types(self) -> None:
        for i, t in enumerate(self.types):
            if t in self.types[:i]:
                self.fail(f"types/{i}", "the type is listed twice")
            if isinstance(t, str):
                continue
            head, *rest = t
            inner = {"list": rest[:1], "modular": rest[:1], "where": rest[:1], "union": rest}
            inside = rest[0] + [rest[1]] if head == "function" else inner.get(head, [])
            if any(j >= i for j in inside):
                self.fail(f"types/{i}", "a type inside it does not come before it")
            elif head == "where":
                for c in rest[1]:
                    if c[0] != "length":
                        for v in c[1] if c[0] == "one-of" else [c[1]]:
                            self.value(f"types/{i}", v, rest[0])

    def is_int(self, v) -> bool:
        if isinstance(v, str):
            return bool(re.fullmatch(r"-?[1-9][0-9]*", v)) and abs(int(v)) >= 2**53
        return isinstance(v, int) and not isinstance(v, bool) and abs(v) < 2**53

    def is_real(self, v) -> bool:
        return isinstance(v, int | float) and not isinstance(v, bool) and abs(v) <= 1e150

    def value(self, where: str, v, t: int) -> None:
        if not self.holds(v, t):
            self.fail(where, f"{json.dumps(v)} is not a value of {self.show(t)}")

    def holds(self, v, t: int) -> bool:
        kind = self.types[t]
        if isinstance(kind, str):
            return {
                "none": lambda: v is None,
                "bool": lambda: isinstance(v, bool),
                "string": lambda: isinstance(v, str),
                "int": lambda: self.is_int(v),
                "real": lambda: self.is_real(v),
                "ratio": lambda: (
                    isinstance(v, list)
                    and len(v) == 2
                    and all(map(self.is_int, v))
                    and int(v[1]) > 0
                    and gcd(int(v[0]), int(v[1])) == 1
                ),
                "complex": lambda: self.reals(v, 2),
                "point": lambda: self.reals(v, 2),
                "color": lambda: (
                    (self.reals(v, 4) or (self.reals(v, 8) and v[:4] != v[4:]))
                    and all(0 <= c <= 1 for c in v)
                ),
            }[kind]()
        head, *rest = kind
        if head == "list":
            return isinstance(v, list) and all(self.holds(x, rest[0]) for x in v)
        if head == "modular":
            return self.holds(v, rest[0]) and rest[1] <= float(v) < rest[2]
        if head == "where":
            return self.holds(v, rest[0]) and all(self.meets(v, c, rest[0]) for c in rest[1])
        if head == "union":
            if v is None:
                return any(self.types[m] == "none" for m in rest)
            others = [m for m in rest if self.types[m] != "none"]
            if len(others) == 1:
                return self.holds(v, others[0])
            tagged = isinstance(v, list) and len(v) == 2 and v[0] in range(len(rest))
            return tagged and rest[v[0]] in others and self.holds(v[1], rest[v[0]])
        if head == "object":
            if isinstance(v, list):
                # A value of an interface that is no object, written with its own type.
                own = self.types[v[0]] if len(v) == 2 and v[0] in range(len(self.types)) else None
                return own not in (None, "none") and own[0] != "object" and self.holds(v[1], v[0])
            known = isinstance(v, int) and not isinstance(v, bool) and 0 <= v < len(self.objects)
            return known and rest[0] in self.objects[v]["classes"]
        return False

    def reals(self, v, n: int) -> bool:
        return isinstance(v, list) and len(v) == n and all(map(self.is_real, v))

    def meets(self, v, condition: list, base: int) -> bool:
        op, c = condition
        if op == "length":
            return len(v) == c
        if op == "one-of":
            return v in c

        def number(x):
            return int(x[0]) / int(x[1]) if self.types[base] == "ratio" else float(x)

        a, b = number(v), number(c)
        return {">=": a >= b, ">": a > b, "<=": a <= b, "<": a < b}[op]

    def members(self, t: int) -> set[int]:
        """The types that a union is made of, or the one type."""
        written = self.types[t] if t < len(self.types) else None
        return set(written[1:]) if isinstance(written, list) and written[0] == "union" else {t}

    def show(self, t: int) -> str:
        kind = self.types[t]
        if isinstance(kind, str):
            return kind
        return "[" + " ".join(str(x) for x in kind) + "]"

    # Containers and expressions

    def container(self, where: str, c: dict) -> None:
        t = c["type"]
        if not self.type_exists(where, t):
            return
        for form in ("free", "const"):
            if form in c:
                self.value(where, c[form], t)
        for form in ("free-from", "const-from", "bound"):
            if form in c:
                self.expression(f"{where}/{form}", c[form], {})
                if c[form][0] in ("value", "object"):
                    self.fail(where, "an expression known when compiling is not folded")

    def type_exists(self, where: str, t: int) -> bool:
        if t < len(self.types):
            return True
        self.fail(where, f"there is no type {t}")
        return False

    def entry_exists(self, where: str, i: int) -> bool:
        if i < len(self.objects):
            return True
        self.fail(where, f"there is no entry {i}")
        return False

    def has_attribute(self, i: int, attr: str | None) -> bool:
        entry = self.objects[i]
        if attr is None or entry["kind"] == "variable":
            return attr is None and entry["kind"] == "variable"
        return (
            attr in entry["attrs"] or attr in attributes(entry["kind"]) or attr in MADE_BY_RUNTIME
        )

    def reference(self, where: str, ref: list) -> None:
        if self.entry_exists(where, ref[0]) and not self.has_attribute(ref[0], ref[1]):
            self.fail(where, f"entry {ref[0]} has no container {ref[1]!r}")

    def expression(self, where: str, e: list, names: dict[str, int]) -> None:
        form, t, *rest = e
        if not self.type_exists(where, t):
            return
        if form == "value":
            self.value(where, rest[0], t)
        elif form == "read":
            self.reference(where, rest)
        elif form == "object":
            if self.entry_exists(where, rest[0]):
                self.value(where, rest[0], t)
        elif form == "local":
            if rest[0] not in names:
                self.fail(where, f"no binding of {rest[0]!r} is around it")
            elif not self.members(t) <= self.members(names[rest[0]]):
                self.fail(where, f"{rest[0]!r} has another type where it is bound")
        elif form == "let":
            for name, value in rest[0]:
                self.expression(where, value, names)
                names = self.bind(where, names, name, value[1])
            self.expression(where, rest[1], names)
        elif form == "fn":
            for name, its_type in rest[0]:
                names = self.bind(where, names, name, its_type)
            self.expression(where, rest[1], names)
        elif form == "text":
            for part in rest[0]:
                if not isinstance(part, str):
                    self.expression(where, part[0], names)
        elif form == "rec":
            for attr, c in rest[1].items():
                if "bound" in c:
                    self.expression(f"{where}/{attr}", c["bound"], names)
                elif "const" in c:
                    self.container(f"{where}/{attr}", c)
                else:
                    self.fail(where, f"the attribute {attr!r} of a rec is neither const nor bound")
        elif form == "function":
            self.function_exists(where, rest[0])
        elif form == "call":
            called, positional, named = rest
            if is_expression(called):
                self.expression(where, called, names)
            else:
                self.function_exists(where, called)
                if isinstance(called, int) and called < len(self.doc["functions"]):
                    if len(positional) != len(self.doc["functions"][called]["params"]) or named:
                        self.fail(where, f"function {called} has other parameters")
            for arg in [*positional, *named.values()]:
                self.expression(where, arg, names)
        elif form == "random":
            self.reference(where, rest[2])
            for arg in [arg for args in rest[3:] for arg in args]:
                self.expression(where, arg, names)
        elif form == "move":
            m = rest[0]
            if m["target"] is None and (m["to"] or m["ease"] or m["path"]):
                self.fail(where, "a movement of none has only a duration and a lag")
            for ref in m["target"] or []:
                self.reference(where, ref)
            for part in ("to", "ease", "path"):
                if m[part]:
                    self.expression(f"{where}/{part}", m[part], names)
        elif form == "with-lag":
            if rest[0]["defaults"]["ease"]:
                self.expression(where, rest[0]["defaults"]["ease"], names)
            for i, member in enumerate(rest[0]["members"]):
                self.expression(f"{where}/{i}", member, names)
        else:
            if form == "is":
                self.type_exists(where, rest.pop())
            for part in rest:
                if is_expression(part):
                    self.expression(where, part, names)

    def bind(self, where: str, names: dict[str, int], name: str, t: int) -> dict[str, int]:
        self.type_exists(where, t)
        if name in names:
            self.fail(where, f"{name!r} is bound again inside its binding")
        return {**names, name: t}

    def function_exists(self, where: str, f) -> None:
        if isinstance(f, int) and f >= len(self.doc["functions"]):
            self.fail(where, f"there is no function {f}")

    # Entries

    def ids(self, where: str, ids: list[int]) -> None:
        for i in ids:
            self.entry_exists(where, i)

    def check_entries(self) -> None:
        shown: set[tuple[str, str]] = set()
        for i, entry in enumerate(self.objects):
            where = f"objects/{i}"
            kind = entry["kind"]
            key = (kind, entry["full-name"])
            if entry["full-name"] is not None and key in shown:
                self.fail(where, f"another {kind} has the name {entry['full-name']}")
            shown.add(key)
            self.parents(where, i)
            shared = self.doc["defaults"].get(kind, {})
            for attr in attributes(kind):
                if attr not in entry["attrs"] and attr not in shared:
                    self.fail(where, f"the attribute {attr!r} is missing")
            for attr, c in entry["attrs"].items():
                self.container(f"{where}/{attr}", c)
            if "exists" in entry:
                self.container(f"{where}/exists", entry["exists"])
            self.own_members(where, i, entry)

    def parents(self, where: str, i: int) -> None:
        seen = {i}
        at = self.objects[i]["parent"]
        while at is not None and self.entry_exists(where, at):
            if at in seen:
                self.fail(where, "it is its own parent, through other entries")
                return
            seen.add(at)
            at = self.objects[at]["parent"]

    def own_members(self, where: str, i: int, entry: dict) -> None:
        for m in ("members", "terms", "views", "canvases"):
            self.ids(f"{where}/{m}", entry.get(m, []))
        for m in ("members", "terms"):
            for j in entry.get(m, []):
                if j < len(self.objects) and self.objects[j]["parent"] != i and m == "members":
                    self.fail(where, f"entry {j} is a member and has another parent")
        for m in ("clip", "source"):
            if entry.get(m) is not None:
                self.entry_exists(f"{where}/{m}", entry[m])
        if entry["kind"] == "variable":
            self.container(f"{where}/value", entry["value"])
        elif "value" in entry:
            self.expression(f"{where}/value", entry["value"], {})
        for m in ("target", "low", "high"):
            for ref in entry.get(m, []):
                self.reference(f"{where}/{m}", ref)
        for item in entry.get("items", []):
            self.expression(f"{where}/items", item, {})
        for m in ("formula", "effect"):
            if m in entry:
                self.expression(f"{where}/{m}", entry[m], {})
        if "movement" in entry:
            names = {}
            if entry.get("as"):
                # A name that the movement does not read has a type that the file does not hold.
                names = {entry["as"]: self.types.index("point") if "point" in self.types else -1}
            self.expression(f"{where}/movement", entry["movement"], names)
            view = entry["parent"]
            if view is None or self.objects[view]["kind"] not in ("canvas", "display", "readout"):
                self.fail(where, "the parent of a listener is not a view")
        for guard in entry.get("guards", []):
            self.reference(f"{where}/guards", guard["container"])
            self.expression(f"{where}/guards", guard["limit"], {})
        for option in entry.get("options", []):
            for c in (option["value"], option["label"], option.get("exists")):
                if c:
                    self.container(f"{where}/options", c)

    def run(self) -> list[str]:
        self.check_types()
        if self.found:
            return self.found
        for kind, shared in self.doc["defaults"].items():
            for attr, c in shared.items():
                self.container(f"defaults/{kind}/{attr}", c)
        for i, f in enumerate(self.doc["functions"]):
            names: dict[str, int] = {}
            for name, t in f["params"]:
                names = self.bind(f"functions/{i}", names, name, t)
            self.type_exists(f"functions/{i}", f["result"])
            self.expression(f"functions/{i}", f["body"], names)
        self.check_entries()
        return self.found


def errors(doc) -> list[str]:
    """What breaks the format in a .mtpc read as JSON: nothing for a valid one."""
    validator = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    found = [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}"
        for e in validator.iter_errors(doc)
    ]
    return found or Check(doc).run()


def main() -> int:
    found = errors(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print("\n".join(found) if found else "valid")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

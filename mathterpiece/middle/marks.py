r"""The terms that the string of a formula marks with \term{N}{…} (Rule formula-terms)."""

from __future__ import annotations

import re

START = re.compile(r"\\term\{([^{}]*)\}\{")


class Mark:
    """A term: its name, the term around it, and its text as strings and the terms inside it."""

    def __init__(self, name: str | None, around: str | None):
        self.name = name
        self.around = around
        self.parts: list = []

    @property
    def holds(self) -> list[Mark]:
        return [p for p in self.parts if isinstance(p, Mark)]


def marks_of(tex: str) -> list[Mark]:
    """Each term of a string, in the order in which they start."""
    out: list[Mark] = []

    def read(i: int, into: Mark, closing: bool) -> int:
        depth, start = 0, i
        while i < len(tex):
            found = START.match(tex, i)
            if found:
                into.parts.append(tex[start:i])
                mark = Mark(found[1], into.name)
                out.append(mark)
                into.parts.append(mark)
                i = start = read(found.end(), mark, True)
                continue
            if tex[i] == "\\":
                i += 2
                continue
            if tex[i] == "{":
                depth += 1
            elif tex[i] == "}":
                if depth == 0 and closing:
                    into.parts.append(tex[start:i])
                    return i + 1
                depth -= 1
            i += 1
        into.parts.append(tex[start:])
        return i

    read(0, Mark(None, None), False)
    return out

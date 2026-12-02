"""Writes mathterpiece/middle/signatures.py, the signatures of the spec (the ```mtp-sig blocks of
docs/spec/*.md, notation in docs/spec/overview.md) as Python data, so that the new compiler reads
the heads, the positional arguments and the named arguments that the spec states, and no others.

tests/middle/test_signatures.py checks that the file equals what this script writes.

Run: uv run --no-project python scripts/spec_signatures.py
"""

from __future__ import annotations

import re
from pathlib import Path
from pprint import pformat

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec"
OUT = ROOT / "mathterpiece" / "middle" / "signatures.py"

BLOCK = re.compile(r"```mtp-sig\n(.*?)```", re.S)
POSITIONAL = re.compile(r"^([A-Z][A-Z0-9-]*)(?::(.*?))?([*+?])?$")


def forms(text: str) -> list[tuple[str, str | None]]:
    """The top-level forms of a signature block, as text, each with the result type written after
    it as :R, with comments left out."""
    text = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(";"))
    out, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch == "(":
            if depth == 0:
                start = i
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                result = None
                if text[i + 1 : i + 2] == ":":
                    j, d = i + 2, 0
                    while j < len(text) and (d > 0 or not text[j].isspace()):
                        d += text[j] in "(["
                        d -= text[j] in ")]"
                        j += 1
                    result = text[i + 2 : j]
                out.append((text[start : i + 1], result))
    return out


def items(form: str) -> list[str]:
    """The items of a form written as text: words and parenthesized groups, with a type written
    after a colon kept with its word."""
    inner = form[1:-1]
    out, depth, cur = [], 0, ""
    for ch in inner:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch.isspace() and depth == 0:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def positional(item: str) -> dict:
    """A positional argument such as TARGET:real, X:T?D or ITEMS:(A V)+."""
    name, _, rest = item.partition(":")
    mult = ""
    optional_default = None
    if "?" in rest and not rest.endswith(")"):
        rest, _, optional_default = rest.partition("?")
        mult = "?"
    elif rest.endswith(("*", "+")):
        rest, mult = rest[:-1], rest[-1]
    elif item.endswith(("*", "+")) and not rest:
        name, mult = name[:-1], item[-1]
    arg = {"name": name, "type": rest or None, "mult": mult}
    if optional_default:
        arg["default"] = optional_default
    return arg


def signature(form: str) -> tuple[str, dict]:
    head, *rest = items(form)
    sig: dict = {"positional": [], "named": {}, "like": []}
    for item in rest:
        if item.startswith("("):
            sub = items(item)
            label = sub[0]
            if label == "like":
                sig["like"].append(sub[1])
                continue
            if ":" in label:
                label, _, type_ = label.partition(":")
                sig["named"][label] = {"value": type_}
                if len(sub) > 1:
                    sig["named"][label]["default"] = " ".join(sub[1:])
            else:
                sig["named"][label] = {"args": [positional(x) for x in sub[1:]]}
        elif POSITIONAL.match(item.split(":")[0].rstrip("*+?")):
            sig["positional"].append(positional(item))
    return head, sig


def main() -> None:
    table: dict[str, dict] = {}
    for page in sorted(SPEC.glob("*.md")):
        for block in BLOCK.findall(page.read_text(encoding="utf-8")):
            for form, result in forms(block):
                head, sig = signature(form)
                sig["result"] = result
                sig["page"] = page.stem
                table.setdefault(head, [])
                table[head].append(sig)
    OUT.write_text(
        '"""The signatures of the spec, as data. Written by scripts/spec_signatures.py from the\n'
        'signature blocks of docs/spec/*.md: do not edit by hand."""\n\n'
        f"SIGNATURES = {pformat(table, width=100, sort_dicts=True)}\n",
        encoding="utf-8",
    )
    print(OUT)


if __name__ == "__main__":
    main()

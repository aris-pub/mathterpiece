"""What the conformance tests of docs/spec/world-model.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, free, in_folder, mtpc, obj, same_meaning

rule = pytest.mark.rule


def writes(target: str, to: str, shape: str) -> str:
    """A canvas of the scene s with a click on a shape that moves a target."""
    return f" (canvas v s (on-click {shape} (move {target} (to {to}) (duration 1))))"


def containers(d: dict) -> list:
    """Each container of a .mtpc: the value of each variable and each attribute of each object."""
    found = []
    for o in d["objects"]:
        if "value" in o:
            found.append(o["value"])
        found.extend(o.get("attrs", {}).values())
    return found


__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "free",
    "in_folder",
    "mtpc",
    "obj",
    "same_meaning",
    "rule",
    "writes",
    "containers",
]

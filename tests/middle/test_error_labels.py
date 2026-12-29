"""Every error of the compiler middle carries the label of a rule of the spec (Rule conformance,
docs/spec/compiler-runtime.md)."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
MIDDLE = ROOT / "mathterpiece" / "middle"


def _calls():
    for path in (MIDDLE.parent / "parse.py", *sorted(MIDDLE.glob("*.py"))):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Call) or len(node.args) < 2:
                continue
            f = node.func
            if (isinstance(f, ast.Attribute) and f.attr == "fail") or (
                isinstance(f, ast.Name) and f.id in ("CompileError", "ParseError")
            ):
                yield path, node


def _labels() -> set[str]:
    text = "".join(p.read_text() for p in (ROOT / "docs" / "spec").glob("*.md"))
    return set(re.findall(r"\{rule\} ([a-z0-9-]+)", text))


def test_every_error_carries_a_label():
    missing = []
    for path, node in _calls():
        message = ast.unparse(node.args[0])
        if message == "msg":
            continue
        if not any(k.arg == "rules" for k in node.keywords):
            missing.append(f"{path.name}:{node.lineno}")
    assert missing == []


def test_every_label_is_a_rule_of_the_spec():
    labels = _labels()
    for path, node in _calls():
        for k in node.keywords:
            if k.arg == "rules":
                for name in ast.literal_eval(k.value):
                    assert name in labels, f"{path.name}:{node.lineno}: {name}"


def test_no_step_after_the_prove_step_makes_an_error():
    """Rule step-rejects-or-passes (docs/spec/compiler-runtime.md)."""
    for path, node in _calls():
        assert path.name not in ("lower.py", "evaluate.py"), f"{path.name}:{node.lineno}"

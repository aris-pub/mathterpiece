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


# The labels that the compiler cites and that have no row on the page Errors, each with the reason.
# Each waits for a decision of the author: the compiler cites another label, or the page gets a row.
WAITING = {
    "built-ins": "the rule states no number of arguments: form-template does",
    "collection-signatures": "no source reaches the error: form-template refuses an empty defaults",
    "constraint-proof": "the rule only defines a proof: unproved-conditions states the error",
    "coordinates": "the rule is about the scene: the-types states that a point holds two reals",
    "default-attributes": "the rule only lists attributes: collection-defaults states the error",
    "functions": "the rule states no parts of a func: form-template and contexts do",
    "import-declares-names": "the rule is about the place of an import: import-form and"
    " import-puts-in state the errors",
    "import-files": "import-file-name states the error of a missing file, and a syntax error in"
    " a file breaks another rule",
    "known-when-compiling": "the rule only defines a term: it is cited beside the broken rule",
    "listener-arguments": "the row of form-template states the case, a named argument with no"
    " value",
    "live-model-access": "the rule states nothing about the items of a canvas: contexts does",
    "matching": "only the runtime matches values: signature-letters states the error",
    "movement-duration": "the row of writable-targets states the case, a const target",
    "number-field": "slider-and-dial states the error, also for a number field",
    "rand-module": "the row of animation-movements states the case, too many arguments",
    "shape-arguments": "always cited beside shape-signatures, which has the row",
    "type-notation": "the rule only lists the types: where-types-are-written states the error",
    "view-listener-arguments": "the row of form-template states the case, a named argument with no"
    " value",
}


def _cited() -> set[str]:
    """Every label that an error of the compiler can carry."""
    return {
        name
        for _, node in _calls()
        for k in node.keywords
        if k.arg == "rules"
        for name in ast.literal_eval(k.value)
    }


def _rows() -> set[str]:
    """Every label in the first column of a table of the page Errors."""
    text = (ROOT / "docs" / "spec" / "errors.md").read_text()
    return set(re.findall(r"^\| \{numref\}`([^`]+)` \|", text, re.M))


def test_every_label_that_the_compiler_cites_has_a_row_on_the_page_errors():
    assert sorted(_cited() - _rows() - WAITING.keys()) == []


def test_every_row_of_the_page_errors_names_a_rule():
    assert _rows()
    assert sorted(_rows() - _labels()) == []


def test_every_waiting_label_is_cited_and_has_no_row():
    assert sorted(WAITING.keys() - _cited()) == []
    assert sorted(WAITING.keys() & _rows()) == []


def test_no_step_after_the_prove_step_makes_an_error():
    """Rule step-rejects-or-passes (docs/spec/compiler-runtime.md)."""
    for path, node in _calls():
        assert path.name not in ("lower.py", "evaluate.py"), f"{path.name}:{node.lineno}"

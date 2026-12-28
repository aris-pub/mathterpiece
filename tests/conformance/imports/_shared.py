"""What the conformance tests of docs/spec/imports.md share: imports, sources and helpers."""

import tempfile
from pathlib import Path

import pytest

from mathterpiece.errors import CompileError

from ..support import REJECTION, ROOT, accepted, because, compile_error, in_folder

rule = pytest.mark.rule


def _case_blind() -> bool:
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "probe.mtp").write_text("", encoding="utf-8")
        return (Path(folder) / "PROBE.mtp").exists()


def rejected_in(folder: Path, files: dict[str, str], main: str) -> None:
    """Writes the files into the folder, and the rewrite or the prove step rejects main (Rule
    step-rejects-or-passes)."""
    with pytest.raises(CompileError) as e:
        in_folder(folder, files, main)
    because(e.value)


__all__ = [
    "tempfile",
    "Path",
    "pytest",
    "CompileError",
    "REJECTION",
    "ROOT",
    "accepted",
    "compile_error",
    "in_folder",
    "rule",
    "_case_blind",
    "rejected_in",
]

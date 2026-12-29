"""Every source of the repository compiles to a .mtpc that follows docs/spec/compiled-format.md, as
scripts/check_mtpc.py checks it."""

import json
import subprocess
from pathlib import Path

import pytest

from mathterpiece.middle import contract
from mathterpiece.middle.compile import compile_source
from scripts import check_mtpc

from ..live import sound
from ..support import ROOT

LISTED = subprocess.run(["git", "ls-files", "*.mtp"], cwd=ROOT, capture_output=True, text=True)
SOURCES = [
    f
    for f in LISTED.stdout.split()
    if not f.startswith("tests/malformed/") and f != "site/figures/roots-broken.mtp"
]


@pytest.mark.rule("conformance")
@pytest.mark.parametrize("source", SOURCES)
def test_the_mtpc_of_a_source_is_valid(source):
    path: Path = ROOT / source
    model = compile_source(path.read_text(encoding="utf-8"), path)
    doc = json.loads(contract.write(model))
    assert check_mtpc.errors(doc) == []
    sound(doc)

"""mathterpiece/middle/signatures.py holds the signatures of the spec as they are written now."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent


def test_the_signature_table_matches_the_spec(tmp_path):
    table = ROOT / "mathterpiece" / "middle" / "signatures.py"
    before = table.read_text(encoding="utf-8")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "spec_signatures.py")],
        check=True,
        capture_output=True,
    )
    after = table.read_text(encoding="utf-8")
    table.write_text(before, encoding="utf-8")
    assert after == before, "run scripts/spec_signatures.py: the signatures of the spec changed"

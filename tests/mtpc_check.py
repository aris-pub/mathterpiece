"""Checks an .mtpc document against mathterpiece/mtpc-today.schema.json, the schema of the files
that the compiler writes until it follows docs/spec/compiled-format.md (mtp-ydd4.18)."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).parent.parent
SPEC = ROOT / "docs" / "spec"
SCHEMA = json.loads((ROOT / "mathterpiece" / "mtpc-today.schema.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA)


def errors(doc) -> list[str]:
    return [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in VALIDATOR.iter_errors(doc)
    ]

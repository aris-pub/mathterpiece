"""Conformance tests of the rule correctly-rounded-reals (docs/spec/evaluation.md): each function on
reals results in the binary64 number nearest to the exact value, for the cases that
scripts/correct_cases.py works out. web/test/correct.test.ts checks the runtime with the same
cases."""

import json

import pytest

from mathterpiece.middle import correct

from ..support import ROOT

CASES = json.loads((ROOT / "tests" / "shared" / "correct.json").read_text(encoding="utf-8"))
NAMES = {"to-degrees": "to_degrees", "to-radians": "to_radians", "exp": "e_to", "log-base": "log"}


def result(name: str, args: list):
    if name == "complex-power":
        v = correct.complex_power(complex(*args[:2]), complex(*args[2:]))
        return None if v is None else [v.real, v.imag]
    v = getattr(correct, NAMES.get(name, name))(*args)
    return list(v) if isinstance(v, tuple) else v


@pytest.mark.rule("correctly-rounded-reals")
@pytest.mark.parametrize("name", CASES)
def test_the_nearest_binary64_number(name):
    assert [(args, result(name, args)) for args, _ in CASES[name]] == [
        (args, expected) for args, expected in CASES[name]
    ]

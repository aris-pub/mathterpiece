"""Conformance tests of the rule corrupt-mtpc (docs/spec/compiler-runtime.md). That no source of the
repository gives a corrupt .mtpc is checked in tests/conformance/compiled_format."""

from ..support import reads
from ._shared import EXAMPLES, _bound_slots, mtpc, pytest, rule


@rule("corrupt-mtpc")
class TestCorruptMtpc:
    @pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
    def test_every_bound_expression_reads_a_container(self, path):
        for o, slot in _bound_slots(mtpc(path.read_text(), path=path)):
            assert _depends(slot["bound"]), f"{o['name']} is bound but reads nothing"


def _depends(e) -> bool:
    """Whether an expression reads a container, a random value, a box or a function, which may."""
    return bool(reads(e)) or any(f"'{form}'" in str(e) for form in ("random", "object", "call"))

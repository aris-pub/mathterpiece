"""Conformance tests of the rule what-a-world-model-holds (docs/spec/world-model.md)."""

from ._shared import mtpc, rule

LIB = (
    "(real a 1 (const))\n(real b 2 (const))\n(motif dot () (circle c))\n"
    "(type small (real (>= 0)))\n(type big (real (>= 10)))\n"
)

MAIN = "(import lib)\n(real v (* 2 lib.a))\n(lib.small w 1)\n(scene s (lib.dot d))\n"


@rule("what-a-world-model-holds")
class TestWhatAWorldModelHolds:
    def test_every_variable_and_object_that_the_declarations_create(self):
        d = mtpc(
            "(real k 1) (font f) (color ink #'000000')"
            " (scene s (group g (circle c) (rect r)) (text t 'a'))"
            " (canvas v s) (readout o f'{k}')"
        )
        assert set(d["names"]) == {"k", "f", "ink", "s", "g", "c", "r", "t", "v", "o"}

    def test_every_type_that_the_declarations_create(self):
        d = mtpc("(type small (real (>= 0))) (small k 1) (motif m () (circle c)) (scene s (m mm))")
        assert {t["name"] for t in d["types"]} == {"small", "m"}

    def test_every_copy_that_a_foreach_makes(self):
        d = mtpc("(scene s (foreach i 3 (circle @'c-{i}')))")
        assert {"c-0", "c-1", "c-2"} <= set(d["names"])

    def test_every_shape_that_a_motif_declares(self):
        d = mtpc("(motif m () (circle c) (group h (rect r))) (scene s (m m1) (m m2))")
        assert {"m1.c", "m1.h", "m1.r", "m2.c", "m2.h", "m2.r"} <= set(d["names"])

    def test_the_imported_declarations_that_the_source_uses(self, tmp_path):
        (tmp_path / "lib.mtp").write_text(LIB, encoding="utf-8")
        main = tmp_path / "main.mtp"
        main.write_text(MAIN, encoding="utf-8")
        d = mtpc(MAIN, main)
        assert "lib.a" in d["names"] and "lib.b" not in d["names"]
        assert {t["name"] for t in d["types"]} == {"lib.dot", "lib.small"}

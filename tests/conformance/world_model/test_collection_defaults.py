"""Conformance tests of the rule collection-defaults (docs/spec/scene.md)."""

from ._shared import compile_error, free, mtpc, rule, same_meaning

MOTIF = "(motif m () (circle c) (circle d (fill #'0000ff')) (group h (circle e)) (text t 'a')) "


@rule("collection-defaults")
class TestCollectionDefaults:
    def test_defaults_on_a_group(self):
        same_meaning(
            "(scene s (group g (defaults (fill #'red')) (circle c (r 1)) (circle d (r 1) (fill "
            "#'blue'))))",
            "(scene s (group g (circle c (r 1) (fill #'red')) (circle d (r 1) (fill #'blue'))))",
        )

    def test_defaults_at_any_depth_the_nearest_collection_first(self):
        same_meaning(
            "(scene s (group g (defaults (fill #'red')) (group h (defaults (fill #'blue'))"
            " (circle c (r 1)))))",
            "(scene s (group g (group h (circle c (r 1) (fill #'blue')))))",
        )

    def test_a_default_that_no_collection_gives(self):
        compile_error("(scene s (group g (defaults (r 2)) (circle c)))")

    def test_pointer_events_in_defaults(self):
        same_meaning(
            "(scene s (group g (defaults (pointer-events false)) (circle c (r 1))))",
            "(scene s (group g (circle c (r 1) (pointer-events false))))",
        )

    def test_a_default_that_is_not_a_default_attribute_of_the_member(self):
        d = mtpc("(scene s (group g (defaults (stroke #'000000')) (text t 'a') (circle c)))")
        assert free(d, "t", "stroke") is None
        assert free(d, "c", "stroke") == [0, 0, 0, 1]

    def test_a_member_declared_with_a_motif(self):
        same_meaning(
            MOTIF + "(scene s (group g (defaults (fill #'ff0000')) (m mm)))",
            MOTIF + "(scene s (group g (m mm (defaults (fill #'ff0000')))))",
        )

    def test_a_member_declared_with_a_motif_that_has_defaults(self):
        same_meaning(
            MOTIF + "(scene s (group g (defaults (fill #'ff0000')) (m mm (defaults (stroke"
            " #'000000')))))",
            MOTIF + "(scene s (group g (m mm (defaults (stroke #'000000') (fill #'ff0000')))))",
        )

    def test_defaults_on_a_shape_declared_with_a_motif(self):
        d = mtpc(MOTIF + "(scene s (m mm (defaults (fill #'ff0000') (stroke #'000000'))))")
        assert free(d, "mm.c", "fill") == [1, 0, 0, 1]
        assert free(d, "mm.d", "fill") == [0, 0, 1, 1]
        assert free(d, "mm.e", "fill") == [1, 0, 0, 1]
        assert free(d, "mm.t", "fill") == [1, 0, 0, 1]
        assert free(d, "mm.c", "stroke") == [0, 0, 0, 1]
        assert free(d, "mm.t", "stroke") is None

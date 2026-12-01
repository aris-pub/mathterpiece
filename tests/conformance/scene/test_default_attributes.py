"""Conformance tests of the rule default-attributes (docs/spec/scene.md)."""

from ._shared import (
    BEZIER,
    FACE,
    SHAPES,
    compile_error,
    pytest,
    rule,
    same_attributes,
    same_meaning,
    scene,
)

PAINT = [
    "(fill #'ff0000')",
    "(stroke #'000000')",
    "(stroke-width 2)",
    "(opacity 0.5)",
    "(fill-opacity 0.5)",
    "(stroke-opacity 0.5)",
    "(dash {4 2} 1)",
    "(line-cap 'round')",
    "(line-join 'bevel')",
    "(drawn 0.5)",
    "(pointer-events false)",
]

TEXT = [
    "(fill #'ff0000')",
    "(opacity 0.5)",
    "(fill-opacity 0.5)",
    "(stroke-opacity 0.5)",
    "(pointer-events false)",
    "(halign 'middle')",
    "(valign 'top')",
]

NOT_ON_A_TEXT = [
    "(stroke #'000000')",
    "(stroke-width 2)",
    "(dash {4 2} 1)",
    "(line-cap 'round')",
    "(line-join 'bevel')",
    "(drawn 0.5)",
]

HEADS = ["(head-start 'bar')", "(head-end 'dart')", "(head-size 2)"]

NOT_A_DEFAULT_ATTRIBUTE = [
    "(x 1)",
    "(y 1)",
    "(pos [1 1])",
    "(shift-x 1)",
    "(shift-y 1)",
    "(shift [1 1])",
    "(rotate 30)",
    "(scale-x 2)",
    "(scale-y 2)",
    "(r 2)",
    "(width 2)",
    "(from [1 1])",
    "(points {[0 0]})",
    "(value 'a')",
    "(doc 'a')",
    "(gap 1)",
    "(align 'top')",
    "(clip (rect w))",
]


def _set(member: str, item: str) -> None:
    """A default of a group sets the item on its member as the member's own item would."""
    same_attributes(
        scene(f"(group g (defaults {item}) {member})"), scene(f"(group g {member[:-1]} {item}))")
    )


def _not_set(member: str, item: str) -> None:
    """A default of a group leaves the member as it is with no defaults."""
    same_attributes(scene(f"(group g (defaults {item}) {member})"), scene(f"(group g {member})"))


@rule("default-attributes")
class TestDefaultAttributes:
    @pytest.mark.parametrize("kind", [k for k in SHAPES if k != "text"])
    @pytest.mark.parametrize("item", PAINT)
    def test_the_attributes_of_like_shape_except_the_frame(self, kind, item):
        _set(SHAPES[kind], item)

    @pytest.mark.parametrize("item", TEXT)
    def test_the_default_attributes_of_a_text(self, item):
        _set(SHAPES["text"], item)

    @FACE
    def test_the_face_of_a_text(self):
        _set(SHAPES["text"], "(face (font_ (size 30)))")

    @pytest.mark.parametrize("item", NOT_ON_A_TEXT)
    def test_the_stroke_of_a_text_is_not_a_default_attribute(self, item):
        _not_set(SHAPES["text"], item)

    @pytest.mark.parametrize("kind", ["line", "polyline", "arc"])
    @pytest.mark.parametrize("item", HEADS)
    def test_the_heads(self, kind, item):
        _set(SHAPES[kind], item)

    @BEZIER
    @pytest.mark.parametrize("item", HEADS)
    def test_the_heads_of_a_bezier(self, item):
        _set("(bezier k)", item)

    @pytest.mark.parametrize("kind", ["circle", "rect", "ellipse", "ring", "triangle", "polygon"])
    @pytest.mark.parametrize("item", HEADS)
    def test_the_heads_are_not_default_attributes_of_a_shape_with_no_ends(self, kind, item):
        _not_set(SHAPES[kind], item)

    @pytest.mark.parametrize("kind", ["circle", "line"])
    @pytest.mark.parametrize("item", ["(halign 'middle')", "(valign 'top')"])
    def test_the_alignment_is_a_default_attribute_only_of_a_text(self, kind, item):
        _not_set(SHAPES[kind], item)

    def test_fixed_size_on_a_group(self):
        same_meaning(
            scene("(group g (defaults (fixed-size true)) (group k (circle c)))"),
            scene("(group g (group k (fixed-size true) (circle c)))"),
        )

    @pytest.mark.parametrize("item", NOT_A_DEFAULT_ATTRIBUTE)
    def test_an_item_that_is_no_default_attribute_of_any_kind(self, item):
        compile_error(scene(f"(group g (defaults {item}) (circle c))"))

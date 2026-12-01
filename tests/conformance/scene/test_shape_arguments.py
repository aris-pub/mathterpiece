"""Conformance tests of the rule shape-arguments (docs/spec/scene.md)."""

from ._shared import (
    BEZIER,
    FRAME,
    FRAMES,
    LIKE_SHAPE,
    OUTSIDE_UNIT,
    SHAPES,
    UNITS,
    accepted,
    compile_error,
    examples,
    given,
    pytest,
    rule,
    same_attributes,
    scene,
)

UNIT_ATTRIBUTES = ["opacity", "fill-opacity", "stroke-opacity", "drawn"]

WRONG = [
    "(fill 3)",
    "(stroke 'red')",
    "(stroke-width -1)",
    "(dash {-1 2})",
    "(dash 4)",
    "(line-cap 'flat')",
    "(line-join 'sharp')",
    "(pointer-events 1)",
]


def _with(short: str, items: str) -> str:
    """A declaration of a shape with some named arguments added."""
    return f"{short[:-1]} {items})"


@rule("shape-arguments")
class TestShapeArguments:
    @pytest.mark.parametrize("kind", SHAPES)
    def test_the_defaults_on_each_kind_of_shape(self, kind):
        short = SHAPES[kind]
        same_attributes(scene(short), scene(_with(short, LIKE_SHAPE)))

    @BEZIER
    def test_the_defaults_on_a_bezier(self):
        same_attributes(scene("(bezier k)"), scene(_with("(bezier k)", LIKE_SHAPE)))

    @FRAMES
    @pytest.mark.parametrize("kind", ["circle", "text", "line"])
    def test_the_frame_has_defaults(self, kind):
        short = SHAPES[kind]
        same_attributes(scene(short), scene(_with(short, FRAME)))

    @FRAMES
    def test_a_shape_takes_no_translate_and_no_transform(self):
        compile_error(scene("(circle c (translate [1 2]))"))
        compile_error(scene("(circle c (transform (rotate 30)))"))

    @pytest.mark.parametrize("attr", UNIT_ATTRIBUTES)
    @examples(20)
    @given(UNITS)
    def test_a_value_from_0_to_1(self, attr, u):
        accepted(scene(f"(circle c ({attr} {u!r}))"))

    @pytest.mark.parametrize("attr", UNIT_ATTRIBUTES)
    @examples(20)
    @given(OUTSIDE_UNIT)
    def test_a_value_outside_0_to_1(self, attr, u):
        compile_error(scene(f"(circle c ({attr} {u!r}))"))

    @pytest.mark.parametrize("item", WRONG)
    def test_a_value_of_the_wrong_type(self, item):
        compile_error(scene(f"(circle c {item})"))

    def test_the_choices_of_line_cap_and_line_join(self):
        for cap in ("butt", "round", "square"):
            accepted(scene(f"(circle c (line-cap '{cap}'))"))
        for join in ("miter", "round", "bevel"):
            accepted(scene(f"(circle c (line-join '{join}'))"))

    @pytest.mark.parametrize("kind", SHAPES)
    def test_each_kind_of_shape_takes_every_argument(self, kind):
        items = (
            "(fill none) (stroke #'000000') (stroke-width 2) (opacity 0.5) (fill-opacity 0.5)"
            " (stroke-opacity 0.5) (dash {1 2} 3) (line-cap 'round') (line-join 'bevel')"
            " (drawn 0.5) (pointer-events false)"
        )
        accepted(scene(_with(SHAPES[kind], items)))

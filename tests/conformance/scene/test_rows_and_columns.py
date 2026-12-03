"""Conformance tests of the rule rows-and-columns (docs/spec/scene.md).

The runtime places the members of a row and of a column, so these tests check what the compiler
accepts, and the layout that it writes in the .mtpc for the runtime."""

from ._shared import accepted, compile_error, mtpc, obj, pytest, rule, scene


def _layout(src: str) -> dict:
    """The layout of the row g, with a gap or an align that reads an attribute of g replaced by
    the value of that attribute, since gap and align are attributes of g (Rule
    collection-signatures)."""
    d = mtpc(src)
    g = obj(d, "g")

    def free(v: dict):
        read = v.get("bound")
        if read is not None and read[0] == "read" and read[2] == d["names"]["g"]:
            return g["attrs"][read[3]]["free"]
        return v["free"]

    return {k: free(v) if isinstance(v, dict) else v for k, v in g["layout"].items()}


@rule("rows-and-columns")
class TestRowsAndColumns:
    def test_a_row(self):
        src = scene("(row g (gap 2) (align 'top') (circle a) (rect b) (circle c))")
        assert _layout(src) == {"axis": "row", "gap": 2, "align": "top"}

    def test_a_column(self):
        src = scene("(column g (gap 0.5) (circle a) (rect b))")
        assert _layout(src) == {"axis": "column", "gap": 0.5, "align": "middle"}

    def test_a_group_has_no_layout(self):
        assert "layout" not in obj(mtpc(scene("(group g (circle a) (rect b))")), "g")

    def test_a_member_that_may_not_exist(self):
        accepted(
            scene("(bool on true) (row g (gap 2) (circle a) (circle|none b) (exists-when b on))")
        )

    def test_a_member_with_its_own_position_and_frame(self):
        accepted(scene("(row g (circle a (x 3) (y 1)) (rect b (x -2)))"))

    @pytest.mark.parametrize("head", ["row", "column"])
    def test_a_text_in_a_row_or_a_column(self, head):
        compile_error(scene(f"({head} g (circle a) (text t 'a'))"))

    @pytest.mark.parametrize("head", ["row", "column"])
    def test_a_text_at_any_depth(self, head):
        compile_error(scene(f"({head} g (circle a) (group h (group k (text t 'a'))))"))
        compile_error(f"(motif m () (text t 'a')) {scene(f'({head} g (circle a) (m mm))')}")

    def test_a_text_next_to_a_row(self):
        accepted(scene("(group h (row g (circle a) (circle b)) (text t 'a'))"))

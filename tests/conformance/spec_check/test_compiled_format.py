"""Rules of docs/spec/compiled-format.md, checked from the text of the spec alone."""

import json

import pytest

from ..support import raw_mtpc

rule = pytest.mark.rule


def last(src: str) -> dict:
    """The entry of the last declaration of a source."""
    return raw_mtpc(src)["objects"][-1]


def inside(part, head: str) -> list:
    """Each expression of one form in a part of a .mtpc."""
    if isinstance(part, dict):
        return [x for v in part.values() for x in inside(v, head)]
    if not isinstance(part, list):
        return []
    return ([part] if part[:1] == [head] else []) + [x for y in part for x in inside(y, head)]


@rule("mtpc-values", "mtpc-containers")
class TestValues:
    @pytest.mark.parametrize(
        ("declared", "value"),
        [
            ("(int v 9007199254740991)", 9007199254740991),
            ("(int v 9007199254740992)", "9007199254740992"),
            ("(int v -9007199254740992)", "-9007199254740992"),
            ("(ratio v (/ 6 -4))", [-3, 2]),
            ("(ratio v (/ 1 9007199254740992))", [1, "9007199254740992"]),
            ("(complex v 2)", [2, 0]),
            ("(color v (light-dark #'red' #'red'))", [1, 0, 0, 1]),
            ("(color v (light-dark #'red' #'blue'))", [1, 0, 0, 1, 0, 0, 1, 1]),
            ("((modular int 0 12) v 13)", 1),
            ("(list[real|none] v {1 none})", [1, None]),
            ("(int|string v 'a')", [1, "a"]),
            ("(int|string|none v 'a')", [1, "a"]),
            ("(int|string|none v none)", None),
            ("(list[int|string] v {3 'a'})", [[0, 3], [1, "a"]]),
            ("(list[string|color] v {'#ff0000ff' #'red'})", [[1, "#ff0000ff"], [0, [1, 0, 0, 1]]]),
        ],
    )
    def test_a_value(self, declared, value):
        assert last(declared)["value"]["free"] == value


@rule("mtpc-types")
class TestTypes:
    @pytest.mark.parametrize(
        "src",
        [
            "(interface sized (real width)) (sized z (if (> k 0) r (rec (real width k))))",
            "(interface sized (real width)) (list[sized] z {r (rec (real width k))})",
        ],
    )
    def test_no_member_of_a_union_is_another_member(self, src):
        doc = raw_mtpc("(real k 1) (record r (real width 3)) " + src)
        unions = [t[1:] for t in doc["types"] if t[0] == "union"]
        assert all(len({json.dumps(doc["types"][m]) for m in u}) == len(u) for u in unions)


@rule("mtpc-expressions", "mtpc-folded")
class TestExpressions:
    @pytest.mark.parametrize(
        ("value", "name"),
        [("(map {k} sqrt)", "sqrt"), ("(sorted {k 1} -)", "-"), ("(map {k} abs)", "abs")],
    )
    def test_a_built_in_function_as_a_value(self, value, name):
        e = last("(real k 1) (list[real|none] v " + value + ")")["value"]["bound"]
        assert [f[2] for f in inside(e, "function")] == [name]

    def test_a_spread(self):
        e = last("(scene s (group g (circle a) (circle b))) (list[real] v g.r)")["value"]["bound"]
        assert (e[0], e[3]) == ("spread", "r")

    def test_a_list_of_shapes(self):
        e = last(
            "(real k 1) (scene s (circle a) (circle b))"
            "(real v (sum (map {a b} (fn ((circle c)) (* k c.r)))))"
        )["value"]["bound"]
        assert inside(e, "list") == []

    @pytest.mark.parametrize("item", ["g[1]", "g[-1]", "g.members[1]", "(. g 'b')"])
    def test_a_member_at_a_known_index(self, item):
        doc = raw_mtpc(f"(scene s (group g (circle a) (circle b))) (canvas v {item})")
        (e,) = doc["objects"][-1]["items"]
        assert (e[0], doc["objects"][e[2]]["name"]) == ("object", "b")

    def test_a_variable_in_a_canvas(self):
        items = last("(scene s (circle a)) (list[circle] xs {a}) (canvas v xs)")["items"]
        assert [(e[0], *e[2:]) for e in items] == [("read", 2, None)]


@rule("mtpc-calls", "mtpc-functions")
class TestCalls:
    def test_the_arguments_of_a_call(self):
        doc = raw_mtpc(
            "(real k 1) (func unused ((real x)) x) (func f ((real x) (real n 2)) (* x n))"
            "(real v (f k)) (list[real] w (range 0 k (num 3)))"
        )
        v, w = doc["objects"][-2]["value"]["bound"], doc["objects"][-1]["value"]["bound"]
        assert [f["name"] for f in doc["functions"]] == ["f"]
        assert (v[2], [a[0] for a in v[3]], v[3][1][2], v[4]) == (0, ["read", "value"], 2, {})
        assert (w[2], len(w[3]), list(w[4])) == ("range", 2, ["num"])


@rule("mtpc-controls")
class TestCanvasesOfAControl:
    SHAPES = (
        "(bool f false) (real k 1) (real d (* 2 k)) "
        "(scene s (circle a (x d)) (circle b) (group g (circle c)))"
    )

    @pytest.mark.parametrize(
        ("canvases", "control", "shown_by"),
        [
            ("(canvas v (if f a none)) (canvas w b)", "(toggle t f)", ["v"]),
            ("(canvas v (if f a none)) (canvas w b)", "(slider t k (from 0) (to 1))", ["v"]),
            ("(canvas v (if f a none)) (canvas w b)", "(slider t b.r (from 0) (to 1))", ["w"]),
            (
                "(canvas v s) (canvas w b)",
                "(button t (at-once (jump k 1) (jump b.r 2)))",
                ["v", "w"],
            ),
            ("(canvas v (rotate k) b)", "(slider t k (from 0) (to 1))", []),
            ("(canvas v (if (> (. g.r 0) 1) b none))", "(slider t c.r (from 0) (to 1))", ["v"]),
            ("(canvas v (if (> (. g.r 0) 1) b none))", "(slider t c.x (from 0) (to 1))", []),
        ],
    )
    def test_the_canvases_that_show_what_it_writes(self, canvases, control, shown_by):
        doc = raw_mtpc(f"{self.SHAPES} {canvases} {control}")
        ids = doc["objects"][-1]["canvases"]
        assert [doc["objects"][i]["name"] for i in ids] == shown_by

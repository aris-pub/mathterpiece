"""Conformance tests of the rule compiled-model (docs/spec/world-model.md)."""

from ._shared import containers, mtpc, obj, rule

SOURCE = (
    "(real a 1 (>= 0)) (real b (* 2 a)) (real c free@(* 3 a)) (real k const@4)"
    " (motif dot (((real (>= 0)) size 1)) (circle q (r size)))"
    " (scene s (group g (circle p (r a)) (rect r (width k))) (foreach i 2 (circle @'f-{i}'))"
    " (dot d (size b)))"
    " (canvas v s (on-click p (move a (to 2) (duration 1))))"
)


@rule("compiled-model")
class TestCompiledModel:
    def test_every_object_of_the_world_model_is_an_entry(self):
        d = mtpc(SOURCE)
        named = {"a", "b", "c", "k", "s", "g", "p", "r", "f-0", "f-1", "d", "d.q", "v"}
        assert named <= set(d["names"])

    def test_each_container_holds_its_value_or_its_expression(self):
        for container in containers(mtpc(SOURCE)):
            assert (
                len({"free", "free-from", "const", "const-from", "bound"} & set(container)) == 1
            ), container

    def test_a_free_container_holds_its_value(self):
        d = mtpc(SOURCE)
        assert obj(d, "a")["value"]["free"] == 1
        assert obj(d, "r")["attrs"]["width"]["const"] == 4

    def test_a_bound_container_holds_its_expression(self):
        d = mtpc(SOURCE)
        assert "bound" in obj(d, "b")["value"]
        assert "bound" in obj(d, "p")["attrs"]["r"]
        assert "bound" in obj(d, "d")["attrs"]["size"]

    def test_a_container_with_a_free_starting_value_holds_its_expression(self):
        assert "free-from" in obj(mtpc(SOURCE), "c")["value"]

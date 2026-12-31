"""Conformance tests of the rule motif-shapes (docs/spec/scene.md)."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source

from ..live import live
from ..support import because
from ._shared import (
    FRAME,
    accepted,
    compile_error,
    free,
    mtpc,
    obj,
    pytest,
    rule,
    scene,
    value,
    writes,
)

DOT = "(motif dot (((real (>= 0)) size 1)) (real twice (* 2 size)) (circle c (r size))) "


@rule("motif-shapes")
class TestMotifShapes:
    def test_a_parameter_holds_its_argument_and_is_free(self):
        d = mtpc(DOT + scene("(dot d1 (size 0.5) (x 2))"))
        assert free(d, "d1", "size") == 0.5
        accepted(DOT + scene("(dot d1 (size 0.5))") + writes("d1.size", "2", "d1"))

    def test_a_parameter_with_no_argument_holds_its_default(self):
        assert free(mtpc(DOT + scene("(dot d1)")), "d1", "size") == 1

    def test_a_parameter_whose_argument_reads_a_variable_is_bound(self):
        d = mtpc("(real k 2 (>= 0)) " + DOT + scene("(dot d1 (size k))"))
        assert "bound" in obj(d, "d1")["attrs"]["size"]
        compile_error(
            "(real k 2 (>= 0)) " + DOT + scene("(dot d1 (size k))") + writes("d1.size", "2", "d1")
        )

    def test_the_shapes_and_the_variables_of_the_body_are_attributes(self):
        src = DOT + scene("(dot d1 (size 0.5))")
        assert value(src + " (string v d1.c.name)", "v") == "c"
        accepted(src + " (real v d1.twice) (real w d1.c.r)")

    def test_a_shape_of_the_body_follows_the_parameter(self):
        d = mtpc(DOT + scene("(dot d1 (size 0.5))"))
        assert "bound" in obj(d, "d1.c")["attrs"]["r"]

    def test_x_and_y_are_reals_whose_default_is_0(self):
        d = mtpc(DOT + scene("(dot d1)", "(dot d2 (x 2) (y -1))"))
        assert (free(d, "d1", "x"), free(d, "d1", "y")) == (0, 0)
        assert (free(d, "d2", "x"), free(d, "d2", "y")) == (2, -1)
        compile_error(DOT + scene("(dot d1 (x 'a'))"))

    def test_the_frame(self):
        accepted(DOT + scene(f"(dot d1 {FRAME})"))
        d = mtpc(DOT + scene("(dot d1 (rotate 30))"))
        assert free(d, "d1", "rotate") == 30

    def test_defaults_and_a_clip_among_the_arguments(self):
        accepted(DOT + scene("(dot d1 (defaults (fill #'ff0000')) (clip (rect w (width 1))))"))

    def test_an_argument_that_is_no_parameter(self):
        compile_error(DOT + scene("(dot d1 (r 2))"))
        compile_error(DOT + scene("(dot d1 (fill #'ff0000'))"))

    def test_a_read_of_an_attribute_that_a_collection_may_set_is_a_spread(self):
        src = DOT + scene("(dot d1)")
        accepted(src + " (list[color|none] v d1.fill)")
        assert value(src + " (int v d1.fill.length)", "v") == 1

    def test_a_write_to_an_attribute_that_a_collection_may_set_is_a_spread(self):
        accepted(DOT + scene("(dot d1)") + writes("d1.fill", "#'ff0000'", "d1"))

    def test_an_attribute_that_is_neither(self):
        compile_error(DOT + scene("(dot d1)") + " (real v d1.r)")


@rule("motif-shapes")
class TestWritesToACopy:
    @pytest.mark.parametrize(
        "write",
        [
            "(button b (move d-0.a (to 2)))",
            "(button b (move g[0].a (to 2)))",
            "(canvas v s (foreach p g.members (on-click p (move p.a (to 2)))))",
            "(animation t ((m p)) (move p.a (to 2))) (button b (t d-0))",
        ],
    )
    @pytest.mark.parametrize("name", ["@'d-{i}'", "none"])
    def test_the_body_follows_a_parameter_that_a_writer_writes_to(self, write, name):
        if name == "none" and "d-0" in write:
            return
        d = mtpc(
            "(motif m ((real a 1)) (circle c (x a)))"
            f" (scene s (group g (foreach i 2 (m {name})))) {write}"
        )
        circles = [o for o in d["objects"] if o["kind"] == "circle"]
        assert all("bound" in o["attrs"]["x"] for o in circles) and len(circles) == 2


SHOWS = "(motif dot () (as self) (circle c) BODY) "
READS = [
    "(text t self.name)",
    "(text t f'the point {self.name}')",
    "(text t (let ((n self.name)) n))",
    "(text t (let ((q self)) (concat q.name '!')))",
    "(let ((n self.name)) (text t n))",
    "(text t ((fn ((shape p)) p.name) self))",
    "(string label self.name)",
    "(text t (if (none? self.name) self.name 'x'))",
]
MESSAGE = "dot shows its own name, so a shape declared with it needs a name: (dot NAME)"


def needs_a_name(src: str, path=None) -> str:
    with pytest.raises(CompileError) as e:
        compile_source(src, path=path)
    because(e.value)
    assert e.value.pos.file is None
    return e.value.msg


@rule("motif-shapes")
class TestAShapeWithNoNameWhoseBodyReadsItsName:
    @pytest.mark.parametrize("body", READS)
    def test_the_body_reads_it_where_none_is_not_allowed(self, body):
        motif = SHOWS.replace("BODY", body)
        assert needs_a_name(motif + "(scene s (dot_))") == MESSAGE
        accepted(motif + "(scene s (dot d1) (foreach i 2 (dot @'e-{i}')))")

    @pytest.mark.parametrize(
        "shapes",
        [
            "(dot none)",
            "(dot|none none)",
            "(dot a) (dot_)",
            "(group g (dot_))",
            "(foreach i 2 (dot_ (x i)))",
            "(let ((k 1)) (dot_ (x k)))",
            "(foreach i {} (dot_))",
        ],
    )
    def test_each_place_of_the_shape(self, shapes):
        assert needs_a_name(SHOWS.replace("BODY", READS[0]) + f"(scene s {shapes})") == MESSAGE

    def test_the_error_is_at_the_shape(self):
        src = SHOWS.replace("BODY", READS[0]) + "\n(scene s (dot a)\n  (dot_ (x 1)))"
        with pytest.raises(CompileError) as e:
            compile_source(src)
        assert (e.value.pos.line, e.value.pos.col) == (3, 3)

    def test_a_motif_in_a_motif(self):
        dot = SHOWS.replace("BODY", READS[0])
        outer = dot + "(motif outer () (as me) SHAPE (text t (or? me.name 'x'))) (scene s (outer_))"
        assert needs_a_name(outer.replace("SHAPE", "(dot_)")) == MESSAGE
        compile_source(outer.replace("SHAPE", "(dot d)"))
        own = outer.replace("SHAPE", "(dot d)").replace("(or? me.name 'x')", "me.name")
        assert needs_a_name(own).startswith("outer shows its own name")

    def test_a_variant(self):
        src = (
            SHOWS.replace("BODY", READS[0])
            + "(variant big () (dot_ (x 1))) (variant huge () (big_)) "
        )
        for v in ("big", "huge"):
            assert live(src + f"(scene s ({v} a)) (string|none n a.t.value)")["n"] == "a"
            assert needs_a_name(src + f"(scene s ({v}_))") == (
                f"dot shows its own name, so a shape declared with {v} needs a name: ({v} NAME)"
            )

    @pytest.mark.parametrize("start, m", [("(import lib)", "lib.dot"), ("(import lib dot)", "dot")])
    @pytest.mark.parametrize("name", ["dot", "(name 'dot')"])
    def test_a_motif_of_another_file(self, tmp_path, start, m, name):
        lib = SHOWS.replace("BODY", READS[0]).replace("motif dot", f"motif {name}")
        (tmp_path / "lib.mtp").write_text(lib, encoding="utf-8")
        path = tmp_path / "main.mtp"
        assert needs_a_name(f"{start} (scene s ({m}_))", path) == MESSAGE.replace("dot", m)
        compile_source(f"{start} (scene s ({m} a))", path=path)

    @pytest.mark.parametrize(
        ("body", "held"),
        [
            ("(text t (or? self.name 'x'))", "x"),
            ("(text t (if (none? self.name) 'x' self.name))", "x"),
            ("(text t (if (some? self.name) self.name 'x'))", "x"),
            ("(text t (if (= none self.name) 'x' self.name))", "x"),
            ("(text t (if (and (some? self.name) true) self.name 'x'))", "x"),
            ("(text t (if (not (is self.name string)) 'x' self.name))", "x"),
            ("(text t (let ((n self.name)) (if (none? n) 'x' n)))", "x"),
            ("(text t (f self))", "x"),
            ("(string|none label self.name) (text t (or? label 'x'))", "x"),
        ],
    )
    def test_a_body_that_allows_none(self, body, held):
        f = "(func f ((shape p)) (or? p.name 'x')) "
        src = f + SHOWS.replace("BODY", body) + "(scene s (dot_) (dot a)) "
        read = "(string|none n s.members[0].t.value) (string|none m a.t.value)"
        assert live(src + read).values("n", "m") == [held, "a"]

    def test_a_shape_that_may_not_exist(self):
        src = SHOWS.replace("BODY", "(text|none t self.name)") + "(scene s (dot_) (dot a)) "
        compile_source(src)

    def test_a_body_that_reads_no_name(self):
        accepted("(motif dot () (as self) (circle c) (text t f'{self.x}')) (scene s (dot_))")

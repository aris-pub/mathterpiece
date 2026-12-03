"""The .mtpc that the compiler writes follows docs/spec/compiled-format.md."""

import json

import pytest

from helpers import doc, error


def _types(x):
    """Every type written in a part of a document whose types are put back in place."""
    if isinstance(x, dict):
        for key in ("type", "result", "base"):
            if key in x and isinstance(x[key], (str, dict)):
                yield x[key]
        for v in x.values():
            yield from _types(v)
    elif isinstance(x, list):
        if len(x) >= 2 and isinstance(x[0], str) and isinstance(x[1], (str, dict)):
            yield x[1]
        for v in x:
            yield from _types(v)


def _named(t):
    """The names of declared types inside a type."""
    if isinstance(t, dict):
        if "named" in t:
            yield t["named"]
        for v in t.values():
            yield from _named(v)
    elif isinstance(t, list):
        for v in t:
            yield from _named(v)


class TestDeclaredTypes:
    """Rules mtpc-types and mtpc-declared-types."""

    def names(self, d):
        return {n for t in _types(d) for n in _named(t)}

    def test_a_shape_known_only_while_drawing_has_the_interface_shape(self):
        d = doc(
            """(bool b true)
(scene s (circle c (r 1)) (rect q (width 1) (height 1)))
(canvas v s (when b (if b c q)))"""
        )
        assert "shape" not in self.names(d)
        assert '{"interface": "shape"}' in json.dumps(d)

    def test_a_variant_is_declared_as_a_variant(self):
        d = doc(
            """(motif dot ((real size 1 (>= 0))) (circle c (r size)))
(variant big-dot () (dot_ (size 3)))
(scene s (big-dot b))"""
        )
        declared = {t["name"]: t for t in d["types"]}
        assert declared["big-dot"]["kind"] == "variant"
        assert declared["big-dot"]["base"] == {"named": "dot"}
        assert "size" in declared["big-dot"]["fixed"]

    def test_a_variant_of_a_shape_kind(self):
        d = doc(
            """(variant faint-dot () (circle_ (opacity 0.5)))
(scene s (faint-dot b (r 2)))"""
        )
        declared = {t["name"]: t for t in d["types"]}
        assert declared["faint-dot"]["kind"] == "variant"
        assert declared["faint-dot"]["base"] == {"shape": "circle"}
        assert declared["faint-dot"]["fixed"] == ["opacity"]

    def test_the_text_and_the_face_that_a_variant_sets_are_fixed(self):
        d = doc(
            """(font code (family 'mono'))
(variant label () (text_ 'hi' (face code) (pos [3 4])))
(scene s (label t))"""
        )
        declared = {t["name"]: t for t in d["types"]}
        attrs = d["objects"][d["names"]["t"]]["attrs"]
        fixed = ["font", "value", "x", "y"]
        assert declared["label"]["fixed"] == fixed
        assert sorted(a for a, p in attrs.items() if p.get("fixed")) == fixed

    def test_a_seed_is_of_type_rand_seed(self):
        for src, seed in (
            ("(import rand rand)\n(rand-seed dots 7)\n(real a (rand 0 1 (seed dots)))", "dots"),
            ("(import rand rand)\n(real a (rand))", "rand.seed"),
        ):
            d = doc(src)
            assert self.names(d) <= {t["name"] for t in d["types"]}
            assert d["objects"][d["names"][seed]]["value"]["type"] == "rand-seed"
            read = d["objects"][d["names"]["a"]]["value"]["bound"][3]
            assert read[:3] == ["read", "rand-seed", d["names"][seed]]


def _holds_none(t, declared):
    while isinstance(t, dict) and ("refine" in t or "named" in t):
        t = t["refine"] if "refine" in t else declared[t["named"]]
    return t == "none" or isinstance(t, dict) and "union" in t


def _nones(x, declared, where=""):
    """Each place where null is written with a type that does not hold none."""
    if isinstance(x, dict):
        if "free" in x and x["free"] is None and not _holds_none(x["type"], declared):
            yield where
        for k, v in x.items():
            yield from _nones(v, declared, f"{where}/{k}")
    elif isinstance(x, list):
        if len(x) == 3 and x[0] == "lit" and x[2] is None and not _holds_none(x[1], declared):
            yield where
        for k, v in enumerate(x):
            yield from _nones(v, declared, f"{where}/{k}")


class TestNoneOnlyInTypesThatHoldIt:
    """Rules mtpc-values and mtpc-types: null is written only with a type that holds none."""

    def nones(self, src):
        d = doc(src)
        declared = {t["name"]: t.get("type") for t in d["types"]}
        return list(_nones(d["objects"], declared)) + list(_nones(d["functions"], declared))

    def test_a_readout_with_no_font(self):
        assert self.nones("(real x 1)\n(readout r f'{x}')") == []

    def test_the_duration_of_an_animation_with_no_end(self):
        src = """(real x 3)
(animation forever () (in-order (rounds none) (move x (to 4) (duration 1))))
(real|none d forever.duration)
(bool known (some? forever.duration))
(real|none sum (+ x forever.duration))"""
        assert self.nones(src) == []
        value = {o["name"]: o.get("value") for o in doc(src)["objects"]}
        assert value["d"]["free"] is None
        assert value["known"]["free"] is False


def _const(t) -> bool:
    return isinstance(t, dict) and ["const"] in t.get("constraints", [])


class TestFolded:
    """Rule mtpc-folded: a container whose value is known when compiling is written free."""

    def test_an_argument_that_is_an_entry(self):
        d = doc(
            """(interface inky (color ink) (color paper))
(record day (color ink #'#1f2a44') (color paper #'#f6f1e7'))
(motif card ((inky colors)) (circle face (r 1) (fill colors.paper) (stroke colors.ink)))
(scene s (card fixed (colors day)))"""
        )
        colors = d["objects"][d["names"]["fixed"]]["attrs"]["colors"]
        assert colors["free"] == {"ref": d["names"]["day"]}

    def test_a_list_of_entries(self):
        d = doc(
            """(scene s (circle c (r 1)) (circle e (r 2)))
(list[circle] both {c e})"""
        )
        both = d["objects"][d["names"]["both"]]["value"]
        assert both["free"] == [{"ref": d["names"]["c"]}, {"ref": d["names"]["e"]}]

    def test_a_bound_attribute_that_is_folded_is_const(self):
        d = doc("(real k const@1)\n(scene s (circle c (r (* 3 k)) (x 2)))")
        attrs = d["objects"][d["names"]["c"]]["attrs"]
        assert attrs["r"]["free"] == 3 and _const(attrs["r"]["type"])
        assert not _const(attrs["x"]["type"])

    def test_an_attribute_of_a_copy_that_a_writer_writes_to_is_not_const(self):
        d = doc(
            """(real start const@-2.6)
(scene s (foreach i 2 (circle @'c-{i}' (x free@start) (y start) (r 1))))
(canvas v s (on-ready (move c-0.x (to 2) (duration 1))))"""
        )
        for name in ("c-0", "c-1"):
            attrs = d["objects"][d["names"][name]]["attrs"]
            assert not _const(attrs["x"]["type"]) and _const(attrs["y"]["type"])

    def test_the_first_copy_of_a_chain_is_free(self):
        d = doc(
            """(real k 1)
(scene s (foreach i 2 (circle @'c-{i}' (r 1) (x (if (= i 0) 3 (* k @'c-{(- i 1)}'.x))))))
(canvas v s (on-drag c-0 c-0.pos))"""
        )
        attrs = {n: d["objects"][d["names"][n]]["attrs"] for n in ("c-0", "c-1")}
        assert attrs["c-0"]["x"]["free"] == 3 and not _const(attrs["c-0"]["x"]["type"])
        assert "bound" in attrs["c-1"]["x"]

    def test_an_attribute_that_a_variant_sets_is_const(self):
        d = doc("(variant v () (circle_ (opacity 0.5)))\n(scene s (v a (r 2)))")
        attrs = d["objects"][d["names"]["a"]]["attrs"]
        assert _const(attrs["opacity"]["type"]) and not _const(attrs["r"]["type"])

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (* 2 pi))",
            "(real v pi)",
            "(angle v (* 100 tau))",
            "(record p (real v euler))",
            "(func f ((real x)) (* x pi))\n(real v (f 2))",
            "(real k const@3)\n(func f ((real x)) (* x k))\n(real v (f 2))",
        ],
    )
    def test_a_variable_that_reads_only_constants_is_const(self, src):
        value = {(o["name"] or "").split(".")[-1]: o.get("value") for o in doc(src)["objects"]}
        assert "free" in value["v"] and _const(value["v"]["type"])

    @pytest.mark.parametrize(
        "src",
        ["(real v (* 2 3))", "(real v free@pi)", "(func f ((real x)) (* 2 x))\n(real v (f 2))"],
    )
    def test_a_variable_that_reads_no_constant_is_not_const(self, src):
        value = {o["name"]: o.get("value") for o in doc(src)["objects"]}
        assert "free" in value["v"] and not _const(value["v"]["type"])

    def test_a_bound_variable_that_is_folded_is_const(self):
        d = doc("(real k const@1)\n(real m (* 2 k))\n(real a 1)")
        value = {o["name"]: o.get("value") for o in d["objects"]}
        assert value["m"]["free"] == 2 and _const(value["m"]["type"])
        assert value["a"]["free"] == 1 and not _const(value["a"]["type"])


def _frames(x):
    """The frame of every read and box point in a part of a document."""
    if isinstance(x, dict):
        for v in x.values():
            yield from _frames(v)
    elif isinstance(x, list):
        if len(x) == 5 and x[0] == "read":
            yield x[4]
        if len(x) == 6 and x[0] == "anchor":
            yield x[5]
        for v in x:
            yield from _frames(v)


class TestEasesAndPaths:
    """Rule mtpc-transitions: the ease and the path of a movement keep the names that they read."""

    HEAD = """(real k 0) (real n 0.5 (>= 0) (<= 1)) (bool b true) (point p [0 0])
(func square ((unit t)) (* t t))
(animation slow ((ease f)) (move k (to 5) (duration 1) (ease f)))
"""

    def transition(self, rest):
        d = doc(self.HEAD + rest)
        return d, next(o for o in d["objects"] if o["kind"] == "transition")

    def ease(self, e):
        d, tr = self.transition(f"(button go (move k (to 5) (duration 1) (ease {e})))")
        steps = next(o for o in d["objects"] if o["kind"] == "animation")["steps"]
        assert steps[4] == tr["ease"]
        return d, tr["ease"]

    def test_an_fn_that_reads_a_let_name(self):
        d, ease = self.ease("(let ((c (* 0.5 n))) (fn ((unit t)) (* t c)))")
        assert ease["bound"][0] == "let"
        name = ease["bound"][2][0][0]
        assert ease["bound"][3][0] == "func" and ease["bound"][3][3] == [name]
        assert ease["deps"] == [[d["names"]["n"], None]]

    def test_a_choice_of_two_functions(self):
        d, ease = self.ease("(if b square (fn ((unit t)) t))")
        assert ease["bound"][0] == "if"
        assert [d["names"]["b"], None] in ease["deps"]

    def test_a_choice_known_when_compiling(self):
        d, ease = self.ease("(if true square (fn ((unit t)) t))")
        assert d["functions"][ease["func"]]["body"][2] == "*"

    def test_a_built_in_function(self):
        assert self.ease("sqrt")[1]["free"] == {"builtin": "sqrt"}

    def test_a_function_that_reads_no_name_from_around_it(self):
        assert self.ease("(fn ((unit t)) (* t n))")[1] == {"func": 0}

    def test_a_path_that_reads_a_let_name(self):
        path = "(let ((c (* 0.5 n))) (fn (u v e) (lerp u v (* c e))))"
        _, tr = self.transition(f"(button go (move p (to [1 2]) (duration 1) (path {path})))")
        assert tr["path"]["bound"][0] == "let"

    def test_a_path_of_lerp_is_null(self):
        _, tr = self.transition("(button go (move p (to [1 2]) (duration 1) (path lerp)))")
        assert tr["path"] is None

    def test_a_function_given_to_an_animation(self):
        _, tr = self.transition("(button go (slow square))")
        assert tr["ease"] == {"func": 0}

    def test_a_function_held_by_a_let_around_declarations(self):
        rest = (
            "(let ((f (fn ((unit t)) (* t n)))) (button go (move k (to 5) (duration 1) (ease f))))"
        )
        assert self.transition(rest)[1]["ease"] == {"func": 0}

    def test_the_ease_of_a_group_and_of_a_canvas(self):
        e = "(let ((c (* 0.5 n))) (fn ((unit t)) (* t c)))"
        group = f"(button go (in-order (defaults (ease {e})) (move k (to 5) (duration 1))))"
        canvas = f"(scene s (circle c (r 1))) (canvas v (toggle-duration 1) (toggle-ease {e}) s)"
        for rest in (group, canvas):
            assert self.transition(rest)[1]["ease"]["bound"][0] == "let"


class TestFramesAndDeps:
    """Rules mtpc-frames and mtpc-deps."""

    def test_every_read_in_a_function_is_in_the_frame_of_the_caller(self):
        d = doc(
            """(scene s (group g (circle c (r 1)) (circle e (r 2))))
(func far ((real k)) (+ c.x k))
(list[real] xs (map {1 2} (fn (k) (+ e.x k))))
(real y (far 1))"""
        )
        assert d["functions"]
        assert set(_frames(d["functions"])) == {"caller"}

    def test_a_colormap_reads_in_the_frame_of_the_caller(self):
        d = doc(
            """(real hue 0.5 (>= 0) (<= 1))
(colormap heat (0 #'#000000') (hue #'#ff0000'))
(scene s (circle c (r 1) (fill (heat 0.2))))"""
        )
        assert set(_frames(d["functions"])) <= {"caller"}

    def test_the_frame_attributes_of_a_shape_in_a_group(self):
        d = doc(
            """(real k 1)
(scene s (group g (circle c (r 1) (shift-x k))))"""
        )
        g, c = d["names"]["g"], d["names"]["c"]
        assert set(_frames(d["objects"][c]["attrs"])) == {g}

    def test_a_variable_of_the_body_of_a_motif_reads_in_the_frame_of_its_shape(self):
        d = doc(
            """(motif dot ((real size 1 (>= 0)))
  (real twice (* 2 size))
  (circle c (r twice)))
(scene s (group g (dot b (size 2))))"""
        )
        b = d["names"]["b"]
        assert set(_frames(d["objects"][b]["attrs"]["twice"])) == {b}

    def test_a_clip_reads_in_the_frame_of_its_collection(self):
        d = doc(
            """(real k 1 (>= 0))
(scene s (group g (clip (rect_ (width k) (height 1))) (circle c (r 1))))"""
        )
        g = d["names"]["g"]
        clip = d["objects"][d["objects"][g]["clip"]]
        assert set(_frames(clip["attrs"])) == {g}

    def test_a_let_around_declarations_is_a_variable(self):
        d = doc(
            """(real k 1)
(scene s (group g
  (let ((w (* 2 k)))
    (group h (circle c (r 1) (x w))))))"""
        )
        held = [o for o in d["objects"] if o.get("let")]
        assert len(held) == 1 and held[0]["name"] is None
        x = d["objects"][d["names"]["c"]]["attrs"]["x"]
        assert x["bound"][0] == "read" and x["bound"][2] == d["objects"].index(held[0])

    def test_a_part_of_an_entry_known_only_while_drawing_reads_only_what_it_may_be(self):
        d = doc(
            """(int k 0 (>= 0) (<= 1))
(scene s (group g (circle a (r 1)) (circle b (r 2))) (circle c (r 3)))
(real w (or? g.members[k].r 0))"""
        )
        deps = d["objects"][d["names"]["w"]]["value"]["deps"]
        n = d["names"]
        assert [n["c"], "r"] not in deps
        assert [n["a"], "r"] in deps and [n["b"], "r"] in deps

    def deps(self, src, name, attr=None):
        d = doc(src)
        o = d["objects"][d["names"][name]]
        slot = o["value"] if attr is None else o["attrs"][attr]
        ids = {i: n for n, i in d["names"].items()}
        return {(ids.get(i, i), a) for i, a in slot["deps"]}

    CIRCLES = "(scene s (group g (circle a (r 1)) (circle b (r 2))) (circle c (r 3)))\n"

    def test_a_member_chosen_while_drawing(self):
        src = "(int k 0 (>= 0) (<= 1))\n" + self.CIRCLES + "(real w (or? g[k].r 0))"
        assert self.deps(src, "w") == {("k", None), ("a", "r"), ("b", "r")}

    def test_a_parameter_is_one_of_its_arguments(self):
        src = (
            "(func px ((circle d)) (+ 1 d.x))\n"
            "(scene s (circle c (r 1)) (circle e (r 1) (x (px c))))"
        )
        deps = self.deps(src, "e", "x")
        assert ("c", "x") in deps and ("e", "x") not in deps

    def test_the_parameter_of_a_function_given_to_map_is_an_item_of_the_list(self):
        src = self.CIRCLES + "(list[real] rs (map g.members (fn p p.r)))"
        assert self.deps(src, "rs") == {("a", "r"), ("b", "r")}

    def test_a_position_chosen_while_drawing_depends_on_the_frames_around_it(self):
        src = "(int k 0 (>= 0) (<= 1))\n" + self.CIRCLES + "(point w (or? g[k].pos [0 0]))"
        deps = self.deps(src, "w")
        assert {("a", "x"), ("b", "y"), ("g", "translate"), ("g", "transform")} <= deps
        assert ("c", "x") not in deps

    def test_the_limit_of_a_guard_lists_what_it_reads_through_a_function(self):
        src = (
            "(func px ((circle d)) d.x)\n(real v 0)\n"
            "(scene s (circle c (r 1)) (circle e (r 1)))\n"
            "(slider sv v (from 0) (to 9) (<= v (px c)))"
        )
        d = doc(src)
        limit = d["objects"][d["names"]["sv"]]["conditions"][0]["limit"]
        assert [d["names"]["c"], "x"] in limit["deps"]

    def test_no_dep_is_the_value_of_a_variable_as_an_attribute(self):
        d = doc(
            """(motif dot ((real value 1)) (circle c (r 1)))
(real value 2)
(func read-value ((dot d)) d.value)
(scene s (dot b) (text t f'{(read-value b)}'))"""
        )
        for o in d["objects"]:
            for p in (o.get("attrs") or {}).values():
                for i, attr in p.get("deps", []):
                    if d["objects"][i]["kind"] == "variable":
                        assert attr is None


class TestMovementSteps:
    """Rule movement-steps: the members of one round of the effect."""

    def steps(self, effect):
        d = doc(f"(int m 1)\n(play film {effect})")
        animation = d["objects"][d["objects"][d["names"]["film"]]["animation"]]
        return animation["steps"]

    def test_a_jump_and_a_move_of_one_target_are_two_steps(self):
        steps = self.steps("(in-order (jump m 2) (move m (to 12) (duration 30)))")
        assert steps[0] == "in-order"
        assert [s[0] for s in steps[1:]] == ["move", "move"]
        assert [s[3] for s in steps[1:]] == [0, 30]

    def test_a_move_with_a_from_has_the_steps_of_its_in_order(self):
        sugar = self.steps("(move m (from 2) (to 12) (duration 30))")
        core = self.steps("(in-order (jump m 2) (move m (to 12) (duration 30)))")
        assert sugar == core

    def test_a_movement_with_a_from_inside_a_step_is_an_in_order_of_that_step(self):
        steps = self.steps("(in-order (move m (from 2) (to 12)) (wait 1))")
        assert [s[0] for s in steps[1:]] == ["in-order", "wait"]
        assert [s[0] for s in steps[1][1:]] == ["move", "move"]


class TestTermTex:
    """Rule terms: TEX is the attribute tex of the term, whatever expression gives it."""

    def tex(self, given, before=""):
        d = doc(f"{before}\n(formula f $'a \\term{{rel}}{{=}} b' (term rel {given}))")
        return next(o for o in d["objects"] if o["kind"] == "term")["attrs"].get("tex")

    def test_an_if(self):
        assert self.tex("(if (< q 0.5) '=' '<')", "(real q 1)")["bound"][0] == "if"

    def test_a_cond_before_an_attribute(self):
        tex = self.tex("(cond ((< q 0.5) '=') (else '<')) (fill #'red')", "(real q 1)")
        assert tex["bound"][0] == "if"

    def test_a_call_of_a_declared_function(self):
        assert self.tex("(g q)", "(real q 1)\n(func g ((real x)) (if (< x 0) '=' '<'))")

    def test_a_part_of_a_list(self):
        assert self.tex("ss[k]", "(int k 0 (>= 0) (<= 1))\n(list[string] ss const@{'=' '<'})")


class TestReadoutFont:
    """Rule mtpc-view-entries: a readout has the attribute font, which (font F) sets."""

    def font(self, given):
        d = doc(f"(font f (family 'serif')) (bool b true) (readout r 'a' (font {given}))")
        return next(o for o in d["objects"] if o["kind"] == "readout")["attrs"]["font"]

    def test_a_font(self):
        assert self.font("f") == {
            "type": "font",
            "bound": ["read", "font", 0, None, None],
            "deps": [[0, None]],
        }

    def test_a_font_with_no_name(self):
        assert self.font("(font_ (family 'mono'))")["free"]["family"] == "mono"

    def test_an_if_of_fonts(self):
        assert self.font("(if b f (font_))")["bound"][0] == "if"

    def test_a_value_that_is_no_font(self):
        error("(readout r 'a' (font 3))", "font")


class TestTypeOfShapesOfTwoKinds:
    """Rule mtpc-types: a value that may be a shape of several kinds has the interface shape."""

    SRC = "(bool t true) (scene s (circle c (r 1)) (rect w (width 1) (height 1)))"

    def test_an_if_between_a_circle_and_a_rect(self):
        d = doc(self.SRC + " (real q (. (if t c w) 'x'))")
        q = d["objects"][d["names"]["q"]]["value"]["bound"]
        assert q[0] == "part"
        assert q[2][:2] == ["if", {"interface": "shape"}]

    def test_a_list_of_a_circle_and_a_rect(self):
        d = doc(self.SRC + " (int i 0 (>= 0) (<= 1)) (real q (. (. {c w} i) 'x'))")
        assert '{"list": {"interface": "shape"}}' in json.dumps(d["objects"])

    def test_one_that_may_be_none(self):
        d = doc(self.SRC + " (real|none q (. (cond (t c) ((not t) w) (else none)) 'x'))")
        assert '{"union": [{"interface": "shape"}, "none"]}' in json.dumps(d["objects"])

    def test_an_if_between_shapes_of_two_motifs(self):
        d = doc(
            "(bool t true) (motif m () (circle c (r 1))) (motif n () (circle c (r 1)))"
            " (scene s (m a) (n b)) (real q (. (if t a b) 'x'))"
        )
        q = d["objects"][d["names"]["q"]]["value"]["bound"]
        assert q[2][:2] == ["if", {"interface": "shape"}]

    def test_an_if_between_a_bezier_and_a_line(self):
        d = doc(
            "(bool t true) (scene s (bezier c (from [0 0]) (to [1 1]) (controls {[0 1]}))"
            " (line l (from [0 0]) (to [1 1]))) (real q (. (if t c l) 'x'))"
        )
        q = d["objects"][d["names"]["q"]]["value"]["bound"]
        assert q[2][:2] == ["if", {"interface": "shape"}]

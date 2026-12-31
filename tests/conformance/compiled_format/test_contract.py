"""Conformance tests of the page Compiled format (docs/spec/compiled-format.md), run on the file
docs/spec/example.mtpc: scripts/check_mtpc.py accepts it, and refuses each change that breaks a
rule. The compiler and the page runtime write and read the older format until mtp-ydd4.18."""

import copy
import json

import pytest

from scripts import check_mtpc, mtpc_schema

from ..support import ROOT, accepted, raw_mtpc

rule = pytest.mark.rule
SPEC = ROOT / "docs" / "spec"
EXAMPLE = json.loads((SPEC / "example.mtpc").read_text(encoding="utf-8"))


@pytest.fixture
def d():
    return copy.deepcopy(EXAMPLE)


def entry(d: dict, full_name: str) -> dict:
    return next(o for o in d["objects"] if o["full-name"] == full_name)


def of_kind(d: dict, kind: str) -> dict:
    return next(o for o in d["objects"] if o["kind"] == kind)


def valid(d: dict) -> None:
    assert check_mtpc.errors(d) == []


def broken(d: dict) -> None:
    assert check_mtpc.errors(d) != []


@rule("mtpc-json")
class TestTheFile:
    def test_the_example_is_valid(self, d):
        valid(d)

    def test_its_source_compiles(self):
        accepted((SPEC / "example.mtp").read_text(encoding="utf-8"))

    def test_the_schema_is_the_one_that_the_script_writes(self):
        written = json.loads((SPEC / "mtpc.schema.json").read_text(encoding="utf-8"))
        assert written == mtpc_schema.schema()

    @pytest.mark.parametrize("member", ["mtpc", "types", "defaults", "functions", "objects"])
    def test_every_member_is_needed(self, d, member):
        del d[member]
        broken(d)

    def test_no_other_member(self, d):
        d["names"] = {}
        broken(d)


@rule("mtpc-objects")
def test_a_reference_is_the_id_of_an_entry(d):
    entry(d, "v")["items"][0][2] = len(d["objects"])
    broken(d)


@rule("mtpc-imported-declarations")
def test_only_the_imported_declarations_that_the_source_uses():
    d = raw_mtpc("(import eases cubic-out)\n(real k 0) (button b (move k (to 1) (ease cubic-out)))")
    assert "bounce" not in json.dumps(d)


@rule("mtpc-types")
class TestTypes:
    def test_each_type_is_listed_once(self, d):
        d["types"].append(d["types"][0])
        broken(d)

    def test_a_type_inside_another_comes_before_it(self, d):
        d["types"].append(["list", len(d["types"])])
        broken(d)


@rule("mtpc-conditions")
def test_the_number_of_a_condition_is_a_value_of_the_type(d):
    i = next(i for i, t in enumerate(d["types"]) if t[0] == "where")
    d["types"][i] = ["where", d["types"][i][1], [[">=", "zero"]]]
    broken(d)


@rule("mtpc-classes")
def test_an_object_is_in_a_type_only_by_its_classes(d):
    entry(d, "d1.face")["classes"] = []
    broken(d)


@rule("mtpc-values")
class TestValues:
    @pytest.mark.parametrize(
        "type_, good, bad",
        [
            ("none", [None], [0]),
            ("bool", [True], [1]),
            ("string", ["a"], [1]),
            ("int", [3, "9007199254740992"], [2**53, "3", 0.5]),
            ("ratio", [[1, 2], [-3, 1]], [[2, 4], [1, 0], 0.5]),
            ("real", [0.5, 3], ["1", 1e200]),
            ("complex", [[0, 1]], [[0]]),
            ("point", [[0, 1]], [[0, 1, 2]]),
            (
                "color",
                [[0, 0.5, 1, 1], [0, 0, 0, 1, 1, 1, 1, 1]],
                ["#ff0000ff", [0, 0, 0, 2], [0, 0, 0, 1, 0, 0, 0, 1]],
            ),
        ],
    )
    def test_a_value_is_written_by_its_type(self, d, type_, good, bad):
        if type_ not in d["types"]:
            d["types"].append(type_)
        t = d["types"].index(type_)
        for value in good:
            entry(d, "k")["value"] = {"type": t, "const": value}
            valid(d)
        for value in bad:
            entry(d, "k")["value"] = {"type": t, "const": value}
            broken(d)

    def test_a_union_of_two_types_and_none(self, d):
        for t in ("none", "string", "color"):
            if t not in d["types"]:
                d["types"].append(t)
        d["types"].append(["union", *(d["types"].index(t) for t in ("none", "string", "color"))])
        t = len(d["types"]) - 1
        for value in (None, [1, "red"], [2, [1, 0, 0, 1]]):
            entry(d, "k")["value"] = {"type": t, "free": value}
            valid(d)
        for value in ("red", [0, None], [2, "red"], [3, "red"]):
            entry(d, "k")["value"] = {"type": t, "free": value}
            broken(d)


@rule("mtpc-containers")
class TestContainers:
    def test_a_container_has_one_of_the_five_forms(self, d):
        entry(d, "k")["value"]["const"] = 1
        broken(d)

    def test_a_value_meets_the_conditions_of_its_container(self, d):
        entry(d, "k")["value"]["free"] = 4
        broken(d)


@rule("mtpc-folded")
def test_a_container_known_when_compiling_is_not_bound(d):
    value = entry(d, "k")["value"]
    entry(d, "k")["value"] = {"type": value["type"], "bound": ["value", value["type"], 1]}
    broken(d)


@rule("mtpc-expressions")
class TestExpressions:
    def test_an_unknown_form(self, d):
        entry(d, "twice")["value"]["bound"][0] = "assign"
        broken(d)

    def test_a_read_of_an_attribute_that_the_entry_does_not_have(self, d):
        entry(d, "d1.face")["attrs"]["r"]["bound"][3] = "radius"
        broken(d)


@rule("mtpc-locals")
def test_a_local_has_a_binding_around_it(d):
    of_kind(d, "on-drag")["as"] = "q"
    broken(d)


@rule("mtpc-calls")
def test_a_call_of_a_function_has_every_argument(d):
    call = entry(d, "now")["attrs"]["value"]["bound"][2][1][0]
    assert call[2] == 0
    call[3] = []
    broken(d)


@rule("mtpc-random-values")
def test_the_seed_is_a_container(d):
    t = d["types"].index("real")
    random = ["random", t, "rand", 0, [0, None], []]
    entry(d, "twice")["value"]["bound"] = random
    valid(d)
    random[4] = [2, None]
    broken(d)


@rule("mtpc-random-values")
def test_the_parameters_that_a_random_call_reads_are_expressions(d):
    t = d["types"].index("real")
    random = ["random", t, "rand", 0, [0, None], [], [["value", t, 1]]]
    entry(d, "twice")["value"]["bound"] = random
    valid(d)
    random[6] = [["local", t, "k"]]
    broken(d)
    random[6] = []
    broken(d)


@rule("mtpc-frames")
def test_the_frames_around_an_expression_are_reached_by_parent(d):
    around, at = [], entry(d, "d1.face")
    while at is not None:
        around.append(at["kind"])
        at = None if at["parent"] is None else d["objects"][at["parent"]]
    assert around == ["circle", "motif", "group", "scene"]
    entry(d, "s")["parent"] = d["objects"].index(entry(d, "d1.face"))
    broken(d)


@rule("mtpc-entries")
class TestEntries:
    @pytest.mark.parametrize("member", ["name", "full-name", "classes", "parent", "attrs"])
    def test_every_entry_has_these_members(self, d, member):
        del entry(d, "c")[member]
        broken(d)

    def test_two_entries_of_one_kind_have_two_full_names(self, d):
        entry(d, "twice")["full-name"] = "k"
        broken(d)


@rule("mtpc-attributes")
class TestAttributes:
    def test_an_attribute_that_no_entry_of_the_kind_has(self, d):
        entry(d, "ks")["attrs"]["width"] = entry(d, "ks")["attrs"]["from"]
        broken(d)

    def test_a_canvas_with_a_part_of_its_box(self, d):
        t = d["types"].index("real")
        attrs = entry(d, "v")["attrs"]
        attrs["x"] = {"type": t, "free": 0}
        broken(d)
        for name in ("y", "width", "height"):
            attrs[name] = {"type": t, "free": 1}
        valid(d)


@rule("mtpc-defaults")
def test_an_attribute_is_in_the_entry_or_in_the_defaults(d):
    del d["defaults"]["circle"]["opacity"]
    broken(d)


@rule("mtpc-exists")
def test_exists_is_a_container(d):
    t = d["types"].index("bool")
    entry(d, "c")["exists"] = {"type": t, "const": True}
    valid(d)
    entry(d, "c")["exists"] = True
    broken(d)


@rule("mtpc-kinds")
def test_a_member_of_a_group_has_the_group_as_its_parent(d):
    entry(d, "g")["members"].append(d["objects"].index(entry(d, "c")))
    broken(d)


@rule("mtpc-controls")
@pytest.mark.parametrize("member", ["target", "views", "canvases", "priority", "guards"])
def test_every_slider_has_these_members(d, member):
    del entry(d, "ks")[member]
    broken(d)


@rule("mtpc-listeners")
def test_only_an_on_pointermove_has_no_source(d):
    listener = of_kind(d, "on-drag")
    listener["source"] = None
    broken(d)
    listener["kind"] = "on-pointermove"
    listener["attrs"]["stop-propagation"] = listener["attrs"].pop("tap-to-move")
    valid(d)


@rule("mtpc-writers")
def test_a_guard(d):
    t = d["types"].index("real")
    guard = {"container": [0, None], "op": "<=", "limit": ["value", t, 2]}
    entry(d, "ks")["guards"] = [guard]
    valid(d)
    guard["op"] = "="
    broken(d)


@rule("mtpc-targets")
def test_a_target_is_a_list_of_containers(d):
    c = d["objects"].index(entry(d, "c"))
    entry(d, "ks")["target"] = [[c, "pos"], [0, None]]
    valid(d)
    entry(d, "ks")["target"] = [[c, "corner"]]
    broken(d)
    entry(d, "ks")["target"] = []
    broken(d)


@rule("mtpc-movements")
def test_a_movement_of_none_writes_nothing(d):
    group = entry(d, "grow")["effect"][2]
    pause = group["members"][1][2]
    assert pause["target"] is None
    pause["to"] = group["members"][0][2]["to"]
    broken(d)


@rule("mtpc-functions")
def test_a_function_reads_its_own_parameters(d):
    d["functions"][0]["params"] = [["y", d["types"].index("real")]]
    broken(d)

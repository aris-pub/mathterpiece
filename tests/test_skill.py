"""The code in the skill (skills/mathterpiece/), which an author gives to a coding agent.

A fenced block marked ```mtp is a whole source and must compile. A block marked ```mtp wrong must
give a CompileError or a ParseError. A comment before a table states how its code is checked:

    <!-- check: CONTEXT -->    each piece of code in the last column must compile
    <!-- wrong: CONTEXT -->    each piece in the first column must give an error, and each piece in
                               the second must compile
    <!-- silent: CONTEXT -->   each piece in the first two columns must compile

A piece in a table is no whole source, so CONTEXT names the place where it is written. The pieces
may read the names of the two blocks that come after <!-- names --> and <!-- shapes --> in
reference/forms.md."""

import re
from pathlib import Path

import pytest

from mathterpiece.build import compiled
from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import BUILTIN_FUNCTIONS, KEYWORDS, is_name
from mathterpiece.middle.rewrite import BUILTIN_TYPES
from mathterpiece.parse import LITERALS, ParseError

SKILL = Path(__file__).parent.parent / "skills" / "mathterpiece"
FORMS = SKILL / "reference" / "forms.md"

FENCE = re.compile(r"^```(\S*) ?(.*)\n((?:.*\n)*?)^```$", re.MULTILINE)
TABLE = re.compile(r"^<!-- (check|wrong|silent): (\S+) -->\n\n((?:\|.*\n)+)", re.MULTILINE)


def named_block(name):
    text = FORMS.read_text(encoding="utf-8")
    return re.search(rf"<!-- {name} -->\n\n```mtp\n(.*?)```", text, re.DOTALL)[1]


NAMES = named_block("names")
SHAPES = named_block("shapes")
OPEN_SCENE = SHAPES.rstrip().removesuffix(")")

CONTEXTS = {
    "source": "HERE",
    "top": NAMES + "HERE",
    "scene": NAMES + OPEN_SCENE + "HERE)\n(canvas v s)",
    "shape": NAMES + OPEN_SCENE + "(rect_ HERE))\n(canvas v s)",
    "line": NAMES + OPEN_SCENE + "(line_ HERE))\n(canvas v s)",
    "text": NAMES + OPEN_SCENE + "(text_ 'x' HERE))\n(canvas v s)",
    "value": NAMES + OPEN_SCENE + "(let ((it HERE)) (circle_)))\n(canvas v s)",
    "type": NAMES + "(func typed ((HERE it)) 1)",
    "canvas": NAMES + SHAPES + "(canvas v s HERE)",
    "display": NAMES + "(display shown eq HERE)",
    "control": NAMES + SHAPES + "(canvas v s)\n(slider by a (from 0) (to 5) HERE)",
    "movement": NAMES + SHAPES + "(canvas v s)\n(button go HERE (label 'go'))",
}


def fences():
    for path in sorted(SKILL.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        for m in FENCE.finditer(text):
            if m[1] == "mtp":
                line = text.count("\n", 0, m.start()) + 1
                yield pytest.param(m[2], m[3], id=f"{path.name}:{line}")


def cells():
    for path in sorted(SKILL.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        for m in TABLE.finditer(text):
            kind, context, table = m.groups()
            first = text.count("\n", 0, m.start(3)) + 1
            for k, row in enumerate(table.splitlines()):
                if k < 2:
                    continue
                columns = [re.findall(r"`([^`]+)`", c) for c in row.strip("|").split(" | ")]
                right = columns[-1:] if kind == "check" else columns[1:2]
                wrong = columns[:1] if kind == "wrong" else []
                right += columns[:1] if kind == "silent" else []
                for pieces, ok in [(right, True), (wrong, False)]:
                    for piece in sum(pieces, []):
                        place = f"{path.name}:{first + k}"
                        yield pytest.param(context, piece, ok, id=f"{place} {piece}")


@pytest.mark.parametrize(("mark", "src"), list(fences()))
def test_each_block_compiles_or_is_marked_wrong(mark, src):
    assert mark in ("", "wrong")
    if mark == "wrong":
        with pytest.raises((CompileError, ParseError)):
            compiled(src)
    else:
        compiled(src)


@pytest.mark.parametrize(("context", "piece", "ok"), list(cells()))
def test_each_piece_in_a_table_compiles_or_is_wrong(context, piece, ok):
    src = CONTEXTS[context].replace("HERE", piece)
    if ok:
        compiled(src)
    else:
        with pytest.raises((CompileError, ParseError)):
            compiled(src)


def test_each_mtp_fence_is_closed_and_seen():
    for path in SKILL.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        opened = len(re.findall(r"^ *```mtp", text, re.MULTILINE))
        assert opened == sum(m[1] == "mtp" for m in FENCE.finditer(text)), path.name


def test_each_marked_table_is_seen():
    for path in SKILL.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        marks = len(re.findall(r"<!-- (?:check|wrong|silent):", text))
        assert marks == len(TABLE.findall(text)), path.name


def test_the_skill_has_a_name_and_a_description_and_is_short_enough_to_load_whole():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    front = re.match(r"---\nname: mathterpiece\ndescription: (.+)\n---\n", text)
    assert front and len(front[1]) <= 1024
    assert len(text.splitlines()) <= 280


def test_the_list_of_names_that_are_taken_is_that_of_the_compiler():
    text = FORMS.read_text(encoding="utf-8")
    listed = re.search(r"<!-- taken -->\n\n```text\n(.*?)```", text, re.DOTALL)[1].split()
    words = KEYWORDS | BUILTIN_TYPES | BUILTIN_FUNCTIONS | LITERALS
    assert listed == sorted(w for w in words if w[0].isalpha() and not is_name(w))


def test_each_link_leads_to_a_file_and_a_heading_of_the_skill():
    for path in SKILL.rglob("*.md"):
        links = re.findall(r"\]\(([^)#:]*)(?:#([^)]+))?\)", path.read_text(encoding="utf-8"))
        for name, anchor in links:
            target = path.parent / name if name else path
            assert target.is_file(), f"{path.name}: {name}"
            headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.MULTILINE)
            slugs = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in headings}
            assert not anchor or anchor in slugs, f"{path.name}: {name}#{anchor}"

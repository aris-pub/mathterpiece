"""The Sphinx extension of the mtp site.

- The lexer `mtp` highlights code blocks written ```mtp.
- The directive `rule` states one rule of the spec. Rules are numbered by page, as 4.2 for the
  second rule of page 4, and cited by label with {numref}`label`, so a citation keeps working when
  rules are added or moved.
- The directive `mtp-example` compiles its source while the site is built and shows it highlighted,
  then live. A source that does not compile fails the build, so an example never goes stale.
- The directive `mtp-grammar` shows one section of the grammar, docs/spec/mtp.lark, as a list of
  productions in which each name links to its definition. tests/test_grammar.py checks the same
  file against the parser.
- The directives `mtp-signature`, `mtp-arguments` and `mtp-functions` make the pages of the forms in
  the docs: the signature of a form, a table of its arguments, and a table of functions. They read
  the signatures from the spec, so the types and the defaults of the docs are those of the spec.
- The directive `diagram` shows one SVG file as a numbered figure with a caption and a label, so
  that {numref}`label` cites it, and a link to the label opens the page at the figure.
- A link to a term of the glossary shows the term and its definition in a box as soon as the mouse
  is over it, or the link has the keyboard focus (_static/mtp-terms.js). The page carries them in
  the link's title, which the script removes so that the browser shows no tooltip of its own.
"""

import html
import json
import re
from pathlib import Path

from docutils import nodes
from docutils.parsers.rst import directives
from pygments.lexer import Lexer, RegexLexer, bygroups, default
from pygments.token import (
    STANDARD_TYPES,
    Comment,
    Error,
    Keyword,
    Name,
    Number,
    Operator,
    Punctuation,
    String,
    Text,
    Whitespace,
)
from sphinx import addnodes
from sphinx.application import Sphinx
from sphinx.domains.std import ProductionList
from sphinx.util.docutils import SphinxDirective

from mathterpiece import types
from mathterpiece.build import BuildError, compiled, runtime
from mathterpiece.middle.resolve import BUILTIN_FUNCTIONS, CONSTANTS, KEYWORDS
from mathterpiece.middle.rewrite import BUILTIN_TYPES

# The lexer takes its words from the compiler, so it stays in step with the language.
VIEWS = ("canvas", "readout", "display")
DECLARING = {
    *types.PRIMS,
    *types.SHAPES,
    *BUILTIN_TYPES,
    "row",
    "column",
    "dial",
    "range-slider",
    "number-field",
    "text-field",
    "select",
    "multi-select",
    "motif",
    "variant",
    "type",
    "interface",
    "palette",
    "parametric",
    "animation",
    "import",
    "var",
}
SPECIAL = {*(KEYWORDS - DECLARING), "defaults", "like", "modular", "is", "else"}
BUILTIN = {*BUILTIN_FUNCTIONS, "concat", "fmt", "=", "!="}
CONSTANT = {*CONSTANTS, "true", "false", "none", "self"}
# A name part as docs/spec/lexical.md defines it (rule name-characters), and the _ that may end
# the head of a form (rule name-underscore).
NAME = r"[A-Za-z][A-Za-z0-9-]*\??_?"
OPERATOR = r"!=|<=|>=|[-+*/^<>=]"
UREAL = r"([0-9]+\.?[0-9]*|\.[0-9]+)([eE][-+]?[0-9]+)?"


def _word(lexer, match):
    word = match.group(0).removesuffix("_")
    if word in CONSTANT:
        kind = Keyword.Constant
    elif word in DECLARING:
        kind = Keyword.Declaration
    elif word in SPECIAL:
        kind = Keyword
    elif word in BUILTIN:
        kind = Name.Builtin
    elif word in {"+", "-", "*", "/", "^", "=", "!=", "<", "<=", ">", ">=", "mod"}:
        kind = Operator
    else:
        kind = Name.Variable
    yield match.start(), kind, match.group(0)


class MtpSigLexer(RegexLexer):
    """Signatures, written ```mtp-sig (Overview, "How signatures are written"), with the token classes of
    editors/mtp-mode.el (the author, 2026-11-27): the head as a form head, a name in capitals as a
    declared name, an argument's name as a keyword argument, a type as a type, and a default as a
    number, a string or a constant. mtp.css gives each token class its color."""

    name = "mtp-sig"
    aliases = ["mtp-sig"]
    tokens = {
        "root": [
            # A comment line heads a group of signatures in one block (the author, 2026-11-27).
            (r"^;.*$", Comment),
            (r"^(\()([a-z][\w-]*)", bygroups(Punctuation, Keyword)),
            (r"(\()(like)(\s+)([\w-]+)(\))", bygroups(Punctuation, Name.Attribute, Whitespace, Name.Builtin, Punctuation)),
            (r"(\()([a-z][\w-]*)(:)", bygroups(Punctuation, Name.Attribute, Punctuation), "argtype"),
            (r"(\()([a-z][\w-]*)(?=\s)", bygroups(Punctuation, Name.Attribute)),
            (r"([A-Z][A-Z0-9_]*)(:)", bygroups(Name.Variable, Punctuation), "type"),
            (r"[A-Z][A-Z0-9_]*", Name.Variable),
            (r"\s+", Whitespace),
            # Only a result type follows a ')' with a colon (the author, 2026-12-01).
            (r"(?<=\))(:)", Operator.Word, "result"),
            (r"[()]", Punctuation),
            (r"'[^']*'", String),
            (r"[^\s():']+", Text),
        ],
        # A result type runs to the first space or the end of the line outside its own parentheses
        # and brackets, and is one token class, so that mtp.css can tint it as one unit.
        "result": [
            (r"[(\[]", Name.Decorator, "result-nest"),
            (r"[^\s()\[\]]+", Name.Decorator),
            default("#pop"),
        ],
        "result-nest": [
            (r"[(\[]", Name.Decorator, "#push"),
            (r"[)\]]", Name.Decorator, "#pop"),
            (r"[^()\[\]]+", Name.Decorator),
        ],
        # A type runs to the first space or ')' outside its own parentheses.
        "type": [
            (r"\(", Punctuation, "type-parens"),
            (r"[\w|*+?.\[\]-]+", Name.Builtin),
            default("#pop"),
        ],
        # The type of a named argument, then its default, which runs to the ')' that closes it.
        "argtype": [
            (r"\(", Punctuation, "type-parens"),
            (r"[\w|*+?.\[\]-]+", Name.Builtin),
            (r" ", Whitespace, ("#pop", "default")),
            default("#pop"),
        ],
        "type-parens": [
            (r"\(", Punctuation, "#push"),
            (r"\)", Punctuation, "#pop"),
            (r"'[^']*'", String),
            (r"-?\d[\d.e-]*", Number),
            (r"(>=|<=|!=|>|<|=)", Operator),
            (r"\s+", Whitespace),
            (r"[\w|*+?.\[\]-]+", Name.Builtin),
        ],
        "default": [
            (r"'[^']*'", String),
            (r"(none|true|false)\b", Keyword.Constant),
            (r"-?\d[\d.e]*", Number),
            (r"[{}\[\]]", Punctuation),
            (r"\(", Punctuation, "default-parens"),
            (r"\s+", Whitespace),
            (r"\)", Punctuation, "#pop"),
            (r"[^\s()'{}\[\]]+", Text),
        ],
        "default-parens": [
            (r"\(", Punctuation, "#push"),
            (r"\)", Punctuation, "#pop"),
            (r"[a-z][\w-]*", Keyword),
            (r"\s+", Whitespace),
            (r"[^\s()]+", Text),
        ],
    }


def _elisp_list(name):
    """The strings of the list that editors/mtp-mode.el declares as NAME, so that the spec site
    colors mtp source exactly as the Emacs mode does (the author, 2026-11-27)."""
    text = (Path(__file__).resolve().parents[2] / "editors" / "mtp-mode.el").read_text()
    at = text.index(f"(defconst {name}")
    at = text.index("'(", at) + 1
    depth, end = 0, at
    for end in range(at, len(text)):
        depth += {"(": 1, ")": -1}.get(text[end], 0)
        if depth == 0:
            break
    return set(re.findall(r'"([^"]*)"', text[at:end + 1]))


EL_HEADS = _elisp_list("mtp-mode--heads")
EL_NAMED = _elisp_list("mtp-mode--named-heads")
EL_ARGUMENTS = _elisp_list("mtp-mode--arguments")
EL_TYPES = _elisp_list("mtp-mode--types")
EL_FUNCTION_HEADS = {"func", "motif", "variant", "type", "animation"}
EL_CONSTANTS = {"none", "true", "false", "self"}

_MTP_TOKEN = re.compile(
    r"""(?P<ws>\s+)
      | (?P<comment>;[^\n]*)
      | (?P<doc>doc@)(?P<docstr>'(?:\\.|[^'\\])*')
      | (?P<tex>\$)(?P<texstr>'(?:\\.|[^'\\])*')
      | (?P<free>free@)
      | (?P<const>const@)
      | (?P<namestr>@'(?:\\.|[^'\\])*')
      | (?P<string>[f#]?'(?:\\.|[^'\\])*')
      | (?P<number>[-+]?[0-9]+(?:/[0-9]+|(?:\.[0-9]*)?(?:e[-+]?[0-9]+)?i?)(?![\w-]))
      | (?P<open>\()
      | (?P<close>\))
      | (?P<bracket>\[[^\]\s()]*\])
      | (?P<punct>[{}\[\]|&.])
      | (?P<word>[^\s()\[\]{}|&.';]+)
      | (?P<other>.)""",
    re.X,
)


class MtpLexer(Lexer):
    """mtp source, with the token classes of editors/mtp-mode.el (the author, 2026-11-27): the head of a
    form, the name that a form declares, a keyword argument, a call, a type inside brackets, the
    names that a let binds, numbers, strings, constants and comments, each as the Emacs mode
    reads it. mtp.css gives each token class its color."""

    name = "mtp"
    aliases = ["mtp"]
    filenames = ["*.mtp"]

    def get_tokens_unprocessed(self, text):
        stack = []  # for each open parenthesis: True when it holds the bindings of a let
        after_open = False
        declare = None  # the token kind of the name that the form being read declares
        last_head = None
        for m in _MTP_TOKEN.finditer(text):
            kind, value, pos = m.lastgroup, m.group(), m.start()
            if kind in ("doc", "docstr"):
                yield m.start("doc"), Name.Attribute, m.group("doc")
                yield m.start("docstr"), String.Doc, m.group("docstr")
                after_open = False
                continue
            if kind in ("tex", "texstr"):
                yield m.start("tex"), Name.Attribute, m.group("tex")
                yield m.start("texstr"), String, m.group("texstr")
                after_open = False
                continue
            if kind == "ws":
                yield pos, Whitespace, value
                continue
            if kind == "comment":
                yield pos, Comment.Single, value
                continue
            if kind == "open":
                in_let = _just_after_let(text, pos)
                stack.append(in_let)
                yield pos, Punctuation, value
                after_open = True
                continue
            if kind == "close":
                if stack:
                    stack.pop()
                yield pos, Punctuation, value
                after_open = False
                declare = None
                continue
            if kind == "bracket":
                yield pos, Punctuation, "["
                inner = value[1:-1]
                at = pos + 1
                for part in re.split(r"(\s+)", inner):
                    if part:
                        kind_ = Name.Builtin if part in EL_TYPES else Number if re.fullmatch(r"-?[0-9.]+", part) else Name
                        yield at, kind_, part
                        at += len(part)
                yield pos + len(value) - 1, Punctuation, "]"
                continue
            if kind == "free":
                yield pos, Name.Exception, value
                after_open = False
                continue
            if kind == "const":
                yield pos, Name.Constant, value
                after_open = False
                continue
            if kind == "namestr":
                yield pos, String.Symbol, value
                after_open = False
                declare = None
                continue
            if kind == "string":
                yield pos, String, value
                after_open = False
                declare = None
                continue
            if kind == "number":
                yield pos, Number, value
                after_open = False
                declare = None
                continue
            if kind != "word":
                yield pos, (Punctuation if kind == "punct" else Text), value
                after_open = False
                continue
            base = value.removesuffix("_").removesuffix("|none")
            if after_open:
                after_open = False
                last_head = base
                if base in EL_HEADS:
                    yield pos, Keyword, value
                    if not value.endswith("_"):
                        if base in EL_FUNCTION_HEADS:
                            declare = Name.Class
                        elif base in EL_NAMED:
                            declare = Name.Variable
                    continue
                if base == "free":
                    yield pos, Name.Exception, value
                elif base == "const":
                    yield pos, Name.Constant, value
                elif base in EL_ARGUMENTS:
                    yield pos, Name.Attribute, value
                elif len(stack) >= 2 and stack[-2]:
                    yield pos, Name.Variable, value
                else:
                    yield pos, Name.Function, value
                continue
            if declare is not None:
                yield pos, declare, value
                declare = None
                continue
            yield pos, (Keyword.Constant if value in EL_CONSTANTS else Name), value


def _just_after_let(text, pos):
    """Whether the parenthesis at pos opens the bindings of a let, as in (let ((i 1)) …)."""
    return re.search(r"\(let_?\s+$", text[max(0, pos - 20):pos]) is not None


class rule_node(nodes.General, nodes.Element):
    pass


def _rule_title(node):
    return node.get("label", "")


def visit_rule(self, node):
    self.body.append(self.starttag(node, "div", CLASS="mtp-rule"))
    self.body.append('<p class="mtp-rule-head">')
    # The rule's number is a link to the rule, and a click on it copies the link (mtp-rules.js),
    # so a rule can be cited by its address (the author, 2026-11-24). The label is in the address.
    anchor = html.escape(node["ids"][0]) if node["ids"] else ""
    self.body.append(f'<a class="mtp-rule-link" href="#{anchor}" title="Copy the link to this rule">')
    self.add_fignumber(node)
    self.body.append("</a>")
    # The label, in gray at the right, so a reader can name the rule by its label (the author,
    # 2026-11-27). It is plain text, not a link and not a pill.
    self.body.append(f'<span class="mtp-rule-label">{html.escape(_rule_title(node))}</span>')
    self.body.append("</p>")


def depart_rule(self, node):
    self.body.append("</div>\n")


class Rule(SphinxDirective):
    """```{rule} label
    The text of the rule.
    ```"""

    required_arguments = 1
    has_content = True

    def run(self):
        label = self.arguments[0]
        node = rule_node(label=label)
        node["names"].append(label)
        self.state.document.note_explicit_target(node)
        self.state.nested_parse(self.content, self.content_offset, node)
        first = node.next_node(nodes.paragraph)
        text = first.astext() if first is not None else ""
        if not hasattr(self.env, "mtp_rules"):
            self.env.mtp_rules = {}
        self.env.mtp_rules[label] = (self.env.docname, node["ids"][0], text)
        return [node]


class diagram_node(nodes.General, nodes.Element):
    pass


def visit_diagram(self, node):
    extra = {"style": f"max-width: {node['max_width']}"} if node.get("max_width") else {}
    self.body.append(self.starttag(node, "figure", CLASS="mtp-diagram", **extra))
    self.body.append(node["svg"])
    self.body.append("<figcaption>")
    self.add_fignumber(node)


def depart_diagram(self, node):
    self.body.append("</figcaption></figure>\n")


class Diagram(SphinxDirective):
    """```{diagram} label
    :file: diagrams/name.svg
    :max-width: 35rem

    The caption.
    ```"""

    required_arguments = 1
    has_content = True
    option_spec = {"file": directives.unchanged_required, "max-width": directives.unchanged}

    def run(self):
        label = self.arguments[0]
        rel, path = self.env.relfn2path(self.options["file"], self.env.docname)
        self.env.note_dependency(rel)
        node = diagram_node(label=label, svg=Path(path).read_text().strip(), max_width=self.options.get("max-width"))
        node["names"].append(label)
        self.state.document.note_explicit_target(node)
        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class rule_index_node(nodes.General, nodes.Element):
    pass


class RuleIndex(SphinxDirective):
    """```{rule-index}
    ```
    Every rule of the spec, in order, with its number, its label and its first sentence, so that
    rules that overlap or repeat each other can be seen side by side."""

    def run(self):
        return [rule_index_node()]


def _purge_rules(app, env, docname):
    rules = getattr(env, "mtp_rules", {})
    for label in [k for k, v in rules.items() if v[0] == docname]:
        del rules[label]


def _merge_rules(app, env, docnames, other):
    if not hasattr(env, "mtp_rules"):
        env.mtp_rules = {}
    env.mtp_rules.update(getattr(other, "mtp_rules", {}))


def _fill_rule_index(app, doctree, fromdoc):
    env = app.builder.env
    rules = getattr(env, "mtp_rules", {})

    def number(item):
        docname, ident, _ = item[1]
        return env.toc_fignumbers.get(docname, {}).get("rule", {}).get(ident, (999,))

    for placeholder in list(doctree.findall(rule_index_node)):
        table = nodes.bullet_list(classes=["mtp-rule-index"])
        for label, (docname, ident, text) in sorted(rules.items(), key=number):
            num = ".".join(map(str, number((label, (docname, ident, text)))))
            uri = app.builder.get_relative_uri(fromdoc, docname) + "#" + ident
            sentence = text.split(". ")[0].strip().rstrip(".") + "."
            para = nodes.paragraph()
            para += nodes.reference("", f"Rule {num}", refuri=uri)
            para += nodes.Text(" ")
            para += nodes.literal("", label)
            para += nodes.Text(" " + sentence)
            table += nodes.list_item("", para)
        placeholder.replace_self(table)


class MtpExample(SphinxDirective):
    """```{mtp-example}
    :show: v spin
    (scene …)
    ```
    show lists the views and controls to place, in order. Without it, every one is placed, in
    the order the source declares them."""

    has_content = True
    option_spec = {"show": directives.unchanged, "source": directives.flag, "title": directives.unchanged}

    def run(self):
        src = "\n".join(self.content)
        try:
            if self.env.docname.startswith("spec/"):
                # The spec's own examples are in the syntax of the spec, which the new compiler
                # reads (mathterpiece/middle).
                from mathterpiece.middle.compile import compile_source
                from mathterpiece.middle.contract import write

                mtpc = write(compile_source(src))
            else:
                mtpc = compiled(src)
        except Exception as e:  # a parse or compile error, with its line and column
            raise self.error(f"the example does not compile: {e}") from None
        model = json.loads(mtpc)
        placeable = {
            o["name"]: o["kind"]
            for o in model["objects"]
            if o.get("name") and o["kind"] in VIEWS + PLACED_CONTROLS
        }
        wanted = self.options.get("show", "").split() or list(placeable)
        unknown = [n for n in wanted if n not in placeable]
        if unknown:
            raise self.error(f"the example has no view or control named {', '.join(unknown)}")

        number = self.env.new_serialno("mtp-example")
        mid = f"ex-{self.env.docname.replace('/', '-')}-{number}"
        data = mtpc.strip().replace("</", "<\\/")
        parts = [f'<mtp-model id="{mid}" src="#{mid}-data"></mtp-model>']
        for n in wanted:
            tag = f"mtp-{placeable[n]}"
            parts.append(f'<{tag} model="{mid}" name="{html.escape(n)}"></{tag}>')
        parts.append(f'<script type="application/json" id="{mid}-data">{data}</script>')

        code = nodes.literal_block(src, src, language="mtp")
        live = nodes.raw("", '<div class="mtp-live">' + "\n".join(parts) + "</div>", format="html")
        box = example_node()
        box["names"].append(f"example-{mid}")
        # A title, as on the page of a form, stands in place of a number, and the source and the figure
        # are side by side.
        if "title" in self.options:
            box["title"] = self.options["title"]
            box["classes"].append("mtp-example-titled")
        self.state.document.note_explicit_target(box)
        box += [code, live]
        return [box]


class example_node(nodes.General, nodes.Element):
    pass


def visit_example(self, node):
    self.body.append(self.starttag(node, "div", CLASS="mtp-example"))
    self.body.append('<p class="mtp-example-head">')
    if "title" in node:
        self.body.append(html.escape(node["title"]))
    else:
        self.add_fignumber(node)
    self.body.append('</p><div class="mtp-example-body">')


def depart_example(self, node):
    self.body.append("</div></div>\n")


SPEC = Path(__file__).parent.parent / "spec"
# What (like positioned) stands for, in the words of the rule shape-signatures.
POSITIONED = "(x:real 0) (y:real 0)"
# The arguments that many forms share are described once, on the page of the form in this table (the
# author, 2026-12-31): those of (like control) on the page of control, and so on.
SHARED = {
    "shape": "shape",
    "headed": "shape",
    "control": "control",
    "listener": "listener",
    "view-listener": "listener",
    "group": "group",
}


def _closing(text: str, start: int) -> int:
    """The place of the parenthesis that closes the one at start. A string may hold parentheses."""
    depth, quoted = 0, False
    for i in range(start, len(text)):
        if text[i] == "'":
            quoted = not quoted
        elif not quoted and text[i] in "()":
            depth += 1 if text[i] == "(" else -1
            if depth == 0:
                return i
    raise ValueError(f"no closing parenthesis: {text[start : start + 60]}")


def spec_signatures() -> dict[str, list[str]]:
    """The signatures of each head, as the mtp-sig blocks of the spec have them. Those of the Overview only
    explain how a signature is read, so they are left out."""
    found: dict[str, list[str]] = {}
    for page in sorted(SPEC.glob("*.md")):
        if page.name == "overview.md":
            continue
        for block in re.findall(r"^```mtp-sig\n(.*?)^```", page.read_text(encoding="utf-8"), re.S | re.M):
            for m in re.finditer(r"^\(([a-z][\w?-]*)", block, re.M):
                end = _closing(block, m.start()) + 1
                result = re.match(r":\S+", block[end:])
                found.setdefault(m[1], []).append(block[m.start() : end + (result.end() if result else 0)])
    assert POSITIONED in (SPEC / "scene.md").read_text(encoding="utf-8")
    found["positioned"] = [f"(positioned {POSITIONED})"]
    return found


def _signature_items(text: str) -> list[str]:
    """The items of a signature after its head, each as it is written, with its parentheses."""
    text = text[: _closing(text, 0)]
    i, items = text.index("(") + 1, []
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        start = i
        while i < len(text) and not text[i].isspace():
            i = _closing(text, i) + 1 if text[i] == "(" else i + 1
        items.append(text[start:i])
    return items[1:]


def spec_arguments(head: str, but: tuple[str, ...] = ()) -> dict[str, tuple[str, str | None]]:
    """The arguments of a head, each with its type and its default as the spec writes them: its positional
    arguments and its body in capitals, its named arguments, and then those of each (like X) of its
    signature, in order, but for each X in but. A default of None is no default, and an empty type is one
    that a table does not show, since it lists every kind of item of a body."""
    own: dict[str, tuple[str, str | None]] = {}
    likes = []
    for item in _signature_items(spec_signatures()[head][0]):
        if like := re.fullmatch(r"\(like ([\w-]+)\)", item):
            likes.append(like[1])
        elif item.startswith("(dash "):
            # (dash LENGTHS OFFSET) sets two attributes. With no dash, dash is {} (rule shape-attributes).
            own["dash"] = (re.search(r"LENGTHS:(\S+)", item)[1], "{}")
        elif named := re.match(r"\(([a-z][\w-]*):", item):
            rest = item[named.end() : -1]
            cut = _closing(rest, 0) + 1 if rest.startswith("(") else len(rest.split(" ", 1)[0])
            own[named[1]] = (rest[:cut], rest[cut:].strip() or None)
        elif named := re.match(r"\(([a-z][\w-]*) (.*)\)$", item, re.S):
            own[named[1]] = (named[2] if ":(" not in named[2] else "", None)
        elif positional := re.match(r"([A-Z]+):(.*)$", item, re.S):
            kind = positional[2]
            own[positional[1]] = ("" if kind[-1] in "*+" else kind.rstrip("?"), "none" if kind.endswith("?") else None)
        elif item.isupper() and item not in ("NAME", "N", "PARAMS"):
            own[item] = ("", None)
    for like in likes:
        if like not in but:
            own.update({k: v for k, v in spec_arguments(like).items() if k not in own})
    return own


class MtpSignature(SphinxDirective):
    """```{mtp-signature} circle
    ``` shows the signature of a head, taken from the spec."""

    required_arguments = 1

    def run(self):
        for page in SPEC.glob("*.md"):
            self.env.note_dependency(str(page))
        text = "\n\n".join(spec_signatures()[self.arguments[0]])
        # One argument or group of arguments to a line (the author, 2026-11-23).
        text = re.sub(r" (\(like [\w-]+\))", r"\n  \1", text)
        # The kinds of the items in a long body, one after another, wrap onto lines of their own.
        text = re.sub(r"\S*:\([^()]{90,}\)[*+]", lambda m: re.sub(r"((?:[^|]*\|){5})", r"\1\n    ", m[0]), text)
        return [nodes.literal_block(text, text, language="mtp-sig")]


def _table(classes: list[str], titles: tuple[str, ...], widths: tuple[int, ...], rows: list[list[nodes.Node]]) -> nodes.table:
    table = nodes.table(classes=classes)
    group = nodes.tgroup(cols=len(titles))
    table += group
    group += [nodes.colspec(colwidth=w) for w in widths]
    head = nodes.row()
    for title in titles:
        head += nodes.entry("", nodes.paragraph("", title))
    group += nodes.thead("", head)
    body = nodes.tbody()
    group += body
    for cells in rows:
        row = nodes.row()
        for cell in cells:
            row += nodes.entry("", cell)
        body += row
    return table


class MtpArguments(SphinxDirective):
    """```{mtp-arguments} circle
    r: The radius.
    x, y: The center.
    ``` makes the table of a head's arguments: the name, the type, the default and what it does. The page
    gives only the names and what they do. Names on one line must have the same type and default. An argument
    of the spec that the page leaves out, or a name that the spec does not have, fails the build.

    The arguments that many forms share (SHARED) are described once. The page of a form names them under its
    table, each as a link to its row on the page that describes it. So it does with an argument that the page
    leaves out and that has a row on the page of shape, such as rotate on a group. The docstring is described
    on the page of shape too."""

    required_arguments = 1
    has_content = True

    def run(self):
        for page in SPEC.glob("*.md"):
            self.env.note_dependency(str(page))
        head = self.arguments[0]
        arguments = spec_arguments(head, tuple(SHARED))
        arguments.pop("doc", None)
        rows, seen = [], []
        for line in self.content:
            if not line.strip():
                continue
            names, what = line.split(": ", 1)
            names = names.split(", ")
            if unknown := [n for n in names if n not in arguments]:
                raise self.error(f"the spec has no argument {', '.join(unknown)} of {head}")
            kinds = {arguments[n] for n in names}
            if len(kinds) != 1:
                raise self.error(f"{', '.join(names)} differ in their type or default")
            seen += names
            rows.append(self.row(names, *kinds.pop(), what))
        left = [n for n in arguments if n not in seen]
        shape = [] if head == "shape" else [n for n in left if n in spec_arguments("shape")]
        if missing := [n for n in left if n not in shape]:
            raise self.error(f"no line for the arguments {', '.join(missing)}")
        table = [_table(["mtp-arguments"], ("Name", "Type", "Default", "What it does"), (18, 24, 18, 40), rows)] if rows else []
        return [*table, *self.shared(head, shape)]

    def row(self, names: list[str], kind: str, value: str | None, what: str) -> list[nodes.Node]:
        first = nodes.paragraph()
        for k, n in enumerate(names):
            first += [nodes.Text(", ")] if k else []
            first += nodes.literal("", n, ids=[f"argument-{n}"])
        typed, default_ = _signature_code(kind, value or "")
        text = nodes.paragraph()
        found, messages = self.parse_inline(what, lineno=self.lineno)
        text += found
        text += messages
        return [
            first,
            nodes.paragraph("", "", typed) if kind else nodes.paragraph(),
            nodes.paragraph("", "", default_) if value is not None else nodes.paragraph(),
            text,
        ]

    def shared(self, head: str, shape: list[str]) -> list[nodes.Node]:
        likes = re.findall(r"\(like ([\w-]+)\)", spec_signatures()[head][0])
        article = "An" if head[0] in "aeiou" else "A"
        out = []
        links = [("shape", n) for n in shape]
        if links:
            out += self.links(f"{article} `{head}` also takes these arguments of {{doc}}`shape`, which place it:", links)
        pages = {}
        for like in likes:
            if like in SHARED:
                names = [n for n in spec_arguments(like) if n not in ("doc", *spec_arguments(head, tuple(SHARED)))]
                pages.setdefault(SHARED[like], []).extend(names)
        for page, names in pages.items():
            heads = ", and those of its heads" if "headed" in likes and page == "shape" else ""
            # The page of group has no row for those that place a shape, such as rotate, and links to shape.
            text = Path(self.env.doc2path(f"forms/{page}")).read_text(encoding="utf-8") if page == "group" else ""
            rows = re.findall(r"^([a-zA-Z, -]+): ", text, re.M) if text else []
            described = {n for row in rows for n in row.split(", ")}
            targets = [("shape" if text and n not in described else page, n) for n in names]
            out += self.links(f"{article} `{head}` also takes every argument of {{doc}}`{page}`{heads}:", targets)
        return out

    def links(self, sentence: str, targets: list[tuple[str, str]]) -> list[nodes.Node]:
        said, _ = self.parse_inline(sentence, lineno=self.lineno)
        links = nodes.paragraph(classes=["mtp-shared-arguments"])
        for page, n in targets:
            links += nodes.reference(n, n, refuri=f"{page}.html#argument-{n}", internal=True)
            links += nodes.Text(" ")
        return [nodes.paragraph("", "", *said), links]


class MtpFunctions(SphinxDirective):
    """```{mtp-functions}
    dist: The distance from P to Q.
    ``` makes a table of functions: every signature of each, taken from the spec, and what its value is."""

    has_content = True

    def run(self):
        for page in SPEC.glob("*.md"):
            self.env.note_dependency(str(page))
        signatures, rows = spec_signatures(), []
        for line in self.content:
            if not line.strip():
                continue
            name, what = line.split(": ", 1)
            if name not in signatures:
                raise self.error(f"the spec has no signature of {name}")
            calls = nodes.paragraph()
            for text in signatures[name]:
                text = text.replace("(like box-point)", "S:shape GAP:real?0")
                code = _highlighted(re.sub(r"\s+", " ", text))
                code["ids"] = [] if len(calls) else [f"function-{name.rstrip('?')}"]
                calls += code
                calls += nodes.Text(" ")
            text = nodes.paragraph()
            found, messages = self.parse_inline(what, lineno=self.lineno)
            text += found
            text += messages
            rows.append([calls, text])
        return [_table(["mtp-functions"], ("Call", "Value"), (55, 45), rows)]


def _highlighted(text: str, start: int = 0, end: int | None = None) -> nodes.literal:
    """Part of a signature as inline code, highlighted as it is inside the whole."""
    code = nodes.literal(classes=["highlight", "mtp-inline", "mtp-sig-inline"])
    for at, token, part in MtpSigLexer(ensurenl=False).get_tokens_unprocessed(text):
        if start <= at < (len(text) if end is None else end):
            while token not in STANDARD_TYPES:
                token = token.parent
            short = STANDARD_TYPES[token]
            code += nodes.inline(part, part, classes=[short]) if short else nodes.Text(part)
    return code


def _signature_code(kind: str, value: str) -> tuple[nodes.literal, nodes.literal]:
    """A type and a default as inline code, highlighted as they are inside a signature."""
    if re.match(r"[A-Z]+:", kind):
        return _highlighted(f" {kind}"), nodes.literal()
    # The space keeps the lexer from reading a as the head of a form, which starts a line.
    text = f" (a:{kind} {value})"
    middle = len(f" (a:{kind}")
    return _highlighted(text, len(" (a:"), middle), _highlighted(text, middle + 1, len(text) - 1)


def _readable_json(value, indent: str = "") -> str:
    """JSON with one line for each value that is short enough, and otherwise one line for each
    member or item."""
    flat = json.dumps(value, ensure_ascii=False, separators=(", ", ": "))
    if len(indent) + len(flat) <= 96 or not isinstance(value, (dict, list)) or not value:
        return flat
    inner = indent + "  "
    if isinstance(value, dict):
        lines = [f"{inner}{json.dumps(k)}: {_readable_json(v, inner)}" for k, v in value.items()]
        return "{\n" + ",\n".join(lines) + f"\n{indent}}}"
    lines = [inner + _readable_json(v, inner) for v in value]
    return "[\n" + ",\n".join(lines) + f"\n{indent}]"


class MtpcOf(SphinxDirective):
    """```{mtpc-of} pages/name/name.mtp
    ```
    The .mtpc of a source file, compiled while the spec is built, with its size in bytes as
    written, and shown with line breaks added so that it can be read."""

    required_arguments = 1

    def run(self):
        rel, path = self.env.relfn2path(self.arguments[0])
        self.env.note_dependency(rel)
        src = Path(path)
        try:
            mtpc = compiled(src.read_text(encoding="utf-8"), src)
        except Exception as e:  # a parse or compile error, with its line and column
            raise self.error(f"{src.name} does not compile: {e}") from None
        size = len(mtpc.encode("utf-8"))
        para = nodes.paragraph()
        para += nodes.Text(
            f"The compiler compiles {src.name} into {src.stem}.mtpc, {size:,} bytes, shown here"
            " whole with line breaks added:"
        )
        shown = _readable_json(json.loads(mtpc))
        code = nodes.literal_block(shown, shown, language="json", classes=["mtpc-whole"])
        return [para, code]


PLACED_CONTROLS = ("slider", "dial", "range-slider", "number-field", "text-field", "select", "multi-select", "button", "play", "stepper", "toggle")

GRAMMAR = Path(__file__).parent.parent / "spec" / "mtp.lark"
# A string in quotes, a regular expression between slashes, or a name of a rule or a token.
GRAMMAR_PIECE = re.compile(r'"(?:\\.|[^"\\])*"|/(?:\\.|[^/\\])*/|[A-Za-z_][A-Za-z_0-9]*')


def grammar_sections(text: str) -> dict[str, list[tuple[str, str]]]:
    """The rules of each section of the grammar, as (name, definition), in order. A line that
    goes on with another alternative of the rule above has the name ""."""
    sections: dict[str, list[tuple[str, str]]] = {}
    current: list[tuple[str, str]] | None = None
    for line in text.splitlines():
        if line.startswith("//:"):
            current = sections.setdefault(line[3:].strip(), [])
        elif not line.strip() or line.lstrip().startswith("//"):
            continue
        elif current is None:
            raise ValueError(f"a rule before the first section of {GRAMMAR.name}: {line}")
        elif line[0].isspace():
            current.append(("", line.strip()))
        else:
            name, _, definition = line.partition(":")
            current.append((name.strip(), definition.strip()))
    return sections


def _defined(name: str) -> str:
    """The name that a rule's head defines: form for form{w}, INT for INT.2, operator for
    !operator."""
    return re.sub(r"[{.].*$", "", name).lstrip("!?")


class MtpGrammar(ProductionList):
    """```{mtp-grammar} section
    ```
    The productions of one section of docs/spec/mtp.lark."""

    required_arguments = 1
    final_argument_whitespace = False
    has_content = True

    def run(self):
        sections = grammar_sections(GRAMMAR.read_text(encoding="utf-8"))
        self.env.note_dependency(str(GRAMMAR))
        section = self.arguments[0]
        if section not in sections:
            raise self.error(f"{GRAMMAR.name} has no section {section!r}")
        names = {_defined(n) for rules in sections.values() for n, _ in rules if n}

        def linked(definition: str) -> str:
            def link(m: re.Match) -> str:
                word = m.group(0)
                return f"`{word}`" if word in names else word

            return GRAMMAR_PIECE.sub(link, definition)

        lines = ["mtp"]
        for name, definition in sections[section]:
            lines.append(f"{name}: {linked(definition)}")
        self.arguments = ["\n".join(lines)]
        return super().run()

    def make_name_target(self, *, name, production_group, location):
        # The target is the name that the rule defines, so that form{w} and INT.2 are found as
        # form and INT, while the list shows the head as the grammar writes it.
        name_node = addnodes.literal_strong(name, name)
        defined = _defined(name)
        node_id = f"grammar-token-{production_group}-{defined}"
        name_node["ids"].append(node_id)
        self.state.document.note_implicit_target(name_node, name_node)
        std = self.env.domains.standard_domain
        std.note_object("token", f"{production_group}:{defined}", node_id, location=location)
        return name_node


def _definition_text(node) -> str:
    # Citations are left out, since a tooltip cannot link anywhere.
    if isinstance(node, addnodes.pending_xref) and node.get("reftype") in ("numref", "ref", "doc"):
        return ""
    if isinstance(node, nodes.Text):
        return str(node)
    return "".join(_definition_text(child) for child in node.children)


def _purpose_into_rule(app, doctree):
    """Moves the sentence that says why a rule exists, written just before the rule, into the rule's
    panel, under its number (the author, 2026-11-26)."""
    for rule in list(doctree.findall(rule_node)):
        parent = rule.parent
        i = parent.index(rule) - 1
        while i >= 0 and isinstance(parent[i], nodes.target):
            i -= 1
        if i < 0 or not isinstance(parent[i], nodes.paragraph):
            continue
        para = parent[i]
        if not para.astext().startswith("This rule exists"):
            continue
        parent.remove(para)
        para["classes"].append("mtp-rule-purpose")
        rule.insert(0, para)


def _collect_terms(app, doctree):
    env = app.env
    if not hasattr(env, "mtp_terms"):
        env.mtp_terms = {}
    for glossary in doctree.findall(addnodes.glossary):
        for item in glossary.findall(nodes.definition_list_item):
            text = " ".join(_definition_text(item.next_node(nodes.definition)).split())
            text = re.sub(r"\s*Defined in .*$", "", text)
            text = re.sub(r"\s*\((\s|,|and)*\)", "", text)
            for term in item.findall(nodes.term):
                for ident in term["ids"]:
                    env.mtp_terms[ident] = (env.docname, f"{term.astext()}: {text}")


def _purge_terms(app, env, docname):
    terms = getattr(env, "mtp_terms", {})
    for ident in [k for k, v in terms.items() if v[0] == docname]:
        del terms[ident]


def _merge_terms(app, env, docnames, other):
    if not hasattr(env, "mtp_terms"):
        env.mtp_terms = {}
    env.mtp_terms.update(getattr(other, "mtp_terms", {}))


def _title_term_links(app, doctree, fromdoc):
    terms = getattr(app.builder.env, "mtp_terms", {})
    for ref in doctree.findall(nodes.reference):
        inline = ref.next_node(nodes.inline)
        if inline is None or "std-term" not in inline["classes"]:
            continue
        ident = ref.get("refuri", "").rpartition("#")[2] or ref.get("refid", "")
        if ident in terms:
            ref["reftitle"] = terms[ident][1]


def copy_runtime(app: Sphinx):
    """The runtime is built from web/src when it is older than its source (mathterpiece.build)."""
    static = Path(app.outdir) / "_static"
    static.mkdir(parents=True, exist_ok=True)
    try:
        (static / "mathterpiece.js").write_text(runtime(), encoding="utf-8")
    except BuildError as e:
        raise RuntimeError(str(e)) from None


def write_pages(app: Sphinx):
    """Each folder of spec/pages holds a source and a page that places it. The page is written
    out with the compiled source and the runtime next to it, so it is served as an author would
    serve it, and a source that does not compile stops the build."""
    pages = Path(app.srcdir) / "spec" / "pages"
    # The docs are a second project that uses this extension and has no pages of its own.
    if not pages.is_dir():
        return
    for folder in sorted(pages.iterdir()):
        out = Path(app.outdir) / "spec" / "pages" / folder.name
        out.mkdir(parents=True, exist_ok=True)
        for src in sorted(folder.glob("*.mtp")):
            try:
                mtpc = compiled(src.read_text(encoding="utf-8"), src)
            except Exception as e:  # a parse or compile error, with its line and column
                raise RuntimeError(f"{src.name} does not compile: {e}") from None
            (out / f"{src.stem}.mtpc").write_text(mtpc, encoding="utf-8")
        for page in sorted(folder.glob("*.html")):
            (out / page.name).write_text(page.read_text(encoding="utf-8"), encoding="utf-8")
        (out / "mathterpiece.js").write_text(runtime(), encoding="utf-8")


def _highlight_inline(app: Sphinx, doctree, docname: str) -> None:
    """Inline code is highlighted as mtp, as code blocks are. Code that the lexer cannot read
    without an error, such as a file name or HTML, and code inside a cross-reference stay plain."""
    lexer = MtpLexer(ensurenl=False)
    for lit in list(doctree.findall(nodes.literal)):
        if "xref" in lit["classes"] or "mtp-inline" in lit["classes"]:
            continue
        if any(not isinstance(child, nodes.Text) for child in lit.children):
            continue
        tokens = list(lexer.get_tokens(lit.astext()))
        if not tokens or any(tok in Error for tok, _ in tokens):
            continue
        lit.children = []
        for tok, value in tokens:
            while tok not in STANDARD_TYPES:
                tok = tok.parent
            short = STANDARD_TYPES[tok]
            lit += nodes.inline(value, value, classes=[short]) if short else nodes.Text(value)
        lit["classes"] += ["highlight", "mtp-inline"]


def setup(app: Sphinx):
    app.add_lexer("mtp", MtpLexer)
    app.add_lexer("mtp-sig", MtpSigLexer)
    app.add_enumerable_node(rule_node, "rule", _rule_title, html=(visit_rule, depart_rule))
    app.add_directive("rule", Rule)
    app.add_enumerable_node(diagram_node, "diagram", lambda n: n.astext() or n.get("label", ""), html=(visit_diagram, depart_diagram))
    app.add_directive("diagram", Diagram)
    app.add_node(rule_index_node)
    app.add_directive("rule-index", RuleIndex)
    app.connect("env-purge-doc", _purge_rules)
    app.connect("env-merge-info", _merge_rules)
    app.connect("doctree-resolved", _fill_rule_index)
    app.connect("doctree-read", _collect_terms)
    app.connect("doctree-read", _purpose_into_rule)
    app.connect("env-purge-doc", _purge_terms)
    app.connect("env-merge-info", _merge_terms)
    app.connect("doctree-resolved", _title_term_links)
    app.connect("doctree-resolved", _highlight_inline)
    app.add_enumerable_node(example_node, "example", lambda n: "example", html=(visit_example, depart_example))
    app.add_directive("mtp-example", MtpExample)
    app.add_directive("mtp-grammar", MtpGrammar)
    app.add_directive("mtp-signature", MtpSignature)
    app.add_directive("mtp-arguments", MtpArguments)
    app.add_directive("mtp-functions", MtpFunctions)
    app.add_directive("mtpc-of", MtpcOf)
    app.add_js_file("mathterpiece.js", type="module")
    app.add_js_file("mtp-terms.js", defer="defer")
    app.add_js_file("mtp-rules.js", defer="defer")
    app.connect("builder-inited", copy_runtime)
    app.connect("builder-inited", write_pages)
    return {"version": "0.1", "parallel_read_safe": True}

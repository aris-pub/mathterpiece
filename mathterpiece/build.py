"""Building an .mtp (docs/data-model.md, "The mtp command"): parsing, compiling, writing the
.mtpc, and writing the inventory page, which shows every component live with the HTML that places
it. mtp build dial.mtp writes the folder build_dial/: the .mtpc, the runtime, and index.html, which
holds the compiled model, the runtime and the inventory's script, since a browser loads no module
and fetches no file for a page opened as a file."""

import html
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from mathterpiece.errors import FileError
from mathterpiece.middle.compile import compile_forms as compile_model
from mathterpiece.middle.contract import write
from mathterpiece.parse import parse

WEB = Path(__file__).parent.parent / "web"


class BuildError(Exception):
    pass


def compiled(
    src: str, path: Path | None = None, looked: Callable[[Path], None] | None = None
) -> str:
    """The .mtpc of a source read from path: parsing, compiling and writing. A parse or compile
    error is raised. looked is called with each place where an import is looked for."""
    return write(compile_model(parse(src), path, looked))


# An installed package has no web/ folder: just package copies the built scripts here.
PACKAGED = Path(__file__).parent / "runtime"


def _bundle(file: str) -> str:
    """One of the scripts in web/dist, built with pnpm when the source is newer than the build.
    Without the repo's web/ folder, as in an installed package, the copy shipped with it."""
    if not (WEB / "src").is_dir():
        if (PACKAGED / file).is_file():
            return (PACKAGED / file).read_text(encoding="utf-8")
        raise BuildError(
            f"this install of mathterpiece has no runtime: {PACKAGED / file} is missing"
        )
    built = [WEB / "dist" / f for f in ("mathterpiece.js", "inventory.js")]
    sources = [p for p in (WEB / "src").rglob("*") if p.is_file()]
    if not sources:
        raise BuildError(f"the runtime's source is not in {WEB / 'src'}")
    # The runtime checks each .mtpc with a validator that its build writes from the schema.
    schema = WEB.parent / "docs" / "spec" / "mtpc.schema.json"
    sources += [schema] if schema.is_file() else []
    newest = max(p.stat().st_mtime for p in sources)
    if any(not b.exists() or b.stat().st_mtime < newest for b in built):
        if shutil.which("pnpm") is None:
            raise BuildError(
                "building the runtime needs Node and pnpm: install them, then try again"
            )
        done = subprocess.run(["pnpm", "build"], cwd=WEB, capture_output=True, text=True)
        if done.returncode != 0:
            raise BuildError(f"building the runtime failed:\n{done.stdout}{done.stderr}")
    return (WEB / "dist" / file).read_text(encoding="utf-8")


def runtime() -> str:
    """The runtime as one ES module."""
    return _bundle("mathterpiece.js")


def inventory_script() -> str:
    """The script of the inventory page, as one ES module: it fills the page's inventory."""
    return _bundle("inventory.js")


def about(src: str) -> list[str]:
    """The comment the source starts with, as paragraphs: its lines run together, and an empty
    comment line starts a new paragraph."""
    paragraphs: list[list[str]] = [[]]
    for line in src.split("\n"):
        if not line.startswith(";"):
            break
        text = line.lstrip(";").strip()
        if text:
            paragraphs[-1].append(text)
        elif paragraphs[-1]:
            paragraphs.append([])
    return [" ".join(p) for p in paragraphs if p]


# The three default fonts of figures (stdlib/style.mtp). The controls have a font of their own.
FONTS = (
    "https://fonts.googleapis.com/css2?family=Source+Code+Pro:wght@400"
    "&family=Source+Sans+3:ital,wght@0,400;0,600;1,400"
    "&family=Source+Serif+4:ital,wght@0,400;0,600;1,400&display=swap"
)


def page(
    name: str, mtpc: str, js: str, inv: str, text: list[str] | None = None, extra: str = ""
) -> str:
    """The inventory page (mtp-4he1): the source's opening comment, then what an author needs to
    put the world model on a page, every component live with its name and the HTML that places it.
    The inventory script builds all but the comment, from the compiled model's block."""
    model = html.escape(name)
    # Inside a script, only </ could end it early. The data has each < as the JSON escape
    # \u003c, so that no HTML parser reads a tag in it.
    data = mtpc.strip().replace("<", "\\u003c")
    code, inv_code = js.replace("</", "<\\/"), inv.replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{model}</title>
<link rel="stylesheet" href="{html.escape(FONTS)}">
<style>
  body {{ font: 16px/1.55 system-ui, sans-serif; margin: 2rem auto; max-width: 880px;
         padding: 0 1.25rem; }}
  .about {{ color: #555; margin: 0 0 0.6em; }}
</style>
</head>
<body>
<h1>{model}</h1>
{chr(10).join(f'<p class="about">{html.escape(p)}</p>' for p in text or [])}
<mtp-model id="{model}" src="#{model}-data"></mtp-model>
<div data-mtp-inventory="{model}" data-file="{model}.mtpc"></div>
<script type="application/json" id="{model}-data">{data}</script>
<script type="module">
{code}
</script>
<script type="module">
{inv_code}
</script>
{extra}
</body>
</html>
"""


def save(path: Path, text: str) -> None:
    """Writes a file, and makes the folders above it that do not exist."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError as e:
        raise FileError(path, "written", e) from e


def build(path: Path, looked: Callable[[Path], None] | None = None) -> Path:
    """Builds the .mtp at path into build_<name>/ next to it, and gives that folder. Nothing is
    written when the source has an error. looked is called with each place where an import is
    looked for."""
    return build_with_page(path, looked)[0]


def build_with_page(
    path: Path, looked: Callable[[Path], None] | None = None
) -> tuple[Path, tuple[str, str, str, str, list[str]]]:
    """Does what build does, and gives the folder and the arguments with which page made its
    page."""
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise FileError(path, "read", e) from e
    mtpc = compiled(src, path, looked)
    js = runtime()
    inv = inventory_script()
    out = path.parent / f"build_{path.stem}"
    save(out / f"{path.stem}.mtpc", mtpc)
    save(out / "mathterpiece.js", js)
    parts = (path.stem, mtpc, js, inv, about(src))
    save(out / "index.html", page(*parts))
    return out, parts

"""The mtp command (docs/data-model.md, "The mtp command"): each subcommand takes one source file
and runs the steps of building it up to a point: parsing, compiling, writing the .mtpc, writing
the page."""

import argparse
import logging
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

from mathterpiece import nodes
from mathterpiece.build import BuildError, build, save
from mathterpiece.errors import CompileError, FileError
from mathterpiece.log import setup
from mathterpiece.middle.compile import compile_forms as compile_model
from mathterpiece.middle.contract import write
from mathterpiece.parse import ParseError, parse

logger = logging.getLogger(__name__)

COMMANDS = {
    "parse": "print the forms the parser reads",
    "check": "report the first error, if any, and write nothing",
    "compile": "write the .mtpc",
    "build": "write the .mtpc and a page that shows it, in build_<name>/",
    "serve": "serve the page, and build again and reload it on each save",
    "fmt": "rewrite the file in the house layout, keeping its comments",
}


def main(argv: list[str] | None = None):
    try:
        _run(argv)
    except FileError as e:
        _fail(str(e))


def _run(argv: list[str] | None) -> None:
    ap = argparse.ArgumentParser(prog="mtp", description="Build a mathterpiece figure.")
    commands = ap.add_subparsers(dest="command", required=True)
    for name, help in COMMANDS.items():
        sub = commands.add_parser(name, help=help)
        sub.add_argument("file")
        if name == "compile":
            sub.add_argument("-o", "--output", help="where to write (default: next to the file)")
        if name == "serve":
            sub.add_argument("-p", "--port", type=int, default=8000, help="the port (default 8000)")
        sub.add_argument(
            "-v", "--verbose", action="count", default=0, help="-v info, -vv debug, -vvv trace"
        )
    args = ap.parse_args(sys.argv[1:] if argv is None else argv)
    setup(args.verbose)
    path = Path(args.file)
    src = _read(path, args.file)
    if args.command == "fmt":
        from mathterpiece.fmt import layout

        _parsed(src, args.file)
        out = layout(src)
        if out != src:
            save(path, out)
        return
    if args.command in ("build", "serve"):
        return _build(path, args)
    forms = _parsed(src, args.file)
    if args.command == "parse":
        for form in forms:
            for line in _tree(form, 0):
                print(line)
        return
    try:
        if args.command == "check":
            compile_model(forms, path)
            print(f"{args.file}: no errors")
            return
        model = compile_model(forms, path)
    except (ParseError, CompileError) as e:
        _fail(_where(args.file, e))
    out = Path(args.output) if args.output else path.with_suffix(".mtpc")
    if _same_file(out, path):
        _fail(f"{out}: cannot be written: it is the source")
    save(out, write(model))
    logger.info("wrote %s", out)


def _build(path: Path, args) -> None:
    from mathterpiece.serve import PortError, Server

    if args.command == "build":
        try:
            out = build(path)
        except (ParseError, CompileError) as e:
            _fail(_where(args.file, e))
        except BuildError as e:
            _fail(f"{args.file}: {e}")
        print(f"wrote {out / 'index.html'}")
        return
    try:
        server = Server(path, args.port)
    except PortError as e:
        _fail(str(e))
    server.start()
    print(
        f"serving {args.file} at http://127.0.0.1:{server.port}, building again on each save",
        flush=True,
    )
    try:
        server.stopped.wait()
    except KeyboardInterrupt:
        server.stop()


def _read(path: Path, shown: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        _fail(f"{shown}: no such file")
    except IsADirectoryError:
        _fail(f"{shown}: cannot be read: it is a folder")
    except UnicodeDecodeError:
        _fail(f"{shown}: cannot be read: it is not UTF-8 text")
    except OSError as e:
        _fail(f"{shown}: cannot be read: {e.strerror}")


def _same_file(a: Path, b: Path) -> bool:
    """Two different paths can lead to one file: through a link, or with other capital letters on
    a file system that does not tell these apart."""
    try:
        return a.samefile(b)
    except OSError:
        return False


def _parsed(src: str, shown: str) -> tuple:
    try:
        return parse(src)
    except ParseError as e:
        _fail(f"{shown}:{e}")


def _tree(node, depth: int) -> Iterator[str]:
    """A node and what it holds, one per line: its position, its kind and its value, indented by
    its depth."""
    pad = "  " * depth
    match node:
        case (
            nodes.Form(items)
            | nodes.ListLit(items)
            | nodes.PointLit(items)
            | nodes.Brackets(items)
            | nodes.Bar(items)
            | nodes.Amp(items)
        ):
            kinds = {
                nodes.Form: "form",
                nodes.ListLit: "list",
                nodes.PointLit: "point",
                nodes.Brackets: "brackets",
            }
            kinds[nodes.Amp] = "amp"
            yield f"{pad}{node.pos} {kinds.get(type(node), 'bar')}"
            for item in items:
                yield from _tree(item, depth + 1)
        case nodes.Name(parts):
            shown = ".".join(p if isinstance(p, str) else "[…]" for p in parts)
            yield f"{pad}{node.pos} name {shown}"
            for part in parts:
                if not isinstance(part, str):
                    yield from _tree(part, depth + 1)
        case nodes.StrLit(value, tex=tex):
            yield f"{pad}{node.pos} {'tex string' if tex else 'string'} {value!r}"
        case nodes.NoneLit():
            yield f"{pad}{node.pos} none"
        case nodes.BoolLit(value):
            yield f"{pad}{node.pos} bool {'true' if value else 'false'}"
        case _:
            kind = {
                nodes.IntLit: "int",
                nodes.RatioLit: "ratio",
                nodes.RealLit: "real",
                nodes.ComplexLit: "complex",
                nodes.ColorLit: "color",
            }[type(node)]
            yield f"{pad}{node.pos} {kind} {node.value}"


def _where(file: str, e: CompileError | ParseError) -> str:
    """An error with its file: the file built, or the imported file it is in."""
    return str(e) if e.pos.file else f"{file}:{e}"


def _fail(msg: str) -> NoReturn:
    print(msg, file=sys.stderr)
    sys.exit(1)

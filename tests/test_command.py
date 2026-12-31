"""The mtp command and its subcommands. The spec leaves how the compiler is run to the
implementation (docs/spec/compiler-runtime.md, Rule compiler-input-output), so these are not
conformance tests."""

import errno
import json
import os
import shutil
import socket
import time
import urllib.request
from pathlib import Path

import pytest
from conformance.support import (
    mtpc,
    raw_mtpc,
)

from mathterpiece.cli import main
from mathterpiece.middle.contract import SPEC_VERSION

NEEDS_PNPM = pytest.mark.skipif(shutil.which("pnpm") is None, reason="pnpm is not installed")
NOT_ROOT = pytest.mark.skipif(os.geteuid() == 0, reason="root can read and write every file")

FIGURE = "(real k 1 (>= 0) (<= 2))\n(scene s (circle c (r k)))\n(canvas v s)\n"


def run(*args: str):
    """Runs the mtp command, and gives its exit status."""
    try:
        main(list(args))
    except SystemExit as e:
        return e.code
    return 0


@pytest.fixture
def figure(tmp_path):
    src = tmp_path / "dot.mtp"
    src.write_text(FIGURE)
    return src


@pytest.fixture
def locked():
    """Gives a function that takes the write permission from a folder until the test is over."""
    folders = []

    def lock(folder):
        folder.mkdir(exist_ok=True)
        folder.chmod(0o555)
        folders.append(folder)
        return folder

    yield lock
    for folder in folders:
        folder.chmod(0o755)


class TestSubcommands:
    def test_parse_prints_and_writes_no_file(self, figure, capsys):
        assert run("parse", str(figure)) == 0
        assert capsys.readouterr().out
        assert sorted(p.name for p in figure.parent.iterdir()) == ["dot.mtp"]

    def test_check_prints_no_errors_and_writes_no_file(self, figure, capsys):
        assert run("check", str(figure)) == 0
        assert capsys.readouterr().out == f"{figure}: no errors\n"
        assert sorted(p.name for p in figure.parent.iterdir()) == ["dot.mtp"]

    def test_compile_writes_the_mtpc(self, figure):
        assert run("compile", str(figure)) == 0
        assert (figure.parent / "dot.mtpc").exists()

    @NEEDS_PNPM
    def test_build_writes_the_folder(self, figure):
        assert run("build", str(figure)) == 0
        assert (figure.parent / "build_dot").is_dir()

    def test_fmt_writes_the_file_itself(self, tmp_path):
        src = tmp_path / "f.mtp"
        src.write_text("(real k  1)\n")
        assert run("fmt", str(src)) == 0
        assert sorted(p.name for p in tmp_path.iterdir()) == ["f.mtp"]

    @pytest.mark.parametrize("flag", ["-v", "-vv", "-vvv"])
    @pytest.mark.parametrize("command", ["parse", "check", "compile", "fmt"])
    def test_every_subcommand_takes_v(self, figure, command, flag):
        assert run(command, str(figure), flag) == 0

    @pytest.mark.parametrize("command", ["parse", "check", "compile", "build", "serve", "fmt"])
    def test_each_subcommand_takes_one_file(self, figure, command):
        assert run(command, str(figure), str(figure)) != 0
        assert run(command) != 0


class TestCommandErrors:
    @pytest.mark.parametrize("command", ["check", "compile", "build"])
    def test_a_rejected_source(self, tmp_path, command, capsys):
        src = tmp_path / "bad.mtp"
        src.write_text("(real k (* 2 j))\n")
        assert run(command, str(src)) == 1
        assert capsys.readouterr().err
        assert sorted(p.name for p in tmp_path.iterdir()) == ["bad.mtp"]

    @pytest.mark.parametrize("command", ["parse", "check", "compile", "build", "serve", "fmt"])
    def test_a_file_that_cannot_be_read(self, tmp_path, command, capsys):
        assert run(command, str(tmp_path / "missing.mtp")) == 1
        assert len(capsys.readouterr().err.strip().splitlines()) == 1
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize("command", ["parse", "check", "compile", "build", "serve", "fmt"])
    def test_a_folder_given_as_the_file(self, tmp_path, command, capsys):
        assert run(command, str(tmp_path)) == 1
        assert len(capsys.readouterr().err.strip().splitlines()) == 1

    @pytest.mark.parametrize("command", ["parse", "check", "compile", "build", "serve", "fmt"])
    def test_a_file_that_is_not_utf8(self, tmp_path, command, capsys):
        src = tmp_path / "f.mtp"
        src.write_bytes(b"(real k 1) ; \xff\n")
        assert run(command, str(src)) == 1
        assert len(capsys.readouterr().err.strip().splitlines()) == 1

    @NOT_ROOT
    @pytest.mark.parametrize("command", ["parse", "check", "compile", "build", "serve", "fmt"])
    def test_a_file_without_read_permission(self, figure, command, capsys):
        figure.chmod(0)
        assert run(command, str(figure)) == 1
        assert capsys.readouterr().err == f"{figure}: cannot be read: Permission denied\n"

    @NOT_ROOT
    @pytest.mark.parametrize("command", ["check", "compile", "build"])
    def test_an_imported_file_without_read_permission(self, tmp_path, command, capsys):
        (tmp_path / "lib.mtp").write_text("(color ink #'navy')\n")
        (tmp_path / "lib.mtp").chmod(0)
        src = tmp_path / "fig.mtp"
        src.write_text("(import lib)\n")
        assert run(command, str(src)) == 1
        lib = tmp_path / "lib.mtp"
        assert capsys.readouterr().err == f"{lib}: cannot be read: Permission denied\n"

    @pytest.mark.parametrize("command", ["check", "compile", "build"])
    def test_an_imported_file_that_is_a_link_to_nothing(self, tmp_path, command, capsys):
        (tmp_path / "lib.mtp").symlink_to(tmp_path / "gone.mtp")
        src = tmp_path / "fig.mtp"
        src.write_text("(import lib)\n")
        assert run(command, str(src)) == 1
        lib = tmp_path / "lib.mtp"
        assert capsys.readouterr().err == f"{lib}: cannot be read: No such file or directory\n"

    @pytest.mark.parametrize("inside", ["out.mtpc", "deeper/out.mtpc"])
    def test_compile_into_a_file_as_if_it_were_a_folder(self, figure, inside, capsys):
        blocker = figure.parent / "blocker"
        blocker.write_text("a file, so no folder can be made here")
        out = blocker / inside
        assert run("compile", str(figure), "-o", str(out)) == 1
        assert (
            capsys.readouterr().err == f"{out}: cannot be written: {out.parent} is not a folder\n"
        )
        assert blocker.read_text() == "a file, so no folder can be made here"

    def test_compile_to_a_path_that_is_a_folder(self, figure, capsys):
        out = figure.parent / "folder"
        out.mkdir()
        assert run("compile", str(figure), "-o", str(out)) == 1
        assert capsys.readouterr().err == f"{out}: cannot be written: it is a folder\n"

    @NOT_ROOT
    @pytest.mark.parametrize("inside", ["out.mtpc", "deeper/out.mtpc"])
    def test_compile_into_a_folder_without_write_permission(self, figure, locked, inside, capsys):
        out = locked(figure.parent / "folder") / inside
        assert run("compile", str(figure), "-o", str(out)) == 1
        assert capsys.readouterr().err == f"{out}: cannot be written: Permission denied\n"

    @NOT_ROOT
    def test_compile_onto_a_file_without_write_permission(self, figure, capsys):
        out = figure.parent / "dot.mtpc"
        out.write_text("mine")
        out.chmod(0o444)
        assert run("compile", str(figure)) == 1
        assert capsys.readouterr().err == f"{out}: cannot be written: Permission denied\n"
        assert out.read_text() == "mine"

    @NOT_ROOT
    def test_compile_next_to_a_source_in_a_folder_without_write_permission(
        self, figure, locked, capsys
    ):
        locked(figure.parent)
        assert run("compile", str(figure)) == 1
        out = figure.parent / "dot.mtpc"
        assert capsys.readouterr().err == f"{out}: cannot be written: Permission denied\n"

    @NEEDS_PNPM
    def test_build_when_its_folder_is_a_file(self, figure, capsys):
        out = figure.parent / "build_dot"
        out.write_text("mine")
        assert run("build", str(figure)) == 1
        printed = capsys.readouterr()
        assert printed.err == f"{out / 'dot.mtpc'}: cannot be written: {out} is not a folder\n"
        assert printed.out == ""
        assert out.read_text() == "mine"

    @NEEDS_PNPM
    def test_build_when_a_file_to_write_is_a_folder(self, figure, capsys):
        page = figure.parent / "build_dot" / "index.html"
        page.mkdir(parents=True)
        assert run("build", str(figure)) == 1
        assert capsys.readouterr().err == f"{page}: cannot be written: it is a folder\n"

    @NEEDS_PNPM
    @NOT_ROOT
    @pytest.mark.parametrize("which", [".", "build_dot"])
    def test_build_into_a_folder_without_write_permission(self, figure, locked, which, capsys):
        locked(figure.parent / which)
        assert run("build", str(figure)) == 1
        out = figure.parent / "build_dot" / "dot.mtpc"
        assert capsys.readouterr().err == f"{out}: cannot be written: Permission denied\n"

    @NOT_ROOT
    def test_fmt_of_a_file_without_write_permission(self, tmp_path, capsys):
        src = tmp_path / "f.mtp"
        src.write_text(TestMtpFmt.SRC)
        src.chmod(0o444)
        assert run("fmt", str(src)) == 1
        assert capsys.readouterr().err == f"{src}: cannot be written: Permission denied\n"
        assert src.read_text() == TestMtpFmt.SRC

    def test_a_port_that_is_taken(self, figure, capsys):
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0))
            taken.listen()
            port = taken.getsockname()[1]
            assert run("serve", str(figure), "-p", str(port)) == 1
        assert capsys.readouterr().err == f"port {port}: cannot be used: Address already in use\n"
        assert sorted(p.name for p in figure.parent.iterdir()) == ["dot.mtp"]

    @pytest.mark.parametrize("port", ["-1", "65536"])
    def test_a_number_that_is_no_port(self, figure, port, capsys):
        assert run("serve", str(figure), "-p", port) == 1
        assert capsys.readouterr().err == (
            f"port {port}: cannot be used: a port is a number from 0 to 65535\n"
        )

    def test_a_port_that_is_not_allowed(self, figure, monkeypatch, capsys):
        # Which ports are refused depends on the system, so the refusal is put in here.
        def refused(*args):
            raise PermissionError(errno.EACCES, "Permission denied")

        monkeypatch.setattr("mathterpiece.serve.ThreadingHTTPServer", refused)
        assert run("serve", str(figure), "-p", "80") == 1
        assert capsys.readouterr().err == "port 80: cannot be used: Permission denied\n"

    @pytest.mark.parametrize("error", [KeyError("x"), FileNotFoundError(2, "No such file", "x")])
    @pytest.mark.parametrize("command", ["check", "compile", "build"])
    def test_an_error_inside_the_compiler_keeps_its_traceback(
        self, figure, command, error, monkeypatch
    ):
        def broken(*args):
            raise error

        monkeypatch.setattr("mathterpiece.cli.compile_model", broken)
        monkeypatch.setattr("mathterpiece.build.compile_model", broken)
        with pytest.raises(type(error)):
            run(command, str(figure))


class TestMtpCompile:
    def test_next_to_the_source(self, figure, capsys):
        assert run("compile", str(figure)) == 0
        assert json.loads((figure.parent / "dot.mtpc").read_text()) == raw_mtpc(FIGURE)
        assert capsys.readouterr().out == ""

    @pytest.mark.parametrize("flag", ["-o", "--output"])
    def test_the_path_given_with_o_making_its_folder(self, figure, flag):
        out = figure.parent / "new" / "deeper" / "x.mtpc"
        assert run("compile", str(figure), flag, str(out)) == 0
        assert json.loads(out.read_text())["mtpc"] == SPEC_VERSION

    @staticmethod
    def refused(source, out, capsys, *args: str):
        """Checks that compile fails with one line about out, and that the source is unchanged."""
        assert run("compile", str(source), *args) == 1
        assert capsys.readouterr().err == f"{out}: cannot be written: it is the source\n"
        assert source.read_text() == FIGURE

    @pytest.mark.parametrize("out", ["dot.mtp", "./dot.mtp", "folder/../dot.mtp", "absolute"])
    def test_onto_the_source(self, figure, out, monkeypatch, capsys):
        monkeypatch.chdir(figure.parent)
        (figure.parent / "folder").mkdir()
        out = str(figure) if out == "absolute" else out
        self.refused(figure, Path(out), capsys, "-o", out)

    @pytest.mark.parametrize("make", ["symlink_to", "hardlink_to"])
    def test_onto_a_link_to_the_source(self, figure, make, capsys):
        link = figure.parent / "link"
        getattr(link, make)(figure)
        self.refused(figure, link, capsys, "-o", str(link))

    def test_onto_the_file_that_the_source_links_to(self, figure, capsys):
        link = figure.parent / "link.mtp"
        link.symlink_to(figure)
        self.refused(link, figure, capsys, "-o", str(figure))

    def test_onto_the_source_with_other_capital_letters(self, figure, capsys):
        out = figure.parent / "DOT.mtp"
        if not out.exists():
            pytest.skip("this file system tells dot.mtp and DOT.mtp apart")
        self.refused(figure, out, capsys, "-o", str(out))

    def test_a_source_that_has_the_name_of_its_output(self, figure, capsys):
        source = figure.rename(figure.parent / "dot.mtpc")
        self.refused(source, source, capsys)

    def test_onto_another_file(self, figure):
        out = figure.parent / "old.mtpc"
        out.write_text(FIGURE)
        assert run("compile", str(figure), "-o", str(out)) == 0
        assert json.loads(out.read_text())["mtpc"] == SPEC_VERSION
        assert figure.read_text() == FIGURE


@NEEDS_PNPM
class TestMtpBuild:
    def test_the_folder_and_its_three_files(self, figure, capsys):
        (figure.parent / "build_dot").mkdir()
        (figure.parent / "build_dot" / "notes.txt").write_text("mine")
        assert run("build", str(figure)) == 0
        out = figure.parent / "build_dot"
        assert sorted(p.name for p in out.iterdir()) == [
            "dot.mtpc", "index.html", "mathterpiece.js", "notes.txt",
        ]  # fmt: skip
        assert (out / "notes.txt").read_text() == "mine"
        assert capsys.readouterr().out == f"wrote {out / 'index.html'}\n"
        assert json.loads((out / "dot.mtpc").read_text()) == raw_mtpc(FIGURE)

    def test_the_runtime_script_is_the_same_for_every_world_model(self, tmp_path):
        a, b = tmp_path / "a.mtp", tmp_path / "b.mtp"
        a.write_text(FIGURE)
        b.write_text("(real j 2)\n")
        assert run("build", str(a)) == 0 and run("build", str(b)) == 0
        script = lambda n: (tmp_path / f"build_{n}" / "mathterpiece.js").read_bytes()  # noqa: E731
        assert script("a") == script("b")


def _get(url: str) -> str:
    return urllib.request.urlopen(url, timeout=5).read().decode()


@NEEDS_PNPM
class TestMtpServe:
    def test_serves_the_page_and_counts_the_builds(self, figure):
        from mathterpiece.serve import Server

        server = Server(figure, port=0)
        server.start()
        try:
            url = f"http://127.0.0.1:{server.port}"
            assert '"name":"v"' in _get(url) and '"name":"v"' in _get(f"{url}/any/other/path")
            before = int(_get(f"{url}/version"))
            time.sleep(0.05)
            figure.write_text(FIGURE.replace("(canvas v s)", "(canvas w s)"))
            server.check()
            assert int(_get(f"{url}/version")) > before
            assert '"name":"w"' in _get(url)
        finally:
            server.stop()

    def test_a_build_that_fails_serves_the_error_and_goes_on(self, figure):
        from mathterpiece.serve import Server

        server = Server(figure, port=0)
        server.start()
        try:
            url = f"http://127.0.0.1:{server.port}"
            time.sleep(0.05)
            figure.write_text("(real k (* 2 j))\n")
            server.check()
            assert '"name":"v"' not in _get(url)
            time.sleep(0.05)
            figure.write_text(FIGURE)
            server.check()
            assert '"name":"v"' in _get(url)
        finally:
            server.stop()

    @staticmethod
    def save(path, data: bytes) -> None:
        """Saves by a rename, so that the thread that watches never reads a file half written."""
        new = path.with_name("new")
        new.write_bytes(data)
        new.replace(path)

    @staticmethod
    def after(url: str, version: int) -> str:
        """The page of the first build after the one with this number."""
        end = time.monotonic() + 30
        while int(_get(f"{url}/version")) == version and time.monotonic() < end:
            time.sleep(0.02)
        assert int(_get(f"{url}/version")) == version + 1
        return _get(url)

    def test_a_save_that_is_not_utf8_shows_the_line_of_compile_and_goes_on(self, figure, capsys):
        from mathterpiece.serve import Server

        server = Server(figure, port=0)
        server.start()
        try:
            url = f"http://127.0.0.1:{server.port}"
            self.save(figure, b"(real k 1) ; \xff\n")
            page = self.after(url, 1)
            assert capsys.readouterr().err == ""
            assert run("compile", str(figure)) == 1
            line = capsys.readouterr().err.strip()
            assert line == f"{figure}: cannot be read: it is not UTF-8 text"
            assert f">{line}</pre>" in page
            self.save(figure, FIGURE.encode())
            assert '"name":"v"' in self.after(url, 2)
        finally:
            server.stop()

    @NOT_ROOT
    def test_a_source_that_can_no_longer_be_read_shows_the_line_of_compile(self, figure, capsys):
        from mathterpiece.serve import Server

        server = Server(figure, port=0)
        server.http.server_close()
        figure.chmod(0)
        server.check()
        assert f">{figure}: cannot be read: Permission denied</pre>" in server.html
        assert capsys.readouterr().err == ""

    @pytest.mark.parametrize(
        "error", [KeyError("x"), RecursionError("x"), FileNotFoundError(2, "No such file", "x")]
    )
    def test_a_crash_of_the_compiler_prints_one_traceback_and_goes_on(
        self, figure, error, monkeypatch, capsys
    ):
        from mathterpiece import build
        from mathterpiece.serve import Server

        def broken(*args):
            raise error

        works = build.compile_model
        server = Server(figure, port=0)
        server.start()
        try:
            url = f"http://127.0.0.1:{server.port}"
            monkeypatch.setattr(build, "compile_model", broken)
            self.save(figure, f"{FIGURE}; saved\n".encode())
            page = self.after(url, 1)
            server.check()
            server.check()
            printed = capsys.readouterr().err
            assert printed.count("Traceback (most recent call last)") == 1
            assert printed.splitlines()[-1].startswith(type(error).__name__)
            assert "dot.mtp: the compiler stopped with an error of its own" in page
            monkeypatch.setattr(build, "compile_model", works)
            self.save(figure, FIGURE.encode())
            assert '"name":"v"' in self.after(url, 2)
        finally:
            server.stop()

    def test_a_crash_in_the_first_build(self, figure, monkeypatch, capsys):
        from mathterpiece import build
        from mathterpiece.serve import Server

        def broken(*args):
            raise KeyError("x")

        works = build.compile_model
        monkeypatch.setattr(build, "compile_model", broken)
        server = Server(figure, port=0)
        server.http.server_close()
        assert "the compiler stopped with an error of its own" in server.html
        assert capsys.readouterr().err.count("Traceback (most recent call last)") == 1
        monkeypatch.setattr(build, "compile_model", works)
        figure.write_text(f"{FIGURE}; saved\n")
        server.check()
        assert '"name":"v"' in server.html

    def test_each_script_is_built_once_for_each_build(self, figure, monkeypatch):
        from mathterpiece import build
        from mathterpiece.serve import Server

        built, bundle = [], build._bundle

        def counted(file):
            built.append(file)
            return bundle(file)

        monkeypatch.setattr(build, "_bundle", counted)
        server = Server(figure, port=0)
        server.http.server_close()
        assert sorted(built) == ["inventory.js", "mathterpiece.js"]
        built.clear()
        figure.write_text(FIGURE.replace("(canvas v s)", "(canvas other s)"))
        server.check()
        assert '"name":"other"' in server.html
        assert sorted(built) == ["inventory.js", "mathterpiece.js"]

    def test_the_page_is_the_page_of_build_with_the_reload_script(self, figure):
        from mathterpiece.serve import RELOAD, Server

        figure.write_text(f"; A dot & a <slider>, \u00e9.\n{FIGURE}")
        server = Server(figure, port=0)
        server.http.server_close()
        assert server.html.count(RELOAD) == 1
        page = (figure.parent / "build_dot" / "index.html").read_bytes()
        assert server.html.replace(RELOAD, "").encode() == page
        assert run("build", str(figure)) == 0
        assert (figure.parent / "build_dot" / "index.html").read_bytes() == page

    def test_saving_an_imported_file_builds_again(self, tmp_path):
        from mathterpiece.serve import Server

        (tmp_path / "lib.mtp").write_text("(color ink #'navy')\n")
        src = tmp_path / "fig.mtp"
        src.write_text("(import lib)\n(scene s (circle c (r 1) (fill lib.ink)))\n(canvas v s)\n")
        server = Server(src, port=0)
        server.start()
        try:
            url = f"http://127.0.0.1:{server.port}"
            before = int(_get(f"{url}/version"))
            (tmp_path / "lib.mtp").write_text("(color ink const@#'darkblue')\n")
            end = time.monotonic() + 30
            while int(_get(f"{url}/version")) == before and time.monotonic() < end:
                time.sleep(0.02)
            assert int(_get(f"{url}/version")) > before
        finally:
            server.stop()


@NEEDS_PNPM
class TestFilesThatServeWatches:
    """A save of any file that the last build read, or looked for, builds again. These tests call
    check themselves, where mtp serve calls it several times each second."""

    USES_LIB = "(import lib)\n(real v lib.k)\n"
    # The error page has no block with the model.
    BUILT = 'type="application/json"'

    @pytest.fixture
    def save(self, tmp_path):
        """Gives a function that writes a file 1 ms after the save before it, by the file's own
        time, so that no test depends on how fine the clock of the file system is."""
        clock = time.time_ns()

        def write(name, text):
            nonlocal clock
            clock += 10**6
            path = tmp_path / name
            path.write_text(text)
            os.utime(path, ns=(clock, clock))
            return path

        return write

    @pytest.fixture
    def serve(self):
        from mathterpiece.serve import Server

        servers = []

        def make(path):
            servers.append(Server(path, port=0))
            return servers[-1]

        yield make
        for server in servers:
            server.http.server_close()

    @staticmethod
    def builds(server) -> int:
        """The number of builds that two checks in a row do."""
        before = server.version
        server.check()
        server.check()
        return server.version - before

    def test_an_import(self, save, serve):
        save("lib.mtp", "(real k const@3)\n")
        server = serve(save("fig.mtp", self.USES_LIB))
        assert self.builds(server) == 0
        save("lib.mtp", "(real k const@4)\n")
        assert self.builds(server) == 1

    def test_an_import_of_an_import(self, save, serve):
        save("deep.mtp", "(real k const@3)\n")
        save("lib.mtp", "(import deep k)\n(real j k)\n")
        server = serve(save("fig.mtp", "(import lib)\n(real v lib.j)\n"))
        assert self.BUILT in server.html
        save("deep.mtp", "(real k const@4)\n")
        assert self.builds(server) == 1

    def test_the_source_saved_twice_within_a_second(self, save, serve):
        server = serve(save("fig.mtp", "(real k 3)\n"))
        for text in ("(real k 4)\n", "(real k 5)\n"):
            save("fig.mtp", text)
            assert self.builds(server) == 1

    def test_an_import_saved_twice_within_a_second(self, save, serve):
        save("lib.mtp", "(real k const@3)\n")
        server = serve(save("fig.mtp", self.USES_LIB))
        for text in ("(real k const@4)\n", "(real k const@5)\n"):
            save("lib.mtp", text)
            assert self.builds(server) == 1

    @pytest.mark.parametrize("mistake", ["(real k nothing)\n", "(real k", "(canvas k s)\n"])
    def test_a_mistake_in_an_import(self, save, serve, mistake):
        save("lib.mtp", mistake)
        server = serve(save("fig.mtp", self.USES_LIB))
        assert self.BUILT not in server.html
        assert self.builds(server) == 0
        save("lib.mtp", "(real k const@3)\n")
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_a_mistake_in_the_source_after_the_import(self, save, serve):
        save("lib.mtp", "(real j const@3)\n")
        server = serve(save("fig.mtp", self.USES_LIB))
        assert self.BUILT not in server.html
        save("lib.mtp", "(real k const@3)\n")
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_an_import_that_is_added_and_then_removed(self, save, serve):
        save("lib.mtp", "(real k const@3)\n")
        server = serve(save("fig.mtp", "(real v 1)\n"))
        save("lib.mtp", "(real k const@4)\n")
        assert self.builds(server) == 0
        save("fig.mtp", self.USES_LIB)
        assert self.builds(server) == 1
        save("lib.mtp", "(real k const@5)\n")
        assert self.builds(server) == 1
        save("fig.mtp", "(real v 1)\n")
        assert self.builds(server) == 1
        save("lib.mtp", "(real k const@6)\n")
        assert self.builds(server) == 0

    def test_an_import_that_is_deleted_and_comes_back(self, save, serve, tmp_path):
        lib = save("lib.mtp", "(real k const@3)\n")
        server = serve(save("fig.mtp", self.USES_LIB))
        lib.rename(tmp_path / "away")
        assert self.builds(server) == 1
        assert "no lib.mtp next to" in server.html
        (tmp_path / "away").rename(lib)
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_an_import_that_is_missing_at_first(self, save, serve):
        server = serve(save("fig.mtp", self.USES_LIB))
        assert "no lib.mtp next to" in server.html
        assert self.builds(server) == 0
        save("lib.mtp", "(real k const@3)\n")
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_an_import_whose_name_had_other_capital_letters(self, save, serve, tmp_path):
        # On a file system that does not tell the letters apart, Lib.mtp is there all along.
        lib = save("lib.mtp", "(real k const@3)\n")
        server = serve(save("fig.mtp", "(import Lib)\n(real v Lib.k)\n"))
        assert "no Lib.mtp next to" in server.html
        lib.rename(tmp_path / "Lib.mtp")
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_a_file_that_comes_before_one_of_the_standard_library(self, save, serve):
        server = serve(save("fig.mtp", "(import colors)\n(color c (colors.viridis 0.5))\n"))
        assert self.BUILT in server.html
        colors = save("colors.mtp", "(real k const@3)\n")
        assert self.builds(server) == 1
        assert self.BUILT not in server.html
        colors.unlink()
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_a_file_that_comes_before_rand(self, save, serve):
        # The standard library has no file for rand.
        server = serve(save("fig.mtp", "(import rand)\n(real v (rand.rand))\n"))
        assert self.BUILT in server.html
        save("rand.mtp", "(real k const@3)\n")
        assert self.builds(server) == 1
        assert self.BUILT not in server.html

    @pytest.mark.parametrize("name", ["fig.mtp", "lib.mtp"])
    def test_a_new_file_renamed_over_the_old_one(self, save, serve, tmp_path, name):
        lib = save("lib.mtp", "(real k const@3)\n")
        fig = save("fig.mtp", self.USES_LIB)
        server = serve(fig)
        old = {"fig.mtp": fig, "lib.mtp": lib}[name]
        new = save("new", old.read_text().replace("v", "w").replace("3", "4"))
        # The same length and time as the old file, so only the file itself is another one.
        os.utime(new, ns=(old.stat().st_mtime_ns,) * 2)
        new.replace(old)
        assert self.builds(server) == 1

    def test_the_file_that_an_imported_link_leads_to(self, save, serve, tmp_path):
        save("real.mtp", "(real k const@3)\n")
        (tmp_path / "lib.mtp").symlink_to(tmp_path / "real.mtp")
        server = serve(save("fig.mtp", self.USES_LIB))
        save("real.mtp", "(real k const@4)\n")
        assert self.builds(server) == 1

    @NOT_ROOT
    def test_an_import_that_cannot_be_read_at_first(self, save, serve):
        lib = save("lib.mtp", "(real k const@3)\n")
        lib.chmod(0)
        server = serve(save("fig.mtp", self.USES_LIB))
        assert f"{lib}: cannot be read: Permission denied" in server.html
        lib.chmod(0o644)
        assert self.builds(server) == 1
        assert self.BUILT in server.html

    def test_an_import_saved_while_the_build_runs(self, save, serve, monkeypatch):
        from mathterpiece import build

        save("lib.mtp", "(real k const@3)\n")
        fig = save("fig.mtp", self.USES_LIB)
        write, texts = build.write, ["(real k const@4)\n"]

        def save_and_write(model):
            if texts:
                save("lib.mtp", texts.pop())
            return write(model)

        monkeypatch.setattr(build, "write", save_and_write)
        server = serve(fig)
        assert self.builds(server) == 1

    def test_a_source_that_is_deleted_keeps_the_last_page(self, save, serve, tmp_path):
        save("lib.mtp", "(real k const@3)\n")
        fig = save("fig.mtp", self.USES_LIB)
        server = serve(fig)
        fig.rename(tmp_path / "away")
        save("lib.mtp", "(real k const@4)\n")
        assert self.builds(server) == 0
        assert self.BUILT in server.html
        (tmp_path / "away").rename(fig)
        assert self.builds(server) == 1


class TestMtpFmt:
    SRC = "; a comment\n(real k   1 ; the radius\n  (>= 0))\n\n\n\n(scene s (circle c (r k)))\n"

    def test_a_syntax_error_is_rejected_and_the_file_is_left_alone(self, tmp_path):
        src = tmp_path / "f.mtp"
        src.write_text("(real k\n")
        assert run("fmt", str(src)) == 1
        assert src.read_text() == "(real k\n"

    def test_the_file_keeps_its_comments_and_its_meaning(self, tmp_path):
        src = tmp_path / "f.mtp"
        src.write_text(self.SRC)
        assert run("fmt", str(src)) == 0
        out = src.read_text()
        assert "; a comment" in out and "; the radius" in out
        assert mtpc(out) == mtpc(self.SRC)

    def test_a_file_in_the_layout_is_not_written(self, tmp_path):
        src = tmp_path / "f.mtp"
        src.write_text(self.SRC)
        run("fmt", str(src))
        before = src.stat().st_mtime_ns
        os.utime(src, ns=(before - 10**9, before - 10**9))
        assert run("fmt", str(src)) == 0
        assert src.stat().st_mtime_ns == before - 10**9

    def test_fmt_runs_no_step_after_parse(self, tmp_path):
        src = tmp_path / "f.mtp"
        src.write_text("(real k   unknown-name)\n")
        assert run("fmt", str(src)) == 0

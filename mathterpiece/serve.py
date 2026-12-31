"""mtp serve (docs/data-model.md, "The mtp command"): builds a figure, serves its page on the
author's machine, and builds again and reloads the page whenever the source or a file that it
imports is saved. A build that fails shows its error on the page until the next save."""

import html
import os
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mathterpiece.build import BuildError, build_with_page, page
from mathterpiece.errors import CompileError, FileError
from mathterpiece.parse import ParseError

# The page asks for the build's number and reloads when it changes.
RELOAD = """<script>
  let seen = null;
  setInterval(async () => {
    try {
      const now = await (await fetch("/version")).text();
      if (seen !== null && now !== seen) location.reload();
      seen = now;
    } catch {}
  }, 400);
</script>"""


class PortError(Exception):
    pass


def _state(path: Path) -> tuple | None:
    """What a save of a file changes, or None without the file. A save can give a file the time
    that it had before, when an editor renames a new file over the old one, so the time alone is
    not enough."""
    try:
        s = path.stat()
    except OSError:
        return None
    try:
        # An import is found only by its exact name, also on a file system that does not tell
        # lib.mtp and Lib.mtp apart.
        exact = path.name in os.listdir(path.parent)
    except OSError:
        exact = False
    return s.st_mtime_ns, s.st_size, s.st_ino, s.st_mode, exact


class Server:
    def __init__(self, path: Path, port: int = 8000):
        self.path = Path(path)
        self.version = 0
        self.html = ""
        # The source and each place where the last build looked for an import, with the state from
        # before the build read it, so that a save during the build is seen by the next check.
        self.files: dict[Path, tuple | None] = {}
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                with server.lock:
                    body = str(server.version) if self.path == "/version" else server.html
                data = body.encode()
                self.send_response(200)
                self.send_header(
                    "Content-Type", "text/plain" if self.path == "/version" else "text/html"
                )
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, format, *args):
                pass

        try:
            self.http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OverflowError as e:
            raise PortError(
                f"port {port}: cannot be used: a port is a number from 0 to 65535"
            ) from e
        except OSError as e:
            raise PortError(f"port {port}: cannot be used: {e.strerror}") from e
        self.port = self.http.server_address[1]
        self.check()

    def check(self) -> None:
        """Builds again if the source or a file that it imports changed since the last build."""
        with self.lock:
            source = _state(self.path)
            if source is None:
                return
            if self.files and all(_state(p) == state for p, state in self.files.items()):
                return
            files = self.files = {self.path: source}

            def looked(path: Path) -> None:
                # One build may look for a file more than once: the first state counts.
                if path not in files:
                    files[path] = _state(path)

            try:
                _, parts = build_with_page(self.path, looked)
                self.html = page(*parts, RELOAD)
            except (ParseError, CompileError, BuildError, FileError) as e:
                pos = getattr(e, "pos", None)
                named = isinstance(e, FileError) or (pos is not None and pos.file)
                where = str(e) if named else f"{self.path.name}:{e}"
                self.html = _error_page(self.path.name, where)
            except Exception:
                # Without this, the thread that watches the files would end here.
                traceback.print_exc()
                self.html = _error_page(
                    self.path.name,
                    f"{self.path.name}: the compiler stopped with an error of its own, which is a"
                    " bug in mathterpiece. The terminal has the details.",
                )
            self.version += 1

    def start(self) -> None:
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        while not self.stopped.wait(0.25):
            self.check()

    def stop(self) -> None:
        self.stopped.set()
        self.http.shutdown()
        self.http.server_close()


def _error_page(name: str, message: str) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(name)}</title></head>
<body style="font-family: system-ui, sans-serif; margin: 2rem">
<h1>{html.escape(name)}</h1>
<pre style="color: #a33; white-space: pre-wrap">{html.escape(message, quote=False)}</pre>
<p>Save the file again to build it.</p>
{RELOAD}
</body></html>
"""

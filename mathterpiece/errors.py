from pathlib import Path

from mathterpiece.nodes import Pos


class FileError(Exception):
    """The system refuses to read or write a file, which is no error of the source or of the
    compiler."""

    def __init__(self, path: Path, action: str, e: OSError | UnicodeDecodeError):
        if isinstance(e, IsADirectoryError):
            reason = "it is a folder"
        elif isinstance(e, UnicodeDecodeError):
            reason = "it is not UTF-8 text"
        elif isinstance(e, FileExistsError | NotADirectoryError):
            # Making the folders above path stopped at this one.
            reason = f"{e.filename} is not a folder"
        else:
            reason = e.strerror
        super().__init__(f"{path}: cannot be {action}: {reason}")


class CompileError(Exception):
    """A step after the parse step rejects the source."""

    def __init__(self, msg: str, pos: Pos, rules: tuple[str, ...] = ()):
        super().__init__(f"{pos}: {msg}")
        self.msg = msg
        self.pos = pos
        # The labels of the rules of the spec that the source breaks (Rule conformance).
        self.rules = rules

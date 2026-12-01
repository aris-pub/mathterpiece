from mathterpiece.nodes import Pos


class CompileError(Exception):
    """A step after the parse step rejects the source."""

    def __init__(self, msg: str, pos: Pos):
        super().__init__(f"{pos}: {msg}")
        self.msg = msg
        self.pos = pos

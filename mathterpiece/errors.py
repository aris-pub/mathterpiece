from mathterpiece.nodes import Pos


class CompileError(Exception):
    """A step after the parse step rejects the source."""

    def __init__(self, msg: str, pos: Pos, rules: tuple[str, ...] = ()):
        super().__init__(f"{pos}: {msg}")
        self.msg = msg
        self.pos = pos
        # The labels of the rules of the spec that the source breaks (Rule conformance).
        self.rules = rules

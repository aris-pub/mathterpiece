"""The new compiler, step by step as Rule compile-steps (docs/spec/compiler-runtime.md) orders
them: parse, rewrite, prove, then expand, fold and write the model."""

from collections.abc import Callable
from pathlib import Path

from mathterpiece.errors import CompileError
from mathterpiece.middle.lower import lower
from mathterpiece.middle.prove import NameFound, TemplatesFound, _Prover, prover
from mathterpiece.middle.reads import check_reads
from mathterpiece.middle.resolve import of_files, resolve
from mathterpiece.middle.rewrite import rewrite
from mathterpiece.middle.sites import number_places
from mathterpiece.middle.writers import check as check_writers
from mathterpiece.model import Model
from mathterpiece.parse import parse


def compile_source(src: str, path: Path | None = None) -> Model:
    return compile_forms(parse(src), path)


def proved(
    forms: tuple, path: Path | None = None, looked: Callable[[Path], None] | None = None
) -> tuple:
    """The names of the forms resolved, and the prover after it has checked them. resolve calls
    looked."""
    hides: dict = {}
    built: dict = {}

    def attempt(nameless: frozenset = frozenset()) -> tuple:
        core = rewrite(forms, of_files(hides))
        resolved = resolve(core, path=path, hides=hides, looked=looked, built=built)
        number_places(resolved)
        return resolved, prover(resolved, frozenset(hides), frozenset(built), nameless)

    while True:
        try:
            resolved, p = attempt()
            if not p.shapes_with_no_name:
                return resolved, p
            # The bodies are checked again, with none as the name of these shapes.
            return with_no_name(p, attempt)
        except TemplatesFound as e:
            # The shapes declared with them are resolved as those of any other motif.
            built = built | e.kinds
        except NameFound as e:
            # The uses of the name after the declaration refer to it.
            hides = {**hides, (e.text, e.within): e.pos}


def with_no_name(p: _Prover, attempt: Callable) -> tuple:
    """What proved gives for a source with a shape that has no name, though the body of its motif or
    its variant reads that name. attempt proves the source for some motifs and variants, by their
    keys, with none among the values of the name. When that is an error, the shape needs a name
    (Rule motif-shapes)."""
    keys = [key for key, _ in p.shapes_with_no_name]
    try:
        return attempt(frozenset(keys))
    except CompileError as e:
        for key in dict.fromkeys(keys):
            try:
                attempt(frozenset({key}))
            except CompileError:
                p.needs_a_name(key)
        raise e


def prove_forms(
    forms: tuple, path: Path | None = None, looked: Callable[[Path], None] | None = None
) -> tuple:
    """The rewrite and prove steps, which reject a source or pass it on (Rule
    step-rejects-or-passes)."""
    resolved, p = proved(forms, path, looked)
    written = check_writers(resolved, p)
    return resolved, p, written


def compile_forms(
    forms: tuple, path: Path | None = None, looked: Callable[[Path], None] | None = None
) -> Model:
    """The model of parsed forms, by the steps after parsing. resolve calls looked."""
    model = lower(*prove_forms(forms, path, looked))
    # A check of the prove step that needs the copies of motifs and foreach forms.
    check_reads(model)
    return model

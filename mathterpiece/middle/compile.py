"""The new compiler, step by step as Rule compile-steps (docs/spec/compiler-runtime.md) orders
them: parse, rewrite, prove, then expand, fold and write the model."""

from collections.abc import Callable
from pathlib import Path

from mathterpiece.middle.lower import lower
from mathterpiece.middle.prove import NameFound, TemplatesFound, prover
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
    while True:
        core = rewrite(forms, of_files(hides))
        resolved = resolve(core, path=path, hides=hides, looked=looked, built=built)
        number_places(resolved)
        try:
            return resolved, prover(resolved, frozenset(hides), frozenset(built))
        except TemplatesFound as e:
            # The shapes declared with them are resolved as those of any other motif.
            built = built | e.kinds
        except NameFound as e:
            # The uses of the name after the declaration refer to it.
            hides = {**hides, (e.text, e.within): e.pos}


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

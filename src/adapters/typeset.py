"""Makes a PDF out of a template and the data it prints, with Typst inside this process.

The template is code and comes with the image. The data holds what people and models wrote: it goes
in as one JSON text, so nothing in it is ever run. What comes out is looked at before anybody gets
it. An error of Typst quotes the text it stumbled over, so no message of it leaves this file.
"""

import json
import os
import re
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from functools import lru_cache
from tempfile import TemporaryDirectory
from typing import Any, NamedTuple

import typst

MOST_BYTES = 2_097_152
CONTENTS, END = "muc_luc", "het"
# Accessible to screen readers. The same standard refuses a letter that no font has.
_STANDARD: list[typst.PDFStandard] = ["ua-1"]
_PROXIES = ("ALL_PROXY", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")
# Nothing listens there.
_NOWHERE = "http://127.0.0.1:9"


class Unfit(Exception):
    """No file, or not the one that was asked for. Says which check, and nothing of the content."""


class File(NamedTuple):
    data: bytes
    pages: int


@lru_cache(maxsize=1)
def _fonts() -> typst.Fonts:
    """Those inside the package. What else a machine has must not change a file."""
    return typst.Fonts(include_system_fonts=False)


@contextmanager
def _offline() -> Iterator[None]:
    """Typst fetches a package that a template names, and has no switch for that."""
    names = [*_PROXIES, *(name.lower() for name in _PROXIES)]
    before = {name: os.environ.pop(name) for name in names if name in os.environ}
    os.environ |= {"ALL_PROXY": _NOWHERE, "HTTPS_PROXY": _NOWHERE, "HTTP_PROXY": _NOWHERE}
    try:
        yield
    finally:
        for name in names:
            os.environ.pop(name, None)
        os.environ |= before


def _forget(given: Mapping[str, Any]) -> None:
    """Typst keeps what it worked out for the next ten documents, a hundred megabytes for each, and
    the next report has nothing in common with this one. Empty pages take a millisecond."""
    for _ in range(12):
        typst.compile(b"", format="pdf", **given)


def typeset(source: bytes, data: Mapping[str, Any], chapters: Sequence[str]) -> File:
    """chapters: the marks that have to be found between the contents and the end, in order."""
    with TemporaryDirectory() as empty, _offline():
        given: dict[str, Any] = {
            "root": empty,
            "package_path": empty,
            "package_cache_path": empty,
            "font_paths": _fonts(),
            "sys_inputs": {"data": json.dumps(data, ensure_ascii=False)},
        }
        try:
            made, warnings = typst.compile_with_warnings(
                source, format="pdf", pdf_standards=_STANDARD, **given
            )
            marks = json.loads(typst.query(source, "<moc>", field="value", **given))
        except RuntimeError:
            raise Unfit("typst") from None
        finally:
            _forget(given)
    if warnings:
        raise Unfit("warnings")
    return checked(made, marks, chapters)


def checked(made: bytes, marks: Sequence[Mapping[str, Any]], chapters: Sequence[str]) -> File:
    if not made.startswith(b"%PDF-") or not made.rstrip().endswith(b"%%EOF"):
        raise Unfit("broken")
    if len(made) > MOST_BYTES:
        raise Unfit("size")
    if [mark["id"] for mark in marks] != [CONTENTS, *chapters, END]:
        raise Unfit("chapters")
    # Counted in the file itself, not in what Typst says about it.
    pages = len(re.findall(rb"/Type\s*/Page\b", made))
    at = [mark["page"] for mark in marks]
    if at != sorted(at) or at[0] < 1 or at[-1] != pages:
        raise Unfit("pages")
    return File(made, pages)

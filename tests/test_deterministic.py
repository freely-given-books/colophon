"""The same commit builds the same bytes: with Book.epoch set (a release sets
it to the commit's time), every file a book's build writes (print PDFs,
covers, front panels, EPUBs, the reader and comparison pages) is byte for byte
the same however often, and whenever, it is built."""

import hashlib
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fgb  # noqa: E402

BOOK = "jonathan-edwards/an-account-of-the-revival-at-northampton"   # a short book


def test_env_carries_the_epoch_only_when_set(tmp_path):
    bk = fgb.Book.__new__(fgb.Book)
    assert bk.env() is None
    bk.epoch = 1764979200
    env = bk.env()
    assert env["SOURCE_DATE_EPOCH"] == "1764979200"
    assert os.environ.get("SOURCE_DATE_EPOCH") != "1764979200"   # never set in os.environ
    out = fgb.run(sys.executable, "-c", "import os; print(os.environ['SOURCE_DATE_EPOCH'])",
                  quiet=True, env=env)
    assert out.strip() == "1764979200"


@pytest.mark.skipif(not all(shutil.which(t) for t in ("typst", "epubcheck", "pdftohtml")),
                    reason="needs typst, epubcheck and poppler")
@pytest.mark.skipif(not (fgb.REPO / "books" / BOOK).is_dir(), reason=f"no {BOOK} here")
def test_a_book_builds_twice_the_same(tmp_path):
    import packages
    packages.setup()

    def build(out):
        out.mkdir()
        bk = fgb.Book(fgb.REPO / "books" / BOOK)
        bk.epoch = 1764979200
        files = fgb.build_pdf(bk, out, covers=True, edition="classic")
        files += fgb.build_epub(bk, out, edition="classic")
        files += fgb.build_web(bk, out, files)
        return {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                for f in out.iterdir() if f.is_file()}

    a, b = build(tmp_path / "a"), build(tmp_path / "b")
    assert any(n.endswith(".pdf") for n in a) and any(n.endswith(".epub") for n in a)
    assert a == b, sorted(n for n in a.keys() | b.keys() if a.get(n) != b.get(n))

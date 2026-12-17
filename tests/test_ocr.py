"""The OCR bundle: pages exported in the witness layout and read back."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ocr.bundle import Bundle, pages_of  # noqa: E402


def test_export_and_read_back(tmp_path):
    b = tmp_path / "scan-1700"
    (b / "source").mkdir(parents=True)
    (b / "source" / "a.png").write_bytes(b"")
    (b / "source" / "b.png").write_bytes(b"")
    pages = b / "kraken" / "pages"
    pages.mkdir(parents=True)
    (pages / "000001.txt").write_text("THE PREFACE\nTo the Reader.\n")
    (pages / "000002.txt").write_text("Temptation, in general\n")
    out = Bundle(b).export("kraken")
    assert out == tmp_path / "scan-1700.kraken.witness.txt"
    text = out.read_text()
    assert text.startswith("--- Source PDF page 1 (OCR sequence 1) ---\n")
    assert pages_of(text) == {1: "THE PREFACE\nTo the Reader.", 2: "Temptation, in general"}
    full = (b / "kraken" / "full-text.txt").read_text()
    assert pages_of(full) == pages_of(text)


def test_watched_stops_a_hung_page(tmp_path):
    """A reader that hangs on a page is stopped after the limit; the pages before it are kept."""
    from ocr.engines import watched
    script = tmp_path / "reader.py"
    script.write_text(
        "import sys, time, pathlib\n"
        "out = pathlib.Path(sys.argv[1])\n"
        "for n in sys.argv[2:]:\n"
        "    if n == '3': time.sleep(60)\n"
        "    (out / f'{int(n):06d}.txt').write_text('x')\n")
    out = tmp_path / "pages"
    out.mkdir()
    cmd = [sys.executable, str(script), str(out), "1", "2", "3", "4"]
    done, stuck = watched(cmd, out, [1, 2, 3, 4], limit=2, log=tmp_path / "log")
    assert done == [1, 2] and stuck == 3
    done, stuck = watched([sys.executable, str(script), str(out), "4"], out, [4], 2, tmp_path / "log")
    assert done == [4] and stuck is None

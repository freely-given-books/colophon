"""crops: lines found through PaddleOCR's line boxes, or Tesseract's (the fallback)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ocr import crops  # noqa: E402
from ocr.bundle import Bundle  # noqa: E402

LINES = [("Yea, God is a great deal more angry", 100), ("with great Numbers that are now", 160),
         ("on Earth, yea doubtless with many", 220), ("So that it is not because God", 280)]


def make(tmp_path, paddle=True, tesseract=True):
    b = tmp_path / "scan"
    (b / "source").mkdir(parents=True)
    (b / "source" / "001.png").write_bytes(b"")
    if paddle:
        (b / "paddle" / "pages").mkdir(parents=True)
        rows = [{"text": t, "score": 0.99, "box": [50, y, 900, y + 40]} for t, y in LINES]
        rows.append({"text": "g", "score": 0.4, "box": [400, 105, 410, 115]})   # a speck
        (b / "paddle" / "pages" / "000001.json").write_text(json.dumps(rows))
    if tesseract:
        (b / "tesseract" / "pages").mkdir(parents=True)
        head = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
        rows = [head]
        for ln, (t, y) in enumerate(LINES, 1):
            for wn, w in enumerate(t.split(), 1):
                rows.append(f"5\t1\t1\t1\t{ln}\t{wn}\t{60 + 100 * wn}\t{y + 2}\t90\t36\t95\t{w}")
        (b / "tesseract" / "pages" / "000001.tsv").write_text("\n".join(rows) + "\n")
    return Bundle(b)


def test_paddle_boxes_first(tmp_path):
    b = make(tmp_path)
    assert crops.boxes_engine(b) == "paddle"
    sc, page, box = crops.find(b, "with great Numbers that are now".split(), 1, 1, "paddle")
    assert page == 1 and box == (50, 160, 900, 200)
    assert len(crops.lines(b, 1, "paddle")) == 4          # the speck is no line


def test_tesseract_is_the_fallback(tmp_path):
    b = make(tmp_path, paddle=False)
    assert crops.boxes_engine(b) == "tesseract"
    assert crops.boxes_engine(make(tmp_path / "x"), "tesseract") == "tesseract"
    sc, page, box = crops.find(b, "with great Numbers that are now".split(), 1, 1, "tesseract")
    assert page == 1 and box[1] == 162

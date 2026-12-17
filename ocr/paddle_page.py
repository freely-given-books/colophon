"""Read page images with PaddleOCR, run by the Python of a PaddleOCR environment
($FGB_PADDLE_PYTHON), not colophon's: it imports nothing of colophon.

  paddle_page.py ocr|vl LANG OUT_DIR IMAGE...

ocr: PP-OCRv6 (detection and recognition), LANG its language ("en", "la", "cs", ...);
     writes NNNNNN.txt (the lines, top to bottom) and NNNNNN.json (each line's box and score).
vl:  PaddleOCR-VL, the whole page to Markdown (LANG unused); writes NNNNNN.txt.
Each page's files are written when it is done, and "done NNNNNN" printed, so the caller
can watch the run and stop one that hangs (PaddleOCR-VL can deadlock on a page).
"""

import json
import sys
from pathlib import Path


def main():
    mode, lang, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    images = [Path(p) for p in sys.argv[4:]]
    if mode == "ocr":
        from paddleocr import PaddleOCR
        model = PaddleOCR(lang=lang, use_doc_orientation_classify=False,
                          use_doc_unwarping=False, use_textline_orientation=False)
    else:
        from paddleocr import PaddleOCRVL
        model = PaddleOCRVL()
    for img in images:
        r = model.predict(str(img))[0]
        if mode == "ocr":
            text = "\n".join(r["rec_texts"])
            boxes = [{"text": t, "score": round(float(s), 4), "box": [int(v) for v in b]}
                     for t, s, b in zip(r["rec_texts"], r["rec_scores"], r["rec_boxes"])]
            (out / f"{img.stem}.json").write_text(json.dumps(boxes, ensure_ascii=False),
                                                  encoding="utf-8")
        else:
            md = r.markdown
            text = md.get("markdown_texts", "") if isinstance(md, dict) else str(md)
        (out / f"{img.stem}.txt").write_text(text, encoding="utf-8")
        print(f"done {img.stem}", flush=True)


if __name__ == "__main__":
    main()

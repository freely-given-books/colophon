"""The OCR engines, each reading a bundle's pages into <engine>/pages/.

  tesseract  CPU, several pages at a time; .txt, .tsv (word boxes), .hocr
  kraken     GPU, one batch call; .txt, and ALTO (.xml) with alto=True
  glm        GLM-OCR through Ollama, GPU, a page at a time; .txt, .json;
             retry_loops: the pages where it looped, again with a repeat penalty
  paddle     PaddleOCR PP-OCRv6, GPU, in its own Python ($FGB_PADDLE_PYTHON); .txt, .json
             (line boxes); lang: its language code (en, la, cs, ...)
  paddlevl   PaddleOCR-VL, the page read whole (Markdown) by a vision-language model; .txt.
             It can deadlock on a page (GPU idle, never returns): a page that takes
             longer than `limit` seconds stops the run, which goes on from the next
             page; such pages are tried once more at the end, then left in hung.json

The benchmark these were chosen on: the books repository's work/ocr-bench (2026-12-17).

Every run skips pages already read, so it can be stopped and resumed. The
GPU engines are never run side by side: run() takes one engine at a time.
"""

import base64
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

TESSERACT_ARGS = ["--oem", "1", "--psm", "3", "-l", "eng"]
GLM = {"model": "glm-ocr:bf16", "prompt": "Text Recognition:",
       "options": {"temperature": 0, "num_ctx": 16384, "num_predict": 8192}}


def tesseract(bundle, pages, jobs=4):
    if not shutil.which("tesseract"):
        sys.exit("tesseract is not installed")
    out = bundle.engine_dir("tesseract")
    version = subprocess.run(["tesseract", "--version"], capture_output=True,
                             text=True).stdout.split("\n")[0]
    bundle.manifest("tesseract", {"version": version, "args": " ".join(TESSERACT_ARGS)})
    todo = [n for n in pages if not (out / f"{n:06d}.tsv").exists()]
    images = {n: bundle.page(n) for n in todo}     # rendered before the threads start

    def one(n):
        subprocess.run(["tesseract", str(images[n]), str(out / f"{n:06d}"), *TESSERACT_ARGS,
                        "txt", "tsv", "hocr"], check=True, capture_output=True)
        return n

    with cf.ThreadPoolExecutor(jobs) as ex:
        for n in ex.map(one, todo):
            print(f"tesseract: page {n}", flush=True)
    return len(todo)


def kraken(bundle, pages, alto=False, device="cuda:0"):
    exe, model = os.environ.get("FGB_KRAKEN"), os.environ.get("FGB_KRAKEN_MODEL")
    if not exe or not model:
        sys.exit("kraken: set FGB_KRAKEN (the kraken executable) and FGB_KRAKEN_MODEL "
                 "(a recognition model, e.g. CATMuS-Print fondue large)")
    out = bundle.engine_dir("kraken")
    bundle.manifest("kraken", {"model": Path(model).name, "device": device,
                               "version": subprocess.run([exe, "--version"], capture_output=True,
                                                         text=True).stdout.strip()})
    done = 0
    for suffix, fmt in ((".txt", []), (".xml", ["-a"])) if alto else ((".txt", []),):
        pairs = []
        for n in pages:
            dest = out / f"{n:06d}{suffix}"
            if not dest.exists():
                pairs += ["-i", str(bundle.page(n)), str(dest)]
        if pairs:
            log = bundle.dir / "kraken.log"
            with open(log, "a") as f:
                r = subprocess.run([exe, "-d", device, *fmt, *pairs, "segment", "-bl",
                                    "ocr", "-m", model], stdout=f, stderr=subprocess.STDOUT)
            if r.returncode:
                sys.exit(f"kraken failed (see {log})")
            done = max(done, len(pairs) // 3)    # pages, not passes
    return done


def looped(text, rec):
    """GLM ran away on a page: it hit the length limit, failed, or one
    four-word phrase repeats 8 times or more."""
    if rec.get("done_reason") == "length" or rec.get("status") != "recognized":
        return True
    words = text.split()
    if len(words) > 40:
        grams = [" ".join(words[i:i + 4]) for i in range(len(words) - 3)]
        return max(grams.count(g) for g in set(grams)) >= 8
    return False


def glm(bundle, pages, retry_loops=False):
    """retry_loops: read again, with a repeat penalty, the pages where GLM
    looped; the first reading is kept as NNNNNN.first.json."""
    url = os.environ.get("FGB_OLLAMA", "http://localhost:11434").rstrip("/") + "/api/generate"
    out = bundle.engine_dir("glm")
    bundle.manifest("glm", {"model": GLM["model"], "prompt": GLM["prompt"], **GLM["options"]})
    done = 0
    for n in pages:
        rec_f, txt_f = out / f"{n:06d}.json", out / f"{n:06d}.txt"
        options = GLM["options"]
        if retry_loops:
            if not rec_f.exists() or (out / f"{n:06d}.first.json").exists():
                continue
            if not looped(txt_f.read_text(encoding="utf-8") if txt_f.exists() else "",
                          json.loads(rec_f.read_text(encoding="utf-8"))):
                continue
            rec_f.rename(out / f"{n:06d}.first.json")
            options = {**options, "repeat_penalty": 1.15, "repeat_last_n": 256}
        elif rec_f.exists():
            continue
        body = json.dumps({**GLM, "options": options, "stream": False, "images": [
            base64.b64encode(bundle.page(n).read_bytes()).decode()]}).encode()
        rec = {"pdf_page": n, **({"retry": "repeat_penalty 1.15, repeat_last_n 256"}
                                 if retry_loops else {})}
        for attempt in (1, 2):       # a token-repeat loop or a timeout: once more
            try:
                req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
                r = json.load(urllib.request.urlopen(req, timeout=600))
                rec.update(status="recognized", response=r["response"],
                           done_reason=r.get("done_reason"))
                break
            except Exception as e:  # noqa: BLE001
                rec.update(status="error", error=str(e), attempt=attempt)
        if rec["status"] == "recognized":
            (out / f"{n:06d}.txt").write_text(rec["response"], encoding="utf-8")
        (out / f"{n:06d}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        print(f"glm: page {n} {rec['status']}", flush=True)
        done += 1
    return done


PADDLE_SCRIPT = Path(__file__).resolve().parent / "paddle_page.py"


def _paddle_python():
    exe = os.environ.get("FGB_PADDLE_PYTHON")
    if not exe:
        sys.exit("paddle: set FGB_PADDLE_PYTHON (the python of an environment with paddleocr "
                 "and paddlepaddle-gpu, e.g. work/ocr-engines/paddle-venv/bin/python)")
    return exe


def watched(cmd, out, todo, limit, log):
    """Run cmd (a paddle_page.py run over the todo pages), and stop it when no page has
    been done for `limit` seconds (the first page waits for the model to load too: twice
    the limit). Returns the pages done and the page it hung on (None when it finished)."""
    with open(log, "a") as f:
        proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
        done, last, first = [], time.time(), True
        while True:
            time.sleep(1)
            fresh = [n for n in todo if n not in done and (out / f"{n:06d}.txt").exists()]
            if fresh:
                done += fresh
                last, first = time.time(), False
            if proc.poll() is not None:
                return done, None
            if time.time() - last > (2 * limit if first else limit):
                proc.kill()
                proc.wait()
                left = [n for n in todo if n not in done]
                return done, left[0] if left else None


def _paddle(bundle, pages, mode, name, lang, limit):
    exe = _paddle_python()
    out = bundle.engine_dir(name)
    version = subprocess.run([exe, "-c", "import paddleocr; print(paddleocr.__version__)"],
                             capture_output=True, text=True).stdout.strip()
    bundle.manifest(name, {"paddleocr": version, "mode": mode,
                           **({"lang": lang} if mode == "ocr" else {}),
                           **({"page_limit_s": limit} if mode == "vl" else {})})
    hung_f = out.parent / "hung.json"
    hung = json.loads(hung_f.read_text()) if hung_f.exists() else {}
    log = bundle.dir / f"{name}.log"
    count = 0
    for retry in (False, True):
        todo = [n for n in pages if not (out / f"{n:06d}.txt").exists()
                and (str(n) in hung) == retry and hung.get(str(n), 0) < 2]
        while todo:
            cmd = [exe, str(PADDLE_SCRIPT), mode, lang, str(out),
                   *(str(bundle.page(n)) for n in todo)]
            done, stuck = watched(cmd, out, todo, limit, log)
            count += len(done)
            for n in done:
                print(f"{name}: page {n}", flush=True)
            if stuck is None:
                if len(done) < len(todo):     # the run ended early: a failure, not a hang
                    sys.exit(f"{name} failed after {len(done)} of {len(todo)} pages (see {log})")
                break
            hung[str(stuck)] = hung.get(str(stuck), 0) + 1
            hung_f.write_text(json.dumps(hung, indent=1) + "\n")
            print(f"{name}: page {stuck} hung (no answer in {limit} s); going on", flush=True)
            todo = [n for n in todo if n not in done and n != stuck]
    left = sorted(int(n) for n, k in hung.items() if k >= 2 and not (out / f"{int(n):06d}.txt").exists())
    if left:
        print(f"{name}: hung twice, not read: pages {', '.join(map(str, left))} (hung.json)")
    return count


def paddle(bundle, pages, lang="en", limit=300):
    return _paddle(bundle, pages, "ocr", "paddle", lang, limit)


def paddlevl(bundle, pages, limit=180):
    return _paddle(bundle, pages, "vl", "paddlevl", "en", limit)


ENGINES = {"tesseract": tesseract, "kraken": kraken, "glm": glm, "paddle": paddle,
           "paddlevl": paddlevl}


def run(bundle, engine, pages, **kw):
    """One engine over the pages (a GPU engine alone on the GPU)."""
    if engine not in ENGINES:
        sys.exit(f"no engine {engine!r} (one of {', '.join(ENGINES)})")
    return ENGINES[engine](bundle, pages, **kw)

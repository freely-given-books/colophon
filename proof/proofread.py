"""
The proofread pass: a local model (Ollama) reads an edition's chapters for
typing and printing slips and flags them; it never changes the text. A
reader settles every flag against the sources.

  ./fgb proof BOOK OUT.jsonl [--model M] [--general] [--no-think] [--chunk N]
              [--files a.typ,b.typ] [--book "..."]

The defaults are the policy's (proof/__init__.py): Qwen 4 (35B-A3B), thinking
on, its own small-word prompt (QWEN4_PROMPT), 100-word chunks, and a chunk
whose answer fails asked again with thinking off (the editor, 2026-12-12,
from The Young Man's Guide: 25 real corrections against the 27B's 17, in half
the time). Qwen 3.8 27B (--model qwen3.8:27b) keeps the "focus" prompt it was
measured with; --general is the wider
prompt (dropped words, wrong words, brackets, numbering, garbled Scripture)
the policy found adds nothing at that cost. Each line of OUT: {file, chunk,
seconds, flags: [{quote, issue, suggestion, confidence, found}]}, found =
the quote occurs in the file. Resumable: chunks already in OUT are skipped.
(From local-tools/local_proof.py, 2026-11-05; prompts unchanged.)
"""

import json
import os
import re
import time
import urllib.request
from pathlib import Path

from proof import ollama_url

MODEL = "qwen4:latest"

PROMPT = """You are proofreading a printed edition of {book}. The English is old and intentional: hath, doth, -eth, -est, ye, thee, unto, viz., namely, shew, wherein, whereby, "an universal", long sentences, Latin and Greek phrases, Scripture references like "John iii. 16". Never flag these, and never modernize style, spelling or punctuation habits.

Flag only probable typing or printing slips that a careful editor would correct:
- a word dropped or doubled ("the the", "he that condemn me" for "he that shall condemn me")
- a wrong common word that breaks the sense: he/be, the/they, of/or, form/from, then/them, it/is, not/now, its/us, these/those only if the sense requires it
- an unbalanced quotation mark, bracket or parenthesis
- a numbered sequence that skips or repeats (First, Secondly, Fourthly)
- a Scripture quotation visibly garbled (not merely worded differently from the KJV)

Never comment on Scripture references (their numbers, form, missing verses or style): they are checked separately. Read every sentence for its grammar: a "be" where "he" is needed, or a sentence missing its verb, is exactly what to find.

Text:
<<<
{text}
>>>

Answer with JSON only: {{"flags": [{{"quote": "exact words copied from the text, at most 12 words", "issue": "what is wrong, briefly", "suggestion": "the corrected words", "confidence": "high|medium|low"}}]}}. Most passages have no slips: then answer {{"flags": []}}."""


FOCUS_PROMPT = """You are checking a printed edition of {book} for one kind of slip only: small words. The English is old and intentional (hath, doth, -eth, ye, thee, unto, shew); never flag that, and never change style.

Read every sentence slowly, word by word, and ask of each small word whether it is the word the sentence needs:
- a small word missing: "the", "a", "not", "to", "of", "is", "be", "and" (for example "children of devil" for "children of the devil"; "knows that her house is the way" where the sense needs "is not")
- a small word wrong: he/be, the/they, of/or, form/from, then/them, it/is, an/and, in/is, on/no, these/those, that/than
- a word doubled ("was was")

Text:
<<<
{text}
>>>

Answer with JSON only: {{"flags": [{{"quote": "exact words copied from the text, at most 12 words", "issue": "what is wrong, briefly", "suggestion": "the corrected words", "confidence": "high|medium|low"}}]}}. If every small word is right, answer {{"flags": []}}."""


# Qwen 4's small-word prompt (2026-12-12, work/qwen4-bench, The Young Man's Guide). With FOCUS_PROMPT
# it flagged the period grammar heavily, and on a text it knows (the 1689 Confession) it thought
# itself out of room recalling the "original" wording and answered nothing: this one says what the
# period's grammar is, sets the bar at "plainly broken", and tells it to judge only the passage.
QWEN4_PROMPT = """You are checking a printed edition of {book}, a text written centuries ago, for one kind of mistake only: a small word that the typesetter dropped, doubled or set wrong. You are looking for printing slips, not for old English.

The English is old and intentional, and its grammar is not today's. All of these are the author's, never slips:
- hath, doth, -eth, -est, ye, thee, unto, shew, whereby, wherein, thereof
- a list or parallel series that does not repeat its "the", "a" or "of"
- a verb or "is" left understood from the clause before; inverted word order ("then is he blessed")
- "not only ... but" without "also"; a possessive without an apostrophe; prepositions used as they were then
- a singular where we would write a plural, or the reverse
Never flag any of these, and never suggest a word only to make the sentence read more smoothly or more modern.

Flag a small word only when the sentence, read as the English of its time, is plainly broken, and one small word put back, taken out or changed mends it:
- missing: "the", "a", "not", "to", "of", "is", "be", "and" ("children of devil" for "children of the devil"; a sentence whose sense needs "not" and lacks it)
- wrong: he/be, the/they, of/or, form/from, then/them, it/is, an/and, in/is, on/no, that/than
- doubled ("was was", "the the")
If you are not sure, leave it out: a missed doubt costs nothing, a wrong flag costs a reader's time.

Judge only the words in front of you. Do not try to recall this book, its original wording or any other copy of it, even if you know it: the passage itself is all you need.

Think briefly: read the passage once, consider only the doubtful words, then answer.

Text:
<<<
{text}
>>>

Answer with JSON only: {{"flags": [{{"quote": "exact words copied from the text, at most 12 words", "issue": "what is wrong, briefly", "suggestion": "the corrected words", "confidence": "high|medium|low"}}]}}. If every small word is right, answer {{"flags": []}}."""


def prompt_for(model, focus=True):
    """The prompt a model was measured with: Qwen 4 its own, every other model the focus prompt
    (--general: the wider one)."""
    if not focus:
        return PROMPT
    return QWEN4_PROMPT if model.startswith("qwen4") else FOCUS_PROMPT

def chunks(text, size=260):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip() and not p.lstrip().startswith("//")]
    cur, n = [], 0
    for p in paras:
        w = len(p.split())
        if cur and n + w > size:
            yield "\n\n".join(cur); cur, n = [], 0
        cur.append(p); n += w
    if cur:
        yield "\n\n".join(cur)


def plain(s):
    s = re.sub(r"#\w+(\((?:[^()]|\([^()]*\))*\))?\[", "", s)
    s = re.sub(r"(?<!\\)\]", "", s)
    return s.replace("\\", "")


def ask(model, text, book, focus=True, think=True):
    body = json.dumps({"model": model, "prompt": prompt_for(model, focus).format(text=text, book=book),
                       "stream": False, "format": "json", "think": think,
                       "options": {"temperature": 0, "num_ctx": int(os.environ.get("NUM_CTX", 8192)),
                                   "num_predict": int(os.environ.get("NUM_PREDICT", 8192)) if think else 1024}}).encode()
    r = json.load(urllib.request.urlopen(urllib.request.Request(ollama_url(), body,
                                                                {"Content-Type": "application/json"}), timeout=900))
    return r["response"], r.get("eval_count", 0), r.get("total_duration", 0) / 1e9


def main(a, chdir, book):
    """a: the parsed arguments; chdir: the chapters folder; book: the book's
    description for the prompt."""
    out = Path(a.out)
    done = set()
    if out.exists():
        for line in open(out, encoding="utf-8"):
            r = json.loads(line)
            done.add((r["file"], r["chunk"]))
    paths = [chdir / f for f in a.files.split(",")] if a.files else sorted(chdir.rglob("*.typ"))
    with open(out, "a", encoding="utf-8") as fh:
        for p in paths:
            rel = str(p.relative_to(chdir))
            raw = p.read_text(encoding="utf-8")
            flat = plain(raw)
            for k, c in enumerate(chunks(raw, a.chunk)):
                if (rel, k) in done:
                    continue
                t0 = time.time()
                retry = None
                try:
                    resp, toks, secs = ask(a.model, plain(c), book, focus=not a.general, think=not a.no_think)
                    flags = json.loads(resp).get("flags", [])
                except Exception as e:  # noqa: BLE001  (a bad reply is recorded, the run goes on)
                    flags, secs = [{"error": str(e)}], time.time() - t0
                    if not a.no_think:
                        # a chunk whose thinking ran out of room (no answer): once more, thinking off,
                        # so no chunk goes unchecked (Qwen 4: 6 of 580 in The Young Man's Guide)
                        try:
                            resp, toks, secs2 = ask(a.model, plain(c), book, focus=not a.general, think=False)
                            flags, retry = json.loads(resp).get("flags", []), "think off"
                            secs += secs2
                        except Exception as e2:  # noqa: BLE001
                            flags = [{"error": f"{e}; retry: {e2}"}]
                rec = {"file": rel, "chunk": k, "seconds": round(secs, 1), "flags": []}
                if retry:
                    rec["retry"] = retry
                for f in flags if isinstance(flags, list) else []:
                    if not isinstance(f, dict):
                        continue
                    q = (f.get("quote") or "").strip()
                    f["found"] = bool(q) and q in flat
                    rec["flags"].append(f)
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                print(rel, k, f"{secs:.0f}s", len(rec["flags"]), "flags", flush=True)

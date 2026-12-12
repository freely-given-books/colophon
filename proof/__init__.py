"""
The proofread of an edition's chapters, as decided with the editor on
2026-10-25 (measured on Sinners with 20 planted slips: 19/20, against 20/20
for a full read by Claude at about five times the tokens):

  1. proofread.py  a local model (Ollama) reads the chapters for small-word
                   slips and flags them: Qwen 4 (35B-A3B) since 2026-12-12,
                   thinking on, its own prompt, 100-word chunks, a failed
                   chunk asked again with thinking off (The Young Man's
                   Guide: 25 real corrections in 55 min, against Qwen 3.8
                   27B's 17 in 101 min, which had 17/20 planted slips on
                   Sinners with the "focus" prompt)
  2. gapmark.py    Qwen 4 scores every word (since 0.82.0: 8/9 planted slips
                   in the top 15% in 13 min, against the 27B's 7/9 in 25) for how unlikely it is
                   in context (top-20 next-word log-probabilities)
  3. a reader settles every flag of 1. against the sources
  4. marked.py     the sentences to read: the top 15% of the text by the
                   marker's score, and a random 5% of the rest as a check

GPU jobs, one at a time. Ollama is found at $FGB_OLLAMA (default
http://localhost:11434). Outputs belong under work/<book>/, never a temp
folder: these runs take hours. Both are resumable.

  ./fgb proof BOOK OUT.jsonl            1
  ./fgb gapmark BOOK OUT.json           2
  ./fgb marked OUT.json READ.txt        4

bench/ holds the planted-slip benchmark the policy was chosen with
(bench.py plants slips, bake.py runs models against them) and score.py
the marker's coverage at each share of the text.
"""

import os


def ollama_url():
    return os.environ.get("FGB_OLLAMA", "http://localhost:11434").rstrip("/") + "/api/generate"

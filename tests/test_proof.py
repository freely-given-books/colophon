"""The proofread tools without a model: slips planted where they say, the
marker's sentences chosen and written as the policy reads them."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from proof import bench, marked  # noqa: E402

PARA = ("He that believeth on him is not condemned, and the love of God is shed abroad "
        "in our hearts; for of him, and through him, and to him, are all things, to whom "
        "be glory for ever. Then they came to him from the city, and he spoke to them.\n")


def test_plant(tmp_path):
    after = tmp_path / "after"
    after.mkdir()
    for k in range(4):
        (after / f"chapter-{k:02d}.typ").write_text("= Head\n\n" + "\n".join([PARA] * 6))
    targets = bench.plant(tmp_path, n=6, seed=1)
    assert len(targets) == 6
    assert bench.plant(tmp_path, n=6, seed=1) == targets            # seeded: the same slips
    for t in targets:
        words = bench.WORD.findall(bench.plain((tmp_path / "planted" / t["file"]).read_text()))
        new = bench.plain(t["new"]).split()
        if new:                                    # a dropped word has nothing to point at
            letters = lambda ws: [re.sub(r"\W", "", w) for w in ws]
            assert letters(words[t["w1"]:t["w1"] + len(new)]) == letters(new)


def test_marked(tmp_path):
    data = {"chapter-01.typ": [["He", 0.0, None, -15.0], ["came", -1.0, "went", -1.0],
                               ["to", -0.1, "to", -0.1], ["them.", -2.0, None, -15.0],
                               ["And", 0.0, None, -15.0], ["or", -16.0, "the", -0.5],
                               ["God", -0.2, None, -15.0], ["spoke.", -1.0, None, -15.0]]}
    top, picked, total, used, seed = marked.choose(data, share=0.5, sample=0.0, seed=7)
    assert total == 8 and [s[1] for s in top] == [4]          # the "or" sentence first
    assert marked.line(data, top[0]) == "01 15.0 And [[or]](the?) God spoke."
    assert re.match(r"01 +\d", marked.line(data, marked.sentences(data)[0]))
    assert json.dumps(seed) == "7"


def test_marked_ties(tmp_path):
    # both sentences reach the 15.0 cap; the later one has the stronger second word
    data = {"chapter-01.typ": [["And", 0.0, None, -15.0], ["or", -16.0, "the", -0.5],
                               ["God", -0.2, None, -15.0], ["spoke.", -1.0, None, -15.0],
                               ["And", 0.0, None, -15.0], ["or", -16.0, "the", -0.5],
                               ["of", -9.0, None, -15.0], ["spoke.", -1.0, None, -15.0]]}
    top, *_ = marked.choose(data, share=0.5, sample=0.0, seed=7)
    assert [s[1] for s in top] == [4]


def test_prompt_for():
    from proof import proofread
    assert proofread.MODEL.startswith("qwen4")
    assert proofread.prompt_for("qwen4:latest") is proofread.QWEN4_PROMPT
    assert proofread.prompt_for("qwen3.8:27b") is proofread.FOCUS_PROMPT   # as it was measured
    assert proofread.prompt_for("qwen4:latest", focus=False) is proofread.PROMPT
    p = proofread.QWEN4_PROMPT.format(book="B", text="T")
    assert "{" not in p.split("Answer with JSON")[0] and "never recall" not in p  # formats cleanly
    assert "Do not try to recall this book" in p


def test_retry_think_off(tmp_path, monkeypatch):
    """A chunk whose answer fails (thinking ran out of room) is asked again with thinking off."""
    from argparse import Namespace
    from proof import proofread
    (tmp_path / "chapter-01.typ").write_text(PARA)
    calls = []

    def ask(model, text, book, focus=True, think=True):
        calls.append(think)
        if think:
            return "", 0, 1.0                    # no answer: json.loads fails
        return json.dumps({"flags": [{"quote": "He that believeth", "issue": "x"}]}), 0, 1.0
    monkeypatch.setattr(proofread, "ask", ask)
    out = tmp_path / "out.jsonl"
    proofread.main(Namespace(out=str(out), files=None, chunk=100, model="qwen4:latest",
                             general=False, no_think=False), tmp_path, "a book")
    rec = json.loads(out.read_text().splitlines()[0])
    assert calls == [True, False]
    assert rec["retry"] == "think off" and rec["flags"][0]["found"] is True

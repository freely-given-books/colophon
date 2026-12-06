"""release make -j: editions made together in threads (release.run_ordered),
their results and output in the list's order whatever finishes first, and
the shared things they touch (the store, runpy, a cover's ground, a placed
file) safe from several threads at once.

  uv run --project colophon --group dev pytest colophon/tests
"""

import io
import json
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fgb  # noqa: E402
import layout  # noqa: E402
import release  # noqa: E402


def test_results_and_output_in_order(monkeypatch):
    real = io.StringIO()
    monkeypatch.setattr(sys, "stdout", real)

    def fn(i):
        # the first items finish last
        time.sleep(0.02 * (6 - i))
        print(f"item {i} a")
        time.sleep(0.005)
        print(f"item {i} b")
        return i * 10

    got = list(release.run_ordered(fn, list(range(6)), 4))
    assert got == [0, 10, 20, 30, 40, 50]
    assert real.getvalue() == "".join(f"item {i} a\nitem {i} b\n" for i in range(6))
    assert sys.stdout is real          # put back


def test_one_job_runs_here_as_printed(monkeypatch):
    real = io.StringIO()
    monkeypatch.setattr(sys, "stdout", real)
    seen = []

    def fn(i):
        seen.append(threading.current_thread() is threading.main_thread())
        print(i)
        return i

    assert list(release.run_ordered(fn, [1, 2, 3], 1)) == [1, 2, 3]
    assert all(seen) and real.getvalue() == "1\n2\n3\n"


def test_an_error_comes_after_its_output_and_stops_the_rest(monkeypatch):
    real = io.StringIO()
    monkeypatch.setattr(sys, "stdout", real)
    started = []

    def fn(i):
        started.append(i)
        print(f"item {i}")
        if i == 1:
            raise ValueError("broken")
        time.sleep(0.05)
        return i

    with pytest.raises(ValueError):
        list(release.run_ordered(fn, list(range(20)), 2))
    assert real.getvalue().startswith("item 0\nitem 1\n")
    assert len(started) < 20           # those not started never start
    assert sys.stdout is real


def test_store_freezes_from_many_threads(tmp_path):
    store = release.Store(tmp_path / "out")
    src = tmp_path / "src"
    src.mkdir()

    def one(i):
        p = src / f"book{i}.pdf"
        p.write_text(f"pdf {i}")
        q = src / f"page{i}.html"
        q.write_text(f"html {i}")
        store.freeze(f"a/b{i}", f"a/b{i}/v1", "c0ffee", [(p, f"b{i}-v1.pdf")],
                     {"colophon": "x"})
        store.keep_pages(f"a/b{i}", "k", [(q, f"b{i}-v1-reader.html")], {"unit": i})

    ts = [threading.Thread(target=one, args=(i,)) for i in range(24)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    index = json.loads((tmp_path / "out" / ".built" / "index.json").read_text())
    assert len(index["frozen"]) == 24 and len(index["web"]) == 24
    for r in list(index["frozen"].values()) + list(index["web"].values()):
        assert all(store.intact(f) for f in r["files"])
    assert not list((tmp_path / "out" / ".built").glob("*.part"))


def test_runpy_from_many_threads(tmp_path, monkeypatch):
    # runpy.run_path swaps sys.argv[0] while it runs: unlocked, overlapping
    # runs leave it as an editorial.py's path (every time, 12 threads)
    monkeypatch.setattr(sys, "argv", ["fgb.py"])
    ed = tmp_path / "editorial.py"
    ed.write_text("import time\ntime.sleep(0.01)\nLAYOUT = None\nX = 3\n")
    errors, got = [], []

    def one():
        try:
            got.append(layout.settings(tmp_path / "x.tei.xml")["X"])
        except Exception as e:      # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=one) for _ in range(12)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors and got == [3] * 12
    assert sys.argv[0] == "fgb.py"


def test_one_lock_per_cover_file(tmp_path):
    a, b = tmp_path / "cover.typ", tmp_path / "cover-modern.typ"
    assert fgb.ground_lock(a) is fgb.ground_lock(tmp_path / "." / "cover.typ")
    assert fgb.ground_lock(a) is not fgb.ground_lock(b)


def test_place_one_name_from_many_threads(tmp_path):
    srcs = []
    for i in range(8):
        p = tmp_path / f"s{i}"
        p.write_bytes(bytes([i]) * 100_000)
        srcs.append(p)
    dest = tmp_path / "out.pdf"
    ts = [threading.Thread(target=lambda p=p: [release.place(p, dest) for _ in range(20)])
          for p in srcs]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    data = dest.read_bytes()
    assert len(data) == 100_000 and len(set(data)) == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [p.name for p in srcs] + ["out.pdf"])
    release.place(srcs[0], dest)
    release.place(srcs[0], dest)       # already the same file: left as it is
    assert dest.read_bytes() == srcs[0].read_bytes()

#!/usr/bin/env python3
"""
fgb: one command for the TEI book pipeline (colophon). Run it through ./fgb
at the root of the books repository, which sets up the Python environment
the first time and tells colophon where the books are (library.py); it
works from any folder.

  ./fgb list                      books with a TEI edition
  ./fgb sync   [BOOK]             after editing chapters/typ: fold the edits
                                  into the TEI, show what changed, refresh the
                                  side-by-side page
  ./fgb find   [BOOK] WORD        every place WORD is, in chapters/typ and as
                                  printed, with what the machine and you chose
  ./fgb page   [BOOK] [--open]    rebuild the side-by-side page(s)
  ./fgb changes [BOOK] [--open]   before-after.html: the EPUB as published
                                  before the TEI next to the one built now,
                                  every change marked (--old REV|FILE.epub)
  ./fgb check  [BOOK]             full verification (verify.py)
  ./fgb check --all [-j N]        every book, in parallel: run it after any
                                  change to colophon
  ./fgb epub   [BOOK]             build the EPUB and run epubcheck   } into dist/
  ./fgb pdf    [BOOK]             compile the print edition(s)       } <author>/<book>/
  ./fgb packages                  unpack the Typst templates the books import
                                  (typst/fgbooks-typst tags) and say how to use
                                  them outside ./fgb
  ./fgb build  [BOOK ...]         PDFs (print editions, then covers) and the
                                  checked EPUB into dist/<author>/<book>/;
                                  no BOOK = every book on the TEI pipeline
                                  and every print volume.
                                  --pdf / --epub for one kind, --out DIR,
                                  --volume N (repeat, or 1,3): only those
                                  volumes of a book in volumes, Classic and
                                  Modern English (also for epub and pdf); a
                                  working build: check and release always
                                  take every volume
  ./fgb outline [BOOK] [--write]  outline levels from the author's numbering
                                  (and a later edition's marks: outline.json);
                                  the places to settle marked "?"; --write sets
                                  the paragraphs in, in chapters/typ
  ./fgb coverage [BOOK]           how faithful the edition is to its source:
                                  words as printed, changed in form, grammar
                                  or wording, gaps restored (coverage.py)
  ./fgb release [--check]         which books are done (signed off, unchanged
                                  since); release.py has the rest:
  ./fgb release record|sign BOOK  a book's RELEASE.toml; the editor's sign-off
                                  (--modern: of its Modern English edition, a
                                  release of its own; a print volume's too;
                                  a one-book volume's books have none)
  ./fgb release make              every done book, checked and built, into
                                  dist/release/<date>/ and the stable branch
  ./fgb export DIR [--release R]  the newest release (or R) laid out for the
                                  books.freely.giving site in DIR, with an
                                  IMPORT.md for the site's Claude (export.py);
                                  --lulu FOLDER: Lulu's print-ready ZIPs for
                                  books whose covers are not built here
  ./fgb translation [new|check|build|follow]
                                  a book in another language, in
                                  translations/<lang>/ (translation.py)

BOOK is any part of the book's folder name ("gouge", "perkins", "simon");
leave it out when you are inside the book's folder.

A book's source/editorial.py can hold what these commands need, so nobody
has to remember options:

  EPUB = {"title": ..., "author": ..., "front": "ebook-front.html",
          "cover": "cover.typ",           # or an image; a .typ cover's
          "css": [...], "before": [...],  # front panel is rendered
          "after": [...], "toc_depth": 4, # paths from the book folder
          "toc_short": True,            # the ebook contents use each layout file's short title
          "volumes": [{"files": ["vol-1/"], "title": ..., "file": ...,
                       "cover": ..., "front": ...,
                       "modern": {...}}, ...],  # one EPUB each (and its
                                  # volume's Modern English, as "modern" below)
          "modern": {"chapters": "chapters/modern", "file": ...,
                     "cover": "cover-modern.typ", ...}}  # the Modern English
                                  # edition: its text from chapters/modern, the
                                  # rest as the edition's (MODERN-ENGLISH-RULES.md);
                                  # its print file and cover-modern.typ go in
                                  # PRINT / beside cover.typ
  PRINT = ["book.typ"]                             # Typst files to compile
  COVERS = ["cover.typ"]       # covers, compiled after PRINT (default cover*.typ)
  SIDE_BY_SIDE = {"before": [...], "after": [...],
                  "split": ["vol-1/", ...]}        # one page per prefix

A print volume is a paperback made of other books' editions (Owen on Sin: Of
Temptation and The Mortification of Sin), each still its own book with its own
TEI, ebook and sign-off. Its folder has no source/, only its print and cover
files and a volume.toml:

  title = "Owen on Sin"
  author = "John Owen"
  books = ["john-owen/of-temptation", "john-owen/the-mortification-of-sin"]
  print = ["owen-on-sin.typ", "owen-on-sin-modern.typ"]
                                  # optional, as PRINT (default <folder>.typ)
  covers = ["cover.typ"]          # optional, as COVERS (default cover*.typ)

Its print files #include the books' chapters/typ (../<book>/chapters/typ/...)
and nothing of any other book. ./fgb build and ./fgb pdf make its PDFs and
covers with the usual Lulu and page checks; it has no TEI and no EPUB (unless
it is one book: below).
./fgb release gives it a RELEASE.toml naming the signed version of each book
it is made from, and holds it back when one of them changes (release.py).
A -modern print file (owen-on-sin-modern.typ, including the books'
chapters/modern; its cover cover-modern.typ) is the volume's Modern English
edition, released on its own like a book's (sign --modern), made from the
books' Modern English sign-offs ([modern] in its RELEASE.toml).

A print volume that is one book everywhere (A Surprising Work of God) says so,
opting in:

  one_book = true                 # one book: one ebook per edition, one site
                                  # entry, one sign-off; its books are not
                                  # released on their own
  [epub]                          # optional, as EPUB in editorial.py; defaults:
  front = "ebook-front.html"      # its own ebook-front.html, cover.typ,
  css = ["../../resources/css/ebook.css", "ebook-override.css"]
  [epub.modern]                   # <folder>.epub; the Modern English edition
  front = "ebook-front-modern.html"  # (with a -modern print file): <folder>-
                                  # modern.epub, cover-modern.typ, the books'
                                  # chapters/modern, ebook-front-modern.html

./fgb build and ./fgb epub then make its EPUBs too, from its books' TEIs (or
chapters/modern) in the order of books, each under a part page with that
book's title (tei_epub.py with several TEIs), and its reader and comparison
pages. ./fgb release treats it as a book made of its books' folders: its
RELEASE.toml lists their sources, its gates run on their TEIs too, and they
have no release of their own (release.py).

A print set is a paperback set (one volume or several) made from masters that
are not books of this library on their own (Gill's Exposition: one TEI for
each book of the Bible, read on the commentary site). Its volume.toml names
their folders under books/, at any depth, as texts in place of books:

  title = "Exposition of the New Testament"
  author = "John Gill"
  texts = ["john-gill/exposition/matthew", ...]
  print = ["<folder>-vol-1.typ", ...]     # one per volume
  covers = ["cover-vol-1.typ", ...]
  inside = 1.125                  # optional: the inside margin chosen, where it
                                  # is wider than Lulu's least for the pages
  note_pages = true               # optional: the notes are lettered afresh on each
                                  # page, and the print files say where each is set
                                  # (a <note-pages> metadata: note_faults)
  maker = "make.py"               # optional: a script of the set's own that writes
                                  # its print text from the masters; run with --check
                                  # it exits 1 if that text is not what they give

A master with no transcription beside it (source/ holds only its TEI: Jerome's
commentaries, our own typing and translation) is its own source: verify.py checks
its schema and its links, and the set's RELEASE.toml lists the TEI itself.

Print only, with its own year and description for the site; ./fgb release
lists the masters' sources in its RELEASE.toml, runs the TEI gates on them and
holds the set back when one of them changes (release.py).
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import layout
import library
import packages
import sources

HERE = Path(__file__).resolve().parent
REPO = library.ROOT
PY = sys.executable


# -- finding the book --------------------------------------------------------

def books():
    return sorted({p.parent.parent for pat in sources.PATTERNS
                   for p in REPO.glob(f"books/*/*/source/{pat}")})


VOLUME = "volume.toml"


def volumes():
    """Every print volume: a book folder with a volume.toml (no TEI of its own)."""
    return sorted(p.parent for p in REPO.glob(f"books/*/*/{VOLUME}"))


def find_book(name, volumes_too=False):
    """The book folder `name` names; with volumes_too, a print volume's too."""
    found = books() + (volumes() if volumes_too else [])
    if name is None:
        cwd = Path.cwd().resolve()
        for b in found:
            if cwd == b or b in cwd.parents:
                return b
        sys.exit("which book? give part of its name (./fgb list), "
                 "or run this inside the book's folder")
    hits = [b for b in found if name.lower() in str(b.relative_to(REPO)).lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"no book matches '{name}' (./fgb list)")
    sys.exit(f"'{name}' matches several books: " +
             ", ".join(str(b.relative_to(REPO / "books")) for b in hits))


class Book:
    # the time the build is of (seconds since 1970, UTC), or None: a release
    # sets it to its commit's time, so every tool that stamps a time (Typst's
    # PDF dates, the EPUB's dcterms:modified) stamps that one and the same
    # commit builds byte for byte the same files (SOURCE_DATE_EPOCH)
    epoch = None

    def env(self):
        """The environment for the tools a build of this book runs: this
        process's, with SOURCE_DATE_EPOCH when an epoch is set. Given to each
        run, never set in os.environ, so builds of books at different commits
        can share a process."""
        if self.epoch is None:
            return None
        return {**os.environ, "SOURCE_DATE_EPOCH": str(int(self.epoch))}

    def __init__(self, path):
        self.dir = path
        self.src = path / "source"
        self.tcp = sources.find(self.src)          # the TCP or ThML source
        self.tei = next(self.src.glob("*.tei.xml"), self.src / (path.name + ".tei.xml"))
        self.chapters = path / "chapters" / "typ"
        self.report = self.src / "review-report.md"
        ed = self.src / "editorial.py"
        sys.path.insert(0, str(HERE))
        self.cfg = layout.run_path(ed) if ed.exists() else {}
        # a print volume: its volume.toml gives what editorial.py would
        self.volume = None
        if (path / VOLUME).exists():
            import tomllib
            self.volume = tomllib.loads((path / VOLUME).read_text(encoding="utf-8"))
            self.cfg = {k.upper(): self.volume[k] for k in ("print", "covers", "inside", "note_pages")
                        if self.volume.get(k)}
            if self.one_book:
                self.cfg["EPUB"] = self.volume_epub()

    @property
    def one_book(self):
        """A print volume that is one book everywhere (volume.toml one_book =
        true): one ebook per edition made from its books' texts, one site
        entry, one sign-off; its books are not released on their own."""
        return bool((self.volume or {}).get("one_book"))

    def members(self):
        """A print volume's books, as Book folders beside it (in the same
        checkout: a sign-off's build has its own)."""
        return [self.dir.parent.parent / p for p in self.parts()]

    def texts(self):
        """A print set's masters (volume.toml texts), as folders of the same
        checkout; [] for any other book or volume."""
        return [self.dir.parent.parent / p for p in (self.volume or {}).get("texts", [])]

    def made(self):
        """What is wrong with the print text a set's own script makes from its
        masters (volume.toml maker; [] if nothing, or no such script)."""
        maker = (self.volume or {}).get("maker")
        if not maker:
            return []
        if not (self.dir / maker).is_file():
            return [f"{VOLUME}: no maker {maker}"]
        r = subprocess.run([PY, str(self.dir / maker), "--check"], capture_output=True,
                           text=True)
        return [] if r.returncode == 0 else \
            [f"{maker} --check: " + ((r.stdout + r.stderr).strip()[-300:] or "failed")]

    def volume_epub(self):
        """A one-book volume's EPUB settings, as a book's EPUB in editorial.py:
        its title and author, <folder>.epub, its own ebook-front.html,
        cover.typ and ebook-override.css if it has them, and "books", the books
        whose texts it is made from (each under a part page with its own
        title); a Modern English edition (from the books' chapters/modern) when
        it has a -modern print file. volume.toml's [epub] table (and
        [epub.modern]) overrides any of them."""
        v, d = self.volume, self.dir
        has = lambda f: f if (d / f).exists() else None
        e = {"title": v.get("title", d.name), "author": v.get("author", ""),
             "file": d.name + ".epub", "front": has("ebook-front.html"),
             "cover": has("cover.typ"),
             "css": ["../../resources/css/ebook.css"] + ([has("ebook-override.css")]
                                                        if has("ebook-override.css") else []),
             "books": self.parts()}
        if any(modern_name(f) for f in self.cfg.get("PRINT") or [d.name + ".typ"]):
            e["modern"] = {"file": d.name + "-modern.epub", "chapters": "chapters/modern",
                           "front": has("ebook-front-modern.html") or e["front"],
                           "cover": has("cover-modern.typ") or e["cover"]}
        own = dict(v.get("epub") or {})
        if "modern" in own and "modern" in e:
            own["modern"] = {**e["modern"], **own["modern"]}
        e.update(own)
        return {k: x for k, x in e.items() if x is not None}

    @property
    def name(self):
        return str(self.dir.relative_to(REPO / "books"))

    @property
    def title(self):
        return (self.volume or self.cfg.get("EPUB", {})).get("title", self.dir.name)

    @property
    def author(self):
        return (self.volume or self.cfg.get("EPUB", {})).get("author", "")

    def parts(self):
        """A print volume's books, as <author>/<book>, in its order."""
        return list((self.volume or {}).get("books", []))


def run(*args, cwd=None, quiet=False, env=None):
    r = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True,
                       env=env)
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr)
        sys.exit(f"failed: {' '.join(str(a) for a in args[:3])} ...")
    if not quiet and r.stdout.strip():
        print(r.stdout.strip())
    return r.stdout


# -- reports -----------------------------------------------------------------

def report_entries(path):
    """{section: [entry lines]} and the counts table of a review report."""
    if not path.exists():
        return {}, {}
    sec, out, counts = None, {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (\S[^|]*?) \| (\d+) \|$", line)
        if m:
            counts[m.group(1)] = int(m.group(2))
        if line.startswith("## "):
            sec = line[3:].strip()
            out.setdefault(sec, [])
        elif sec and line.startswith("- "):
            out[sec].append(line[2:])
    return out, counts


def show_changes(before, after):
    (b_ent, b_cnt), (a_ent, a_cnt) = before, after
    moved = False
    for sec in sorted(set(b_ent) | set(a_ent)):
        if sec in ("Please check",):
            continue
        old, new = b_ent.get(sec, []), a_ent.get(sec, [])
        added = [e for e in new if e not in old]
        gone = [e for e in old if e not in new]
        if not (added or gone):
            continue
        moved = True
        print(f"  {sec}:")
        for e in added[:15]:
            print(f"    + {e}")
        for e in gone[:15]:
            print(f"    - {e}")
        if len(added) > 15 or len(gone) > 15:
            print(f"    ... ({len(added)} new, {len(gone)} gone; see {sec} in the report)")
    if not moved:
        print("  no decisions changed")


# -- commands ----------------------------------------------------------------

def cmd_list(a):
    for b in books():
        bk = Book(b)
        state = "TEI" if bk.tei.exists() else "no TEI yet"
        print(f"  {bk.name:55} {state}")
    for v in volumes():
        bk = Book(v)
        print(f"  {bk.name:55} print volume of {', '.join(bk.parts())}")


def cmd_sync(a):
    bk = Book(find_book(a.book))
    before = report_entries(bk.report)
    print(f"{bk.name}: folding chapters/typ into the TEI ...")
    out = run(PY, HERE / "build_tei.py", bk.tcp.name, bk.tei.name,
              "--review", bk.chapters, "--report", bk.report.name, cwd=bk.src, quiet=True)
    print("  " + out.strip().splitlines()[-1].split(": ", 1)[-1])
    after = report_entries(bk.report)
    print("changes since the last sync:")
    show_changes(before, after)
    unresolved = after[0].get("not applied", []) + after[0].get("unresolved", [])
    if unresolved:
        print(f"\n{len(unresolved)} edit(s) could NOT be applied (they are missing from the TEI):")
        for e in unresolved[:20]:
            print("  ! " + e)
    cmd_page(a, bk, quiet=True)
    print("\nnext: ./fgb check to verify, then commit")


def cmd_find(a):
    bk = Book(find_book(a.book))
    word = a.word
    rx = re.compile(r"(?<![\w'])" + re.escape(word) + r"(?![\w'])", re.I)
    # search the TEI's own reading text (a fresh extraction), then point at
    # the same line in chapters/typ, where the edit is made
    tmp = Path(tempfile.mkdtemp(prefix="fgb-find-"))
    run(PY, HERE / "tei_extract.py", bk.tei, tmp, "--layer", "reg", quiet=True)
    orig = Path(tempfile.mkdtemp(prefix="fgb-find-orig-"))
    run(PY, HERE / "tei_extract.py", bk.tei, orig, "--layer", "orig", quiet=True)
    print(f"{bk.name}: '{word}' in the edition")
    n, stale = 0, 0
    for f in sorted(tmp.rglob("*.typ")):
        rel = f.relative_to(tmp)
        mine = bk.chapters / rel
        mine_lines = mine.read_text(encoding="utf-8").splitlines() if mine.exists() else []
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in rx.finditer(line):
                n += 1
                s_ = line[max(0, m.start() - 70):m.end() + 50]
                s_ = re.sub(r"#(emph|footnote|strong|super)\[", "", s_).replace("]", "")
                at = next((k for k, l in enumerate(mine_lines, 1) if l == line), None)
                if at is None:
                    stale += 1
                where = f"chapters/typ/{rel}:{at}" if at else f"chapters/typ/{rel} (not synced)"
                print(f"  {where}\n      ...{s_.strip()}...")
    if not n:
        print("  (not in the edition's text)")
    if stale:
        print(f"\n  {stale} of these are not in chapters/typ as the TEI has them: "
              "chapters/typ is out of step with the TEI (run ./fgb sync first, "
              "or the chapters have not been replaced with the extraction yet)")
    printed = sum(len(rx.findall(f.read_text(encoding="utf-8").replace("ſ", "s")))
                  for f in orig.rglob("*.typ"))
    print(f"\nas printed: {printed} time(s)")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(orig, ignore_errors=True)
    # the TEI: every choice whose printed or modern form is the word
    from lxml import etree
    T = "{http://www.tei-c.org/ns/1.0}"
    txt = lambda el: "".join(el.itertext()).replace("ſ", "s") if el is not None else ""
    rows = {}
    for ch in etree.parse(str(bk.tei)).getroot().iter(T + "choice"):
        orig = ch.find(T + "orig")
        regs = ch.findall(T + "reg")
        if orig is None or not regs:
            continue
        forms = [txt(orig)] + [txt(r) for r in regs]
        if not any(rx.fullmatch(f.strip()) for f in forms):
            continue
        ed = next((txt(r) for r in regs if r.get("resp") == "#editor"), None)
        au = next((txt(r) for r in regs if r.get("resp") == "#auto"), None)
        key = (txt(orig), au, ed)
        rows[key] = rows.get(key, 0) + 1
    if rows:
        print("recorded choices (printed -> machine -> your text):")
        for (o, au, ed), k in sorted(rows.items(), key=lambda kv: -kv[1]):
            print(f"  {o} -> {au or o} -> {ed or '(the machine’s)'}   x{k}")
    print("\nto change one: edit the line above, then ./fgb sync")


def side_pages(bk):
    cfg = bk.cfg.get("SIDE_BY_SIDE", {})
    extra = [x for f in cfg.get("before", []) for x in ("--before", bk.dir / f)] + \
            [x for f in cfg.get("after", []) for x in ("--after", bk.dir / f)]
    split = cfg.get("split")
    if not split:
        return [(bk.dir / "side-by-side.html", extra)]
    return [(bk.dir / f"side-by-side-{p.strip('/')}.html", ["--only", p])
            for p in split]


def cmd_page(a, bk=None, quiet=False):
    bk = bk or Book(find_book(a.book))
    for out, extra in side_pages(bk):
        run(PY, HERE / "tei_review.py", bk.tei, out, *extra, cwd=bk.dir, quiet=True)
        print(f"side-by-side: {out.relative_to(REPO)}")
        if getattr(a, "open", False):
            subprocess.Popen(["xdg-open", str(out)], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)


def old_epub(bk, rev, outdir):
    """The book's EPUB as it was before the TEI: from REV (a commit), or by
    default from the commit before the one that added the book's TEI."""
    if rev and Path(rev).suffix == ".epub":
        return Path(rev), Path(rev).name
    rel = bk.dir.relative_to(REPO)
    if not rev:
        # the first commit with a TEI file for the book (wherever it was kept)
        for c in run("git", "rev-list", "--reverse", "HEAD", "--", str(rel),
                     cwd=REPO, quiet=True).split():
            if ".tei.xml" in run("git", "ls-tree", "-r", "--name-only", c, "--",
                                 str(rel), cwd=REPO, quiet=True):
                rev = c + "^"
                break
        else:
            sys.exit(f"{bk.name}: the TEI is not in git yet; give --old REV")
    epubs = []
    # the newest commit at or before REV that still has the book's EPUB
    for c in run("git", "rev-list", rev, "--", str(rel), cwd=REPO, quiet=True).split():
        names = run("git", "ls-tree", "-r", "--name-only", c, "--", str(rel),
                    cwd=REPO, quiet=True).split("\n")
        epubs = sorted((n for n in names if n.endswith(".epub")),
                       key=lambda n: (Path(n).name != bk.dir.name + ".epub", len(n)))
        if epubs:
            rev = c
            break
    if not epubs:
        sys.exit(f"{bk.name}: no EPUB in {rel} at or before {rev}; give --old REV or a file")
    data = subprocess.run(["git", "show", f"{rev}:{epubs[0]}"], cwd=REPO,
                          capture_output=True, check=True).stdout
    out = outdir / "before.epub"
    out.write_bytes(data)
    short = run("git", "log", "-1", "--format=%h, %ad", "--date=short", rev,
                cwd=REPO, quiet=True).strip()
    return out, short


def cmd_changes(a):
    bk = Book(find_book(a.book))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        old, when = old_epub(bk, a.old, tmp)
        new = Path(a.new) if a.new else next(
            p for p in build_epub(bk, tmp) if p.suffix == ".epub")
        out = bk.dir / "before-after.html"
        title = bk.cfg.get("EPUB", {}).get("title", bk.dir.name)
        run(PY, HERE / "before_after.py", old, new, out, "--title", title,
            "--old-label", f"Before ({when})", "--new-label", "Now")
    print(f"before and after: {out.relative_to(REPO)}")
    if a.open:
        subprocess.Popen(["xdg-open", str(out)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


def cmd_coverage(a):
    import coverage
    for d in ([find_book(a.book)] if a.book else books()):
        bk = Book(d)
        if not bk.tei.exists():
            continue
        print(bk.name)
        for line in coverage.summary(coverage.coverage(bk.tei)):
            print("  " + line)


def cmd_check(a):
    if a.all:
        sys.exit(check_all(a.jobs))
    bk = Book(find_book(a.book, volumes_too=True))
    if bk.volume and not bk.texts():
        sys.exit(f"{bk.name} is a print volume: check its books ({', '.join(bk.parts())})")
    if bk.texts():
        sys.exit(check_set(bk))
    r = subprocess.run([PY, str(HERE / "verify.py"), str(bk.dir)])
    sys.exit(r.returncode)


def check_set(bk):
    """A print set's masters, verify.py on each, and its print text (made)."""
    import concurrent.futures as cf
    failed = 0
    with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        runs = ex.map(lambda d: subprocess.run([PY, str(HERE / "verify.py"), str(d)],
                                               capture_output=True, text=True), bk.texts())
        for d, r in zip(bk.texts(), runs):
            print(f"  {'ok    ' if r.returncode == 0 else 'FAILED'}  {d.relative_to(REPO / 'books')}")
            if r.returncode:
                failed += 1
                print((r.stdout + r.stderr).rstrip())
    why = volume_problems(bk.dir) + bk.made()
    for p in why:
        print(f"  {p}")
    print("FAILED" if failed or why else "OK")
    return 1 if failed or why else 0


def check_all(jobs):
    """verify.py on every TEI book, several at a time: the test that a change
    to colophon leaves every book as committed. One line per book; the full
    output of any that fail."""
    import concurrent.futures as cf
    import time
    # a queued book has its sources but no TEI yet: nothing to check
    queued = [d for d in books() if not Book(d).tei.exists()]
    dirs = [d for d in books() if d not in queued]
    jobs = jobs or os.cpu_count() or 2
    print(f"checking {len(dirs)} books, {jobs} at a time ...")
    if queued:
        print("no TEI yet, not checked: " +
              ", ".join(str(d.relative_to(REPO / "books")) for d in queued))

    def one(d):
        t = time.time()
        r = subprocess.run([PY, str(HERE / "verify.py"), str(d)],
                           capture_output=True, text=True)
        return d, r, time.time() - t

    failed = []
    with cf.ThreadPoolExecutor(jobs) as ex:
        for d, r, secs in (f.result() for f in cf.as_completed([ex.submit(one, d) for d in dirs])):
            name = str(d.relative_to(REPO / "books"))
            ok = r.returncode == 0
            chapters = next((l.split(": ", 1)[1] for l in r.stdout.splitlines()
                             if l.startswith("[2]")), "")
            print(f"  {'ok    ' if ok else 'FAILED'} {secs:5.0f}s  {name}"
                  + (f"  (chapters/typ: {chapters})" if ok and "differs" in chapters else ""),
                  flush=True)
            if not ok:
                failed.append((name, r.stdout + r.stderr))
    for name, out in failed:
        print(f"\n== {name}\n{out.rstrip()}")
    print(f"\n{len(dirs) - len(failed)} of {len(dirs)} books pass")
    return 1 if failed else 0


def render_front(bk, cover, outdir, extra=(), root=REPO):
    """The front panel of a cover (panel_cover.typ's, or any that takes
    --input front-only=true) as an image at the trim size, 150 ppi: the
    ebook cover, and the picture for a web page."""
    img = outdir / (cover.stem + "-front.png")
    print(f"typst: {cover.relative_to(root)} (front panel)")
    run("typst", "compile", "--root", root, "--input", "front-only=true", *extra,
        "--format", "png", "--ppi", "150", cover, img, cwd=bk.dir, env=bk.env())
    return img


def build_epub(bk, outdir, root=REPO, volumes=None, edition=None):
    """The EPUB(s) into outdir. root: the repository the book is in (another
    checkout of it, for a book as it was at a sign-off). volumes: the volume
    numbers to build (--volume), or None for all. edition: "classic" or
    "modern", only that edition's EPUB(s), or None for both."""
    classic, modern = edition != "modern", edition != "classic"
    e = bk.cfg.get("EPUB")
    if not e:
        sys.exit(f"{bk.name}: no EPUB settings in source/editorial.py (see ./fgb --help)")
    if e.get("volumes"):
        # one EPUB per volume: each entry overrides the shared settings and
        # names its layout files by path prefix ("files": ["vol-1/"])
        outs = []
        for i, v in enumerate(e["volumes"]):
            n = epub_volume(v, i)
            if volumes is not None and n not in volumes:
                continue
            shared = {**{k: x for k, x in e.items() if k != "volumes"},
                      **{k: x for k, x in v.items() if k != "modern"}}
            if classic:
                outs += build_one_epub(bk, outdir, shared, root)
            if v.get("modern"):
                # a volume's Modern English edition (Gouge, volume 1): the volume's
                # files, its text from the modern chapters
                if modern:
                    outs += build_one_epub(bk, outdir, {**shared, **v["modern"]}, root)
            elif modern and volumes is not None and any(x.get("modern") for x in e["volumes"]):
                print(f"volume {n}: no Modern English edition, skipped")
        return outs
    outs = build_one_epub(bk, outdir, e, root) if classic else []
    if e.get("modern") and modern:
        # the Modern English edition is in English whatever the Classic's language
        outs += build_one_epub(bk, outdir, {**{k: x for k, x in e.items() if k not in ("modern", "lang")},
                                            **e["modern"]}, root)
    return outs


def build_web(bk, outdir, built, link=lambda name: name):
    """The web pages for each EPUB in `built`: a reader made from the EPUB
    (epub_reader.py) and the public comparison page, the printed text beside
    the edition (tei_review.py --public); one of each per volume. Written as
    <epub stem>-reader.html and -compare.html; `link` gives the name a file
    will have where the pages are read (a release renames its downloads), so
    the pages' links between themselves and to the EPUB and PDF hold there.
    A book in volumes with a parallel/ folder also gets <stem>-parallel.html
    per volume (parallel.py: its Latin and French beside the English), and a translated book
    (an EPUB "lang" not "en", with a Modern English edition) one for the book: its original
    beside our English (parallel.py --translated)."""
    e = bk.cfg.get("EPUB", {})
    side = bk.cfg.get("SIDE_BY_SIDE", {})
    vols = e.get("volumes") or [None]
    names = {f.name: f for f in built}
    # a release's stored files are staged under the names they were built as, which an older
    # index (and `adopt`) worked out from their release names: a file whose name did not start
    # with the folder's came back with it in front (the Institutes' institutes-vol-1.epub as
    # institutes-of-the-christian-religion-institutes-vol-1.epub), and its pages were not made
    # (releases 2026.12.07 and .2). Either name is the file.
    def find(n):
        return names.get(n) or names.get(f"{bk.dir.name}-{n}") if n else None
    outs = []
    for m in [e.get("modern")] + [v.get("modern") for v in e.get("volumes", [])]:
        if not (m and find(m.get("file"))):
            continue
        epub = find(m["file"])
        pdf = find(m["file"][:-len(".epub")] + ".pdf")
        reader = outdir / f"{Path(m['file']).stem}-reader.html"
        args = [PY, HERE / "epub_reader.py", epub, reader, "--epub-link", link(epub.name)]
        if pdf is not None:
            args += ["--pdf", link(pdf.name)]
        run(*args, quiet=True, env=bk.env())
        outs.append(reader)
        outs += build_daily(bk, outdir, epub, reader, link, "Modern English")
    for v in vols:
        want = (v or e).get("file", bk.dir.name + ".epub")
        epub = find(want)
        if epub is None:
            continue
        stem = Path(want).stem
        pdf = find(stem + ".pdf") or next(
            (f for f in built if f.suffix == ".pdf" and "cover" not in f.name), None)
        reader, compare = outdir / f"{stem}-reader.html", outdir / f"{stem}-compare.html"
        args = [PY, HERE / "epub_reader.py", epub, reader, "--compare", link(compare.name),
                "--epub-link", link(epub.name)]
        if pdf is not None:
            args += ["--pdf", link(pdf.name)]
        run(*args, quiet=True, env=bk.env())
        title = (v or {}).get("title") or e.get("title", bk.dir.name)
        extra = (["--only", v["files"][0]] if v else
                 [x for f in side.get("before", []) for x in ("--before", bk.dir / f)] +
                 [x for f in side.get("after", []) for x in ("--after", bk.dir / f)])
        if bk.one_book:
            # a one-book volume: its books' printed texts beside its edition, one after another
            parts = [Book(m) for m in bk.members()]
            teis = [m.tei for m in parts]
            extra = [x for m in parts for x in ("--part-title", m.title)]
        else:
            teis = [bk.tei]
        run(PY, HERE / "tei_review.py", *teis, compare, "--public", "--title", title,
            "--reader", link(reader.name), *extra, cwd=bk.dir, quiet=True, env=bk.env())
        outs += [reader, compare]
        outs += build_daily(bk, outdir, epub, reader, link)
        if not v and e.get("modern") and e.get("lang", "en") != "en":
            # a translated book (EDITION-RULES §8): the original beside our English, division by
            # division, in place of Then & Now (parallel.py --translated); its "English reader"
            # link is the Modern's reader
            import parallel
            par = outdir / f"{stem}-parallel.html"
            en_reader = outdir / f"{Path(e['modern']['file']).stem}-reader.html"
            run(PY, HERE / "parallel.py", bk.dir, par, "--translated",
                parallel.LANGUAGE_NAME.get(e["lang"], e["lang"]), "--title", title,
                "--label-original", e.get("parallel_label", ""),
                "--label-english", "Our translation",
                *(["--reader", link(en_reader.name)] if en_reader.exists() else []),
                quiet=True, env=bk.env())
            outs.append(par)
        if v and (bk.dir / "parallel" / "sources.json").exists():
            # the author's own Latin and French beside the English (parallel.py)
            par = outdir / f"{stem}-parallel.html"
            run(PY, HERE / "parallel.py", bk.dir, v["files"][0].rstrip("/"), par, "--title", title,
                "--reader", link(reader.name), quiet=True, env=bk.env())
            outs.append(par)
    return outs


def build_daily(bk, outdir, epub, reader, link, edition=None):
    """A book of daily readings (an EPUB with a page for every morning and evening, Spurgeon's
    Morning and Evening) also gets <stem>-daily.html: today's reading, a calendar, a Today
    button (daily_reader.py; the editor, 2026-12-08: the book's page to read online)."""
    import daily_reader
    if not daily_reader.is_daily(epub):
        return []
    out = outdir / f"{epub.stem}-daily.html"
    args = [PY, HERE / "daily_reader.py", epub, out, "--reader", link(reader.name)]
    if edition:
        args += ["--edition", edition]
    run(*args, quiet=True, env=bk.env())
    return [out]


def build_one_epub(bk, outdir, e, root=REPO):
    out = outdir / e.get("file", bk.dir.name + ".epub")
    if e.get("books"):
        # a one-book volume: its books' texts, each under a part page with its own title
        parts = [Book(m) for m in bk.members()]
        teis = [m.tei for m in parts]
    else:
        teis = [bk.tei]
    args = [PY, HERE / "tei_epub.py", *teis, out, "--title", e["title"],
            "--author", e["author"]]
    if e.get("lang"):
        # the text's language (a translated book's original: "la", "cs"; EDITION-RULES §8)
        args += ["--lang", e["lang"]]
    if e.get("front"):
        args += ["--front", bk.dir / e["front"]]
    extra = []
    if e.get("cover"):
        cover = bk.dir / e["cover"]
        if cover.suffix == ".typ":
            # a Typst cover: its front panel, rendered now, so no cover image
            # has to be kept in git
            cover = render_front(bk, cover, outdir, root=root)
            extra = [cover]
        args += ["--cover", cover]
    for k in ("css", "before", "after"):
        for f in e.get(k, []):
            args += [f"--{k}", f]
    if e.get("toc_depth"):
        args += ["--toc-depth", e["toc_depth"]]
    for f in e.get("files", []):
        args += ["--files", f]
    if e.get("books"):
        notes = e.get("part_notes") or []
        for i, m in enumerate(parts):
            args += ["--part-title", m.title]
            if notes:
                # the work's own descriptive line(s) under its part title (HTML)
                args += ["--part-note", notes[i] if i < len(notes) else ""]
            if e.get("chapters"):
                args += ["--chapters", m.dir / e["chapters"]]
    elif e.get("chapters"):
        args += ["--chapters", bk.dir / e["chapters"]]
    run(*args, cwd=bk.dir, env=bk.env())
    if shutil.which("epubcheck"):
        r = subprocess.run(["epubcheck", str(out)], capture_output=True, text=True)
        line = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("Messages")), "")
        print("epubcheck: " + (line or "failed to run"))
        if r.returncode:
            print(r.stdout[-2000:] + r.stderr[-2000:])
            sys.exit(f"{bk.name}: epubcheck failed")
    else:
        print("epubcheck: not installed, EPUB not checked")
    return extra + [out]


def pdf_geometry(pdf):
    """(pages, width in inches, height in inches) of a built PDF."""
    info = run("pdfinfo", pdf, quiet=True)
    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1))
    w, h = map(float, re.search(r"^Page size:\s+([\d.]+) x ([\d.]+)", info, re.M).groups())
    return pages, round(w / 72, 3), round(h / 72, 3)


def interior_of(cover, files):
    """The print file a cover wraps: the one print file, or the one sharing
    the cover's suffix (cover-vol-2.typ wraps ...-vol-2.typ); None when no
    print file matches (a notional cover, e.g. one only for the ebook)."""
    suffix = Path(cover).stem.split("cover", 1)[-1]
    if not suffix:
        if len(files) == 1:
            return files[0]
        # a book with a Modern English edition: cover.typ wraps the Classic, the one print
        # file that is neither the -modern one nor a volume
        plain = [f for f in files if not re.search(r"-(modern|vol-\d+)$", Path(f).stem)]
        return plain[0] if len(plain) == 1 else None
    hits = [f for f in files if Path(f).stem.endswith(suffix)]
    return hits[0] if len(hits) == 1 else None


def cover_inputs(geometry):
    if geometry is None:
        return []
    pages, w, h = geometry
    return ["--input", f"pages={pages}", "--input", f"trim-width={w}",
            "--input", f"trim-height={h}"]


# a cover's ground pass writes beside the cover, in the book's folder: a
# release building several editions at a time (release.py make -j) renders
# each cover file's ground one at a time (a Classic and its Modern can share
# one cover)
_GROUNDS = threading.Lock()
_GROUND = {}


def ground_lock(cover):
    """The lock for one cover file's ground pass."""
    with _GROUNDS:
        return _GROUND.setdefault(Path(cover).resolve(), threading.Lock())


def plate_cover_source(cover, seen=None):
    """Whether a cover draws a cut-out plate: its own plate-cover( with plate:,
    or the book's cover it imports (a Modern English cover is the Classic's,
    labelled: `#import "cover.typ": cover`). Christian Economy's Modern cover
    went to Lulu with its plate unflattened because only the file itself was
    looked at."""
    seen = seen or set()
    if cover in seen or not cover.exists():
        return False
    seen.add(cover)
    src = cover.read_text(encoding="utf-8")
    if "plate-cover(" in src and re.search(r"^\s*plate:", src, re.M):
        return True
    return any(plate_cover_source(cover.parent / m, seen)
               for m in re.findall(r'#import\s+"([^"/]+\.typ)"', src))


def cover_transparency(pdf):
    """What in a built cover PDF Lulu would flatten into tiles: soft masks,
    transparency groups, fill or stroke alpha below 1 (cover-no-transparency)."""
    raw = Path(pdf).read_bytes()
    found = []
    if b"/SMask" in raw and not re.search(rb"/SMask\s*/None", raw):
        found.append("a soft mask (an image with alpha)")
    if re.search(rb"/S\s*/Transparency", raw):
        found.append("a transparency group")
    if re.search(rb"/(?:ca|CA)\s+0?\.\d", raw):
        found.append("alpha below 1")
    return found


def cover_ground(bk, cover, extra, root=REPO):
    """A plate cover's grounds and plate as one opaque picture, for the cover
    to lay under its type (scripts/plate_cover.typ: Lulu's prepress flattens
    any transparency into tiles that leave a box round the plate). Rendered at
    300 ppi with --input layer=ground, its alpha dropped, into a git-ignored
    file beside the cover; returns the --input that lays it, or [] for any
    other cover."""
    if not plate_cover_source(cover):
        return []
    img = cover.with_name(f".{cover.stem}-ground.png")
    print(f"typst: {cover.relative_to(root)} (ground, 300 ppi)")
    with ground_lock(cover), tempfile.TemporaryDirectory(prefix="fgb-ground-") as tmp:
        # the passes' own files outside the book's folder (a release's clean
        # gate on another edition of the book may be looking at it meanwhile)
        raw, new = Path(tmp) / "raw.png", Path(tmp) / "new.png"
        run("typst", "compile", "--root", root, *extra, "--input", "layer=ground",
            "--format", "png", "--ppi", "300", cover, raw, cwd=bk.dir, env=bk.env())
        run("magick", raw, "-alpha", "remove", "-alpha", "off", "-type", "TrueColor", new,
            env=bk.env())
        # keep the file as it is when the picture is the same: magick stamps each PNG it
        # writes with the time, and a ground committed in a book's folder (A Divine
        # Cordial's) would otherwise show as changed after every build and fail the
        # release's clean gate on a signed book
        same = img.exists() and subprocess.run(
            ["magick", "compare", "-metric", "AE", img, new, "null:"],
            capture_output=True, text=True).stderr.strip().split(" ")[0] in ("0", "0.0")
        if not same:
            # in at once, under a name the books' .gitignore keeps out of git status
            part = img.with_name(f".{cover.stem}-{os.getpid()}-{threading.get_ident()}-ground.png")
            shutil.copyfile(new, part)
            part.replace(img)
    return ["--input", "background=/" + img.resolve().relative_to(Path(root).resolve()).as_posix()]


def file_volume(name):
    """The volume a print or cover file belongs to (domestical-duties-vol-2.typ,
    cover-vol-1-modern.typ: 2, 1), or None for a file of no volume."""
    m = re.search(r"-vol-(\d+)(?:-|$)", Path(name).stem)
    return int(m.group(1)) if m else None


def epub_volume(v, i):
    """An EPUB["volumes"] entry's number: from its files' "vol-N/" prefix, else
    its place in the list (from 1)."""
    m = re.match(r"vol-(\d+)/", (v.get("files") or [""])[0])
    return int(m.group(1)) if m else i + 1


def check_volumes(bk, volumes):
    """--volume N for a book: the numbers must be volumes the book has. A
    working build of some volumes only: release, sign-off and ./fgb check
    always take the whole book."""
    if not volumes:
        return
    vols = bk.cfg.get("EPUB", {}).get("volumes")
    if not vols:
        sys.exit(f"{bk.name} is not in volumes (no EPUB[\"volumes\"]): --volume does not apply")
    have = {epub_volume(v, i) for i, v in enumerate(vols)}
    missing = sorted(set(volumes) - have)
    if missing:
        sys.exit(f"{bk.name} has volumes {', '.join(map(str, sorted(have)))}, "
                 f"not {', '.join(map(str, missing))}")


def in_volumes(name, volumes):
    """A print or cover file is built for --volume (None: every file)."""
    return volumes is None or file_volume(name) in volumes


def modern_name(name):
    """A print or cover file of the Modern English edition: <book>-modern.typ,
    cover-modern.typ, cover-vol-1-modern.typ."""
    return bool(re.search(r"(^|-)modern(-|$)", Path(name).stem))


def in_edition(name, edition):
    """A print or cover file is built for one edition ("classic" or "modern", as
    release.py signs them off one by one), or for both (None)."""
    return edition is None or modern_name(name) == (edition == "modern")


def build_pdf(bk, outdir, covers=False, problems=None, root=REPO, volumes=None,
              edition=None):
    """The print PDFs (and covers) into outdir. root: the repository the book
    is in (another checkout of it, for a book as it was at a sign-off).
    volumes: the volume numbers to build (--volume), or None for all.
    edition: "classic" or "modern", only that edition's files (a release
    signs each off on its own), or None for both."""
    files = bk.cfg.get("PRINT") or [bk.dir.name + ".typ"]
    cover_files = (bk.cfg.get("COVERS") or
                   sorted(p.name for p in bk.dir.glob("cover*.typ"))) if covers else []
    files = [f for f in files if in_volumes(f, volumes) and in_edition(f, edition)]
    cover_files = [f for f in cover_files if in_volumes(f, volumes) and in_edition(f, edition)]
    outs, geometry, grounds = [], {}, {}
    for f in files + cover_files:
        src = bk.dir / f
        out = outdir / Path(f).with_suffix(".pdf").name
        print(f"typst: {src.relative_to(root)}")
        # a cover is given its interior's page count and trim (panel_cover.typ
        # takes them from --input), so its spine cannot fall out of step
        extra = cover_inputs(geometry.get(interior_of(f, files))) if f in cover_files else []
        if f in cover_files:
            grounds[f] = cover_ground(bk, src, extra, root)
            extra += grounds[f]
        # --root: covers import the shared design from scripts/
        run("typst", "compile", "--root", root, *extra, src, out, cwd=bk.dir, env=bk.env())
        outs.append(out)
        if f in files:
            found = lulu_check(out, bk.cfg.get("INSIDE"), not bk.cfg.get("NOTE_PAGES"))
            if bk.cfg.get("NOTE_PAGES"):
                notes = note_faults(bk, src, root)
                for p in notes:
                    print(f"lulu: WARNING {p}")
                found += notes
            if problems is not None:
                problems += [f"{out.name}: {p}" for p in found]
            geometry[f] = pdf_geometry(out)
        elif extra:
            print(f"cover: {geometry[interior_of(f, files)][0]} pages, from "
                  f"{Path(interior_of(f, files)).with_suffix('.pdf').name}")
        if f in cover_files:
            for p in cover_transparency(out):
                print(f"lulu: WARNING {out.name}: {p}; Lulu prints a box round it")
                if problems is not None:
                    problems.append(f"{out.name}: {p}")
    for f in cover_files:
        # a panel_cover.typ or plate_cover.typ cover, or a book's own design
        # that takes --input front-only=true (the 1689 Confession's)
        src = (bk.dir / f).read_text(encoding="utf-8")
        if "panel-cover(" in src or "plate-cover(" in src or "front-only" in src:
            extra = cover_inputs(geometry.get(interior_of(f, files)))
            outs.append(render_front(bk, bk.dir / f, outdir, extra + grounds.get(f, []), root))
    return outs


def note_faults(bk, src, root=REPO):
    """The footnotes set on another page than their marker, or broken over a page, of a
    print file that says where its notes are: a metadata labelled <note-pages> holding
    [marker's page, first page, last page] for each note, pages counted from the first
    leaf. Exact, where print_check.py reads the notes' numbers off the PDF."""
    import json
    rows = json.loads(run("typst", "query", "--root", root, src, "<note-pages>", "--field",
                          "value", "--one", cwd=bk.dir, env=bk.env(), quiet=True))
    out, count = {}, lambda n: f" ({n} of them)" if n > 1 else ""
    for mark, first, last in rows:
        if first != mark:
            k = f"a footnote is set on page {first}, its marker on page {mark}"
            out[k] = out.get(k, 0) + 1
        if last != first:
            k = f"a footnote is broken over from page {first} to page {last}"
            out[k] = out.get(k, 0) + 1
    return [k + count(n) for k, n in out.items()]


def lulu_check(pdf, inside=None, numbered=True):
    """Lulu's interior rules on a built print PDF (print_check.py): nothing
    within 0.5in of the trim, the inside margin Lulu's for the page count.
    A broken rule is reported, not fatal: the PDF is still worth looking at
    (a release, which is, takes the problems returned). inside: the inside
    margin the book chose, if wider than Lulu's; numbered: its notes are
    numbered through the book (print_check.check)."""
    import print_check
    problems, summary = print_check.check(pdf, inside, numbered)
    print(f"lulu: {summary}")
    for p in problems:
        print(f"lulu: WARNING {p}")
    # page-fit faults: listed for the eye, not (yet) a release gate
    for p in print_check.page_layout_faults(pdf):
        print(f"page: {p}")
    return problems


def dist_dir(bk, root=None):
    d = (Path(root).resolve() if root else REPO / "dist") / bk.name
    d.mkdir(parents=True, exist_ok=True)
    return d


def volume_numbers(given):
    """--volume 1 --volume 3 or --volume 1,3: the numbers, or None (all)."""
    if not given:
        return None
    try:
        return sorted({int(x) for g in given for x in g.split(",") if x.strip()})
    except ValueError:
        sys.exit(f"--volume takes volume numbers (1, 2 or 1,3), not {' '.join(given)}")


def cmd_epub(a):
    bk = Book(find_book(a.book, volumes_too=True))
    if bk.volume and not bk.one_book:
        sys.exit(f"{bk.name} is a print volume: no EPUB of its own (its books have theirs; "
                 "one_book = true in its volume.toml makes it one book, with one)")
    vols = volume_numbers(a.volume)
    check_volumes(bk, vols)
    build_epub(bk, dist_dir(bk), volumes=vols)


def cmd_pdf(a):
    bk = Book(find_book(a.book, volumes_too=True))
    vols = volume_numbers(a.volume)
    check_volumes(bk, vols)
    build_pdf(bk, dist_dir(bk), volumes=vols)


def cmd_ocr(a):
    from ocr.bundle import Bundle
    from ocr import engines
    bundle = Bundle(a.bundle)
    if a.action == "export":
        print(f"wrote {bundle.export(a.engine, a.out)}")
        return
    if len(a.pages) not in (0, 2):
        sys.exit("give the first and last page, or none for all")
    first, last = a.pages or (1, bundle.page_count())
    kw = {"alto": a.alto} if a.engine == "kraken" else \
        {"retry_loops": a.retry_loops} if a.engine == "glm" else \
        {"lang": a.lang or "en"} if a.engine == "paddle" else \
        ({"limit": a.limit} if a.limit else {}) if a.engine == "paddlevl" else {}
    n = engines.run(bundle, a.engine, range(first, last + 1), **kw)
    print(f"{a.engine}: {n} page(s) read; ./fgb ocr export {a.bundle} {a.engine} when done")


def cmd_collate(a):
    from ocr import collate
    # a book by name, or any book folder (an earlier state of one, say)
    a.book = a.book if (Path(a.book) / "source").is_dir() else str(find_book(a.book))
    collate.main(a)


def cmd_proof(a):
    from proof import proofread
    bk = Book(find_book(a.book))
    a.model = a.model or proofread.MODEL
    e = bk.cfg.get("EPUB", {})
    describe = a.describe or (f'{e["author"]}, "{e["title"]}"' if e.get("title") and e.get("author")
                              else bk.dir.name)
    proofread.main(a, bk.chapters, describe)


def cmd_outline(a):
    import outline
    outline.run(find_book(a.book), a.json, a.write, a.headings)


def cmd_gapmark(a):
    from proof import gapmark
    bk = Book(find_book(a.book))
    a.model = a.model or gapmark.MODEL
    gapmark.main(a, bk.chapters)


def cmd_packages(a):
    for name, ver, source in a.packages:
        print(f"  {'@local/' + name + ':' + ver:28} {source}")
    print(f"\nin {packages.CACHE}\n"
          "./fgb sets TYPST_PACKAGE_PATH to that folder itself. For typst or an editor\n"
          "outside ./fgb, either export it (it replaces Typst's own local package\n"
          "folder), or link the packages into that folder, one per package:\n")
    local = Path.home() / ".local" / "share" / "typst" / "packages" / "local"
    for name in sorted({n for n, _v, _s in a.packages}):
        print(f"  ln -sfn {packages.CACHE / 'local' / name} {local / name}")


# -- build: everything for some or all books, into dist/ -----------------------

def book_dirs():
    """Every book folder under books/ (books/<author>/<book>), on the TEI
    pipeline or not."""
    return sorted(p for p in REPO.glob("books/*/*") if p.is_dir()
                  and p.parent.name != "resources" and not p.name.startswith("."))


def volume_problems(path):
    """What is wrong with a print volume's volume.toml and print files ([] if
    nothing): its books must be books on the TEI pipeline, and its print files
    include nothing from any other book's folder."""
    bk = Book(path)
    texts = (bk.volume or {}).get("texts", [])
    why = [f"{VOLUME}: no {k}" for k in ("title", "texts" if texts else "books")
           if not bk.volume.get(k)]
    if texts and (bk.parts() or bk.one_book):
        why.append(f"{VOLUME}: a print set has texts, not books or one_book")
    for t, d in zip(texts, bk.texts()):
        if not any((d / "source").glob("*.tei.xml")):
            why.append(f"{VOLUME}: {t} has no source/*.tei.xml")
    parts = bk.parts() + texts
    for p in parts:
        if p not in texts and REPO / "books" / p not in books():
            why.append(f"{VOLUME}: {p} is not a book on the TEI pipeline")
    for f in bk.cfg.get("PRINT") or [bk.dir.name + ".typ"]:
        if not (bk.dir / f).exists():
            why.append(f"no print file {f}")
            continue
        text = (bk.dir / f).read_text(encoding="utf-8")
        for inc in re.findall(r'#include\s+"([^"]+)"', text):
            target = (bk.dir / inc).resolve()
            if target.is_relative_to(bk.dir):
                continue
            owner = next((p for p in parts if target.is_relative_to(REPO / "books" / p)), None)
            if owner is None:
                why.append(f"{f} includes {inc}, which is not in one of its books")
    return why


def incompatible(path):
    """Why a book folder cannot be built by the TEI pipeline ([] if it can)."""
    if (path / VOLUME).exists():
        return volume_problems(path)
    src = path / "source"
    why = []
    if sources.find(src) is None:
        why.append("no source/*.tcp.xml or *.thml.xml")
    if not any(src.glob("*.tei.xml")):
        why.append("no enriched TEI (source/*.tei.xml)")
    ed = src / "editorial.py"
    if not ed.exists():
        why.append("no source/editorial.py")
    else:
        text = ed.read_text(encoding="utf-8")
        for k in ("EPUB", "PRINT"):
            if not re.search(rf"^{k}\s*=", text, re.M):
                why.append(f"no {k} settings in source/editorial.py")
    return why


def git_state(repo=REPO):
    r = subprocess.run(["git", "-C", str(repo), "describe", "--always", "--dirty"],
                       capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def cmd_build(a):
    all_dirs = book_dirs()
    if a.books:
        chosen = []
        for name in a.books:
            hits = [d for d in all_dirs if name.lower() in str(d.relative_to(REPO)).lower()]
            if not hits:
                sys.exit(f"no book matches '{name}'")
            if len(hits) > 1:
                sys.exit(f"'{name}' matches several books: " +
                         ", ".join(str(d.relative_to(REPO / "books")) for d in hits))
            why = incompatible(hits[0])
            if why:
                sys.exit(f"{hits[0].relative_to(REPO / 'books')} is not compatible with the "
                         f"TEI pipeline ({'; '.join(why)}); nothing was built")
            if hits[0] not in chosen:
                chosen.append(hits[0])
    else:
        chosen = [d for d in all_dirs if not incompatible(d)]
        skipped = [d for d in all_dirs if incompatible(d)]
        if skipped:
            print("not on the TEI pipeline yet, skipped: " +
                  ", ".join(str(d.relative_to(REPO / "books")) for d in skipped))
    kinds = {"pdf", "epub"} if a.pdf == a.epub else ({"pdf"} if a.pdf else {"epub"})
    vols = volume_numbers(a.volume)
    if vols:
        for d in chosen:
            check_volumes(Book(d), vols)
    state = git_state()
    built, failed = [], []
    for d in chosen:
        bk = Book(d)
        outdir = dist_dir(bk, a.out)
        print(f"\n== {bk.name} -> {outdir}")
        try:
            files = []
            if "pdf" in kinds:
                files += build_pdf(bk, outdir, covers=True, volumes=vols)
            if bk.volume and not bk.one_book:
                # print only: its books' ebooks are their own
                print(f"a print {'set' if bk.texts() else 'volume'} of "
                      f"{', '.join(bk.parts() or bk.volume.get('texts', []))}: no EPUB")
            elif "epub" in kinds:
                epubs = build_epub(bk, outdir, volumes=vols)
                files += epubs + build_web(bk, outdir, files + epubs)
        except SystemExit as e:
            print(f"FAILED: {e}" if e.code not in (None, 0, 1) else "FAILED")
            failed.append(bk.name)
            continue
        (outdir / "build-info.txt").write_text(
            f"{bk.name}\nbuilt from commit {state} with colophon {git_state(HERE)}\n" +
            "".join(f"{f.name}\n" for f in files), encoding="utf-8")
        built.append((bk.name, files))
    print()
    for name, files in built:
        size = sum(f.stat().st_size for f in files) / 1e6
        print(f"  built  {name:50} {len(files)} file(s), {size:.1f} MB")
    for name in failed:
        print(f"  FAILED {name}")
    if state.endswith("-dirty"):
        print(f"note: the working tree has uncommitted changes ({state})")
    sys.exit(1 if failed else 0)


def main():
    ap = argparse.ArgumentParser(prog="fgb", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("packages").set_defaults(fn=cmd_packages)
    for name, fn in (("sync", cmd_sync), ("check", cmd_check), ("epub", cmd_epub),
                     ("pdf", cmd_pdf), ("coverage", cmd_coverage)):
        p = sub.add_parser(name)
        p.add_argument("book", nargs="?")
        p.set_defaults(fn=fn)
        if name in ("epub", "pdf"):
            p.add_argument("--volume", action="append", metavar="N",
                           help="only volume N of a book in volumes (repeat, or 1,3)")
        if name == "check":
            p.add_argument("--all", action="store_true",
                           help="every TEI book, in parallel (after a change to colophon)")
            p.add_argument("-j", "--jobs", type=int, default=0,
                           help="books at a time with --all (default: one per CPU)")
    p = sub.add_parser("build", help="PDFs and EPUB into dist/")
    p.add_argument("books", nargs="*", metavar="BOOK")
    p.add_argument("--pdf", action="store_true", help="only the PDFs")
    p.add_argument("--epub", action="store_true", help="only the EPUB")
    p.add_argument("--out", help="output folder (default: dist/ at the repo root)")
    p.add_argument("--volume", action="append", metavar="N",
                   help="only volume N of a book in volumes, Classic and Modern English "
                        "(repeat, or 1,3); a working build: check and release take every volume")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("page")
    p.add_argument("book", nargs="?")
    p.add_argument("--open", action="store_true", help="open it in the browser")
    p.set_defaults(fn=cmd_page)
    p = sub.add_parser("changes", help="the earlier published EPUB next to the new one")
    p.add_argument("book", nargs="?")
    p.add_argument("--old", help="commit (or .epub file) to compare with; default: "
                   "the last commit before the book's TEI was added")
    p.add_argument("--new", help=".epub to show as now (default: build it)")
    p.add_argument("--open", action="store_true", help="open it in the browser")
    p.set_defaults(fn=cmd_changes)
    p = sub.add_parser("release", help="done books and releases of them (release.py)")
    p.add_argument("action", nargs="?", default="status",
                   choices=("status", "record", "sign", "ready", "lock", "unlock", "make",
                            "adopt"))
    p.add_argument("book", nargs="?", help="the book (adopt: the files Worker's URL)")
    p.add_argument("version", nargs="?", help="sign: the version (default: one past the last)")
    p.add_argument("--check", action="store_true",
                   help="status: run every gate on each book too (builds them)")
    p.add_argument("--note", help="sign: a line for the tag message")
    p.add_argument("--point", action="store_true",
                   help="sign: a point version (vN.1, vN.2, ...), an improved edition "
                   "between Lulu revisions")
    p.add_argument("--tools", action="store_true",
                   help="sign --point: a point version of an edition unchanged since its last "
                   "sign-off, for its ebook as colophon now builds it (a tools fix: Morning and "
                   "Evening's quotes, 2026-12-12); refused if its ebook's text is the same")
    p.add_argument("--clear", action="store_true",
                   help="ready: take back an earlier \"ready to sign\"")
    p.add_argument("--reason", help="lock: why the edition is locked "
                   "(e.g. \"printed: Lulu revision 2\")")
    p.add_argument("--modern", action="store_true",
                   help="sign, ready, lock, unlock: the book's (or print volume's) "
                   "Modern English edition, released on its own (tags <author>/<book>/modern/vN, its own Lulu "
                   "revisions)")
    p.add_argument("--out", help="make, adopt: folder for the release and its store "
                   "(default: dist/release/)")
    p.add_argument("--trial", action="store_true",
                   help="make: take unverified sign-offs and an unreleased colophon; "
                   "commit to stable-trial, publish nothing")
    p.add_argument("--rebuild", action="store_true",
                   help="make: build every book, none from dist/release/.built")
    p.add_argument("-j", "--jobs", type=int, default=None,
                   help="make: editions made at a time (default: half the CPUs)")
    p.add_argument("--full-gates", action="store_true",
                   help="make: run verify.py on every done book again (sign ran it; "
                        "make skips it by default)")
    p.add_argument("--accept-changed-bytes", action="store_true",
                   help="make: publish files whose names origin/stable's catalog has "
                        "with other bytes (listed; the guard fails the make otherwise)")
    p.set_defaults(fn=lambda a: __import__("release").main(a))
    p = sub.add_parser("export", help="a release laid out for the books.freely.giving "
                       "site, with its IMPORT.md (export.py)")
    p.add_argument("dir", metavar="DIR", nargs="?",
                   help="folder to export to (new, or an earlier export)")
    p.add_argument("--site-json", action="store_true",
                   help="only write site.json (the site's sync manifest) into the release folder")
    p.add_argument("--release", help="release folder (default: the newest in dist/release/)")
    p.add_argument("--force", action="store_true", help="replace an earlier export in DIR")
    p.add_argument("--lulu", metavar="FOLDER", help="Lulu's print-ready ZIPs "
                   "(<product id>_print-ready.zip), for books whose covers are not built here")
    p.set_defaults(fn=lambda a: __import__("export").main(a))
    p = sub.add_parser("golden", help="every book's outputs kept as text, and "
                       "compared after a change to colophon (golden.py)")
    p.add_argument("action", choices=("save", "check"))
    p.add_argument("dir", metavar="DIR", help="folder of golden outputs")
    p.add_argument("books", nargs="*", metavar="BOOK", help="default: every TEI book")
    p.add_argument("-j", "--jobs", type=int, default=0,
                   help="books at a time (default: one per CPU)")
    p.set_defaults(fn=lambda a: __import__("golden").main(a))
    p = sub.add_parser("ocr", help="OCR a scan bundle with an engine, or export its "
                       "witness text (ocr/)")
    p.add_argument("action", choices=("run", "export"))
    p.add_argument("bundle", metavar="BUNDLE", help="folder with source/<scan>.pdf or page images")
    p.add_argument("engine", choices=("tesseract", "kraken", "glm", "paddle", "paddlevl"))
    p.add_argument("pages", nargs="*", type=int, metavar="FIRST LAST",
                   help="run: the scan's pages (default: all)")
    p.add_argument("--alto", action="store_true", help="kraken: ALTO (line boxes) too")
    p.add_argument("--retry-loops", action="store_true",
                   help="glm: read again, with a repeat penalty, the pages where it looped")
    p.add_argument("--lang", help="paddle: the language (PaddleOCR's code: en, la, cs, ...; "
                   "default en)")
    p.add_argument("--limit", type=int,
                   help="paddlevl: seconds a page may take before it counts as hung (default 180)")
    p.add_argument("--out", help="export: the witness file (default: beside the bundle)")
    p.set_defaults(fn=cmd_ocr)
    p = sub.add_parser("collate", help="the light pass: a TCP book's printed text "
                       "against OCR witnesses of the same print (ocr/collate.py)")
    p.add_argument("book")
    p.add_argument("out", metavar="OUT_DIR")
    p.add_argument("witness", nargs="+", metavar="WITNESS.txt")
    p.add_argument("--agree", type=int, help="witnesses that must agree (default: all)")
    p.add_argument("--modern", action="store_true", help="compare in modern spelling (witnesses "
                   "of a later printing, or a modern text)")
    p.add_argument("--notes", action="store_true", help="the TCP's footnotes alone against the "
                   "witnesses (notes printed at the page's foot)")
    p.set_defaults(fn=cmd_collate)
    p = sub.add_parser("crops", help="each collation candidate's printed lines, cut from "
                       "the page, and contact sheets (ocr/crops.py)")
    p.add_argument("candidates", metavar="CANDIDATES.json")
    p.add_argument("bundle", metavar="BUNDLE")
    p.add_argument("out", metavar="OUT_DIR")
    p.add_argument("--per", type=int, default=6, help="candidates per sheet")
    p.add_argument("--boxes", choices=("auto", "paddle", "tesseract"), default="auto",
                   help="whose line boxes: PaddleOCR's when the bundle has them (auto), "
                   "or Tesseract's, the older way")
    p.set_defaults(fn=lambda a: __import__("ocr.crops", fromlist=["main"]).main(a))
    p = sub.add_parser("proof", help="the proofread pass: a local model flags slips in "
                       "chapters/typ (proof/proofread.py)")
    p.add_argument("book")
    p.add_argument("out", metavar="OUT.jsonl")
    p.add_argument("--model", default=None, help="default: the policy's, qwen4:latest "
                   "(qwen3.8:27b keeps its own prompt)")
    p.add_argument("--general", action="store_true", help="the wider prompt, not the small-word one")
    p.add_argument("--no-think", action="store_true", help="thinking off")
    p.add_argument("--chunk", type=int, default=100, help="words a request (default 100)")
    p.add_argument("--files", help="only these files (a.typ,b.typ)")
    p.add_argument("--book", dest="describe", help="the book, as the prompt names it "
                   "(default: author and title from editorial.py)")
    p.set_defaults(fn=cmd_proof)
    p = sub.add_parser("gapmark", help="the gap marker: every word scored by a local "
                       "model (proof/gapmark.py)")
    p.add_argument("book")
    p.add_argument("out", metavar="OUT.json")
    p.add_argument("--model", default=None, help="default: qwen4:latest")
    p.add_argument("--files", help="only these files (a.typ,b.typ)")
    p.set_defaults(fn=cmd_gapmark)
    p = sub.add_parser("marked", help="the sentences to read, from the gap marker's "
                       "scores (proof/marked.py)")
    p.add_argument("gapmark", metavar="GAPMARK.json")
    p.add_argument("out", metavar="READ.txt")
    p.add_argument("--share", type=float, default=0.15, help="top share by score (default 0.15)")
    p.add_argument("--sample", type=float, default=0.05, help="random check of the rest (0.05)")
    p.add_argument("--seed", type=int, help="the sample's seed (default: a new one, printed)")
    p.set_defaults(fn=lambda a: __import__("proof.marked", fromlist=["main"]).main(a))
    p = sub.add_parser("proof-bench", help="planted slips to measure the proofread and the "
                       "marker (proof/bench.py)")
    p.add_argument("action", choices=("plant", "run", "marker"))
    p.add_argument("dir", metavar="DIR")
    p.add_argument("models", nargs="*", metavar="MODEL|GAPMARK [FLAGS]")
    p.add_argument("--n", type=int, default=20, help="plant: slips (default 20)")
    p.add_argument("--seed", type=int, default=1, help="plant: seed (default 1)")
    p.add_argument("--book", default="a book", help="run: the book, as the prompt names it")
    p.set_defaults(fn=lambda a: __import__("proof.bench", fromlist=["main"]).main(a))
    p = sub.add_parser("outline", help="outline levels from the author's numbering, the "
                       "ambiguous places marked; --write sets them in chapters/typ (outline.py)")
    p.add_argument("book", nargs="?")
    p.add_argument("--json", help="the levels and ambiguous places, as JSON")
    p.add_argument("--write", action="store_true", help="set the paragraphs in, in chapters/typ")
    p.add_argument("--headings", action="store_true",
                   help="where edition headings would break the deep outlines into sections")
    p.set_defaults(fn=cmd_outline)
    import translation
    translation.add_parser(sub)
    p = sub.add_parser("find")
    p.add_argument("args", nargs="+", metavar="[BOOK] WORD")
    p.set_defaults(fn=cmd_find)
    a = ap.parse_args()
    if a.cmd == "find":
        a.book, a.word = (a.args[0], a.args[1]) if len(a.args) > 1 else (None, a.args[0])
    if a.cmd not in ("list", "find", "release", "coverage", "export", "ocr", "collate", "crops",
                     "proof", "gapmark", "marked", "proof-bench", "outline"):
        # the Typst templates, from the submodule's tags (packages.py)
        try:
            a.packages = packages.setup()
        except packages.PackageError as e:
            sys.exit(f"fgb: {e}")
    a.fn(a)


if __name__ == "__main__":
    main()

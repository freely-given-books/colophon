"""
Book releases: which books are done, and a release of the done books that
anyone can pull and trust.

A book is done when the editor signs a version of it off: a signed git tag
<author>/<book>/v<N> on a commit whose book folder holds a RELEASE.toml
(what the edition is made from, with checksums). The tag is the sign-off;
nothing else makes a book done. A tag counts while the book's folder is as
it was tagged: after any change (a correction, a new template, a colophon
release that rewrites the TEI) the book is held back, and a release carries
its last signed version, built from the tag, until the editor signs it off
again. Books move on one at a time; none drops out of a release for it.

  ./fgb release                  every book with a RELEASE.toml or a tag:
                                 done, changed since its sign-off, or not
                                 signed off; a second line, "(Modern)", for
                                 its Modern English edition; --check also
                                 runs the gates, each edition's on its own
  ./fgb release record BOOK      write BOOK's RELEASE.toml (its source files
                                 and their checksums), to fill in and commit;
                                 for a book with a Modern English edition,
                                 with a [modern] table (added to a record
                                 that lacks one); for a print volume, the
                                 signed versions of its books (and of their
                                 Modern editions, for a volume with one)
  ./fgb release sign BOOK [N]    run the gates on BOOK, then cut the signed
                                 tag <author>/<book>/vN (the editor's step;
                                 N: one past the last version,
                                 tags or books/revisions.json)
  ./fgb release sign BOOK --point
                                 a point version, vN.1, vN.2, ...: an
                                 improved edition between Lulu revisions
                                 (a print volume: only with its print
                                 the same as vN's, page for page)
  ./fgb release sign BOOK --modern [N] [--point]
                                 the same for the Modern English edition:
                                 the tag <author>/<book>/modern/vN
  ./fgb release ready BOOK       the editor calls BOOK ready to sign as it
                                 stands (the signing waits for its Lulu
                                 revision): books/publishing.toml records the
                                 date and commit, and status shows it, or
                                 that the book has changed since; --clear
                                 takes it back; --modern for the Modern
                                 English edition
  ./fgb release lock BOOK --reason TEXT
                                 the editor locks a signed edition (it is
                                 printed; no more edits until a reprint is
                                 worth it): books/publishing.toml records
                                 locked (the date) and locked_reason, sign
                                 refuses it, status shows it with its count
                                 of books/pending-edits/ entries, and the
                                 site marks it ready for audio; --modern for
                                 the Modern English edition
  ./fgb release unlock BOOK      takes the lock back (--modern likewise)
  ./fgb release adopt URL       freeze what the files Worker at URL serves
                                 for every download of the last published
                                 release (origin/stable's catalog.json) in
                                 dist/release/.built (--out DIR: DIR/.built),
                                 and list each name whose bytes differ from
                                 that catalog; run again, it fetches only
                                 what it lacks
  ./fgb release make             a release of every done book: the gates,
                                 then dist/release/<date>/ (PDFs, EPUBs,
                                 covers, reader and comparison pages,
                                 CATALOG.md, catalog.json,
                                 SHA256SUMS, all flat, ready to upload as
                                 a GitHub release) and a commit on the local
                                 `stable` branch, the repository with only
                                 the done books. Nothing is pushed. --trial
                                 takes unverified tags and a colophon that
                                 is not a release, and commits to
                                 `stable-trial` instead. Downloads come
                                 frozen from dist/release/.built (built
                                 once, at sign-off or the first make);
                                 --full-gates runs verify.py again,
                                 --rebuild builds every book. A file
                                 origin/stable's catalog has under the same
                                 name with other bytes fails the make
                                 (--accept-changed-bytes publishes it)

The gates, every one of which a done book must pass (make, after sign-off,
skips verify, and print and epub where the downloads are frozen):

  record    RELEASE.toml lists the sources, and their checksums match
  clean     nothing uncommitted in the book's folder
  verify    verify.py: the TEI rebuilds as committed, round trips, schema
  report    review-report.md has no edit left unapplied or unresolved
  print     the print PDFs build with nothing against Lulu's rules (a footnote
            set a page from its marker passes if RELEASE.toml's accepted_print
            lists that exact message: the editor accepted it)
  epub      the EPUB builds and passes epubcheck

Versions: a whole number vN is a print revision and matches Lulu's revision N.
A point version vN.M is an improved edition between Lulu revisions (an ebook
fix, a correction not yet sent to Lulu): its EPUBs and web pages are named
vN.M; its print stays revision N's, so a release builds the print PDFs and
covers from the vN tag and names them vN (the PDF is what Lulu has), and print
corrections made since wait for the next whole version, N+1. Its sign-off says
whether its print is still revision N's, page for page as rendered (the tag
message, the catalog).

Two editions, two releases (the editor's decision of 2026-11-17). A book
with a Modern English edition (fgb.py: EPUB["modern"], chapters/modern) is two
release units in one folder, each its own Lulu paperback, signed off and held
back on its own:

  Classic   tags <author>/<book>/vN, as before this change (the old tags and
            books/revisions.json's <author>/<book> keep counting)
  Modern    tags <author>/<book>/modern/vN, its own versions from v1 (and
            point versions vN.M), books/revisions.json id <author>/<book>/modern

Lulu sees the Modern as a book of its own: its vN is the Modern listing's Lulu
revision N, never tied to the Classic's numbers. Its next version comes only
from its own tags and revisions.json entries (a book whose Classic is at v14
signs its first Modern v1); `sign --modern N` names one (Lulu bumps a book a
revision when it is first put on sale, so a first Modern may be v2). A point
version's "print the same as vN, page for page" is checked against that
edition's own last print, so a print change in one edition never asks for a
Lulu revision of the other.

Each sign-off covers its own files and the shared ones. Which edition a file of
the folder belongs to comes from what each build reads (classifier()): the
files each edition starts from (its print and cover files, the files its EPUB
settings name, its chapters folder), and every file of the folder those name in
turn (a Typst #import/#include or image, an HTML src, a CSS url()):

  Modern    read only by the Modern build: chapters/modern/, <book>-modern.typ,
            cover-modern.typ, ebook-front-modern.html; a file read by neither,
            by its name (chapters/modern/..., "-modern", source/modern-*)
  Classic   read only by the Classic build: chapters/typ/, the Classic print
            file, ebook-front.html, the side-by-side pages' files; and source/
            (the TEI, its TCP/ThML source, supplements, witnesses, gap_fixes.py,
            outline.json, review-report.md: what the TEI is built from)
  shared    read by both, or by neither: source/editorial.py (both builds'
            settings), cover.typ (every cover-modern.typ imports it: a change
            to the Classic cover changes the Modern's), stray-notes.typ (both
            print files import it), the CSS, art/, README.md
  RELEASE.toml  its [modern] table is the Modern's, the rest the Classic's
  the TEI   the Classic's, but the Modern EPUB takes its divisions and its
            contents' headings from it: a change to those (tei_outline) holds
            the Modern back too

A change to a shared file holds back both. Comparing a Classic tag made before
this change (when it covered the Modern files too) with now ignores the Modern
files, so a book whose only changes since are the Modern's is done. A release
ships each unit that is done (or carried, built from its own tag) as its own
catalog entry with its own files; a book whose Modern is not signed off ships
its Classic alone. The comparison page (the printed text beside the edition,
from the TEI) belongs to the Classic's entry; the Modern's has its PDF, cover,
EPUB and reader page. The Modern's RELEASE.toml part:

  [modern]
  summary = "..."          # optional: the catalog's sentence or two; without
                           # it the Modern takes the book's own summary (the
                           # editor's wish: the same book, not a jarring change)
  based_on = "v2"          # the Classic version its text follows; if given, a
                           # sign-off of the Classic must exist
  accepted_print = [...]   # as the Classic's, for the Modern's print PDF

Its gates are record ([modern]), clean, print and epub, on its own files and
build; verify and report concern the TEI and are the Classic's. `ready
--modern` records it in books/publishing.toml under ["<author>/<book>/modern"]
(where its Lulu link goes too).

A print volume (a folder with a volume.toml: a paperback made of other books'
editions, fgb.py) is released like a book, with its own RELEASE.toml and signed
tag, but it is print only: its gates are record, clean and print. Its
RELEASE.toml names, as [[book]] entries, the signed version of each book it is
made from (`record` writes them, and brings them up to date when run again); it
can be signed off only when each of those is that book's newest sign-off and the
book is unchanged since, and it is held back, like a changed book, as soon as
one of its books changes after the version it names. Its whole versions are its
own Lulu revisions. A point version of a print volume (0.78.0; the editor,
2026-12-09: Owen on Sin after its books' point sign-offs, "I would like those all
to be point released this time") is allowed only when its print is the same,
page for page, as its last whole version's (the check a book's point version's
sign-off makes, print_differences); a print change needs a whole version, and
`sign --point` refuses it. Its [[book]] entries may name point versions (`record`
writes each book's newest sign-off, version = "v3.1" for the tag
<a>/<b>/v3.1), its tag says what it was made from, and a release takes all its
print PDFs and covers (and their front images) from its vN, named vN: it has no
ebook, so nothing of its own.

A print volume with a -modern print file (fgb.modern_name: owen-on-sin-modern.typ,
which includes its books' chapters/modern, and cover-modern.typ) has a Modern
English edition too, two release units as a book has: the Classic volume
(<author>/<volume>/vN, its Classic print file and cover, made from its books'
Classic sign-offs) and the Modern volume (<author>/<volume>/modern/vN,
books/revisions.json id <author>/<volume>/modern, its -modern files, made from
its books' Modern sign-offs <a>/<b>/modern/vN). Its files are whose as a book's
are (classifier(): cover.typ, which cover-modern.typ imports, and volume.toml are
shared). Its RELEASE.toml's [modern] table has a summary of its own, the
Modern volume's accepted_print, and [[modern.book]] entries that `record`
writes from each book's newest Modern sign-off:

  [modern]
  summary = "..."
  [[modern.book]]
  book = "john-owen/of-temptation"
  version = "v1"           # the tag john-owen/of-temptation/modern/v1

Each volume edition's gates (record, clean, print) build only its own print
files and cover; a change to one of its books' Modern files holds back only
the Modern volume, a Classic change only the Classic. `make` names its files as
a Modern book's (owen-on-sin-v1-modern.pdf, owen-on-sin-v1-cover-modern.pdf).

A print volume that is one book (volume.toml one_book = true: A Surprising Work
of God) is released as a book is, not as a print volume: one ebook, paperback
and site entry per edition, made from its books' texts, signed off once
(<author>/<volume>/vN, and /modern/vN; point versions too). Its books are not
release units of their own: `./fgb release` leaves them out, and record, sign
and ready refuse them. Its RELEASE.toml is a book's, its [[source]] and
[[witness]] entries its books' (`record` writes them from the books' folders
and records, paths from the volume's folder: "../<book>/source/..."), with a
summary and a [modern] table as a book's. Its sign-off covers its books'
folders as well as its own: a change in any of them (to the files of that
edition) holds it back, and its gates run on them all: record (every book's
sources listed, checksums matching), site (its own year and description), clean
(its folder and its books'), report and verify (each book's TEI), print and
epub (its own print files, covers and ebooks). A release's `stable` branch
keeps its books' folders with it.

A print set (volume.toml texts: Gill's Exposition, a paperback set made from
masters that are not books of their own here; fgb.py) is a release unit of its
own: one sign-off for all its volumes, print only (a point version, like a print
volume's, only with the print the same). Its RELEASE.toml lists the masters'
sources as a one-book volume's does (`record` writes them); its sign-off covers
the masters' folders with its own, so a change in one holds it back; its gates
are record, site (its own year and description), clean, report and verify (each
master's TEI) and print. A release's `stable` branch keeps the masters with it.

Signatures are checked against `allowed_signers` at the books repository's
root (ssh-keygen's format), so anyone can check a tag the same way:
  git -c gpg.ssh.allowedSignersFile=allowed_signers tag -v <tag>
"""

import ast
import contextlib
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import coverage
import fgb
import packages
import sources
import printfacts

REPO = fgb.REPO
RECORD = "RELEASE.toml"
SIGNERS = REPO / "allowed_signers"
BRANCH = "stable"
# a book's two release units (Classic, Modern English)
CLASSIC, MODERN = "classic", "modern"
# the files a book's edition is made from, beside the TCP or ThML source
SOURCE_EXTRA = ("*.supplied.xml", "*.witness.xml")


# -- git ---------------------------------------------------------------------

def git(*args, check=True):
    r = subprocess.run(["git", "-C", str(REPO), *map(str, args)],
                       capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {' '.join(map(str, args))}: {r.stderr.strip()}")
    return r


def out(*args):
    return git(*args).stdout.strip()


def commit_time(rev):
    """A commit's time (seconds since 1970): the epoch a build of the book
    as it was there stamps (fgb.Book.epoch), so that commit always builds the
    same bytes, whenever and wherever it is built."""
    return int(out("log", "-1", "--format=%ct", rev))


# -- books and their sign-off ------------------------------------------------

def slug(d):
    """books/<author>/<book> -> <author>/<book>, the tag prefix."""
    return str(d.relative_to(REPO / "books"))


def unit(d, edition=CLASSIC):
    """One edition's tag prefix and books/revisions.json id: <author>/<book>
    for the Classic, <author>/<book>/modern for the Modern English."""
    return slug(d) + ("/modern" if edition == MODERN else "")


def tag_book(tag):
    """<author>/<book>/v3 or <author>/<book>/modern/v1 -> <author>/<book>."""
    return re.sub(r"(/modern)?/v[\d.]+$", "", tag)


def version_key(tag):
    return [int(x) for x in re.findall(r"\d+", tag.rsplit("/v", 1)[-1])]


def book_tags(d, edition=CLASSIC):
    """The sign-off tags of one edition of the book, newest version first."""
    tags = [t for t in out("tag", "-l", f"{unit(d, edition)}/v*").splitlines()
            if re.fullmatch(r"v\d+(\.\d+)*", t.rsplit("/", 1)[-1])]
    return sorted(tags, key=version_key, reverse=True)


def tag_info(tag):
    fmt = "%(objecttype)|%(taggername)|%(taggerdate:short)|%(contents:subject)"
    kind, who, date, subject = out("for-each-ref", f"refs/tags/{tag}",
                                   f"--format={fmt}").split("|", 3)
    body = out("for-each-ref", f"refs/tags/{tag}", "--format=%(contents:body)")
    return {"tag": tag, "annotated": kind == "tag", "signer": who, "date": date,
            "subject": subject, "note": re.sub(r"-----BEGIN.*", "", body,
                                               flags=re.S).strip(),
            "commit": out("rev-list", "-n1", tag),
            "version": tag.rsplit("/", 1)[-1]}


def signature(tag):
    """(ok, what): whether the tag is signed by someone in allowed_signers."""
    if not SIGNERS.exists():
        return False, "no allowed_signers file to check the signature against"
    r = git("-c", f"gpg.ssh.allowedSignersFile={SIGNERS}", "tag", "-v", tag,
            check=False)
    msg = (r.stdout + r.stderr).strip()
    if r.returncode == 0:
        good = next((l for l in msg.splitlines() if l.startswith("Good")), "good signature")
        return True, good
    if "no signature found" in msg:
        return False, "the tag is not signed"
    return False, "signature not verified: " + (msg.splitlines() or ["?"])[-1]


def changed_since(d, rev, edition=None):
    """Files of the book's folder that differ from rev (a tag, a commit),
    committed or not (git-ignored files aside). With an edition, of a book
    that has two, only those that hold that edition back (own_changes)."""
    rel = d.relative_to(REPO)
    files = set(out("diff", "--name-only", rev, "--", rel).splitlines())
    files.update(uncommitted(d))
    files = sorted(f for f in files if f)
    if edition is None or editions(d) == [CLASSIC]:
        return files
    return own_changes(d, edition, rev, files)


def uncommitted(d):
    """Files of the book's folder changed or added and not committed."""
    st = git("status", "--porcelain", "--", d.relative_to(REPO)).stdout
    return [l[3:] for l in st.splitlines() if l]


# -- the two editions: which files are whose ----------------------------------

def has_modern(bk):
    """The book has a Modern English edition (EPUB["modern"], or a volume's)."""
    e = bk.cfg.get("EPUB") or {}
    return bool(e.get("modern") or any(v.get("modern") for v in e.get("volumes", [])))


def volume_has_modern(bk):
    """A print volume has a Modern English edition: a -modern print file
    (fgb.modern_name: <volume>-modern.typ, made from its books' chapters/modern)."""
    return any(fgb.modern_name(f) for f in bk.cfg.get("PRINT") or [bk.dir.name + ".typ"])


def editions(d):
    """A book folder's release units: the Classic, and the Modern English when
    the book has one (or one was signed off). A print volume likewise: its
    Modern when it has a -modern print file (or one was signed off)."""
    bk = fgb.Book(d)
    has = volume_has_modern(bk) if bk.volume is not None else has_modern(bk)
    return [CLASSIC, MODERN] if has or book_tags(d, MODERN) else [CLASSIC]


def whole_books(d):
    """The folders of a one-book volume's books (volume.toml one_book: one
    release unit with them), [] for any other folder."""
    if not (d / fgb.VOLUME).exists():
        return []
    bk = fgb.Book(d)
    return bk.members() if bk.one_book else []


def set_texts(d):
    """The folders of a print set's masters (volume.toml texts), [] for any
    other folder."""
    return fgb.Book(d).texts() if (d / fgb.VOLUME).exists() else []


def held_with(d):
    """The folders released with one: a one-book volume's books, a print set's
    masters."""
    return whole_books(d) + set_texts(d)


def whole_of(d):
    """The one-book volume a book belongs to (its folder), or None: such a
    book is released only as part of it."""
    for v in fgb.volumes():
        if d.resolve() in [m.resolve() for m in whole_books(v)]:
            return v
    return None


def not_part_of_whole(d):
    """Exit when d is a book of a one-book volume (not released on its own)."""
    v = whole_of(d)
    if v is not None:
        sys.exit(f"{slug(d)} is part of {slug(v)}, one book (one_book in its "
                 f"{fgb.VOLUME}): it is released and signed off only as part of it "
                 f"(./fgb release ... {slug(v)})")


def unit_folders(s):
    """The folders one release unit covers: its own, and a one-book volume's
    books' or a print set's masters'."""
    return [s["dir"]] + held_with(s["dir"])


def unit_changed_since(s, rev):
    """changed_since over every folder of the unit (its edition's files)."""
    return [f for d in unit_folders(s) for f in changed_since(d, rev, s["build"])]


def unit_dirty(s):
    """Uncommitted files of the unit's folders that hold its edition back."""
    dirty = []
    for d in unit_folders(s):
        x = uncommitted(d)
        if s.get("build") and x:
            x = own_changes(d, s["edition"], None, x) if editions(d) != [CLASSIC] or \
                d == s["dir"] else x
        dirty += x
    return dirty


def edition_title(bk, edition):
    if edition != MODERN:
        return bk.title
    m = ((bk.volume or {}).get("modern") if bk.volume is not None
         else (bk.cfg.get("EPUB") or {}).get("modern")) or {}
    return m.get("title") or f"{bk.title} (Modern English)"


# the paths a print, cover or ebook file names, by its kind: a Typst string
# ("cover.typ", "art/plate.jpg"), an HTML src or href, a CSS url(); comments
# (a Typst // line or tail, an HTML <!-- -->) are left out first
REFERENCES = {
    ".typ": (re.compile(r"(?m)(^|\s)//.*$"), re.compile(r'"([^"\n]{1,200}?\.[A-Za-z0-9]{1,5})"')),
    ".html": (re.compile(r"<!--.*?-->", re.S), re.compile(r'(?:src|href)="([^"]+)"')),
    ".css": (re.compile(r"/\*.*?\*/", re.S), re.compile(r"url\(\s*['\"]?([^'\")]+)")),
}
REFERENCES[".xhtml"] = REFERENCES[".html"]
# the settings of an EPUB entry that name files of the book
EPUB_FILES = ("front", "cover", "css", "before", "after", "chapters")


def references(p, d):
    """The files of the book folder d that the file p names (a Typst #import,
    #include or image, an HTML src, a CSS url())."""
    if p.suffix not in REFERENCES:
        return []
    comment, path = REFERENCES[p.suffix]
    text = comment.sub(" ", p.read_text(encoding="utf-8", errors="replace"))
    found = []
    for m in path.finditer(text):
        try:
            q = (p.parent / m.group(1)).resolve()
            if q.is_file() and q.is_relative_to(d):
                found.append(q)
        except (OSError, ValueError):
            continue
    return found


def reads(d, start):
    """Every file of the book folder that a build starting from `start` (paths
    in the folder; a folder stands for all its files) reads, as paths in the
    folder: the files themselves and whatever they name, in turn."""
    d = d.resolve()
    todo = []
    for f in start:
        p = (d / f).resolve()
        todo += sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]
    seen = set()
    while todo:
        p = todo.pop()
        if p in seen or not p.is_file() or not p.is_relative_to(d):
            continue
        seen.add(p)
        todo += references(p, d)
    return {p.relative_to(d).as_posix() for p in seen}


def edition_inputs(bk):
    """(classic, modern): the files each edition's build starts from: its print
    and cover files, the files its EPUB settings name (fgb.build_epub's), its
    chapters (and the Classic's side-by-side pages)."""
    e = bk.cfg.get("EPUB") or {}
    base = {k: x for k, x in e.items() if k not in ("modern", "volumes")}
    if e.get("volumes"):
        classic = [{**base, **{k: x for k, x in v.items() if k != "modern"}}
                   for v in e["volumes"]]
        modern = [{**c, **v["modern"]} for c, v in zip(classic, e["volumes"])
                  if v.get("modern")]
    else:
        classic = [base]
        modern = [{**base, **e["modern"]}] if e.get("modern") else []
    named = lambda cfgs: [f for c in cfgs for k in EPUB_FILES
                          for f in ([c[k]] if isinstance(c.get(k), str) else c.get(k) or [])]
    files = (bk.cfg.get("PRINT") or [bk.dir.name + ".typ"]) + \
        (bk.cfg.get("COVERS") or sorted(p.name for p in bk.dir.glob("cover*.typ")))
    side = bk.cfg.get("SIDE_BY_SIDE", {})
    return ([f for f in files if not fgb.modern_name(f)] + named(classic) + ["chapters/typ"]
            + side.get("before", []) + side.get("after", []),
            [f for f in files if fgb.modern_name(f)] + named(modern) + ["chapters/modern"])


def classifier(d, bk=None):
    """which(path in the folder): the edition a file belongs to, CLASSIC or
    MODERN for a file only that edition's build reads, None for a shared one
    (both read it, or neither). A file neither build reads (or one gone) goes
    by its name: chapters/modern/ and "-modern" names the Modern's,
    chapters/typ/ and source/ (what the TEI is built from) the Classic's.
    editorial.py and RELEASE.toml are shared (own_changes looks into the
    record)."""
    c_in, m_in = edition_inputs(bk or fgb.Book(d))
    c, m = reads(d, c_in), reads(d, m_in)

    def which(rel):
        if rel in (RECORD, "source/editorial.py"):
            return None
        if rel in m or rel in c:
            return None if rel in m and rel in c else MODERN if rel in m else CLASSIC
        if rel.startswith("chapters/modern/") or \
                re.search(r"(^|[-_])modern([-_.]|$)", rel.rsplit("/", 1)[-1]):
            return MODERN
        if rel.startswith(("chapters/typ/", "source/")):
            return CLASSIC
        return None
    return which


def blob(rev, path):
    """A file's bytes at rev (None: not there); rev None: as it is on disk."""
    if rev is None:
        p = REPO / path
        return p.read_bytes() if p.is_file() else None
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def record_part(data, edition):
    """One edition's part of a RELEASE.toml: [modern] for the Modern, the rest
    for the Classic (an unreadable record as its bytes: it differs)."""
    if data is None:
        return None
    try:
        rec = tomllib.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return data
    return rec.get("modern") if edition == MODERN else \
        {k: v for k, v in rec.items() if k != "modern"}


def tei_outline(data):
    """A TEI's divisions and headings, in order: what the Modern EPUB takes
    from it (tei_epub.py --chapters: its pages and its contents)."""
    from lxml import etree
    try:
        root = etree.fromstring(data)
    except etree.XMLSyntaxError:
        return data
    found = []
    for el in root.iter(etree.Element):
        name = etree.QName(el).localname
        if name in ("div", "head") or (name == "label" and el.get("type") == "head"):
            found.append((name, el.get("type"), el.get("n"),
                          el.get("{http://www.w3.org/XML/1998/namespace}id"),
                          "" if name == "div" else " ".join("".join(el.itertext()).split())))
    return found


def own_changes(d, edition, rev, files):
    """Of files changed in the book's folder since rev (repository paths; rev
    None: uncommitted ones), those that hold this edition back: its own and
    the shared ones. RELEASE.toml counts for an edition when its part changed;
    the TEI, the Classic's, for the Modern too when its divisions or headings
    changed."""
    bk = fgb.Book(d)
    which = classifier(d, bk)
    base = d.relative_to(REPO).as_posix() + "/"
    tei = bk.tei.relative_to(d).as_posix()
    kept = []
    for f in files:
        rel = f[len(base):] if f.startswith(base) else f
        if rel == RECORD and rev is not None:
            hit = record_part(blob(rev, f), edition) != record_part(blob(None, f), edition)
        elif rel == tei and edition == MODERN:
            hit = rev is None or tei_outline(blob(rev, f) or b"") != \
                tei_outline(blob(None, f) or b"")
        else:
            hit = which(rel) in (None, edition)
        if hit:
            kept.append(f)
    return kept


def volume_books(rec, edition=CLASSIC):
    """The [[book]] entries of one edition of a print volume's RELEASE.toml:
    the Classic's at the top level, the Modern's in its [modern] table
    ([[modern.book]])."""
    part = modern_record(rec) if edition == MODERN else (rec or {})
    books = part.get("book", [])
    return [x for x in books if isinstance(x, dict)] if isinstance(books, list) else []


def made_from(s):
    """A print volume's books as its RELEASE.toml names them, for one of its
    editions: per book its sign-off tag there (the book's Classic tag
    <a>/<b>/vN for the Classic volume, its Modern tag <a>/<b>/modern/vN for the
    Modern), whether that tag exists, and that edition's files of the book
    changed since it (committed or not)."""
    edition = s.get("edition", CLASSIC)
    out_ = []
    for x in volume_books(s["record"], edition):
        b, v = x.get("book", ""), x.get("version", "")
        tag = f"{b}{'/modern' if edition == MODERN else ''}/{v}"
        exists = bool(b and v) and git("rev-parse", "-q", "--verify", f"refs/tags/{tag}",
                                       check=False).returncode == 0
        d = REPO / "books" / b
        # each volume prints one edition of its books: the other's files don't count
        out_.append({"book": b, "version": v, "tag": tag, "exists": exists,
                     "edition": edition,
                     "changed": changed_since(d, tag, edition)
                     if exists and d.is_dir() else []})
    return out_


def state(d, edition=CLASSIC):
    """Where one edition of a book stands: its record, its latest sign-off and
    whether that still holds. A print volume's sign-off also holds only while
    the books it is made from are as its record names them."""
    eds = editions(d)
    s = {"dir": d, "slug": slug(d), "edition": edition, "unit": unit(d, edition),
         "name": slug(d) + (" (Modern)" if edition == MODERN else ""),
         # what to build for this edition: its files only, for a book with two
         "build": edition if len(eds) > 1 else None,
         "record": None, "problems": [], "done": False,
         "volume": (d / fgb.VOLUME).exists()}
    # a print volume that is one book: released as a book, its books' folders with it
    s["one_book"] = bool(whole_books(d))
    # a print set: masters of its own, not other books' editions
    s["set"] = bool(set_texts(d))
    rec = d / RECORD
    if rec.exists():
        try:
            s["record"] = tomllib.loads(rec.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as e:
            s["problems"].append(f"{RECORD}: {e}")
    if s["volume"] and not s["one_book"] and not s["set"]:
        s["made_from"] = made_from(s)
    tags = book_tags(d, edition)
    s["tags"] = tags
    if not tags:
        return s
    t = s["tag"] = tag_info(tags[0])
    if not t["annotated"]:
        s["problems"].append(f"{tags[0]} is a lightweight tag; a sign-off is a signed tag")
    s["signed"], s["signature"] = signature(tags[0])
    if git("merge-base", "--is-ancestor", t["commit"], "HEAD", check=False).returncode:
        s["problems"].append(f"{tags[0]} is not in this branch's history")
    s["changed"] = unit_changed_since(s, tags[0])
    if s.get("made_from") is not None:
        # a book of the volume changed since the version it was made from: the
        # volume as signed off is no longer what its books would make now.
        # (Its record is the one at HEAD; a changed record changes the folder.)
        for m in s["made_from"]:
            s["changed"] += m["changed"]
            if not m["exists"]:
                s["problems"].append(f"{RECORD}: no sign-off {m['tag']}")
    # done: signed off by an allowed signer and unchanged since; a sign-off
    # that holds but whose signature is not verified is only taken by --trial
    s["holds"] = not s["changed"] and not s["problems"]
    s["done"] = s["holds"] and s["signed"]
    return s


# -- the gates ----------------------------------------------------------------

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def gate_record(s, trial=False):
    rec = s["record"]
    if rec is None:
        return [f"no {RECORD} (./fgb release record {s['slug']})"]
    if s.get("volume") and not s.get("one_book") and not s.get("set"):
        return gate_volume_record(s, trial)
    whole = s.get("one_book") or s.get("set")
    bad = list(fgb.volume_problems(s["dir"])) if whole else []
    if s.get("edition") == MODERN:
        return bad + gate_modern_record(s)
    srcs = rec.get("source", [])
    if not srcs:
        bad.append(f"{RECORD} lists no [[source]]")
    for x in srcs:
        p = s["dir"] / x.get("file", "")
        if not x.get("file") or not p.is_file():
            bad.append(f"source {x.get('file')!r} is not in the book's folder")
        elif x.get("sha256") != sha256(p):
            bad.append(f"{x['file']}: checksum differs from {RECORD}")
        if not x.get("description"):
            bad.append(f"{x.get('file')}: no description in {RECORD}")
    if whole:
        # each of its books' (or masters') sources, as their folders hold them
        if not rec.get("summary"):
            bad.append(f"no summary in {RECORD}")
        listed = {(s["dir"] / x.get("file", "")).resolve() for x in srcs}
        for m in held_with(s["dir"]):
            for f in source_files(fgb.Book(m)):
                if f.resolve() not in listed:
                    bad.append(f"{slug(m)}: its source {f.relative_to(m).as_posix()} is "
                               f"not in {RECORD} (./fgb release record {s['slug']})")
    return bad


def modern_record(rec):
    """A RELEASE.toml's [modern] table ({} when it has none)."""
    m = (rec or {}).get("modern")
    return m if isinstance(m, dict) else {}


def gate_modern_record(s):
    """The Modern English edition's part of RELEASE.toml, its [modern] table:
    based_on, the Classic version its text follows, if given, a sign-off of the
    Classic; a summary of its own only if it should differ from the book's."""
    m = s["record"].get("modern")
    if not isinstance(m, dict):
        return [f"no [modern] table in {RECORD} (./fgb release record {s['slug']} adds one)"]
    bad = []
    v = m.get("based_on")
    if v and git("rev-parse", "-q", "--verify", f"refs/tags/{s['slug']}/{v}",
                 check=False).returncode:
        bad.append(f"{RECORD} [modern] based_on: no sign-off {s['slug']}/{v}")
    return bad


def gate_volume_record(s, trial=False):
    """A print volume's record: the books of its volume.toml, in order, each at
    a version that is that book's newest sign-off, unchanged since and (but
    for a trial) signed by an allowed signer; its print files include nothing
    of any other book. The Modern volume's: its [modern] table, with a summary
    of its own and its books at their newest Modern sign-offs."""
    bk = fgb.Book(s["dir"])
    edition = s.get("edition", CLASSIC)
    bad = list(fgb.volume_problems(s["dir"]))
    if edition == MODERN:
        if not isinstance(s["record"].get("modern"), dict):
            return bad + [f"no [modern] table in {RECORD} (./fgb release record "
                          f"{s['slug']} adds one)"]
        if not modern_record(s["record"]).get("summary"):
            bad.append(f"no summary in {RECORD} [modern]")
    elif not s["record"].get("summary"):
        bad.append(f"no summary in {RECORD}")
    named = [m["book"] for m in s["made_from"]]
    if named != bk.parts():
        bad.append(f"{RECORD} names {', '.join(named) or 'no book'}; {fgb.VOLUME} has "
                   f"{', '.join(bk.parts())} (./fgb release record {s['slug']})")
    for m in s["made_from"]:
        if not m["exists"]:
            what = f"no sign-off {m['tag']}" if m["version"] or edition != MODERN else \
                "its Modern English edition is not signed off"
            bad.append(f"{m['book']}: {what} (./fgb release record "
                       f"{s['slug']} names each book's newest)")
            continue
        b = state(REPO / "books" / m["book"], edition)
        if b["tags"][0] != m["tag"]:
            bad.append(f"{m['book']}: made from {m['version']}, but its newest sign-off "
                       f"is {b['tag']['version']} (./fgb release record {s['slug']})")
        elif m["changed"]:
            bad.append(f"{m['book']}: {len(m['changed'])} file(s) changed since "
                       f"{m['version']}; sign it off again first")
        elif not (b["done"] or (trial and b["holds"])):
            bad.append(f"{m['book']} {m['version']}: " +
                       ("; ".join(b["problems"]) or b["signature"]))
    return bad


# what books.freely.giving needs of each edition in books/publishing.toml, so its sync can build
# the book's page from our data alone (the site owner, 2026-11-26; the editor, 2026-11-29: "make
# sure that info makes it in every time"). A Modern English edition takes its book's unless its
# own table gives them. The site uses them only for a book new to it, so they are needed before
# the edition's first release, not after.
SITE_KEYS = ("year", "description", "tags", "volume_descriptions")


def site_meta(unit, pub):
    """The publishing.toml entry for a release unit, a Modern English edition's
    filled from its book's for the site keys it does not give."""
    p = dict(pub.get(unit, {}))
    if unit.endswith("/" + MODERN):
        base = pub.get(unit[:-len("/" + MODERN)], {})
        p = {**{k: v for k, v in base.items() if k in SITE_KEYS}, **p}
    return p


def site_volumes(d, edition):
    """The highest volume number an edition has (a print set's print files; its EPUB volumes; for the Modern,
    those with a modern edition, which may come a few at a time), or 0 for a
    book in one volume."""
    if set_texts(d):
        return len(fgb.Book(d).cfg.get("PRINT") or [d])
    vols = fgb.Book(d).cfg.get("EPUB", {}).get("volumes") or []
    return max([i + 1 for i, v in enumerate(vols) if edition != MODERN or v.get("modern")],
               default=0)


def gate_site(s):
    """The site data in books/publishing.toml: a year (a whole number: the date
    signed in the book, else its first printing) and a description for readers;
    volume_descriptions, if given, one for each volume up to the edition's highest
    (a Modern English edition takes its book's, numbered alike). A print volume is listed on
    the site through its books, so it needs none of its own."""
    if s.get("volume") and not s.get("one_book") and not s.get("set"):
        return []
    pub = tomllib.loads(PUBLISHING.read_text(encoding="utf-8")) if PUBLISHING.exists() else {}
    p, where = site_meta(s["unit"], pub), f'books/publishing.toml ["{s["unit"]}"]'
    bad = []
    if not isinstance(p.get("year"), int) or isinstance(p.get("year"), bool):
        bad.append(f"no year in {where} (the date signed in the book, else its first printing)")
    if not isinstance(p.get("description"), str) or not p["description"].strip():
        bad.append(f"no description in {where} (a sentence or two for readers)")
    if "tags" in p and not (isinstance(p["tags"], list) and p["tags"]
                            and all(isinstance(t, str) and t for t in p["tags"])):
        bad.append(f"tags in {where}: a list of words, or leave it out")
    vd = p.get("volume_descriptions")
    if vd is not None:
        n = site_volumes(s["dir"], s["edition"])
        if not (isinstance(vd, list) and all(isinstance(x, str) and x.strip() for x in vd)):
            bad.append(f"volume_descriptions in {where}: one description per volume")
        elif len(vd) < n:
            bad.append(f"volume_descriptions in {where}: {len(vd)} given, the edition "
                       f"has volume {n}")
    return bad


def gate_report(d):
    report = d / "source" / "review-report.md"
    entries, _counts = fgb.report_entries(report)
    left = entries.get("not applied", []) + entries.get("unresolved", [])
    return [f"review-report.md: {len(left)} edit(s) not applied or unresolved"] if left else []


def gate_verify(d):
    r = subprocess.run([fgb.PY, str(fgb.HERE / "verify.py"), str(d)],
                       capture_output=True, text=True)
    if r.returncode == 0:
        return []
    failed = [l for l in r.stdout.splitlines() if l.startswith("[")
              and (l.endswith("False") or "FAILED" in l or "differs" in l)]
    return ["verify.py failed: " + ("; ".join(failed) or (r.stdout + r.stderr)[-300:])]


def gate_builds(bk, outdir, edition=None):
    """Build the print PDFs, covers and EPUB(s) into outdir, of one edition
    or (None) both. (files, problems)"""
    problems, files = [], []
    try:
        files += fgb.build_pdf(bk, outdir, covers=True, problems=problems, edition=edition)
    except SystemExit as e:
        return files, [f"print build failed: {e}"]
    try:
        files += fgb.build_epub(bk, outdir, edition=edition)
    except SystemExit as e:
        return files, problems + [f"EPUB build failed: {e}"]
    return files, problems


def run_gates(s, outdir, log=print, trial=False, epoch=None, verify=True, build=True):
    """Every gate on one edition of a book; (built files, {gate: [problems]}).
    A print volume's: record, clean and print (it has no TEI or ebook of its
    own), each of its editions on its own print files. A Modern English edition's: record, clean, print and epub, on its
    own files and build (verify and report are the TEI's: the Classic's).
    epoch: the time the builds stamp (the commit's, commit_time), or None.
    verify=False skips verify.py (make: sign ran it on the same commit;
    make --full-gates runs it again); build=False builds nothing (make: an
    edition whose downloads are frozen), so no print or epub gate."""
    d = s["dir"]
    bk = fgb.Book(d)
    bk.epoch = epoch
    modern = s.get("edition") == MODERN
    res = {"record": gate_record(s, trial), "site": gate_site(s), "clean": []}
    # the TEIs: the book's, or a one-book volume's books', or a print set's masters'
    texts = held_with(d) if s.get("volume") else [d]
    who = (lambda t: f"{slug(t)}: ") if s.get("volume") else (lambda t: "")

    def verified():
        # each in a process of its own: a set has dozens
        with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
            return [who(t) + p for t, ps in zip(texts, ex.map(gate_verify, texts))
                    for p in ps] + bk.made()
    if texts and not modern:
        res["report"] = [who(t) + p for t in texts for p in gate_report(t)]
    dirty = unit_dirty(s)
    if dirty:
        res["clean"] = [f"uncommitted: {', '.join(dirty[:5])}" +
                        (f" and {len(dirty) - 5} more" if len(dirty) > 5 else "")]
    if not build:
        if verify and texts and not modern:
            log("  verify.py ...")
            res["verify"] = verified()
        return [], res
    if s.get("volume") and not s.get("one_book"):
        if verify and texts and not modern:
            log("  verify.py ...")
            res["verify"] = verified()
        log("  building ...")
        problems = []
        try:
            files = fgb.build_pdf(bk, outdir, covers=True, problems=problems,
                                  edition=s.get("build"))
        except SystemExit as e:
            files, problems = [], [f"print build failed: {e}"]
        rec = s["record"] or {}
        accepted = set((modern_record(rec) if modern else rec).get("accepted_print", []))
        res["_accepted"] = [p for p in problems if p in accepted and " footnote " in p]
        res["print"] = [p for p in problems if p not in res["_accepted"]]
        return files, res
    if verify and not modern:
        log("  verify.py ...")
        res["verify"] = verified()
    log("  building ...")
    files, built = gate_builds(bk, outdir, s.get("build"))
    res["print"] = [p for p in built if "EPUB" not in p]
    # footnotes set a page from their marker (a Typst limitation, not a Lulu
    # rule) that the editor has accepted, each by its message, in RELEASE.toml
    # ("accepted_print"); any other, or a new one, still fails the gate
    rec = s["record"] or {}
    accepted = set((modern_record(rec) if modern else rec).get("accepted_print", []))
    res["_accepted"] = [p for p in res["print"] if p in accepted and " footnote " in p]
    res["print"] = [p for p in res["print"] if p not in res["_accepted"]]
    res["epub"] = [p for p in built if "EPUB" in p]
    return files, res


def show_gates(res):
    for gate, problems in res.items():
        if gate.startswith("_"):
            continue
        extra = (f" ({len(res['_accepted'])} stray footnote(s) accepted in {RECORD})"
                 if gate == "print" and res.get("_accepted") else "")
        print(f"    {'ok  ' if not problems else 'FAIL'} {gate}{extra}")
        for p in problems:
            print(f"           {p}")


# -- commands -------------------------------------------------------------------

def candidates():
    """Every book with a record or a sign-off, but the books of a one-book
    volume (released only as part of it)."""
    parts = {m.resolve() for v in fgb.volumes() for m in whole_books(v)}
    return [d for d in fgb.book_dirs() if d.resolve() not in parts and
            ((d / RECORD).exists() or book_tags(d) or book_tags(d, MODERN))]


def units():
    """Every release unit: each candidate book's Classic, and its Modern."""
    return [state(d, ed) for d in candidates() for ed in editions(d)]


PUBLISHING = REPO / "books" / "publishing.toml"


def ready_of(s):
    """{"date", "commit"} when the editor has called this edition ready to
    sign (books/publishing.toml, under its unit: <author>/<book>[/modern])."""
    if not PUBLISHING.exists():
        return None
    r = tomllib.loads(PUBLISHING.read_text(encoding="utf-8")).get(s["unit"], {}).get("ready")
    return r if isinstance(r, dict) and r.get("commit") else None


def ready_note(s):
    r = ready_of(s)
    if not r:
        return ""
    same = not unit_changed_since(s, r["commit"])
    return (f"; ready to sign since {r['date']} ({r['commit']})" if same else
            f"; called ready {r['date']} ({r['commit']}), but changed since")


def edition_of(a, d):
    """The edition a command names: --modern, for a book that has one."""
    if not getattr(a, "modern", False):
        return CLASSIC
    if MODERN not in editions(d):
        sys.exit(f"{slug(d)} has no Modern English edition " +
                 ("(a -modern print file in volume.toml's print)" if (d / fgb.VOLUME).exists()
                  else "(EPUB[\"modern\"] in editorial.py)"))
    return MODERN


def cmd_ready(a):
    """Record (or with --clear take back) the editor's "ready to sign"."""
    d = fgb.find_book(a.book, volumes_too=True)
    if (d / fgb.VOLUME).exists() and not whole_books(d):
        sys.exit(f"{slug(d)} is a print volume: ready is for books (and one-book volumes)")
    not_part_of_whole(d)
    s = state(d, edition_of(a, d))
    key = s["unit"]
    dirty = unit_dirty(s)
    if not a.clear and dirty:
        sys.exit(f"{key}: uncommitted changes in its folder; commit them first, so "
                 "\"ready\" names the book as it stands")
    head = f'["{key}"]'
    lines = PUBLISHING.read_text(encoding="utf-8").split("\n") if PUBLISHING.exists() else []
    if head not in lines:
        if a.clear:
            print(f"{key}: not marked ready")
            return 0
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", head]
    i = lines.index(head) + 1
    while i < len(lines) and not lines[i].startswith("["):
        if lines[i].startswith("ready ="):
            del lines[i]
            continue
        i += 1
    if not a.clear:
        commit = git("rev-parse", "--short", "HEAD").stdout.strip()
        lines.insert(lines.index(head) + 1, f'ready = {{ date = "{datetime.date.today()}", '
                     f'commit = "{commit}" }}')
    PUBLISHING.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
    print(f"{key}: " + ("no longer marked ready" if a.clear else
                        f"ready to sign, as it stands at {commit}") +
          f" ({PUBLISHING.relative_to(REPO)}; commit it)")
    return 0


# -- locked editions ----------------------------------------------------------
# The editor locks an edition once it is printed (2026-12-10): no edits to it
# until enough fixes have accrued to be worth a reprint. Found fixes wait in
# books/pending-edits/<author>--<book>.toml ([[edit]] entries, each naming its
# edition), outside the book folders; at unlock they are applied in one PR and
# the editor signs a whole version. A locked edition is ready for audio (its
# wording will not change), so export marks it audioReady.

def publishing_entry(s):
    if not PUBLISHING.exists():
        return {}
    return tomllib.loads(PUBLISHING.read_text(encoding="utf-8")).get(s["unit"], {})


def lock_of(s):
    """{"date", "reason"} when the editor has locked this edition."""
    p = publishing_entry(s)
    if not p.get("locked"):
        return None
    return {"date": str(p["locked"]), "reason": p.get("locked_reason", "")}


def pending_file(s):
    return REPO / "books" / "pending-edits" / (s["slug"].replace("/", "--") + ".toml")


def pending_edits(s):
    """The edition's entries in its book's pending-edits file (an entry with
    no edition is the Classic's)."""
    f = pending_file(s)
    if not f.exists():
        return []
    try:
        data = tomllib.loads(f.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        sys.exit(f"{f.relative_to(REPO)}: {e}")
    return [e for e in data.get("edit", []) if e.get("edition", CLASSIC) == s["edition"]]


def lock_note(s, lock=None):
    lock = lock or lock_of(s)
    n = len(pending_edits(s))
    return f"locked since {lock['date']} ({n} pending edit{'' if n == 1 else 's'})"


def set_unit_keys(key, drop, add):
    """In books/publishing.toml's table for the unit `key`: remove the lines
    setting the keys in `drop`, then put the lines `add` at the table's head
    (the table made when it is missing and `add` has lines). True if the
    table exists afterwards."""
    head = f'["{key}"]'
    lines = PUBLISHING.read_text(encoding="utf-8").split("\n") if PUBLISHING.exists() else []
    if head not in lines:
        if not add:
            return False
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", head]
    i = lines.index(head) + 1
    while i < len(lines) and not lines[i].startswith("["):
        if re.match(r"(%s)\s*=" % "|".join(map(re.escape, drop)), lines[i]):
            del lines[i]
            continue
        i += 1
    at = lines.index(head) + 1
    lines[at:at] = add
    PUBLISHING.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
    return True


def cmd_lock(a):
    """lock / unlock: the editor's "no more edits to this edition until a
    reprint" (books/publishing.toml's locked and locked_reason)."""
    d = fgb.find_book(a.book, volumes_too=True)
    not_part_of_whole(d)
    s = state(d, edition_of(a, d))
    key = s["unit"]
    was = lock_of(s)
    if a.action == "unlock":
        if not was:
            print(f"{key}: not locked")
            return 0
        set_unit_keys(key, ("locked", "locked_reason"), [])
        n = len(pending_edits(s))
        print(f"{key}: unlocked (locked since {was['date']}); {n} pending "
              f"edit{'' if n == 1 else 's'} in {pending_file(s).relative_to(REPO)} to apply "
              f"in one PR, then a whole version: ./fgb release sign {s['slug']}"
              f"{' --modern' if s['edition'] == MODERN else ''} "
              f"({PUBLISHING.relative_to(REPO)}; commit it)")
        return 0
    if not s.get("tags"):
        sys.exit(f"{key}: never signed off; only a signed edition can be locked")
    if not a.reason:
        sys.exit("lock: give --reason (what was printed, e.g. \"printed: Lulu revision 2\")")
    if was:
        sys.exit(f"{key}: locked already, since {was['date']} ({was['reason']})")
    set_unit_keys(key, ("locked", "locked_reason"),
                  [f'locked = "{datetime.date.today()}"',
                   f"locked_reason = {json.dumps(a.reason, ensure_ascii=False)}"])
    t = s["tag"]
    print(f"{key}: locked at {t['version']}" +
          ("" if s["holds"] else f" (its last sign-off; {len(s.get('changed', []))} file(s) "
           "changed since, which no release carries while it is locked)") +
          f"; fixes found now go in {pending_file(s).relative_to(REPO)}; ready for audio "
          f"({PUBLISHING.relative_to(REPO)}; commit it)")
    return 0


def cmd_status(a):
    books = candidates()
    if not books:
        print(f"no book has a {RECORD} or a sign-off tag yet "
              "(./fgb release record BOOK to start one)")
        return 0
    gh = os.environ.get("GITHUB_ACTIONS") == "true"
    for s in (state(d, ed) for d in books for ed in editions(d)):
        t = s.get("tag")
        if s["done"]:
            what = f"done      {t['version']}, signed off {t['date']} by {t['signer']}"
        elif t and s["holds"]:
            what = f"held back {t['version']} signed off {t['date']}, but {s['signature']}"
        elif t and s["changed"]:
            what = (f"held back {t['version']} signed off {t['date']}, but "
                    f"{len(s['changed'])} file(s) changed since")
        elif t:
            what = f"held back {t['version']}: " + "; ".join(s["problems"])
        else:
            what = "not signed off"
        lock = lock_of(s)
        if lock:
            what += f"; {lock_note(s, lock)}"
        elif not s["done"]:
            what += ready_note(s)
        print(f"  {s['name']:58} {what}")
        for m in s.get("made_from", []):
            print(f"      made from {m['book']} "
                  f"{'Modern ' if m['edition'] == MODERN else ''}{m['version'] or '?'}" +
                  (f": {len(m['changed'])} file(s) changed since" if m["changed"] else
                   "" if m["exists"] else ": no such sign-off"))
        for f in s.get("changed", [])[:8]:
            print(f"      changed: {f}")
        if gh and lock and s.get("changed"):
            print(f"::warning::{s['name']} is locked since {lock['date']} "
                  f"({lock['reason']}): no edits to it until a reprint; put fixes in "
                  f"{pending_file(s).relative_to(REPO)} instead")
        elif gh and t and s.get("changed"):
            print(f"::warning::{s['name']} changed since its sign-off "
                  f"({t['tag']}); the next release carries its signed version until it "
                  "is signed off again")
        bad = gate_record(s) + gate_site(s)
        for p in bad:
            print(f"      {p}")
        if gh and gate_site(s):
            print(f"::warning::{s['name']}: site data missing in books/publishing.toml "
                  "(year, description); it cannot be signed off or released without it")
        if a.check:
            with tempfile.TemporaryDirectory(prefix="fgb-release-") as tmp:
                _files, res = run_gates(s, Path(tmp), log=lambda *_: None)
            show_gates(res)
    return 0


SET_SOURCES = "# The transcriptions this set is made from"
VOLUME_BOOKS = "# The signed versions of the books this volume is made from"
# the Modern English volume's part of its record: its [modern] table (kept as
# edited), then its books' Modern versions, which `record` writes again
VOLUME_MODERN = "# The Modern English edition of this volume"
VOLUME_MODERN_BOOKS = "# The signed Modern English versions of the books it is made from"


def volume_modern_head(d):
    """The start of a print volume's [modern] table, as `record` first writes it."""
    return "\n".join([
        VOLUME_MODERN + ": a paperback of its own, made from the",
        "# books' Modern English editions (its -modern print file), signed off on its own",
        f"# ({unit(d, MODERN)}/vN: ./fgb release sign {slug(d)} --modern), with its",
        "# own Lulu revisions. A change to this table holds back only it.",
        "[modern]",
        "# One or two sentences for the release catalog: the Modern English volume, its books.",
        'summary = ""',
        "# Stray footnotes in its print PDF the editor accepts, each by its message:",
        "# accepted_print = []",
        "", ""])


def volume_book_lines(d, edition, before, label=""):
    """One edition's [[book]] (or [[modern.book]]) entries of a print volume's
    record: each book at its newest sign-off of that edition; says each."""
    bk = fgb.Book(d)
    q = lambda v: json.dumps(v, ensure_ascii=False)
    table = "[[modern.book]]" if edition == MODERN else "[[book]]"
    lines = []
    for b in bk.parts():
        tags = book_tags(REPO / "books" / b, edition)
        v = tags[0].rsplit("/", 1)[-1] if tags else ""
        lines += [table, f"book = {q(b)}", f"version = {q(v)}", ""]
        s = state(REPO / "books" / b, edition)
        was = f" (was {before[b]})" if before.get(b, v) != v else ""
        print(f"  {label}{b}: {v or 'not signed off'}{was}" +
              ("" if not tags else
               f"; but {len(s['changed'])} file(s) changed since: sign it off again, "
               "then record again" if s["changed"] else ""))
    return lines


def record_volume(d):
    """A print volume's RELEASE.toml: written, or its [[book]] entries brought
    up to date (each book's newest sign-off), the rest kept as edited. A
    volume with a Modern English edition also gets a [modern] table, its
    [[modern.book]] entries each book's newest Modern sign-off (the table's
    head, above them, kept as edited)."""
    bk = fgb.Book(d)
    path = d / RECORD
    modern = MODERN in editions(d)
    modern_head, before_m = None, {}
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if VOLUME_BOOKS not in text:
            sys.exit(f"{path.relative_to(REPO)}: no \"{VOLUME_BOOKS}\" line to write the "
                     "books' versions after; edit it by hand")
        rec = tomllib.loads(text)
        head = text[:text.index(VOLUME_BOOKS)]
        rest = text[text.index(VOLUME_BOOKS):]
        before = {m["book"]: m["version"] for m in made_from({"record": rec})}
        if VOLUME_MODERN in rest:
            if VOLUME_MODERN_BOOKS not in rest:
                sys.exit(f"{path.relative_to(REPO)}: no \"{VOLUME_MODERN_BOOKS}\" line to "
                         "write the books' Modern versions after; edit it by hand")
            modern = True
            modern_head = rest[rest.index(VOLUME_MODERN):rest.index(VOLUME_MODERN_BOOKS)]
            before_m = {m["book"]: m["version"]
                        for m in made_from({"record": rec, "edition": MODERN})}
        elif "modern" in rec:
            sys.exit(f"{path.relative_to(REPO)}: a [modern] table without the "
                     f"\"{VOLUME_MODERN}\" line; edit it by hand")
    else:
        head = "\n".join([
            f"# Release record of {bk.title}: a print volume made of the editions of",
            f"# other books ({fgb.VOLUME}). ./fgb release checks it; the editor signs a",
            f"# version off with a signed tag, {slug(d)}/vN (./fgb release sign).",
            "",
            "# One or two sentences for the release catalog: the volume, its books.",
            'summary = ""',
            "", ""])
        before = {}
    label = lambda s: s if modern else ""
    lines = [VOLUME_BOOKS + ", each",
             f"# one's newest sign-off: ./fgb release record {slug(d)} writes them again",
             "# after a book is signed off again (then sign the volume off again).", ""]
    lines += volume_book_lines(d, CLASSIC, before, label("Classic: "))
    text = head + "\n".join(lines)
    added = modern and modern_head is None
    if modern:
        lines = [VOLUME_MODERN_BOOKS + ",",
                 "# each one's newest Modern sign-off (<author>/<book>/modern/vN), written",
                 "# by ./fgb release record as for the Classic's above.", ""]
        lines += volume_book_lines(d, MODERN, before_m, label("Modern:  "))
        text += "\n" + (modern_head or volume_modern_head(d)) + "\n".join(lines)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path.relative_to(REPO)}" +
          ("" if before else ": fill in the summary, then commit it") +
          ("; added a [modern] table: fill in its summary" if added and before else ""))


def modern_table(d):
    """The [modern] table a record starts with: the Modern English edition's
    part of RELEASE.toml (gate_modern_record)."""
    tags = book_tags(d)
    v = tags[0].rsplit("/", 1)[-1] if tags else ""
    return [
        "# The Modern English edition: a paperback and ebook of its own, signed off",
        f"# on its own ({unit(d, MODERN)}/vN: ./fgb release sign BOOK --modern), with",
        "# its own Lulu revisions. A change to this table holds back only it.",
        "[modern]",
        "# The catalog uses the book's summary above; give the Modern its own only if needed:",
        '# summary = ""',
        "# The Classic version whose text it follows.",
        f"based_on = {json.dumps(v)}",
        "# Stray footnotes in its print PDF the editor accepts, each by its message:",
        "# accepted_print = []",
        ""]


def source_files(bk):
    """A book's source files: its TCP or ThML source, supplements and
    witnesses kept in source/ (not git-ignored)."""
    # a master with no transcription beside it is its own source (Jerome's)
    files = [bk.tcp] if bk.tcp else [bk.tei] if bk.tei.exists() else []
    for pat in SOURCE_EXTRA:
        files += sorted(bk.src.glob(pat))
    if bk.tcp:      # the transcriptions a supplement adds (<add src>)
        files += [f for f in sources.added_files(bk.tcp) if f not in files]
    return [f for f in files if not git("check-ignore", "-q", f, check=False).returncode == 0]


def toml_table(name, entry):
    """A [[name]] entry of a record, its string values in order."""
    q = lambda v: json.dumps(v, ensure_ascii=False)
    return [f"[[{name}]]"] + [f"{k} = {q(v)}" for k, v in entry.items()
                              if isinstance(v, str)] + [""]


def record_whole(d):
    """A one-book volume's RELEASE.toml: a book's, its [[source]] and
    [[witness]] entries its books' (from their records where they have them,
    else as `record` writes a book's), paths from the volume's folder. An
    earlier print-volume record's summaries are kept."""
    bk = fgb.Book(d)
    path = d / RECORD
    modern = MODERN in editions(d)
    old = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if old.get("source"):
        if modern and "modern" not in old:
            text = path.read_text(encoding="utf-8")
            path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(modern_table(d)),
                            encoding="utf-8")
            print(f"{path.relative_to(REPO)}: added a [modern] table for the Modern English "
                  "edition, then commit it")
            return
        sys.exit(f"{path.relative_to(REPO)} exists; edit it by hand (a source's checksum "
                 "should never change: the sources are kept untouched)")
    q = lambda v: json.dumps(v, ensure_ascii=False)
    lines = [
        f"# Release record of {bk.title}: one book made of the editions of the books",
        f"# in its {fgb.VOLUME} (one_book), released and signed off as one with",
        f"# them: what it is made from. ./fgb release checks it; the editor signs a",
        f"# version off with a signed tag, {slug(d)}/vN (./fgb release sign).",
        "",
        "# One or two sentences for the release catalog: the book, its sources.",
        f"summary = {q(old.get('summary', ''))}",
        ""]
    witnesses = []
    for m in bk.members():
        mb = fgb.Book(m)
        mrec_path = m / RECORD
        mrec = tomllib.loads(mrec_path.read_text(encoding="utf-8")) if mrec_path.exists() else {}
        known = {x.get("file"): x for x in mrec.get("source", []) if isinstance(x, dict)}
        lines.append(f"# {mb.title} ({slug(m)})")
        for f in source_files(mb):
            rel = f.relative_to(m).as_posix()
            x = dict(known.get(rel, {}))
            tcp = re.match(r"([AN]\d{5})\.tcp\.xml$", f.name)
            x.setdefault("description", "EEBO-TCP " + tcp.group(1) if tcp else "")
            x.setdefault("url", f"https://github.com/textcreationpartnership/{tcp.group(1)}"
                         if tcp else "")
            if x.get("sha256") and x["sha256"] != sha256(f):
                print(f"  warning: {slug(m)}/{rel}: its checksum differs from its "
                      f"book's {RECORD}")
            x = {"file": f"../{m.name}/{rel}" if m.parent == d.parent else
                 os.path.relpath(f, d), "description": x["description"], "url": x["url"],
                 "sha256": sha256(f)}
            lines += toml_table("source", x)
        witnesses += [w for w in mrec.get("witness", []) if isinstance(w, dict)]
    if witnesses:
        lines.append("# Copies its books were checked against:")
        for w in witnesses:
            lines += toml_table("witness", w)
    else:
        lines += ["# Copies the edition was checked against, kept or not (one per witness):",
                  "# [[witness]]", '# description = ""', '# url = ""', ""]
    if modern:
        table = modern_table(d)
        om = modern_record(old)
        if om.get("summary"):
            table = [f"summary = {q(om['summary'])}" if l == '# summary = ""' else l
                     for l in table]
        if om.get("accepted_print"):
            table = [f"accepted_print = {q(om['accepted_print'])}"
                     if l == "# accepted_print = []" else l for l in table]
        lines += table
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {path.relative_to(REPO)}: {sum(l == '[[source]]' for l in lines)} "
          f"source(s) from {len(bk.members())} books; check the descriptions and the "
          "summary, then commit it")


def record_set(d):
    """A print set's RELEASE.toml: a summary to fill in and a [[source]] for each
    of its masters' sources, described by the master's own TEI (its title and
    edition statement); written again when a source changed, the text above
    SET_SOURCES kept as edited."""
    bk, path = fgb.Book(d), d / RECORD
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if SET_SOURCES not in text:
            sys.exit(f"{path.relative_to(REPO)}: no \"{SET_SOURCES}\" line to write the "
                     "sources after; edit it by hand")
        head = text[:text.index(SET_SOURCES)]
    else:
        head = "\n".join([
            f"# Release record of {bk.title}: a print set made from its masters",
            f"# ({fgb.VOLUME} texts). ./fgb release checks it; the editor signs a version",
            f"# off with a signed tag, {slug(d)}/vN (./fgb release sign).", "",
            "# One or two sentences for the release catalog: the set, its source.",
            'summary = ""', "",
            "# Notes set a page from their marker or broken over a page that the editor",
            "# accepts, each by its message:", "accepted_print = []", "", ""])
    lines = [SET_SOURCES + ", written by",
             f"# ./fgb release record {slug(d)} from the masters' folders.", ""]
    for m in bk.texts():
        mb = fgb.Book(m)
        tei = re.sub(r"\s+", " ", mb.tei.read_text(encoding="utf-8")[:20000])
        said = [re.sub(r"<[^>]+>", "", x.group(1)).strip() for x in
                (re.search(r"<titleStmt>\s*<title>(.*?)</title>", tei),
                 re.search(r"<edition>(.*?)</edition>", tei)) if x]
        for f in source_files(mb):
            lines += toml_table("source", {
                "file": os.path.relpath(f, d), "description": html.unescape("; ".join(said)),
                "sha256": sha256(f)})
    path.write_text(head + "\n".join(lines), encoding="utf-8")
    print(f"wrote {path.relative_to(REPO)}: {sum(l == '[[source]]' for l in lines)} source(s) "
          f"from {len(bk.texts())} masters; check the summary, then commit it")


def cmd_record(a):
    d = fgb.find_book(a.book, volumes_too=True)
    not_part_of_whole(d)
    if set_texts(d):
        return record_set(d)
    if whole_books(d):
        return record_whole(d)
    if (d / fgb.VOLUME).exists():
        return record_volume(d)
    path = d / RECORD
    modern = MODERN in editions(d)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if modern and "modern" not in tomllib.loads(text):
            # a table goes at the end, after every other one
            path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(modern_table(d)),
                            encoding="utf-8")
            print(f"{path.relative_to(REPO)}: added a [modern] table for the Modern English "
                  "edition; check based_on, then commit it")
            return
        sys.exit(f"{path.relative_to(REPO)} exists; edit it by hand (a source's "
                 "checksum should never change: the sources are kept untouched)")
    bk = fgb.Book(d)
    files = source_files(bk)
    if not files:
        sys.exit(f"{slug(d)}: no source file found in source/")
    q = lambda v: json.dumps(v, ensure_ascii=False)
    lines = [
        f"# Release record of {bk.cfg.get('EPUB', {}).get('title', d.name)}: what this",
        "# edition is made from. ./fgb release checks it; the editor signs a version",
        f"# off with a signed tag, {slug(d)}/vN (./fgb release sign).",
        "",
        "# One or two sentences for the release catalog: the edition, its source.",
        'summary = ""',
        "",
    ]
    for f in files:
        rel = f.relative_to(d).as_posix()
        m = re.match(r"([AN]\d{5})\.tcp\.xml$", f.name)
        lines += ["[[source]]", f"file = {q(rel)}",
                  "description = " + q("EEBO-TCP " + m.group(1) if m else ""),
                  "url = " + q(f"https://github.com/textcreationpartnership/{m.group(1)}"
                               if m else ""),
                  f"sha256 = {q(sha256(f))}", ""]
    lines += ["# Copies the edition was checked against, kept or not (one per witness):",
              "# [[witness]]", '# description = ""', '# url = ""', ""]
    if modern:
        lines += modern_table(d)
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {path.relative_to(REPO)}: fill in the descriptions and the "
          "summary, then commit it")


REVISIONS = REPO / "books" / "revisions.json"


def revisions():
    """books/revisions.json: every release and the book versions in it, by
    unit: <author>/<book> for the Classic, <author>/<book>/modern for the Modern
    ({"releases": [{"release": "2026.03.16", "books": {"<author>/<book>": 2}}]})."""
    if REVISIONS.exists():
        return json.loads(REVISIONS.read_text(encoding="utf-8"))
    return {"releases": []}


def record_release(rid, done):
    """Add (or replace) this release in books/revisions.json; its text."""
    data = revisions()
    # a whole version as a number (Lulu's revision), a point version as "13.1"
    books = {s["unit"]: (lambda v: v[0] if len(v) == 1 else ".".join(map(str, v)))(
        version_key(s["tag"]["tag"])) for s in done}
    data["releases"] = [r for r in data["releases"] if r["release"] != rid] + \
        [{"release": rid, "books": books}]
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    REVISIONS.write_text(text, encoding="utf-8")
    return text


def last_version(d, edition=CLASSIC):
    """The last version of one edition of the book: the higher of its newest
    tag and the highest in books/revisions.json under its own id (the Lulu
    revisions published before sign-off tags, which a tag from a withdrawn
    release can lag behind). Each edition counts its own: the Modern is a
    Lulu book of its own."""
    tags = book_tags(d, edition)
    tagged = version_key(tags[0])[0] if tags else 0
    return max([tagged] + [int(str(r["books"].get(unit(d, edition), 0)).split(".")[0])
                           for r in revisions()["releases"]])


def is_point(version):
    """v13.1: a point version, between Lulu revisions 13 and 14."""
    return "." in version.lstrip("v")


def print_version(version):
    """The print revision of a version: v13.1 -> v13."""
    return "v" + version.lstrip("v").split(".")[0]


def next_point(d, edition=CLASSIC):
    """The next point version of an edition: vN.(M+1) after its newest
    sign-off vN(.M)."""
    tags = book_tags(d, edition)
    name = unit(d, edition)
    if not tags:
        sys.exit(f"{name} has no sign-off: a point version follows one")
    n = version_key(tags[0])
    if n[0] < last_version(d, edition):
        sys.exit(f"{name}: revision {last_version(d, edition)} (books/revisions.json) is "
                 f"newer than its last sign-off, {tags[0]}; sign off a print revision")
    return f"{n[0]}.{(n[1] if len(n) > 1 else 0) + 1}"


# git worktree add and remove write the repository's worktree list (and take
# its index lock): one at a time, while editions build together (make -j)
WORKTREES = threading.Lock()


@contextlib.contextmanager
def tag_tree(tag):
    """The book as it was at a sign-off: a checkout of the tag in a temporary
    worktree (the templates it imports from the cache), as an fgb.Book with
    the tag's time as its epoch; (bk, the worktree's root)."""
    book = Path("books") / tag_book(tag)
    with tempfile.TemporaryDirectory(prefix="fgb-signed-") as tmp:
        wt = Path(tmp) / "repo"
        with WORKTREES:
            git("worktree", "add", "-q", "--detach", str(wt), tag)
        try:
            typ = git("-C", str(wt), "grep", "-h", "-o", "-E", packages.IMPORT_RE,
                      "--", "books/*.typ", check=False).stdout
            for m in sorted(set(typ.split())):
                packages.ensure(*m[len("@local/"):].split(":"))
            bk = fgb.Book(wt / book)
            bk.epoch = commit_time(tag)
            yield bk, wt
        finally:
            with WORKTREES:
                git("worktree", "remove", "--force", str(wt), check=False)


def build_tagged(bk, wt, outdir, epub=False, edition=None):
    """A tag_tree's print PDFs and covers, and with epub its EPUB(s)."""
    outdir.mkdir(parents=True, exist_ok=True)
    files = fgb.build_pdf(bk, outdir, covers=True, root=wt, edition=edition)
    if epub and (not bk.volume or bk.one_book):
        files += fgb.build_epub(bk, outdir, root=wt, edition=edition)
    return files


def build_at(tag, outdir, epub=False, then=None, edition=None):
    """Build the book as it was at a sign-off (a checkout of the tag, with
    this colophon; the templates it imports from the cache): its print PDFs
    and covers, and with epub its EPUB(s); of one edition, or (None) all.
    then(bk, files) runs before the checkout goes (the web pages, the catalog
    entry); its result is returned with the files."""
    with tag_tree(tag) as (bk, wt):
        files = build_tagged(bk, wt, outdir, epub, edition)
        return files, (then(bk, files) if then else None)


def print_only(s):
    """A print volume (not a one-book volume): print only, no ebook."""
    return bool(s.get("volume")) and not s.get("one_book")


def point_keeps(s, f):
    """What a point version of s keeps of its own build: a book's EPUBs and
    front covers (keeps_epub_build); a print volume's nothing, as all its
    print, front images too, is its vN's."""
    return not print_only(s) and keeps_epub_build(f)


def keeps_epub_build(f):
    """What a point version takes from the build of its EPUBs: the EPUBs, and
    the front covers the build renders from the covers' Typst (-front.png;
    no print build makes them for a cover of its own design). Its print
    PDFs come from the revision's tag."""
    return f.suffix == ".epub" or f.name.endswith("-front.png")


def print_at(tag, outdir, edition=None):
    """The book's print PDFs and covers as they were at a sign-off (of one
    edition, or None: all)."""
    return build_at(tag, outdir, edition=edition)[0]


def page_images(pdf, outdir):
    """Each page of a PDF as rendered (72 ppi, grey), in page order."""
    outdir.mkdir(parents=True)
    subprocess.run(["pdftoppm", "-r", "72", "-gray", str(pdf), str(outdir / "p")],
                   check=True)
    return sorted(outdir.iterdir(), key=lambda p: int(re.findall(r"\d+", p.stem)[-1]))


def print_differences(old, new, tmp):
    """How the print PDFs and covers built now differ from those built at a
    sign-off ([] when the same page for page): file by file, the page count
    and each page's rendering. Said in a point version's sign-off."""
    old = {f.name: f for f in old if f.suffix == ".pdf"}
    new = {f.name: f for f in new if f.suffix == ".pdf"}
    bad = [f"{n}: only at the sign-off" for n in sorted(old.keys() - new.keys())]
    bad += [f"{n}: new since the sign-off" for n in sorted(new.keys() - old.keys())]
    for n in sorted(old.keys() & new.keys()):
        a = page_images(old[n], tmp / "old" / n)
        b = page_images(new[n], tmp / "new" / n)
        if len(a) != len(b):
            bad.append(f"{n}: {len(a)} pages at the sign-off, {len(b)} now")
            continue
        pages = [i + 1 for i, (x, y) in enumerate(zip(a, b)) if sha256(x) != sha256(y)]
        if pages:
            bad.append(f"{n}: {len(pages)} page(s) differ: "
                       + ", ".join(map(str, pages[:12])) + (" ..." if len(pages) > 12 else ""))
    return bad


def cmd_sign(a):
    d = fgb.find_book(a.book, volumes_too=True)
    not_part_of_whole(d)
    edition = edition_of(a, d)
    s = state(d, edition)
    lock = lock_of(s)
    if lock:
        sys.exit(f"{s['name']} is {lock_note(s, lock)}: {lock['reason'] or 'no reason given'}. "
                 "No version of a locked edition is signed, whole or point. To make a "
                 f"reprint: ./fgb release unlock {s['slug']}"
                 f"{' --modern' if edition == MODERN else ''}, apply its pending edits "
                 f"({pending_file(s).relative_to(REPO)}) in one PR, then sign a whole version")
    if a.point and a.version:
        sys.exit("give a version or --point, not both")
    # each edition counts its own versions (the Modern is a Lulu book of its own)
    n = next_point(d, edition) if a.point else a.version or str(last_version(d, edition) + 1)
    point = is_point(n)
    if point and n.lstrip("v").split(".")[0] != str(version_key(s["tag"]["tag"])[0]
                                                   if s.get("tag") else ""):
        sys.exit(f"a point version follows the last sign-off "
                 f"({s['tag']['tag'] if s.get('tag') else 'none'}): {n} does not")
    tag = f"{s['unit']}/v{n.lstrip('v')}"
    if git("rev-parse", "-q", "--verify", f"refs/tags/{tag}", check=False).returncode == 0:
        sys.exit(f"{tag} exists already")
    # unchanged since a point version, a whole one may still follow: it makes the print signed at
    # the point version a Lulu revision (a book not yet on Lulu, the editor 2026-12-05)
    tools = getattr(a, "tools", False)
    if tools and not point:
        sys.exit("--tools is for a point version: give --point too")
    if tools and print_only(s):
        sys.exit(f"--tools: {s['name']} is a print volume, it has no ebook of its own")
    if s.get("tag") and not s["changed"] and not tools \
            and (point or not is_point(s["tag"]["tag"].rsplit("/", 1)[1])):
        sys.exit(f"{s['name']} is unchanged since {s['tag']['tag']}: nothing new to sign off"
                 + (" (for a fix in colophon alone, its ebook built again: --point --tools)"
                    if point else ""))
    print(f"{s['name']}: the gates before signing off {tag}")
    with tempfile.TemporaryDirectory(prefix="fgb-release-") as tmp:
        (Path(tmp) / "now").mkdir()
        # the tag goes on HEAD: its builds stamp HEAD's time, as a release's will
        files, res = run_gates(s, Path(tmp) / "now", epoch=commit_time("HEAD"))
        show_gates(res)
        if any(v for k, v in res.items() if not k.startswith("_")):
            sys.exit("not signed off: fix what failed above first")
        lulu = []
        if tools:
            # the folder is as signed: only the tools changed. Sign only if the ebook they
            # build now reads otherwise than the one frozen at the last sign-off
            last = s["tag"]["tag"]
            changed = ebook_changes(s, last, files)
            if not changed:
                sys.exit(f"not signed off: {s['name']}'s ebook is the same as {last}'s, "
                         "word for word: nothing new to sign off")
            print(f"  ebook changed since {last} by the tools: {'; '.join(changed)}")
            lulu.append(f"Tools: the folder as at {last.rsplit('/', 1)[-1]}; the ebook as colophon "
                        f"{colophon_release() or 'now'} builds it ({'; '.join(changed)}).")
        if point:
            last = s["tag"]["tag"]
            print(f"  the print at {last} ...")
            # the edition's own last print: the other edition's is another book
            then = print_at(last, Path(tmp) / "then", s["build"])
            diff = print_differences(then, files, Path(tmp) / "pages")
            was = print_version(s["tag"]["version"])
            lulu.append(f"Print: the same as {last.rsplit('/', 1)[-1]}, page for page "
                        f"(Lulu revision {was[1:]})." if not diff else
                        f"Print: changed since {last.rsplit('/', 1)[-1]} "
                        f"({'; '.join(diff)}); not a Lulu revision.")
            print(f"  {lulu[-1]}")
            if diff and print_only(s):
                # a print volume is print only: its point version is its vN's print
                sys.exit(f"not signed off: {s['name']} is a print volume, and its print "
                         f"changed since {last.rsplit('/', 1)[-1]} ({'; '.join(diff)}): "
                         "a print change needs a whole version (./fgb release sign "
                         f"{slug(d)}{' --modern' if edition == MODERN else ''})")
        # the build the gates passed, frozen once the tag is cut (a point
        # version's EPUBs and front covers: its print is its vN's)
        pending = REPO / "dist" / "release" / ".built" / "pending" / tag.replace("/", "--")
        if pending.exists():
            shutil.rmtree(pending)
        pending.mkdir(parents=True)
        for f in files:
            if not point or point_keeps(s, f):
                shutil.copy2(f, pending / f.name)
    title = edition_title(fgb.Book(d), edition)
    # a print volume's tag says what it was made from, as its record does
    parts = ["Made from: " + "; ".join(
        f"{edition_title(fgb.Book(REPO / 'books' / m['book']), edition)} {m['version']} "
        f"({m['tag']})" for m in s["made_from"]) + "."] if s.get("made_from") is not None \
        else []
    if s["one_book"]:
        parts = ["Made of: " + "; ".join(fgb.Book(m).title for m in whole_books(d)) + "."]
    based = modern_record(s["record"]).get("based_on") \
        if edition == MODERN and not (s["volume"] and not s["one_book"]) else ""
    if based:
        parts.append(f"Based on: the Classic {based} ({slug(d)}/{based}).")
    msg = [f"{title}, v{n.lstrip('v')}"] + parts + lulu + ([a.note] if a.note else [])
    args = ["tag", "-s", tag] + [x for m in msg for x in ("-m", m)]
    try:
        r = subprocess.run(["git", "-C", str(REPO), *args])   # may ask for the key
        if r.returncode:
            sys.exit("git tag failed; nothing was signed off")
        ok, what = signature(tag)
        print(f"signed off: {tag} ({what})")
        freeze_signed(s, tag, f"v{n.lstrip('v')}", pending)
    finally:
        shutil.rmtree(pending, ignore_errors=True)
    print(f"publish the sign-off: git push origin {tag}")


def epub_texts(path):
    """An EPUB's members but its package file (its dcterms:modified is the build's time), by name."""
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist() if not n.endswith(".opf")}


def ebook_changes(s, last, files):
    """What differs between the EPUBs built now (files) and those frozen at the sign-off last
    (each EPUB by its build name, members but the package file): a line per EPUB, empty if
    none. Without a frozen record of last, its EPUBs are built at its tag."""
    now = {f.name: f for f in files if f.suffix == ".epub"}
    store = Store(REPO / "dist" / "release")
    rec = store.frozen.get(f"{s['unit']}@{last}")
    with tempfile.TemporaryDirectory(prefix="fgb-tools-") as tmp:
        then = {}
        if rec:
            for f in rec["files"]:
                if f["built_as"].endswith(".epub"):
                    then[f["built_as"]] = store.dir / f["sha256"]
        else:
            print(f"  no frozen build of {last} here: building its ebook at the tag ...")
            built, _ = build_at(last, Path(tmp), epub=True, edition=s["build"])
            then = {f.name: f for f in built if f.suffix == ".epub"}
        out_ = []
        for name, f in sorted(now.items()):
            if name not in then:
                out_.append(f"{name}: new")
                continue
            a, b = epub_texts(then[name]), epub_texts(f)
            diff = sorted(n for n in set(a) | set(b) if a.get(n) != b.get(n))
            if diff:
                out_.append(f"{name}: {len(diff)} file{'s' if len(diff) != 1 else ''} changed")
        return out_


def freeze_signed(s, tag, version, pending):
    """Freeze a sign-off's build (in pending) in the release store: make takes
    its downloads from there and never builds them again. Only with a released
    colophon, as make keeps them."""
    colophon = colophon_release()
    if not colophon:
        print(f"note: colophon is not at a release: {tag}'s build is not frozen "
              "(make will build it)")
        return
    files = sorted(pending.iterdir())
    if not files:
        # a print volume's point version: all its print is its vN's
        print(f"nothing of {tag}'s own to freeze: its print is "
              f"{print_version(version)}'s")
        return
    store = Store(REPO / "dist" / "release")
    name = namer(s["dir"], version)
    store.freeze(s["unit"], tag, out("rev-list", "-n", "1", tag),
                 [(f, name(f)) for f in files],
                 {"colophon": colophon, "typst": typst_version()})
    print(f"frozen: {len(files)} download(s) of {tag} in dist/release/.built/")


def template_version(bk, edition=None):
    for f in [f for f in bk.cfg.get("PRINT") or [bk.dir.name + ".typ"]
              if fgb.in_edition(f, edition)]:
        m = re.search(r'#import "@local/(fgbooks\w*):([\d.]+)"',
                      (bk.dir / f).read_text(encoding="utf-8"))
        if m:
            return f"{m.group(1)} {m.group(2)}"
    return ""


def release_id():
    base = datetime.date.today().strftime("%Y.%m.%d")
    n, rid = 1, base
    while git("rev-parse", "-q", "--verify", f"refs/tags/{rid}", check=False).returncode == 0:
        n += 1
        rid = f"{base}.{n}"
    return rid


def asset_name(d, version, f):
    """the-book.pdf -> the-book-v3.pdf; cover.pdf -> the-book-v3-cover.pdf:
    flat, unique names for a release's downloads."""
    stem = f.name[len(d.name):] if f.name.startswith(d.name) else "-" + f.name
    return f"{d.name}-{version}{stem}" if stem.startswith((".", "-")) else \
        f"{d.name}-{version}-{f.name}"


def colophon_release():
    """colophon's release tag if it is checked out exactly at one, clean."""
    r = subprocess.run(["git", "-C", str(fgb.HERE), "describe", "--tags",
                        "--exact-match", "--dirty"], capture_output=True, text=True)
    v = r.stdout.strip()
    return v if r.returncode == 0 and re.fullmatch(r"\d+\.\d+\.\d+", v) else None


def gitmodules_without(dropped):
    """HEAD's .gitmodules less the submodules inside dropped folders (None if
    it has none of them), so a clone of `stable` does not look for them."""
    text = git("show", "HEAD:.gitmodules", check=False).stdout
    if not text:
        return None
    keep, gone, block = [], False, []
    for line in text.splitlines(keepends=True) + ["[end]"]:
        if line.startswith("["):
            path = re.search(r"^\s*path\s*=\s*(.+?)\s*$", "".join(block), re.M)
            if path and any(path.group(1).startswith(d + "/") for d in dropped):
                gone = True
            else:
                keep += block
            block = []
        block.append(line)
    return "".join(keep) if gone else None


def stable_commit(rid, done, catalog_md, catalog_json, branch=BRANCH, extra=(),
                  carried=()):
    """A commit on the local `stable` branch: HEAD's tree with only the done
    books (every other books/<author>/<book>/ folder left out), the carried
    ones as they were at their sign-off, and the catalog. Its parent is the
    last stable commit, so `git pull` works. done and carried are units: a
    folder is HEAD's when one of its editions is done, else as tagged at its
    first carried sign-off; another edition carried beside it has its own
    files as at its own tag (the shared files are the folder's)."""
    keep = {slug(s["dir"]) for s in list(done) + list(carried)}
    # a one-book volume's books go with it
    # (and a print set's masters, which may lie a folder deeper: <author>/<work>/<text>)
    keep |= {slug(m) for s in list(done) + list(carried) for m in held_with(s["dir"])}
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(tempfile.mkdtemp()) / "index"))
    g = lambda *a, inp=None: subprocess.run(["git", "-C", str(REPO), *a], env=env,
                                            input=inp, capture_output=True,
                                            text=True, check=True).stdout.strip()
    g("read-tree", "HEAD")
    drop = set()
    for path in g("ls-files", "books").splitlines():
        parts = path.split("/")
        if len(parts) >= 4 and parts[1] != "resources" and "/".join(parts[1:3]) not in keep:
            within = "/".join(parts[1:3]) + "/"
            if not any(k.startswith(within) for k in keep):
                drop.add("/".join(parts[:3]))
            elif "/".join(parts[1:4]) not in keep:
                drop.add("/".join(parts[:4]))
    for p in sorted(drop):
        g("rm", "-r", "--cached", "-q", p)
    # translations have no sign-off yet (translation.py), so none is finished
    g("rm", "-r", "--cached", "-q", "--ignore-unmatch", "translations")
    based = {s["slug"] for s in done} | {slug(m) for s in done for m in held_with(s["dir"])}
    for s0 in carried:
        # a one-book volume's books as they were at its sign-off, as its own folder
        for s in [s0] + [dict(s0, dir=m, slug=slug(m)) for m in held_with(s0["dir"])]:
            folder = f"books/{s['slug']}"
            if s["slug"] in based:
                overlay(g, s)
                continue
            based.add(s["slug"])
            g("rm", "-r", "--cached", "-q", "--ignore-unmatch", folder)
            g("read-tree", f"--prefix={folder}/", f"{s['tag']['tag']}:{folder}")
    files = [("CATALOG.md", catalog_md), ("catalog.json", catalog_json), *extra]
    modules = gitmodules_without(drop)
    if modules is not None:
        files.append((".gitmodules", modules))
    for name, text in files:
        blob = g("hash-object", "-w", "--stdin", inp=text)
        g("update-index", "--add", "--cacheinfo", f"100644,{blob},{name}")
    tree = g("write-tree")
    parent = next((r for r in (branch, f"origin/{branch}")
                   if git("rev-parse", "-q", "--verify", r, check=False).returncode == 0), None)
    if parent and out("rev-parse", f"{parent}^{{tree}}") == tree:
        return out("rev-parse", parent), False
    msg = f"Release {rid}\n\n" + "".join(
        f"{s['unit']} {s['tag']['version']} ({s['tag']['tag']})\n" for s in done) + "".join(
        f"{s['unit']} {s['tag']['version']} ({s['tag']['tag']}, carried)\n"
        for s in carried) + \
        f"\nfrom {out('rev-parse', 'HEAD')} on {out('rev-parse', '--abbrev-ref', 'HEAD')}\n"
    commit = g("commit-tree", tree, *(["-p", parent] if parent else []), inp=msg)
    git("update-ref", f"refs/heads/{branch}", commit)
    return commit, True


def overlay(g, s):
    """In the index g works on, one edition's own files of its folder (not the
    shared ones) as they were at its sign-off."""
    which = classifier(s["dir"])
    folder = f"books/{s['slug']}/"
    for path in g("ls-files", folder).splitlines():
        if which(path[len(folder):]) == s["edition"]:
            g("rm", "--cached", "-q", path)
    for line in out("ls-tree", "-r", s["tag"]["tag"], "--", folder).splitlines():
        meta, path = line.split("\t", 1)
        mode, _kind, obj = meta.split()
        if which(path[len(folder):]) == s["edition"]:
            g("update-index", "--add", "--cacheinfo", f"{mode},{obj},{path}")


def catalog(rid, entries, colophon, trial=False):
    md = [f"# Freely Given Books: release {rid}", ""]
    if trial:
        md += ["**A trial release**: its sign-offs and tools are not all checked; "
               "nothing in it is published.", ""]
    md += [
          "Get it: `git clone --recursive -b stable "
          "https://github.com/freely-given-books/books.git`, then `./fgb build`.", "",
          "Every book here has been signed off by the editor: a signed tag",
          "`<author>/<book>/vN` on the commit it was checked at (a Modern English",
          "edition, its own paperback with its own Lulu revisions, has its own:",
          "`<author>/<book>/modern/vN`), and the book's files are as they were",
          "signed off (a book's two editions are signed off one by one; each tag",
          "covers its edition's own files and the shared ones). Each book was checked again for",
          "this release: its sources match the checksums in its `RELEASE.toml`, the",
          "TEI rebuilds as committed (verify.py), every review edit is applied, the",
          "print PDFs keep Lulu's rules and the EPUBs pass epubcheck. A book changed",
          "since its sign-off and not yet signed off again is carried: its signed",
          "version, built from its tag (it was checked when it was signed off).", "",
          "Check a sign-off yourself:", "",
          "```sh",
          "git -c gpg.ssh.allowedSignersFile=allowed_signers tag -v <author>/<book>/vN",
          "git diff --stat <author>/<book>/vN stable -- books/<author>/<book>   # that edition's: nothing",
          "sha256sum -c SHA256SUMS                                         # the downloads",
          "```", "",
          f"Built with colophon {colophon}.", "",
          "| Book | Author | Edition | Version | Signed off |",
          "| --- | --- | --- | --- | --- |"]
    for e in entries:
        shown = e["version"] + (" (between Lulu revisions)" if is_point(e["version"]) else "")
        ed = "Modern English" if e.get("edition") == MODERN else "Classic"
        md.append(f"| [{e['title']}](#{re.sub(r'[^a-z0-9 -]', '', e['title'].lower()).replace(' ', '-')}) | {e['author']} | {ed} | {shown} "
                  f"| {e['signed_off']['date']} |")
    for e in entries:
        md += ["", f"## {e['title']}"]
        if e["summary"]:
            md += ["", e["summary"]]
        md += ["", f"- folder: `books/{e['book']}`",
               f"- version {e['version']}: tag `{e['signed_off']['tag']}`, "
               f"signed off {e['signed_off']['date']} by {e['signed_off']['signer']}"
               + ("" if e["signed_off"]["signature_verified"] else " (signature not verified)"),
               f"- template: {e['template']}" if e["template"] else "- template: -",
               f"- print: Lulu revision {e['lulu_revision']} of "
               + ("the Modern English paperback, a Lulu book of its own"
                  if e.get("edition") == MODERN else "this paperback")]
        if e.get("based_on"):
            md.append(f"- its text follows the Classic {e['based_on']}")
        if e.get("carried"):
            md.append("- changed since this sign-off and not signed off again: this "
                      "release carries the signed version, built from its tag")
        if e.get("set"):
            md.append("- a print set: paperbacks only, no ebook")
        if is_point(e["version"]) and e.get("made_from"):
            md.append(f"- a point version of a print volume: made from newer sign-offs of "
                      f"its books, its print the same as Lulu revision "
                      f"{print_version(e['version'])[1:]}'s, page for page (the print PDFs "
                      f"are {print_version(e['version'])}'s, built from its tag)")
        elif is_point(e["version"]) and e.get("set"):
            md.append(f"- a point version: its masters changed, its print the same as Lulu "
                      f"revision {print_version(e['version'])[1:]}'s, page for page")
        elif is_point(e["version"]):
            md.append(f"- a point version: an improved ebook after Lulu revision "
                      f"{print_version(e['version'])[1:]}; the print PDFs are that "
                      f"revision's ({print_version(e['version'])}, built from its tag)")
        if e.get("parts"):
            md.append("- one book made of: " + ", ".join(
                f"{x['title']} (`books/{x['book']}`)" for x in e["parts"]))
        if e.get("made_from"):
            md.append("- a print volume, made from: " + ", ".join(
                f"{m['book']} {m['version']} (`{m['tag']}`)" for m in e["made_from"]))
        if e["signed_off"]["note"]:
            md.append(f"- sign-off note: {e['signed_off']['note']}")
        for x in e["sources"]:
            link = f" <{x['url']}>" if x.get("url") else ""
            md.append(f"- source: {x['description']}{link}, `{x['file']}` "
                      f"(sha256 `{x['sha256'][:16]}…`)")
        for w in e["witnesses"]:
            link = f" <{w['url']}>" if w.get("url") else ""
            md.append(f"- witness: {w.get('description', '')}{link}")
        md.append("- files: " + ", ".join(f"`{f['name']}`" for f in e["files"]))
        for x in e.get("parts", []):
            if x.get("coverage") is not None:
                md += ["", f"Fidelity to the source of {x['title']} (counted from the TEI's "
                       "record of every decision; ./fgb coverage):", ""]
                md += [f"- {line}" for line in coverage.summary(x["coverage"])]
        if e["coverage"] is None:
            continue
        md += ["", "Fidelity to the source (counted from the TEI's record of every "
               "decision; ./fgb coverage):", ""]
        md += [f"- {line}" for line in coverage.summary(e["coverage"])]
    data = {"release": rid, "colophon": colophon, "books": entries}
    return "\n".join(md) + "\n", json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def entry(s, bk, files, carried=False, built_with=None):
    """One edition's entry in the catalog: a book's Classic, or its Modern
    English (the same "book", its own "unit", version, sign-off and files).
    built_with: the tools its frozen downloads were built with."""
    rec = s["record"] or {}
    if carried:
        # its record as signed off
        r = bk.dir / RECORD
        rec = tomllib.loads(r.read_text(encoding="utf-8")) if r.exists() else rec
    modern = s.get("edition") == MODERN
    part = modern_record(rec) if modern else rec
    t = s["tag"]
    made = [{"book": x["book"], "version": x["version"],
             "tag": f"{x['book']}{'/modern' if modern else ''}/{x['version']}"}
            for x in volume_books(rec, MODERN if modern else CLASSIC)]
    return {
        "book": s["slug"], "unit": s["unit"], "edition": s.get("edition", CLASSIC),
        "folder": s["dir"].name,
        "title": edition_title(bk, s.get("edition")), "author": bk.author,
        "version": t["version"], "lulu_revision": version_key(t["tag"])[0],
        "summary": part.get("summary") or rec.get("summary", ""),
        **({"based_on": part.get("based_on", "")}
           if modern and (not bk.volume or bk.one_book) else {}),
        "signed_off": {"tag": t["tag"], "commit": t["commit"], "date": t["date"],
                       "signer": t["signer"], "note": t["note"],
                       "signature_verified": s["signed"]},
        "carried": carried,
        "template": template_version(bk, s.get("build")),
        # the Modern is made from the Classic's text: the sources are the Classic's
        "sources": [] if modern else rec.get("source", []),
        "witnesses": [] if modern else rec.get("witness", []),
        **({"made_from": made} if bk.volume and not bk.one_book and not bk.texts() else {}),
        **({"set": True} if bk.texts() else {}),
        # a one-book volume: its books, each with its fidelity (the Classic's)
        **({"parts": [{"book": slug(m), "title": fgb.Book(m).title,
                       "coverage": None if modern else coverage.coverage(fgb.Book(m).tei)}
                      for m in bk.members()]} if bk.one_book else {}),
        "coverage": None if bk.volume or modern else coverage.coverage(bk.tei),
        **({"built_with": built_with} if built_with else {}),
        "files": files}


# -- frozen downloads, and the web pages that follow the tools ----------------
#
# A signed vN's downloads (print PDFs, covers, EPUBs, front images) are built
# once and never again (the plan of 2026-12-06: "frozen downloads"): `sign`
# freezes the build its gates made as soon as its tag is cut, and `make` takes
# them from the store beside the releases (<out>/.built/: each file once, under
# its sha256, hard-linked from the release folders where it can be, and
# index.json), or builds and freezes them when the store lacks them. Their key
# is the sign-off alone (tag and commit), so a colophon release rebuilds none
# of them. The reader, comparison and parallel pages follow the tools: they are
# kept per edition under the sign-off and a fingerprint of the tools that make
# them (web_key), and built again over the frozen files when that changes.
#
# index.json:
#   frozen["<unit>@<tag>"] = {commit, files: [{name, built_as, sha256, bytes}],
#                             built_with: {colophon, typst}}
#   web["<unit>"] = {key, files: [{name, sha256, bytes}], entry}
#   derived["<cover sha256>"] = {color, files: {back, spine, front: {sha256, bytes}}}
#     (the wrap images cut from a cover PDF, frozen with it: Store.wrap)
# An adopted record (./fgb release adopt) has built_with "adopted from R2".
# `name` is the file's release name, `built_as` the name the build gave it (the
# web pages find the EPUB and PDF by those: fgb.build_web). A point version's
# record holds its EPUBs and front covers; its print is its vN's record.

WEB_TOOLS = ("epub_reader.py", "tei_review.py", "parallel.py", "daily_reader.py")


def typst_version():
    typst = shutil.which("typst")
    return subprocess.run([typst, "--version"], capture_output=True,
                          text=True).stdout.strip() if typst else "no typst"


def download_key(s):
    """What an edition's downloads are made from: its sign-off only."""
    t = s["tag"]
    return f"{t['tag']} {t['commit']}"


def local_imports(files, here=None):
    """The colophon files `files` (names in colophon) import, found with ast,
    and those they import in turn, with the files themselves: sorted paths."""
    here = Path(here or fgb.HERE)
    seen, todo = set(), [here / f for f in files]

    def module(base, name):
        p = base.joinpath(*name.split("."))
        return [c for c in (p.with_suffix(".py"), p / "__init__.py") if c.is_file()]

    while todo:
        p = todo.pop()
        if p in seen or not p.is_file():
            continue
        seen.add(p)
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                for a in n.names:
                    todo += module(here, a.name)
            elif isinstance(n, ast.ImportFrom):
                base = here
                if n.level:
                    base = p.parent
                    for _ in range(n.level - 1):
                        base = base.parent
                mods = [n.module] if n.module else [""]
                for m in mods:
                    if m:
                        todo += module(base, m)
                    # from pkg import mod
                    for a in n.names:
                        todo += module(base, f"{m}.{a.name}" if m else a.name)
            elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                  and n.func.id == "__import__" and n.args
                  and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                todo += module(here, n.args[0].value)
    return sorted(seen)


_FINGERPRINT = {}


def web_fingerprint(here=None):
    """sha256 over the tools that make the web pages (WEB_TOOLS and every
    colophon module they import), their paths and bytes."""
    here = Path(here or fgb.HERE)
    if here not in _FINGERPRINT:
        h = hashlib.sha256()
        for p in local_imports(WEB_TOOLS, here):
            h.update(p.relative_to(here).as_posix().encode() + b"\0")
            h.update(p.read_bytes() + b"\0")
        _FINGERPRINT[here] = h.hexdigest()
    return _FINGERPRINT[here]


def web_key(s, fingerprint=None):
    """What an edition's web pages are made from: its sign-off and the tools."""
    return f"{download_key(s)} | web {fingerprint or web_fingerprint()}"


def place(src, dest):
    """dest as a copy of src: a hard link where the file system allows. Put
    in at once (a link under another name, then renamed over dest), so two
    editions placing one name together (make -j) leave one whole file."""
    try:
        if os.path.samefile(src, dest):
            return
    except OSError:
        pass
    part = dest.with_name(f".{dest.name}.{os.getpid()}-{threading.get_ident()}.part")
    try:
        os.link(src, part)
    except OSError:
        shutil.copy2(src, part)
    os.replace(part, dest)


def built_name(folder, version, name):
    """The name a build gave a file, from its release name (asset_name's
    inverse; for an index from before built_as was kept)."""
    for v in dict.fromkeys([version, print_version(version)]):
        pre = f"{folder}-{v}"
        rest = name[len(pre):]
        if name.startswith(pre) and rest[:1] in (".", "-"):
            # cover.pdf -> the-book-v3-cover.pdf; the-book-modern.epub -> the-book-v3-modern.epub
            return rest[1:] if rest.startswith("-cover") else folder + rest
    return name


class Store:
    def __init__(self, out, use=True, write=True):
        """use=False takes nothing from the store (--rebuild); write=False
        keeps nothing in it (a colophon that is not a release)."""
        self.dir = out / ".built"
        self.use, self.write = use, write
        # editions are made several at a time (make -j): whatever writes the
        # index or the store's files (freeze, keep_pages, set_entry, put,
        # wrap, save) holds this lock; reading a record needs none
        self.lock = threading.RLock()
        p = self.dir / "index.json"
        raw = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        if "frozen" in raw or "web" in raw:
            self.index = {"frozen": raw.get("frozen", {}), "web": raw.get("web", {}),
                          "derived": raw.get("derived", {})}
        else:
            self.index = {"frozen": {}, "web": {}, "derived": {}}
            self.migrate(raw)

    @property
    def frozen(self):
        return self.index["frozen"]

    @property
    def web(self):
        return self.index["web"]

    @property
    def derived(self):
        return self.index["derived"]

    def migrate(self, old):
        """An index from before frozen downloads (0.64.0-0.70.0: each unit's
        last build, keyed "tag commit | colophon X | typst"): its PDFs, EPUBs
        and images become the frozen files of that sign-off (a point version's
        print those of its vN); its HTML is built again."""
        for u, got in old.items():
            m = re.match(r"(\S+) (\S+) \| colophon (.*?) \| (.*)$", str(got.get("key", ""))) \
                if isinstance(got, dict) else None
            e = (got or {}).get("entry") or {} if m else {}
            if not m or not e.get("folder"):
                continue
            tag, commit, colophon, typst = m.groups()
            version = e.get("version") or tag.rsplit("/", 1)[-1]
            point = is_point(version)
            recs = [dict(f, built_as=built_name(e["folder"], version, f["name"]))
                    for f in got["files"] if not f["name"].endswith(".html")]
            with_ = {"colophon": colophon, "typst": typst}
            own = [f for f in recs if not point or keeps_epub_build(Path(f["name"]))]
            self.frozen.setdefault(f"{u}@{tag}", {"commit": commit, "files": own,
                                                 "built_with": with_, "migrated": True})
            if point:
                ptag = f"{u}/{print_version(version)}"
                try:
                    pcommit = out("rev-list", "-n", "1", ptag)
                except (subprocess.CalledProcessError, OSError):
                    continue
                self.frozen.setdefault(f"{u}@{ptag}", {
                    "commit": pcommit, "built_with": with_, "migrated": True,
                    "files": [f for f in recs if f not in own]})

    def intact(self, f):
        p = self.dir / f["sha256"]
        return p.is_file() and p.stat().st_size == f["bytes"] and sha256(p) == f["sha256"]

    def downloads(self, unit, tag, commit):
        """The frozen record of a sign-off, its files intact; None to build."""
        if not self.use:
            return None
        r = self.frozen.get(f"{unit}@{tag}")
        if not r or r["commit"] != commit or not r["files"]:
            return None
        for f in r["files"]:
            if not self.intact(f):
                print(f"  {f['name']}: not in the store as frozen: building again")
                return None
        return r

    def freeze(self, unit, tag, commit, files, built_with):
        """Keep a sign-off's downloads, [(path, release name)], for good: a
        record already there, its files intact, is never replaced. The record,
        or None when the store is not written."""
        if not self.write:
            return None
        files = [(p, name, sha256(p)) for p, name in dict.fromkeys(files)]
        key = f"{unit}@{tag}"
        with self.lock:
            old = self.frozen.get(key)
            if old and old["commit"] == commit and old["files"] and \
                    all(map(self.intact, old["files"])):
                if {(n, h) for _, n, h in files} != {(f["name"], f["sha256"]) for f in old["files"]}:
                    print(f"  warning: {tag} built other bytes than those frozen at its "
                          "sign-off; the frozen ones are kept")
                return old
            self.dir.mkdir(parents=True, exist_ok=True)
            recs = []
            for p, name, h in files:
                if not (self.dir / h).exists():
                    place(p, self.dir / h)
                recs.append({"name": name, "built_as": p.name, "sha256": h,
                             "bytes": p.stat().st_size})
            self.frozen[key] = {"commit": commit, "files": recs, "built_with": built_with}
            self.save()
            return self.frozen[key]

    def stage(self, recs, where):
        """Frozen files linked into where under the names they were built as."""
        where.mkdir(parents=True, exist_ok=True)
        paths = []
        for f in recs:
            p = where / f["built_as"]
            if p not in paths:
                place(self.dir / f["sha256"], p)
                paths.append(p)
        return paths

    def pages(self, unit, key):
        """An edition's stored web pages with this key, intact; or None."""
        r = self.web.get(unit) if self.use else None
        # none kept is none: an ebook's edition kept with no pages (the Institutes, 2026.12.07,
        # when build_web found none of its EPUBs) is built again, not reused
        if not r or not r["files"] or r["key"] != key or not all(map(self.intact, r["files"])):
            return None
        return r

    def keep_pages(self, unit, key, files, entry=None):
        """Keep an edition's web pages, [(path, release name)], and its entry."""
        if not self.write:
            return
        files = [(p, name, sha256(p)) for p, name in files]
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            recs = []
            for p, name, h in files:
                if not (self.dir / h).exists():
                    place(p, self.dir / h)
                recs.append({"name": name, "sha256": h, "bytes": p.stat().st_size})
            self.web[unit] = {"key": key, "files": recs,
                              "entry": json.loads(json.dumps(entry)) if entry else None}
            self.save()

    def set_entry(self, unit, entry):
        """The catalog entry kept with an edition's stored web pages."""
        with self.lock:
            self.web[unit]["entry"] = json.loads(json.dumps(entry))
            self.save()

    def put(self, p):
        """A file into the store under its sha256: its record (no name)."""
        h = sha256(p)
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            if not (self.dir / h).exists():
                place(p, self.dir / h)
        return {"sha256": h, "bytes": p.stat().st_size}

    def wrap(self, cover, W, H, tw, th, spine, out):
        """printfacts.wrap_images, the images frozen with their cover: the
        back, spine and front webp of a cover PDF (by its sha256) are cut once
        and kept, as its downloads are (a newer Pillow, libwebp or poppler
        cuts other bytes, and a published name never changes its bytes)."""
        h = sha256(cover)
        stem = cover.name[:-len(".pdf")]
        d = self.derived.get(h) if self.use else None
        if d and all(map(self.intact, d["files"].values())):
            names = {}
            # in wrap_images' order (back, spine, front), not the index's
            # sorted one, so the catalog lists them as a fresh cut does
            order = ["back", "spine", "front"]
            for part, f in sorted(d["files"].items(),
                                  key=lambda x: (order + [x[0]]).index(x[0])):
                names[part] = f"{stem}-{part}.webp"
                place(self.dir / f["sha256"], out / names[part])
            return names, d["color"]
        names, colour = printfacts.wrap_images(cover, W, H, tw, th, spine, out)
        if self.write and not (d and all(map(self.intact, d["files"].values()))):
            with self.lock:
                self.derived[h] = {"color": colour, "built_with": fgb.git_state(fgb.HERE),
                                   "files": {part: self.put(out / n) for part, n in names.items()}}
                self.save()
        return names, colour

    def save(self):
        if not self.write or not self.dir.exists():
            return
        with self.lock:
            idx = self.dir / "index.json"
            part = idx.with_name("index.json.part")
            part.write_text(json.dumps(self.index, indent=1, sort_keys=True) + "\n",
                            encoding="utf-8")
            part.replace(idx)
            # every frozen file, and each edition's newest web pages
            live = {f["sha256"] for r in self.frozen.values() for f in r["files"]}
            live |= {f["sha256"] for r in self.web.values() for f in r["files"]}
            live |= {f["sha256"] for r in self.derived.values() for f in r["files"].values()}
            for p in self.dir.iterdir():
                if p.is_file() and p.name not in live and \
                        p.name not in ("index.json", "index.json.part"):
                    p.unlink()


def namer(d, version):
    """A file's release name: EPUBs and pages carry the version, the print
    (and covers) its print revision (vN.M -> vN)."""
    printed = print_version(version)
    return lambda f: asset_name(d, version if Path(f).suffix in (".epub", ".html")
                                else printed, Path(f))


def point_print(store, s, tmp, name, built_with):
    """A point version's print: its vN's frozen files, else built at the vN
    tag (and frozen). Not its front covers: those come with its EPUBs.
    (files, built_with)"""
    ptag = f"{s['unit']}/{print_version(s['tag']['version'])}"
    pcommit = out("rev-list", "-n", "1", ptag)
    r = store.downloads(s["unit"], ptag, pcommit)
    if r:
        files = store.stage(r["files"], tmp / "print")
    else:
        print(f"  the print at {ptag.rsplit('/', 1)[-1]} ...")
        files = list(dict.fromkeys(print_at(ptag, tmp / "print", s["build"])))
        r = store.freeze(s["unit"], ptag, pcommit, [(f, name(f)) for f in files], built_with)
    return [f for f in files if not point_keeps(s, f)], (r or {}).get("built_with", built_with)


def make_edition(s, a, store, root, built_with, carried=False):
    """One edition into the release folder root: its downloads frozen (or
    built, gated and frozen), its web pages kept (or built over them); its
    catalog entry, or None when a gate failed. A done edition passes its record,
    site, clean and report gates first (and verify with --full-gates); a carried
    one is as at its tag, built in a checkout of it when anything is built."""
    d, t = s["dir"], s["tag"]
    version = t["version"]
    name = namer(d, version)
    point = is_point(version)
    # a print volume's point version has no downloads of its own: all its print is its vN's
    none_own = point and print_only(s)
    epoch = commit_time(t["commit"])
    got = None if none_own else store.downloads(s["unit"], t["tag"], t["commit"])
    wkey = web_key(s)
    pages = store.pages(s["unit"], wkey)
    with tempfile.TemporaryDirectory(prefix="fgb-release-") as tmp:
        tmp = Path(tmp)
        (tmp / "built").mkdir()
        (tmp / "web").mkdir()
        if not carried:
            built, res = run_gates(s, tmp / "built", trial=a.trial, epoch=epoch,
                                   verify=getattr(a, "full_gates", False),
                                   build=not got and not none_own)
            show_gates(res)
            if any(v for k, v in res.items() if not k.startswith("_")):
                return None
            tree = contextlib.nullcontext((fgb.Book(d), REPO))
        elif (got or none_own) and pages and pages.get("entry"):
            tree = contextlib.nullcontext((None, None))
        else:
            tree = tag_tree(t["tag"])
        with tree as (bk, wt):
            if bk is not None and not carried:
                bk.epoch = epoch
            if got:
                files = store.stage(got["files"], tmp / "dl")
                print(f"  downloads frozen at {t['tag']}: {len(files)} file(s) from "
                      f"{store.dir.name}/")
                with_ = got["built_with"]
            elif none_own:
                files, with_ = [], built_with
            else:
                if carried:
                    print("  building from its tag ...")
                    built = build_tagged(bk, wt, tmp / "built", epub=True, edition=s["build"])
                # one file the print and the EPUB build both list (-front.png) once
                built = list(dict.fromkeys(built))
                if point:
                    built = [f for f in built if keeps_epub_build(f)]
                r = store.freeze(s["unit"], t["tag"], t["commit"],
                                 [(f, name(f)) for f in built], built_with)
                files, with_ = built, (r or {}).get("built_with", built_with)
            if point:
                # its -front.png from its own EPUB build only (2026.12.05 listed
                # the-death-of-death-v3-cover-front.png three times: twice from
                # the v3.1 build, once from v3's print, with other bytes)
                pfiles, pwith = point_print(store, s, tmp, name, built_with)
                files = files + pfiles
                with_ = pwith if none_own else (
                    dict(with_, print=pwith) if isinstance(with_, dict)
                    else {"downloads": with_, "print": pwith})
            records = []
            for f in files:
                dest = root / name(f)
                if dest.exists():
                    print(f"  warning: {dest.name} twice in {s['name']}: the second kept")
                place(f, dest)
                records.append({"name": dest.name, "bytes": dest.stat().st_size,
                                "sha256": sha256(dest)})
            if pages:
                for f in pages["files"]:
                    place(store.dir / f["sha256"], root / f["name"])
                records += [{k: f[k] for k in ("name", "bytes", "sha256")}
                            for f in pages["files"]]
                print(f"  web pages as built by the same tools: {len(pages['files'])} file(s)")
            else:
                # the reader and the comparison page, linking to the downloads by
                # the names they have in the release
                html = fgb.build_web(bk, tmp / "web", files, link=name)
                if not html and any(Path(f).suffix == ".epub" for f in files):
                    # an ebook's edition always has its pages (the Institutes had none in
                    # 2026.12.07 and .2, and nothing said so)
                    raise SystemExit(f"release: {s['name']}: its EPUBs made no reader page: "
                                     f"build_web found none of {sorted(Path(f).name for f in files)}")
                for f in html:
                    place(f, root / name(f))
                    records.append({"name": name(f), "bytes": f.stat().st_size,
                                    "sha256": sha256(f)})
            if carried and pages and pages.get("entry"):
                old = pages["entry"]
                e = dict(old, files=records, carried=True, built_with=with_)
                e["signed_off"] = dict(old["signed_off"], signature_verified=s["signed"])
            else:
                e = entry(s, bk, records, carried=carried, built_with=with_)
            if not pages:
                store.keep_pages(s["unit"], wkey, [(f, name(f)) for f in html],
                                 {k: v for k, v in e.items() if k != "files"})
            elif not pages.get("entry"):
                store.set_entry(s["unit"], {k: v for k, v in e.items() if k != "files"})
    return e


def published(ref=f"origin/{BRANCH}"):
    """The catalog of the last published release (origin/stable's
    catalog.json), or None (none yet: a first release)."""
    r = git("show", f"{ref}:catalog.json", check=False)
    return json.loads(r.stdout) if r.returncode == 0 else None


def changed_bytes(entries, ref=f"origin/{BRANCH}"):
    """The immutability guard: each file of these entries (not the web
    pages, which may change) whose name the last published catalog has with
    other bytes, [(name, [published sha256s], new sha256)]; None when nothing
    has been published."""
    cat = published(ref)
    if cat is None:
        return None
    was = {}
    for e in cat["books"]:
        for f in e["files"]:
            if not f["name"].endswith(".html"):
                was.setdefault(f["name"], set()).add(f["sha256"])
    changed = {}
    for e in entries:
        for f in e["files"]:
            n = f["name"]
            if n in was and f["sha256"] not in was[n]:
                changed[n] = (n, sorted(was[n]), f["sha256"])
    return [changed[n] for n in sorted(changed)]


def guard(entries, accept=False):
    """The immutability guard: fails (exits) when a file of the release has
    a name the last published catalog has with other bytes, unless accepted."""
    changed = changed_bytes(entries)
    if changed is None:
        print(f"\nno origin/{BRANCH} catalog: a first release, nothing to compare")
    elif changed:
        print(f"\n{len(changed)} file(s) published before with other bytes "
              f"(origin/{BRANCH}'s catalog.json):")
        for name, was, now in changed:
            print(f"  {name}: {now[:12]}…, published {', '.join(w[:12] + '…' for w in was)}")
        if not accept:
            sys.exit("\nno release: a published name must keep its bytes. If the store "
                     "lacks what was published, `./fgb release adopt URL` freezes the "
                     "files Worker's bytes; to publish these anyway, make again with "
                     "--accept-changed-bytes. Nothing was committed.")
        print("  accepted (--accept-changed-bytes)")


ADOPTED = "adopted from R2"
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def fetch(url, dest):
    """GET url into dest: None, or why not ("HTTP 404", ...)."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "fgb-release-adopt"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        return None
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except (urllib.error.URLError, OSError) as e:
        return str(getattr(e, "reason", e))


def adopt_plan(cat):
    """What adopting a published catalog freezes: {"<unit>@<tag>": {unit,
    tag, commit, folder, version, names}} (a point version's print under its
    vN, its EPUBs and front covers under itself), and the wrap images
    [(cover name, its "wrap")]. Problems: [str]."""
    groups, wraps, problems = {}, [], []
    for e in cat["books"]:
        u, t, version = e["unit"], e["signed_off"]["tag"], e["version"]
        for f in e["files"]:
            n = f["name"]
            if n.endswith((".html", ".webp")):
                continue
            tag, commit = t, e["signed_off"]["commit"]
            # a print volume's point version (made_from): all its files are its vN's
            if is_point(version) and (e.get("made_from") or e.get("set") or not keeps_epub_build(Path(n))):
                tag = f"{u}/{print_version(version)}"
                r = git("rev-list", "-n", "1", tag, check=False)
                if r.returncode:
                    problems.append(f"{n}: no tag {tag} here (git fetch --tags?)")
                    continue
                commit = r.stdout.strip()
            g = groups.setdefault(f"{u}@{tag}", {"unit": u, "tag": tag, "commit": commit,
                                                 "folder": e["folder"], "version": version,
                                                 "names": []})
            if n not in g["names"]:
                g["names"].append(n)
        wraps += [(f["name"], f["wrap"]) for f in e["files"] if f.get("wrap")]
    return groups, wraps, problems


def cmd_adopt(a):
    """Freeze the bytes the files Worker serves for every download of the
    last published release (origin/stable's catalog.json), so `make` gives
    each published name the bytes readers already have."""
    from concurrent.futures import ThreadPoolExecutor
    url = (a.book or "").rstrip("/")
    if not re.match(r"https?://", url):
        sys.exit("usage: ./fgb release adopt URL [--out DIR] (URL: the public files "
                 "Worker, e.g. https://commonweal-files.commonweal-cf.workers.dev)")
    cat = published()
    if cat is None:
        sys.exit(f"no origin/{BRANCH} catalog.json: nothing published to adopt "
                 "(git fetch origin first?)")
    root = Path(a.out).resolve() if a.out else REPO / "dist" / "release"
    store = Store(root)
    groups, wraps, problems = adopt_plan(cat)
    want = {}   # name -> catalog sha256s
    for e in cat["books"]:
        for f in e["files"]:
            if not f["name"].endswith(".html"):
                want.setdefault(f["name"], set()).add(f["sha256"])
    # a record adopted before, intact, is not fetched again (the Worker never
    # changes a name's bytes)
    have = {}
    for key, g in groups.items():
        r = store.frozen.get(key)
        if (r and r.get("adopted") and r["commit"] == g["commit"]
                and {f["name"] for f in r["files"]} == set(g["names"])
                and all(map(store.intact, r["files"]))):
            have.update({f["name"]: f for f in r["files"]})
    covers = {n: w for n, w in wraps}
    for n, w in wraps:
        d = store.derived.get(have[n]["sha256"]) if n in have else None
        if d and d.get("built_with") == ADOPTED and all(map(store.intact, d["files"].values())):
            for part, f in d["files"].items():
                have[w["spine_image" if part == "spine" else part]] = f
    names = sorted({n for g in groups.values() for n in g["names"]} |
                   {w[k] for w in covers.values() for k in ("back", "spine_image", "front")})
    names = [n for n in names if n not in have]
    bad = [n for n in names if not SAFE_NAME.fullmatch(n)]
    problems += [f"{n}: not a file name" for n in bad]
    names = [n for n in names if n not in bad]
    print(f"adopting release {cat['release']} from {url}: {len(want)} file(s) in its "
          f"catalog, {len(have)} adopted before, {len(names)} to fetch")
    tmp = store.dir / ".adopt"
    tmp.mkdir(parents=True, exist_ok=True)
    got, missing = dict(have), {}

    def one(n):
        return n, fetch(f"{url}/{n}", tmp / n)
    try:
        with ThreadPoolExecutor(8) as pool:
            for i, (n, err) in enumerate(pool.map(one, names), 1):
                if err:
                    missing[n] = err
                else:
                    got[n] = store.put(tmp / n)
                    (tmp / n).unlink()
                if i % 50 == 0:
                    print(f"  {i}/{len(names)} fetched")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # each sign-off's downloads, frozen as served
    counts = {"new": 0, "same": 0, "replaced": 0, "incomplete": 0}
    for key, g in groups.items():
        if any(n not in got for n in g["names"]):
            counts["incomplete"] += 1
            problems.append(f"{key}: not frozen, {sum(n not in got for n in g['names'])} "
                            "file(s) not fetched: make builds it")
            continue
        recs = [{"name": n, "built_as": built_name(g["folder"], g["version"], n),
                 "sha256": got[n]["sha256"], "bytes": got[n]["bytes"]} for n in g["names"]]
        old = store.frozen.get(key)
        if old and old.get("commit") == g["commit"] and \
                {(f["name"], f["sha256"]) for f in old["files"]} == \
                {(f["name"], f["sha256"]) for f in recs}:
            # built here with the bytes served: its tools kept, marked as checked
            counts["same"] += 1
            old.setdefault("adopted", {"url": url, "release": cat["release"]})
            continue
        else:
            counts["replaced" if old else "new"] += 1
        store.frozen[key] = {"commit": g["commit"], "files": recs, "built_with": ADOPTED,
                             "adopted": {"url": url, "release": cat["release"]}}
    # each cover's wrap images, frozen with the cover's bytes as served
    wrapped = 0
    for n, w in covers.items():
        parts = {"back": w["back"], "spine": w["spine_image"], "front": w["front"]}
        if n in got and all(p in got for p in parts.values()):
            store.derived[got[n]["sha256"]] = {
                "color": w["color"], "built_with": ADOPTED,
                "files": {part: got[p] for part, p in parts.items()}}
            wrapped += 1
    store.save()
    differ = [n for n in sorted(got) if n in want and got[n]["sha256"] not in want[n]]
    print(f"\n{len(differ)} file(s) on the Worker differ from the catalog of {cat['release']} "
          "(the Worker's bytes are frozen: a published name keeps them):")
    for n in differ:
        print(f"  {n}: served {got[n]['sha256'][:12]}…, catalog "
              + ", ".join(h[:12] + "…" for h in sorted(want[n])))
    for n, err in sorted(missing.items()):
        print(f"  {n}: not fetched ({err})")
    for p in problems:
        print(f"  {p}")
    print(f"\nstore {store.dir}: {counts['new']} sign-off(s) frozen, {counts['replaced']} "
          f"replaced by the Worker's bytes, {counts['same']} already so, "
          f"{counts['incomplete']} incomplete; {wrapped} cover(s) with their wrap images")
    if differ:
        print("next `./fgb release make` will list these against the catalog: make it "
              "once with --accept-changed-bytes (the catalog then matches the Worker)")
    errors = [n for n, err in missing.items() if err != "HTTP 404"]
    if errors:
        print(f"{len(errors)} fetch(es) failed: run adopt again (it fetches only what it lacks)")
        return 1


class ThreadOut:
    """sys.stdout (or stderr) while editions are made together: a thread's
    writes go to its own buffer while it has one, so each edition's lines
    are shown whole, in the list's order, not interleaved."""

    def __init__(self, real):
        self.real, self.local = real, threading.local()

    def write(self, text):
        return (getattr(self.local, "buf", None) or self.real).write(text)

    def flush(self):
        if getattr(self.local, "buf", None) is None:
            self.real.flush()

    def __getattr__(self, name):
        return getattr(self.real, name)


def default_jobs():
    """Editions made at a time by default: half the CPUs (each runs Typst,
    which is itself parallel, and an epubcheck JVM)."""
    return max(1, (os.cpu_count() or 2) // 2)


def run_ordered(fn, items, jobs):
    """fn(item) for each item, jobs at a time, in threads: each result in
    the items' order, the output fn printed for it shown whole just before
    (jobs=1: one after another in this thread, as printed). An exception
    other than SystemExit stops the rest (those not started never start)
    and is raised after the output of the item it came from."""
    if jobs <= 1 or len(items) <= 1:
        for x in items:
            yield fn(x)
        return
    import concurrent.futures as cf
    import io
    real = sys.stdout, sys.stderr
    out, err = ThreadOut(real[0]), ThreadOut(real[1])

    def one(x):
        buf = out.local.buf = err.local.buf = io.StringIO()
        try:
            return fn(x), buf.getvalue(), None
        except BaseException as e:      # noqa: BLE001 (raised again in order)
            return None, buf.getvalue(), e
        finally:
            out.local.buf = err.local.buf = None

    sys.stdout, sys.stderr = out, err
    ex = cf.ThreadPoolExecutor(min(jobs, len(items)), thread_name_prefix="fgb-make")
    try:
        for f in [ex.submit(one, x) for x in items]:
            result, text, e = f.result()
            real[0].write(text)
            real[0].flush()
            if e is not None:
                raise e
            yield result
    finally:
        ex.shutdown(wait=True, cancel_futures=True)
        sys.stdout, sys.stderr = real


def cmd_make(a):
    if not shutil.which("epubcheck"):
        sys.exit("a release needs epubcheck installed")
    colophon = colophon_release()
    if not colophon and not a.trial:
        sys.exit(f"colophon is at {fgb.git_state(fgb.HERE)}, not a release: a release "
                 "is built with released tools (--trial to try one anyway)")
    colophon = colophon or fgb.git_state(fgb.HERE)
    branch = BRANCH + ("-trial" if a.trial else "")
    rid = release_id()
    root = (Path(a.out).resolve() if a.out else REPO / "dist" / "release") / rid
    # one state per edition: a book's Classic and its Modern go out (or are
    # held back, or carried) each on its own
    states = units()
    signed = [s for s in states if s.get("tag")]
    done = [s for s in signed if s["done"] or (a.trial and s["holds"])]
    # a book changed since its sign-off goes out as it was signed off: built
    # from its tag, its folder in `stable` as tagged
    carried = [s for s in signed if s not in done and s["changed"] and
               not s["problems"] and (s["signed"] or a.trial)]
    for s in signed:
        if s in carried:
            print(f"carried: {s['name']} at {s['tag']['tag']} "
                  f"({len(s['changed'])} file(s) changed since; not signed off again)")
        elif s not in done:
            why = (f"{len(s['changed'])} file(s) changed since {s['tag']['tag']}"
                   if s["changed"] else "; ".join(s["problems"]) or s["signature"])
            print(f"held back: {s['name']} ({why})")
    if not done and not carried:
        sys.exit("no book is signed off: nothing to release")
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    entries, failed = [], []
    # downloads frozen at their sign-off, web pages built by the same tools,
    # come from the store (above); --rebuild takes nothing from it, and a
    # colophon that is not a release (a trial) keeps nothing in it
    store = Store(root.parent, use=not getattr(a, "rebuild", False),
                  write=bool(colophon_release()))
    built_with = {"colophon": colophon, "typst": typst_version()}

    parts = root / ".parts"

    def one(job):
        """An edition made into its own folder under parts (moved into root
        in the list's order, below: a name two editions give ends as the
        later one's, whatever finished first); its entry, or None."""
        i, s = job
        how = " (carried, from its tag)" if s in carried else ""
        print(f"\n== {s['name']} {s['tag']['version']}{how}")
        mine = parts / str(i)
        mine.mkdir(parents=True)
        try:
            return make_edition(s, a, store, mine, built_with, carried=s in carried)
        except SystemExit as err:
            print(f"  failed to build: {err}")
            return None

    # editions are made several at a time (-j; threads: the work is Typst,
    # Java and Python subprocesses), each one's output shown whole and its
    # result taken in the list's order, so the release is the same for any -j
    todo = done + carried
    jobs = max(1, min(getattr(a, "jobs", None) or default_jobs(), len(todo)))
    if jobs > 1:
        print(f"\nmaking {len(todo)} edition(s), {jobs} at a time ...", flush=True)
    for i, e in enumerate(run_ordered(one, list(enumerate(todo)), jobs)):
        s = todo[i]
        if e is None:
            failed.append(s["name"])
            continue
        entries.append(e)
        for f in sorted((parts / str(i)).iterdir()):
            os.replace(f, root / f.name)
    shutil.rmtree(parts, ignore_errors=True)
    # a name two editions both give a file
    seen = {}
    for e in entries:
        for f in e["files"]:
            if seen.setdefault(f["name"], f["sha256"]) != f["sha256"]:
                print(f"warning: {f['name']} is in two editions with other bytes")
    if failed:
        sys.exit(f"\nno release: {', '.join(failed)} failed a gate (above). A signed-off "
                 "book that no longer passes needs fixing and a new sign-off.")
    # a book's Classic and Modern side by side, the Classic first
    entries.sort(key=lambda e: (e["book"], e.get("edition") == MODERN))
    # page counts, trims and cover wraps, so a site never opens the PDFs
    for name in printfacts.add(root, entries, sha256, wrap=store.wrap):
        print(f"note: {name}: its size does not fit its trim: no wrap images")
    md, js = catalog(rid, entries, colophon, a.trial)
    (root / "CATALOG.md").write_text(md, encoding="utf-8")
    (root / "catalog.json").write_text(js, encoding="utf-8")
    # for books.freely.giving's sync (export.py)
    __import__("export").site_manifest(root)
    sums =[f"{sha256(f)}  {f.name}" for f in sorted(root.iterdir()) if f.is_file()]
    (root / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    # a name published once keeps its bytes (the files Worker never
    # overwrites one, and a reader's download must match SHA256SUMS)
    guard(entries, getattr(a, "accept_changed_bytes", False))
    extra = [] if a.trial else [(REVISIONS.relative_to(REPO).as_posix(),
                                  record_release(rid, done + carried))]
    commit, new = stable_commit(rid, done, md, js, branch, extra, carried)
    rel = root.relative_to(REPO) if root.is_relative_to(REPO) else root
    print(f"\nrelease {rid}: {len(done) + len(carried)} book(s) in {rel}"
          + (f", {len(carried)} carried at their sign-off" if carried else ""))
    for e in entries:
        print(f"  {e['unit']} {e['version']}: {len(e['files'])} file(s)")
    print(f"`{branch}`: {'new commit' if new else 'unchanged at'} {commit[:12]}")
    if a.trial:
        print("a trial: nothing to publish (git branch -D stable-trial when done with it)")
        return
    if out("rev-parse", "--abbrev-ref", "HEAD") != "main":
        print("note: made from a branch other than main")
    print(f"\n{REVISIONS.relative_to(REPO)} has the release: commit it on main.")
    print("\nto publish it (nothing has been pushed):\n"
          f"  git push origin {BRANCH}\n"
          f"  git tag -s {rid} {BRANCH} -m 'Release {rid}' && git push origin {rid}\n"
          f"  gh release create {rid} --verify-tag --title 'Release {rid}' "
          f"--notes-file {rel}/CATALOG.md {rel}/*")


def main(a):
    if a.action in ("sign", "make") or getattr(a, "check", False):
        try:
            packages.setup()
        except packages.PackageError as e:
            sys.exit(f"fgb: {e}")
    fn = {"status": cmd_status, "record": cmd_record, "sign": cmd_sign,
          "make": cmd_make, "ready": cmd_ready, "adopt": cmd_adopt,
          "lock": cmd_lock, "unlock": cmd_lock}[a.action]
    sys.exit(fn(a) or 0)

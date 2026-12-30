# colophon — working notes

colophon is the Freely Given Books pipeline for early printed sources: an
EEBO-TCP or Evans transcription, or a CCEL text, becomes an enriched TEI
master with every editorial decision inline, and the TEI becomes Typst
chapters, a print PDF checked against Lulu's rules, and an EPUB 3. It was
built on William Perkins' *Christian Oeconomie* (1609, EEBO-TCP `A09377`)
and *The Anatomy of Simon Magus* (1700, `A25330`, a heavily edited edition
brought into the pipeline after it was finished), and grew with every book
since.

colophon works on a books repository (`books/<author>/<book>/`, the Typst
templates in `typst/fgbooks-typst`), where it is checked out as the
`colophon/` submodule; `library.py` says how it finds that repository.
Paths below are from the books repository's root. Run it through that
repository's `./fgb`. Notes on the books themselves (where texts come from,
the editor's preferences, the review) are in the books repository's
`CLAUDE.md`.

## Architecture: TEI is the master, Typst is a view

```
TCP transcription (untouched)          books/<author>/<book>/source/<ID>.tcp.xml
        │  colophon/build_tei.py  (+ reviewed Typst chapters, optional)
        ▼
enriched TEI edition                   books/<author>/<book>/source/<book>.tei.xml
        │  colophon/tei_extract.py
        ▼
Typst chapters / PDF                   chapters/typ/*.typ, <book>.typ

enriched TEI edition
        │  colophon/tei_epub.py (+ ebook-front.html, cover, CSS,
        │                           extra .typ/.html pages via --before/--after)
        ▼
EPUB 3                                 <book>.epub
```

`build_tei.py` is the command; its stages are the modules of `teibuild/`, in
the order they depend on each other: `settings` (the book's `editorial.py`,
read as `S.NAME` because a book rebinds them), `words`, `tokens`, `state`,
`emit`, `machine` (the `#auto` pass), `align`, `decisions` (`#editor`),
`spacing`, `emphasis`, `structure`, `notes`, `header`, `marking`, `report`.

`tei_epub.py` gets its XHTML from `tei_to_html.py`, which reuses
`tei_extract.py`'s renderer (the `R` class; its
output methods `esc`/`emph`/`sup`/`footnote` are what the HTML subclass
overrides), so the ebook and the Typst chapters cannot drift apart.

- The **untouched TCP file** is provenance. Never edit it.
- The **enriched TEI** holds the 1609 text *and* every editorial decision
  inline, so one file yields either reading:
  - `<choice><orig>mariage</orig><reg resp="#auto">marriage</reg></choice>` spelling
  - `<choice><orig>Heere</orig><reg resp="#editor">Here</reg><reg resp="#auto">Heer</reg></choice>`
    an editor overriding the machine (editor's reg first, machine's kept)
  - `<choice><abbr>fro̅</abbr><expan>from</expan></choice>` macron abbreviations,
    `y<hi rend="sup">e</hi>` → `the`
  - `<supplied reason="illegible" cert="high" resp="#auto">eu</supplied>`
    letters lost to bad print, with an XML comment giving the evidence and
    the TCP `<gap>` kept inside
  - `<list type="numbered" change="#review">` run-in "I. … II. …" set out as
    lists, printed numerals kept in `<label>`
  - `<head type="edition">` this edition's section title, printed head kept;
    `<head type="short">` its running-head form
  - `reg/@type`: spelling, case, punctuation, spacing, grammar (archaic
    forms modernized: thou, hath, -eth), reference (a scripture reference
    restyled, "Heb. xii. 5" → "Heb 12:5", the same book and numbers:
    `refstyle.mark_readings` types the editor's readings inside one),
    emendation (another word, a word added or removed, a changed number; "wording" in `tei_review.py`); a `reg`
    may hold `<hi>` (italic words of the reading) and `<anchor>`s
  - notes: `note/@target` → `<anchor>` where the edition moved the note
    (it stays where it was printed for the orig layer);
    `note[@ana="#edition-only"]` added by the editor,
    `note[@ana="#print-only"]` dropped
  - `hi[@ana="#print-only"]` italic in print, roman in the edition;
    `hi[@ana="#edition-only"]` the other way round
  - `@prev`/`@next` blocks the edition runs together (both kept as printed);
    `p[@rend="quote"]` a paragraph the edition sets as a quotation;
    `p`/`q[@rend="inset"]` one it sets off, indented both sides (the review's
    `#block(inset: (x: 1em))[...]`); `p[@rend="center"]` centered in the
    source (CCEL's class="Centered"), `#align(center)[...]` in the edition;
    `trailer[@ana="#in-edition"]` a "FINIS." the edition keeps (one it
    leaves out is not aligned, so words added at the end are not lost)
  - lists the review shapes (Sibbes): `list/@rend` a numbering of its own
    (`"a)"`, `"I."`; the review's `#[ #set enum(numbering: ..., start: N) ... ]`),
    `item/@n` on the first item the number it starts from, `list/@style="indent"`
    a list set one step in under the numbered paragraph it belongs to (Gouge;
    the review's `#set enum(indent: 24pt)` in that scope, its numbers two
    first-line indents in, under its point; `ol.indent` in the ebook; a brace's
    branches, `table/@style="indent"`, the same), an item or a
    paragraph the review indents under an item moved inside it, a paragraph
    run on into a list's last item moved there (`@prev`);
    `note[@rend="mark"]` a note set with its printed mark `@n` (Gouge's *
    references between a wife's and a husband's duties; the review's
    `#footnote(numbering: (..) => "*")[...]`; the template keeps the numbers
    going),
    `@rend="run-on"` a block run on with no space between;
    `epigraph[@rend="quote"]` / `q[@rend="quote"]` set as `#quote[...]`
  - a closer with a dateline or several signatories is set one line each,
    signatories first (orig layer: as printed)
  - a closer of words only, no signature (Bunyan's "Amen."), a paragraph of its own
  - headings the edition adds (Brooks, `EDITION_HEADINGS`):
    `label[@type="head"][@n=level][@ana="#edition-only"]` before the block
    they stand over; the review's `=` lines below the file title
  - `lg[@rend="paragraphs"]` verse set a line to a paragraph;
    `item[@rend="paragraph"]` a printed item set as a paragraph;
    `list[@type="bulleted"]` a bullet list the review makes;
    `list[@rend="inline"]` a printed list run into its sentence;
    `CLOSER_PLAIN` salutes and signatures as plain paragraphs (run on, split)
  - `SKIP_BLOCKS(root)` in `editorial.py`: loose blocks the edition leaves
    out (most of a long dedication), kept in the TEI; a layout file's
    `"part"` is a part page before it in the ebook
  - a layout file's `"subtitle"`: a printed head set as a centred line under
    the title (Bunyan's preface dedication), aligned like a paragraph
  - Gouge: `head[@prev]` a printed head the edition runs on into the
    paragraph before (a sentence the TCP made a heading); `head[@next]` a
    run-in head (`RUN_IN_DIVS`) set as its paragraph's opening words, not
    bold; `p[@rend="epigraph"]` a paragraph holding a scripture text set
    as an epigraph (the review's centred `#align(center)[ #block ...]`);
    `cell[@rend="nested"]` a brace branch set under the branch before;
    `table[@rend="inline"]` a brace read into one sentence;
    `table[@rend="parallel"][@n]` (`PARALLEL_TABLES`) two printed tables
    "laid even one against another" (the parallel of duties), set as two
    columns item against item: `#[ ... ] <parallel>` in the chapters (the
    template's `parallel`), a paired `table.parallel` in the ebook;
    `item[@change="#review"]` (no `@rend`) a paragraph printed after a list
    that the review carries on as its next item ("4. Good will", a brace,
    after items 1-3: the brace's label is the item's text, its branches a
    list under it; the orig layer sets it as the paragraph it was);
    a brace's branches the print does not number (Gouge's "Obey / Serve")
    read as "-" items, a plain list (`layout.printed_number`; the book sets
    its own marker), numbered ones as "+";
    `seg[@type="after-list"]` words printed at the end of a list's last
    item that the edition sets after the list as a paragraph;
    `RUN_IN_PLAIN` (editorial.py) run-in heads of these division types set
    as plain paragraphs (Gouge's questions, as 1622 prints them); blocks the
    review deletes whole (margin matter moved into a note) stay, emptied,
    and the paragraph runs on past them
- The header (`editorialDecl`, `respStmt`, `revisionDesc`) documents the
  rules and who `#auto` / `#editor` are. It validates against `tei_all`.
- **Typst is replaceable.** Anything that reads XML can produce LaTeX, HTML
  or EPUB from the same file.

## CCEL (ThML) sources

**CCEL** (ccel.org; first book: Spurgeon, *All of Grace*). Take the ThML,
not the plain text: `https://www.ccel.org/ccel/<letter>/<author>/<work>.xml`
(e.g. `.../s/spurgeon/grace.xml`), kept untouched as
`source/<work>.thml.xml`. It plays the TCP file's part: every tool reads the
source through `colophon/sources.py`, which converts ThML in memory with
`thml_to_tei.py` (div1 → chapter, blockquote/verse → `quote`, scripRef →
`ref[@cRef]`, the title page → `front/titlePage`), so there is no converted
copy. The text is kept exactly; CCEL has no page or line information, and
the header says the TEI is paragraph-faithful. A modern text sets
`MODERNIZE = False` (no early-modern spelling or case rules) and
`TYPOGRAPHY = True` (ASCII quotes curled as Typst curls them, `--` as
`DASH`, as `#auto` punctuation readings), and `QUOTE_BLOCK = True` when
the print template sets `#quote` as a block (the ebook uses `<blockquote>`). A Modern English ebook, made from `chapters/modern` by Typst's HTML export, sets every `#quote` as `<blockquote><p>` too (`tei_epub.LAYOUT_SHOW`; before, Typst set it inline with quotation marks of its own, doubling the text's: "““Lie passive ...””" in Morning and Evening, the editor 2026-12-10, and in every Modern with block quotations).

*The Pilgrim's Progress* (`.../b/bunyan/pilgrim.xml`, both parts) added:
div2/div3 → nested `div[@type="section"]` (the layout cuts files from
them), CCEL's contents and index divs (`SKIP_DIVISIONS`, which may also
name `titlePage`), a paragraph opening with a small-caps "Name:" →
`sp/speaker` + `p` (dialogue, as TCP texts encode it; rendered
"Christian: …"), other small caps → `seg[@rend="smallcaps"]` (`SMALLCAPS =
"strong"` sets them bold, for a font without small capitals), late
headings → `signed`, and footnotes. `VERSE_LINEBREAKS = True` sets verse
line by line (and keeps CCEL's `<br/>`); a ThML line's indent class (`<l class="t2">`, 0.74.0,
counted from the stanza's least indented line) becomes `l[@rend="indentN"]`, set `#h(Nem)` before
the line in the chapters (layout, not text, to the review) and N em spaces in the ebook; in a division that is mostly verse
(`layout.verse_division`: the Apology, the Conclusion) stanzas are plain
paragraphs, not `#quote`s.

Owen's *Mortification of Sin* (`.../o/owen/mort.xml`, Goold's text) added:
a div1 of type "Work" holding the whole book is unwrapped (its div2s are
the chapters); a "Titlepage" div2 set in `p.h1`-`h4` lines; Goold's page
breaks (`<pb n>`, kept as TEI `pb`, shown in the side-by-side page);
`<argument>`, the chapter summaries Owen printed, as `argument/p[@rend="inset"]`
(set off as the review's `#block(inset: ...)`); a footnote's one `<p>`
unwrapped; CCEL's index lists. CCEL can drop a line: compare it with the
printed edition it follows (Goold's scan on archive.org) as well as with
the early text. CCEL keys some footnotes after the word space ("was
<note/>ready"); a modern text (`TYPOGRAPHY`) moves that space after the
note as `#auto` spacing readings (`note_spaces`). A word that runs over a
page is keyed whole around the break ("cha<pb/>ritatem") and stays one word
(0.96.0); a TCP text leaves out the space between two words there
("leaſt<pb/>to"), so the machine adds it (`page_break_spaces`).
`PAGE_BREAK_IN_WORDS` in editorial.py says otherwise for one book.

## Commands

`./fgb` (`fgb.py`; `./fgb --help`) is the day-to-day command; the books
repository's `CLAUDE.md` lists its uses.

`./fgb build|pdf|epub BOOK --volume N` (repeatable, or `1,3`; colophon 0.56.0) builds only those
volumes of a book in volumes (`EPUB["volumes"]`: Gouge's Domestical Duties, Calvin's Institutes), its
Classic and, where a volume has one (`"modern"` in its entry), its Modern English edition; a chosen
volume without a Modern English edition is skipped with a message. It is for working builds and drafts:
`./fgb check` still checks the whole book, and release, sign-off and `make` build every volume from one
commit and one colophon (no per-volume signing).

`./fgb build` and `./fgb release make` also make, for each EPUB (each
volume), the reader page and the public comparison page (`fgb.build_web`):
`<book>-vN-reader.html` and `<book>-vN-compare.html` in a release, linked to
each other and to the EPUB and PDF by their release names.

A book of daily readings (0.75.0; Spurgeon's Morning and Evening, the editor 2026-12-08: "that should be
the default html for this book") also gets `<stem>-daily.html` per EPUB, Classic and Modern (`daily_reader.py`,
`fgb.build_daily`, kind `daily` in `export.kind`): an EPUB is one when it has a `readings-MMDD-morning|evening`
page for every day (`is_daily`). The page opens at today's reading (morning until 3 pm), with a
Morning/Evening switch, previous/next day, a month-and-day calendar (with its Today), "Back to today" under the date (no Today button in the bar, which was crammed on a phone; the editor, 2026-12-10), the prefaces, text size
and theme, and a link to the full reader (contents and search). A Share button (0.77.0; the editor, 2026-12-08: "so people can easily share the devotional
for the day"), in the bar and under each reading, shares the reading's own link (`#december-8-evening`, so it
opens that day's reading, not the reader's today) with the title, date and verse as the message, by the
phone's share sheet (`navigator.share`), else copies them and says "Link copied". On iOS (0.77.2; the editor: "it does not work well on iOS. Works on desktop") the link goes inside
the sheet's text, as iOS's Copy keeps only the text when given text and a link; copying where the clipboard
API is refused (plain http) falls back to `execCommand("copy")` on an editable 16px textarea (iOS selects
nothing in a read-only field and zooms on smaller type); if that fails too, a panel shows the link with Copy
link, Copy with verse and Email, in place of the old `prompt()`. A computer still copies at once. Its links are `#december-7-evening`; the
EPUB's own ids (`#readings-1207-evening`) open the same reading. Title and author from the EPUB's metadata;
the Modern's bar says "Modern English" in place of the author. A Modern EPUB's verse paragraph
(`<em>“…”</em> <span>— ref</span>`) is read as the reading's text, as the Classic's epigraph is.

A book in volumes with a `parallel/` folder (0.65.0; Calvin's Institutes, the editor 2026-11-24) also gets
`<book>-vN-parallel.html` per volume (`parallel.py`): the author's own Latin and French beside the English,
one row per section (a Markdown paragraph opening "12.", a Typst one "12\\."), any column on or off (Latin +
English at first, kept in the browser), stacked on phones, the Latin editors' Apparatus folded under each
chapter. Texts in `parallel/<lang>/vol-N/<chapter>.md`; column labels and French section maps in
`parallel/sources.json`. The files are shared for sign-off (a change holds back both editions).

A **translated book** (0.85.0; EDITION-RULES §8, the editor 2026-12-13: Wyclif's and Hus's On Simony) is a
Classic in the original language, from our own ThML transcription, and a Modern that is our English
translation, division for division. Its `EPUB["lang"]` (`"la"`, `"cs"`) is passed to `tei_epub.py --lang`
(the Modern EPUB is English whatever the Classic's); `SOURCE_LABEL` in `editorial.py` names the source in
the TEI header in place of "the CCEL text"; a ThML file's `DC.Language` names its `langUsage`
(`thml_to_tei.LANGUAGES`). `build_web` gives it `<stem>-parallel.html` (`parallel.py --translated
LANGUAGE`): chapters/typ beside chapters/modern, a row per `===` division, or per
numbered paragraph ("12\\. ...") in a chapter without headings (0.95.0; Augustine's First John) (a different count stops the
build), our notes as numbers in the text and a list under each row, the original in the Latin column
whatever its language, `EPUB["parallel_label"]` under its name; its "English reader" is the Modern's.
The site shows this page in place of Then & Now (commonwealpress `editionLabels`).

`./fgb golden save DIR` (`golden.py`) builds every TEI book and keeps its
outputs as text in DIR: the rebuilt TEI, both layers, each EPUB unpacked,
the reader and comparison pages, each PDF as `pdftotext -layout` with its page
count. `./fgb golden check DIR` builds them again and lists the books that
differ (diffs in `DIR.new/DIFF.txt`). Save it before a refactor of colophon;
every step must check clean, or with a diff the editor has accepted. Two
builds of the same tree compare clean (about two minutes for all books).

`./fgb release` (`release.py`) says which books are done and makes releases
of them: a book (or its Modern English edition, below) is done when the editor's signed tag `<author>/<book>/vN`
holds (the folder unchanged since) and it passes the gates (its
`RELEASE.toml` sources' checksums, a clean folder, `verify.py`, nothing
unapplied in the review report, Lulu's rules, epubcheck). `make` builds
every done book into `dist/release/<date>/` with `CATALOG.md`,
`catalog.json` and `SHA256SUMS`, and commits the repository less every
other book folder (and its submodules) to the local `stable` branch; it
refuses a colophon that is not at a release tag (`--trial` takes it, and
unverified tags, into `stable-trial`). It pushes nothing.

Builds are deterministic (0.70.0): the same commit builds the same bytes.
`fgb.Book.epoch` (None by default) is the time a build stamps; `Book.env()`
gives each tool `SOURCE_DATE_EPOCH` with it (per run, never through
`os.environ`), which Typst takes for the PDF's dates and `tei_epub.py` for
`dcterms:modified` (its zip times are fixed). `release.py` sets it to the
built commit's time (`commit_time`): HEAD in `sign`, the tag's commit in
`make`, the tag in `build_at` (carried editions, a point version's print).
Checked 2026-12-06: two builds of a book, a print volume, a Modern edition and
`build_at` from a tag (each in its own temporary worktree) match sha256 for
sha256 (`tests/test_deterministic.py`). A working `./fgb build` sets no epoch.

**Frozen downloads** (the plan of 2026-12-06; before, 0.64.0, `make` kept each edition's last build
under its sign-off, colophon and Typst, so every colophon release rebuilt all 48 editions): a signed vN's
print PDFs, covers, EPUBs and front images are built once and never again. `sign` copies the build its gates
passed to `dist/release/.built/pending/` and freezes it once `git tag` succeeds (deletes it otherwise; with
a released colophon only); `make` takes an edition's downloads from the store (`<out>/.built/`: each file
once under its sha256, hard-linked from the release folders, and `index.json`), or builds them with the
gates and freezes them. Their key is the sign-off alone (`download_key`: tag and commit), so a colophon
release builds none of them. `index.json`: `frozen["<unit>@<tag>"] = {commit, files: [{name, built_as,
sha256, bytes}], built_with: {colophon, typst}}` (`built_as` the build's name, by which `fgb.build_web`
finds the EPUB and PDF; `name` the release name) and `web[unit] = {key, files, entry}`. The reader,
comparison and parallel pages follow the tools: `web_key` is the sign-off and a sha256 over
`epub_reader.py`, `tei_review.py`, `parallel.py` and every colophon module they import (found with `ast`);
when it changes they are built again over the frozen files staged under their `built_as` names (a
carried edition in a checkout of its tag, `tag_tree`). A point version's record holds its EPUBs and
`-front.png`; its print comes from its vN's record (`print_at` and a freeze only when missing). A done
edition still passes its record, site, clean and report gates; `make` skips `verify.py` (`sign` ran it on
the same commit; `make --full-gates` runs it again). The catalog gives each entry `built_with`. Every
frozen file stays in the store (only stale web pages are pruned); an index from before is migrated (its
non-HTML files become the frozen files of their sign-off). `--rebuild` takes nothing from the store and
replaces no frozen record; a colophon that is not a release (`--trial`) reads the store but writes nothing.
The wrap images `printfacts` cuts from a cover PDF (`-back/-spine/-front.webp`) are frozen with the cover
(`Store.wrap`, `derived[<cover sha256>] = {color, files: {back, spine, front}}`): cut once per cover, since a
newer Pillow, libwebp or poppler would cut other bytes under the same name (they were byte-stable between
runs on one machine, 2026-12-06, but nothing pins those libraries).

**A published name keeps its bytes** (0.71.0; the files Worker never overwrites a name, and a reader's
download must match `SHA256SUMS`). Before committing to `stable`, `make` compares every non-HTML file of
the new catalog with `git show origin/stable:catalog.json` (`guard`, `changed_bytes`; no origin/stable: a
first release, skipped; the web pages may change): a name published with other bytes fails the make,
each listed, unless `--accept-changed-bytes`. `./fgb release adopt URL [--out DIR]` (`cmd_adopt`) fetches
every non-HTML file of origin/stable's catalog from the public files Worker (a plain GET, no secret),
freezes it under its `<unit>@<tag>` (a point version's print under its vN; `built_with: "adopted from
R2"`, `adopted: {url, release}`; a record built here with the same bytes keeps its tools and is marked
adopted; one with other bytes is replaced: the published bytes win), freezes each cover's wrap images by
the cover's served bytes (colour from the catalog's `wrap`), and lists each name whose served bytes
differ from the catalog. Run again, it fetches only what it lacks; an edition missing a file on the Worker
is not frozen (make builds it). Release 2026.12.05: 445 files, 138 served with other bytes than its
catalog (the rebuilt files of 2026.12.05 were never uploaded over the older ones), so the first release
after adopt needs `--accept-changed-bytes` once; its catalog then matches the Worker.

**Editions made together** (0.72.0; supersedes the WIP branch `release-speed`, 878cc3f): `make -j N`
(`--jobs`; default half the CPUs, as each edition runs Typst, itself parallel, and an epubcheck JVM) makes
N editions at a time with `make_edition` in threads (`run_ordered`): the heavy work is subprocesses
(Typst, Java, the Python page builders), and threads share the store in memory. Each edition prints into
its own buffer (`ThreadOut` over stdout and stderr), shown whole in the list's order, and writes its files
into `<release>/.parts/<n>/`, which the main thread moves into the release folder in the list's order, so
the release (catalog, `SHA256SUMS`) is the same for any `-j` (2026-12-06, all 48 editions: `--rebuild -j1`
571 s, `-j8` 235 s, `SHA256SUMS` and catalog byte-identical; a make with every edition frozen 11 s at
either). `Store.wrap` gives a cover's stored images in a fresh cut's order (back, spine, front), so a
later make's catalog lists them as the first did. The locks: `layout.RUNPY` around every `runpy.run_path` of an `editorial.py` (`fgb.Book`,
`layout.settings`; runpy swaps `sys.argv[0]` and a `sys.modules` entry while it runs);
`release.WORKTREES` around `git worktree add/remove` (`tag_tree`); `packages.ensure` one at a time;
`Store.lock` (an RLock) around whatever writes the store or its index (`freeze`, `keep_pages`,
`set_entry`, `put`, `wrap`, `save`; sha256s are taken outside it; `index.json` is written to a `.part`
and renamed); `fgb.ground_lock(cover)` around a plate cover's ground pass (a Classic and its Modern may
share `cover.typ`; its passes now write in a temporary folder, not beside the cover, so another edition's
clean gate never sees them). `release.place` links under a `.part` name and renames, so a name placed
twice at once is one whole file. `-j1` runs in the main thread, as before.

A whole version may follow a point version with nothing changed since (0.67.1; the editor, 2026-12-05):
`sign` refuses an unchanged book only after a whole version, or for another point version, so a book not yet on
Lulu signed vN.M can be signed vN+1 and its print (built from vN at a point version) becomes the revision.

**A point version for the tools alone** (0.84.0; 2026-12-12): `sign --point --tools` signs a point version
of an edition whose folder is unchanged since its last sign-off, for its ebook as colophon now builds it
(Morning and Evening's Modern, whose doubled quotation marks were fixed in colophon, not in the book; a
plain `--point` refuses an unchanged edition, so the fix stayed unpublished). It is refused unless the
EPUBs built now differ from those frozen at the last sign-off (`ebook_changes`: each EPUB's members but its
package file, whose `dcterms:modified` is the build's time; with no frozen record, built at the tag), and
the tag says "Tools: the folder as at vN; the ebook as colophon X builds it (...)". `./release` passes
`--modern` and `--tools` to `sign`, and stops, releasing nothing, when a `--point` book signs nothing.

A point version's release (0.65.1) keeps the front covers (`-front.png`) the EPUB build renders
from the covers' Typst, with its EPUBs; 2026.11.24.2 lacked them (the Institutes' covers are
their own design, so no print build makes the PNGs) and the site showed no covers.

**Site data is a gate** (0.66.0; the site owner, 2026-11-26, the editor, 2026-11-29: "make sure that info
makes it in every time"): every edition needs, in `books/publishing.toml` under its unit, a `year` (a whole
number: the date signed in the book, else its first printing) and a reader's `description`; a Modern English
edition takes its book's unless its own table gives them. A book in volumes may give `volume_descriptions`,
one per volume up to the edition's highest (a Modern's are numbered as its book's), sent as each volume's
`description` in `site.json`. `gate_site` runs with the other gates on `sign` and `make` (and on an edition
`make` reuses), and `status` lists what is missing, so books.freely.giving's sync, which uses these only for a
book new to the site, can always build the book's page from our data. A Modern English edition with no `tags`
of its own goes out as `["modernized"]`, the Classic's default `["classic"]`.

**site.json downloads from the files Worker** (0.72.1): its `download` base is the files Worker's
`/r/<tag>/` (`export.FILES_URL`, https://commonweal-files.commonweal-cf.workers.dev; `FILES_URL` in the
environment overrides it), not the GitHub release, which keeps only the record (`catalog.json`,
`CATALOG.md`, `site.json`, `SHA256SUMS`). Every file is at `download + name`: the Worker resolves the
name through that release's `SHA256SUMS` (`web/<sha>/<name>`, the flat name if its sha matches, or
`archive/sha256/<sha>`). No `paths` map; books.freely.giving's sync needs no change.

**Paperbacks as books on books.freely.giving** (0.76.0; Morning and Evening, the editor 2026-12-07/08): a
unit's `site_books` in `books/publishing.toml` (one table per volume: `volume`, `title`, `slug`, optional `year`,
`set`, `edition_of`) sends each volume to `site.json` as a book of its own with one edition (`export.site_books`),
and not the edition of no volume (the one ebook, no PDF, which the sync refuses). The Classic and Modern of a
volume share `set` (the sync's wording switch); `edition_of` names the site's own book (Michael's Morning and
Evening) that these are another edition of, for the site to list them beside it when it lists editions (his
idea). A volume with no front image (a Modern's) takes its cover's cut front (`<cover>-front.webp`). A Modern
does not take its book's `site_books`.

**Ready for audio** (0.74.1; card #236, the editor 2026-12-07): every `site.json` book entry carries
`audioReady`, books.freely.giving's flag for making an audiobook of it. It is `true` only where
`books/publishing.toml` gives the unit `audio_ready = true`, which the editor sets once the wording is final
(every later text change means re-recording); otherwise `false`. A Modern English edition has its own
(it does not take its book's). Not a gate.

**Locked editions** (0.80.0; the editor, 2026-12-10: "stop editing this book until it gets enough errors
that it gets a worthy update. This includes ebooks"): once an edition is printed, `./fgb release lock BOOK
[--modern] --reason TEXT` writes `locked = "YYYY-MM-DD"` and `locked_reason` under its unit in
`books/publishing.toml` (`unlock` takes them out). Per edition, as Classic and Modern are separate units and Lulu
books; only an edition with a sign-off tag can be locked. While locked, `sign` refuses it, whole or point
version, naming the date, reason and the count of pending edits; `status` shows "locked since DATE (N pending
edits)", and in CI a change to its files since its sign-off is a `::warning::` naming the lock. Pending edits
are `[[edit]]` entries in `books/pending-edits/<author>--<book>.toml` (one file per book; each entry's `edition`,
`classic` by default, says whose it is; `pending_edits`); at unlock they are applied in one PR and the editor signs
a whole version, a reprint. A locked edition's site.json `audioReady` is `true` (`export.audio_ready`: `locked`
or `audio_ready = true`); a Modern does not take its book's lock. `make` releases it as before: its last signed
version, from the frozen files.

`make` also records each print book's facts in `catalog.json` (`printfacts.py`, 0.63.0), so a
site never opens the PDFs: an interior PDF's file record gets `print` (`pages`, `width`,
`height` in inches), a cover PDF's gets `wrap` (`spine` in inches, the spine's average
`color`, and `back`/`spine_image`/`front`, the cover cut at the trim and spine lines into
`<cover>-back.webp` etc., 900px wide, files of the release like any other). A cover pairs with
the interior of its name without `-cover`, or, for a volume, the one whose name ends the
same (`-cover-vol-1.pdf` and `-institutes-vol-1.pdf`, 0.65.1). The first step of the plan for site builds that do
not grow with the library (the editor, 2026-11-23: book files to Cloudflare R2, the site's
`/files/` redirected there by httpd).

The parallel page (`parallel.py`, 0.68.0) is the reader's page (`epub_reader.CSS` and `JS`: its bar,
contents drawer, text size and theme settings, progress) with the columns' layout, and the language switches
in the settings. With one language on (0.77.2; the editor, 2026-12-08: "when you just want one language it
stretches very wide. It should be a nice online reader like the English edition") the page is the reader's
own (`body.single`: its measure, type size and justified paragraphs, no column heads), and the bar names the
languages shown. The language switches are in the bar, beside the title (the editor: "outside of that Aa
menu"); the link to the English reader reads "English reader" ("Reader" on a phone). The comparison page (`tei_review.py`) gives a layout file's printed title under its number
(Calvin's chapters: "CHAPTER 1." over "THE KNOWLEDGE OF GOD ...") from the layout's `subtitle` heads; before,
the Institutes' compare pages showed "Chapter 1" and no title.

**Two editions, two releases** (the editor's decision, 2026-11-17): a book with a Modern
English edition is two release units, each its own Lulu paperback, signed off and held back on
its own. The Classic keeps `<author>/<book>/vN` (old tags and `books/revisions.json` keep
counting); the Modern has `<author>/<book>/modern/vN`, its own versions from v1 (Lulu's
revision N of the Modern's listing, never tied to the Classic's: `sign --modern [N] [--point]`,
a first Modern may be v2), its own `books/revisions.json` id `<author>/<book>/modern`, its own
`ready --modern` (publishing.toml `["<author>/<book>/modern"]`, where its Lulu link goes), and
its own part of `RELEASE.toml`, a `[modern]` table (`based_on`, the Classic version
its text follows; `accepted_print`; no summary of its own unless it should differ: the catalog gives it the book's), which `record` writes or adds. Each sign-off covers its
own files and the shared ones, by what each build reads (`release.classifier`: the files each
edition's print, cover and EPUB settings start from, and every file those name): Modern
`chapters/modern/`, `*-modern.typ`, `ebook-front-modern.html`; Classic `chapters/typ/`, the
Classic print file, `ebook-front.html` and `source/` (the TEI and what it is built from);
shared `editorial.py`, `cover.typ` (every `cover-modern.typ` imports it), files both print
files import (`stray-notes.typ`), CSS, `art/`, `README.md`. A change to `RELEASE.toml` counts
for the edition whose part changed; the TEI also holds the Modern back when its divisions or
headings change (the Modern EPUB takes its pages and contents from it). A Classic tag cut
before 2026-11-17 covered the Modern files too: they are ignored when comparing with it. The
Modern's gates are record, clean, print and epub (verify and report are the TEI's). `status`
shows a second line `<author>/<book> (Modern)`; `make` gives each edition its own catalog
entry (`unit`, `edition`, `lulu_revision`; the Modern's files are its PDF, cover, EPUB and
reader page, the comparison page is the Classic's) and ships a Classic alone while its Modern
is not signed off. In `stable` a folder is HEAD's when one edition is done, an edition
carried beside it has its own files as at its tag (the shared files stay HEAD's). A print
volume's Classic prints its books' Classic text: a Modern change never holds it back (its
Modern English edition, below, is held back by those instead).

**Print volumes** (colophon 0.43.0; first: Owen on Sin, 2026-11-10): a paperback made of
other books' editions, each still its own book with its own TEI, ebook and sign-off. Its
folder has no `source/`, only its print and cover files and a `volume.toml` (`title`,
`author`, `books` as `<author>/<book>`, optional `print`/`covers`); its print file
`#include`s the books' `chapters/typ`, and nothing of another book's folder
(`fgb.volume_problems`). `./fgb build`/`pdf` make its PDFs and covers with the usual Lulu and
page checks, no TEI or EPUB. In `./fgb release` it is a book with gates record, clean and
print; its `RELEASE.toml` has a `summary` and one `[[book]]` (`book`, `version`) per book,
which `./fgb release record VOLUME` writes from each book's newest sign-off (and again after
one is re-signed). It can be signed only when each named version is its book's newest,
unchanged since; the tag message says what it was made from ("Made from: Of Temptation v2
(john-owen/of-temptation/v2); ..."), and a book changed since the version named holds the
volume back (its files are listed as the volume's changes) and a release carries the volume
from its tag. **Point versions of a print volume** (0.78.0; the editor, 2026-12-09, on the
loveth fix: "I would like those all to be point released this time. Ensure Owen is good."): `sign
VOLUME --point` (and `--modern --point`) only when the volume's print is the same, page for page,
as its last sign-off's (`print_differences`, as a book's point version checks); otherwise it
refuses ("a print change needs a whole version") and cuts no tag. Its `[[book]]` entries may name
point versions (`record` writes each book's newest sign-off, `version = "v3.1"` for
`<a>/<b>/v3.1`; the record gate takes them as any other), the tag says "Made from: ... v3.1 (...)"
and "Print: the same as v2, page for page (Lulu revision 2).", `sign` freezes nothing of its own
(`release.point_keeps`: a volume keeps nothing of its own build), and `make` takes all its print
PDFs, covers and front images from its vN's frozen record (or builds them at the vN tag), named
vN, building nothing for the point version itself (`make_edition`'s `none_own`); `adopt` freezes
them under the vN; the catalog says "a point version of a print volume". In `stable` a carried volume's folder is as
tagged but its books' folders are as released, so a reader building it from `stable` after
a book was re-signed gets the newer chapters; the release's PDFs are built from the tag.

A print volume with a `-modern` print file (colophon 0.59.0; Owen on Sin's
`owen-on-sin-modern.typ`, including the books' `chapters/modern`, and `cover-modern.typ`)
has a **Modern English edition**, released on its own as a book's is: `editions()` gives it
Classic and Modern (or when a `<author>/<volume>/modern/vN` tag exists), files are whose by
`release.classifier` (`-modern` files the Modern's, `cover.typ` and `volume.toml` shared, the
Classic print file and cover the Classic's), and each edition's gates (record, clean, print)
build only its own print file and cover. Its `RELEASE.toml` gets a `[modern]` table (its own
`summary`, required; `accepted_print`) with `[[modern.book]]` entries, each book at its newest
Modern sign-off (`version = "v1"` names `<a>/<b>/modern/v1`); `./fgb release record VOLUME`
writes both lists, keeping the hand-edited text above each. The Modern volume can be signed
(`./fgb release sign VOLUME --modern`) only when each book's Modern edition is signed, newest,
unchanged since in its Modern files, and done (or holds, for `--trial`); a change to a book's
Modern files holds back only the Modern volume. `status` shows `<author>/<volume> (Modern)`,
`revisions.json` counts it as `<author>/<volume>/modern`, the catalog row is "Modern English"
with the books' Modern tags as its made-from line, its files are named as a Modern book's
(`owen-on-sin-v1-modern.pdf`, `owen-on-sin-v1-cover-modern.pdf`), and `site.json` lists it
under `print_volumes` with `unit` and `edition` "modern". Point versions as the Classic's
(print unchanged page for page only).
A volume without a `-modern` print file is as before.

A **print set** (colophon 0.89.0; Gill's Exposition, New Testament and Old) is a `volume.toml`
with `texts` in place of `books`: paperbacks made from masters that are not books of this library
on their own (`books/john-gill/exposition/<book>/`, a folder deeper than a book). One release unit
for all its volumes, print only, with its own `year` and `description` in `publishing.toml`.
`fgb.Book.texts`, `release.set_texts` and `held_with` (its masters are held, checked with verify.py
and kept in `stable` with it); `record` writes its `[[source]]` entries from the masters' TEI
headers, again whenever a source changed. `inside` is an inside margin wider than Lulu's least,
shared by the set. `note_pages = true` is for notes lettered afresh on each page, which
print_check.py cannot follow: the print file publishes `[marker's page, first page, last page]` of
each note as a `<note-pages>` metadata, and `fgb.note_faults` reads it with `typst query` (exact;
Typst's own positions). site.json leaves a set out: books.freely.giving has nothing to list it under.
A master may be **its own source** (Jerome's commentaries, our typing of the Latin with our
translation: `source/` holds only the TEI): `verify.py` checks its schema and that its links point at
something, and the set's record lists the TEI. `maker` in `volume.toml` names the set's own script that
writes its print text from the masters; `--check` says whether the text is what they give, and is part of
the verify gate. `./fgb check SET` runs both.

**References turned at the end of the build** (`REFSTYLE` in a book's `editorial.py`; `refpass.py`,
`refstyle.py --chains`; colophon 0.89.0, Gill's masters): `chapters/typ` keeps the references as
printed ("John xii. 38.") and the build's last step makes each a choice whose reading is "John 12:38".
`NO_REFSTYLE=1` leaves the step out (the build a review copy is drawn from, and verify.py's step 2).
verify.py rebuilds with the name the committed header credits, whatever the library's setting.

A **one-book volume** (`one_book = true` in `volume.toml`, opt-in; A Surprising Work of God,
the editor's decision of 2026-12-05) is one book everywhere, not a print volume of books with
their own releases. `fgb.Book.volume_epub` gives it EPUB settings (its title and author,
`<folder>.epub`, its own `ebook-front.html`, `cover.typ`, `ebook-override.css`; the Modern
with a `-modern` print file: `<folder>-modern.epub`, `cover-modern.typ`,
`ebook-front-modern.html`, the books' `chapters/modern`; `[epub]`/`[epub.modern]` in
`volume.toml` override) with `"books"`: `build_one_epub` passes the books' TEIs to
`tei_epub.py` (several TEIs: each book's divisions after a part page, `--part-title`, its
pages named `p<N>-...`, notes numbered through, each with its own settings and Typst root),
and `build_web` makes the reader and one comparison page (`tei_review.py` with several TEIs).
In `release.py` it is a book (`s["one_book"]`): `whole_books(d)` are its books' folders,
part of the unit (`unit_folders`): their changes hold it back (`unit_changed_since`), their
uncommitted files fail clean (`unit_dirty`), `report` and `verify` run on their TEIs; its
`RELEASE.toml` is a book's with the books' `[[source]]`/`[[witness]]` entries
(`record_whole`, paths `../<book>/source/...`; gate_record checks every book's
`source_files` are listed), a `summary` and a book's `[modern]` table; point versions as a
book's; `site` needs its own year and description. Its books are not candidates (`status`
leaves them out; `record`, `sign`, `ready` refuse them: `not_part_of_whole`), `stable` keeps
their folders with it (as tagged when it is carried), the catalog lists them as `parts`
(each with its fidelity), and `site.json` has the volume as a normal `books` entry, its books
none.

`./fgb coverage [BOOK]` (`coverage.py`) counts, from the TEI, how faithful an
edition is to its source: printed words (in the divisions it keeps, not
`SKIP_DIVISIONS`), the share left as printed, words changed in form
(spelling, case, punctuation), grammar or wording, words added or removed,
gaps restored or left open, notes added or dropped. The release catalog
shows it for each book.

The Typst templates (`@local/fgbooks:X.Y.Z`, `@local/fgbooksLBCF:...`) are
tags in the `typst/fgbooks-typst` submodule; `./fgb` unpacks the imported
versions into `~/.cache/fgb-typst/packages` and sets `TYPST_PACKAGE_PATH`
(`colophon/packages.py`; `./fgb packages` lists them). Run Typst through
`./fgb`, or set that variable, so builds use the pinned versions.

Print PDFs are checked against Lulu's interior rules as they are built
(`colophon/print_check.py`, measured on the rendered pages): nothing
within 0.5in of the trim (running heads and page numbers included), and
the inside margin Lulu's for the page count (0.625in for 61-150 pages, 1in
for 151-400, 1.125in for 401-600). It also warns when a footnote's text is set on
another page than its marker (Typst's widow control can carry the marker's
line over after placing the note; a crowded page can push the note on), or broken over a page
(`split_footnotes`: small lines at a page's foot, from the notes' left edge, over its first note; 0.77.1:
lines that start in from that edge are a small two-column table's, Owen's antithesis in The Death of
Death, which the template lets run over pages row by row, not a note's end; 0.77.4: only lines under the page's
last line of text are notes, so small type set in the text with text under it, Owen's inset arguments
(D-019) in A Day of Sacred Rest, is not read as one; 0.80.1: a line opening with a verse, "4:10", the end of "Heb 4:10" carried over in Owen's argument at the foot of the Modern's p. 211, is no note's number), and lists
page-fit faults (`page_layout_faults`, from each line's type size and weight by
`pdftohtml -xml`): a heading left at a page's foot, alone or with one line of its
text, and a chapter ending on one to four lines (the book's last chapter too, its end the last page with
text: Rutherford's Letters Vol. II ended on two lines and a footnote, which the check missed before, 2026-12-19; and a piece opened by a larger title than the chapters', such as the Letters' preface before Ad Lectorem over 20pt letter heads, when the page before it carries a running head). Those are warnings ("page: ..."),
not a release gate yet: on 2026-11-08 they found A Divine Cordial p. 126 ("Increasing
Love to God" over one line) and 2-4 line chapter endings in most books. Template 0.5.3 puts the running head at
0.5in (top margin 0.9in, bottom 0.6in); 0.5.4 keeps level 3/4 headings with
their text; the trim is 5.5x8.5 unless a book sets `page-width`/`page-height`.
A book sets its inside margin in `page-margin`. A cover
(`scripts/panel_cover.typ` in the books repository) is compiled with its
interior's page count and trim (`--input pages=N trim-width=W
trim-height=H`; `interior_of` pairs `cover-vol-2.typ` with `...-vol-2.typ`),
so its spine, Lulu's `pages / 444 + 0.06in`, cannot go stale.

The underlying scripts, for anything else, run in colophon's environment
(`colophon/.venv`, which uv keeps to `uv.lock`; any `./fgb` run or
`uv sync --project colophon` makes it), written `$PY` here:

```sh
PY=$PWD/colophon/.venv/bin/python     # from the books repository's root

# enriched TEI from the TCP file, folding in reviewed Typst chapters
$PY colophon/build_tei.py source/A09377.tcp.xml source/christian-economy.tei.xml \
    --review chapters/typ --report source/review-report.md

# Typst chapters (dedication.typ, chapter-NN.typ) from either layer
$PY colophon/tei_extract.py source/christian-economy.tei.xml chapters/typ --layer reg
$PY colophon/tei_extract.py source/christian-economy.tei.xml out/orig --layer orig
#   --expand          orig layer: fro̅ -> from
#   --show-gaps       orig layer: show illegible print as transcribed (•)
#   --mark-supplied   wrap reconstructed letters in ⟨ ⟩
#   --only-auto       reg layer: machine pass only (audit what the review changed)

# EPUB 3 straight from the TEI (no Calibre); full command in the book's README
$PY colophon/tei_epub.py source/christian-economy.tei.xml christian-economy.epub \
    --title "Christian Economy" --author "William Perkins" \
    --front ebook-front.html --cover cover-front.png --css ebook.css
# or the whole book as one XHTML file, to preview in a browser
$PY colophon/tei_to_html.py source/christian-economy.tei.xml preview.html
# side-by-side reading copy: printed text | edition, every change marked
# (hover a word for printed / machine / editor readings); read-only
$PY colophon/tei_review.py source/christian-economy.tei.xml side-by-side.html
#   --before/--after FILE   modern pages (.typ or .html), as for tei_epub.py
#   --public --title T --reader URL   the page for readers (a release's
#                           <book>-vN-compare.html): presets (Just read /
#                           Wording changes / Every change), a toggle and count
#                           per kind of change, an "About this page" note,
#                           "by rule" for the machine's changes, no file paths;
#                           a CCEL book compares with "the CCEL text"
# a reader page for the web, one design for every book, made from the EPUB
# (so it reads as the ebook does): contents drawer, text size, paper / light /
# dark, notes in a card, place remembered; self-contained but for the
# fetch(bible) enhancer (scripture references open the passage, BSB only;
# --bible none leaves it out)
$PY colophon/epub_reader.py book.epub book-reader.html --compare C --epub-link E --pdf P

# a copy against the early text and a modern witness: likely slips
$PY colophon/slips.py source/<book>.tei.xml witness.pdf   # or .epub, .txt, a .typ folder
# odd spacing, punctuation, quotes, swallowed semicolons in chapters/typ
$PY colophon/sweep.py books/<author>/<book> [--early]
# scripture references: verses that don't exist, quotes that don't match (KJV/BSB)
$PY colophon/refs.py books/<author>/<book> --quotes [--bible bsb]
# scripture references in the edition's style (Heb. xii. 5 -> Heb 12:5, the
# book spelled out where the sentence reads it: "in Romans 8:28"; ver. -> v.)
# in chapters/typ, then ./fgb sync: the readings become reg[@type="reference"]
$PY colophon/refstyle.py books/<author>/<book> --write [--report FILE]

# end-to-end check: rebuild matches committed TEI, round trips, compile
$PY colophon/verify.py books/william-perkins/christian-economy
```

There used to be a Typst-native reader, `tei.typ`
(`#tei-division(xml(...), 1)`). It matched `tei_extract.py` for Perkins but
never learned the later encodings, so it was removed; it is in git history
(commit f1a3e0e) if Typst ever needs to read the TEI directly again.

Book settings live in the book's `source/editorial.py`, next to the TCP
and TEI files, read by `build_tei.py`, `tei_extract.py` and
`tcp_structure.py`: `MACRON_M`, `GAP_FIXES`, `LOWERCASE_COMMON_NOUNS`,
`REPORT_NOTES`, `SKIP_DIVISIONS` (printed divisions the edition leaves out),
`TYPST_PREAMBLE` and `TYPST_HEADING` (e.g. `"#chapter[{title}][{short}]"`
for a book with its own heading macro), `TYPST_EPIGRAPH` (0.73.0; Spurgeon's Morning and
Evening: `"#text-line[{verse}]\n\n#text-ref[{ref}]"`, a layout file's scripture epigraphs set
with the book's own macros, each field a block of its own so the review lines it up with its
printed paragraph, the verse with its printed italics; a layout file's `"epigraph"` may be a
list of (reference, verse) pairs, and `"epigraph_after"` sets each reference after its verse,
in print, ebook and side-by-side), `LAYOUT`/`DIV_LEVELS`/`RUN_IN_DIVS`
(any other shape, see `layout.py`). Machine-pass switches, all off by
default (Gouge turns them on): `SPELLING` (the book's own words over the
shared table, e.g. "domestical"), `MODERNIZE_NOTES`, `LATIN_RUNS` (Latin
found per run of 4+ words and left as printed), `DROP_FOREIGN_GAPS`,
`GAP_NOTES` (text for a missing-pages or unrestorable gap), `KEEP_DOUBLED_ETH` (committeth, untie, Joses kept; set it in every new book), `EXPAND_ETC`
("&c." -> "etc."), `DROP_CAP_CASE` ("AS there" -> "As there"; `"opening"`, 0.74.0, a layout book, modern texts too:
the capital words opening each layout file's first paragraph after its drop cap, "ISRAEL’S weary",
"JESUS CHRIST is", as `#auto` case readings, Israel’s, Jesus Christ, the rest lowercase but "I"
and `DROP_CAP_NAMES`; Spurgeon's Morning and Evening) and
`ITALIC_SENTENCE_QUIRK` (`True`, the Perkins/Simon Magus rule; Gouge
`"after-stop"`). `OPENING_SMALLCAPS` (Keach): each division's first word,
printed in capitals after a drop cap (GOD, COnsider), wrapped in
`seg[@rend="smallcaps"][@type="opening"]`; with `SMALLCAPS = "smallcaps"`
it prints `#smallcaps[God]`. `DIAGRAM_LISTS(root)` (Perkins): the lists that
are diagrams (genealogies printed as trees), `list[@rend="diagram"]`, set
whole like an illustration in a `#[ #show: block.with(breakable: false) ...]`
scope (two side by side, nothing between, in one); `ul.diagram` in the ebook. `EMENDATION_PAIRS` (printed, reading) word pairs, lowercase, that the classifier would call spelling because they look alike but are another word (Perkins: intercession -> intermission): recorded as emendations. A `SMALLCAPS_PHRASES` entry found more than once (0.74.0) is
settled by the innermost element (the same words in a block and the italic run inside it), then by
the one printed in the entry's case ("Brethren, pray for us" over a reading, "BRETHREN, PRAY FOR
US" in it). A `GAP_FIXES` entry may carry a fourth item, the resp
(`"#editor"` for a gap filled by hand).

Tables are read the way early printers meant them (`layout.table_reading`):
a brace (a cell spans rows) column by column, labels as lines and branches
as a `+` list; a row-wise table row by row; a table interrupting its
sentence inline. A paragraph is split around a block table or list. The
machine records the tidying (item numbers, trailing commas, capitals, the
closing stop) as readings.

## OCR and the light pass (`ocr/`)

A scan is a bundle folder (`source/<scan>.pdf` or page images; pages,
each engine's reading and a manifest with the scan's checksum, the render
and every engine's settings; see `ocr/__init__.py`). One engine at a time:

```sh
./fgb ocr run BUNDLE tesseract [FIRST LAST]   # CPU; .txt, .tsv word boxes, .hocr
./fgb ocr run BUNDLE kraken --alto            # GPU; needs $FGB_KRAKEN, $FGB_KRAKEN_MODEL
./fgb ocr run BUNDLE glm                      # GLM-OCR through Ollama ($FGB_OLLAMA)
./fgb ocr run BUNDLE paddle --lang la         # PaddleOCR PP-OCRv6 ($FGB_PADDLE_PYTHON); .txt, .json boxes
./fgb ocr run BUNDLE paddlevl [--limit 180]   # PaddleOCR-VL, the page whole; watchdog for hung pages
./fgb ocr export BUNDLE kraken                # <bundle>.kraken.witness.txt beside it
./fgb collate BOOK OUT_DIR W1.witness.txt W2.witness.txt [--agree N]
./fgb crops OUT_DIR/candidates.json BUNDLE OUT_DIR/crops [--boxes auto|paddle|tesseract]
```

`collate` is the light pass for a TCP book (lesson 17): its orig layer
against OCR witnesses of the same print; `extra.md` (words the TCP lacks,
or another word) and `nearmiss.md` (one-word swaps the first pass would
take for spelling), and `candidates.json` for `crops`, which cuts each
candidate's printed lines from the page (PaddleOCR's line boxes when the bundle has a `paddle`
run, else Tesseract's word boxes, the older way; `--boxes` chooses) into
contact sheets to read. Confirmed slips go in the supplement's
`<corrections>`. It reproduces the Perkins collation of 2026-11-01 exactly.
Runs are resumable; every output belongs under `work/<book>/`, never a temp
folder.

**PaddleOCR** (2026-12-17; the editor's friend's suggestion, measured on the books repository's
`work/ocr-bench`: 65 checked pages of Wyclif 1898, Hus 1907, Lex, Rex 1644 and Sinners 1745). PP-OCRv6
(`paddle`) read better than Tesseract on every set (Latin 98.2% of words against 97.2%, Czech 98.5% against
97.4%, Lex, Rex 72.9% against 65.3%) at under a second a page, so it is the second engine beside Kraken.
PaddleOCR-VL (`paddlevl`), a vision-language model reading the whole page, was the best reader of old print
(Lex, Rex 88.6% against Kraken's 80.2%; Sinners 95.0% against 86.2% on the pages it finished; Wyclif 99.6%)
but weaker on Czech accents (95.0%). It can deadlock on a page (GPU idle, no answer; 8 of 20 Sinners pages
in one run, none of the same pages in the next), so `engines.watched` stops a run that has done no page
for `limit` seconds, goes on from the next page, tries the hung pages once more at the end, and records
those that hang twice in `<bundle>/paddlevl/hung.json`. Both run in their own environment, not colophon's
(paddlepaddle-gpu, CUDA): `$FGB_PADDLE_PYTHON` is its python, which runs `ocr/paddle_page.py`. Code and
models are Apache-2.0. Surya was not tried: its weights' licence (modified OpenRAIL-M) puts its terms
on the output, against the books' public-domain text.

**Which engines** (the editor, 2026-12-17: "pick the best choice that'll give us the same or better
results"; the books repository's PROCESS.md stage 1). Scored as the process uses them, a word read on
the image unless every engine agrees (`work/ocr-bench/trios.py`): errors that slip through unread and
words to read, per 100 words, against Kraken + Tesseract: Lex, Rex 5.2 / 30 (7.0 / 33), Sinners
4.1 / 20 (4.2 / 32), Wyclif 0.05 / 3.7 (0.35 / 4.4) for Kraken + PP-OCRv6 + PaddleOCR-VL, so that is
the set for roman print. On Czech both PaddleOCR models drop the háček on ď and ť (buďte as budte,
11 slips in 17 pages), which Tesseract reads, so Czech is PP-OCRv6 + Tesseract (0 slips, 4 words in
100 to read). Kraken + Tesseract stays as the fallback when PaddleOCR cannot run. Kraken's CATMuS model reads Czech accents poorly (46.9% of words; 78.1% with accents ignored): never use it on Czech.

## Proofread (`proof/`)

The policy decided with the editor on 2026-10-25 (`proof/__init__.py`),
on a local model through Ollama ($FGB_OLLAMA), GPU jobs one at a time:

```sh
./fgb proof BOOK work/<book>/proof/qwen.jsonl       # Qwen 4 flags small-word slips
./fgb gapmark BOOK work/<book>/proof/gapmark.json   # every word scored
./fgb marked work/<book>/proof/gapmark.json work/<book>/proof/read.txt
```

The flagging model is Qwen 4 (`qwen4:latest`, 35B-A3B) since 0.81.0 (the editor, 2026-12-12, card
#269): on The Young Man's Guide it found 25 real corrections in 55 minutes against Qwen 3.8 27B's 17
in 101, every flag of both settled on the page. It needs its own prompt (`QWEN4_PROMPT`: the period's
grammar is never a slip, flag only what is plainly broken, judge only the passage and never recall
the book: on a text it knows it otherwise spends its whole answer recalling the "original" and
returns nothing), `NUM_PREDICT` 8192, and a chunk whose answer still fails is asked again with
thinking off (`"retry": "think off"` on its line). `--model qwen3.8:27b` keeps the focus prompt it
was measured with. The gap marker moved to Qwen 4 too in 0.82.0: on the planted Confession its top 15%
covered 8 of 9 slips against the 27B's 7, in 13 minutes against 25 (`./fgb gapmark --model` keeps either). The benchmark runs and prompts are in the books
repository's work/qwen4-bench.

A reader settles every flag against the sources, then reads `read.txt`:
the top 15% of sentences by the marker's score and a random 5% of the rest
(its seed in the heading). `./fgb proof-bench` plants slips in a finished
book to measure a model or the marker again. Checked against All of Grace's
run of 2026-11-01: the gap marker scores chapter 1 word for word the same,
the proofread repeats every flag on unchanged text. Many sentences reach
the marker's 15.0 cap; `marked` ranks ties by their next-strongest words
(0.38.1; before, ties kept reading order and the top 15% came from the
first chapters only).

## Outline levels (`outline.py`)

Authors number points, sub-points and reasons with the same marks at every depth
(Watson's "1." throughout, Owen's "First, ... Secondly," three or four levels deep), so a
paragraph's level (`p[@rend="levelN"]`, the review's `#pad`) comes from the counting:

```sh
./fgb outline BOOK            # the tree; "?" = settle by sense, "*" = announced points
                              # reopened, "w" = from the later edition's marks
./fgb outline BOOK --write    # set the levels in chapters/typ, then ./fgb sync, ./fgb check
```

A 1 opens a level below; any other number carries on the deepest open level whose last
number comes just before it, preferring the same style (1. / (1.) / [1.] / First). A run of
short points 1..k reopened one by one ("First, ... Fourthly." then "First, In general ...")
is opened at its own level, unless its last point announces points of its own ("five chief
subtleties"). A point run in after the print's section number ("§. 16 First, ...", "§. 53 2.
That ...", "§. 29(2.) It ...": Owen's A Day of Sacred Rest; `outline.SECTION`) is counted like any other,
and the ebook's mark (and the books repository's `outline_marks.typ`) goes after the section number. A point opening in small capitals is a main head (top level). Unnumbered
paragraphs follow the numbered one before them. `source/outline.json` holds what the counting
cannot settle (`overrides`, `base`, `styles`, `labels`, `printed_heads`) and a `witness`: a
later edition marking each level differently (Goold's Owen: 1. (1.) [1.] 1st. (1st.)), matched
paragraph by paragraph, whose mark gives the depth. Each edition heading (`===`) starts its
own count from its first point, so headings over a deep outline's parts take levels out of the
indent (`--headings` proposes places; the editor's rule is at most three levels); an override
may set an unnumbered paragraph too (Owen's "These then are the ways ..." back a level up).
Below the third level the step is 1em, not 2 (`layout.level_em`). A book may instead set its outline full width with a mark naming each point's level
(`OUTLINE_MARKS = True` in editorial.py; the editor's choice for Owen, 2026-11-09): the ebook's
`tei_to_html.mark_point` puts `1.` / `(1.)` / `[1.]` before a paragraph that opens with an ordinal
word (the top level's ordinal in small capitals, a little space before each point), and the print
book file does the same with the books repository's `scripts/outline_marks.typ`. The marks are
the edition's: chapters/typ and the TEI keep the levels as before. A "Lastly" with no point counted before it at its level (0.79.0; Owen's A Day of Sacred Rest I §6,
closing §§ 2-6, which the print does not number) is left unmarked, never "1."; the print's script does the same. Checked 2026-11-08: Watson's 269 hand-set
levels reproduced exactly from his 13 overrides (without them, 2 wrong levels go unflagged);
Owen's Indwelling Sin with Goold as witness: 270 points, 8 to settle; with 16 headings in
Owen's words over chapters 7-10 and 13, every chapter within three levels.

## Rules every book keeps

`rules.py`, run by `verify.py` as step [6] (so by `./fgb check`, CI and the
release gates), turns lessons and the editor's standing decisions into
checks: `spelling_archaisms` (lesson 5), `god_capitalized` (God always
capitalized: the machine never lowercases a printed "God"; the editor may,
for a false god), `sweep_clean` (sweep.py's spacing and semicolon hits:
the books' thin-space lesson and lesson 12), `quotes_curled` (lesson 15),
`note_references` (2026-12-17: a note citing another, "see note 89 above", names it by the book's own
number, as print and ebook number notes through the book; per print file, the notes of its includes in
order, a `#footnote(numbering: ...)` mark not counted; the note named must exist, lie on the side the
note says, and share a word with it: a name inside a sentence, or a word of seven letters or more by its
first six letters, words in more than a tenth of the book's notes not counting. Wyclif's and Hus's On
Simony cited notes by their number in the chapter or by Novotný's: all 8 caught, none raised in the
library's other books; a note of another work, "Orat. ii. 70, note 1", is passed over when the book's
editorial.py names the work in `OUTSIDE_NOTES`, a list of regexes, 0.92.0).
A rule a signed book still breaks waits in `KNOWN` until that book's next
revision. `tests/test_rules.py` breaks each rule on purpose (`uv run
--project colophon --group dev pytest colophon/tests`; CI runs it).

## Review workflow

The reviewed Typst chapters remain a fine place to edit. To read the
edition against the printed text, generate `side-by-side.html` with
`tei_review.py` (above); it is read-only, and it shows which
`chapters/typ` file to edit. Re-run
`build_tei.py --review chapters/typ`: it aligns the reviewed text against
the machine pass token by token and records every difference as an
`#editor` decision (macron n/m fixes and filled-in gaps are recognized as
such). Body text and footnotes are aligned separately and notes are paired
by position and text, so a note can be rewritten, moved, added or dropped.
It also carries italics (`_…_`, `#emph[…]`), the review's exact spacing,
paragraph splits and merges, a printed "I." turned into a `+ ` item,
`#quote[…]` blocks and `#chapter[long][short]` headings. Pure layout
(`#linebreak()`, `#pagebreak()`, `#par(...)`) is not text and is not
stored, so it does not belong in `chapters/typ` at all: `./fgb check`
requires `chapters/typ` to be exactly what the TEI gives back (`//`
comment lines aside), so print and ebook cannot drift apart. Formatting
the edition wants is a TEI encoding (centered, inset, epigraph, closer) or
a template rule (headings kept with their text, fgbooks 0.5.4), never a
per-book command. The extractor writes italics as a person types them
(`#emph[We ought]`, a footnote after the run, not in it: `tidy_emph`), and
an epigraph's reference may come before the verse ("EPHES. 6. 9.") or
after it ("— Matthew 6:6"). `//` comment lines are ignored. The report
lists every decision and anything it could not apply.

**Bringing in a finished book** (Simon Magus): put the TCP file in
`source/`, give `editorial.py` the book's heading template, build with the
finished chapters as `--review`, and prove the round trip before replacing
anything: `colophon/compare.py chapters` (words, notes, italics,
headings), then compile the print book from the old and the extracted
chapters and run `compare.py pdf` (spacing-sensitive) and `cmp` on
`pdftotext -layout` (every line and page), and `compare.py epub` against
the old ebook. Only then replace `chapters/typ` with the extraction.

For *Christian Oeconomie* the reg extraction reproduces the reviewed
chapters byte for byte, except the `#linebreak()` in chapter 5 (layout). A
damaged list in the review copy of chapter 5 was rebuilt from the source
and copied back into `chapters/typ`.

## Hard-won lessons

1. **Words span inline markup.** `ci<g ref="char:EOLhyphen"/>uill`,
   `fro<g ref="char:cmbAbbrStroke">̄</g>`, `cu<gap/>ome`,
   `<seg rend="decorInit">C</seg>Hristian`, `y<hi rend="sup">e</hi>`.
   `teitok.py` tokenizes a TEI element losslessly into words that can
   contain such elements (tested: rebuild without changes is byte-identical
   to the source), so a `<choice>` can wrap the whole word.
2. **Pretty-print whitespace is not a space** when it sits between two
   `g`/`gap` siblings or is an element's leading text before a `g`/`gap`.
   Treating it as a space gives "con sent", "cu stome". The enriched file
   drops it inside words so consumers need no heuristics; `tei_extract.py`
   still guards against it for raw TCP input.
3. **Macron abbreviations are ambiguous** (n or m). `MACRON_M` in the
   book's `source/editorial.py` lists, by document order, the ones that are m; everything
   else is n. Build it per book by reading each occurrence. The review
   caught 9 wrong ones here (fron→from, conmonly→commonly); those are now
   `<expan resp="#editor">`.
4. **Illegible gaps can mostly be reconstructed** from Bible quotations,
   Latin legal maxims and context (`GAP_FIXES`, with certainty and
   evidence). Use the document's *own* spelling for the letters ("euery",
   not "every"; check word frequencies). Greek/Hebrew and citation digits
   need the page image — the editor filled 8 of those by hand.
5. **The machine keeps grammatical archaisms** (hath, doth, thou, thee, thy,
   ye, shalt, wilt, art, hast, dost): different words, not spellings. An
   edition may still modernize them (Simon Magus does: hath → has, thou →
   you); those are editor decisions (`reg[@type="grammar"]`), never
   `spelling.py` entries. Footnotes stay in original spelling in the machine
   pass (abbreviations expanded only). `rules.py` checks it
   (`spelling_archaisms`: no archaism or "-eth" made "-s" in the spelling
   tables).
6. **Sentence case rules are legacy-compatible on purpose**: first word of
   a paragraph or after . ! ? is capitalized; an italic boundary right
   after a full stop does *not* start a sentence (so "…do.] vers. 26." stays
   lowercase); a short list of common nouns is lowercased mid-sentence;
   roman numerals are left alone. Changing these rules would make an
   unreviewed rebuild differ from what was reviewed.
7. **spelling.py** is Perkins' engine merged (2026) with Gouge's: a
   letterform search (u/v and i/j swapped until the dictionary knows the
   word), more silent-e/doubled-letter patterns, `NAMES` (checked first; a
   table entry beats `DO_NOT_TOUCH`), a large `LATIN_SKIP`. Merging moved
   some Perkins/Simon Magus decisions between `#auto` and `#editor`; the
   rendered text did not change. **spelling.py misses** found by the review (bee→be ×78, lawes→laws,
   Prou→Prov, Heere→Here, bin→been, dais→days, yong→young, reade→read,
   shew→show, KJV name forms like Isaak→Isaac, Thar→Terah…) are
   now in `spelling.py`'s `MANUAL` (so this book's TEI credits them to
   `#auto`; its report is down to 8 spelling decisions, mostly in notes,
   which stay in original spelling). Context-dependent ones were left out
   (harts/hearts, Tigres, Corinthes). `bee`→`be` is a known risk: it
   mangles "Bee-hive", which the editor layer here overrides.
8. **Typst `xml()` gotchas** (from the removed `tei.typ`): paths resolve
   relative to the file that calls `xml()`, so load the XML in the book file
   and pass it in; `while` loops hit an iteration limit on a whole book, use
   recursion; adjacent string pieces keep double spaces (collapse them
   yourself); markup drops the space before `#footnote[...]` but strings
   don't; smart apostrophes are applied to markup, not strings. Only matters
   if a Typst reader of the TEI comes back.
9. **TEI validation**: `tei_all.rng` is on GitHub
   (`TEIC/TEI-Simple`), tei-c.org is often unreachable; validate with jing
   (`relaxng/jing-trang` releases); keep both in `~/.cache/fgb-tei`,
   where `verify.py` finds them. lxml's RelaxNG is too slow for
   `tei_all`. `@resp` is not allowed on `list`/`head` in that schema, hence
   `@change="#review"`.
10. **EPUB checking**: `epubcheck book.epub` (installed, needs Java); both
   EPUBs pass with 0 errors and 0 warnings. Calibre's own checker is a
   second opinion that runs headless:
   `calibre-debug colophon/check_epub.py book.epub` (ignore the Qt/GPU
   noise it prints).
11. **Check the rendered text, not just the tokens.** A comparison of
   parsed words is blind to spacing: Simon Magus matched word for word
   while printing "natura( of" for "natura (of" — the editor had turned a
   comma into "(" but the space after the comma was still in the source.
   The review parser now records the review's spaces, readings are joined
   with them, and a spacing pass records each added or removed space as a
   `reg[@type="spacing"]` choice. `compare.py pdf` catches the rest.
12. **Typst reads `#emph[x](y)` as a call** with more arguments, and a `;`
   straight after a call (`#emph[x];`) ends it and is swallowed, so the
   semicolon never prints. Any `(`, `[` or `;` straight after a markup call
   is escaped (`\(`, `\;`) by `tei_extract.py`; check against everything
   rendered so far, since an empty text part can sit in between. `rules.py`
   checks it (`sweep_clean`: sweep.py's semicolon hits).
13. **1700 printings differ from 1609 ones**: long s (`ſ`) throughout and
   `<g ref="char:V">Ʋ</g>` for capital U are letter forms, normalized by
   the machine pass (not spelling decisions); nouns are capitalized
   mid-sentence (the review lowercases them: thousands of `case`
   decisions, which `LOWERCASE_COMMON_NOUNS` could move to the machine);
   margin notes sit at the start of a quotation, and a modern edition
   moves them to its end.
14. **A `<q>` in a division can hold `<p>`s.** Only a quotation with text
   directly inside counts as a block; one made of paragraphs is walked
   into, and merges attach to the innermost paragraph.
15. **Quotes are curled per paragraph in the ebook**, after rendering,
   because an italic name and a roman "'s" are separate fragments
   (per-fragment curling gave "Simon‘s"), and only once a run-on block has
   joined (`finish()` in `tei_to_html.py`). The rule is Typst's own: it
   remembers open quotes, so `sacrificed,' wisdom` opens and `beasts,'`
   closes. The same rule makes a straight apostrophe inside a single
   quotation (`'You are Christ's,'`) close it, so a book quoting with single
   quotes types its apostrophes as `’` in `chapters/typ`. `rules.py` checks
   the result (`quotes_curled`: no closing quote set as an opening one,
   ebook and print).
16. **Pages missing from the transcribed copy** come from another copy as a
   supplement, `source/<ID>.supplied.xml` beside the TCP file, which
   `sources.load()` splices in at the gap for every tool (Gouge pp.
   191-196). The gap stays, filled empty in `GAP_FIXES` so no index shifts;
   brought-in blocks carry `@change` pointing at a revisionDesc entry naming
   the copy; new sections shift a layout's ordinal section ranges
   (`edition.json`).
17. **The TCP is not letter-perfect.** It drops words and misreads some
   (Perkins: "Lombard," and "though" left out, "of" for "or"); collating
   it with two OCR readings of the print, where both differ, finds them.
   Each one, read on the
   page image, goes in the supplement as a `<corrections>` `<fix pb before
   tcp print after evidence/>` (`pb` the printed page, or the image,
   `pb="tcp:3442:3"`, on a page the print left unnumbered); `sources.load()` sets the printed words as
   `seg[@type="transcription"]` (the TCP's reading and the evidence in a
   comment inside), so the orig layer is the print and `verify.py` [3]
   still compares it with the source as loaded. Not every odd TCP word is a
   slip: Perkins' "aud" (twice) is a turned n in the print, kept in orig and
   corrected in reg.
   The margin's section numbers (TCP `label[@type="milestone"]`, keyed in the
   middle of a line) are lifted to the head of their paragraphs, corrected and
   completed by the supplement's `<sections>` (`sources.sections()`): Owen's
   Communion with God, drawn by the books' `scripts/section_marks.typ`.

## Books in other languages (0.91.0)

`translation.py` (`./fgb translation new|check|build|follow`) works on
`translations/<lang>/<author>/<book>/` in the books repository, a tree of its own so that it
never holds back a signed English edition; `release.py` leaves it out of `stable`.

- `new` copies an English edition's chapters to be translated over, and writes the print file (the
  chapters in the English print file's order, with its part titles and `<short>`/`<kicker>` marks),
  the front page and `translation.toml`. Imports of a book's own helper files are named from the
  repository's root.
- `check` compares paragraphs (blank-line blocks), heading levels and footnotes file by file. A
  chapter whose English has changed since (`[follows]`, SHA-256) is listed, not failed.
- `build` uses the English TEI for the ebook's order, as the Modern does: `tei_epub.py --chapters
  --lang --labels --translator`. The layout's own words (part pages, kickers, short titles) come from
  `[layout]`. `OUTLINE_MARKS` is off, because it finds a point by the English words "First",
  "Secondly".
- An ebook in a right-to-left language says so on each page and in its spine (`is_rtl`).
- Not done: books in volumes, print volumes and sets, sign-off and release, the web pages
  (`epub_reader.py`'s own words are English).

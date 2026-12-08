"""The daily reader: a book of readings for each morning and evening of the year (Spurgeon's
Morning and Evening) as one self-contained HTML page, <stem>-daily.html beside the reader.

It opens on today's date (Morning until 3 pm, Evening after), with a Morning/Evening switch,
previous/next day, a month-and-day picker, a Today button, and links (#march-14-evening) for
bookmarks and sharing. The paper/light/dark themes, text size and colours match colophon's
epub_reader.py, and the settings are remembered in the browser (the page the editor approved,
2026-12-06; its look and behaviour are unchanged).

The text is the book's reading text, taken from the built EPUB (the TEI's reg layer, as colophon
renders it for the ebook): modern spelling, references restyled, Spurgeon's capitals in small
capitals, the drop-cap words in ordinary case, hymn lines indented as printed (em spaces). The
prototype read the two transcriptions, the as-printed layer (daily_reader-prototype-thml.py).

Its EPUB's pages are named readings-MMDD-morning|evening.xhtml (and front-preface-morning|evening
for the prefaces); `is_daily` says whether an EPUB is one. A link to #readings-1207-evening (the
EPUB's and the reader's ids) opens that reading as #december-7-evening does.

usage: daily_reader.py BOOK.epub OUT.html [--reader URL] [--edition LABEL]
"""
import argparse
import html
import json
import re
import zipfile

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def inline(s):
    """EPUB inline XHTML -> the page's: small capitals as .sc (lowercase letters, set in small
    capitals by the page's CSS, as the prototype did), note references as plain superscripts."""
    s = re.sub(r'<span class="smallcaps">(.*?)</span>',
               lambda m: f'<span class="sc">{m.group(1).lower()}</span>', s, flags=re.S)
    s = re.sub(r'<a class="noteref"[^>]*>(<sup>.*?</sup>)</a>', r'\1', s, flags=re.S)
    # spaces collapsed, but not the em spaces that indent a hymn line as printed
    return re.sub(r"[ \t\r\n]+", " ", s).strip(" \t\r\n")


def body_html(sec, notes):
    """a reading's (or preface's) blocks after its heading: [(kind, html)]"""
    out = []
    for m in re.finditer(r'<div class="epigraph">(.*?)</div>|<blockquote>(.*?)</blockquote>|'
                         r'<p(?: class="([^"]*)")?>(.*?)</p>', sec, re.S):
        if m.group(1) is not None:
            for t, r in re.findall(r'<p class="epigraph-text">(.*?)</p><p class="epigraph-ref">(.*?)</p>',
                                   m.group(1), re.S):
                out.append(("text", inline(t)))
                out.append(("ref", inline(r)))
        elif m.group(2) is not None:
            lines = []
            for p in re.findall(r"<p>(.*?)</p>", m.group(2), re.S):
                for line in re.split(r"<br\s*/>", p):
                    line = inline(line.strip(" \n\t")) if line.strip(" \n\t") else ""
                    lead = len(line) - len(line.lstrip(" "))
                    if line:
                        lines.append(" " * lead + line.lstrip(" "))
            out.append(("verse", lines))
        else:
            # the Modern English EPUB sets a reading's verse as a paragraph: the verse in italics,
            # then its reference: <p><em>“…”</em> <span …>— Song of Solomon 4:16</span></p>
            v = re.fullmatch(r'\s*<em>(.*?)</em>\s*<span[^>]*>\s*[—–-]\s*(.*?)</span>\s*', m.group(4), re.S)
            if v and not any(k == "p" for k, _ in out):
                out.append(("text", inline(v[1])))
                out.append(("ref", inline(v[2])))
            else:
                out.append(("p", inline(m.group(4))))
    for n, t in notes:
        out.append(("note", f"<sup>{n}</sup> {inline(t)}"))
    return out


def section(xhtml):
    sec = re.search(r"<section[^>]*>(.*?)</section>", xhtml, re.S).group(1)
    sec = re.sub(r"<h\d[^>]*>.*?</h\d>", "", sec, count=1, flags=re.S)
    notes = re.findall(r'<aside[^>]*class="note"[^>]*><p><a [^>]*>(\d+)\.</a>\s*(.*?)</p></aside>',
                       xhtml, re.S)
    return body_html(sec, notes)


def reading(blocks):
    """the page's data for one reading: {"h": [{"t", "r"}], "b": [["p", html] | ["v", [lines]]]}"""
    h, b, text = [], [], None
    for kind, x in blocks:
        if kind == "text":
            text = x
        elif kind == "ref":
            h.append({"t": text, "r": x})
        elif kind == "p":
            b.append(["p", x])
        elif kind == "verse":
            b.append(["v", x])
        elif kind == "note":
            b.append(["p", f"<small>{x}</small>"])     # the one footnote (December 20 Morning)
    return {"h": h, "b": b}


READING = re.compile(r"readings-(\d\d)(\d\d)-(morning|evening)\.xhtml$")


def is_daily(epub):
    """whether an EPUB is a book of daily readings (a page for every morning and evening)"""
    with zipfile.ZipFile(epub) as z:
        return sum(1 for n in z.namelist() if READING.search(n)) >= 2 * 365


def metadata(z):
    opf = next(n for n in z.namelist() if n.endswith(".opf"))
    t = z.read(opf).decode("utf-8")
    get = lambda tag: html.unescape(re.sub(r"<[^>]+>", "", (re.search(
        rf"<dc:{tag}[^>]*>(.*?)</dc:{tag}>", t, re.S) or [None, ""])[1])).strip()
    return get("title"), get("creator")


def main(epub, outpath, reader=None, edition=None):
    z = zipfile.ZipFile(epub)
    names = z.namelist()
    title, author = metadata(z)
    found = {}
    for n in names:
        m = READING.search(n)
        if m:
            found[(int(m.group(1)), int(m.group(2)), m.group(3))] = n
    days = []
    for mi in range(12):
        for d in range(1, 32):
            am, pm = found.get((mi + 1, d, "morning")), found.get((mi + 1, d, "evening"))
            if am or pm:
                days.append({"m": mi, "d": d,
                             "am": reading(section(z.read(am).decode("utf-8"))) if am else None,
                             "pm": reading(section(z.read(pm).decode("utf-8"))) if pm else None})
    prefaces, links = {}, ""
    for key, half in (("am", "morning"), ("pm", "evening")):
        n = next((x for x in names if x.endswith(f"front-preface-{half}.xhtml")), None)
        if n is None:
            continue
        x = z.read(n).decode("utf-8")
        head = re.search(r"<h\d[^>]*>(.*?)</h\d>", x, re.S)
        head = inline(head[1]) if head else f"Preface ({half})"
        prefaces[key] = {"h": head, "p": [x for k, x in section(x) if k == "p"]}
        links += f'<button class="link" data-pre="{key}">{head}</button>'
    data = {"days": days, "prefaces": prefaces}
    # the bar's line: the edition, if any, in place of the author (a phone shows little more)
    name = f"{title} · {edition or author}"
    more = ""
    if prefaces:
        more += f'<div class="row"><span>Prefaces</span>{links}</div>'
    if reader:
        more += (f'<div class="row"><span>The whole book</span><a href="{html.escape(reader)}">'
                 'Contents and search, in the reader</a></div>')
    page = (TEMPLATE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
            .replace("<!--MORE-->", more).replace("%NAME%", html.escape(name))
            .replace("%TITLE%", json.dumps(title).replace("</", "<\\/")))
    open(outpath, "w", encoding="utf-8").write(page)
    print(len(days), "days;", sum(1 for d in days if d["am"]), "mornings,",
          sum(1 for d in days if d["pm"]), "evenings")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%NAME%</title>
<style>
:root { --bg:#faf6ef; --fg:#2a1f14; --muted:#6b5a48; --rule:#c8a97e; --accent:#7a3e1a; --panel:#fffaf2; --size:20px; }
:root[data-theme="light"] { --bg:#ffffff; --fg:#1d1d1d; --muted:#666; --rule:#cfc6b8; --accent:#7a3e1a; --panel:#fff; }
:root[data-theme="dark"] { --bg:#1b1916; --fg:#e8e1d4; --muted:#a69c8c; --rule:#5a4c3a; --accent:#d9a066; --panel:#24211d; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme]) { --bg:#1b1916; --fg:#e8e1d4; --muted:#a69c8c; --rule:#5a4c3a; --accent:#d9a066; --panel:#24211d; }
}
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
  font-family:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
  font-size:var(--size); line-height:1.6; -webkit-text-size-adjust:100%; }
button { font:inherit; color:inherit; background:none; border:0; cursor:pointer; }
#bar { position:sticky; top:0; z-index:10; display:flex; align-items:center; gap:.3rem;
  padding:.4rem .7rem; font-size:15px; background:color-mix(in srgb, var(--bg) 94%, transparent);
  backdrop-filter:blur(6px); border-bottom:1px solid color-mix(in srgb, var(--rule) 45%, transparent); }
#bar .title { font-style:italic; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
#bar .grow { flex:1; }
#bar button { padding:.35rem .6rem; border-radius:7px; }
#bar button:hover { background:color-mix(in srgb, var(--rule) 25%, transparent); }
main { max-width:36rem; margin:0 auto; padding:1.6rem 1.2rem 5rem; }
#datebar { display:flex; align-items:center; justify-content:center; gap:.5rem; margin:.4rem 0 .2rem; }
#datebar .arrow { font-size:1.6em; line-height:1; padding:.1em .45em; border-radius:50%; color:var(--muted); }
#datebar .arrow:hover { background:color-mix(in srgb, var(--rule) 25%, transparent); color:var(--fg); }
#date { font-size:1.45em; font-weight:600; letter-spacing:.01em; padding:.15em .5em; border-radius:9px; }
#date:hover { background:color-mix(in srgb, var(--rule) 22%, transparent); }
#date .caret { font-size:.55em; color:var(--muted); vertical-align:middle; margin-left:.25em; }
#todaynote { text-align:center; font-size:14px; color:var(--muted); min-height:1.3em; }
#todaynote button { color:var(--accent); text-decoration:underline; text-underline-offset:3px; font-size:14px; }
.seg { display:flex; width:max-content; margin:.9rem auto 1.6rem; border:1px solid var(--rule); border-radius:999px; overflow:hidden; font-size:16px; }
.seg button { padding:.4rem 1.2rem; display:flex; align-items:center; gap:.45em; }
.seg button[aria-pressed="true"] { background:var(--fg); color:var(--bg); }
.seg svg { width:1.05em; height:1.05em; }
.diamond { display:inline-block; width:.42em; height:.42em; background:var(--accent); transform:rotate(45deg); margin:0 .7em; vertical-align:.12em; }
#reading h2 { text-align:center; font-size:1.05em; font-weight:600; margin:0 0 1em; letter-spacing:.02em; }
#reading p.text { font-style:italic; text-align:center; text-indent:0; margin:0 auto .35em; max-width:30rem; hyphens:manual; }
#reading p.ref { text-align:center; text-indent:0; font-size:.85em; color:var(--muted); margin:0 0 1.7em; letter-spacing:.04em; }
#reading p.ref + p.text { margin-top:-.6em; }
#reading p { margin:0; text-indent:1.3em; text-align:justify; hyphens:auto; }
#reading p.first { text-indent:0; }
#reading p.first::first-letter { font-size:2.9em; float:left; line-height:.82; padding:.06em .08em 0 0; color:var(--accent); }
.verse { margin:.9em 0 .9em 2em; font-style:italic; }
.verse div { padding-left:1.2em; text-indent:-1.2em; }
.sc { font-variant:small-caps; letter-spacing:.03em; }
.end { text-align:center; margin:2.2em 0 0; color:var(--rule); letter-spacing:.6em; }
.sharebar { text-align:center; margin:1.4rem 0 0; }
.sharebar button { color:var(--accent); font-size:15px; border:1px solid var(--rule); border-radius:999px;
  padding:.45rem 1.1rem; display:inline-flex; align-items:center; gap:.5em; }
.sharebar button:hover { background:color-mix(in srgb, var(--rule) 22%, transparent); }
#bar svg { width:1.2em; height:1.2em; vertical-align:-.2em; }
.sharebar svg { width:1.05em; height:1.05em; }
#toast { position:fixed; left:50%; bottom:1.6rem; transform:translateX(-50%); z-index:30; background:var(--fg); color:var(--bg);
  font-size:15px; padding:.5rem 1rem; border-radius:999px; opacity:0; pointer-events:none; transition:opacity .25s; }
#toast.on { opacity:1; }
.pager { display:flex; justify-content:space-between; margin-top:2.4rem; font-size:15px; gap:1rem; }
.pager button { color:var(--accent); padding:.4rem .2rem; text-align:left; }
.pager button.next { text-align:right; }
.pager small { display:block; color:var(--muted); font-size:13px; }
/* picker */
#scrim { position:fixed; inset:0; background:rgba(0,0,0,.28); z-index:20; display:none; }
#picker { position:fixed; z-index:21; left:50%; top:8vh; transform:translateX(-50%); width:min(26rem, 94vw);
  background:var(--panel); border:1px solid var(--rule); border-radius:16px; box-shadow:0 18px 50px rgba(0,0,0,.25);
  padding:1rem 1rem 1.1rem; display:none; font-size:16px; }
.open #scrim, .open #picker { display:block; }
#picker .months { display:grid; grid-template-columns:repeat(4, 1fr); gap:.3rem; margin-bottom:.9rem; }
#picker .months button { padding:.45rem 0; border-radius:8px; font-size:15px; }
#picker .months button[aria-pressed="true"] { background:var(--fg); color:var(--bg); }
#picker .mhead { display:flex; justify-content:space-between; align-items:baseline; margin:.2rem .2rem .5rem; }
#picker .mhead b { font-size:1.15em; }
#picker .mhead button { color:var(--accent); font-size:14px; }
#picker .days { display:grid; grid-template-columns:repeat(7, 1fr); gap:.25rem; }
#picker .days button { aspect-ratio:1; border-radius:50%; font-size:15px; font-variant-numeric:tabular-nums; }
#picker .days button:hover, #picker .months button:hover { background:color-mix(in srgb, var(--rule) 25%, transparent); }
#picker .days button.today { box-shadow:inset 0 0 0 1.5px var(--accent); }
#picker .days button[aria-pressed="true"] { background:var(--accent); color:var(--bg); }
/* settings */
#settings { position:fixed; z-index:21; right:.6rem; top:3rem; width:min(18rem, 92vw); background:var(--panel);
  border:1px solid var(--rule); border-radius:14px; padding:.9rem; box-shadow:0 14px 40px rgba(0,0,0,.2); display:none; font-size:15px; }
.settings-open #settings { display:block; }
/* a clear scrim behind the settings: a tap anywhere else closes them, without also acting on the page */
.settings-open #scrim { display:block; background:transparent; }
/* share: a panel of our own (copy works over plain http too); a phone opens its share sheet */
#sharepanel { position:fixed; z-index:21; left:50%; top:18vh; transform:translateX(-50%); width:min(24rem, 92vw);
  background:var(--panel); border:1px solid var(--rule); border-radius:14px; padding:1rem 1rem .9rem;
  box-shadow:0 14px 40px rgba(0,0,0,.25); display:none; font-size:15px; }
.share-open #sharepanel, .share-open #scrim { display:block; }
#sharepanel .sh { display:flex; align-items:baseline; justify-content:space-between; gap:.5rem; margin-bottom:.6rem; }
#sharepanel .sh b { font-weight:600; }
#sharepanel .sh button { color:var(--muted); font-size:20px; line-height:1; padding:0 .2rem; }
#sharepanel input { width:100%; box-sizing:border-box; font:16px ui-monospace,monospace; color:var(--fg);
  background:var(--bg); border:1px solid var(--rule); border-radius:8px; padding:.5rem .6rem; margin-bottom:.7rem; }
#sharepanel .acts { display:grid; grid-template-columns:1fr 1fr; gap:.5rem; }
#sharepanel .acts button, #sharepanel .acts a { display:flex; align-items:center; justify-content:center; gap:.4em;
  border:1px solid var(--rule); border-radius:10px; padding:.55rem .5rem; color:var(--accent); text-decoration:none;
  font:inherit; font-size:15px; background:transparent; cursor:pointer; }
#sharepanel .acts button:hover, #sharepanel .acts a:hover { background:color-mix(in srgb, var(--rule) 22%, transparent); }
#sharepanel .acts .main { background:var(--accent); color:var(--bg); border-color:var(--accent); }
#sharepanel .acts .main:hover { background:var(--accent); opacity:.9; }
#sharepanel [hidden] { display:none; }
#settings .row { margin:.3rem 0 .8rem; }
#settings .row > span { display:block; color:var(--muted); font-size:13px; margin-bottom:.3rem; }
#settings .seg { margin:0; width:100%; font-size:14px; }
#settings .seg button { flex:1; justify-content:center; padding:.4rem .3rem; }
#settings a, #settings .link { color:var(--accent); display:block; padding:.25rem 0; text-align:left; }
#preface { display:none; }
.preface-open #preface { display:block; }
.preface-open #day { display:none; }
#preface h2 { text-align:center; font-size:1.2em; margin:0 0 1.2em; }
#preface p { margin:0 0 .4em; text-indent:1.3em; text-align:justify; hyphens:auto; }
#preface .back { color:var(--accent); font-size:15px; margin-bottom:1.2rem; }
@media (max-width:480px) { #reading p, #preface p { text-align:left; } :root { --size:18px; } main { padding:1rem 1rem 4rem; } #date { font-size:1.3em; } }
</style>
</head>
<body>
<div id="bar">
  <span class="title">%NAME%</span>
  <span class="grow"></span>
  <button id="todaybtn" title="Go to today’s reading">Today</button>
  <button id="sharebtn" title="Share this reading" aria-label="Share this reading"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg></button>
  <button id="setbtn" title="Text size, theme and prefaces" aria-label="Settings">Aa</button>
</div>
<div id="settings">
  <div class="row"><span>Text size</span>
    <div class="seg" id="sizes"><button data-s="17">A−</button><button data-s="20">A</button><button data-s="23">A+</button><button data-s="26">A++</button></div></div>
  <div class="row"><span>Theme</span>
    <div class="seg" id="themes"><button data-t="">Auto</button><button data-t="paper">Paper</button><button data-t="light">Light</button><button data-t="dark">Dark</button></div></div>
  <!--MORE-->
</div>
<div id="scrim"></div>
<div id="picker" role="dialog" aria-label="Choose a day">
  <div class="months" id="months"></div>
  <div class="mhead"><b id="mname"></b><button id="pickToday">Today</button></div>
  <div class="days" id="days"></div>
</div>
<main>
  <section id="preface"><button class="back" id="preback">← Back to the readings</button><div id="pretext"></div></section>
  <section id="day">
    <div id="datebar">
      <button class="arrow" id="prev" aria-label="Previous day">‹</button>
      <button id="date" aria-haspopup="dialog"></button>
      <button class="arrow" id="next" aria-label="Next day">›</button>
    </div>
    <div id="todaynote"></div>
    <div class="seg" id="half">
      <button data-h="am"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="13" r="4"/><path d="M12 3v2M4.9 6.9l1.4 1.4M3 13h2M19 13h2M17.7 8.3l1.4-1.4M3 19h18"/></svg>Morning</button>
      <button data-h="pm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>Evening</button>
    </div>
    <article id="reading"></article>
    <div class="sharebar"><button id="share2"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>Share this reading</button></div>
    <div class="pager"><button class="prev" id="pprev"></button><button class="next" id="pnext"></button></div>
  </section>
</main>
<div id="sharepanel" role="dialog" aria-label="Share this reading">
  <div class="sh"><b id="sharewhen"></b><button id="shareclose" aria-label="Close">&times;</button></div>
  <input id="shareurl" readonly aria-label="Link to this reading">
  <div class="acts">
    <button class="main" id="copylink">Copy link</button>
    <button id="copyverse">Copy with verse</button>
    <a id="sharemail" href="#">Email</a>
    <button id="sharemore" hidden>More…</button>
  </div>
</div>
<div id="toast" role="status" aria-live="polite"></div>
<script>
const DATA = /*DATA*/;
const TITLE = %TITLE%;
const MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const SLUG = MONTHS.map(m => m.toLowerCase());
const days = DATA.days;
const idx = (m, d) => days.findIndex(x => x.m === m && x.d === d);
const store = { get(k, v) { try { return localStorage.getItem("me:" + k) ?? v; } catch { return v; } },
                set(k, v) { try { localStorage.setItem("me:" + k, v); } catch {} } };
let cur = 0, half = "am", pickMonth = 0;

function today() {
  const n = new Date();
  let i = idx(n.getMonth(), n.getDate());
  return { i, h: n.getHours() < 15 ? "am" : "pm" };
}
function label(i) { const x = days[i]; return MONTHS[x.m] + " " + x.d; }
function readingHTML(r, i, h) {
  if (!r) return "<p>No reading.</p>";
  let s = `<h2>${label(i)}<span class="diamond"></span>${h === "am" ? "Morning" : "Evening"}</h2>`;
  for (const t of r.h) s += `<p class="text">${t.t}</p><p class="ref">${t.r}</p>`;
  let first = true;
  for (const b of r.b) {
    if (b[0] === "p") { s += `<p${first ? ' class="first"' : ""}>${b[1]}</p>`; first = false; }
    else s += `<div class="verse">${b[1].map(l => `<div>${l}</div>`).join("")}</div>`;
  }
  return s + `<div class="end">◆ ◆ ◆</div>`;
}
function show(i, h, push = true) {
  cur = (i + days.length) % days.length; half = h;
  document.body.classList.remove("preface-open");
  const t = today();
  document.getElementById("date").innerHTML = label(cur) + '<span class="caret">▾</span>';
  document.getElementById("todaynote").innerHTML = cur === t.i ? "Today" :
    `<button id="backtoday">Back to today, ${label(t.i)}</button>`;
  const bt = document.getElementById("backtoday"); if (bt) bt.onclick = () => go(t.i, t.h);
  for (const b of document.querySelectorAll("#half button")) b.setAttribute("aria-pressed", b.dataset.h === h);
  document.getElementById("reading").innerHTML = readingHTML(days[cur][h], cur, h);
  // the pager walks the book in order: a morning, its evening, the next morning…
  const pv = h === "pm" ? [cur, "am"] : [cur - 1, "pm"], nx = h === "am" ? [cur, "pm"] : [cur + 1, "am"];
  const name = ([j, hh]) => label((j + days.length) % days.length) + " · " + (hh === "am" ? "Morning" : "Evening");
  const pp = document.getElementById("pprev"), pn = document.getElementById("pnext");
  pp.innerHTML = `<small>Previous</small>‹ ${name(pv)}`; pp.onclick = () => go(...pv);
  pn.innerHTML = `<small>Next</small>${name(nx)} ›`; pn.onclick = () => go(...nx);
  const hash = `#${SLUG[days[cur].m]}-${days[cur].d}-${h === "am" ? "morning" : "evening"}`;
  if (push && location.hash !== hash) history.pushState(null, "", hash);
  document.title = `${label(cur)}, ${h === "am" ? "Morning" : "Evening"} · ${TITLE}`;
}
function go(i, h) { show(i, h); window.scrollTo({ top: 0, behavior: "smooth" }); }
function fromHash() {
  // #december-7-evening, or the EPUB's and the reader's own id, #readings-1207-evening
  const e = location.hash.match(/^#readings-(\d\d)(\d\d)-(morning|evening)$/);
  const m = e ? [null, SLUG[+e[1] - 1], e[2], e[3]] : location.hash.match(/^#([a-z]+)-(\d+)(?:-(morning|evening))?$/);
  if (!m) return null;
  const i = idx(SLUG.indexOf(m[1]), +m[2]);
  return i < 0 ? null : { i, h: m[3] === "evening" ? "pm" : m[3] === "morning" ? "am" : today().h };
}
// picker
function drawPicker() {
  const t = today();
  document.getElementById("months").innerHTML = MONTHS.map((m, k) =>
    `<button data-m="${k}" aria-pressed="${k === pickMonth}">${m.slice(0, 3)}</button>`).join("");
  document.getElementById("mname").textContent = MONTHS[pickMonth];
  const n = days.filter(x => x.m === pickMonth).length;
  const lead = new Date(new Date().getFullYear(), pickMonth, 1).getDay();   // this year’s weekdays; February keeps its 29th
  let s = "S M T W T F S".split(" ").map(w => `<span style="text-align:center;font-size:12px;color:var(--muted)">${w}</span>`).join("");
  s += "<span></span>".repeat(lead);
  for (let d = 1; d <= n; d++) {
    const i = idx(pickMonth, d);
    s += `<button data-i="${i}" class="${i === t.i ? "today" : ""}" aria-pressed="${i === cur}">${d}</button>`;
  }
  document.getElementById("days").innerHTML = s;
}
function openPicker() { pickMonth = days[cur].m; drawPicker(); document.body.classList.add("open"); }
function closePicker() { document.body.classList.remove("open"); }
document.getElementById("date").onclick = openPicker;
document.getElementById("scrim").onclick = () => { closePicker(); closeShare(); document.body.classList.remove("settings-open"); };
document.getElementById("months").onclick = e => { const b = e.target.closest("button"); if (b) { pickMonth = +b.dataset.m; drawPicker(); } };
document.getElementById("days").onclick = e => { const b = e.target.closest("button"); if (b) { closePicker(); go(+b.dataset.i, half); } };
document.getElementById("pickToday").onclick = () => { closePicker(); const t = today(); go(t.i, t.h); };
document.getElementById("todaybtn").onclick = () => { const t = today(); go(t.i, t.h); };
document.getElementById("prev").onclick = () => go(cur - 1, half);
document.getElementById("next").onclick = () => go(cur + 1, half);
document.getElementById("half").onclick = e => { const b = e.target.closest("button"); if (b) show(cur, b.dataset.h); };
document.addEventListener("keydown", e => {
  if (e.target.closest("input,textarea")) return;
  if (e.key === "Escape") { closePicker(); closeShare(); document.body.classList.remove("settings-open"); }
  if (document.body.classList.contains("open") || document.body.classList.contains("share-open")) return;
  if (e.key === "ArrowLeft") go(cur - 1, half);
  if (e.key === "ArrowRight") go(cur + 1, half);
});
// swipe left/right on a phone to change the day
let sx = null, sy = null;
document.addEventListener("touchstart", e => { sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, { passive: true });
document.addEventListener("touchend", e => {
  if (sx === null || document.body.classList.contains("open")) return;
  const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
  if (Math.abs(dx) > 70 && Math.abs(dx) > 2 * Math.abs(dy)) go(cur + (dx < 0 ? 1 : -1), half);
  sx = null;
}, { passive: true });
// share: the reading's own link (its date, not "today"), with its verse as the message
function plain(h) { const d = document.createElement("div"); d.innerHTML = h; return d.textContent.replace(/\s+/g, " ").trim(); }
function toast(t) { const e = document.getElementById("toast"); e.textContent = t; e.classList.add("on");
  clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove("on"), 2200); }
let shared = null;
// iOS's share sheet copies only the text when it is given text and a link, so there the link goes in
// the text (Messages and Mail still make it a link and show its preview)
const IOS = /iP(hone|ad|od)/.test(navigator.userAgent) || (/Mac/.test(navigator.platform) && navigator.maxTouchPoints > 1);
function sheet(d) { return IOS ? { title: d.title, text: `${d.text}\n${d.url}` } : { title: d.title, text: d.text, url: d.url }; }
function shareData() {
  const r = days[cur][half], when = `${label(cur)}, ${half === "am" ? "Morning" : "Evening"}`;
  const url = location.origin + location.pathname + `#${SLUG[days[cur].m]}-${days[cur].d}-${half === "am" ? "morning" : "evening"}`;
  const v = r && r.h[0] ? `“${plain(r.h[0].t).replace(/^[“"]|[”"]$/g, "")}” ${plain(r.h[0].r)}` : "";
  const title = `${TITLE}: ${when}`;
  return { when, url, title, text: v ? `${title}\n${v}` : title };
}
// a phone or tablet opens its share sheet; a computer copies the reading and its link at once ("Link
// copied", the editor: "I DO like what you had for the desktop"); where neither works, a panel with the link
async function share() {
  shared = shareData();
  if (navigator.share && (IOS || matchMedia("(pointer: coarse)").matches)) {
    try { await navigator.share(sheet(shared)); return; }
    catch (e) { if (e.name === "AbortError") return; }
  }
  copy(`${shared.text}\n${shared.url}`, null);
}
function openShare() {
  document.body.classList.remove("settings-open");
  document.getElementById("sharewhen").textContent = shared.when;
  const u = document.getElementById("shareurl"); u.value = shared.url;
  document.getElementById("sharemail").href = "mailto:?subject=" + encodeURIComponent(shared.title) +
    "&body=" + encodeURIComponent(`${shared.text}\n\n${shared.url}`);
  document.getElementById("sharemore").hidden = !navigator.share;
  document.body.classList.add("share-open");
  if (matchMedia("(pointer: fine)").matches) { u.focus(); u.select(); }
}
function closeShare() { document.body.classList.remove("share-open"); }
// copy: the clipboard API where the page is secure (https, localhost), else the old way, which works
// over plain http too; if both fail, the link is left selected for Ctrl+C
function copyOld(t) {
  // 16px so iOS does not zoom; editable, as iOS selects nothing in a read-only field
  const a = document.createElement("textarea"); a.value = t; a.contentEditable = "true";
  a.style.cssText = "position:fixed;top:0;left:0;opacity:0;font-size:16px"; document.body.appendChild(a);
  a.focus(); a.select(); a.setSelectionRange(0, t.length);
  let ok = false; try { ok = document.execCommand("copy"); } catch {}
  a.remove(); return ok;
}
function copied(b, ok) {
  if (!b) { if (ok) toast("Link copied"); else openShare(); return; }
  if (!ok) { const u = document.getElementById("shareurl"); u.focus(); u.setSelectionRange(0, u.value.length);
    toast(matchMedia("(pointer: coarse)").matches ? "Tap and hold the link to copy it" : "Press Ctrl+C to copy"); return; }
  const was = b.dataset.label || (b.dataset.label = b.textContent);
  b.textContent = "Copied ✓"; toast("Copied"); clearTimeout(b.t); b.t = setTimeout(() => b.textContent = was, 1600);
}
function copy(t, b) {
  if (navigator.clipboard && window.isSecureContext)
    navigator.clipboard.writeText(t).then(() => copied(b, true), () => copied(b, copyOld(t)));
  else copied(b, copyOld(t));
}
document.getElementById("sharebtn").onclick = share;
document.getElementById("share2").onclick = share;
document.getElementById("shareclose").onclick = closeShare;
document.getElementById("copylink").onclick = e => copy(shared.url, e.currentTarget);
document.getElementById("copyverse").onclick = e => copy(`${shared.text}\n${shared.url}`, e.currentTarget);
document.getElementById("sharemail").onclick = () => setTimeout(closeShare, 300);
document.getElementById("sharemore").onclick = async () => {
  try { await navigator.share(sheet(shared)); closeShare(); } catch {}
};
// settings
function applySettings() {
  const t = store.get("theme", ""), z = store.get("size", "20");
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  document.documentElement.style.setProperty("--size", z + "px");
  for (const b of document.querySelectorAll("#themes button")) b.setAttribute("aria-pressed", b.dataset.t === t);
  for (const b of document.querySelectorAll("#sizes button")) b.setAttribute("aria-pressed", b.dataset.s === z);
}
document.getElementById("setbtn").onclick = () => document.body.classList.toggle("settings-open");
document.getElementById("themes").onclick = e => { const b = e.target.closest("button"); if (b) { store.set("theme", b.dataset.t); applySettings(); } };
document.getElementById("sizes").onclick = e => { const b = e.target.closest("button"); if (b) { store.set("size", b.dataset.s); applySettings(); } };
for (const b of document.querySelectorAll("[data-pre]")) b.onclick = () => {
  const h = b.dataset.pre;
  document.getElementById("pretext").innerHTML = `<h2>${DATA.prefaces[h].h}</h2>` +
    DATA.prefaces[h].p.map(p => `<p>${p}</p>`).join("");
  document.body.classList.remove("settings-open"); document.body.classList.add("preface-open"); window.scrollTo(0, 0);
};
document.getElementById("preback").onclick = () => show(cur, half, false);
window.addEventListener("popstate", () => { const f = fromHash(); if (f) show(f.i, f.h, false); });
applySettings();
const start = fromHash() || today();
show(start.i, start.h, false);
if (location.search.includes("picker")) openPicker();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("epub")
    ap.add_argument("out")
    ap.add_argument("--reader", help="the reader page's link (contents and search)")
    ap.add_argument("--edition", help="shown after the title and author (Modern English)")
    a = ap.parse_args()
    main(a.epub, a.out, a.reader, a.edition)

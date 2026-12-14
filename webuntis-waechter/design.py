"""Bilder für Discord: als HTML gebaut und mit Chrome abfotografiert.

Stil: weißes Blatt wie ein gedruckter Stundenplan. Farbe nur dort, wo etwas
passiert (Entfall rot, Vertretung grün, Eigenregie rot/grün), Gelb nur hinter
der wichtigsten Zahl bzw. dem nächsten Schultag.

week_plan() und statistics() haben dieselben Eingaben wie in bilder.py und geben
ein PNG als Bytes zurück. Klappt Chrome nicht, nutzt das Hauptskript bilder.py.
"""

from __future__ import annotations

import html
import os
import shutil
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
WEEKDAYS_LONG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
          "Oktober", "November", "Dezember"]

RED = "#e5484d"
GREEN = "#2f9e5b"
YELLOW = "#ffd84a"
# Diagramm-Serien, auf Weiß geprüft (auch bei Farbschwäche unterscheidbar)
C_ENTFALL = "#ec4647"
C_EIGEN = "#6a4ce2"

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700;800&display=block');
* { box-sizing: border-box; margin: 0; padding: 0; min-width: 0; }
body { background: #fff; color: #101418; font: 16px/1.45 'Manrope', 'Helvetica Neue', Arial, sans-serif; }
.sheet { width: WIDTHpx; padding: 44px 48px 30px; background: #fff; }
h1 { font-size: 40px; line-height: 1.05; font-weight: 800; letter-spacing: -.02em; }
.lead { font-size: 17px; color: #4a525c; margin-top: 10px; max-width: 900px; }
.lead b { color: #101418; }
mark { background: YELLOW; color: #101418; padding: 0 .12em; }
.foot { display: flex; justify-content: space-between; margin-top: 22px; padding-top: 12px;
        border-top: 1px solid #e3e6ea; font-size: 13px; color: #6b737d; }
.key { display: flex; gap: 18px; }
.key span { display: flex; align-items: center; gap: 6px; }
.sw { width: 14px; height: 14px; display: inline-block; }
"""


def _e(s) -> str:
    return html.escape(str(s or ""))


def _hhmm(t: int) -> str:
    return f"{t // 100:02d}:{t % 100:02d}"


def _page(css: str, body: str, width: int) -> str:
    base = CSS.replace("WIDTH", str(width)).replace("YELLOW", YELLOW)
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{base}{css}</style></head>"
            f"<body><div class='sheet'>{body}</div></body></html>")


def _foot(key: str = "") -> str:
    return (f"<div class='foot'><div class='key'>{key}</div>"
            f"<div>Stand {datetime.now(TZ):%d.%m.%Y, %H:%M} Uhr</div></div>")


def screenshot(page_html: str, width: int) -> bytes:
    from playwright.sync_api import sync_playwright

    exe = (os.environ.get("CHROME_PATH") or shutil.which("google-chrome")
           or shutil.which("chromium") or shutil.which("chromium-browser"))
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        try:
            page = browser.new_page(viewport={"width": width, "height": 800}, device_scale_factor=2)
            page.set_content(page_html, wait_until="networkidle", timeout=30000)
            page.evaluate("document.fonts.ready.then(() => true)")
            return page.locator(".sheet").screenshot(type="png")
        finally:
            browser.close()


def _range(a: date, b: date) -> str:
    if a.month == b.month:
        return f"{a.day}.–{b.day}. {MONTHS[b.month - 1]}"
    return f"{a.day}. {MONTHS[a.month - 1]} – {b.day}. {MONTHS[b.month - 1]}"


# --------------------------------------------------------------------------
# Wochenplan
# --------------------------------------------------------------------------
PLAN_CSS = """
.grid { display: grid; grid-template-columns: 64px repeat(5, minmax(0, 1fr)); margin-top: 28px;
        border-top: 2px solid #101418; }
.dh { padding: 12px 12px 10px; border-bottom: 1px solid #101418; font-weight: 800; font-size: 17px; }
.dh small { display: block; font-weight: 600; font-size: 13px; color: #6b737d; }
.dh.next { background: YELLOW; }
.dh.next small { color: #101418; }
.pn { padding: 10px 10px 0 0; text-align: right; border-bottom: 1px solid #e3e6ea; }
.pn b { display: block; font-size: 17px; font-weight: 800; }
.pn span { font-size: 12.5px; color: #6b737d; font-variant-numeric: tabular-nums; }
.c { border-bottom: 1px solid #e3e6ea; border-left: 1px solid #e3e6ea; padding: 6px;
     display: flex; gap: 6px; min-height: 76px; }
.l { flex: 1; padding: 8px 9px; display: flex; flex-direction: column; gap: 2px; }
.l .s { font-weight: 800; font-size: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.l .r { font-size: 13px; color: #5b636d; font-weight: 600; }
.l .t { font-size: 13px; font-weight: 800; margin-top: auto; }
.l.Entfall { background: RED; color: #fff; }
.l.Entfall .s { text-decoration: line-through; text-decoration-thickness: 2px; }
.l.Entfall .r, .l.Vertretung .r, .l.Eigenregie .r { color: rgba(255,255,255,.85); }
.l.Eigenregie { background: linear-gradient(135deg, RED 0 50%, GREEN 50% 100%); color: #fff; }
.l.Vertretung { background: GREEN; color: #fff; }
.l.Raumänderung { box-shadow: inset 0 0 0 2.5px GREEN; }
.l.Raumänderung .t { color: GREEN; }
.l.small .s { font-size: 14px; }
.free { border-left: 1px solid #e3e6ea; border-bottom: 1px solid #e3e6ea; display: flex; align-items: center;
        justify-content: center; color: #8a929c; font-weight: 700; font-size: 17px;
        background: repeating-linear-gradient(135deg, #f6f7f8 0 10px, #fff 10px 20px); }
"""

LABELS = {"Entfall": "Entfall", "Eigenregie": "Eigenregie", "Vertretung": "Vertretung", "Raumänderung": "Raum neu"}


def _units(lessons, timegrid):
    if lessons:
        first, last = min(l["start"] for l in lessons), max(l["end"] for l in lessons)
        timegrid = [u for u in timegrid if u[2] > first and u[1] < last]
    if not timegrid:
        pairs = sorted({(l["start"], l["end"]) for l in lessons})
        timegrid = [(str(i + 1), s, e) for i, (s, e) in enumerate(pairs)]
    return timegrid


def _lesson(l: dict, small: bool) -> str:
    kind = l.get("kind")
    sub = " · ".join(_e(x) for x in (l.get("room"), l.get("teacher")) if x)
    tag = f"<div class='t'>{LABELS[kind]}</div>" if kind in LABELS else ""
    return (f"<div class='l {kind or ''}{' small' if small else ''}'><div class='s'>{_e(l['subject'])}</div>"
            f"<div class='r'>{sub}</div>{tag}</div>")


def _plan_lead(lessons: list[dict]) -> str:
    changes = sorted((l for l in lessons if l.get("kind")), key=lambda l: (l["date"], l["start"]))
    if not changes:
        return "Keine Ausfälle und keine Vertretungen. Alles läuft nach Plan."
    words = {"Entfall": "fällt aus", "Eigenregie": "in Eigenregie", "Vertretung": "mit Vertretung",
             "Raumänderung": "in anderem Raum"}
    parts = [f"<b>{_e(l['subject'])}</b> {WEEKDAYS[l['date'].weekday()]} {_hhmm(l['start'])} {words[l['kind']]}"
             for l in changes[:4]]
    rest = len(changes) - 4
    more = f" und {rest} weitere Änderung{'en' if rest != 1 else ''}" if rest > 0 else ""
    return "Diese Woche: " + ", ".join(parts) + more + "."


def week_plan(lessons: list[dict], monday: date, timegrid: list[tuple[str, int, int]],
              highlight: date | None = None) -> bytes:
    width = 1120
    days = [monday + timedelta(days=i) for i in range(5)]
    lessons = [l for l in lessons if l["date"] in days]
    units = _units(lessons, timegrid)
    n = len(units)

    cells = defaultdict(list)
    for l in lessons:
        idx = [i for i, (_, s, e) in enumerate(units) if e > l["start"] and s < l["end"]] or [0]
        cells[(days.index(l["date"]), idx[0], len(idx))].append(l)

    out = [f"<h1>Stundenplan KW {monday.isocalendar()[1]}, {_range(days[0], days[-1])}</h1>",
           f"<p class='lead'>{_plan_lead(lessons)}</p>", "<div class='grid'>",
           "<div class='dh' style='grid-column:1'></div>"]
    today = datetime.now(TZ).date()
    for i, d in enumerate(days):
        note = "morgen" if d == today + timedelta(days=1) else "heute" if d == today else ""
        cls = "dh next" if d == highlight else "dh"
        out.append(f"<div class='{cls}' style='grid-column:{i + 2};grid-row:1'>{WEEKDAYS_LONG[d.weekday()]}"
                   f"<small>{d:%d.%m.}{' · ' + note if note else ''}</small></div>")
    for r, (name, s, _) in enumerate(units):
        out.append(f"<div class='pn' style='grid-column:1;grid-row:{r + 2}'><b>{_e(name)}</b>"
                   f"<span>{_hhmm(s)}</span></div>")
    used = {(i, r + k) for (i, r, span) in cells for k in range(span)}
    for i in range(5):
        if not any(k[0] == i for k in cells):
            out.append(f"<div class='free' style='grid-column:{i + 2};grid-row:2 / span {n}'>frei</div>")
            continue
        for r in range(n):
            if (i, r) not in used:
                out.append(f"<div class='c' style='grid-column:{i + 2};grid-row:{r + 2}'></div>")
    for (i, r, span), ls in sorted(cells.items()):
        inner = "".join(_lesson(l, len(ls) > 1) for l in sorted(ls, key=lambda l: l["subject"]))
        out.append(f"<div class='c' style='grid-column:{i + 2};grid-row:{r + 2} / span {span}'>{inner}</div>")
    out.append("</div>")

    key = (f"<span><i class='sw' style='background:{RED}'></i>Entfall</span>"
           f"<span><i class='sw' style='background:linear-gradient(135deg,{RED} 50%,{GREEN} 50%)'></i>Eigenregie</span>"
           f"<span><i class='sw' style='background:{GREEN}'></i>Vertretung</span>"
           f"<span><i class='sw' style='box-shadow:inset 0 0 0 2px {GREEN}'></i>Raum neu</span>")
    out.append(_foot(key))
    css = PLAN_CSS.replace("YELLOW", YELLOW).replace("RED", RED).replace("GREEN", GREEN)
    return screenshot(_page(css, "".join(out), width), width)


# --------------------------------------------------------------------------
# Statistik
# --------------------------------------------------------------------------
STATS_CSS = """
.figs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); margin-top: 28px;
        border-top: 2px solid #101418; border-bottom: 1px solid #e3e6ea; }
.fig { padding: 14px 16px 16px 0; }
.fig + .fig { padding-left: 16px; border-left: 1px solid #e3e6ea; }
.fig b { display: block; font-size: 40px; font-weight: 800; line-height: 1.1; font-variant-numeric: tabular-nums; }
.fig span { font-size: 14px; color: #4a525c; font-weight: 600; }
.fig span i { font-style: normal; color: #6b737d; font-weight: 500; }
h2 { font-size: 20px; font-weight: 800; margin: 30px 0 12px; display: flex; justify-content: space-between;
     align-items: baseline; }
h2 .key { font-size: 13px; font-weight: 600; color: #4a525c; display: flex; gap: 16px; }
h2 .key span { display: flex; align-items: center; gap: 6px; }
.rows { display: flex; flex-direction: column; gap: 8px; }
.row { display: grid; grid-template-columns: 170px minmax(0, 1fr) 96px; gap: 14px; align-items: center; }
.row .n { font-weight: 700; font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bar { display: flex; gap: 2px; height: 22px; }
.bar i { display: block; height: 100%; }
.bar i:last-child { border-radius: 0 4px 4px 0; }
.row .v { font-size: 14px; color: #4a525c; text-align: right; font-variant-numeric: tabular-nums; }
.row .v b { color: #101418; }
.two { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); gap: 40px; }
.cols { display: flex; align-items: flex-end; gap: 8px; height: 170px; border-bottom: 1px solid #101418; }
.col { flex: 1; max-width: 56px; display: flex; flex-direction: column; justify-content: flex-end;
       align-items: center; height: 100%; }
.col .num { font-size: 13px; font-weight: 700; margin-bottom: 4px; font-variant-numeric: tabular-nums; }
.col .st { width: 100%; display: flex; flex-direction: column-reverse; gap: 2px; }
.col .st i { display: block; }
.col .st i:last-child { border-radius: 4px 4px 0 0; }
.labs { display: flex; gap: 8px; margin-top: 6px; }
.labs div { flex: 1; max-width: 56px; text-align: center; font-size: 12.5px; color: #6b737d; font-weight: 600; }
.empty { color: #6b737d; font-size: 15px; padding: 8px 0; }
"""


def _pct(n: int, total: int) -> str:
    return f"{round(n / total * 100)} %" if total else "–"


def _key2() -> str:
    return (f"<div class='key'><span><i class='sw' style='background:{C_ENTFALL}'></i>Entfall</span>"
            f"<span><i class='sw' style='background:{C_EIGEN}'></i>Eigenregie</span></div>")


def _cols(labels: list[str], e: list[int], g: list[int]) -> str:
    top = max([a + b for a, b in zip(e, g)] + [1])
    cols, labs = [], []
    for label, a, b in zip(labels, e, g):
        st = ""
        if a:
            st += f"<i style='height:{a / top * 140:.1f}px;background:{C_ENTFALL}'></i>"
        if b:
            st += f"<i style='height:{b / top * 140:.1f}px;background:{C_EIGEN}'></i>"
        num = f"<div class='num'>{a + b}</div>" if a + b else ""
        cols.append(f"<div class='col'>{num}<div class='st'>{st}</div></div>")
        labs.append(f"<div>{_e(label)}</div>")
    return f"<div class='cols'>{''.join(cols)}</div><div class='labs'>{''.join(labs)}</div>"


def statistics(lessons: list[dict], since: date, until: date) -> bytes:
    width = 1120
    total = len(lessons)
    counts = Counter(l.get("kind") for l in lessons)
    ent, eig, ver = counts["Entfall"], counts["Eigenregie"], counts["Vertretung"]
    out_n = ent + eig

    by_subject = defaultdict(lambda: [0, 0, 0])
    by_week = defaultdict(lambda: [0, 0])
    by_day = defaultdict(lambda: [0, 0])
    for l in lessons:
        s = by_subject[l["subject"]]
        s[2] += 1
        monday = l["date"] - timedelta(days=l["date"].weekday())
        by_week.setdefault(monday, [0, 0])
        if l.get("kind") in ("Entfall", "Eigenregie"):
            i = 0 if l["kind"] == "Entfall" else 1
            s[i] += 1
            by_week[monday][i] += 1
            by_day[l["date"].weekday()][i] += 1

    subjects = sorted((s for s in by_subject.items() if s[1][0] + s[1][1] > 0),
                      key=lambda s: (s[1][0] + s[1][1], s[1][0]), reverse=True)[:10]

    # Überschrift = die Erkenntnis
    head = (f"<h1><mark>{_pct(out_n, total)}</mark> deiner Stunden sind ausgefallen</h1>" if out_n
            else "<h1>Bisher ist keine Stunde ausgefallen</h1>")
    lead = f"{out_n} von {total} Stunden seit {since:%d.%m.%Y}"
    if subjects:
        name, (a, b, n) = subjects[0]
        lead += f". Am häufigsten betroffen: <b>{_e(name)}</b> mit {a + b} von {n} Stunden"
    lead += "."

    def fig(value, label, sub=""):
        return f"<div class='fig'><b>{value}</b><span>{label}{f' <i>{sub}</i>' if sub else ''}</span></div>"

    figs = ("<div class='figs'>" + fig(total, "Stunden") + fig(ent, "Entfall", _pct(ent, total))
            + fig(eig, "Eigenregie", _pct(eig, total)) + fig(ver, "Vertretung", _pct(ver, total)) + "</div>")

    if subjects:
        top = max(a + b for _, (a, b, _) in subjects)
        rows = []
        for name, (a, b, n) in subjects:
            bar = ""
            if a:
                bar += f"<i style='width:{a / top * 100:.2f}%;background:{C_ENTFALL}'></i>"
            if b:
                bar += f"<i style='width:{b / top * 100:.2f}%;background:{C_EIGEN}'></i>"
            rows.append(f"<div class='row'><div class='n'>{_e(name)}</div><div class='bar'>{bar}</div>"
                        f"<div class='v'><b>{a + b}</b> von {n}</div></div>")
        subj = f"<div class='rows'>{''.join(rows)}</div>"
    else:
        subj = "<p class='empty'>Noch nichts ausgefallen.</p>"

    weeks = sorted(by_week)[-12:]
    week_html = _cols([f"KW {w.isocalendar()[1]}" for w in weeks],
                      [by_week[w][0] for w in weeks], [by_week[w][1] for w in weeks])
    day_html = _cols(WEEKDAYS[:5], [by_day[i][0] for i in range(5)], [by_day[i][1] for i in range(5)])

    body = (head + f"<p class='lead'>{lead}</p>" + figs
            + f"<h2>Ausfälle nach Fach{_key2()}</h2>{subj}"
            + f"<div class='two'><div><h2>Pro Woche</h2>{week_html}</div>"
            + f"<div><h2>Nach Wochentag</h2>{day_html}</div></div>"
            + _foot())
    return screenshot(_page(STATS_CSS, body, width), width)

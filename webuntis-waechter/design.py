"""Bilder für Discord: als HTML gebaut und mit Chrome abfotografiert.

Drei Designs, die jede Woche wechseln (oder fest über THEME=kreide|heft|plakat):
  kreide  grüne Tafel mit Kreideschrift
  heft    Karopapier mit Kuli und Textmarker
  plakat  große Schrift und kräftige Farbflächen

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
THEMES = ["kreide", "heft", "plakat"]
WD = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
          "Oktober", "November", "Dezember"]
WIDTH = 1180

FONTS = ("https://fonts.googleapis.com/css2?family=Cabin+Sketch:wght@700&family=Patrick+Hand"
         "&family=Kalam:wght@400;700&family=Caveat:wght@600;700"
         "&family=Archivo+Black&family=Archivo:wght@500;700;800&display=block")

# Diagramm-Farben je Design (Entfall, Eigenregie), je auf ihrem Hintergrund geprüft
SERIES = {"kreide": ("#eb6263", "#338ced"), "heft": ("#e5484d", "#6a4ce2"), "plakat": ("#e63312", "#1f4fd8")}

NOISE = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'>"
         "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3'/>"
         "<feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .09 0'/></filter>"
         "<rect width='100%' height='100%' filter='url(%23n)'/></svg>\")")
CHALK_STRIKE = ("<svg class='strike' viewBox='0 0 100 10' preserveAspectRatio='none'><path d='M1 7 C30 3 60 6 99 2' "
                "stroke='#ff7a7a' stroke-width='2.4' fill='none' stroke-linecap='round'/></svg>")
CHALK_RING = ("<svg class='ring' viewBox='0 0 100 40' preserveAspectRatio='none'><path d='M12 5 C40 -1 94 1 97 18 "
              "C99 33 60 39 24 37 C3 35 0 16 16 4' stroke='#9ff0a8' stroke-width='1.8' fill='none' "
              "stroke-linecap='round'/></svg>")
CHALK_HALF = ("<svg class='ring' viewBox='0 0 100 40' preserveAspectRatio='none'>"
              "<path d='M50 1 C20 1 2 8 3 20 C4 33 22 39 50 38' stroke='#ff7a7a' stroke-width='1.8' fill='none' "
              "stroke-linecap='round'/><path d='M50 1 C80 1 98 8 97 20 C96 33 78 39 50 38' stroke='#9ff0a8' "
              "stroke-width='1.8' fill='none' stroke-linecap='round'/></svg>")

BASE = """
* { box-sizing: border-box; margin: 0; padding: 0; min-width: 0; }
body { background: #fff; }
.sheet { width: WIDTHpx; position: relative; overflow: hidden; }
.g { display: grid; grid-template-columns: 62px repeat(5, minmax(0, 1fr)); }
.c { display: flex; gap: 6px; min-height: 68px; }
.l { flex: 1; position: relative; min-width: 0; }
.nm { position: relative; display: inline-block; max-width: 100%; white-space: nowrap; overflow: hidden;
      text-overflow: ellipsis; vertical-align: top; }
.foot { display: flex; justify-content: space-between; }
.figs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.rows { display: flex; flex-direction: column; }
.row { display: grid; grid-template-columns: 180px minmax(0, 1fr) 100px; align-items: center; gap: 14px; }
.row .n { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row .v { text-align: right; }
.bar { display: flex; gap: 2px; }
.bar i, .st i { display: block; }
.two { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); gap: 40px; }
.cols { display: flex; align-items: flex-end; gap: 8px; height: 170px; }
.col { flex: 1; max-width: 56px; display: flex; flex-direction: column; justify-content: flex-end;
       align-items: center; height: 100%; }
.st { width: 100%; display: flex; flex-direction: column-reverse; gap: 2px; }
.labs { display: flex; gap: 8px; margin-top: 6px; }
.labs div { flex: 1; max-width: 56px; text-align: center; }
.key { display: flex; gap: 16px; }
.key span { display: flex; align-items: center; gap: 6px; }
.sw { width: 14px; height: 14px; display: inline-block; }
h2 { display: flex; justify-content: space-between; align-items: baseline; }
"""

THEME_CSS = {
    # ------------------------------------------------------------------ Kreidetafel
    "kreide": """
.sheet { padding: 26px; background: linear-gradient(90deg, #7a5532, #5e3f22 50%, #7a5532); }
.in { padding: 34px 36px 26px; border-radius: 4px; box-shadow: inset 0 0 40px rgba(0,0,0,.55); color: #eef2ea;
      font-family: 'Patrick Hand', cursive; font-size: 19px;
      background: #26372c; background-image: NOISE, radial-gradient(1200px 600px at 30% 20%, #2f4536, #1f2e24); }
h1 { font-family: 'Cabin Sketch', cursive; font-size: 48px; line-height: 1.05; text-shadow: 0 0 1.5px rgba(255,255,255,.6); }
h1 .pct { color: #ffe27a; }
.sub { font-size: 21px; opacity: .85; margin-top: 4px; }
.sub b { color: #ffe27a; font-weight: 400; }
.g { column-gap: 10px; row-gap: 4px; margin-top: 24px; }
.dh { font-family: 'Cabin Sketch', cursive; font-size: 25px; padding: 4px 8px; border-bottom: 2px solid rgba(255,255,255,.55);
      position: relative; }
.dh small { font-family: 'Patrick Hand'; font-size: 17px; opacity: .75; margin-left: 6px; }
.dh.hl { color: #ffe27a; border-color: #ffe27a; }
.dh .note { position: absolute; right: 6px; top: -8px; font-family: 'Patrick Hand'; font-size: 18px; color: #ffe27a;
            transform: rotate(-6deg); }
.pn { text-align: right; padding: 8px 6px 0 0; font-size: 24px; opacity: .85; }
.pn small { display: block; font-size: 15px; opacity: .7; }
.l { padding: 8px 10px; font-size: 23px; line-height: 1.05; text-shadow: 0 0 1px rgba(255,255,255,.5); }
.l.small { font-size: 19px; }
.l .r { font-size: 17px; opacity: .7; }
.l .t { font-size: 18px; margin-top: 3px; }
.ring { position: absolute; left: -4px; top: -2px; width: calc(100% + 4px); height: calc(100% + 4px); }
.strike { position: absolute; left: -4px; top: 42%; width: calc(100% + 8px); height: 12px; }
.Entfall .t { color: #ff8a8a; } .Vertretung .t, .Raumänderung .t { color: #9ff0a8; }
.Eigenregie .t .a { color: #ff8a8a; } .Eigenregie .t .b { color: #9ff0a8; }
.free { height: 100%; display: flex; align-items: center; justify-content: center; font-family: 'Cabin Sketch';
        font-size: 34px; color: #ffe27a; transform: rotate(-8deg); }
.foot { margin-top: 16px; font-size: 17px; opacity: .7; }
.tray { height: 12px; margin: 14px -10px -12px; background: #4b331b; border-radius: 2px; box-shadow: 0 3px 0 #3a2714; }
.tray i { display: block; width: 46px; height: 9px; background: #f3f1ea; border-radius: 3px; margin: 1px 0 0 60px; }
.figs { margin-top: 26px; border-top: 2px solid rgba(255,255,255,.5); border-bottom: 2px solid rgba(255,255,255,.2); }
.fig { padding: 10px 14px 12px 0; } .fig + .fig { padding-left: 14px; border-left: 2px solid rgba(255,255,255,.2); }
.fig b { display: block; font-family: 'Cabin Sketch'; font-size: 46px; line-height: 1.1; }
.fig span { font-size: 18px; opacity: .85; } .fig i { font-style: normal; opacity: .7; }
h2 { font-family: 'Cabin Sketch'; font-size: 28px; margin: 26px 0 10px; }
h2 .key { font-family: 'Patrick Hand'; font-size: 17px; }
.rows { gap: 8px; } .row .n { font-size: 21px; } .row .v { font-size: 18px; opacity: .85; }
.bar { height: 20px; } .bar i { opacity: .9; background-image: NOISE; }
.cols { border-bottom: 2px solid rgba(255,255,255,.6); }
.col .num { font-size: 18px; } .st i { opacity: .9; background-image: NOISE; }
.labs div { font-size: 16px; opacity: .8; }
""",
    # ------------------------------------------------------------------ Schulheft
    "heft": """
.sheet { padding: 40px 44px 30px 96px; font-family: 'Kalam', cursive; color: #1d3b8a; font-size: 18px; background: #fbfbf7;
  background-image: linear-gradient(90deg, transparent 70px, #e8a2a2 70px, #e8a2a2 72px, transparent 72px),
    linear-gradient(#dfe7f3 1px, transparent 1px), linear-gradient(90deg, #dfe7f3 1px, transparent 1px);
  background-size: 100% 100%, 24px 24px, 24px 24px; }
h1 { font-family: 'Caveat', cursive; font-size: 58px; line-height: 1; color: #14286b; }
h1 u, h1 .pct { text-decoration: none; background: linear-gradient(transparent 62%, #ffe46b 62%, #ffe46b 92%, transparent 92%); }
.sub { font-size: 20px; margin-top: 4px; }
.g { margin-top: 26px; border: 2px solid #1d3b8a; border-radius: 3px; background: rgba(255,255,255,.55); }
.g > div { border-right: 1.5px solid rgba(29,59,138,.35); border-bottom: 1.5px solid rgba(29,59,138,.35); }
.dh { padding: 6px 10px; font-weight: 700; font-size: 21px; position: relative; }
.dh small { font-weight: 400; font-size: 16px; margin-left: 6px; opacity: .75; }
.dh .note { position: absolute; right: -8px; top: -22px; background: #ffe46b; color: #5a4300; font-family: 'Caveat';
            font-size: 24px; padding: 2px 12px 4px; transform: rotate(5deg); box-shadow: 0 3px 6px rgba(0,0,0,.18); }
.pn { text-align: center; padding-top: 8px; font-weight: 700; font-size: 20px; }
.pn small { display: block; font-weight: 400; font-size: 13px; opacity: .7; }
.c { padding: 0; }
.l { padding: 8px 10px; font-size: 19px; line-height: 1.15; }
.l.small { font-size: 16px; }
.l .r { font-size: 15px; opacity: .7; }
.l .t { font-family: 'Caveat'; font-size: 22px; font-weight: 700; margin-top: 2px; }
.Entfall .nm { text-decoration: line-through; text-decoration-color: #d62828; text-decoration-thickness: 3px; }
.Entfall .t { color: #d62828; }
.Vertretung { background: linear-gradient(100deg, transparent 1%, rgba(110,215,120,.5) 3%, rgba(110,215,120,.42) 97%, transparent 99%); }
.Vertretung .t { color: #13702a; }
.Eigenregie { background: linear-gradient(100deg, transparent 1%, rgba(255,120,120,.5) 3%, rgba(255,120,120,.45) 49%,
              rgba(110,215,120,.5) 51%, rgba(110,215,120,.42) 97%, transparent 99%); }
.Eigenregie .t { color: #7a1d1d; }
.Raumänderung .r { display: inline-block; border: 2px solid #13702a; border-radius: 50% 45% 50% 40%; padding: 0 6px;
                   color: #13702a; opacity: 1; }
.Raumänderung .t { color: #13702a; }
.free { height: 100%; display: flex; align-items: center; justify-content: center; font-family: 'Caveat'; font-size: 44px;
        color: #c47f00; transform: rotate(-10deg); }
.foot { margin-top: 14px; font-size: 16px; opacity: .75; }
.figs { margin-top: 24px; border: 2px solid #1d3b8a; background: rgba(255,255,255,.55); }
.fig { padding: 10px 16px; } .fig + .fig { border-left: 1.5px solid rgba(29,59,138,.35); }
.fig b { display: block; font-family: 'Caveat'; font-size: 52px; line-height: 1; }
.fig span { font-size: 17px; } .fig i { font-style: normal; opacity: .7; }
h2 { font-family: 'Caveat'; font-size: 34px; margin: 22px 0 8px; color: #14286b; }
h2 .key { font-family: 'Kalam'; font-size: 15px; }
.rows { gap: 6px; } .row .n { font-weight: 700; } .row .v { font-size: 16px; }
.bar { height: 22px; } .bar i { opacity: .55; }
.bar i:first-child { border-radius: 6px 2px 2px 8px; } .bar i:last-child { border-radius: 2px 8px 6px 2px; }
.cols { border-bottom: 2px solid #1d3b8a; }
.col .num { font-weight: 700; } .st i { opacity: .55; } .st i:last-child { border-radius: 6px 8px 0 0; }
.labs div { font-size: 14px; opacity: .8; }
""",
    # ------------------------------------------------------------------ Plakat
    "plakat": """
.sheet { padding: 44px 46px 30px; background: #f3f1ea; color: #111; font-family: 'Archivo', sans-serif; }
.shape1 { position: absolute; right: -90px; top: -90px; width: 300px; height: 300px; border-radius: 50%; background: #1f4fd8; }
.shape2 { position: absolute; right: 170px; top: 40px; width: 0; height: 0; border-left: 60px solid transparent;
          border-right: 60px solid transparent; border-bottom: 100px solid #ffcc00; }
h1 { font-family: 'Archivo Black', sans-serif; font-size: 96px; line-height: .9; letter-spacing: -.04em; position: relative; }
h1.small { font-size: 64px; max-width: 820px; }
h1 .pct { background: #ffcc00; padding: 0 .08em; }
.sub { font-weight: 700; font-size: 20px; margin-top: 12px; position: relative; }
.g { gap: 6px; margin-top: 30px; grid-template-columns: 70px repeat(5, minmax(0, 1fr)); position: relative; }
.dh { font-family: 'Archivo Black'; font-size: 30px; line-height: 1; padding: 0 0 8px; }
.dh small { display: block; font-family: 'Archivo'; font-weight: 700; font-size: 14px; margin-top: 4px; }
.dh.hl { background: #ffcc00; padding: 8px 10px; }
.pn { display: flex; justify-content: center; padding-top: 6px; }
.pn b { width: 40px; height: 40px; border-radius: 50%; background: #111; color: #f3f1ea; display: flex; align-items: center;
        justify-content: center; font-family: 'Archivo Black'; font-size: 20px; }
.pn small { display: none; }
.c { border-top: 3px solid #111; }
.c.e { border-top-color: #d8d4c8; }
.l { padding: 9px 11px; }
.l .nm { font-weight: 800; font-size: 18px; }
.l.small .nm { font-size: 15px; }
.l .r { font-weight: 500; font-size: 14px; color: #555; }
.l .t { font-family: 'Archivo Black'; font-size: 14px; margin-top: 4px; text-transform: uppercase; }
.Entfall { background: #e63312; color: #fff; } .Entfall .r { color: #ffd9d0; }
.Entfall .nm { text-decoration: line-through; text-decoration-thickness: 3px; }
.Vertretung { background: #0a8f4a; color: #fff; } .Vertretung .r { color: #d4f5e0; }
.Eigenregie { background: linear-gradient(135deg, #e63312 50%, #0a8f4a 50%); color: #fff; } .Eigenregie .r { color: #fff; }
.Raumänderung { box-shadow: inset 0 0 0 4px #0a8f4a; } .Raumänderung .t { color: #0a8f4a; }
.free { height: 100%; border-top: 3px solid #111; display: flex; align-items: center; justify-content: center;
        font-family: 'Archivo Black'; font-size: 44px; color: #1f4fd8;
        background: repeating-linear-gradient(135deg, #e9e5da 0 12px, #f3f1ea 12px 24px); }
.free span { writing-mode: vertical-rl; transform: rotate(180deg); }
.foot { margin-top: 18px; font-weight: 700; font-size: 13px; }
.figs { margin-top: 30px; gap: 6px; position: relative; }
.fig { border-top: 3px solid #111; padding-top: 8px; }
.fig b { display: block; font-family: 'Archivo Black'; font-size: 54px; line-height: 1; }
.fig span { font-weight: 700; font-size: 15px; } .fig i { font-style: normal; color: #666; }
h2 { font-family: 'Archivo Black'; font-size: 28px; margin: 30px 0 12px; }
h2 .key { font-family: 'Archivo'; font-weight: 700; font-size: 13px; }
.rows { gap: 6px; } .row .n { font-weight: 800; font-size: 16px; } .row .v { font-weight: 700; font-size: 15px; }
.bar { height: 24px; }
.cols { border-bottom: 3px solid #111; }
.col .num { font-family: 'Archivo Black'; font-size: 15px; }
.labs div { font-weight: 700; font-size: 13px; }
""",
}

TAGS = {
    "kreide": {"Entfall": "fällt aus!", "Vertretung": "Vertretung", "Raumänderung": "Raum neu!",
               "Eigenregie": "<span class='a'>Eigen</span><span class='b'>regie</span>"},
    "heft": {"Entfall": "fällt aus!!", "Vertretung": "Vertretung", "Raumänderung": "anderer Raum!",
             "Eigenregie": "Eigenregie"},
    "plakat": {"Entfall": "Fällt aus", "Vertretung": "Vertretung", "Raumänderung": "Raum neu",
               "Eigenregie": "Eigenregie"},
}


def pick_theme(d: date) -> str:
    t = os.environ.get("THEME", "").strip().lower()
    return t if t in THEMES else THEMES[d.isocalendar()[1] % len(THEMES)]


def _e(s) -> str:
    return html.escape(str(s or ""))


def _hhmm(t: int) -> str:
    return f"{t // 100:02d}:{t % 100:02d}"


def _range(a: date, b: date) -> str:
    if a.month == b.month:
        return f"{a.day}.–{b.day}. {MONTHS[b.month - 1]}"
    return f"{a.day}. {MONTHS[a.month - 1]} – {b.day}. {MONTHS[b.month - 1]}"


def _wrap(theme: str, inner: str) -> str:
    css = (BASE.replace("WIDTH", str(WIDTH)) + THEME_CSS[theme]).replace("NOISE", NOISE)
    before = "<div class='shape1'></div><div class='shape2'></div>" if theme == "plakat" else ""
    after = "<div class='tray'><i></i></div>" if theme == "kreide" else ""
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>@import url('{FONTS}');{css}</style></head>"
            f"<body><div class='sheet'>{before}<div class='in'>{inner}</div>{after}</div></body></html>")


def _foot() -> str:
    return (f"<div class='foot'><span>Stand {datetime.now(TZ):%d.%m., %H:%M} Uhr</span>"
            f"<span>WebUntis-Wächter</span></div>")


def screenshot(page_html: str, width: int = WIDTH) -> bytes:
    from playwright.sync_api import sync_playwright

    exe = (os.environ.get("CHROME_PATH") or shutil.which("google-chrome")
           or shutil.which("chromium") or shutil.which("chromium-browser"))
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        try:
            page = browser.new_page(viewport={"width": width, "height": 800}, device_scale_factor=2)
            page.set_content(page_html, wait_until="networkidle", timeout=30000)
            page.evaluate("document.fonts.ready.then(() => true)")
            box = page.locator(".sheet").bounding_box()
            return page.screenshot(type="png", full_page=True,
                                   clip={"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"]})
        finally:
            browser.close()


# --------------------------------------------------------------------------
# Wochenplan
# --------------------------------------------------------------------------
def _units(lessons, timegrid):
    if lessons:
        first, last = min(l["start"] for l in lessons), max(l["end"] for l in lessons)
        timegrid = [u for u in timegrid if u[2] > first and u[1] < last]
    if not timegrid:
        pairs = sorted({(l["start"], l["end"]) for l in lessons})
        timegrid = [(str(i + 1), s, e) for i, (s, e) in enumerate(pairs)]
    return timegrid


def _lesson(theme: str, l: dict, small: bool) -> str:
    kind = l.get("kind") or ""
    ring = strike = ""
    if theme == "kreide":
        ring = CHALK_HALF if kind == "Eigenregie" else CHALK_RING if kind in ("Vertretung", "Raumänderung") else ""
        strike = CHALK_STRIKE if kind == "Entfall" else ""
    sub = " · ".join(_e(x) for x in (l.get("room"), l.get("teacher")) if x)
    tag = TAGS[theme].get(kind, "")
    return (f"<div class='l {kind}{' small' if small else ''}'>{ring}<span class='nm'>{_e(l['subject'])}{strike}</span>"
            f"<div class='r'>{sub}</div>" + (f"<div class='t'>{tag}</div>" if tag else "") + "</div>")


def week_plan(lessons: list[dict], monday: date, timegrid: list[tuple[str, int, int]],
              highlight: date | None = None) -> bytes:
    theme = pick_theme(monday)
    days = [monday + timedelta(days=i) for i in range(5)]
    lessons = [l for l in lessons if l["date"] in days]
    units = _units(lessons, timegrid)
    n = max(len(units), 1)

    cells = defaultdict(list)
    for l in lessons:
        idx = [i for i, (_, s, e) in enumerate(units) if e > l["start"] and s < l["end"]] or [0]
        cells[(days.index(l["date"]), idx[0], len(idx))].append(l)

    changes = sum(1 for l in lessons if l.get("kind"))
    kw = monday.isocalendar()[1]
    if theme == "plakat":
        head = (f"<h1>KW {kw}</h1><div class='sub'>Stundenplan · {_range(days[0], days[-1])} · "
                f"{changes} Änderung{'en' if changes != 1 else ''}</div>")
    elif theme == "heft":
        head = f"<h1>Stundenplan <u>KW {kw}</u></h1><div class='sub'>{_range(days[0], days[-1])}</div>"
    else:
        head = f"<h1>Stundenplan KW {kw}</h1><div class='sub'>{_range(days[0], days[-1])}</div>"

    today = datetime.now(TZ).date()
    note_txt = "morgen" if highlight == today + timedelta(days=1) else "heute" if highlight == today else "als Nächstes"
    out = [head, "<div class='g'>", "<div style='grid-column:1;grid-row:1'></div>"]
    for i, d in enumerate(days):
        hl = d == highlight
        if theme == "plakat":
            label = f"{WD[i]}<small>{d:%d.%m.}{' · ' + note_txt if hl else ''}</small>"
        else:
            note = f"<span class='note'>{note_txt}{' ↓' if theme == 'kreide' else '!'}</span>" if hl else ""
            label = f"{WD[i]}<small>{d:%d.%m.}</small>{note}"
        out.append(f"<div class='dh{' hl' if hl else ''}' style='grid-column:{i + 2};grid-row:1'>{label}</div>")
    for r, (name, s, _) in enumerate(units):
        out.append(f"<div class='pn' style='grid-column:1;grid-row:{r + 2}'><b>{_e(name)}{'.' if theme == 'kreide' else ''}</b>"
                   f"<small>{_hhmm(s)}</small></div>")
    used = {(i, r + k) for (i, r, span) in cells for k in range(span)}
    free_txt = {"kreide": "frei! ☀", "heft": "frei ☺", "plakat": "<span>FREI</span>"}[theme]
    for i in range(5):
        if not any(k[0] == i for k in cells):
            out.append(f"<div class='free' style='grid-column:{i + 2};grid-row:2 / span {n}'>{free_txt}</div>")
            continue
        for r in range(len(units)):
            if (i, r) not in used:
                out.append(f"<div class='c e' style='grid-column:{i + 2};grid-row:{r + 2}'></div>")
    for (i, r, span), ls in sorted(cells.items()):
        inner = "".join(_lesson(theme, l, len(ls) > 1) for l in sorted(ls, key=lambda l: l["subject"]))
        out.append(f"<div class='c' style='grid-column:{i + 2};grid-row:{r + 2} / span {span}'>{inner}</div>")
    out.append("</div>")
    out.append(_foot())
    return screenshot(_wrap(theme, "".join(out)))


# --------------------------------------------------------------------------
# Statistik
# --------------------------------------------------------------------------
def _pct(n: int, total: int) -> str:
    return f"{round(n / total * 100)} %" if total else "–"


def _cols(labels, e, g, ce, cg) -> str:
    top = max([a + b for a, b in zip(e, g)] + [1])
    cols, labs = [], []
    for label, a, b in zip(labels, e, g):
        st = ""
        if a:
            st += f"<i style='height:{a / top * 140:.1f}px;background-color:{ce}'></i>"
        if b:
            st += f"<i style='height:{b / top * 140:.1f}px;background-color:{cg}'></i>"
        num = f"<div class='num'>{a + b}</div>" if a + b else ""
        cols.append(f"<div class='col'>{num}<div class='st'>{st}</div></div>")
        labs.append(f"<div>{_e(label)}</div>")
    return f"<div class='cols'>{''.join(cols)}</div><div class='labs'>{''.join(labs)}</div>"


def statistics(lessons: list[dict], since: date, until: date) -> bytes:
    theme = pick_theme(until)
    ce, cg = SERIES[theme]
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

    h1_cls = " class='small'" if theme == "plakat" else ""
    head = (f"<h1{h1_cls}><span class='pct'>{_pct(out_n, total)}</span> deiner Stunden sind ausgefallen</h1>" if out_n
            else f"<h1{h1_cls}>Bisher ist keine Stunde ausgefallen</h1>")
    lead = f"{out_n} von {total} Stunden seit {since:%d.%m.%Y}"
    if subjects:
        name, (a, b, n) = subjects[0]
        lead += f" · am häufigsten: <b>{_e(name)}</b> ({a + b} von {n})"

    def fig(value, label, sub=""):
        return f"<div class='fig'><b>{value}</b><span>{label}{f' <i>{sub}</i>' if sub else ''}</span></div>"

    figs = ("<div class='figs'>" + fig(total, "Stunden") + fig(ent, "Entfall", _pct(ent, total))
            + fig(eig, "Eigenregie", _pct(eig, total)) + fig(ver, "Vertretung", _pct(ver, total)) + "</div>")
    key = (f"<div class='key'><span><i class='sw' style='background:{ce}'></i>Entfall</span>"
           f"<span><i class='sw' style='background:{cg}'></i>Eigenregie</span></div>")

    if subjects:
        top = max(a + b for _, (a, b, _) in subjects)
        rows = []
        for name, (a, b, n) in subjects:
            bar = ""
            if a:
                bar += f"<i style='width:{a / top * 100:.2f}%;background-color:{ce}'></i>"
            if b:
                bar += f"<i style='width:{b / top * 100:.2f}%;background-color:{cg}'></i>"
            rows.append(f"<div class='row'><div class='n'>{_e(name)}</div><div class='bar'>{bar}</div>"
                        f"<div class='v'><b>{a + b}</b> von {n}</div></div>")
        subj = f"<div class='rows'>{''.join(rows)}</div>"
    else:
        subj = "<div class='sub'>Noch nichts ausgefallen.</div>"

    weeks = sorted(by_week)[-12:]
    week_html = _cols([f"KW {w.isocalendar()[1]}" for w in weeks],
                      [by_week[w][0] for w in weeks], [by_week[w][1] for w in weeks], ce, cg)
    day_html = _cols(WD[:5], [by_day[i][0] for i in range(5)], [by_day[i][1] for i in range(5)], ce, cg)

    inner = (head + f"<div class='sub'>{lead}</div>" + figs
             + f"<h2>Ausfälle nach Fach{key}</h2>{subj}"
             + f"<div class='two'><div><h2>Pro Woche</h2>{week_html}</div>"
             + f"<div><h2>Nach Wochentag</h2>{day_html}</div></div>" + _foot())
    return screenshot(_wrap(theme, inner))

"""Schicke Bilder für Discord: als HTML gebaut und mit Chrome abfotografiert.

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

# Feste Farbe je Fach (gleiches Fach = immer gleiche Farbe)
SUBJECT_HUES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
# Diagramm-Serien, für dunklen Hintergrund geprüft
C_ENTFALL = "#eb6263"
C_EIGEN = "#9887ef"

ICON = {
    "x": '<svg viewBox="0 0 24 24" width="13" height="13"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>',
    "swap": '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h13l-4-4M20 16H7l4 4"/></svg>',
    "pen": '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16z"/></svg>',
    "door": '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 21V4a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v17M3 21h18M15 12h.01"/></svg>',
    "sun": '<svg viewBox="0 0 24 24" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>',
    "book": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#fca5a5" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2-4.5 0 2 1 3 2 3 0-3-1-5.5 1-8.5z"/></svg>',
}

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=block');
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: #0b0d14; font-family: 'Inter', system-ui, sans-serif; color: #eef0f6; }
.wrap {
  width: WIDTHpx; padding: 40px 40px 30px;
  background:
    radial-gradient(900px 500px at -5% -10%, rgba(124, 92, 255, .38), transparent 60%),
    radial-gradient(700px 450px at 105% 0%, rgba(14, 165, 233, .28), transparent 60%),
    radial-gradient(800px 600px at 50% 115%, rgba(236, 72, 153, .16), transparent 60%),
    linear-gradient(180deg, #121527 0%, #0b0d16 100%);
}
.eyebrow { font-size: 13px; font-weight: 700; letter-spacing: .22em; color: #a5b4fc; text-transform: uppercase; }
.title {
  font-size: 54px; font-weight: 900; letter-spacing: -.03em; line-height: 1.05; margin-top: 4px;
  background: linear-gradient(90deg, #c4b5fd 0%, #7dd3fc 55%, #f0abfc 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.sub { color: #9aa3b8; font-size: 16px; font-weight: 500; margin-top: 6px; }
.head { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 26px; }
.chips { display: flex; gap: 10px; }
.chip {
  display: flex; align-items: center; gap: 8px; padding: 9px 14px; border-radius: 999px;
  font-size: 14px; font-weight: 700; background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.10);
}
.chip b { font-size: 18px; font-weight: 900; }
.dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; flex: none; }
.foot { display: flex; justify-content: space-between; align-items: center; margin-top: 22px;
        color: #7c849a; font-size: 13px; font-weight: 500; }
.legend { display: flex; gap: 18px; }
.legend span { display: flex; align-items: center; gap: 7px; }
.sw { width: 16px; height: 16px; border-radius: 5px; display: inline-block; }
.brand { display: flex; align-items: center; gap: 8px; }
"""

STATUS_SWATCH = {
    "Entfall": "background:#ef4444",
    "Eigenregie": "background:linear-gradient(135deg,#ef4444 50%,#22c55e 50%)",
    "Vertretung": "background:#22c55e",
    "Raumänderung": "border:2px solid #22c55e",
}


def _e(s) -> str:
    return html.escape(str(s or ""))


def subject_color(name: str) -> str:
    return SUBJECT_HUES[sum(map(ord, name or "")) % len(SUBJECT_HUES)]


def _rgba(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{a})"


def _hhmm(t: int) -> str:
    return f"{t // 100:02d}:{t % 100:02d}"


def _page(css: str, body: str, width: int) -> str:
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{BASE_CSS.replace('WIDTH', str(width))}"
            f"{css}</style></head><body><div class='wrap'>{body}</div></body></html>")


def _foot(legend: str = "") -> str:
    now = datetime.now(TZ)
    return (f"<div class='foot'><div class='legend'>{legend}</div>"
            f"<div class='brand'>WebUntis-Wächter · Stand {now:%d.%m. %H:%M}</div></div>")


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
            return page.locator(".wrap").screenshot(type="png")
        finally:
            browser.close()


# --------------------------------------------------------------------------
# Wochenplan
# --------------------------------------------------------------------------
PLAN_CSS = """
.grid { display: grid; grid-template-columns: 78px repeat(5, 1fr); column-gap: 12px; row-gap: 10px; }
.dayhead { padding: 12px 14px; border-radius: 16px; background: rgba(255,255,255,.04);
           border: 1px solid rgba(255,255,255,.07); display: flex; align-items: baseline; gap: 8px; }
.dayhead .d { font-size: 22px; font-weight: 900; }
.dayhead .n { font-size: 14px; color: #9aa3b8; font-weight: 600; }
.dayhead.hl { background: linear-gradient(135deg, rgba(124,92,255,.45), rgba(14,165,233,.30));
              border-color: rgba(167,139,250,.7); box-shadow: 0 0 28px rgba(124,92,255,.35); }
.dayhead .pill { margin-left: auto; font-size: 10.5px; font-weight: 800; letter-spacing: .12em;
                 background: #fff; color: #4c1d95; padding: 4px 8px; border-radius: 999px; }
.per { display: flex; flex-direction: column; justify-content: center; align-items: flex-end; padding-right: 6px; }
.per .p { font-size: 22px; font-weight: 900; color: #c7cbe0; }
.per .t { font-size: 12px; font-weight: 600; color: #7c849a; }
.cell { display: flex; gap: 8px; min-height: 84px; }
.card {
  flex: 1; min-width: 0; border-radius: 16px; padding: 12px 14px; position: relative; overflow: hidden;
  display: flex; flex-direction: column; justify-content: center; gap: 7px;
}
.card .s { font-size: 18px; font-weight: 800; letter-spacing: -.01em; white-space: nowrap;
           overflow: hidden; text-overflow: ellipsis; }
.card.small .s { font-size: 14.5px; }
.meta { display: flex; gap: 6px; flex-wrap: wrap; }
.tag { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 700;
       padding: 3px 8px; border-radius: 8px; background: rgba(255,255,255,.09); color: #d5d9e6; }
.badge { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 900;
         letter-spacing: .08em; padding: 4px 9px; border-radius: 999px; align-self: flex-start; }
.k-Entfall { background: repeating-linear-gradient(135deg, rgba(239,68,68,.34) 0 12px, rgba(239,68,68,.20) 12px 24px);
             border: 1.5px solid #ef4444; box-shadow: 0 0 26px rgba(239,68,68,.38); }
.k-Entfall .s { text-decoration: line-through; text-decoration-thickness: 2.5px; color: #fecaca; }
.k-Entfall .badge { background: #ef4444; color: #fff; }
.k-Eigenregie { background: linear-gradient(135deg, rgba(239,68,68,.62) 0 50%, rgba(34,197,94,.58) 50% 100%);
                border: 1.5px solid rgba(255,255,255,.35); box-shadow: 0 0 26px rgba(250,204,21,.25); }
.k-Eigenregie .badge { background: #fff; color: #111827; }
.k-Vertretung { background: linear-gradient(135deg, rgba(34,197,94,.55), rgba(16,185,129,.28));
                border: 1.5px solid #22c55e; box-shadow: 0 0 26px rgba(34,197,94,.38); }
.k-Vertretung .badge { background: #22c55e; color: #052e16; }
.k-Raumänderung { border: 2px dashed #22c55e !important; box-shadow: 0 0 22px rgba(34,197,94,.28); }
.k-Raumänderung .badge { background: #22c55e; color: #052e16; }
.free { border-radius: 18px; border: 2px dashed rgba(255,255,255,.12); display: flex; flex-direction: column;
        align-items: center; justify-content: center; gap: 8px; color: #fbbf24; font-weight: 800; font-size: 20px;
        background: radial-gradient(circle at 50% 40%, rgba(251,191,36,.12), transparent 70%); }
.colhl { border-radius: 18px; background: rgba(124,92,255,.08); border: 1px solid rgba(167,139,250,.25); }
"""

BADGES = {
    "Entfall": ("x", "ENTFALL"),
    "Eigenregie": ("pen", "EIGENREGIE"),
    "Vertretung": ("swap", "VERTRETUNG"),
    "Raumänderung": ("door", "RAUM NEU"),
}


def _units(lessons: list[dict], timegrid: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
    if lessons:
        first, last = min(l["start"] for l in lessons), max(l["end"] for l in lessons)
        timegrid = [u for u in timegrid if u[2] > first and u[1] < last]
    if not timegrid:
        pairs = sorted({(l["start"], l["end"]) for l in lessons})
        timegrid = [(str(i + 1), s, e) for i, (s, e) in enumerate(pairs)]
    return timegrid


def _card(l: dict, small: bool) -> str:
    kind = l.get("kind")
    color = subject_color(l["subject"])
    style = "" if kind and kind != "Raumänderung" else (
        f"background:linear-gradient(135deg,{_rgba(color, .30)},{_rgba(color, .10)});"
        f"border:1px solid {_rgba(color, .45)};box-shadow:inset 4px 0 0 {color};")
    tags = ""
    if l.get("room"):
        tags += f"<span class='tag'>{ICON['door']}{_e(l['room'])}</span>"
    if l.get("teacher"):
        tags += f"<span class='tag'>{_e(l['teacher'])}</span>"
    badge = ""
    if kind in BADGES:
        icon, label = BADGES[kind]
        badge = f"<span class='badge'>{ICON[icon]}{label}</span>"
    cls = f"card k-{kind}" if kind else "card"
    if small:
        cls += " small"
    return (f"<div class='{cls}' style='{style}'><div class='s'>{_e(l['subject'])}</div>"
            f"{badge}<div class='meta'>{tags}</div></div>")


def week_plan(lessons: list[dict], monday: date, timegrid: list[tuple[str, int, int]],
              highlight: date | None = None) -> bytes:
    width = 1180
    days = [monday + timedelta(days=i) for i in range(5)]
    units = _units(lessons, timegrid)
    n = len(units)

    def row_span(l):
        idx = [i for i, (_, s, e) in enumerate(units) if e > l["start"] and s < l["end"]]
        return (idx[0], len(idx)) if idx else (0, 1)

    cells = defaultdict(list)
    for l in lessons:
        if l["date"] in days:
            r, span = row_span(l)
            cells[(days.index(l["date"]), r, span)].append(l)

    counts = Counter(l.get("kind") for l in lessons if l.get("kind"))
    chips = "".join(
        f"<div class='chip'><span class='sw' style='{STATUS_SWATCH[k]}'></span><b>{counts[k]}</b>{label}</div>"
        for k, label in (("Entfall", "Entfall"), ("Eigenregie", "Eigenregie"), ("Vertretung", "Vertretung"))
    )
    today = datetime.now(TZ).date()
    hl_label = "MORGEN" if highlight == today + timedelta(days=1) else "HEUTE" if highlight == today else "ALS NÄCHSTES"

    parts = [f"<div class='head'><div><div class='eyebrow'>Stundenplan</div>"
             f"<div class='title'>KW {monday.isocalendar()[1]}</div>"
             f"<div class='sub'>{days[0]:%d.%m.} – {days[-1]:%d.%m.%Y}</div></div>"
             f"<div class='chips'>{chips}</div></div>", "<div class='grid'>", "<div></div>"]
    for i, d in enumerate(days):
        hl = d == highlight
        pill = f"<span class='pill'>{hl_label}</span>" if hl else ""
        parts.append(f"<div class='dayhead{' hl' if hl else ''}' style='grid-column:{i + 2};grid-row:1'>"
                     f"<span class='d'>{WEEKDAYS[d.weekday()]}</span><span class='n'>{d:%d.%m.}</span>{pill}</div>")
    for r, (name, s, _) in enumerate(units):
        parts.append(f"<div class='per' style='grid-column:1;grid-row:{r + 2}'>"
                     f"<span class='p'>{_e(name)}.</span><span class='t'>{_hhmm(s)}</span></div>")
    for i, d in enumerate(days):
        if d == highlight:
            parts.append(f"<div class='colhl' style='grid-column:{i + 2};grid-row:2 / span {n};margin:-5px'></div>")
        if not any(k[0] == i for k in cells):
            parts.append(f"<div class='free' style='grid-column:{i + 2};grid-row:2 / span {n}'>{ICON['sun']}frei</div>")
    for (i, r, span), ls in sorted(cells.items(), key=lambda x: x[0]):
        small = len(ls) > 1
        inner = "".join(_card(l, small) for l in sorted(ls, key=lambda l: l["subject"]))
        parts.append(f"<div class='cell' style='grid-column:{i + 2};grid-row:{r + 2} / span {span}'>{inner}</div>")
    parts.append("</div>")

    legend = "".join(f"<span><span class='sw' style='{STATUS_SWATCH[k]}'></span>{k.replace('Raumänderung', 'Raum neu')}</span>"
                     for k in ("Entfall", "Eigenregie", "Vertretung", "Raumänderung"))
    parts.append(_foot(legend))
    return screenshot(_page(PLAN_CSS, "".join(parts), width), width)


# --------------------------------------------------------------------------
# Statistik
# --------------------------------------------------------------------------
STATS_CSS = """
.hero { display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; margin-bottom: 16px; }
.panel { border-radius: 22px; padding: 24px 26px; background: rgba(255,255,255,.045);
         border: 1px solid rgba(255,255,255,.09); }
.big { font-size: 84px; font-weight: 900; letter-spacing: -.04em; line-height: 1;
       background: linear-gradient(90deg, #fca5a5, #f0abfc 60%, #c4b5fd);
       -webkit-background-clip: text; background-clip: text; color: transparent; }
.biglabel { font-size: 16px; color: #c3c8d8; font-weight: 600; margin-top: 8px; }
.meter { display: flex; height: 16px; border-radius: 999px; overflow: hidden; background: rgba(255,255,255,.08);
         margin-top: 22px; gap: 2px; }
.meter div { height: 100%; }
.tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.tile { border-radius: 18px; padding: 16px 18px; background: rgba(255,255,255,.05);
        border: 1px solid rgba(255,255,255,.08); }
.tile .l { display: flex; align-items: center; gap: 8px; font-size: 13.5px; color: #a3abc0; font-weight: 700; }
.tile .v { font-size: 34px; font-weight: 900; margin-top: 4px; letter-spacing: -.02em; }
.tile .p { font-size: 13px; color: #7c849a; font-weight: 600; }
.h2 { font-size: 20px; font-weight: 800; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; }
.h2 .legend { font-size: 13px; color: #a3abc0; font-weight: 600; display: flex; gap: 14px; }
.h2 .legend span { display: flex; align-items: center; gap: 6px; }
.rows { display: flex; flex-direction: column; gap: 11px; }
.row { display: grid; grid-template-columns: 190px 1fr 92px; align-items: center; gap: 14px; }
.row .name { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15.5px;
             white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.track { height: 24px; border-radius: 0 7px 7px 0; display: flex; gap: 2px; }
.track div { height: 100%; }
.track div:last-child { border-radius: 0 7px 7px 0; }
.row .val { font-size: 13.5px; color: #a3abc0; font-weight: 700; text-align: right; }
.row .val b { color: #eef0f6; font-size: 16px; }
.cols { display: flex; align-items: flex-end; gap: 10px; height: 200px; padding-top: 22px;
        border-bottom: 1px solid rgba(255,255,255,.14); }
.col { flex: 1; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; height: 100%;
       max-width: 70px; position: relative; }
.col .stack { width: 100%; display: flex; flex-direction: column-reverse; gap: 2px; }
.col .stack div:last-child { border-radius: 7px 7px 0 0; }
.col .num { font-size: 13px; font-weight: 800; color: #d5d9e6; margin-bottom: 6px; }
.labels { display: flex; gap: 10px; margin-top: 8px; }
.labels div { flex: 1; max-width: 70px; text-align: center; font-size: 12px; color: #7c849a; font-weight: 600; }
.two { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; margin-top: 16px; }
.empty { color: #7c849a; font-size: 15px; padding: 18px 0; }
.top { display: flex; align-items: center; gap: 14px; margin-top: 18px; padding: 14px 16px; border-radius: 16px;
       background: linear-gradient(135deg, rgba(239,68,68,.20), rgba(152,135,239,.14));
       border: 1px solid rgba(239,68,68,.35); font-size: 15px; font-weight: 600; color: #e5e7ef; }
.top b { font-weight: 900; }
"""


def _pct(n: int, total: int) -> str:
    return f"{n / total * 100:.1f} %".replace(".", ",") if total else "–"


def _legend2() -> str:
    return (f"<div class='legend'><span><span class='sw' style='background:{C_ENTFALL}'></span>Entfall</span>"
            f"<span><span class='sw' style='background:{C_EIGEN}'></span>Eigenregie</span></div>")


def _columns(labels: list[str], e: list[int], g: list[int]) -> str:
    top = max([a + b for a, b in zip(e, g)] + [1])
    cols, labs = [], []
    for label, a, b in zip(labels, e, g):
        segs = ""
        if a:
            segs += f"<div style='height:{a / top * 160:.1f}px;background:{C_ENTFALL}'></div>"
        if b:
            segs += f"<div style='height:{b / top * 160:.1f}px;background:{C_EIGEN}'></div>"
        num = f"<div class='num'>{a + b}</div>" if a + b else ""
        cols.append(f"<div class='col'>{num}<div class='stack'>{segs}</div></div>")
        labs.append(f"<div>{_e(label)}</div>")
    return f"<div class='cols'>{''.join(cols)}</div><div class='labels'>{''.join(labs)}</div>"


def statistics(lessons: list[dict], since: date, until: date) -> bytes:
    width = 1180
    total = len(lessons)
    counts = Counter(l.get("kind") for l in lessons)
    ent, eig, ver = counts["Entfall"], counts["Eigenregie"], counts["Vertretung"]
    out = ent + eig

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

    meter = ""
    if total:
        meter = (f"<div style='width:{ent / total * 100:.2f}%;background:{C_ENTFALL}'></div>"
                 f"<div style='width:{eig / total * 100:.2f}%;background:{C_EIGEN}'></div>")
    hero = (f"<div class='panel'><div class='eyebrow'>Ausfallquote</div>"
            f"<div class='big' style='margin-top:10px'>{_pct(out, total)}</div>"
            f"<div class='biglabel'>{out} von {total} Stunden fielen aus oder waren Eigenregie</div>"
            f"<div class='meter'>{meter}</div></div>")

    def tile(label, value, sub, color):
        return (f"<div class='tile'><div class='l'><span class='dot' style='background:{color}'></span>{label}</div>"
                f"<div class='v'>{value}</div><div class='p'>{sub}</div></div>")

    tiles = ("<div class='tiles'>"
             + tile("Stunden", total, "laut Plan", "#7dd3fc")
             + tile("Entfall", ent, _pct(ent, total), C_ENTFALL)
             + tile("Eigenregie", eig, _pct(eig, total), C_EIGEN)
             + tile("Vertretung", ver, _pct(ver, total), "#22c55e")
             + "</div>")

    subjects = sorted((s for s in by_subject.items() if s[1][0] + s[1][1] > 0),
                      key=lambda s: (s[1][0] + s[1][1], s[1][0]), reverse=True)[:10]
    if subjects:
        top = max(a + b for _, (a, b, _) in subjects)
        rows = []
        for name, (a, b, n) in subjects:
            segs = ""
            if a:
                segs += f"<div style='width:{a / top * 100:.2f}%;background:{C_ENTFALL}'></div>"
            if b:
                segs += f"<div style='width:{b / top * 100:.2f}%;background:{C_EIGEN}'></div>"
            rows.append(f"<div class='row'><div class='name'><span class='dot' style='background:{subject_color(name)}'>"
                        f"</span>{_e(name)}</div><div class='track'>{segs}</div>"
                        f"<div class='val'><b>{a + b}</b> von {n}</div></div>")
        worst_name, (wa, wb, wn) = subjects[0]
        top_box = (f"<div class='top'>{ICON['book']}<span>Am meisten fällt <b>{_e(worst_name)}</b> aus: "
                   f"<b>{wa + wb} von {wn}</b> Stunden ({_pct(wa + wb, wn)})</span></div>")
        subject_html = f"<div class='rows'>{''.join(rows)}</div>{top_box}"
    else:
        subject_html = "<div class='empty'>Bisher keine Ausfälle 🎉</div>"

    weeks = sorted(by_week)[-12:]
    week_html = _columns([f"KW {w.isocalendar()[1]}" for w in weeks],
                         [by_week[w][0] for w in weeks], [by_week[w][1] for w in weeks])
    day_html = _columns(WEEKDAYS[:5], [by_day[i][0] for i in range(5)], [by_day[i][1] for i in range(5)])

    body = (f"<div class='head'><div><div class='eyebrow'>Ausfall-Statistik</div>"
            f"<div class='title'>Seit {since:%d.%m.}</div>"
            f"<div class='sub'>gesammelt seit {since:%d.%m.%Y} · nur vergangene Stunden</div></div></div>"
            f"<div class='hero'>{hero}{tiles}</div>"
            f"<div class='panel'><div class='h2'>Ausfälle nach Fach{_legend2()}</div>{subject_html}</div>"
            f"<div class='two'><div class='panel'><div class='h2'>Pro Woche</div>{week_html}</div>"
            f"<div class='panel'><div class='h2'>Nach Wochentag</div>{day_html}</div></div>"
            + _foot())
    return screenshot(_page(STATS_CSS, body, width), width)

"""Bilder für Discord: Wochen-Stundenplan und Ausfall-Statistik.

Beide Funktionen bekommen fertige Daten und geben ein PNG als Bytes zurück.
Sie kennen weder WebUntis noch Discord.
"""

from __future__ import annotations

import io
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle  # noqa: E402

# Farben (dunkel, passend zu Discord)
BG = "#1e1f22"
CARD = "#2b2d31"
GRID = "#3a3c42"
TEXT = "#efefef"
TEXT2 = "#9c9c9c"
RED = "#c62828"      # Zelle: Entfall (weiße Schrift)
GREEN = "#1b8a2e"    # Zelle: Vertretung (weiße Schrift)
GREEN_EDGE = "#0aac23"
# Diagramm-Serien (für dunklen Hintergrund geprüft, auch bei Farbschwäche unterscheidbar)
SERIES_ENTFALL = "#eb6263"
SERIES_EIGENREGIE = "#9887ef"

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
FONT = "DejaVu Sans"

plt.rcParams.update({
    "font.family": FONT,
    "text.color": TEXT,
    "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2,
    "ytick.color": TEXT2,
    "axes.edgecolor": GRID,
    "figure.facecolor": BG,
    "axes.facecolor": BG,
})


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, facecolor=BG)
    plt.close(fig)
    return buf.getvalue()


def _hhmm(t: int) -> str:
    return f"{t // 100:02d}:{t % 100:02d}"


def _minutes(t: int) -> int:
    return (t // 100) * 60 + t % 100


# --------------------------------------------------------------------------
# Wochenplan
# --------------------------------------------------------------------------
def _columns(items: list[dict]) -> list[tuple[dict, int, int]]:
    """Teilt sich überschneidende Stunden nebeneinander auf: (Stunde, Spalte, Spaltenzahl)."""
    items = sorted(items, key=lambda x: (x["start"], x["end"]))
    out, cluster, cluster_end = [], [], -1

    def flush():
        cols_end: list[int] = []
        placed = []
        for it in cluster:
            for i, end in enumerate(cols_end):
                if end <= it["start"]:
                    cols_end[i] = it["end"]
                    placed.append((it, i))
                    break
            else:
                cols_end.append(it["end"])
                placed.append((it, len(cols_end) - 1))
        out.extend((it, c, len(cols_end)) for it, c in placed)

    for it in items:
        if cluster and it["start"] >= cluster_end:
            flush()
            cluster, cluster_end = [], -1
        cluster.append(it)
        cluster_end = max(cluster_end, it["end"])
    if cluster:
        flush()
    return out


def week_plan(lessons: list[dict], monday: date, timegrid: list[tuple[str, int, int]],
              highlight: date | None = None) -> bytes:
    """lessons: dicts mit date, start, end (HHMM), subject, teacher, room, kind, note."""
    days = [monday + timedelta(days=i) for i in range(5)]
    if lessons:
        first, last = min(l["start"] for l in lessons), max(l["end"] for l in lessons)
        # nur Stunden des Rasters zeigen, die im belegten Bereich liegen
        timegrid = [u for u in timegrid if u[2] > first and u[1] < last]
    starts = [s for _, s, _ in timegrid] + [l["start"] for l in lessons]
    ends = [e for _, _, e in timegrid] + [l["end"] for l in lessons]
    if not starts:
        starts, ends = [800], [1300]
    t0, t1 = _minutes(min(starts)), _minutes(max(ends))

    H = 2.0 + (t1 - t0) / 60 * 1.35
    fig = plt.figure(figsize=(10, H))
    ax = fig.add_axes([0.08, 0.75 / H, 0.9, 1 - 2.0 / H])
    ax.set_xlim(0, 5)
    ax.set_ylim(t1 + 2, t0 - 2)
    ax.axis("off")

    kw = monday.isocalendar()[1]
    fig.text(0.08, 1 - 0.22 / H, f"Stundenplan KW {kw}", fontsize=17, weight="bold", va="top")
    fig.text(0.08, 1 - 0.55 / H, f"{days[0]:%d.%m.} – {days[-1]:%d.%m.%Y}", fontsize=10.5, color=TEXT2, va="top")

    # Kopfzeile und Zeitraster
    for i, d in enumerate(days):
        hl = d == highlight
        ax.text(i + 0.5, t0 - 8, f"{WEEKDAYS[d.weekday()]} {d:%d.%m.}", ha="center", va="bottom",
                fontsize=10.5, weight="bold" if hl else "normal", color=TEXT if hl else TEXT2)
        if hl:
            ax.add_patch(Rectangle((i + 0.02, t0 - 1), 0.96, t1 - t0 + 2, color="#26282c", zorder=0))
    for name, s, e in timegrid:
        ax.text(-0.04, _minutes(s), f"{name}.", ha="right", va="top", fontsize=9, weight="bold", color=TEXT2)
        ax.text(-0.04, _minutes(s) + 11, _hhmm(s), ha="right", va="top", fontsize=7.5, color=TEXT2)

    by_day = defaultdict(list)
    for l in lessons:
        by_day[l["date"]].append(l)

    for i, d in enumerate(days):
        if not by_day.get(d):
            ax.text(i + 0.5, (t0 + t1) / 2, "frei", ha="center", va="center", fontsize=12,
                    color=TEXT2, style="italic")
        for l, col, ncol in _columns(by_day.get(d, [])):
            w = 1 / ncol
            x, y = i + col * w + 0.025, _minutes(l["start"]) + 1.2
            bw, bh = w - 0.05, _minutes(l["end"]) - _minutes(l["start"]) - 2.4
            kind = l.get("kind")
            fill = {"Entfall": RED, "Vertretung": GREEN, "Eigenregie": RED}.get(kind, CARD)
            edge = GREEN_EDGE if kind == "Raumänderung" else fill
            box = FancyBboxPatch((x, y), bw, bh, boxstyle="round,pad=0,rounding_size=0.03",
                                 mutation_aspect=40, facecolor=fill, edgecolor=edge,
                                 linewidth=2 if kind == "Raumänderung" else 0, zorder=2)
            ax.add_patch(box)
            if kind == "Eigenregie":
                # untere rechte Hälfte grün: rot-grün geteilt
                tri = Polygon([(x + bw, y), (x + bw, y + bh), (x, y + bh)], closed=True,
                              facecolor=GREEN, edgecolor="none", zorder=2.1)
                tri.set_clip_path(box)
                ax.add_patch(tri)

            cx = x + bw / 2
            small = ncol > 1
            subj_size = 9 if small else 11
            ax.text(cx, y + bh * 0.30, l["subject"], ha="center", va="center", fontsize=subj_size,
                    weight="bold", color=TEXT, zorder=3)
            detail = " · ".join(p for p in (l.get("teacher"), l.get("room")) if p)
            label = {"Entfall": "ENTFALL", "Eigenregie": "EIGENREGIE", "Vertretung": "VERTRETUNG",
                     "Raumänderung": "RAUM NEU"}.get(kind)
            lines = [t for t in (detail, label) if t]
            ax.text(cx, y + bh * 0.70, "\n".join(lines), ha="center", va="center",
                    fontsize=7 if small else 8, color=TEXT if kind else TEXT2, zorder=3,
                    linespacing=1.25)
            if kind == "Entfall":
                ax.plot([x + bw * 0.2, x + bw * 0.8], [y + bh * 0.30] * 2, color=TEXT, lw=1.2, zorder=4)

    # Legende
    items = [(CARD, None, "normal"), (RED, None, "Entfall"), ("split", None, "Eigenregie"),
             (GREEN, None, "Vertretung"), (CARD, GREEN_EDGE, "Raum neu")]
    lx = 0.08
    for fill, edge, text in items:
        lax = fig.add_axes([lx, 0.2 / H, 0.022, 0.22 / H])
        lax.axis("off")
        lax.set_xlim(0, 1)
        lax.set_ylim(0, 1)
        if fill == "split":
            lax.add_patch(Polygon([(0, 1), (1, 1), (0, 0)], facecolor=RED))
            lax.add_patch(Polygon([(1, 1), (1, 0), (0, 0)], facecolor=GREEN))
        else:
            lax.add_patch(Rectangle((0, 0), 1, 1, facecolor=fill, edgecolor=edge or fill, lw=1.5))
        fig.text(lx + 0.028, 0.31 / H, text, fontsize=9, color=TEXT2, va="center")
        lx += 0.028 + 0.012 * len(text) + 0.04

    fig.text(0.98, 0.31 / H, f"Stand {datetime.now(ZoneInfo("Europe/Berlin")):%d.%m. %H:%M}", fontsize=8, color=TEXT2,
             va="center", ha="right")
    return _png(fig)


# --------------------------------------------------------------------------
# Statistik
# --------------------------------------------------------------------------
def statistics(lessons: list[dict], since: date, until: date) -> bytes:
    """lessons: dicts mit date, subject, kind (None für normal). Nur vergangene Stunden."""
    total = len(lessons)
    counts = Counter(l.get("kind") for l in lessons)
    entfall, eigen, vertr = counts["Entfall"], counts["Eigenregie"], counts["Vertretung"]

    by_subject = defaultdict(lambda: [0, 0, 0])  # Entfall, Eigenregie, gesamt
    by_week = defaultdict(lambda: [0, 0])
    for l in lessons:
        s = by_subject[l["subject"]]
        s[2] += 1
        monday = l["date"] - timedelta(days=l["date"].weekday())
        by_week.setdefault(monday, [0, 0])
        if l.get("kind") == "Entfall":
            s[0] += 1
            by_week[monday][0] += 1
        elif l.get("kind") == "Eigenregie":
            s[1] += 1
            by_week[monday][1] += 1

    fig = plt.figure(figsize=(10, 12.5))
    fig.text(0.06, 0.975, "Ausfall-Statistik", fontsize=19, weight="bold", va="top")
    fig.text(0.06, 0.95, f"gesammelt seit {since:%d.%m.%Y} · nur vergangene Stunden",
             fontsize=10.5, color=TEXT2, va="top")

    # Kennzahlen
    pct = (lambda n: f"{n / total * 100:.1f} %".replace(".", ",") if total else "–")
    tiles = [("Stunden", f"{total}", "laut Plan"),
             ("Entfall", f"{entfall}", pct(entfall)),
             ("Eigenregie", f"{eigen}", pct(eigen)),
             ("Vertretung", f"{vertr}", pct(vertr))]
    for i, (label, value, sub) in enumerate(tiles):
        x = 0.06 + i * 0.225
        tax = fig.add_axes([x, 0.83, 0.205, 0.095])
        tax.axis("off")
        tax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.08",
                                     facecolor=CARD, edgecolor="none", transform=tax.transAxes))
        tax.text(0.08, 0.78, label, fontsize=10, color=TEXT2, transform=tax.transAxes, va="center")
        tax.text(0.08, 0.42, value, fontsize=22, weight="bold", color=TEXT, transform=tax.transAxes,
                 va="center")
        tax.text(0.08, 0.13, sub, fontsize=9, color=TEXT2, transform=tax.transAxes, va="center")

    def style(ax):
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(length=0)

    def legend(ax):
        leg = ax.legend(loc="lower right", frameon=False, fontsize=9, ncol=2,
                        bbox_to_anchor=(1, 1.0), handlelength=1, handleheight=1)
        for t in leg.get_texts():
            t.set_color(TEXT2)

    # Ausfälle nach Fach
    ax = fig.add_axes([0.2, 0.42, 0.74, 0.33])
    subjects = sorted((s for s in by_subject.items() if s[1][0] + s[1][1] > 0),
                      key=lambda s: s[1][0] + s[1][1], reverse=True)[:10][::-1]
    fig.text(0.06, 0.785, "Ausfälle nach Fach", fontsize=13, weight="bold")
    if subjects:
        names = [s[0] for s in subjects]
        e = [s[1][0] for s in subjects]
        g = [s[1][1] for s in subjects]
        ax.barh(names, e, height=0.6, color=SERIES_ENTFALL, label="Entfall", edgecolor=BG, linewidth=2)
        ax.barh(names, g, left=e, height=0.6, color=SERIES_EIGENREGIE, label="Eigenregie",
                edgecolor=BG, linewidth=2)
        for i, s in enumerate(subjects):
            n = s[1][0] + s[1][1]
            ax.text(n, i, f"  {n} von {s[1][2]}", va="center", fontsize=9, color=TEXT2)
        ax.set_xlim(0, max(a + b for a, b in zip(e, g)) * 1.25)
        ax.set_ylim(min(-0.5, len(subjects) - 8.5), len(subjects) - 0.5)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", labelsize=10, labelcolor=TEXT)
        legend(ax)
    else:
        ax.axis("off")
        ax.text(0.5, 0.5, "Bisher keine Ausfälle", ha="center", fontsize=12,
                color=TEXT2, transform=ax.transAxes)
    style(ax)

    # Ausfälle pro Woche
    ax2 = fig.add_axes([0.08, 0.07, 0.86, 0.26])
    fig.text(0.06, 0.36, "Ausfälle pro Woche", fontsize=13, weight="bold")
    weeks = sorted(by_week)
    if weeks:
        xs = range(len(weeks))
        e = [by_week[w][0] for w in weeks]
        g = [by_week[w][1] for w in weeks]
        ax2.bar(xs, e, width=0.7, color=SERIES_ENTFALL, label="Entfall", edgecolor=BG, linewidth=1.5)
        ax2.bar(xs, g, bottom=e, width=0.7, color=SERIES_EIGENREGIE, label="Eigenregie",
                edgecolor=BG, linewidth=1.5)
        step = max(1, len(weeks) // 10)
        ax2.set_xticks(list(xs)[::step])
        ax2.set_xticklabels([f"KW {w.isocalendar()[1]}" for w in weeks][::step], fontsize=8.5)
        ax2.yaxis.grid(True, color=GRID, lw=0.6)
        ax2.set_axisbelow(True)
        ax2.set_ylim(0, max(1, max(a + b for a, b in zip(e, g))) * 1.15)
        ax2.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax2.set_xlim(-0.6, max(len(weeks), 10) - 0.4)
        legend(ax2)
    style(ax2)

    fig.text(0.98, 0.012, f"Stand {datetime.now(ZoneInfo("Europe/Berlin")):%d.%m. %H:%M}", fontsize=8, color=TEXT2, ha="right")
    return _png(fig)

#!/usr/bin/env python3
"""WebUntis-Benachrichtiger.

Lädt den Stundenplan der nächsten Tage über die WebUntis-JSON-RPC-API,
vergleicht ihn mit dem letzten Stand und schickt eine Push-Nachricht
(ntfy und/oder Telegram), wenn eine Stunde ausfällt oder sich ändert.

Konfiguration über Umgebungsvariablen (siehe README.md).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

TZ = ZoneInfo("Europe/Berlin")
STATE_FILE = Path(os.environ.get("STATE_FILE", "state/state.json"))
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "7"))
WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def env(name: str, required: bool = True) -> str:
    value = os.environ.get(name, "").strip()
    if required and not value:
        sys.exit(f"Fehler: Umgebungsvariable {name} fehlt.")
    return value


# --------------------------------------------------------------------------
# WebUntis
# --------------------------------------------------------------------------
class Untis:
    def __init__(self, server: str, school: str):
        server = server.replace("https://", "").replace("http://", "").strip("/")
        self.url = f"https://{server}/WebUntis/jsonrpc.do"
        self.school = school
        self.http = requests.Session()
        self.http.headers["User-Agent"] = "untis-notifier"
        self.login_info: dict = {}

    def call(self, method: str, params: dict | list | None = None):
        resp = self.http.post(
            self.url,
            params={"school": self.school},
            json={"id": "1", "method": method, "params": params or {}, "jsonrpc": "2.0"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            err = data["error"]
            raise RuntimeError(f"WebUntis-Fehler {err.get('code')}: {err.get('message')}")
        return data["result"]

    def login(self, user: str, password: str) -> None:
        self.login_info = self.call(
            "authenticate", {"user": user, "password": password, "client": "untis-notifier"}
        )

    def logout(self) -> None:
        try:
            self.call("logout")
        except Exception:
            pass

    def timetable(self, start: date, end: date) -> list[dict]:
        options = {
            "startDate": int(start.strftime("%Y%m%d")),
            "endDate": int(end.strftime("%Y%m%d")),
            "showSubstText": True,
            "showInfo": True,
            "showLsText": True,
            "subjectFields": ["id", "name", "longname"],
            "teacherFields": ["id", "name"],
            "roomFields": ["id", "name"],
            "klasseFields": ["id", "name"],
        }
        # Erst den eigenen Plan versuchen, sonst den Plan der Klasse.
        elements = []
        if self.login_info.get("personId"):
            elements.append((self.login_info["personId"], self.login_info.get("personType", 5)))
        if self.login_info.get("klasseId"):
            elements.append((self.login_info["klasseId"], 1))
        last_error = None
        for element_id, element_type in elements:
            try:
                opts = dict(options, element={"id": element_id, "type": element_type})
                return self.call("getTimetable", {"options": opts})
            except RuntimeError as e:
                last_error = e
        raise RuntimeError(f"Stundenplan nicht abrufbar: {last_error}")

    def timegrid(self) -> list[tuple[str, int, int]]:
        """Stundenraster eines Montags: [(Name, Start, Ende)], leer wenn nicht abrufbar."""
        try:
            days = self.call("getTimegridUnits")
        except (RuntimeError, requests.RequestException):
            return []
        for day in days:
            if day.get("day") == 2 and day.get("timeUnits"):
                return [(u.get("name") or str(i + 1), u["startTime"], u["endTime"])
                        for i, u in enumerate(day["timeUnits"])]
        return []

    def schoolyear_start(self) -> date | None:
        try:
            year = self.call("getCurrentSchoolyear")
            return datetime.strptime(str(year["startDate"]), "%Y%m%d").date()
        except (RuntimeError, requests.RequestException, KeyError, TypeError, ValueError):
            return None


# --------------------------------------------------------------------------
# Änderungen erkennen
# --------------------------------------------------------------------------
def names(items: list[dict], key: str = "name") -> str:
    return ", ".join(i.get(key) or i.get("name") or "?" for i in items if i)


def changes_in(items: list[dict]) -> list[str]:
    """Liefert 'alt -> neu' für ersetzte Lehrer oder Räume."""
    out = []
    for i in items:
        if i.get("orgid") or i.get("orgname"):
            out.append(f"{i.get('orgname', '?')} → {i.get('name', '?')}")
    return out


EIGENREGIE_WORDS = ("eigenregie", "eigenverantwort", "selbstständig", "selbststaendig", "arbeitsauftrag")


def describe(lesson: dict) -> tuple[str, str] | None:
    """Gibt (Art, Beschreibung) zurück, wenn die Stunde besonders ist, sonst None."""
    code = lesson.get("code", "")
    subst = (lesson.get("substText") or "").strip()
    teacher_changes = changes_in(lesson.get("te", []))
    room_changes = changes_in(lesson.get("ro", []))

    texts = " ".join(str(lesson.get(k) or "") for k in ("substText", "info", "lstext")).lower()
    if any(w in texts for w in EIGENREGIE_WORDS) or re.search(r"\beva\b", texts):
        kind = "Eigenregie"
    elif code == "cancelled":
        kind = "Entfall"
    elif code == "irregular" or teacher_changes or room_changes:
        kind = "Vertretung" if teacher_changes or code == "irregular" else "Raumänderung"
    elif subst:
        kind = "Info"
    else:
        return None

    d = datetime.strptime(str(lesson["date"]), "%Y%m%d")
    start = f"{lesson['startTime']:04d}"
    end = f"{lesson['endTime']:04d}"
    subject = names(lesson.get("su", []), "longname") or lesson.get("lstext") or "Stunde"

    lines = [
        f"{WEEKDAYS[d.weekday()]} {d:%d.%m.} {start[:2]}:{start[2:]}–{end[:2]}:{end[2:]}: {subject}"
    ]
    if teacher_changes:
        lines.append("Lehrer: " + "; ".join(teacher_changes))
    if room_changes:
        lines.append("Raum: " + "; ".join(room_changes))
    if subst:
        lines.append(subst)
    return kind, "\n".join(lines)


def collect(lessons: list[dict]) -> dict[str, dict]:
    result = {}
    for lesson in lessons:
        info = describe(lesson)
        if not info:
            continue
        kind, text = info
        key = f"{lesson['date']}-{lesson['startTime']}-{lesson.get('id')}"
        result[key] = {"kind": kind, "text": text, "date": lesson["date"]}
    return result


# --------------------------------------------------------------------------
# Benachrichtigen
# --------------------------------------------------------------------------
TELEGRAM_CHAT_FILE = STATE_FILE.parent / "telegram_chat.json"

# Profilbild und Titel der Discord-Nachricht je nach Art der Änderung.
ICONS = {
    "Entfall": "entfall",
    "Eigenregie": "eigenregie",
    "Vertretung": "vertretung",
    "Raumänderung": "vertretung",
}
TITLES = {
    "Entfall": "❌ Entfall",
    "Eigenregie": "📝 Arbeiten in Eigenregie",
    "Vertretung": "🔄 Vertretung",
    "Raumänderung": "🚪 Raumänderung",
    "Info": "ℹ️ Info",
}


USERNAMES = {
    "Entfall": "Entfall",
    "Eigenregie": "Arbeiten in Eigenregie",
    "Vertretung": "Vertretung",
    "Raumänderung": "Raumänderung",
}


def icon_url(kind: str | None) -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY")
    name = ICONS.get(kind or "")
    if not repo or not name:
        return None
    branch = os.environ.get("GITHUB_REF_NAME") or "main"
    return f"https://raw.githubusercontent.com/{repo}/{branch}/webuntis-waechter/icons/{name}.png"


def telegram_chat_id(token: str) -> str | None:
    """Chat-ID aus Secret, gespeichertem Stand oder der letzten Nachricht an den Bot."""
    chat_id = env("TELEGRAM_CHAT_ID", required=False)
    if chat_id:
        return chat_id
    if TELEGRAM_CHAT_FILE.exists():
        return json.loads(TELEGRAM_CHAT_FILE.read_text(encoding="utf-8"))["chat_id"]
    resp = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30)
    resp.raise_for_status()
    for update in reversed(resp.json().get("result", [])):
        msg = update.get("message") or update.get("edited_message")
        if msg and msg.get("chat", {}).get("type") == "private":
            chat_id = str(msg["chat"]["id"])
            TELEGRAM_CHAT_FILE.parent.mkdir(parents=True, exist_ok=True)
            TELEGRAM_CHAT_FILE.write_text(json.dumps({"chat_id": chat_id}), encoding="utf-8")
            print("Telegram-Chat gefunden und gespeichert.")
            return chat_id
    print("Telegram: Noch keine Nachricht an den Bot gefunden. Schreib dem Bot /start.")
    return None


def notify(title: str, message: str, kind: str | None = None) -> None:
    sent = False
    errors = []
    channels = []

    topic = env("NTFY_TOPIC", required=False)
    if topic:
        server = env("NTFY_SERVER", required=False) or "https://ntfy.sh"
        try:
            requests.post(
                server.rstrip("/"),
                json={"topic": topic, "title": title, "message": message, "tags": ["school"]},
                timeout=30,
            ).raise_for_status()
            sent = True
            channels.append("ntfy")
        except requests.RequestException as e:
            errors.append(f"ntfy: {e}")

    token = env("TELEGRAM_BOT_TOKEN", required=False)
    if token:
        try:
            chat_id = telegram_chat_id(token)
            if chat_id:
                requests.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": f"{title}\n\n{message}"},
                    timeout=30,
                ).raise_for_status()
                sent = True
                channels.append("Telegram")
        except requests.RequestException:
            # Die Fehlermeldung enthält die URL mit dem Token, deshalb nicht ausgeben.
            errors.append("Telegram: Senden fehlgeschlagen (Token prüfen).")

    webhook = env("DISCORD_WEBHOOK_URL", required=False)
    if webhook:
        text = f"@everyone\n**{title}**\n{message}"
        if len(text) > 1990:
            text = text[:1985] + "\n…"
        try:
            requests.post(
                webhook,
                json={
                    "content": text,
                    # Eigener Name je Art, sonst fasst Discord die Nachrichten
                    # zusammen und zeigt nur das erste Profilbild.
                    "username": USERNAMES.get(kind or "", "WebUntis-Wächter"),
                    "allowed_mentions": {"parse": ["everyone"]},
                    **({"avatar_url": icon_url(kind)} if icon_url(kind) else {}),
                },
                timeout=30,
            ).raise_for_status()
            sent = True
            channels.append("Discord")
        except requests.RequestException:
            # Die Fehlermeldung enthält die Webhook-URL, deshalb nicht ausgeben.
            errors.append("Discord: Senden fehlgeschlagen (Webhook-URL prüfen).")

    for e in errors:
        print(e)
    if not sent:
        if errors:
            raise RuntimeError("Keine Nachricht konnte gesendet werden.")
        print("Kein Benachrichtigungsweg eingerichtet (NTFY_TOPIC, TELEGRAM_BOT_TOKEN oder DISCORD_WEBHOOK_URL).")
    elif os.environ.get("SHOW_MESSAGES") == "1":
        print(f"--- {title}\n{message}\n")
    else:
        # Logs können öffentlich sein: keinen Stundenplan-Inhalt ausgeben.
        print(f"Nachricht gesendet über: {', '.join(channels)}.")


def send_image(text: str, png: bytes, filename: str) -> None:
    """Schickt ein Bild an Discord (andere Wege können keine Bilder)."""
    webhook = env("DISCORD_WEBHOOK_URL", required=False)
    if not webhook:
        print("Bilder gehen nur an Discord: DISCORD_WEBHOOK_URL fehlt.")
        return
    payload = {"content": text, "username": "Stundenplan", "allowed_mentions": {"parse": []}}
    try:
        resp = requests.post(
            webhook,
            params={"wait": "true"},
            data={"payload_json": json.dumps(payload)},
            files={"files[0]": (filename, png, "image/png")},
            timeout=60,
        )
        resp.raise_for_status()
    except requests.RequestException:
        # Die Fehlermeldung enthält die Webhook-URL, deshalb nicht ausgeben.
        raise RuntimeError("Discord: Bild senden fehlgeschlagen (Webhook-URL prüfen).") from None
    print(f"Bild gesendet: {filename} (Nachricht {resp.json().get('id')})")


# --------------------------------------------------------------------------
# Stundenplan-Bild und Statistik
# --------------------------------------------------------------------------
def subject_name(lesson: dict) -> str:
    su = lesson.get("su") or [{}]
    long, short = su[0].get("longname") or "", su[0].get("name") or ""
    name = long if long and len(long) <= 16 else short or long
    return name or lesson.get("lstext") or "Stunde"


def kind_of(lesson: dict) -> str | None:
    info = describe(lesson)
    return info[0] if info and info[0] != "Info" else None


def plan_item(lesson: dict) -> dict:
    return {
        "date": datetime.strptime(str(lesson["date"]), "%Y%m%d").date(),
        "start": lesson["startTime"],
        "end": lesson["endTime"],
        "subject": subject_name(lesson),
        "teacher": names(lesson.get("te", [])),
        "room": names(lesson.get("ro", [])),
        "kind": kind_of(lesson),
    }


HISTORY_FILE = STATE_FILE.parent / "history.json"


def update_history(lessons: list[dict], start: date, end: date) -> dict:
    """Merkt sich jede Stunde. Die Schule gibt alte Pläne nicht heraus, daher sammeln wir selbst.

    Stunden, die schon vorbei sind, bleiben wie zuletzt gesehen. Künftige Stunden im
    abgefragten Zeitraum, die es nicht mehr gibt, werden entfernt.
    """
    history = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else {}
    now_int = int(datetime.now(TZ).strftime("%Y%m%d%H%M"))
    seen = set()
    for l in lessons:
        key = f"{l['date']}-{l['startTime']}-{l.get('id')}"
        seen.add(key)
        if key in history and history[key]["d"] * 10000 + history[key]["e"] <= now_int:
            continue  # vorbei: nicht mehr ändern
        history[key] = {"d": l["date"], "s": l["startTime"], "e": l["endTime"],
                        "su": subject_name(l), "k": kind_of(l) or ""}
    s_int, e_int = int(start.strftime("%Y%m%d")), int(end.strftime("%Y%m%d"))
    for key in [k for k, v in history.items() if k not in seen and s_int <= v["d"] <= e_int
                and v["d"] * 10000 + v["e"] > now_int]:
        del history[key]
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")
    return history


def render(name: str, *args) -> bytes:
    """Schickes Design per Chrome, sonst die einfache Version mit matplotlib."""
    try:
        import design
        return getattr(design, name)(*args)
    except Exception as e:  # noqa: BLE001 - Bild soll trotzdem kommen
        print(f"Design-Bild fehlgeschlagen ({type(e).__name__}), nehme einfache Version.")
        import bilder
        return getattr(bilder, name)(*args)


def send_plan(untis: "Untis") -> None:
    now = datetime.now(TZ)
    today = now.date()
    # Ab Freitagnachmittag und am Wochenende kommt die nächste Woche.
    if today.weekday() >= 5 or (today.weekday() == 4 and now.hour >= 14):
        monday = today + timedelta(days=7 - today.weekday())
    else:
        monday = today - timedelta(days=today.weekday())
    nxt = today + timedelta(days=1)
    while nxt.weekday() >= 5:
        nxt += timedelta(days=1)

    lessons = untis.timetable(monday, monday + timedelta(days=4))
    update_history(lessons, monday, monday + timedelta(days=4))
    items = [plan_item(l) for l in lessons]
    png = render("week_plan", items, monday, untis.timegrid(), nxt)
    changes = sum(1 for i in items if i["kind"])
    text = f"📅 **Stundenplan KW {monday.isocalendar()[1]}**"
    text += f" · {changes} Änderung{'en' if changes != 1 else ''}" if changes else " · keine Änderungen"
    print(f"{len(items)} Stunden im Plan.")
    send_image(text, png, "stundenplan.png")


def send_stats(untis: "Untis") -> None:
    now = datetime.now(TZ)
    today = now.date()
    # Was die Schule noch herausgibt, in den Verlauf übernehmen.
    week_start = today - timedelta(days=today.weekday())
    try:
        history = update_history(untis.timetable(week_start, today), week_start, today)
    except (RuntimeError, requests.RequestException) as e:
        print(f"Aktuelle Woche nicht abrufbar: {e}")
        history = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else {}

    now_int = int(now.strftime("%Y%m%d%H%M"))
    items = [{"date": datetime.strptime(str(v["d"]), "%Y%m%d").date(), "subject": v["su"],
              "kind": v["k"] or None}
             for v in history.values() if v["d"] * 10000 + v["e"] <= now_int]
    if not items:
        print("Noch keine vergangenen Stunden gesammelt.")
        return
    since = min(i["date"] for i in items)
    until = max(i["date"] for i in items)
    png = render("statistics", items, since, until)

    this_week = [i for i in items if i["date"] >= week_start and i["kind"] in ("Entfall", "Eigenregie")]
    total_out = sum(1 for i in items if i["kind"] in ("Entfall", "Eigenregie"))
    text = (f"📊 **Ausfall-Statistik** · diese Woche {len(this_week)} ausgefallen, "
            f"seit {since:%d.%m.} insgesamt {total_out} von {len(items)} Stunden")
    print(f"{len(items)} vergangene Stunden ausgewertet.")
    send_image(text, png, "statistik.png")


# --------------------------------------------------------------------------
# Hauptprogramm
# --------------------------------------------------------------------------
def main() -> None:
    if "--test" in sys.argv:
        # Eine Beispielnachricht für jede Art, damit man alle Profilbilder sieht.
        examples = [
            ("Entfall", "TEST: Mo 01.01. 08:00–08:45: Mathe"),
            ("Eigenregie", "TEST: Mo 01.01. 09:50–10:35: Deutsch\nArb. in Eigenregie"),
            ("Vertretung", "TEST: Mo 01.01. 11:40–12:25: Englisch\nLehrer: MÜL → SCH"),
            ("Raumänderung", "TEST: Mo 01.01. 13:30–14:15: Bio\nRaum: A12 → B3"),
        ]
        for kind, text in examples:
            notify(TITLES[kind], text, kind)
        notify("↩️ Änderung zurückgenommen", "TEST: Findet wieder normal statt:\nMo 01.01. 08:00–08:45: Mathe")
        return

    if not any(os.environ.get(n) for n in ("UNTIS_SERVER", "UNTIS_SCHOOL", "UNTIS_USER", "UNTIS_PASSWORD")):
        print("Noch keine WebUntis-Secrets eingetragen, nichts zu tun.")
        return

    untis = Untis(env("UNTIS_SERVER"), env("UNTIS_SCHOOL"))
    untis.login(env("UNTIS_USER"), env("UNTIS_PASSWORD"))

    if "--plan" in sys.argv or "--stats" in sys.argv:
        try:
            if "--plan" in sys.argv:
                send_plan(untis)
            if "--stats" in sys.argv:
                send_stats(untis)
        finally:
            untis.logout()
        return

    try:
        today = datetime.now(TZ).date()
        lessons = untis.timetable(today, today + timedelta(days=DAYS_AHEAD))
    finally:
        untis.logout()
    update_history(lessons, today, today + timedelta(days=DAYS_AHEAD))

    current = collect(lessons)
    first_run = not STATE_FILE.exists()
    old = {} if first_run else json.loads(STATE_FILE.read_text(encoding="utf-8"))

    new_items = [v for k, v in current.items() if old.get(k, {}).get("text") != v["text"]]
    # Änderungen, die wieder zurückgenommen wurden (nur für heute und später).
    today_int = int(today.strftime("%Y%m%d"))
    reverted = [v for k, v in old.items() if k not in current and v["date"] >= today_int]

    print(f"{len(lessons)} Stunden geladen, {len(current)} besondere, "
          f"{len(new_items)} neu, {len(reverted)} zurückgenommen.")

    if first_run:
        summary = "\n\n".join(f"[{v['kind']}] {v['text']}" for v in new_items) or "Gerade keine Änderungen."
        notify("WebUntis-Wächter läuft ✅", summary)
    else:
        for v in sorted(new_items, key=lambda v: v["text"]):
            notify(TITLES.get(v["kind"], v["kind"]), v["text"], v["kind"])
        for v in reverted:
            notify("↩️ Änderung zurückgenommen", f"Findet wieder normal statt:\n{v['text']}")

    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

# WebUntis-Wächter

Prüft den WebUntis-Stundenplan für die nächsten 7 Tage und schickt eine Push-Nachricht über ntfy, wenn
- eine Stunde **ausfällt** (❌ Entfall),
- es eine **Vertretung** oder einen **Raumwechsel** gibt (🔄),
- eine Änderung **zurückgenommen** wird (↩️).

Der Workflow liegt in `.github/workflows/webuntis-waechter.yml`. Er läuft Mo–Fr alle 15 Minuten von ca. 5 bis 21 Uhr und sonntags stündlich am Nachmittag und Abend.

Das Repo ist öffentlich. Deshalb schreibt das Skript keinen Stundenplan-Inhalt ins Actions-Log. Zugangsdaten liegen nur in den Repository-Secrets.

## Secrets

Einzutragen unter **Settings → Secrets and variables → Actions**:

| Name | Inhalt |
|---|---|
| `UNTIS_SERVER` | Server aus der WebUntis-Adresse, z. B. `nessa.webuntis.com` |
| `UNTIS_SCHOOL` | Schulname aus der Adresse (`?school=...`) |
| `UNTIS_USER` | WebUntis-Benutzername |
| `UNTIS_PASSWORD` | WebUntis-Passwort |
| `NTFY_TOPIC` | ntfy-Topic, das in der ntfy-App abonniert ist |

Optional statt ntfy: `TELEGRAM_BOT_TOKEN` (Bot über @BotFather anlegen und dem Bot einmal `/start` schreiben). Die Chat-ID findet das Skript selbst und speichert sie. Alternativ `TELEGRAM_CHAT_ID` setzen.

Oder Discord: `DISCORD_WEBHOOK_URL` (Server → Einstellungen → Integrationen → Webhooks → Webhook-URL kopieren).

## Testen

**Actions → WebUntis-Wächter → Run workflow**:
- mit Haken bei „Nur Testnachricht schicken“: nur eine Testnachricht,
- ohne Haken: echter Lauf. Der erste Lauf schickt „WebUntis-Wächter läuft ✅“ mit allen aktuellen Änderungen. Danach kommen nur noch neue Änderungen.

## Fehler

- `WebUntis-Fehler -8504: bad credentials`: Benutzername/Passwort falsch, oder die Schule nutzt nur SSO (Microsoft, IServ …).
- `Stundenplan nicht abrufbar`: Die Schule erlaubt keinen API-Abruf.
- Nachrichten kommen ein paar Minuten zu spät: Das ist normal, GitHub startet geplante Läufe oft verzögert.

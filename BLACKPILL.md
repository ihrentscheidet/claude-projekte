# Blackpill

Blackpill ist ein umbenannter Fork von OneClient (Polyfrost, https://github.com/Polyfrost/OneLauncher).
Lizenz: GPL-3.0, siehe LICENSE und ATTRIBUTION.md. Wer Blackpill weitergibt, muss den Quellcode mitliefern
oder verlinken und die Copyright-Hinweise von Polyfrost behalten.

## Bauen (Windows)

1. Rust installieren: https://rustup.rs
2. Im Visual Studio Installer die Workload "Desktop development with C++" installieren.
3. PowerShell im Projektordner öffnen und `.\build-windows.ps1` ausführen.
   Falls Skripte blockiert sind: `powershell -ExecutionPolicy Bypass -File .\build-windows.ps1`
4. Der Installer liegt danach in `target\release\` (`Blackpill_<version>_x64-setup.exe`).

Der Installer ist nicht signiert. Windows SmartScreen warnt deshalb beim ersten Start
("Weitere Informationen" > "Trotzdem ausführen").

## Was geändert wurde

- Name überall in der Oberfläche, im Fenstertitel, in der .exe und im Installer: Blackpill
- Programmdatei: `blackpill.exe` (Cargo-Paket heißt intern weiter `oneclient_app`)
- App-Icons (`packages/oneclient_app/icons/`) und Logos (`assets/logo.svg`, `assets/icons/icon-logo.svg`): schwarze Pille
- Eigener Datenordner (`%APPDATA%\Blackpill\Blackpill`), eigenes Link-Schema (`blackpill://`), eigene IPC-Pipe.
  Blackpill und ein installiertes OneClient kommen sich so nicht in die Quere.
- Auto-Updater aus: `UPDATER_ENABLED` in `packages/oneclient_app/src/constants.rs`.
  Sonst würde das offizielle OneClient diese Version beim ersten Update ersetzen.
- Absturzberichte gehen nicht mehr an das Sentry von Polyfrost.
  Sie sind nur aktiv, wenn beim Bauen `ONECLIENT_SENTRY_DSN` gesetzt ist.
- Heruntergeladene Übersetzungen: "OneClient" wird beim Laden durch "Blackpill" ersetzt.

## Nicht geändert

- Interne Crate-Namen (`oneclient_*`), Übersetzungs-Schlüssel und Umgebungsvariablen (`ONECLIENT_*`)
- Server: Die App nutzt weiter die Dienste von Polyfrost (Metadaten, Übersetzungen, Polyfrost Plus,
  Microsoft-Anmeldung, Discord). Dafür gelten deren Nutzungsbedingungen.
- GitHub-Workflows in `.github/` (nutzen Polyfrost-Secrets und Signierung, laufen so nicht)
- Linux-/macOS-Paketdateien in `distribution/`

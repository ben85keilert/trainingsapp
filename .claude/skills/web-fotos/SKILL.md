---
name: web-fotos
description: >-
  Bildschirmfotos und Klicks der trainingsapp ohne Handy — die App läuft als Flet-Web-Server mit eigener Test-Datenbank, ein kopfloses Chromium in Handybreite (412 × 860) fotografiert und klickt über das DevTools-Protokoll, für Fehler einzelner Browser auch ein kopfloses Firefox (WebDriver BiDi). Für alles, was man sehen muss statt rechnen: passt eine Zeile in die Breite, wie sieht ein Blatt aus, was zeigt eine Ansicht nach einem Tipp. Auslöser: „Bildschirmfoto“, „Web-Foto“, „schau dir die Ansicht an“, „passt das in die Breite?“, „prüfe am Bildschirm“, „geht in Firefox nicht“, „/web-fotos“ — und von selbst nach Layoutänderungen in `ui/`, bevor „passt“ behauptet wird. Ersetzt keinen Gerätetest (Tastatur, Gesten, Bluetooth, GPS, Kamera).
---

# Web-Fotos der App

Layoutfehler (eine zu breite Knopfzeile, ein abgeschnittenes Blatt) sieht kein Test. Statt zu
überschlagen: die App im Browser rendern, fotografieren, das Bild ansehen. Am 12.11.2026 war
eine Kopfzeile zu breit, die Korrektur wurde erst nur gerechnet — mit diesem Skill ist die
Prüfung ein Befehl.

Alle Skripte liegen in `.claude/skills/web-fotos/scripts/`. Arbeitsordner ist ein Ordner im
**Scratchpad der Sitzung** (hier `$W`), nie im Projekt.

## Ablauf

1. **Testdaten** (vor dem Start, eigene Datenbank — nie Bens echte):
   `uv run python .claude/skills/web-fotos/scripts/daten_beispiel.py $W/daten`
   legt Plan, Einträge mit Notizen, Notizen zum Tag und Tagesfelder an. Für anderes die Datei
   ins Scratchpad kopieren und zuschneiden (`AppState.starten()` mit
   `TRAININGSAPP_DATA_DIR=$W/daten`, dann die Repositories wie in den Tests).
2. **Starten:** `.claude/skills/web-fotos/scripts/starten.sh $W [app-port] [cdp-port]`
   (Vorgabe 8591/9391; bei „Port belegt“ andere nehmen — eine zweite Sitzung fotografiert
   vielleicht gerade). Meldet `bereit: … Breite 412`. Steht dort eine andere Breite, ist die
   Halte-Verbindung nicht da — nicht fotografieren, neu starten.
3. **Fotografieren und klicken** — mehrere Befehle in einem Aufruf:
   `uv run python .claude/skills/web-fotos/scripts/cdp.py <cdp-port> klick 360 810 foto $W/1.png`
   Befehle: `nav`, `frisch`, `klick`, `doppelklick`, `lang`, `ziehen`, `rollen`, `rollen_bei`, `tippen`,
   `warten`, `foto`, `foto_still`, `js` (Kopf von `cdp.py`). **Das Foto mit Read ansehen**, dann erst den
   nächsten Klick setzen: Fotokoordinaten sind Klickkoordinaten, und sie verschieben sich mit
   jedem Layout. **Immer mit `timeout 100` davor** (`timeout 100 uv run python …/cdp.py …`):
   Hängt die Seite, hinge der Aufruf sonst bis zum Abbruch der Sitzung.
   **Ziehen mit Foto mittendrin, Finger, Gedrückthalten:**
   `timeout 100 uv run python .claude/skills/web-fotos/scripts/geste.py <cdp-port> <maus|finger>
   <x1> <y1> <x2> <y2> [mitte.png [danach.png]]` — das erste Foto entsteht vor dem Loslassen
   (Ablageziele, die nur beim Ziehen erscheinen); `… geste.py <cdp-port> tipp <x> <y> [foto]`,
   `… halten <x> <y> [foto]` (0,9 s).
4. **Nach jeder Codeänderung:** `beenden.sh $W`, dann `starten.sh $W` — der Server lädt Code
   nicht neu, alte Fotos zeigten alten Code.
5. **Am Ende:** `.claude/skills/web-fotos/scripts/beenden.sh $W` (auch Firefox).

**Firefox** (2.12.2026 — Paketbilder blieben dort leer, in Chrome nicht; Chromium allein hätte es
nie gezeigt): Meldet Ben einen Fehler aus einem bestimmten Browser, oder geht etwas „im Browser“
nicht, das in Chromium läuft, dieselben Schritte in Firefox.

- `.claude/skills/web-fotos/scripts/firefox.sh $W [bidi-port]` (Vorgabe 9491) startet es
  neben dem Server aus Schritt 2, Profil in `$W/firefox`.
- `timeout 100 uv run python .claude/skills/web-fotos/scripts/bidi.py <bidi-port> nav http://127.0.0.1:<app-port>/ klick 154 810 foto $W/f1.png konsole $W/konsole.txt`
  — Befehle wie bei `cdp.py` (`nav`, `klick`, `tippen`, `warten`, `foto`, `js`), dazu
  `konsole <datei>`: was die Seite in diesem Aufruf in die Konsole schrieb. Die Breite setzt
  jeder Aufruf selbst, eine Halte-Verbindung braucht es nicht. Jeder Aufruf ist eine eigene
  BiDi-Sitzung; `nav` beginnt auch hier eine neue Flet-Sitzung.
- **Der echte Pyodide-Build** (Fehler, die nur dort auftreten): `dist/web` (Commit in
  `dist/web/stand.json`) mit `python3 -m http.server <port> --bind 127.0.0.1 --directory dist/web`
  ausliefern, dann `nav` und `warten 15` — Pyodide lädt länger als der Server. Bauen nur Ben.
- Ob sich etwas bewegt (Bildfolge, Uhr): mehrere `foto` im Abstand von 0,6 s und denselben
  Ausschnitt vergleichen (PIL, `md5`); zwei gleiche können in eine Haltephase fallen.

Wegmarken bei 412 × 860: Navigationsleiste unten bei y ≈ 810 (Heute 50, Übungen 154,
Messung 257, Verlauf 360); Reiter einer Ansicht bei y ≈ 78; Zahnrad oben rechts (392, 28).

## Fallen (alle schon einmal passiert)

- **Weder der Flet-Web-Server noch `python3 -m http.server` sendet die Content-Security-Policy
  des Servers.** Was dort geht, kann auf `trainingsapp.osteo-ebert.de` blockiert sein (2.12.2026:
  Bilder aus Paketen gingen am Flet-Server in Firefox, auf dem Server nicht — Firefox dekodiert
  Bilder über `blob:`-Adressen, die CSP ließ nur `'self' data:` zu; Homepage `cb1f5c9`,
  ADR-0024, Nachtrag „Bilder in Firefox“). Ein Fehler, der nur auf dem Server auftritt: erst
  dort messen (`bidi.py … nav https://trainingsapp.osteo-ebert.de/ … konsole …`), die Konsole auf
  `Content-Security-Policy` durchsuchen. Eine Korrektur gegen `dist/web` **hinter der CSP** prüfen:
  den Ordner mit einem kleinen Server ausliefern, der die Kopfzeile aus `../Homepage/infra/Caddyfile`
  (Block der Web-Fassung) mitschickt.
- **Nie `pkill -f`/`pgrep -f`** mit einem Muster, das in der eigenen Befehlszeile steht — es
  trifft die eigene Shell (Exit 144). Beenden nur über die Ports (`beenden.sh`, `fuser -k`).
- **Breite nur über `halten.py`.** Setzt ein einzelner Aufruf die Breite und trennt sich, hebt
  Chromium sie auf — Flutter layoutet dann auf 500 px, Klicks liegen daneben.
- **`nav` beginnt eine neue Flet-Sitzung** (laufende Einheit weg); `frisch` leert dazu den
  Speicher. Innerhalb der App klicken, wenn der Zustand zählen soll.
- **Nie „zum Neuzeichnen“ irgendwohin tippen** — der Tipp öffnet, was darunter liegt. `foto`
  schickt selbst ein Mausrad-Ereignis, weil kopfloses Chromium sonst das alte Bild liefert;
  im Zweifel zwei Fotos vergleichen (`md5sum`).
- **Hover:** Nach einem Klick stellt `cdp.py` den Zeiger an den Rand; ein Knopf unter dem
  Zeiger sähe sonst „gewählt“ aus. `foto` schickt sein Mausrad-Ereignis aber an (200, 500):
  Ein Control an dieser Stelle sieht auf dem Foto „überfahren“ aus (ein mittleres Segment
  wirkte grau, 17.11.2026) — ein paar Pixel weiterrollen und noch einmal fotografieren.
- **Offene Flutter-Menüs mit `foto_still` fotografieren:** Das Mausrad-Ereignis von `foto`
  schließt sie; `foto_still` schickt stattdessen einen Mauszug an den Rand (19.11.2026: das
  Ebenen-Menü des Fokus). Eigene Menükarten in der Fläche (Ablaufbild) bleiben auch bei `foto`
  stehen.
- **Text tippen:** erst das Feld anklicken, dann `tippen`.
- **FastAPI:** `starten.sh` nimmt `uv run --with "fastapi==0.143.2"` — die neueste verträgt
  flet-web 1.0.3 nicht („openapi_prefix“). Nichts ins `.venv` installieren.
- **Reagiert die Seite nicht mehr** („Receive loop error“ in `$W/server.log`): ein Invoke
  traf ein ersetztes Control — das ist ein Befund an der App, nicht am Werkzeug
  (`ui/flet_absicherung.py`).
- **Schrift** kann kopflos leicht anders umbrechen als am Handy. Kamera: Chromium läuft mit
  Fake-Kamera.
- **Eigene Fotos und Anhänge bleiben leer:** Was die App als Dateipfad an `ft.Image` gibt,
  liefert der Flet-Web-Server nicht aus — die Stelle ist auf dem Foto leer. Das ist kein Befund
  an der App. **Bilder aus Paketen** (Symbol, Bildfolge, Erklärbild) zeigt er seit 2.12.2026:
  `server.py` lässt `ui/components/bildquelle.py` den Weg des Browsers gehen (Base64-Text).
  Fehlt eines davon auf dem Foto, ist das ein Befund. Ein einzelnes Bild für sich (Einfärben
  eines SVG, Zuschnitt, ein eigenes Foto) zeigt eine kleine eigene Flet-Seite im Scratchpad, die
  die Datei aus ihrem `assets_dir` lädt (18.11.2026: das Paketsymbol blieb leer, eine Runde ging
  an die Suche). Dieselbe Seite grenzt ab, **wie** ein Bild an `ft.Image` geht — als Adresse,
  Base64-Text oder Bytes nebeneinander (2.12.2026: so fiel auf, dass Firefox Bytes nicht zeigt).
- **Eigene Erweiterungen** (flet_ble, flet_hochladen, …) gibt es im Browser nicht — dafür im
  Scratchpad ein eigenes Startskript nach dem Muster von `server.py`, das den Dienst im
  `AppState` durch einen Nachbau ersetzt.

## Was der Skill nicht ersetzt

Bildschirmtastatur (verdeckt sie Felder?), Wischgesten, Zurück-Geste, Android-Leisten,
Bluetooth, GPS, Benachrichtigungen — das bleibt Gerätetest (`docs/offene_fragen.md`,
Abschnitt 2). Im Bericht steht, was am Foto geprüft wurde und was nur am Gerät geht.

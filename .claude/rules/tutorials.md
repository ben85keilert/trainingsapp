---
paths:
  - "**/*tutorial*"
  - "**/*neuigkeit*"
  - "src/trainingsapp/data/neu.toml"
  - "erweiterungen/flet_lage/**"
---

# Tutorials und Neuigkeiten

Vertrag: `docs/plan_tutorials.md` (Ben, 21./22.12.2026, P249). In `CLAUDE.md` steht die
Kurzfassung.

## Tutorials

- **Ein Tutorial ist eine Datei** (`data/tutorials/<nn>_<name>.toml`), kein Python je Schritt.
  `core/tutorial.lesen` setzt nichts still ein: Unbekanntes und Fehlendes ist ein Fehler mit
  Datei und Schritt.
- **Neue Stelle = ein Ankerpunkt** in der Ansicht: `tutorial.anker(state, "bereich.name", control)`
  gibt das Control zurück (mit Rahmen nur, wenn der Schritt darauf zeigt). Mehr gehört nicht in
  die Ansicht. `tests/test_ui_tutorial.py` prüft jede Datei gegen die angemeldeten Anker; für
  einen neuen Ort den Bauer in `ORTE` eintragen.
- **Drei Arten von Schritten:** `kegel` erklärt (alles gesperrt), `ziel` führt (nur das Ziel
  reagiert; angekommen ist man am **Ort** des nächsten Schritts), `frei` lässt ausprobieren
  (Rahmen und Band). **Kein Schritt versetzt die Person, ohne dass sie getippt hat** — jeder
  Wechsel des Orts ist ein geführter Schritt (Test `test_jeder_wechsel_des_orts_ist_gefuehrt`).
- **Der Ort** ist Route, Reiter, Unterreiter (`core.tutorial.Ort`, `TABS`). Was sich innerhalb
  eines Orts ändert (welche Übung gezeigt ist, Liste oder Workout, ein verbundener Simulator),
  kennt das Tutorial nicht: Schritte danach dürfen nicht davon abhängen, dass die Person im
  freien Schritt etwas getan hat.
- **Ankerpunkte in Listen oben** (erste Zeile, Kopf) — eine Liste baut nur, was zu sehen ist.
  Eine Ansicht, die sich erst nach dem Aufbau füllt, ruft `tutorial.nachgemeldet`.
- **Texte** höchstens 220 Zeichen, ein bis drei Sätze, „du“. Was ein Text über die App sagt, am
  Web-Foto nachstellen. Keine Wertung von Messwerten. Kein ▶ im Text (fehlt in der Schrift).
- **Beispieldaten:** nur über `config.datenverzeichnis_umleiten` und einen zweiten `AppState`;
  getauscht wird `state.__dict__`, nie das Objekt. Ein neues Feld der Hülle (Dienst, Zeichnen)
  gehört in `ui/tutorial.BEHALTEN`, sonst zeigt es im Tutorial auf den falschen Zustand.
  Der Ordner liegt im Cache, nie im Datenverzeichnis. Start nur, wenn nichts läuft — **und
  Ende nur, wenn nichts läuft** (`_anhalten`): Was im Tutorial gestartet wurde, schriebe nach
  dem Tausch in die Daten der Person. Nie eine laufende Einheit „von selbst“ beenden — sie
  speichert im Takt danach.
- **Die Sperre zeichnet Dart** (`flet_lage`, `sperrschicht.dart`), weil `page.overlay` im Körper
  der Ansicht liegt (unter Titelleiste, Navigationsleiste, rundem Knopf). Die Blase ist reines
  Flet. **Ohne Blase sperrt die Schicht nichts**, nach drei Sekunden ohne Blase gibt sie auf;
  jeder Fehlweg endet bei Rahmen und Band, nie bei einem leeren Schleier. Die Sperre liegt auch
  über Dialogen: Wer im Tutorial einen Dialog zeigt, entsperrt zuerst.
- **`flet_lage` gibt es nur in der gebauten App und der gebauten Web-Fassung.** Am
  Flet-Web-Server, in der Desktop-Vorschau und mit `flet run --android` steht jeder Schritt mit
  Rahmen und Band da, und nichts rollt zum Ziel. Web-Fotos prüfen darum Texte, Ankerpunkte und
  den Weg, nicht die Sperre — die prüfen die Widget-Tests der Erweiterung (`flutter test`) und
  das Gerät.

## Neuigkeiten

- **Kein Inhalt im Quelltext.** Zeilen kommen aus Quellen mit festem Schlüssel
  (`core/neuigkeiten.py`); eine neue Quelle ist eine Funktion dort plus eine Zeile in
  `AppState.neuigkeiten`.
- **Abgelegt wird je Schlüssel**; der Schlüssel eines Pakets trägt die Version.
- **Keine neue Netzverbindung** für den Block — er liest, was die Update-Prüfung schon geholt hat.
- **`data/neu.toml`** beim Versions-Commit ergänzen, wenn es der Person etwas zu sagen gibt
  (ein bis zwei Sätze, kein Änderungsprotokoll).
- Der Text eines Pakets ist Text der Autorin: zeigen, nie deuten oder kürzen außer auf die Länge.

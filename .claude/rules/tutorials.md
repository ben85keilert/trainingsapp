---
paths:
  - "**/*tutorial*"
  - "**/*neuigkeit*"
  - "src/trainingsapp/data/neu.toml"
  - "erweiterungen/flet_lage/**"
---

# Tutorials und Neuigkeiten

Vertrag: `docs/plan_tutorials.md` (Ben, 21.12.2026, P249). In `CLAUDE.md` steht die Kurzfassung.

## Tutorials

- **Ein Tutorial ist eine Datei** (`data/tutorials/<nn>_<name>.toml`), kein Python je Schritt.
  `core/tutorial.lesen` setzt nichts still ein: Unbekanntes und Fehlendes ist ein Fehler mit
  Datei und Schritt.
- **Neue Stelle = ein Ankerpunkt** in der Ansicht: `tutorial.anker(state, "bereich.name", control)`
  gibt das Control zurück (mit Rahmen nur, wenn der Schritt darauf zeigt). Mehr gehört nicht in
  die Ansicht. `tests/test_ui_tutorial.py` prüft jede Datei gegen die angemeldeten Anker; für
  einen neuen Ort den Bauer in `ORTE` eintragen.
- **Texte** höchstens 220 Zeichen, ein bis drei Sätze, „du“. Was ein Text über die App sagt, am
  Web-Foto nachstellen.
- **Beispieldaten:** nur über `config.datenverzeichnis_umleiten` und einen zweiten `AppState`;
  getauscht wird `state.__dict__`, nie das Objekt. Ein neues Feld der Hülle (Dienst, Zeichnen)
  gehört in `ui/tutorial.BEHALTEN`, sonst zeigt es im Tutorial auf den falschen Zustand.
  Der Ordner liegt im Cache, nie im Datenverzeichnis. Start nur, wenn nichts läuft.
- **Lichtkegel = Dialog über den ganzen Bildschirm**, weil `page.overlay` im Körper der Ansicht
  liegt (unter Titelleiste, Navigationsleiste, rundem Knopf). Solange er offen ist, baut die App
  nichts neu: erst schließen (`_dialog_schliessen`), dann zeichnen. Jeder Fehlweg endet bei
  Rahmen und Band, nie bei einem leeren Schleier.
- **`flet_lage` misst nur** (Dart), gezeichnet wird in Python. Am Flet-Web-Server und in der
  Desktop-Vorschau gibt es sie nicht; Web-Fotos nehmen einen Nachbau mit festen Rechtecken
  (eigenes Startskript im Scratchpad).

## Neuigkeiten

- **Kein Inhalt im Quelltext.** Zeilen kommen aus Quellen mit festem Schlüssel
  (`core/neuigkeiten.py`); eine neue Quelle ist eine Funktion dort plus eine Zeile in
  `AppState.neuigkeiten`.
- **Abgelegt wird je Schlüssel**; der Schlüssel eines Pakets trägt die Version.
- **Keine neue Netzverbindung** für den Block — er liest, was die Update-Prüfung schon geholt hat.
- **`data/neu.toml`** beim Versions-Commit ergänzen, wenn es der Person etwas zu sagen gibt
  (ein bis zwei Sätze, kein Änderungsprotokoll).
- Der Text eines Pakets ist Text der Autorin: zeigen, nie deuten oder kürzen außer auf die Länge.

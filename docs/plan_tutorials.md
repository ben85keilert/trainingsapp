# Planung: Tutorials zum Durchtippen und Neuigkeiten auf der Startseite (21.12.2026)

Ben, 21.12.2026, in mehreren Schritten:

- „Lässt sich für die App klickbare Tutorials erstellen, wo die Views der App gezeigt werden mit
  eingeblendeten Erklärungen, die nacheinander durchgespielt werden, ohne dass Code hinterlegt
  wird? Dabei soll mit Dummydaten demonstriert werden, wie die App funktioniert. Die Tutorials
  sind in den Einstellungen abgelegt …“
- „Weg B [Führung in der laufenden App, mit Beispieldaten, selbst ausprobieren] … noch besser
  wäre für die Startseite einfach ein Link zu den Tutorials, den man deaktivieren kann. Die App
  bekommt einen Boolean true/false, solange der true ist, wird auf jeder Startseite der Link zu
  den Tutorials gezeigt. Was auch möglich wäre, wäre ein Bereich Neuigkeiten, falls es neue
  Kurse oder anderes gibt. Bisher ist die App allgemein gedacht, ich wollte sie nicht
  personalisieren, aber wenn du einfach darauf achtest, dass sie modular gehalten wird, kann
  ich Neuerungen (neue Kurse, die sich laden lassen; Änderungen der App-Version) einmalig
  einblenden, die man dann wegklicken kann. In diesem Zusammenhang kann man auch die Tutorials
  einbinden. Es gibt eine Checkmöglichkeit, mit der man die Neuigkeiten wegklicken kann.“
- „Könnte man auch personalisierte Neuigkeiten einblenden, z. B. über Paketupdates?“
- Nach den Handy-Bildern (<https://claude.ai/artifact/5d6SVQo3tAzE6fXQVJn5mx>, Reihen A
  Neuigkeiten und Einstellungen, B Rahmen und Textband, C Lichtkegel und Blase): „Reihe A, B, C
  ist gut, bau das alles.“
- Auf zwei Rückfragen: Markierung **je Schritt** (Lichtkegel für reine Erklärschritte, Rahmen
  und Textband für Schritte zum Ausprobieren), Umfang **erst eines als Muster** („Die
  Startseite“; die übrigen nach Bens Durchsicht am Gerät).

**Stand:** Technik und das Tutorial „Die Startseite“ gebaut (21.12.2026, Zweig `tutorials`,
eigener Worktree). Katalog **P249**, Gerätetest **T178**. Offen: die fünf übrigen Tutorials (§7).

**Vor dem Plan gesucht** (Katalog, nur Entscheidungszeilen):
`grep -n "^| P" docs/offene_fragen.md | grep -i "tutorial\|neuigkeit\|einführung\|rundgang\|erste schritte"`
— kein Treffer zum Thema (T169 und T91 nennen „Neuigkeiten“ eines Pakets unter „Updates“,
anderes Thema). Gelesen: `docs/recht/00_zweckbestimmung.md` (§2), `docs/uebungspakete.md`
(`paket.neuigkeiten`), `docs/plan_web.md` §2 und §5 (Register, Speicher im Browser),
`flet-1.0.5/lib/src/controls/view.dart` (wo `page.overlay` liegt, §6).

## 1. Worum es geht

Zwei Dinge, die zusammen auf der Startseite ankommen:

- **Neuigkeiten** — ein Block unter „Heute“: je Zeile eine Mitteilung, einmalig, mit einem
  Haken abzulegen. Die erste Zeile ist der Verweis auf die Tutorials.
- **Tutorials** — Rundgänge durch die laufende App. Die App wechselt dafür auf **Beispieldaten**,
  jeder Schritt zeigt auf eine Stelle und sagt einen bis drei Sätze dazu. Ein Tutorial ist eine
  Datei mit Daten; für einen Schritt wird kein Python geschrieben.

## 2. Neuigkeiten

Rechnung in `core/neuigkeiten.py`, der Block in `ui/components/neuigkeiten.py`, der Zustand in
`AppState.neuigkeiten()`.

**Quellen.** Jede Zeile hat einen festen Schlüssel; die App selbst kennt keinen Inhalt:

| Quelle | Schlüssel | Text kommt aus | Tipp führt zu |
|---|---|---|---|
| Verweis auf die Tutorials | `tutorials` | fest: „So funktioniert die App, zum Durchtippen“ | Einstellungen → Tutorials |
| privates Paket, installiert | `paket:<id>:<version>` | `paket.neuigkeiten` im Kopf der Paketdatei | Paketmanager → Paket |
| öffentliches Paket, installiert | `paket:<id>:<version>` | ebenso | ebenso |
| Paket einer Quelle, noch nicht installiert | `neu:<id>` | Beschreibung im Index der Quelle | Einstellungen → Updates |
| App-Version | `app:<version>` | `data/neu.toml` | — |

Private Pakete stehen zuerst: Ihr Text ist an die Person geschrieben. So kommt
„Personalisiertes“ in die App, ohne dass im Quelltext etwas über eine Person steht — wer ein
privates Paket baut, schreibt die Mitteilung in dessen Kopf.

**Der Text eines Pakets gehört zu seiner Version** (Migration 076, `package.news`): Beim
Einspielen merkt die App `neuigkeiten` aus dem Kopf. Vorher kannte sie nur den Text eines
*verfügbaren* Updates (`available_news`), nach dem Einspielen war er weg. Eine Fassung ohne
Text zeigt nichts; die nächste mit Text erscheint wieder, weil der Schlüssel die Version trägt.

**Ablegen.** Der Haken schreibt den Schlüssel in die Einstellung `neuigkeiten_weg` (die
jüngsten 300). Unten erscheint eine Meldung mit „Rückgängig“. Der Haken am Verweis auf die
Tutorials stellt stattdessen den Schalter „Auf der Startseite zeigen“ aus (§5) — derselbe
Boolean, zwei Wege.

**Was erscheint, folgt der Einstellung „Benachrichtigung“** (Einstellungen → Updates), es gibt
keinen zweiten Schalter:

- „aus“: nur der Verweis auf die Tutorials.
- „Nur Updates“ (Vorgabe): dazu die Texte installierter Pakete und der App.
- „alles“: dazu Pakete der Quellen, die noch nicht installiert sind.

**Keine neue Netzverbindung.** Der Block liest, was schon da ist: installierte Pakete, das
Ergebnis der Update-Prüfung (`state.updates.pruefung.neue`), die Datei der App. Darum kein
Nachtrag in `docs/recht/40_toms.md`.

**Erster Start.** Was öffentliche Pakete bis dahin sagten, gilt als bekannt — sonst begänne
jede Installation mit dem Text von „Standard“. Das gilt auch beim ersten Start nach dem Update
auf diese Fassung.

**Der Block steht nur auf „Heute“**, nicht in der Ansicht eines anderen Tages. Bleibt nur der
Verweis auf die Tutorials, entfällt die Überschrift „Neuigkeiten“.

**Zweckbestimmung** (`docs/recht/00_zweckbestimmung.md`, Weg A): Der Text eines Pakets ist Text
der Autorin; die App zeigt ihn und deutet nichts. Keine Überschreitung. (Einordnung von Claude,
nicht rechtlich geprüft.)

**Pflege von `data/neu.toml`:** je Version ein Block `[[version]]` mit `version` und `text` (ein
bis zwei Sätze für die Person, kein Änderungsprotokoll). Beim Versions-Commit ergänzen, wenn es
etwas zu sagen gibt; fehlt die Version, zeigt die App keine Zeile. Eine kaputte Datei kostet
nur diese Zeile.

## 3. Ein Tutorial ist eine Datei

`src/trainingsapp/data/tutorials/<nn>_<name>.toml`, gelesen von `core/tutorial.py`. Die Nummer im
Dateinamen ordnet die Liste.

```toml
id = "startseite"          # fest; daran hängt „durchgegangen“
titel = "Die Startseite"
text = "Was heute ansteht, was gemacht ist, Notizen und Werte zum Tag"
minuten = 3

[[schritt]]
text = "Die Startseite zeigt den heutigen Tag. …"
anker = "heute.kopf"       # Ankerpunkt, auf den der Schritt zeigt
# art    = "kegel"         # Vorgabe: Lichtkegel, die App ist gesperrt
# art    = "rahmen"        # Rahmen und Textband, die App bleibt bedienbar
# route  = "/"             # wohin die App für den Schritt geht (Vorgabe: wie der Schritt davor)
# reiter = "heute"         # Reiter der Hauptansicht (heute · uebungen · messung · verlauf)
# band   = "unten"         # wo das Textband steht (unten · oben)
# weiter = "/plan/{morgenrunde}"   # nur mit Rahmen: Kommt die Person dort an, gilt der nächste Schritt
```

- **Nichts wird still eingesetzt.** Eine unbekannte Angabe, eine fehlende Pflichtangabe, eine
  unbekannte Art: Fehlermeldung mit Datei und Schritt (`tests/test_tutorial.py`).
- **Platzhalter** `{name}` in `route` und `weiter` füllen die Beispieldaten
  (`ui/tutorial_daten.PLATZHALTER`, feste IDs).
- **Ankerpunkte** sind Namen, die eine Ansicht beim Bauen anmeldet:
  `tutorial.anker(state, "heute.kopf", control)`. Die Funktion gibt das Control zurück und legt
  nur dann einen Rahmen darum, wenn der aktuelle Schritt darauf zeigt. Bisher: `heute.kopf`,
  `heute.darstellung`, `heute.steht_an`, `heute.offen`, `heute.gemacht`, `heute.zum_tag`,
  `haupt.nachtragen`, `haupt.navigation`, `haupt.einstellungen`. Ein neues Tutorial braucht für
  neue Stellen je eine solche Zeile in der Ansicht, sonst nichts.
- `tests/test_ui_tutorial.py` geht jede mitgelieferte Datei durch und prüft, dass jeder
  Ankerpunkt an seinem Ort angemeldet wird. Ein Tutorial an einem neuen Ort trägt dort den Bauer
  seiner Ansicht ein (`ORTE`).

**Texte:** ein bis drei Sätze je Schritt, höchstens 220 Zeichen, Anrede „du“. Was der Text über
die App sagt, ist am Bildschirm nachgestellt (Web-Foto), nicht aus Plan-Dokumenten übernommen.

## 4. Beispieldaten

Ein Tutorial darf die Daten der Person nie berühren, und die Person darf im Tutorial alles
antippen. Darum läuft es auf einer **eigenen Datenbank in einem eigenen Ordner**:

1. `config.datenverzeichnis_umleiten(ordner)` lenkt alles um, was die App schreibt (Datenbank,
   Messungen, Strecken, Anhänge, Medien, Import hängen an `config.datenverzeichnis()`).
2. Ein zweiter `AppState.starten()` legt dort eine frische Datenbank an,
   `ui/tutorial_daten.einspielen` füllt sie: Profil „Beispiel“, Plan „Morgenrunde“, Einträge
   von heute und den Vortagen, Notizen, Tagesfelder.
3. Getauscht wird der **Inhalt** des Zustands (`state.__dict__`), nicht das Objekt — jede
   Ansicht hält denselben `state`. Was zur Hülle gehört (Zeichnen, Ton, Haptik, Speicher im
   Browser, Lage), bleibt (`ui/tutorial.BEHALTEN`).
4. Am Ende („Fertig“ oder „Beenden“): Zustand zurück, Datenbank zu, Ordner gelöscht, zurück
   auf die Seite, von der gestartet wurde.

Regeln:

- **Start nur, wenn nichts läuft** (Messung, Training, Uhr, Einheit, Geräteprobe, GPS-Test,
  Testlauf im Kurs) — die Seite sagt, was läuft.
- Der Ordner liegt im **Cache** der App (`FLET_APP_STORAGE_TEMP`), sonst im Temp-Verzeichnis —
  nie im Datenverzeichnis: Im Browser läge er sonst in der IndexedDB, am Handy im Backup.
- Bricht die App im Tutorial ab, räumt der nächste Start den Ordner weg
  (`ui/tutorial.aufraeumen`); die Daten der Person waren nie umgelenkt gespeichert.
- In den Beispieldaten gibt es keinen Block „Neuigkeiten“ und keinen Schalter „Auf der
  Startseite zeigen“ (er schriebe in die Beispieldaten).
- Die Umleitung gilt für den **Prozess**. In der App und in der Web-Fassung (Pyodide) ist das
  eine Sitzung. Am Flet-Web-Server (Entwicklung, Web-Fotos) kann nur eine Sitzung zugleich ein
  Tutorial fahren; eine zweite bekommt „Es läuft schon ein Tutorial“.
- Kosten eines Starts am Rechner: rund eine halbe Sekunde, 22 MB (die Medien von „Standard“
  werden in den Ordner kopiert). Am Gerät noch zu messen (T178).

## 5. Einstellungen und Startseite

- **Einstellungen:** ganz oben die Gruppe „Einstieg“ mit der Zeile „Tutorials“ (erste Zeile von
  `MENUE`). Die Hauptseite zeigt weiter nur Menüzeilen (Regel vom 11.11.2026,
  `tests/test_ui_einstellungen.py::test_hauptseite_zeigt_nur_menuezeilen`).
- **Seite „Tutorials“** (`/einstellungen/tutorials`, `views/tutorials.py`): je Tutorial Titel,
  Kurztext, Schritte und Minuten, „durchgegangen“, Knopf „Starten“. Darunter der Schalter „Auf
  der Startseite zeigen“ (Einstellung `tutorials_startseite`, Vorgabe an).
  **Abweichung vom Bild A:** Dort stand der Schalter in der Karte auf der Hauptseite der
  Einstellungen; er steht eine Ebene tiefer, damit die Regel oben hält. Ben entscheidet, ob er
  zurück auf die Hauptseite soll (dann den Test bewusst ändern).
- **Startseite:** die Zeile „Tutorials“ im Block „Neuigkeiten“ (§2), solange der Schalter an ist.

## 6. Zwei Zeichnungen

Je Schritt eine von zweien (`art`):

- **Rahmen und Textband** (`rahmen`) für Schritte zum Ausprobieren. Der Rahmen ist ein `Stack`
  um das Control mit einem positionierten Rand, der keine Tipps nimmt; das Layout verschiebt
  sich nicht. Das Band liegt in `page.overlay` und trägt Text, „Beenden“, „Zurück“, „Weiter“.
  Die App bleibt bedienbar.
- **Lichtkegel und Blase** (`kegel`) für Erklärschritte: alles abgedunkelt, ein Loch um das
  Ziel, daneben die Blase mit Spitze. Die App ist gesperrt.

**Warum der Lichtkegel ein Dialog ist:** `page.overlay` liegt in Flet 1.0.5 im *Körper* der
obersten Ansicht (`view.dart`) — unter Titelleiste, Navigationsleiste und rundem Knopf. Eine
Abdunklung dort ließe genau diese drei hell. Über allem liegt nur ein Dialog: Der Lichtkegel
ist ein durchsichtiger, modaler `AlertDialog` über den ganzen Bildschirm, darin eine
gezeichnete Fläche mit ausgespartem Loch (`flet.canvas`). Aus demselben Grund hält das Band
Abstand zum runden Knopf, auch zu der Stelle, an die ihn eine Meldung unten hochschiebt.

**Wo liegt das Ziel?** Flet meldet die Lage eines Controls nicht. Die Erweiterung
`erweiterungen/flet_lage` misst sie: Der Dart-Dienst sucht das Widget mit der ID des Controls
im Element-Baum, rollt es auf Wunsch in den Blick und gibt Rechtecke in Bildschirmkoordinaten
zurück. Sie misst nur; gezeichnet wird in Python. Es gibt sie in der gebauten App und der
gebauten Web-Fassung, nicht am Flet-Web-Server und nicht in der Desktop-Vorschau.

**Rückfälle** — die App darf nie mit einem leeren Schleier dastehen:

- Ohne die Erweiterung: jeder Schritt mit Rahmen und Band.
- Antwortet die Erweiterung nicht (zwei Versuche): für diesen Schritt Rahmen und Band.
- Drückt die Person den Dialog weg (Zurück-Taste): für diesen Schritt Rahmen und Band.

**Kein Neuaufbau unter dem Dialog** (`components/dialoge.py`, Geister-Dialoge): Wechselt nur
das Ziel auf derselben Ansicht, bleibt der Dialog offen und bekommt ein neues Loch. Sonst
schließt er zuerst, dann zeichnet die App neu.

**Geprüft am Web-Foto (21.12.2026):** alle zehn Schritte, Start, Ende und Rückkehr zu den eigenen
Daten, Wechsel zwischen Lichtkegel und Rahmen, der Block mit mehreren Quellen, Einstellungen und
die Seite „Tutorials“. Die Lage kam dabei aus einem Nachbau mit festen Rechtecken — die
Erweiterung selbst läuft dort nicht. **Nur am Gerät bzw. in der gebauten Web-Fassung zu
prüfen:** dass sie die Lage richtig misst, das Rollen zum Ziel, die Zurück-Taste, die
Systemleisten (T178). Der Dart-Teil ist mit `flutter analyze` geprüft, nicht gelaufen.

## 7. Noch zu bauen

Nach Bens Durchsicht des Musters (Ton, Textlänge, Bedienung am Gerät) die fünf übrigen:

1. Übungen, Pläne, Kurse: wie sie sortiert sind
2. Übungen: Parameter, Tippen, Einträge (mit und ohne Sätze), Fokus, Medien
3. Pläne erstellen: Liste oder Workout mit Ablauf
4. Einstellungen, kurz
5. Messungen: GPS, Uhren, Gurte, Herzfrequenz, HRV

Je Tutorial: eine Datei, Ankerpunkte in den berührten Ansichten, Beispieldaten ergänzen
(`tutorial_daten.py`), der Bauer der neuen Orte im Test. Tutorial 5 braucht eine Messung in den
Beispieldaten (Simulator oder eine Datei aus `tests/golden/rr/`) — offen, wie.

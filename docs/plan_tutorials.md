# Planung: Tutorials zum Durchtippen und Neuigkeiten auf der Startseite (21./22.12.2026)

Ben, 21. und 22.12.2026, in mehreren Schritten:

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

- 22.12.2026: „Mach die anderen Tutorials auch, aber ermögliche das Blockieren der View, wo
  nötig. Die Orientierung muss erhalten bleiben, gerade beim ersten Mal soll man nicht verloren
  gehen, hast du eine Idee?“ — nach der Reihe D im selben Artifact (geführter Schritt, Ortszeile
  mit Fortschritt, „Zurück zum Schritt“, Weg durch alle Tutorials am Ende): „Alles aus Reihe D.“

**Stand:** Technik und „Die Startseite“ gebaut am 21.12.2026 (Version 0.3.116); Führung (§6, §7)
und die fünf übrigen Tutorials (§8) am 22.12.2026 (Zweig `fuehrung`, eigener Worktree, Version
0.3.117). Katalog **P249**, Gerätetests **T178** und **T179**. Die Sperre der geführten
Schritte ist am Gerät noch nicht gelaufen (§6).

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
Dateinamen ordnet die Liste und den Weg durch die Tutorials (§7).

```toml
id = "startseite"          # fest; daran hängt „durchgegangen“
titel = "Die Startseite"
text = "Was heute ansteht, was gemacht ist, Notizen und Werte zum Tag"
minuten = 3

[[schritt]]
text = "Die Startseite zeigt den heutigen Tag. …"
ort = "Heute"              # die Ortszeile; Pflicht am ersten Schritt, sonst wie der davor
anker = "heute.kopf"       # Ankerpunkt, auf den der Schritt zeigt
# art    = "kegel"         # Vorgabe: erklären — die App ist gesperrt
# art    = "ziel"          # geführt: nur das Ziel reagiert, der Tipp führt zum nächsten Schritt
# art    = "frei"          # ausprobieren: Rahmen und Textband, die App bleibt bedienbar
# route  = "/"             # wo der Schritt steht (Vorgabe: wie der Schritt davor)
# reiter = "heute"         # nur auf „/“: heute · uebungen · messung · verlauf
# tab    = "plaene"        # Unterreiter (`core.tutorial.TABS`)
# band   = "unten"         # wo das Textband steht, wenn es eines gibt (unten · oben)
# weiter = "/plan/{morgenrunde}"   # nur „frei“: Kommt die Person dort an, gilt der nächste Schritt
# auch   = "/plan/{kraftrunde}/timer/*"   # nur „frei“: gilt auch als „am Ort“ (der Fokus)
```

- **Nichts wird still eingesetzt.** Eine unbekannte Angabe, eine fehlende Pflichtangabe, eine
  unbekannte Art: Fehlermeldung mit Datei und Schritt (`tests/test_tutorial.py`).
- **Der Ort** eines Schritts ist Route, Reiter und Unterreiter (`core.tutorial.Ort`). Ein
  **geführter** Schritt braucht einen Ankerpunkt, ist nie der letzte und führt an einen anderen
  Ort; wechselt er nur den Unterreiter, nennt er selbst seinen `tab`. Angekommen ist die Person,
  sobald die App am Ort des nächsten Schritts steht — ein eigenes Tipp-Ereignis gibt es nicht.
  `tests/test_ui_tutorial.py::test_jeder_wechsel_des_orts_ist_gefuehrt` hält fest: **Kein
  Schritt versetzt die Person, ohne dass sie getippt hat** (oder „Für mich tippen“).
- **Platzhalter** `{name}` in `route`, `weiter`, `auch` und `anker` füllen die Beispieldaten
  (`ui/tutorial_daten.PLATZHALTER`, feste IDs): `plaene.trainieren.{kraftrunde}`.
- **Ankerpunkte** sind Namen, die eine Ansicht beim Bauen anmeldet:
  `tutorial.anker(state, "heute.kopf", control)`. Die Funktion gibt das Control zurück und legt
  nur dann einen Rahmen darum, wenn der aktuelle Schritt darauf zeigt. `teile=` meldet Teile
  desselben Controls an (die Reiter einer Leiste, die linke Hälfte einer Zeile). Bereiche:
  `heute.*`, `haupt.*` (Navigationsleiste je Reiter, runder Knopf, Timer, Zahnrad),
  `uebungen.reiter.*`, `katalog.*`, `plaene.*`, `kurse.*`, `ueben.*` (Üben-Ansicht),
  `planedit.*`, `ablauf.*`, `einstellungen.*`, `messung.reiter.*`, `live.*`, `gps.*`,
  `aufzeichnungen.*`, `aufzeichnung.*`. Ein neues Tutorial braucht für neue Stellen je eine
  solche Zeile in der Ansicht, sonst nichts.
- **In langen Listen liegt der Ankerpunkt oben** (erste Zeile, Kopf): Eine Liste baut nur, was
  zu sehen ist, und was nicht gebaut ist, lässt sich nicht messen.
- **Eine Ansicht, die sich erst nach dem Aufbau füllt** (die Auswertung einer Messung liest ihre
  Datei in einem Thread), ruft danach `tutorial.nachgemeldet(page, state)`.
- `tests/test_ui_tutorial.py` geht jede mitgelieferte Datei durch und prüft, dass jeder
  Ankerpunkt an seinem Ort angemeldet wird. Ein Tutorial an einem neuen Ort trägt dort den Bauer
  seiner Ansicht ein (`ORTE`, Muster der Route).

**Texte:** ein bis drei Sätze je Schritt, höchstens 220 Zeichen, Anrede „du“. Was der Text über
die App sagt, ist am Bildschirm nachgestellt (Web-Foto), nicht aus Plan-Dokumenten übernommen.
Keine Wertung von Messwerten (`docs/recht/00_zweckbestimmung.md`). Zeichen wie ▶ meiden — die
Schrift der Blase hat sie nicht überall („der Startknopf“).

## 4. Beispieldaten

Ein Tutorial darf die Daten der Person nie berühren, und die Person darf im Tutorial alles
antippen. Darum läuft es auf einer **eigenen Datenbank in einem eigenen Ordner**:

1. `config.datenverzeichnis_umleiten(ordner)` lenkt alles um, was die App schreibt (Datenbank,
   Messungen, Strecken, Anhänge, Medien, Import hängen an `config.datenverzeichnis()`).
2. Ein zweiter `AppState.starten()` legt dort eine frische Datenbank an,
   `ui/tutorial_daten.einspielen` füllt sie: Profil „Beispiel“, Plan „Morgenrunde“, Einträge
   von heute und den Vortagen, Notizen, Tagesfelder; seit 22.12.2026 dazu der Plan „Kraftrunde“
   (eine Liste, heute nicht dran: Kniebeuge mit Sätzen und Ziel, Planke mit Haltezeit,
   Beckenheben nur abhaken), der Plan „Zirkel“ (ein Workout, dessen Ablauf der Liste folgt) und
   die Messung „Ruhe am Abend“ (fünf Minuten, **gerechnet**, als solche benannt —
   `Recording.simulation`, Gerät „Beispiel (gerechnet)“).
3. Getauscht wird der **Inhalt** des Zustands (`state.__dict__`), nicht das Objekt — jede
   Ansicht hält denselben `state`. Was zur Hülle gehört (Zeichnen, Ton, Haptik, Speicher im
   Browser, Lage), bleibt (`ui/tutorial.BEHALTEN`).
4. Am Ende („Fertig“ oder „Beenden“): Zustand zurück, Datenbank zu, Ordner gelöscht, zurück
   auf die Seite, von der gestartet wurde.

Regeln:

- **Start nur, wenn nichts läuft** (Messung, Training, Uhr, Einheit, Geräteprobe, GPS-Test,
  Testlauf im Kurs) — die Seite sagt, was läuft.
- **Ende nur, wenn nichts läuft** (22.12.2026): Was im Tutorial gestartet wurde, schriebe nach
  dem Tausch in die Daten der Person. Eine Verbindung ohne Aufnahme (der Simulator) trennt das
  Tutorial selbst, wie „Trennen“. Läuft sonst etwas (Uhr, Aufnahme, Training), sagt ein Dialog,
  was — die Person beendet es, dann geht es zurück (`ui/tutorial._anhalten`).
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

## 6. Drei Arten von Schritten, zwei Zeichnungen

| Art | Wozu | Was reagiert | Zeichnung |
|---|---|---|---|
| `kegel` | erklären | nur die Blase | Sperre und Blase |
| `ziel` | führen: „Tippe auf …“ | die Blase und das Ziel | Sperre und Blase, Ring um das Ziel |
| `frei` | ausprobieren | die ganze App | Rahmen und Textband |

**Sperre und Blase.** Die Erweiterung `erweiterungen/flet_lage` legt eine Abdunklung über die
**ganze** App (Dart, `sperrschicht.dart`: ein `OverlayEntry` im obersten Overlay — über
Titelleiste, Navigationsleiste, rundem Knopf, auch über Dialogen und Meldungen). Sie spart ein
Loch um das Ziel aus und die Stelle der Blase. Tipps kommen nur an der Blase an, beim
geführten Schritt auch am Ziel. Die Blase selbst ist reines Flet und liegt in `page.overlay`;
das liegt in Flet 1.0.5 im *Körper* der obersten Ansicht (`view.dart`), darum zeichnet Dart die
Abdunklung. Wo die Blase liegt, rechnet `core.tutorial.blase_lage` (die Seite des Ziels mit
mehr Platz); gemessen wird über zwei Marken ohne Höhe am oberen und unteren Rand des Körpers.

**Die Sperre darf nie hängen bleiben.** Die Knöpfe des Tutorials stehen in der Blase — ohne
Blase sperrt die Schicht nichts, und nach rund drei Sekunden ohne Blase nimmt sie sich selbst
weg. Geht die Sperre nicht (keine Erweiterung, keine Antwort, die Marken lassen sich nicht
messen), steht der Schritt mit **Rahmen und Textband** da, die App bleibt bedienbar.

**Rahmen und Textband.** Der Rahmen ist ein `Stack` um das Control mit einem positionierten
Rand, der keine Tipps nimmt; das Layout verschiebt sich nicht. Das Band liegt in `page.overlay`
und trägt denselben Kopf und dieselben Knöpfe wie die Blase.

**Wo liegt das Ziel?** Flet meldet die Lage eines Controls nicht. `flet_lage` sucht das Widget
mit der ID des Controls im Element-Baum, rollt es auf Wunsch in den Blick
(`Scrollable.ensureVisible`) und gibt Rechtecke in Bildschirmkoordinaten zurück. Es gibt die
Erweiterung in der gebauten App und der gebauten Web-Fassung, nicht am Flet-Web-Server, nicht in
der Desktop-Vorschau und nicht mit `flet run --android`. **Dort rollt nichts zum Ziel** — ein
Ankerpunkt unter dem sichtbaren Bereich ist erst nach dem Scrollen zu sehen.

**Geprüft:**

- Dart: `flutter analyze` ohne Befund, acht Widget-Tests der Sperrschicht
  (`erweiterungen/flet_lage/src/flutter/flet_lage/test/sperrschicht_test.dart`: wo Tipps
  ankommen, Loch und Ring, Aufgeben ohne Blase), ein gerendertes Bild angesehen.
- Web-Foto (22.12.2026): alle sechs Tutorials Schritt für Schritt, geführte Schritte über
  Navigationsleiste, Unterreiter, „Trainieren“, Planzeile und Aufzeichnung, Verlaufen und
  Rückweg, die Ende-Karte, das Ende mit verbundenem Simulator — **mit Rahmen und Band**, denn
  die Erweiterung läuft am Flet-Web-Server nicht.
- **Nur am Gerät bzw. in der gebauten Web-Fassung:** die Sperre selbst (sitzt das Loch, kommt
  der Tipp am Ziel an, bleibt alles andere stumm), das Rollen zum Ziel, die Zurück-Taste unter
  der Sperre, Status- und Systemleiste (T178, T179).

## 7. Orientierung: Ortszeile, Rückweg, Weg

Ben, 22.12.2026: „Gerade beim ersten Mal soll man nicht verloren gehen.“

- **Kopf jeder Blase und jedes Bands:** „Tutorial · Titel“, „n von m“ mit Fortschrittsbalken,
  darunter die **Ortszeile** („Übungen › Pläne“) und „Beispieldaten“.
- **Geführte Schritte** statt stiller Sprünge: Die Person tippt selbst auf das Ziel und sieht,
  wie sie dorthin kommt. „Für mich tippen“ geht den Schritt für sie.
- **Verlaufen** (Zurück-Taste, ein Tipp beim Ausprobieren): Steht die App nicht am Ort des
  Schritts, zeigt das Band statt des Schritts „Du bist woanders gelandet. Das macht nichts, es
  sind Beispieldaten.“, den Ort des Schritts und **„Zurück zum Schritt“**.
- **Geführt in einen Reiter:** Angekommen ist man auch, wenn dessen Unterreiter noch vom
  letzten Besuch anders steht — der Unterreiter des nächsten Schritts wird gestellt.
- **Am Ende** eine Karte „<Titel>: geschafft“ mit dem **Weg durch alle Tutorials** (Haken,
  „als Nächstes“) und „Weiter mit <n>“. Sie erscheint erst, wenn die Person wieder bei ihren
  Daten ist. Dieselbe Reihenfolge zeigt die Seite „Tutorials“ (nummeriert, das nächste betont).
  Die Reihenfolge ist ein Vorschlag — jedes Tutorial geht auch für sich.

**Abweichungen von Reihe D:** „Für mich tippen“ ist ein Umriss-Knopf in der Blase (im Bild ein
Textlink); die Karte am Ende liegt über der Seite, von der gestartet wurde, nicht über dem
letzten Schritt (der Zustand ist dann schon zurückgetauscht).

## 8. Die sechs Tutorials

| Nr. | Datei | Schritte | Inhalt |
|---|---|---|---|
| 1 | `01_startseite.toml` | 10 | Heute: Steht an, Gemacht, Notizen, Zum Tag, Nachtragen |
| 2 | `02_uebungen_plaene_kurse.toml` | 12 | die drei Ebenen und ihre Unterreiter, Suche und Filter, runder Knopf |
| 3 | `03_uebung_machen.toml` | 14 | Kraftrunde üben: Sätze eintragen (frei), Heute geleistet, Wie geplant · Gemacht, Haltezeit und nur abhaken (frei), Uhr, Fokus (frei), Werkzeugzeile, Liste · Workout |
| 4 | `04_plan_bauen.toml` | 14 | Plan „Zirkel“ bearbeiten: Tage, Block der Planübung, Liste oder Workout, Reiter, der gezeichnete Ablauf, Palette und Frage |
| 5 | `05_einstellungen.toml` | 7 | je Gruppe ein Schritt |
| 6 | `06_messen.toml` | 15 | Gurte und Uhren, Simulator (frei), Timer, GPS und was mit Strecken geschieht, Aufzeichnungen, Herzfrequenz und HRV an der Beispielmessung |

Je Tutorial: eine Datei, Ankerpunkte in den berührten Ansichten, Beispieldaten
(`tutorial_daten.py`), der Bauer der neuen Orte im Test.

**Wo ausprobiert wird, ist die App frei** — dort kann die Person auch etwas starten (Stoppuhr im
Fokus, Aufnahme am Simulator). Das Ende wartet dann, bis es beendet ist (§4).

**Offen** (Katalog P249): Bens Durchsicht am Gerät — Ton und Länge der Texte, die Sperre (T178,
T179).

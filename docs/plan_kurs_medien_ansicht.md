# Planung: Kurs — Medien sichtbar, Titelbild, übersichtlicher bauen, direkter durchspielen (27.11.2026)

Ben, 27.11.2026: „In den Skizzen von vorher hast du bei B eine Videovorschau und eine
übersichtlichere Trennung der Bereiche. … für mich schaut die Kursentwicklung und die
Kursanwendung verschieden aus. Lass uns beides, Kurserstellung und Kurs durchspielen, noch
einmal aufwerten: Medienvorschau — im laufenden Kurs sind Videos/Bilder und Co. in das Kapitel
direkt eingebunden. Man kann sie vergrößern oder auch klein abspielen. Mediengestaltung — ein
Video soll ein Titelbild bekommen können … entweder ein eingefügtes Bild aus dem Video selbst
oder einfach der Titeltext. Wie gestaltet sich das Frontbild auf einem Video bei YouTube? …
Auch in der Kursgestaltung soll das Medium namentlich sichtbar sein … Man kann gar nicht
erkennen, was Audio-Video-Bild ist. … Mache weitere Vorschläge, wie man Kursgestaltung
übersichtlicher machen kann. Der Ablauf genauso direkter, weniger Rumgeklicke, direkteres
Starten.“

**Stand: gebaut in Version 0.3.105 (27.11.2026) — was gilt, steht in §10.** Bens Antworten in §9.
Ein **Bild** steht seit dem 7.12.2026 ganz in der Karte, hochkant wie quer (§14); seit dem
9.12.2026 passt es auch in der Höhe auf den Bildschirm, und groß öffnet es der Doppeltipp (§15).

Gesucht im Katalog: `frontbild`, `titelbild`, `vorschaubild`, `thumbnail`, `medienvorschau`,
`eingebettet` — kein Treffer zur Sache (nur P44, P175 am Wort). Gelesen: P225, P227, P229,
P230 (Entscheidungszeilen); `plan_kurs_uebungen.md` §14.7, §15. Code gelesen:
`components/kursblock.py` (Block „Medium“, Zeile 822), `components/medienliste.py`
(`medium_zeile`, `_zeile`), `core/models.py` (`Media`), `ui/verkleinern.py` (Frontbild beim
Verkleinern), `views/anhang_aufnahme.py` (Frontbild der Aufnahme), `views/kurs_bearbeiten.py`
(`zeile`, `block_editor`). Nur gefunden: `components/videospieler.py`, `core/videoinfo.py`.

## 1. Befund

| Stelle | Heute | Quelle |
|---|---|---|
| Medium im laufenden Kapitel | **eine Zeile**: Symbol, Titel, Pfeil — der Tipp öffnet die Ansicht `…/paketmedium/…`. Kein Bild, kein Abspielen im Kapitel | `kursblock.py:822`, `medienliste._zeile` |
| Medium „vorher“ im Lauf | dieselbe Zeile. In Skizze B2 war es eine große Kachel — am 26.11. als „bewusst nicht gebaut“ vermerkt (`plan_kurs_uebungen.md` §14.7). **Das war eine Abweichung von der Skizze, keine Erfüllung** | — |
| Zeile im Kapitel-Editor | „**Medium**“ fett, darunter der Titel blass, ein Abspiel-Symbol für jede Art. Art, Dauer, Größe, Herkunft: nicht zu sehen | `kurs_bearbeiten.zeile`, `ART_SYMBOL` |
| Karte im Editor | Titel, Beschriftung, „Foto — liegt auf dem Gerät“ (seit 0.3.104). Kein Bild, nichts zum Ansehen | `block_editor` |
| Titelbild eines Videos | **Anhänge** (Eintrag, Notiz) haben ein Frontbild: Die Kamera nimmt beim Start ein Foto, Android schreibt beim Verkleinern das erste Bild der Kopie. **Paketdateien** (Übung, Plan, Kurs) haben keins; `Media` hat kein Feld dafür | `anhang_aufnahme.py:693`, `ui/verkleinern.py:60` |
| Dauer, Maße eines Videos | lesbar ohne Abspielen | `core/videoinfo.py` |
| Abspielen | nur in der eigenen Ansicht (`paketmedium`, `/anhang/<id>`) — so steht es als Regel in CLAUDE.md und `plan_medien_einstellungen.md` §2.4 | — |

**YouTube** (nachgesehen, Quelle unten): Jedes Video hat ein Vorschaubild im Format 16:9.
YouTube schlägt selbst Bilder aus dem Video vor; wer mag, lädt ein eigenes hoch (JPG oder PNG,
Mindestbreite 640 px). In Listen steht darauf unten rechts die Dauer. Nicht gefunden: wie
viele Vorschläge es sind und in welcher Größe.
Quelle: <https://support.google.com/youtube/answer/72431?hl=en>

Daraus für uns: **16:9, immer ein Bild, drei Wege dahin** — aus dem Video, ein eigenes, oder
(unser Zusatz, wo es kein Bild gibt) eine Karte nur mit dem Titel.

## 2. Die Medienkarte — ein Baustein für Kurs, Lauf und Editor

Ein neuer Baustein `components/medienkarte.py` ersetzt die Zeile überall, wo ein Kurs ein
Medium **zeigt**: Block „Medium“ im Kapitel, Medien „vorher“ und „nachher“ im Lauf, Folgen im
Ergebnis — und die Vorschau im Editor. Derselbe Baustein an allen Stellen ist der Kern von
„Entwicklung und Anwendung sehen gleich aus“.

| Art | Im Kapitel | Tipp | Groß |
|---|---|---|---|
| **Video** (Datei) | Fläche 16:9 mit Titelbild, ▶ in der Mitte, Dauer unten rechts; darunter Titel fett, Beschriftung | spielt **in der Karte** — Leiste mit Pause, Position, ⤢ | ⤢ öffnet `paketmedium` an derselben Stelle des Videos |
| **Bild** | das Bild in voller Breite (höchstens 4:3 hoch, sonst beschnitten) | öffnet groß, mit Zoom | — |
| **Ton** | schmale Leiste: ▶, Titel, Dauer, Fortschritt — kein leeres Bildfeld | spielt in der Leiste | — |
| **PDF** | Titelkarte mit „PDF · 3 Seiten“ | öffnet die Ansicht | — |
| **Link auf ein Video** | wie Video, sobald geladen; vorher Titelkarte mit „von <Server> — laden“ | lädt bzw. spielt | wie Video |
| **Link auf eine Seite** | Titelkarte mit Server und ↗ | öffnet den Browser | — |

Regeln:

- **Es spielt immer nur eines.** Startet ein zweites, hält das erste an; verlässt man das
  Kapitel, hält alles an.
- Der Videospieler entsteht **erst mit dem Tipp** — bis dahin ist die Karte ein Bild. Zehn
  Videos im Kapitel sind zehn Bilder, kein Spieler.
- Oben links auf jeder Karte ein kleines Etikett mit der Art: VIDEO · BILD · TON · PDF · LINK.
- **Die Regel „Videos laufen nur in ihrer eigenen Ansicht“ ändert sich** für Kurse (Frage a).
  Übung, Plan und Fokus bleiben, wie sie sind — dort gilt weiter das Material-Blatt.
- „Gesehen“ (Material, `core/material.py`) hakt ab, sobald das Stück wirklich spielt bzw. groß
  offen ist — wie heute `beim_oeffnen`.

**Ungeprüft, darum Stufe 0:** ob `flet_video` in einer scrollenden Liste am Gerät sauber
spielt, anhält und wieder verschwindet (Android-Fläche über Flutter). Erst ein Versuch am
Pixel, dann der Bau.

## 3. Titelbild

### 3.1 Feld

`Media.titelbild` (neu, Text):

| Wert | Bedeutung |
|---|---|
| leer | **automatisch**: das Bild, das beim Aufnehmen oder Hinzufügen entstand; gibt es keins, die Titelkarte |
| `medien/<sha256>.jpg` | ein Bild in der Paketablage — bereinigt ohne Ortsangabe wie jede Paketdatei, reist im Paket mit |
| `text` | **nur der Titel**: eine Fläche in der Farbe des Profils mit dem Titel groß und der Art klein |

Das automatische Bild liegt gerätelokal neben der Datei (`<sha256>.jpg` im Ordner der Ablage)
und reist **nicht** mit — der Empfänger eines Pakets erzeugt es selbst oder sieht die
Titelkarte. Ein gewähltes Titelbild reist mit. Paket-Formatversion 10 (`docs/uebungspakete.md`
bekommt zuerst den Eintrag); ältere Apps überlesen das Feld.

### 3.2 Blatt „Titelbild“ (am Medium, im Editor)

1. **Aus dem Video** — das Video mit Regler; „Dieses Bild nehmen“ hält das Bild an der Stelle
   fest. Dazu drei Vorschläge (Anfang, Mitte, Ende), ein Tipp nimmt einen.
2. **Eigenes Bild** — Kamera, Fotoauswahl oder Datei (das eine Menü „Medium hinzufügen“,
   beschränkt auf Bilder); zugeschnitten auf 16:9.
3. **Nur Titel** — die Titelkarte; der Text ist der Titel des Mediums.
4. **Automatisch** — zurück zur Vorgabe.

### 3.3 Woher das Bild aus dem Video kommt

| Gerät | Weg | Stand |
|---|---|---|
| Aufnahme in der App | die Kamera nimmt beim Start ein Foto — wie bei Anhängen | vorhanden, nur für Paketdateien noch nicht behalten |
| Android, Datei oder Fotoauswahl | `flet_hochladen` schreibt heute nur beim Verkleinern ein Frontbild. Ein eigener Aufruf „Bild an Stelle t“ fehlt (Kotlin: `MediaMetadataRetriever`) | **zu bauen**, Erweiterung |
| Rechner | ffmpeg (`core.verkleinern.frontbild_befehl`) — nur, wo es installiert ist | vorhanden |
| Browser | **ungeprüft** (Bild aus `<video>` über eine Zeichenfläche) | sonst Titelkarte |

Geht es auf einem Gerät nicht, bleibt die Titelkarte — die Karte sieht nie leer aus.

### 3.4 YouTube- und andere Links

Ein Vorschaubild von YouTube zu holen wäre **eine neue Netzverbindung** (zu Googles
Bildservern, schon beim Öffnen des Kapitels, ohne Tipp). Dafür gilt die Regel aus CLAUDE.md:
Schalter, Hinweis, Nachtrag in `docs/recht/40_toms.md`, `80_store_freigaben.md`,
`build/solo.toml`. **Empfehlung: nicht holen.** Ein Link zeigt die Titelkarte oder ein eigenes
Bild (Frage d).

## 4. Kursgestaltung: was ist was

### 4.1 Zeilen der Kapitel-Liste

Heute steht die **Art** fett („Medium“, „Text“, „Frage“) und der Inhalt blass darunter.
Vorschlag: umgekehrt.

- **Erste Zeile: der Inhalt** — Titel des Mediums, Überschrift des Texts, die Frage, die Übung.
- **Zweite Zeile: Art und Eckdaten** — „Video · 0:42 · 3,1 MB“, „Ton · 1:10“, „Bild“, „Link ·
  example.org“, „Text · 3 Zeilen“, „Frage · Auswahl, 3 Antworten“, „Übung machen · 30 s ·
  freiwillig“.
- **Links statt des Symbols:** bei Medien das Titelbild klein (64 × 36) mit dem Art-Symbol in
  der Ecke; bei allem anderen das Symbol der Art auf einer Fläche in der Farbe der Art.

### 4.2 Karte „Medium“ im Editor

Oben die **Medienkarte selbst** (§2, abspielbar), darunter „Anderes Medium“ und „Titelbild …“,
dann Titel und Beschriftung. Eine Zeile Eckdaten: Art, Dauer, Größe, „aufgenommen am …“ bzw.
„aus der Fotoauswahl“ / „Datei“ / „aus Übung Kniebeuge“. Dasselbe klein bei „Medien am Lauf“.

### 4.3 Weitere Vorschläge

| | Vorschlag | Warum |
|---|---|---|
| G1 | **Folgen eingerückt unter ihrer Frage** — statt „nur wenn … = leicht“ kursiv in einer flachen Liste: unter der Frage bzw. dem Lauf je Antwort eine eingerückte Zeile mit Antwort-Chip („leicht ›“). Bausteine „Am Plan“ stehen dort als Verweiszeile | man sieht den Zusammenhang, ohne zu lesen |
| G2 | **Einfügen an der Stelle** — ein kleines „+“ zwischen zwei Zeilen; „+ Im Kapitel“ am Ende bleibt | heute: ans Ende legen, hochschieben |
| G3 | **Ziehen statt Pfeile** — Griff links, die Pfeile fallen weg; ✕ bleibt | zwei Knöpfe weniger je Zeile, mehr Platz für den Titel |
| G4 | **Vorschau** in der Titelleiste (Auge): das Kapitel, wie die Person es sieht — mit Antworten zum Durchspielen, ohne dass etwas gespeichert oder der Kurs gestartet wird | heute: speichern, zurück, Kurs öffnen, Kapitel öffnen |
| G5 | **‹ Kapitel 2 von 5 ›** im Kopf des Editors | heute: zurück zur Kursseite, nächstes Kapitel antippen |
| G6 | **Block verdoppeln** im ✕-Menü der Zeile | fünf ähnliche Fragen |
| G7 | **Bausteine „Am Plan“ auch an Ort und Stelle** (wie §15 für Blöcke) | zwei Bedienweisen auf einer Seite |
| G8 | **Bearbeiten in der Ansicht** (später, eigene Stufe): Der Editor *ist* die Kapitelansicht mit Stift — ein Tipp auf ein Element öffnet seine Karte | Entwicklung und Anwendung sind dann dasselbe Bild |

G1–G3 und G5–G7 ändern nichts am Verhalten eines Kurses, nur am Editor. G8 ersetzt G4 und
die Liste; es lohnt erst, wenn die Medienkarte und die neuen Zeilen stehen.

## 5. Kurs durchspielen: direkter

**Vor dem Bau nachstellen** (Regel aus CLAUDE.md: Verhalten von Kursen wird nachgestellt, nicht
aus Dokumenten abgeschrieben): die heutige Zahl der Tipps von „App öffnen“ bis „Lauf läuft“
und von „Lauf fertig“ bis „nächstes Kapitel“ — am Probekurs „Probe: Kurs mit Plan“. Die
Vorschläge unten sind bis dahin Annahmen über die Umwege.

| | Vorschlag | Spart |
|---|---|---|
| D1 | **„Weiter machen“** — eine Karte unter Heute und oben auf der Kursseite: Kursname, Kapitel, der nächste offene Schritt; ein Tipp führt genau dorthin | Kursliste → Kurs → Kapitel → suchen |
| D2 | **Ein Fußknopf im Kapitel, der immer den nächsten Schritt nennt:** „Seitstütz ausprobieren ▶“ → „Frage beantworten“ → „Plan übernehmen“ → „Weiter zu Kapitel 3“. Er scrollt zur Stelle oder startet direkt (Skizze B1 hatte die Fußzeile; am 26.11. nicht gebaut) | suchen, wo es weitergeht |
| D3 | **Der Lauf startet ohne Vorseite**, wenn es vorher nichts zu zeigen und nichts zu fragen gibt: Tipp → Countdown → Lauf | einen Bildschirm, einen Tipp |
| D4 | **Ergebnis und Fragen auf einer Seite**, „Fertig“ führt zurück ins Kapitel — an die Stelle, zur nächsten offenen Karte gescrollt | einen Bildschirm; das Suchen danach |
| D5 | **„Übernehmen und weiter“** in der Sammelkarte, wenn die Bedingung des Kapitels damit erfüllt ist — die Zeilen bleiben abwählbar | einen Tipp, einmal Scrollen |
| D6 | **„Weiter“ führt ins nächste Kapitel**, nicht zur Kursseite; das letzte Kapitel endet mit einer Abschlusskarte | einen Bildschirm je Kapitel |
| D7 | **Schritte oben im Kapitel** — eine schmale Leiste: lesen · machen · antworten · Plan; der aktuelle hervorgehoben | Orientierung |

Bleibt, was gilt: **Nichts ändert sich am Plan ohne Tipp** (D5 ist ein Tipp, kein Automatismus);
Überspringen nur auf Rückfrage; ein freiwilliger Lauf bleibt freiwillig (D2 nennt ihn, verlangt
ihn nicht); gerechnet wird nur aus Einträgen, Wahl und Selbstauskunft.

## 6. Schichten

- `core/titelbild.py` (neu, ohne flet): Wert des Feldes lesen, Ort des automatischen Bildes,
  Eckdaten-Satz einer Zeile („Video · 0:42 · 3,1 MB“) — mit Doctests.
- `core/kursschritt.py` (neu): der nächste offene Schritt eines Kapitels aus Blöcken, Einträgen,
  Antworten und Stand der Sammelkarte (D1, D2, D7) — eine Rechnung für alle drei.
- `data/paketmedien.py`: Titelbild ablegen und nennen; ein gewähltes Titelbild zählt als
  „genannt“ (Aufräumen, P230).
- `ui/components/medienkarte.py`: die Karte; der Spieler aus `components/videospieler.py`.
- Bilder aus Dateien im Browser nur über `components/bildquelle.bildquelle`.

## 7. Stufen

| Stufe | Inhalt | Prüfung |
|---|---|---|
| **K0** | Versuch am Gerät: ein Video spielt in einer scrollenden Liste, hält an, verschwindet | Ben am Pixel 10, eine Probeseite |
| **K1** | Medienkarte im Kapitel, im Lauf und im Ergebnis — Bild direkt, Ton als Leiste, Video mit automatischem Bild oder Titelkarte, „spielt in der Karte“, ⤢ | Tests je Art, Web-Fotos, Gerätetest |
| **K2** | Editor: Zeilen nach §4.1, Karte „Medium“ mit Vorschau und Eckdaten (§4.2) | Tests, Web-Fotos |
| **K3** | Titelbild: Feld, Blatt, Bild aus dem Video (Erweiterung, ffmpeg), Paketformat 10 | Tests, Rundreise Paket, Gerätetest |
| **K4** | Editor: G1 Folgen eingerückt, G2 einfügen an der Stelle, G3 ziehen, G5 Kapitel wechseln, G6 verdoppeln | Tests, Web-Fotos |
| **K5** | Durchspielen: erst nachstellen und zählen, dann D1–D7 nach Bens Wahl | Probe am Probekurs vorher/nachher |
| **K6** | G4 Vorschau, G7 Bausteine an Ort und Stelle; G8 nur auf eigenes Wort | — |

K1 und K2 zusammen sind das, was Ben als Unterschied zwischen Skizze und App gesehen hat.
Keine Migration (das Feld steht im JSON der Medien). Große Stufen im eigenen Worktree.

## 8. Fragen an Ben (Katalog P231) — meine Empfehlung zuerst

a) **Videos spielen im Kapitel selbst** (klein, in der Karte), nicht mehr nur in der eigenen
   Ansicht — für Kurse. Empfehlung: ja; Übung, Plan und Fokus bleiben beim Material-Blatt.
b) **Titelbild überall oder nur im Kurs?** Das Feld gehört zum Medium und gilt damit auch an
   Übung und Plan. Empfehlung: Feld überall, das Blatt zuerst nur im Kurs-Editor; der Reiter
   „Medien“ im Plan zeigt das Bild, sobald es da ist.
c) **Automatisches Bild:** bei eigenen Aufnahmen das Foto vom Start, bei Dateien die Mitte des
   Videos. Recht so — oder lieber immer die Titelkarte, bis man selbst wählt?
d) **YouTube-Vorschaubilder holen?** Empfehlung: nein (neue Netzverbindung zu Google schon
   beim Öffnen). Titelkarte oder eigenes Bild.
e) **Zeilen im Editor: Inhalt fett, Art klein** (§4.1). Recht so?
f) **Welche von G1–G8?** Empfehlung: G1, G2, G5 zuerst; G3 und G6 danach; G4 vor G8.
g) **Welche von D1–D7?** Empfehlung: D2, D4, D6 zuerst (der größte Gewinn im Kapitel), D1 und
   D3 danach; D5 nur, wenn dir ein Knopf für zwei Dinge recht ist.
h) **Reihenfolge:** K0 → K1 → K2, dann Titelbild (K3) — oder das Titelbild vor dem Editor?

## 9. Bens Antworten (27.11.2026) — das gilt

„Youtube war nur als Vergleich gedacht. Deine Vorschläge zu den Vorschaubildern bei Videos
ist gut.“

| Frage | Antwort | Folge |
|---|---|---|
| a | **ja** | Videos spielen im Kapitel in der Karte. Die Regel „nur in der eigenen Ansicht“ gilt für Kurse nicht mehr (CLAUDE.md und `plan_medien_einstellungen.md` §2.4 beim Bau nachziehen) |
| b | **„überall einheitlich“** | Feld **und** Blatt „Titelbild“ an jedem Medium: Übung, Planübung, Plan, Weg im Ablauf, Kurs — erreichbar an jeder Stelle, die ein Medium bearbeitet. §3.2 gilt damit nicht nur im Kurs-Editor |
| c | **„am besten wählen können. Man fährt durch und klickt ein Bild, kann einen Text dazusetzen“** | Das Blatt beginnt mit dem Video und dem Regler; ein Tipp nimmt das Bild. **Dazu ein Text auf dem Bild** (neu): `Media.titelbild_text`, über dem Bild gesetzt (unten links, auf dunklem Verlauf) — nicht ins Bild gerechnet, damit er sich ändern lässt und in jeder Größe scharf ist. „Nur Titel“ ist dann der Fall „Text ohne Bild“. Bis man wählt, gilt das automatische Bild (§3.1) |
| d | **nein** | kein Bild aus dem Netz; ein Link zeigt die Titelkarte oder ein eigenes Bild |
| e | **„probieren wir“** | Zeilen nach §4.1 bauen, am Web-Foto und am Gerät ansehen |
| f, g | **„wie empfohlen, fang an zu bauen“** (nach der zweiten Vorlage der Listen) | G1, G2, G5 zuerst, danach G3 und G6; D2, D4, D6 zuerst, danach D1 und D3 — Stand in §10 |
| h | **„wie es am sinnvollsten ist“** | Reihenfolge wie §7: K0 → K1 → K2 → K3; K3 mit Text auf dem Bild und an allen Stellen (b) |

## 10. Gebaut (27.11.2026, Version 0.3.105) — das gilt

### 10.1 Medienkarte (K1)

- `ui/components/medienkarte.py` ersetzt die Zeile im **Kapitel** (Block „Medium“, Medien des
  Kapitels), im **Lauf** (vorher · nachher) und im **Ergebnis** (Folgen einer Antwort).
- Video (Datei): Fläche 16:9 (`aspect_ratio`, nicht aus der Breite der Seite gerechnet), Art
  oben links, Dauer unten rechts. Ein Tipp setzt den Spieler in die Karte
  (`components/videospieler.py`, mit Zeitleiste und Vollbild), ✕ macht sie wieder zum Bild.
  **Es spielt immer nur eines** (`AppState.medienkarte_aktiv`).
- Bild: im Kapitel (4:3, beschnitten — **seit 7.12.2026 ganz, in seinem Format, §14**), Tipp öffnet groß (**seit 9.12.2026 der Doppeltipp, §15**). Ton: schmale Karte mit ▶ und Regler;
  sie hält an, wenn sie aus dem Bild geht. PDF und Link: flache Titelkarte, der Tipp tut, was
  die Zeile tat (`medienliste.oeffner`). Fehlt die Datei, steht das da.
- **K0 entfiel:** Ein Spieler in einer scrollenden Ansicht läuft schon in „Verkleinern“ und im
  Material-Blatt — der Versuch vorab war nicht nötig. Am Gerät bleibt T158.
- Übung, Plan und Fokus zeigen Medien weiter als Zeile bzw. im Material-Blatt.

### 10.2 Titelbild (K3)

- `Media.titelbild` (leer · `text` · `medien/<sha256>.jpg`) und `Media.titelbild_text`;
  Rechnung `core/titelbild.py`. Kein Bild aus dem Netz — der Import verwirft eine Adresse.
- **Blatt „Titelbild“** (`components/titelbild_blatt.py`), überall dasselbe: am Block „Medium“
  und an den Medien am Lauf im Kurs-Editor, in „Übung bearbeiten“, „Im Plan einstellen“ und im
  Reiter „Medien“ des Plans (über `material_rolle.rollen_zeile`). Darin: der Spieler mit
  „Anfang · Mitte · Ende“ und **„Dieses Bild nehmen“**, „Eigenes Bild …“ (eine Bilddatei),
  „Text auf dem Bild“, „Nur Text“, „Automatisch“.
- Das Bild aus dem Video (`ui/standbild.py`): am Rechner ffmpeg; **auf Android wird eine halbe
  Sekunde ab der Stelle „verkleinert“ und nur das Frontbild behalten** — kein neuer Aufruf in
  der Erweiterung. Am Gerät ungeprüft (T158). Im Browser und ohne beides sagt das Blatt, dass
  es nicht geht.
- **Automatisch** (`data/titelbilder.py`, `Medien/Titelbilder/`, reist nie mit): das Foto vom
  Start einer Aufnahme in der App, das Frontbild der Fotoauswahl. **Eine Datei aus der
  Dateiauswahl bekommt kein automatisches Bild** — bis man eines wählt, zeigt die Karte den
  Titel (Abweichung von §9 c „Mitte des Videos“: Das Bild entstünde erst beim Zeichnen der
  Karte, im Hintergrund; nicht gebaut).
- Ein gewähltes Bild ist eine Paketdatei: Es reist im Paket mit (`core.pakete.
  paketmedien_in`) und bleibt beim Aufräumen (`data/paketmedien._ABFRAGEN`). Keine neue
  Formatversion (`docs/uebungspakete.md`).

### 10.3 Kurs-Editor (K2, K4)

- **Zeilen** (§4.1): der Inhalt fett, darunter Art und Eckdaten; ein Medium zeigt sein
  Titelbild klein und „Video · 0:42 · 3 MB“ statt „Medium“ (`zeilen_text`,
  `medienkarte.miniatur`).
- **Karte „Medium“**: oben die Medienkarte selbst (abspielbar), „Medium wählen“, „Titelbild …“.
- **G1**: Was eine Bedingung trägt, steht eingerückt — **an seiner Stelle** (die Reihenfolge
  der Liste ist die des Kapitels; nicht unter die Frage gezogen). Eine neue Folge („+ Folge“)
  kommt gleich hinter ihren Lauf bzw. ihre Frage.
- **G2**: ein „+“ zwischen zwei Zeilen klappt dort die Arten auf; der neue Block entsteht an
  der Stelle. **G5**: „‹ Kapitel 2 von 5 ›“ oben — der Wechsel speichert. **G6**: „Verdoppeln“
  in der offenen Karte (Kopie mit eigener ID, dahinter, offen).
- **Nicht gebaut:** G3 (ziehen statt Pfeile), G4 (Vorschau), G7 (Bausteine an Ort und Stelle),
  G8.

### 10.4 Durchspielen (K5)

Nachgestellt am Code (`views/kurse.py`, `views/kurs_testlauf.py`), bevor gebaut wurde:

- **D6 gab es schon:** „Weiter“ führt direkt ins nächste Kapitel (`abschliessen`).
- **D4 gab es schon:** Ergebnis, Fragen „nachher“ und die Folgen der Antwort stehen auf einer
  Seite; „Eintragen“ führt ins Kapitel zurück. Neu ist nur, dass dort der Fußknopf gleich den
  nächsten Schritt nennt.
- **D2 gebaut:** Fußknopf im Kapitel, das dran ist (`core/kursschritt.naechster`): der erste
  Lauf ohne Wert → die erste unbeantwortete Frage → „Plan ansehen — N Änderungen“ → „Weiter“.
  Ein Lauf mit fester Übung startet mit dem Tipp; sonst rollt die Ansicht zur Stelle. Bei
  einem freiwilligen Lauf steht „Weiter“ daneben. **Er übernimmt nichts** — am Plan ändert
  sich weiter nur etwas mit dem Tipp in der Sammelkarte.
- **Nicht gebaut:** D1 („Weiter machen“ unter Heute), D3 (Lauf ohne Vorseite), D5, D7.

### 10.5 Prüfung

Tests: `tests/test_ui_medienkarte.py` (Karte je Art, nur eines spielt, Titelbild-Blatt, Paket
und Aufräumen), `tests/test_ui_kurs_fragen.py` (Einfügen, Verdoppeln, Folge-Stelle,
Kapitelwechsel, Fußknopf), `tests/test_ui_kursbloecke.py` (Zeilen, Titelbild im Block),
Doctests in `core/titelbild.py`, `core/kursschritt.py`. Web-Fotos bei 412 px: Kapitel mit
Video-, Ton- und Link-Karte, Editor-Liste, offene Karte, Fußknopf. **Nicht am Foto prüfbar**
(der Web-Server liefert keine lokalen Dateien, Videos spielen dort nicht): das Bild auf der
Karte, das Abspielen in der Karte, das Bild aus dem Video — T158.

## 11. Nachträge nach dem ersten Durchspielen am Gerät (Ben, 27.11.2026, Version 0.3.106)

„Eine Kursübung, die gerade läuft und weggeklickt wird, lässt sich nicht vollständig wieder
herholen. … per Heute in die aktuelle Übung … ohne die entsprechenden begleitenden Videos.“ ·
„Video danach auch erst nach der Übung anbieten.“ · „diese automatischen Texte müssten alle
raus“ · „Photos werden 90° gedreht eingeblendet.“

### 11.1 Zurück in den laufenden Lauf

**Ursache:** „Heute“ (Reiter „Einheit“) und die Laufleiste führten zur laufenden Übung über
`ui.einheit.teil_route` in den **Timer der Übung** — der kennt die Medien, Fragen und die
Vorgabe des Kurses nicht. Jetzt: Läuft die Übung als Lauf eines Kurses
(`AppState.kurs_test`, dieselbe Einheit, dieselbe Übung), führt der Weg in den Lauf des Kurses
(`kurs_lauf_route`). Nicht geändert: Wer die Adresse des Übungs-Timers noch im Verlauf hat und
dorthin zurückgeht, sieht ihn weiter ohne die Medien des Kurses.

### 11.2 Medien an ihrer Stufe

- **Beim ersten Mal:** Vor dem Start steht nur, was „vorher“ ist. Im Lauf gibt es nur „dabei“
  und „bei …“ (`material_item` reicht dem Fokus nichts anderes mehr — bis dahin lagen dort
  alle Medien des Blocks, auch „nachher“). „Nachher“ steht im Ergebnis.
- **Ist der Lauf in diesem Durchlauf schon gemacht** (es gibt seinen Wert,
  `KursRepo.testwerte`): Die Vorseite zeigt alles in der Reihenfolge des Laufs — vorher · die
  **Übung** (Symbol, Name, „Zuletzt: …“) und darin „dabei“ und „bei …“ mit ihrer Bedingung ·
  danach. Der Knopf heißt „Nochmal“.
- **„✓ gesehen“** steht unter einem Stück, das geöffnet wurde (`material.gesehen_setzen`, nur
  auf dem Gerät, wie überall).
- Die Übung steht auch beim ersten Mal in der Mitte (Symbol und Name), noch ohne die Medien
  des Laufs.

### 11.3 Automatische Texte heraus

Weg sind: „Probier es aus“ (oben steht jetzt der Titel des Blocks bzw. der Name der Übung),
der Satz der App darunter („Die App misst …“, „Die Uhr läuft …“, „Ist der Timer vorher durch
…“) im Lauf und in der Karte des Kapitels, der Satz „Läuft mit dem Timer … Ausführung …“ in
der Karte, „Die Uhr läuft mit dem Tipp los.“, „Eingetragen wird ein gewöhnlicher Eintrag …“
im Ergebnis, „Noch nicht gemacht / Noch kein Test, seit du dieses Kapitel öffnest.“ und
„Nur auf diesem Gerät. ‚Von vorn beginnen‘ leert die Karte — deine Einträge bleiben.“

**Geblieben** (bewusst): Sätze, die sagen, was fehlt („Es fehlt noch: …“, „Dazu
fehlt deine Antwort …“); „Nichts ändert sich ohne deinen Tipp“ in der Sammelkarte; ohne Lauf
„Noch kein Eintrag bei …“.

### 11.4 Fotos standen quer

**Ursache:** Eine Datei für Übung, Plan oder Kurs wird ohne Ortsangaben abgelegt
(`core/bereinigen.py`) — dabei fiel das ganze Exif weg, auch die **Ausrichtung** (Tag
0x0112). Die Kamera speichert ein Hochkantfoto so, wie der Sensor liegt; ohne den Tag steht
es quer. Für Anhänge an Einträgen war das seit 7.11. behoben, für Paketdateien nicht. Jetzt
erhält der Bereiniger selbst die Ausrichtung als winziges Exif (`_mit_ausrichtung`) — kein
Ort, kein Gerät, keine Zeit; aufrecht braucht keinen Tag; ein zweites Bereinigen ändert nichts.

**Schon abgelegte Fotos bleiben quer** — ihre Ausrichtung ist verloren. Noch einmal
hinzufügen. Ein Paket, das mit dieser Fassung gebaut wird, trägt für solche Fotos andere
Dateinamen (die Prüfsumme) als ein älterer Bau.

## 12. Zweite Runde Nachträge (Ben, 27.11.2026, Version 0.3.107)

„1) ja, sowas wie ‚was schaffst du?‘ auch raus. 2) wenn ein Kurs abgeschlossen ist, soll es
trotzdem möglich sein, die Übung mit all den Videos zu wiederholen. Wenn Videos nicht
angeschaut wurden, weil es z. B. Bedingungen gibt, an denen man vorbei kam, soll gezeigt sein,
dass das noch aussteht bei den ‚fertigen‘ Übungen. 3) Ein Test muss keinen Eintrag haben
müssen. … Wenn nicht danach explizit gefragt wird, muss man auch nichts eingeben. Dabei muss
es in den Einstellungen die Möglichkeit geben, dass einfach gar nichts gemessen wird, sondern
nur gemacht.“

### 12.1 Keine Frage der App in der Überschrift

„<Übung>: was schaffst du?“ ist weg — an der Karte im Kapitel, in der Liste und den Vorschauen
des Editors und über dem Lauf. Ohne Vorgabe und ohne eigene Aufforderung steht der Name der
Übung da (bei mehreren Gewählten „Deine Auswahl“). `kurstest.OHNE_VORGABE` ist leer.

### 12.2 Ein Lauf muss nichts eintragen

- **Ein Wert ist nur Pflicht, wo der Kurs ihn braucht** — ein Baustein oder der Kapitelplan
  nimmt sein Ziel daraus (`wert_wird_ziel`; `kurs_testlauf.wert_pflicht`). Jeder andere Lauf
  trägt ein, was da ist: „Eintragen“ ist nie gesperrt, es gibt kein „Es fehlt noch …“. Die
  Felder (Wiederholungen, Anstrengung) stehen weiter da — wer mag, füllt sie.
- **„Nichts messen — nur machen“** (`Block.nur_machen`, Haken am Lauf im Kurs-Editor): Das
  Ergebnis zeigt keine Felder und fragt nicht nach der Anstrengung — nur die Fragen des
  Kurses, seine Folgen und Medien; der Knopf heißt „Fertig — zurück zum Kapitel“. Der Eintrag
  hat keine Werte (abgehakt). Wo der Wert gebraucht wird, ist der Haken gesperrt und das Feld
  gilt nicht. Seit 9.12.2026 fragt auch die Karte „Eintragen“ **im laufenden Fokus** die Skala
  nicht mehr (Ben: „Im Kurs hat jede Atemvertiefungsübung unten die Anstrengung als Skala“ —
  der getippte Wert fiel dort weg, `views/kurs_testlauf.py`). Will ein Kurs nach dem Lauf etwas
  auf einer Skala wissen, fragt er es selbst und in seinen Worten: `fragen[]` am Lauf mit
  `art = "skala"` (Paket Atmung: „Wie ruhig fühlst du dich jetzt?“).
- **Gemacht ohne Wert:** Der Kurs merkt jeden eingetragenen Lauf für sich
  (`gemacht_name`: ``<lauf>.gemacht`` bei den Antworten des Kurses, nur auf dem Gerät; „Von
  vorn“ nimmt es mit). Daran hängen „Gemacht“ und „Nochmal“ an der Karte, die vollständige
  Vorseite (§11.2) und der Fußknopf (er nennt den Lauf dann nicht mehr).
- Nicht geändert: Ein Test **ohne Lauf** („Zur Übung“, Eintrag bei der Übung) und die
  Bedingung „Menge“ eines Kapitels rechnen weiter aus Einträgen mit Wert.

### 12.3 Wiederholen im abgeschlossenen Kapitel, was noch aussteht

- Ein Lauf behält seinen Knopf, sobald das Kapitel erreicht ist — auch im abgeschlossenen
  Kapitel, im abgeschlossenen Kurs und nach „Plan anlegen“ (`kapitel_bloecke(wiederholen=…)`).
  Ein neuer Lauf überschreibt seinen Wert im Kurs wie bisher („Nochmal“, P214 a); am Plan
  ändert sich dadurch nichts von selbst.
- **An einem gemachten Lauf** steht in der Karte „Noch nicht angesehen: …“ mit den Titeln —
  Medien vorher, nachher und zu einem Ereignis, die nie geöffnet wurden. In der Vorseite
  steht es am Stück („noch nicht angesehen“ bzw. „✓ gesehen“). Was „dabei“ mitläuft, zählt
  nicht — es wird nicht abgehakt.
- **Nicht erfasst:** Blöcke „Medium“ im Kapitel, die an einer **anderen Antwort** hängen als
  der gegebenen — sie bleiben verborgen, wie bisher (`wenn`); die Karte nennt sie nicht.

## 13. Ausschnitt des Titelbildes (Ben, 27.11.2026, Version 0.3.108)

„Wie aufwendig wäre es, wenn man für das Vorschaubild den Kasten setzen könnte?“ — „ja, baue
Stufe A“.

- **Nur gemerkt, nichts beschnitten:** `Media.titelbild_lage = (Zoom, waagrecht, senkrecht)` —
  Zoom 1 bis 4, die Lage −1 (links bzw. oben) bis 1 (rechts bzw. unten); Vorgabe (1, 0, 0) =
  das ganze Bild, mittig (`core.models.titelbild_lage_lesen` bringt alles in seine Grenzen).
  Das Bild bleibt ganz; der Ausschnitt lässt sich jederzeit neu setzen. Kein nativer Code —
  Handy, Rechner und Browser gleich, für ein Bild aus dem Video wie für ein eigenes.
- **Anzeige** (`medienkarte.bild_im_ausschnitt`): Das Bild füllt die Fläche; die Lage sagt,
  welcher Teil stehen bleibt, wo es über sie hinausragt (ein Hochkantbild im 16:9-Feld), und
  der Zoom vergrößert um denselben Punkt. Die Fläche schneidet ab. Gilt in der Karte, in der
  Miniatur der Editor-Zeile und in der Vorschau des Blatts.
- **Setzen** im Blatt „Titelbild“: unter der Vorschau drei Regler — Zoom, Waagrecht,
  Senkrecht — und „Ganzes Bild“. Die Vorschau folgt sofort. Nur sichtbar, wo ein Bild steht
  (nicht bei „Nur Text“). Ein anderes Bild („Dieses Bild nehmen“, „Eigenes Bild …“,
  „Automatisch“) beginnt wieder mit dem ganzen Bild.
- Überall, wo das Blatt steht: Kurs-Editor (Block „Medium“, Medien am Lauf), „Übung
  bearbeiten“, „Im Plan einstellen“, Reiter „Medien“ des Plans. Im Paket das Feld
  `titelbild_lage` (`docs/uebungspakete.md`), ältere Apps überlesen es.
- **Nicht gebaut (Stufe B):** den Ausschnitt mit dem Finger ziehen und zoomen.
- Geprüft: `tests/test_ui_medienkarte.py`; Web-Foto mit einem Testbild aus vier Feldern — quer
  mit Zoom 2 links oben und rechts unten, hochkant oben und unten: jeweils der erwartete Teil,
  sauber in der gerundeten Karte abgeschnitten; das Blatt mit den Reglern bei 412 px.

## 14. Ein Bild steht ganz in der Karte (Ben, 7.12.2026)

„Korrektur der App zur Darstellung von Hochkantbildern und Querformatsbildern. Wenn möglich
das ganze Bild darstellen. Auf Klick dann Vollbild, aber evtl braucht es den Vollbildmodus gar
nicht.“ Anlass: der Kurs „Erste Schritte“ (trainingsapp-inhalte) — seine Bilder sind schmale
Ausschnitte der App (die Reiter, die Titelleiste) und hohe (ein Blatt); in der Fläche 4:3 blieb
von beiden nur die Mitte.

- **Rechnung** (`core.titelbild.bildformat`): Ohne gesetzten Ausschnitt nimmt die Fläche das
  Format des Bildes an — Breite : Höhe aus dem Kopf der Datei (`core.verkleinern.bild_masse_lesen`:
  JPEG nach seiner Drehung, PNG), begrenzt auf 1:2 (hoch) bis 8:1 (flach). Was darüber
  hinausgeht oder sich nicht lesen lässt (dann 4:3), steht mit Rand in der Fläche — weiter ganz.
- **Ein gesetzter Ausschnitt gilt wie bisher** (§13): Fläche 4:3, das Bild füllt sie. „Ganzes
  Bild“ im Blatt heißt damit wörtlich das ganze Bild.
- **Anzeige** (`medienkarte.bildformat_von`, `flaeche`): das Bild mit `BoxFit.CONTAIN`, kein
  Etikett „BILD“ darauf — nichts verdeckt, was es zeigt. Die Aufschrift (`titelbild_text`)
  bleibt, wo eine gesetzt ist. Die Miniatur der Editor-Zeile füllt weiter (16:9). Videos, PDF
  und Links sind unverändert.
- **Der Tipp öffnet das Bild weiter groß** (Zoom) — er kostet nichts und hilft bei Bildern
  mit kleiner Schrift. **Seit 9.12.2026 der Doppeltipp (§15).**
- Die **Vorschau im Blatt „Titelbild“** hat bei einem Bild das Format der Karte (höchstens
  quadratisch, damit das Blatt bedienbar bleibt); mit Ausschnitt 4:3 statt bisher 16:9 — sie
  zeigte bei Bildern einen anderen Ausschnitt als die Karte.
- Geprüft: `tests/test_ui_medienkarte.py` (quer, hochkant, Streifen, sehr hoch, Ausschnitt,
  unlesbar, Miniatur, Video; Vorschau im Blatt); Web-Foto der Kapitel 1–4 von „Erste
  Schritte“ bei 412 px — Streifen (864 × 152) und Blätter (864 × 1066) stehen ganz da.
  **Nicht am Gerät gesehen**; ein Bild jenseits von 1:2 nur im Test, nicht auf einem Foto.

## 15. Ein Bild passt auf den Bildschirm; groß erst mit Doppeltipp (Ben, 9.12.2026)

„Passe die Bilder für die Kurse in der App an. Wenn möglich sollen die Bilder als Ganzes
dargestellt werden, und wer sie größer will, muss doppelklicken. … In den Kursen sollen die
Bilder in voller Breite/Höhe dargestellt werden, angepasst an den Screen des Telefons.“

Gesucht im Katalog (`grep -n "^| P" docs/offene_fragen.md | grep -i "doppeltipp\|doppelklick\|
bildschirmhöhe\|ganzes bild"`): kein Treffer zur Sache. Gelesen: §14, `components/medienkarte.py`,
`core/titelbild.py`, `components/medienliste.oeffner`; Flets Dart-Seite zu Breite, Höhe und
Seitenverhältnis (`flet-1.0.5/lib/src/controls/base_controls.dart`: `SizedBox` innen,
`AspectRatio` außen) und zum Doppeltipp (`gesture_detector.dart`).

- **Befund** (Web-Foto 412 × 860, Stand §14): Die Fläche nahm die volle Breite und das Format
  des Bildes — ein hohes Bild (1:2: 380 × 760) war damit höher als der Platz zwischen
  Titelleiste und „Weiter“ (rund 730), im breiten Fenster jedes Hochkantbild (864 × 1066 bei
  1000 px Breite: 968 × 1194). Ein einzelner Tipp öffnete die große Ansicht — auch der, der
  beim Lesen nur das Kapitel anfassen wollte.
- **Angepasst an den Bildschirm** (`core.titelbild.bild_hoechstbreite`,
  `medienkarte.bild_am_bildschirm`): Ein Bild nimmt die volle Breite; wäre es dabei höher als
  die Höhe der Seite ohne `BILD_DRUMHERUM` (200: Titelleiste, „Weiter“, Leisten des Geräts,
  Luft), gibt die Höhe das Maß vor und die Fläche steht schmaler in der Mitte — nie niedriger
  als `BILD_MINDESTHOEHE` (200). Das Layout rechnet: ein Rahmen mit der höchsten Breite
  (Höhe × Format) um die Fläche, die ihr Format selbst hält; wo weniger Platz ist, gilt der
  Platz. Die Breite der Seite braucht es dafür nicht. Kennt die App die Höhe der Seite nicht,
  bleibt es bei der vollen Breite (§14). Die Grenzen 1:2 bis 8:1 aus §14 gelten weiter.
- **Die Höhe wird beim Aufbau gelesen**, nicht beim Drehen oder Ziehen des Fensters — das
  Kapitel steht am Handy hochkant (`ui/ausrichtung.py`); am Rechner stimmt es nach dem
  nächsten Öffnen des Kapitels.
- **Groß öffnet der Doppeltipp** (am Rechner der Doppelklick; `ft.GestureDetector` um die
  Fläche): Ein einzelner Tipp auf ein Bild tut nichts. Gilt für jedes Bild in der Karte, auch
  mit gesetztem Ausschnitt — eine Geste für alle. Den Hinweis „Doppeltipp: groß ansehen“ zeigt
  der Tooltip (Zeiger darüber, am Handy langes Drücken); auf dem Bild steht nichts. Video, Ton,
  PDF und Link: unverändert der einfache Tipp.
- **„Gesehen“** hakt bei einem Bild weiter erst ab, wenn es groß offen ist (`beim_oeffnen`) —
  also jetzt mit dem Doppeltipp. Offen, ob ein Bild, das ganz im Lauf steht, schon so als
  gesehen gelten soll (nicht geändert).
- Geprüft: `tests/test_ui_medienkarte.py` (Doppeltipp öffnet und meldet, kein Tipp an der
  Fläche, Link behält den Tipp; Rahmen bei bekannter Höhe für sehr hoch, hoch, Streifen,
  niedriges Fenster; ohne Höhe kein Rahmen; Video ohne Rahmen), Doctest
  `core.titelbild.bild_hoechstbreite`. Web-Fotos „Erste Schritte“, Kapitel 2: 412 × 860 (Tipp
  tut nichts, Doppelklick öffnet groß), 412 × 600 (das Blatt 864 × 1066 steht 324 × 400 mittig,
  ganz zwischen Titelleiste und „Weiter“), 1000 × 700 (Streifen in voller Breite, das Blatt
  405 × 500 mittig). **Nicht am Gerät gesehen** (T169): Doppeltipp mit dem Finger, auch mitten
  im Wischen; ob `BILD_DRUMHERUM` zu den Leisten des Geräts passt.

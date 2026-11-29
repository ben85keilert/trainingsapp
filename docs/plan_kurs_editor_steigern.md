# Planung: Kurs-Editor — „Übung machen“ geordnet, Plan-Übersicht nach unten, Ziel steigern (29.11.2026)

Ben, 29.11.2026:

> 1) Schau dir einmal in der Kursgenerierung „Übung machen“ an. Die Bestimmung was gemessen wird
> und ob überhaupt, Zielsetzung, Ausführung „ins Ziel kommt“ ist noch alles sehr durcheinander
> und doppelt. Kannst du das vereinfachen? Auch von der Anordnung und Übersicht.
> - Aufforderung kommt in die erste Zeile. Eigentlich sollte das weiter runter, die gemachte
>   Übung sollte die erste Zeile sein
> - Übungsauswahl mit Filter. es gibt bereits einen Übungssuchfilter, stelle diesen hier wieder
>   bereit
> - Es gibt Hinweise und Aufforderung
>
> 2) Die Kapitel mit Plänen liefern die Abläufe zwischen Kurs/Kapitelkopf und den Kapiteln. Der
> Plan dazwischen nimmt sehr viel Platz ein. Setze den Plan nach den Kapiteln, da es eine
> Übersicht ist und mache ihn (den Ablauf) kleiner/übersichtlicher.
>
> 3) Im Kurs/Plan soll das Übungsziel — über Wiederholungen und Abschnitte im Timer oder der
> Übungsgesamtzeit (Timer und Übungsgesamtzeit sind ähnlich aber nicht das gleiche) — erhöht
> werden können prozentual oder um feste Werte (Wdh +10), Timerabschnitt +10 %, Zeit +15 % usw.

**Stand: gebaut (29.11.2026, Zweig `kurs-editor-steigern`, Stufen A1–C3) — was gilt und wo
es vom Plan abweicht, steht in §7.** Ben: „Deine Skizzen sind gut, bau das ein“; die Fragen in
§6 sind mit den Vorschlägen beantwortet. Skizzen: https://claude.ai/artifact/ND7P4F2xTdqaAoAbtnbQFw

Gesucht im Katalog (Entscheidungszeilen): `steiger`, `progress`, `erhöh`, `prozent`, `+10`,
`anheben`, `aufforderung`, `so wächst`, `planbild`, `übungswahl`, `filter` — zur Steigerung
**kein Treffer**; gefunden P219 (Wert für den Plan, W3), P214, P220 (Leiste im Reiter „Ablauf“:
Katalog und Filter statt Suchfeld), T116/T76 (Übungsfilter). Gelesen: P229 (Zeile), die
Abschnittsköpfe von `plan_kurs_uebungen.md`. Code gelesen: `views/kurs_bearbeiten.py`
(`block_editor`, Teil Test; `uebung_wahl`; Kurs-Formular), `components/kursblock.py`
(Testkarte), `components/kursplan_bild.py`, `components/baustein_form.py` (`ziel_teil`,
`uebung_form`), `components/uebungsfilter.py`, `core/timer.py` (`Abschnitt`, `Teil`),
`core/kursbloecke.py` (`Block`). Am Bildschirm angesehen (Web-Fotos mit dem Probekurs aus
`trainingsapp-inhalte/pakete/privat/probe_kurs/`, Kopie „Probe: Kurs mit Plan“).

## 1. Befund

### 1.1 Block „Übung machen“ im Kapitel-Editor

Die Karte zeigt von oben nach unten (`kurs_bearbeiten.py`, Liste `TEST:` ab Zeile 2749):

| # | Zeile | Worum es geht |
|---|---|---|
| 1 | **Aufforderung (leer = Vorgabe)** | Überschrift der Karte im Kapitel (`Block.titel`) |
| 2 | Übung (Auswahlfeld mit Tippfilter, ohne Typ · Region · Paket) | `Block.uebung` / `aus` |
| 3 | **VORGABE — WANN DER TEST ENDET**: Ohne · Menge · Zeit · Anstrengung | wann der Lauf endet (`Block.vorgabe`) |
| 4 | **SO LÄUFT DER TEST** (i): Uhr · Takt · Ausführung | `Laufwahl` |
| 5 | **Hinweis vor dem Start** | Satz unter der Überschrift (`Block.text`) |
| 6 | **GEMESSEN WIRD** (Chips, nur mit Lauf) | was der Lauf neben dem Wert misst |
| 7 | **Was wird gemessen** — heißt mit Lauf **„Ins Ziel kommt“** (+ „mal“ / „Ziel in % des Tests“ beim Kapitelplan) | `Block.feld`, `faktor` |
| 8 | grauer Satz („Zur Wahl steht, was der Lauf misst …“) | `TEST_HINWEIS` |
| 9 | **ERGIBT SICH AUS DEM KURS**: „Geht mit: alles …“, „Wirkt auf den Plan: …“ | `wirkung` |
| 10 | **SO STEHT ES IM KAPITEL**: Sammelkarte mit Beispielwert (nur mit Lauf) | `vorschau_kasten` |
| 11 | **MEDIEN AM LAUF** | `Block.medien` |
| 12 | ☐ **Nichts messen — nur machen** · ☐ Sensor nötig: Herzfrequenz · ☐ Sensor nötig: Bewegungssensor | `nur_machen`, `braucht` |
| 13 | **FRAGEN AM LAUF** (je Frage „Ziel vorschlagen“ bzw. „Antwort = 30“) | `fragen`, `ziele` |
| 14 | NUR WENN | `wenn` |

Was doppelt ist:

- **Ob und was gemessen wird** steht an vier Stellen: Zeile 6 (Chips), Zeile 7 (Auswahl, die
  ihren Namen wechselt), Zeile 9 („Geht mit: alles …“) und weit unten Zeile 12 („Nichts messen“).
- **„Ziel“ heißt zweierlei:** wann der Lauf endet (Zeile 3, im Code „Vorgabe“) und was im Plan
  steht (Zeile 7 „Ins Ziel kommt“, Zeile 10, Zeile 13 „Ziel vorschlagen“). Den Faktor nennt im
  Kursplan der Baustein „Am Plan“, im Kapitelplan der Test.
- **Zeit doppelt:** „Zeit“ als Vorgabe (Zeile 3) und ein Timer als Uhr (Zeile 4) schließen
  einander aus — eine Zeile meldet es (`ZEIT_FAELLT_WEG`).
- **Texte:** Zwei Textfelder (Aufforderung oben, Hinweis vor dem Start in der Mitte) und fünf
  graue Erklärsätze der App.
- **Übungswahl:** Auswahlfeld mit Tippfilter (`uebung_wahl`, Zeile 1389) — der Filter Typ ·
  Region · Paket aus Katalog und „Übung hinzufügen“ (`components/uebungsfilter.py`) fehlt. Ebenso
  bei „Übung zur Auswahl hinzufügen“ (Block Auswahl), der Bedingung „summe“ und in den Bausteinen
  „Übung dazu“ und „Tauschen“ (`baustein_form.py:785`, `:1064`).

Nebenbefund beim Fotografieren: In der **Kopie** des Probekurses steht am Block „Bei „leicht““
„nur wenn „eine Frage, die es hier nicht gibt“ = leicht“ — die Bedingung zeigt auf
`planke_test.f:wie`, die Frage am Lauf. Ob das an der Kopie liegt oder an der Anzeige der
Bedingung, ist nicht geprüft (→ Katalog).

### 1.2 Plan im Kurs-Editor

`kurs_bearbeiten.py:1296`: Kopf (Name, Beschreibung, Freischaltung) → Karte „Der Kurs baut einen
Plan“ (Schalter, Name, Wochentage, Grundlage) → **„So wächst der Plan“** (Chips je Kapitel,
Ablaufbild, zwei graue Sätze) → **erst dann „Kapitel“**. Mit einer einzigen Übung im Plan sind
das am Web-Foto rund 290 px Einstellungen und 420 px Bild, bevor das erste Kapitel kommt. Die
Kacheln des Ablaufbilds sind 64 px groß (`components/ablaufbild.py`). Im Kapitel-Formular steht
dasselbe Bild schon unter den Listen, dort zum Setzen von Wegen.

### 1.3 Ziel steigern

Heute setzt der Baustein **„Einstellen“** (`plan_einstellen`) ein Ziel nur **fest** (`ziel`)
oder **aus dem Test** (`ziel_aus` × `faktor`, `baustein_form.ziel_teil`). Einen Schritt
relativ zum bisherigen Ziel („+10 Wdh.“, „+10 %“) gibt es nirgends — weder im Kurs noch in
„Im Plan einstellen“.

Ein Timer besteht aus **Teilen** mit **Abschnitten** (`Abschnitt.dauer_s`, Name) und
**Runden** (`core/timer.py:172`, `:213`). Die **Übungszeit** ist dagegen ein Feld des Ziels
(„Zeit 10:00“, `FELDVORRAT`). Beides kann zusammen vorkommen; ein Abschnitt kann „zählt nicht“
sein (Pause).

## 2. Teil A — „Übung machen“: eine Ordnung, jede Sache einmal

### 2.1 Reihenfolge der Karte

```
⏱ Übung machen                                    [Test] bzw. [freiwillig]
┌───────────────────────────────────────────────┐
│ ▣  Planke (Probe)                     ändern ›│   ← erste Zeile: die Übung
└───────────────────────────────────────────────┘
SO LÄUFT ES                                     (i)
  Uhr          Stoppuhr ▾
  Takt         ohne ▾
  Ausführung   ohne ▾
  Endet        [mit „Fertig“] [nach Menge] [nach Zeit] [bei Anstrengung]
WERT                                            (i)
  [Haltezeit ✓] [Zeit] [Anstrengung] [nur machen]
  → „Planke (Probe)“ im Plan nimmt den Wert × 0,8   ›     (oder: freiwillig — kein Baustein braucht ihn)
TEXT
  Überschrift (leer = Name der Übung)
  Text vor dem Start
VOR DEM START
  Startet erst mit: [Herzfrequenz] [Bewegungssensor]
MEDIEN AM LAUF …
FRAGEN AM LAUF …
NUR WENN …
                                    Verdoppeln · Abbrechen · Fertig
```

### 2.2 Was sich ändert

1. **Übung zuerst.** Eine Zeile wie eine Kachel (Symbol, Name, „ändern ›“); der Tipp öffnet das
   Blatt **„Übung wählen“** (2.3). Die Überschrift wandert nach unten in „Text“.
2. **„Endet“ statt „Vorgabe — wann der Test endet“** und **in „So läuft es“** neben Uhr, Takt und
   Ausführung — alles, was den Lauf formt, an einer Stelle. Mit einem Timer als Uhr steht dort
   statt der Chips „Endet: mit dem Timer“ (die Vorgabe „Zeit“ gibt es mit Timer schon heute
   nicht); die Zeile `ZEIT_FAELLT_WEG` entfällt.
3. **„Wert“ — eine Reihe für „was und ob“.** Die Chips sind, was der Lauf misst oder vorgibt
   (heute `Kurssicht.zielfelder`); der gewählte ist der Wert des Tests (`Block.feld`). Der Chip
   **„nur machen“** ersetzt das Kästchen „Nichts messen — nur machen“ (`Block.nur_machen`); er
   ist gesperrt, solange ein Baustein den Wert braucht. Weg fallen: „Gemessen wird“ (die anderen
   Chips sind es), „Was wird gemessen“ ↔ „Ins Ziel kommt“ (ein Name), „Geht mit: alles …“ (ins i).
4. **Was aus dem Wert wird: eine Zeile** unter „Wert“ statt der Kästen „Ergibt sich aus dem
   Kurs“ und „So steht es im Kapitel“ — „→ „Planke (Probe)“ im Plan nimmt den Wert × 0,8 ›“
   (der Tipp öffnet den Baustein), mit Beispiel blass darunter („Test 60 s → Ziel 48 s“). Ohne
   Abnehmer: „freiwillig — kein Baustein braucht den Wert“. Beim **Kapitelplan** (ohne
   Kursplan) steht das Feld „× 0,8“ in dieser Zeile, wie heute „mal“.
5. **Das Wort „Ziel“ nur noch für den Plan.** Im Lauf heißt es „Endet“, das Ergebnis „Wert“. An
   der Frage heißt „Ziel vorschlagen“ dann „Wert für den Plan vorschlagen“ (die Sache bleibt).
6. **Text unten.** „Aufforderung (leer = Vorgabe)“ heißt **„Überschrift (leer = Name der
   Übung)“**, „Hinweis vor dem Start“ heißt **„Text vor dem Start“**; beide unter „Text“.
7. **Graue Sätze ins (i).** Im Formular bleiben nur Sätze, die sagen, was fehlt oder warum etwas
   nicht geht (wie im Kurs selbst, Ben 27.11.2026).
8. **Sensoren als Chips** „Startet erst mit: Herzfrequenz · Bewegungssensor“ statt zweier
   Kästchen.

**Datenmodell und Paketformat bleiben**: Dieselben Felder (`titel`, `text`, `uebung`/`aus`,
`vorgabe`, `Laufwahl`, `feld`, `faktor`, `nur_machen`, `braucht`, `medien`, `fragen`, `ziele`,
`wenn`) — nur Anordnung, Namen und Bedienung ändern sich. Keine Migration.

### 2.3 Übung wählen mit Filter

Ein Blatt (`components/blatt.blatt_spalte`) mit **derselben Suchzeile und Filterleiste** wie
Katalog und „Übung hinzufügen“ (`uebungsfilter.FilterLeiste`: Knopf in der Suchzeile, Labels,
Blatt Typ · Region · Paket). Darüber, wo es sie gibt, **„Aus einer Auswahl“** mit „die gewählte
aus „…““. Der Tipp auf eine Übung wählt und schließt. Neu als `components/uebung_waehlen.py`,
eingesetzt überall im Kurs-Editor, wo heute `uebung_wahl` oder `wahl("Übung", …, filtern=True)`
steht: Übung machen, Auswahl („+ Übung“), Bedingung „summe“, Bausteine „Übung dazu“ und
„Tauschen“.

## 3. Teil B — der Plan als Übersicht nach den Kapiteln

1. **Kurs-Formular:** Kopf (Name, Beschreibung, Freischaltung) → **Kapitel** → **„Plan des
   Kurses“**: der Schalter „Der Kurs baut einen Plan“ mit Name, Tagen und Grundlage, darunter
   die Übersicht „So wächst der Plan“. Dann der Satz zum Weitergeben und „Kurs löschen“.
2. **Die Übersicht wird klein** (`components/kursplan_bild.py`):
   - Kacheln **40 px** statt 64, Namen daneben einzeilig; die Höhe folgt der Zeichnung (heute
     reicht eine Übung für 420 px).
   - **Je Kapitel eine Zeile, was es bringt** („Kap. 1 + Planke · Ziel aus dem Test × 0,8“,
     „Kap. 2 + Seitstütz · nur wenn „leicht““) — die Chips je Kapitel entfallen im Kurs-Formular:
     Die Zeilen sagen, welches Kapitel was bringt.
   - Die zwei grauen Sätze („Der Plan ist eine Liste …“, „Blass ist …“) ins (i).
   - **„⤢ Groß“** öffnet das Ablaufbild wie heute, bildschirmfüllend.
3. **Kapitel-Formular:** dieselbe kleine Übersicht unter „Am Plan“, nur bis zu diesem Kapitel
   (Späteres blass). Wege setzen (Tipp auf eine Übung, Punkt ziehen) geht in der großen Ansicht
   „⤢ Wege zeichnen“ — in 40-px-Kacheln wäre das Ziehen zu fein.

Keine Änderung an `core/kursbild.py` (was der Plan ist und was welches Kapitel bringt).

## 4. Teil C — Ziel steigern: um feste Werte oder Prozent

### 4.1 Wo

Am Baustein **„Einstellen“** (`plan_einstellen`) bekommt „Ziel“ eine vierte Wahl:
**keins · fester Wert · aus dem Test · steigern**. „Steigern“ zeigt **je Größe der Übung** eine
Zeile mit Zahl und Einheit:

| Größe | Beispiel | Einheit zur Wahl |
|---|---|---|
| Wiederholungen | Wdh. **+10** | Wdh. · % |
| Haltezeit, Zeit (Übungszeit) | Zeit **+15 %** | s · min · % |
| jede andere Zahl des Ziels (Gewicht, Strecke …) | Gewicht **+2,5 kg** | Einheit des Feldes · % |
| **Timer: je Abschnitt** („Arbeit“, „Halten“; je Teil) | Arbeit **+10 %** | s · % |
| **Timer: Runden** (je Teil) | Runden **+1** | Runden |

Leer = bleibt. **Übungszeit und Timer stehen getrennt da** — das Feld „Zeit“ ist das Ziel der
Übung, der Timer gibt den Ablauf vor; steigt nur das eine, bleibt das andere. Darunter die
Vorschau „vorher → nachher“ mit dem Wert, den der Plan nach den früheren Kapiteln hat
(„Haltezeit 48 s → 53 s“, „Arbeit 0:30 → 0:33 · Gesamt 6:00 → 6:24“).

Zusammen mit **„Nur wenn“** ergibt das „bei „leicht“: +10 %“ — die Antwort ist Selbstauskunft,
das bleibt innerhalb der Zweckbestimmung (nie aus Messwerten; `docs/recht/00_zweckbestimmung.md`).

### 4.2 Wie gerechnet wird

- **Prozent** vom Wert vor dem Schritt; **Wdh. kaufmännisch auf ganze**, Zeiten auf ganze
  Sekunden. Bleibt der Wert durch das Runden gleich (10 % von 3 Wdh.), sagt die Vorschau es:
  „bleibt 3 (10 % sind weniger als 1)“ — nichts wird still aufgerundet.
- **Sätze** (`3 × 12` oder `15/15/20`): jeder Satz für sich.
- **Mehrere Kapitel** steigern nacheinander: Kap. 2 +10 %, Kap. 3 +10 % → 48 → 53 → 58 s.
- **Rechnung nur in `core/`** (neu `core/steigern.py`, gerufen aus `core/kursplan.py`), die
  Oberfläche zeichnet.

**Gebaut (Stufe C1), wo es vom Plan abweicht:** Gewicht und freie Zahlen werden auf zwei
Stellen gerundet (nur Wiederholungen, Zeiten, Winkel, Strecken ganz). Verschluckt das Runden
den Schritt, steht die Zeile als „entfällt“ mit dem Satz da („Wiederholungen bleibt 3 Wdh.
(10 % sind weniger als 1 Wdh.)“) und lässt sich nicht übernehmen. Ein Feld, das im Ziel gar
nicht steht, steigt nicht („Im Plan steht dafür kein Ziel“) — folgt die Planübung der Übung,
gilt deren Ziel. `timer:runden` ohne Teil trifft jeden Teil, der sich wiederholt, sonst den
ersten.

### 4.3 Vom Kurswert oder vom Wert der Person? (Frage 1)

Was die Person im Plan selbst geändert hat, bleibt (Vertrag `plan_kurs_ablauf.md` §11). Für
einen **Schritt** gibt es zwei Lesarten:

- **(a) Vom Wert im Plan der Person** (Vorschlag): Hat sie die Planke selbst auf 60 s gestellt,
  bringt „+10 %“ 66 s. Der Ausgangswert wird beim Erreichen des Kapitels festgehalten (Stempel
  wie bei „Wert für den Plan“), damit der Schritt **einmal** gilt und nicht bei jedem Neuaufbau
  wieder 10 % dazukommen.
- **(b) Vom Kurswert**: 48 → 53 s, egal was im Plan steht. Hat die Person 60 s, fragt der Kurs
  wie heute (Vorgabe „lassen“) — dann steigt bei ihr nichts.

**Entschieden (Ben, 29.11.2026): (a).** **Gebaut (C1), anders als oben:** kein Stempel beim
Erreichen des Kapitels. Ausgang ist der Wert, der im Augenblick der Vorschau bzw. von
„Übernehmen“ im Plan steht; einmal übernommen, steht die Zeile im Kurs-Stand als erledigt und
wird nie wieder angeboten (wie jede andere Zeile) — so schlägt kein Neuaufbau etwas noch einmal
auf. Ändert die Person den Wert, bevor sie übernimmt, geht der Schritt von ihrem neuen Wert aus.

### 4.4 Was die Person sieht

In der Sammelkarte „Das ändert sich an deinem Plan“ eine Zeile je Schritt, abwählbar wie jede
andere: „Planke (Probe): Haltezeit 48 s → 53 s (+10 %)“, „Intervalle: Arbeit 0:30 → 0:33
(+10 %)“. **Nichts ändert sich ohne Tipp auf „Übernehmen“.**

### 4.5 Timer aus der Bibliothek

Hängt an der Planübung ein Timer **aus der Bibliothek** (Verweis) oder gilt der **Timer der
Übung**, steigert der Schritt nie die Vorlage: Die Planübung bekommt eine **eigene Kopie** („nur
hier“), die dann steigt — der Timer anderer Pläne und Übungen bleibt (`docs/plan_timer_zuordnen.md`).
Die Zeile in der Sammelkarte sagt es: „… — eigener Timer für diesen Plan“. Danach folgt diese
Planübung beim Timer nicht mehr der Übung.

### 4.6 Paket

Neues Feld am Baustein, Paket-Formatversion 10:

```toml
[[kurse.kapitel.bloecke]]
art = "plan_einstellen"
id = "planke_mehr"
an = "planke"
steigern = [
  { was = "hold", um = 10, einheit = "%" },
  { was = "reps", um = 10 },
  { was = "timer:Arbeit", um = 10, einheit = "%" },   # Abschnitt nach Namen, je Teil „Teil/Abschnitt“
  { was = "timer:runden", um = 1 },
]
```

Ältere Apps lehnen Formatversion 10 ab wie bisher. `docs/uebungspakete.md` und
`docs/kompatibilitaet.md` bekommen den Eintrag vor dem Bau.

### 4.7 Auch ohne Kurs? (Frage 2)

„Im Kurs/Plan“ kann zweierlei heißen. Vorschlag: zuerst **nur im Kurs** (Baustein). Als eigene
Stufe danach in **„Im Plan einstellen“** am Ziel ein Knopf **„Steigern …“** — dasselbe Blatt,
einmal angewandt, wenn man „Übernehmen“ tippt (ein Rechner fürs Ziel, keine Automatik, kein
Zeitplan).

## 5. Stufen

| Stufe | Inhalt | Dateien | Prüfung |
|---|---|---|---|
| A1 | Blatt „Übung wählen“ mit Filter, überall im Kurs-Editor | neu `components/uebung_waehlen.py`; `kurs_bearbeiten.py`, `baustein_form.py` | neuer Test `test_ui_uebung_waehlen.py`; `test_ui_kurs_test.py`, `test_ui_kurs_bausteine.py`; Web-Foto |
| A2 | Karte „Übung machen“ neu geordnet (2.1, 2.2) | `kurs_bearbeiten.py` (`block_editor`, Teil Test), Texte ins (i) | `test_ui_kurs_test.py`, `test_ui_kursbloecke.py`, `test_ui_kurs_fragen.py` (Feldnamen ändern sich); Web-Foto |
| B | Plan des Kurses nach den Kapiteln, kleine Übersicht, „⤢ Groß“ | `kurs_bearbeiten.py` (Kurs- und Kapitel-Formular), `kursplan_bild.py`, `ablaufbild.py` (Kachelgröße als Parameter) | `test_ui_kursplan_bild.py`, `test_ui_kursplan.py`; Web-Foto |
| C1 | Steigern im Kern + Paket | neu `core/steigern.py`; `core/kursbloecke.py` (`Block.steigern`), `core/kursplan.py`, `core/pakete.py` (Format 10), Doku | neue `tests/test_steigern.py` (Doctests), `test_kursplan.py`, `test_paket_kursplan.py` |
| C2 | Steigern im Baustein und in der Sammelkarte | `baustein_form.py`, `kursplan_karte.py` | `test_ui_kurs_bausteine.py`, `test_ui_kursplan.py`; Web-Foto |
| C3 | (nur auf Bens Ja) „Steigern …“ in „Im Plan einstellen“ | `views/plan_einstellen*` | Test der Ansicht; Web-Foto |

Je Stufe ein Commit; A und B ohne Migration und ohne Formatänderung, darum auch einzeln
auslieferbar. Gerätetest danach als T-Zeile im Katalog.

## 6. Fragen an Ben

1. **Steigern: vom Wert der Person oder vom Kurswert?** (4.3) — Vorschlag (a).
2. **Steigern auch ohne Kurs** in „Im Plan einstellen“ (4.7)? — Vorschlag: später, eigene Stufe.
3. **Überschrift und Text:** zwei Felder unter „Text“ (Vorschlag, wie beim Block „Text“) — oder
   nur noch ein Feld, und die Überschrift ist immer der Name der Übung?
4. **Plan des Kurses ganz nach unten** — auch die Einstellungen (Name, Tage, Grundlage), oder
   bleiben die oben und nur die Übersicht wandert? Vorschlag: alles nach unten (3.1).
5. **Senken** (−10 %) mit demselben Feld zulassen? Vorschlag: nein, solange nicht gewünscht —
   ein Kurs, der nach Beschwerden senkt, gehört vor der Veröffentlichung in die fachanwaltliche
   Prüfung (`docs/recht/00_zweckbestimmung.md`).

## 7. Gebaut (29.11.2026) — das gilt

Ben: „Deine Skizzen sind gut, bau das ein“ — die Fragen 1–5 nach den Vorschlägen: (1) vom Wert
der Person, (2) „Steigern …“ auch in „Im Plan einstellen“, (3) Überschrift und Text bleiben zwei
Felder, (4) Name, Tage und Grundlage wandern mit nach unten, (5) kein Senken.

| Stufe | Was | Wo |
|---|---|---|
| A1 | Übung als Kachel, Blatt „Übung wählen“ mit Suche und Filter Typ · Region · Paket, „Aus einer Auswahl“; überall im Kurs-Editor (Übung machen, Auswahl, Bedingung „summe“, Bausteine „Übung dazu“ und „Tauschen“). Der Filter liegt im AppState (`kurs_uebung_filter`) | `components/uebung_waehlen.py` |
| A2 | Karte „Übung machen“ wie Skizze A1/A2: Übung · So läuft es (Uhr, Takt, Ausführung, **Endet**) · **Wert** (Chips, `components/chipwahl.py`, „nur machen“ als letzter Chip) · je Baustein eine Zeile zu ihm, blass das Beispiel · Text (Überschrift, „Text vor dem Start“) · Vor dem Start (Sensoren als Chips) · Medien · Fragen. Kopf „Test“ oder „freiwillig“. Erklärungen im (i): `LAUF_INFO`, `WERT_INFO`, `MEDIEN_INFO` | `views/kurs_bearbeiten.py` |
| B | Kurs-Formular: Kopf → Kapitel → „Plan des Kurses“. Kleine Übersicht `kursplan_uebersicht` in Kurs- und Kapitel-Formular | `components/kursplan_bild.py` |
| C1 | `Block.steigern`, Rechnung `core/steigern.py`, Zeilen der Sammelkarte in `core/kursplan.py`, Paketformat 10 | Fork, Commit 8fbf7a0 |
| C2 | Blatt „Am Plan einstellen“: Ziel „steigern“ mit Zeilen je Größe und getrennt für den Timer der Übung | `components/baustein_form.py` |
| C3 | „Steigern …“ unter dem Ziel in „Im Plan einstellen“ | `views/plan_einstellen.py` |

**Anders als im Plan:**

- **„Groß“ und „Wege zeichnen“ klappen das Ablaufbild an derselben Stelle auf**, nicht
  bildschirmfüllend: Das Bild mit allen Gesten bleibt, wie es war, und ist immer gebaut (nur
  verborgen) — ein eigenes Vollbild hätte die Gesten und Blätter des Kapitel-Formulars ein
  zweites Mal gebraucht. „Klein“ klappt zu; der Merker hält über einen Neuaufbau.
- **Die kleine Übersicht zeigt den Plan als Reihe in seiner Folge**, ohne Wege: Kacheln 36 px
  (statt 40), Übungen mit „nur wenn“ stehen nicht im Beispielplan, sondern in der Zeile ihres
  Kapitels. Ein Workout sagt „Ein Workout mit Wegen — „Groß“ zeigt sie.“
- **Ohne Plan gibt es keinen Faktor** (vorher stand „Ziel in % des Tests“ auch in einem Kapitel
  ohne Plan): Ein Faktor erscheint, sobald ein Kapitelplan da ist.
- **Die Vorschau im Kopf der Karte** („So steht es im Kapitel“) entfällt: Die Überschrift, die
  die Karte ohne eigene trüge, steht als Hinweis im leeren Feld „Überschrift“; der Satz, wie der
  Lauf läuft („Käfer · mit Takt · Timer …“), steht nicht mehr im Editor — die Zeilen darüber
  zeigen es.
- **Texte „von … auf …“ statt „→“**: Die Schrift der App kennt den Pfeil nicht (Web-Foto,
  schon am 26.11. vermerkt).
- **Steigern im Blatt**: Die Abschnitte stehen nach dem Timer der Übung zur Wahl; gilt an der
  Planübung später ein anderer Timer ohne diesen Abschnitt, sagt die Sammelkarte „Den Abschnitt
  gibt es in diesem Timer nicht“. Runden ohne Teil (`timer:runden`).
- **Befund beim Bauen, behoben:** `core.kursbau.kurs_kopie` schrieb die Bedingungen (``wenn``)
  nicht um — in jeder Kopie eines Kurses zeigten sie auf die alten Block-IDs und griffen nie
  („nur wenn „eine Frage, die es hier nicht gibt““). Neue Kopien sind richtig; **schon angelegte
  Kopien bleiben kaputt** — neu kopieren oder die Bedingung im Editor neu wählen.

Gerätetest: T164.

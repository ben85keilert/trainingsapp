# Uhr und Fokus beim Üben (Plan, 8.11.2026 abends)

Ben, 8.11.2026, nach dem Üben eines Plans: Der Fokus beim Üben unterscheidet sich vom Workout
(es fehlen die Eingaben), ▶ soll gleich in den Fokus führen, die Uhr einer Übung braucht
**Parameter je Runde** (Variante, Gewicht, Winkel — mit eigenem Takt oder ohne), sie muss sich
**von der Übung aus schnell einstellen** lassen, alle Timer gehören **gesammelt in die
Einstellungen**, und nach einer Übung braucht der Fokus oben **feste Pfeile**. „Entwirf einen
Plan wieder mit Skizzen.“

Skizzen: **Reihe F (F1–F7)** auf der Fläche der Uhren
(https://claude.ai/artifact/THG2KrMi4jET9N2XkHRk3J, unter Reihe E). Offene Fragen: P145–P150
in `docs/offene_fragen.md`. Verwandt: `docs/plan_uhren.md` (Glossar, Zeit-Blatt, Uhrenplan),
`docs/plan_taktgeber.md` (Takt je Abschnitt), `docs/plan_varianten.md` (je Ausführung ein
offener Eintrag), `docs/plan_planblock.md` (Pfeilzeile, Gesamtplan).

## 0. Wie es heute ist

- **Uhr-Zeile** in der Karte „Eintragen“ (`components/uhr.py`): Menü Stoppuhr/Timer, Zeit,
  „zählt“, Takt, ⧗ Bereitstellen, ▶. Auf 412 px wird der Name zu „S…“ (Bens Bild). ▶ startet;
  den Fokus öffnet es nur mit „Fokus beim Start der Uhr öffnen“ (Vorgabe aus, 7.11.2026).
- **Fokus** (`components/fokus.py`): im Timer der Übung (`views/uebung_timer.py`, „Während“)
  ohne Eingaben; im Workout (`views/workout.py`) seit 0.3.67 mit Wiederholungen von Hand und
  Skala-Chips.
- **Timer an vier Orten:** Vorlagen (Einstellungen → Timer → Vorlagen), an der Übung
  (`exercise.timer`, mehrere Profile, bearbeitet in „Übung bearbeiten“), am Plan („für alle
  Übungen“, `plan.timer`) und an der Planübung (`PlanItem.timer`: Wahl oder eigene Kopie). Die
  Planübung kann nur **wählen** („Anderen Timer nur hier …“, `components/timer_wahl.py`),
  einen neuen anlegen geht dort nicht. Das ⏱ am Block öffnet die Timer-Seite der Übung — dort
  stellt man eine Einmal-Zeit, aber nicht die Uhr selbst.
- **Abschnitt** (`core.timer.Abschnitt`): Name, Dauer, Klang, zählt, Takt — **keine
  Ausführung**. Der Lauf trägt ein, was der Block beim Start zeigt
  (`UebungKontext.auspraegung`), für den ganzen Lauf gleich.
- **Einträge:** je Ausführung (Variante, Gewicht, Seite, Winkel) ein offener Eintrag
  (`core/eintraege.py`).

## 1. Ein Fokus, überall mit „Eintragen“ (Skizze F2)

Der Fokus bekommt unter Zeit, Takt und Kurven die Karte **„Eintragen“** — dieselbe für den
Timer der Übung und das Workout (das Workout verliert seine eigenen Wdh.- und Skala-Teile, sie
gehen in die Karte auf):

- **Felder wie im Block** (SpecForm der Planübung, schmal): Ausprägungen (Variante, Gewicht,
  Winkel, Seite) als Segmente bzw. −/+, Skala als Chips, Wiederholungen mit −/+ und
  Schnell-Chips (Ziel, 5, 10, 12, 15, 20). **Vorbelegt** mit dem, was der Block zeigt bzw. der
  laufende Abschnitt vorgibt (§3).
- **Zeitfelder** füllt die Uhr — sie stehen nur lesend da („kommt von der Uhr“), solange die
  Zeit zählt.
- **Wer zählt, zählt** (P122): Zählt der Sensor oder der Takt, steht dort dessen Zahl mit
  −1/+1 (wie heute); nur sonst die Eingabe von Hand.
- **Je Satz:** Die Sätze sind die zählenden Abschnitte; eingegebene Wiederholungen gehören zum
  laufenden Satz (wie der Sensor, Karte „Sätze“).
- **Gespeichert** wird mit „Fertig“ (bzw. wenn ein hartes Workout weitergeht), zusammen mit der
  Zeit, in den offenen Eintrag **der Ausführung** (§3). Abbrechen verwirft wie heute;
  nachtragen unter „Läufe heute“ (P150).
- Im Workout liest die Bedingung aus der Karte (Wdh., Skala) — wie heute aus den Teilen.

## 2. Die Uhr-Zeile: ▶ heißt Fokus (F1, F7)

- **Zeile:** `Uhr ▾ · Zeit · Takt · ▶` — „zählt“ wandert ins Uhr-Blatt (§4) und als kleiner
  Chip in den Kopf des Fokus, ⧗ „Bereitstellen“ ins Menü (P148). Der Name hat dann Platz
  („Stoppuhr ▾“, „Seiten L·R·B ▾“).
- **Menü ▾:** Stoppuhr · die Timer (Übung, Planübung, Plan; je mit Kurztext) · **Ohne Uhr —
  nur Fokus** · ─ · **Uhr einstellen …** (§4) · Bereitstellen für „Alle starten“. Die Wahl gilt
  für jetzt (wie heute, P79). **Seit 9.12.2026 gibt es das Menü nicht mehr** — ein Tipp auf den
  Namen der Uhr öffnet gleich das Uhr-Blatt (§4.2).
- **▶ öffnet den Fokus** mit allem Vorbelegten (Ausführung, Ziel, Takt) und startet die Uhr.
  Der Schalter „Fokus beim Start der Uhr öffnen“ bekommt die Vorgabe **an** (P145).
- **Ohne Uhr** (F7): ▶ öffnet den Fokus ohne Zeit — Kurven, Takt, Bewegung, „Eintragen“,
  „Fertig“. Intern läuft die Einheit mit einer Stoppuhr, die **nicht zählt und nicht
  angezeigt** wird: Marken in Messung und Strecke, „Läufe heute“ und die Pfeile bleiben gleich,
  ins Tagebuch kommt keine Zeit. „Uhr aus“ an Übung bzw. Planübung (`uhr_an`) heißt künftig
  „Ohne Uhr“ — die Zeile bleibt schmal mit ▶ stehen (P146).

## 3. Ausführung je Abschnitt (F4)

Bens Beispiel: Variante links/rechts/beide — „1 min links, Runde 2 2 min rechts, Runde 3 30 s
beide, jede Runde mit eigenem Takt oder nicht“.

- **Modell:** `Abschnitt.ausfuehrung: dict[str, Any]` — Schlüssel sind die Ausprägungsfelder
  der Übung (`core.parameter.AUSPRAEGUNGS_TYPEN` und die Variante), leer = „wie gewählt“ (der
  Block). Im JSON nur, wenn gesetzt — ältere Profile bleiben gleich. Ein Takt je Abschnitt gibt
  es schon (`Abschnitt.takt`).
- **Wo:** nur an Timern, die zu einer Übung gehören — Profile der Übung und eigene Kopien der
  Planübung. Vorlagen und der Plan-Timer kennen keine Felder; als Kopie in eine Übung geholt,
  bekommen ihre Abschnitte die Zeile „Ausführung“ dazu.
- **Runden:** Eine Runde mit eigener Dauer und Ausführung ist ein **Abschnitt**; „× n Runden“
  wiederholt eine Gruppe gleich. Mit Ausführung schlägt der Editor den Namen vor („Links“).
- **Editor** (Timer-Editor, Profilziel der Übung): je Abschnitt unter Name · Dauer · Takt ·
  zählt die Zeile **Ausführung** — Chips der Variante, −/+ für Gewicht, Winkel; „wie gewählt“
  als Vorgabe. Unten die Vorschau „Eingetragen wird: Links 1:00 · Rechts 2:00 · Beide 0:30“.
- **Lauf:** Zu Beginn jedes Abschnitts schreibt die Einheit `timer/abschnitt` mit
  `ausfuehrung`; der Fokus zeigt sie groß („Runde 2 · Rechts · 10 kg“), die Karte „Eintragen“
  schaltet auf sie um.
- **Eintragen:** `core/timer_eintrag.gelaufene_zeiten` behält die Ausführung je Abschnitt;
  „Fertig“ schreibt **je Ausführung** in deren offenen Eintrag — links Haltezeit [1:00],
  rechts [2:00], beide [0:30]; Runden ergeben mehr Sätze je Ausführung. Wiederholungen eines
  Abschnitts gehen in den Eintrag seiner Ausführung.
- **Weggefallen:** Nennt eine Ausführung eine Variante, die es nicht mehr gibt, gilt „wie
  gewählt“ — der Editor zeigt einen Hinweis.
- **Paket:** `timer[].abschnitte[].ausfuehrung` (Tabelle Feld → Wert), keine neue
  Formatversion, ältere Apps übergehen es (`docs/uebungspakete.md`).
- Nur Ausprägungen, keine Ziel-Wiederholungen je Abschnitt (P149).

## 4. Das Uhr-Blatt: einstellen, wo man übt (F3)

Ein Blatt von unten, **dieselbe Sprache wie das Takt-Blatt** (Geltung, K5):

- **Öffnen:** das ⏱ am Block (statt der Timer-Seite), „Uhr einstellen …“ im Menü ▾, das ⚙ im
  Kopf des Fokus, die Timer-Zelle im Uhrenplan (ersetzt den Dialog aus
  `components/timer_wahl.py`).
- **Geltung** oben: **Für jetzt** · **In „Rumpf“** (nur aus einem Plan) · **Übung** (überall).
  Vorbelegt nach dem Ort: aus dem Plan „In „Rumpf““, sonst „Übung“.
- **Liste** zum Antippen: Stoppuhr · die Timer der Übung (je ✎) · Timer des Plans · Vorlage als
  Kopie … · Ohne Uhr. **„+ Neuer Timer“** öffnet den Editor (§3) gleich — gespeichert nach der
  Geltung: Übung → `exercise.timer`, In „Rumpf“ → eigene Kopie der Planübung, Für jetzt →
  nicht gespeichert (wie die Einmal-Zeit).
- Darunter: **Zeit zählt als Haltezeit** (Schalter, mit Geltung), die Takt-Zeile (öffnet das
  Takt-Blatt), **„Übernehmen“**.
- **„Im Plan einstellen“** bekommt im Abschnitt „Uhr“ dieselbe Liste mit „+ Neuer Timer nur
  hier“ — das fehlte (Bens „Timer hinzufügen geht in der Übung im Plan nicht wirklich“).
- Die Timer-Seite der Übung bleibt der Fokus (Vorher · Während · Danach); man erreicht sie
  mit ▶.

### 4.1 „Für jetzt“ zuerst, „Timer stellen …“ in der Liste (Ben, 17.11.2026) — gebaut

Ben: „Eigentlich reicht die Funktion, so wie sie jetzt ist, gestalte das nur um. Es gibt je
nach View-Position (ob man in der Übung selbst oder im Planaufbau ist) ‚Für jetzt‘ – ‚In
{Plan}‘ – Übung. Setze standardmäßig den Button ‚Für jetzt‘ aktiv und dort zwischen Stoppuhr
und ‚Ohne Uhr‘ bei Für jetzt den Button, um den Timer einzustellen.“

- **Vorgabe der Geltung beim Üben ist „Für jetzt“** (⏱ am Block, „Uhr einstellen …“ im Menü,
  Fokus; Einzelübung: Für jetzt · Übung). Im Planaufbau („Im Plan einstellen“, Uhrenplan)
  bleibt „In „Plan““ vorbelegt — dort wird der Plan gebaut, und „Für jetzt“ gibt es nur,
  solange geübt wird (P171). Das ersetzt den Satz „Vorbelegt nach dem Ort“ oben.
- **„Timer stellen …“** steht unter „Für jetzt“ in der Liste, **gleich hinter der Stoppuhr**
  (vor den Timern der Übung): ein umrandeter Knopf über die ganze Breite, ein Tipp öffnet die
  Räder (Zeit-Blatt, „Mit Abschnitten …“ wie bisher). Die gestellte Zeit steht danach an
  derselben Stelle als wählbare Zeile „Für jetzt · gestellt“ — ⏱ stellt sie neu (die Räder
  beginnen bei ihr), ✎ öffnet das Fenster mit Abschnitten. Der Knopf „Zeit stellen …“ unter
  der Liste ist weg; „Neuer Timer …“ und „Aus der Bibliothek …“ stehen nur noch bei „In
  „Plan““ und „Übung“.
- **„Übernehmen“ ohne Änderung schreibt bei „Für jetzt“ nichts fest:** Nur eine Wahl, die von
  der Einstellung abweicht, gilt für diese Sitzung (`AppState.uhr_wahl`, `uhr_zaehlt`) — sonst
  folgte ▶ der Einstellung nicht mehr, wenn sie sich danach ändert (N55).
- Tests: `tests/test_ui_uhr_fokus.py`
  (`test_uhr_blatt_fuer_jetzt_ist_vorgabe_und_timer_stellen_steht_in_der_liste`). Gerätetest:
  Katalog §2.

### 4.2 Ohne Menü: der Name der Uhr öffnet das Blatt (Ben, 9.12.2026) — gebaut

Ben: „Bisher ist es so, dass wenn man auf Timer klickt ein Menü erscheint mit einer
Schnellauswahl. Diese Schnellauswahl ist überflüssig. Springe bei Timerklick gleich in das
Blatt, das kommt, wenn man auf ‚Uhr einstellen‘ klickt, und schau, dass alle Optionen von der
Schnellauswahl von vorher auch vorhanden sind.“

- **Uhr-Zeile:** Der Name der Uhr („Stoppuhr ▾“) ist ein Knopf (`components/uhr.py`,
  `UHR_EINSTELLEN`) — ein Tipp öffnet das Uhr-Blatt, „Für jetzt“ vorbelegt (§4.1).
- **Was das Menü konnte, steht im Blatt:** die Uhren (Stoppuhr, gestellte Zeit, Timer der
  Planübung, der Übung und des Plans, „Ohne Uhr — nur Fokus“) standen dort schon; unten kommen
  **„Fokus öffnen, ohne zu starten“** und **„Bereitstellen für ‚Alle starten‘“** dazu — nur,
  wenn das Blatt aus der Uhr-Zeile kommt (`uhr_blatt(fokus_oeffnen=…, bereitstellen=…)`).
- **Beide übernehmen erst die Wahl im Blatt** (nach der Geltung, wie „Übernehmen“) und handeln
  dann: „Bereitstellen“ stellt die gewählte Uhr bereit, nicht die von vorher. Ist die Wahl in
  der Geltung gesperrt, geschieht nichts (der Satz unter der Geltung sagt, warum).
- **Ein Tipp mehr beim Umwählen:** Im Menü galt ein Tipp auf eine Uhr sofort für jetzt; im
  Blatt braucht es danach „Übernehmen“.
- **Nicht geändert:** Das ⏱ am Block und „Uhr“ in der Einzelübung öffnen das Blatt weiter ohne
  die zwei Handlungen; das ⚙ im Fokus ebenso.

Tests: `tests/test_ui_uhr_fokus.py` (`test_uhr_zeile_oeffnet_das_blatt_und_fokus_schalter`),
`tests/test_ui_uhr.py` (`test_die_wahl_fuer_jetzt_aendert_keine_einstellung`). Web-Foto am
9.12.2026 (412 px, Einzelübung „4-7-8-Atmung“): Das Blatt zeigt Liste, „Zeit zählt“, Takt und
die zwei Handlungen ohne Rollen. Am Gerät nicht geprüft.

## 5. Einstellungen → Timer → „Alle Timer“ (F5)

Wie die Vorlagen, nur für alle: eine Seite unter Einstellungen → Timer, Reiter **„Alle“**
neben Stoppuhr · Zeit · Vorlagen.

- **Gruppen:** Vorlagen · An Übungen (je Übung ihre Timer, gelten überall) · Nur in Plänen
  (eigene Kopien der Planübungen, „Rumpf › Seitstütz“, und der Timer „für alle Übungen“ eines
  Plans). Suche oben, Chips zum Filtern.
- **Je Zeile:** Name, Kurztext (Abschnitte, Ausführungen), **„benutzt in …“** (Planübungen, die
  ihn wählen), ✎ (Editor an seinem Ort), ⋮: Kopieren · Als Vorlage speichern · In andere
  Übung kopieren … · Löschen.
- **Löschen fragt** und nennt, wer ihn benutzt; diese Planübungen fallen zurück (Planübung >
  Plan > Übung, `timer_fuer`). Inhalte von Plänen ändern sich nur so, auf ausdrücklichen Tipp.
- Rechnen (wer benutzt was) in `core/uebung_timer.py`, nie in `ui/`.

## 6. Fokus nach der Übung: feste Pfeilzeile (F6)

- Dieselbe Zeile wie beim Üben im Plan (seit 67b9129 fest über der Liste):
  `‹ vorige · 3/6 ▾ · nächste ›` — als eigene Komponente (`components/planpfeile.py`) für Plan
  und Fokus, fest oben im Fokus.
- **Wann:** im Fokus mit Plan **vor** dem Start und **nach** dem Ende; während die Uhr läuft
  nicht (dort Pause · Nächster · Fertig).
- Nach „Fertig“ ist › betont; die Mitte öffnet den Gesamtplan (`components/planblatt.py`), ein
  Tipp wechselt. „Nächste Übung“ in der Ergebniskarte entfällt, „Noch einmal“ bleibt.
- **Wohin:** Man bleibt im Fokus — die nächste Übung steht bereit (Vorher: Zeit, Ausführung,
  ▶); Zurück führt in den Plan zur gezeigten Übung (P147).
- **Seit 14.12.2026 (§11):** Nach dem Lauf steht nicht mehr diese Seite, sondern der Plan (oder
  die Einzelübung) mit einem kurzen Blatt. Die Pfeile im Fokus gelten weiter **vor** dem Start
  („Fokus öffnen, ohne zu starten“) und nach dem Lauf dort, wo es keinen Rückweg gibt (Fokus
  über der Übungsseite).

## 7. Stufen

| Stufe | Inhalt | Skizzen |
|---|---|---|
| U1 | Karte „Eintragen“ im Fokus (gemeinsam für Timer der Übung und Workout), Pfeilzeile als Komponente, fest im Fokus vorher/nachher | F2, F6 |
| U2 | Uhr-Zeile: Menü mit „Ohne Uhr“ und „Uhr einstellen …“, ▶ = Fokus, „zählt“ und ⧗ umgezogen | F1, F7 |
| U3 | Uhr-Blatt mit Geltung und „+ Neuer Timer“ (⏱, Menü, Fokus, Uhrenplan, „Im Plan einstellen“) | F3 |
| U4 | Ausführung je Abschnitt: Modell, Editor, Lauf, Eintragen je Ausführung, Paketfeld | F4 |
| U5 | Einstellungen → Timer → „Alle“ | F5 |

Jede Stufe mit Tests (flet-frei, wo es geht: Ausführung je Abschnitt und „benutzt in“ im
Kern), Doku und Gerätetest-Eintrag.

## 8. Offene Fragen (Katalog P145–P150)

- **P145** ▶ öffnet immer den Fokus — Schalter „Fokus beim Start der Uhr öffnen“ entfällt
  oder bleibt mit Vorgabe an? *Vorschlag: bleibt, Vorgabe an.*
- **P146** „Uhr aus“ an Übung/Planübung wird „Ohne Uhr“ — die Zeile bleibt schmal mit ▶ für
  den Fokus? *Vorschlag: ja.*
- **P147** › im Fokus nach dem Ende: im Fokus bleiben (nächste Übung bereit) oder zurück zum
  Block im Plan? *Vorschlag: im Fokus bleiben.*
- **P148** „zählt“ ins Uhr-Blatt und den Fokus-Kopf, ⧗ ins Menü — damit der Name der Uhr Platz
  hat? *Vorschlag: ja.*
- **P149** Je Abschnitt nur Ausprägungen oder auch Ziel-Wiederholungen („Runde 1: 12 Wdh.“)?
  *Vorschlag: erst nur Ausprägungen.*
- **P150** Eingaben im Fokus: erst mit „Fertig“ gespeichert oder sofort in den offenen
  Eintrag? *Vorschlag: mit „Fertig“; Abbrechen verwirft, „Läufe heute“ holt nach.*

## 9. Stand: gebaut (8.11.2026 spät, 0.3.68)

Ben: „Vorschläge passen alle, bau das alles“ — P145–P150 wie vorgeschlagen, dazu **ein
Schalter rechts in der Zeile von „Gemacht“ · Notiz · Variante**, ob ▶ in den Fokus wechselt
(derselbe wie Einstellungen → „▶ öffnet den Fokus“, Vorgabe an).

- **U1** `components/fokus_eintragen.py`: `EintragenKarte` im Fokus des Übungs-Timers (einmal
  gebaut, `nachziehen` je Tick), dieselben Bausteine (`karte`, `auspraegung_zeilen`,
  `wdh_zeile`) im Workout. Eingaben als ``person/wdh`` · ``person/skala`` ·
  ``person/auspraegung`` (flach, `core.einheit.AUSFUEHRUNG_SCHLUESSEL`); welchem Satz sie
  gehören, sagt `core.timer_eintrag.stelle` (in einer Pause der Satz davor). Die Pfeilzeile ist
  `components/planpfeile.py` — im Plan und im Fokus vorher/nachher (`ersetzen_bei`).
- **U2** `components/uhr.py`: Zeile `Uhr ▾ · Zeit · Takt · ▶`; Menü mit „Ohne Uhr — nur
  Fokus“ (`core.timer.ohne_uhr`, ID ``ohne-uhr``: eine Stoppuhr, die nicht zählt), „Uhr
  einstellen …“, „Fokus öffnen, ohne zu starten“, „Bereitstellen“. „Uhr aus“ = „Ohne Uhr“,
  die Zeile steht immer (P146). Der Fokus blendet bei „Ohne Uhr“ Zeit und Pause aus.
- **U3** `components/uhr_blatt.py` vom ⏱ am Block, aus dem Menü und aus dem Fokus (⚙); „Im
  Plan einstellen“ hat „Neuer Timer — nur hier“ (speichert erst, dann der Editor). Der
  Uhrenplan behält seinen Dialog (`components/timer_wahl.py`) — dort ist „Abschnitte nur hier
  ändern“ schon der neue Timer.
- **U4** `Abschnitt.ausfuehrung` (Profil-JSON und Paketfeld), `timer/abschnitt` trägt sie
  flach, `core.timer_eintrag.nach_ausfuehrung`/`ausfuehrung_bei`/`Eingaben`; eingetragen je
  Ausführung beim Üben (`ui.uebung_lauf._eintragen`) **und im Workout**
  (`ui.plan_ablauf.nach_der_uebung`). Der Editor zeigt die Zeile „Ausführung“ nur am Timer
  einer Übung bzw. Planübung (`Profilziel.spec`), mit Vorschau. Grenze: nur die Schlüssel der
  Zeitleiste (``variant``, ``weight``, ``angle``, ``side``) — Mehrfachfelder (``weight_2``)
  nicht. Satz-Notizen in der Messung gibt es bei Ausführung je Runde nicht (nur ohne).
- **U5** `views/alle_timer.py` (Route ``…/timer/alle``, Reiter „Alle“ auf der Timer-Seite,
  Einstellungen → „Alle Timer“), `core.uebung_timer.alle_timer`/`TimerOrt`.

Tests: `tests/test_ui_uhr_fokus.py`, `tests/test_uebung_lauf.py`
(`test_ausfuehrung_je_runde_traegt_je_ausfuehrung_ein`), Doctests im Kern. Gerätetest T101.

### 9.1 Nach dem ersten Blick (8.11.2026 spät, 0.3.69)

Ben zu 0.3.68: „Im Fokus braucht es die gemachten Leistungen nicht … Fokus ist die ganze
Aufmerksamkeit auf dem, was gerade passiert“; Platz besser nutzen; Infotexte in ein „i“;
„Einträge müssen erweitert werden können. Bisher ersetzt Buttonklick. Für Korrektur gibt es das
Minus oder Nachbearbeitung. Dort die Buttons rein, die man auch in der Normalansicht hat.“

- **Läufe heute** stehen nur vor und nach dem Lauf, nicht im laufenden Fokus.
- **Kopf des Fokus:** Takt-Anzeige (kleiner) · Zeit mit Stand · **Ebenen-Knopf** (ein Menü mit
  Haken statt der Chips Takt · Bewegung · HF · Kurve) in einer Zeile; der Tempo-Regler darunter
  (`components/fokus.py`). **Seit 29.11.2026 (P235):** Takt · Zeit mit Stand · **Bewegung**
  (80 px, ein Tipp zeigt sie groß); Material-Knopf und Ebenen-Menü stehen in der Titelleiste
  der Ansicht (`Fokus.kopf_knoepfe`), das Begleitvideo in voller Breite als Erstes darunter.
- **Infotexte** im „i“: unter den Knöpfen (Nächster, Fertig, Abbrechen) und im Kopf der Karte
  „Eintragen“.
- **Sätze erweitern:** Die Karte zeigt die Knöpfe des Blocks („+10“, „+15“ … aus
  `core.standards.chips_fuer`) und einen eigenen Wert — jeder Tipp ein Satz dazu; „−“ nimmt den
  letzten zurück. In der Zeitleiste ``person/wdh`` mit ``dazu`` (``wert`` ``None`` = zurück);
  ältere Ereignisse ohne ``dazu`` gelten als Stand (`core.timer_eintrag.eingaben`). Im Workout
  zählt die Summe der Sätze für die Bedingung.

### 9.2 Platz im Fokus, Messung läuft weiter (9.11.2026, 0.3.70)

Ben: „Die Anzeige von dem, was gerade alles läuft, muss im Fokus ausgeblendet sein … Die
übergeordneten Läufe braucht es nicht, die kommen nach dem Fokus wieder rein“; „beim
Runterscrollen soll die Uhr oben fixiert bleiben“; „Messung läuft weiter überall standardmäßig
aktivieren“.

- **Keine Laufleiste im Fokus:** Fokus-Ansichten tragen ``data = FOKUS_ANSICHT``
  (`components/fokus.py`) — die App setzt dort keine Laufleiste ein (`ui/app.py`); das Workout
  zeigt im Lauf auch keine Uhr in der Titelleiste. Nach dem Fokus ist beides wieder da.
- **Die Uhr steht fest:** Die ersten `fokus.OBEN` Teile (Zeile Takt · Zeit · Bewegung und der
  Balken) stehen über der scrollenden Spalte — im Timer der Übung und im Workout (dort mit
  Übung und Fortschritt darüber). Beide frischen je Takt den festen Kopf und den Rest auf.
- **Messung läuft weiter:** `Einheitslauf.stoppt_am_ende("hrv")` — eine mitgestartete Messung
  endet nur noch mit, wenn sie die ganze Einheit ist (⏹ beendet die Messung); nach Timer, Übung,
  Workout **und GPS-Training** (Ben, 9.11.2026: „GPS-Training soll die Messung auch
  weiterlaufen lassen“) läuft sie weiter. Die Strecke findet ihre Aufnahme dann über die
  Einheit (`ui.training.hrv_bezug`, ``hrv_recording_id`` bleibt leer), „Ende kürzen“
  verschiebt nur die Notizen; die weiterlaufende Messung gehört dem Profil der Einheit
  (`ui.einheit._messung_weiter_zeigen`). Begann die Einheit als reine Messung und kam
  erst später ein Timer dazu (`Einheitslauf.beitreten`), gehört sie der Messung — ⏹ beendet
  dann weiter alles. Die Wahlen „Wenn das Workout fertig ist“ und „Wenn die Messdauer um ist“
  stehen auf „Weiterlaufen“.

### 9.3 Workout: nur das Jetzt, Zurück in den Plan (9.11.2026, 0.3.72)

Ben: „im Fokusmodus stört die Übersicht über das Vergangene. Die Ansicht muss minimalistischer
sein“; „Wenn man aus dem Fokusmodus raus geht, landet man in ‚Heute – Einheit läuft‘. Man
sollte mit dem Pfeil zurück im regulären Übungsmodus landen, die Uhr läuft weiter, und auch
einfach wieder in den Fokusmodus kommen.“

- **Keine Schrittliste im Lauf:** Das Workout zeigt nur die laufende Übung — Kopf, Fortschritt,
  Uhr, Eintragen, Knöpfe. Was danach kommt, steht knapp in der Unterzeile („danach
  Kniebeuge“, nur wenn es eindeutig ist); der Weg steht im Ablaufbild (Symbol oben), das
  Ergebnis nach dem Workout.
- **Der Fokus liegt über dem Plan:** „Workout starten“ vom Start-Bild öffnet
  `/plan/<id>/workout`; darunter liegt, solange das Workout läuft, der **Plan** (nicht das
  Start-Bild, `ui/app.py`). Zurück = der Plan mit der laufenden Übung (`plan_gezeigt`), die Uhr
  läuft weiter. Oben steht **„Workout läuft · Übung“** mit dem Knopf **„Fokus“** zurück.
- **Aus „Heute“/„Einheit“:** Ein Tipp auf das laufende Workout führt wie bisher in den Fokus
  (`einheit.teil_route` → `/plan/<id>/workout`), Zurück von dort ebenso in den Plan.

### 9.4 Steuerzeile unter der Zeit (10.11.2026)

Ben: „Übungsverlaufssymbole wie Pause – Fertig – Abbrechen – Überspringen in eine Zeile. Das ‚i‘
sauber woanders hin. Abbrechen und Pause nur als Symbol … Die Zeile mit den Steuerungsbuttons
kommt unter die Zeit und fixiert ebenfalls beim Scrollen.“

- **Eine Zeile** (`components/fokus.steuerzeile`) direkt unter Uhr und Balken, **fest** wie sie:
  im Fokus der Übung ⏸ · Nächster · Fertig · ✕, im Workout ⏸ · Fertig · Wiederholen · ⏭ · ✕.
  Pause (`Fokus.halt_knopf`, `FilledTonalIconButton`) und Abbrechen (`abbrechen_knopf`, rot)
  sind nur Symbole; im Workout auch „Überspringen“ (⏭), sonst passt die Zeile neben
  „Wiederholen“ nicht auf ein Handy.
- **„Wiederholen“** heißt, was „Noch einmal versuchen“ bzw. „Noch einmal“ hieß.
- **Wohin es geht** — „Weiter: …“, „Trotzdem weiter“, die Wege eines Ablaufs — bleibt unter der
  Karte „Eintragen“; „Fertig“ der letzten Übung heißt nur „Fertig“ (Tooltip: das Workout endet).
- **Das „i“:** im Fokus der Übung in der Titelleiste neben „Uhr einstellen“, im Workout nur noch
  das der Titelleiste (das zweite im Kopf der Übung fiel weg).


### 9.5 Eine Übung für sich üben: eigene Anordnung (11.11.2026)

Ben: „Eine einzeln geübte Übung hat ein ziemlich hässliches Layout … Entwirf ein neues Layout
für eine einzeln trainierte Übung, im Stil von Fokus, aber übersichtlich, um Werte einzutragen
und die Übung zu verwalten. Das Intensivieren einer Übung läuft in der Einzelübung selbst. Dort
wird gesammelt … HRV braucht es dort nicht.“

`/training/<übung>` (`plan_view(einzel=True)`) nimmt nicht mehr den Block des Plans, sondern
`components/einzel_seite.py` (`views/plan.einzel_block`) — dieselben Teile und Handler
(`uebungs_teile`), anders gestellt:

- **Fest oben:** Bild · Name (bis zwei Zeilen) · Art; rechts, über dem ▶, der Schalter „▶ öffnet
  den Fokus“ (im Plan weiter rechts in der Zeile von „Gemacht“). Darunter die Uhr-Zeile
  `Uhr ▾ · Zeit · Takt · ▶` und die Zählzeile. Die Titelleiste sagt nur „Üben“.
- **Ausführung** (getönt, wie im Plan) · **Eintragen** (Mengen, wohin der nächste Tipp geht,
  darunter über die ganze Breite „Wie geplant · …“ und „Gemacht“/„Abschließen“) · **Heute
  geleistet** — unter der Eingabe, damit sie beim Sammeln stehen bleibt.
- **Verwalten** in einer Zeile: Notiz · Variante · Material · Uhr · Verlauf · Info. Kein Stift:
  „Übung bearbeiten“ bleibt hinter der Übungsseite (P79). Unten der Satz „Ohne Plan — …“.
- Keine HRV-Kacheln oder Kurven. Der Block im Plan und im Nachtrag ist unverändert.

Tests: `tests/test_ui_einzel_seite.py`.

---

## 10. Korrekturen am Workout-Bildschirm (15.11.2026) — gebaut 16.11.2026, Stand §10.6

Ben, 15.11.2026, mit einem Bildschirmfoto („Daily · Workout“, Schritt 1 „Aufstehen vom Stuhl“,
weich, Uhr läuft bei 0:32, darunter „Weiter: Atmen“, „Weiter: Ausfallschritt“, „Weiter:
Atemführung Hände“):

1. „Mitten in der Übung werden bereits die Folgewege angezeigt. Die gehören hier nicht rein.
   Wie es weiter geht, ist erst nach der Übung. Man muss die Übung beenden: ‚Fertig‘.“
2. „Die Übungen erhalten ganz oben einen ‚Gemachtbalken‘ … Das macht nur Sinn, wenn man linear
   durch den Ablauf geht. Bei nicht linearen Übungen sind die Balken störend, da irritierend.“
3. „Der Überblick über die Sätze muss unter die Eintragefenster.“

Das Workout ist ein Plan (Ablauf) — nach Bens Setzung vom 21.10.2026 wartet der Bau auf sein Ja
(ob die reine Darstellung mitgemeint ist, blieb offen: im Zweifel fragen). Alle drei Punkte sind
klein und unabhängig, je ein Commit.

### 10.1 Die Wege erst nach „Fertig“

**Befund** (`ui/views/workout.py:1220-1243`): Im gezeichneten Zweig hängt `if not frage_offen:
teile.extend(knoepfe)` die Wege in **jeder** Phase an, auch während der Übung (`phase == UEBUNG`);
`kanten_knoepfe` (`:790`) bietet im weichen Übergang sogar unerfüllte Wege wählbar an. Das war
Absicht (E6, „Zweig mitten in der Übung“, `devices/plan_ablauf.py:616`), gegen Bens Wunsch von
heute.

**Änderung:** Die Wege stehen, **sobald die Übung beendet ist**: `teil.phase in (UEBERZEIT,
PAUSE)`, `teil.wartet`, oder nach „Überspringen“ (`ueber`). Solange `phase == UEBUNG` und die
Uhr läuft, stehen sie nicht da. `knoepfe` wird weiter gebaut (`fertig_knopf(not knoepfe)` braucht
es, damit die letzte Übung „Fertig“ mit dem Hinweis „das Workout endet hier“ behält), nur nicht
angehängt. Ein **Frage-Knoten** (`s.frage`, `:1218`) bleibt unverändert — dort sind die
Antworten die Wege.

Was nach „Fertig“ passiert, ändert sich nicht (`gemacht()` → `_ende_versuchen`,
`devices/plan_ablauf.py:677`, `:297`): genau ein erfüllter Weg → es geht von selbst weiter;
mehrere gleichwertige → die Karte „Wie geht es weiter?“ oben (`weg_frage`); keiner erfüllt →
`wartet`, die Uhr steht, die Wege erscheinen mit „Noch nicht erfüllt — du bleibst bei der
Übung“. Läuft die Uhr ab (weich: Überzeit), gilt die Übung als beendet; dort stehen die Wege wie
bisher. Hart: Wege mit „von selbst“ gehen unverändert sofort.

**Folgen:**

- Im weichen Übergang kann man nicht mehr mitten in der Übung „Weiter: X“ tippen — erst
  „Fertig“, dann der Weg. Der Ausweg „Überspringen“ (⏭) bleibt und fragt bei mehreren Wegen.
- `PlanAblaufBaustein.weiter(ziel)` mitten in der Übung (`plan_ablauf.py:616`) bleibt im Baustein;
  die Ansicht erreicht den Pfad nicht mehr. Nicht entfernen.
- §9.4 oben sagt „Wohin es geht … bleibt unter der Karte ‚Eintragen‘“ — die **Stelle** bleibt,
  neu ist das **Wann**.

**Tests:** `tests/test_ui_ablauf_workout.py:135-150, 198, 209` lesen die Wege in der **Überzeit**
bzw. am Frage-Knoten — sie bleiben gültig. Neu: In der laufenden Übung (`UEBUNG`) gibt es keine
„Weiter: …“-Knöpfe; nach „Fertig“ (ohne Weg erfüllt) stehen sie da.

### 10.2 Der Fortschrittsstreifen nur bei linearem Ablauf

**Befund** (`ui/views/workout.py:897-907`, eingesetzt `:1028`): `fortschritt(teil)` zeichnet je
Schritt einen Streifen — gefüllt, sobald die Planübung in `teil.ergebnisse` steht, der laufende
rosa. Der Streifen **gibt es also schon**. Zwei Unterschiede zu dem, was Ben beschreibt:

- Er steht **immer**, auch bei einem Ablauf mit Abzweigen (Bens Foto: fünf Streifen bei einem
  Workout mit drei Wegen).
- `ergebnisse` hält jeden Grund — fertig, gemacht, **übersprungen**, gewechselt, beendet
  (`devices/plan_ablauf.py:815`; `ui/plan_ablauf.py:50`: nur `("fertig", "gemacht")` zählt als
  eingetragen). Eine übersprungene Übung ist heute **gefüllt**, als wäre sie gemacht.

**Änderung:**

- **Nur bei linearem Ablauf.** Neu `core.ablauf.ist_linear(ablauf, items)` (flet-frei, mit
  Doctests): wahr ohne Ablauf (Liste) und wenn der Ablauf der Liste folgt (`folgt_der_liste`);
  sonst nur, wenn es keine Frage gibt, jede Planübung höchstens eine Kante hat, keine Schleife
  und kein `zurück` vorkommt und `hauptpfad(…)` alle Schritte genau einmal enthält.
- **Reihenfolge der Streifen = Hauptpfad** (bei der Liste wie bisher die Planfolge).
- **Gefüllt nur, wenn wirklich gemacht** (`grund in EINTRAGEN`); übersprungen oder gewechselt
  bleibt Umriss. Der laufende Schritt bleibt hervorgehoben.
- Bei nicht linearem Ablauf entfällt der Streifen; das Ablaufbild (Symbol oben rechts im Kopf)
  bleibt der Überblick. `stand["oben"]` zählt die festen Controls aus der Liste (`:1029`) und
  passt sich an.
- Der passende Ersatz bei Abzweigen wäre das **kleine Ablaufbild im Fokus** („wo bin ich“) —
  das ist **P112**, seit dem 8.11.2026 offen (`plan_verzweigungen.md` §7 und §8.7 „nicht gebaut“).
  Nicht Teil dieser Korrektur; mit Bens Entscheidung zu P112 wieder aufzunehmen.

### 10.3 Der Überblick über die Sätze unter „Eintragen“

**Befund:** `Fokus.bauen` gibt die Sätze-Karte als **letztes** Element zurück
(`components/fokus.py:390`; eine Zeile je Satz, `:586-621`); das Workout hängt die Karte
„Eintragen“ erst danach an (`views/workout.py:1186`). Die Sätze stehen also **über** „Eintragen“
und schieben es bei sechs Sätzen aus dem Blick — auf Bens Foto ist von der Sätze-Karte nur die
Unterkante zu sehen. Der Übungs-Timer ist genauso gebaut (`views/uebung_timer.py:866-883`).

**Änderung:** `Fokus.bauen` gibt die Sätze-Karte **nicht mehr in der Liste** zurück, sondern
als `fokus.saetze_karte` (einmal gebaut, `nachziehen` füllt sie weiter, V1). Der Aufrufer setzt
sie **hinter „Eintragen“** — Workout: Eintragen → Wege/„Weiter“ → Sätze; Übungs-Timer: Eintragen →
Sätze. Der Balken der Abschnitte unter der Uhr (`balken_platz`, `:378`) steht im festen Kopf und
bleibt.

**Tests:** neu die Reihenfolge — „Eintragen“ vor den Sätzen, im Workout und im Übungs-Timer.

### 10.4 Nach dem Bau und offene Fragen

Web-Fotos (`web-fotos`) von: laufender Übung ohne Wege · nach „Fertig“ mit Wegen · linearem
Workout mit Streifen · Workout mit Abzweig ohne Streifen · Sätze unter „Eintragen“. Gerätetest im
Katalog (T141). Fragen an Ben im Katalog als **P208**; meine Empfehlung jeweils zuerst:

- **a)** Der „Gemachtbalken“ ist der vorhandene Streifen (10.2) — gemeint ist also: nur bei
  linearem Ablauf, nur wirklich Gemachtes gefüllt, Übersprungenes nicht? *Ja, so gelesen.* Soll
  er anders aussehen, mache ich eine Skizze.
- **b)** Die Unterzeile „· danach ‹Übung›“ (`views/workout.py:994-997`, §9.3) sagt ebenfalls, wie
  es weitergeht. *Bei einem Ablauf mit Abzweig weglassen* (der „regelmäßige“ Weg kann bedingt
  sein), im linearen Ablauf lassen.
- **c)** „Der Überblick über die Sätze“ = die Karte mit den Zeilen „Satz 1 · läuft …“, nicht der
  Balken unter der Uhr? *Ja, so gelesen.* Und **auch im Übungs-Timer** (gleiche Komponente)?
  *Ja.* Im Workout steht sie nach den Wegen, damit die Knöpfe direkt unter „Eintragen“ bleiben.

### 10.5 Hart | Weich jederzeit umschalten (Ben, 16.11.2026) — gebaut, Stand §10.6

Ben, auf die Frage, ob ein Kurs „hart/weich“ festlegen darf (`plan_kurs_ablauf.md` §2.1): „Der
Charakter der Übung ist Eigenverantwortung. Man soll auch jederzeit hin und her wechseln können.“

**Befund:** Gewählt wird heute nur **vor dem Start** („Heute: Hart | Weich“,
`ui/views/workout.py:212-215`, `:314-321`, gemerkt in `AppState.workout_uebergang`). Der
Baustein bekommt den Übergang beim Anlegen (`devices/plan_ablauf.py:100-130`) und kennt kein
Umschalten; im Lauf steht er nur als Wort in der Unterzeile („Workout Daily · weich“).

**Änderung:**

- `PlanAblaufBaustein.uebergang_setzen(HART | WEICH)` setzt `uebergang` und
  `weiter_automatisch`, schreibt `plan/uebergang` in die Zeitleiste (der Workout-Eintrag weiß
  dann, was wann galt) und prüft sofort `_weiter_wenn_frei` — wer wartet und auf „hart“ stellt,
  geht weiter, sobald es reicht.
- In der Ansicht wird das Wort in der Unterzeile zum Umschalter; kein weiteres Element im
  Fokus. Die Wahl gilt für heute wie die am Start (`workout_uebergang`).
- Unberührt: Die **Pflicht** an einem Weg gilt in beiden Übergängen. Der Ausweg in eigener
  Verantwortung ist „Überspringen“ (⏭) — es geht weiter, öffnet aber kein Tor (`pflicht_offen`,
  `devices/plan_ablauf.py:764-775`, `data/einheiten.py:347-360`).

**Tests:** Baustein — im Warten auf „hart“ stellen (geht weiter, wenn ein Weg frei ist), in der
Überzeit auf „weich“ (bleibt); Ansicht — Tipp auf die Unterzeile. Gerätetest mit T141.

### 10.6 Stand: gebaut (16.11.2026)

Bens Antworten vom 16.11.2026 zu den Fragen aus §10.4: a) „ja, nur bei linear und nur
Gemachtes“ · b) „ja, erstmal weg, bis die Übung wirklich beendet ist. Dann rücken die Pfade in
den Vordergrund“ · c) „ja“. Dazu: „Fang an, und arbeite dich soweit wie möglich durch.“

| Punkt | Gebaut | Wo |
|---|---|---|
| 10.1 Wege nach „Fertig“ | Solange die Übung läuft, stehen weder Wege noch „Weiter: …“ da. Ist sie beendet (Zeit ab, wartet, Pause), stehen sie **vorn**: als Erstes im scrollenden Teil, direkt unter Uhr und Steuerzeile — erst der Hinweis, wie es steht, dann die Wege (`data="wege"`); bei mehreren gleichwertigen die Abfrage „Wie geht es weiter?“ (`data="weg_frage"`) | `ui/views/workout.py` (`waehrend`: `vorn`) |
| Unterzeile | Kein „· danach ‹Übung›“ mehr, in keinem Workout — auch nicht im linearen (Bens Antwort b ging weiter als meine Frage) | ebenda |
| 10.2 Streifen | Nur bei linearem Ablauf (`core.ablauf.ist_linear`, mit Doctests), in der Reihenfolge des Hauptpfads; gefüllt nur, was gemacht ist (`EINTRAGEN`), der laufende hervorgehoben | `fortschritt()` |
| 10.3 Sätze | `Fokus.bauen` gibt die Sätze-Karte nicht mehr zurück; sie steht als `fokus.saetze_karte` hinter „Eintragen“ — im Workout und im Timer der Übung | `ui/components/fokus.py`, `views/uebung_timer.py` |
| 10.5 Hart \| Weich | Umschalter in der Unterzeile („weich ⇄“), gilt für heute; `PlanAblaufBaustein.uebergang_setzen` | `devices/plan_ablauf.py` |

**Abweichungen vom Plan:**

- **Kein Ereignis `plan/uebergang`.** §10.5 wollte den Wechsel in die Zeitleiste schreiben. Die
  Zeitleiste hat einen festen Vertrag für Arten und Datenfelder (`core/einheit.py`: `ARTEN`,
  `DATEN_SCHLUESSEL`; `docs/plan_einheit.md`); für eine Einstellung der Ansicht habe ich ihn
  nicht erweitert. Der Workout-Eintrag weiß also nicht, wann umgeschaltet wurde. **Ben,
  16.11.2026, auf die Frage, ob er das braucht: „nein“ — es bleibt dabei.**
- **Die Wege stehen vorn, nicht „unter ‚Eintragen‘“** (§9.4, §10.1 erste Fassung) — Bens
  Antwort b.
- **Fehlt nur die Wahl, entfällt der Hinweis** „Noch nicht erfüllt — du bleibst bei der Übung“.
  Er stand dort schon vorher und war falsch (die Übung ist fertig); am Web-Foto fiel er auf,
  weil er jetzt direkt unter der Abfrage gestanden hätte.
- **Ein Fehler, den erst das Web-Foto zeigte:** Der Umschalter blieb nach dem Tipp auf „weich“
  stehen — die Ansicht baut sich nur neu, wenn sich ihr Schlüssel ändert, und der Übergang
  stand nicht darin. Behoben (`schluessel()`), der Test prüft jetzt dieselbe Ansicht statt
  einer neu gebauten.

**§9.3 und §9.4 gelten damit an zwei Stellen nicht mehr:** „Was danach kommt, steht knapp in
der Unterzeile“ und „Wohin es geht … bleibt unter der Karte ‚Eintragen‘“.

Tests: `tests/test_ablauf_baustein.py` (Umschalten), `tests/test_ui_workout.py`,
`tests/test_ui_ablauf_workout.py` (Wege, Streifen, Umschalter, Sätze), `tests/test_ui_uhr_fokus.py`
(Sätze im Timer der Übung), Doctests in `core/ablauf.py`. Web-Fotos am 16.11.2026: lineares
Workout mit Streifen, Workout mit Abzweigen ohne, Abfrage nach „Fertig“, Sätze unter
„Eintragen“, Umschalter. Gerätetest **T141**.

**Nicht gebaut:** das kleine Ablaufbild im Fokus (P112) als Ersatz für den Streifen bei
Abzweigen.

### 10.7 Material im Workout (Ben, 17.11.2026) — gebaut

Ben: „Bau die Medienverfügbarkeit mit Option auf einmalig auch für Workouts. Angeschaute Medien
sollen im Materialteil anschaubar bleiben. Wenn Material existiert, wird das dezent beim Üben
angezeigt, wirklich nicht aufdringlich, aber sichtbar.“

**Anlass:** „Beim ersten Mal von selbst zeigen“ (P200) hing allein am ▶ der Uhr
(`components/uhr.py`). Ein Workout startet die Uhr seiner Schritte selbst — dort ging das Blatt
nie auf (nachgestellt am 17.11.2026: Übung mit Link und Paketdatei, beide „von selbst zeigen“,
„Workout starten“ → kein Blatt, nur das Buch-Symbol im Fokus).

| Was | Gebaut | Wo |
|---|---|---|
| Von selbst zeigen | Beginnt ein Schritt, dessen Übung oder Planübung eine Erklärung mit „von selbst zeigen“ hat, die noch nicht als gesehen abgehakt ist, geht das Blatt „Medien“ (bis 17.11.2026 „Material“) auf („Neu zu dieser Übung“). **Die Uhr des Schritts steht, solange es offen ist** — auch bei „hart“: Es geht nicht weiter, bevor das Blatt zu ist. Links und Paketdateien gleich; kein Video startet von selbst | `views/workout.material_zeigen` → `components/material.neu_zeigen` |
| Einmalig | Wie am ▶ der Uhr: Was von selbst kam, kommt in dieser Sitzung nicht wieder; abgehakt („gesehen“, beim Öffnen des Stücks oder von Hand) kommt es nie wieder. In einer Schleife zeigt es sich nur im ersten Durchlauf | `material.neu_zeigen`, `data/material.py` |
| Bleibt anschaubar | Unverändert: Alles Material steht hinter dem Buch-Symbol im Fokus (neben den Ebenen) — gefüllt und in der Akzentfarbe, solange etwas neu ist, sonst als Umriss. Abgehaktes bleibt in der Liste, mit seinem Haken | `material_knopf`, `material_blatt` |

**Wann genau:** aus dem Takt der Ansicht (`auffrischen`), nie beim Aufbau, und nur, wenn der
Workout-Fokus (`/plan/<id>/workout`) oben liegt — ein Blatt, das vor einem Neuaufbau der
Ansichten aufgeht, bliebe als Geist stehen (`components/dialoge.py`). Startet das Workout aus
dem Start-Bild des Plans (`/plan/<id>`), kommt das Blatt mit dem ersten Takt im Fokus; steht
gerade ein anderer Dialog offen, mit dem nächsten Takt danach. **Liegt der Fokus nicht oben**
(die Person ist in einer anderen Ansicht, hart läuft weiter), geht nichts auf und die Uhr läuft
— das Blatt kommt, wenn sie in den Fokus zurückkehrt und der Schritt noch läuft.

**Nicht gebaut:** der Testlauf im Kurs (`views/kurs_testlauf.py` startet die Uhr ebenfalls
selbst — gelesen, nicht nachgestellt; Verhalten von Kursen ändert sich nur nach Rückfrage).

Tests: `tests/test_ui_workout.py`
(`test_workout_zeigt_neues_material_von_selbst_und_haelt_die_uhr`). Web-Fotos am 17.11.2026:
Blatt beim Start, Uhr „angehalten“ bei 0:40, nach „Schließen“ läuft sie; zweiter Schritt mit
Material ohne „von selbst“ — nur das Buch-Symbol. Gerätetest **T147** (bis 17.11.2026 als T146
geführt — die Nummer trug zugleich ein Gerätetest des Rückwegs vom Handy).

## 11. Nach dem Fokus: ein kurzes Blatt (Ben, 14.12.2026) — gebaut

Ben: „Das Fenster ist ziemlich überladen, dafür dass nur gezeigt wird, was gemacht wurde. die
Zeit lässt sich umstellen, die vorherigen Läufe werden gezeigt usw. Das ist viel und man kommt
nicht recht zurück. … Ein ‚schnelles Ding‘.“ Aus den Skizzen P1–P3
(https://claude.ai/artifact/EuuWC5TvMpVjJpWBnHBzWZ) gewählt: **P1**; „ja es ist gewollt, dass
man danach im Plan landet“ (Katalog P244, ersetzt für diesen Fall P147).

**Vorher** (nachgestellt am Web-Foto, 14.12.2026): Nach „Fertig“ blieb die Ansicht „Timer ·
Übung“ stehen — Ergebniskarte, darunter wieder die große Zeit mit Profilen, „zählt als“,
„Starten“/„Bereitstellen“, „Läufe heute“ und „Zum Plan“.

| Was | Gebaut | Wo |
|---|---|---|
| Zurück | Endet eine Übung (Fertig, Abbrechen, Zeit abgelaufen), während ihr Fokus oben liegt, und liegt er über dem Plan (`/plan/<id>`) oder der Einzelübung (`/training/<id>`), geht die App dorthin zurück; der Plan zeigt diese Übung. | `ui/einheit._nach_dem_fokus`, `navigation.unter_dem_fokus` |
| Blatt | Darüber ein Blatt von unten: „<Übung> gemacht · eingetragen um HH:MM“, je Eintrag des Laufs eine Kachel mit den Werten. Tippen daneben, ✕ oder Herunterziehen schließt. | `components/nach_fokus.py`, `views/plan.nach_fokus_zeigen` |
| Noch eintragen | *(ersetzt durch §12)* Die Felder der Übung, die im Fokus leer blieben — dieselben Zeilen wie im Block (`menge_zeile`, `beiwerk_zeile`), jeder Tipp schreibt sofort in den Eintrag des Laufs; die Kachel zeigt es, keine Meldung. Welche Felder das sind, steht beim Öffnen fest: Eine Zeile verschwindet nicht nach dem ersten Satz. | `views/plan.py` |
| Notiz | *(ersetzt durch §12)* Ein Feld im Blatt, gespeichert beim Schließen (Notiz des heutigen Eintrags, wie „Notiz“ im Block). | `notiz_schreiben` |
| Weiter | „Weiter: <nächste Übung>“ wechselt den Block im Plan; an der letzten Übung und in der Einzelübung steht „Schließen“. | `components/nach_fokus.fuss` |
| Noch einmal | Startet die Uhr der Übung wie ▶ und führt in den Fokus (auch wenn ▶ ihn sonst nicht öffnet). | `views/plan.noch_einmal`, `UhrTeile.starten` |
| Abgebrochen | „<Übung> abgebrochen · nichts eingetragen · gelaufen m:ss“; „Doch eintragen“ nimmt die gelaufene Zeit (`uebung_lauf.lauf_eintragen`) — danach ist es das Blatt von „gemacht“. Keine Notiz ohne Eintrag. | `views/plan.py` |

**Wann genau:** nie beim Aufbau der Ansicht. Das Ende des Laufs merkt `AppState.nach_fokus`
(Übung, Planübung, Einheit, Ziel) und wechselt die Route; die Planansicht trägt beim Aufbau
ein, wer das Blatt zeigt (`AppState.nach_fokus_oeffner`, je Route, geleert in
`app.zeige_route`). Geöffnet wird nach 0,9 s (`NACH_FOKUS_WARTEN_S`), sobald das Ziel oben
liegt und kein Dialog offen ist — Medien „Nach der Übung“ (`docs/plan_medien_zeitpunkte.md`,
0,4 s) kommen davor, das Blatt danach. Liegt inzwischen etwas anderes oben, gibt es kein Blatt.
Solange das Blatt offen ist, baut ein Eintrag nur das Blatt neu, die Liste darunter erst beim
Schließen (kein Neuaufbau unter einem Dialog, `components/dialoge.py`).

**Bleibt wie bisher:**

- Lief die Uhr, ohne dass der Fokus oben lag (Schalter „Fokus“ aus, andere Ansicht), ändert
  sich nichts: kein Routenwechsel, kein Blatt — nur die Meldung.
- Liegt der Fokus über der Übungsseite (`/uebung/<id>/timer/…`), bleibt die Seite „Timer ·
  Übung“ nach dem Lauf stehen (dort gibt es keinen Block, in den man zurückkäme).
- „Workout fertig“ und der Lauf im Kurs sind nicht berührt.
- Die Seite „Timer · Übung“ **vor** dem Start („Fokus öffnen, ohne zu starten“,
  „Bereitstellen“) ist unverändert; „Läufe heute“ steht weiter dort.

Tests: `tests/test_ui_nach_fokus.py`. Web-Fotos am 14.12.2026 (Plan „Morgenrunde“ und
Einzelübung): Blatt nach „Fertig“, +10 im Blatt, Notiz steht danach im Block, Blatt nach
„Abbrechen“ mit „Doch eintragen“, „Weiter“, „Noch einmal“; kein „Receive loop error“.
Gerätetest **T173**.

## 12. Das Blatt nach dem Fokus ist das Blatt aus „Heute“ (Ben, 14.12.2026) — gebaut

Ben: „Mach am besten einfach das Blatt dort rein, das es jetzt schon gibt, um Einträge
nachzubearbeiten in Heute nur etwas modifiziert. Zusammen mit den Medien und co.. Einzig die
Einträge von davor müssen wir anders verstauen, vielleicht gesammelt darstellen, was insgesamt
geleistet wurde und die Einträge ohne Edit einfach nur darstellen, dann sollte das kompakt alles
hinpassen.“ Skizzen H0, Q1–Q4 (https://claude.ai/artifact/EuuWC5TvMpVjJpWBnHBzWZ, oberste
Reihe); Ben: „Deine Vorschläge aus Q1-4 sind gut. Setzte die so um“ (Katalog P246). Ersetzt aus
§11 „Noch eintragen“ und „Notiz“; Zurück, „Weiter“, „Noch einmal“ und das „Wann genau“ bleiben.

| Was | Gebaut | Wo |
|---|---|---|
| Kopf (Q1) | „<Übung> gemacht“, darunter „HH:MM · Plan „…“ · Lauf m:ss“ (Ende des Laufs; in der Einzelübung ohne Plan), ✕. | `components/nach_fokus.kopf`, `views/plan.nach_fokus_zeigen` |
| Karte (Q1) | Je Eintrag des Laufs **die Karte aus dem Blatt „Heute“** (`views/leistungen.py`): Nummer des Tages, „Dieser Eintrag“, Papierkorb, Werte-Formular mit „Satz anhängen“, Notiz — betont mit Rand. **Foto · Video · Audio · Dokument** (mit Erweiterung auch „Hochladen“) stehen unten **in** der Karte und hängen an diesem Eintrag; Anhänge als Kacheln darüber. | `leistungen.lauf_karten`, `_Leistungen(nur=…)`, `medien_zeile` |
| Speichern | Schließen (✕, daneben tippen, herunterziehen, „Weiter“, „Noch einmal“) speichert Geändertes als Korrektur wie in „Heute“; Unlesbares bleibt, die Meldung kommt nach dem Schließen. | `_Leistungen.sichern_was_geht` |
| Anhang (Q3) | Der Tipp auf Foto/Video/Audio/Dokument speichert zuerst, schließt das Blatt und öffnet die Aufnahme über dem Plan; zurück im Plan geht das Blatt von selbst wieder auf (nur wenn die Seite des Anhangs wirklich oben lag; wer woandershin geht, bekommt keines). | `ui/einheit.nach_fokus_wieder` |
| Heute insgesamt (Q2) | Nur, wenn es heute schon Einträge der Übung gab: die Summe des Tages, dieser Lauf mitgezählt („102 Wdh. · 12s Zeit · 9 Sätze · 4 Einträge“), darunter die Einträge von davor **nur zum Lesen** — Uhrzeit, Werte (`15/15/10 · 40 Wdh.`), Notiz kursiv in einer zweiten Zeile, Büroklammer mit Zahl. | `core.tagesbilanz.tagessumme`, `eintrag_kurz`, `nach_fokus.insgesamt`, `alt_zeile` |
| Viele davor (Q3) | Die zwei jüngsten stehen da, der Rest hinter „n weitere von heute“; die Summe zählt immer alle. | `nach_fokus.SICHTBAR` |
| Bearbeiten | „Bearbeiten“ an „Heute insgesamt“ schließt das Blatt und öffnet das volle Blatt „Heute“ mit allen Karten. | `views/plan.leistungen_zeigen` |
| Abgebrochen (Q4) | „<Übung> abgebrochen · nichts eingetragen · gelaufen m:ss · n Wdh.“, statt der Karte „Doch eintragen“ (danach die Karte wie Q1); Summe und Zeilen von heute stehen trotzdem da. „Noch einmal“ steht im Fuß. | `views/plan.py` |

**Gesetzt, ohne dass es entschieden war** (in den Skizzen genannt, Ben hat Q1–Q4 so
angenommen): „Medien und co.“ heißt Anhänge am Eintrag, nicht Erklärvideos; die Schnellknöpfe
„Noch eintragen“ aus §11 entfallen — Fehlendes steht in den Feldern der Karte; die Summe nimmt
die Rechnung der Kachel im Verlauf (bei mehreren Ausprägungen je Ausprägung ein Teil), die Sätze
zählt die längste Satzliste je Eintrag. **Das Blatt in „Heute“ selbst bleibt, wie es war** —
ob es auch so aussehen soll, ist offen (P246).

Tests: `tests/test_ui_nach_fokus.py` (Q1–Q4, Rückweg vom Foto, „Bearbeiten“), Doctests in
`core/tagesbilanz.py`. Web-Fotos am 14.12.2026 (Plan „Morgenrunde“): Q1 an der Planke, Q2 und
Q3 an der Kniebeuge mit drei Einträgen von davor, aufgeklappt, „Bearbeiten“, Foto mit der
Kamera des Browsers → „Behalten“ → Blatt wieder offen mit Kachel, Q4 mit „Doch eintragen“; kein
Fehler im Serverprotokoll. Gerätetest **T175**.

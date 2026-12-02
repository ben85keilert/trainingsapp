# Einheit: HRV, GPS, Timer und Plan gemeinsam

Ben, 17.10.2026: „HRV, GPS-Aufzeichnung, Timer, Plan/Übungen sind verschiedene
Komponenten, die miteinander gekoppelt werden sollen … Man bereitet alles vor und wenn
man soweit ist, klickt man auf Start und es läuft los.“ Für spätere Auswertungen (Deep
Learning: DFA α1 gegen RMSSD je Belastung, Tempo aus GPS, welche Übung wann) muss
**jedes Ereignis auf einer Zeitachse** liegen.

Skizzen der Oberfläche (21 Bildschirme, Reihe F: Startleiste kompakt, §9):
https://claude.ai/artifact/5m4q9AhyKnw5nMjWcwPjUs

## 1. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Einheit** | die Klammer um alles, was zusammen läuft (`core/einheit.py`, `devices/einheit.py`) |
| **Teil** | HRV-Messung, Timer, Ausdauertraining, Plan-Ablauf, Zählen (`Baustein`). Das Training ist der Teil `gps` (`devices/strecke_baustein.StreckeBaustein`) — mit GPS eine Strecke, ohne GPS (Laufband, Halle) nur die Zeit, wie eine `Strecke` ohne Datei. Das Zählen mit dem Beschleunigungssensor ist der Teil `zaehlen` (`devices/zaehlen.ZaehlBaustein`, seit 4.11.2026, Migration 037; §7 „Zähllauf“) |
| **Bereitstellen** | ein Teil macht sich fertig und wartet auf den gemeinsamen Start: Gurt verbunden, GPS hat Empfang, Profil geladen. Ein zweiter Knopf neben „Start“ (Ben, 17.10.: nicht der Sammelmodus mit Fahne) |
| **Startleiste** | was bereitsteht: oben auf jeder Seite als **Infoleiste** (eine Zeile), ausführlich als **Startkarte** im Reiter „Einheit“ auf „Heute“ — jeder Teil mit Stand, „Wenn der Timer fertig ist …“, Countdown, „Alle starten“ (§9) |
| **Laufleiste** | dieselbe Stelle nach dem Start: eine Zeit, der laufende Abschnitt, ⏸ ⏹ für alle; im Reiter „Einheit“ statt ihrer die **Übersicht** mit der Fortschrittsleiste des Timers (§9) |
| **Zeitleiste** | die Ereignisse einer Einheit in der Datenbank (Migration 018) |

## 2. Gemeinsamer Start — zwei Schritte

1. **Vorbereiten** (`async vorbereiten`, alle Teile parallel): verbinden, auf den
   GPS-Fix warten (≤ 30 m), Profil oder Plan laden. Darf dauern und scheitern; die
   Startleiste zeigt den Stand je Teil.
2. **Starten** (`starten(t0)`, **synchron**): Die Einheit liest einmal die Uhr und
   gibt allen Teilen in einer Schleife ohne `await` denselben Zeitpunkt. Im
   Event-Loop geschieht dazwischen nichts — **gleichzeitig heißt gleiches t0**, nicht
   „im selben Augenblick angelaufen“.

**Rollen** (`Rolle`):

- `mitstarten`: startet mit „Alle starten“.
- `laeuft_schon`: lief schon (die HRV-Messung seit einer Stunde). Startet nicht neu,
  bekommt eine Marke und läuft danach weiter.

**Ende** — Vorgabe „was ich nicht gestartet habe, stoppe ich nicht“, je Teil
umschaltbar („Wenn der Timer fertig ist: GPS beenden ✓, HRV beenden ☐“) — auch noch im
Lauf, bis der Timer fertig ist (§9). Eine mitstartende HRV-Messung mit Dauer („15 min“)
endet nach Wahl mit dem Timer oder läuft weiter. **Die HRV pausiert nie** — eine Pause ist ein Abschnitt.

**Countdown 3-2-1** (wählbar): t0 ist sein Ende. Eine mitstartende HRV-Aufnahme
beginnt schon beim Countdown (Vorlauf, `versatz_s = −3`), sonst fehlten die ersten
Schläge.

**Einzeln gestartet** (Ben, 18.10.2026: „Wenn aber Dienste einzeln gestartet werden,
sollten diese auch in die Leiste und zu Heute-Einheit, auch wenn die Dienste nicht direkt
verbunden wurden. Ohne die manuelle Verbindung kann man die ja trotzdem noch verketten“):
Startet man die Messung („offen“) oder den Timer für sich, ruft die Oberfläche
`ui.einheit.einzeln_starten`:

- **Läuft eine Einheit** ohne einen Teil dieser Art, tritt er ihr bei
  (`Einheitslauf.beitreten`, Zeitleiste `<teil>/beigetreten`, Beteiligung ab `von_s`): der
  Timer von vorn auf der Achse der Einheit, die HRV mit einer neuen Aufnahme. Was so
  dazukam, hat die Einheit nicht gestartet — eine HRV-Aufnahme läuft nach ihrem Ende weiter
  (`am_ende_stoppen["hrv"] = False`), ein Timer endet mit. Nicht in eine Einheit mit
  Plan-Ablauf oder Übungs-Timer (die führen ihre Timer selbst).
- **Läuft keine**, ist er eine eigene Einheit mit `ende_wenn_alles_fertig`: Sie endet,
  sobald kein Teil mehr läuft (`aktiv`: Timer nicht fertig und nicht abgebrochen, HRV mit
  Aufnahme) — der Timer allein mit seinem Ende, die Messung mit „Stopp & speichern“; ist
  ein Timer beigetreten, läuft sie weiter, bis auch er fertig ist. ⏹ in der Laufleiste
  beendet und speichert wie gewohnt.
- **Steht eine Einheit nur bereit** (oder zählt sie herunter), startet er allein wie bisher —
  die bereitgestellte bleibt unangetastet.

## 3. Eine Achse, je Uhrdomäne ein Anker

- `Zeitbasis`: monotone Uhr und UTC einmal nacheinander gelesen. Jedes Ereignis trägt
  `t_s` = Sekunden seit t0 auf der monotonen Uhr; UTC folgt als `anker_utc + t_s`,
  nie aus einem zweiten `now()`.
- Die Uhr der Einheit ist `Messlauf.uhr`, wenn die HRV dabei ist (beim Simulator läuft
  sie schneller), sonst `time.monotonic`. Der Timer bekommt dieselbe Uhr.
- **Beteiligung** (`einheit_baustein`): Zeit des Teils + `versatz_s` = `t_s`. Bei der
  HRV ist die Zeit des Teils `t_wall_s` der Messdatei. Versätze stehen nur monoton —
  `start_utc` der Messdatei hat ganze Sekunden.
- GPS: Fix-Zeit über `UhrAbgleich().umrechnen(p.t, jetzt=p.t_empfang)`, nicht die
  Verarbeitungszeit. ``t_empfang`` steht auf der Uhr der Quelle; führt die Einheit
  eine andere (Simulator, GPS-Simulator, Wiedergabe), rechnet der Teil sie über den
  Abstand beider Uhren um. Die Beteiligung `gps` trägt den Versatz der Empfängeruhr
  (`Punkt.t` + `versatz_s` = `t_s`) — am Ende nachgetragen, dann ist der Abgleich am
  genauesten.
- **Tiefschlaf:** Die monotone Uhr steht, wenn Android die CPU schlafen legt. Darum hält
  jede Einheit den Vordergrunddienst (Gurt: `connectedDevice`, GPS: `location`, sonst
  `health` — Ben, 17.10.; ein Timer allein ebenso). Liegt zwischen zwei Takten doch
  Tiefschlaf, steht `einheit/schlaf` in der Zeitleiste.

## 4. Zeitleiste und Projektionen

Die **Zeitleiste ist die Provenienz** („was die App beobachtet hat“): sofort
geschrieben, unveränderlich, `nr` fortlaufend (`data/einheiten.py`). Daraus werden
**Projektionen**, die nie zurückgelesen werden — die Person darf sie bearbeiten:

| Ereignis | in der Messdatei | Spur |
|---|---|---|
| `einheit/start`, `einheit/ende` | Notiz „Gehen: Start“ / „Gehen: Ende“ (wie bei den Übungen, Ben 26.10.2026), Abschnitt der Einheit — nur wenn die HRV schon lief **und** ein Training oder Timer dabei ist: keine Klammer für die Messung allein, für eine Übung mit Uhr („Planke: Start/Ende“ klammert schon) und für einen Plan-Ablauf (Ben, 26.10.2026: oft wird nur eine Übung gemacht — Start und Ende lohnen erst bei Workouts, die von vorn bis hinten durchlaufen; kommt demnächst); ob die Klammer kommt, entscheidet der Start, das Ende folgt dem | `einheit` |
| `timer/abschnitt` | Notiz mit Marke, Abschnitt „Belastung (Runde 2/8)“; in einer Übung **still**, wenn er mit „Wadenheben: Start“ zusammenfällt (Ben, 26.10.2026: keine eigene Notiz, wo schon eine mit anderer Bezeichnung steht — Stoppuhr, erste Runde eines Timers; `profil`/`soll_s` trägt die Startnotiz der Übung, spätere Abschnitte behalten ihre Notiz). `einzig` (Ben, 2.12.2026, P237): ein Timer mit einem Abschnitt und einer Runde — die Startnotiz nennt ihn erst nach einer Pause oder einem Ende über 5 s vor der Klammer („· Halten“, `docs/plan_abschnitte.md` §9) | `timer` |
| `timer/abschnitt`, `timer/ende` in einem Training mit Klammer | **still**, wenn sie mit „Gehen: Start“ bzw. „Gehen: Ende“ zusammenfallen (Ben, 13.11.2026: „Die zusätzliche Notiz für die Uhr ist störend, wenn ohnehin schon die Übung markiert wird“; `core.einheit.in_klammer`) — seit 19.11.2026 in **jeder** Einheit mit Klammer, auch bei einem Timer allein: Die Klammer trägt dort seinen Namen („Dehnen: Start“), eine zweite Marke im selben Augenblick entsteht nicht (Ben: „Wenn ein Ereignis startet/endet und damit 2 Markierungen gesetzt werden, muss dafür gesorgt sein, dass die 2. nicht entsteht“); die Grenzen auf der Timer-Spur bleiben immer. Ebenso still: der erste Abschnitt einer Uhr, die einer laufenden Übung **später beitritt** (erst „Wdh. zählen“, dann ▶ — `start_t_s` ist ihr Beitritt, nicht 0). **„Abschnitte in die HRV-Messung“** aus (`TimerSignale.notizen`, `Einheitslauf.timer_notizen`): nichts vom Timer in die Messung, kein Takt-Paar, und ein Timer allein bekommt keine Klammer — wie ohne Einheit | `timer` |
| `timer/pause`, `timer/weiter` | Notiz, Abschnitt endet bzw. geht weiter | `timer` |
| `timer/takt` | — (nur Zeitleiste, Taktgeber `docs/plan_taktgeber.md` §3, 5.11.2026): am Beginn eines Abschnitts, in dem ein Takt gilt (Uhr für jetzt > Abschnitt > Übung), und noch einmal bei jeder Tempoänderung mit dem Regler; `name` (Name des Takts), `wert` (Rate je Minute = 60 / Rundendauer), `soll_s` (Rundendauer in s, mit Tempo), `tempo` (Faktor, 1.0 = wie eingestellt), `phasen_s` (die Dauern der Phasen in s, mit Tempo), `arten` (die Arten der Phasen als Text, etwa `ein/halten/aus`). Rundenenden und Phasenwechsel werden nie geschrieben (zu viele). Seit Teil 2 (T4, 5.11.2026) gehen die Soll-Phasen und Takt-Läufe **nicht** über die Zeitleiste, sondern Tick für Tick vom `TaktVerfolger` des Timer-Teils (`devices/takt_lauf.py`) an den `Messlauf` — ins Beiwerk `atem-v1` (Feld `takt`, Vertrag §15) und als Paar Notizen `timer/takt` … `timer/ende` auf der Spur `atemtakt` in die Messdatei (Vertrag §4; nur Atemtakte, keine Abschnittsgrenze, keine 5-s-Regel) | — |
| `timer/ende` | „Timer fertig“, letzter Abschnitt endet | `timer` |
| `gps/start` | stille Grenze: „km 1“ (Rad „km 5“) beginnt mit der ersten gezählten Ortung | `km` |
| `gps/km` | Notiz „km N“ zur Split-Zeit; der nächste Abschnitt heißt nach seinem Ende („km 2“, Rad „km 10“) | `km` |
| `gps/ende` | stille Grenze, letzter km endet | `km` |
| `gps/sportart` | Notiz „Jetzt Radfahren“: die Übung wurde mitten im Lauf gewechselt (Ben, 26.10.2026 als Sportart; seit „GPS je Übung“, 13.11.2026, heißt die Notiz nach der Übung — „Jetzt Nordic Walking“; `daten` weiter nur `sportart` = Rechenart und `split_m`, keine Übungs-ID); rechnet die neue Übung anders, gilt ab da ihre Splitlänge, die Zeile und das Tagebuch bekommen am Ende die neue Übung, der Dateikopf behält die vom Start | — |
| `plan/uebung_start`, `plan/uebung_ende` | Notiz „Planke: Start“ / „Planke: Ende“ mit dem Kurzcode der Übung (`uebungen`, Vertrag §4), Abschnitt der Übung; Anhalten und Weiter ihres Timers heißen „Planke: Pause“ / „Planke: weiter“ (Ben, 19.10.2026) | `uebung` |
| `plan/pause` | Pause zwischen zwei Übungen eines Plan-Ablaufs, bis „Weiter“ — Abschnitt „Pause“ | `uebung` |
| `plan/ende`, `person/eintrag` | — (nur Zeitleiste: Ende des Ablaufs, was eingetragen wurde; `person/eintrag` nennt mit `teil` — `uhr` oder `zaehlen`, fehlt: `uhr` —, welcher Teil eingetragen ist) | |
| `person/skala` | — (nur Zeitleiste, 8.11.2026: die Selbsteinschätzung in einem Workout-Schritt mit Bedingung „Skala“ — `planuebung`, `feld`, `wert`; geht in das Skalenfeld des Eintrags, `docs/plan_workout.md` §1) | |
| `person/auspraegung` | — (nur Zeitleiste, 8.11.2026 spät: die im Fokus gewählten Ausprägungen, flach `variant`/`weight`/`angle`/`side`, `None` = abgewählt, `planuebung`; die letzte Wahl gilt für den Eintrag des Laufs, `docs/plan_uhr_fokus.md` §1) | |
| `person/wdh` | — (nur Zeitleiste, 8.11.2026 abends: Wiederholungen von Hand in einem Workout-Schritt, wo weder Sensor noch Takt zählen — `planuebung`, `feld` (das Wiederholungsfeld der Übung, leer ohne), `wert`; erfüllt Bedingung bzw. Kante und geht, wenn der Sensor nichts zählte, als ein Satz in das Feld des Eintrags) | |
| `plan/kante`, `plan/frage`, `plan/antwort` | — (nur Zeitleiste, 8.11.2026 spät, gezeichneter Ablauf `docs/plan_verzweigungen.md` §8: `kante` = welche Kante genommen wurde — `von`, `nach` (Planübung, Frage oder `__ende__`), `kante` (Beschriftung), `plan`; die Auswertung zählt sie je Plan (`EinheitRepo.kanten_gezaehlt`, dickere Linien im Ablaufbild). `frage`: ein Entscheidungsknoten beginnt (`frage` = Text, `planuebung` = seine ID), `antwort`: er endet mit `wert` (oder ohne) — kein Eintrag, keine Marke) | |
| `zaehlen/zaehlung`, `person/korrektur`, `zaehlen/zaehlen_ende` | — (nur Zeitleiste, Teil `zaehlen`: Wiederholungen mit dem Beschleunigungssensor, `docs/plan_beschleunigung.md` §5.3). `zaehlung` je Satz am Satzende (ein laufender alle 15 s als Zwischenstand, wenn er sich änderte; eine Korrektur in der Pause schreibt ihn neu — es gilt die letzte je Satz, gegen den Absturz) mit `satz`, `zaehlart` (`wdh`/`atem` — `art` ist ein Feld des Ereignisses), `sensor`, `korrektur`, `wert` (= max(0, Sensor + Korrektur)), `feld`, `vorlage` (womit gezählt wurde: `auto`, `kniebeuge`, `liegestuetz` — nach einem Rückfall `auto`), `zeiten_s` (die gezählten Umkehrpunkte der ganzen Wiederholungen auf der Achse der Einheit), `halbe` (seit A5, 5.11.2026: halbe Wiederholungen des Satzes — gezeigt, nicht gezählt), `geraet` (Profil), `prototyp` (`"hrv_core.prototyp.wiederholungen@<Version>"`), **`quelle`** (seit Teil 2 des Taktgebers, T5, 5.11.2026, P138: `sensor` — der Wert ist Sensor plus Korrektur — oder `takt` — der Wert ist die Zahl der vollen Runden des Takts plus Korrektur, `sensor` fehlt, `prototyp` und `vorlage` auch: es ist eine Vorgabe, keine Messung), **`takt`** (volle Runden des zählenden Takts im Satz, auch neben dem Sensor — „Takt 12 · Sensor 11“; eingetragen wird bei `quelle` `sensor` nur der Sensor) und **`takt_zeiten_s`** (die Rundenenden auf der Achse der Einheit), `von_hand` (seit 5.11.2026, nur `true`: der Satz steht schon im Tagebuch und kommt nicht noch einmal aus dem Sensor hinein — im Diagnosemodus trug die Person ihn von Hand ein, ein Chip im Feld, in das der Sensor zählt, und der Satz endet dort; oder er kam als Satz davor mit seinem gezählten Wert vor diesem Chip hinein, damit die Reihenfolge der Sätze stimmt); `korrektur` je ±1 mit `delta` und `satz`; `zaehlen_ende` mit `grund` (`fertig`, `abgehakt` — eingetragen —, `abbruch`, `andere_uebung`, `keine_bewegung`, `kein_atem` — abgebrochen). Ein Satz ist der Zähllauf, mit Timer jeder zählende Abschnitt. Die Notiz zum Satz in der Aufnahme ist ein `person/leistung`, das das Eintragen schreibt (wie nach einem Chip, an der Stelle des Satzendes). **Atem-Spur** (A3, 5.11.2026, `docs/plan_beschleunigung.md` §4.5): ist „Atmung“ an, eine `zaehlung` mit `zaehlart` `atem` und `satz` 0 (= der ganze Lauf, am Ende und alle 15 s als Zwischenstand) mit `sensor` (Atemzüge des Prototyps), `korrektur`, `wert`, `rate` (letzte gültige Atemrate je Minute, fehlt ohne gültiges Fenster), `zeiten_s` (Einatemzeiten), `geraet`, `prototyp` (`"hrv_core.prototyp.atemzuege@<Version>"`); `person/korrektur` dafür mit `zaehlart` `atem` und `satz` 0 (nur, wenn allein „Atmung“ an ist). Sie kommt nie ins Tagebuch (P120); die Atemphasen selbst liegen im Beiwerk `_atem.json` der Messung | |

- **Marken** in der Messdatei: `docs/kompatibilitaet.md` §4. **Spuren**: §9b — eine
  Grenze teilt nur ihre Spur, Abschnitte verschiedener Spuren überlappen sich.
- **5-s-Regel** (Ben, 17.10.): Ein Abschnitt, der kürzer als `MIN_MARKE_S` lief,
  bekommt keine Marke und keinen Abschnitt. Ein Ende auf einer Spur, auf der noch kein
  Anfang in der Messung steht, fällt ebenso weg (26.10.2026: kein „x: Ende“ im Leeren). Die Einheit hält eine Anfangsmarke zurück,
  bis ihr Abschnitt 5 s lief, und setzt sie dann an seine echte Anfangszeit. Die
  Zeitleiste behält alles.
- Tagebuch: Einträge mit Anfang und Ende (Stufe 3, §7).
- **Training ↔ Einheit** (Migration 019): Die Zeile `strecke` trägt `einheit_id`.
  Über die Einheit findet die Auswertung die HRV-Aufnahme auch, wenn sie schon vorher
  lief und weiterläuft (`hrv_recording_id` bleibt dann leer), und legt Ortungen und
  Schläge über die Versätze aufeinander (`ui/training.hrv_bezug`): `t_wall_s` =
  `Punkt.t` + `versatz_gps` − `versatz_hrv`. Nach einem Absturz nennt die Zeitleiste
  beide Dateien — Backup und verwaiste Strecke finden einander (H16).

## 5. Regeln

- **Ortsfrei** (`docs/plan_gps.md` §0): Ereignisse tragen nur Felder aus
  `DATEN_SCHLUESSEL` (`core/einheit.py`) — keine Koordinate, keine Richtung, keine
  Höhenreihe; Tempo und Distanz ja. Die `datei` einer GPS-Beteiligung wird nie
  synchronisiert.
- **Keine Messwerte** in der Zeitleiste — die Messdatei ist die Wahrheit.
- **Steuerung geht vom Ablauf aus**, die Messung wird nur markiert. Steuerung aus
  Messwerten nur über `core/limits.auswerten` mit Edition (Praxis,
  `physiologische_steuerung`), keine Zonen.
- Ein Teil kennt die anderen nicht; die Einheit sammelt im Takt (`Baustein.takt`),
  schreibt, projiziert und meldet einem Beobachter („Stern statt Netz“).
- GPS hat einen Konsumenten: Eine Einheit mit GPS läuft nicht neben GPS-Test oder
  Ausdauertraining; der Timer einer Einheit wird nicht von `lauf_fuer` ersetzt.

## 6. Stufen

| Stufe | Inhalt | Stand |
|---|---|---|
| 0 | hrv-core: `spuren_speichern`, `notiz(..., marke=)`; Vertrag §4/§9b | gebaut 17.10. |
| 1 | Zeitleiste, `Einheitslauf` mit HRV, Timer, GPS; Startleiste, Laufleiste, Bereitstellen; Dienst `health` | gebaut 17.10.; Messung mit Dauer und Ablauf (A11): „Dauer der Messung“ in der Gerätekarte, Start als Einheit aus HRV und Timer, „Bereitstellen“; Startleiste kompakt — Infoleiste, Reiter „Einheit“, Übersicht mit Fortschrittsleiste (§9) |
| 2 | Ausdauertraining als Einheit (verknüpft auch eine schon laufende HRV, Abgleich über `versatz_s`, Wiederherstellung H16) | gebaut 17.10.; Tabellen „Intervalle“ und „Kilometer“ live und in der Auswertung (A10, `core/intervalle.py`) |
| 3 | Timer an Übung, Planübung und Plan (mehrere Profile, „zählt“, Abbrechen), Plan-Ablauf, Einträge mit Anfang und Ende — Migration 020 | gebaut 17.10. (§7); „vom Timer“ unter „Heute geleistet“ gebaut (A13) |
| 4 | Forschungsexport (ausdrückliche Handlung): Messdateien, Zeitleiste `einheit-v1.json`, ortsfreies Tempo | gebaut 17.10. (§8), in der Auswertung des Trainings und der HRV-Messung |

## 7. Timer an der Übung und Plan-Ablauf (Stufe 3)

> **Stand 8.11.2026:** Der Plan-Ablauf ist im **Workout** aufgegangen (`docs/plan_workout.md`,
> `docs/plan_uhren.md` §4.7); die Uhren eines Plans stehen im Uhrenplan (§4.6). Der Abschnitt
> im Übungsformular heißt „Uhr“. Die Absätze unten beschreiben den Stand vom Oktober.

Ben, 17.10.2026: „Grundsätzlich sollte man dem Plan auch einen Timer geben können oder der
einzelnen Übung“ — und: „Aus dem Text heraus weiß die App nicht, was Übungszeit ist.“

- **Profile** (`core/timer.py`): Ein Profil kann eine **Folge** sein — Teile mit eigenen
  Runden (Vorbereitung 1 ×, Halten und Pause 3 ×, Cooldown 1 ×). Je Abschnitt **„zählt“**
  (Vorgabe: alles zählt, die App rät nicht aus dem Namen). `TimerLauf.abbrechen` hält an
  und markiert (kein Eintrag), `fertig_machen` („Fertig“) beendet mit der gelaufenen Zeit.
- **Wo der Timer hängt** (Migration 020, `core/uebung_timer.py`): Profile an der Übung
  (Paketfeld `timer`; ohne eigene gilt eine Timer-Regel im `limit_spec` als Einzeltimer),
  „Timer für alle Übungen“ am Plan, die Wahl der Planübung (`TimerWahl`: Profil der Übung
  oder eigene Kopie, gemerktes Zeitfeld, „Zeit eintragen“). **Vorrang:** Planübung > Plan >
  erstes Profil der Übung > keiner.
- **Übungslauf** (`ui/uebung_lauf.py`, `devices/einheit.UebungBaustein`): Die Uhr neben dem
  i öffnet den Timer der Übung; er läuft als Einheit aus Übung und Timer (eine laufende HRV
  bekommt Marken). Endet er, wird eingetragen — aus der Zeitleiste
  (`core/timer_eintrag.py`): Haltezeit je zählendem Abschnitt oder die Summe als Zeit
  gesamt; Pausen des Timers zählen nicht, unter `MIN_MARKE_S` fällt ein Abschnitt weg.
  Der Eintrag bekommt Anfang und Ende, die Zeitleiste `person/eintrag`. Abgebrochen:
  nichts — „Läufe heute“ bietet „Eintragen“ an (`lauf_eintragen`).
- **Zähllauf** (Ben, 4.11.2026, `docs/plan_beschleunigung.md` §4.3; `ui/uebung_lauf.py`
  `zaehlen_starten`): „Wdh. zählen“ startet eine Einheit aus Übung und Zählen
  (`devices/zaehlen.ZaehlBaustein`), dazu die HRV, die schon aufnimmt; sie endet mit dem
  Zählen (`ende_mit_zaehlen`). **Uhr und Zählen derselben Übung teilen eine Einheit:** wer
  zweit startet, tritt bei — die Uhr bringt dabei ihre Wahl mit
  (`UebungBaustein.kontext_setzen`), und die Einheit endet dann mit dem Timer. Ein Zähllauf
  ohne Uhr macht für alles andere Platz wie eine reine Messung (`ui.einheit.platz_machen`):
  das Zählen endet mit `andere_uebung`, die Meldung „Kniebeuge · 12 Wdh. nicht eingetragen“
  hält `ui.einheit.ZaehlMeldung`; eine laufende Uhr wird nie still beendet. Eingetragen wird
  am Ende in **einen** Eintrag (Zeit und Wiederholungen), `person/eintrag` je Teil mit
  `teil` (`uhr`, `zaehlen`) — so nie doppelt; „abgehakt“ trägt die Wiederholungen sofort ein
  (`zaehlen_beenden`, über `Einheitslauf.nachtragen`) — dort, wo abgehakt wurde: Übung und
  Zählen nehmen dann Plan und Planübung des Abhakens an (`kontext_setzen`, ``ort``). Bricht die
  Uhr ab, ist der ganze Lauf abgebrochen; „Läufe heute“ trägt später nach, was fehlt. Wird das
  Gerät getrennt (`Messlauf.trennen` nimmt die Anforderung zurück), endet das Zählen mit dem
  nächsten Takt als `abbruch`. Endet es so oder nach 60 s ohne Bewegung von selbst, sagt es
  dieselbe `ZaehlMeldung` mit Grund („… — 60 s ohne Bewegung“, `_von_selbst_melden`). In einer Planübung zählt der Sensor nur, wenn sie ein Wiederholungsfeld
  anbietet (P79: keiner = nur abhaken), und nur in dieses.
- **Plan-Ablauf** (`core/plan_durchlauf.py`, `devices/plan_ablauf.py`, `ui/plan_ablauf.py`):
  aus dem Timer des Plans („Ablauf öffnen“). Übung für Übung mit ihrem Timer (auf derselben
  Achse: ein `TimerBaustein` je Übung mit Bezug t0), ohne Timer zum Abhaken; danach Pause
  bis „Weiter“ (`plan/pause`) oder automatisch weiter, wie am Plan eingestellt;
  `plan/ende` beendet die Einheit (`ende_mit_plan`). Jede Übung wird eingetragen, **sobald
  sie endet** (`Einheitslauf.nachtragen` schreibt `person/eintrag`). Laufleiste, ⏸ und Töne
  folgen dem Timer der laufenden Übung (`Einheitslauf.timer`).
  Ben, 18.10.2026: Vorher ist abgehakt, was heute schon gemacht ist — es kommt nicht dran
  (`bereitstellen(ohne=…)`, auf Wunsch wieder mitnehmen), ▶ beginnt bei einer Übung
  (`erste`), ist alles abgehakt, heißt der Knopf „Noch einmal“. Nach einer Übung ohne Timer
  kommt die Pause nur, wenn `plan.pause_no_timer` (Migration 021). Eine wartende Übung lässt
  sich jederzeit wählen (`PlanAblaufBaustein.waehlen`): die laufende endet mit
  `plan/uebung_ende` Grund **„gewechselt“** (kein Eintrag, sie bleibt offen; ein laufender
  Countdown fragt vorher), weiter geht es mit der ersten offenen Übung in der Reihenfolge des
  Plans (`naechster`). Ohne Timer läuft die Uhr der Übung vorwärts (`seit_s`).
- **Übungsformular** (Ben, 17.10.2026): Abschnitt „Timer“ mit den Profilen der Übung —
  Reihenfolge (das erste ist die Vorgabe), entfernen, „Timer hinzufügen“ (neu oder eine
  Kopie aus der Bibliothek) gehören zum Formular; der Stift öffnet den Editor (Teile,
  „zählt“) über dem Formular (`…/bearbeiten/timer/profil/<Profil>`), vorher speichert
  das Formular. Ohne eigenes Profil nennt es die Timer-Regel der Übung.
- **„vom Timer“** (Skizze 12): Unter „Heute geleistet“ steht bei einem Eintrag vom Timer
  „vom Timer, 10:07“, auf der Seite „Leistungen“ Anfang und Ende des Laufs — erkannt an
  `person/eintrag` in der Zeitleiste (`EinheitRepo.eintraege_vom_timer`); ein Training
  mit Ende allein zählt nicht.
- **Kurse** zählen Timer-Einträge wie alle anderen (Bedingungen `summe`, `tage`) — nie
  Messwerte.

**Stoppuhr und „Zählt als“ (18.10.2026):** Die Uhr der Übung kann auch die Stoppuhr sein — ein eingebautes Profil, das vorwärts zählt (`core.timer.stoppuhr`, `TimerLauf.vorwaerts`). Uhr an/aus und „Zählt als“ (Haltezeit oder Zeit; ohne Haltezeit immer Zeit) stehen an Übung und Planübung; Timer tragen ihre Zeit auch ohne den Parameter ein, im Plan-Ablauf auch Übungen ohne Timer, wenn die Uhr an ist. Marken einer Übung nennen sie alle (`in_uebung`), mit `soll_s` und `profil`. Alles in `docs/plan_stoppuhr.md`.

## 8. Forschungsexport (Stufe 4, `einheit-v1`)

Für die Auswertung außerhalb der App (hrv-research: DFA α1 gegen RMSSD je Belastung, Tempo
aus GPS, welche Übung wann). **Ausdrückliche Handlung** wie „GPX exportieren“: in der
Auswertung eines Trainings oder einer HRV-Messung, die zu einer Einheit gehört, das Symbol
„Für die Auswertung exportieren (ohne Ort)“; ein Dialog sagt, was hineingeht (lief die
Messung über mehrere Einheiten, wählt man eine), dann das Teilen-Menü
(`ui/components/forschung.py`, `ui/training.forschung_export`, `core/forschung.py`).

**Das ZIP** (`einheit_<JJJJ-MM-TT_HHMM>.zip`):

| Pfad | Inhalt |
|---|---|
| `einheit-v1.json` | Kopf, Teile, Zeitleiste, Tempo (unten) |
| `Messungen/<Gerät>/sensor_….json` | jede Messdatei der Einheit **byte-genau**, mit Beiwerk (`_analyzed.json` mit den Korrekturen, `_diagnose.txt`, …) — wie der Messungs-Export (`core/hrv_export.zugehoerige_dateien`) |

**`einheit-v1.json`:**

| Feld | Bedeutung |
|---|---|
| `format` | `"einheit-v1"` |
| `app` | `"trainingsapp 0.2.1 (Build 139)"` |
| `einheit` | `id`, `titel`, `start_utc` (= `t_s` 0, ISO 8601), `ende_utc` (`null`: abgebrochen und nicht geschlossen) |
| `teile[]` | je Beteiligung `art` (`hrv`, `gps`, `timer`, `plan`, `zaehlen`), `rolle`, `versatz_s` (Zeit des Teils + `versatz_s` = `t_s`; HRV: `t_wall_s` der Messdatei; GPS: UTC-Sekunden der Ortung), `von_s`, `bis_s`, `daten`; HRV dazu `datei` = Pfad im ZIP (`null`: Messung lief beim Export noch) |
| `ereignisse[]` | die Zeitleiste in ihrer Folge: `nr` (ab 1), `t_s`, `quelle`, `art`, `text`, `daten` (§4, nur `DATEN_SCHLUESSEL`) |
| `tempo` | `schritt_s` (5), `einheit` (`"m/s"`), `reihe`: `[[t_s, m/s oder null], …]` je Fenster ab `t_s` = 0 — Mittel des Doppler-Tempos, ohne Doppler Weg je Zeit zwischen den Ortungen; Ortungen über 30 m Genauigkeit zählen nicht; `null` = keine Ortung (Tunnel) |

Einen Herzschlag auf die Achse: `t_s` = `t_wall_s` + `versatz_s` des HRV-Teils; eine Marke
der Messdatei (`marke.einheit`, §4) nennt ihre Einheit.

**Ortsfrei** (`docs/plan_gps.md` §0): keine Koordinate, keine Richtung, nicht die Strecke.
**Seit 26.10.2026** (Ben, P80: „das ist der wichtige Teil“) liegt dazu die **Rohspur ohne
Ort** unter `Bewegung/<Name der Streckendatei>` im ZIP (`spur-ohne-ort-v1`,
`docs/kompatibilitaet.md` §13: jede Ortung mit Abstand zum vorigen Fix, Tempo, Höhe und
Genauigkeit roh), und die GPS-Beteiligung in `teile[]` nennt sie (`datei` — Feld kommt
additiv hinzu, Format bleibt `einheit-v1`); die 5-s-Reihe `tempo` bleibt als Komfort.
Anwendungsfall: ein Lauf mit Dehnübungen zwischendurch — die Zeitleiste sagt, wann die
Dehnung begann und endete, die Rohspur über `versatz_s`, wie schnell man danach war, die
Messdatei, was das Herz dabei tat. Ein Test prüft das ZIP und rechnet genau das nach
(`tests/test_ausdauer.py::test_forschungsexport_ohne_ort`).

## 9. Leisten und Reiter „Einheit“ (Skizzen 16–19)

Ben, 17.10.2026: „Wenn mehrere Dinge abgelegt werden, nimmt das schnell viel Platz ein …
der halbe Screen ist mit den bereitgestellten Dingen belegt.“ Entschieden: **Variante B** —
ausführlich steht die Einheit nur noch auf „Heute“, überall sonst eine Zeile
(`ui/components/startleiste.py`).

| Zustand | „Heute“, Reiter „Einheit“ | „Heute“, Reiter „Heute“ | jede andere Seite |
|---|---|---|---|
| nichts läuft | — (kein Reiter) | der Tag | — |
| nur außerhalb (§ 9.1) | je Bereich eine **Karte** | **Laufleiste** der Bereiche über dem Tag (Tag vorn) | **Laufleiste** der Bereiche |
| bereitgestellt | **Startkarte**: die Teile mit Stand, Marke und ✕, „Leeren“, „Wenn der Timer fertig ist“, Countdown, „Alle starten“ — darunter die Karten von außerhalb | der Tag (läuft außerhalb etwas: dessen Laufleiste) | **Infoleiste**, darunter „Läuft außerdem: …“ |
| Countdown, läuft | **Übersicht**, darunter die Karten von außerhalb | **Laufleiste** über dem Tag | **Laufleiste**, außerhalb Laufendes in ihrer zweiten Zeile |

- **Infoleiste** (eine Zeile): die Teile als Symbole (der nicht bereite mit Rand), „2 von 3
  bereit“ bzw. „Alles bereit“, darunter der Stand des langsamsten Teils („GPS sucht
  Empfang … 24 m“), ein Fehler rot, sonst was startet. ▶ = „Alle starten“ mit der
  Countdown-Einstellung, grau, bis alles bereit ist („Trotzdem starten“ nur in der
  Startkarte). Antippen öffnet „Heute“ im Reiter „Einheit“ — ebenso die Laufleiste.
- **Reiter** „Einheit · 3“ mit Punkt (orange: es bereitet noch etwas vor, grün: bereit), im
  Lauf „Einheit läuft“ mit rotem Punkt.
- **Reiterregel** (`ui.einheit.heute_reiter`): Erscheint eine Einheit oder beginnt sie,
  öffnet „Heute“ auf „Einheit“; wer auf den Tag wechselt, bleibt dort bis zur nächsten
  Änderung; endet sie, verschwindet der Reiter.
- **Übersicht:** Kopf mit Name, Startzeit („seit 15:31“), Laufzeit, ⏸ ⏹; der Timer mit
  Abschnitt, Runde, Restzeit und Fortschrittsleiste; „Wenn der Timer fertig ist – auch
  jetzt noch änderbar“, solange er läuft; je Teil ein Live-Wert (HRV „seit 54:29 · HF 158“,
  Training „2,10 km · 4:41 /km“, Plan-Ablauf „Übung 2 von 5“); „Intervalle (vom Timer)“,
  sobald Strecke oder Herz dazukommen — dieselbe Rechnung wie in der Ausdaueransicht
  (`ui/components/tabellen.live_tabellen`).
- **Fortschrittsleiste** (A17; `TimerLauf.fortschritt`, `ui/components/fortschritt.py`):
  je Abschnitt der ausgerollten Folge (Teile × Runden × Abschnitte) ein Stück, Breite nach
  Dauer, Farbe nach Name wie in der Messung (`hrv_core.ausschnitte.FARBEN`, gleicher Name —
  gleiche Farbe); fertige voll, das laufende anteilig, kommende blass. Darunter „Belastung
  2:24 / 4:00 · danach Pause 3:00“ und „11:24 von 28:00“; bei nur einem Abschnitt nur
  rechts.
- **Ende im Lauf ändern:** `Einheitslauf.ende_mit_timer` und `am_ende_stoppen` wirken erst
  am Ende des Timers bzw. der Einheit und dürfen bis dahin wechseln (Ben: „Das soll
  nachträglich auch deaktiviert werden können“). In der Übersicht die beiden Haken; in der
  Messung mit Dauer oder Ablauf (nur HRV und Timer) in der Statuskarte „Wenn die 5 min um
  sind – auch jetzt noch änderbar: Messung beenden | Weiterlaufen“ (`core.timer.ende_frage`).
  Ist der Timer durch, verschwindet die Wahl.
- **Zähl-Dienst** (Ben, 4.11.2026, `docs/plan_beschleunigung.md` §4.2, P119): Das Zählen ist
  ein eigener Teil neben HRV, Timer und GPS — Symbol `SENSORS`, kurz „Zählen“, als Zeile
  „Zählen · Kniebeuge“ mit dem Stand „Kniebeuge · 12“ (`ZaehlBaustein.status`; vorher
  „Sensor startet …“ bzw. „…“, im Timer „Pause“). Es steht nie bereit, sondern beginnt mit
  dem Tipp auf „Wdh. zählen“. In der Laufleiste unten „Zählen · Kniebeuge · 12“
  (`ui.einheit._teile_text`), oben ohne Uhr die Zahl neben der Laufzeit, ebenso in der
  Benachrichtigung (`laufzeilen`); der Titel der Einheit ist der Name der Übung. Antippen
  führt zur Zählzeile zurück (`teil_route`: `/plan/<id>` bzw. `/training/<übung>`), nicht in
  den Timer; im Plan beginnt die Liste bei der Übung (`ziel_merken` setzt `plan_ziel`). Die Zahl mit ±1 zieht `components/zaehl_stand.nachziehen` nach, ohne Knöpfe neu
  zu bauen (die Tipps gingen sonst verloren).
- Alles frischt sich im Sekundentakt der Einheit auf (`ui.einheit.melden`) und baut Knöpfe
  nur neu, wenn sich an ihnen etwas ändert; Verdecktes (anderer Reiter, eine Seite darüber)
  frischt nicht auf. Nach einem Wechsel der Navigationsleiste ohne Neuaufbau zeigt
  `leiste_auffrischen` die passende Leiste.

### 9.1 Was außerhalb einer Einheit läuft (Ben, 22.10.2026)

Ben: „Wenn eine Messung läuft, dann ein Timer startet und endet, wird Messung als laufender
Betrieb angezeigt. Man kann diese wegklicken in Einheit, dann läuft sie weiter, aber wird
nicht mehr angezeigt. Sorge dafür, dass der Betrieb der Bereiche (Messung, …) unabhängig ist,
wenn etwas läuft soll das aber angezeigt sein. In der Android Benachrichtigung klappt es
schon, aber auch in der App oben in der Statuszeile und in Einheit. Die laufende Einheit soll
alles erfassen, es gibt Timer - Messung - GPS.“

Leisten und Reiter zeigten nur, was **in** der Einheit steckte. Was daneben weiterlief, stand
nur in der Benachrichtigung: die Aufnahme nach ✕ oder „Leeren“ in der Startkarte, ein Timer,
der neben einer bereitgestellten Einheit für sich startete, der verbundene Gurt nach „Einheit
beenden“ (die Aufnahme ist gespeichert, die Verbindung steht). Jetzt:

- `ui.einheit.ausserhalb` sammelt die **Bereiche** Timer · Messung · GPS, die laufen, ohne in
  der aktuellen Einheit zu stecken — aus denselben Quellen wie die Benachrichtigung
  (`ui.laufend`): ein Timer für sich (auch angehalten), eine Aufnahme (auch während sie neu
  verbindet), ein verbundener Gurt ohne Aufnahme (blass: „nur verbunden“), der GPS-Test.
  Ein Training läuft immer als Einheit.
- Leiste, Reiter „Einheit“ und Reitertitel zeigen sie mit (Tabelle oben); ein Tipp auf eine
  Karte führt dorthin, wo man den Bereich bedient (Timer, Reiter „Messung“, GPS-Test), ein
  Timer hat dort und in der Leiste ⏸/▶. Läuft nur etwas außerhalb, bleibt auf „Heute“ der
  Tag vorn — die Laufleiste darüber zeigt es, ein Tipp öffnet „Einheit“.
- `ui.einheit.anzeige_takt` (jede Sekunde, alle Plattformen) zählt die Bereiche mit und
  zeichnet neu, wenn etwas erscheint oder verschwindet, das der letzte Aufbau nicht zeigte
  (`AppState.laufend_gezeigt`) — erst nach zwei gleichen Takten, damit ein Gurt, der kurz
  abreißt, nichts neu baut.
- „Leeren“ und das letzte ✕: Läuft eine Aufnahme, die schon vorher lief, steht sie wieder als
  eigene Einheit da (`_messung_weiter_zeigen`, wie nach dem Ende einer Einheit).
- ⏹ hält den Timer der Einheit an; mit dem Ende der Einheit ist er vorbei
  (`state.timer` wird geräumt) — vorher stand er danach „angehalten“ für sich in
  Benachrichtigung und Leiste, und der Dienst „timer“ sprang an.
- Endet eine Einheit, während schon die nächste läuft (`platz_machen`), setzt sie den
  Dienstzweck „einheit“ der neuen wieder (Zwecke sind Namen, kein Zähler je Einheit).

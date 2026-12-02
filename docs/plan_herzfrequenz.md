# Plan: Herzfrequenz — zwei Sichten, Profil mit Herkunft, Bereiche (Ben, 29.10.2026)

Ben: „Wir brauchen ein Upgrade der trainingsapp hinsichtlich der Messung. HRV ist
wissenschaftlich noch nicht ausgereift, HF-basiertes Training ist weit verbreiteter. … In
der Aufzeichnung zwei Reiter Heart Rate und HRV, HR Standard, HRV als Standard einstellbar
… Ruhe-HF bestimmen (selbst eintragen, aus den Aufzeichnungen, aktive Messung) … HFmax
(Formel, Hunt am genauesten, aus Belastungstests) … HRR-Grenzen, HRR30/60 … kontinuierlich
oder nur für die Übung messen — wie lässt sich das am besten lösen.“

Konzept und Entscheidungen liegen im privaten Forschungsrepo hrv-research
(`docs/KONZEPT_HF_TRAINING.md` vom 22.10., `docs/KONZEPT_HF_APP.md` vom 28./29.10.,
`docs/ENTSCHEIDUNGEN.md` 10–18); die Rechnung in hrv-core `herzfrequenz.py`
(`docs/hrv_algorithmen.md`, Kapitel „Herzfrequenz“). Hier steht, was die App daraus baut.
Rechtsrahmen: `docs/recht/00_zweckbestimmung.md` — **anzeigen ja, bewerten nein.**

Leitsatz: **Die HF ist der Träger, nicht das Urteil.** Die App rechnet aus Werten, die die
Person kennt und bestätigt hat (Ruhe-HF, HFmax, Grenzen), und zeigt, was war. Bereiche sind
ihre Werte wie ein Timer: „Bereich 1…n“ oder eigene Namen, Stufen **einer** Farbe, kein
Ampelrot, kein „zu hoch“, kein Rat. Eine Formel setzt nie stillschweigend — sie steht als
Startwert mit „geschätzt ± 11“ dabei.

## 1. Stufe 1 — gebaut am 29.10.2026 (Version 0.3.31)

### 1.1 Zwei Sichten auf einen Messlauf (Entscheidung 10)

In der Live-Hauptkarte (`ui/views/messung.py`, `_live_teil`) steht oben der Umschalter
`[ Herzfrequenz | HRV ]` (`components/hf_sicht.sicht_wahl`). Es läuft **ein** `Messlauf`;
die Sicht ändert nur, was gerechnet und gezeigt wird. Vorgabe Herzfrequenz
(`HrvEinstellungen.standard_sicht`), die zuletzt gewählte wird gemerkt
(`sicht_merken`, Schlüssel `hrv_sicht`); reine Pulsgeber (`nur_puls`) öffnen immer die
Herzfrequenz, HRV ist dort ausgegraut.

**Herzfrequenz-Sicht** (von oben): große Zahl aus RR im 5-s-Mittel (bpm-Rückfall), daneben
% der Reserve und der Bereich; die **Skala** Ruhe-HF … HFmax mit den Bereichen als Stufen,
dem Unsicherheitsband je Grenze und dem Zeiger; **Zeit je Bereich** für den Bezug
Aufnahme · Abschnitt · 5 min (Entscheidung 15, „Fenster = Abschnitt“) mit Shortlink ⚙ zu
Einstellungen → Herzfrequenz; **Erholung**: „Belastung endet jetzt“ setzt t0 und eine Notiz
mit Marke `person/erholung` (`kontext`, `haltung` — Pflichtfelder, Entscheidung 14), dann
HF am Ende und HRR30/60/120, darunter die früheren Erholungen der Aufnahme. Die Hauptkurve
ist die HF-Kurve mit den Grenzen als gestrichelten Linien; Kacheln: Herzfrequenz, Reserve,
Zeit im Bereich, Ø, Gipfel (5-s-Mittel), Ø Reserve, TRIMP — je mit dem Bezug in der
Beschriftung. Die HRV-Analyse unter der Kurve bleibt im Baum, nur unsichtbar.

**HRV-Sicht**: die bisherige Hauptkarte unverändert.

Die Akkumulatoren (`core/hf_training.py`: `HfAkkumulator`, `LiveHf`) rechnen
**inkrementell** aus den Schlägen der Aufnahme je Sekunde (RR vor Geräte-HF derselben
Sekunde, wie `hf_reihe`), für Aufnahme und laufenden Abschnitt; sie liegen in `AppState`
(`live_hf`, Schlüssel aus Profil, Ruhe, HFmax, Grenzen) und überleben den Neuaufbau der
Ansicht. „5 min“ rechnet aus dem Live-Puffer mit `hrv_core.herzfrequenz`. Live ist das
eine Näherung ohne Artefaktkorrektur; die Auswertung rechnet nach dem Speichern auf der
Datei nach (Stufe 2).

### 1.2 Profil mit Herkunft und Wertehierarchie (Entscheidungen 11–13)

Tabelle `profil_wert` (Migration 034, `core/hf_profil.py`, `data/hf_profil.py`): je
Zeile Größe (`ruhe_hf`, `hf_max`, `hf_vt1`, `hf_vt2`), Wert, **Quelle**, Datum,
Unsicherheit, Gerät, Messung, Herkunftsliste (`herkunft_json`: woraus eine Automatik den
Wert nahm), `fest`. **Unveränderlich** wie `session_entry`: Korrektur und Festsetzen sind
neue Zeilen mit `replaces_id`; „Rückgängig“ löscht nur die neue Zeile.

Welcher Eintrag gilt, entscheidet `hrv_core.herzfrequenz.geltender_wert` (Ben: „die
genauere Variante schlägt die ungenauere … was da ist, ist verlässlicher als
Bauchgefühl“): festgesetzt › genaueste Quelle mit gültigem Eintrag, dort der jüngste ›
sonst der jüngste überhaupt. Ruhe-HF: Nacht › Morgenmessung 10 min › 5 min › Eintrag ›
Tagesminimum › Tagesfeld „Ruhepuls“. HFmax: Spiroergometrie › Ergometrie › Feld-Maximaltest
› Feldmaximum › Eintrag › **Formel als Startwert** (Nes/HUNT 211 − 0,64·Alter, Frauen
Gulati, Tanaka wählbar; ohne Jahrgang keine Formel). `HfProfil` (`core/hf_profil.py`)
bündelt die geltenden Werte, %HRR und `vollstaendig`.

`subject.geschlecht` (w/m/d, Migration 034) und der Jahrgang werden unter Einstellungen →
Herzfrequenz eingetragen — nur für Formel und TRIMP-Gewichte; „d“ und „keine Angabe“
rechnen wie Männer, mit Hinweis.

### 1.3 Bereiche (Entscheidung 13, Ben: „alle vier, einstellbar“)

`core/hf_einstellungen.py`, **je Profil** (`app_setting` `hf_einstellungen:<profil-id>`):
Modell `auto` (drei Bereiche, sobald eine eigene Schwelle aus Talk-Test oder Labor vorliegt,
sonst zehn Cluster), `drei` (Schwellen aus dem Profil, sonst 42 / 77 % HRR), `acsm`
(30 / 40 / 60 / 90 %, Leitlinienbegriffe), `cluster`, `eigen` (bis 8 Grenzen in bpm oder
% der Reserve, eigene Namen). `bereiche_fuer(profil, einstellungen)` rechnet die Grenzen
in bpm mit Unsicherheitsband (Quellfehler + anteiliger HFmax-Fehler); ohne vollständiges
Profil gibt es keine Bereiche, die Sicht sagt dann „Ruhe-HF und HFmax eintragen“.

### 1.4 Einstellungen → Herzfrequenz (`/einstellungen/herzfrequenz`)

Karten: Profil (Jahrgang, Geschlecht, Formel-Startwert) · Ruhe-HF · HFmax · Schwelle 1 ·
Schwelle 2 (je: geltender Wert mit Quelle, Datum, ±; Verlauf mit Festsetzen/Lösen und
Entfernen; Formular Wert · Datum · Herkunft · Notiz; bei den Schwellen die Milani-Schätzung
als Hinweis, wenn eine gemessene HFmax vorliegt) · Bereiche (Modell, Vorschau mit Band,
eigene Grenzen, Formelwahl; „i“: Welcher Wert gilt?) · Sicht (Vorgabe, merken) · Nicht
mitgerechnet. Zeile „Herzfrequenz“ unter Einstellungen → Messung und Werkzeuge.

### 1.5 Feste Tagesfelder und Rechen-Ausnahmen (Ben, Fragen 1 und 5)

Die Standardfelder sind **fest** (`day_field.fest`): Anstrengung (sRPE, Skala 0–10,
Tageswert Höchster), Blutdruck, Gewicht, Ruhepuls (Messwert bpm, Tageswert Niedrigster),
Störung (Ja/Nein mit Varianten Infekt, Alkohol, Hitze, Reise, wenig Schlaf) — nicht
löschbar (`TagesfeldRepo.loeschen` wirft, langes Drücken sagt es), nur ausschaltbar, bei
jedem Profil angelegt (ausgeschaltet). Bisher gelöschte Standardfelder kommen durch die
Migration ausgeschaltet zurück. Die Kopplung (Morgenmessung → Vorschlag ins Feld
„Ruhepuls“, Eintrag im Feld → Profil mit Quelle `tagesfeld`, sRPE nach der Einheit) kommt in
Stufe 2.

Tabelle `rechen_ausnahme` (`RechenAusnahmeRepo`): Tag, Einheit, Messung oder Strecke, die
„nicht mitgerechnet“ wird (Baseline, Median, Feldmaximum). Datenlage und Liste in den
Einstellungen sind da; das lange Drücken am Tag und an der Einheit kommt mit den ersten
Automatiken (Stufe 2/3).

### 1.6 Sonstiges

- Unterreiter unter Aufzeichnungen heißt **„Messungen“** (dort liegen auch reine
  HF-Aufnahmen; Frage 7).
- `core/einheit.py`: Art `erholung` und Datenschlüssel `kontext`/`haltung` in der Zeitleiste;
  hrv-core `MARKE_FELDER` um beide erweitert (Vertrag §4).
- Hilfe-Thema „herzfrequenz“ (`components/hilfe.py`), Info-Text der Sicht
  (`hf_sicht.HF_INFO`).
- hrv-core 0.4.0 (Arbeitskopie): Modul `herzfrequenz`, `Recording.dauer_s` fällt bei reinen
  Pulsgebern auf die Wanduhr zurück (Befund B2), `bpm_only`-Fixture mit Golden. Kein Sprung
  der `ALGO_VERSION` (keine bestehende Zahl ändert sich). `hrv-core.ref` wird angehoben,
  sobald der Stand auf `origin/main` liegt.

## 2. Stufe 2 — gebaut am 29.10.2026

- **Auswertung `/messung/<id>`** (`components/hf_auswertung_sicht.py`, Kontext aus
  `views/messung_detail.py`): derselbe Umschalter; dahinter Kacheln der Aufnahme (Ø, Gipfel als
  5-s-Mittel, Minimum, gültige Zeit, Ø Reserve, TRIMP, HF je Tempo), die HF-Kurve mit Grenzen
  und Abschnittsbändern, Zeit je Bereich, **Abschnittstabelle** (Ø, Gipfel, Ø Reserve, HRR60 am
  Ende, wenn die HF danach fällt; Drift ab 20 min; Entkopplung mit Strecke), Erholungen aus den
  Marken, **Vorschläge fürs Profil** (Ruhe-HF einer 4–20-min-Messung als tiefstes 30-s-Mittel →
  Profil oder Tagesfeld „Ruhepuls“; HFmax als höchstes 30-s-Mittel mit Plateau; Talk-Test-HF →
  Schwelle 1; Nacht-HF eines Abschnitts „Schlaf“), **vorgeschlagene Abschnitte** aus der HF
  (Belastung, Ruhe, Schlaf) mit „Übernehmen“ (Notizpaar + Sidecar wie „+ Abschnitt“),
  Tagesprofil ab 16 h, sRPE-Zeile, „Diese Messung nicht mitrechnen“.
- **Rechnung** `core/hf_auswertung.py` (`auswerten`, Wanduhr; `achse_zu_wand` für Abschnitte),
  **Cache** `hf_cache` (Migration 035, `data/hf_cache.py`) mit `algo_version` und
  `profil_stand`: alte Aufnahmen behalten ihr damaliges Profil; „Mit heutigem Profil
  nachrechnen“ zeigt neu, „Speichern“ fragt (Frage 4).
- **Talk-Test live**: Knopf „Sprechen wird schwer“ in der HF-Sicht setzt die Marke
  `person/talk`; die Auswertung bietet die HF der 30 s davor als Schwelle 1 an.
- **Tests im Paket Standard** (trainingsapp-inhalte `pakete/standard.toml` Version 3 und die
  Seed-Kopie): „Ruhe-HF morgens (10 min)“, „Submaximaltest“ (Stufen 6/6/3 min + 1 min Stehen),
  „Talk-Test (Steigerung)“ (6 × 3 min), „Feld-Maximaltest“ (10 min Einlaufen, 3 × 3 min,
  1 min Alles, 1 min Stehen; Hinweis in der Beschreibung — ein Feld für Pflichthinweise gibt es
  im Paketformat nicht).
- **sRPE** (`components/srpe.py`): Zeile mit den Stufen 0–10 nach einem Plan-Ablauf
  (`plan_ablauf.danach`) und in der HF-Sicht der Auswertung; schreibt ins feste Tagesfeld
  „Anstrengung (sRPE)“. Kein Dialog.
- **Tagesfeld „Ruhepuls“ → Profil**: Einträge der letzten 14 Tage zählen als Quelle
  `tagesfeld` (Rang zuletzt), ohne gespeichert zu werden (`core/hf_profil.tagesfeld_eintraege`).
- **„Nicht mitrechnen“**: im Zielblatt der Messungs- und Streckenliste (langes Drücken), im
  ⋮-Menü der Tagesansicht und als Schalter in der HF-Sicht der Auswertung.

## 3. Stufen 3 und 4 — gebaut am 29.10.2026

- **Verlauf → Herzfrequenz** `/verlauf/herzfrequenz` (`views/verlauf_herzfrequenz.py`, Link
  unter Einstellungen → Herzfrequenz): Ruhe-/Nacht-HF je Quelle als Punkte mit Baseline
  (Median der letzten 7, Band ± 1 SD gestrichelt; ausgenommene Tage zählen nicht),
  **Wochenlast** (Σ TRIMP, Σ sRPE-Last, Minuten, Monotonie, Strain nach Foster — Zahlen),
  **Tests** (Submaximaltest: HRR60 nach „Stufe 3“ und Ø „Stufe 2“; Talk-Test; Feld-Maximaltest:
  HFmax-Kandidat), „Alle nachrechnen“ für Aufnahmen ohne Cache. Rechnung `core/hf_verlauf.py`.
- **Nacht-HF**: ein Abschnitt „Schlaf…“/„Nacht…“ (auch aus dem HF-Vorschlag) liefert das
  tiefste 2-h-Mittel; **ohne Abschnitt** zählt das Nachtfenster 20–10 Uhr der Aufnahme, sobald
  dort ≥ 4 h Daten liegen (Ben 30.10.: „aus einer Nachtaufnahme von 21 bis 6 den niedrigsten
  Puls“ — der Schlaf-Vorschlag verlangte 4 h am Stück unter Tagesminimum + 10, was echte Nächte
  selten liefern). Übernommen wird sie als Ruhe-HF mit Quelle `nacht` (Rang 1 nach
  Festsetzung); das Übernehmen ist die Bestätigung der Schlafzeit nach INTERLIVE.
  `AUSWERTUNG_VERSION` (`core/hf_auswertung.py`) macht alte Caches veraltet.
- **Kacheln**: Gruppe „Herzfrequenz“ (Reserve, Bereich, Zeit im Bereich, TRIMP) auch in der
  HRV-Sicht (`components/kacheln.py`, Bezug Aufnahme bzw. 5 min).
- **Uhr**: Seite „Bereich“ (Name des Bereichs, % der Reserve, HF) in `core/uhr_seiten.py`,
  gerechnet im 5-s-Takt (`ui/geraete/flet_medien_kanal.py`); unter Einstellungen → HRV-Messung
  → Uhr am Handgelenk ankreuzbar (bestehende Auswahl bleibt, wie sie ist).
- **Forschungsexport**: je Aufnahme `…_hf.json` (`hf-auswertung-v1`: Profilstand, Werte,
  Abschnitte, Erholungen, Kandidaten) aus dem Cache (`ui/training._forschung_teile`).

Offen (bewusst, Fragen 11/`hf_spec`): Behandlungs-Dreiteilung in solo, HF-Vorbelegung je
Übung. Frage 1b (Signalton) ist seit dem 30.10.2026 gebaut (unten). Dazu P93–P95
(`docs/offene_fragen.md`).

### 3.1 Nachträge (Ben, 30.10.2026)

- **Herkunft leserlich** unter jedem Verlaufseintrag im Profil (`herkunft_text`): „Messung
  29.10.2026 21:03 · Polar H10 · Fenster 02:14–04:14 · Abschnitt „Schlafen“ · Artefakte 1,2 %“
  statt Kennungen; Knopf „Messung öffnen“. Die Übernahme schreibt den Abschnittsnamen mit.
- **HFmax-Formeln** in der Reihenfolge automatisch – Gulati (Frauen) – Nes (HUNT) – Tanaka (älter).
- **Stichtag** (hrv-core 0.4.1, Entscheidung 19): eine Aufnahme rechnet mit dem jüngsten
  Profilwert bis zu ihrem Tag, nie mit einem späteren; korrigieren durch Löschen oder einen
  neuen Eintrag mit Datum, dann „Mit heutigem Profil nachrechnen“.
- **Breitensätze** der Zeitachse (Einstellungen → HRV-Messung → Kurven): Kurz 1·2·10, Lang
  2·5·15 oder eigene (bis 5, 10 s bis 24 h) — live und in der Aufzeichnung dieselben.
- **Ruhepuls aus dem Tagesfeld** steht im Verlauf der Ruhe-HF-Karte wie ein Eintrag (Quelle
  „Tagesfeld „Ruhepuls““, kein Pin) und lässt sich dort entfernen — das löscht den Tageswert
  (`AppState.hf_eintraege`). Vorher war er geltender Wert ohne Zeile, also „nicht löschbar“.
- **Schwellen aus DFA α1** (Ben: „Schwelle bei EKG ja“; hrv-core 0.5.0, Entscheidung 20):
  `auswerten` rechnet bei RR aus einem EKG-Gurt (Aufnahmen bis 4 h) α1 in gleitenden
  2-min-Fenstern gegen die HF des Fensters und löst die Gerade bei 0,75 (Schwelle 1) und 0,5
  (Schwelle 2). Gültig nur mit ≥ 12 Fenstern im Band, abgedecktem Durchgang, fallender
  Geraden, r² ≥ 0,5 und Artefakten < 5 %; sonst steht der Wert mit Grund da, der Knopf ist
  grau. Übernommen: Quelle `dfa_alpha1` (Rang hinter Labor, vor Talk-Test; 6 bpm; 90 Tage),
  Herkunft „α1 = 0,75 · 30 Fenster · r² 0,91“. `AUSWERTUNG_VERSION` 3; die Fensterreihe
  (`alpha1.reihe`) liegt im Cache und im Forschungsexport. Kurve α1 gegen HF: später.
  **Atemlage** (B2b, 5.11.2026, `docs/plan_beschleunigung.md` §13): die Schwellen gelten nur
  bei spontaner Atmung ab 9/min (`hrv_core.atmung.atemlage`, Rate nach Regel F6 aus der
  Auswertung, sonst Atmung aus RR im Modus des Protokollfelds) — bei langsamer oder getakteter
  Atmung ungültig mit Grund, bei unbekannter Lage wie bisher; `HfAuswertung.atemlage`,
  `AUSWERTUNG_VERSION` 4 (alte Caches werden beim Anzeigen neu gerechnet).
- **Korrekturen vom 30.10. abends (0.3.38):** Knopfsätze Kurz 1·2·10 · Mittel 2·5·15 · Lang
  1·3·6 h · Eigene (Live-Puffer bis 12 h). Die Sichtwahl Herzfrequenz | HRV steht direkt unter
  Gerät und Aufnahme; scrollt sie weg, zeigt der Reiter „Live“ einen Doppelpfeil und die Sicht, in der man ist (⇄ „Live-HRV“; Ben 2.12.2026, vorher die andere Sicht),
  und ein Tipp auf den schon gewählten Reiter wechselt — von GPS oder Aufzeichnungen aus führt
  „Live“ wie bisher zur Live-Ansicht. Die HF-Sicht hat ihr eigenes Blatt „Fenster &
  Darstellung“: Zeitachse, Kurve als Mittel über 1–60 s, Bereiche im Bild oder alle (Achse von
  der untersten bis zur obersten Grenze; gilt auch in der Auswertung), HF-Achse fest, Signal.
- **Signal über einer Grenze** (Frage 1b/P90, Ben: „piepen alle 3–5 Sekunden, wenn man über
  einer bestimmten HF ist … nicht aufdringlich, Holzschale/Tempelklang“): je Profil
  (`HfEinstellungen.alarm_an/alarm_bpm/alarm_klang/alarm_takt_s`), Vorgabe Klangschale (leise,
  `core.klang.SCHALE`), höchstens alle 3/4/5/10 s, solange die HF der letzten 5 s über der
  Grenze liegt — live in beiden Sichten, über den Tondienst des Timers mit dessen Lautstärke
  und Regler. Einstellbar unter Einstellungen → Herzfrequenz → „Signal über einer Grenze“ (mit
  Vorspielen) und im HF-Blatt; die HF-Sicht zeigt „Signal ab 150 bpm · Klangschale“. Rechtlich
  wie ein Timer an einer selbst gesetzten Grenze: keine Bewertung, kein Rat (Stufe B).

### 3.2 Für das Tutorial: wann die App Werte vorschlägt (Ben, 30.10.2026: „Wie oft ok,
schreibe das aber transparent nieder“)

- **Nie beim Üben, nie als Dialog.** Vorschläge stehen nur in der Auswertung einer Aufnahme
  (HF-Sicht, Karte „Vorschläge fürs Profil“) als Zeile mit Knopf; nichts wird von selbst
  gesetzt. Die HRV-Sicht bleibt frei davon (Ben: „sonst wird es zuviel“).
- **Ruhe-HF:** nach jeder Aufnahme von 4–20 min (tiefstes 30-s-Mittel, Quelle Morgenmessung
  5 bzw. 10 min, Artefakte < 5 %). **Nacht-HF:** nach jeder Aufnahme mit ≥ 4 h zwischen 20 und
  10 Uhr, oder aus einem Abschnitt „Schlaf…“. **HFmax:** höchstes 30-s-Mittel mit Plateau.
  **Schwellen:** Talk-Test-Marke; α1-Rampe (EKG-Gurt).
- **Gültigkeit:** Messwerte der Ruhe-HF 14 Tage, Tagesfeld 14 Tage, Eintrag 90 Tage, Talk-Test
  und α1 90 Tage, Labor und Feldmaximum ein Jahr, Formel unbegrenzt. Abgelaufen heißt: die App
  rechnet mit dem letzten Wert bis zum Stichtag weiter und zeigt sein Datum; ein späterer Wert
  gilt nie rückwirkend (Entscheidung 19).
- **Verschiebungen** (Infekt, Urlaub, Pause) sieht man im Verlauf → Herzfrequenz an der
  7-Tage-Baseline (Median, Band ± 1 SD); ausgenommene Tage (langes Drücken) zählen nicht. Die
  App fragt nicht nach und bewertet nicht.
- **Rückwirkend korrigieren:** Einträge haben Datum und lassen sich löschen oder mit altem
  Wert und neuem Datum neu setzen; danach in der Aufnahme „Mit heutigem Profil nachrechnen“,
  gespeichert nur nach Rückfrage.

## 4. Was Stufe A/B/C heißt (Rechtsrahmen)

| Stufe | Bedeutung | In dieser App |
|---|---|---|
| A | Rechnung aus Werten, die die Person eingetragen oder bestätigt hat; Darstellung ohne Urteil | alles in Stufe 1: HF, %HRR, Zeit je Bereich mit benannten Bereichen, HRR als Zahl, TRIMP als Zahl |
| B | vorbelegte Grenzen (erlaubt, Ben 29.10.), Formel-Startwert (so beschriftet); Signalton an eigener Grenze (offen) | Bereichsmodelle, Formel „geschätzt ± 11“ |
| C | Vorgabe, Bewertung, Hinweis — nur zweite App / praxis_gui | Obergrenze vom Therapeuten, Flags, Normgrenzen HRR, Alarme — hier nicht gebaut |

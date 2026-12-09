# Planung: Kurse (15.10.2026)

Bens Notiz vom 15.10.2026: Neben Übungen und Plänen eine dritte Kategorie,
**Kurse** — Kapitel, die man von oben nach unten durcharbeitet, mit
Erklärinhalten (Text, Bild, Ton, Video), Freischaltbedingungen („100
Liegestützen, dann das nächste Video“), optional verbundenen Tagesplänen und
Überspringen nur auf Rückfrage. Ein Kurs kann auch ein reines Tutorial sein
(HRV-Messung: was ist das, wie bediene ich die App).

Stand 15.10.2026: **Phasen 0–3 gebaut** (Abschnitt 6). Offene Entscheidungen
stehen im Katalog `docs/offene_fragen.md` (P16–P21), nicht hier. **Überarbeitung „Kurse als
Plan-Baukasten“ (Ben, 15.11.2026):** `docs/plan_kurs_ablauf.md` (Plan, nichts gebaut, P207).

---

## 1. Begriffe

| Begriff | Bedeutung | Code |
|---|---|---|
| **Kurs** | Name, Beschreibung, Kapitel in fester Reihenfolge, Freischaltmodus `frei`, `rueckfrage` (Vorgabe), `streng`; Herkunft Paket oder eigener | `core/kurse.Kurs`, Tabelle `course` |
| **Kapitel** | Titel, Erklärtext (Markdown), Medien (Video, Bild, **Ton**), 0..n Plan-Vorlagen, eine Bedingung | `Kapitel`, Tabelle `course_chapter` |
| **Bedingung** | Was erfüllt sein muss, damit das nächste Kapitel aufgeht — siehe Abschnitt 3 | `Bedingung`, Spalte `gate_json` |
| **Plan-Vorlage** | Ein Plan, den das Kapitel beim Erreichen als echten Plan anlegt | `PlanVorlage`, Spalte `plans_json` |
| **Fortschritt** | Je Profil und Kapitel: erreicht, abgeschlossen, übersprungen | `Kapitelstand`, Tabelle `course_progress` |

Ein Kapitel ist **erreicht**, sobald man es öffnet (dann entstehen seine Pläne
und die Bedingung zählt ab jetzt); **abgeschlossen** mit „Weiter“. Status je
Kapitel: fertig · übersprungen · aktuell · gesperrt (bei `frei`: offen).

## 2. Pläne im Kurs — Entscheidung

Bens Frage: Wochentage je Planübung (Atmung Mo/Mi/Fr, Kräftigung Di/Do in
*einem* Plan) oder mehrere Pläne? **Gebaut: mehrere Pläne je Kapitel, die
Wochentage bleiben am Plan** (`plan.weekdays_json`, wie bisher).

- „Atmung Mo/Mi/Fr, Kräftigung Di/Do“ = zwei Plan-Vorlagen im Kapitel.
- Beim Erreichen des Kapitels legt die App die Vorlagen als **echte Pläne** an
  (`plan.course_chapter_id` = Herkunft, aktiv, `subject_id` = Profil). Sie
  erscheinen auf „Heute“ an ihren Wochentagen, lassen sich dort üben und in der
  Planverwaltung ändern — es sind gewöhnliche Pläne.
- Beim Abschluss des Kapitels werden sie **deaktiviert, nicht gelöscht**:
  Einträge bleiben, der Plan bleibt wählbar. „Von vorn beginnen“ deaktiviert
  ebenfalls; ein neuer Start aktiviert dieselben Pläne wieder (kein Duplikat).
  **Ausnahme seit 16.11.2026** (Ben, Migration 063, `plan_kurs_ablauf.md` §5.2): Der Plan
  eines Kapitels **mit Test oder Auswahl** bleibt bei „Von vorn“ als früherer Durchlauf
  stehen („… · Durchlauf 1“, deaktiviert), und das Kapitel legt einen neuen an — sonst
  gälte die neue Wahl nie. **Seit 9.12.2026** (Ben, `plan_kurs_ablauf.md` §18) entsteht dabei
  kein zweiter Plan mehr: Der neue Durchlauf **überschreibt** den Plan des alten.
- Heute, Tagesbilanz, Verlauf, Planblock: **unverändert**. Kein Wochentag je
  Planübung — das bliebe die Alternative (P16), falls Ben sie ausdrücklich will.

## 3. Bedingungen

Alle werden **aus vorhandenen Daten gerechnet** (`core.kurse.bedingung_stand`,
Daten holt `data.kurse.KursRepo.stand`), **ab dem Erreichen des Kapitels**
(P18: oder gesamt?):

| Art | Erfüllt, wenn … | Datenquelle |
|---|---|---|
| `gelesen` | Kapitel geöffnet und „Weiter“ gedrückt | — |
| `summe` | Menge eines Feldes einer Übung ≥ Soll (`reps`, `hold`, …); **Varianten zählen mit** (gleiche Kachel) | `SessionRepo.eintraege_zwischen` + `tagesbilanz.mengen` |
| `tage` | an ≥ Soll Tagen mindestens ein Eintrag einer Übung der Kapitelpläne | dito, Tage gezählt |
| `messung` | eine HRV-Aufzeichnung ≥ Soll Minuten seit Kapitelstart | `HrvRepo.alle` — nur Dauer und Zeitpunkt |

**Rechtlich:** `messung` prüft nur, *dass* gemessen wurde — nie einen Messwert.
Eine Bedingung „RMSSD über 40“ wäre eine Handlungsempfehlung aus Messwerten
(`physiologische_steuerung`, `docs/recht/00_zweckbestimmung.md`) und ist nicht
vorgesehen. Die Kurstexte erklären, sie bewerten nicht.

## 4. Überspringen

- `rueckfrage` (Vorgabe): **eine** Rückfrage — „Noch 60 Wdh. bis ‚Üben‘
  geschafft ist. Trotzdem freischalten?“ Das Kapitel gilt dann als
  **übersprungen** (sichtbar im Kurs), seine Pläne werden deaktiviert, das
  nächste Kapitel ist erreicht. Zweimal fragen (P17)? Bisher nicht.
- `streng`: kein Überspringen — vorbereitet für zugewiesene Kurse
  (Edition B, `ist_aktiv("zugewiesene_kurse")`).
- `frei`: alle Kapitel offen; „Weiter“ ohne erfüllte Bedingung zählt still als
  übersprungen.

## 5. Oberfläche und Verteilung

- Dritter Unterreiter **Übungen | Pläne | Kurse** (`ui/views/uebungen.py`),
  kein runder Knopf (Kurse kommen über Pakete; Editor später). Alternative
  eigener Hauptreiter: P19.
- `ui/views/kurse.py`: Kursliste → Kurs (`/kurse/<id>`, Kapitel mit Status,
  „Kurs beginnen“, Menü „Von vorn beginnen“) → Kapitel
  (`/kurse/<id>/<kapitel>`: Markdown, Medienliste, Pläne mit „Trainieren“,
  Stand mit Balken, „Weiter“ / „Trotzdem freischalten“ / „Nächstes Kapitel“).
- **Inhalte:** Text per `ft.Markdown`; Bild, Ton, Video als Links, die im
  Browser öffnen — wie die Videos der Übungen. Inline-Bilder und ein Tonspieler
  erst nach der vertagten Medienentscheidung (K-F6, P20).
- **Pakete:** Kurse reisen im Paketformat, Feld `kurse[]`, **Formatversion 2**
  (`docs/uebungspakete.md`). Übungen heißen im Kurs wie im Paket (`key`) oder
  per ID. Ein Paket ohne Kurse bleibt Version 1. Import: dieselben Regeln wie
  Übungen; Kapitel-IDs bleiben, darum bleibt der Fortschritt bei einem Update.
  Entfernen nimmt die Kurse aus der Liste, „Wieder installieren“ holt sie aus
  dem Paketstand zurück (`course.package_standard_json`).
- **Erster Kurs:** „HRV-Messung verstehen“ (7 Kapitel: Was ist HRV · Sensor ·
  erste Messung (`messung` 5 min) · Kurve lesen · Notizen · Ruhig atmen (Plan
  Kohärenzatmung, `tage` 3) · Einstellungen) im Paket „Standard“
  (`data/seed/standard.toml`, Abschnitt Kurse). **Abweichung vom Plan:** nicht
  als eigene Paketdatei, weil er so die Atemübung per Schlüssel referenziert und
  viele Tests genau ein mitgeliefertes Paket erwarten. Texte = erster Entwurf (P21).

## 6. Phasen

| Phase | Inhalt | Stand |
|---|---|---|
| 0 | Dokumentation: diese Datei, Katalog P16–P21, Roadmap M12, Datenmodell, Paketformat | gebaut |
| 1 | Kern und Datenbank: `core/kurse.py`, Migration 016, `data/kurse.py`, `plan.course_chapter_id`, Schalter `kurse` | gebaut |
| 2 | Oberfläche: dritter Reiter, Kurs, Kapitel, Weiter/Freischalten, Pläne aus Kapiteln | gebaut |
| 3 | Paketformat v2 mit `kurse[]`, erster Kurs im Standardpaket | gebaut |
| 4 | Kurseditor (eigene Kurse), Inline-Medien und Tonspieler (nach K-F6), Kurszeile auf „Heute“, Export ausgewählter Kurse, Zuweisung in Edition B, Sync des Fortschritts — Stufen und Fragen: `plan_kurseditor.md` (27.10.2026) | offen |

Tests: `tests/test_kurse.py` (Rechnung, Datenbank, Paketformat, Seed),
`tests/test_ui_kurse.py` (Liste, Kurs, Kapitel, Weiter, Freischalten, Plan aus
Kapitel). Noch nicht am Handy geprüft (T13 im Katalog).

## 7. Kapitel aus Blöcken (Ben, 12.11.2026) — gebaut

„Die Kurse werden evtl. recht interaktiv“ (ähnlich brilliant.org). Ein Kapitel kann darum
statt Text und Medienliste eine Folge von **Blöcken** tragen (`core/kursbloecke.py`,
`course_chapter.blocks_json`, Migration 059, Paketfeld `kapitel[].bloecke[]`; gezeichnet in
`ui/components/kursblock.py`):

| Art | Felder im Paket | Was es tut |
|---|---|---|
| `text` | `titel`, `text` (Markdown) | Überschrift und Text |
| `medium` | `medium = {kind, source, uri, title, …}` | eine Zeile wie jedes Medium (Link oder Paketdatei) |
| `frage` | `titel`, `text`, `antworten[] = {text, richtig, hinweis}` | **erklärt, prüft nicht** — Antippen zeigt den Hinweis; nichts wird gespeichert, keine Bedingung hängt daran. **Seit 23.11.2026** daneben `frage = {art}` (Skala · Ja/Nein · Auswahl): Die Antwort wird gespeichert und kann eine Folge haben (`wenn` an einem Block) — `docs/plan_kurs_uebungen.md` §12 |
| `test` („Übung machen“, 23.11.2026: freiwillig, wenn kein Baustein den Wert braucht; mit `medien`, `braucht`, `fragen` — `docs/plan_kurs_uebungen.md` §12) | `uebung`, `feld`, `faktor`, `plan` | der jüngste **Eintrag** der Übung seit dem Erreichen des Kapitels (bei Sätzen der beste Satz) wird ihr Ziel im Kapitelplan (× `faktor`) |
| `auswahl` | `uebungen[]`, `anzahl`, `nach`, `plan` | die Gewählten kommen hinter Planübung `nach` in den Plan; ab zwei als gleichwertige **Wege** im Ablauf (im Workout: „Wie geht es weiter?“) |

- Ein Kapitel **mit `test` oder `auswahl`** legt seine Pläne nicht beim Erreichen an, sondern
  mit **„Plan anlegen“** (`KursRepo.plaene_anlegen`, `core.kursbloecke.vorlage_anwenden`).
  Kapitel ohne solche Blöcke verhalten sich wie bisher. Der Plan ist danach ein gewöhnlicher
  Plan; die Auswahl ist fest, bis man den Kurs von vorn beginnt. Bis zum 16.11.2026 stimmte
  der zweite Halbsatz nicht (nach „Von vorn“ kam der alte Plan mit der alten Auswahl zurück).
  **Seit Migration 063:** „Von vorn“ lässt den alten Plan als „… · Durchlauf n“ stehen
  (`KursRepo.zuruecksetzen`, `fruehere_plaene`), das Kapitel fragt Test und Auswahl neu, und
  „Wie beim letzten Mal“ belegt die frühere Wahl vor (`letzte_wahl`) — `plan_kurs_ablauf.md`
  §5.2. Ein Plan aus einem früheren Durchlauf nennt weiter Kurs und Kapitel, lässt sich aber
  nicht mehr „neu laden“; `trainingsapp-paket uebernehmen` übergeht ihn.
  **Seit 9.12.2026** (`plan_kurs_ablauf.md` §18) bleibt der alte Plan nur bis „Plan anlegen“
  stehen, ohne Zusatz am Namen: Der neue Durchlauf überschreibt ihn — je Vorlage gibt es
  einen Plan, nicht einen je Durchlauf.
- Gerechnet wird aus **Einträgen und der eigenen Wahl**, nie aus Messwerten.
- Hat die Vorlage schon einen gezeichneten Ablauf, kommen die Gewählten ans Ende und der
  Ablauf bleibt.
- `uebung`/`uebungen` nennen wie überall den Paketschlüssel oder die ID. Ältere Apps
  überlesen `bloecke` und zeigen Text und Medien des Kapitels — wer für beide baut, füllt
  beides.
- **Editor** (`ui/views/kurs_bearbeiten.py`, `plan_kurseditor.md` Stufen 1–3): „Kurs anlegen“
  unter Übungen → Kurse; `/kurse/<id>/bearbeiten` (Name, Freischaltung, Kapitel — speichert
  sofort) und `/kurse/<id>/<kapitel>/bearbeiten` (Titel, Blöcke, Pläne aus eigenen Plänen,
  Bedingung — Formular, Zurück speichert). Nur **eigene** Kurse; ein Paketkurs lässt sich als
  eigener Kurs kopieren (neue IDs, Fortschritt bleibt beim Original). Weitergabe über eigene
  Pakete. **Kurs löschen** (Ben, 14.11.2026) unten im Kurseditor, nach Rückfrage: Der Kurs
  verschwindet aus der Liste (weich, bei allen Profilen), seine Kapitelpläne werden deaktiviert
  und bleiben in der Planliste — gelöscht werden sie dort einzeln (`KursRepo.entfernen`);
  Fortschritt und Einträge bleiben. Ein Paketkurs geht nur mit seinem Paket.
- Nicht gebaut: tippbare Grafiken und Animationen als eigener Block, Bilder im Block (heute
  über Markdown bzw. `medium`), Schritt-für-Schritt-Ansicht mit Fortschrittsbalken.

## 8. Vorschlag nach der Belastung (Ben, 12.11.2026) — gebaut

Ein Plan kann eine **Regel** tragen (`plan.anpassung_json`, Paketfeld `anpassung = {ab, bis,
prozent}` am Plan bzw. an der Plan-Vorlage; `core/anpassung.py`): Ist in „Workout fertig“ die
Anstrengung eingetragen und liegt sie bei `ab` oder darüber bzw. bei `bis` oder darunter,
zeigt die Karte „Vorschlag aus dem Plan“ die **Zeitziele** (Haltezeit, Zeit), die sich um
`prozent` ändern würden (`ui/components/vorschlag.py`).

- **Nichts ändert sich von selbst** (Ben: „die Änderung muss geklickt werden“): „Übernehmen“
  setzt die Ziele der Planübungen („nur hier“), „So lassen“ nicht. Je Durchlauf wird einmal
  gefragt.
- **Abschaltbar:** „Keine Vorschläge mehr“ an der Karte, Schalter „Vorschläge nach der
  Belastung“ unter Einstellungen → Übungen.
- Grundlage ist nur die Selbstauskunft (Skala 0–10) und das Ziel im Plan — **nie ein
  Messwert**. Einordnung: `docs/recht/00_zweckbestimmung.md` („Vorschlag nach der Belastung“).
- Die Regel setzt, wer den Kurs baut (Kapitel bearbeiten → Plan → Schalter mit den drei
  Zahlen). Für freie Pläne gibt es noch keinen Schalter im Plan-Editor.

## 9. Der Kurs baut einen Plan (Ben, 16.11.2026) — gebaut

Ein Kurs kann statt Kapitelplänen **einen Kursplan** bauen, der über die Kapitel wächst
(`Kurs.kursplan`, Migration 064). Vertrag, Bauplan und Abweichungen: `docs/plan_kurs_ablauf.md`
§3.1, §11, §11.8; Paketformat: `docs/uebungspakete.md` („Kursplan und Bausteine“,
Formatversion 6).

- **Grundlage:** leer, ein Plan des Pakets (über seinen Schlüssel) oder eine Vorlage im Kurs,
  die sonst nirgends erscheint.
- **Bausteine** sind Blöcke eines Kapitels (`plan_uebung`, `plan_einstellen`, `plan_weg`); die
  Kapitelansicht zeichnet sie nicht, sondern zeigt unter den Blöcken die Karte **„Das ändert
  sich an deinem Plan“** (`ui/components/kursplan_karte.py`).
- **Nichts ändert sich am Plan ohne Tipp** — jede Zeile lässt sich abwählen. **Was die Person
  am Plan geändert hat, bleibt:** Der Kurs fragt („Dein Plan weicht ab“, Vorgabe „lassen“) und
  nach „lassen“ nicht noch einmal. Hart | weich aus dem Kurs ist nur eine Vorgabe.
- Test und Auswahl ändern im Kursplan-Kurs nichts von selbst; sie liefern Wert und Wahl an die
  Bausteine. Gerechnet wird aus Einträgen und Wahl, **nie aus Messwerten** (`core/kursplan.py`).
- **Ein Test kann „die gewählte“ messen** (`aus` statt `uebung`, Ben 16.11.2026) — auch in
  Kursen mit Kapitelplänen (dort mit der Auswahl im selben Kapitel): Die Gewählte bekommt ihr
  Ziel aus ihrem eigenen Wert. **Mehrere Gewählte als Wege sind gleichwertig** — im Workout
  geht man einen, in der Liste lassen sich alle abhaken. Die noch nicht übernommene Wahl bleibt
  für die Sitzung erhalten, wenn man das Kapitel verlässt (`AppState.kurs_wahl`).
- **Ein Test kann mit der Uhr laufen** (`vorgabe`, Ben 16.11.2026, `docs/plan_kurs_ablauf.md`
  §13, `core/kurstest.py`): Menge, Zeit oder Skala (ab · höchstens · von–bis) steht fest und
  beendet den Lauf, das andere wird gemessen. Am Ende steht ein gewöhnlicher Eintrag; der Kurs
  liest daraus wie bisher den Wert seines Feldes. Die Sammelkarte nennt die Regel („80 % von
  deinem Test (22 Wdh. bis Anstrengung 7)“), sie wertet nicht. Die Skala ist Selbstauskunft.
  Geht auch in Kursen mit Kapitelplänen.
- **Wachsen statt bereitliegen** (`docs/plan_kurs_ablauf.md` §12): keine gesperrten Übungen im
  Plan der Person; die Kursseite zeigt **„Das kommt noch“** — was spätere Kapitel am Plan
  vorschlagen werden, ohne etwas zu ändern (`core/kursvorschau.py`); für die Autorenseite ist
  ein Werkzeug „vom fertigen Plan aus“ vorgesehen.
- Kapitel abschließen deaktiviert den Kursplan nicht; „Von vorn“ macht ihn zum früheren
  Durchlauf (§2, Migration 063); die Bedingung „Tage“ zählt seine Übungen.
- Ein Kurs **ohne** `kursplan` verhält sich wie in §1–§8 (der Einführungskurs im Paket
  „Standard“ bleibt so).

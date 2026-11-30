# Planung: Bewegung an der Uhr — Laufart, Herkunft, Kopplung an den Takt (30.11.2026)

Ben, 30.11.2026, nach den sechs neuen Bildfolgen im Paket Standard 0.3.0 (das Schulterkreisen
kam als GIF, weil ein Streifen nur vor und zurück läuft):

- „lohnt es sich für die Animation einen Button zu setzen für die Bewegungsart: Hin+Rückweg oder
  zyklische Bewegung? Würde das das Problem mit dem Schulterkreisen lösen? So könnte man auch
  z. B. für Yoga den herabschauenden Hund machen, der einen anderen Hin- als Rückweg hat.“
- „Es wäre gut, wenn man die Animation/Bildfolge … in der Übung selbst einstellen könnte, dass das
  transparent von außen nachvollziehbar ist, wie und woher das Bild kommt. Es gibt bereits bei Uhr
  ‚Bild der Bewegung‘ für den Takt. Bisher ist das nicht mit der Animation gekoppelt, dort würde es
  aber gut reinpassen. Takt und kleine Bildanimation sind doch irgendwie an die Uhr gekoppelt. Wie
  wäre es, wenn beides hier ausgebaut wäre.“
- „Dann kann man auch einstellen, wie z. B. der Takt für die Kniebeuge runter-halten-rauf …
  einstellbar wäre. Halten wäre hierbei nur bei Hin-her-Bewegungen, nicht bei zyklischen, außer dir
  fällt was ein (Bewegung 70 % durchführen – Halten – Rest), darf aber nicht zu kompliziert sein.“
- „Eigentlich müsste die Animation zu Medien, dieser Bereich sollte aber für Inhalte reserviert
  sein, nicht für nebenbei Pixelgeschichten.“
- „schreibe den Plan und erstelle die Skizzen“

**Stand 30.11.2026: B1–B4 gebaut, B5 wartet auf die verteilte App** (Ben, 30.11.2026: „a–f wie
empfohlen, bau weiter“). Was gebaut ist und wo es abweicht: §8. Ursprünglich: nichts gebaut.
Dieses Papier ordnet, was es gibt (§1), schlägt eine Regel für die Bildwahl und einen Ort in der
Oberfläche vor (§2) und teilt in Stufen (§4). Fragen an Ben: Katalog **P236**. Skizzen S0–S4 und die Laufarten zum Ausprobieren:
<https://claude.ai/artifact/LxJZMX8p7tCf3KRrsYDcJv>

Nachgesehen, ob es dazu schon etwas gibt: Katalog mit
`grep -n "^| P" docs/offene_fragen.md | grep -i "bildfolge\|bild der bewegung\|bewegungsbild\|laufart\|schleife\|umlauf"`
— gelesen P209 (Medienrollen, Animation) und P235 (Fokus, Bewegung neben der Zeit), gefunden und
nicht gelesen P94, P100, P107, P218 (die drei letzten meinen andere Schleifen). Gelesen im Code:
`core/bewegungsbild.py` ganz, `ui/components/bewegungsbild.py` (Bildfolge, Bewegungswahl, Blatt),
`ui/views/uebung_bearbeiten.py` (Karte „Bild der Bewegung“, Reiter Uhr), `ui/components/takt_blatt.py`
(Vorschau), `ui/components/material_rolle.py` (Rollenzeile), `core/models.py` (`Media.zusatz`,
`zeit_zusatz`, `zeit_zusatz_lesen`), `paket_werkzeug.py` (Prüfung der Bewegung), in
`docs/plan_medienrollen.md` die Überschriften und die Stellen zum GIF. **Nicht** gelesen:
`plan_taktgeber.md` über die Fundstellen zum Bild der Bewegung hinaus, „Im Plan einstellen“, die
Großansicht im Workout, `docs/uebungspakete.md` über die Zeilen `takt` und `media[]` hinaus.

---

## 1. Befund

| Was | Wie es heute ist | Fundstelle |
|---|---|---|
| Reiter **Uhr** in „Übung bearbeiten“ | Uhr, Timer, „Timer hinzufügen“, Takt, darunter die Zeile „Bild der Bewegung“ | `views/uebung_bearbeiten.py:2244-2259` |
| Zeile **„Bild der Bewegung“** | kennt nur das **eigene** Bild (hochladen, aufnehmen, Ablage, „Kein Bild“); steht dort „keins“, obwohl der Fokus zwei Bildfolgen aus dem Paket spielt | `views/uebung_bearbeiten.py:293-390`, `components/bewegungsbild.py:302` |
| Bildfolgen **aus dem Paket** einstellen | im Reiter **Material**: unter jeder Bilddatei des Pakets die Wahl „Erklärung · Begleitung · Bewegung“ | `components/material_rolle.py:501` |
| Was der **Fokus** zeigt | Bewegungen der Planübung, dann das eigene Bild, dann die des Pakets in ihrer Reihenfolge; die erste ist die Vorgabe, groß gezeigt blättert „1/2 ›“. Die Wahl beim Blättern gilt nur, solange der Fokus offen ist | `core/bewegungsbild.py` (`bewegungen`), `components/bewegungsbild.py:160-235, 274` |
| **Bildwahl** im Takt | „ab“/„ein“ vorwärts über den ganzen Streifen, „auf“/„aus“ rückwärts, „halten“ am Ende der vorigen Phase (letztes oder erstes Bild), sonst ein Pendel über die Phase; ohne Takt Pendel mit 1,5 s je Weg | `core/bewegungsbild.py:86-124` |
| **Umlauf** (Kreis, eigener Rückweg) | geht nur als GIF: Schleife mit eigenem Tempo, nicht im Takt, harter Rand, keine blasse Endlage | `components/bewegungsbild.py:128-158` |
| Zwei Phasen gleicher Richtung („ab – halten – ab – auf“) | jede „ab“-Phase beginnt wieder beim ersten Bild — das Bild springt zurück | `core/bewegungsbild.py:104-109` |
| **Takt-Blatt** | Phasen mit Art und Dauer, Vorlagen (auch Kniebeuge 2-1-2), Tempo, Animation, „zählt“; die Vorschau zeigt nur die Takt-Anzeige, nicht die Figur | `components/takt_blatt.py:383-407` |
| Zusatzfelder am Medium | `zusatz_json` in der Datenbank (Migration 071), gelesen mit `zeit_zusatz_lesen`; Unbekanntes fällt weg | `core/models.py:268-296, 405`, `data/repositories.py:228, 529` |

Zwei Dinge sind anders, als man beim Benutzen meint: Die Bildfolge aus dem Paket wird im Reiter
Material eingestellt, obwohl sie dort kein Inhalt ist, und der Reiter Uhr sagt „keins“, obwohl
eine läuft. Beim Üben selbst stehen Bewegungen schon nicht im Material (`core/material.py`); die
Trennung fehlt nur im Editor.

## 2. Vorschlag

### 2.1 Die Laufart gehört zur Bildfolge

Ob eine Folge ein Hinweg ist oder ein Umlauf, steht mit dem Rendern fest. Darum ist die Laufart
eine Angabe **am Medium**, kein Schalter beim Üben. Einstellen kann man sie nur am **eigenen**
Bild; bei einem Bild aus dem Paket ist sie zu lesen.

| Feld am Medium | Werte | Bedeutung |
|---|---|---|
| `lauf` | fehlt = **hin und zurück** · `"kreis"` = **Umlauf** | Hin und zurück: die Bilder sind der Hinweg, zurück geht es denselben Weg. Umlauf: die Bilder sind eine geschlossene Runde, nach dem letzten kommt wieder das erste |
| `wende` | Bildnummer ab 1, nur bei `lauf = "kreis"`; fehlt = `Bilder // 2 + 1` | der **Wendepunkt**: Bild `wende` steht am Ende des Hinwegs. Davor liegt der Hinweg, danach der Rückweg bis zurück zu Bild 1 |

Mit dem Wendepunkt deckt der Umlauf beide Fälle ab: das Schulterkreisen (24 Bilder, Wende bei
Bild 13 — „ab“ kreist vorn-hoch-hinten, „auf“ hinten-tief-vorn, immer rückwärts) und eine
Bewegung mit eigenem Rückweg wie der herabschauende Hund (Bild 1 bis `wende` hinein, danach ein
anderer Weg zurück). „Hin und zurück“ ist der Sonderfall, in dem der Rückweg der Hinweg rückwärts
ist. Der Name `lauf = "kreis"` steht schon an der Bewegungsdatei in simulation-research
(`bewegungen/stellen.py`, Eintrag `schulterkreisen`).

Ein GIF bleibt, was es ist: eine Schleife mit eigenem Tempo (P209 b: „Bildfolge als Hauptform, GIF
nur geduldet“). `lauf` wirkt nur auf Streifen.

### 2.2 Eine Regel für die Bildwahl

Die Figur steht zu jedem Zeitpunkt an einer **Stelle des Wegs**. Jede Phase des Takts hat eine
Richtung: hin (`ab`, `ein`), zurück (`auf`, `aus`), halten, frei.

1. **Hin** führt vom ersten Bild zum Wendepunkt, **zurück** vom Wendepunkt zum ersten Bild — bei
   „hin und zurück“ denselben Weg rückwärts, beim Umlauf über die Bilder nach dem Wendepunkt.
2. **Halten** bleibt dort stehen, wo die vorige Phase aufgehört hat. Das gilt für beide Laufarten
   gleich; eine Sonderregel „halten nur bei hin und her“ braucht es nicht. Wer beim Kreisen nicht
   halten will, setzt keine Haltephase.
3. **Geteilter Weg:** Folgen mehrere Phasen derselben Richtung aufeinander (Haltephasen dazwischen
   zählen nicht), teilen sie sich den Weg nach ihrer Dauer. „ab 2 s – halten 1 s – ab 1 s – auf
   2 s“ heißt: zwei Drittel hinunter, halten, das letzte Drittel, wieder hoch. Das ist Bens
   „70 % – Halten – Rest“, ohne ein neues Feld.
4. **Frei** (Metronom): hin und zurück pendelt über die Phase wie heute, der Umlauf läuft einmal
   herum.
5. **Ohne Takt:** hin und zurück pendelt mit 1,5 s je Weg wie heute; der Umlauf läuft in 3 s
   einmal herum, 1,5 s bis zum Wendepunkt und 1,5 s zurück.

Beispiele (Bildnummern ab 1):

| Folge | Takt | Was zu sehen ist |
|---|---|---|
| Kniebeuge, 12 Bilder, hin und zurück | ab 2 – halten 1 – auf 2 | 1 → 12, steht auf 12, 12 → 1 (wie heute) |
| Kniebeuge | ab 2 – halten 1 – ab 1 – auf 2 | 1 → 8, steht auf 8, 8 → 12, 12 → 1 (heute: 1 → 12, steht auf 12, springt auf 1, 1 → 12, 12 → 1) |
| Schulterkreisen, 24 Bilder, Umlauf, Wende 13 | ab 2 – auf 2 | 1 → 13, dann 13 → 24 und weiter auf 1 |
| Schulterkreisen | ab 2 – halten 1 – auf 2 | 1 → 13, steht auf 13 (Schulter hinten), 13 → 1 |
| Schulterkreisen | ohne Takt | läuft in 3 s einmal herum |

Für alle Takte, in denen jede Richtung nur einmal je Runde vorkommt — das sind alle mitgelieferten
Vorlagen —, zeigt „hin und zurück“ nach der Regel dasselbe wie heute. Neu ist nur Punkt 3.
Gezählt wird davon nichts anders („Takt zählt“ hängt an der Runde, nicht am Bild).

### 2.3 Der Ort: die Karte „Bewegung“ im Reiter Uhr

Die Zeile „Bild der Bewegung“ wird zur Karte für **alles, was der Fokus als Bewegung spielt**
(Skizze S1). Je Bewegung eine Zeile mit kleinem Bild, Titel, **Herkunft** und Laufart:

| Zeile | Herkunft | Laufart | Was man tun kann |
|---|---|---|---|
| Bild aus dem Paket der Übung | „Paket Standard“ | zu lesen: „hin und zurück · 12 Bilder“ | als Vorgabe wählen |
| eigenes Bild | „Eigenes Bild, nur auf diesem Gerät“ | einstellbar | wählen, ersetzen, entfernen |
| mitgelieferte Folge zur Sensor-Vorlage | „Mitgeliefert zur Vorlage Kniebeuge“ | zu lesen | steht nur da, wenn es sonst keine gibt (wie der Fokus sie auch nur dann zeigt) |

Ein Tipp auf die Karte öffnet das Blatt „Bewegung“ (Skizze S2): dieselbe Liste groß, eine davon
als **Vorgabe** markiert, „Kein Bild“, „Eigenes Bild hinzufügen“ (hochladen, aufnehmen, Ablage —
wie heute), am eigenen Bild die Laufart (hin und zurück | Umlauf, beim Umlauf der Wendepunkt als
Schieber über die Bildnummern) und eine Vorschau, die im Takt der Übung läuft.

Im Datenmodell bleibt jede Bewegung ein **Medium** mit `rolle = "bewegung"` — Paket, Export und
Abgleich ändern sich nicht. Nur der Ort im Editor ist der Reiter Uhr. Im Reiter **Material** fällt
die Wahl „Bewegung“ aus der Rollenzeile; eine Bilddatei, die Bewegung ist, steht dort nicht mehr
als Zeile, sondern als ein Hinweis mit Sprung in den Reiter Uhr (Skizze S4). Damit ist Material,
was Ben will: Inhalte.

**Wo die Vorgabe steht**, ist offen (P236 b). Heute folgt sie aus der Reihenfolge der Medien. Die
Liste `media` umzusortieren, wenn jemand eine andere Vorgabe wählt, wäre eine Änderung am Feld
`media` der Übung; der Abgleich mit dem Paket behandelt `media` als ein Feld
(`core/pakete.py:849`), und was jemand an einem Feld geändert hat, bleibt bei Updates stehen.
Nicht nachgestellt ist, ob ein Paket-Update danach noch neue Bilder brächte. Empfehlung: die Wahl
in einem eigenen kleinen Feld der Übung halten (Adresse der gewählten Bewegung oder „keine“), die
Medienliste bleibt unberührt.

### 2.4 Takt und Bewegung zeigen sich gegenseitig

Der Takt bleibt eine eigene Zeile über der Karte; das Takt-Blatt ist mit Phasen, Vorlagen, Tempo,
Animation, „zählt“ und Bibliothek voll genug. Gekoppelt wird über die Vorschau:

- Im **Takt-Blatt** läuft neben der Takt-Anzeige die Vorgabe-Bewegung der Übung mit (Skizze S3).
  Wer „ab – halten – ab – auf“ einträgt, sieht sofort, wo die Figur hält.
- Im **Blatt „Bewegung“** läuft die Vorschau im Takt der Übung; ohne Takt pendelt oder kreist sie.
- Die Karte im Reiter Uhr nennt beides in einer Zeile: „Kniebeuge 2-1-2 · Von der Seite“.

Die Vorschau im Takt-Blatt hat schon einen Ticker (`vorschau_ticken`); die Figur hängt sich mit
`Bildfolge.nachziehen` daran.

### 2.5 Paket, Werkzeug, Inhalte

- **Format:** `lauf` und `wende` an `media[]`, überall, wo `rolle = "bewegung"` stehen darf. Keine
  neue Formatversion — ältere Apps überlesen Felder, die sie nicht kennen.
- **`trainingsapp-paket pruefen`:** Hinweis bei unbekanntem `lauf`, bei `wende` außerhalb der
  Bildzahl, bei `lauf` an einem GIF oder Standbild (wirkt nicht).
- **simulation-research:** `bilder/streifen.py` schreibt für `lauf = "kreis"` wieder einen Streifen
  statt des GIF; `standard.toml` bekommt `lauf = "kreis", wende = 13` am Schulterkreisen.
- **Ältere Apps** spielen einen Umlauf als Hinweg, die Schulter kreiste abwechselnd nach hinten
  und nach vorn. Darum bleibt das GIF im Paket, bis die App mit Stufe B1 verteilt ist; die
  Umstellung im Paket ist ein eigener, späterer Schritt.

## 3. Was es nicht wird

- **Kein eigener Takt je Bild.** Das Tempo kommt aus dem Takt der Übung oder der Planübung.
- **Kein zweiter Lauf neben dem Takt** (ruhig atmen, während die Kniebeuge im eigenen Takt geht).
  Dafür müsste der Fokus zwei Folgen übereinander spielen; der Atem im Bild hängt weiter am
  Fortschritt der Bewegung (simulation-research, `bilder/README.md`, „Atem im Bild“).
- **Kein Video als Bewegung** — bleibt bei P209, Stufe M4/M5.
- **„Im Plan einstellen“** behält vorerst seine Rollenzeile; die Karte dort ist eine Frage für
  nach B2 (nicht gelesen, wie der Editor dort gebaut ist).

## 4. Stufen

| Stufe | Was | Berührt | Größe |
|---|---|---|---|
| **B1** Laufart | Regel 1, 2, 4, 5 in `bild_fuer_lage` und `bild_fuer_zeit` (bekommen Laufart und Wendepunkt); `Media.lauf`, `Media.wende` über `zusatz`; `Bildfolge` reicht sie durch; `pruefen`; `docs/uebungspakete.md` | `core/bewegungsbild.py`, `core/models.py`, `ui/components/bewegungsbild.py`, `paket_werkzeug.py`, Tests `test_bewegungsbild.py`, Doctests | M |
| **B2** Karte und Blatt | Karte „Bewegung“ im Reiter Uhr mit Herkunft; Blatt mit Vorgabe, „Kein Bild“, Laufart am eigenen Bild; Material ohne „Bewegung“ in der Rollenzeile; Feld für die Vorgabe (P236 b) | `views/uebung_bearbeiten.py`, `components/bewegungsbild.py`, `components/material_rolle.py`, je nach P236 b eine Migration | M |
| **B3** Kopplung | Figur in der Vorschau des Takt-Blatts, Takt in der Vorschau des Bewegungs-Blatts, gemeinsame Zeile in der Karte | `components/takt_blatt.py`, `components/bewegungsbild.py` | S |
| **B4** Geteilter Weg | Regel 3 | `core/bewegungsbild.py`, Doctests | S |
| **B5** Inhalte | Schulterkreisen als Streifen mit `lauf`/`wende`; erst nach verteilter App mit B1 | simulation-research, trainingsapp-inhalte | S |

B1 und B4 ändern nur `core/` und sind ohne Bildschirm prüfbar. B4 steht getrennt, weil es das
Verhalten eines Takts mit zwei gleichen Richtungen ändert; sonst gehört es in dieselbe Funktion.

## 5. Regeln, die gelten

- `core/` importiert kein flet: Die Bildwahl bleibt in `core/bewegungsbild.py`, rein aus Takt-Lage,
  Bildzahl, Laufart und Wendepunkt.
- Das eigene Bild bleibt privat (`source = local`), bis die Person es übergibt (P209); die Laufart
  am eigenen Bild reist mit ihm, nicht ohne es.
- Die Bildwahl rechnet aus Uhr und Takt, nie aus Messwerten.
- Aussagen über die neue Oberfläche werden vor dem Bau am Code und nach dem Bau am Web-Foto geprüft.

## 6. Fragen an Ben (Katalog P236)

- **a) Namen:** In der App „hin und zurück“ und „Umlauf“, im Paket `lauf = "kreis"` und `wende`
  als Bildnummer ab 1? *Empfehlung: ja.*
- **b) Vorgabe merken:** an der Übung in einem eigenen Feld (reist mit Export und Sync) oder nur
  je Gerät? *Empfehlung: an der Übung, nicht in `media`.*
- **c) Geteilter Weg (B4):** bauen? Er ändert, was ein Takt mit zwei „ab“ hintereinander zeigt.
  *Empfehlung: ja, als letzte Stufe.*
- **d) Karte heißt** „Bewegung“ statt „Bild der Bewegung“? *Empfehlung: ja — es sind mehrere, und
  es sind Folgen.*
- **e) Material:** Bewegungen dort ganz herausnehmen, nur ein Hinweis mit Sprung? *Empfehlung: ja.*
- **f) Reihenfolge:** B1 zuerst (löst das Schulterkreisen), dann B2, B3, B4?

## 7. Am Gerät zu prüfen (wird beim Bau zu T-Einträgen)

- Ein Streifen mit 24 Bildern zu 512 Pixeln ist 12288 Pixel breit, doppelt so breit wie die
  heutigen. Nicht geprüft ist, ob jedes Gerät ein so breites Bild darstellt; mit 384 Pixeln je
  Bild wären es 9216.
- Die Figur in der Vorschau des Takt-Blatts bei 412 Punkten Breite (Platz neben der Takt-Anzeige).
- Der Schieber für den Wendepunkt am eigenen Bild mit dem Daumen.

## 8. Gebaut (30.11.2026)

Bens Antworten auf §6: a–f „wie empfohlen“. Gebaut auf dem Zweig `bewegung-uhr`, je Stufe ein
Commit.

| Stufe | Wo | Abweichung vom Plan |
|---|---|---|
| **B1** Laufart | `core/bewegungsbild.py` (`stelle`, `bild_auf_dem_weg`, `wendebild`, `laufart_text`), `Media.lauf`/`Media.wende` in `zusatz_json` (keine Migration: das Feld gab es seit 071), `ui/components/bewegungsbild.py` (`Folge`, `Bildfolge` mit Laufart), `pruefen` (`rollen_pruefen`) | „halten“ überspringt jetzt auch mehrere Haltephasen hintereinander (vorher sah es nur eine Phase zurück) |
| **B2** Karte und Blatt | `ui/components/bewegung_karte.py`, `views/uebung_bearbeiten.py`, Migration 075 (`exercise.bewegung`), `core/pakete.py` (`stand`, Lesen), `core/paketstufe.py` (klein), `docs/uebungspakete.md` (Feld `bewegung`) | Im Paket steht die Vorgabe als **Nummer** der Bewegung ab 1 oder `false`, nicht als Adresse: Die Adresse heißt im TOML anders als in der App (`datei` gegen `medien/<sha256>`), die Nummer übersteht Bauen und Rückweg ohne Übersetzung. Eine Bilddatei wechselt im Blatt zwischen Material und Bewegung („Als Bewegung“, Pfeil „ins Material“) — die Rollenzeile im Reiter Medien bietet „Bewegung“ nicht mehr an |
| **B3** Kopplung | `components/takt_blatt.py` (`bewegung=`), `components/bewegung_karte.py` (Zeile „Im Takt …“) | Die Figur läuft auch im Takt-Blatt am Takt-Knopf von Uhr und Fokus mit (`erste_bildfolge`), nicht nur im Editor |
| **B4** Geteilter Weg | `core/bewegungsbild.py` (`_auf_dem_weg`) | — |
| **B5** Inhalte | — | offen: erst, wenn eine App mit B1 auf den Geräten ist |

**Befund am Web-Foto** (nicht im Plan): Der Reiter Medien zeichnete seine Liste erst, wenn die
Übung einen Link hatte — Paketdateien ohne Link (die Kniebeuge aus „Standard“) waren dort nie zu
sehen. Jetzt wird die Liste beim Öffnen einmal gezeichnet.

**Nicht geprüft:** am Gerät (§7); im Browser bleiben Bilder aus lokalen Dateien leer (Skill
`web-fotos`, „Fallen“), geprüft ist dort nur das Layout von Karte, Blatt und Takt-Blatt.


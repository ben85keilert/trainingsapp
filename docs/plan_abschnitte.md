# Plan: Abschnitte und Notizen — ein Modell (Ben, 27.10.2026)

Ben: „Es braucht eine gute Logik, um Abschnitte und Notizen neu zu ordnen … Was sicher
ist, ist, dass auch Live einen Abschnitt braucht. Abschnitte bei Live und Aufzeichnungen
brauchen auch einen Scrollbereich wie Notizen. Wenn Abschnitte eingeklappt werden, sollen
die klickbaren Bereiche bleiben. … Sind die Anfangs- und Endteile der Abschnitte
gleichzeitig Notizen? Häufig muss ich für die Arbeit Abschnitte bestimmen für
Behandlungstermine. Dann kann ich Start–Ende tippen und habe den Bereich. Gleichzeitig
brauche ich vielleicht zusätzliche Aufzeichnung von Kopf und Ende, um die Wirkung und den
Verlauf besser bestimmen zu können.“ — Entscheidungen vom 27.10.: Reihe A und B der
Bildergeschichte (https://claude.ai/artifact/39QdbehmadFijvaU7YXjeL) so; bei C „Kopf/Endteil
genauer einstellbar, Kopf/Endabschnitte erst auf Buttonklick erscheinend. Die Rechnungen
nehmen Kopf und Ende mit. Keine 3 separaten Bereiche.“ Vorzeichen: positiv = außerhalb
(davor/danach), negativ = innerhalb (Ben: „stimmt“).

Katalog: P86. Vertrag: `docs/kompatibilitaet.md` §4 (Marke) und §9b (Abschnitte).

## 1. Bisher: drei Herkünfte

| Herkunft | Live | Datei | Sidecar | Bearbeiten |
|---|---|---|---|---|
| Timer, Plan-Ablauf, Übung (Stoppuhr), km | Notiz mit Marke je Grenze (`art=abschnitt`, `uebung_start` …) | ja | beim Speichern aus den Grenzen (`spuren_speichern`) | nur im Sidecar (Grenzen verschieben) |
| selbst gesetzt („+ Abschnitt“ in der Auswertung) | — | **nein** | ja | nur im Sidecar |
| „Ganze Messung“ | — | — | praxis_gui (`gesamt`) | — |

Live gab es weder „+ Abschnitt“ noch eine Abschnittsliste; selbst gesetzte Abschnitte
fehlten in der Notizliste.

## 2. Das Modell: ein Abschnitt ist ein Paar Grenz-Notizen

- **Jeder Abschnitt beginnt mit einer Notiz mit Marke und endet mit einer** — beim Timer
  wie bisher die Kette (jede Grenze beendet die vorige), bei einem **eigenen Abschnitt** ein
  Paar: `{"quelle": "person", "art": "abschnitt", "spur": "seg-1a2b3c4d", "name":
  "Behandlung", "kopf_s": -120, "endteil_s": 300}` und `{"quelle": "person", "art": "ende",
  "spur": "seg-1a2b3c4d", "name": "Behandlung"}`. Die **Spur ist die Kennung** des
  Abschnitts (dieselbe wie `id` im Sidecar): So schneidet kein eigener Abschnitt einen
  anderen, Überlappen ist erlaubt, und das Sidecar-Segment behält über jede Änderung seine
  `id` (praxis_gui-Kennzahlen bleiben, bis sich die Grenzen bewegen).
- Die Notizen stehen in der **Messdatei** (`ereignisse`, wie jede Notiz: Anker, `wall_time`,
  Text „Behandlung: Start“ / „Behandlung: Ende“). Sie erscheinen in der Notizliste live und
  nachträglich, sind dort verschiebbar, umbenennbar, löschbar.
  **Eine Grenz-Notiz löschen heißt den Abschnitt löschen** (Ben, 11.11.2026, H74): Die
  Notizliste fragt „Abschnitt löschen?“ und nimmt Start- und Ende-Notiz zusammen weg, in der
  Auswertung samt Abschnitt und Sidecar (`Notizfeld._abschnitt_fragen`,
  `messung_detail.abschnitt_zur_notiz_loeschen`) — nie eine Grenze allein.
- Das **Sidecar wird daraus abgeleitet** (`ausschnitte.spuren_speichern` beim Speichern der
  Aufnahme, `zusatz_speichern` in der Auswertung): `segments` mit `t_start_s`/`t_end_s` =
  die **getippten** Grenzen (der Kern — was praxis_gui als Abschnitt sieht), dazu das
  Zusatzfeld `rand: {"kopf_s", "endteil_s"}`. praxis_gui behält unbekannte Felder nicht
  (§9b) — die Wahrheit für Kopf und Endteil ist die Marke der Start-Notiz.
- **Kopf und Endteil** (`kopf_s`, `endteil_s`, Sekunden mit Vorzeichen) hängen an der
  **Start-Notiz** des Abschnitts — bei eigenen Abschnitten und bei jedem Abschnitt, dessen
  Anfang auf einer Notiz mit Marke liegt (Timer, Übung). Der **Rechenbereich** eines
  Abschnitts ist `von_s − kopf_s` bis `bis_s + endteil_s` (`Abschnitt.rechenbereich`),
  begrenzt auf die Messung bzw. den Zuschnitt: Kopf +5:00 nimmt fünf Minuten davor mit,
  Kopf −2:00 lässt die ersten zwei Minuten weg. **Alle Werte eines Abschnitts** (Liste,
  Tabelle, Analysefenster „Abschnitt“, Spektrum) rechnen auf dem Rechenbereich — keine
  getrennten Teile.
- **Zu kurze Fenster** verstecken nichts: Was das Fenster nicht trägt, steht grau mit der
  Mindestlänge (hrv-core `BAND_MIN_DAUER_S`: HF ab 3 min, LF ab 5 min, VLF ab 20 min —
  darunter liefert hrv-core schon heute `None`); RMSSD und Ø HF gibt es immer.
- **Bestehende Messungen**: Beim Öffnen der Auswertung bekommt jedes Sidecar-Segment ohne
  Notizpaar, dessen Anfang auf **keiner** Notiz mit Marke liegt (also ein früher selbst
  gesetzter Abschnitt), einmalig sein Paar Grenz-Notizen (`core.abschnitte.nachtragen`);
  Timer-Segmente bleiben, wie sie sind (ihre Grenzen sind schon Notizen).

## 3. Live (Reihe B)

- In der Karte der Hauptkurve über den Breitenknöpfen das Klappfeld **„Abschnitte · n“**:
  Kopfzeile mit Pfeil und dem Knopf **„Abschnitt: Start“**; darunter die **Chip-Zeile**
  (Ganze Messung · je Abschnitt) — sie bleibt auch eingeklappt stehen; darunter die
  **Liste** (Name, von–bis, Dauer), die ab `notizen_zeilen` Zeilen rollt (dieselbe
  Einstellung wie die Notizen).
- „Abschnitt: Start“ setzt die Start-Notiz bei jetzt (Name: Vorschlag aus den gespeicherten
  Überschriften, eigener Text, oder „Abschnitt n“) und wird zu **„‹Name› · Ende“** mit
  laufender Zeit; der Tipp darauf setzt die Ende-Notiz. Nur ein eigener Abschnitt läuft
  zugleich (ein zweiter Start beendet den ersten).
- Ein Chip rückt das Fenster auf den Abschnitt (Breite = Dauer, mindestens 1 min).
- `Messlauf.abschnitt_markieren(spur=<Kennung>)` reiht die Grenzen wie beim Timer ein —
  das Sidecar entsteht beim Speichern wie bisher, mit `id` = Kennung und `rand`.

## 4. Auswertung (Reihe C)

- Beim Laden: Abschnitte = Sidecar-Segmente **zusammengeführt** mit den Notizpaaren
  (`core.abschnitte.zusammenfuehren`): Kennung ↔ `id`; Name, Grenzen, Kopf und Endteil aus
  den Notizen, wo es sie gibt. Segmente ohne Paar und ohne Marken-Notiz am Anfang →
  Notizpaar nachtragen (einmal, `metadaten_schreiben`).
- Klappfeld wie live: eingeklappt bleibt die Chip-Zeile, Liste und Werte klappen zu; die
  Liste rollt ab `notizen_zeilen`.
- **Bereichseditor**: wie heute (Anfang/Ende, Pfeile an den Rand, ±1/±5 s, An Notiz). Neu
  ein Knopf **„Kopf · Endteil“**; erst er blendet die Zeile ein: zwei Knöpfe ⟷ mit dem
  Wert („−2:00“ / „+5:00“), dazwischen der Rechenbereich. Ein Tipp öffnet ein Blatt mit
  Rädern (Minuten, Sekunden, wie `zeit_stellen`), Vorzeichen davor/innerhalb und Tippfeld
  („−2:00“, „5:00“, „300“); Schnellwahl −5 · −2 · −1 · 0 · +1 · +2 · +5 · +10 min. In der
  Kurve liegt der Rechenbereich als blasser Balken unter dem Kernbalken.
- **Speichern** eines eigenen Abschnitts schreibt die Notizen (Start, Ende, Marke mit
  Kopf/Endteil) und danach das Sidecar; eines Timer-Abschnitts die Marke seiner Start-Notiz
  (Kopf/Endteil) und das Sidecar. Löschen entfernt Paar und Segment.

## 5. Schritte — alle gebaut am 27.10.2026 (hrv-core 74d00f6, Gerätetest T82)

1. hrv-core: `MARKE_FELDER` + `kopf_s`, `endteil_s`; `Abschnitt.kopf_s/endteil_s/rechenbereich`;
   `Grenze.id/kopf_s/endteil_s`; `spuren_speichern` liest Kennung und Ränder aus der Marke;
   Sidecar-Feld `rand`; `paare_aus_notizen`; `docs/formate.md`; Tests. Ref anheben.
2. App `core/abschnitte.py`: Kennung, Start-/Ende-Marke, Text, offener Abschnitt,
   `zusammenfuehren`, `nachtragen` (Doctests, ohne flet).
3. Live: Klappfeld, Start/Ende-Knopf, Chips, Liste (`Messlauf.abschnitt_starten/beenden`).
4. Auswertung: Zusammenführen, Nachtragen, Editor mit Kopf/Endteil, Rechenbereich in Werten
   und Kurve, Liste rollt, Chips bleiben.
5. Vertrag §4/§9b, Katalog (P86 → Entschieden, Gerätetest), Bildergeschichte Reihe C.

## 6. Was anders kam als geplant

- Die Zeile „Kopf · Endteil“ steht im Editor hinter einem **Knopf** und erscheint erst
  auf Tipp (Ben: „erst auf Buttonklick erscheinend“); ist ein Rand gesetzt, ist sie gleich
  da. Ein Tipp auf einen der beiden Knöpfe ⟷ öffnet ein **Blatt** (`ui/components/
  abschnitte.rand_blatt`): Richtung davor/danach (+) · innerhalb (−), Räder für Minuten
  und Sekunden, Tippfeld, Schnellwahl — kein Menü.
- **Ein** Rechenbereich je Abschnitt — Liste, Analysefenster „Abschnitt“ und der blasse
  Balken in der Kurve; keine Tabelle Kopf · Abschnitt · Endteil (Ben: „Keine 3 separaten
  Bereiche“).
- Das Nachtragen alter eigener Abschnitte geschieht beim Laden im Thread (`_laden`), nicht
  in der Ansicht; ein Segment gilt als Ablauf-Abschnitt, wenn sein Anfang auf **irgendeiner**
  Notiz liegt (auch „Aus Notizen …“), nicht nur auf einer mit Marke.
- Ein laufender eigener Abschnitt steht live von der ersten Sekunde an in Chip und Liste
  (`paare_aus_notizen` ohne Mindestdauer für Offene).
- Eine Leistungs-Notiz (`person/leistung`, `person/abschluss`) bleibt aus der Notizliste;
  die Grenz-Notizen der Person stehen darin (`messung_detail._ist_leistung`).
- Seit 28.10.2026 steht das Live-Abschnittsfeld auch quer: `components/live_abschnitte.LiveAbschnitte`
  ist ein Objekt für Live-Karte (Klappfeld) und Live-Vollbild (Seitenleiste neben den Notizen).

## 7. Notizen und Abschnitte gekoppelt (Ben, 12.11.2026)

Ben: „Am besten sind Abschnitte und Notizen direkt aneinander gekoppelt. Abschnitte sind
keine separate Information, sondern ergeben sich aus den Notizen … Das Edit der Abschnitte
muss schnell nachträglich möglich sein. Auch die Erstellung eines Abschnittes mit zwei
Zeiten, um z. B. Belastungen, die im Kalender rückverfolgbar sind.“ Und danach: „Die
Benennung muss gleich sein. Radfahren: Start; Radfahren: Marker (5km), Radfahren: Ende …
Abschnitt gilt von Marker bis Marker. Gelöschte Notiz X: Marker nimmt diese eine Trennung
weg. Wenn möglich alles ohne unsichtbaren Text … Notizen ohne zugehörigem Start/Ende werden
farblich markiert und ergeben beide keine Abschnitte.“ Die Ketten (Timer, Übung, km)
bleiben.

- **Der Text ist die Wahrheit** (`core.abschnitte`): eine **Gruppe** gleichen Namens aus
  „X: Start“, beliebig vielen „X: Marker“ und „X: Ende“. Ein Abschnitt gilt von Grenze zu
  Grenze; ohne Marker heißt er „X“, mit Markern „X (1)“, „X (5 km)“ — der Zusatz in
  Klammern, sonst die Nummer. Kopf und Endteil stehen im Zusatz der Notiz, die den
  Abschnitt beginnt: „X: Start (Kopf −2:00 · Endteil +5:00)“. Die Marke wird bei jedem
  Speichern daraus abgeleitet (`marken_aus_text`) und trägt darüber hinaus nur die Kennung.
- **Nichts gilt halb:** Start ohne Ende, Ende ohne Start, Marker außerhalb ergeben keinen
  Abschnitt und stehen in der Notizliste **rot** mit dem Grund (`verwaist`). Live läuft ein
  begonnener Abschnitt; Stopp und „Teil speichern“ setzen ihm die Ende-Notiz
  (`Messlauf._abschnitte_schliessen`). Ein zweiter Start gleichen Namens vor dem Ende
  lässt den ersten verwaisen.
- **Umbenennen:** Wer den Namen in der Start-Notiz ändert, benennt die Gruppe um — Marker
  und Ende ziehen mit. Wer nur eine andere Notiz der Gruppe umbenennt, löst sie heraus
  (rot).
- **Löschen:** Start- oder Ende-Notiz löschen fragt „Abschnitt löschen?“ und nimmt die
  ganze Gruppe; ein Marker geht wie jede Notiz und nimmt nur seine Trennung weg. Einen
  Abschnitt löschen (✕, Blatt): der einzige seiner Gruppe → die Gruppe; der erste → der
  erste Marker wird der Start; der letzte → der letzte Marker wird das Ende; einer in der
  Mitte → sein Marker geht, er fällt mit dem davor zusammen (`notizen_entfernen`).
- **Die Aufzeichnung folgt den Notizen sofort** (`abgleichen`,
  `messung_detail.abschnitte_nachziehen`), samt Sidecar.
- **Blatt „Abschnitt“** (bis 1.12.2026 `ui/components/abschnitt_blatt.py`, seit §9 im Editor): Name, Von, Bis als Dauer oder
  Uhrzeit, ±10 s / ±1 min, Kopf · Endteil, Löschen. Live: „+“ trägt nach, der Stift an der
  Zeile ändert, die Fahne setzt bei laufendem Abschnitt einen Marker
  (`Messlauf.abschnitt_setzen`/`abschnitt_marker`). Aufzeichnung: Menü → „Mit zwei Zeiten
  …“ und die Uhr an der Zeile; der Editor in der Kurve bleibt.
- **Messungen von früher:** Beim Öffnen kommen Kopf und Endteil aus der Marke in den Text
  (`raender_in_den_text`), getippte Gruppen bekommen ihre Marken; eine Grenz-Notiz, deren
  Text jemand frei geändert hatte, verliert die Marke (ihr Abschnitt bleibt als
  Sidecar-Segment, bis man ihn löscht).
- **Nicht gebaut:** Abschnitte eines Ablaufs (Timer, Übung) live ändern; ihr Kopf/Endteil
  steht weiter in der Marke ihrer Start-Notiz. „Aus Notizen …“ bleibt.
- Gerätetest T127.

## 8. Korrekturen vom 19.11.2026 (Katalog P228, Gerätetest T153)

Ben: „Abschnitte und Notizen sind aneinander gekoppelt: wenn Abschnitte gelöscht werden, sollen
auch die zugehörigen Notizen mit gelöscht werden.“ — „wenn man in die Kurve klickt und
links/rechts wischt, passiert es schnell, dass die Markierungen für die Notizen verschieben …
nur, wenn der Button ‚In Kurve‘ aktiv ist.“ — „das Setzen eines neuen Abschnittes mit ‚+‘
braucht ein besseres Namensmenü … gemerkte Ausdrücke, die vorgeschlagen werden beim Tippen …
so 4–5 Buttons … Favoritenfunktion.“

- **Löschen nimmt die Notizen mit — auch bei Abschnitten eines Ablaufs** (Timer, Übung,
  Einheit, Workout, km; in der Aufzeichnung, ✕ und „Alle löschen“): die Notiz mit Marke auf
  dem Anfang (liegen dort mehrere, die mit seinem Namen) und eine Notiz auf dem Ende, die nur
  beendet („Planke: Ende“, „Timer fertig“) — nie die, mit der in der Kette der nächste beginnt;
  was an derselben Stelle einem anderen Abschnitt gehören könnte, bleibt
  (`core.abschnitte.ablauf_notizen`). Die Rückfrage nennt die Notizen, „Rückgängig“ holt sie
  zurück. Leistungen und Notizen ohne Marke („Aus Notizen …“) bleiben. Bei eigenen Abschnitten
  galt das schon (§7).
- **Marken ziehen nur mit „In Kurve“** (`Notizfeld.greifen`): Ohne „In Kurve“ folgt keine
  Marke dem Finger, die Geste blättert die Kurve. Mit „In Kurve“ (in der Eingabe einer Notiz)
  folgt nur deren Marke, und nur, wenn die Geste an ihr beginnt; danach ist „In Kurve“ aus wie
  nach einem Tipp, gespeichert wird mit ✓. Gilt in HRV- und HF-Vollbild und in der
  Aufzeichnung (hochkant zog man nie).
- **Gemerkte Namen** (Migration 072, eine **eigene Liste** neben den Überschriften): Ben
  wählte danach „das alte Muster für beide“ — der Name eines Abschnitts setzt sich wie die
  Überschrift im Titel-Blatt, aus **einem** Baustein (`components/namenwahl.Namenwahl`, auch
  im Titel-Blatt): Feld mit Vorgabe, darunter die Liste (📌 angeheftete zuerst, dann die
  zuletzt vergebenen), Tippen filtert („enthält“), Antippen übernimmt, ✕ nimmt heraus,
  „„…“ merken“ nimmt Neues auf, höchstens sieben Zeilen und „+n weitere“, feste Höhe ab dem
  Öffnen; keine Knöpfe. **Angeheftet** wird unter Einstellungen → HRV-Messung →
  **Abschnittsnamen** (dieselbe Seite wie „Überschriften“, `views/einstellungen_hrv_titel.py`).
  Gemerkt wird jeder vergebene Name (der der Gruppe, nie die bloße Vorgabe „Abschnitt 3“). Die
  bisherigen Überschriften kamen einmalig als gemerkte Namen hinein. Gilt für „Abschnitt:
  Start“, „+“ live und „Mit zwei Zeiten …“ in der Aufzeichnung. Eine erste Fassung mit bis zu
  fünf Favoriten als Knöpfen (☆ in der Zeile) hat Ben am selben Tag verworfen.
- **Zeiten im Blatt „Abschnitt“ je Feld** (Ben: „‚Von‘: Button/Schalter für Uhrzeit/Dauer
  direkt neben der Zeit. ‚Bis‘: hier braucht es 3 Möglichkeiten: Uhrzeit, Dauer der Messung,
  Länge des Abschnittes“): Neben „Von“ ein Knopf ⇄, der die andere Schreibweise nennt
  (Uhrzeit ⇄ Messdauer); unter „Bis“ die Wahl **Uhrzeit · Messdauer · Länge** — „Länge“ ist
  das Ende ab „Von“ (`core.zeitangabe.LAENGE`, `bis_text`/`bis_lesen`). Mit „Länge“ rückt das
  Ende mit, wenn sich „Von“ ändert (getippt oder ±); sonst bleibt es stehen. Ohne Startzeit
  der Messung gibt es keine Uhrzeit. Die Zeile darunter heißt „Länge 30:00“ (vorher „Dauer“).
  Der gemeinsame Schalter Uhrzeit/Dauer über beiden Feldern ist weg.
- **Eine Marke je Augenblick** (`docs/plan_einheit.md` §4): Eine Uhr, die einer Übung später
  beitritt, setzt keine eigene Marke („Kniebeuge: Start“ hat Vorrang); ein Timer allein mit
  Klammer setzt nur „‹Name›: Start“; „Abschnitte in die HRV-Messung“ gilt auch in der Einheit.
- **Offen:** Live lassen sich Abschnitte eines Ablaufs weiter nicht löschen, und wer live eine
  Notiz eines Ablaufs löscht oder verschiebt, lässt dessen Grenze stehen (sie liegt im
  Messlauf, `_grenzen`, nicht in der Notiz). Das Takt-Paar eines Atemtakts („Takt …: Start“)
  steht weiter neben „Planke: Start“ — es ist Teil des Vertrags §15.

## 9. Abschnitte ergeben sich aus den Notizen — auch die eines Ablaufs (Ben, 1.12.2026, P237)

Ben: „die Abschnitte sollen eine Sonderfunktion der Notizen sein, d.h. die Abschnitte ergeben
sich aus den Notizen. Abschnitte sind eine handlichere Umgebung um diese Notizen zu
bearbeiten“ — und zum Editor: „Gleiche die Live-Messung an den nachträglichen Edit bei
Messungen … Startzeit muss als Messzeitpunkt und Uhrzeit und das Ende zusätzlich als Länge
benannt sein können.“ Skizzen: https://claude.ai/artifact/5CaTj2zgUvhBhVRoRFJojX.

**Das Modell.** Was §7 für eigene Abschnitte festlegte, gilt jetzt für alle: Ein Abschnitt
ist, was die Notizen ergeben — live, beim Speichern und in der Aufzeichnung dieselbe Rechnung
(`core.ablauf_abschnitte.stuecke`). Es gibt keine Grenze mehr ohne Notiz (`Messlauf._grenzen`
entfällt), und das Sidecar wird nur noch aus den Notizen geschrieben (für praxis_gui).

- **Ketten eines Ablaufs** (Timer, Übung, Einheit, Workout, km): je Spur der Marke eine Kette;
  jede Notiz, die einen Abschnitt beginnt, beendet den vorigen, eine Ende-Notiz („Planke:
  Ende“, „Timer fertig“, „Timer angehalten“) beendet nur. Der Name kommt aus dem **Text**:
  „Planke: Start“ → „Planke“, „Timer „H“: Halten (Runde 1/3)“ → „Halten (Runde 1/3)“; ein
  „weiter“ setzt den angehaltenen Abschnitt unter seinem Namen fort; ein km-Abschnitt heißt
  nach seinem Ende („km 1“ beginnt „km 2“).
- **Eine Notiz je Augenblick — Variante A** (Ben, 1.12.2026: „Mach A“): Beginnt die Uhr einer
  Übung (oder einer Einheit mit Klammer) mit ihr, nennt die Start-Notiz den ersten Abschnitt
  der Uhr sichtbar mit: **„Planke: Start · Halten (Runde 1/3)“**. Die Stoppuhr nennt sich
  nicht — ihr Abschnitt deckte sich mit dem der Übung und entfällt. **Ebenso ein Timer mit
  einem Abschnitt und einer Runde** (Ben, 2.12.2026, „Nimm B“; Zeitleiste `einzig`): „Atmung:
  Start“, nicht „Atmung: Start · Atmen“ — bis er sich von der Übung unterscheidet. Dann bekommt
  die Start-Notiz den Zusatz nachträglich (`Messlauf._einzig_pruefen`): bei der ersten Pause
  („Planke: Pause“ … „Planke: weiter“) oder wenn sein eigenes „Timer fertig“ mehr als 5 s vor
  dem Ende der Klammer steht (nur in einer Einheit mit Klammer — in einer Übung ist das Ende
  der Uhr still und fällt mit „Planke: Ende“ zusammen, auch mit Überzeit). Das Ende der Uhr in der
  Übung bleibt ohne Notiz: „Planke: Ende“ (jede Ende-Notiz derselben Einheit) beendet sie.
  Läuft eine Uhr vor der Übung aus, reicht ihr letzter Abschnitt darum bis „Planke: Ende“.
- **Strecke:** Der erste Kilometer beginnt an der Start-Notiz der Einheit, ohne sie am Anfang
  der Messung; der letzte endet an ihrer Ende-Notiz oder am Ende der Messung — keine neue
  Notiz.
- **Leistungen** (`person/leistung`): Der erste Satz einer Einheit ohne „‹Übung›: Start“
  beginnt ihren Abschnitt, „‹Übung›: fertig“ (`person/abschluss`) beendet ihn.
- **„Aus Notizen …“** macht gewählte Notizen zu einer **Kette** (Marke `person/kette`,
  Spur `kette`): jede beginnt einen Abschnitt, benannt nach ihr, bis zur nächsten; „Timer
  fertig“ beendet nur. Vorher entstanden dort Abschnitte nur im Sidecar.
- **Kennung:** Ein Abschnitt einer Kette heißt im Sidecar nach Spur und Stelle in der Kette
  (`seg-` und acht Zeichen, immer gleich gerechnet) — live, gespeichert und geöffnet dieselbe.
  Eigene Abschnitte behalten ihre Kennung aus der Marke.

**Bearbeiten heißt Notizen bearbeiten** (live wie in der Aufzeichnung, jeder Abschnitt):

- Anfang/Ende verschieben = die Notiz verschieben, die ihn beginnt bzw. beendet. In einer
  Kette ist das Ende eines Abschnitts der Anfang des nächsten — er rückt mit; eine Notiz, die
  zwei Abschnitte begrenzt („Planke: Start · Halten …“), rückt für beide.
- Umbenennen = den Text ändern: „Planke: Start“ und „Planke: Ende“ zusammen, beim Zusatz nur
  der Teil hinter „·“, beim Timer die Notiz. Nicht umbenennbar: km-Abschnitte (sie heißen
  nach dem Kilometer), das Stück nach „weiter“, der Abschnitt einer Leistung.
- Löschen nimmt die Notizen, die nur ihn begrenzen (wie §8); begrenzt eine auch einen
  anderen, bleibt sie und verliert nur seinen Teil (aus „Planke: Start · Halten …“ wird
  „Halten (Runde 1/3)“ der Uhr). Ein Zusatz-Abschnitt löschen streicht nur den Zusatz.

**Der Editor** (eine Komponente für live und Aufzeichnung, das Blatt „Abschnitt“ geht darin
auf — P237 (a)): Name (Namenwahl), **Anfang** als Messzeit und Uhrzeit, **Ende** als
Messzeit, Uhrzeit und **Länge**; jeder Wert antippen und eintippen. Gewählt ist **Anfang,
Ende oder Dauer** (P237 (c)): Tippen und Ziehen in der Kurve und die Schritte bewegen die
gewählte Grenze; mit „Dauer“ rückt der ganze Abschnitt, die Länge bleibt. Schritte in einer
Zeile −1 min · −10 s · −1 s · +1 s · +10 s · +1 min, auch auf schmalen Handys (Zahl groß,
Einheit darunter, P237 (d)). „+“ öffnet denselben Editor für einen neuen eigenen Abschnitt.

**Messungen von früher** (beim Öffnen, `core.ablauf_abschnitte.nachziehen`, einmal und
schreibend wie `nachtragen`):

- Das Sidecar-Segment einer stillen Uhr am Anfang einer Übung bekommt seinen Zusatz an der
  Start-Notiz; die stille Stoppuhr (deckungsgleich mit der Übung) entfällt.
  Auch das eines Timers mit einem Abschnitt behält ihn: Aufzeichnungen von vor dem 2.12.2026
  bleiben, wie sie waren.
- Segmente, deren Anfang auf einer Notiz ohne Marke mit ihrem Namen liegt („Aus Notizen …“,
  Timer ohne Einheit), machen diese Notizen zur Kette.
- Ein Abschnitt eines Ablaufs, den man nur im Sidecar verschoben hatte, gibt seine Lage an
  die Notizen (gleicher Name, gleiche Zahl; nie über eine Notiz, die noch etwas anderes
  begrenzt). Einer, den man vor dem 19.11. gelöscht hatte (Notizen da, Segment weg), behält
  seine Notizen, aber sie ergeben nichts mehr (die Marke verliert ihre Spur).
- Was dann noch im Sidecar steht und keiner Notiz entspricht, bekommt wie bisher sein
  Notizpaar (`grenznotizen`).

**Gebaut am 1.12.2026** (Zweig `abschnitte-aus-notizen`): Rechnung `core/ablauf_abschnitte.py`
(`stuecke`, `verschieben`, `umbenennen`, `entfernen`, `geht_mit`, `raender_setzen`,
`nachziehen`, `sidecar_schreiben`); `Messlauf._grenzen` entfällt, `Messlauf.stuecke`,
`stueck_aendern`, `stueck_loeschen`; Editor `ui/components/bereich.py` (drei Schreibweisen,
Anfang · Ende · Dauer, sechs Schritte) und `ui/components/messabschnitt_editor.py` (Name mit
gemerkten Namen als Blatt, Kopf · Endteil, Knöpfe) — live (`live_abschnitte.py`, Stift und ✕
an jeder Zeile) und in der Aufzeichnung (`messung_detail.py`); das Blatt
`ui/components/abschnitt_blatt.py` und der Menüpunkt „Mit zwei Zeiten …“ sind weg. Was anders
kam:

- Ein getippter **Anfang hinter dem Ende** schiebt das Ende mit (die Länge bleibt) — beim
  Nachtragen tippt man den Anfang zuerst; ein Ende vor dem Anfang meldet sich.
- Die **gemerkten Namen** öffnen sich aus dem Namensfeld als Blatt (☰ neben dem Feld): Die
  Liste ist bis zu sieben Zeilen hoch, im Editor unter der Kurve wäre das zu viel.
- Die **Kennung** eines Abschnitts einer Kette zählt nach seiner Stelle: Wer einen löscht,
  gibt dem nächsten dessen Kennung (praxis_gui rechnet dessen Werte ohnehin neu, die Grenzen
  haben sich bewegt).
- Löschen einer Übung, deren Start-Notiz die Uhr mit beginnt: Die Notiz bleibt als die des
  ersten Abschnitts der Uhr, „Planke: Ende“ als „Timer fertig“ — die Abschnitte der Uhr
  bleiben, wie sie waren.
- Gerätetest T167.

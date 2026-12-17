"""Hilfefenster — überall derselbe Text je Thema.

- **Notation** (`NOTATION_MD`): steht auch in `docs/notation.md`; wer die
  Notation ändert, ändert beide Stellen.
- **Varianten und Pakete** (`UEBUNGEN_MD`): die allgemeine Erklärung, die
  früher in jeder Übung stand (Ben, 14.10.2026: dort redundant). Ausführlich
  in `docs/datenmodell.md` (Varianten) und `docs/uebungspakete.md`.
- **Atemfrequenz und Atemübung** (`ATMUNG_MD`, Ben 17.10.2026): was „unter 8/min“
  und der Knopf „Atemübung“ heißen. Kommt in die Hilfedatei (Katalog A3); die
  Rechenvorschrift steht in hrv-core (`hrv_core/atmung.py`).
- **Varianten** (`VARIANTEN_MD`, Ben 21.10.2026): was das Etikett neben „Notiz“ heißt —
  neben dem Symbol steht kein Wort, die Erklärung kommt in die Hilfedatei (Katalog A3).
- **Parameter, Uhr, Symbol** (`PARAMETER_MD`, `UHR_MD`, `SYMBOL_MD`, Ben 2.11.2026: „Erklärtexte
  in das i, um die Übung weniger überladen zu halten“): die Texte, die bis dahin unter jeder
  Überschrift von „Übung bearbeiten“ standen.
- **Beschleunigungssensor** (`BESCHLEUNIGUNG_MD`, Ben 4.11.2026, `docs/plan_beschleunigung.md`
  §3.4): was gemessen wird, welche Geräte es können, dass es ein Prototyp ist, dass im Alltag
  nur Ergebnisse gespeichert werden — und wohin die Wiederholungen ohne eigenen Parameter gehen.
- **GPS** (`GPS_MD`, Ben 13.11.2026, `docs/plan_gps.md` §12): was die Karte „GPS“ einer Übung
  einschaltet, was die Rechenart bestimmt und wofür die Tempo-Stufen da sind.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from trainingsapp.core.experimentell import DFA, HINWEIS, WORT

NOTATION_MD = """\
**Je Satz** (Wiederholungen, Haltezeit)

| Eingabe | Bedeutung |
|---|---|
| `30` | ein Satz mit 30 |
| `3x15` | drei Sätze mit je 15 |
| `15/15/20` | drei Sätze, einzeln |
| `2x15/20` | zwei Sätze 15, dann ein Satz 20 |
| `+20` | einen Satz 20 anhängen |

Anzeige: `3x15`, `30` oder `15/15/20`, dazu die Summe.

**Im Plan** tippst du nur Zahlen: Chips wie `+15` hängen einen Satz an, darunter
**Sätze × Wert** (`3` × `15`) — leer bei Sätze heißt einer. Die Handy-Tastatur
für Zahlen hat kein „x“; beim Korrigieren eines Eintrags (Tafel „Heute
geleistet“ antippen) trennt dort das Komma die Sätze: `15,15,20`.

**Zeiten**: `30` = 30 s, `1:30` = 90 s, `2min`, `1:30:00` mit Stunden. Je Satz wie
oben: `3x30`, `45/60/30`. `0` oder leer = ohne Zeit — gemacht, aber kein Punkt auf der Kurve.

**Grenzen**: höchstens 100 Sätze, Zeiten bis 48 h, Werte bis 100 000 — darüber
meldet das Feld einen Fehler.

**Einzelwerte**: Gewicht `40` oder `40kg`, Strecke `500` (m) oder `2km`, Winkel `45`,
Skala `0` bis `10` — eine Linie mit Wertefenster: ziehen, tippen oder die Zahl
eingeben; im Plan trägt das Loslassen ein, im Formular der Haken. Dezimal mit Punkt
oder Komma (`12,5`); in Satzlisten trennt das Komma Sätze, also dort `12.5`.

**Menge oder Ausprägung**: Wiederholungen und Zeiten werden addiert (3 × 50 = 150).
Winkel, Gewicht und Seite wählst du vorher aus — sie trennen: Wandsitz 45° ist
nicht Wandsitz 90°. „Gemacht“ ohne Werte zählt als *abgehakt* (leerer Haken).
Ja/Nein, Skala und Freitext gelten für den offenen Eintrag — sie trennen nicht.

**Varianten** (Liegestütz kurz und lang) stehen ganz oben in der Ausführung und werden
getrennt gezählt: kurz +30, lang +15, kurz +30 ergibt „kurz 60“ und „lang 15“. Das
**Etikett** neben „Notiz“ setzt die Variante des offenen Eintrags, auch nachträglich,
und legt eine neue an.
"""

VARIANTEN_MD = """\
**Varianten** sind Ausführungen derselben Übung — Liegestütz kurz und lang, Planke
Unterarm, gestreckt, seitlich. Sie gehören zur Übung und werden **getrennt gezählt**:
400 kurze sind etwas anderes als 400 lange. Im Tag und im Tagebuch hat jede Variante
ihre eigene Zeile, in der Kurve ihre eigene Linie; „Zusammen“ blendet die Summe dazu.

**Beim Üben** stehen die Varianten oben in der Ausführung, neben Gewicht und Seite. Die
gewählte gilt für jeden Eintrag, bis du umschaltest — je Ausführung sammelt sich ein
Eintrag, solange er offen ist. Das **Etikett** neben „Notiz“ setzt die Variante des
offenen Eintrags, auch nachträglich, und legt eine neue an. Uhr, Timer und
Plan-Ablauf tragen die gewählte Variante mit ein.

**In der Übung** (Bearbeiten → Varianten) bekommt jede Variante einen Namen, ein Symbol
oder ein Kürzel bis drei Zeichen und eine Beschreibung. Passen nicht alle Namen in eine
Zeile, zeigt die Ausführung nur die Symbole — Name und Beschreibung der gewählten stehen
darunter. Umbenennen kann die bisherigen Einträge mitnehmen; Entfernen lässt sie, wie
sie sind.

**Im Plan** steht die Zeile in jeder Planübung; unter „Im Plan einstellen“ schaltest du
sie für eine Planübung aus. Das Ziel der Übung kann eine Variante vorgeben („Ziel-Variante“
unter den Varianten).
"""


PARAMETER_MD = """\
**Parameter** sind, was du beim Üben als geleistet antippst — in jedem Plan (weniger stellst
du in „Im Plan einstellen“ ein). Oben die Knöpfe: ein Tipp schaltet einen Parameter ein oder
aus. Darunter je eingeschaltetem Parameter seine Karte.

**Name**: Jeder Parameter trägt in dieser Übung seinen eigenen Namen — „Haltezeit“ darf
„Hängen“ heißen, die Skala „Anstrengung“. Die Einheit bleibt.

**Chips** sind die Werte, die beim Üben als Knöpfe stehen (`+15`, `45°`). Angetippt =
angeboten; „eigener“ ergänzt einen Wert; ein nicht gewählter Chip hat ein ✕ und verschwindet
damit aus der Wahl — ein eigener für immer, ein Vorschlag des Vorrats (10, 15, 20) steht beim
nächsten Öffnen wieder da. Ohne gewählten Chip gibt es beim Üben nur das freie Feld.

**Sätze** (bei Wiederholungen und Haltezeit): an = Eingabe je Satz (3 × 15); aus = eine Zahl
je Eintrag („263 Liegestütze heute“), angezeigt wird die Summe.

**Menge oder Ausprägung**: Wiederholungen und Zeiten werden addiert (3 × 50 = 150). Winkel,
Gewicht und Seite wählst du vorher aus — sie trennen: Wandsitz 45° ist nicht Wandsitz 90°.
Ja/Nein, Skala und Freitext gelten für den offenen Eintrag — sie trennen nicht.

**Ziel**: Was auf der Karte unter „Ziel“ steht (3 × 15, 45 s), trägt „Wie geplant“ beim Üben
mit einem Tipp ein. Es gilt in jedem Plan, der kein eigenes hat — in „Im Plan einstellen“
kann ein Plan abweichen. Leer heißt: kein Ziel.
"""

UHR_MD = """\
**Uhr** heißt Stoppuhr (zählt vorwärts) oder Timer (zählt herunter, ein oder mehrere
Abschnitte). **Uhr beim Üben** aus: keine Uhr in der Übung — „Gemacht“ hakt nur ab.

**Zeit der Uhr zählt**: Jeder Lauf ist ein Satz im offenen Eintrag — als **Haltezeit** (je
Satz) oder als **Zeit** (gesamt), das stellst du unter „Zählt als“ ein, sobald die Übung
Haltezeit hat; ohne Haltezeit zählt die Uhr immer als Zeit. Beim Üben schaltest du „zählt“
in der Zeile für jetzt um. Aus: Läufe tragen nur „gemacht“ ein.

**Timer**: Der erste Timer der Übung ist die Vorgabe; ein Plan kann in „Im Plan einstellen“
oder im Uhrenplan (Plan bearbeiten → Uhren) einen anderen nehmen. Teile (Vorbereitung,
Training, Cooldown), „zählt“ und Takt je Abschnitt stellst du im Timer-Editor ein — er
speichert vorher die Übung. „Timer hinzufügen“ legt einen neuen an oder übernimmt eine
**Vorlage** aus dem Timer-Werkzeug (Pille „Timer“ oben) als Kopie.

**Zeit stellen**: Ein Tipp auf eine Zeit öffnet überall dasselbe Blatt — Räder für Minuten
und Sekunden, Tippfeld und die Schnellzeiten aus den Einstellungen. **Mit Abschnitten …** führt
für jetzt ins erweiterte Fenster: Abschnitte, Runden, Takt — gespeichert wird nur mit „Als Timer
der Übung speichern …“.

**Knöpfe** einer laufenden Uhr, überall gleich: **Pause · Weiter** halten an und setzen fort,
**Nächster** springt zum nächsten Abschnitt, **Fertig** beendet und trägt ein, **Abbrechen**
beendet ohne Eintrag.
"""

TAKT_MD = """\
**Ein Takt** ist eine Folge von Phasen — jede mit Namen, Sekunden, Art und Klang — die als
Schleife läuft, solange die Uhr läuft: *ein · halten · aus · halten*, *ab · halten · auf* oder
ein einzelner Metronomschlag.

- **Art** sagt, was die Phase bedeutet: *Einatmen*, *Ausatmen*, *Halten* (Atmung) oder *Ab*,
  *Auf* (Bewegung), sonst *Frei*. Die Auswertung der Messung liest später die Soll-Phasen
  daraus; der Name ist nur die Anzeige.
- **Tempo** (0,5×–2×) dehnt oder rafft alle Phasen. Während die Uhr läuft, wirkt der Regler
  sofort und nur für jetzt — gespeichert wird über das Blatt („In die Übung“, „In den
  Abschnitt“, „In die Bibliothek“).
- **Wo er gilt:** an der Übung überall, wo sie geübt wird; an einem Timer-Abschnitt nur
  dort (vor der Übung); über den Takt-Knopf an der Uhr „für jetzt“ (geht vor allem anderen).
- **Takt zählt:** Ist der Schalter an (bei den Bewegungs-Vorlagen von Haus aus), ist jede
  volle Runde eine Wiederholung — auch ohne Sensor und ohne Stoppuhr-Zeit. Die Zahl steht als
  „Takt 12“ in der Zählzeile, ±1 korrigiert sie, „Fertig“ trägt sie ein; sie ist eine Vorgabe,
  keine Messung. Zählt der Sensor, zählt er — der Takt steht daneben („Takt 12 · Sensor 11“).
- **In der Messung:** Läuft eine Aufnahme, bekommt ein Atemtakt Beginn und Ende als Notiz,
  das Protokollfeld „Atmung“ wird „getaktet“, und die Soll-Phasen stehen neben den
  gemessenen im Beiwerk — die Auswertung zeigt Soll gegen Ist.
- **Bewegung** (Reiter Uhr in „Übung bearbeiten“): Die Karte zeigt alles, was der Fokus als
  Bewegung spielt — aus dem Paket, eine Bilddatei der Übung oder ein eigenes Bild (auch ein
  GIF) —, mit Herkunft und Laufart; die Vorgabe zeigt der Fokus zuerst. Eine Bildfolge läuft im
  Takt: **hin und zurück** („ab“ vorwärts, „auf“ rückwärts) oder als **Umlauf** mit Wendepunkt
  (Schulterkreisen: „ab“ bis zum Wendepunkt, „auf“ über den Rückweg zum Anfang). „halten“
  bleibt stehen, wo die vorige Phase aufgehört hat. Zwei Phasen derselben Richtung teilen sich
  den Weg nach ihrer Dauer: *ab 2 · halten 1 · ab 1 · auf 2* geht zwei Drittel hinunter, hält,
  geht den Rest und wieder hoch. Ein GIF läuft als Schleife mit eigenem Tempo.

Die Vorlagen sind feste Zahlen ohne Wirkversprechen: Die App empfiehlt keine Rate aus
Messwerten.
"""

BESCHLEUNIGUNG_MD = """\
**Was gemessen wird:** Hat das verbundene Gerät einen Beschleunigungssensor, steht beim Üben
in der Karte „Eintragen“ der Knopf **„Wdh. zählen“**. Ab dem Tipp zählt der Sensor die
Wiederholungen aus der Bewegung — rückwirkend nichts, und erst ab dann läuft der Sensor (das
schont den Akku). **−1** und **+1** korrigieren, was er zählt; angezeigt und eingetragen wird
Sensor plus Korrektur. „Fertig“ und das Abhaken der Übung tragen die Zahl als Satz in den
offenen Eintrag; „Zählen abbrechen“, eine andere Übung oder eine Minute ohne Bewegung tragen
nichts ein — der Lauf steht dann unter „Läufe heute“ und lässt sich dort eintragen.

**Wiederholungen** zählt der Sensor in den Parameter der Art „Wiederholungen“. Hat die Übung
keinen, bringt das Zählen ihn mit: Der Eintrag bekommt die Wiederholungen dazu, die Übung
selbst bleibt, wie sie ist. Hat sie mehrere, wählst du unter „Zählt in“, welches.

**Bewegung** ist die Vorlage, nach der der Sensor zählt: **Automatisch** nimmt die
Hauptachse der Bewegung und passt zu jedem Gerät; **Kniebeuge** nimmt die Neigung des
Rumpfs (geprüft nur mit dem Brustgurt — an einem anderen Gerät zählt die Übung automatisch
und sagt es in der kleinen Zeile); **Liegestütz** ist eine Erwartung ohne Messdaten. Gezählt
wird immer am **Umkehrpunkt oben**: Eine Wiederholung ist vollendet, wenn du in die
Ausgangslage zurückkommst — die Zahl springt dann, nicht schon am tiefsten Punkt. Eine
**halbe** Wiederholung (deutlich weniger Weg als sonst) steht klein daneben („2 halbe“) und
zählt nicht; eine Wiederholung, die der Sensor zu früh meldete, nimmt er zurück (die Zahl
sinkt einmal), deine Korrekturen bleiben.

**Atmung** geht in jeder Übung, denn jede kann eine Atemkomponente haben; von selbst an ist
sie bei Übungen vom Typ „Atmung“. Ein Prototyp (hrv-core, `prototyp.atemzuege`) erkennt aus
der Atemwelle des Gurts die Atemzüge und die Phase jetzt (▲ einatmen, ▼ ausatmen) und nennt
die Rate je Minute, sobald ein halbes Minutenfenster ruhig und gleichmäßig war. Die Atmung
läuft nebenbei — Sätze, Chips und die Uhr berühren sie nicht — und bleibt als Beiwerk neben
der laufenden Messung; ins Tagebuch kommt davon nichts. Erprobt ist das mit dem Brustgurt
sitzend und liegend; langsames **und** flaches Atmen zählt der Prototyp noch unsicher.

**Geräte:** heute Polar H10 (Brustgurt) und Polar Verity Sense — bei der Verity Sense ist der
erste gezählte Satz zugleich die Probe. Verbunden genügt, eine Aufnahme braucht es nicht.

**Prototyp:** Das Verfahren ist noch in Entwicklung (hrv-core, `prototyp.wiederholungen`);
es zählt jede Wiederholung, sobald sie geschieht, eingestellt bisher an wenigen Sätzen eines
Menschen mit dem Brustgurt. Gespeichert
werden nur Ergebnisse — Wiederholungen je Satz mit ihren Zeiten und deine Korrekturen —, nie
die Rohdaten der Beschleunigung; die gibt es nur im Diagnosemodus. Entweder zählst du oder der
Sensor: Beides zugleich ist nur zum Prüfen gedacht (Diagnosemodus).
"""

SYMBOL_MD = """\
**Symbol oder Bild**: Ein Tipp auf das Symbol oben öffnet die Auswahl — die Symbole, oder
ein eigenes Foto aus der Fotoauswahl (verkleinert, ohne Ortsangabe) oder aus der Kamera.
Ein Foto zeigt die Übung überall rund statt des Symbols.

**Die Ablage** oben in der Auswahl sind alle eigenen Bilder. Ein Tipp nimmt eines für diese
Übung; das ✕ löscht es aus der Ablage — Übungen, die es trugen, zeigen wieder ihr Symbol.
Bilder bleiben auf diesem Gerät: nie im Paket, im Export oder in der Sicherung über das Netz.
"""


UEBUNGEN_MD = """\
**Kopien** — Wandsitz 45° und Wandsitz 90°, Liegestütz eng und weit: Der Knopf
„Kopie anlegen“ oben in den Übungsdetails legt eine eigene Übung an, die du dann
anpasst. Jede Übung hat im Verlauf ihre eigene Kachel.

**Pakete** — Übungen kommen über Pakete. Die mitgelieferten stehen im Paket
„Standard“, weitere (Qigong, Pilates, Yoga, eine Sammlung von jemand
anderem) importierst du im *Paketmanager* (Einstellungen oder unten im Katalog).
Aus welchem Paket eine Übung stammt, steht klein hinter ihrer Beschreibung.

Was du selbst anlegst oder kopierst, ist eine **eigene Übung** und gehört zu
keinem Paket — ein Import ändert sie nie.

Ein **Import** legt neue Übungen an und bringt die Übungen desselben Pakets auf
den Stand der Datei — was du an ihnen geändert hast, **bleibt**: die Beschreibung je
Abschnitt, Videos je Eintrag, alles andere je Feld. Fehlende Typen und Regionen kommen
mit. Einträge im Verlauf bleiben immer, wie sie sind.

**Mit dem Paket vergleichen** — Jede Übung eines Pakets kennt ihren Stand aus dem
Paket. Hast du sie geändert, steht hinter der Beschreibung „geändert“; unten in der
Übung (und im Paketmanager) zeigt „Mit dem Paket vergleichen“ je Abschnitt und Feld
beide Fassungen: **Paketfassung übernehmen** holt einen Teil, **Ganz auf Paketstand**
alles. „Neu im Paket“ markiert, wo ein Update deine Fassung behalten hat.

**Entfernen** — Im Paketmanager entfernst du ein Paket wieder: Seine Übungen
kommen in den Papierkorb und verschwinden aus den Plänen, Einträge bleiben.
„Wieder installieren“ oder ein neuer Import holt alles zurück.

Ein **Export** schreibt ausgewählte Übungen in eine Paketdatei zum Teilen — ohne
Einträge, Messungen oder Strecken.

**Eigene Pakete** — Im Paketmanager stellst du ein eigenes Paket zusammen: Übungen,
Pläne, Kurse (was ein Plan braucht, kommt mit). **Datei fürs Paket** an einer Übung oder
Planübung legt Videos, Fotos, Töne oder PDFs dazu — sie verlassen das Gerät nur ohne
Ortsangaben. „Exportieren und teilen“ schlägt die Version vor: die erste 1.0.0, danach je
nach Änderung klein, mittel oder groß. Wer das Paket hat, bekommt jede neue Fassung als
Update — was er selbst geändert hat, bleibt.

**Ergänzungen** — Ein Paket kann Übungen anderer Pakete ergänzen: Abschnitte, Videos,
Parameter, Ziel, Timer, Takt. Die Übung bleibt die ihres Pakets; neben einem ergänzten
Abschnitt steht klein, woher er kommt. Deaktivieren oder Entfernen nimmt die Ergänzung heraus
— was du selbst geändert hast, bleibt immer.

**Private Pakete** — Ein Paket kann verschlüsselt sein: Beim Import fragt die App nach dem
Code (8 Zeichen, du bekommst ihn getrennt vom Link). Danach merkt sie ihn sich und holt Updates
selbst; „Zugang anzeigen“ im Paketmanager zeigt Link und Code für ein zweites Gerät. Ein
eigenes Paket teilst du privat mit dem Schalter „Privat — nur mit Code zu öffnen“.
"""

ATMUNG_MD = """\
Die App liest die **Atemfrequenz aus dem Herzschlag**: Beim Einatmen schlägt das
Herz etwas schneller, beim Ausatmen langsamer (respiratorische Sinusarrhythmie,
RSA). Im Tachogramm ist das eine Welle — ihre Frequenz ist die Atemfrequenz, ihre
Höhe die Kachel „Atemschwankung“.

**Warum „unter 8/min“?** Im selben Signal steckt eine zweite Welle: die
Blutdruckregulation (Mayer-Welle) schwingt etwa alle 10 Sekunden — das sähe aus
wie 6 Atemzüge je Minute. Im Sitzen und besonders im Stehen ist sie oft stärker
als die Atemschwankung. Unter 8 Atemzügen je Minute ist aus dem Herzschlag allein
nicht zu unterscheiden, ob die Atmung oder der Blutdruck schwingt. Darum steht
dort normalerweise keine Zahl, sondern der Grund: „langsame Schwingung unter
8/min“.

**Atemübung an** heißt: Du sagst der App, dass du gerade bewusst langsam atmest —
etwa 6 Atemzüge je Minute (Resonanz- oder Kohärenzatmung). Dann zählt auch die
langsame Welle als Atmung, aber nur, wenn sie klar überwiegt (mindestens 70 % der
Schwankung liegen um ihren Gipfel) und der Herzschlag je Atemzug deutlich
schwankt (mindestens 50 ms zwischen kürzestem und längstem Abstand). Ist daneben
schnelleres Atmen deutlich zu sehen, gilt weiter das.

**Atemübung aus** (Vorgabe): Atemfrequenz nur ab 8/min.

Umschalten: live mit dem Knopf „Atemübung“, der bei langsamer Schwingung in der
Kachel Atemfrequenz erscheint, oder in den Einstellungen unter „HRV-Messung“ im
Abschnitt „Atmung“. Die Wahl gilt auch beim Ansehen von Aufzeichnungen.

**Wann gibt es keine Zahl?** Die App prüft, statt zu schätzen: genug saubere
Schläge, ein deutlicher Gipfel, einzelne Atemzüge von ähnlicher Länge, eine
spürbare Schwankung, mindestens drei Herzschläge je Atemzug und ein Puls unter
110 bpm. Passt etwas nicht, steht der Grund in der Kachel. Lieber keine Zahl als
eine falsche — die Werte beschreiben, sie bewerten nicht.
"""

HERZFREQUENZ_MD = f"""\
**Herzfrequenz-Sicht** (Ben, 29.10.2026). Die große Zahl ist die Herzfrequenz aus den
Schlagabständen — bei reinen Pulsgebern die des Geräts. Daneben der Anteil an deiner
**Herzfrequenzreserve**: Ruhe-HF = 0 %, HFmax = 100 %.

- **Ruhe-HF** kommt aus einem Eintrag, einer Morgenmessung (tiefstes 30-s-Mittel), einer
  Nacht (tiefstes 2-h-Mittel) oder dem Tagesfeld „Ruhepuls“. **HFmax** aus Ergometrie,
  Feld-Maximaltest, dem Feldmaximum deiner Aufzeichnungen (nach deiner Bestätigung) oder,
  als Startwert, aus der Formel 211 − 0,64 · Alter (Streuung ± 11 bpm). Welcher Wert gilt,
  entscheidet die genaueste vorhandene Quelle; „festsetzen“ pinnt einen Wert.
- **Bereiche** sind Stufen deiner Reserve — drei (an den Schwellen), fünf (Leitlinie),
  zehn (je 10 %) oder eigene. Helle Streifen an den Grenzen zeigen die Unsicherheit.
- **Zeit je Bereich** zählt für den Bezug Aufnahme, Abschnitt oder 5 min.
- **Erholung (HRR):** HF am Ende der Belastung minus HF nach 30 / 60 / 120 s. Woran und in
  welcher Haltung — nur gleiche Paare sind vergleichbar.
- **Schwellen** kommen aus Labor, Laktat, {DFA} ({WORT}; EKG-Gurt: HF, bei der α1 in einer
  Rampe durch 0,75 bzw. 0,5 geht) oder dem Talk-Test — sonst geschätzt. {HINWEIS}

**Wann die App dir Werte vorschlägt — und wann nicht.** Nie beim Üben, nie als Dialog. Nach
einer Aufnahme stehen in ihrer Auswertung unter „Vorschläge fürs Profil“ nur Zeilen mit
Knopf: Ruhe-HF nach einer Messung von 4–20 min, Nacht-HF nach einer Nacht (≥ 4 h zwischen
20 und 10 Uhr), HFmax nach einem Feldmaximum, Schwellen nach Talk-Test oder α1-Rampe. Gesetzt
wird nur, was du antippst. Messwerte gelten 14 Tage (Ruhe-HF), Tests 90 Tage, Labor ein Jahr;
danach rechnet die App mit dem letzten Wert weiter und zeigt sein Datum. Ob Infekt, Urlaub
oder Pause die Ruhe-HF verschieben, siehst du im Verlauf an der 7-Tage-Baseline — die App
fragt nicht nach.

**Signal über einer Grenze:** Wenn du willst, spielt die App leise einen Klang (Vorgabe
Klangschale), solange deine Herzfrequenz über einer Grenze liegt, die du selbst setzt —
höchstens alle 3 bis 10 s. Einstellungen → Herzfrequenz oder das Blatt „Fenster &
Darstellung“ der Herzfrequenz-Sicht; Lautstärke und Regler wie bei den Timer-Signalen.

Die App zeigt, wo du bist und warst. Sie bewertet nichts und gibt keinen Rat; die Bereiche
und das Signal sind deine Werte wie ein Timer. Einstellungen → Herzfrequenz.
"""

#: Thema → (Titel, Text, Tooltip des Knopfs)
#: Was die Knöpfe einer Planübung tun — im „?“ des Plans und der Einzelübung (Ben,
#: 7.11.2026: nicht mehr als grauer Text, kein eigenes i)
KNOPF_LEGENDE = """\
- **Gemacht** hakt nur ab.
- **Wie geplant** übernimmt das Ziel der Übung (oder des Plans).
- **Uhr** (Stoppuhr, Timer) stoppt die Zeit; „zählt“ heißt, sie geht als Satz in den Eintrag.
- **+Zahl** hängt einen Satz an, **Eintragen** nimmt Sätze × Wert.
- In der Zeile unter der Uhr: **Notiz** schreibt einen Satz ins Tagebuch, **Variante** setzt
  die Variante, **Uhr** stellt die Uhr dieser Übung, **Verlauf** zeigt die Kurve, **Info**
  öffnet die Übungsseite — die Pille **Timer** oben rechts ist das Werkzeug (Stoppuhr, Zeit,
  Vorlagen).
- **‹ ›** oder Wischen wechselt die Übung; **2/6** in der Mitte zeigt den Gesamtplan.
"""

PLAN_MD = KNOPF_LEGENDE + "\n**So wird eingegeben**\n\n" + NOTATION_MD

WORKOUT_MD = """\
**Workout** heißt: Der Plan läuft von vorn bis hinten durch, Übung für Übung mit ihrem Timer.

**Hart oder weich** — eine Haltung, vor dem Start wählbar, mit drei Folgen:
- **Hart**: Übungen folgen von selbst, Bedingungen gelten. Ist der Timer ab, beginnt sofort die
  nächste; fehlt die Bedingung, bleibst du bei der Übung (siehe „Bleiben“).
- **Weich**: Du gibst das Tempo — der Timer zählt ins Minus („−0:23“), bis du tippst;
  Bedingungen sind Vorschläge („Trotzdem weiter“ steht offen). Eingetragen wird die
  tatsächliche Zeit.
- Übungen ohne Timer warten in beiden Fällen auf „Fertig“.

**Weiter, wenn …** steht je Planübung („Im Plan einstellen“, Uhrenplan): *Zeit ab*,
*Wiederholungen* (Sensor, Takt oder von Hand eingetragen), *Wiederholungen in einer Zeit*,
*Skala* oder *Abhaken*. **Pflicht** heißt: „Weiter“ erst, wenn erfüllt — ein Inhalt (Text, Link)
erscheint erst dann. Abbrechen geht immer. Verzweigt der Plan (Reiter „Ablauf“), tragen die
**Wege** diese Bedingungen.

**Bleiben:** Ist die Zeit ab, aber die Bedingung nicht erfüllt, bleibst du bei der Übung — du
kannst noch eintragen (Wiederholungen von Hand, Skala), „Noch einmal“ üben, weich „Trotzdem
weiter“ (nie gegen eine Pflicht) oder abbrechen. Hart geht es von selbst weiter, sobald es reicht.
Übungen ohne Timer haben im Workout eine Stoppuhr — „Zeit ab“ heißt dort: „Fertig“ ist getippt.

**Gezeichneter Ablauf** (Plan bearbeiten → Ablauf): Statt der Kette folgt das Workout den
**Kanten** der Zeichnung. Jede Kante sagt, wann es diesen Weg geht — frei (Knopf), Zeit ab,
Wiederholungen, Skala ab einem Wert — und ob sie nur **angeboten** (Knopf betont) oder von
selbst **ausgeführt** wird. **Pflicht** sperrt die anderen Wege, bis sie erfüllt ist. „◀ zurück“
führt dorthin, wo du herkamst (Einschub: Dehnung bei Krämpfen, danach weiter). Eine **Frage**
ist ein Knoten ohne Übung: Skala wählen, es geht nach dem Wert weiter. Übungen, die nur über
einen Abzweig erreichbar sind, stehen unter „Bei Bedarf“ — sie kommen nie von selbst dran.
Gibt es **mehrere gleichwertige Wege** (mehrere freie, oder mehrere, deren Bedingung erfüllt
ist), fragt das Workout oben **„Wie geht es weiter?“** — hart wie weich, nach „Fertig“, am Ende
der Zeit und beim Überspringen; vorher geht es nicht weiter.

**Durcharbeiten:** Das Workout folgt dem Pfad ab dem Start — was heute schon
gemacht ist, zählt nicht. Endet es vorzeitig (⏹, Abbrechen), merkt es sich die Stelle: heute
steht im Start-Bild und auf „Heute“ **„Fortsetzen bei …“**, daneben „Von vorn“.

**Workout · Liste** oben wechselt den Modus. „Trainieren“ öffnet ein Workout (Plan-Editor: „Art
des Plans“) als Workout, eine Liste als Liste — das Symbol am Knopf zeigt es. In der **Liste**
übst du frei — bei einem Workout nur, was schon **freigeschaltet** ist: Was hinter einer
**Pflicht** liegt, ist gesperrt (🔒 „frei nach …“),
bis ein Workout die Pflicht einmal erfüllt hat, wie die Kapitel eines Kurses. Zurücksetzen geht
im Reiter „Ablauf“.

**Zurück** aus dem Workout führt in den Plan — die Uhr läuft weiter, oben „Fokus“ führt zurück.

Läuft eine Aufnahme, wird das Workout ein Abschnitt in ihr — die Übungen liegen darin.
"""

ABLAUF_MD = """\
**Liste oder Workout** (Reiter „Plan“, „Art des Plans“): Eine **Liste** hakst du frei ab — in
jeder Reihenfolge, ohne Bedingungen. Ein **Workout** führt Schritt für Schritt und hat den
Reiter **„Ablauf“**: Dort steht, wann es weitergeht und wohin.

Am Anfang **folgt der Ablauf der Liste**: Übung für Übung in ihrer Reihenfolge — eine neue
Planübung gehört dazu, Umordnen ordnet das Workout um. Sobald du im Ablauf etwas änderst (ein
Abzweig, eine Frage, ein anderes Ziel), ist es ein **eigener Ablauf**: Neue Planübungen stehen
dann in der Palette, bis du sie einsetzt.

- **Palette** oben: **alle Übungen** — zuerst die des Plans, jede einmal (**„2×“, „3×“**, wenn
  sie mehrfach im Plan steht, **„frei“**, solange sie nicht im Bild ist), hinter dem Strich
  der Katalog. **Suche** und **Filter** (Typ · Region · Paket) grenzen ein. Eine Kachel aus
  dem Katalog kommt beim Antippen oder Ziehen in den Plan und in den Ablauf. Eine Kachel
  bringt immer einen
  **neuen Knoten** ins Bild: **Antippen** (mit gewählter Übung im Bild: die neue kommt
  dahinter) oder **nach unten ziehen** — auf eine **Übung im Bild** (die neue kommt hinter
  sie) oder auf „Start“. Dabei kommt zuerst eine Planübung, die noch nicht im Bild steht —
  sonst kommt die Übung **noch einmal** in den Plan. Rechts neben der Leiste steht die Kachel
  **„Frage“**: antippen oder auf eine Übung ziehen setzt eine Frage dahinter.
- Im Bild ist **jede Verwendung ein eigener Knoten** mit ihrer **Nummer** (die Stelle in der
  Liste — sie ändert sich beim Umordnen, die Wege bleiben).
- **Verbinden durch Ziehen:** Jede Übung und jede Frage hat unter sich **ihren Punkt**. Zieh
  ihn auf eine **andere** Übung: ein Weg dorthin. Auf **dieselbe** Übung: noch einmal. Während
  du ziehst, stehen unten im Bild **„Ende“** (hier endet das Workout) und **„zurück“** (dorthin,
  wo du herkamst) bereit. Der Punkt von **„Start“**, auf eine Übung gezogen, macht sie zum
  Start.
- **Tipp auf eine Übung im Bild** wählt sie — die nächste Kachel kommt hinter sie.
- **Tipp auf den Punkt eines Wegs** zeigt seine **Leiste** unter dem Bild: *wann* es
  weitergeht (frei, Zeit ab, Wiederholungen, in einer Zeit, Skala), die Zahl dazu mit − und +,
  **Pflicht**; **„Entfernen“** nimmt den Weg heraus. Jede Änderung gilt sofort. **„Mehr …“**
  öffnet das Blatt mit Ziel, Beschriftung („Rücken tut weh“), anbieten oder von selbst und
  Inhalt.
- **Die Wege einer Frage** fragen statt „wann“: **Bei welcher Antwort?** — ein **Bereich**
  der Skala (ab · bis) oder **jede andere**. Darunter steht, was der Plan bei dieser Antwort
  sagt (Tipp = Blatt). Mit **„nur vorschlagen“** geht die Antwort den Weg nicht von selbst:
  Im Workout steht er als Vorschlag des Plans da, und du tippst ihn oder einen anderen. Ohne
  den Schalter geht es von selbst weiter — eine Frage kann beides, etwa „0–6“ läuft weiter,
  „7–10“ schlägt „Für heute reicht es“ vor.
- **Wie geantwortet wird**, stellst du an der Frage ein (gedrückt halten → „Frage ändern …“):
  **Skala**, **Ja/Nein** oder **Auswahl** – eigene Antworten zum Antippen, auf Wunsch
  **mehrere zum Ankreuzen**. Die Wege zeigen dann je Antwort einen Chip: Ein Weg gilt bei
  jeder gewählten Antwort, „jede andere“ fängt den Rest. Führen angekreuzte Antworten zu
  verschiedenen Wegen, wählst du im Workout einen davon. Hat eine Antwort keinen Weg, warnt
  der Ablauf.
- **Mehrere freie Wege** aus einer Übung sind gleichwertig: Im Workout wirst du gefragt, im
  Bild sehen sie gleich aus. **„Bei Bedarf“** (gestrichelt) ist nur, was über einen Weg mit
  Bedingung neben dem ersten erreichbar ist.
- **Gedrückt halten** auf einer Übung öffnet ihr **Menü**: Übung einstellen, Beiname, nur
  ihren Weg zeigen („Alles zeigen“ holt den Rest zurück), Als Start, **Aus dem Ablauf nehmen**
  (Lücke schließen oder die Reihe danach mitnehmen — die Übung bleibt im Plan und in der
  Palette; steht sie **mehrfach** im Plan, geht die herausgenommene auch aus dem Plan — hat
  sie eigene Einstellungen, wirst du gefragt, und bleibt sie, steht „1 frei“ an der Kachel).
  An einer Frage: ändern, löschen. Sonst nimmt eine Übung erst **Gedrückthalten** an ihrer
  Kachel in der Palette **aus dem Plan** — bei „2×“ die zuletzt hinzugekommene.
- **Leer bleibt leer:** Nimmst du alles aus dem Bild, stehen dort „Start“ und ein leerer Platz
  — nichts setzt sich von selbst hinein. Eine Übung antippen oder auf „Start“ ziehen beginnt
  neu; „Wie die Liste“ holt die Reihenfolge der Liste zurück.
- **Den Start setzt du selbst:** Nimmst du die Startübung heraus oder löschst sie, rückt keine
  andere nach — der Ablauf hat keinen Start, das Workout beginnt nicht und sagt, dass der Plan
  korrigiert werden muss. Den Punkt von „Start“ auf eine Übung ziehen setzt einen neuen —
  ebenso Übung antippen und **„Als Start“**.
- **Fehlt eine Übung des Ablaufs** (sie liegt im Papierkorb, oder ihr Paket ist ausgeschaltet),
  beginnt das Workout nicht, bis der Plan repariert ist: die Übung zurückholen — oder an der
  roten Karte **aus dem Plan nehmen**.
- Hat eine Übung **einen** Weg, steht zwischen ihr und der nächsten **ein Punkt** — der Punkt
  dieses Wegs und zugleich der, an dem du einen zweiten ziehst. Mit **mehreren** Wegen
  beginnen alle an ihrem **Abzweig**, dem Punkt unter ihr: **Tipp auf den Abzweig** öffnet das
  Blatt mit **allen** ihren Wegen, **Tipp auf den Punkt eines Wegs** seine Leiste. Eine Übung
  **ohne** Weg hat einen kleinen Ring: ziehen verbindet, antippen öffnet das Blatt.
- Das **Blatt mit allen Wegen** zeigt sie untereinander: *Kommt von* und *Weiter zu* — je Weg
  das Ziel, *wann*, anbieten oder von selbst, Pflicht, Beschriftung. Dasselbe steht in „Im Plan
  einstellen“. Der erste Weg ist der **Hauptweg** (er steht auch als Bedingung in der Liste).
  Gibt es mehrere gleichwertige Wege, fragt das Workout, wohin es weitergeht.
- **Neu anordnen** räumt die Zeichnung auf und richtet die Ansicht aus — sonst bleibt alles,
  wo es ist. Zwei Finger zoomen, ein Finger schiebt.
- **Start** antippen spielt den Hauptweg ab.
- **Rot** steht eine Warnung, wenn der Plan hängen bleiben kann: ein Kreis ohne Weg hinaus oder
  ein Kreis aus Wegen, die von selbst gehen — im Reiter „Plan“ auch, wenn der Ablauf keinen
  Start hat (so beginnt das Workout nicht).

Übungen, die nur über einen Abzweig erreichbar sind, kommen **bei Bedarf** dran — nie von selbst.

**Freischalten:** Ein Workout öffnet mit „Trainieren“ als Workout und wird dort
durchgearbeitet. In der **Liste** ist nur frei, was keine noch nicht erfüllte **Pflicht**
versperrt; jede Pflicht, die ein Workout einmal erfüllt, schaltet frei, was dahinter liegt.
**Freischaltungen zurücksetzen …** (unter dem Bild) sperrt es wieder — Einträge bleiben.
"""

TIMER_EDITOR_MD = """\
**Zeiten**: Je Abschnitt eine Zeile — der Name, der **Takt** (Phasen für Atmung oder Bewegung;
gilt nur in diesem Abschnitt, steht dann darunter), die **Zeit** (antippen stellt sie), **zählt**
(seine Zeit wird als Übungszeit eingetragen; durchgestrichen = zählt nicht) und ⊖ entfernen.
**Lange drücken** auf eine Zeile: kopieren oder entfernen.

Ein **Teil** sind Abschnitte, die so viele **Runden** laufen, wie unten steht — dann kommt der
nächste, etwa Vorbereitung 1 ×, Halten und Pause 3 ×, Cooldown 1 ×. Kopieren hängt eine Kopie
des Teils dahinter. Oben rechts steht die Gesamtzeit des ganzen Timers.

**Ausführung** (Timer einer Übung mit Variante, Seite, Gewicht oder Winkel): gilt für ihre
Runde — je Ausführung entsteht ein eigener Eintrag.

**Bibliothek** (Einstellungen → Timer und Takt → „Alle Timer“): Ein Timer der Bibliothek
lässt sich Übungen und Plänen **zuordnen** — er wird dort nicht kopiert, sondern gilt als
derselbe. Wer ihn ändert,
ändert ihn überall; gilt er an mehreren Stellen, fragt Speichern: **Überall ändern** oder **Nur
hier: Kopie anlegen**. Im Plan steht unter dem Editor „Geändert gilt:“ — für jetzt, in diesem
Plan (eigene Kopie der Planübung) oder für die Übung.

**Klänge**: dieselben Zeilen auf derselben Höhe — je Abschnitt der Klang, mit dem er beginnt
(etwa Glocke 1 für Belastung, Glocke 3 für die Pause); ▶ spielt vor. Unten der Klang zu Beginn
jeder neuen Runde und am Ende; **Signale** stellen Countdown, Vibration und Lautstärke für alle
Timer.

**Wischen** wechselt zwischen Zeiten und Klängen.
"""

ANWEISUNGEN_MD = """\
**Anweisungen** gelten nur in diesem Plan: Abschnitte mit Name und Inhalt (etwa „Im Plan“,
„Für dich“) und Links zu Videos, Texten oder PDFs. Sie kommen aus dem Paketplan oder du
schreibst sie selbst. Die Beschreibung der Übung bleibt, wie sie ist — sie steht im „i“.

Ein Abschnitt mit dem Namen **„Kurzziel“** steht beim Üben **unter der Uhr**: ein Satz, der
sagt, worum es in diesem Plan bei der Übung geht (etwa „Langsam und klein, ohne Druck“). Hat
die Planübung keinen, gilt der Abschnitt „Kurzziel“ aus der Beschreibung der Übung.

Beim Üben zeigt ein Buch-Symbol neben dem „i“ (und im Fokus), dass es **Medien** gibt.
**Solange du sie ansiehst, steht die Uhr**; „Uhr weiter“ lässt sie von Hand weiterlaufen, beim
Schließen läuft sie von selbst weiter. Die Messung läuft immer weiter.

Eine Erklärung mit **„Beim ersten Mal von selbst zeigen“** öffnet sich beim ersten ▶ — im
Workout, sobald ihre Übung beginnt —, bis du sie als gesehen abgehakt hast. Danach bleibt sie
hinter dem Buch-Symbol.

Kommt der Plan aus einem Paket, bekommt eine Planübung, die du nicht geändert hast, mit dem
nächsten Update die neue Fassung; deine eigene bleibt.
"""

PLAN_MEDIEN_MD = """\
**Medien** zeigt alles, was es zu diesem Plan zu sehen gibt — nach **Herkunft**:

- **Aus den Übungen** — was eine Übung überall mitbringt: ihre Beschreibung (im „i“), Links
  und Dateien (beim Üben hinter dem Buch-Symbol), das Bild der Bewegung (im Fokus).
- **Aus diesem Plan** — was nur hier gilt: die Anweisungen und Stücke der Planübungen und, was
  am Plan selbst steht: eine Beschreibung, Links und Dateien. Die kommen hier dazu („Medium zum
  Plan“) und stehen beim Üben hinter dem Buch-Symbol am Kopf des Plans und vor dem Start des
  Workouts; „Vor dem Start beim ersten Mal zeigen“ öffnet sie beim ersten Start von selbst.
- **Im Workout** — der Inhalt an einem Weg; er geht auf, wenn der Weg frei ist.
- **Aus dem Kurs** — Texte und Medien der Kapitel, die du schon erreicht hast.

Unter jedem Stück steht in Farbe, **wo** es angeboten wird. Tippen öffnet es; der Stift führt
dorthin, wo man es ändert. Hier selbst ändert sich nichts.

**Groß** heißt: Das Stück braucht deutlich mehr Platz, als es auf Handy oder Tablet braucht —
ein Video mehr als etwa 8 MB je Minute, ein Bild mehr als 900 Pixel an der kürzeren Seite.

**Verkleinern:** Tippen auf die Größe eines Videos öffnet „Verkleinern“ — Klein, Mittel oder
Groß, unter „Genauer …“ Auflösung, Bilder je Sekunde, Bildqualität und Ton, die neue Größe
steht vorher da. „Erstellen“ macht eine Kopie; du siehst dir Jetzt und Neu an, erstellst sie
anders, verwirfst oder übernimmst sie. Das Original bleibt auf dem Gerät, bis du es löschst —
kommt es aus einem Paket, bleibt es, solange das Paket es nennt („Auf Paketstand“, Updates). Am
Rechner geht das mit ffmpeg, auf Android mit dem Telefon; auf dem iPhone folgt es.
"""

GPS_MD = """\
**Was das einschaltet.** Mit GPS steht die Übung unter „Messung“, Reiter „GPS“, zur Wahl.
Ein Training dort wird bei dieser Übung eingetragen: Strecke und Zeit, soweit die Übung
diese Felder hat (Reiter „Parameter“).

**Rechnet wie.** Gehen und Laufen: Zwischenzeiten je Kilometer, Tempo in min/km. Rad: je
fünf Kilometer, Tempo in km/h. Die Rechenart steht auch als Typ in der GPX-Datei.

**Tempo-Stufen.** Vier Grenzen in km/h; darunter, dazwischen und darüber liegen fünf
Stufen. Die Auswertung zeigt damit „Zeit je Tempo“, wenn dort „Fest“ gewählt ist. So
lassen sich Trainings derselben Übung vergleichen. Die Vorgaben langsam · mittel · schnell
sind Setzungen zum Einteilen; die Stufen heißen nach ihren Zahlen und werten nichts.

**Ohne Empfang.** Unter „Messung → GPS“ lässt sich GPS für ein einzelnes Training
ausschalten (Laufband, Halle): Dann zählt die Zeit.

**Wo die Strecke bleibt.** Die Ortungen liegen nur auf diesem Gerät. In einem Paket reist
nur die Einstellung dieser Karte mit, nie eine Strecke.
"""

THEMEN: dict[str, tuple[str, str, str]] = {
    "ablauf": ("Ablauf", ABLAUF_MD, "Liste oder Workout, Wege und Bedingungen"),
    "timer_editor": ("Timer bearbeiten", TIMER_EDITOR_MD, "Zeiten, Klänge, Teile, Runden"),
    "workout": ("Workout", WORKOUT_MD, "Workout: Übergang, Bedingungen, Wege"),
    "notation": ("So wird eingegeben", NOTATION_MD, "Wie gebe ich ein?"),
    "plan": ("Üben im Plan", PLAN_MD, "Knöpfe und Eingabe"),
    "varianten": ("Varianten", VARIANTEN_MD, "Was sind Varianten?"),
    "parameter": ("Parameter, Chips und Ziel", PARAMETER_MD, "Parameter, Chips und Ziel"),
    "anweisungen": ("Anweisungen im Plan", ANWEISUNGEN_MD, "Anweisungen und Medien"),
    "uhr": ("Uhr", UHR_MD, "Uhr: Stoppuhr, Timer, zählt, Zeit stellen"),
    "takt": ("Takt", TAKT_MD, "Takt, Tempo und „Takt zählt“"),
    "beschleunigung": (
        "Beschleunigungssensor",
        BESCHLEUNIGUNG_MD,
        "Was misst der Beschleunigungssensor?",
    ),
    "gps": ("GPS", GPS_MD, "Was schaltet GPS an der Übung ein?"),
    "symbol": ("Symbol oder Bild", SYMBOL_MD, "Symbol oder eigenes Bild"),
    "uebungen": ("Varianten und Pakete", UEBUNGEN_MD, "Varianten und Pakete"),
    "atmung": ("Atemfrequenz und Atemübung", ATMUNG_MD, "Was heißt „Atemübung“?"),
    "herzfrequenz": ("Herzfrequenz-Sicht", HERZFREQUENZ_MD, "Was zeigt die Herzfrequenz-Sicht?"),
}


#: Der Schalter „Trainingsumgebung“ einer Paketübung (Ben, 12.11.2026, P188,
#: `components/stellung.py`)
STELLUNG_MD = """\
Eine Übung aus einem Paket kann von anderen Paketen **erweitert** werden.

**Standard** ist die Übung, wie ihr Paket sie mitbringt. Eine **Erweiterung** ist ein
anderes Paket, das dieselbe Übung ergänzt.

**Was immer gilt:** Beschreibung, Videos und Links und die Timer aller Pakete stehen
zusammen in der Übung.

**Was der Schalter umstellt:** die *Trainingsumgebung* — Parameter mit ihren Chips,
Varianten, das Ziel und der Takt. Sie lassen sich nicht mischen (ein Ziel „3x15“ passt nur
zu seinen Parametern), darum gilt immer genau eine Stellung. Sie steht hinter dem Namen der
Übung.

**Ändern:** „Übung bearbeiten“ ändert die Stellung, die gerade gilt. Jede Stellung behält
ihre eigenen Änderungen; „geändert“ zeigt sie an, das ↺ setzt nur diese Stellung auf ihr
Paket zurück. Ein Update des Pakets lässt deine Änderungen stehen.

**Verlauf:** Einträge bleiben, wie sie eingetragen wurden — gleiche Parameter zählen
zusammen, egal in welcher Stellung.
"""


#: Die Karte „Wert für den Plan“ nach einem Test im Kurs (Ben, 17.11.2026, W3,
#: `components/planwert.py`)
PLANWERT_MD = """\
Nach einem Test sagst du, **mit welcher Zahl dein Plan weitergeht**.

**Ganz** nimmt den Wert deines Tests. **Anteil** nimmt einen Teil davon — in Prozent, mit −
und + oder getippt; daneben steht die Zahl, die herauskommt. **Von Hand** nimmt die Zahl, die
du nennst.

**Vorgewählt** ist, was der Kurs vorsieht. Ein Kurs kann einen Anteil vorsehen: Der Test
fragt, was du schaffst — im Plan soll sich die Übung wiederholen lassen.

**Dein Eintrag bleibt.** Der Test steht bei der Übung und unter Heute, wie du ihn gemacht
hast. Du änderst nur die Zahl, mit der der Kurs weiterrechnet.

**Am Plan ändert sich nichts von selbst.** Das Ziel kommt erst mit „Übernehmen“ in der Karte
„Das ändert sich an deinem Plan“ hinein — oder mit „Plan anlegen“. Steht schon ein Ziel im
Plan, bietet die Karte das neue an; hast du es im Plan selbst geändert, fragt sie. Einen Plan,
der mit „Plan anlegen“ entstanden ist, änderst du im Plan selbst.

**Ein neuer Testlauf** („Nochmal“) setzt die Wahl zurück auf das, was der Kurs vorsieht.
"""


def hilfe_dialog(thema: str = "notation") -> ft.AlertDialog:
    titel, text, _ = THEMEN[thema]
    return text_dialog(titel, text)


def text_dialog(titel: str, text: str) -> ft.AlertDialog:
    """Ein Hilfefenster mit Markdown — für Themen (`hilfe_dialog`) und Texte, die eine Seite
    selbst zusammenstellt (das „i“ der Übungsseite)."""
    return ft.AlertDialog(
        title=ft.Text(titel),
        content=ft.Container(width=420, content=ft.Markdown(text)),
        scrollable=True,
    )


def notation_dialog() -> ft.AlertDialog:
    return hilfe_dialog("notation")


def hilfe_knopf(page: ft.Page, groesse: int = 20, thema: str = "notation") -> ft.Control:
    """Ein Fragezeichen, das das Hilfefenster zum Thema öffnet."""
    return ft.IconButton(
        ft.Icons.HELP_OUTLINE,
        icon_size=groesse,
        tooltip=THEMEN[thema][2],
        on_click=hilfe_oeffner(page, thema),
    )


def hilfe_oeffner(page: ft.Page, thema: str = "notation") -> Callable[[], None]:
    def oeffnen() -> None:
        page.show_dialog(hilfe_dialog(thema))

    return oeffnen


__all__ = [
    "ATMUNG_MD",
    "BESCHLEUNIGUNG_MD",
    "GPS_MD",
    "NOTATION_MD",
    "PLANWERT_MD",
    "PLAN_MEDIEN_MD",
    "TAKT_MD",
    "THEMEN",
    "TIMER_EDITOR_MD",
    "UEBUNGEN_MD",
    "VARIANTEN_MD",
    "WORKOUT_MD",
    "hilfe_dialog",
    "hilfe_knopf",
    "hilfe_oeffner",
    "notation_dialog",
    "text_dialog",
]

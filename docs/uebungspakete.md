# Übungspakete

Übungen kommen über Pakete (Ben, 14.10.2026). Die mitgelieferten stehen im Paket
**„Standard“** (`src/trainingsapp/data/seed/standard.toml`, bis 14.10. „Grundausstattung“
als JSON — siehe [Mitgelieferte Pakete pflegen](#mitgelieferte-pakete-pflegen-toml)); weitere —
Qigong, Pilates, Yoga, die Sammlung von jemand anderem — kommen per Import dazu,
und ausgewählte Übungen gehen per Export als Datei hinaus.

In der App: der **Paketmanager** unter *Einstellungen* oder unten im Übungskatalog.
Aus welchem Paket eine Übung stammt, steht klein in Klammern hinter ihrer
Beschreibung (mit „geändert“, wenn sie vom Paketstand abweicht); was man selbst
anlegt oder kopiert, ist eine **eigene Übung**.

Code: Format in `core/pakete.py`, Paketmanager und Import-Regeln in
`data/pakete.py`, Seed in `data/seed.py`, Oberfläche in `ui/views/pakete.py`.
Tabelle `package` und Spalte `exercise.package_id` seit Migration 014,
`exercise.package_standard_json` und `package.removed_at` seit Migration 015.

## Paketmanager

| Ansicht | Was man dort tut |
|---|---|
| Liste | importieren, exportieren; installierte Pakete („16 Übungen · 2 geändert · 1 nicht mehr im Paket · Version 2 · 31 kB · 48 MB Fotos/Videos“, deaktivierte ausgegraut), eigene Übungen, entfernte Pakete mit „Wieder installieren“ |
| ein Paket | seine Übungen mit Stand („wie im Paket“, „geändert: Beschreibung, Parameter“, „nicht mehr im Paket“, im Archiv/Papierkorb) und seine Kurse; „Auf Paketstand“ je Übung oder „Alle auf Paketstand“; „Deaktivieren“/„Aktivieren“; „Paket entfernen“; Export; Karte „Nicht mehr im Paket“ mit „Entscheiden“ |
| eine Übung | „Paket „…“, geändert“ hinter der Beschreibung; unten im Abschnitt „Paket“ „Mit dem Paket vergleichen“ (je Feld, Abschnitt und Medium übernehmen, „Ganz auf Paketstand“) |

**Paketstand.** Jede Übung eines Pakets trägt ihre Standardwerte aus dem Paket
(`package_standard_json`, genau die Felder des Dateiformats unten: Name, Beschreibung,
Symbol, Parameter samt Chips, Ziel, Limits, Typen, Regionen, Timer, Uhr, Zählt als,
Beschleunigungssensor, Takt, GPS, Videos).
Jeder Import frischt ihn auf; der Start trägt ihn beim Paket „Standard“ nur nach, wo er
fehlt. Wer einen Typ oder eine Region umbenennt oder löscht, ändert ihn mit — die
Paketübungen gelten danach nicht als „geändert“ (Ben, 15.10.2026). „Auf Paketstand
setzen“ schreibt ihn zurück — was man geändert hat, geht verloren; der Ort
(Katalog, Archiv, Papierkorb) bleibt, Pläne behalten ihre eigenen Einstellungen,
Einträge bleiben.

**Update lässt Geändertes stehen** (Ben, 16.10.2026). Der Paketstand ist die „Signatur“
dessen, was vom Paket kam. Kommt eine neue Fassung, gilt je Feld
(`core/pakete.zusammenfuehren`): noch wie im alten Paketstand, also nie angefasst → der
neue Wert; abweichend, also selbst geändert → bleibt. Der gespeicherte Paketstand wird
trotzdem der neue; „geändert: Beschreibung“ zeigt danach, wo „Auf Paketstand“ Neues
brächte. Lokale Fotos und Videos bleiben ohnehin.

**Je Abschnitt und je Medium** (U1, Ben 9.11.2026, `docs/plan_paketinhalte.md` §6,
`core/abgleich.py`): Die Beschreibung gleicht die App **je Abschnitt** ab (`## Name`, Schlüssel
der Name ohne Groß/klein), die Medien **je Eintrag** (Schlüssel die Adresse) — ein eigener
Abschnitt oder Link hält keine Korrektur des Pakets mehr fern. Unberührtes bleibt wörtlich. Wo
das Paket eine neue Fassung hat, die eigene aber blieb, merkt die App einen **Hinweis**
(`exercise.package_hints_json`, Migration 045): „· Paket hat Neues“ im Paketmanager, „Das Paket
hat neue Fassungen“ in der Übung. **„Mit dem Paket vergleichen“** (Paketmanager je Übung,
Übungsseite → Paket) zeigt je Feld, Abschnitt und Medium Paket und eigene Fassung mit
**„Paketfassung übernehmen“** (`PaketRepo.paketfassung_uebernehmen`); unten **„Ganz auf
Paketstand“** — der harte Reset (zweiter Tipp bestätigt).

**Nicht mehr im Paket** (Migration 017). Fehlt eine Übung oder ein Kurs in der neuen
Fassung, löscht die App nichts: Sie markiert sie (`package_dropped_at`) und fragt —
nach dem Import sofort, sonst beim nächsten Start — je Eintrag: **übernehmen** (wird
eigene Übung mit derselben ID; Verlauf und Pläne bleiben, „Teil von Plan …“ steht
dabei) oder **löschen** (Papierkorb, raus aus den Plänen). „Wieder installieren“ holt
Entfallenes nicht zurück. Bis zur Entscheidung zeigt die Paketansicht die Karte
„Nicht mehr im Paket“.

**Deaktivieren** (Migration 017) ist das Gegenteil von Entfernen: nichts geht in den
Papierkorb, aber Übungen und Kurse des Pakets verschwinden aus Katalog, Suche,
Typen/Regionen, Kursliste und Planansichten (die Positionen bleiben im Plan und kommen
mit „Aktivieren“ zurück); der Verlauf sieht weiter alles. Seed, Entwicklungs-Loader
und Paketquellen lassen ein deaktiviertes Paket in Ruhe; ein Datei-Import aktualisiert
es, ohne es zu aktivieren. Gedacht fürs Aufräumen der Ansicht und die Arbeit an
Inhalten am Rechner.

**Größe.** Die Paketzeile nennt, was das Paket belegt: die Texte (Paketstände) und, wenn
vorhanden, eigene Fotos und Videos an seinen Übungen (`PaketRepo.groesse`).

**Entfernen.** Alle Übungen des Pakets kommen in den Papierkorb und fliegen aus den
Plänen; Einträge bleiben, nach der Frist endgültig gelöscht (nur ohne Einträge). Steht
eine Übung noch in einem Plan, sagt die Rückfrage „Teil von Plan …“ und bietet an, sie
zu **kopieren**: Die Kopie ist eine eigene Übung (gleicher Name, gleiche Kachel im
Verlauf) und übernimmt die Planposition (Ben, 15.10.2026). Das Paket steht danach
unter „Entfernt“. „Wieder installieren“ (ohne Datei, aus dem Paketstand) oder ein
neuer Import holt die **Übungen** zurück, auch endgültig gelöschte — Planpositionen
nur über die Kopien. Ein entferntes Paket „Standard“ legt der Start nicht nach.

**Update und Reset behalten Eigenes an der Übung:** eigene Fotos (`image_path`) und
lokale Videos (`source = local`) kennt das Paket nicht; sie bleiben, wenn die Übung
den Paketstand bekommt (Ben, 15.10.2026).

**„Standard“ ist offen** (Ben, 15.10.2026): Eine Datei mit der ID des mitgelieferten
Pakets darf es ersetzen — die Rückfrage sagt das deutlich und nennt die Zahl der
überschriebenen Übungen; der eingebaute Stand kommt jederzeit per „Wieder installieren“
zurück.

## Regeln beim Import

| Die Übung (gleiche ID) … | Was passiert |
|---|---|
| gibt es hier nicht | wird angelegt |
| gehört zu **diesem** Paket | bekommt den Stand der Datei — **was man selbst geändert hat, bleibt** (je Feld, siehe oben) |
| ist eine **eigene Übung** | bleibt, wie sie ist — ein Paket „Eigene“ gibt es nicht |
| gehört zu einem **anderen** Paket | bleibt, wie sie ist — sie folgt ihrem Paket |
| wurde **endgültig gelöscht** | bleibt weg (Grabstein) — außer das Paket war entfernt |
| gehört zu diesem Paket, und das Paket war **entfernt** | kommt zurück (aus Papierkorb oder Grabstein) |

- Archivierte Übungen und solche im Papierkorb werden aktualisiert, bleiben aber dort.
- Einträge im Verlauf ändert ein Import nie — sie tragen ihre eigene Kopie der Parameter.
- Fehlende Typen und Regionen legt der Import an (oben in der Liste). Groß/klein
  trennt keine Tags: „dehnung“ landet bei „Dehnung“; ein Name, den es schon als
  Region gibt, bleibt Region.
- Vor dem Schreiben zeigt die App, was passiert (neu, aktualisiert, unverändert, …).
  Schreibt der Import nichts — etwa der eigene Export, wieder eingelesen —, entsteht
  auch kein Paket.
- **Standard:** Beim Start kommen nur fehlende Übungen dazu. Erst wenn
  `paket.version` in `standard.toml` steigt, aktualisiert der nächste Start alle
  seine Übungen — Änderungen der Nutzer bleiben dabei (je Feld). Fällt eine Übung aus
  der Datei, wird sie auch ohne Versionssprung als „nicht mehr im Paket“ markiert.
  Ist „Standard“ schon in höherer Version installiert (aus einer Paketquelle oder
  Datei), lässt der Start es ganz in Ruhe: keine Version zurück, keine Markierung
  (K6, 17.10.2026).

## Export

Man wählt Übungen (gruppiert nach Paket und „Eigene Übungen“) und gibt dem Paket
einen Namen. Die Datei enthält **nur Übungen**: Beschreibung, Parameter, Ziel,
Typen, Regionen, Video-Links. Keine Einträge, Messungen, Strecken, Pläne, Profile.
Eigene Fotos und Videos (`local`) bleiben auf dem Gerät. Kurse exportiert der Dialog
noch nicht (sie kommen bisher nur mitgeliefert oder per Import; `paket_bauen` kann
sie schreiben — der Kurseditor bringt den Export mit).

- Gleicher Name wie ein installiertes Paket → dessen ID und Version; sonst folgt die
  ID aus dem Namen (`paket_id`). Ein späterer Export unter demselben Namen
  aktualisiert das Paket also bei allen, die die neue Datei importieren.
- Auf dem eigenen Gerät bleiben exportierte eigene Übungen eigene Übungen.
- „Eigene“ und „Eigene Übungen“ sind als Paketname gesperrt.

## Pakete mit Dateien (ZIP, Formatversion 4 — U3, Ben 9.11.2026)

`docs/plan_paketinhalte.md` §7, Entscheidungen F3/F4. Ein Paket kann Videos, Bilder, Töne und
PDFs mitbringen — an Übungen (`media`), Planübungen (`medien`) und Kurskapiteln (`media`):

- **Datei:** eine ZIP mit `paket.json` (das JSON wie unten, `"version": 4`) und je Datei
  `medien/<sha256>.<endung>` — der Name *ist* die Prüfsumme. Erlaubt: `jpg`/`jpeg`/`png`/`webp`
  (Bild), seit 18.11.2026 auch `gif` (eine Bewegung als Schleife) und `svg` (ein Symbol),
  `mp4`/`m4v`/`mov` (Video), `m4a`/`mp3` (Ton), `pdf`. Ältere Apps lassen eine Datei mit
  unbekannter Endung still weg, das Paket bleibt lesbar. Ein Medium zeigt mit
  `{ "source": "paket", "uri": "medien/<sha256>.<endung>", "title": "…", "license": "…" }`
  darauf; die Art folgt der Endung. Ohne Dateien bleibt es JSON (Version 1–3) — ältere Apps
  lesen eine ZIP nicht („kein JSON“).
- **Grenzen** (`core/paketmedien.py`): Datei bis 300 MB, ausgepackt bis 400 MB, höchstens 2000
  Einträge, keine verschlüsselten; `paket.json` bis 5 MB. Gelesen wird nur `paket.json` ganz,
  jede Datei geht beim Import mit Prüfsumme in die Ablage (`Paketmedium.kopieren`) — stimmt sie
  nicht, bricht der Import ab, bevor die Datenbank etwas sieht.
- **Ablage** (`data/paketmedien.py`): `Medien/Pakete/<sha256>.<endung>` neben der Datenbank,
  jede Datei einmal (zwei Pakete teilen sie); `aufraeumen` löscht nach jedem Import und beim
  Start, was keine Übung (auch im Papierkorb), kein Plan, Kurs, Paketstand und keine Pläne
  eines Pakets mehr nennen — „Wieder installieren“ findet sie also, solange das Paket bekannt
  ist. Nie in Backup, Export der Messungen oder Sync.
- **Ortsangaben raus** (F4, Grundregel „GPS nie teilen“, `core/bereinigen.py`):
  `trainingsapp-paket bauen` und der Export in der App bereinigen jede Datei — JPEG ohne
  Exif/XMP/IPTC und ohne Anhänge hinter dem Bildende, PNG nur mit Bildblöcken, WebP ohne
  EXIF/XMP, MP4/MOV/M4A mit `udta`/`meta`/`uuid` als `free` (gleiche Größe, Versätze bleiben),
  MP3 ohne ID3, GIF ohne Kommentar- und Anwendungsblöcke, **SVG** ohne Metadaten und Fremdes
  (Affinity, Inkscape) — abgelehnt mit Programm, Fremdinhalt, Bild, Animation oder Verweis nach
  außen; die App prüft ein SVG beim Import noch einmal (`svg_pruefen`); im PDF werden die Exif-Blöcke eingebetteter JPEG-Bilder an Ort und Stelle
  geleert (gleiche Länge, Durchsicht 10.11.2026 — ein PDF aus Handyfotos trug sie sonst mit),
  ein verschlüsseltes PDF wird abgelehnt; Autor und Titel des Dokuments und Bilder in anderen
  Formaten bleiben — ein PDF sieht man vor dem Weitergeben selbst an. **Was sich nicht sicher
  bereinigen lässt** (andere Formate; ein Video mit Datenspuren oder unbekannten Teilen — seit
  11.11.2026 gilt für MP4/MOV eine **Weißliste**, S22: Bild- und Tonspuren, dazu
  **Untertitelspuren, deren Text gelesen ist und keine Ortsangabe zeigt** — Koordinaten,
  NMEA-Sätze, „GPS(…)“, „latitude:“ wie in der Telemetrie von Drohnen und Dashcams; eine
  Untertitelspur, die sich nicht lesen lässt, etwa in Fragmenten, wird abgelehnt), **kommt
  nicht ins Paket**. Bereinigen ist idempotent: Eine saubere Datei
  behält ihren Namen.
- **In der App:** Import nimmt `.json`, `.toml` (ohne Dateien) und `.zip` (über den Pfad, nie
  ganz über die Leitung); die Rückfrage nennt Zahl und Größe der Dateien. Übungsseite, „i“ der
  Planübung, Material beim Üben und Kurskapitel zeigen sie in einer Zeile
  (`components/medienliste.py`): Video, Bild, Ton öffnen `…/paketmedium/<datei>`
  (`views/paketmedium.py`), ein PDF „Öffnen mit …“ (Teilen-Menü). „Übung bearbeiten“ und „Im Plan
  einstellen“ zeigen sie ohne Adressfeld — nur herausnehmen. Der Export wird eine ZIP, sobald
  eine gewählte Übung oder ein Plan eine Paketdatei nennt.
- **TOML mit Dateien** (Inhalte-Repo): `media = [{ datei = "medien/kniebeuge.mp4", title = "…" }]`
  — Pfad neben der TOML; `trainingsapp-paket pruefen` bereinigt probeweise und meldet Fehler,
  `bauen` schreibt `uebungspaket_<Name>.zip` (reproduzierbar: feste Zeitstempel, feste
  Reihenfolge), `index` nennt sie mit `format_version: 4` und Größe. `TRAININGSAPP_PAKETE` liest
  `.zip` und TOML mit Dateien ebenso.
- **Quellen:** ein Index darf `.zip`-Pakete nennen (Download bis 300 MB, Prüfsumme wie immer);
  die Liste zeigt die Größe, und Pakete über 20 MB spielt die App **nicht von selbst** ein — sie
  bleiben vorgemerkt, bis man sie lädt. *Am Server* (Homepage, Caddy) gehen seit 9.11.2026 `*.json`
  und `*.zip` durch, mit `noindex` (P164/P165, Homepage ADR-0022 Nachtrag) — wirksam, sobald der Stand
  dort eingespielt ist (Runbook `trainingsapp-pakete.md`, Teil G).

## Private Pakete (U7, Ben 9.11.2026, F9)

`docs/plan_paketinhalte.md` §11. „Ich möchte für User Pakete bereithalten, die nur diese Person
betreffen … vor allem gegen Bots und andere absichern.“ Zwei Schlösser:

- **Link** — ein Ordner mit langem Zufallsnamen (22 Zeichen, ~130 Bit, `privat.ordner_neu`):
  `…/pakete/p/<ordner>/paket.json` (mit Dateien `paket.zip`); nicht im öffentlichen Index
  (`trainingsapp-paket index` lässt private Dateien aus), keine Ordnerliste.
- **Code** — 8 Zeichen ohne Verwechsler (`K7QM-9XA2`, Alphabet ohne 0/O/1/I), getrennt vom
  Link weitergeben. Die Datei liegt **verschlüsselt** (`core/privat.py`: scrypt N=2¹⁵ → Schlüssel,
  SHAKE-256 je MiB als Schlüsselstrom, HMAC-SHA256 über alles; Kopf `TAPRIV`): ohne Code
  Zeichensalat, falscher Code oder verfälschte Datei → „Der Code passt nicht“. Der Server prüft
  nichts.
- **Werkzeug:** In der TOML `[privat]` mit `fuer = "Max"`; `trainingsapp-paket bauen
  [--basis-url …]` legt beim ersten Mal Ordner und Code an und merkt sie sich neben der TOML
  (`<name>.zugang.json` — **nur im privaten Inhalte-Repo**), verschlüsselt nach
  `dist/p/<ordner>/paket.json` und gibt die **Zugangskarte** aus (Link + Code — nur am
  Terminal; umgeleitet, etwa in der CI, nennt die Ausgabe bloß die Datei; immer als
  `<name>.zugangskarte.txt`, mit `segno` am Rechner zusätzlich ein QR-Code des Links als SVG).
  Jede neue Fassung: derselbe Link, derselbe Code. `pruefen`, `bauen` und `index` übergehen die
  `.zugang.json` (`pakete/*.json` sammelt sie mit ein); `index` ohne Dateien schreibt einen leeren
  Index. `veroeffentlichen.sh` lädt `dist/p/…` mit hoch.
- **App:** Datei oder Link importieren → „Privates Paket — Code?“ (klein, mit Leerzeichen oder
  Bindestrich geht) → die Rückfrage wie immer. Die App merkt sich Code und „für wen“
  (`package.access_json`, Migration 050) und **entschlüsselt Updates aus dem Link von selbst**.
  Der Paketmanager zeigt „privat · für Max · x.de/pakete/p/7Hq3…/paket.json“ und **„Zugang
  anzeigen“** (Link und Code für ein zweites Gerät). Große private ZIPs entschlüsselt die App
  über `<Daten>/Import/` — der Klartext liegt dort nur, bis die Rückfrage zu ist.
- **Im Browser** (Web-Fassung, Ben 23.11.2026, `docs/plan_web_pakete.md`): Liegt die
  Web-Fassung auf demselben Server wie die Pakete, öffnet
  `https://<seite>/#/paket/p/<ordner>` das private Paket dort — die Seite lädt
  `/pakete/p/<ordner>/paket.json` (mit Dateien `paket.zip`), fragt nach dem Code, importiert
  und fragt beim Start die Standdatei nach neuen Fassungen. `trainingsapp-paket bauen
  --web-url https://<seite>` schreibt den Link als Zeile „Im Browser“ auf die Zugangskarte
  (und als zweiten QR-Code `<name>.zugang.web.svg`). Der Ordner steht hinter „#“ — der Browser
  schickt ihn nicht mit der Seite an den Server —, der Code nie im Link. Pakete von fremden
  Servern und Paketquellen (Index) lädt die Web-Fassung nicht.
- **Standdatei** (Durchsicht 10.11.2026): Neben jedem privaten Paket schreibt das Werkzeug
  `paket.stand.json` — Version, Prüfsumme und Größe der verschlüsselten Datei, kein Name, kein
  Inhalt (`paketquelle.stand_url`/`stand_json`). Die Prüfung beim Start fragt für ein Paket aus
  einem Datei-Link **nur sie**; die Paketdatei wird erst für ein Update geladen und gegen ihre
  Prüfsumme geprüft. Fehlt die Standdatei (anderer Server), lädt die Prüfung eine JSON wie
  bisher, eine ZIP aber nie von selbst — nur auf „Jetzt prüfen“. Der Code bleibt bei jeder
  Fassung derselbe; neu ist je Bauen nur das Salz.
- **Große Pakete aus dem Netz** (K33, 10.11.2026): Eine ZIP aus Quelle oder Link lädt die App
  Block für Block in eine Datei unter `<Daten>/Import/` (`geladen_…`), nicht in den
  Arbeitsspeicher; ein privates Paket wird von dort Block für Block entschlüsselt
  (`klartext_…`). Jeder Import räumt seine Dateien, sobald die Rückfrage zu ist
  (`Paketinhalt.raeumen`), der Start das Liegengebliebene.
- **Eigene Pakete** (U4) lassen sich ebenso privat teilen: Schalter „Privat — nur mit Code zu
  öffnen“; der Code bleibt für jede Fassung (`own_package.access_code`) und steht nach dem
  Export da.
- **Grenze:** Wer die Datei hat und gezielt Rechenzeit einsetzt, braucht für 8 Zeichen
  (32⁸ ≈ 10¹² Möglichkeiten, je Versuch ein scrypt) Jahre — ein Bot tut das nicht. Darum gilt
  auch hier „keine Personendaten in Paketen“ (Homepage ADR-0022): Übungen für eine Person, aber
  keine Diagnose und kein voller Name — „für“ ist ein Vorname oder Kürzel. Der Server schickt für
  `/pakete/` `X-Robots-Tag: noindex`, damit ein durchgesickerter Link in keiner Suchmaschine
  landet (P165).

## Ergänzungen (U5, Ben 9.11.2026, Formatversion 5)

`docs/plan_paketinhalte.md` §8, F2 („auch Parameter, Ziel, Timer, Takt — hier wird
individualisiert“). Ein Paket ergänzt **Übungen anderer Pakete**, ohne sie zu übernehmen:

```toml
[[ergaenzungen]]
uebung = "kniebeuge"            # Schlüssel — ohne `paket` aus „Standard“; oder eine ID
# paket = "Qigong"              # Name oder ID des Pakets der Übung
description = """
## Reha
Langsam, Knie über dem Fuß."""
default_target = { reps = [8, 8] }
media = [{ uri = "https://…", title = "Reha-Video" }]   # auch datei = "…" (ZIP)
```

- **Was sie darf** (`core/ergaenzungen.py`, `ERGAENZBAR`): `description` — ein benannter
  Abschnitt ersetzt den gleichnamigen, sonst kommt er hinten dazu, einer ohne Namen immer dazu;
  `media` — was die Übung (nach Adresse) nicht hat, kommt dazu; `result_spec`,
  `default_target`, `timer`, `takt` — ersetzen. Alles andere (Name, Typen …) fällt weg
  (`trainingsapp-paket pruefen` gibt einen Hinweis). Eine Ergänzung einer Übung desselben Pakets
  gibt es nicht (dann schreibt man die Übung).
- **Zwei Stufen, ein Schalter** (Ben, 12.11.2026, P188; `core.ergaenzungen.wirksam`,
  Migration 058): Sichtbar heißen die Stufen **Standard** (das Grundpaket) und **Erweiterung**
  (jedes ergänzende Paket, nebeneinander — keine Eltern und Enkel, keine Stufe „Eigene“).
  - **Zusammengelegt** aus Standard und allen Erweiterungen: Beschreibung (je Abschnitt),
    Medien (je Eintrag) und die **Timer** — alle Profile in einer Liste, die der geltenden
    Stellung zuerst (das erste Profil ist die Vorgabe der Übung), dann die übrigen
    Erweiterungen (die spätere vorn), dann das Grundpaket; gleiche ID nur einmal.
  - **Trainingsumgebung** — `result_spec` (Parameter samt Varianten und Chips),
    `default_target` (Ziel) und `takt` — gilt nur aus **einer Stellung**: Standard oder eine
    Erweiterung, die dort etwas setzt (eine Erweiterung nur mit Text, Medien oder Timern ist
    keine Stellung). Was die Stellung im Bündel nicht setzt, bleibt wie im Grundpaket. Der
    Takt gehört dazu, weil er ein einzelner Wert ist und „Takt zählt“ in ein Feld der
    Parameter zählt. **Vorgabe:** die zuletzt installierte Erweiterung mit
    Trainingsumgebung, sonst Standard; eine Wahl der Person (`exercise.addon_choice`) bleibt,
    bis ihre Stellung wegfällt. Vor dem 12.11.2026 gewann still „die spätere je Feld“.
  - Der **wirksame Paketstand** (`package_standard_json`) ist Grund + Geteiltes + die
    Trainingsumgebung der geltenden Stellung (`exercise.addon_active`), der Grund liegt
    daneben (`package_base_json`, Migration 049). Kommt, ändert oder geht eine Ergänzung,
    gleicht die App ab wie bei einem Update — **Eigenes bleibt** (U1).
  - **Je Stellung ein eigener Stand:** „Übung bearbeiten“ ändert die geltende Stellung.
    Beim Umschalten geht die geänderte Trainingsumgebung mit ihrer Stellung beiseite
    (`exercise_addon_state`: eigener Stand und Paketstand beim Weglegen) und kommt beim
    Zurückschalten wieder — abgeglichen wie ein Update, falls das Paket inzwischen neu ist.
    „Zurücksetzen“ (`PaketRepo.stellung_zuruecksetzen`) bringt nur die Trainingsumgebung
    einer Stellung auf ihr Paket; „Auf Paketstand“ wie bisher die ganze Übung in der
    geltenden Stellung, „Wieder installieren“ den Grund.
  - **Oberfläche** (`components/stellung.py`): auf der Übungsseite direkt hinter dem „i“ der
    Knopf mit den Ebenen (nur mit mindestens einer Stellung neben Standard), die geltende
    Stellung hinter dem Namen („Kniebeuge · Kraft“), im Dialog „geändert“ und ↺ je Stellung;
    „Übung bearbeiten“ nennt über den Parametern, welche Stellung man ändert. **Die Wahl der
    Stellung gilt je Profil** (Ben, 12.11.2026): gemerkt in der Einstellung
    `stellungen:<profil-id>` (`AppState.stellung_waehlen`), beim Profilwechsel angeglichen
    (`PaketRepo.stellungen_angleichen`). Die Übung selbst — und was man in einer Stellung an
    ihr geändert hat — liegt weiter je Gerät (`exercise` hat keine Profilspalte).
  - **Pläne und Verlauf:** Einträge halten ihre Kopie der Parameter — nichts ändert sich.
    Ein Ziel der Planübung für ein Feld, das die geltende Stellung nicht hat, bringt das Feld
    mit, solange die Planübung bei den Parametern der Übung folgt (Ben, 17.12.2026,
    `core.standards.zusatzfelder`). Hat sie ihre Parameter selbst gewählt, **ruht** es
    (`core.standards.ziel_wirksam`): Es bleibt an der Planübung und gilt wieder, sobald das
    Feld zurück ist.
- **Gespeichert** je Paket und Übung (`exercise_addon`): Deaktivieren und Entfernen nehmen die
  Ergänzungen heraus, Aktivieren bringt sie zurück; ein Update ersetzt nur die eigenen.
  **Fehlt die Übung** (ihr Paket ist nicht installiert), wartet die Ergänzung und greift, sobald
  es kommt; die Rückfrage beim Import sagt es, der Paketmanager zeigt die Karte **„Ergänzt“**.
- **Anzeige:** Die Übungsseite nennt „ergänzt von „Knie-Reha““ und je Abschnitt klein „aus
  „Knie-Reha““.
- **Eigene Pakete (U4):** Was man an Übungen **anderer** Pakete geändert hat, reist als
  Ergänzung (`core.ergaenzungen.ergaenzung_aus` gegen den wirksamen Paketstand) — eine ganze
  fremde Übung bliebe beim Empfänger, wie sie ist; unveränderte fremde Übungen reisen gar nicht.

## Eigene Pakete (U4, Ben 9.11.2026)

`docs/plan_paketinhalte.md` §7, F5 („Übungen, Pläne und Kurse sollen exportiert werden
können“). Im Paketmanager die Karte **Eigene Pakete** (`views/eigene_pakete.py`, Route
`<basis>/eigen/<id>` bzw. `…/eigen/neu`): Kopf (Name, Beschreibung, „Was ist neu?“) und Inhalt —
Übungen (eigene und aus Paketen), Pläne des Profils, Kurse; was ein Plan oder Kurs braucht,
kommt von selbst mit (`core.eigenes_paket.noetige_uebungen`). Gespeichert in `own_package`
(Migration 048, `data/eigene_pakete.py`) mit **fester, zufälliger ID** — jede neue Fassung ist
bei allen, die das Paket haben, ein Update desselben Pakets; Pläne reisen mit ihrer ID als
Schlüssel, beim Empfänger bleibt es derselbe Plan.

- **Dateien:** „Datei fürs Paket“ in „Übung bearbeiten“ (Karte „Videos, Links und Dateien“) und
  in „Im Plan einstellen“ (Karte „Anweisungen“): Datei wählen (Bild, Video, Ton, PDF), Foto oder
  Video aufnehmen, aus der Fotoauswahl — jede Datei wird **sofort bereinigt** (keine
  Ortsangaben, `Paketablage.aufnehmen`) und als Paketdatei (`source = "paket"`) angehängt;
  der Titel lässt sich ändern. Kamera und Fotoauswahl nehmen das Ziel
  `paketdatei/<Übung>` bzw. `planpaketdatei/<Planübung>` (`core.anhaenge.Ziel`).
- **Exportieren und teilen:** Die App schlägt die Version vor — die erste 1.0.0; ist der
  Inhalt seit der letzten Fassung gleich (`inhalt_sha`, ohne Version, Neuigkeiten,
  Zeitstempel), dieselbe; sonst eine Stufe höher: **klein**, **mittel** oder **groß** (die
  Empfänger sehen die Stufe ohnehin am Unterschied, U6). Geschrieben wird JSON
  oder, mit Dateien, eine ZIP (`core.paketdatei.export_schreiben`, Dateien im Hintergrund, die
  Datenbank im Event-Loop), weitergegeben über das Teilen-Menü; gemerkt werden Version und
  Prüfsumme der Fassung.
- **Löschen** nimmt nur die Zusammenstellung weg — Übungen, Pläne, Kurse bleiben, und wer das
  Paket hat, behält es.

## Dateiformat

JSON, UTF-8. Version 1 (Übungen); **Version 2** fügt `kurse[]` hinzu, **Version 3**
`plaene[]` (Ben, 28.10.2026), **Version 4** Dateien (nur in einer ZIP, Abschnitt oben),
**Version 5** `ergaenzungen[]`, **Version 6** den Kursplan (`kurse[].kursplan`, die
Bausteine `plan_*` und Tests mit `aus`, Ben 16.11.2026 — Abschnitt
[Kursplan und Bausteine](#kursplan-und-bausteine-formatversion-6-ben-16112026)), **Version 7**
Fragen mit Antworten zum Antippen im Ablauf eines Plans (`fragen[].art`, Ben 17.11.2026),
**Version 8** „Übung machen“ im Kurs (Ben, 23.11.2026), **Version 9** den Bewegungssensor als
Startbedingung eines Laufs (`braucht = ["bewegung"]`) und ein festes Ziel neben dem Ziel aus
einem Test (`ziel` neben `ziel_aus`, beides Ben 25.11.2026), **Version 10** ein Ziel oder einen
Timer steigern (`steigern` am Baustein `plan_einstellen`, Ben 29.11.2026, P234).
Geschrieben wird
immer die **kleinste Version, die der Inhalt braucht** (`core.pakete.noetige_version`, das
Höchste zählt): eine Datei ohne Kurse und Pläne weiter als Version 1, ohne Pläne als
Version 2 — ältere Apps lesen sie. Eine Datei mit höherer Version, als die App kennt, lehnt
sie ab („Das Paket ist neuer als diese App — bitte die App aktualisieren.“). Eine Datei der
Version 1:

```json
{
  "format": "trainingsapp-uebungspaket",
  "version": 1,
  "paket": {
    "id": "…",
    "name": "Qigong",
    "beschreibung": "Acht Brokate und Stehen",
    "version": 2
  },
  "exportiert": "2026-10-14T18:00:00+00:00",
  "exercises": [
    {
      "key": "baum",
      "name": "Stehen wie ein Baum",
      "description": "Knie weich, Scheitel nach oben.",
      "icon_key": "self_improvement",
      "typen": ["Qigong"],
      "regionen": ["Rücken"],
      "spec": "halten"
    },
    {
      "key": "baum_tief",
      "name": "Stehen wie ein Baum, tief",
      "typen": ["Qigong"],
      "spec": "halten"
    }
  ]
}
```

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `format` | nein | `"trainingsapp-uebungspaket"`; fehlt es, gilt die Datei als Paket |
| `version` | nein | Formatversion (1). Höher → „App aktualisieren“ |
| `paket.name` | ja* | Anzeigename. *Fehlt der Kopf, gilt der Dateiname |
| `paket.id` | nein | sonst aus dem Namen (UUIDv5, Groß/klein egal) |
| `paket.beschreibung` | nein | ein Satz, erscheint in der Paketliste und beim Import |
| `paket.version` | nein | vom Autor gepflegt: **„X.Y.Z“** (Y und Z unter 100) oder eine ganze Zahl wie bisher. Gespeichert und in Paketdatei und Index geschrieben wird immer die Zahl X·10000 + Y·100 + Z — ältere Apps vergleichen so weiter richtig; eine bisherige Version 4 ist 0.0.4. Angezeigt wird „X.Y.Z“ (Ben, 9.11.2026, `core/paketversion.py`). Text nur in der vollen Form („3“ wäre sonst 3.0.0, die Zahl 3 aber 0.0.3) |
| `paket.neuigkeiten` | nein | kurzer Text: was in dieser Version neu ist — die App zeigt ihn unter „Updates“ und nach dem Einspielen einmal im Block „Neuigkeiten“ unter „Heute“, bis die Person ihn abhakt (private Pakete zuerst; `docs/plan_tutorials.md` §2) |
| `paket.braucht` | nein | **Voraussetzungen** (V3/V6, Ben 17.11.2026, `docs/plan_paketverweise.md`): `[{ id, name, version, quelle }]` — die Pakete, auf deren Übungen dieses verweist, die kleinste Version und die Paketdatei, aus der die App es laden kann. Schreibt das Werkzeug beim Bauen aus den Verweisen (`paket_werkzeug.voraussetzungen`; Version = die des Pakets daneben; `quelle` mit `--basis-url`, für ein privates Paket nur in einem privaten, der Code nie). Fehlt eines beim Import oder ist zu alt, nennt die Rückfrage es und bietet „Erst … laden“ an (ein privates fragt nach dem Code, P220); danach kommt das Paket noch einmal. Wer ohne importiert: Die fremden Übungen **warten** — Kapitel und Plan sagen, woher sie kämen, und kommt das Paket, trägt die App sie von selbst in Paket- und Kapitelpläne nach (V4, Migration 070 merkt `braucht` am Paket). Der Export eines eigenen Pakets vom Handy schreibt das Feld selbst (V5: installierte Version, Adresse der Quelle, bei privaten keine). Keine neue Formatversion — ältere Apps übergehen das Feld |
| `exportiert` | nein | Zeitpunkt des Exports, nur zur Information |
| `exercises[]` | ja* | Übungen — *darf fehlen, wenn `kurse[]` da ist |
| `kurse[]` | nein | Kurse (Version 2, `docs/plan_kurse.md`) — Felder unten |

Je Übung:

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `name` | ja | |
| `id` | nein | schreibt der Export; behält die Übung auf allen Geräten. Jede `id` im Paket (Paket, Übung, Kurs, Kapitel) besteht nur aus Buchstaben, Ziffern, `-` und `_`, 1–64 Zeichen (`^[A-Za-z0-9_-]{1,64}$`, UUIDs erfüllen das) — sonst lehnt der Import das Paket ab |
| `key` | nein | für Pakete von Hand: ID = UUIDv5 aus Paket-ID und Schlüssel (ohne `id` und `key` zählt der Name) |
| `description`, `icon_key` | nein | Symbolnamen wie im Editor (`ui/components/icons.py`) |
| `typen`, `regionen` | nein | Listen von Namen |
| `spec` | nein | Kurzname einer Vorlage: `saetze_wdh` (3 × 15), `halten`, `wdh_oder_halten`, `winkel`, `benchmark_zeit`. **Fehlen `spec` und `result_spec`, hat die Übung keine Felder** und wird nur abgehakt (Ben, 17.12.2026: „Die meisten user brauchen keine Sätze“; bis dahin galt `saetze_wdh`; ältere Apps lesen so nur eine TOML ohne `spec`, etwa den Seed — `bauen` schreibt `result_spec` ausdrücklich, ohne `spec` mit `fields = []`). Was beim Üben gefragt ist, bringt sein Feld selbst mit: eine Planübung mit eigenen Parametern, ein Ziel (`ziel` der Übung oder der Planübung, `core.standards.zusatzfelder`), ein Test, die Bedingung `summe` des laufenden Kapitels (`core.kurse.gefragte_felder`) und das Zählen mit dem Sensor (`core.zaehlen.zaehlt_ohne_feld`) — der Eintrag speichert die erweiterte Kopie, die Übung bleibt, wie sie ist |
| `result_spec` | nein | die vollständige Eingabe (`ResultSpec.to_dict()`), geht vor `spec`; schreibt der Export |
| `limit_spec`, `default_target` | nein | Objekte wie in der Datenbank |
| `timer[]` | nein | Timer-Profile der Übung (Ben, 17.10.2026; `docs/plan_einheit.md`, Stufe 3): je Profil `name`, `abschnitte[]` (`name`, `dauer_s`, `klang`, `zaehlt` — fehlt `zaehlt`, zählt der Abschnitt; seit 8.11.2026 wahlweise `ausfuehrung` = Tabelle Feld → Wert, etwa `{ variant = "links", weight = 10 }` — die Ausführung dieser Runde, eingetragen je Ausführung, nur `variant`, `weight`, `angle`, `side`; ältere Apps übergehen sie, `docs/plan_uhr_fokus.md` §3), `runden`, für eine Folge `teil_name` und `teile[]` (`name`, `runden`, `abschnitte[]`). `id` schreibt der Export; ohne sie eine feste aus Übung und Stelle. Fehlt `timer`, gilt eine Timer-Regel im `limit_spec` als Einzeltimer. Im Drei-Wege-Abgleich ein Feld |
| `uhr` | nein | Stoppuhr und Timer stehen in der Übung bereit (Ben, 18.10.2026; `docs/plan_stoppuhr.md`); fehlt = an, `false` = aus. Im Drei-Wege-Abgleich ein Feld |
| `zaehlt_als` | nein | „Zählt als“, wenn die Übung Haltezeit anbietet: `hold` (Haltezeit, ein Satz je Lauf) oder `duration` (Zeit); fehlt = Haltezeit. Ohne Haltezeit zählt die Uhr immer als Zeit. Im Drei-Wege-Abgleich ein Feld |
| `beschleunigung` | nein | Die Karte „Beschleunigungssensor“ (Ben, 4.11.2026; `docs/plan_beschleunigung.md` §3): eine Tabelle, etwa `beschleunigung = { wiederholungen = true, atmung = true }`, mit `wiederholungen` (Wahrheitswert; fehlt = an, wenn die Übung ein Feld der Art `reps` hat — ohne eins nie), `atmung` (Wahrheitswert; fehlt = an bei Typ „Atmung“), `vorlage` (Bewegung; fehlt = `auto`, „Automatisch“ — ein Schlüssel, den hrv-core nicht kennt, zählt wie `auto`) `feld` („Zählt in“ bei mehreren Wiederholungsfeldern, etwa `reps_2`; fehlt = das erste), `signal` (Bewegungstyp, Ben 12.11.2026: `hauptachse`, `x`, `y`, `z`, `neigung_zx`, `neigung_zy`, `betrag` — fehlt = wie die Vorlage; Achsen und Kippen meinen den Brustgurt, an einem anderen Gerät zählt „Automatisch“) und `atmung_bewegung` (Bewegungstyp der Atmung; fehlt = `kippen`, bisher der einzige). Fehlt das Feld, gilt überall die Vorgabe; der Export schreibt nur, was davon abweicht. Unbrauchbare Werte gelten als Vorgabe, das Paket bleibt lesbar — `trainingsapp-paket pruefen` meldet einen falschen Typ als Fehler, einen unbekannten Schlüssel als Hinweis; ältere Apps übergehen das Feld (keine neue Formatversion). In der App `exercise.acc_json` (Migration 037). Im Drei-Wege-Abgleich ein Feld — seit A6 (5.11.2026) auch **je Planübung** in `plaene[].uebungen[]` (fehlt = wie die Übung) |
| `gps` | nein | Die Karte „GPS“ (Ben, 13.11.2026; `docs/plan_gps.md` §12): eine Tabelle `gps = { art = "gehen", tempo = [3.0, 4.0, 5.0, 6.0] }`. Mit `art` (Rechenart: `gehen`, `laufen`, `rad` — je Kilometer bzw. beim Rad je fünf, min/km bzw. km/h) steht die Übung unter „Messung → GPS“ zur Wahl, und das Training wird bei ihr eingetragen; `tempo` sind vier aufsteigende Grenzen in km/h für „Zeit je Tempo“ mit festen Stufen (fehlt = die Vorgabe „mittel“ der Rechenart). Fehlt das Feld, ist GPS aus; der Export schreibt es nur, wenn es an ist. Unbrauchbares gilt als aus bzw. als Vorgabe, das Paket bleibt lesbar — `trainingsapp-paket pruefen` meldet eine fehlende Rechenart, einen falschen Typ und unbrauchbare Grenzen als Fehler, eine unbekannte Rechenart oder einen unbekannten Schlüssel als Hinweis; ältere Apps übergehen das Feld (keine neue Formatversion). In der App `exercise.gps_json` (Migration 062). Im Drei-Wege-Abgleich ein Feld („GPS“); je Planübung gibt es es nicht. Koordinaten reisen nie in einem Paket |
| `bedingung` | — | **Nur je Planübung** (`plaene[].uebungen[]`, siehe unten) — an der Übung seit 8.11.2026 nicht mehr (Ben: „in Einzelübungen macht das keinen Sinn“); ein `bedingung` an der Übung übergeht die App |
| `takt` | nein | Der **Takt** der Übung (Ben, 5.11.2026; `docs/plan_taktgeber.md` §2): eine Tabelle `takt = { name = "4-7-8", phasen = [{ name = "ein", dauer_s = 4, art = "ein" }, { name = "halten", dauer_s = 7, art = "halten" }, { name = "aus", dauer_s = 8, art = "aus" }], tempo = 1.0 }` — je Phase `name`, `dauer_s` (Sekunden, auch Zehntel, 0,1–600), `art` (`ein`, `aus`, `halten`, `ab`, `auf`, `frei`; fehlt = `frei`), `klang` (Schlüssel wie beim Timer; fehlt = Vorgabe je Art); am Takt `name`, `tempo` (Faktor 0,5–2, fehlt = 1), `runden` (Zahl; fehlt = endlos), `animation` (`puls`, `kreis`, `kreis_halten`, `box`, `balken`, `welle`; fehlt = nach Phasenzahl), `zaehlt` (Wahrheitswert, „Takt zählt“ — jede volle Runde eine Wiederholung, Zähl-Teil mit Quelle `takt`, seit Teil 2; fehlt = false, die Vorlagen Kniebeuge und Liegestütz haben es an), je Phase wahlweise `bild` (Pfad in der App-Ablage — nur vorbereitet, reist nicht sinnvoll im Paket). Fehlt das Feld oder ist keine Phase brauchbar, hat die Übung keinen Takt; unbrauchbare Phasen fallen weg, Unbekanntes gilt als Vorgabe, das Paket bleibt lesbar — `trainingsapp-paket pruefen` meldet einen falschen Typ als Fehler, einen unbekannten Schlüssel, eine unbekannte Art oder einen unbekannten Klang als Hinweis; ältere Apps übergehen das Feld (keine neue Formatversion). In der App `exercise.takt_json` (Migration 038). Im Drei-Wege-Abgleich ein Feld. Ein Takt je Timer-Abschnitt steht in `timer[].abschnitte[].takt` (gleiches Format) und geht der Übung vor — seit A6 (5.11.2026) auch **je Planübung** in `plaene[].uebungen[]` (fehlt = wie die Übung) |
| `default_felder` | — | **überlesen** seit 22.10.2026 (P79, C2): Was die Übung hat, bieten alle Pläne an; weniger stellt man in der Planübung ein. Der Export schreibt es nicht mehr |
| `media[]` | nein | `{kind, source, uri, title, license}`; leere `uri` und `source: "local"` fallen weg. `uri` nur `https://…` oder `mailto:…` — andere Schemata (`http://`, `intent://`, `tel:`, `file://`) verwirft der Import still, die Übung bleibt; die App öffnet außerdem vor jedem Tipp nur solche Adressen (`core/links.py`, auch für Links im Kapiteltext). Seit U3 auch **Dateien aus dem Paket**: `source = "paket"`, `uri = "medien/<sha256>.<endung>"` (Abschnitt „Pakete mit Dateien“). **Rollen** (Ben, 12.11.2026, `core/material.py`, überall, wo Medien stehen — Übung, Planübung, Ergänzung, Kapitel): `rolle = "begleitung"` (läuft beim Üben mit; ohne Angabe eine Erklärung), `zeigen = true` (eine Erklärung öffnet sich beim ersten ▶ von selbst, bis sie abgehakt ist), `ersetzt = "<uri>"` (dieses Stück ersetzt das mit dieser Adresse — an der Planübung eines der Übung, in einer Ergänzung das Standard-Stück). Ältere Apps überlesen die drei Felder. **Bewegung und Symbol** (M1/M2, Ben 18.11.2026, `docs/plan_medienrollen.md`): `rolle = "bewegung"` an einer **Bilddatei** des Pakets (Übung oder Planübung) — der Fokus zeigt sie als Animation: ein Streifen (Breite genau ein Vielfaches der Höhe, PNG oder JPEG) läuft im Takt, ein GIF als Schleife, anderes als Standbild; mehrere je Übung, die erste ist die Vorgabe (Planübung vor eigenem Bild vor Übung), „1/2 ›“ blättert. **Laufart** (Ben, 30.11.2026, `docs/plan_bewegung_uhr.md`): `lauf = "kreis"` an einer Bildfolge — die Bilder sind ein **Umlauf** statt eines Hinwegs (ohne Angabe: hin und zurück); `wende = 13` (Bildnummer ab 1, nur beim Umlauf; ohne Angabe die Mitte) ist das Bild am Ende des Hinwegs, danach führt der Rückweg über die übrigen Bilder zurück zu Bild 1. „ab“/„ein“ spielt den Hinweg, „auf“/„aus“ den Rückweg, „halten“ bleibt stehen, wo die vorige Phase aufhörte; folgen mehrere Phasen derselben Richtung aufeinander (Haltephasen dazwischen zählen nicht), teilen sie sich den Weg nach ihrer Dauer („ab 2 · halten 1 · ab 1 · auf 2“: zwei Drittel, halten, der Rest — gilt für beide Laufarten); ohne Takt läuft ein Umlauf in 3 s einmal herum. An einem GIF oder Standbild wirkt `lauf` nicht (Hinweis von `pruefen`). Ältere Apps überlesen beide Felder und spielen die Folge hin und zurück. `rolle = "symbol"` an einer SVG- oder PNG-Datei der **Übung** (höchstens eine) — sie steht statt des eingebauten Symbols (`symbol`), ein SVG eingefärbt wie die eingebauten; ein eigenes Foto geht vor. Beide stehen nicht unter „Material“. Ein Link oder Video als Bewegung zeigt die App noch nicht — `pruefen` meldet es als Fehler. Ältere Apps zeigen beide als Erklärung. **Zeitpunkt und Abschnitte** (Ben, 18./19.11.2026, `docs/plan_medien_zeitpunkte.md`, überall, wo Medien stehen — auch am Plan, `plaene[].medien`): `wann = "nachher"` (eine Erklärung geht nach „Fertig“ der Übung auf, am Plan nach der letzten Übung bzw. dem Workout; ohne Angabe: vorher) oder `wann = "bei"` mit `bei = { art = … }` — `art = "abschnitt"` mit `name` (ein Timer-Abschnitt dieses Namens beginnt), `"satz"` mit `n`, `"zeit"` mit `sekunden` (seit dem Start der Uhr), `"wdh"` mit `n` (gezählte Wiederholungen), am Plan `"antwort"` mit `antworten = ["…"]` (eine Antwort auf eine Frage des Ablaufs) — das Stück meldet sich dann unter der Uhr bzw. geht nach der Antwort auf; gerechnet aus Uhr, Zählung und Wahl, **nie aus Messwerten**. `oft = "immer"` (kommt jedes Mal von selbst, nicht nur bis es abgehakt ist; daneben `zeigen = true` setzen, damit eine ältere App es wenigstens beim ersten Mal zeigt). `abschnitte = ["Ausführung", "Hinweise"]` — die Abschnitte der Beschreibung (`## Name`), zu denen das Stück gehört; das Blatt beim Üben stellt es unter jeden davon, ein Abschnitt der Übungsbeschreibung kommt dafür ins Blatt. Ältere Apps überlesen die vier Felder; `pruefen` gibt Hinweise zu Unbekanntem und zu Abschnitten, die die Beschreibung nicht hat. **Dateien an Wegen** (Ben, 19.11.2026, `docs/plan_medien_einheitlich.md` §5): Im Ablauf eines Plans trägt `kanten[].inhalt.medien[]` neben Links (`{uri, title}`) auch Dateien aus dem Paket — `{uri = "medien/<sha256>.<endung>", source = "paket", kind, title, text}`; sie reisen in der ZIP mit. Keine neue Formatversion: Eine ältere App zeigt das Stück, öffnet es aber nicht. **Beschriftung** (Ben, 19.11.2026, `docs/plan_medien_einheitlich.md`): `text = "…"` — ein Satz oder zwei unter dem Titel (worauf achten, was zu sehen ist); steht unter der Zeile des Stücks und unter dem eingeblendeten Stück beim Üben. Ältere Apps überlesen das Feld (sie lesen nur die Felder, die sie kennen: `core.models.zeit_zusatz_lesen`). **Titelbild** (Ben, 27.11.2026, `docs/plan_kurs_medien_ansicht.md` §3): `titelbild = "medien/<sha256>.jpg"` (ein Bild aus dem Paket — es reist in der ZIP mit), `titelbild = "text"` (nur die Aufschrift auf einer Fläche) oder fehlt (automatisch: das Bild, das auf dem Gerät beim Hinzufügen entstand, sonst der Titel); `titelbild_text = "…"` — die Aufschrift, über das Bild gesetzt. `titelbild_lage = [Zoom, waagrecht, senkrecht]` — der **Ausschnitt**, den die Karte zeigt (Zoom 1 bis 4; Lage −1 = links bzw. oben bis 1 = rechts bzw. unten; fehlt = das ganze Bild, mittig); das Bild selbst bleibt ganz. Ein **Bild** ohne `titelbild_lage` steht ganz in der Karte, in seinem Format — hochkant wie quer (seit 7.12.2026, `docs/plan_kurs_medien_ansicht.md` §14); ältere Apps zeigen davon die Mitte in 4:3. Nie eine Adresse im Netz (eine solche verwirft der Import). Ältere Apps überlesen die drei Felder; keine neue Formatversion. Was jemand als „gesehen“ abgehakt hat, steht nie im Paket |
| `bewegung` | nein | Die **Vorgabe** unter den Bewegungen der Übung (Ben, 30.11.2026, `docs/plan_bewegung_uhr.md` §2.3, Migration 075): die Nummer einer Bewegung ab 1 — gezählt werden die Medien mit `rolle = "bewegung"` in ihrer Reihenfolge —, die der Fokus zuerst zeigt; `false` = der Fokus zeigt keine Bewegung der Übung. Fehlt das Feld, ist es die erste. Eine Bewegung der Planübung geht weiter vor. Ein eigenes Bild am Gerät reist nie im Paket, seine Wahl als Vorgabe auch nicht. Im Drei-Wege-Abgleich ein eigenes Feld (wer die Vorgabe ändert, bekommt neue Bilder eines Updates trotzdem). Unbrauchbares und eine Nummer über die Bewegungen hinaus gelten als „die erste“ — `pruefen` meldet es als Hinweis. Ältere Apps überlesen das Feld |
| `variante_von` | — | **überlesen** seit 26.10.2026: „Im Verlauf zusammen mit“ (Kopie teilt die Kachel des Originals) ist ausgebaut; der Export schreibt es nicht mehr, `trainingsapp-paket pruefen` prüft es nicht mehr |

Je Kurs (`kurse[]`, Formatversion 2):

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `name` | ja | |
| `id` / `key` | nein | wie bei Übungen: ID = UUIDv5 aus Paket-ID und `kurs:<key>` |
| `beschreibung` | nein | |
| `freischaltung` | nein | `frei`, `rueckfrage` (Vorgabe), `streng` |
| `kopie_von` | nein | nur in Exporten der App (Migration 067, Ben 17.11.2026): die **Kopie eines Paketkurses** nennt ihr Original — `{ kurs, paket, version, kapitel = { neu = alt }, bloecke = { neu = alt } }`. Kein Inhalt, zählt für kein Update; `trainingsapp-paket uebernehmen` führt die Kopie damit in ihren Kurs zurück. Ältere Apps übergehen das Feld |
| `kursplan` | nein | der Kurs baut **einen Plan**, der über die Kapitel wächst (Formatversion 6, Abschnitt [Kursplan und Bausteine](#kursplan-und-bausteine-formatversion-6-ben-16112026)); fehlt = jedes Kapitel legt wie bisher seine eigenen Pläne an |
| `kapitel[]` | ja | mindestens eines, in dieser Reihenfolge |

Je Kapitel: `titel` (Pflicht), `key` (nie ändern — die Kapitel-ID folgt daraus und
der **Fortschritt der Nutzer hängt daran**; ohne `key` zählt die Nummer), `text`
(Markdown; Bilder `![…](https://…)` darin lädt die App erst, wenn die Person es unter Einstellungen → Updates einschaltet — bis dahin stehen sie als Link „[Bild: …]“, `core/kapiteltext.py`, Sicherheitsdurchsicht S2), `media[]` (wie bei Übungen, zusätzlich `kind: "audio"`), `plaene[]`
(`{name, wochentage: [0..6], uebungen: [{uebung: <key|id>, ziel?, felder?, beschleunigung?,
takt?, bedingung?}]}` — `beschleunigung` und `takt` je Planübung wie an der Übung, A6 5.11.2026: fehlt =
wie die Übung, `takt = {}` = ausdrücklich keiner; was keine Tabelle ist, gilt als „wie die
Übung“ — ebenso ein `takt` ohne brauchbare Phase (Prüfrunde A6: nie „keiner“, sonst schaltete
ein Tippfehler den Takt der Übung ab); eine Tabelle `beschleunigung` ist immer eine eigene
Karte, Unbrauchbares darin die Vorgabe wie an der Übung; `trainingsapp-paket pruefen` meldet
beides auch hier, mit Plan und Übung als Ort. Ältere Apps übergehen beide, der Export schreibt
sie nur, wo die Planübung eigene hat) und
`bedingung` (`{art: "gelesen"}` Vorgabe · `{art: "summe", uebung, feld, soll}` ·
`{art: "tage", soll}` · `{art: "messung", soll}` in Minuten). `uebung` ist der
Schlüssel einer Übung desselben Pakets oder eine ID. Statt `text` und `media` kann ein Kapitel
eine Folge von **Blöcken** tragen (`bloecke[]`, je Block `art` und `id`): `text`, `medium`,
`frage`, `test`, `auswahl` — Felder in `docs/plan_kurse.md` §7 — und die drei Bausteine am
Kursplan (Abschnitt unten). Ältere Apps überlesen `bloecke`.

Import: Kurse folgen den Regeln der Übungen (neu → anlegen; gleiches Paket →
Stand der Datei, Kapitel gleicher ID behalten den Fortschritt; eigene/fremde →
bleiben). Entfernen nimmt die Kurse aus der Liste, „Wieder installieren“ holt sie
aus dem Paketstand (`course.package_standard_json`) zurück.

Je Plan (`plaene[]`, Formatversion 3, `docs/plan_import_links_plaene.md` §3): `name`
(Pflicht), `key` (nie ändern — die Plan-ID folgt daraus, je Profil: UUIDv5 aus Paket,
`plan:<key>` und Profil; Buchstaben, Ziffern, `-`, `_`, höchstens 64 — fehlt er, entsteht er
aus dem Namen, und was kein Schlüssel ist, wird gefaltet statt abgelehnt: „Rücken stark“ →
`ruecken-stark`, `core.pakete.plan_schluessel`, K34 vom 11.11.2026), `beschreibung`, `wochentage`, `uebungen[]` wie in der
Kapitel-Vorlage (seit 8.11.2026 auch **`bedingung` je Planübung**, `docs/plan_workout.md` §1:
`{ art = "wdh" | "wdh_in_zeit" | "zeit" | "gemacht" | "skala", n, sekunden, hart, inhalt = { text, url },
zweig = "A"…"D", dann, sonst, wege = [{ ziel, text }] }` — `dann`, `sonst` und `wege[].ziel` als
**Position** `"#n"` der Planübung im Plan (auch die eigene: Schleife), der Import übersetzt sie
in IDs; `skala` ist eine Selbsteinschätzung ab `n`; P97), dazu `timer` (Plan-Timer),
`weiter_automatisch` (seit Migration 043 = Übergang **hart**), `pause_ohne_timer` und — seit
17.11.2026 (`docs/plan_medien_reiter.md` §4, Migration 069) — **`medien` am Plan selbst**: eine
Liste wie `media` eines Kapitels (`{ uri, title, kind, source, license, zeigen }`, auch
Paketdateien), gezeigt am Kopf des Plans und im Start-Bild des Workouts, `zeigen` = vor dem
ersten Start von selbst. Eine Begleitung gibt es am Plan nicht — `rolle = "begleitung"` liest
die App als Erklärung. Im Drei-Wege-Abgleich ein Feld (hat die Person die Liste geändert,
bleibt ihre). Ältere Apps übergehen das Feld (keine neue Formatversion).

**Übungen anderer Pakete** (V1, Ben 17.11.2026, `docs/plan_paketverweise.md`): `uebung =
"kniebeuge", paket = "Standard"` — an jeder Planübung, auch in Kapitelplänen und im
Kursplan, an Bedingungen und Blöcken; in einer Marke `<block>:<Paket>/<schlüssel>`
(`"dazu:Standard/kniebeuge"`). `paket` ist Name oder ID; „Standard“ (oder leer bei
Ergänzungen) ist das Grundpaket. Liegt das genannte Paket als TOML daneben, gilt die ID aus
seinem Kopf (`core.paketdatei.nachbar_namen`) — sonst die aus dem Namen. „Daneben“ heißt unter
einem Ordner `pakete/`: jede TOML darunter, auch in anderen Unterordnern
(`core.paketdatei.nachbar_tomls`, siehe „Inhalte pflegen“). Aufgelöst beim Lesen
(`core.pakete.verweise_aufloesen`): Die gebaute JSON trägt die ID wie bisher, keine neue
Formatversion.

**Gezeichneter Ablauf** (8.11.2026 spät, `docs/plan_verzweigungen.md` §8, G4): je Plan — auch
in Kurskapiteln — wahlweise `ablauf = { an = true, start = "#1", kanten = [{ von, nach, ausloeser
= "frei" | "zeit" | "wdh" | "wdh_in_zeit" | "skala", n, sekunden, bis, pflicht, ausfuehren,
wiederholen, text, inhalt = { text, url, medien = [{ uri, title }] } }], fragen = [{ id = "?1", text, min, max }] }`
(`inhalt.medien`: weitere Links am Weg, seit 19.11.2026 — ältere Apps lesen nur `text` und `url`;
`sekunden` nur bei `wdh_in_zeit`, seit 8.11.2026 abends). Knoten sind **Positionen**:
Planübungen `"#n"`, Fragen (Entscheidungsknoten) `"?n"`, dazu `"__ende__"` (Ende des Workouts)
und `"__zurueck__"` (dorthin, wo man herkam — Einschub; `wiederholen` = die unterbrochene noch
einmal). Der Import übersetzt in IDs (eine fehlende Übung nimmt ihre Kanten mit), der Export
schreibt den Ablauf nur, wenn der Plan einen hat; ohne `an` läuft der Plan als Kette mit den
`bedingung`-Feldern. Eine ältere Fassung mit `zweig`, `dann`, `sonst` oder `wege` an der
Planübung liest die App als diesen Ablauf (P108, `PlanVorlage.zweige_als_ablauf`; die Prüfung
gibt einen Hinweis). `trainingsapp-paket pruefen` meldet eine Kante ohne Position als Fehler,
einen unbekannten Auslöser als Hinweis; ältere Apps übergehen das Feld. Je Planübung dazu
`beiname` (Text, unterscheidet zwei gleiche Übungen im Bild: „2. Durchgang“).
**`ohne_start = true`** (Ben, 16.11.2026, `docs/plan_verzweigungen.md` §8.13): Der Start ist
ausdrücklich leer — die Person hat ihn aus dem Bild genommen, keine Planübung rückt von selbst
nach (ohne `start` und ohne diesen Vermerk gilt wie bisher die erste Planübung). Ein geleerter
Ablauf reist als `ablauf = { an = true, ohne_start = true }` und kommt leer an; eine App vor
dieser Fassung kennt den Schlüssel nicht und liest `{ an = true }` — das Workout folgt dort der
Liste. Kein neuer Stand der Formatversion.
**`kanten[].vorschlagen = true`** (Ben, 17.11.2026, `docs/plan_verzweigungen.md` §8.13 Punkt 7)
— nur an einem Weg **aus einer Frage**: Trifft die Antwort ihn, geht es nicht von selbst
weiter; er steht als Vorschlag des Plans da (mit seinem `text`), die Person tippt. Ohne den
Schlüssel wird der Weg sofort gegangen, wie bisher — eine Frage kann Wege beider Art haben.
Eine App vor dieser Fassung kennt den Schlüssel nicht und geht den Weg sofort. Kein neuer
Stand der Formatversion.
**Fragen mit Antworten zum Antippen** (Ben, 17.11.2026, `docs/plan_verzweigungen.md` §8.13
Punkt 9, **Formatversion 7**): `fragen[].art = "skala"` (Vorgabe, darf fehlen) · `"ja_nein"` ·
`"auswahl"`; bei `auswahl` dazu `antworten = ["leicht", "passend", "schwer"]` (höchstens acht,
ohne Antworten gilt die eine Antwort „Weiter“) und wahlweise `mehrfach = true` (mehrere
ankreuzen). Ein Weg aus einer solchen Frage nennt, bei welchen Antworten er gilt:
`ausloeser = "antwort"`, `antworten = ["Ja"]` — der Wortlaut der Antwort, bei Ja/Nein „Ja“ und
„Nein“; ein freier Weg gilt bei jeder anderen. `trainingsapp-paket pruefen` gibt einen Hinweis
bei einer unbekannten Art, einer Auswahl ohne Antworten, einem Weg ohne `antworten` (dann gilt
„frei“) und einer Antwort, die die Frage nicht kennt. Ein Paket mit so einer Frage wird als
Version 7 geschrieben: Eine ältere App läse sie als Skala und ginge bei jeder Antwort den
ersten Weg — sie lehnt die Datei ab.

**Anweisungen je Planübung** (U2, Ben 9.11.2026, `docs/plan_paketinhalte.md` §9, F6) — in
`plaene[].uebungen[]` und in Kurskapiteln: `beschreibung` (ein Text mit `## Name`-Zeilen wie die
Beschreibung der Übung, `core/beschreibung.py`) und `medien` (eine Liste wie `media` der Übung:
`{ uri, title, kind, source, license }`). Was die App nicht öffnen darf (nur `https://` und
`mailto:`), Dateien vom Gerät und Töne fallen beim Import still weg; `trainingsapp-paket
pruefen` gibt dazu einen Hinweis. Die Anweisungen gelten nur in diesem Plan — die Beschreibung
der Übung bleibt im „i“; beim Üben zeigt der Knopf **Material** (Buch-Symbol neben dem „i“ und
im Fokus), dass es welche gibt (`core/material.py`, `components/material.py`). In der App
`plan_item.description`/`media_json` (Migration 046), bearbeitet in „Im Plan einstellen“, Karte
„Anweisungen“. Ältere Apps übergehen beide Felder (keine neue Formatversion).

**Kurzziel unter der Uhr** (Ben, 9.12.2026, `docs/plan_kurs_uebungen.md` §16): Ein Abschnitt mit
dem Namen `## Kurzziel` — in `beschreibung` der Planübung oder in `description` der Übung — steht
beim Üben als ein Satz unter der Uhr (`core.beschreibung.kurzziel`; Vorrang: Lauf im Kurs
(`kurzziel` am Block `test`) vor Planübung vor Übung). Kein eigenes Feld: Der Abschnitt reist im
Text mit, ältere Apps zeigen ihn als Abschnitt der Beschreibung bzw. der Anweisungen.

Import: Ein Paketplan wird **im aktiven Profil** angelegt; andere Profile bekommen ihn beim
nächsten Start (`PaketRepo.plaene_nachlegen`). Ein neuer Stand geht **je Feld und je
Planübung** (U2, 9.11.2026, `core.pakete.plan_abgleichen`): Was die Person nicht angefasst hat
(Vergleich mit `plan.package_standard_json`), bekommt das Update; neue Planübungen kommen dazu;
was sie geändert oder **herausgenommen** hat, bleibt so. Eine Planübung wird über ihre Übung und
ihr wievieltes Vorkommen erkannt (`baum#2`) und behält ihre ID (Einträge und Wege zeigen
darauf). Hat der Plan einen gezeichneten Ablauf oder Zweige und verschöben sich die
Planübungen, bleibt die eigene Fassung ganz — sonst zeigten die Wege auf andere Übungen. Im
Papierkorb bleibt ein Plan dort.

**Plan neu laden** (U2, F7): Im Plan-Editor steht unter dem Namen, woher ein Plan kommt
(„Aus Paket „Qigong““, „Aus Kurs „…“ · Kapitel“), mit **„Neu laden …“** — ein Blatt mit
**„Fehlendes zurückholen“** (Herausgenommenes kommt wieder, eigene Änderungen bleiben) und
**„Auf Paketstand setzen“** bzw. **„Wie im Kapitel“** (alles wie in der Quelle, zweiter Tipp).
Geht nur, solange das Paket installiert und aktiv ist bzw. den Kurs gibt; ein Plan im Papierkorb
kommt dabei zurück, Einträge bleiben (`PaketRepo.plan_neu_laden`,
`KursRepo.kapitelplan_neu_laden`). Der Paketmanager zeigt je Paket die Karte **„Pläne“** mit
Zustand (wie im Paket · von dir geändert · im Papierkorb · gelöscht); ein gelöschter Plan lässt
sich dort **„Wieder anlegen“** (`PaketRepo.plan_wieder_anlegen`, auch hinter dem Grabstein).
Die Kursseite hat im Menü **„Kurs neu laden …“** (`KursRepo.kurs_neu_laden`): die Pläne aller
erreichten Kapitel — vorhandene wie oben, gelöschte entstehen neu (aktiv nur im laufenden
Kapitel); der Fortschritt bleibt. Mit gezeichnetem Ablauf holt „Fehlendes zurückholen“ nichts
zurück, wenn sich dafür Positionen verschieben müssten — dann hilft nur der harte Weg. Entfernen des Pakets legt seine Pläne in den Papierkorb, Deaktivieren
versteckt sie wie die Übungen. Nicht mehr im Paket → bleibt (ein Plan ist etwas Eigenes,
sobald er geübt wird). Export: die Gruppe „Pläne“ im Exportdialog — ein Plan nimmt seine
Übungen mit. **Platzhalter** (`$auswahl`, `$test.duration` — Kurs stellt den Plan aus
einer Auswahl zusammen, P90, nicht gebaut) überliest diese App, statt die Datei abzulehnen.

**IDs von „Standard“:** Sie bleiben, wie sie vor den Paketen waren —
UUIDv5 nur aus dem Schlüssel (`seed_id`); die Paket-ID stammt aus dem früheren
Namen „Grundausstattung“ (Konstante `GRUNDAUSSTATTUNG`). Für alle anderen Pakete
gehört die Paket-ID in die Ableitung, damit zwei Pakete denselben Schlüssel
verwenden dürfen.

### Kursplan und Bausteine (Formatversion 6, Ben 16.11.2026)

`docs/plan_kurs_ablauf.md` §3 und §11; Rechnung `core/kursplan.py`, Blöcke
`core/kursbloecke.py`, Datenbank `data/kurse.py` (Migration 064). Bisher legt jedes Kapitel
eigene Pläne an und deaktiviert sie beim Abschluss. Ein Kurs mit **`kursplan`** baut
stattdessen je Profil **einen** Plan, der über die Kapitel wächst — die Kapitel tragen dafür
**Bausteine**: Blöcke, die man nicht liest, sondern die den Plan ändern. Jeder Baustein wird
eine oder mehrere Zeilen der Karte „Das ändert sich an deinem Plan“; **nichts ändert sich ohne
Tipp**, jede Zeile lässt sich abwählen, und was die Person selbst eingestellt hat, bleibt
(„Dein Plan weicht ab“). Gerechnet wird aus dem Plan, der eigenen Wahl und Einträgen, nie aus
Messwerten.

`kurse[].kursplan` (eine Tabelle; schon die leere `[kurse.kursplan]` schaltet den Kursplan ein):

| Feld | Bedeutung |
|---|---|
| `name` | Name des Plans — fehlt er, heißt der Plan wie der Kurs |
| `wochentage` | `[0..6]`, fehlt = jeden Tag |
| `grundlage` | der Schlüssel (`key`) eines Plans aus `plaene[]` **dieses Pakets** — der Kursplan beginnt als Kopie davon (Planübungen, Beschreibung, Timer, Übergang); der Paketplan selbst bleibt daneben, wie er ist |
| `vorlage` | eine Plan-Vorlage wie in `kapitel[].plaene[]` (`uebungen[]`, wahlweise `ablauf`, `anpassung`), die **sonst nirgends erscheint**; ihr `name` und ihre `wochentage` zählen nicht |

Die **Grundlage** hat damit drei Arten: **leer** (weder `grundlage` noch `vorlage` — der Plan
entsteht mit dem ersten „Übernehmen“), **ein Plan des Pakets** (`grundlage`) oder **eine
Vorlage im Kurs** (`vorlage`); beides zugleich ist ein Fehler. Hat die Grundlage Übungen,
entsteht der Plan beim Start des Kurses. Kapitel abschließen deaktiviert ihn nicht; „Von vorn“
macht ihn zum früheren Durchlauf.

Die drei **Bausteine** in `kapitel[].bloecke[]` — jeder braucht eine feste `id` (Buchstaben,
Ziffern, `-`, `_`, nicht `ende` und nicht `g`; im Kurs eindeutig wie jede Block-ID):

| `art` | Felder | Zeile in der Karte |
|---|---|---|
| `plan_uebung` | `uebung` (Schlüssel oder ID) **oder** `aus` (`id` einer `auswahl`: „die gewählte“ — bei `anzahl` ≥ 2 alle Gewählten), `hinter` (Marke; fehlt = ans Ende), dazu wahlweise `ziel` (Tabelle Feld → Wert) oder `ziel_aus` (`id` eines `test`) mit `faktor` (0,1–3, Vorgabe 1), `felder` (Liste der Parameter; `[]` = nur abhaken), `timer` (ein Timer-Profil wie in `timer[]` der Übung), `takt` (wie an der Planübung, `{}` = ausdrücklich keiner) | „Käfer kommt dazu — hinter Planke“, je Angabe eine weitere: „Ziel für Käfer: 30 Wiederholungen — aus deinem Test“ |
| `plan_einstellen` | `an` (Marke; fehlt = der Plan selbst) und mindestens eine Angabe: an der Planübung `ziel` oder `ziel_aus` + `faktor`, `felder`, `timer`, `takt`, `steigern` (Formatversion 10, unten); am Plan `timer` (für alle Übungen) und `takt`; immer am Plan `uebergang` (`hart` oder `weich` — nur die Vorgabe, umschalten kann die Person jederzeit) und `pause_ohne_timer` (`true`/`false`) | „Timer für Käfer: 3 Runden …“ · „Übergang im Workout: weich“ |
| `plan_weg` | `von`, `zu` (Marken; `zu` auch `ende`), `kante` — wie eine Kante im `ablauf` eines Plans, ohne `von` und `nach`: `ausloeser` (`frei`, `zeit`, `wdh`, `wdh_in_zeit`, `skala`), `n`, `sekunden`, `bis`, `pflicht`, `ausfuehren`, `wiederholen`, `text`, `inhalt`; fehlt sie, ist der Weg frei. Der erste Weg macht den Plan zum Workout | „Von Planke weiter zu Käfer nach 60 s — Pflicht“ |

**Dauern aus Antworten** (`takt_aus`, Ben 9.12.2026: „Mach dass man im letzten Kapitel noch
einmal alles einstellen kann … Wo die Pause, wieviel ein, wieviel aus, wieviel Pause“): An
`plan_uebung` und `plan_einstellen` setzt `takt_aus = [{ frage, phase, abschnitt }]` die Dauer
einer Phase aus der Antwort auf eine **Skala-Frage** des Kurses (`frage` wie in `wenn`: die `id`
einer Frage im Kapitel oder `<test>.f:<frage>`). `abschnitt` nennt den Abschnitt des `timer`,
dessen Takt gemeint ist; ohne ihn gilt die Angabe dem `takt` des Bausteins. Die Antwort ist die
Dauer in Sekunden, **0 nimmt die Phase heraus**. Ohne Antwort gilt, was im Takt steht. In der
Karte steht die Zeile dann „mit deinen Zeiten“; ändert die Person eine Antwort, bietet die Karte
den Wert neu an (die ID der Zeile trägt ein Zeichen der Antworten, `core/kursplan.py`
`_alte_antworten_vergessen`). Eigene Wahl, kein Messwert (Regel der Kursbedingungen). Ältere Apps
überlesen das Feld und nehmen den Takt, wie er dasteht — keine neue Formatversion. `pruefen`
meldet eine Frage, die es nicht gibt oder die keine Skala ist, und einen Abschnitt oder eine
Phase, die es im Takt nicht gibt. Der Kurs-Editor zeigt das Feld nicht, behält es aber.
Rechnung: `core/kursbloecke.takt_aus_antworten`.

**Takt und Timer mit mehreren Abschnitten** (Ben, 14.12.2026, `docs/plan_taktgeber.md` §12):
Hat ein `timer` mehr als einen Abschnitt, läuft je Abschnitt nur der Takt, der **am Abschnitt**
steht (`abschnitte[].takt`); ein Abschnitt ohne Takt ist still. Ein `takt` an Übung, Planübung,
Plan oder Lauf gilt bei der Stoppuhr und bei Timern mit einem Abschnitt — neben einem Timer mit
mehreren Abschnitten läuft er nicht. Der Behelf `takt = {}` an der Planübung, um in einem
Abschnitt ohne Takt den Takt der Übung abzuschalten, ist damit unnötig. `pruefen` meldet den
Fall noch nicht.

`ziel_aus` geht vor `ziel`: Das Ziel ist der Testwert × `faktor`, im Feld des Tests (bei Sätzen
als ein Satz). `auswahl` und `test` ändern in einem Kursplan-Kurs nichts von selbst — sie
liefern Wahl und Wert, auf die sich Bausteine beziehen.

**Ein Test misst die Übung, die er nennt (`uebung`) — oder „die gewählte“** (Ben, 16.11.2026):
Mit `aus = "<id einer auswahl>"` statt `uebung` gilt er der Übung, die die Person in dieser
Auswahl gewählt hat (bei `anzahl` ≥ 2 jeder Gewählten einzeln, je mit eigenem Wert). Ein
Baustein mit `ziel_aus` nimmt dann den Wert **seiner** Übung. Das geht auch in einem Kurs mit
Kapitelplänen: Die Gewählte bekommt ihr Ziel aus ihrem eigenen Test — dort muss die Auswahl
aber **im selben Kapitel** stehen wie der Test (im Kursplan-Kurs darf sie in einem früheren
stehen: die Wahl steht dann im Kursplan). `feld` gilt für alle Übungen der Auswahl; hat eine
das Feld nicht, bekommt sie keinen Testwert. Ein Test mit `aus` braucht Formatversion 6.

**Test mit Vorgabe — der Test läuft mit der Uhr** (Ben, 16.11.2026: „Anstrengung kann Menge,
Zeit, Skala sein. Skala kann ab, bis oder dazwischen sein“; `docs/plan_kurs_ablauf.md` §3.3 und
§13, Rechnung `core/kurstest.py`): Mit `vorgabe` steht **eine Größe fest und beendet den Lauf,
die anderen werden gemessen**. Ohne `vorgabe` bleibt der Test, wie er war — es zählt der
jüngste Eintrag der Übung.

| `vorgabe` | der Lauf endet, wenn … | gemessen |
|---|---|---|
| `{ art = "menge", n = 30 }` | die Person „Fertig — 30 gemacht“ tippt (zählt der Sensor oder der Takt: bei 30 von selbst) | Zeit, Anstrengung |
| `{ art = "zeit", n = 60 }` (Sekunden) | die Zeit ab ist | Wiederholungen, Anstrengung |
| `{ art = "skala", n = 7 }` — „bis 7“ | die Person „Bei 7 angekommen“ tippt | Wiederholungen, Zeit |
| `{ art = "skala", bis = 4 }` — „solange höchstens 4“ | die Person „Jetzt über 4“ tippt | Wiederholungen, Zeit |
| `{ art = "skala", n = 5, bis = 7 }` — „zwischen 5 und 7“ | die Person „Nicht mehr zwischen 5 und 7“ tippt | Wiederholungen, Zeit |

Am Ende steht **ein gewöhnlicher Eintrag** bei der Übung, mit Wiederholungen, Zeit und Skala;
bietet die Übung eines der Felder nicht an, bringt der Eintrag es in seiner Kopie der Felder
mit. **`feld` sagt, was ins Ziel kommt** — `reps`, `hold` oder `duration`: die Vorgabe selbst
(30 Wiederholungen) oder eine gemessene Größe, jeweils × `faktor`. Die Karte nennt die Regel,
nicht mehr: „Ziel für Käfer: 18 Wiederholungen — 80 % von deinem Test (22 Wdh. bis Anstrengung
7)“. Die Skala ist die der Übung (ihr Name gilt), ohne eigene heißt sie „Anstrengung“; sie ist
**Selbstauskunft** — die App misst sie nicht und deutet sie nicht. Ein Test mit `vorgabe`
braucht Formatversion 6.

**Test, flexibel gestaltet** (Ben, 16.11.2026: „Der Test muss flexibel gestaltet werden
können“ · „Timer ist tatsächlich das wichtigste“ · „Übungsumgebung/Parameter können mit in den
Test“; `docs/plan_kurs_ablauf.md` §15.2). Jede Einstellung hat eine Vorgabe und lässt sich
überschreiben — ohne Angabe läuft der Test mit der Stoppuhr, ohne Takt, ohne Ausführung:

| Feld am `test` | Bedeutung |
|---|---|
| `timer = { … }` | **womit er läuft:** ein eigener Timer (wie an einer Planübung, eingebettet). Der Test endet, wenn der Timer durch ist. |
| `takt = { … }` | ein eigener Takt. Er führt nur — gezählt wird damit nicht; seine Runden stehen im Ergebnis als Vorschlag. |
| `ziel = { side = "links", weight = 10 }` | die **vorgegebene** Ausführung (Feld → Wert) — steht vor dem Start zum Lesen und kommt in den Eintrag. |
| `felder = ["variant", "weight"]` | Parameter, die die Person vor dem Start **frei** wählt. |
| `wie_uebung = ["uhr", "takt", "parameter"]` | was der Test **von der Übung nimmt**, wie sie gerade eingestellt ist: ihren Timer, ihren Takt, ihre Parameter (frei zu wählen). Eine eigene Angabe geht vor. |
| `text = "…"` | der Hinweis vor dem Start. |

`ziel` und `felder` nennen nur, was der Lauf nicht misst (nicht `reps`, `hold`, `duration`,
`scale`) — was den Lauf beendet, steht in `vorgabe`. **Ein Timer und die Vorgabe „Zeit“
zusammen gelten nicht beide:** der Timer ist die Zeit (Hinweis von `trainingsapp-paket
pruefen`). Ein gestalteter Test ist auch ohne `vorgabe` ein Lauf mit der Uhr und braucht
Formatversion 6.

```toml
[[kurse.kapitel.bloecke]]
art = "test"
id = "test"
uebung = "kaefer"
feld = "reps"
text = "Mach dich vorher 5 Minuten warm."
vorgabe = { art = "skala", n = 7 }
ziel = { variant = "auf Knien" }          # vorgegeben
felder = ["weight"]                       # wählt die Person
wie_uebung = ["takt"]                     # der Takt der Übung läuft mit
```

**Der Testwert ist eine Variable des Kurses** (Migration 065, `docs/plan_kurs_ablauf.md`
§15.1): Der Lauf hinterlässt seinen Wert; ein Baustein mit `ziel_aus = "<test-id>"` bekommt
ihn in **jedem** Kapitel danach — nicht mehr den jüngsten Eintrag der Übung. Am Paket ändert
das nichts.

**Gleichwertige Wege:** Führen von einer Planübung mehrere Wege zu den Gewählten desselben
Bausteins (`zu = "<block-id>"` bei `anzahl` ≥ 2), geht man im Workout **einen** davon — die
Kette der Liste zwischen den Gewählten entfällt, jede führt dorthin, wohin die letzte von ihnen
führt. In der Liste stehen alle und lassen sich abhaken.

**Marken** — woran der Kurs seine Planübungen wiederfindet (`plan_item.course_mark`); `hinter`,
`an`, `von` und `zu` nennen eine:

| Marke | Meint |
|---|---|
| `<block-id>` | die Planübung(en), die der `plan_uebung` mit dieser `id` angelegt hat — bei `aus` alle Gewählten (ein `plan_weg` ergibt dann je Paar einen Weg, ein `plan_einstellen` je Planübung eine Zeile) |
| `<block-id>:<übung>` | bei `aus`: eine bestimmte der Gewählten (Schlüssel oder ID der Übung) — so steht die Marke auch im Plan |
| `g:<n>` | die n-te Planübung der Grundlage, von 1 gezählt wie in `uebungen[]` (Platzhalter `$…` zählen nicht) |
| `ende` | nur in `zu`: das Ende des Workouts |

Bausteine gelten **in der Reihenfolge, in der sie dastehen**: Eine Marke zeigt nur auf einen
`plan_uebung` weiter oben oder in einem früheren Kapitel; `aus` und `ziel_aus` auf eine Auswahl
bzw. einen Test in diesem oder einem früheren Kapitel. Marken sind nie Positionen — löscht die
Person eine Planübung, kommt, was hinter sie sollte, ans Ende, und was an ihr eingestellt oder
verbunden werden sollte, entfällt; die Karte sagt beides. In einem Kurs **ohne** `kursplan` tun
Bausteine nichts; hat ein Kapitel eines Kursplan-Kurses trotzdem `plaene`, entstehen sie wie
bisher als Kapitelpläne neben dem Kursplan.

### Übung machen, Fragen, Bedingungen (Formatversion 8, Ben 23.11.2026)

Vertrag: `docs/plan_kurs_uebungen.md` §12. Alles hier ist optional; ein Paket, das nichts
davon nutzt, bleibt bei seiner Formatversion.

| Wo | Feld | Bedeutung |
|---|---|---|
| `test` | `medien[]` | Medien am Lauf, wie `media[]` einer Planübung: ohne `wann` vorher, `rolle = "begleitung"` dabei, `wann = "bei"` mit `bei = {art = "zeit", sekunden = 20}` oder `{art = "wdh", n = 10}` (auch `abschnitt`, `satz`), `wann = "nachher"` im Ergebnis. Sie kommen zu denen der Übung dazu |
| `test` | `braucht = ["messung"]` | der Lauf startet erst, wenn ein Herzfrequenz-Sensor verbunden ist — nur das; aus Messwerten rechnet der Kurs nie |
| `test` | `braucht = ["bewegung"]` | **Formatversion 9** (Ben, 25.11.2026): der Lauf startet erst, wenn ein Gerät mit Bewegungssensor verbunden ist (eines, das Wiederholungen zählen kann); beides zusammen geht. Eine App mit Formatversion 8 lehnt die Datei ab |
| `test` | `nur_machen = true` | (Ben, 27.11.2026, `docs/plan_kurs_medien_ansicht.md` §12) **nichts messen, nur machen**: Das Ergebnis des Laufs fragt nichts außer den Fragen des Kurses, der Eintrag ist ein Haken. Auch im laufenden Fokus steht die Skala („Anstrengung“) dann nicht (seit 9.12.2026). Gilt nur, wo kein Baustein und kein Kapitelplan den Wert braucht — sonst übergeht die App das Feld. Ältere Apps überlesen es (sie fragen dann wie bisher); keine neue Formatversion |
| `test` | `kurzziel = "…"` | (Ben, 9.12.2026, `docs/plan_kurs_uebungen.md` §16) das **Kurzziel** des Laufs: ein Satz, der beim Üben **unter der Uhr** steht (etwa „Fünf Sekunden ein, fünf aus — klein und ohne Druck“). `text` steht nur vor dem Start. Einzeilig gelesen (Umbrüche werden Leerzeichen); fehlt es, gilt das Kurzziel der Übung, wenn sie eines hat (unten). Ältere Apps überlesen das Feld; keine neue Formatversion |
| `test` | `fragen[]` | Fragen am Lauf wie `fragen[]` im Ablauf eines Plans (`id`, `text`, `art` = `skala` (mit `min`, `max`) · `ja_nein` · `auswahl` (mit `antworten`, `mehrfach`)), dazu `wann = "vorher"` (sonst im Ergebnis) und `ziele = { schwer = 30 }` — die Antwort schlägt dieses Ziel im Feld des Tests vor (nur `ja_nein` und `auswahl` ohne `mehrfach`; die Person bestätigt oder ändert) |
| `frage` | `frage = { art = "ja_nein" }` | die Frage in einer Art des Ablaufs (`skala` mit `min`/`max`, `ja_nein`, `auswahl` mit `antworten`, `mehrfach`); ihr Wortlaut ist `titel`, ihre Antwort wird gespeichert. Ohne `frage`: die Verständnisfrage mit `antworten[] = {text, richtig, hinweis}` wie bisher |
| jeder Block | `wenn[]` | der Block gilt nur, wenn **alle** Bedingungen erfüllt sind: `{ frage = "<name>", antworten = ["leicht", "mittel"] }` (eine davon genügt) oder `{ frage = "<name>", ab = 7, bis = 10 }` (Skala). `<name>`: die `id` einer `frage` im Kapitel, `<test>.f:<frage>` für eine Frage am Lauf, `<test>.<feld>` für ein Feld des Laufs (nur mit `ab`/`bis`) |
| `plan_uebung`, `plan_einstellen` | `ziel` neben `ziel_aus` | **Formatversion 9** (Ben, 25.11.2026): Das Ziel kommt aus dem Test, und was in `ziel` steht — etwa `ziel = { variant = "auf Knien" }` — wird fest dazugesetzt (eine Zeile der Sammelkarte). Bis Formatversion 8 fiel `ziel` neben `ziel_aus` weg |
| `plan_uebung`, `plan_einstellen` | `ziel_aus = "<test>.<feld>"` | das Ziel kommt aus diesem Feld des Laufs und steht in diesem Feld |
| Baustein | `art = "plan_entfernen"`, `an` | die Planübung dieser Marke geht aus dem Plan |
| Baustein | `art = "plan_tauschen"`, `an`, `uebung` | die Planübung dieser Marke wird die Übung `uebung`; Ziel und Parameter beginnen neu |
| `plan_einstellen` (mit `an`) | `steigern = [{ was = "hold", um = 10, einheit = "%" }]` | **Formatversion 10** (Ben, 29.11.2026, P234, `docs/plan_kurs_editor_steigern.md` §4): das Ziel oder den Timer der Planübung **erhöhen** — `um` größer 0, `einheit = "%"` oder weggelassen (dann in der Einheit des Feldes, beim Timer Sekunden). `was`: ein Feld des Ziels (`reps`, `hold`, `duration` = die Übungszeit, `weight` …; je Satz für sich), ein Abschnitt des Timers `timer:<Abschnitt>` (in jedem Teil) oder `timer:<Teil>/<Abschnitt>`, die Runden `timer:runden` (jeder Teil, der sich wiederholt — sonst der erste) oder `timer:runden:<Teil>`. Gerechnet wird vom Wert im Plan der Person aus (folgt die Planübung der Übung: von deren Ziel bzw. Timer), kaufmännisch gerundet (Wiederholungen, Zeiten, Winkel, Strecken ganz; Gewicht auf zwei Stellen); jeder Schritt gilt einmal, nur auf Tipp. Ein Timer aus der Bibliothek oder der Übung steigt nie selbst — die Planübung bekommt eine eigene Kopie. Am Plan selbst (ohne `an`) fällt `steigern` weg. Eine App mit Formatversion 9 lehnt die Datei ab |

Antworten und Werte der Person stehen nie im Paket (gerätelokal, `course_variable`).
`trainingsapp-paket pruefen`: ein `wenn`, dessen Frage es im Kurs nicht gibt, ist ein Fehler;
ebenso `plan_entfernen`/`plan_tauschen` ohne `an` bzw. `uebung`. Eine ältere App lehnt ein
Paket der Formatversion 8 ab („… neuer als diese App“).

**Formatversion 6 — was eine ältere App tut:** Ein Paket mit einem `kursplan`, einem
`plan_*`-Block oder einem `test` mit `aus` oder mit `vorgabe` wird als Version 6 geschrieben,
alle anderen wie bisher. Die veröffentlichten
Apps bis einschließlich 0.3.94 lesen höchstens Version 5 und **lehnen ein solches Paket ab**
(„Das Paket ist neuer als diese App — bitte die App aktualisieren.“), statt den Kurs ohne
seinen Plan zu zeigen; kommt es als Update aus einer Quelle, behalten sie ihren Stand. Das gilt
für das ganze Paket: Auch seine Übungen und seine Kurse ohne Kursplan bekommt eine ältere App
dann nicht mehr.

Ein Beispiel (TOML wie im Inhalte-Repo; `trainingsapp-paket pruefen` nimmt es so an,
`tests/test_paket_kursplan.py` liest es aus dieser Datei): Kapitel 1 bringt die Planke mit
60 Sekunden; Kapitel 2 lässt eine von drei Übungen wählen, hängt sie hinter die Planke, nimmt
ihr Ziel aus einem Test (ein Lauf mit der Uhr, „bis Anstrengung 7“, davon 80 %) und setzt den
Weg Planke → Gewählte, „Zeit ab“, Pflicht.

```toml
[paket]
name = "Rumpf"
version = "1.0.0"

[[exercises]]
key = "planke"
name = "Planke"
description = "Unterarmstütz, der Körper eine Linie."
typen = ["Kräftigung"]
regionen = ["Rumpf"]
spec = "halten"
icon_key = "fitness_center"

[[exercises]]
key = "kaefer"
name = "Käfer"
description = "Rückenlage, Arm und Bein gegengleich strecken."
typen = ["Kräftigung"]
regionen = ["Rumpf"]
spec = "saetze_wdh"              # ohne spec: nur abhaken
icon_key = "fitness_center"

[[exercises]]
key = "bruecke"
name = "Brücke"
description = "Rückenlage, Becken heben und senken."
typen = ["Kräftigung"]
regionen = ["Rumpf", "Hüfte"]
spec = "saetze_wdh"
icon_key = "fitness_center"

[[exercises]]
key = "beinheben"
name = "Beinheben"
description = "Rückenlage, gestreckte Beine heben und senken."
typen = ["Kräftigung"]
regionen = ["Rumpf"]
spec = "saetze_wdh"
icon_key = "fitness_center"

[[kurse]]
key = "rumpf"
name = "Rumpf-Kurs"

[kurse.kursplan]                 # der Kurs baut einen Plan — ohne Grundlage beginnt er leer
name = "Rumpf"
wochentage = [0, 2, 4]

# ── Kapitel 1: die Planke kommt in den Plan, Ziel 60 Sekunden ──
[[kurse.kapitel]]
key = "anfang"
titel = "Anfang"

[[kurse.kapitel.bloecke]]
art = "text"
id = "warum"
text = "Die Planke ist die Grundlage. Halte sie einmal, so lange es sauber geht."

[[kurse.kapitel.bloecke]]
art = "plan_uebung"
id = "start"                     # Block-ID = Marke der Planübung im Plan
uebung = "planke"
ziel = { hold = [60] }           # ein Satz, 60 s

# ── Kapitel 2: eine von dreien wählen, hinter die Planke, Ziel aus dem Test, Weg dorthin ──
[[kurse.kapitel]]
key = "erweiterung"
titel = "Erweiterung"

[[kurse.kapitel.bloecke]]
art = "auswahl"
id = "wahl"
titel = "Wähle eine Übung dazu"
uebungen = ["kaefer", "bruecke", "beinheben"]
anzahl = 1

[[kurse.kapitel.bloecke]]
art = "test"
id = "test"
titel = "Wie viele schaffst du am Stück?"
aus = "wahl"                     # misst die gewählte Übung (statt uebung = "…")
feld = "reps"                    # ins Ziel kommen die Wiederholungen …
vorgabe = { art = "skala", n = 7 }   # … die der Lauf misst: üben „bis Anstrengung 7“

[[kurse.kapitel.bloecke]]
art = "plan_uebung"
id = "dazu"
aus = "wahl"                     # „die gewählte“ — im Plan trägt sie die Marke dazu:<übung>
hinter = "start"
ziel_aus = "test"                # Testwert × faktor, im Feld des Tests (reps)
faktor = 0.8                     # „80 % von deinem Test“

[[kurse.kapitel.bloecke]]
art = "plan_weg"
id = "weiter"
von = "start"
zu = "dazu"
kante = { ausloeser = "zeit", pflicht = true }   # „Zeit ab“, Pflicht
```

`trainingsapp-paket pruefen` (`paket_werkzeug.kursplan_pruefen`) meldet als **Fehler**: einen
Baustein ohne feste `id` oder mit einer, die nicht als Marke taugt; eine Block-ID, die es im
Kurs zweimal gibt; `hinter`, `an`, `von`, `zu` ohne bekannte Marke — auch eine, die erst weiter
unten oder in einem späteren Kapitel steht, ein `g:<n>` außerhalb der Grundlage und einen
`plan_weg` ohne `von` oder `zu`; `aus` ohne Auswahl und `ziel_aus` ohne Test in diesem oder
einem früheren Kapitel; `plan_uebung` ohne `uebung` und ohne `aus` oder mit beidem; eine
`grundlage`, die kein Plan des Pakets ist; `grundlage` und `vorlage` zugleich; in `kante`, was
auch im `ablauf` ein Fehler ist (`n`, `bis` keine Zahl); einen Block `plan_…`, den es nicht
gibt; eine Marke `<block-id>:<übung>`, deren Übung nicht zur Wahl steht; einen `test` mit
`aus` ohne Auswahl in diesem oder einem früheren Kapitel, mit `uebung` und `aus` zugleich oder
— ohne `kursplan` — mit der Auswahl in einem anderen Kapitel; eine `vorgabe`, die nichts
vorgibt (unbekannte `art`, Menge oder Zeit ohne `n`, Skala ohne Grenze), und mit `vorgabe` ein
`feld`, das ein Lauf nicht liefert (nur `reps`, `hold`, `duration`).
Die Planübungen einer
`vorlage` dürfen Dateien mitbringen (`medien = [{ datei = "…" }]`) wie die eines Kapitelplans.
Als **Hinweis**: Bausteine in einem
Kurs ohne `kursplan`, Kapitel-`plaene` neben einem `kursplan`, einen unbekannten Auslöser
(„frei“ gilt), ein `plan_einstellen`, das nichts einstellt, eine `vorlage` ohne Übung, einen
`test` mit `aus`, dessen `feld` nicht jede Übung der Auswahl hat (geprüft nur an Übungen dieses
Pakets), eine `vorgabe` Menge an einer Übung ohne Wiederholungsfeld — und zu
jedem solchen Paket die Formatversion 6. Die Übungen in `uebung` prüft das Werkzeug hier so
wenig wie in `test`, `auswahl` und Planübungen; was die App nicht kennt, ergibt keine Zeile.

## Inhalte pflegen (Inhalte-Repo, `TRAININGSAPP_PAKETE`, `trainingsapp-paket`)

Eigene Pakete entstehen im privaten Repo `trainingsapp-inhalte` als TOML wie
`standard.toml`, eine Datei je Paket. Die App liest sie am Rechner **direkt**: Mit der
Umgebungsvariable `TRAININGSAPP_PAKETE=<ordner>` spielt jeder Start alle `.toml`/`.json`
darin wie einen Import ein (die Zugangsdatei eines privaten Pakets, `<name>.zugang.json`,
bleibt aus) — immer auf den Stand der Datei, auch für die ID von
„Standard“ (`data/seed.pakete_aus_ordner`).

**Unterordner** (Ben, 18.11.2026): Unter `pakete/` darf jedes Paket einen eigenen Ordner haben
(`pakete/qigong/qigong_basis.toml`, `pakete/standard/standard.toml`); die Begleitdateien liegen
neben der TOML (`<name>.zugang.json`, `einlesen/<name>.json`, `medien/<name>/`). Der Lader
liest alle Ebenen (`core.paketdatei.paketdateien`), nur `medien/`, `einlesen/`, Verstecktes und
Zugangsdateien nicht. Verweise auf andere Pakete, `braucht`, `einlesen` und `uebernehmen`
suchen die übrigen TOML unter dem nächsten Ordner namens `pakete` über der Datei (nicht über die
Wurzel des git-Repos hinaus, `paketwurzel`); gibt es keinen, nur im selben Ordner. Die Basis aus
der git-Geschichte folgt einem `git mv` (`log --follow`). Auf dem Server ändert der Ordner
nichts: Der Dateiname dort kommt aus dem Paketnamen, bei privaten aus der Zugangsdatei — die
darum mit der TOML umziehen muss (sonst neuer Link und Code). Entfernte und deaktivierte Pakete bleiben
unangetastet; was aus einer Datei fiel, fragt der Start wie bei jedem Update. Ging eine
Datei nicht (Tippfehler), steht die Meldung mit Zeile oben auf „Heute“.

```bash
cd ../trainingsapp-inhalte
TRAININGSAPP_DATA_DIR=.daten TRAININGSAPP_PAKETE=pakete \
  uv run --project ../trainingsapp flet run ../trainingsapp/src/trainingsapp/ui/app.py
```

Fürs Handy und für Paketquellen braucht es JSON — das Werkzeug `trainingsapp-paket`
(`src/trainingsapp/paket_werkzeug.py`, kein flet) liegt in der trainingsapp, nicht im
Inhalte-Repo (öffentliche Repos hängen nie von privaten ab, umgekehrt schon):

```bash
uv run --project ../trainingsapp trainingsapp-paket pruefen pakete/*/*.toml
uv run --project ../trainingsapp trainingsapp-paket bauen pakete/*/*.toml --ziel dist/
uv run --project ../trainingsapp trainingsapp-paket index dist/*.json \
  --ziel dist/index.json --basis-url https://…/pakete/ --quelle "Praxis Ebert"
uv run --project ../trainingsapp trainingsapp-paket uebernehmen .daten/trainingsapp.db \
  pakete/standard/standard.toml [--probe] # oder ein Export der App (JSON oder ZIP)
uv run --project ../trainingsapp trainingsapp-paket einlesen ~/Downloads/<export>.zip \
  pakete/<neu>/<neu>.toml [--privat --fuer "A."] [--probe]   # eigenes Paket vom Handy → neue TOML
uv run --project ../trainingsapp trainingsapp-paket verlinken pakete/<x>/<x>.toml \
  medien/<x>/<datei> https://… [--pruefen]           # eine Datei des Pakets → Link
uv run --project ../trainingsapp trainingsapp-paket verkleinern ~/Downloads/<export>.zip \
  [--vorlage klein|mittel|gross] [--alle] [--probe]  # große Videos mit ffmpeg → verkleinert/
```

`verkleinern` (P225, `docs/plan_medien_reiter.md` §5) liest eine ZIP aus dem Export der App,
verkleinert jedes **große** Video (über „Mittel“ mit einem Viertel Spielraum; mit `--alle`
jedes) nach der Vorlage und schreibt eine **neue** ZIP nach `verkleinert/` neben der alten —
bereinigt, nach Prüfsumme benannt, alle Verweise gezogen; das Original bleibt. ffmpeg muss
installiert sein, das Werkzeug ruft es nur auf. Die Version bleibt — vor dem Veröffentlichen
anheben. Ein TOML nennt seine Dateien erst beim Bauen: erst `bauen`, dann die ZIP verkleinern.

`pruefen` wendet die Regeln des Standardpakets an (Schlüssel, Beschreibung, Variante,
Symbol — Symbole nur mit flet); Typen und Regionen außerhalb des Standardpakets sind
Hinweise — einer je Typ mit der Zahl der Übungen, bei einer einzelnen mit ihrem Namen. Die
Ausgabe nennt je Datei erst das Urteil, darunter eingerückt Fehler und Hinweise. In `beschleunigung` ist ein falscher Typ ein Fehler (die App läse ihn still als
Vorgabe), ein unbekannter Schlüssel ein Hinweis — an Übungen wie an Planübungen
(`plaene[].uebungen[]`, auch in Kurskapiteln; seit Prüfrunde A6). In `gps` sind eine fehlende
Rechenart und unbrauchbare Tempo-Grenzen Fehler, eine unbekannte Rechenart ein Hinweis. Kursplan
und Bausteine (Formatversion 6): Block-IDs, Marken, `aus`, `ziel_aus`, `grundlage` — die Liste
steht im Abschnitt [Kursplan und Bausteine](#kursplan-und-bausteine-formatversion-6-ben-16112026). `--wortliste DATEI` sucht Begriffe, die in Pakettexten nichts verloren haben
(Sprachregelung der Praxis-Website: erklären, nicht bewerten — die Liste liegt im privaten
Repo der Homepage, `docs/wortliste-zone3.txt`); Treffer sind Hinweise, mit `--streng`
Fehler. `--geprueft DATEI` nennt Stellen, die ein Mensch angesehen hat und die keine Bewertung
sind (Ben, 14.11.2026) — je Zeile `Paketdatei | Stelle | Begriff | Kennung | Begründung`; sie
schrumpfen auf einen Hinweis mit ihrer Zahl und sind auch mit `--streng` kein Fehler. Die
Kennung steht am offenen Treffer und hängt am Text: Ändert er sich, meldet sich die Stelle
wieder. `index` schreibt den Index einer Paketquelle (ID, Name, Version, URL, SHA-256,
Größe, Neuigkeiten, reserviertes Feld `signatur`) — das Format, das die App für Updates
liest. `quelle URL` liest einen veröffentlichten Index wie die App und prüft jede
Paketdatei samt Prüfsumme. **Verweise auf Übungen anderer Pakete** (V2,
`docs/plan_paketverweise.md`, 17.11.2026): `pruefen` folgt jedem `uebung` in Plänen,
Kapitelplänen, Kursplan, Bedingungen und Blöcken — ein Schlüssel ohne `paket` muss einer
dieses Pakets sein (sonst Fehler: auf dem Gerät fiele die Übung still aus dem Plan), mit
`paket = "…"` muss es ihn in jenem Paket geben, wenn es als TOML daneben liegt (sonst Fehler;
liegt es nicht daneben, ein Hinweis „nicht prüfbar“). Wie die Dateien auf den Server kommen: Homepage,
`docs/runbooks/trainingsapp-pakete.md` (rsync mit beschränktem Schlüssel).

**Aus der App zurück ins TOML** (Ben, 27.10.2026; drei Wege seit 17.11.2026,
`docs/plan_rueckweg_handy.md` Stufe 1): Chips, Ziele, Timer und Varianten stellt man leichter
in der App ein als in der Datei. `uebernehmen` liest die Quelle und trägt je Übung ein, was
die App **seit ihrer Basis** geändert hat — in ihren `[[exercises]]`-Block. Quelle ist die
**Datenbank der App** (`.db`, nur lesend — im Inhalte-Repo `.daten/trainingsapp.db` nach
`./start.sh`): Übungen des Pakets und die Pläne, die Kurskapitel angelegt haben; oder ein
**Export** der App (JSON oder ZIP — die App schreibt kein TOML, `tomllib` liest nur).
Zugeordnet wird über die ID, die der Leser aus `key` rechnet; `key`, Kommentare,
Abschnitte, Reihenfolge und Kurse bleiben (`tomlkit`, nur in der Gruppe `dev`). Parameter,
die einer Vorlage entsprechen, werden wieder `spec = "…"`, andere ein vollständiges
`result_spec`; ohne Felder steht keins von beiden da. Die Ausgabe nennt je Übung die Felder; `git diff` zeigt den Stand. Regeln:

- **Drei Wege, die Datei gewinnt** (Ben, 17.11.2026: „TOML, aber die ältere Handyversion darf
  keinen Konflikt bekommen“): Was die App geändert hat, kommt nur dorthin, wo die Datei seit
  der Basis gleich blieb; haben beide dieselbe Stelle geändert, bleibt die Datei, und die
  Ausgabe nennt den Wert der App. Beschreibung je Abschnitt, Medien je Adresse — derselbe
  Abgleich wie beim Update auf dem Gerät (`core.abgleich.abgleichen`, Rollen vertauscht).
- **Die Basis:** aus der Datenbank der Paketstand jeder Übung; bei einem Export die Fassung
  seiner Version aus der **git-Geschichte** der TOML — der jüngste Commit mit dieser Version,
  der vor dem Export (`exportiert`) lag. Nach dem Übernehmen committen, sonst rechnet die
  nächste Runde gegen die alte Basis. Ohne Basis (kein git, die Version nie committet, ein
  Export unter anderem Paket) übernimmt es **nichts** und nennt nur, was abweicht;
  `--ohne-basis` übernimmt dann die Werte der Quelle (wie bis 17.11.2026). Die Version der
  Quelle blockiert nichts mehr.
- **Neue Übungen eines Exports** (in keiner Basis, in keinem Paket daneben) bekommen einen
  Block mit einem `key` aus dem Namen — die ID folgt daraus, nicht die des Geräts (E3 im
  Plan). Dateien aus einer ZIP legt es unter `medien/<paket>/` neben die TOML (Name =
  Prüfsumme) und nennt sie als `datei = "…"` — der Ordner gehört ins `.gitignore` des
  Inhalte-Repos; fehlt er dort, warnt die Ausgabe. Was die Basis kennt und der Datei fehlt,
  wurde dort gestrichen und kommt nicht zurück.
- Übungen aus Paketen daneben werden nur genannt; Übungen der Datei, die nicht in der Quelle
  sind, bleiben unverändert — ein Export darf eine Auswahl sein.
- **Paketpläne** (`plaene[]`, Stufe 6): aus einem Export über ihren Schlüssel (die App schreibt
  Paketpläne mit ihrem Paketschlüssel; Paketmanager → Paket → Exportieren hakt die Pläne des
  Pakets mit an), aus der Datenbank die Pläne mit `package_key` gegen ihren Paketstand — je Feld
  und je Planübung (`core.pakete.plan_abgleichen`, die Datei gewinnt); neue Pläne werden
  angehängt.
- **Kurse** (Stufe 6): Kurse eines Pakets bearbeitet man in der App als Kopie; die Kopie merkt
  sich ihr Original (`kurse[].kopie_von`, unten). `uebernehmen` gibt ihr die IDs des Originals
  zurück und gleicht den Kurs **als Ganzes** ab — wie ein Update der App: Ist er in der Datei
  seit der Basis gleich, kommt die Kopie hinein (Kapitel behalten ihren `key`, neue bekommen
  einen aus dem Titel; Kommentare im Kursblock gehen verloren); haben beide ihn geändert,
  bleibt die Datei. Basis: der Paketstand des Originals in der Datenbank, sonst die Version,
  aus der die Kopie entstand, aus der git-Geschichte.
- Typen und Regionen gelten als Mengen (die App führt sie in anderer Reihenfolge).
- **Pläne** (nur aus der Datenbank): Ein Plan mit `kurs_kapitel_id` gehört zur Vorlage
  gleichen Namens in seinem Kapitel (`plaene[]`); Wochentage und Übungen (mit `key`,
  Ziel und Felder nur, wo der Plan eigene hat) ersetzen die der Vorlage. Ein Plan ohne
  Vorlage dieses Namens wird genannt, nicht angelegt; eigene Pläne ohne Kapitel haben im
  Paketformat keinen Platz. Timer, „automatisch weiter“ und Chips je Planübung kennt
  die Vorlage nicht — sie bleiben in der App (Erweiterung des Formats: offen).
- `--probe` zeigt nur. Nach dem Schreiben läuft `pruefen` über die Datei, und passt die
  `version` nicht zu dem, was sich seit dem letzten Commit geändert hat (`core.paketstufe`),
  nennt eine Zeile die kleinste passende („Version: steht 0.0.6, … mindestens 0.1.0“).

**Vom Handy ein neues Paket** (`einlesen`, Stufe 2 in `docs/plan_rueckweg_handy.md`, Ben
17.11.2026; `src/trainingsapp/paket_einlesen.py`): Ein eigenes Paket aus der App (U4, JSON oder
ZIP) wird eine TOML — Übungen, Pläne, Kurse und Kapitel mit einem `key` aus ihrem Namen (die
IDs folgen daraus, nicht die des Geräts), Verweise auf Übungen anderer Pakete als `uebung =
"…", paket = "…"` (wenn jenes Paket als TOML daneben liegt, sonst bleibt die ID), Dateien aus
der ZIP unter `medien/<paket>/` als `datei = "…"`, ein Kopf mit eigener `id`, `version =
"1.0.0"` und mit `--privat`/`--fuer` ein `[privat]`. Daneben schreibt es
`einlesen/<paket>.json` (committen): aus welchem eigenen Paket die Datei kam, welche ID vom
Handy zu welchem Schlüssel gehört und den eingelesenen Stand der Übungen. Ein späterer Export
desselben Entwurfs in dieselbe TOML gleicht die Übungen in drei Wegen ab (Basis = der Stand
der letzten Runde, die TOML gewinnt); Pläne und Kurse einer weiteren Runde nennt es nur.
Ein Export, der schon eingelesen wurde, geht nicht in eine zweite neue Datei; der Export
eines installierten Pakets in dessen TOML geht wie `uebernehmen`.

**Datei oder Link** (`verlinken`, Stufe 5; Ben 17.11.2026: „Medien je Stück als Datei oder als
Link“): Jeder Eintrag, der die Datei nennt, bekommt `uri = "https://…"`, Titel und alles
andere bleiben. Mit `--pruefen` lädt das Werkzeug den Link einmal (nur https, auch nach
Umleitungen) und vergleicht die Prüfsumme — liefert er eine Webseite (`text/html`, bei Dropbox
`dl=0` statt `raw=1`) oder eine andere Datei, bleibt die Datei im Paket. Ein Video, das die
App selbst lädt (`.mp4`, `.mov`, Dropbox mit `raw=1`), bekommt die **Prüfsumme am Link**:
`uri = "https://…/x.mp4#sha256=<64 Zeichen>"` (18.11.2026). Das Fragment geht nie an den
Server; die App vergleicht nach dem Laden und spielt ein anderes Video nicht ab — ersetzt
jemand die Datei in der Cloud, merkt sie es. Ein neues Video unter neuem Link: `verlinken`
erneut (eine Datei daneben) oder die Prüfsumme von Hand weglassen. `pruefen` meldet eine
unlesbare.

**Version gegen die veröffentlichte Fassung:** `pruefen --gegen <Index oder Datei>` meldet eine
Nummer, die nicht zur Stufe des Unterschieds passt, als Fehler; mit `--stufe-als-hinweis`
(so ruft `veroeffentlichen.sh` es auf) ist nur eine **nicht gestiegene** Nummer bei geändertem
Inhalt ein Fehler — die Geräte rechnen die Stufe selbst (`ui/views/updates.py`), die Nummer
zeigen sie nur.

## Paketquellen — Updates online (Ben, 16.10.2026)

Eine **Quelle** ist eine HTTPS-Adresse, unter der ein **Index** liegt — die JSON, die
`trainingsapp-paket index` schreibt: je Paket `id`, `name`, `beschreibung`, `version`,
`url` (Paketdatei), `sha256`, `bytes`, `uebungen`, `kurse`, `neuigkeiten`,
`veroeffentlicht` (Datum des letzten Inhaltswechsels: bei gleicher Prüfsumme bleibt es
aus dem vorigen Index am `--ziel` stehen, K30), `format_version` (die Formatversion der
Paketdatei, 1–6 — nur zur Information, die App liest sie nicht), `signatur` (reserviert,
`null`). Kopf:
`format = "trainingsapp-paketindex"`, `version = 1`, `quelle.name`. Das Format ist bewusst so
einfach, dass es von jedem Webserver, von GitHub Pages oder aus einem Release kommen
kann (`core/paketquelle.py`).

- **Quellen** stehen unter Einstellungen → Updates: die Vorgabe (der Server des
  Herstellers, `QUELLE_VORGABE` = `https://trainingsapp.osteo-ebert.de/pakete/index.json`,
  seit 16.10.2026 — Übergang, bis die Website der App steht; Inhalte aus
  `trainingsapp-inhalte`, siehe oben) und eigene, nur `https://` (zum Ausprobieren auch `http://localhost`/`127.0.0.1`,
  etwa `python -m http.server` im `dist/`-Ordner des Inhalte-Repos).
- **Prüfung** beim Start (abschaltbar, beim ersten Mal ein Hinweis; nur Versionsnummern,
  es gehen IP-Adresse und der Name der App hinaus) oder per „Jetzt prüfen“. Nennen
  zwei Quellen dasselbe Paket, zählt die erste; nur aktive Pakete bekommen Updates,
  nie nach unten. Ein Paket, das es hier nicht gibt, erscheint unter „Neu in den
  Quellen“ zum Installieren.
- **Stufe aus dem Unterschied** (U6, Ben 9.11.2026, F8 c, `core/paketstufe.py`): Die App lädt
  ein Update (nicht bei „Manuell“, nicht über 20 MB) und vergleicht es mit dem gespeicherten
  Paketstand — **groß**: etwas fällt weg (Übung, Kurs, Kapitel, Plan, Ergänzung), ein Kapitel
  wandert oder wird dazwischengeschoben, eine Kapitelbedingung oder Freischaltung ändert sich,
  ein Kurs bekommt oder verliert seinen Kursplan; **mittel**: etwas kommt dazu, Texte, Medien,
  Felder der Eingabe, Pläne, die Blöcke eines Kapitels (auch Bausteine; seit 16.11.2026 —
  vorher galt ein Update, das nur Blöcke änderte, als „unverändert“); **klein**: nur
  Vorgaben (Chips, Ziel, Timer, Symbol, Typen, Regionen, Takt, Plan-Vorlagen, Name, Wochentage
  und Grundlage eines Kursplans). Die Nummer
  entscheidet nichts — das Werkzeug hält sie ehrlich (`trainingsapp-paket pruefen --gegen
  <Datei|Link|Index>`: „Wandsitz fällt weg → mindestens 2.0.0, steht 1.4.1“).
- **Modus je Paket:** **Alle** (`auto`, Vorgabe) spielt kleine und mittlere Updates beim Start
  ein und merkt große vor, **Kleine** (`klein`) nur kleine, **Manuell** merkt alles nur vor
  (`package.available_*`) — der Pfeil holt Vorgemerktes mit der Vorschau des Datei-Imports; die
  Liste nennt die Stufe, der Pfeil ihre Gründe, die Vorschau beides.
  Unter Updates setzt **„Für alle Pakete“** (Alle · Kleine · Manuell) jedes installierte Paket
  und die Vorgabe für neu installierte (Einstellung `paket_update_modus`); je Paket lässt es
  sich dort und im Paketmanager anders wählen, ein Update lässt den Modus stehen. Was man an
  Übungen geändert hat, bleibt (Drei-Wege-Abgleich); Entfallenes fragt nach wie immer.
- **Sicherheit:** HTTPS sichert die Herkunft, die Prüfsumme den Download (stimmt sie
  nicht, wird nichts geschrieben), die Datei muss zur ID im Index passen, maximal
  5 MB. Eine Signatur kommt, wenn Pakete von Dritten kommen.
- **Links importieren** (Ben, 28.10.2026, `docs/plan_import_links_plaene.md` §1):
  Paketmanager → „Importieren“ → Link (oder die Adresse unter Updates → Quellen). Liegt
  dort ein **Index**, fragt die App „Als Quelle eintragen?“ und nennt den Ort
  (Einstellungen → Updates → Quellen); liegt dort eine **Paketdatei**, kommt die bekannte
  Rückfrage, und die Adresse bleibt am Paket (`package.source_url`, `source_kind =
  'datei'`) — beim Start lädt die App die Datei und prüft die Version wie bei einem Index
  (`paketquelle.datei_eintrag`). Wo ein Paket herkommt, steht in Liste und Paketseite
  („Quelle: …“, „Quelle (Paketdatei): …“, „aus Datei importiert“, „mitgeliefert“ — bei
  „Standard“ mit „· Updates von <Vorgabe>“, solange die Vorgabe unter Quellen steht). Auf der
  Seite **Updates** nennt jede Paketzeile, von welcher Adresse das Update kommt (Ben,
  14.11.2026, `views/pakete.updates_von`): „Updates von: …“, „Updates von (Paketdatei): …“
  (privat: gekürzt), „keine Updates — aus Datei importiert“ oder „keine Updates — die Quelle …
  ist nicht eingetragen“.
- **Quellenbindung** (Sicherheitsdurchsicht S3, Ben, 20.10.2026): Ein Paket bekommt
  Updates nur aus der Quelle, die es zuletzt lieferte — `package.source_url` hält die
  Adresse ihres Index (seit Migration 026; die Bindung entsteht beim ersten Einspielen
  aus einer Quelle, auch im Modus „automatisch“). Pakete ohne Bindung — per Datei
  importiert oder über `TRAININGSAPP_PAKETE` — bekommen von keiner Quelle Updates; wer
  per Datei holt, holt weiter per Datei. Einzige Ausnahme: das mitgelieferte „Standard“
  darf aus `QUELLE_VORGABE` aktualisiert werden. So kann eine eingetragene Fremdquelle
  kein vertrautes Paket „aktualisieren“, auch nicht beim Start (`paketquelle.quelle_passt`).
  Ein **Datei-Import**, dessen `id` zu einem Paket aus einer Quelle oder zu „Standard“
  gehört, sagt es in der Rückfrage deutlich („Diese Datei gibt sich als ‚Standard‘ aus
  (bisher mitgeliefert). Nur fortfahren, wenn du der Datei vertraust.“,
  `paketquelle.fremde_identitaet`) — entscheiden tut die Person, kein Verbot.
- **Label unter dem Zahnrad:** „Updates verfügbar: 2 Pakete, App“ — einmal je Stand,
  bis die Seite „Updates“ geöffnet wurde. Einstellbar: aus / nur Updates / Updates und
  Neuigkeiten (dann auch neue Pakete in den Quellen).
- Edition B bekommt ihre Pakete von der Praxis (`ist_aktiv("paket_quellen")` nur Solo).

## Mitgelieferte Pakete pflegen (TOML)

Was mit der App kommt, wird von Hand gepflegt — darum steht es nicht als JSON im
Repository, sondern als **TOML** (Ben, 14.10.2026): eine Übung je
`[[exercises]]`-Block, Kommentare und Abschnitte zur Übersicht, keine Klammern
und Kommas, die beim Korrigieren brechen. Die Felder sind **dieselben** wie oben;
`data/seed.py` liest die Datei mit `tomllib` (Standardbibliothek, läuft also auch
auf dem Handy) und gibt das Ergebnis an denselben Leser wie ein Import.
Austauschformat (Import, Export) bleibt JSON.

**Der Seed ist der veröffentlichte Stand** (Ben, 27.11.2026, P232): Gepflegt und veröffentlicht
wird „Standard“ im Inhalte-Repo; `data/seed/standard.toml` und die Dateien unter
`data/seed/medien/` sind eine **unveränderte Kopie** davon — hier nie von Hand ändern. So gibt es
nach der Installation nichts zu aktualisieren, auch ohne Netz (bis dahin lieferte die App
Version 5 aus, auf dem Server lag 0.1.0). Die Dateien (`datei = "…"`) legt der Start in die
Paketablage, bereinigt wie bei jedem Import. `uv run python scripts/seed_pruefen.py` baut den
Seed und vergleicht Version und SHA-256 mit dem Index der Paketquelle — vor jedem
Versions-Commit; mit `--uebernehmen <standard.toml>` legt es eine Paketdatei samt Dateien in den
Seed (so ruft es `veroeffentlichen.sh` des Inhalte-Repos nach dem Hochladen auf). Was im Seed
liegt, liegt im öffentlichen Repo.

```toml
[paket]
id = "2c1194ea-67ba-536d-aa7d-bf74bc3c73d4"
name = "Standard"
version = 1

# ── Dehnung ──────────────────────────────
[[exercises]]
key = "waden_dehnung"          # nie ändern — die ID folgt daraus
name = "Wade dehnen"
typen = ["Dehnung"]
regionen = ["Bein", "Fuß"]
spec = "halten"
icon_key = "directions_walk"
description = "Hände an der Wand, ein Bein weit nach hinten. … Je Seite."
```

- **`paket.version`:** Die Datei entspricht einem veröffentlichten Stand (Paketquelle):
  gleiche Version, gleicher Inhalt. Wo „Standard“ schon in höherer Version installiert
  ist, lässt der Start das Paket in Ruhe (K6) — Neues kommt dort über die Quelle.
- **Neue Übung:** Block kopieren, neuen `key` vergeben — sie kommt beim nächsten
  Start auf jedes Gerät, ohne Versionswechsel (außer dort ist „Standard“ schon neuer).
- **Korrektur an einer vorhandenen Übung:** wirkt erst, wenn `paket.version`
  steigt — dann je Feld: unveränderte Felder bekommen die Korrektur, selbst
  geänderte bleiben („Auf Paketstand setzen“ holt die Korrektur ganz).
- **`key` nie ändern:** Ein neuer Schlüssel ist eine neue Übung; die alte wird auf
  allen Geräten „nicht mehr im Paket“ und fragt nach „übernehmen oder löschen“.
- **Übung streichen:** Block löschen — sie wird auf allen Geräten „nicht mehr im
  Paket“ (siehe Paketmanager); niemand verliert Verlauf oder Pläne.
- **`neuigkeiten`** im Kopf: ein Satz je Version, was neu ist.
- `tests/test_pakete.py` prüft die Datei: Schlüssel eindeutig und ohne Umlaute,
  Symbol aus `ui/components/icons.py`, Typen und Regionen aus einer festen Liste
  (Tippfehler legten sonst auf jedem Gerät einen neuen Tag an), Original einer
  Variante vorhanden. Ein TOML-Syntaxfehler meldet sich mit Zeile und Spalte.

Warum nicht YAML: braucht eine Zusatzbibliothek auf dem Handy, und YAML deutet
unsere Notation um — `1:30` wird zu `90`, `+20` zu `20`, `no` zu `false`.

Weitere mitgelieferte Pakete (Dehnung, Kräftigung, …) kommen als eigene Datei
daneben, je Paket eine.

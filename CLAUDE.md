# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Sprache

Code und Bezeichner englisch, wenn es die verbreitete Schreibweise ist; Kommentare,
Docstrings und Dokumentation deutsch. **Feldnamen des Austauschformats bleiben so,
wie `praxis_gui` sie schreibt** (`intervall_quelle`, `messungen`, …) — dort zählt
Kompatibilität, nicht Konsistenz. Neuer Text (Antworten, Commit-Messages) auf Deutsch.

## Befehle

Das Projekt wird mit [uv](https://docs.astral.sh/uv/) verwaltet (`uv.lock` ist die
Wahrheit, `.python-version` pinnt Python).

Die HRV-Bibliothek **hrv-core** (github `ben85keilert/hrv-core`) ist ein Schwesterrepo und
muss als `../hrv-core` neben diesem Ordner liegen — `pyproject.toml` bindet sie editierbar
ein (`[tool.uv.sources]`, `[tool.flet.dev_packages]`), die CI checkt beide Repos nebeneinander aus.
Lokal gilt der Ordner `../hrv-core`, wie er gerade steht; **CI und APK-Build nehmen den Commit aus
`hrv-core.ref`** (eine Zeile, voller SHA) — bei jeder hrv-core-Änderung, die die App braucht, wird
die Datei bewusst angehoben (`git -C ../hrv-core rev-parse origin/main > hrv-core.ref`), Dependabot
fasst sie nicht an. **Ebenso `../hrv-watch`** (Uhr am Handgelenk, Ben 26.10.2026): die Flet-Erweiterung
`flet_medien` kommt aus `../hrv-watch/flet_medien`, CI und APK-Build nehmen den Commit aus
`hrv-watch.ref` (`git -C ../hrv-watch rev-parse origin/main > hrv-watch.ref`).

```bash
git clone https://github.com/ben85keilert/hrv-core.git ../hrv-core   # einmalig, Schwesterordner (öffentlich, AGPL-3.0)
uv sync --extra desktop                # Entwicklungsumgebung (desktop = bleak für BLE)

uv run flet run src/trainingsapp/ui/app.py    # Desktop-Vorschau der Oberfläche
uv run flet run --android src/trainingsapp/ui/app.py   # Vorschau auf dem Handy (Flet-App aus dem Play Store, gleiches WLAN, QR-Code)
uv run pytest -n 4                             # alle Tests, auf 4 Kernen (~7 statt ~22 min)
uv run pytest tests/test_messlauf.py           # eine Datei
uv run pytest tests/test_messlauf.py::test_name -q   # ein einzelner Test
uv run pytest --doctest-modules src/trainingsapp/core src/trainingsapp/devices   # Doctests (laufen in CI)
uv run ruff check . && uv run ruff format --check .   # Linter + Formatprüfung
uv run mypy                                    # Typprüfung (Paket ist in pyproject konfiguriert)
uv run python scripts/pruefe_flet_beispiele.py   # Flet-Skripte des Lernpfads ohne Bildschirm (CI)
```

**Wann welche Tests** (Ben, 10.11.2026 — der volle Lauf dauert lokal über sieben Minuten):

- **Vor jedem Commit lokal:** `uv run ruff check . && uv run ruff format --check . && uv run mypy`
  und die Testdateien der berührten Bereiche (`uv run pytest tests/test_….py`), dazu die
  Doctests, wenn `core/` oder `devices/` berührt sind.
- **Nach jedem Push:** Die CI fährt alles — erst ohne flet (Importregel), dann noch einmal
  **mit flet** (die Tests der Oberfläche, rund die Hälfte der Testdateien) und mypy. Mit
  `gh run list` nachsehen und Rotes sofort beheben; ein Auftrag ist erst fertig, wenn die CI
  grün ist.
- **Nach einem Push nach hrv-core auch dort nachsehen** (`gh run list -R ben85keilert/hrv-core`)
  bis grün (Ben, 10.11.2026): Die App nimmt hrv-core über `hrv-core.ref`, darum fällt Rotes
  dort hier nie auf — die CI von hrv-core war vom 5. bis 10.11. wegen eines Doctests rot.
- **Voller Lauf lokal** (`uv run pytest -n 4`, pytest-xdist; Ben 9.12.2026: rund 7 statt 22
  Minuten; ohne `-n` seriell wie in der CI). Mit `-n auto` (8 Kerne) ist er kaum schneller und
  lässt dem Rechner nichts übrig. Unter Last wackelten drei Tests mit Uhr, die sind seitdem
  robust; scheitert ein Test nur parallel, zuerst allein laufen lassen: vor einem Release-Tag
  und nach breiten Änderungen —
  Migrationen, Modelle in `core/`, Routing und App-Hülle, Flet-Version, `hrv-core.ref`.
  **Mit `--basetemp=$HOME/.cache/trainingsapp-pytest-voll`**, Ausgabe in eine Datei, danach
  löschen (Ben, 14.12.2026): `/tmp` hat ein Kontingent, ein Lauf belegt 11–12 GB — zwei
  zugleich scheiterten mit „Disk quota exceeded“.
- Tests ersetzen weder die Durchsicht sicherheitsrelevanter Änderungen vor einem Release noch
  die Gerätetests (`docs/offene_fragen.md`, Abschnitt 2).

**Parallele Arbeit im selben Baum** (Ben, 10.11.2026 — mehrere Sitzungen oder Subagenten, auch
in `../hrv-core`): `ruff format` und `ruff check --fix` nur auf die eigenen Dateien, nie auf einen
ganzen Ordner (`ruff format --check .` und `ruff check .` zum Prüfen bleiben); **nie `git stash`** — es räumt die halbfertige
Arbeit der anderen mit weg. Wer den Stand ohne die eigene Änderung braucht, nimmt
`git worktree` oder `git show HEAD:<datei>`. Wer in einem eigenen `git worktree` testet, legt
hrv-core und hrv-watch auf dem Stand der `.ref`-Dateien daneben, nicht als Verweis auf die
lebenden Ordner (Ben, 13.11.2026 — ein Testlauf las die halbfertige Arbeit einer anderen
Sitzung in `../hrv-core` mit). Beim Committen die eigenen Dateien einzeln nennen,
nie `git add -A`/`.`/Ordner oder `git commit -a`. Ebenso nie `git reset --hard`, `git clean -f`,
`git checkout -- <Ordner>` oder `git restore <Ordner>` (Ben, 11.11.2026) — sie verwerfen fremde
Arbeit wie `stash`; einzelne eigene Dateien bleiben frei. **Ein Hook erzwingt das** (`.claude/settings.json`
→ `.claude/hooks/sperre_git_ruff.py`, Fälle in `tests/test_hook_sperre.py`): Er sperrt diese
Befehle für alle Sitzungen und Subagenten und nennt den Ersatz; er fängt Versehen ab, dicht ist
er nicht (Variablen, Skripte).

**Große Änderungen im eigenen Worktree, zusammengeführt über einen Zweig** (Ben, 18.11.2026 —
der Rückweg vom Handy, Stufen 6–8: fertig auf einem Zweig, aber `git merge --ff-only` im
Hauptordner brach an der unkommitteten Arbeit einer anderen Sitzung ab): Mehrere Stufen,
Migrationen oder viele Dateien baut eine Sitzung in einem eigenen `git worktree` auf einem Zweig
(hrv-core und hrv-watch auf dem Stand der `.ref` daneben, wie oben), committet dort je Stufe.
Anlegen und Wegräumen mit `scripts/worktree.sh anlegen|entfernen <zweig>` (Ben, 18.11.2026 —
von Hand landeten die Worktrees einmal mitten in den Repos: `git -C <repo> worktree add wt/x`
legt relativ zum Repo an): `../wt/<zweig>/` mit allen dreien, absolute Pfade, `uv sync`;
`entfernen` nimmt nur saubere Worktrees und den Zweig nur, wenn er in `main` steckt.
Zusammengeführt wird, wenn der Hauptordner keine fremde unkommittete Arbeit mehr hat: Zweig auf
den aktuellen `main` rebasen (auch auf lokale, noch nicht gepushte Commits der anderen), voller
Testlauf, dann `main` per Fast-Forward nachziehen und pushen. **Ist der jüngste Commit auf `main`
ein Versions-Commit ohne Tag** (`git ls-remote --tags origin v<Version>` leer), wartet das
Zusammenführen, bis der Tag gesetzt ist (Ben, 18.11.2026 — sonst trifft ein `git tag` der anderen
Sitzung den eigenen Commit; beim Umzug der Pakete in Ordner je Paket wartete `0.3.97` noch auf
CI und Tag). Nie an einer laufenden Sitzung vorbei auf `origin/main` pushen; nie über fremde Änderungen im Hauptordner mergen — liegt dort
fremde Arbeit, geht der Zweig als `claude/<name>` hinaus (die CI läuft auch dort) und wird später
zusammengeführt. Migrationsnummern vor dem Zusammenführen gegen `main` prüfen (zwei Zweige mit
derselben Nummer; `tests/test_migrationen.py` fängt es); wer zuletzt zusammenführt, nummeriert um.
Tests vergleichen mit `data.db.letzte_migration()`, nie mit einer festen Zahl.

**Commit und Push ohne Rückfrage, auch bei Rot** (Ben, 18.11.2026: „ändere die Freigabe für
commit und pushe. Mach das auch bei rotem testrun, einfach, dass der Code abgeschickt ist. Lässt
sich ja umkehren“): Ist eine Arbeit oder Stufe fertig, committet und pusht die Sitzung, ohne zu
fragen — die eigenen Dateien einzeln, die Tests wie oben vorher gelaufen und ihr Ergebnis gelesen
(nie in einer Befehlskette mit dem Commit). Rote Tests halten Commit und Push nicht auf; die
Meldung an Ben nennt sie (Datei, Test), und fertig ist der Auftrag weiter erst mit grüner CI.
Umkehrbar ist es, weil ein Push nur die CI startet (`.github/workflows/ci.yml`; das APK baut erst
ein Tag, `apk.yml`) — zurück mit `git revert`, nie mit Force-Push. Bleibt: kein Tag ohne grüne
CI des Commits, nie über fremde Änderungen mergen, kein Push an einer laufenden Sitzung vorbei
auf `origin/main` (dann `claude/<name>`, oben).

**APK über GitHub bauen** (Ben, 9.11.2026: „ab jetzt wieder git build automatisch“; hier
eingetragen 10.11.2026): Nach einem Versions-Commit (Version in `pyproject.toml` und `uv.lock`
angehoben, im Betreff „(Version X.Y.Z)“) und **grüner CI dieses Commits** den Tag `v<Version>`
setzen und pushen — der Workflow „APK“ baut daraus ein Vorab-Release. Den APK-Lauf abwarten und
das Release mit Dateinamen nennen. Den **CI**-Lauf des Commits beobachten (`gh run list` zeigt
daneben Dependabots „Graph Update“ — der zählt nicht) und ihn über die volle SHA suchen
(`gh run list --workflow CI --commit "$(git rev-parse HEAD)"` — mit gekürztem Hash findet `gh`
nichts; Ben, 13.11.2026). Läufe mit einer Schleife über
`gh run view <id> --json status,conclusion` abwarten, nicht mit `gh run watch` — das bricht bei
einem Netzaussetzer ab, obwohl der Lauf weiterläuft (Ben, 19.11.2026: beim CI-Lauf zu 0.3.98
„error connecting to api.github.com“, der Lauf war grün). Scheitert der APK-Lauf an einem
Download (504 von GitHub, kaputtes Archiv in `downloadDistArchive`), reicht
`gh run rerun <id> --failed`; kein neuer Tag, keine neue Version (Ben, 14.12.2026: bei 0.3.114
lieferte `downloadDistArchive_armeabi-v7a` nur Nullbytes, der Neustart lief durch).
**Lokale Builds startet nur Ben.** **Vor dem Versions-Commit
`uv run python scripts/seed_pruefen.py`** (Ben, 27.11.2026, P232 — die App lieferte „Standard“ 5
aus, auf dem Server lag 0.1.0): weicht der Seed vom Server ab, erst nachziehen (`--uebernehmen`,
`docs/uebungspakete.md`); „nicht geprüft“ (kein Netz) im Bericht nennen. **Vor dem Tag die offenen Dependabot-Warnungen ansehen** (Ben,
13.11.2026; `gh api repos/ben85keilert/trainingsapp/dependabot/alerts`): kritische und hohe zu
Paketen, die in die APK gelangen (`uv tree --no-default-groups`), vorher beheben oder im Bericht
nennen. Die APK löst ihre Pakete selbst auf, nicht aus `uv.lock` — was wirklich drin ist, zeigt
`assets/sitepackages.zip` der gebauten APK (`docs/dependabot.md`).

**Flet-API nachschlagen:** `.mcp.json` registriert den MCP-Server `flet` (`uv run flet mcp`,
Paket `flet-mcp` in der Gruppe `flet-dev`). Er kennt die API der installierten Flet-Version —
vor dem Schreiben von `ui/`- oder Tutorial-Code dort prüfen statt aus dem Gedächtnis, denn
Flet hat zwischen 0.28, 0.80 und 1.0 viel umbenannt und entfernt. `flet-mcp` immer in
derselben Version wie `flet` halten.

**Aussagen über die Oberfläche** (Ben, 12.11.2026) stützen sich auf den Code, der sie baut,
nicht auf Docstrings oder Plan-Dokumente — die können veraltet sein (ein Docstring nannte den
Knopf „zählt“ noch in der Uhr-Zeile, er stand seit P148 im Uhr-Blatt).
**Meldet Ben, dass etwas fehlt oder nicht geht, zuerst ein Web-Foto der Stelle** (Skill
`web-fotos`; Ben, 13.11.2026) — der Code zeigte den Foto-Knopf an der Notiz, am Bildschirm
erschien die Leiste nie, weil der Editor mit Fokus öffnet.
**Aussagen über das Verhalten von Kursen und Plänen** (Ben, 16.11.2026) werden nachgestellt
(Test oder Probe), nicht aus `docs/plan_*.md` abgeschrieben — `plan_kurse.md` §7 beschrieb
„Von vorn beginnen“ anders, als der Code es tat.

**Vor einem neuen Plan** (Ben, 16.11.2026) den Katalog durchsuchen — aber billig: nur die
Entscheidungszeilen, drei bis fünf Stichwörter, Treffer gekürzt
(`grep -n "^| P" docs/offene_fragen.md | grep -i "wort1\|wort2" | cut -c1-160`). Höchstens fünf
Treffer ganz lesen; ein Plan-Dokument ganz nur, wenn es der Vertrag der Stelle ist, die sich
ändert; **nie** den Katalog oder alle Plan-Dokumente ganz (rund 535.000 bzw. 890.000 Zeichen).
Im Plan steht, wonach gesucht, was gelesen und was nur gefunden wurde.

`TRAININGSAPP_EDITION=praxis uv run pytest …` bzw. `TRAININGSAPP_DATA_DIR=…` setzen
Edition und Datenpfad zur Laufzeit (siehe `config.py`).

## Die eine Architekturregel

`core/`, `data/` und `devices/` importieren **niemals** `flet`; nichts unter
`trainingsapp/` importiert **jemals** `scipy`. `tests/test_import_regel.py` erzwingt beides
per AST-Scan — es ist kein Stilhinweis, sondern ein grüner Test, der brechen muss, wenn
man dagegen verstößt.

Gründe: Die Domäne bleibt ohne Bildschirm testbar, und Flet-Versionswechsel (zuletzt
0.86 → 1.0) oder ein Umstieg auf das deklarative Modell betreffen nur `ui/`. `scipy`
existiert auf Android/iOS nicht — darum implementiert hrv-core Welch, Lomb-Scargle,
DFA und SampEn selbst in reinem numpy.

**Die HRV-Mathematik ist seit dem 16.10.2026 die externe Bibliothek `hrv_core`**
(Schwesterrepo hrv-core, nur numpy; gemeinsam mit praxis_gui, damit beide Apps dieselben
Zahlen liefern). Algorithmen, Korrekturregeln, Live-Fenster, Aufnahme und das Austauschformat
raw-v1 werden **dort** geändert, nie hier nachgebaut. In der App bleiben nur Anwendungsteile:
`core/hrv_export.py` (ZIP, Diagnoseprotokoll), `core/hrv_training.py` (HRV je Kilometer,
DFA-Überblick), `devices/messlauf.py` (Orchestrierung), `ui/`.

Abhängigkeiten zeigen **nur nach innen**: `ui → core, data, hrv_core, devices`;
`devices → hrv_core, core` (GPS-Punkte: `core.strecke`); `data → core`;
`core → (nur hrv_core)`; `hrv_core → (nur numpy)`.
Keine Rechenlogik in `ui/` — Views rufen Funktionen aus den unteren Schichten auf.

## Nachbarrepos

**Nachbarrepos:** `trainingsapp` und `hrv-core` sind öffentlich und hängen **nie** von
einem privaten Repo ab (`trainingsapp-praxis`, `trainingsapp-inhalte`, `hrv-research`) —
nicht in `pyproject.toml`, CI oder Tests. Commit-Nachrichten behalten `Co-Authored-By`
und den Sitzungslink (Ben, 16.10.2026: Nachvollziehbarkeit).

## Zentrale Entwurfsentscheidungen

Diese ergeben sich erst aus mehreren Dateien zusammen — hier verdichtet:

**Diese Datei bleibt kurz** (Ben, 11.11.2026 — sie lag über der Warnschwelle von rund 40.000
Zeichen): Neue Funktionen bekommen hier höchstens vier Zeilen (feste Regeln und
Vertragsdokument); Einzelheiten gehören in `.claude/rules/<thema>.md` mit `paths`.

- **Die Datei ist die Wahrheit.** HRV-Rohdaten liegen als `raw-v1`-JSON-Dateien
  (byte-kompatibel zu `praxis_gui`), **nicht** in der Datenbank. Die DB hält nur den
  Verweis (`hrv_recording.file_path`) und einen Kennzahlen-Cache (`hrv_metrics_cache`)
  mit `algo_version`. Ändert sich die Rechenvorschrift (`ALGO_VERSION` in
  `hrv_core/constants.py`), gilt der Cache als veraltet und wird aus den Dateien neu
  berechnet — Rohdaten bleiben unangetastet. Export = Dateikopie. Vertrag:
  `docs/kompatibilitaet.md` — Formatänderungen brauchen dort zuerst einen Eintrag.
  Ausnahme wie in praxis_gui: Metadaten (`titel`, `notiz`, `ereignisse` = Notizen mit
  Anker) werden in die Messdatei zurückgeschrieben (`hrv_core.ereignisse`), nie die
  Messwerte.

- **GPS je Übung** (Ben, 13.11.2026, Vertrag `docs/plan_gps.md` §12): Der Code kennt keine
  bestimmte Übung mit GPS — `Exercise.gps` (`core/gps_wahl.py`, Paketfeld `gps`: Rechenart gehen ·
  laufen · rad und vier Tempo-Grenzen) macht eine Übung unter „Messung → GPS“ wählbar, das Training
  wird bei ihr eingetragen; „Gehen“, „Laufen“, „Radfahren“ sind Übungen des Pakets „Standard“.

- **GPS-Daten werden nie geteilt** (Ben, 14.10.2026): Sync, Export-ZIP,
  Teilen, Diagnose — keine Koordinaten. Strecken liegen getrennt von
  `Messungen/` (`config.streckenverzeichnis()`). Einzige Ausnahme: der
  GPX-Export, den die Person selbst auslöst (`docs/plan_gps.md`, Abschnitt 0) — einzeln
  in der Auswertung, alle unter Aufzeichnungen → Strecken nach Rückfrage, in eigener
  Verantwortung. **Ortsfrei darf mit** (Ben, 26.10.2026): Messungs- und Forschungsexport
  legen zu jedem Training die **Rohspur ohne Ort** unter `Bewegung/` (`core/bewegung.py`,
  `docs/kompatibilitaet.md` §13) — Abstand je Fix, Tempo, Höhe, Genauigkeit roh; nie
  Breite, Länge oder **Richtung** (Abstand plus Richtung wäre Koppelnavigation).
  Dasselbe gilt für **Anhänge** (Ben, 19.10.2026): Fotos und Videos an Einträgen — seit
  22.10.2026 auch Audioaufnahmen (`.m4a`, flet-audio-recorder, abgespielt mit flet-audio) und
  Dokumente (seit 13.11.2026: PDF, Seite für Seite aus der Kamera, `core/dokument.py`) und
  Anhänge am Tag (Notiz zum Tag: `core.anhaenge.Ziel`, Migration 029) — liegen
  unter `Anhaenge/<JJJJ>/<MM>/` (`config.anhaengeverzeichnis()`, Tabelle `entry_media`,
  `core/anhaenge.py`), kommen aus der Kamera der App (flet-camera, drei Qualitäten) oder aus
  der Fotoauswahl (`erweiterungen/flet_hochladen`: keine Berechtigung, verkleinert, **ohne
  Ortsangabe** — die App prüft nach) und gehen nie in Export, Backup oder Sync — nur
  „Teilen“ am Einzelbild. Kein Video läuft
  außerhalb der Ansicht `/anhang/<id>`; Tag, Tagebuch und Übung zeigen Frontbilder
  (`ui/components/anhang_reihe.py`). Vertrag: `docs/plan_anhaenge.md`. **Eigene Bilder als
  Symbol einer Übung** (Ben, 2.11.2026) liegen in der Ablage `Medien/Symbole/`
  (`data/uebungsbilder.py`, `exercise.image_path`; Weg ``uebung/<id>`` in Kamera und
  Fotoauswahl, Blatt `components/symbol_blatt.py`), gezeigt über
  `components/uebungsbild.uebungsbild` statt `ft.Icon(symbol(…))`, quadratisch mit runden
  Ecken (P109, auch PNG) — ebenfalls nie in Paket, Export oder Sync.

- **Web-Fassung** (Ben, 13.11.2026, Vertrag `docs/plan_web.md`): dieselbe App als statische Seite,
  Python im Browser (Pyodide) — nur über `scripts/web_bauen.py` bauen (`--no-cdn`, Basisadresse).
  Was dort anders ist, steht im Web-Profil (`config.WEB`: Funktionen aus, Verweise). **Jede
  weitere Abzweigung für den Browser gehört mit ihrem Test ins Register
  `docs/web_abzweigungen.toml`** — `tests/test_web_abzweigungen.py` zählt nach und scheitert sonst
  (Ben, 14.11.2026; Regel: `docs/plan_web.md` §2). Adressen mit „#“ (`--route-url-strategy hash`).
  **Gespeichert wird im Browser** (`ui/browserspeicher.py`, `docs/plan_web.md` §5; Ben, 15.11.2026):
  das Datenverzeichnis liegt auf IDBFS und gleicht sich mit der IndexedDB ab; geholt wird **vor**
  dem Öffnen der Datenbank (`ui/app.py:einstieg`). Vorgaben der Web-Fassung (Gast, hell,
  Nachtblau): `config.WEB.vorgaben`.
  **Pakete per Link** (Ben, 23.11.2026, `docs/plan_web_pakete.md`): Im Browser holt
  `ui/browsernetz.py` Paketdateien mit `fetch` — nur vom eigenen Server — und reicht sie dem
  Kern als Bytes (`ausfuehren` statt `asyncio.to_thread` an jeder Stelle, die aus dem Netz
  liest); private Pakete öffnet scrypt aus ``cryptography`` (`scripts/web_bauen.py` legt es
  neben Pyodide), der Link ``#/paket/p/<ordner>`` öffnet ein privates Paket. Bilder aus Dateien
  zeigt der Browser nur über `components/bildquelle.bildquelle` (Bytes statt Pfad).
  **Keine Zahl über 0xFFFFFFFF zwischen Dart und Python** (dart2js: das Ereignis geht still
  verloren) — gilt für jede Erweiterung.

- **Zwei Editionen aus einem Quelltext.** `config.ist_aktiv("funktion")` beantwortet
  „darf ich X?" statt „bin ich Edition B?". Ein Schalter je Fähigkeit, nicht je
  Bildschirm. `physiologische_steuerung` ist in `solo` **rechtlich** gesperrt (eine
  Handlungsempfehlung aus Messwerten wäre eine medizinische Aussage — siehe
  `docs/recht/00_zweckbestimmung.md`). Sync-Felder (`outbox`, `external_ref`,
  `origin_device_id`, `deleted_at`) existieren ab Migration 001, obwohl `solo` sie nicht
  nutzt. **Stand 16.11.2026 (Ben): vorerst eine Edition** — die Trainingsapp (eigener Name
  und Symbol folgen), der Patientenmodus liegt auf Eis. Neue Funktionen bekommen keinen
  Editions- oder Patientenmodus-Zweig; die vorhandenen Schalter bleiben. **Zweckbestimmung**
  (Ben, 16.11.2026): An der Grauzone bleiben ist erlaubt — **Claude warnt, sobald etwas sie
  überschreitet** (`docs/recht/00_zweckbestimmung.md`); Grenzen setzt die Person selbst.

- **Konflikte strukturell vermeiden.** `hrv_recording` und `session_entry` sind
  **unveränderlich** — eine Korrektur ist ein neuer Eintrag mit `replaces_entry_id`.
  Nur veränderliche Metadaten nutzen „letzter Schreiber gewinnt" mit serverseitiger
  Revision. Statt `dirty`-Flag eine reihenfolgetreue `outbox`.

- **ResultSpec = flexible Notation.** Jede Übung bringt eine `ResultSpec`
  (`core/result_spec.py`) mit, aus der die Eingabemaske erzeugt wird — „3x15", „45°",
  „30 s halten" sind derselbe Mechanismus. **Ohne Angabe keine Felder** (Ben, 17.12.2026:
  Paket ohne `spec`, neue Übung — nur abhaken); was beim Üben gefragt ist (Kapitelbedingung,
  Sensor, Ziel), bringt sein Feld in eine Kopie (`core.standards.mit_feldern`), nie in die Übung.
  Felder kommen aus dem `FELDVORRAT`; das
  Satzfeld (`SET_LIST`) speichert eine Liste je Satz und nimmt die Notation aus
  `docs/notation.md` entgegen (`3x15`, `30`, `15/15/20`, `+20`). Hierarchie: Übung →
  Plan → Eintrag; die **Planübung folgt der Übung**, bis man im Plan etwas ändert (Ben,
  22.10.2026, P79: `target`/`felder` ``None`` = wie die Übung, „nur hier“ ↺,
  `core/standards.py`; keiner = nur abhaken). **Zwei Orte zum Einstellen** — „Übung
  bearbeiten“ (gilt überall, über Übungsseite → Stift) und „Im Plan einstellen“ (gilt nur
  dort); das i führt überall zur Übungsseite, die nichts ändert; beim Üben gilt eine Wahl
  für jetzt (`docs/plan_uebungen_einstellen.md`). Jeder `SessionEntry` speichert eine Kopie der
  Spec, mit der er erfasst wurde (`spec_snapshot_json`); angezeigt wird **immer** mit der
  Kopie, nie mit der aktuellen Definition. Neuer `FieldType` → hier ergänzen und in
  `ui/components/spec_form.py` ein Widget registrieren. **„Übung bearbeiten“** (Ben,
  2.11.2026, `docs/plan_uebung_bearbeiten.md`): Parameter als Knöpfe, je eingeschaltetem
  eine Karte mit eigenem Namen (`FieldSpec.label` gehört der Übung), Chips (✕ nimmt einen
  ungenutzten aus der Wahl), Sätze und dem **Ziel** (`default_target`); Erklärtexte im (i)
  (`components/hilfe.py`), keine inline. **Mehrfachfelder einer Art** (P106, Ben 2.11.2026):
  ``hold_2``, ``scale_2`` … — die Schlüssel des Vorrats bleiben die *Art*
  (`core.result_spec.basis_key`, `vorrat_feld`, `naechster_key`); wer nach der Art fragt
  (Haltezeit, Zeit, Timer „zählt als“ je Zeitfeld), vergleicht `basis_key`, nie den
  Schlüssel. **Beschreibung in Abschnitten** (P108): ein Text mit ``## Name``-Zeilen
  (`core/beschreibung.py`), nie ein zweites Feld. „Im Plan einstellen“ hat dieselbe Ordnung
  (P107). Vertrag: `docs/plan_uebung_bearbeiten.md`.

- **Editoren in Reitern** (Ben, 12.11.2026, Vertrag `docs/plan_uebung_bearbeiten.md` „Reiter“):
  „Übung bearbeiten“ und „Im Plan einstellen“ haben fünf Reiter (`components/editor_reiter.py`) —
  **ein Formular**, jede Seite einmal gebaut und nur sichtbar geschaltet, kein Wischen. **Ordnung
  der Parameter** überall aus `FELDVORRAT` (`core.result_spec.geordnet`); Gespeichertes bleibt.

- **Material mit Rollen, Kurse aus Blöcken** (Ben, 12.11.2026, `core/material.py`,
  `docs/plan_kurse.md` §7/§8): Erklärung oder Begleitung, „gesehen“ nur auf dem Gerät. Test und
  Auswahl rechnen aus Einträgen und Wahl, nie aus Messwerten. **Ein Vorschlag ändert einen Plan
  nur auf Tipp** und ist abschaltbar (`core/anpassung.py`).

- **Reiter „Medien“ im Plan** (Ben, 17.11.2026, Vertrag `docs/plan_medien_reiter.md`): Übersicht
  **nach Herkunft**, je Stück „wo angeboten“; nur ansehen und hinführen — geändert wird an den
  zwei Orten, im Ablauf und im Kurs. Rechnung `core/medien_uebersicht.py`, Köpfe `core/videoinfo.py`.
  **Medien am Plan selbst** (Migration 069, `plaene[].medien`) bearbeitet nur dieser Reiter;
  „von selbst“ beim ersten Start, nie beim Aufbau einer Ansicht (Geister-Dialog).
  **Verkleinern** (`core/verkleinern.py`, `views/verkleinern.py`): nur auf Tipp, eine Kopie — das
  Original bleibt gerätelokal vermerkt (`medien_originale`), reist nie mit; ffmpeg nur aufrufen.
- **Medienkarte und Titelbild** (Ben, 27.11.2026, Vertrag `docs/plan_kurs_medien_ansicht.md` §10): Im
  Kurs steht ein Medium als Karte (`components/medienkarte.py`) — ein Video spielt **in der Karte**,
  immer nur eines; ein Bild steht ganz, in seinem Format, passend auf den Bildschirm, groß erst mit
  Doppeltipp (§14, §15). Titelbild an jedem Medium über ein Blatt
  (`components/titelbild_blatt.py`), **nie aus dem Netz**; das automatische Bild bleibt
  gerätelokal (`data/titelbilder.py`).
- **Medien einheitlich** (Ben, 19.11.2026, Vertrag `docs/plan_medien_einheitlich.md` §5): **ein**
  Menü „Medium hinzufügen“ (`components/medium_dazu.py`) für jede Stelle, Stellen im Ablauf aus
  `core/medien_stellen.py`; im Fokus wird Fälliges eingeblendet, Späteres bleibt verborgen.
  Verkleinern auch für Anhänge (`views/verkleinern.Quelle`), ihr Original bleibt (Migration 073).
- **Medien zu Zeitpunkten** (Ben, 19.11.2026, Vertrag `docs/plan_medien_zeitpunkte.md` §8): am
  Medium `wann` (nachher · bei), `oft`, `bei` (Ereignis) und `abschnitte` — Rechnung nur in
  `core/material.py` (`Lage`, `faellig`, `nach_abschnitten`), **nie aus Messwerten**. Blätter
  „nachher“ gehen erst auf, wenn die Ansicht neu steht (`ui/einheit._medien_nachher`).
- **Übungen kommen über Pakete** (Ben, 14.10.2026; Verträge `docs/uebungspakete.md`,
  `docs/plan_paketinhalte.md`; Einzelheiten in `.claude/rules/pakete.md`). Der Katalog ist das
  Paket „Standard“ (`data/seed/standard.toml`). Ein Import aktualisiert nur Übungen desselben
  Pakets — **was die Person geändert hat, bleibt** (Drei-Wege-Abgleich), eigene Übungen ändert
  er nie; was aus dem Paket fällt, wird nie gelöscht, sondern erfragt. **Jede Datei vor dem
  Weitergeben ohne Ortsangaben** (`core/bereinigen.py` — was nicht sicher geht, kommt nicht ins
  Paket). Datenbank nie in `asyncio.to_thread` — dort nur Dateien (SQLite gehört dem
  Event-Loop). Private Pakete: Link und Code nur am Terminal, nie in umgeleiteter Ausgabe;
  große Pakete aus dem Netz über eine Datei in `Import/`, nie durch den Arbeitsspeicher.

- **Kurse** (Ben, 15.10.2026): dritte Kategorie neben Übungen und Plänen —
  Kapitel linear, je Kapitel eine Bedingung (`gelesen`, `summe`, `tage`, `messung`),
  Plan-Vorlagen werden beim Erreichen zu echten Plänen (`plan.course_chapter_id`,
  beim Abschluss deaktiviert, nie gelöscht), Überspringen nur auf Rückfrage.
  Bedingungen rechnen aus Einträgen und Messdauer, **nie aus Messwerten**
  (rechtlich wie `physiologische_steuerung`). Kurse reisen in Paketen
  (`kurse[]`, Formatversion 2). Vertrag: `docs/plan_kurse.md`.

- **Übung machen, Fragen, Folgen** (Ben, 23.11.2026, Vertrag `docs/plan_kurs_uebungen.md`
  §12–§14): Der Block `test` ist „Übung machen“ — Pflicht nur, wenn ein Baustein seinen Wert
  braucht; ein Kurs geht auch **ohne Plan**. Der Lauf ist der Fokus-Bildschirm. Fragen speichern
  ihre Antwort; `wenn` rechnet **nur aus Selbstauskunft**, nichts ändert den Plan ohne Tipp.
  Ein Sensor darf Startbedingung sein, nie Rechengrundlage.
- **Der Kurs baut einen Plan** (Ben, 16.11.2026, Vertrag `docs/plan_kurs_ablauf.md` §11): Ein Kurs
  mit `kursplan` baut **einen** Plan, der über die Kapitel wächst (Bausteine, Rechnung nur in
  `core/kursplan.py`). **Nichts ändert sich am Plan ohne Tipp; was die Person geändert hat, bleibt**
  (der Kurs fragt, Vorgabe „lassen“). Paket-Formatversion 6, Bausteine mit fester `id`.
  **Nichts doppelt** (Ben, 9.12.2026, §18): Bausteine mit derselben Übung je nach Antwort
  (`wenn`) teilen sich **eine** Planübung — der geltende stellt sie ein, statt sie noch einmal
  anzulegen; „Von vorn beginnen“ überschreibt Kursplan und Kapitelpläne des alten Durchlaufs
  (kein „… · Durchlauf n“ mehr).

- **Tagesfelder** (Ben, 21.10.2026): Parameter und Tags an der Tagesnotiz. Das sind frei
  benannte Felder je Profil:
  - Art: Skala, Anzahl, Menge, Dauer, Ja/Nein oder nur Text;
  - wahlweise Varianten;
  - einmal am Tag oder mehrmals mit Uhrzeit.

  Unter Heute stehen sie im Block „Zum Tag“. Sie haben eigene Tabellen `day_field`/
  `day_value` (Migration 027) und sind **keine Übungen**: Pläne, Kurse, Pakete und die
  Tagesabfragen über `session_entry` sehen sie nie. Kurven entstehen über
  `core.tagesfelder.als_eintraege` → `core.verlauf`. Es gibt nur Zahlen, keine Bewertung,
  Grenze oder Erinnerung (`docs/recht/00_zweckbestimmung.md`). Vertrag:
  `docs/plan_tagesfelder.md`. **Nicht dasselbe wie die Notiz-Tags** (Ben, 2.11.2026, P104):
  Ein Tagesfeld „nur Text“ ist ein Feld mit Einträgen, das mitsamt ihnen als Stapel gelöscht
  werden darf; ein Notiz-Tag ist ein langlebiges Etikett am Tagebuchtext, abgesichert gegen
  Löschen — es nimmt nie Text mit. Beides bleibt nebeneinander.

- **Updates** (Ben, 16.10.2026; Einzelheiten in `.claude/rules/updates.md`): App-Releases
  (`core/update.py`) und Paketquellen (`core/paketquelle.py`), Schalter `update_pruefung` und
  `paket_quellen` nur Solo. **Jede neue Netzverbindung in Solo braucht Schalter, Hinweis und
  einen Nachtrag** in `docs/recht/40_toms.md`, `80_store_freigaben.md`, `build/solo.toml`. APK
  nur von den Releases des Repos, Größe und SHA-256 geprüft; installieren nie, solange etwas
  läuft; die Automatik nie mit offenem Formular, laufendem Vordergrunddienst oder sichtbarer
  App. Nicht für eine Fassung in Google Play.

- **Diagnosemodus** (Ben, 4.11.2026, Vertrag `docs/plan_diagnosemodus.md`; Einzelheiten in
  `.claude/rules/sensor_takt.md`): Marken **nie in den Notizen**, immer im Mitschnitt.
  Unbekannte Geräte: nie schreiben, nie 0x2A25/0x2A23 lesen. Hinaus nur bereinigt
  (`hrv_core.deid.mitschnitt_zeilen`). In hochfrequenten Ereignissen immer `ohne_auto_update()`
  (V1).

- **Beschleunigungssensor in Übungen** (Ben, 4.11.2026, Vertrag `docs/plan_beschleunigung.md`;
  Einzelheiten in `.claude/rules/sensor_takt.md`): Der Knopf ist die Messung, ±1 nur ihre
  Korrektur — ohne Sensor kein Knopf, kein Handzähler. **Entweder zählt die Person oder der
  Sensor** (P122). Im Alltag nur Ergebnisse, **nie Rohdaten der Beschleunigung** (P123); Atmung
  **nie ins Tagebuch** (P120). Atem-Auswertung: nichts gespeichert, keine Wertung; halbe
  Wiederholungen nie mitgezählt.

- **Liste oder Workout — Workout = Ablauf** (Ben, 10.11.2026, P170, Vertrag
  `docs/plan_verzweigungen.md` §8.12; Einzelheiten in `.claude/rules/ablauf_workout.md`): Eine
  **Liste** hat **keine Bedingungen**; Bedingungen gibt es nur als Wege im Reiter „Ablauf“
  eines Workouts. **Der Ablauf folgt der Liste, bis man im Ablauf etwas ändert.**

- **Workout-Eintrag** (Ben, 10.11.2026, Vertrag `docs/plan_workout_eintrag.md`; Einzelheiten in
  `.claude/rules/ablauf_workout.md`): **Werte gehören der Übung, der Verlauf gehört dem
  Workout.** Die Anstrengung (sRPE) gehört zum Durchlauf (`workout_entry`, unveränderlich mit
  `replaces_id`); das Workout schreibt nicht ins Tagesfeld, keine Lastrechnung daraus (P179).
  `workout_felder` nie über `speichern`. **Ein Workout bleibt ein Workout.**

- **Gezeichneter Ablauf** (Ben, 8.11.2026, Vertrag `docs/plan_verzweigungen.md` §8;
  Einzelheiten in `.claude/rules/ablauf_workout.md`): **Zweige A–D, dann/sonst/Wege sind
  veraltet** (P108). Rechnung nur in `core/ablauf.py`, `core/ablauf_geometrie.py` und
  `devices/plan_ablauf.py`; `ui/` zeichnet. **Mehrere gleichwertige Wege — erst fragen**, hart
  wie weich. Mit Ablauf zählt „heute gemacht“ nie (durcharbeiten statt abarbeiten).

- **Uhr und Fokus beim Üben** (Ben, 8.11.2026, Verträge `docs/plan_uhr_fokus.md`,
  `docs/plan_timer_editor.md`; Einzelheiten in `.claude/rules/uhr_timer.md`): ▶ öffnet den
  Fokus; Eingaben im Fokus werden erst mit dem Ende des Laufs eingetragen, **je Ausführung ein
  Eintrag**. Fokus-Ansichten bekommen keine Laufleiste. **Messung läuft weiter** ist Vorgabe.
  Im Timer-Editor halten die Felder Werte, nicht Controls. **Nach dem Lauf im Fokus** (Ben,
  14.12.2026, §11, §12): zurück in den Plan, darüber die Karte des Laufs aus dem Blatt „Heute“,
  Einträge von davor nur zum Lesen — nie beim Aufbau geöffnet.

- **Herzfrequenz-Sicht und HF-Vollbild** (Ben, 10.11.2026, A22, Vertrag
  `docs/plan_hf_vollbild.md`; Einzelheiten in `.claude/rules/messansicht.md`): sichtbar immer
  „Zielbereich“, **nie „Warnung/Grenze/Alarm“, keine Steuerung**. Abgelesene Erholung: nichts
  gespeichert außer auf Wunsch als Notiz.

- **Timer zuordnen statt kopieren** (Ben, 10.11.2026, Vertrag `docs/plan_timer_zuordnen.md`;
  Einzelheiten in `.claude/rules/uhr_timer.md`): Übung, Plan und Planübung dürfen auf die
  Timer-Bibliothek **verweisen** (``{"ref": "<id>"}``). **Wer ein Profil mit Vermerk speichert,
  ändert den Timer überall** — die Oberfläche fragt vorher. Keine Zuordnungstabelle; „Gleiche
  zusammenlegen …“ nie still; alles, was das Gerät verlässt: `ohne_verweise`.

- **Taktgeber** (Ben, 5.11.2026, Vertrag `docs/plan_taktgeber.md`; Einzelheiten in
  `.claude/rules/sensor_takt.md`): Die Rechnung lebt **nur** in `core/takt.py` (Lage aus der
  Uhr — nie mitgezählt); `ui/` zeichnet nur, die Animation wird einmal gebaut. Vorrang: Uhr
  „für jetzt“ > Timer-Abschnitt > Planübung > Übung — **nur bei Stoppuhr und einem Abschnitt;
  bei mehreren Abschnitten gilt je Abschnitt nur sein eigener Takt** (Ben, 14.12.2026, §12).
  Ein Soll ist keine Messung. Das Bild der Bewegung geht **nie in Paket, Export oder Sync**.

- **Tutorials und Neuigkeiten** (Ben, 21./22.12.2026, Vertrag `docs/plan_tutorials.md`; Einzelheiten
  in `.claude/rules/tutorials.md`): Ein Tutorial ist eine Datei, die Ansicht meldet nur Anker an;
  es läuft auf **Beispieldaten im eigenen Ordner**. **Kein Schritt versetzt die Person, ohne dass
  sie tippt**. Neuigkeiten: **kein Inhalt im Quelltext**; `data/neu.toml` beim Versions-Commit.

- **Geräte-Port pull-basiert.** `devices/base.py`: alle Quellen (bleak/Desktop,
  spätere Flet-Extension/Mobil, Simulator) *pushen*; der Konsument *pullt* per `async for`
  über eine begrenzte `asyncio.Queue`. Messwerte und Status laufen getrennt — Batterie
  darf den RR-Strom nicht verstopfen; bei Überlauf verfällt Status, nie ein Messwert.
  `parse_hr_measurement` liest **alle** RR-Werte eines Pakets (mehrere pro Notification
  bei >60 bpm) — nur den ersten zu lesen verlöre die Hälfte.

- **Datenqualitätsstufen** (`intervall_quelle`): `rr_ekg` (Brustgurt, volle HRV),
  `ppi_optisch` (optisch, Frequenzwerte mit Vorbehalt), `bpm_only` (keine HRV). Enthält
  eine Messung keinen RR-Wert, ist sie `bpm_only` — egal was das Geräteprofil versprach
  (`Recording.effektive_qualitaet()`).

- **Zurück speichert** (Ben, 16.10.2026): Formulare mit „Speichern“ hängen an
  `ui/components/zurueck.zurueck_speichert` (`can_pop`/`on_confirm_pop`) — Zurück speichert
  Geändertes, Unvollständiges fragt, „Abbrechen“ verwirft; Blätter und Notizdialoge speichern
  beim Schließen. Neue Formulare ebenso. **Schreibnotizen nie als Popup** (Ben, 2.11.2026,
  P103): `components/notizeditor.py` ist der Editor an Ort und Stelle — Autosave nach 1 s,
  vor jedem Neuaufbau und vor dem Hintergrund (`AppState.vor_dem_verlassen`), ↶ ↷ aus
  `core/textverlauf.py`, „Abbrechen“ = Text vom Antippen, „Fertig“ = Karte — das Speichern
  frischt die Ansicht nie auf (Fokus). Darauf die **Notizen zum Tag**
  (`components/tagesnotiz.py`, `docs/plan_tagesnotizen.md`): mehrere je Tag mit „+“, Tags
  als Chips (Migration 036, „Tagebuch“ fest, Einstellungen → Notiz-Tags), Anhänge an der
  Notiz, Karten gekürzt auf `core.tagebuch.NOTIZ_ZEILEN`. **Verlauf → „Notizen“** (Ben,
  12.11.2026, `docs/plan_notizen_reiter.md`; hieß „Tagebuch“): **nur selbst Geschriebenes**,
  eine Liste nach Tagen, Suche und Filterblatt statt Ordnungen, Schnellwahl aus
  gespeicherten Filtern (Vorgabe „Tagebuch“ = nur der Tag, löschbar) und Buch-Symbol unter Heute; Zahlen stehen in „Tage“ (nach der Uhr), nie hier.
  Bearbeitet wird in der Liste (`Textnotiz` für die Plan-Notiz).
  Tippen daneben = „Fertig“, Scrollen daneben nicht (Ben, 2.11.2026: `AppState.schreib_gesten`
  — `components/scroll.py` meldet Ziehen, der Gestenfänger in `views/tag.py` den kurzen Tipp;
  der runde Knopf verschwindet beim Schreiben); die Tastatur schließt `Notizfeld.blur` — nie
  den Fokus an einen Knopf geben, der danach verschwindet (Flutter gibt ihn dem Feld zurück). Flutter-Menüs
  reichen den Tipp, der sie schließt, an das Darunter weiter — darum filtern Katalog und „Übung
  hinzufügen“ mit einem modalen Blatt: Knopf in der Suchzeile, Labels darunter, Typ · Region ·
  Paket und „Alles leeren“ (`components/uebungsfilter.py`, `core/uebungsfilter.py`, Ben
  9.11.2026). **Dialoge exakt schließen:** `page.pop_dialog()`
  trifft den obersten Eintrag — auch eine SnackBar —, darum `components/dialoge.schliessen`
  und keine SnackBar, solange ein Dialog offen ist (`Nachher`, `reste_dialog`).
  **Meldungen gehen nach 5 s** (Ben, 22.10.2026), auch mit „Rückgängig“ — zentral in
  `ui/flet_absicherung.snackbars_absichern` (`persist=False` beim Zeigen; Flutter ließe sie
  sonst stehen). **Blätter von unten** nehmen `components/blatt.blatt_spalte`: Inhalt
  scrollt, gemessene Höhe, Knöpfe fest über der Navigationsleiste — keine Höhenschätzung.

- **Abschnitte ergeben sich aus den Notizen** (Ben, 1.12.2026, Vertrag `docs/plan_abschnitte.md`
  §9): live, Sidecar und Aufzeichnung rechnen `core/ablauf_abschnitte.py` — keine Grenze ohne
  Notiz, eine Notiz je Augenblick („Planke: Start · Halten (Runde 1/3)“). Bearbeiten heißt
  Notizen bearbeiten, ein Editor für jeden Abschnitt (`components/messabschnitt_editor.py`).

- **Speichern, ohne zu beenden** (Ben, 10.11.2026, A21; Einzelheiten in
  `.claude/rules/messansicht.md`): „Zwischenstand speichern“ — **dieselbe Aufnahme läuft
  weiter**; die ganze Messdatei **ersetzt** ihre Zwischenstände. „Zusammenfügen …“ lässt die
  Teile bestehen. „Bis hier auswerten“ zeigt das laufende Training, nichts wird gespeichert.

- **Laufende Messung überlebt das Wegwischen** (Ben, 16.10.2026): `scripts/apk_bauen.py`
  setzt in Flets Vorlage eine eigene MainActivity, die die Flutter-Engine im
  `FlutterEngineCache` hält — Bluetooth bleibt verbunden, den Prozess hält der
  Vordergrunddienst (`flet_ble`, `MessDienst`). APKs darum nur über das Skript bauen. Was
  läuft, steht jede Sekunde in dessen Benachrichtigung (`core/laufend.py`, `ui/laufend.py`).
  Die Engine kommt über `getCachedEngineId` mit `shouldDestroyEngineWithHost = false` —
  `provideFlutterEngine` allein ließ das Fragment sie mit der Activity zerstören und tot im
  Cache liegen (Absturz beim Wiederöffnen bis v0.3.4, Befund H19).

## Datenbank-Konventionen

SQLite über `sqlite3`, kein ORM. Migrationen sind nummerierte `.sql`-Dateien in
`data/migrations/`; Version über `PRAGMA user_version` (keine Verwaltungstabelle). Jede
Migration läuft in eigener Transaktion. Verbindungen über `data.db.oeffnen()` — setzt
`foreign_keys=ON`, `journal_mode=WAL`. **SQL immer mit Platzhaltern (`?`)**, nie
String-Interpolation.

## HRV-Änderungen

Die HRV-Mathematik lebt in hrv-core — Änderungen dort, mit **Golden-Test**
(`hrv-core/tests/golden/`, Toleranz 1e-9 gegen den Stand beim Umzug) und Eintrag in
`hrv-core/docs/hrv_algorithmen.md` bzw. `korrektur.md` (Grundsatz der Korrektur:
**lieber eine Lücke als ein falscher Wert**). `docs/hrv_algorithmen.md` und
`docs/korrektur.md` hier sind nur noch Verweise. `tests/golden/rr/` bleibt für die
App-Tests (Notizen, Export, UI), die eine echte Messdatei brauchen.

## Lernprojekt

Die App entsteht entlang eines Lernpfads (`docs/tutorial/`); `ui/` ist bewusst noch eine
Hülle mit Platzhalteransichten. Die Tutorial-Beispielskripte laufen in CI mit — wenn ein
Beispiel bricht, ist der Lernpfad kaputt. Flet-freie Beispiele stehen als Liste im Schritt
„Beispiele des Lernpfads“; jedes Skript, das `flet` importiert (dazu `src/main.py`), findet
`scripts/pruefe_flet_beispiele.py` am Ende des Jobs `test` selbst — mit den
Laufzeitabhängigkeiten wie in der gebauten App, Control-Baum mit `page`-Attrappe,
`DeprecationWarning` = Fehler. Ereignis-Handler und Code in `.md`-Dateien prüft es nicht.
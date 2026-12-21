"""Konfiguration und Editionsumschaltung.

Zwei Editionen aus einem Quelltext:

- **solo** — autark, alle Daten bleiben auf dem Gerät. Nach außen gehen nur,
  abschaltbar: Kartenkacheln, Update-Prüfung (App-Release, Paketquellen — nur
  Versionsnummern), verlinkte Videos.
- **praxis** — Anbindung an die Praxisdatenbank, Therapeut↔Patient.

Die Edition kommt aus der Umgebungsvariable ``TRAININGSAPP_EDITION`` oder aus
einer beim Bauen gesetzten Konstante. Alles Editionsabhängige läuft über
`ist_aktiv()`, damit es genau eine Stelle gibt, an der entschieden wird.
"""

from __future__ import annotations

import hashlib
import importlib
import os
import sys
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final


class Edition(StrEnum):
    SOLO = "solo"
    PRAXIS = "praxis"


#: Wird beim Bauen überschrieben (build/solo.toml, build/praxis.toml).
EDITION_BUILD: str = "solo"


def edition() -> Edition:
    """Die aktive Edition."""
    roh = os.environ.get("TRAININGSAPP_EDITION", EDITION_BUILD).strip().lower()
    try:
        return Edition(roh)
    except ValueError:
        return Edition.SOLO


# ---------------------------------------------------------------------------
# Funktionsschalter
# ---------------------------------------------------------------------------
# Ein Schalter je Fähigkeit, nicht je Bildschirm. Fragt der Code "darf ich
# synchronisieren?" statt "bin ich Edition B?", bleibt er lesbar, wenn später
# eine dritte Edition dazukommt.

_FUNKTIONEN: dict[str, set[Edition]] = {
    # Datenabgleich mit dem Praxisserver
    "sync": {Edition.PRAXIS},
    # Nachrichten zwischen Therapeut und Patient
    "nachrichten": {Edition.PRAXIS},
    # Eigene Übungspläne anlegen und abarbeiten — der Kern beider Editionen
    "plaene": {Edition.SOLO, Edition.PRAXIS},
    # Übungen selbst anlegen und ändern. In der Praxis-Edition aus Organisations-
    # gründen später eingeschränkt; der Schalter ist vorbereitet.
    "uebungen_bearbeiten": {Edition.SOLO, Edition.PRAXIS},
    # Übungspläne, die jemand anderes zusammenstellt (Therapeut → Patient)
    "zugewiesene_plaene": {Edition.PRAXIS},
    # Kurse: Kapitel der Reihe nach, mit Freischaltbedingungen (core/kurse.py)
    "kurse": {Edition.SOLO, Edition.PRAXIS},
    # Kurse, die jemand anderes zuweist — dann ohne Überspringen („streng“)
    "zugewiesene_kurse": {Edition.PRAXIS},
    # Regeln, die aus Puls oder HRV eine Handlungsempfehlung ableiten.
    # In Edition A bewusst gesperrt — das wäre eine medizinische Aussage.
    # Siehe docs/recht/00_zweckbestimmung.md.
    "physiologische_steuerung": {Edition.PRAXIS},
    # Zugriff auf die Rohdaten einer HRV-Messung
    "hrv_rohdaten": {Edition.SOLO, Edition.PRAXIS},
    # Auswertung, die Messwerte einordnet (Schwellen, Ampeln, bewertete Trends) — in Solo nur
    # als Fitness-Information; im **Patientenmodus** (Profil mit Plänen von der Praxis, Weg A,
    # 7.11.2026) und in der Web-Fassung aus. Stand 14.11.2026 hängt in der Oberfläche nichts
    # daran: Die HF-Auswertung zeigt Zahlen (Anzeige, keine Deutung), und DFA α1 bleibt überall
    # sichtbar, gekennzeichnet als „experimentell“ (`core/experimentell.py`; Ben, 14.11.2026,
    # docs/recht/00_zweckbestimmung.md, „HF-Auswertung und DFA α1“). Der Schalter benennt die
    # Stelle, an der Künftiges dieser Art greift; der Patientenmodus selbst ist nicht gebaut.
    "hrv_bewertung": {Edition.SOLO, Edition.PRAXIS},
    "export": {Edition.SOLO, Edition.PRAXIS},
    # Geräte-Backup (Android Auto Backup) einschaltbar — Vorgabe aus (`core/sicherung.py`,
    # Sicherheitsdurchsicht S4). In der Praxis-Edition nie: fremde Gesundheitsdaten
    # gehören nicht in das Google-Konto der Therapeutin.
    "geraete_sicherung": {Edition.SOLO},
    # Profilwechsel nur nach PIN oder Fingerabdruck. In Edition A gibt es
    # nichts zu schützen, was der Gerätebesitzer nicht ohnehin sieht; in
    # Edition B liegen fremde Gesundheitsdaten auf dem Gerät des Therapeuten.
    "profil_sperre": {Edition.PRAXIS},
    # Update-Hinweis aus den öffentlichen GitHub-Releases (core/update.py). Die
    # Praxis-Edition bekommt ihre APK von der Praxis, nicht von GitHub.
    "update_pruefung": {Edition.SOLO},
    # Paketquellen (core/paketquelle.py): Übungspakete online auf neue Stände prüfen.
    # Die Praxis-Edition bekommt ihre Pakete von der Praxis.
    "paket_quellen": {Edition.SOLO},
    # Ein Paket aus einem Datei-Link fragt beim Start seine Adresse nach einer neueren Fassung
    # (`paketquelle.pruefen`, Standdatei). Eigener Schalter neben `paket_quellen` (Ben,
    # 23.11.2026, `docs/plan_web_pakete.md` §2.4): In der Web-Fassung gibt es keine Quellenliste,
    # aber Pakete per Link vom eigenen Server — und die sollen dort ihre Updates bekommen.
    "paket_links": {Edition.SOLO},
    # Videos hinter Links in der App laden und abspielen (Stufe 7, Ben 17.11.2026)
    "link_videos": {Edition.SOLO, Edition.PRAXIS},
    # Diagnosemodus: Rohmitschnitt, Zusatzströme, Marken (docs/plan_diagnosemodus.md) — in
    # beiden Editionen (Ben, 4.11.2026, P112): Die Daten bleiben auf dem Gerät, hinaus nur
    # über „Teilen“ und dann bereinigt; keine Netzverbindung.
    "diagnosemodus": {Edition.SOLO, Edition.PRAXIS},
}


# ---------------------------------------------------------------------------
# Web-Fassung
# ---------------------------------------------------------------------------
# Dieselbe App als statische Seite: Flutter zeichnet, Python läuft über Pyodide im
# Browser (`scripts/web_bauen.py`). Sie ist als Demo und für das schnelle Üben eines
# Hausaufgabenprogramms gedacht (Ben, 13.11.2026) — ohne Konten, die Daten bleiben im
# Browser.
#
# **Das Web-Profil** (`WEB`) ist die eine Stelle, an der steht, was die Web-Fassung anders
# hält als die App: welche Funktionen es dort nicht gibt und welche Verweise sie zeigt. Was
# sich als Wert ausdrücken lässt (eine Vorgabe, ein Text, eine Liste), gehört hierher — nicht
# als ``if im_browser()`` in eine Ansicht. Jede Stelle, an der der Quelltext trotzdem für den
# Browser abzweigt, steht mit ihrem Test in `docs/web_abzweigungen.toml`;
# `tests/test_web_abzweigungen.py` schlägt fehl, sobald eine dazukommt, die dort fehlt
# (Ben, 14.11.2026: „Abzweigungen streng dokumentiert und getrackt, damit sie wirklich
# getestet werden“; `docs/plan_web.md` §2).


@dataclass(frozen=True)
class WebProfil:
    """Was die Web-Fassung anders hält als die App."""

    #: Funktionen (`ist_aktiv`), die es im Browser nicht gibt — unabhängig von der Edition
    ohne: frozenset[str]
    #: Verweise in den Einstellungen (Titel, Adresse), Karte „Rechtliches“
    verweise: tuple[tuple[str, str], ...]
    #: Vorgaben, die im Browser anders sind (Name, Wert) — was hier fehlt, gilt wie in der App
    vorgaben: tuple[tuple[str, str], ...]


WEB: Final[WebProfil] = WebProfil(
    # - ``update_pruefung``: fragte GitHub, einen fremden Server; eine Seite braucht kein Update.
    # - ``paket_quellen``: Die Quellenliste (Paketindex, auch fremder Server) gibt es im Browser
    #   nicht — die Seite fragt nur ihren eigenen Server. Einzelne Pakete per Link gehen dort
    #   seit 23.11.2026 (`ui/browsernetz.py`, Schalter ``paket_links`` bleibt an).
    # - ``hrv_bewertung``: Die Web-Fassung steht unter dem Namen der Praxis und dient dem
    #   Hausaufgabenprogramm — dort gilt die Grenze des Patientenmodus: anzeigen ja, Messwerte
    #   einordnen nein (`docs/recht/00_zweckbestimmung.md`). Stand 14.11.2026 hängt nichts
    #   daran; DFA α1 bleibt sichtbar und ist als „experimentell“ gekennzeichnet.
    # - ``geraete_sicherung``: Androids Geräte-Backup gibt es dort nicht.
    # - ``link_videos``: laden geht über `urllib` wie die Paketquellen — im Browser öffnet ein
    #   Videolink wie bisher im Browser.
    ohne=frozenset(
        {"update_pruefung", "paket_quellen", "hrv_bewertung", "geraete_sicherung", "link_videos"}
    ),
    # Die Seite steht unter `trainingsapp.osteo-ebert.de`: Wer die Adresse direkt öffnet, kommt
    # an keiner anderen Seite der Praxis vorbei — Impressum und Datenschutzerklärung müssen von
    # hier aus erreichbar sein (Ben, 14.11.2026). Wer die App unter eigenem Namen ins Netz
    # stellt, trägt hier die eigenen Adressen ein.
    verweise=(
        ("Impressum", "https://www.osteo-ebert.de/impressum/"),
        ("Datenschutzerklärung", "https://www.osteo-ebert.de/datenschutzerklaerung/"),
        ("Quelltext bei GitHub", "https://github.com/ben85keilert/trainingsapp"),
    ),
    # Wer die Seite öffnet, ist zu Gast und sieht sie hell und blau (Ben, 15.11.2026) — bis die
    # Person es unter Profil und Darstellung ändert. Die Werte sind die Schlüssel aus
    # `core/darstellung.py` (`PALETTEN`, `HELLIGKEITEN`); `tests/test_web_abzweigungen.py` prüft,
    # dass es sie gibt.
    vorgaben=(
        ("profilname", "Gast"),
        ("palette", "nachtblau"),
        ("helligkeit", "hell"),
        # Seite „Updates“, Karte „App“: Eine Seite hat kein Update zum Installieren
        (
            "app_update_hinweis",
            "Die Seite ist immer auf dem Stand des Servers — neu laden genügt. Pakete, die du "
            "per Link geholt hast, fragt sie beim Start nach einer neueren Fassung.",
        ),
    ),
)

#: Funktionen, die es im Browser nicht gibt (`WEB.ohne`, der Name von vor dem Web-Profil)
NICHT_IM_BROWSER: frozenset[str] = WEB.ohne


def im_browser() -> bool:
    """Läuft Python im Browser (Pyodide)? Für Tests und die Vorschau am Rechner lässt sich
    das Web-Profil mit ``TRAININGSAPP_WEB=1`` einschalten.

    >>> im_browser()
    False
    """
    return sys.platform == "emscripten" or os.environ.get("TRAININGSAPP_WEB") == "1"


def web_verweise() -> tuple[tuple[str, str], ...]:
    """Die Verweise der Karte „Rechtliches“ — nur im Browser, sonst leer.

    >>> web_verweise()
    ()
    """
    return WEB.verweise if im_browser() else ()


def web_vorgabe(name: str, sonst: str) -> str:
    """Die Vorgabe der Web-Fassung für ``name`` (`WEB.vorgaben`) — in der App ``sonst``.

    >>> web_vorgabe("profilname", "Ich")
    'Ich'
    """
    return dict(WEB.vorgaben).get(name, sonst) if im_browser() else sonst


def ist_aktiv(funktion: str) -> bool:
    """Ob eine Funktion in der laufenden Edition verfügbar ist — im Browser ohne das,
    was `NICHT_IM_BROWSER` nennt.

    >>> import os
    >>> os.environ["TRAININGSAPP_EDITION"] = "solo"
    >>> ist_aktiv("export")
    True
    >>> ist_aktiv("sync")
    False
    >>> os.environ["TRAININGSAPP_EDITION"] = "praxis"
    >>> ist_aktiv("sync")
    True
    >>> del os.environ["TRAININGSAPP_EDITION"]
    >>> os.environ["TRAININGSAPP_WEB"] = "1"
    >>> ist_aktiv("update_pruefung"), ist_aktiv("plaene")
    (False, True)
    >>> del os.environ["TRAININGSAPP_WEB"]
    """
    if funktion in NICHT_IM_BROWSER and im_browser():
        return False
    return edition() in _FUNKTIONEN.get(funktion, set())


# ---------------------------------------------------------------------------
# Version der laufenden App
# ---------------------------------------------------------------------------


#: `pyproject.toml` des Projekts — gibt es nur in der Entwicklung: `flet build` packt
#: allein `src/` in die App (`[tool.flet.app] path`).
PYPROJECT: Path = Path(__file__).resolve().parents[2] / "pyproject.toml"


def app_version() -> tuple[str, int | None]:
    """``(Version, Build-Nummer)`` der laufenden App.

    In der Entwicklung aus `pyproject.toml`, ohne Build-Nummer. In der gebauten App
    fehlt die Datei; dort gilt ``trainingsapp/_build.py``, das ``scripts/apk_bauen.py``
    vor dem Build schreibt (nicht versioniert). `pyproject.toml` zuerst: Ein lokaler
    Bau lässt `_build.py` im Baum liegen, mit der Version von damals — aus dem
    Quelltext gestartet, stand sonst die alte Nummer da (17.10.2026: „0.2.1 (Build
    170)“ nach dem Sprung auf 0.2.2). Fehlt beides, ``("0.0.0", None)``.

    >>> version, build = app_version()
    >>> len(version.split(".")) >= 2
    True
    """
    if PYPROJECT.is_file():
        import tomllib

        with PYPROJECT.open("rb") as f:
            return str(tomllib.load(f)["project"]["version"]), None
    try:
        build = importlib.import_module("trainingsapp._build")
    except ImportError:
        return "0.0.0", None
    return str(build.VERSION), int(build.BUILD)


# ---------------------------------------------------------------------------
# Speicherorte
# ---------------------------------------------------------------------------


def datenverzeichnis() -> Path:
    """Wohin die App ihre Daten schreibt.

    Auf Android und iOS **muss** das das app-private Verzeichnis sein
    (Scoped Storage). Flet stellt es über ``FLET_APP_STORAGE_DATA`` bereit;
    auf dem Desktop nehmen wir das übliche Nutzerverzeichnis.
    """
    if _UMLEITUNG is not None:
        return _UMLEITUNG
    return _eigenes_datenverzeichnis()


def _eigenes_datenverzeichnis() -> Path:
    if vorgabe := os.environ.get("TRAININGSAPP_DATA_DIR"):
        return Path(vorgabe)
    if flet_dir := os.environ.get("FLET_APP_STORAGE_DATA"):
        return Path(flet_dir)
    return Path.home() / ".trainingsapp"


#: Solange ein Tutorial läuft, zeigt `datenverzeichnis` hierhin (`datenverzeichnis_umleiten`)
_UMLEITUNG: Path | None = None


def datenverzeichnis_umleiten(pfad: Path | None) -> None:
    """Alles, was die App schreibt, in einen anderen Ordner lenken — ``None`` hebt es auf.

    Für die Tutorials (`ui/tutorial.py`, `docs/plan_tutorials.md` §4): Sie spielen mit
    Beispieldaten in einer eigenen Datenbank, und was die Person dabei anlegt (Einträge,
    Anhänge, Messdateien), darf nie neben ihren echten Daten landen. Datenbank, Messungen,
    Strecken, Anhänge, Medien und Import hängen alle an `datenverzeichnis` — eine Stelle
    genügt. Gilt für den ganzen Prozess: nur umlenken, solange nichts läuft, das schreibt.
    """
    global _UMLEITUNG
    _UMLEITUNG = pfad


def tutorialverzeichnis() -> Path:
    """Wohin die Beispieldaten eines Tutorials kommen: in den **Cache** der App
    (``FLET_APP_STORAGE_TEMP``), sonst ins Temp-Verzeichnis des Systems — nie ins
    Datenverzeichnis (im Browser läge es sonst in der IndexedDB, am Handy im Backup).
    Der Ordner wird nach dem Tutorial und beim Start der App gelöscht.

    Im Temp-Verzeichnis trägt er eine Kennung des eigenen Datenverzeichnisses: Zwei Apps mit
    verschiedenen Daten (Entwicklung neben einem Foto-Server) räumen einander nichts weg, und
    jede findet beim Start, was sie selbst liegen ließ.
    """
    if temp := os.environ.get("FLET_APP_STORAGE_TEMP"):
        return Path(temp) / "Tutorial"
    kennung = hashlib.sha256(str(_eigenes_datenverzeichnis()).encode()).hexdigest()[:10]
    return Path(tempfile.gettempdir()) / f"trainingsapp-tutorial-{kennung}"


def datenverzeichnis_umgeleitet() -> bool:
    """Läuft in diesem Prozess gerade ein Tutorial mit umgelenktem Datenverzeichnis?"""
    return _UMLEITUNG is not None


def datenbankpfad() -> Path:
    return datenverzeichnis() / "trainingsapp.db"


def updateverzeichnis() -> Path:
    """Wohin die App ein geladenes Update (APK, ~90 MB) legt, bevor sie es installiert.

    In den **Cache** der App (``FLET_APP_STORAGE_TEMP``): Android darf ihn leeren, er geht
    in kein Geräte-Backup, und die nächste Version räumt ihn auf
    (`core.update.alte_apks_loeschen`). Ohne Flet: neben den Daten.
    """
    if temp := os.environ.get("FLET_APP_STORAGE_TEMP"):
        return Path(temp) / "Updates"
    return datenverzeichnis() / "Updates"


def paketordner() -> Path | None:
    """Ordner mit Paketdateien (TOML/JSON), die jeder Start wie einen Import einspielt.

    Nur am Rechner, über ``TRAININGSAPP_PAKETE`` — so startet das Inhalte-Repo
    die App direkt mit seinen Paketen (`docs/uebungspakete.md`, „Inhalte
    pflegen“). Entfernte und deaktivierte Pakete bleiben unangetastet.
    """
    if ordner := os.environ.get("TRAININGSAPP_PAKETE"):
        return Path(ordner)
    return None


def streckenverzeichnis() -> Path:
    """GPS-Strecken — **getrennt** von den Messungen.

    GPS-Daten werden nie geteilt (`docs/plan_gps.md`, Abschnitt 0): praxis_gui
    liest und synchronisiert ``Messungen/``, und der Export packt alles mit dem
    Präfix einer Messung ein. Strecken liegen deshalb hier.
    """
    return datenverzeichnis() / "Strecken"


def kartenverzeichnis() -> Path:
    """Heruntergeladene Karten (später, `data/karten.py`) — wie Strecken nie geteilt:
    keine persönlichen Daten, aber die Wahl des Gebiets verrät den Wohnort."""
    return datenverzeichnis() / "Karten"


def messungenverzeichnis() -> Path:
    """Wurzel der HRV-Messdateien.

    Darunter liegt je Gerät ein Unterordner, genau wie in praxis_gui —
    siehe `docs/kompatibilitaet.md`.
    """
    return datenverzeichnis() / "Messungen"


def medienverzeichnis() -> Path:
    """Selbst aufgenommene Fotos und Videos.

    Erklärvideos des mitgelieferten Katalogs liegen **nicht** hier und auch
    nicht im App-Paket: Google Play deckelt das Basis-APK bei 150 MB. Sie
    werden bei Bedarf geladen und gecacht.
    """
    return datenverzeichnis() / "Medien"


def paketmedienverzeichnis() -> Path:
    """Dateien aus Paketen (U3, Ben 9.11.2026, `docs/plan_paketinhalte.md` §7): Videos, Bilder,
    Töne und PDFs, je Datei einmal als ``<sha256>.<endung>`` — gleiche Datei aus zwei Paketen
    liegt nur einmal da; was kein Paket mehr nennt, räumt `data.paketmedien` weg. Inhalt, den
    eine Autorin bewusst ins Paket legt — nicht die Anhänge an Einträgen (die bleiben privat).
    """
    return medienverzeichnis() / "Pakete"


def importverzeichnis() -> Path:
    """Arbeitsordner des Paket-Imports: Hier liegt der Klartext eines großen privaten Pakets
    (U7), solange der Import aus ihm liest — danach und beim Start geräumt
    (`core.paketdatei.klartext_aufraeumen`)."""
    return datenverzeichnis() / "Import"


def anhaengeverzeichnis() -> Path:
    """Fotos und Videos an Einträgen — die eigene Übungsausführung (`core/anhaenge.py`).

    Getrennt von ``Messungen/`` (praxis_gui liest und synchronisiert den Ordner),
    ``Medien/`` (Übungsfotos aus Paketen) und ``Strecken/``. Wie Strecken **nie geteilt**:
    nicht im Export, nicht in Diagnose oder Sync — hinaus nur per „Teilen“ am einzelnen
    Anhang, das die Person selbst drückt (`docs/plan_anhaenge.md`, Abschnitt 0).
    Darunter Monatsordner ``<JJJJ>/<MM>/``.
    """
    return datenverzeichnis() / "Anhaenge"


__all__ = [
    "EDITION_BUILD",
    "Edition",
    "anhaengeverzeichnis",
    "datenbankpfad",
    "datenverzeichnis",
    "edition",
    "ist_aktiv",
    "kartenverzeichnis",
    "medienverzeichnis",
    "messungenverzeichnis",
    "paketmedienverzeichnis",
    "paketordner",
    "streckenverzeichnis",
    "updateverzeichnis",
]

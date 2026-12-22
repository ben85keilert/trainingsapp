"""Eine Aufzeichnung — Route `/messung/<id>`: ansehen und korrigieren.

Die Rohdatei bleibt unangetastet. Korrekturen sind Vorschläge der Automatik
(`hrv_core.korrektur.vorschlaege`) als Ketten; was übernommen wird, landet in
`sensor_<ts>_analyzed.json` neben der Rohdatei — dieselbe Teilmenge von
`analysis-v1`, die praxis_gui liest, samt den Regeln, mit denen sie entstand.

Was „automatisch" heißt, stellt das Regler-Symbol neben „Korrektur" ein
(`Korrekturregeln`) — je Messung, auf Wunsch als Vorgabe gemerkt. Bei der
Verity Sense zählt standardmäßig nur, was der Sensor nicht verworfen hat; auf
Wunsch prüft das Programm das Verworfene selbst (`korrektur.analysebasis`).
Die Regeln und ihre Gründe: docs/korrektur.md.

Alle Kurven teilen ein Zeitfenster (Breite wählen, waagrecht wischen); die
Lupe an einer Kette zoomt auf ihre Stelle. Die Ansicht öffnet mit den ersten
2 Minuten (`START_BREITE_S`) — „Alles" rechnete beim Öffnen sofort über die
ganze Messung.

Spektrum, Poincaré und DFA gelten für das **Analysefenster**: die ganze
Messung (Vorgabe), einen Abschnitt oder ein Band fester Länge, das man in der
Rohkurve greift und schiebt. Gerechnet wird beim Loslassen, nach einer kurzen
Latenz (Einstellungen → HRV-Messung → Erweitert), falls noch eine Bewegung nachkommt
(`docs/plan_analyse_leistung.md`).

Aufbau wie live: Kacheln (Werte der ganzen Messung, korrigiert), Hauptkurve,
darunter die Analyse (Zeit ↔ Frequenz ↔ Nichtlinear) mit einer Zusammenfassung
der ganzen Messung je Bereich — Zeitbereich roh und korrigiert, Frequenzbänder
mit Sperrgrund (Task-Force-Mindestdauer), Poincaré, DFA α1 und SampEn.

**Vollbild (quer)** ist ein Modus derselben Ansicht (`components.vollbild`,
Ben 15./16.10.2026): zwei y-Achsen (links das Tachogramm, rechts eine
Verlaufskurve — beide wählbar), rechts eine Werkzeugleiste (Ablesen, Notiz,
Notizen, Abschnitte, Zuschneiden, Fenster & Darstellung) und daneben die
Seitenleiste mit denselben Feldern wie hochkant. Ein Tipp auf eine Notizmarke
oder einen Abschnittsbalken zeigt sein Etikett in der Kurve.

**Wie live** (Ben, 21.10.2026): An der Hauptkurve stehen Ablesen, Vollbild, Fenster &
Darstellung (Zeitachse eintippen, feste Werteachsen) und das Menü ⋮ (Info,
automatische Korrektur, Ansichten); dieselben vier Breitenknöpfe. Ein Abschnitt-Chip
zeigt den **ganzen** Abschnitt, die Breitenknöpfe zoomen hinein. Notizen und
Abschnitte werden erst nach einer Rückfrage gelöscht.

**Eine Karte, wie live** (Ben, 26.10.2026: „Gleiche die Views Live-Messung und
Aufzeichnung etwas mehr aneinander an“): Breitenknöpfe und Zeit ↔ Frequenz ↔ Nichtlinear
oben, darunter das Klappfeld **Abschnitte** (Chips „Ganze Messung“ und je Abschnitt, die
Liste mit Werten, „+ Abschnitt“), die Ebenen, die Hauptkurve, die Notizen (Klappfeld) und
direkt darunter Spektrum bzw. Poincaré und die Verlaufskurven (`components.analyse`,
eingebettet). Beim Wechsel der Breite (1 · 2 · 5 · 10 Min) bleibt der **linke Rand**
stehen (`Fenster.breite_links`).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any

import flet as ft
import hrv_core
import numpy as np
from hrv_core import mitschnitt as mt
from hrv_core.atem import atem_laden, atem_pfad
from hrv_core.atmung import atemfrequenz, kurzgrund
from hrv_core.ausschnitte import FARBEN as ABSCHNITT_FARBEN
from hrv_core.ausschnitte import (
    Abschnitt,
    abschnitt_spektrum,
    abschnitt_werte,
    achsen_umrechnung,
    einrasten,
    zusatz_lesen,
    zusatz_speichern,
)
from hrv_core.constants import BAND_OK
from hrv_core.ekg import ekg_laden, ekg_pfad
from hrv_core.ereignisse import Zeitbezug, metadaten_schreiben, sortiert
from hrv_core.frequency import frequenzbereich
from hrv_core.korrektur import (
    Kette,
    Korrektur,
    Korrekturstand,
    Korrigiert,
    SidecarFehler,
    analyse_speichern,
    anwenden,
    korr_zeiten,
    korrektur_laden,
    korrekturstand,
    rohfolge,
    vorauswahl,
    zuschneiden,
)
from hrv_core.nonlinear import compute_dfa_alpha1, compute_poincare, compute_sampen
from hrv_core.ppi import ppi_verworfen, schlagzeiten
from hrv_core.regeln import Korrekturregeln
from hrv_core.segments import filter_rr
from hrv_core.time_domain import compute_time_domain
from hrv_core.trends import DFA_MIN_SCHLAEGE, KENNZAHLEN, reihe

from trainingsapp.config import datenverzeichnis, messungenverzeichnis
from trainingsapp.core import ablauf_abschnitte, atem_protokoll
from trainingsapp.core import abschnitte as eigene_abschnitte
from trainingsapp.core import atem_auswertung as aa
from trainingsapp.core import diagnose as dg
from trainingsapp.core.aufnahme_bezug import RAND_S, Bezug
from trainingsapp.core.experimentell import DFA_KURZ, titel
from trainingsapp.core.hf_auswertung import (
    AbschnittWand,
    achse_zu_wand,
    achse_zu_wand_reihe,
    wand_zu_achse,
)
from trainingsapp.core.hrv_ansicht import (
    HF_SPANNE_MIN_BPM,
    LINKS,
    RECHTS,
    ROH,
    ROH_MAX_MS,
    ROH_MIN_MS,
)
from trainingsapp.core.hrv_einstellungen import (
    ANALYSE_LAENGEN,
    ANALYSE_SCHRITTE,
    EBENE_ABSCHNITTE,
    EBENE_ATMUNG,
    EBENE_LEISTUNGEN,
    EBENE_NOTIZEN,
    EBENEN,
    SICHT_HF,
    SICHT_HRV,
    HrvEinstellungen,
)
from trainingsapp.core.hrv_export import export_zip, zugehoerige_dateien
from trainingsapp.core.kurzcode import katalog_aufloesen
from trainingsapp.core.laufend import minuten
from trainingsapp.core.models import HrvRecording
from trainingsapp.core.tagesbilanz import buendeln
from trainingsapp.core.timer import name_aus_notiz as abschnittsname
from trainingsapp.core.zeitangabe import DAUER, UHR
from trainingsapp.ui import ausrichtung
from trainingsapp.ui import tutorial as tutorial_ui
from trainingsapp.ui.components.abschnitte import liste_rollen, raender_text, rand_zeile
from trainingsapp.ui.components.analyse import Analyse, Analysefenster, verlaufsdaten
from trainingsapp.ui.components.bereich import BereichEditor, band, schatten
from trainingsapp.ui.components.dialoge import Nachher, loeschen_rueckfrage, meldung, schliessen
from trainingsapp.ui.components.forschung import forschung_fragen
from trainingsapp.ui.components.hf_auswertung_sicht import HfAuswertungSicht, HfKontext
from trainingsapp.ui.components.hf_sicht import sicht_wahl
from trainingsapp.ui.components.kacheln import (
    ATEM_KACHELN,
    KACHELN,
    PULS_KACHELN,
    KachelWert,
    anzeige,
    ohne_intervalle,
    zahl,
)
from trainingsapp.ui.components.karte import gruppe, hinweis, info_eintrag, info_knopf, karte
from trainingsapp.ui.components.karte import titel as kartentitel
from trainingsapp.ui.components.korrektur_blatt import (
    korrektur_blatt,
    regler_eintrag,
    regler_knopf,
)
from trainingsapp.ui.components.kurve import RR_SPANNE_MIN_MS, Reihe, kurve
from trainingsapp.ui.components.layout import ohne_auto_update, sicher
from trainingsapp.ui.components.live_abschnitte import HERKUNFT
from trainingsapp.ui.components.messabschnitt_editor import Ergebnis, MessAbschnittEditor
from trainingsapp.ui.components.namenwahl import name_merken, namenwahl
from trainingsapp.ui.components.notizen import (
    Notizfeld,
    senkrechte,
    uebungs_katalog,
    uebungsquellen,
)
from trainingsapp.ui.components.titel import (
    geuebte_plaene,
    titel_blatt,
    titel_kopf,
    titel_vorschlaege,
)
from trainingsapp.ui.components.verlauf import (
    FARBEN,
    Werteachse,
    Zeitachse,
    darstellung_blatt,
    darstellung_knopf,
    fenster_text,
    kurvengruppen,
)
from trainingsapp.ui.components.vollbild import (
    ETIKETT_PX,
    LEISTE_PX,
    SEITE_PX,
    ZEITACHSE_PX,
    Ablesewert,
    ablese_karte,
    ablese_seite,
    angebot,
    doppelkurve,
    etikett,
    etikett_knopf,
    geraet_wert,
    intervall_werte,
    kennzahl_werte,
    lage_px,
    leiste,
    markieren,
    notiz_etikett,
    rechts_px,
    seiten_wahl,
    seitenkopf,
    werkzeug,
    werteachsen,
)
from trainingsapp.ui.components.vollbild import achse as werteachse
from trainingsapp.ui.components.weitergeben import weitergeben
from trainingsapp.ui.components.zeitachse import achse, achsen_knopf
from trainingsapp.ui.components.zeitfenster import (
    BreitenSatz,
    Fenster,
    breiten_auswahl,
    breiten_nachziehen,
    breiten_wahl,
    wischbar,
)
from trainingsapp.ui.components.zurueck import rueckfrage, zurueck_ziel
from trainingsapp.ui.state import AppState
from trainingsapp.ui.training import bewegung_packen, bewegung_vorbereiten
from trainingsapp.ui.views.messung import ohne_rr

QUALITAET = {
    "rr_ekg": "RR aus EKG (volle HRV)",
    "ppi_optisch": "Pulsintervalle optisch (Frequenzwerte mit Vorbehalt)",
    "bpm_only": "nur Herzfrequenz (keine HRV)",
}


#: Eine Schreibweise für alle Zeiten (N26)
_uhr = minuten


def _wert(d: dict | None, key: str, nachkomma: int = 1) -> str:
    if not d or d.get(key) is None:
        return "–"
    return zahl(d[key], nachkomma)


def _linie(
    paare: Iterable[tuple[float, float]],
    naht_vor: Iterable[int],
    unten: float = 0.0,
    oben: float = float("inf"),
    x_von: float = float("-inf"),
    x_bis: float = float("inf"),
) -> tuple[list[tuple[float, float]], list[int]]:
    """Punkte im Bereich ``(unten, oben)`` und die Nähte als Indizes in diese Liste.

    ``naht_vor`` zählt in ``paare``; fällt ein Punkt heraus, rutscht seine Naht
    auf den nächsten sichtbaren. ``x_von``/``x_bis``: sichtbares Zeitfenster —
    Flet schneidet nicht ab, Punkte daneben lägen über den Achsen.
    """
    vor = set(naht_vor)
    punkte: list[tuple[float, float]] = []
    idx: list[int] = []
    offen = False
    for i, (t, r) in enumerate(paare):
        offen = offen or i in vor
        if not (x_von <= t <= x_bis and unten < r < oben):
            continue
        if offen and punkte:
            idx.append(len(punkte))
        offen = False
        punkte.append((t, r))
    return punkte, idx


def _aufsteigend(zeiten: Sequence[float]) -> bool:
    """Steigen die Zeiten nie ab? Nur dann lässt sich ein Fenster per `bisect` finden."""
    z = np.asarray(zeiten, dtype=float)
    return bool(z.size < 2 or np.all(z[1:] >= z[:-1]))


def _linie_im_fenster(
    zeiten: Sequence[float],
    werte: Sequence[float],
    naht_vor: Iterable[int],
    x_von: float,
    x_bis: float,
    unten: float = 0.0,
    oben: float = float("inf"),
) -> tuple[list[tuple[float, float]], list[int]]:
    """Wie `_linie`, aber nur über die Punkte im Zeitfenster (H95): bei **aufsteigenden**
    ``zeiten`` findet `bisect` den Ausschnitt, statt je Wischbild alle Punkte einer langen
    Messung zu durchlaufen (24 h: 108 000). Das Ergebnis ist dasselbe — eine Naht vor dem
    Fenster zählte auch dort nicht, weil vor ihr kein sichtbarer Punkt liegt."""
    von, bis = bisect_left(zeiten, x_von), bisect_right(zeiten, x_bis)
    return _linie(
        ((float(zeiten[i]), float(werte[i])) for i in range(von, bis)),
        [int(i) - von for i in naht_vor if von <= i < bis],
        unten,
        oben,
        x_von,
        x_bis,
    )


def _verworfen_text(rec_verworfen: tuple[int, int] | None) -> Sequence[str]:
    """Anteil der vom Sensor verworfenen Intervalle — leer ohne PPI-Rohdaten."""
    if not rec_verworfen or not rec_verworfen[1] or not rec_verworfen[0]:
        return []
    return [f"{round(100 * rec_verworfen[0] / rec_verworfen[1])} % vom Sensor verworfen"]


#: Beschriftung der Ebenen-Chips über der Kurve (Plan D)
EBENEN_TEXT = {
    EBENE_NOTIZEN: "Notizen",
    EBENE_LEISTUNGEN: "Leistungen",
    EBENE_ABSCHNITTE: "Abschnitte",
    EBENE_ATMUNG: "Atmung",
}
UEBUNGEN_INFO = (
    "Hier stehen die **Tagebucheinträge**, die in dieser Aufnahme liegen — gefunden über die "
    "Zeitleiste der Einheit (jeder Satz bekam eine Marke) oder, bei älteren und nachgetragenen "
    "Einträgen, über die Uhr („zeitlich“).\n\n"
    "Ein Tipp **zoomt** auf den Ausschnitt des Eintrags und legt das Analysefenster darauf — "
    "die Aufnahme bleibt ein Stück; nichts wird zerschnitten.\n\n"
    "- **Blau** in der Kurve: Leistungen — „geleistet bis hierher“, die Tippzeit eines Satzes.\n"
    "- **Gelb:** Notizen."
)


def _ist_leistung(e: dict) -> bool:
    """Eine Leistungs-Notiz der Person (`person/leistung`, `person/abschluss`) — sie gehört
    zur Ebene „Leistungen“, nicht in die Notizliste. Die Grenz-Notizen eigener Abschnitte
    (`person/abschnitt`, `person/ende`; `core.abschnitte`) stehen in der Liste."""
    m = e.get("marke")
    return isinstance(m, dict) and m.get("quelle") == "person" and m.get("art") in LEISTUNG_ARTEN


#: Marken-Arten, die zur Ebene „Leistungen“ gehören (`_ist_leistung`)
LEISTUNG_ARTEN = frozenset({"leistung", "abschluss"})


#: So breit öffnet die Aufzeichnung — am Anfang der Messung (Ben, 14.10.2026)
START_BREITE_S = 120
#: Ausschnitt des EKG-Rohsignals (s) — kurz, damit R-Zacken sichtbar bleiben
EKG_FENSTER_S = 6.0

#: Analysefenster: wofür Spektrum, Poincaré und DFA gerechnet werden
AW_ALLES = "alles"
AW_ABSCHNITT = "abschnitt"
AW_BAND = "band"


CROP = "crop"
ABSCHNITT = "abschnitt"
#: Farbe des verschiebbaren Analysefensters in der Rohkurve
BAND_FARBE = ft.Colors.TERTIARY
#: Meldung nach dem Speichern der Korrektur — Knopf und Zurück (Autosave, 16.10.2026)
KORREKTUR_GESPEICHERT = "Korrektur gespeichert — die Rohdatei bleibt unverändert."


@dataclass
class _Analysewahl:
    """Das gewählte Analysefenster und, beim Band, ob es gerade gezogen wird."""

    art: str = AW_ALLES
    abschnitt_id: str | None = None
    laenge_s: int = 300
    #: Beginn des Bands auf der Kurvenachse — ``None`` = mitten im sichtbaren Ausschnitt
    von: float | None = None
    #: Band gegriffen: Abstand Finger − Beginn (s)
    griff: float | None = None
    #: Losgelassen, das Nachrechnen ist geplant
    wartet: bool = False
    #: Schrittweite der Pfeile ‹ › (`ANALYSE_SCHRITTE`)
    schritt: str = "halb"
    #: Laufende Nummer des Nachrechnen-Auftrags — nur der letzte rechnet
    auftrag: int = 0


def _kurven_info(nur_puls: bool, verworfen: object) -> str:
    """Was hinter dem „i“ der Hauptkurve steht (Ben, 17.10.2026: vorher grauer Text).

    >>> _kurven_info(True, None).startswith("Diese Messung enthält nur die **Herzfrequenz**")
    True
    """
    if nur_puls:
        return (
            "Diese Messung enthält nur die **Herzfrequenz** (bpm) — das Gerät hat keine "
            "Abstände von Schlag zu Schlag gesendet. Die Kurve zeigt den Puls; HRV-Werte, "
            "Korrektur, Zuschneiden und Abschnitte gibt es dafür nicht.\n\n"
            "- **Gelb:** Notizen"
        )
    grau = "alle Intervalle des Sensors, auch verworfene" if verworfen else "Rohwerte"
    return (
        f"- **Grau:** {grau}\n"
        "- **Farbig:** gewertet (korrigiert)\n"
        "- **Rot:** auffällige Schläge\n"
        "- **Gelb:** Notizen\n\n"
        "Waagrecht wischen blättert, die Breite darüber wählt den Ausschnitt. "
        "Korrigiert wird unter „Korrektur“ — die Rohdatei bleibt unverändert."
    )


# Was hinter den „i“ der übrigen Karten steht — vorher grauer Text darin (Ben, 17.10.2026).
# Sichtbar bleibt, was die Zahlen einschränkt: gesperrte Bänder, optisch nicht belastbar.

ABSCHNITTE_INFO = (
    "Werte je Abschnitt — so lassen sich Belastung und Pause oder Übungen vergleichen.\n\n"
    "- **„+ Abschnitt“** wählt einen Bereich in der Kurve.\n"
    "- **Notizen „Name: Start“ und „Name: Ende“** ergeben einen Abschnitt — getippt, live "
    "oder hier. **„Name: Marker“** dazwischen teilt ihn („Rad: Marker (5 km)“); wer den "
    "Marker löscht, nimmt die Trennung weg. Wer so eine Notiz verschiebt oder umbenennt, "
    "ändert den Abschnitt. Kopf und Endteil stehen im Text der Start-Notiz.\n"
    "- **Rot** in der Notizliste: ein Start ohne Ende, ein Ende ohne Start — das ergibt "
    "keinen Abschnitt.\n"
    "- **Menü daneben:** „Mit zwei Zeiten …“ legt einen Abschnitt nach Dauer oder Uhrzeit "
    "an; „Aus Notizen …“ macht beliebige Notizen zu Grenzen.\n"
    "- **Antippen** eines Abschnitts: Grenzen in der Kurve verschieben, umbenennen, löschen; "
    "nahe Notizen ziehen die Grenzen an. Die **Uhr** an der Zeile: Name und Zeiten "
    "eintippen.\n\n"
    "Mit dem Timer entstehen Abschnitte beim Speichern der Aufnahme von selbst."
)

KORREKTUR_INFO = (
    "Vorschläge der Automatik: **kurze Ketten** auffälliger Schläge werden interpoliert, "
    "**lange** ausgeschlossen.\n\n"
    "- **Antippen** übernimmt oder verwirft einen Vorschlag, die **Lupe** zeigt die Stelle "
    "in der Kurve.\n"
    "- **„Alle“ / „Keine“** übernimmt bzw. verwirft alle auf einmal.\n"
    "- **Regler:** die Regeln der Automatik für diese Messung ändern oder als Vorgabe merken.\n\n"
    "„Korrektur speichern“ legt sie neben die Messung — die Rohdatei bleibt unverändert."
)

#: Zur Karte „Verlauf“: was die Tabelle des Bereichs zusammenfasst
TABELLE_INFO = {
    "zeit": "**Tabelle:** das Analysefenster (ganze Messung, Abschnitt oder Fenster), roh "
    "und korrigiert. Über Nähte (Lücken, Ausschlüsse) wird keine Differenz gebildet.",
    "frequenz": "**Tabelle:** die ganze Messung (korrigiert), Lomb-Scargle je lückenfreiem "
    "Teilstück; bei langen Messungen LF/HF als Mittel von 5-min-Spektren, VLF von "
    "30-min-Spektren, ULF über die ganze Länge. „gesperrt“: Das Band lässt sich in dieser "
    "Messung nicht sicher bestimmen — warum, steht unter der Tabelle.",
    "nichtlinear": "**Tabelle:** die ganze Messung (korrigiert). Nichtlineare Werte brauchen "
    "genaue Schlagzeiten: beim 130-Hz-EKG des H10 als Trend lesbar, bei optischen "
    "Pulsintervallen nicht belastbar.",
}

FENSTER_INFO = (
    "**Analysefenster** (Alles · Abschnitt · Fenster): die ganze Messung, ein Abschnitt oder "
    "ein Fenster fester Länge. Bei „Zeit“ folgt ihm die Tabelle, bei „Frequenz“ das Spektrum, "
    "bei „Nichtlinear“ Poincaré und DFA — gerechnet wird nur der Bereich, der gerade offen "
    "ist. Das Fenster als Band in der Rohkurve greifen und schieben; die Pfeile rücken es um "
    "die gewählte Schrittweite."
)


def _verlauf_info(bereich: str) -> str:
    """Was das „i“ der Karte „Verlauf“ in der Aufzeichnung zusätzlich erklärt.

    >>> "Analysefenster" in _verlauf_info("frequenz"), "Analysefenster" in _verlauf_info("zeit")
    (True, True)
    """
    teile = [TABELLE_INFO.get(bereich, ""), FENSTER_INFO]
    return "\n\n".join(t for t in teile if t)


@dataclass
class _Kurvenmodus:
    """Was Tippen und Ziehen in der Rohkurve gerade tun."""

    #: Bereich wählen — fürs Zuschneiden (``art`` = `CROP`) oder einen Abschnitt
    editor: BereichEditor | None = None
    art: str = ""
    #: Der bearbeitete Abschnitt (``None`` = ein neuer)
    abschnitt: Abschnitt | None = None
    name_feld: ft.TextField | None = None
    #: Der Abschnitts-Editor um `editor` (Name, Kopf · Endteil, Knöpfe; P237)
    rahmen: MessAbschnittEditor | None = None
    #: Kopf und Endteil des bearbeiteten Abschnitts (s, mit Vorzeichen; Ben, 27.10.2026)
    raender: tuple[float, float] = (0.0, 0.0)
    #: Ablesen: der Strich steht an ``strich`` (s), darunter alle Werte
    ablesen: bool = False
    strich: float | None = None
    #: Vollbild (quer): Kurven mit zwei Achsen und Werkzeuge, Fläche in gemessener Größe (px)
    vollbild: bool = False
    hoehe: float = 220.0
    breite: float = 800.0
    #: Vollbild: wählbare Kurven, Breite der rechten Achse, Stand der Kopfzeile
    angebot: list[str] = field(default_factory=list)
    rechts: float = 0.0
    kopf: tuple[Any, ...] = ()
    #: Vollbild: zuletzt gezeichnete Verlaufskurven (zum Ablesen)
    gesehen: dict[str, tuple[str, list[tuple[float, float]]]] = field(default_factory=dict)
    #: Vollbild: Etikett in der Kurve — ``("notiz", Index)`` oder ``("abschnitt", ID)``
    etikett: tuple[str, Any] | None = None
    #: Vollbild: offene Seitenleiste — `NOTIZEN`, `ABSCHNITTE` oder ``None``
    seite: str | None = None
    #: Die Achse ist an diesen Abschnitt gebunden (Chip, Plan F): 0:00 ist sein Beginn,
    #: Wischen bleibt darin — ``None``: die ganze Messung
    bindung: Abschnitt | None = None


#: Schrittweite der Pfeile am Analysefenster — Beschriftung je `ANALYSE_SCHRITTE`
SCHRITT_TEXT = {"halb": "½ Fenster", "ganz": "1 Fenster", "60": "1 min", "30": "30 s", "10": "10 s"}

#: Seitenleisten des Vollbilds
NOTIZEN = "notizen"
ABSCHNITTE = "abschnitte"


def messung_detail_view(page: ft.Page, state: AppState, eintrag: HrvRecording) -> ft.View:
    """Die Auswertung einer Aufzeichnung.

    Die Ansicht steht sofort; Messdatei und Sidecar liest ein Thread (`_laden` — H39:
    eine 4-h-Datei hielt den Event-Loop sekundenlang an), danach baut `_aufbauen` den
    Inhalt — sofern die Ansicht noch die aktuelle ist (`state.route_nummer`).
    """
    route = f"/messung/{eintrag.id}"
    pfad = messungenverzeichnis() / eintrag.file_path
    inhalt = ft.Column(spacing=12)
    view = ft.View(
        route=route,
        appbar=ft.AppBar(title=ft.Text(_titel(eintrag))),
        scroll=ft.ScrollMode.AUTO,
        padding=12,
        controls=[sicher(inhalt, expand=False)],
    )
    if not pfad.exists():
        inhalt.controls = [
            ft.Text("Die Messdatei fehlt.", size=16, weight=ft.FontWeight.W_600),
            ft.Text(str(pfad), size=12, selectable=True, opacity=0.7),
        ]
        return view
    inhalt.controls = [
        ft.Row(
            spacing=10,
            controls=[
                ft.ProgressRing(width=20, height=20, stroke_width=2),
                ft.Text("Messdatei wird gelesen …", opacity=0.7),
            ],
        )
    ]
    vorgabe = state.korrekturregeln()  # Datenbank: im Loop, nicht im Thread
    ansicht_nummer = state.route_nummer

    async def fuellen() -> None:
        try:
            geladen = await asyncio.to_thread(_laden, pfad, vorgabe)
            if state.route_nummer != ansicht_nummer:
                return  # die Ansicht ist schon verlassen
            _aufbauen(page, state, eintrag, view, inhalt, geladen)
        except Exception as fehler:
            if state.route_nummer != ansicht_nummer:
                return
            logging.getLogger(__name__).exception("Messung %s nicht geöffnet", eintrag.id)
            inhalt.controls = [
                ft.Text(
                    "Die Messdatei ließ sich nicht lesen.", size=16, weight=ft.FontWeight.W_600
                ),
                ft.Text(str(fehler), size=12, selectable=True, opacity=0.7),
            ]
        with contextlib.suppress(Exception):
            page.update()

    page.run_task(fuellen)
    return view


def _titel(eintrag: HrvRecording) -> str:
    return f"Messung {eintrag.started_at.astimezone():%d.%m. %H:%M}"


@dataclass
class _Geladen:
    """Was die Ansicht aus Messdatei und Sidecar braucht — gelesen und gerechnet im Thread."""

    z: _Zustand
    gespeicherte_regeln: Korrekturregeln | None
    #: Das Sidecar gehört zu einer anderen oder veränderten Messdatei (hrv-core R16)
    sidecar_alt: bool
    #: Zeitachse der Zeilen der Rohdatei — Notizen hängen daran
    zeilen_achse: list[float]
    #: Kurvenachse → Herzuhr der Rohdatei (Sidecar)
    nach_datei: Callable[[float], float]
    #: Die Abschnitte: Sidecar und Notizpaare zusammengeführt (`core.abschnitte`)
    eigene: list[Any]
    #: Prüfsumme der Messdatei, falls `_laden` früheren eigenen Abschnitten ihr Notizpaar
    #: nachgetragen hat (einmalig) — die Datenbank bekommt sie im Loop
    nachgetragen_sha1: str | None


def _laden(pfad: Path, vorgabe: Korrekturregeln) -> _Geladen:
    """Messdatei, Regeln, Sidecar, Vorschläge und Auswahl (`hrv_core.korrektur.korrektur_laden`),
    dazu Achsen und Abschnitte — nur Datei- und Rechenarbeit, darum im Thread (H39).

    Regeln sind die der gespeicherten Korrektur, sonst ``vorgabe`` (gerätelokal; optische
    Intervalle streuen mehr: Malik „nach Sensor" = 0.30, Vertrag Abschnitt 5). Passt die
    Prüfsumme im Sidecar nicht zur Messdatei, gehören Korrekturen und Abschnitte zu einer
    anderen oder veränderten Datei — per Index träfen sie falsche Schläge (hrv-core R16).
    Dann gilt die Vorauswahl, und die Ansicht sagt es (``sidecar_alt``).
    """
    stand = korrektur_laden(pfad, vorgabe)
    z = _Zustand(stand)
    rec = stand.rec
    # Eine fremde oder beschädigte Datei kann Notizen tragen, die keine Objekte sind — sie
    # zählen nicht, die sonst heile Messung öffnet sich (H96)
    if any(not isinstance(e, dict) for e in rec.ereignisse):
        rec.ereignisse = [e for e in rec.ereignisse if isinstance(e, dict)]
    sidecar_alt = stand.veraltet
    # Notizen hängen an den Zeilen der Rohdatei; die Kurve hat ihre eigene Zeitachse
    # (nur Puls: die Wanduhr, siehe `_Zustand`)
    zeilen_achse = (
        [float(b.t_wall_s or 0.0) for b in rec.beats] if z.nur_puls else schlagzeiten(rec)
    )
    # Crop und eigene Abschnitte stehen im Sidecar auf der Herzuhr der Rohdatei — die
    # hat eine reine Pulsmessung nicht, dort gibt es beides nicht
    nach_datei, nach_achse = achsen_umrechnung(zeilen_achse, [b.t_s for b in rec.beats])
    eigene: list[Any] = []
    sha1: str | None = None
    if not z.nur_puls:
        sidecar: list[Abschnitt] = []
        if not sidecar_alt:
            z.ausschnitt, sidecar = zusatz_lesen(pfad, nach_achse)
        # Die Abschnitte ergeben sich aus den Notizen (Ben, 1.12.2026, `docs/plan_abschnitte.md`
        # §9) — das Sidecar ist nur noch, was praxis_gui davon sieht
        zb = Zeitbezug(lambda: rec.beats, rec.start_utc, achse=lambda: zeilen_achse)
        ende = float(zeilen_achse[-1]) if zeilen_achse else 0.0
        # Getippte Grenzen („Behandlung: Start“ / „… Ende“) bekommen ihre Marke (Ben,
        # 12.11.2026) — auch in Messungen von früher und aus praxis_gui
        # … und Kopf/Endteil, die früher nur in der Marke standen, in den Text
        mit_marken = eigene_abschnitte.marken_aus_text(
            eigene_abschnitte.raender_in_den_text(rec.ereignisse), zb.x
        )
        # Messungen von früher: was nur im Sidecar stand, kommt einmal in die Notizen
        # (`core.ablauf_abschnitte.nachziehen`; was keiner Notiz entspricht, bekommt sein Paar)
        liste, nachzutragen = ablauf_abschnitte.nachziehen(mit_marken, sidecar, zb.x, zb, ende)
        for a in nachzutragen:
            liste.extend(eigene_abschnitte.grenznotizen(a, zb))
        if nachzutragen:
            liste = eigene_abschnitte.marken_aus_text(liste, zb.x)
        geaendert = liste != rec.ereignisse
        rec.ereignisse = sortiert(liste, rec.beats) if nachzutragen else liste
        if geaendert:  # einmalig, gleich hier im Thread
            with contextlib.suppress(OSError, ValueError):
                sha1 = metadaten_schreiben(pfad, ereignisse=[dict(e) for e in rec.ereignisse])
        eigene = ablauf_abschnitte.abschnitte(rec.ereignisse, zb.x, ende)
        # Die Farben bleiben, wie praxis_gui und die App sie vergaben
        farbe = {s_.id: s_.farbe for s_ in sidecar}
        for a in eigene:
            a.farbe = farbe.get(a.id, a.farbe)
        stand_sidecar = sorted(
            (s_.id, s_.name, round(s_.von_s, 1), round(s_.bis_s, 1)) for s_ in sidecar
        )
        stand_notizen = sorted((a.id, a.name, round(a.von_s, 1), round(a.bis_s, 1)) for a in eigene)
        if not sidecar_alt and stand_sidecar != stand_notizen:
            with contextlib.suppress(OSError, SidecarFehler, ValueError):
                zusatz_speichern(pfad, z.ausschnitt, eigene, nach_datei)
    return _Geladen(
        z, stand.gespeicherte_regeln, sidecar_alt, zeilen_achse, nach_datei, eigene, sha1
    )


def _aufbauen(
    page: ft.Page,
    state: AppState,
    eintrag: HrvRecording,
    view: ft.View,
    inhalt: ft.Column,
    geladen: _Geladen,
) -> None:
    """Der Inhalt der Auswertung in ``view`` — alles, was Messdatei und Sidecar braucht."""
    route = f"/messung/{eintrag.id}"
    pfad = messungenverzeichnis() / eintrag.file_path
    #: Schreibvorgänge auf Messdatei und Sidecar laufen in Threads, der Reihe nach (H39):
    #: ein schnelles zweites Loslassen des Markenreglers überholt das erste nicht
    sperre = asyncio.Lock()
    ansicht_nummer = state.route_nummer

    def aktuell() -> bool:
        """Ist die Ansicht nach einem ``await`` noch die aktuelle?"""
        return state.route_nummer == ansicht_nummer

    #: Die Leiste der Ansicht — das Vollbild nimmt sie ab und gibt sie zurück
    leiste_oben: ft.AppBar | None = None
    #: Zuschneiden braucht Intervalle — eine reine Pulsmessung hat keine
    zuschneidbar = True
    #: Die Einheiten, an denen die Messung teilnahm (älteste zuerst) — für den
    #: Forschungsexport (Stufe 4, Katalog A14)
    einheiten = (
        [i for i, _ in state.einheiten.zur_datei("hrv", eintrag.file_path)]
        if state.einheiten is not None
        else []
    )

    #: Tagebucheinträge in dieser Aufnahme (Plan C) — über die Zeitleiste oder die Uhr
    bezuege_liste: list[Bezug] = (
        state.bezuege.zur_aufnahme(eintrag) if getattr(state, "bezuege", None) is not None else []
    )

    def ansicht(teile: list[ft.Control]) -> ft.View:
        nonlocal leiste_oben
        leiste_oben = ft.AppBar(
            title=ft.Text(_titel(eintrag)),
            actions=[
                ft.IconButton(
                    ft.Icons.CONTENT_CUT,
                    tooltip="Zuschneiden",
                    on_click=lambda: crop_oeffnen(),
                    visible=zuschneidbar,
                ),
                ft.IconButton(
                    ft.Icons.SHARE,
                    tooltip="Exportieren (ZIP, ohne Bluetooth-Adresse; Training ohne Ort)",
                    on_click=exportieren,
                ),
                ft.IconButton(
                    ft.Icons.SCIENCE_OUTLINED,
                    tooltip="Für die Auswertung exportieren (ohne Ort)",
                    on_click=lambda: forschung_fragen(page, state, einheiten),
                    visible=bool(einheiten),
                ),
                ft.IconButton(
                    ft.Icons.DELETE_OUTLINE, tooltip="Aus der Liste entfernen", on_click=fragen
                ),
            ],
        )
        view.appbar = leiste_oben
        inhalt.controls = teile
        return view

    # -- Exportieren -----------------------------------------------------------

    async def exportieren() -> None:
        """Rohdatei samt Korrektur und Diagnoseprotokoll als ZIP herausgeben — ohne die
        Bluetooth-Adresse des Sensors (`core.hrv_export.exportkopie`, S10); dazu die Rohspur
        des Trainings ohne Ort (`core.bewegung`, Ben 26.10.2026)."""
        dateien = zugehoerige_dateien(pfad)
        if not dateien:
            page.show_dialog(ft.SnackBar(ft.Text("Keine Dateien zu dieser Messung gefunden.")))
            return
        auftraege = bewegung_vorbereiten(state, [eintrag])  # Datenbank: im Loop (H39)

        def packen() -> bytes:
            return export_zip(dateien, datenverzeichnis(), zusatz=bewegung_packen(auftraege))

        daten = await asyncio.to_thread(packen)
        await weitergeben(page, f"{pfad.stem}.zip", daten, "application/zip")

    # -- Entfernen -------------------------------------------------------------

    def fragen() -> None:
        page.show_dialog(dialog)

    nachher = Nachher()  # SnackBar und Routenwechsel erst, wenn der Dialog zu ist (N19)

    def abbrechen() -> None:
        schliessen(dialog)

    def entfernen() -> None:
        state.hrv.loeschen(eintrag.id)
        meldung = "Aus der Liste entfernt — die Datei bleibt."
        nachher.danach(lambda: page.show_dialog(ft.SnackBar(ft.Text(meldung))))
        nachher.danach(lambda: page.push_route("/"))
        schliessen(dialog)

    dialog = ft.AlertDialog(
        modal=True,
        on_dismiss=nachher.bei_schliessen,
        title=ft.Text("Aufzeichnung entfernen?"),
        content=ft.Text(
            "Sie verschwindet aus der Liste. Die Messdatei bleibt im Ordner "
            f"„{pfad.parent.name}“ liegen und lässt sich in praxis_gui weiter öffnen."
        ),
        actions=[
            ft.TextButton("Abbrechen", on_click=abbrechen),
            ft.FilledButton("Entfernen", on_click=entfernen),
        ],
    )

    z = geladen.z
    rec = z.rec
    gespeicherte_regeln = geladen.gespeicherte_regeln
    sidecar_alt = geladen.sidecar_alt
    zeilen_achse, eigene = geladen.zeilen_achse, geladen.eigene
    nach_datei = geladen.nach_datei
    verworfen = ppi_verworfen(rec)
    verity = rec.ppi_pakete is not None
    einst = state.hrv_einstellungen()
    zuschneidbar = not z.nur_puls
    #: Auswahl und Regeln beim Öffnen bzw. beim letzten Speichern. Zurück speichert nur,
    #: was seither geändert wurde — ohne Sidecar gilt schon die Vorauswahl als
    #: ungespeichert, die schreibt Zurück nicht ungefragt.
    bezug = [(frozenset(z.uebernommen), z.regeln)]

    def ungespeichert_geaendert() -> bool:
        """Gibt es etwas, das Zurück speichern soll (Autosave, Ben 16.10.2026)?"""
        hier = (frozenset(z.uebernommen), z.regeln) != bezug[0]
        return hier and z.geaendert(gespeicherte_regeln)

    dauer = max((t for t, _ in (z.puls_punkte if z.nur_puls else z.roh_punkte)), default=0.0)
    start_breite = START_BREITE_S if dauer > START_BREITE_S else 0
    fenster = (
        Fenster(float(start_breite), float(start_breite))
        if start_breite
        else Fenster(dauer or 1.0, None)
    )
    zeitbezug = Zeitbezug(lambda: rec.beats, rec.start_utc, achse=lambda: zeilen_achse)

    kopf_text = ft.Text(size=13, opacity=0.8)
    hinweis_text = ft.Text(size=12, color=FARBEN["rot"])
    sidecar_text = ft.Text(
        "Die gespeicherten Korrekturen und Abschnitte gehören zu einer anderen oder "
        "nachträglich veränderten Messdatei — sie gelten hier nicht. Speichern ersetzt sie.",
        size=12,
        color=FARBEN["rot"],
        visible=sidecar_alt,
    )
    titel_box = ft.Container()
    # Die Datei ist die Wahrheit — die Zeile hält nur Kopien für die Liste
    if rec.titel != eintrag.title:
        state.hrv.titel_setzen(eintrag.id, rec.titel)
    beschreibung = rec.notiz or eintrag.note
    kacheln_box = ft.Container()
    #: „Kennzahlen im Licht der Atmung“ (Plan §7.1, B2): Rate nach F6 mit Quelle, Ein:Aus und
    #: das Protokollfeld — unter den Kacheln, nur mit Beiwerk oder Protokollfeld
    licht_text = ft.Text(size=12, opacity=0.8, visible=False)
    rr_box = ft.Container()
    ketten_box = ft.Column(spacing=0)
    # Dieselben vier Knöpfe wie live (Ben, 21.10.2026); ein Abschnitt, die ganze Messung
    # oder eine eingetippte Breite wählt keinen — `breiten_auswahl`
    breite_wahl = breiten_wahl(
        fenster.breite_s, lambda s: breite_setzen(s), breiten=einst.breiten()
    )
    breite_wahl_voll = breiten_wahl(  # dieselbe Wahl in der Kopfzeile des Vollbilds
        fenster.breite_s, lambda s: breite_setzen(s), kompakt=True, breiten=einst.breiten()
    )

    def breiten_satz() -> BreitenSatz:
        """Kurz · Lang · Eigene im Blatt „Fenster & Darstellung“ (Ben, 30.10.2026)."""

        def geaendert(neu: HrvEinstellungen) -> None:
            einst.breiten_satz, einst.breiten_eigen = neu.breiten_satz, list(neu.breiten_eigen)
            breiten_nachziehen(breite_wahl, neu.breiten(), fenster.breite_s)
            breiten_nachziehen(breite_wahl_voll, neu.breiten(), fenster.breite_s, kompakt=True)

        return BreitenSatz(state.hrv_einstellungen, state.hrv_einstellungen_setzen, geaendert)

    def achse_umschalten() -> None:
        """Zeitachse: Uhrzeit statt Dauer (Ben, 20.10.2026) — dieselbe Einstellung wie live."""
        einst.achse_uhrzeit = not einst.achse_uhrzeit
        gespeichert_ = state.hrv_einstellungen()
        gespeichert_.achse_uhrzeit = einst.achse_uhrzeit
        state.hrv_einstellungen_setzen(gespeichert_)
        nur_kurven()

    def uhrzeit_im_blatt() -> None:
        """Dasselbe aus dem Blatt „Fenster & Darstellung“ — beide Knöpfe tönen mit."""
        achse_umschalten()
        for knopf in (uhr_knopf, uhr_knopf_voll):
            markieren(knopf, einst.achse_uhrzeit)
            with contextlib.suppress(Exception):
                knopf.update()

    #: Zwei Knöpfe, weil die Karte und die Kopfzeile des Vollbilds je einen brauchen
    uhr_knopf = achsen_knopf(lambda: einst.achse_uhrzeit, achse_umschalten)
    uhr_knopf_voll = achsen_knopf(lambda: einst.achse_uhrzeit, achse_umschalten)
    speichern_knopf = ft.FilledButton("Korrektur speichern", icon=ft.Icons.SAVE, disabled=True)
    #: Die fertige Ansicht — beim ersten `zeichnen` gibt es sie noch nicht
    gebaut: list[ft.View] = []

    # -- Kennzahlen der ganzen Messung (korrigiert) --------------------------------

    def zeitbereich(korrigiert: bool) -> dict[str, Any] | None:
        """Ø HF, Ø RR, RMSSD, SDNN, pNNx — roh oder korrigiert, Nähte übersprungen."""
        korr = z.analyse_korr(roh=not korrigiert)
        return compute_time_domain(
            korr.rr_ms, pnn_threshold_ms=state.ansicht().pnn_ms, breaks=korr.breaks
        )

    def frequenz() -> dict[str, Any] | None:
        """Frequenzbereich der ganzen Messung — mit der Atemrate nach Regel F6 (B2b): so
        kommen ``hf_atem``, ``lf_atem``, ``lf_hf_atem`` und ``atem_band_hz`` aus hrv-core
        selbst (auf den Teilstücken der festen Bänder). Gemerkt je Rate — sie wechselt, wenn
        das Beiwerk im Thread nachkommt oder der Modus der RR-Atmung sich ändert."""
        korr = z.analyse_korr()
        rate = aa.rate_wert(messungs_rate())
        return z.merken(
            f"frequenz:{rate}",
            lambda: frequenzbereich(korr.rr_ms, korr.t_s, korr.breaks, atemrate_pro_min=rate),
        )

    def nichtlinear() -> dict[str, Any]:
        def rechnen() -> dict[str, Any]:
            korr = z.analyse_korr()
            valide = filter_rr(korr.rr_ms)
            poincare = compute_poincare(korr.rr_ms, korr.breaks) or {}
            dfa = (
                compute_dfa_alpha1(valide, window_n=int(valide.size))
                if valide.size >= DFA_MIN_SCHLAEGE
                else None
            )
            # SampEn ist quadratisch — über sehr lange Messungen zu teuer
            sampen = compute_sampen(valide) if valide.size <= 3000 else None
            return {
                **poincare,
                "dfa_alpha1": dfa["dfa_alpha1"] if dfa else None,
                "sampen": sampen,
                "n": int(valide.size),
            }

        return z.merken("nichtlinear", rechnen)

    def atem_modus() -> str:
        """Der Modus der Atmung aus RR (`hrv_core.atmung`): das Protokollfeld „Atmung“ der
        Messung geht vor (Übung oder getaktet → Atemübung, spontan → Ruhe), die Einstellung
        „Atemübung“ gilt nur ohne Feld (`core.atem_auswertung.rr_modus`, P136)."""
        return aa.rr_modus(
            atem_protokoll.feld_lesen(rec.extra), state.hrv_einstellungen().atemuebung
        )

    def atmung() -> dict[str, Any]:
        """Atemfrequenz der ganzen Messung: Median der gültigen 60-s-Fenster."""

        def rechnen() -> dict[str, Any]:
            t, rr, _ = analyse_reihe()
            modus = atem_modus()
            # Alle 15 s ein Minutenfenster — über Stunden höchstens 2000 Fenster
            schritt = max(15.0, float(t[-1] - t[0]) / 2000.0) if t.size else 15.0
            fenster = [
                atemfrequenz(t, rr, ende - 60.0, ende, modus=modus)
                for ende in (np.arange(t[0] + 60.0, t[-1] + 1e-9, schritt) if t.size else [])
            ]
            gueltig = [a for a in fenster if a.gueltig]
            gruende = Counter(g for a in fenster if not a.gueltig for g in a.gruende[:1])
            return {
                "rate": float(np.median([a.rate_pro_min for a in gueltig])) if gueltig else None,
                "rsa": float(np.median([a.rsa_bpm for a in gueltig])) if gueltig else None,
                "gueltig": len(gueltig),
                "fenster": len(fenster),
                "grund": kurzgrund([gruende.most_common(1)[0][0]]) if gruende else "",
            }

        return z.merken(f"atmung:{atem_modus()}", rechnen)

    def rr_atmung_in(bereiche: Sequence[tuple[float, float]]) -> float | None:
        """Die Atmung aus RR in Bereichen der Achse: Median der gültigen Minutenfenster
        (alle 15 s, über Stunden höchstens 2000 je Bereich), die ganz in einem Bereich
        liegen — für den Vergleich und den Hinweis **im selben Bereich** (fünfte Prüfrunde,
        C2), nicht über die ganze Messung."""
        modus = atem_modus()
        schluessel = ";".join(f"{a:.3f}-{b:.3f}" for a, b in bereiche)

        def rechnen() -> float | None:
            t, rr, _ = analyse_reihe()
            if not t.size:
                return None
            raten: list[float] = []
            for von, bis in bereiche:
                lo, hi = von, min(bis, float(t[-1]))  # das erste Fenster darf am Anfang liegen
                if hi - lo < 60.0:
                    continue
                schritt = max(15.0, (hi - lo) / 2000.0)
                for ende in np.arange(lo + 60.0, hi + 1e-9, schritt):
                    a = atemfrequenz(t, rr, ende - 60.0, ende, modus=modus)
                    if a.gueltig and a.rate_pro_min is not None:
                        raten.append(float(a.rate_pro_min))
            return float(np.median(raten)) if raten else None

        return z.merken(f"atmung_in:{modus}:{schluessel}", rechnen)

    def atem_kennzahlen(von: float, bis: float) -> aa.AtemKennzahlen | None:
        """Die Größen des Beiwerks für einen Bereich der Achse — ``None`` ohne Beiwerk."""
        atem = atem_stand["atem"]
        if atem is None:
            return None
        return aa.kennzahlen(
            atem, achse_zu_wand(zeilen_achse, wand, von), achse_zu_wand(zeilen_achse, wand, bis)
        )

    def atem_hrv_zuege() -> list[Any]:
        """Alle Atemzüge der Messung mit ihrer Atem-HRV (B2, `core.atem_auswertung.atem_hrv_zuege`,
        `hrv_core.prototyp.atem_hrv`): die korrigierte Reihe wie die übrigen Kennzahlen, die
        Schlagzeiten auf der Wanduhr des Beiwerks — gemerkt je Auswahl der Korrektur; leer ohne
        Beiwerk oder ohne Intervalle. Nichts davon wird gespeichert (Plan §7.4)."""
        atem = atem_stand["atem"]
        if atem is None or z.nur_puls:
            return []

        def rechnen() -> list[Any]:
            korr = z.korrigiert()
            t_wand = achse_zu_wand_reihe(zeilen_achse, wand, zeiten_korr())
            return aa.atem_hrv_zuege(atem, t_wand, korr.rr_ms)

        return z.merken("atem_hrv", rechnen)

    def atem_hrv_bereich(von: float, bis: float) -> aa.AtemHrvBereich:
        """Die Atem-HRV der Atemzüge, die im Bereich ``[von, bis]`` der Achse beginnen."""
        return aa.atem_hrv(
            atem_hrv_zuege(),
            achse_zu_wand(zeilen_achse, wand, von),
            achse_zu_wand(zeilen_achse, wand, bis),
        )

    def soll_hrv_zuege() -> list[Any]:
        """Die Atem-HRV gegen die **Soll-Phasen** des Takts (T4, Entscheidung 25 Frage 7) —
        derselbe Weg wie `atem_hrv_zuege`, nur mit dem Takt als Phasenquelle
        (`core.atem_auswertung.soll_atem`); leer ohne Takt."""
        atem = atem_stand["atem"]
        soll = aa.soll_atem(atem) if atem is not None else None
        if soll is None or z.nur_puls:
            return []

        def rechnen() -> list[Any]:
            korr = z.korrigiert()
            t_wand = achse_zu_wand_reihe(zeilen_achse, wand, zeiten_korr())
            return aa.atem_hrv_zuege(soll, t_wand, korr.rr_ms)

        return z.merken("atem_hrv_soll", rechnen)

    def soll_hrv_bereich(von: float, bis: float) -> aa.AtemHrvBereich | None:
        zuege = soll_hrv_zuege()
        if not zuege:
            return None
        return aa.atem_hrv(
            zuege, achse_zu_wand(zeilen_achse, wand, von), achse_zu_wand(zeilen_achse, wand, bis)
        )

    def atem_hrv_zeilen(
        h: aa.AtemHrvBereich, size: int, soll: aa.AtemHrvBereich | None = None
    ) -> list[ft.Control]:
        """Die vier Zeilen der Atem-HRV (B2): Atemspanne, Phasenlage in Sekunden ab
        Einatembeginn (P135; der Winkel im Tooltip) — mit Takt gegen Ist **und** Soll (T4) —,
        RR je Phase, gültige Atemzüge mit Gründen — nur Zahlen, keine Wertung."""
        return [
            ft.Text(aa.spanne_text(h), size=size),
            ft.Text(aa.phasenlage_soll_text(h, soll), size=size, tooltip=aa.winkel_text(h) or None),
            ft.Text(aa.rr_phasen_text(h), size=size),
            ft.Text(aa.gueltig_text(h), size=size, opacity=0.8),
        ]

    def rate_aus(
        sensor: aa.AtemKennzahlen | None,
        rr_rate: Callable[[], float | None],
        takt_rate: float | None = None,
    ) -> tuple[float, str] | None:
        """Die Atemrate eines Bereichs nach der Startregel F6 (`core.atem_auswertung.hinweis_rate`:
        Sensor, wenn genug Fenster gültig und genug des Bereichs erfasst, sonst die Atmung aus
        RR desselben Bereichs, sonst die Rate des Takts — T4) — ``(rate, Quelle)``, ``None``
        ohne; nie bei reinem Puls. Sie trägt den Hinweis „Atmung < 9/min“ (B1), das Atemband
        (B2b) und die Atemlage."""
        if z.nur_puls:
            return None
        # Die Atmung aus RR erst rechnen, wenn der Sensor nicht reicht (über Stunden teuer)
        return aa.hinweis_rate(sensor, None) or aa.hinweis_rate(sensor, rr_rate(), takt_rate)

    def messungs_rate() -> tuple[float, str] | None:
        """Die Rate für die ganze Messung (bzw. den Zuschnitt)."""
        return rate_aus(
            atem_stand["kennzahlen"],
            lambda: atmung()["rate"],
            aa.takt_rate(atem_stand["atem"], atem_protokoll.feld_lesen(rec.extra)),
        )

    def bereich_rate(
        von: float, bis: float, rr_rate: float | None = None
    ) -> tuple[float, str] | None:
        """Die Rate für einen Bereich der Achse (Abschnitt, Analysefenster) mit den
        Kennzahlen dieses Bereichs; ``rr_rate``: seine Atmung aus RR, wenn schon gerechnet."""
        return rate_aus(
            atem_kennzahlen(von, bis),
            lambda: rr_atmung_in([(von, bis)]) if rr_rate is None else rr_rate,
            aa.takt_rate_in(
                atem_stand["atem"],
                achse_zu_wand(zeilen_achse, wand, von),
                achse_zu_wand(zeilen_achse, wand, bis),
            ),
        )

    def atem_hinweis() -> str:
        """„Atmung < 9/min — liegt im LF-Band“ (Plan Beschleunigung §7.1) für HF-Power, LF/HF
        und DFA α1 der ganzen Messung; leer, wenn er nicht gilt."""
        return aa.lf_hinweis(aa.rate_wert(messungs_rate()))

    def atem_hinweis_bereich(von: float, bis: float, rr_rate: float | None = None) -> str:
        """Derselbe Hinweis für einen Bereich der Achse."""
        return aa.lf_hinweis(aa.rate_wert(bereich_rate(von, bis, rr_rate)))

    def atemlage() -> str:
        """Die Atemlage der Messung (B2b, `hrv_core.atmung.atemlage`): Rate nach F6, spontan
        oder getaktet nach dem Protokollfeld — der Untertitel von DFA α1 und die Grenze, in der
        Schwellen aus α1 gelten (`core.hf_auswertung`)."""
        return aa.atemlage_aus(messungs_rate(), atem_protokoll.feld_lesen(rec.extra))

    def kachel_werte() -> list[KachelWert]:
        """Dieselben Werte wie live, für die ganze Messung."""
        a = state.ansicht()
        td = zeitbereich(True) or {}
        korr = z.korrigiert()
        gross = set(einst.gross)
        out: list[KachelWert] = []
        for key in einst.kacheln:
            art = KACHELN.get(key)
            if art is None or key == "schwankung":
                continue
            g = key in gross
            bisher = len(out)
            if key == "hf":
                mittel = td.get("mean_bpm")
                if mittel is None and z.puls_punkte:  # nur Puls: aus den Werten des Geräts
                    mittel = sum(h for _, h in z.puls_punkte) / len(z.puls_punkte)
                out.append(KachelWert("Ø Herzfrequenz", zahl(mittel), "bpm", gross=g))
            elif key == "rr":
                titel_rr = "Ø PPI" if verity else "Ø RR"
                out.append(KachelWert(titel_rr, zahl(td.get("mean_rr")), "ms", gross=g))
            elif key == "ulf":
                f = frequenz() or {}
                gesperrt = f.get("band_status", {}).get("ulf") not in (None, BAND_OK)
                out.append(
                    KachelWert(
                        art.titel,
                        zahl(f.get("ulf"), 0),
                        "ms²",
                        gross=g,
                        grund="braucht 4 h Messung" if gesperrt else "",
                    )
                )
            elif key == "artefakte":
                out.append(
                    KachelWert(
                        "Korrigiert",
                        str(korr.interpoliert + korr.entfernt),
                        zusatz=f"von {len(rec.beats)}",
                        gross=g,
                    )
                )
            elif key in ("atemfrequenz", "rsa"):
                at = atmung()
                kz = KENNZAHLEN[key]
                wert = at["rate"] if key == "atemfrequenz" else at["rsa"]
                hinweis_atmung = (
                    f"{at['gueltig']} von {at['fenster']} Minutenfenstern deutlich"
                    if at["gueltig"]
                    else at["grund"]
                )
                out.append(
                    KachelWert(
                        kz.titel,
                        zahl(wert, kz.nachkomma),
                        kz.einheit,
                        farbe=FARBEN[key],
                        gross=g,
                        grund=hinweis_atmung if key == "atemfrequenz" else "",
                    )
                )
            elif key in ATEM_KACHELN:
                # Atemband (B2b): die Leistung um die gemessene Atemfrequenz, das Band als
                # Grundzeile; ohne Rate „–“ mit „keine Atemrate“ — neben den festen Bändern
                f = frequenz() or {}
                band = f.get("atem_band_hz")
                wert = f.get(key)
                text, einheit = zahl(wert, 0 if key == "hf_atem" else 2), ""
                grund = aa.atemband_text(band) if band is not None else aa.KEINE_RATE
                if key == "hf_atem":
                    einheit = "ms²"
                elif wert is None and band is not None and f.get("lf_atem") is None:
                    # LF gesperrt (zu kurz): das sagt die Kachel wie die feste LF/HF-Kachel
                    gesperrt = f.get("band_status", {}).get("lf") not in (None, BAND_OK)
                    if gesperrt:
                        text, grund = "gesperrt", _kurzgrund(f["band_reason"].get("lf", ""))
                out.append(
                    KachelWert(
                        art.titel,
                        text,
                        einheit,
                        farbe=FARBEN[ATEM_KACHELN[key]],
                        gross=g,
                        grund=grund,
                    )
                )
            elif art.kennzahl is not None:
                k = art.kennzahl
                kz = KENNZAHLEN[k]
                wert_ = _gesamtwert(k, td, frequenz, nichtlinear, kz.nachkomma)
                hinweis_lf = atem_hinweis() if k in aa.LF_KENNZAHLEN else ""
                if hinweis_lf and k == "hf_power":  # Plan §7.1: nicht ausgewiesen
                    wert_ = ("–", "", "")
                    hinweis_lf = f"{aa.NICHT_AUSGEWIESEN} — {hinweis_lf}"
                if k == "dfa_alpha1" and not z.nur_puls:  # B2b: die Atemlage als Untertitel
                    hinweis_lf = aa.alpha1_untertitel(atemlage(), hinweis_lf)
                out.append(
                    KachelWert(
                        titel(k, a.pnn_ms),
                        *wert_,
                        farbe=FARBEN[k],
                        gross=g,
                        grund=hinweis_lf,
                    )
                )
            # Ohne Intervalle: der Grund statt „zu wenige gute Schläge“ (Ben, 17.10.2026)
            if z.nur_puls and key not in PULS_KACHELN and len(out) > bisher:
                out[-1] = ohne_intervalle(out[-1])
        return out

    def zeitbereich_im_fenster(korrigiert: bool, von: float, bis: float) -> dict[str, Any] | None:
        """Dieselben Zeitwerte für einen Ausschnitt der Achse (Abschnitt, Fenster)."""
        korr = z.analyse_korr(roh=not korrigiert)
        teil = zuschneiden(korr, korr_zeiten(korr, z.achse), von, bis)
        return compute_time_domain(
            teil.rr_ms, pnn_threshold_ms=state.ansicht().pnn_ms, breaks=teil.breaks
        )

    def tabelle(bereich: str) -> ft.Control | None:
        if z.nur_puls:
            return None  # ohne Intervalle stünden dort nur Striche
        if bereich == "frequenz":
            return _frequenz_tabelle(frequenz(), atem_hinweis())
        if bereich == "nichtlinear":
            return _nichtlinear_tabelle(nichtlinear(), verity, atem_hinweis(), atemlage())
        # Zeit folgt dem Analysefenster (Ben, 26.10.2026) — gemerkt je Fenster und Korrektur
        fenster = analysefenster()
        pnn_ms = state.ansicht().pnn_ms
        if fenster.schluessel == AW_ALLES:
            roh, korr = zeitbereich(False), zeitbereich(True)
            ecke = "ganze Messung" if z.ausschnitt is None else "Zuschnitt"
        else:
            roh, korr = z.merken(
                f"zeit:{fenster.schluessel}:{pnn_ms:g}",
                lambda: (
                    zeitbereich_im_fenster(False, fenster.von, fenster.bis),
                    zeitbereich_im_fenster(True, fenster.von, fenster.bis),
                ),
            )
            ecke = fenster.titel
        return _zeit_tabelle(roh, korr, pnn_ms, ecke=ecke)

    def kopf() -> None:
        teile = [
            rec.geraet or eintrag.geraet,
            _uhr(dauer),
            QUALITAET.get(rec.effektive_qualitaet(), rec.effektive_qualitaet()),
            *_verworfen_text(verworfen),
        ]
        if z.basis.aufgenommen:
            teile.append(f"{z.basis.aufgenommen} davon selbst geprüft")
        if z.ausschnitt is not None:
            lo, hi = z.ausschnitt
            teile.append(f"zugeschnitten {_uhr(lo)}–{_uhr(hi)}")
        kopf_text.value = "  ·  ".join(t for t in teile if t)
        # Mehr als die Hälfte verworfen: Folgt man dem Sensor, bleiben Bruchstücke.
        viel = bool(verworfen and verworfen[1] and verworfen[0] * 2 > verworfen[1])
        hinweis_text.visible = viel
        hinweis_text.value = (
            "Der Sensor hat die meisten Intervalle verworfen — meist Bewegung, auch "
            "bei festem Sitz. Sie sind wieder aufgenommen und nach den eigenen Regeln "
            "geprüft. Vorsicht: In Bewegung sind sie meist falsch, RMSSD liegt dann "
            "leicht um ein Mehrfaches zu hoch."
            if z.basis.aufgenommen
            else "Der Sensor hat die meisten Intervalle verworfen — meist Bewegung, "
            "auch bei festem Sitz. Gewertet wird nur, was er sicher gemessen hat; "
            "die Kennzahlen beruhen auf Bruchstücken. Für HRV ruhig sitzen oder "
            "liegen — in Bewegung misst ein Brustgurt (H10) zuverlässig."
        )

    def analyse_reihe() -> tuple[Any, Any, Any]:
        korr = z.korrigiert()

        def rechnen() -> tuple[Any, Any, Any]:
            t, rr, naht = reihe(korr_zeiten(korr, z.achse), korr.rr_ms, korr.breaks)
            if z.ausschnitt is not None:  # Crop: Kurven nur im Ausschnitt
                im = (t >= z.ausschnitt[0]) & (t <= z.ausschnitt[1])
                t, rr, naht = t[im], rr[im], naht[im]
            return t, rr, naht

        return z.merken("reihe", rechnen)

    def hf_geraet() -> list[tuple[float, float]]:
        # Einmal je Stand gebaut (`_Zustand._stand_uebernehmen`), nicht je Wischbild (H95)
        return z.puls_punkte

    def zeiten_korr() -> list[float]:
        """Zeit je korrigiertem Wert — einmal je Auswahl, nicht bei jedem Neuzeichnen."""
        return z.merken("korr_zeiten", lambda: korr_zeiten(z.korrigiert(), z.achse))

    # -- Modus der Rohkurve: normal · Bereich wählen · Ablesen --------------------
    # Normal blättert Ziehen die Kurve, ein Tipp gehört den Notizen („In Kurve").
    # Mit offenem Bereichseditor (Zuschneiden, Abschnitt) zieht der Finger die
    # Grenze; beim Ablesen den Strich, unter dem alle Werte stehen.

    m = _Kurvenmodus()
    editor_box = ft.Container(visible=False)
    ablese_box = ft.Container(visible=False)
    ablesen_knopf = ft.TextButton(
        "Ablesen",
        icon=ft.Icons.ADS_CLICK,
        tooltip="Werte an einer Stelle der Kurven ablesen",
        on_click=lambda: ablesen_umschalten(),
    )
    ablesen_knopf_voll = werkzeug(  # in der Werkzeugleiste des Vollbilds
        ft.Icons.ADS_CLICK, "Ablesen: Werte an einer Stelle", lambda: ablesen_umschalten()
    )

    def roh_xy() -> tuple[list[float], list[float], bool]:
        xs = [float(t) for t, _ in z.roh_punkte]
        return xs, [float(r) for _, r in z.roh_punkte], _aufsteigend(xs)

    def roh_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        """Das Tachogramm im Ausschnitt: Rohwerte grau, korrigiert farbig, auffällige rot."""
        korr = z.korrigiert()
        markiert = {v.beat_index for k in z.ketten for v in k.vorschlag}
        beats = z.basis.rec.beats
        art = [
            (z.achse[i], float(beats[i].rr_ms))
            for i in sorted(markiert)
            if i < len(beats)
            and ROH_MIN_MS < beats[i].rr_ms < ROH_MAX_MS
            and x_von <= z.achse[i] <= x_bis
        ]
        # Grau reißt nur an Messlücken ab; farbig auch an Nähten und Ausschlüssen —
        # dort gibt es keine Schlag-zu-Schlag-Differenz.
        # Nur der Ausschnitt (H95): bei aufsteigenden Zeiten per `bisect`, sonst wie bisher
        roh_x, roh_y, roh_ok = z.merken("roh_xy", roh_xy)
        if roh_ok:
            sichtbar, sichtbar_naehte = _linie_im_fenster(
                roh_x, roh_y, z.roh_naehte, x_von, x_bis, ROH_MIN_MS, ROH_MAX_MS
            )
        else:
            sichtbar, sichtbar_naehte = _linie(
                z.roh_punkte, z.roh_naehte, ROH_MIN_MS, ROH_MAX_MS, x_von, x_bis
            )
        zeiten = zeiten_korr()
        if z.merken("korr_aufsteigend", lambda: _aufsteigend(zeiten)):
            korr_linie, korr_naehte = _linie_im_fenster(
                zeiten, korr.rr_ms, korr.breaks, x_von, x_bis
            )
        else:
            korr_linie, korr_naehte = _linie(
                zip(zeiten, korr.rr_ms, strict=True), korr.breaks, x_von=x_von, x_bis=x_bis
            )
        return [
            Reihe(sichtbar, farbe=ft.Colors.OUTLINE, breite=1, naehte=sichtbar_naehte, skala=False),
            Reihe(korr_linie, farbe=ft.Colors.PRIMARY, naehte=korr_naehte),
            Reihe(art, farbe=FARBEN["rot"], nur_punkte=True, skala=False),
        ]

    def leistungs_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        """Die Leistungen der Person (Plan D): sanftes Blau, eigene Ebene."""
        xs = notizfeld.positionen(x_von, x_bis, _ist_leistung)
        return [senkrechte(xs, FARBEN["leistung"], 2.0, gestrichelt=False)] if xs else []

    # Diagnosemarken aus dem Rohmitschnitt (Plan Diagnosemodus §2.7): eine eigene Ebene, nicht
    # in der Notizliste — Wanduhrzeiten je Art, geladen im Thread (`diagnose_laden`)
    diagnose_marken: dict[str, list[float]] = {}
    # Das Atem-Beiwerk ``_atem.json`` (Plan Beschleunigung §7.3, B1): Phasen und Läufe auf der
    # Wanduhr, geladen im Thread (`atem_laden_task`); die Ebene „Atmung“ gibt es nur damit
    atem_stand: dict[str, Any] = {"atem": None, "kennzahlen": None}

    def diagnose_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        if not diagnose_marken:
            return []
        out: list[Reihe] = []
        for typ, farbe in (
            (mt.MARKE_WDH, FARBEN["gipfel"]),
            (mt.MARKE_ATEM, FARBEN["atemfrequenz"]),
            (mt.MARKE_STOERUNG, FARBEN["rot"]),
            (mt.MARKE_FREI, FARBEN["notiz"]),
        ):
            xs = [
                x
                for t in diagnose_marken.get(typ, [])
                if x_von <= (x := wand_zu_achse(zeilen_achse, wand, t)) <= x_bis
            ]
            if xs:
                out.append(senkrechte(xs, farbe, 1.0, gestrichelt=True))
        return out

    def atem_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        """Ebene „Atmung“: Einatmen schattiert, die Läufe „Atmung erfassen“ als feines Band
        oben — außerhalb der Läufe nichts (Vertrag §15: dort wurde nicht gemessen)."""
        atem = atem_stand["atem"]
        if atem is None or EBENE_ATMUNG not in einst.ebenen:
            return []
        farbe = FARBEN["atemfrequenz"]
        von_w = achse_zu_wand(zeilen_achse, wand, x_von)
        bis_w = achse_zu_wand(zeilen_achse, wand, x_bis)

        def x(t: float) -> float:
            return min(max(wand_zu_achse(zeilen_achse, wand, t), x_von), x_bis)

        out: list[Reihe] = [
            Reihe(
                [(x(a), 1e9), (x(b), 1e9)],
                farbe=ft.Colors.with_opacity(0.6, farbe),
                breite=2.5,
                skala=False,
                marke=True,
                band=True,
            )
            for a, b in aa.erfasst_bereiche(atem, von_w, bis_w)
        ]
        schatten_farbe = ft.Colors.with_opacity(0.16, farbe)
        out.extend(
            schatten(x(a), x(b), schatten_farbe)
            for a, b in aa.einatem_bereiche(atem.phasen, von_w, bis_w, erfasst=atem.erfasst)
        )
        # Der Takt (T4): die Soll-Phasen als feine Linien über dem Ist-Schatten — „ein“
        # durchgezogen, „aus“ gestrichelt —, die Takt-Läufe als Band unter dem der Erfassung
        if atem.takt is not None:
            out.extend(
                Reihe(
                    [(x(a), 1e9), (x(b), 1e9)],
                    farbe=ft.Colors.with_opacity(0.35, farbe),
                    breite=2.5,
                    skala=False,
                    marke=True,
                    band=True,
                )
                for a, b in aa.takt_bereiche(atem, von_w, bis_w)
            )
            soll = aa.soll_phasen_in(atem, von_w, bis_w)
            for art, gestrichelt in ((aa.EIN, False), (aa.AUS, True)):
                xs = [x(t) for t, a in soll if a == art]
                if xs:
                    out.append(
                        senkrechte(
                            xs, ft.Colors.with_opacity(0.55, farbe), 0.8, gestrichelt=gestrichelt
                        )
                    )
        return out

    def marken_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        """Notizen (gelb), Leistungen (blau), Diagnosemarken, Grenzen des Editors und der
        Ablesestrich — über den Kurven; Notizen und Leistungen nur, wenn ihre Ebene
        eingeblendet ist."""
        strich = m.strich if m.ablesen else None
        return [
            *diagnose_reihen(x_von, x_bis),
            *(notizfeld.marken(x_von, x_bis) if EBENE_NOTIZEN in einst.ebenen else []),
            *(leistungs_reihen(x_von, x_bis) if EBENE_LEISTUNGEN in einst.ebenen else []),
            *(m.editor.reihen(x_von, x_bis) if m.editor is not None else []),
            *(
                [senkrechte([strich], ft.Colors.ON_SURFACE, 1.2, gestrichelt=False)]
                if strich is not None and x_von <= strich <= x_bis
                else []
            ),
        ]

    def kurven(mit_analyse: bool = True) -> None:
        x_von, x_bis = sichtbar()
        hinten = [
            *atem_reihen(x_von, x_bis),
            *bereich_reihen(x_von, x_bis),
            *band_reihen(x_von, x_bis),
        ]
        if m.vollbild:
            vollbild_kurven(x_von, x_bis, hinten)
            return
        strich = m.strich if m.ablesen else None
        x_text, x_null = zeitachse(x_von, x_bis)
        ansicht_ = state.ansicht()
        if z.nur_puls:
            puls = [(t, h) for t, h in z.puls_punkte if x_von <= t <= x_bis]
            rr_box.content = kurve(
                [*hinten, Reihe(puls, farbe=ft.Colors.PRIMARY), *marken_reihen(x_von, x_bis)],
                einheit="HF bpm",
                hoehe=220,
                x_von=x_von,
                x_bis=x_bis,
                y_spanne_min=HF_SPANNE_MIN_BPM,
                x_text=x_text,
                x_null=x_null,
                y_fest=ansicht_.y_bereich(werteachse("hf_geraet")),
            )
        else:
            rr_box.content = kurve(
                [*hinten, *roh_reihen(x_von, x_bis), *marken_reihen(x_von, x_bis)],
                einheit="PPI ms" if verity else "RR ms",
                hoehe=220,
                x_von=x_von,
                x_bis=x_bis,
                y_spanne_min=RR_SPANNE_MIN_MS,
                x_text=x_text,
                x_null=x_null,
                y_fest=ansicht_.y_bereich(werteachse(ROH)),
            )
        if mit_analyse:
            analyse.zeichnen(x_von, x_bis, strich=strich)
            if strich is not None:
                ablesen_zeichnen()

    def ebenen() -> dict[str, int]:
        """Ebene je Abschnitt: übereinander, wo sie sich decken (0 = oben)."""
        out: dict[str, int] = {}
        enden: list[float] = []  # Ende des letzten Balkens je Ebene
        for a in sorted(eigene, key=lambda a: a.von_s):
            ebene = next((i for i, ende in enumerate(enden) if a.von_s >= ende), len(enden))
            if ebene == len(enden):
                enden.append(a.bis_s)
            enden[ebene] = a.bis_s
            out[a.id] = ebene
        return out

    def bereich_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        """Zuschnitt grau schattiert, Abschnitte als Balken oben — gestapelt, wo sie sich decken."""
        out: list[Reihe] = []
        if z.ausschnitt is not None and m.art != CROP:
            lo, hi = z.ausschnitt
            grau = ft.Colors.with_opacity(0.14, ft.Colors.ON_SURFACE)
            if lo > x_von:
                out.append(schatten(x_von, min(lo, x_bis), grau))
            if hi < x_bis:
                out.append(schatten(max(hi, x_von), x_bis, grau))
        bearbeitet = m.abschnitt.id if m.abschnitt is not None else None
        # Der Balken im Editor liegt oben — die übrigen rücken eine Ebene tiefer
        versatz = 1 if m.art == ABSCHNITT else 0
        lagen = ebenen()
        balken_an = EBENE_ABSCHNITTE in einst.ebenen or m.art == ABSCHNITT
        for a in sorted(eigene, key=lambda a: a.von_s):
            if a.id == bearbeitet or a.bis_s < x_von or a.von_s > x_bis:
                continue
            if not balken_an and (m.bindung is None or a.id != m.bindung.id):
                continue
            ebene = min(lagen[a.id] + versatz, 3)
            if a.kopf_s or a.endteil_s:  # der Rechenbereich blass unter dem Kern
                r_von, r_bis = a.rechenbereich(*grenzen())
                if r_bis >= x_von and r_von <= x_bis:
                    blass = band(
                        max(r_von, x_von), min(r_bis, x_bis), ft.Colors.with_opacity(0.35, a.farbe)
                    )
                    blass.ebene = ebene
                    out.append(blass)
            balken = band(max(a.von_s, x_von), min(a.bis_s, x_bis), a.farbe)
            balken.ebene = ebene
            out.append(balken)
        return out

    def abschnitt_unter(x: float, y: float) -> Abschnitt | None:
        """Der Abschnittsbalken unter dem Finger (``y`` px von oben) — die Balken liegen oben."""
        flaeche = max(m.hoehe - ZEITACHSE_PX, 1.0)
        toleranz = max(14.0, 0.05 * flaeche)
        lagen = ebenen()
        treffer = [
            (abs(y - (0.04 + 0.06 * min(lagen[a.id], 3)) * flaeche), a)
            for a in eigene
            if a.von_s <= x <= a.bis_s
        ]
        nah = [(d, a) for d, a in treffer if d <= toleranz]
        return min(nah, key=lambda t: t[0])[1] if nah else None

    def kurve_tippen(x: float) -> None:
        if m.editor is not None:
            m.editor.tippen(x)
        elif m.ablesen:
            strich_setzen(x)
        else:
            notizfeld.tippen(x)

    def kurve_tippen_punkt(x: float, y: float) -> None:
        """Vollbild: Ein Tipp auf eine Marke oder einen Balken zeigt dessen Etikett."""
        if m.editor is not None or m.ablesen or notizfeld.waehlen:
            kurve_tippen(x)
            return
        i = notizfeld.bei(x)
        a = abschnitt_unter(x, y) if i is None else None
        m.etikett = ("notiz", i) if i is not None else ("abschnitt", a.id) if a else None
        nur_kurven(mit_analyse=False)

    def kurve_greifen(x: float) -> bool:
        if m.editor is not None:
            return m.editor.ziehen(x)
        if m.ablesen:
            strich_setzen(x, zeichnen=False)
            return True
        if notizfeld.greifen(x):  # nur mit „In Kurve“: die Marke der Eingabe folgt
            m.etikett = None  # die Liste ordnet sich gleich neu
            return True
        return band_greifen(x)

    def analyse_tippen(x: float) -> None:
        if m.ablesen:
            strich_setzen(x)

    def analyse_greifen(x: float) -> bool:
        if not m.ablesen:
            return False
        strich_setzen(x, zeichnen=False)
        return True

    # -- Ablesen ---------------------------------------------------------------------

    def ablesen_umschalten() -> None:
        m.ablesen = not m.ablesen
        m.etikett = None  # die Ablesewerte stehen, wo sonst das Etikett stünde
        if m.ablesen and m.strich is None:
            m.strich = sum(sichtbar()) / 2
        if m.ablesen:
            m.strich = schlag_bei(m.strich or 0.0)
        for knopf in (ablesen_knopf, ablesen_knopf_voll):
            knopf.style = (
                ft.ButtonStyle(bgcolor=ft.Colors.with_opacity(0.16, ft.Colors.PRIMARY))
                if m.ablesen
                else None
            )
        ablese_box.visible = m.ablesen
        nur_kurven()

    def naechster(zeiten: Sequence[float], x: float) -> int:
        """Index der Zeit, die ``x`` am nächsten liegt (``zeiten`` aufsteigend)."""
        i = bisect_left(zeiten, x)
        if i <= 0:
            return 0
        if i >= len(zeiten):
            return len(zeiten) - 1
        return i if zeiten[i] - x < x - zeiten[i - 1] else i - 1

    def schlag_bei(x: float) -> float:
        """Der korrigierte Schlag, der ``x`` am nächsten liegt — dort steht der Strich."""
        zeiten = zeiten_korr()
        if not zeiten:
            return x
        return float(zeiten[naechster(zeiten, x)])

    def strich_setzen(x: float, *, zeichnen: bool = True) -> None:
        m.strich = schlag_bei(min(max(x, 0.0), dauer))
        if zeichnen:
            nur_kurven()

    def strich_schritt(richtung: int) -> None:
        """Ein Schlag vor oder zurück; die Kurve rückt mit, wenn der Strich hinausläuft."""
        zeiten = zeiten_korr()
        jetzt = m.strich
        if not zeiten or jetzt is None:
            return
        i = naechster(zeiten, jetzt)
        m.strich = float(zeiten[min(max(i + richtung, 0), len(zeiten) - 1)])
        x_von, x_bis = sichtbar()
        if not x_von <= m.strich <= x_bis:
            zentrieren(m.strich)
        nur_kurven()

    def ablesen_zeichnen() -> None:
        """Die Werte am Strich — hochkant unter der Kurve, im Vollbild über ihr."""
        x = m.strich
        if x is None:
            return
        korr = z.korrigiert()
        zeiten = zeiten_korr()
        werte: list[Ablesewert] = []
        # Nur Puls: kein Intervall, das sich ablesen ließe — nur „HF Gerät“ (Ben, 17.10.)
        if zeiten and not z.nur_puls:
            i = naechster(zeiten, x)
            rr = korr.rr_ms[i]
            zusatz = " (interpoliert)" if korr.flag[i] != "orig" else ""
            werte += intervall_werte(float(rr), zusatz, verity=verity)
        roh = min(z.roh_punkte, key=lambda p: abs(p[0] - x), default=None)
        if roh is not None and abs(roh[0] - x) < 3 and not z.nur_puls:
            werte.append((ft.Colors.OUTLINE, "roh", zahl(roh[1]), "ms"))
        werte += geraet_wert(hf_geraet(), x)
        werte += kennzahl_werte(m.gesehen if m.vollbild else analyse.gesehen, x)
        in_abschnitten = [a.name for a in eigene if a.von_s <= x <= a.bis_s]
        uhr = zeitbezug.uhr(zeitbezug.anker(x))
        kopfzeile = f"{_uhr(x)}" + (f" · {uhr} Uhr" if uhr else "")
        ablese_box.content = ablese_karte(
            kopfzeile,
            " · ".join(in_abschnitten),
            werte,
            schritt=strich_schritt,
            schliessen=ablesen_umschalten,
            schwebend=m.vollbild,
        )
        if m.vollbild:
            ablese_seite(ablese_box, x, *sichtbar(), m.rechts)

    # -- Abschnitte (Werte je Teil der Messung) ---------------------------------

    abschnitte_box = ft.Column(spacing=2)
    abschnitt_titel = ft.Text("ABSCHNITTE", size=11, weight=ft.FontWeight.BOLD, opacity=0.6)

    def notiz_punkte() -> list[tuple[float, str]]:
        punkte = []
        for e in rec.ereignisse:
            x = zeitbezug.x(e)
            if x is not None:
                punkte.append((x, str(e.get("text") or "Notiz")))
        return sorted(punkte)

    def grenzen() -> tuple[float, float]:
        return z.ausschnitt if z.ausschnitt is not None else (0.0, dauer)

    def ausserhalb_des_zuschnitts(a: Abschnitt) -> bool:
        """Liegt der Abschnitt ganz vor oder hinter dem Zuschnitt?"""
        von, bis = grenzen()
        ende = a.bis_s if a.bis_s is not None else dauer
        return ende <= von or a.von_s >= bis

    def werte_von(a: Abschnitt) -> dict[str, Any]:
        """Die Werte auf dem Rechenbereich — mit Kopf und Endteil (Ben, 27.10.2026: „Die
        Rechnungen nehmen Kopf und Ende mit. Keine 3 separaten Bereiche“)."""
        von, bis = a.rechenbereich(*grenzen())
        korr = z.korrigiert()
        pnn_ms = state.ansicht().pnn_ms
        modus = atem_modus()
        return z.merken(
            f"abschnitt:{a.id}:{von:.3f}:{bis:.3f}:{pnn_ms:g}:{modus}:{int(einst.frequenz)}",
            lambda: abschnitt_werte(
                korr,
                korr_zeiten(korr, z.achse),
                von,
                bis,
                pnn_ms=pnn_ms,
                frequenz=einst.frequenz,
                atem_modus=modus,
            ),
        )

    def abschnitt_teile(a: Abschnitt) -> list[str]:
        """„Ø HF 72", „RMSSD 35" … — die Werte eines Abschnitts in Kurzform."""
        if ausserhalb_des_zuschnitts(a):
            # Der Rechenbereich würde auf den Rand des Zuschnitts geklemmt (mindestens 10 s):
            # Werte eines fremden Bereichs unter dem Namen dieses Abschnitts (H73)
            return ["außerhalb des Zuschnitts"]
        w = werte_von(a)
        von, bis = a.rechenbereich(*grenzen())
        teile = [f"Ø HF {zahl(w['mean_bpm'])}", f"RMSSD {zahl(w['rmssd'])}"]
        teile.append(f"SDNN {zahl(w['sdnn'])}")
        if w["atem"] is not None:
            teile.append(f"Atem {zahl(w['atem'], 1)}/min")
        if w["lf_hf"] is not None:
            teile.append(f"LF/HF {zahl(w['lf_hf'], 2)}")
        elif einst.frequenz and w["dauer_s"] < 120:
            teile.append("LF/HF ab 2 min")  # zu kurz: sagen, nicht verstecken (Ben, 27.10.)
        if einst.frequenz and atem_hinweis_bereich(von, bis, w["atem"]):
            teile.append(aa.LF_HINWEIS_KURZ)  # der Hinweis gilt je Bereich (Plan §7.1)
        return teile

    def abschnitt_zeile(a: Abschnitt) -> ft.Control:
        teile = abschnitt_teile(a)
        return ft.Container(
            on_click=lambda: abschnitt_bearbeiten(a),
            border_radius=8,
            padding=ft.Padding.only(left=0, right=0, top=2, bottom=2),
            bgcolor=(
                ft.Colors.with_opacity(0.08, a.farbe)
                if m.abschnitt is not None and m.abschnitt.id == a.id
                else None
            ),
            content=ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(width=4, height=36, border_radius=2, bgcolor=a.farbe),
                    ft.Column(
                        spacing=0,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text(a.name, size=13, weight=ft.FontWeight.W_600, max_lines=1),
                            ft.Text(
                                f"{_uhr(a.von_s)}–{_uhr(a.bis_s)} ({_uhr(a.dauer_s)})  ·  "
                                + "  ·  ".join([*([r] if (r := raender_text(a)) else []), *teile]),
                                size=12,
                                opacity=0.75,
                            ),
                        ],
                    ),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        icon_size=18,
                        tooltip="Abschnitt löschen",
                        on_click=lambda: abschnitt_loeschen(a),  # fragt erst (Ben, 21.10.)
                    ),
                ],
            ),
        )

    def abschnitte_zeichnen() -> None:
        if eigene:
            abschnitte_box.controls = [
                abschnitt_zeile(a) for a in sorted(eigene, key=lambda a: a.von_s)
            ]
        else:
            abschnitte_box.controls = [hinweis("Noch keine Abschnitte.")]  # wie: hinter dem „i“
        # Die Liste rollt ab der eingestellten Zeilenzahl, wie die Notizen (Ben, 27.10.2026)
        liste_rollen(abschnitte_box, len(eigene), state.hrv_einstellungen().notizen_zeilen)
        abschnitt_titel.value = f"ABSCHNITTE · {len(eigene)}" if eigene else "ABSCHNITTE"
        chips_zeichnen()
        if (atem_karte := atem_stand.get("zeichnen")) is not None:
            atem_karte()  # die Karte „Atmung“ je Abschnitt zieht mit

    def zusatz_sichern() -> None:
        """Crop und Abschnitte ins Sidecar — ein Thread schreibt den Stand von jetzt (H39)."""
        ausschnitt, liste = z.ausschnitt, [replace(a) for a in eigene]

        async def schreiben() -> None:
            try:
                async with sperre:
                    await asyncio.to_thread(zusatz_speichern, pfad, ausschnitt, liste, nach_datei)
            except (OSError, SidecarFehler) as fehler:
                page.show_dialog(ft.SnackBar(ft.Text(f"Nicht gespeichert: {fehler}")))

        page.run_task(schreiben)

    def stuecke_jetzt() -> list[ablauf_abschnitte.Stueck]:
        """Die Abschnitte, wie die Notizen sie jetzt ergeben (`core.ablauf_abschnitte`)."""
        return ablauf_abschnitte.stuecke(rec.ereignisse, zeitbezug.x, dauer)

    def stueck_zu(a: Abschnitt) -> ablauf_abschnitte.Stueck | None:
        return ablauf_abschnitte.stueck_von(stuecke_jetzt(), a.id)

    def eigener(a: Abschnitt) -> bool:
        """Ein eigener Abschnitt der Person (sein Paar Grenz-Notizen) — oder ein neuer."""
        st = stueck_zu(a)
        return st is None or st.eigen

    def neu_anlegen(name: str, von: float, bis: float, kopf_s: float, endteil_s: float) -> None:
        """Ein neuer eigener Abschnitt: sein Paar Grenz-Notizen (`core.abschnitte`)."""
        a = Abschnitt(name, von, bis, kopf_s=kopf_s, endteil_s=endteil_s)
        liste = eigene_abschnitte.notizen_aktualisieren(rec.ereignisse, a, zeitbezug)
        notizen_speichern(sortiert(liste, rec.beats))
        notizfeld.auffrischen()

    def stueck_speichern(st: ablauf_abschnitte.Stueck, e: Ergebnis) -> None:
        """Ein bestehender Abschnitt: Seine Notizen rücken, heißen neu, tragen Kopf und
        Endteil — die Abschnitte folgen ihnen (Ben, 1.12.2026, §9)."""
        a = st.abschnitt
        name = e.name or a.name
        bis = e.bis if e.bis is not None else a.bis_s
        if st.eigen:
            neu = Abschnitt(name, e.von, bis, id=a.id, kopf_s=e.kopf_s, endteil_s=e.endteil_s)
            liste = eigene_abschnitte.notizen_aktualisieren(rec.ereignisse, neu, zeitbezug)
        else:
            liste = ablauf_abschnitte.verschieben(rec.ereignisse, st, e.von, bis, zeitbezug)
            liste = ablauf_abschnitte.raender_setzen(liste, st, e.kopf_s, e.endteil_s)
            if name != a.name:
                liste = ablauf_abschnitte.umbenennen(liste, st, name, zeitbezug)
        notizen_speichern(sortiert(liste, rec.beats))
        notizfeld.auffrischen()

    def ohne(a: Abschnitt) -> list[dict] | None:
        """Die Notizen ohne den Abschnitt (`core.ablauf_abschnitte.entfernen`)."""
        st = stueck_zu(a)
        return None if st is None else ablauf_abschnitte.entfernen(rec.ereignisse, st)

    def abschnitt_loeschen(a: Abschnitt) -> None:
        """Erst fragen (Ben, 21.10.2026), dann löschen — „Rückgängig“ holt ihn zurück. Die
        Rückfrage nennt die Notizen, die mitgehen (Ben, 19.11.2026)."""
        st = stueck_zu(a)
        if st is None:
            return
        texte = [
            f"„{str(rec.ereignisse[i].get('text') or '').strip()}“"
            for i in ablauf_abschnitte.geht_mit(rec.ereignisse, st)
        ]
        if eigener(a):
            mit = ", mit seinen Grenz-Notizen"
        elif texte:
            mit = (
                f", mit der Notiz {texte[0]}"
                if len(texte) == 1
                else f", mit den Notizen {' und '.join(texte)}"
            )
        else:
            mit = ""
        page.show_dialog(
            loeschen_rueckfrage(
                "Abschnitt löschen?",
                f"„{a.name}“ ({_uhr(a.von_s)}–{_uhr(a.bis_s)}) wird gelöscht{mit}. Die Messung "
                "selbst bleibt unverändert.",
                lambda: abschnitt_entfernen(a),
            )
        )

    def notizen_zurueck(notizen_vorher: list[dict]) -> Callable[[], None]:
        def zurueck() -> None:
            notizen_speichern(notizen_vorher)
            notizfeld.auffrischen()
            zeichnen()

        return zurueck

    def abschnitt_entfernen(a: Abschnitt) -> None:
        nachher = ohne(a)
        if nachher is None:
            return
        name = a.name  # das Objekt kann danach einen anderen tragen (Kennung je Stelle)
        notizen_vorher = list(rec.ereignisse)
        if m.abschnitt is not None and m.abschnitt.id == a.id:
            editor_schliessen(zeichnen_=False)
        notizen_speichern(sortiert(nachher, rec.beats))  # die Notizen gehen mit
        notizfeld.auffrischen()
        zeichnen()
        page.show_dialog(meldung(f"„{name}“ gelöscht", notizen_zurueck(notizen_vorher)))

    def alle_loeschen() -> None:
        if not eigene:
            return
        n = len(eigene)
        page.show_dialog(
            loeschen_rueckfrage(
                "Alle Abschnitte löschen?",
                ("Der Abschnitt wird" if n == 1 else f"Alle {n} Abschnitte werden")
                + " gelöscht, mit den Notizen auf ihren Grenzen. Die Messung selbst bleibt "
                "unverändert.",
                alle_entfernen,
                knopf="Alle löschen",
            )
        )

    def alle_entfernen() -> None:
        if not eigene:
            return
        n = len(eigene)
        notizen_vorher = list(rec.ereignisse)
        editor_schliessen(zeichnen_=False)
        liste = list(rec.ereignisse)
        for _ in range(500):  # jedes Löschen nimmt einen; eine Notiz der Uhr kann bleiben
            st = next(iter(ablauf_abschnitte.stuecke(liste, zeitbezug.x, dauer)), None)
            if st is None:
                break
            liste = ablauf_abschnitte.entfernen(liste, st)
        notizen_speichern(sortiert(liste, rec.beats))
        notizfeld.auffrischen()
        zeichnen()
        page.show_dialog(
            meldung(
                "1 Abschnitt gelöscht" if n == 1 else f"{n} Abschnitte gelöscht",
                notizen_zurueck(notizen_vorher),
            )
        )

    def abschnitt_menue() -> ft.Control:
        """⋮ neben „+ Abschnitt": aus Notizen anlegen, alle löschen (hochkant und im Vollbild)."""
        return ft.PopupMenuButton(
            icon=ft.Icons.MORE_VERT,
            tooltip="Mehr",
            items=[
                ft.PopupMenuItem(
                    content="Aus Notizen …",
                    icon=ft.Icons.NOTES,
                    on_click=lambda: aus_notizen_oeffnen(),
                ),
                ft.PopupMenuItem(
                    content="Alle löschen",
                    icon=ft.Icons.DELETE_SWEEP_OUTLINED,
                    on_click=lambda: alle_loeschen(),
                ),
            ],
        )

    def aus_notizen_oeffnen() -> None:
        """Notizen zu Abschnittsgrenzen machen — welche, entscheidet man selbst. Sie werden
        eine Kette (Marke ``person/kette``, `core.ablauf_abschnitte`): Die Abschnitte ergeben
        sich aus ihnen wie alle anderen (Ben, 1.12.2026, §9). Notizen, die schon etwas
        bedeuten (Übung, Timer, eigene Abschnitte, Leistungen), stehen nicht zur Wahl."""
        lo, hi = grenzen()
        stellen = [
            (x, str(e.get("text") or "Notiz"), i)
            for i, e in enumerate(rec.ereignisse)
            if not e.get("marke") and (x := zeitbezug.x(e)) is not None and lo <= x <= hi
        ]
        stellen.sort()
        notizen = [(x, t) for x, t, _ in stellen]
        if not notizen:
            page.show_dialog(ft.SnackBar(ft.Text("Keine freien Notizen in der Messung.")))
            return
        haken = [ft.Checkbox(value=True) for _ in notizen]
        vorschau = ft.Text(size=13, weight=ft.FontWeight.W_600)

        def mit_haken() -> list[dict]:
            liste = [dict(e) for e in rec.ereignisse]
            for (_x, _t, i), h in zip(stellen, haken, strict=True):
                if h.value:
                    liste[i]["marke"] = dict(ablauf_abschnitte.KETTE_MARKE)
            return liste

        def vorschau_zeichnen() -> None:
            n = sum(
                1
                for st in ablauf_abschnitte.stuecke(mit_haken(), zeitbezug.x, dauer)
                if st.spur == ablauf_abschnitte.SPUR_KETTE
            )
            vorschau.value = f"Ergibt {n} {'Abschnitt' if n == 1 else 'Abschnitte'}"

        def umgeschaltet() -> None:
            vorschau_zeichnen()
            vorschau.update()

        def alle(an: bool) -> None:
            for h in haken:
                h.value = an
            vorschau_zeichnen()
            page.update()

        blatt: ft.BottomSheet

        def anlegen() -> None:
            notizen_speichern(mit_haken())
            notizfeld.auffrischen()
            schliessen(blatt)  # nicht `pop_dialog`: eine Fehler-SnackBar läge sonst oben (N18)
            zeichnen()

        for h in haken:
            h.on_change = lambda _: umgeschaltet()
        vorschau_zeichnen()
        zeilen = [
            ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    h,
                    ft.Text(_uhr(x), size=12, opacity=0.7, width=44),
                    ft.Text(t, size=13, expand=True, max_lines=2),
                ],
            )
            for (x, t), h in zip(notizen, haken, strict=True)
        ]
        blatt = ft.BottomSheet(
            show_drag_handle=True,
            scrollable=True,
            content=ft.Container(
                padding=ft.Padding.only(left=16, right=16, bottom=16),
                content=ft.Column(
                    tight=True,
                    spacing=8,
                    controls=[
                        ft.Text("Abschnitte aus Notizen", size=18, weight=ft.FontWeight.W_600),
                        ft.Text(
                            "Jede gewählte Notiz beginnt einen Abschnitt, benannt nach "
                            "ihr; er reicht bis zur nächsten gewählten. „Timer fertig“ "
                            "beendet nur. Notizen, die mitten in einer Übung stehen, "
                            "einfach abwählen.",
                            size=12,
                            opacity=0.7,
                        ),
                        ft.Row(
                            controls=[
                                ft.TextButton("Alle", on_click=lambda: alle(True)),
                                ft.TextButton("Keine", on_click=lambda: alle(False)),
                            ]
                        ),
                        *zeilen,
                        vorschau,
                        ft.Row(
                            alignment=ft.MainAxisAlignment.END,
                            controls=[
                                ft.TextButton("Abbrechen", on_click=lambda: schliessen(blatt)),
                                ft.FilledButton("Anlegen", icon=ft.Icons.ADD, on_click=anlegen),
                            ],
                        ),
                    ],
                ),
            ),
        )
        page.show_dialog(blatt)

    # -- Bereich wählen: Zuschneiden und Abschnitte ----------------------------------

    def editor_oeffnen(art: str, von: float, bis: float, abschnitt: Abschnitt | None) -> None:
        lo, hi = (0.0, dauer) if art == CROP else grenzen()
        farbe = (
            abschnitt.farbe
            if abschnitt is not None
            else (
                ft.Colors.PRIMARY
                if art == CROP
                else ABSCHNITT_FARBEN[len(eigene) % len(ABSCHNITT_FARBEN)]
            )
        )
        if m.ablesen:
            ablesen_umschalten()
        m.art, m.abschnitt = art, abschnitt
        if art == ABSCHNITT:
            abschnitt_editor_oeffnen(von, bis, abschnitt, farbe, lo, hi)
            return
        m.editor = BereichEditor(
            von=von,
            bis=bis,
            anfang=lo,
            ende=hi,
            notizen=notiz_punkte,
            geaendert=lambda: nur_kurven(mit_analyse=False),
            zeigen=zentrieren_und_zeichnen,
            breite=lambda: fenster.breite_s,
            farbe=farbe,
            schattieren=art == CROP,
        )
        name = ft.TextField(
            label="Name",
            value=abschnitt.name if abschnitt is not None else name_vorschlag(von),
            dense=True,
            capitalization=ft.TextCapitalization.SENTENCES,
        )
        m.name_feld = name if art == ABSCHNITT else None
        m.raender = (abschnitt.kopf_s, abschnitt.endteil_s) if abschnitt is not None else (0.0, 0.0)

        def rechen_text() -> str:
            e = m.editor
            if e is None:
                return ""
            probe = Abschnitt("", e.von, e.bis, kopf_s=m.raender[0], endteil_s=m.raender[1])
            von, bis = probe.rechenbereich(*grenzen())
            return f"{_uhr(von)}–{_uhr(bis)} · {_uhr(bis - von)}"

        def kopf_setzen(s: float) -> None:
            m.raender = (s, m.raender[1])
            nur_kurven(mit_analyse=False)

        def endteil_setzen(s: float) -> None:
            m.raender = (m.raender[0], s)
            nur_kurven(mit_analyse=False)

        # Kopf und Endteil erst auf Knopfdruck (Ben, 27.10.2026) — gesetzt: gleich sichtbar
        rand_box = ft.Container(
            visible=any(m.raender),
            content=rand_zeile(
                page,
                kopf=lambda: m.raender[0],
                endteil=lambda: m.raender[1],
                kopf_setzen=kopf_setzen,
                endteil_setzen=endteil_setzen,
                bereich_text=rechen_text,
            ),
        )

        def rand_umschalten() -> None:
            rand_box.visible = not rand_box.visible
            with contextlib.suppress(Exception):
                rand_box.update()

        if art == CROP:
            ueberschrift = "Zuschneiden"
            erklaerung = (
                "Anfang oder Ende wählen, dann in die Kurve tippen oder ziehen. Grau zählt "
                "nicht — für keine Kennzahl. Die Rohdatei bleibt unverändert; praxis_gui "
                "zeigt den Zuschnitt ebenso."
            )
            knoepfe: list[ft.Control] = [
                ft.TextButton("Ganze Messung", on_click=lambda: crop_setzen(None)),
                ft.TextButton("Abbrechen", on_click=lambda: editor_schliessen()),
                ft.FilledButton("Übernehmen", icon=ft.Icons.CHECK, on_click=crop_uebernehmen),
            ]
        else:
            ueberschrift = "Abschnitt" if abschnitt is not None else "Neuer Abschnitt"
            erklaerung = (
                "Anfang oder Ende wählen, dann in die Kurve tippen oder ziehen — Notizen "
                "ziehen die Grenze an, die Stecknadel setzt sie genau auf eine."
            )
            knoepfe = [
                ft.TextButton(
                    "Kopf · Endteil",
                    icon=ft.Icons.SWAP_HORIZ,
                    tooltip="Rechenbereich über die Grenzen hinaus (+) oder innerhalb (−)",
                    on_click=lambda: rand_umschalten(),
                ),
                *(
                    [
                        ft.TextButton(
                            "Löschen",
                            icon=ft.Icons.DELETE_OUTLINE,
                            on_click=lambda: abschnitt_loeschen(abschnitt),
                        )
                    ]
                    if abschnitt is not None
                    else []
                ),
                ft.TextButton("Abbrechen", on_click=lambda: editor_schliessen()),
                ft.FilledButton("Speichern", icon=ft.Icons.CHECK, on_click=abschnitt_sichern),
            ]
        editor_box.content = ft.Container(
            border_radius=10,
            padding=ft.Padding.only(left=10, right=4, top=4, bottom=8),
            border=ft.Border.all(1, ft.Colors.with_opacity(0.4, farbe)),
            content=ft.Column(
                spacing=8,
                tight=True,
                controls=[
                    ft.Row(
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(
                                ueberschrift.upper(),
                                size=11,
                                weight=ft.FontWeight.BOLD,
                                opacity=0.7,
                                expand=True,
                            ),
                            ft.IconButton(
                                ft.Icons.CLOSE,
                                icon_size=18,
                                tooltip="Schließen",
                                on_click=lambda: editor_schliessen(),
                            ),
                        ],
                    ),
                    *([name] if art == ABSCHNITT else []),
                    m.editor.control,
                    *([rand_box] if art == ABSCHNITT else []),
                    ft.Text(erklaerung, size=12, opacity=0.65),
                    ft.Row(
                        spacing=4,
                        wrap=True,
                        alignment=ft.MainAxisAlignment.END,
                        controls=knoepfe,
                    ),
                ],
            ),
        )
        editor_box.visible = True
        zeichnen()

    def abschnitt_editor_oeffnen(
        von: float, bis: float, abschnitt: Abschnitt | None, farbe: str, lo: float, hi: float
    ) -> None:
        """Der Abschnitts-Editor (P237) — derselbe wie live, für jeden Abschnitt: Seine
        Notizen rücken, heißen neu, tragen Kopf und Endteil (`core.ablauf_abschnitte`)."""
        st = stueck_zu(abschnitt) if abschnitt is not None else None
        ablauf = st is not None and not st.eigen
        rahmen = MessAbschnittEditor(
            page,
            name=abschnitt.name if abschnitt is not None else name_vorschlag(von),
            von=von,
            bis=bis,
            anfang=lo,
            ende=hi,
            notizen=notiz_punkte,
            geaendert=lambda: nur_kurven(mit_analyse=False),
            zeigen=zentrieren_und_zeichnen,
            breite=lambda: fenster.breite_s,
            sichern=abschnitt_gesichert,
            schliessen_=lambda: editor_schliessen(),
            loeschen=(lambda: abschnitt_loeschen(abschnitt)) if abschnitt is not None else None,
            farbe=farbe,
            zeitbezug=zeitbezug,
            live=False,
            fest_anfang=ablauf and st is not None and st.start is None,
            fest_ende=ablauf and st is not None and st.ende is None,
            kopf_s=abschnitt.kopf_s if abschnitt is not None else 0.0,
            endteil_s=abschnitt.endteil_s if abschnitt is not None else 0.0,
            neu=abschnitt is None,
            umbenennbar=st is None or st.umbenennbar,
            herkunft=HERKUNFT.get(st.spur, "") if ablauf and st is not None else "",
            namen=lambda wert: namenwahl(state, wert=wert),
        )
        m.rahmen, m.editor, m.name_feld = rahmen, rahmen.editor, rahmen.name_feld
        m.raender = rahmen.raender
        editor_box.content = rahmen.control
        editor_box.visible = True
        zeichnen()

    def abschnitt_gesichert(e: Ergebnis) -> None:
        """„Speichern“ im Abschnitts-Editor: neu → ein eigener Abschnitt, sonst rücken die
        Notizen des bestehenden."""
        a = m.abschnitt
        st = stueck_zu(a) if a is not None else None
        editor_schliessen(zeichnen_=False)
        if a is None or st is None:
            name = e.name or f"Abschnitt {len(eigene) + 1}"
            neu_anlegen(name, e.von, e.bis if e.bis is not None else e.von, e.kopf_s, e.endteil_s)
            name_merken(state, name)
        else:
            stueck_speichern(st, e)
            if st.eigen:  # die Namen eines Ablaufs (Timer, Übung) kommen nicht dazu
                name_merken(state, e.name or a.name)
        zeichnen()

    def name_vorschlag(von: float) -> str:
        """Die Notiz an der Anfangsgrenze, sonst „Abschnitt n"."""
        notiz = next((t for x, t in notiz_punkte() if abs(x - von) < 0.5), "")
        return abschnittsname(notiz) if notiz else f"Abschnitt {len(eigene) + 1}"

    def editor_schliessen(*, zeichnen_: bool = True) -> None:
        m.editor, m.art, m.abschnitt, m.name_feld, m.rahmen = None, "", None, None, None
        editor_box.visible = False
        editor_box.content = None
        if zeichnen_:
            zeichnen()

    def crop_oeffnen() -> None:
        """Zuschneiden in der Rohkurve — zeigt dafür die ganze Messung."""
        lo, hi = z.ausschnitt or (0.0, dauer)
        breite_setzen(0, zeichnen_=False)  # „Alles": beide Grenzen im Blick; der Editor zeichnet
        editor_oeffnen(CROP, lo, hi, None)

    def crop_setzen(neu: tuple[float, float] | None) -> None:
        z.ausschnitt = neu
        zusatz_sichern()
        editor_schliessen(zeichnen_=False)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(
                    "Zugeschnitten — Kennzahlen nur aus diesem Bereich, die Rohdatei bleibt."
                    if neu
                    else "Wieder die ganze Messung."
                )
            )
        )
        zeichnen()

    def crop_uebernehmen() -> None:
        e = m.editor
        if e is None:
            return
        ganz = e.von <= 0.5 and e.bis >= dauer - 0.5
        if not ganz and e.bis - e.von < 10:
            # Zu kurz: ablehnen, statt einen bestehenden Zuschnitt aufzuheben (H97)
            page.show_dialog(
                ft.SnackBar(ft.Text("Der Bereich ist kürzer als 10 s — nichts geändert."))
            )
            return
        crop_setzen(None if ganz else (e.von, e.bis))

    def abschnitt_neu() -> None:
        """Neuer Abschnitt: der sichtbare Bereich, Grenzen rasten an nahen Notizen ein."""
        x_von, x_bis = sichtbar()
        lo, hi = grenzen()
        punkte = [x for x, _ in notiz_punkte()]
        rand = 0.1 * (x_bis - x_von)
        toleranz = max(2.0, 0.05 * (x_bis - x_von))
        von = max(einrasten(x_von + rand, punkte, toleranz), lo)
        bis = min(einrasten(x_bis - rand, punkte, toleranz), hi)
        if bis - von < 5:
            page.show_dialog(ft.SnackBar(ft.Text("Der sichtbare Bereich ist zu kurz.")))
            return
        editor_oeffnen(ABSCHNITT, von, bis, None)

    def abschnitt_bearbeiten(a: Abschnitt) -> None:
        breite_setzen(max(a.dauer_s * 1.4, 30.0), (a.von_s + a.bis_s) / 2)
        editor_oeffnen(ABSCHNITT, a.von_s, a.bis_s, a)

    def abschnitt_sichern() -> None:
        """„Speichern“ des offenen Abschnitts-Editors (auch Zurück, H34)."""
        if m.rahmen is not None:
            m.rahmen.speichern()

    def licht_zeichnen() -> None:
        """Die Zeile „Kennzahlen im Licht der Atmung“ (`core.atem_auswertung.licht_text`):
        die Rate, die für die Messung gilt (Regel F6, mit Quelle), Ein:Aus aus dem Beiwerk und
        das Protokollfeld — ohne beides bleibt sie weg."""
        k = atem_stand["kennzahlen"]
        protokoll = atem_protokoll.text(
            atem_protokoll.feld_lesen(rec.extra), uebung_name(rec.extra)
        )
        if k is None and not protokoll:
            licht_text.visible = False
            return
        rate = messungs_rate()
        licht_text.value = aa.licht_text(rate, k.ein_aus if k is not None else None, protokoll)
        licht_text.visible = bool(licht_text.value)

    def zeichnen(aktualisieren: bool = True) -> None:
        kopf()
        abschnitte_zeichnen()
        kacheln_box.content = anzeige(kachel_werte(), einst.darstellung)
        licht_zeichnen()
        analyse.aufbauen()
        kurven()
        ketten_box.controls = [ketten_zeile(i, k) for i, k in enumerate(z.ketten)] or [
            ft.Text("Keine Auffälligkeiten gefunden.", opacity=0.7)
        ]
        speichern_knopf.disabled = not z.geaendert(gespeicherte_regeln)
        zurueck_pruefen()
        if gebaut:  # nach dem ersten Aufbau: Abschnitte oder Korrektur geändert
            hf_sicht.auffrischen()
        if aktualisieren:
            page.update()

    def kann_zurueck() -> bool:
        """Nichts Ungespeichertes: keine geänderte Korrektur, kein offener Editor (H34)."""
        return not ungespeichert_geaendert() and m.editor is None

    def zurueck_pruefen() -> None:
        """Ungespeicherte Korrektur oder offener Editor: Zurück speichert erst
        (`zurueck_im_vollbild`)."""
        if gebaut and not m.vollbild:
            gebaut[0].can_pop = kann_zurueck()

    def nur_kurven(mit_analyse: bool = True) -> None:
        kurven(mit_analyse)
        page.update()

    def wisch_zeichnen(mit_analyse: bool = True) -> None:
        """Beim Wischen und Ziehen: nur Rohkurve und Analyse aktualisieren, nicht die Seite.

        Wird das Band gezogen, ändert sich an der Analyse nichts — sie rechnet
        erst nach dem Loslassen. Im Vollbild gibt es keine Analyse, dafür
        wandern Etikett und Ablesewerte mit.
        """
        mit_analyse = mit_analyse and aw.griff is None and not m.vollbild
        kurven(mit_analyse)
        geaendert: list[ft.Control] = [rr_box]
        if m.vollbild:
            geaendert += [etikett_box, ablese_box]
        elif mit_analyse:
            geaendert.append(analyse.control)
            if ablese_box.visible:
                geaendert.append(ablese_box)
        for c in geaendert:
            with contextlib.suppress(Exception):
                c.update()

    # -- Zeitfenster -------------------------------------------------------------
    # Die Achse ist entweder die ganze Messung oder an einen Abschnitt gebunden (Plan F):
    # dann beginnt sie bei seinem Anfang (mit Rand), endet an seinem Ende, und die
    # Beschriftung zählt ab Abschnittsbeginn.

    def achse_anfang() -> float:
        return max(m.bindung.von_s - RAND_S, 0.0) if m.bindung is not None else 0.0

    def achse_ende() -> float:
        return min(m.bindung.bis_s + RAND_S, dauer) if m.bindung is not None else dauer

    def sichtbar() -> tuple[float, float]:
        return fenster.bereich(achse_ende(), achse_anfang())

    def achse_text(sekunden: float) -> str:
        if m.bindung is None:
            return _uhr(sekunden) if sekunden >= 60 else f"{int(sekunden)}s"
        rel = sekunden - m.bindung.von_s
        text = _uhr(abs(rel)) if abs(rel) >= 60 else f"{int(abs(rel))}s"
        return f"-{text}" if rel < 0 else text

    def zeitachse(x_von: float, x_bis: float) -> tuple[Callable[[float], str], float]:
        """Beschriftung der Zeitachse: Uhrzeit, wenn eingestellt — sonst die Dauer, bei
        gebundener Achse ab dem Abschnitt (`achse_text`)."""
        x_text, x_null = achse(rec.start_utc, x_von, x_bis, uhrzeit=einst.achse_uhrzeit)
        return x_text or achse_text, x_null

    def breite_setzen(
        breite_s: float, mitte: float | None = None, *, zeichnen_: bool = True
    ) -> None:
        """Die Breite ändern: um ``mitte`` zentriert (Lupe, Editor), sonst bleibt der
        **linke Rand** stehen (Ben, 26.10.2026); ``breite_s <= 0`` ist die ganze Achse."""
        neu = breite_s if breite_s > 0 else (dauer or 1.0)
        if mitte is None and m.editor is not None:
            mitte = m.editor.grenze  # im Editor zoomt man auf die gewählte Grenze
        if mitte is not None:
            fenster.breite_s, fenster.ende_s = neu, None
            fenster.verschieben(mitte + neu / 2 - achse_ende(), achse_ende(), achse_anfang())
        elif breite_s <= 0:
            fenster.breite_s, fenster.ende_s = neu, None
        else:
            fenster.breite_links(neu, achse_ende(), achse_anfang(), folgen=False)
        breiten_zeigen()
        if zeichnen_:
            nur_kurven()

    def breiten_zeigen() -> None:
        """Die Breitenknöpfe nach dem Fenster — keiner, wenn die Breite zu keinem passt."""
        for wahl in (breite_wahl, breite_wahl_voll):
            wahl.selected = breiten_auswahl(fenster.breite_s, einst.breiten())

    def zentrieren(x: float) -> None:
        """Die Kurve auf eine Zeit rücken (Notiz antippen); bei „Alles" bleibt sie."""
        fenster.ende_s = None
        fenster.verschieben(x + fenster.breite_s / 2 - achse_ende(), achse_ende(), achse_anfang())

    def zoom_auf(von: float, bis: float, *, zeichnen_: bool = True) -> None:
        """Auf einen Ausschnitt zoomen (ein Eintrag, Plan E): das Fenster ist der Ausschnitt,
        das Analysefenster ein Band darauf — die Aufnahme bleibt ein Stück."""
        m.bindung = None
        lo, hi = grenzen()
        von, bis = max(von, lo), min(bis, hi) if hi > lo else bis
        if bis <= von:
            bis = von + 10.0
        fenster.breite_s = bis - von
        fenster.ende_s = None if bis >= dauer - 0.5 else bis
        breiten_zeigen()
        aw.art = AW_BAND
        aw.laenge_s = max(round(bis - von - 2 * RAND_S), 10)
        aw.von = von + RAND_S
        bindung_zeichnen()
        if zeichnen_:
            nachrechnen_planen()
            nur_kurven()

    def binden(a: Abschnitt | None) -> None:
        """Ein Abschnitt-Chip: die Achse an den Abschnitt binden (Plan F) — oder lösen.

        Der Chip zeigt den **ganzen** Abschnitt (Ben, 21.10.2026: „die Möglichkeit, einen
        Abschnitt als Ganzes zu setzen“), so wie „Ganze Messung“ die ganze Messung; die
        Breitenknöpfe zoomen danach hinein, ‹ › blättern darin. Ein zweiter Tipp auf den
        Chip zeigt ihn wieder ganz.
        """
        m.bindung = a
        if a is not None:
            fenster.breite_s = achse_ende() - achse_anfang()
            fenster.ende_s = None
            aw.art = AW_ABSCHNITT
            aw.abschnitt_id = a.id
        else:
            # „Ganze Messung“ ersetzt den Knopf „Alles“ (Ben, 19.10.2026): das Fenster ist
            # die ganze Messung, die Achse beginnt wieder bei 0
            fenster.breite_s = dauer or 1.0
            fenster.ende_s = None
            if aw.art == AW_ABSCHNITT:
                aw.art = AW_ALLES
        breiten_zeigen()
        bindung_zeichnen()
        chips_zeichnen()
        nachrechnen_planen()
        nur_kurven()

    def blaettern(richtung: int) -> None:
        """‹ ›: um eine Fensterbreite — im gebundenen Abschnitt minutenweise."""
        fenster.verschieben(richtung * fenster.breite_s, achse_ende(), achse_anfang())
        nur_kurven()

    bindung_box = ft.Container(visible=False)
    bindung_voll = ft.Text(size=12, weight=ft.FontWeight.W_600, visible=False)
    chips_box = ft.Row(spacing=6, scroll=ft.ScrollMode.AUTO)
    chips_voll = ft.Row(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)

    def bindung_zeichnen() -> None:
        """Die Zeile über der Kurve: welcher Abschnitt, wo das Fenster darin steht."""
        a = m.bindung
        bindung_box.visible = a is not None
        bindung_voll.visible = a is not None
        if a is None:
            bindung_box.content = None
            bindung_voll.value = ""
        else:
            von, bis = sichtbar()
            lage = f"{achse_text(von)}–{achse_text(bis)} von {_uhr(a.bis_s - a.von_s)}"
            bindung_voll.value = f"{a.name} · {lage}"
            bindung_box.content = ft.Row(
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.IconButton(
                        ft.Icons.CHEVRON_LEFT,
                        tooltip="Eine Fensterbreite zurück",
                        on_click=lambda: blaettern(-1),
                    ),
                    ft.Column(
                        spacing=0,
                        expand=True,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(a.name, size=13, weight=ft.FontWeight.W_700),
                            ft.Text(
                                f"{_uhr(a.von_s)}–{_uhr(a.bis_s)} · Fenster {lage}",
                                size=11,
                                opacity=0.75,
                            ),
                        ],
                    ),
                    ft.IconButton(
                        ft.Icons.CHEVRON_RIGHT,
                        tooltip="Eine Fensterbreite weiter",
                        on_click=lambda: blaettern(1),
                    ),
                ],
            )
        for c in (bindung_box, bindung_voll):
            with contextlib.suppress(Exception):
                c.update()

    def abschnitt_chip(a: Abschnitt | None, *, klein: bool) -> ft.Control:
        gewaehlt = (
            (m.bindung is None) if a is None else (m.bindung is not None and m.bindung.id == a.id)
        )
        text = "Ganze Messung" if a is None else f"{a.name} {_uhr(a.von_s)}"
        inhalt: list[ft.Control] = []
        if a is not None:
            inhalt.append(ft.Container(width=8, height=8, border_radius=4, bgcolor=a.farbe))
        inhalt.append(
            ft.Text(
                text, size=11 if klein else 12, weight=ft.FontWeight.W_700 if gewaehlt else None
            )
        )
        return ft.Container(
            height=30 if klein else 36,
            padding=ft.Padding.symmetric(horizontal=10),
            border_radius=18,
            ink=True,
            bgcolor=ft.Colors.PRIMARY_CONTAINER
            if gewaehlt
            else ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if gewaehlt else None,
            on_click=lambda _=None, a=a: binden(a),
            content=ft.Row(
                tight=True,
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=inhalt,
            ),
        )

    def chips_zeichnen() -> None:
        """Die Abschnitt-Chips (Plan F) — Übungen sind Abschnitte, keine Sonderform."""
        geordnet = sorted(eigene, key=lambda a: a.von_s)
        chips_box.controls = [
            abschnitt_chip(None, klein=False),
            *[abschnitt_chip(a, klein=False) for a in geordnet],
        ]
        chips_voll.controls = [
            abschnitt_chip(None, klein=True),
            *[abschnitt_chip(a, klein=True) for a in geordnet],
        ]
        if m.bindung is not None and all(a.id != m.bindung.id for a in eigene):
            m.bindung = None  # der gebundene Abschnitt ist weg
            bindung_zeichnen()
        for c in (chips_box, chips_voll):
            with contextlib.suppress(Exception):
                c.update()

    # -- Ebenen über der Kurve (Plan D) ------------------------------------------

    ebenen_box = ft.Container()
    ebenen_knoepfe_voll: dict[str, ft.IconButton] = {}

    def ebene_umschalten(name: str) -> None:
        aktiv = list(einst.ebenen)
        if name in aktiv:
            aktiv.remove(name)
        else:
            aktiv = [k for k in EBENEN if k in aktiv or k == name]
        einst.ebenen = aktiv
        gespeichert_ = state.hrv_einstellungen()
        gespeichert_.ebenen = list(aktiv)
        state.hrv_einstellungen_setzen(gespeichert_)
        ebenen_zeichnen()
        nur_kurven()

    def ebenen_zeichnen() -> None:
        farben = {
            EBENE_NOTIZEN: FARBEN["notiz"],
            EBENE_LEISTUNGEN: FARBEN["leistung"],
            EBENE_ABSCHNITTE: ft.Colors.PRIMARY,
            EBENE_ATMUNG: FARBEN["atemfrequenz"],
        }
        chips: list[ft.Control] = []
        for name in EBENEN:
            if name == EBENE_ATMUNG and atem_stand["atem"] is None:
                continue  # die Ebene gibt es nur mit dem Beiwerk
            an = name in einst.ebenen
            chips.append(
                ft.Container(
                    height=32,
                    padding=ft.Padding.symmetric(horizontal=10),
                    border_radius=8,
                    ink=True,
                    bgcolor=ft.Colors.with_opacity(0.25 if an else 0.0, farben[name]),
                    border=None if an else ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                    on_click=lambda _=None, n=name: ebene_umschalten(n),
                    content=ft.Row(
                        tight=True,
                        spacing=5,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.CHECK if an else ft.Icons.ADD, size=14),
                            ft.Text(
                                EBENEN_TEXT[name],
                                size=12,
                                weight=ft.FontWeight.W_600 if an else None,
                            ),
                        ],
                    ),
                )
            )
        ebenen_box.content = ft.Row(spacing=6, wrap=True, controls=chips)
        for name, knopf in ebenen_knoepfe_voll.items():
            markieren(knopf, name in einst.ebenen)
            knopf.visible = name != EBENE_ATMUNG or atem_stand["atem"] is not None
        for c in (ebenen_box, *ebenen_knoepfe_voll.values()):
            with contextlib.suppress(Exception):
                c.update()

    def zentrieren_und_zeichnen(x: float) -> None:
        """Im Editor: die Kurve zur gewählten Grenze rücken, wenn sie am Rand oder draußen liegt.

        Die Rohkurve zeichnet danach der Editor; die Verlaufskurven ziehen hier mit.
        """
        x_von, x_bis = sichtbar()
        if not x_von + 0.1 * (x_bis - x_von) <= x <= x_bis - 0.1 * (x_bis - x_von):
            zentrieren(x)
            if not m.vollbild:
                analyse.zeichnen(*sichtbar())

    # -- Notizen ---------------------------------------------------------------

    def notizen_speichern(liste: list[dict]) -> None:
        """Als Metadaten in die Messdatei — wie praxis_gui; die Messwerte bleiben.

        Die Ansicht übernimmt die Liste sofort (die nächste Änderung baut darauf auf);
        geschrieben wird in einem Thread, ein Vorgang nach dem anderen (`sperre`, H39).

        Getippte Grenzen („Behandlung: Start“ / „… Ende“) bekommen dabei ihre Marke, und
        die Abschnitte folgen den Notizen (Ben, 12.11.2026): verschobene Grenz-Notiz =
        verschobener Abschnitt, neues Paar = neuer Abschnitt (`abschnitte_nachziehen`).
        """
        vorher = eigene_abschnitte.kennungen(rec.ereignisse)
        if not z.nur_puls:
            liste = eigene_abschnitte.marken_aus_text(liste, zeitbezug.x)
        rec.ereignisse = list(liste)
        kopie = [dict(e) for e in liste]
        abschnitte_nachziehen(vorher)

        async def schreiben() -> None:
            try:
                async with sperre:
                    sha1 = await asyncio.to_thread(metadaten_schreiben, pfad, ereignisse=kopie)
            except (OSError, ValueError) as fehler:
                page.show_dialog(ft.SnackBar(ft.Text(f"Notiz nicht gespeichert: {fehler}")))
                return
            state.hrv.sha1_setzen(eintrag.id, sha1)  # Datenbank: im Loop

        page.run_task(schreiben)

    def abschnitte_nachziehen(vorher: list[str]) -> None:
        """Nach einer Notizänderung: die Abschnitte, wie die Notizen sie ergeben (Ben,
        1.12.2026, §9) — am selben Objekt, wo es ihn schon gab (ein offener Editor hält es);
        nur wenn sich etwas bewegt hat, dann Sidecar und Ansicht. ``vorher``: ungenutzt."""
        del vorher
        if z.nur_puls:
            return

        def bild() -> list[tuple[Any, ...]]:
            return [(a.id, a.name, a.von_s, a.bis_s, a.kopf_s, a.endteil_s) for a in eigene]

        alt = bild()
        nach_id = {a.id: a for a in eigene}
        neu: list[Abschnitt] = []
        for b in ablauf_abschnitte.abschnitte(rec.ereignisse, zeitbezug.x, dauer):
            a = nach_id.get(b.id)
            if a is not None:
                a.name, a.von_s, a.bis_s = b.name, b.von_s, b.bis_s
                a.kopf_s, a.endteil_s = b.kopf_s, b.endteil_s
                neu.append(a)
            else:
                neu.append(b)
        eigene[:] = neu
        if bild() == alt:
            return
        if m.abschnitt is not None and all(a.id != m.abschnitt.id for a in eigene):
            editor_schliessen(zeichnen_=False)  # seine Notizen sind weg
        zusatz_sichern()
        if gebaut:
            zeichnen(aktualisieren=False)

    def notizen_offen(offen: bool) -> None:
        state.notizen_offen = offen

    def uebungen_merken(offen: bool, quelle: str | None) -> None:
        state.notiz_uebungen_offen, state.notiz_uebungen_quelle = offen, quelle

    def notizen_hoehe_merken(px: int) -> None:
        """Der Griff unter der Notizliste (A21) — gilt auch live und beim nächsten Mal."""
        aktuell = state.hrv_einstellungen()
        aktuell.notizen_hoehe_px = px
        state.hrv_einstellungen_setzen(aktuell)

    notizfeld = Notizfeld(
        zeitbezug=lambda: zeitbezug,
        ausblenden=_ist_leistung,
        ereignisse=lambda: list(rec.ereignisse),
        speichern=notizen_speichern,
        neu_zeichnen=nur_kurven,
        zeigen=zentrieren,
        mitte=lambda: sum(sichtbar()) / 2,
        offen=state.notizen_offen,
        offen_merken=notizen_offen,
        uebungen=(lambda: uebungsquellen(state)) if einst.notiz_uebungen else None,
        uebungen_offen=state.notiz_uebungen_offen,
        quelle=state.notiz_uebungen_quelle,
        uebungen_merken=uebungen_merken,
        katalog=(lambda: uebungs_katalog(state)) if einst.notiz_uebungen else None,
        breite=lambda: fenster.breite_s,
        zeit_modus=UHR if einst.achse_uhrzeit else DAUER,
        dialog=page.show_dialog,
        zeilen=lambda: state.hrv_einstellungen().notizen_zeilen,
        hoehe=lambda: state.hrv_einstellungen().notizen_hoehe_px,
        hoehe_merken=notizen_hoehe_merken,
    )

    if geladen.nachgetragen_sha1 is not None:  # `_laden` schrieb Grenz-Notizen nach
        state.hrv.sha1_setzen(eintrag.id, geladen.nachgetragen_sha1)

    # -- Analysefenster: wofür Spektrum, Poincaré und DFA gelten --------------------
    # Die ganze Messung (Vorgabe), ein Abschnitt oder ein Band fester Länge. Das Band
    # greift man in der Rohkurve und schiebt es; gerechnet wird nach dem Loslassen,
    # wenn innerhalb der Latenz (Einstellungen → Erweitert) nichts nachkommt.

    aw = _Analysewahl(
        laenge_s=einst.analyse_laenge_s if einst.analyse_laenge_s in ANALYSE_LAENGEN else 300,
        schritt=einst.analyse_schritt if einst.analyse_schritt in ANALYSE_SCHRITTE else "halb",
    )

    def band_sichtbar() -> bool:
        """Das Band gibt es in allen Bereichen (seit 26.10.2026 auch „Zeit“) — nur nicht bei
        einer reinen Pulsmessung, die keine Analyse hat."""
        return aw.art == AW_BAND and not z.nur_puls

    def band_bereich() -> tuple[float, float]:
        lo, hi = grenzen()
        laenge = min(float(aw.laenge_s), hi - lo)
        if aw.von is None:
            aw.von = sum(sichtbar()) / 2 - laenge / 2
        aw.von = min(max(aw.von, lo), hi - laenge)
        return aw.von, aw.von + laenge

    def band_reihen(x_von: float, x_bis: float) -> list[Reihe]:
        """Das Band in der Rohkurve: getönt, mit Kanten."""
        if not band_sichtbar():
            return []
        von, bis = band_bereich()
        if bis < x_von or von > x_bis:
            return []
        kanten = [x for x in (von, bis) if x_von <= x <= x_bis]
        return [
            schatten(max(von, x_von), min(bis, x_bis), ft.Colors.with_opacity(0.14, BAND_FARBE)),
            *([senkrechte(kanten, BAND_FARBE, 2.0, gestrichelt=False)] if kanten else []),
        ]

    def band_greifen(x: float) -> bool:
        """Ein Finger auf dem Band nimmt es mit; daneben blättert er die Kurve."""
        if not band_sichtbar():
            return False
        von, bis = band_bereich()
        if aw.griff is None:
            if not von <= x <= bis:
                return False
            aw.griff = x - von
            return True
        aw.von = x - aw.griff
        band_bereich()  # an die Grenzen der Messung
        return True

    def rr_losgelassen() -> None:
        notizfeld.loslassen()  # „In Kurve“: die gezogene Marke der Eingabe steht
        if aw.griff is not None:
            aw.griff = None
            nachrechnen_planen()
            if m.vollbild:
                return  # dort steht keine Analyse
            # Bis gerechnet ist: das letzte Ergebnis, blass, mit Hinweis
            analyse.zeichnen(*sichtbar(), strich=m.strich if m.ablesen else None)
            with contextlib.suppress(Exception):
                analyse.control.update()

    def nachrechnen_planen() -> None:
        """Nach der Latenz rechnen — kommt vorher noch eine Bewegung, gilt nur die letzte."""
        aw.wartet = True
        aw.auftrag += 1
        nummer = aw.auftrag
        route = state.route_nummer  # die Ansicht verlassen → nicht mehr für sie rechnen

        async def spaeter() -> None:
            await asyncio.sleep(state.hrv_einstellungen().nachrechnen_ms / 1000)
            if nummer != aw.auftrag or route != state.route_nummer:
                return
            aw.wartet = False
            if m.vollbild:
                return  # gerechnet wird beim Verlassen des Vollbilds
            analyse.zeichnen(*sichtbar(), strich=m.strich if m.ablesen else None)
            with contextlib.suppress(Exception):
                analyse.control.update()

        page.run_task(spaeter)

    def schrittweite() -> float:
        """Die Schrittweite der Pfeile in Sekunden (`ANALYSE_SCHRITTE`)."""
        von, bis = band_bereich()
        if aw.schritt == "halb":
            return (bis - von) / 2
        if aw.schritt == "ganz":
            return bis - von
        return float(aw.schritt)

    def band_schieben(richtung: int) -> Callable[[], None]:
        def handler() -> None:
            von, _ = band_bereich()
            aw.von = von + richtung * schrittweite()
            band_bereich()
            nachrechnen_planen()
            mitte = sum(band_bereich()) / 2
            x_von, x_bis = sichtbar()
            if not x_von <= mitte <= x_bis:
                zentrieren(mitte)
            nur_kurven()

        return handler

    def laenge_gewaehlt(e: ft.Event[ft.Dropdown]) -> None:
        neu = int(e.control.value or aw.laenge_s)
        mitte = sum(band_bereich()) / 2
        aw.laenge_s = neu
        aw.von = mitte - neu / 2
        einst.analyse_laenge_s = neu
        gespeichert_ = state.hrv_einstellungen()
        gespeichert_.analyse_laenge_s = neu
        state.hrv_einstellungen_setzen(gespeichert_)
        nachrechnen_planen()
        nur_kurven()

    def schritt_gewaehlt(e: ft.Event[ft.Dropdown]) -> None:
        """Schrittweite der Pfeile (Ben, 26.10.2026) — gemerkt wie die Länge."""
        neu = str(e.control.value or aw.schritt)
        if neu not in ANALYSE_SCHRITTE:
            return
        aw.schritt = neu
        einst.analyse_schritt = neu
        gespeichert_ = state.hrv_einstellungen()
        gespeichert_.analyse_schritt = neu
        state.hrv_einstellungen_setzen(gespeichert_)

    def art_gewaehlt(e: ft.Event[ft.SegmentedButton]) -> None:
        if not e.control.selected:
            return
        aw.art = str(e.control.selected[0])
        if aw.art == AW_ABSCHNITT and not any(a.id == aw.abschnitt_id for a in eigene):
            aw.abschnitt_id = eigene[0].id if eigene else None
        if aw.art == AW_BAND:
            aw.von = None  # mitten in den sichtbaren Ausschnitt
        nur_kurven()

    def abschnitt_gewaehlt(e: ft.Event[ft.Dropdown]) -> None:
        aw.abschnitt_id = e.control.value
        nur_kurven()

    def analysefenster() -> Analysefenster:
        if aw.art == AW_ABSCHNITT:
            a = next((a for a in eigene if a.id == aw.abschnitt_id), None)
            if a is not None:
                von, bis = a.rechenbereich(*grenzen())  # mit Kopf und Endteil
                korr = z.korrigiert()
                return Analysefenster(
                    f"abschnitt:{a.id}:{von:.3f}:{bis:.3f}",
                    von,
                    bis,
                    f"Abschnitt „{a.name}“ · {_uhr(von)}–{_uhr(bis)}",
                    # wie die Abschnittswerte in der Tabelle: Nähte und langer Weg
                    ganzes=lambda: abschnitt_spektrum(korr, korr_zeiten(korr, z.achse), von, bis),
                )
        if aw.art == AW_BAND:
            von, bis = band_bereich()
            return Analysefenster(
                f"band:{von:.2f}:{bis:.2f}",
                von,
                bis,
                f"{fenster_text(round(bis - von))} · {_uhr(von)}–{_uhr(bis)}",
            )
        lo, hi = grenzen()
        return Analysefenster(
            AW_ALLES,
            lo,
            hi,
            "Ganze Messung" if z.ausschnitt is None else f"Zuschnitt {_uhr(lo)}–{_uhr(hi)}",
            ganzes=lambda: aa.spektrum_der_messung(frequenz()),
        )

    def fenster_kopf() -> ft.Control:
        """Wahl des Analysefensters über Spektrum bzw. Poincaré."""
        zeilen: list[ft.Control] = [
            ft.SegmentedButton(
                selected=[aw.art],
                show_selected_icon=False,
                segments=[
                    ft.Segment(value=AW_ALLES, label=ft.Text("Alles")),
                    ft.Segment(value=AW_ABSCHNITT, label=ft.Text("Abschnitt")),
                    ft.Segment(value=AW_BAND, label=ft.Text("Fenster")),
                ],
                on_change=art_gewaehlt,
            )
        ]
        if aw.art == AW_ABSCHNITT:
            if eigene:
                zeilen.append(
                    ft.Dropdown(
                        label="Abschnitt",
                        value=aw.abschnitt_id,
                        dense=True,
                        options=[
                            ft.DropdownOption(
                                key=a.id, text=f"{a.name} · {_uhr(a.von_s)}–{_uhr(a.bis_s)}"
                            )
                            for a in eigene
                        ],
                        on_select=abschnitt_gewaehlt,
                    )
                )
            else:
                zeilen.append(hinweis("Noch keine Abschnitte — oben unter „Abschnitte“ anlegen."))
        elif aw.art == AW_BAND:
            # Länge, Schrittweite der Pfeile (Ben, 26.10.2026) und die Pfeile — am Handy
            # bricht die Zeile um, statt die Knöpfe abzuschneiden
            zeilen.append(
                ft.Row(
                    spacing=4,
                    run_spacing=4,
                    wrap=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Dropdown(
                            label="Länge",
                            value=str(aw.laenge_s),
                            dense=True,
                            width=110,
                            options=[
                                ft.DropdownOption(key=str(x), text=fenster_text(x))
                                for x in ANALYSE_LAENGEN
                            ],
                            on_select=laenge_gewaehlt,
                        ),
                        ft.Dropdown(
                            label="Schritt",
                            value=aw.schritt,
                            dense=True,
                            width=120,
                            tooltip="Um wie viel die Pfeile das Fenster rücken",
                            options=[
                                ft.DropdownOption(key=k, text=SCHRITT_TEXT[k])
                                for k in ANALYSE_SCHRITTE
                            ],
                            on_select=schritt_gewaehlt,
                        ),
                        ft.IconButton(
                            ft.Icons.CHEVRON_LEFT,
                            tooltip="Fenster zurück",
                            on_click=band_schieben(-1),
                        ),
                        ft.IconButton(
                            ft.Icons.CHEVRON_RIGHT,
                            tooltip="Fenster weiter",
                            on_click=band_schieben(1),
                        ),
                    ],
                )
            )
        zeilen.append(ft.Text(analysefenster().titel, size=12, weight=ft.FontWeight.W_600))
        return ft.Column(spacing=6, tight=True, controls=zeilen)

    def kurven_info() -> str:
        """Hauptkurve und Verlaufskurven hinter einem „i“ — wie live; erst beim Antippen
        gelesen, denn die Analyse entsteht nach dem Menü."""
        haupt = _kurven_info(z.nur_puls, verworfen)
        return f"{haupt}\n\n**Verlaufskurven.** {analyse.info_text()}"

    def menue_oben() -> list[ft.PopupMenuItem]:
        """Info und automatische Korrektur im Menü ⋮ — wie live (Ben, 21.10.2026)."""
        eintraege = [info_eintrag(page, "So liest du die Kurven", lambda: kurven_info())]
        if not z.nur_puls:
            eintraege.append(regler_eintrag(lambda: regeln_oeffnen()))
        return eintraege

    analyse = Analyse(
        page,
        state,
        bereiche=einst.bereiche(optisch=verity),
        reihe=analyse_reihe,
        hf_geraet=hf_geraet,
        ohne=lambda: [] if rec.hat_rr else ohne_rr(),
        neu_zeichnen=lambda: zeichnen(),
        wischen=lambda c: wischbar(
            c,
            fenster,
            achse_ende,
            wisch_zeichnen,
            anfang=achse_anfang,
            tippen=analyse_tippen,
            greifen=analyse_greifen,
        ),
        tabelle=tabelle,
        optisch=verity,
        hoehe=130,
        analysefenster=analysefenster,
        fenster_kopf=None if z.nur_puls else fenster_kopf,  # ohne Intervalle keine Analyse
        warten=lambda: aw.griff is not None or aw.wartet,
        info_zusatz=lambda bereich: "" if z.nur_puls else _verlauf_info(bereich),
        # Atemrate für Hinweis und Atemband der Bandleiste — im Bereich des Analysefensters (C3)
        atem_rate=lambda f: aa.rate_wert(
            messungs_rate() if f is None or f.schluessel == AW_ALLES else bereich_rate(f.von, f.bis)
        ),
        # Das Menü steht wie live an der Hauptkurve (Ben, 21.10.2026); Bereich und Chips
        # über der Hauptkurve, Spektrum und Verlaufskurven unter den Notizen (26.10.2026)
        menue_oben=lambda: menue_oben(),
        menue_im_kopf=False,
        eingebettet=True,
    )

    # -- Korrektur ---------------------------------------------------------------

    def schalter(i: int) -> Callable[[], None]:
        def handler() -> None:
            z.uebernommen.symmetric_difference_update({i})
            zeichnen()

        return handler

    def hinsehen(i: int) -> Callable[[], None]:
        """Auf die Kette zoomen: eine Minute um ihre Mitte."""

        def handler() -> None:
            k = z.ketten[i]
            mitte = (z.achse[k.start] + z.achse[min(k.ende, len(z.achse) - 1)]) / 2
            breite_setzen(60, mitte)

        return handler

    def alle_uebernehmen() -> None:
        z.uebernommen.update(range(len(z.ketten)))
        zeichnen()

    def keine() -> None:
        z.uebernommen.clear()
        zeichnen()

    async def korrektur_sichern() -> str | None:
        """Korrektur ins Sidecar (Thread, H39) — ``None`` = gespeichert, sonst der Fehler.

        Geschrieben wird der Stand beim Aufruf; was die Person währenddessen ändert,
        bleibt ungespeichert und der Knopf dafür aktiv."""
        nonlocal gespeicherte_regeln
        korrekturen, regeln, basis = z.korrekturen(), z.regeln, z.basis
        auswahl = frozenset(z.uebernommen)
        try:
            async with sperre:
                await asyncio.to_thread(
                    analyse_speichern, pfad, rec, korrekturen, regeln=regeln, basis=basis
                )
        except (OSError, SidecarFehler) as fehler:
            return str(fehler)
        z.gespeichert = korrekturen
        gespeicherte_regeln = regeln
        bezug[0] = (auswahl, regeln)
        zurueck_pruefen()
        return None

    async def speichern() -> None:
        if (fehler := await korrektur_sichern()) is not None:
            page.show_dialog(ft.SnackBar(ft.Text(f"Nicht gespeichert: {fehler}")))
            return
        if not aktuell():
            return
        page.show_dialog(ft.SnackBar(ft.Text(KORREKTUR_GESPEICHERT)))
        zeichnen()

    speichern_knopf.on_click = speichern

    def regeln_oeffnen() -> None:
        auftrag = [0]

        def aendern(regeln: Korrekturregeln) -> None:
            """Neue Regeln: Basis, Vorschläge und Sidecar dazu rechnet ein Thread; kommt
            vorher die nächste Änderung, zählt nur die letzte (wie `nachrechnen_planen`)."""
            auftrag[0] += 1
            nummer = auftrag[0]

            async def rechnen() -> None:
                async with sperre:
                    if nummer != auftrag[0]:
                        return
                    stand = await asyncio.to_thread(korrekturstand, pfad, rec, regeln)
                if nummer != auftrag[0] or not aktuell():
                    return
                z.regeln_setzen(stand)
                zeichnen()

            page.run_task(rechnen)

        def merken(regeln: Korrekturregeln) -> None:
            state.korrekturregeln_setzen(regeln)
            page.show_dialog(
                ft.SnackBar(ft.Text("Als Vorgabe gemerkt — gilt für neue Aufzeichnungen und live."))
            )

        blatt = korrektur_blatt(
            z.regeln,
            aendern,
            erweitert=True,
            verity=verity,
            standard_merken=merken,
            schliessen=lambda: schliessen(blatt),  # „Fertig“ traf sonst die SnackBar (N18)
        )
        page.show_dialog(blatt)

    def ketten_zeile(i: int, k: Kette) -> ft.Control:
        an = i in z.uebernommen
        t = z.achse[k.start] if k.start < len(z.achse) else 0.0
        anzahl = k.ende - k.start + 1
        was = "interpolieren" if k.art == "interpolieren" else "ausschließen"
        zusatz = []
        if k.unsicher:
            zusatz.append("unsicher")
        vom_sensor = sum(1 for j in range(k.start, k.ende + 1) if z.basis.zeile[j] is None)
        if vom_sensor:
            zusatz.append(f"Sensor verwarf {vom_sensor}")
        return ft.ListTile(
            dense=True,
            leading=ft.Icon(
                ft.Icons.CHECK_BOX if an else ft.Icons.CHECK_BOX_OUTLINE_BLANK,
                color=ft.Colors.PRIMARY if an else None,
            ),
            title=ft.Text(f"{_uhr(t)} · {anzahl} {'Schlag' if anzahl == 1 else 'Schläge'} {was}"),
            subtitle=ft.Text(" · ".join([k.grund, *zusatz]), size=12),
            trailing=ft.IconButton(
                ft.Icons.ZOOM_IN, tooltip="In der Kurve zeigen", on_click=hinsehen(i)
            ),
            on_click=schalter(i),
            content_padding=ft.Padding.only(left=0, right=0),
        )

    # -- Titel und Beschreibung (``titel``/``notiz`` der Messdatei, wie praxis_gui) --

    def titel_zeichnen() -> None:
        titel_box.content = titel_kopf(rec.titel, beschreibung, titel_bearbeiten)

    def titel_speichern(titel: str, text: str) -> None:
        """In die Messdatei (Thread, H39); die Kopien in der Datenbank folgen, wenn sie steht."""
        nonlocal beschreibung
        if titel == rec.titel and text == (rec.notiz or ""):
            return
        rec.titel, rec.notiz, beschreibung = titel, text, text
        titel_zeichnen()
        page.update()

        async def schreiben() -> None:
            try:
                async with sperre:
                    sha1 = await asyncio.to_thread(
                        metadaten_schreiben, pfad, titel=titel, notiz=text
                    )
            except (OSError, ValueError) as fehler:
                page.show_dialog(ft.SnackBar(ft.Text(f"Nicht gespeichert: {fehler}")))
                return
            state.hrv.titel_setzen(eintrag.id, titel)
            state.hrv.titel_merken(eintrag.subject_id, titel)
            state.hrv.notiz_setzen(eintrag.id, text)
            state.hrv.sha1_setzen(eintrag.id, sha1)

        page.run_task(schreiben)

    def titel_bearbeiten() -> None:
        von = eintrag.started_at
        bis = von + timedelta(seconds=eintrag.duration_s or dauer)
        plaene = geuebte_plaene(state, von, bis)
        page.show_dialog(
            titel_blatt(
                rec.titel,
                beschreibung,
                titel_vorschlaege(state, von, bis, rec.ereignisse),
                titel_speichern,
                vorgabe=plaene[0] if plaene else "",
                gespeicherte=state.hrv.titel_liste(eintrag.subject_id),
                merken=lambda name: state.hrv.titel_merken(
                    eintrag.subject_id, name, verwendet=False
                ),
                entfernen=lambda t: state.hrv.titel_entfernen(t.id),
            )
        )

    # -- Vollbild (quer): Kurven mit zwei Achsen und Werkzeugen (Ben, 15./16.10.2026) ----
    #
    # Kein Neubau der Ansicht (der kostete Sekunden und den Editorzustand): dieselbe
    # View tauscht Leiste und Inhalt. Rohkurve, Ablesewerte und Editor wandern in
    # eigene Boxen des Vollbilds; `rr_box`, `ablese_box` und `editor_box` zeigen
    # jeweils auf die sichtbare, damit alle Zeichenwege weiter stimmen. Notizfeld
    # und Abschnittsliste ziehen in die Seitenleiste — dieselben Controls wie
    # hochkant, darum dieselben Funktionen.
    normal_boxen = (rr_box, ablese_box, editor_box)
    voll_boxen = (ft.Container(), ft.Container(visible=False), ft.Container(visible=False))
    notiz_platz = (ft.Container(content=notizfeld.control), ft.Container())
    abschnitte_platz = (ft.Container(content=abschnitte_box), ft.Container())
    etikett_box = ft.Container(visible=False)
    links_box, rechts_box = ft.Container(), ft.Container()
    roh_titel = "Herzfrequenz" if z.nur_puls else "PPI-Tachogramm" if verity else "RR-Tachogramm"
    #: Zwischenspeicher der Verlaufskurven im Vollbild (die Analyse hat ihren eigenen)
    vb_speicher: dict[Any, Any] = {}

    def kurvengeste(box: ft.Container, *, voll: bool = False) -> ft.Control:
        return wischbar(
            box,
            fenster,
            achse_ende,
            lambda: wisch_zeichnen(mit_analyse=m.editor is None),
            anfang=achse_anfang,
            tippen=kurve_tippen,
            greifen=kurve_greifen,
            losgelassen=rr_losgelassen,
            tippen_punkt=kurve_tippen_punkt if voll else None,
            rechts_px=(lambda: m.rechts) if voll else (lambda: 0.0),
        )

    def boxen_umhaengen(nach: tuple[ft.Container, ...]) -> None:
        nonlocal rr_box, ablese_box, editor_box
        for alt, neu in zip((rr_box, ablese_box, editor_box), nach, strict=True):
            neu.content, neu.visible = alt.content, alt.visible
            alt.content = None
        rr_box, ablese_box, editor_box = nach

    def umhaengen(paar: tuple[ft.Container, ft.Container], *, ins_vollbild: bool) -> None:
        von, nach = paar if ins_vollbild else paar[::-1]
        nach.content, von.content = von.content, None

    def editor_umhaengen() -> None:
        """Mit dem Vollbild wechselt der Bereichseditor den Elternteil — ein umgehängtes
        Textfeld verliert der Flet-Client (Ben, 27.10.2026, `Notizfeld.neu_gestalten`):
        darum frisch öffnen, Name und Ränder bleiben."""
        e = m.editor
        if e is None:
            return
        art, abschnitt = m.art, m.abschnitt
        raender = m.rahmen.raender if m.rahmen is not None else m.raender
        name = m.name_feld.value if m.name_feld is not None else None
        von, bis = e.von, e.bis
        editor_schliessen(zeichnen_=False)
        editor_oeffnen(art, von, bis, abschnitt)
        m.raender = raender
        if m.rahmen is not None:
            m.rahmen.raender = raender
        if m.name_feld is not None and name is not None:
            m.name_feld.value = name

    def kurven_angebot() -> list[str]:
        ohne = [] if rec.hat_rr else ohne_rr()
        return angebot(einst.bereiche(optisch=verity), ohne, roh=rec.hat_rr)

    def vollbild_kurven(x_von: float, x_bis: float, hinten: list[Reihe]) -> None:
        """Im Vollbild: beide Achsen, Etikett und Ablesewerte — keine Analyse darunter."""
        ansicht_ = state.ansicht()
        m.angebot = kurven_angebot()
        m.rechts = rechts_px(ansicht_, m.angebot)
        kopf_zeichnen()
        daten = verlaufsdaten(
            analyse_reihe(), hf_geraet(), ansicht_, atem_modus(), vb_speicher, x_von, x_bis
        )
        m.gesehen = {}
        x_text, x_null = zeitachse(x_von, x_bis)
        rr_box.content = doppelkurve(
            ansicht_,
            daten,
            lambda: roh_reihen(x_von, x_bis),
            angebot=m.angebot,
            x_von=x_von,
            x_bis=x_bis,
            hoehe=int(m.hoehe),
            roh_einheit="PPI ms" if verity else "RR ms",
            marken=marken_reihen(x_von, x_bis),
            hinten=hinten,
            gesehen=m.gesehen,
            x_text=x_text,
            x_null=x_null,
        )
        etikett_zeichnen(x_von, x_bis)
        if m.ablesen and m.strich is not None:
            ablesen_zeichnen()
        seite_zeichnen()

    def kopf_zeichnen() -> None:
        """Die Wahl der Achsen — nur neu gebaut, wenn sich an ihr etwas ändert."""
        a = state.ansicht()
        schluessel = (
            tuple(a.links),
            tuple(a.rechts),
            tuple(m.angebot),
            a.pnn_ms,
            tuple(sorted(a.fenster.items())),
            tuple(sorted(a.modus.items())),
        )
        if schluessel == m.kopf:
            return
        m.kopf = schluessel
        links_box.content = seiten_wahl(state, LINKS, m.angebot, roh_titel, nur_kurven)
        rechts_box.content = seiten_wahl(state, RECHTS, m.angebot, roh_titel, nur_kurven)

    # Etikett: Zeit und Text einer Notiz bzw. Name und Werte eines Abschnitts

    def etikett_zeichnen(x_von: float, x_bis: float) -> None:
        inhalt: ft.Control | None = None
        x: float | None = None
        oben = 4.0
        if m.etikett is not None and m.etikett[0] == "notiz":
            i = int(m.etikett[1])
            info = notizfeld.etikett(i)
            if info is not None:
                x, zeit, text = info
                ereignis_ = notizfeld.ereignis(i)
                inhalt = notiz_etikett(
                    zeit,
                    text,
                    FARBEN["leistung"]
                    if ereignis_ and _ist_leistung(ereignis_)
                    else FARBEN["notiz"],
                    bearbeiten=lambda: notiz_bearbeiten(i),
                    loeschen=lambda: notiz_loeschen(i),
                    schliessen=etikett_schliessen,
                )
        elif m.etikett is not None:
            a = next((a for a in eigene if a.id == m.etikett[1]), None)
            if a is not None:
                x = min(max((a.von_s + a.bis_s) / 2, x_von), x_bis)
                # gleich unter seinem Balken — die Kurve bleibt größtenteils frei
                ebene = min(ebenen().get(a.id, 0), 3)
                oben = (0.04 + 0.06 * (ebene + 1)) * max(m.hoehe - ZEITACHSE_PX, 1.0) + 4
                inhalt = etikett(
                    f"{_uhr(a.von_s)}–{_uhr(a.bis_s)} ({_uhr(a.dauer_s)})",
                    a.name,
                    a.farbe,
                    [
                        etikett_knopf(
                            ft.Icons.EDIT_OUTLINED,
                            "Abschnitt bearbeiten",
                            lambda: etikett_abschnitt_bearbeiten(a),
                        ),
                        etikett_knopf(
                            ft.Icons.DELETE_OUTLINE,
                            "Abschnitt löschen",
                            lambda: etikett_abschnitt_loeschen(a),
                        ),
                        etikett_knopf(ft.Icons.CLOSE, "Etikett schließen", etikett_schliessen),
                    ],
                    zeilen=[" · ".join(abschnitt_teile(a))],
                )
        sichtbar = inhalt is not None and x is not None and x_von <= x <= x_bis
        etikett_box.visible = sichtbar
        etikett_box.content = inhalt if sichtbar else None
        if sichtbar and x is not None:
            etikett_box.left = lage_px(x, x_von, x_bis, m.breite, m.rechts, ETIKETT_PX)
            etikett_box.top = oben

    def etikett_schliessen() -> None:
        m.etikett = None
        nur_kurven(mit_analyse=False)

    def notiz_bearbeiten(i: int) -> None:
        """✎ am Etikett: die Notiz in der Seitenleiste öffnen — Text, Zeit, Übungen."""
        m.etikett = None
        if m.editor is not None:
            editor_schliessen(zeichnen_=False)
        m.seite = NOTIZEN
        notizfeld.aufklappen()
        notizfeld.bearbeiten(i)

    def notiz_loeschen(i: int) -> None:
        """Löschen am Etikett — nach Rückfrage, mit „Rückgängig“ (Ben, 21.10.2026)."""
        m.etikett = None
        notizfeld.loeschen_fragen(i)
        nur_kurven(mit_analyse=False)

    def etikett_abschnitt_bearbeiten(a: Abschnitt) -> None:
        m.etikett = None
        abschnitt_bearbeiten(a)

    def etikett_abschnitt_loeschen(a: Abschnitt) -> None:
        m.etikett = None
        abschnitt_loeschen(a)

    # Seitenleiste und Werkzeugleiste

    def seite_umschalten(welche: str) -> None:
        """Notizen oder Abschnitte neben der Kurve — ein zweiter Tipp schließt."""
        if m.editor is not None:
            editor_schliessen(zeichnen_=False)
        m.seite = None if m.seite == welche else welche
        m.etikett = None
        if m.seite == NOTIZEN:
            notizfeld.aufklappen()
        nur_kurven(mit_analyse=False)

    def seite_zeichnen() -> None:
        notiz_seite.visible = m.seite == NOTIZEN and m.editor is None
        abschnitt_seite.visible = m.seite == ABSCHNITTE and m.editor is None
        voll_seite.visible = m.editor is not None or m.seite is not None
        markieren(notizen_knopf, notiz_seite.visible)
        markieren(abschnitte_knopf, abschnitt_seite.visible)

    def vollbild_groesse(e: ft.LayoutSizeChangeEvent) -> None:
        """Die wirkliche Größe der Kurvenfläche — nach dem Drehen anders als geschätzt."""
        hoehe, breite = max(120.0, float(e.height)), float(e.width)
        if m.vollbild and (abs(hoehe - m.hoehe) >= 4 or abs(breite - m.breite) >= 4):
            m.hoehe, m.breite = hoehe, breite
            nur_kurven()

    def marke_setzen() -> None:
        """Notiz ohne Text — am Ablesestrich, sonst in der Fenstermitte; Text über „Notizen"."""
        x = m.strich if m.ablesen and m.strich is not None else sum(sichtbar()) / 2
        notizfeld.marke_setzen(x)

    def darstellung() -> None:
        """Fenster & Darstellung: Breite der Zeitachse (bis zum Ende der Achse — Messung
        oder gebundener Abschnitt), Werteachsen der gezeigten Kurven, Fenster je Kurve.
        Im Vollbild die Kurven beider Achsen, hochkant Hauptkurve und Bereich."""
        a = state.ansicht()
        zeit = Zeitachse(
            fenster.breite_s,
            lambda s: breite_setzen(s),
            max_s=achse_ende() - achse_anfang(),
            satz=breiten_satz().control,
            uhrzeit=einst.achse_uhrzeit,
            uhrzeit_setzen=uhrzeit_im_blatt,
        )
        if m.vollbild:
            links, rechts = a.achsen(m.angebot)
            blatt = darstellung_blatt(
                page,
                state,
                lambda: nur_kurven(),
                kurven=[k for k in (*a.links, *a.rechts) if k != ROH],
                achsen=werteachsen(a, [*links, *rechts], roh_titel),
                zeitachse=zeit,
            )
        else:
            ohne = [] if rec.hat_rr else ohne_rr()
            haupt = ["hf_geraet"] if z.nur_puls else [ROH]

            def achsen_jetzt() -> list[Werteachse]:
                """Die Werteachsen dessen, was gerade als Kurve eingeschaltet ist (A21)."""
                jetzt = state.ansicht()
                gezeigt = [k for g in kurvengruppen(jetzt, analyse.bereich, ohne) for k in g]
                return werteachsen(jetzt, [*haupt, *gezeigt], roh_titel)

            blatt = darstellung_blatt(
                page,
                state,
                analyse.geaendert,
                zeitachse=zeit,
                wahl=analyse.kurvenwahl(achsen_jetzt),
            )
        page.show_dialog(blatt)

    def vollbild_umschalten() -> None:
        m.vollbild = not m.vollbild
        m.etikett = None
        if m.vollbild:
            m.hoehe = max(160.0, float(page.height or 480) - 56)
            m.breite = max(320.0, float(page.width or 800) - LEISTE_PX - 8)
            m.kopf = ()
            boxen_umhaengen(voll_boxen)
            umhaengen(notiz_platz, ins_vollbild=True)
            umhaengen(abschnitte_platz, ins_vollbild=True)
            notizfeld.neu_gestalten()  # umgehängte Textfelder nehmen sonst nichts mehr an
            editor_umhaengen()
            view.appbar = None
            view.scroll = None
            view.floating_action_button = None  # der Sichtwechsel gehört nicht ins Vollbild
            view.padding = ft.Padding.only(left=4, right=4)
            view.can_pop = False  # Zurück verlässt erst das Vollbild
            view.controls = [sicher(vollbild_inhalt)]
            ausrichtung.anwenden(page, state, ausrichtung.QUER)
        else:
            m.seite = None
            boxen_umhaengen(normal_boxen)
            umhaengen(notiz_platz, ins_vollbild=False)
            umhaengen(abschnitte_platz, ins_vollbild=False)
            notizfeld.neu_gestalten()
            editor_umhaengen()
            view.appbar = leiste_oben
            view.scroll = ft.ScrollMode.AUTO
            view.floating_action_button = fab
            view.padding = 12
            view.can_pop = kann_zurueck()  # sonst speichert Zurück erst
            view.controls = [sicher(normal_inhalt, expand=False)]
            ausrichtung.anwenden(page, state, ausrichtung.modus_fuer_route(route))
        zeichnen()

    async def zurueck_im_vollbild(e: ft.Event[ft.View]) -> None:
        """Zurück im Vollbild: nur das Vollbild schließen, die Messung bleibt.

        Außerhalb des Vollbilds kommt Zurück nur hierher, wenn die Korrektur ungespeichert
        ist (`zurueck_pruefen`): Dann speichert es sie (Ben, 16.10.2026: Autosave,
        `components/zurueck.py`) — scheitert das, fragt ein Dialog.
        """
        if m.vollbild:
            vollbild_umschalten()
            with contextlib.suppress(Exception):
                await view.confirm_pop(False)  # die Messung bleibt offen
            return
        if m.editor is not None:
            # Zurück speichert (CLAUDE.md): Abschnitt-Editor und Zuschnitt haben zwar einen
            # Knopf, aber Zurück verwarf die Änderung stumm (H34)
            if m.art == ABSCHNITT:
                abschnitt_sichern()
            else:
                crop_uebernehmen()
        if not ungespeichert_geaendert():
            with contextlib.suppress(Exception):
                await view.confirm_pop(True)  # nichts zu speichern: gewöhnliches Zurück
            return
        with contextlib.suppress(Exception):
            await view.confirm_pop(False)  # weiter geht es unten selbst
        ziel = zurueck_ziel(page, view)
        if (fehler := await korrektur_sichern()) is None:
            page.show_dialog(ft.SnackBar(ft.Text(KORREKTUR_GESPEICHERT)))
            await page.push_route(ziel)
            return

        async def verwerfen() -> None:
            await page.push_route(ziel)

        page.show_dialog(
            rueckfrage(f"Die Korrektur ließ sich nicht speichern: {fehler}", verwerfen)
        )

    notizen_knopf = werkzeug(
        ft.Icons.NOTES, "Notizen: Liste, Text, Zeit", lambda: seite_umschalten(NOTIZEN)
    )
    for _name, _icon in (
        (EBENE_NOTIZEN, ft.Icons.STICKY_NOTE_2_OUTLINED),
        (EBENE_LEISTUNGEN, ft.Icons.FITNESS_CENTER),
        (EBENE_ABSCHNITTE, ft.Icons.VIEW_TIMELINE_OUTLINED),
        (EBENE_ATMUNG, ft.Icons.AIR),
    ):
        ebenen_knoepfe_voll[_name] = werkzeug(
            _icon,
            f"Ebene „{EBENEN_TEXT[_name]}“ ein-/ausblenden",
            partial(ebene_umschalten, _name),
        )
    abschnitte_knopf = werkzeug(
        ft.Icons.VIEW_TIMELINE_OUTLINED,
        "Abschnitte: Liste, neu, aus Notizen",
        lambda: seite_umschalten(ABSCHNITTE),
    )
    notiz_seite = ft.Column(
        spacing=4,
        tight=True,
        visible=False,
        controls=[seitenkopf("Notizen", lambda: seite_umschalten(NOTIZEN)), notiz_platz[1]],
    )
    abschnitt_seite = ft.Column(
        spacing=4,
        tight=True,
        visible=False,
        controls=[
            seitenkopf("Abschnitte", lambda: seite_umschalten(ABSCHNITTE)),
            ft.Row(
                spacing=0,
                controls=[
                    ft.TextButton("Abschnitt", icon=ft.Icons.ADD, on_click=abschnitt_neu),
                    ft.Container(expand=True),
                    abschnitt_menue(),
                ],
            ),
            abschnitte_platz[1],
        ],
    )
    # Scrollt für sich: Editor und Listen sind höher als ein quer gehaltenes Handy
    voll_seite = ft.Container(
        visible=False,
        width=SEITE_PX,
        content=ft.Column(
            spacing=8,
            scroll=ft.ScrollMode.AUTO,
            controls=[voll_boxen[2], notiz_seite, abschnitt_seite],
        ),
    )
    vollbild_inhalt = ft.Column(
        spacing=4,
        expand=True,
        controls=[
            ft.Row(
                spacing=2,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.IconButton(
                        ft.Icons.FULLSCREEN_EXIT,
                        tooltip="Vollbild verlassen",
                        on_click=lambda: vollbild_umschalten(),
                    ),
                    links_box,
                    breite_wahl_voll,
                    uhr_knopf_voll,
                    bindung_voll,
                    chips_voll,
                    rechts_box,
                ],
            ),
            ft.Row(
                expand=True,
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    ft.Container(
                        expand=True,
                        on_size_change=vollbild_groesse,
                        content=ft.Stack(
                            expand=True,
                            fit=ft.StackFit.EXPAND,
                            controls=[
                                kurvengeste(voll_boxen[0], voll=True),
                                etikett_box,
                                voll_boxen[1],
                            ],
                        ),
                    ),
                    voll_seite,
                    leiste(
                        ablesen_knopf_voll,
                        werkzeug(
                            ft.Icons.ADD_COMMENT_OUTLINED,
                            "Notiz ohne Text hier — Text über „Notizen“",
                            lambda: marke_setzen(),
                        ),
                        notizen_knopf,
                        abschnitte_knopf,
                        *ebenen_knoepfe_voll.values(),
                        *(
                            []
                            if z.nur_puls
                            else [
                                werkzeug(
                                    ft.Icons.CONTENT_CUT, "Zuschneiden", lambda: crop_oeffnen()
                                )
                            ]
                        ),
                        werkzeug(
                            ft.Icons.TUNE, "Fenster & Darstellung der Kurven", lambda: darstellung()
                        ),
                    ),
                ],
            ),
        ],
    )

    def nur_mit_intervallen(*inhalt: ft.Control) -> ft.Control:
        """Eine Karte, die es bei einer reinen Pulsmessung nicht gibt (Abschnitte, Korrektur)."""
        k = karte(*inhalt)
        k.visible = not z.nur_puls
        return k

    def uebungen_liste() -> ft.Control:
        """Je Eintrag eine Zeile (Skizze D1): Übung, Werte, von–bis; ein Tipp zoomt."""
        namen: dict[str, str] = {}
        zeilen: list[ft.Control] = []
        for b in bezuege_liste:
            e = b.eintrag
            if e.exercise_id not in namen:
                u = state.uebungen.laden(e.exercise_id)
                namen[e.exercise_id] = u.name if u is not None else "Übung"
            bd = buendeln([e])[0]
            kopf = " · ".join(t for t in (namen[e.exercise_id], bd.auspraegung_text()) if t)
            werte = bd.leistung_text() or bd.einzelwerte_text() or "abgehakt"
            unten = (
                f"{_uhr(b.von_s)}–{_uhr(b.bis_s)} · {werte}"
                + (" · zeitlich" if b.zeitlich else "")
                + (f" · „{e.note}“" if e.note else "")
            )
            zeilen.append(
                ft.Container(
                    border_radius=10,
                    ink=True,
                    padding=ft.Padding.symmetric(horizontal=8, vertical=6),
                    on_click=lambda _=None, b=b: zoom_auf(*b.fenster()),
                    content=ft.Row(
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Container(
                                width=4,
                                height=34,
                                border_radius=2,
                                bgcolor=ft.Colors.OUTLINE if b.zeitlich else FARBEN["leistung"],
                            ),
                            ft.Column(
                                spacing=0,
                                expand=True,
                                controls=[
                                    ft.Text(kopf, size=14, weight=ft.FontWeight.W_600),
                                    ft.Text(unten, size=12, opacity=0.75),
                                ],
                            ),
                            ft.Text(
                                "Zoom ›",
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.PRIMARY,
                            ),
                        ],
                    ),
                )
            )
        return ft.Column(spacing=2, controls=zeilen)

    # -- Klappfeld „Abschnitte“ über der Hauptkurve (Ben, 26.10.2026) -------------------
    # Chips zur Steuerung (Ganze Messung · je Abschnitt), darunter die Liste mit Werten;
    # der Kopf trägt „+ Abschnitt“ und das Menü — ein Tipp auf den Titel klappt zu.

    abschnitt_pfeil = ft.Icon(ft.Icons.EXPAND_MORE, size=18, opacity=0.6)
    # Eingeklappt bleibt die Chip-Zeile stehen (Ben, 27.10.2026: „die klickbaren Bereiche
    # bleiben“) — nur Bindung, Liste und Werte klappen zu
    abschnitt_koerper = ft.Column(
        spacing=6,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[bindung_box, abschnitte_platz[0]],
    )

    def abschnitte_klappen() -> None:
        offen = state.abschnitte_offen
        abschnitt_pfeil.icon = ft.Icons.EXPAND_MORE if offen else ft.Icons.CHEVRON_RIGHT
        abschnitt_koerper.visible = offen

    def abschnitte_umklappen() -> None:
        state.abschnitte_offen = not state.abschnitte_offen
        abschnitte_klappen()
        for c in (abschnitt_pfeil, abschnitt_koerper):
            with contextlib.suppress(Exception):
                c.update()

    abschnitte_klappen()
    abschnitt_block = ft.Column(
        spacing=4,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        visible=not z.nur_puls,  # ohne Intervalle gibt es keine Abschnitte
        controls=[
            ft.Row(
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        expand=True,
                        on_click=lambda: abschnitte_umklappen(),
                        padding=ft.Padding.symmetric(vertical=6),
                        content=ft.Row(spacing=4, controls=[abschnitt_pfeil, abschnitt_titel]),
                    ),
                    info_knopf(page, "So arbeitest du mit Abschnitten", ABSCHNITTE_INFO),
                    ft.TextButton("Abschnitt", icon=ft.Icons.ADD, on_click=abschnitt_neu),
                    abschnitt_menue(),
                ],
            ),
            chips_box,
            abschnitt_koerper,
        ],
    )

    ebenen_zeichnen()
    zoom = getattr(state, "messung_zoom", None)
    if zoom is not None and zoom[0] == eintrag.id:
        state.messung_zoom = None
        zoom_auf(float(zoom[1]), float(zoom[2]), zeichnen_=False)
    # -- Herzfrequenz-Sicht (Ben, 29.10.2026, Stufe 2): derselbe Umschalter wie live ------

    wand = [float(b.t_wall_s) if b.t_wall_s is not None else float(b.t_s) for b in rec.beats]

    def artefakt_maske() -> list[bool]:
        """Je Zeile der Datei: von der Korrektur markiert (interpoliert, gelöscht,
        ausgeschlossen)."""
        from hrv_core.korrektur import auf_zeilen

        maske = [False] * len(rec.beats)
        with contextlib.suppress(Exception):
            for k in auf_zeilen(z.korrekturen(), z.basis, rec):
                lo, hi = k.span()
                for i in range(max(0, lo), min(len(maske) - 1, hi) + 1):
                    maske[i] = True
        return maske

    def abschnitte_wand() -> list[AbschnittWand]:
        return [
            AbschnittWand(
                a.id,
                a.name,
                achse_zu_wand(zeilen_achse, wand, a.von_s),
                achse_zu_wand(zeilen_achse, wand, a.bis_s),
                kopf_s=a.kopf_s,
                endteil_s=a.endteil_s,
            )
            for a in eigene
        ]

    def abschnitt_aus_vorschlag(name: str, von_w: float, bis_w: float) -> None:
        """Ein übernommener HF-Vorschlag wird ein eigener Abschnitt wie über „+ Abschnitt“."""
        neu_anlegen(
            name,
            wand_zu_achse(zeilen_achse, wand, von_w),
            wand_zu_achse(zeilen_achse, wand, bis_w),
            0.0,
            0.0,
        )
        zeichnen()

    def tempo_der_strecke() -> Callable[[], tuple[list[float], list[float]] | None] | None:
        """Tempo (m/s) auf der Wanduhr der Datei, wenn ein Training dazugehört. Die Datenbank
        fragt dieser Aufruf im Loop; die Streckendatei liest und rechnet erst die Funktion,
        die er zurückgibt — sie läuft im Thread (H100)."""
        from trainingsapp.core.forschung import tempo_reihe
        from trainingsapp.ui.training import hrv_bezug, mit_schlaf, strecken_punkte

        strecke = state.strecken.zur_hrv(eintrag.id)
        if strecke is None:
            return None
        bezug = hrv_bezug(state, strecke)
        if bezug is None:
            return None

        def aus_der_datei() -> tuple[list[float], list[float]] | None:
            punkte = strecken_punkte(strecke)
            if not punkte:
                return None
            # Die Reihe läuft ab der ersten Ortung (wie in `views.ausdauer`); mit Versatz 0
            # auf UTC-Sekunden hätte sie ein Fenster je 5 s seit 1970 — Hunderte Millionen
            t0 = min(p.t for p in punkte)
            ts: list[float] = []
            vs: list[float] = []
            # Mit dem Tiefschlaf des Handys (`core.uhrendrift`) — sonst driftet das Tempo
            genau = mit_schlaf(bezug, punkte) or bezug
            for t_s, v in tempo_reihe(punkte, -t0):
                w = genau.ortung_zu_wand(t0 + t_s, rec.start_utc)
                if w is not None and v is not None:
                    ts.append(w)
                    vs.append(float(v))
            return (ts, vs) if ts else None

        return aus_der_datei

    # -- EKG-Rohsignal (Beiwerk ``_ecg.json``, Ben 30.10.2026) --------------------------
    # Nur ansehen, nicht rechnen: kurze Ausschnitte mit eigener µV-Skala, weil das Signal
    # anders skaliert ist als die RR-Kurve („problematisch ist, dass die Ansicht anders
    # skaliert ist“). Geladen im Thread, erst wenn die Datei da ist.
    ekg_box = ft.Column(spacing=6, visible=False)
    ekg_stand: dict[str, Any] = {"ekg": None, "mitte": 0.0}
    ekg_datei = ekg_pfad(pfad)

    def ekg_update() -> None:
        with contextlib.suppress(Exception):
            ekg_box.update()

    def ekg_blaettern(delta_s: float) -> None:
        e = ekg_stand["ekg"]
        if e is None:
            return
        t = e.zeit_s()
        if not t.size:
            return
        lo, hi = float(t[0]) + EKG_FENSTER_S / 2, max(float(t[-1]) - EKG_FENSTER_S / 2, float(t[0]))
        ekg_stand["mitte"] = min(max(ekg_stand["mitte"] + delta_s, lo), hi)
        ekg_zeichnen()

    def ekg_zum_strich() -> None:
        if m.strich is None:
            return
        ekg_stand["mitte"] = achse_zu_wand(zeilen_achse, wand, m.strich)
        ekg_zeichnen()

    def ekg_zeichnen() -> None:
        e = ekg_stand["ekg"]
        if e is None:
            return
        von = ekg_stand["mitte"] - EKG_FENSTER_S / 2
        bis = von + EKG_FENSTER_S
        t, uv = e.ausschnitt(von, bis)
        punkte = [(float(a), float(b)) for a, b in zip(t.tolist(), uv.tolist(), strict=True)]
        akku = " → ".join(f"{int(b[1])} %" for b in e.batterie) if e.batterie else "–"
        kopf = ft.Text(
            f"{e.rate_hz} Hz · {e.n} Proben · {minuten(e.dauer_s)} · "
            f"{len(e.gaps)} Lücken · Akku {akku}",
            size=12,
            opacity=0.8,
        )
        zeile = ft.Row(
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.IconButton(
                    ft.Icons.CHEVRON_LEFT,
                    tooltip="5 s zurück",
                    on_click=lambda _=None: ekg_blaettern(-5.0),
                ),
                ft.Text(
                    f"{minuten(max(von, 0.0))}–{minuten(max(bis, 0.0))}",
                    size=12,
                    expand=True,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.IconButton(
                    ft.Icons.CHEVRON_RIGHT,
                    tooltip="5 s weiter",
                    on_click=lambda _=None: ekg_blaettern(5.0),
                ),
                ft.TextButton(
                    "Zum Strich",
                    icon=ft.Icons.VERTICAL_ALIGN_CENTER,
                    visible=m.ablesen and m.strich is not None,
                    on_click=lambda _=None: ekg_zum_strich(),
                ),
            ],
        )
        bild: ft.Control
        if punkte:
            bild = kurve(
                [Reihe(punkte, breite=1.2)],
                einheit="µV",
                hoehe=150,
                x_von=von,
                x_bis=bis,
                x_schritte=(1, 2),
                x_text=minuten,
                y_spanne_min=500.0,
                y_schritt_min=100.0,
            )
        else:
            bild = hinweis("In diesem Ausschnitt keine Proben (Lücke).")
        ekg_box.controls = [
            karte(
                kartentitel("EKG-Rohsignal"),
                kopf,
                zeile,
                bild,
                hinweis(
                    "Das rohe Signal des Gurts (Polar H10, Beiwerk „…_ecg.json“), nicht "
                    "gerechnet — eigene Skala in µV. Lücken und der Akkuverlauf zeigen, wie "
                    "sich der Gurt verhält. Beim Weitergeben ist die Datei dabei."
                ),
            )
        ]
        ekg_box.visible = True
        ekg_update()

    async def ekg_laden_task() -> None:
        try:
            e = await asyncio.to_thread(ekg_laden, ekg_datei)
        except Exception as exc:  # kaputte Datei: sagen, nicht abstürzen
            ekg_box.controls = [
                karte(kartentitel("EKG-Rohsignal"), hinweis(f"Beiwerk nicht lesbar: {exc}"))
            ]
            ekg_box.visible = True
            ekg_update()
            return
        ekg_stand["ekg"] = e
        t = e.zeit_s()
        ekg_stand["mitte"] = (float(t[0]) + EKG_FENSTER_S / 2) if t.size else 0.0
        ekg_zeichnen()

    if ekg_datei.exists():
        page.run_task(ekg_laden_task)

    # -- Diagnose (Rohmitschnitt ``_mitschnitt.jsonl``, Plan Diagnosemodus §2.7) ----------
    diagnose_box = ft.Column(spacing=6, visible=False)
    mitschnitt_datei = mt.mitschnitt_pfad(pfad)

    def diagnose_zeigen(text: str, *, mit_knoepfen: bool = True) -> None:
        diagnose_box.controls = [
            karte(
                kartentitel("Diagnose"),
                ft.Text(text, size=13),
                hinweis(
                    "Rohmitschnitt aller Bluetooth-Pakete mit den Marken — gestrichelt über der "
                    "Kurve (Wiederholung, Atemzug, Störung). Nicht gerechnet; zum Auswerten "
                    "in hrv-research. Teilen gibt ihn ohne Bluetooth-Adresse weiter."
                ),
                ft.Row(
                    spacing=8,
                    wrap=True,
                    visible=mit_knoepfen,
                    controls=[
                        ft.OutlinedButton(
                            "Diagnosepaket teilen", icon=ft.Icons.SHARE, on_click=diagnose_teilen
                        ),
                        ft.TextButton(
                            "Diagnose löschen",
                            icon=ft.Icons.DELETE_OUTLINE,
                            on_click=lambda: diagnose_loeschen_fragen(),
                        ),
                    ],
                ),
            )
        ]
        diagnose_box.visible = True
        with contextlib.suppress(Exception):
            diagnose_box.update()

    async def diagnose_laden() -> None:
        def lesen() -> tuple[str, dict[str, list[float]]]:
            mitschnitt = mt.laden(mitschnitt_datei)
            marken: dict[str, list[float]] = {}
            for z in mitschnitt.marken():
                t = mitschnitt.wanduhr_s(int(z.get("t") or 0))
                if t is not None:
                    marken.setdefault(str(z.get("typ")), []).append(t)
            groesse = mitschnitt_datei.stat().st_size
            return dg.zusammenfassung_text(mt.zusammenfassen(mitschnitt), groesse), marken

        try:
            text, marken = await asyncio.to_thread(lesen)
        except Exception as exc:  # kaputte Datei: sagen, nicht abstürzen
            diagnose_zeigen(f"Mitschnitt nicht lesbar: {exc}")
            return
        diagnose_marken.clear()
        diagnose_marken.update(marken)
        diagnose_zeigen(text)
        if marken:
            with contextlib.suppress(Exception):
                kurven()

    async def diagnose_teilen() -> None:
        """Messung, EKG, Mitschnitt (bereinigt) und Protokoll als ZIP — wie der Export, ohne
        Bewegung; danach die Frage, ob der Mitschnitt jetzt weg darf (P114)."""

        def packen() -> bytes:
            return export_zip(zugehoerige_dateien(pfad), datenverzeichnis())

        daten = await asyncio.to_thread(packen)
        await weitergeben(page, f"diagnose_{pfad.stem}.zip", daten, "application/zip")
        diagnose_loeschen_fragen(nach_teilen=True)

    def diagnose_loeschen_fragen(*, nach_teilen: bool = False) -> None:
        dialog: ft.AlertDialog

        def loeschen() -> None:
            with contextlib.suppress(OSError):
                mitschnitt_datei.unlink()
            diagnose_marken.clear()
            schliessen(dialog)
            diagnose_box.visible = False
            with contextlib.suppress(Exception):
                diagnose_box.update()
                kurven()
            page.show_dialog(ft.SnackBar(ft.Text("Mitschnitt gelöscht — die Messung bleibt.")))

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Mitschnitt jetzt löschen?" if nach_teilen else "Diagnose löschen?"),
            content=ft.Text(
                "Nur der Rohmitschnitt mit den Marken geht weg (etwa 15 MB je Stunde); "
                "die Messung, das EKG und die Notizen bleiben."
            ),
            actions=[
                ft.TextButton(
                    "Behalten" if nach_teilen else "Abbrechen", on_click=lambda: schliessen(dialog)
                ),
                ft.FilledButton("Löschen", on_click=loeschen),
            ],
        )
        page.show_dialog(dialog)

    if mitschnitt_datei.exists():
        diagnose_zeigen("Mitschnitt wird gelesen …", mit_knoepfen=False)
        page.run_task(diagnose_laden)

    # -- Atmung (Beiwerk ``_atem.json``, Plan Beschleunigung §7.3, B1) --------------------
    # Die Karte „Atmung (Prototyp)“ je Messung und je Abschnitt, die Ebene über dem Tachogramm
    # und der Hinweis an HF-Power, LF/HF und DFA α1 — alles aus den Phasen beim Anzeigen
    # gerechnet (`core.atem_auswertung`), nichts davon gespeichert (§7.4).
    atem_box = ft.Column(spacing=6, visible=False)
    atem_datei = atem_pfad(pfad)

    def uebung_name(extra: Mapping[str, Any]) -> str:
        """Der Name der Atemübung aus dem Protokollfeld (Kurzcode → Katalog, auch archivierte
        Übungen); leer, wenn unbekannt — dann steht der Kurzcode."""
        feld = atem_protokoll.feld_lesen(extra)
        code = feld.get("uebung") if feld is not None else None
        if not isinstance(code, str) or not code:
            return ""
        nach_id = {u.id: u for u in state.uebungen.alle(mit_archivierten=True)}
        ids = katalog_aufloesen([code], nach_id)
        return nach_id[ids[0]].name if ids else ""

    def atem_abschnitt_zeilen() -> list[ft.Control]:
        atem = atem_stand["atem"]
        if atem is None:
            return []
        zeilen: list[ft.Control] = []
        for a in sorted(eigene, key=lambda a: a.von_s):
            von, bis = a.rechenbereich(*grenzen())
            k = aa.kennzahlen(
                atem, achse_zu_wand(zeilen_achse, wand, von), achse_zu_wand(zeilen_achse, wand, bis)
            )
            if k.dauer_erfasst_s <= 0:
                continue  # dort wurde nicht erfasst
            texte: list[ft.Control] = [
                ft.Text(a.name, size=12, weight=ft.FontWeight.W_600, max_lines=1),
                ft.Text(aa.zeile_text(k), size=12, opacity=0.8),
            ]
            if not z.nur_puls:  # die Atem-HRV des Abschnitts (B2), eine Zeile
                h = atem_hrv_bereich(von, bis)
                texte.append(
                    ft.Text(
                        aa.atem_hrv_kurz(h), size=12, opacity=0.8, tooltip=aa.winkel_text(h) or None
                    )
                )
            zeilen.append(
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=4, height=14 * len(texte), border_radius=2, bgcolor=a.farbe
                        ),
                        ft.Column(spacing=0, tight=True, expand=True, controls=texte),
                    ],
                )
            )
        return zeilen

    def atem_karte_zeichnen() -> None:
        atem, k = atem_stand["atem"], atem_stand["kennzahlen"]
        if atem is None or k is None:
            atem_box.visible = False
            return
        # Die Atmung aus RR dort, wo der Sensor erfasste — nicht über die ganze Messung
        rr_rate = (
            None
            if z.nur_puls
            else rr_atmung_in(
                [
                    (wand_zu_achse(zeilen_achse, wand, a), wand_zu_achse(zeilen_achse, wand, b))
                    for a, b in atem.erfasst
                ]
            )
        )
        hinweis_lf = atem_hinweis()
        protokoll = atem_protokoll.text(
            atem_protokoll.feld_lesen(rec.extra), uebung_name(rec.extra)
        )
        zeilen: list[ft.Control] = [
            kartentitel("Atmung (Prototyp)"),
            ft.Text(aa.zeile_text(k), size=13),
            ft.Text(
                " · ".join(t for t in (aa.quelle_text(k, rec.geraet), protokoll) if t),
                size=12,
                opacity=0.8,
            ),
            ft.Text(aa.vergleich_text(k.rate, rr_rate), size=12, opacity=0.8),
        ]
        if atem.takt is not None:  # der Takt (T4): Soll gegen Ist, nur genannt
            lo_w, hi_w = (achse_zu_wand(zeilen_achse, wand, g) for g in grenzen())
            zeilen.append(
                ft.Text(
                    aa.takt_text(atem, aa.soll_ist_versatz(atem, lo_w, hi_w)),
                    size=12,
                    color=FARBEN["atemfrequenz"],
                )
            )
        if not z.nur_puls and k.dauer_erfasst_s > 0:  # die Atem-HRV der Messung (B2)
            zeilen.extend(
                atem_hrv_zeilen(atem_hrv_bereich(*grenzen()), 12, soll_hrv_bereich(*grenzen()))
            )
        elif not z.nur_puls and (soll := soll_hrv_bereich(*grenzen())) is not None:
            # Ohne Sensor: die Atem-HRV nur gegen Soll (Phasenlage, Spanne je Soll-Atemzug)
            zeilen.append(ft.Text("Atem-HRV gegen Soll (kein Sensor):", size=12, opacity=0.8))
            zeilen.extend(atem_hrv_zeilen(soll, 12))
        if hinweis_lf:
            zeilen.append(
                ft.Text(
                    f"{hinweis_lf}: LF/HF und {DFA_KURZ} mit Hinweis, HF-Power nicht ausgewiesen.",
                    size=12,
                    color=FARBEN["atemfrequenz"],
                )
            )
        zeilen.extend(atem_abschnitt_zeilen())
        woher = (
            "Soll-Phasen des Taktgebers (kein Sensor)"
            if k.quelle == aa.QUELLE_TAKT
            else "Atemphasen aus dem Beschleunigungssensor, gefunden von "
            f"{atem.prototyp or 'einem Prototyp'} (hrv-core {atem.hrv_core or '–'})"
            + ("; dazu die Soll-Phasen des Taktgebers" if atem.takt is not None else "")
        )
        zeilen.append(
            hinweis(
                f"{woher}; "
                "Atemspanne, Phasenlage (Sekunden ab Einatembeginn) und RR je Phase aus "
                f"hrv_core.prototyp.atem_hrv (hrv-core {hrv_core.__version__}) — nur "
                "beschrieben, nicht bewertet, nichts davon gespeichert."
            )
        )
        atem_box.controls = [karte(*zeilen)]
        atem_box.visible = True

    async def atem_laden_task() -> None:
        try:
            atem = await asyncio.to_thread(atem_laden, atem_datei)
        except Exception as exc:  # kaputtes Beiwerk: sagen, nicht abstürzen
            atem_box.controls = [karte(kartentitel("Atmung (Prototyp)"), ft.Text(str(exc)))]
            atem_box.visible = True
            with contextlib.suppress(Exception):
                atem_box.update()
            return
        if state.route_nummer != ansicht_nummer:
            return
        atem_stand["atem"] = atem
        lo, hi = grenzen()
        atem_stand["kennzahlen"] = atem_kennzahlen(lo, hi)  # mit Abdeckung des Bereichs
        atem_karte_zeichnen()
        with contextlib.suppress(Exception):
            ebenen_zeichnen()  # der Chip „Atmung“ gibt es erst jetzt
            zeichnen()  # Kacheln (Hinweis), Tabellen und Kurven mit dem Beiwerk

    atem_stand["zeichnen"] = atem_karte_zeichnen
    if atem_datei.exists():
        page.run_task(atem_laden_task)

    hf_sicht = HfAuswertungSicht(
        HfKontext(
            page,
            state,
            eintrag,
            rec,
            artefakt=artefakt_maske,
            abschnitte_wand=abschnitte_wand,
            abschnitt_anlegen=abschnitt_aus_vorschlag,
            tempo=tempo_der_strecke,
            abschnitte_moeglich=not z.nur_puls,
            atemlage=lambda: None if z.nur_puls else atemlage(),
        )
    )
    sicht = {"wert": SICHT_HF if z.nur_puls else state.hrv_sicht()}

    def sicht_anwenden() -> None:
        hf_an = sicht["wert"] == SICHT_HF
        hrv_teil.visible = not hf_an
        hf_sicht.zeigen(hf_an)
        with contextlib.suppress(Exception):
            normal_inhalt.update()

    # Die Scrollposition je Sicht (Ben, 30.10.2026: „Die Position in HR/HRV wird gemerkt,
    # dass man gut hin und her wechseln kann“); der Wechsel steht als Knopf oben und rutscht
    # beim Runterscrollen verkleinert in die rechte obere Ecke (`fab`).
    scroll_lage: dict[str, float] = {SICHT_HF: 0.0, SICHT_HRV: 0.0}
    scroll_jetzt = {"px": 0.0}
    FAB_AB_PX = 140.0

    def fab_text() -> str:
        return "HRV" if sicht["wert"] == SICHT_HF else "Herzfrequenz"

    def fab_icon() -> ft.IconData:
        return ft.Icons.SHOW_CHART if sicht["wert"] == SICHT_HF else ft.Icons.FAVORITE_BORDER

    def fab_wechsel(_e: object = None) -> None:
        sicht_waehlen(SICHT_HRV if sicht["wert"] == SICHT_HF else SICHT_HF)

    fab = ft.FloatingActionButton(
        content=fab_text(),
        icon=fab_icon(),
        mini=True,
        visible=False,
        tooltip="Zur anderen Sicht — an der gemerkten Stelle",
        on_click=fab_wechsel,
    )

    def fab_sichtbar() -> bool:
        return scroll_jetzt["px"] > FAB_AB_PX and not m.vollbild and not z.nur_puls

    def fab_nachziehen() -> None:
        fab.content, fab.icon = fab_text(), fab_icon()
        fab.visible = fab_sichtbar()
        with contextlib.suppress(Exception):
            fab.update()

    def bei_scroll(e: ft.OnScrollEvent) -> None:
        ohne_auto_update()  # V1: sonst vergleicht Flet je Scroll-Ereignis die ganze Seite
        scroll_jetzt["px"] = float(getattr(e, "pixels", 0.0) or 0.0)
        scroll_lage[sicht["wert"]] = scroll_jetzt["px"]
        if fab.visible != fab_sichtbar():
            fab.visible = fab_sichtbar()
            with contextlib.suppress(Exception):
                fab.update()

    async def zur_lage(px: float) -> None:
        with contextlib.suppress(Exception):
            await view.scroll_to(offset=px, duration=150)

    def sicht_waehlen(neu: str) -> None:
        if neu == SICHT_HRV and z.nur_puls:
            return
        if neu == sicht["wert"]:
            return
        scroll_lage[sicht["wert"]] = scroll_jetzt["px"]
        sicht["wert"] = neu
        state.hrv_sicht_setzen(neu)
        sicht_knopf.selected = [neu]
        with contextlib.suppress(Exception):
            sicht_knopf.update()
        sicht_anwenden()
        fab_nachziehen()
        page.run_task(zur_lage, scroll_lage[neu])

    sicht_knopf = sicht_wahl(sicht["wert"], sicht_waehlen, hrv_moeglich=not z.nur_puls)
    view.on_scroll = bei_scroll
    view.scroll_interval = 100
    view.floating_action_button = fab
    view.floating_action_button_location = ft.FloatingActionButtonLocation.MINI_END_TOP

    titel_zeichnen()
    zeichnen(aktualisieren=False)
    hrv_teil = ft.Column(
        spacing=12,
        controls=[
            kacheln_box,
            licht_text,
            karte(
                # Wie live (Ben, 21.10.2026): Ablesen, Vollbild, Fenster & Darstellung
                # zweiter von rechts, Menü ⋮ mit Info (was die Farben heißen), Korrektur
                # und den Ansichten
                kartentitel(
                    roh_titel,
                    ablesen_knopf,
                    ft.IconButton(
                        ft.Icons.FULLSCREEN,
                        tooltip="Vollbild (quer): zwei Achsen, Notizen und Abschnitte genau setzen",
                        on_click=lambda: vollbild_umschalten(),
                    ),
                    darstellung_knopf(lambda: darstellung()),
                    analyse.menue,
                ),
                # Sortierung nach der Skizze vom 30.10.2026: Zeitachse und Abschnitte
                # über der Hauptkurve, Ablesen, Editor, Ebenen, Notizen (Klappfeld), dann
                # Bereich und Chips direkt über den Verlaufskurven, die sie steuern
                gruppe("Zeitachse", ft.Row(spacing=4, controls=[breite_wahl, uhr_knopf])),
                abschnitt_block,
                kurvengeste(rr_box),
                ablese_box,
                editor_box,
                gruppe("Ebenen", ebenen_box),
                notiz_platz[0],
                analyse.control,
            ),
            *(
                [
                    karte(
                        kartentitel(
                            f"Übungen · {len(bezuege_liste)}",
                            info_knopf(page, "Einträge in dieser Aufnahme", UEBUNGEN_INFO),
                        ),
                        uebungen_liste(),
                    )
                ]
                if bezuege_liste
                else []
            ),
            nur_mit_intervallen(
                kartentitel(
                    "Korrektur",
                    info_knopf(page, "So funktioniert die Korrektur", KORREKTUR_INFO),
                    regler_knopf(regeln_oeffnen, "Was automatische Korrektur heißt"),
                    ft.TextButton("Alle", on_click=alle_uebernehmen),
                    ft.TextButton("Keine", on_click=keine),
                ),
                ketten_box,
                speichern_knopf,
            ),
        ],
    )
    normal_inhalt = ft.Column(
        spacing=12,
        controls=[
            # Ankerpunkte der Tutorials — sie entstehen erst jetzt, nach dem Lesen der Datei
            # (`tutorial_ui.nachgemeldet` unten)
            tutorial_ui.anker(
                state,
                "aufzeichnung.kopf",
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=4),
                    content=ft.Column(
                        spacing=4, controls=[titel_box, kopf_text, hinweis_text, sidecar_text]
                    ),
                ),
            ),
            tutorial_ui.anker(state, "aufzeichnung.sicht", sicht_knopf, radius=20),
            tutorial_ui.anker(state, "aufzeichnung.herzfrequenz", hf_sicht.control, radius=16),
            hrv_teil,
            atem_box,
            ekg_box,
            diagnose_box,
            ft.Text(f"Datei: {eintrag.file_path}", size=11, opacity=0.5, selectable=True),
        ],
    )
    sicht_anwenden()
    ansicht([normal_inhalt])
    view.on_confirm_pop = zurueck_im_vollbild
    gebaut.append(view)
    zurueck_pruefen()
    tutorial_ui.nachgemeldet(page, state)


# ---------------------------------------------------------------------------
# Zusammenfassungen der ganzen Messung
# ---------------------------------------------------------------------------


def _gesamtwert(
    kennzahl: str,
    td: dict[str, Any],
    frequenz: Callable[[], dict[str, Any] | None],
    nichtlinear: Callable[[], dict[str, Any]],
    nachkomma: int,
) -> tuple[str, str, str]:
    """``(Wert, Einheit, Zusatz)`` einer Kachel über die ganze Messung."""
    einheit = KENNZAHLEN[kennzahl].einheit
    zeit = {
        "hf_rr": "mean_bpm",
        "mean_rr": "mean_rr",
        "rmssd": "rmssd",
        "sdnn": "sdnn",
        "pnnx": "pnn50",
    }
    if kennzahl in zeit:
        return zahl(td.get(zeit[kennzahl]), nachkomma), einheit, ""
    if kennzahl in ("lf_power", "hf_power", "lf_hf", "gipfel", "vlf_power"):
        f = frequenz() or {}
        if kennzahl == "gipfel":
            g = f.get("gipfel_hz")
            return zahl(g * 60 if g else None, 1), einheit, ""
        band = {"lf_power": "lf", "hf_power": "hf", "lf_hf": "lf", "vlf_power": "vlf"}[kennzahl]
        wert = f.get(
            {"lf_power": "lf", "hf_power": "hf", "lf_hf": "lf_hf", "vlf_power": "vlf"}[kennzahl]
        )
        if wert is None and f.get("band_status", {}).get(band) not in (None, BAND_OK):
            return "gesperrt", "", _kurzgrund(f["band_reason"].get(band, ""))
        return zahl(wert, nachkomma), einheit, ""
    n = nichtlinear()
    return zahl(n.get(kennzahl), nachkomma), einheit, ""


def _kurzgrund(grund: str) -> str:
    """„kein Teilstück ≥ 5 min (…)" → „< 5 min" — passt in eine Kachel."""
    if "≥" in grund:
        return "< " + grund.split("≥", 1)[1].split("(")[0].strip()
    return grund[:24]


def _zeilen_tabelle(
    kopf: list[str], zeilen: list[tuple[str, list[str]]], hinweis_text: str = "", ecke: str = ""
) -> ft.Control:
    """Eine kleine Tabelle: erste Spalte Name, dann Werte (rechts fett).

    ``hinweis_text`` nur für das, was die Zahlen einschränkt — Erklärungen stehen hinter
    dem „i“ der Karte (`TABELLE_INFO`). ``ecke``: Text über der Namensspalte.
    """
    breit = len(kopf) > 1
    inhalt: list[ft.Control] = []
    if breit:
        inhalt.append(
            ft.Row(
                controls=[
                    ft.Text(ecke, size=12, opacity=0.6, expand=2),
                    *[ft.Text(k, size=12, opacity=0.6, expand=1) for k in kopf],
                ]
            )
        )
    for name, werte in zeilen:
        inhalt.append(
            ft.Row(
                controls=[
                    ft.Text(name, expand=2),
                    *[
                        ft.Text(
                            w,
                            expand=1,
                            weight=ft.FontWeight.BOLD if i == len(werte) - 1 else None,
                        )
                        for i, w in enumerate(werte)
                    ],
                ]
            )
        )
    if hinweis_text:
        inhalt.append(hinweis(hinweis_text))
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
        border_radius=10,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        content=ft.Column(spacing=4, tight=True, controls=inhalt),
    )


def _zeit_tabelle(
    roh: dict[str, Any] | None,
    korr: dict[str, Any] | None,
    pnn_ms: int,
    ecke: str = "ganze Messung",
) -> ft.Control:
    """Ø HF, Ø RR, RMSSD, SDNN, pNNx, Schläge — roh und korrigiert; ``ecke`` sagt, wofür
    (ganze Messung, Abschnitt, Fenster)."""
    zeilen = [
        ("Ø Herzfrequenz", "mean_bpm", "bpm", 0),
        ("Ø RR", "mean_rr", "ms", 0),
        ("RMSSD", "rmssd", "ms", 1),
        ("SDNN", "sdnn", "ms", 1),
        (f"pNN{pnn_ms}", "pnn50", "%", 1),
        ("Schläge", "n", "", 0),
    ]
    return _zeilen_tabelle(
        ["roh", "korrigiert"],
        [
            (titel_, [f"{_wert(roh, k, n)} {e}".strip(), f"{_wert(korr, k, n)} {e}".strip()])
            for titel_, k, e, n in zeilen
        ],
        ecke=ecke,
    )


def _frequenz_tabelle(f: dict[str, Any] | None, atem_hinweis: str = "") -> ft.Control:
    """``atem_hinweis``: „Atmung < 9/min — liegt im LF-Band“ (Plan Beschleunigung §7.1) — dann
    wird HF-Power nicht ausgewiesen, LF/HF bekommt den Hinweis."""
    if f is None:
        return _zeilen_tabelle(
            [], [], "Für die Frequenzanalyse fehlen gute Schläge (mindestens 60)."
        )

    def band(key: str) -> str:
        if f.get(key) is not None:
            return f"{zahl(f[key])} ms²"
        return "gesperrt" if f["band_status"].get(key) != BAND_OK else "–"

    gipfel = f.get("gipfel_hz")
    atem_band = f.get("atem_band_hz")
    zeilen = [
        ("ULF unter 0,003 Hz", [band("ulf")]),
        ("VLF 0,003–0,04 Hz", [band("vlf")]),
        ("LF 0,04–0,15 Hz", [band("lf")]),
        ("HF 0,15–0,40 Hz", [aa.NICHT_AUSGEWIESEN if atem_hinweis else band("hf")]),
        ("LF/HF", [zahl(f.get("lf_hf"), 2)]),
        # Atemband (B2b): neben den festen Bändern, nie statt — ohne Rate „–“
        (
            f"HF Atemband {aa.atemband_text(atem_band)}" if atem_band else "HF Atemband",
            [f"{zahl(f.get('hf_atem'))} ms²" if atem_band else f"– ({aa.KEINE_RATE})"],
        ),
        ("LF/HF (Atemband)", [zahl(f.get("lf_hf_atem"), 2) if atem_band else "–"]),
        (
            "LF n.u. / HF n.u.",
            [
                # HF n.u. folgt der HF-Power: nicht ausgewiesen, wenn der Hinweis greift (C3)
                f"{zahl(f.get('lf_n'))} % / {aa.NICHT_AUSGEWIESEN}"
                if atem_hinweis
                else f"{zahl(f.get('lf_n'))} / {zahl(f.get('hf_n'))} %"
            ],
        ),
        ("Gipfel", [f"{zahl(gipfel, 2)} Hz · {zahl(gipfel * 60)}/min" if gipfel else "–"]),
    ]
    gruende = [
        f"{b.upper()}: {f['band_reason'][b]}"
        for b in ("ulf", "vlf", "lf", "hf")
        if b in f["band_reason"]
    ]
    text = "Gesperrt — " + "; ".join(gruende) + "." if gruende else ""
    if atem_hinweis:
        text = " ".join(
            t
            for t in (
                text,
                f"{atem_hinweis}: HF-Power und HF n.u. nicht ausgewiesen, LF/HF mit Hinweis.",
            )
            if t
        )
    return _zeilen_tabelle(["ganze Messung"], zeilen, text)


def _nichtlinear_tabelle(
    n: dict[str, Any], optisch: bool, atem_hinweis: str = "", atemlage: str = ""
) -> ft.Control:
    """``atemlage`` (B2b, `hrv_core.atmung.atemlage`): steht als Einordnung unter DFA α1
    („Atmung 9–15/min, spontan“) — Vergleiche nur innerhalb derselben Lage."""
    zeilen = [
        ("SD1", [f"{zahl(n.get('sd1'), 1)} ms"]),
        ("SD2", [f"{zahl(n.get('sd2'), 1)} ms"]),
        ("SD1/SD2", [zahl(n.get("sd1_sd2"), 2)]),
        (DFA_KURZ, [zahl(n.get("dfa_alpha1"), 2)]),
        ("SampEn", [zahl(n.get("sampen"), 2)]),
    ]
    text = "Bei optischen Pulsintervallen nicht belastbar." if optisch else ""
    lage = aa.atemlage_text(atemlage)
    if lage:
        text = " ".join(t for t in (text, f"DFA α1: {lage}.") if t)
    if atem_hinweis:
        text = " ".join(t for t in (text, f"DFA α1: {atem_hinweis}.") if t)
    return _zeilen_tabelle(["ganze Messung"], zeilen, text)


class _Zustand:
    """Was die Detailansicht über die Korrektur weiß — ohne Oberfläche.

    Regeln → Analysebasis → Vorschläge → Auswahl kommen als `Korrekturstand` aus
    hrv-core (`korrektur_laden`, `korrekturstand`); hier liegen Kurvenachsen,
    Zwischenergebnisse und die Auswahl, die die Person ändert. Ändern sich die
    Regeln, entsteht alles dahinter neu (`regeln_setzen`).
    """

    def __init__(self, stand: Korrekturstand) -> None:
        self.rec = stand.rec
        self.gespeichert: list[Korrektur] = []
        self.uebernommen: set[int] = set()
        #: Crop auf der Kurvenachse — ``None`` = die ganze Messung zählt
        self.ausschnitt: tuple[float, float] | None = None
        self._stand_uebernehmen(stand)

    def _stand_uebernehmen(self, stand: Korrekturstand) -> None:
        self._korr: tuple[frozenset[int], Korrigiert] | None = None
        self._gemerkt: dict[str, tuple[Any, Any]] = {}
        self.regeln = stand.regeln
        self.basis = stand.basis
        self.ketten: list[Kette] = stand.ketten
        self.gespeichert = stand.gespeichert
        self.uebernommen = set(stand.uebernommen)
        self._roh = anwenden(self.basis.rec, [])
        # Zeitachse: Herzuhr aller Intervalle — bei der Verity Sense samt der vom
        # Sensor verworfenen, sonst schrumpfte die Messung um deren Dauer.
        self.achse = schlagzeiten(self.basis.rec)
        self.roh_punkte, self.roh_naehte = rohfolge(self.basis.rec)
        # Nur Puls (Ben, 17.10.2026): Ohne ein einziges Intervall bleibt die Herzuhr der
        # Datei bei 0 — dann trägt die Wanduhr die Zeitachse, die Hauptkurve ist der Puls.
        # Ohne Wanduhr (ältere Dateien) wird keine Achse geraten.
        beats = self.basis.rec.beats
        self.nur_puls = (
            not self.basis.rec.hat_rr
            and any(b.hf_bpm > 0 for b in beats)
            and all(b.t_wall_s is not None for b in beats)
        )
        if self.nur_puls:
            self.achse = [float(b.t_wall_s or 0.0) for b in beats]
        self.puls_punkte = [
            (x, float(b.hf_bpm)) for x, b in zip(self.achse, beats, strict=True) if b.hf_bpm > 0
        ]

    def regeln_setzen(self, stand: Korrekturstand) -> None:
        """Neue Regeln (`korrekturstand`): neue Basis und Vorschläge, Auswahl nach der
        Vorauswahl der Regeln — nicht nach dem Sidecar."""
        self._stand_uebernehmen(stand)
        self.uebernommen = vorauswahl(self.ketten, stand.regeln.vorauswahl)

    def korrekturen(self) -> list[Korrektur]:
        return [v for i in sorted(self.uebernommen) for v in self.ketten[i].vorschlag]

    def korrigiert(self) -> Korrigiert:
        """Die korrigierte Reihe — zwischengespeichert, Wischen rechnet sie nicht neu."""
        schluessel = frozenset(self.uebernommen)
        if self._korr is None or self._korr[0] != schluessel:
            self._korr = (schluessel, anwenden(self.basis.rec, self.korrekturen()))
        return self._korr[1]

    def roh_korr(self) -> Korrigiert:
        """Die Reihe ohne jede Korrektur (nur die Nähte der Messung)."""
        return self._roh

    def analyse_korr(self, roh: bool = False) -> Korrigiert:
        """Die Reihe für Kennzahlen — bei Crop nur dessen Ausschnitt (`zuschneiden`)."""
        korr = self.roh_korr() if roh else self.korrigiert()
        if self.ausschnitt is None:
            return korr
        return zuschneiden(korr, korr_zeiten(korr, self.achse), *self.ausschnitt)

    def merken(self, name: str, rechnen: Callable[[], Any]) -> Any:
        """Ergebnis zu Auswahl und Crop — Spektrum und DFA nur bei Änderungen neu."""
        schluessel = (frozenset(self.uebernommen), self.ausschnitt)
        alt = self._gemerkt.get(name)
        if alt is None or alt[0] != schluessel:
            self._gemerkt[name] = (schluessel, rechnen())
        return self._gemerkt[name][1]

    def geaendert(self, gespeicherte_regeln: Korrekturregeln | None) -> bool:
        """Weicht die Auswahl oder die Regel vom Gespeicherten ab?"""

        def schluessel(ks: list[Korrektur]) -> list[tuple[str, int, int]]:
            return sorted((k.op, k.beat_index, k.span()[1]) for k in ks)

        if gespeicherte_regeln is not None and gespeicherte_regeln != self.regeln:
            return True
        return schluessel(self.korrekturen()) != schluessel(self.gespeichert)


__all__ = ["messung_detail_view"]

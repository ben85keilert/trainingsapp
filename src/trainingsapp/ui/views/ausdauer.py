"""Ausdauertraining mit GPS — Reiter „Messung → GPS“ (`ausdauer_inhalt`), Route `/ausdauer`
(dasselbe als eigene Seite, Ziel der Startleiste) und `/ausdauer/<id>` (Auswertung).

Seit 26.10.2026 steht das Training **direkt im Reiter GPS** — Übung, GPS an/aus,
„Training starten“, und läuft eines, seine Zahlen und die Karte (Ben: „Jetzt muss man, um an
GPS ranzukommen, auf ‚Training starten‘ und kommt dann erst zum Menü … Diesen Zwischenschritt
nimm bitte heraus“). Die Seite `/ausdauer` bleibt für die Startleiste und „Öffnen“.

Zur Wahl stehen die **Übungen mit GPS** (Ben, 13.11.2026, ``docs/plan_gps.md`` §12:
`Exercise.gps`, eingeschaltet in „Übung bearbeiten“ → „Sensor“; bis drei als Segmente,
darüber als Liste) — „Gehen“, „Laufen“, „Radfahren“ bringt das Paket „Standard“ mit. Jede
rechnet wie Gehen, Laufen oder Rad (Ben, 14.10.2026: in dieser Reihenfolge) — mit oder ohne
GPS (Laufband, Halle), mit oder ohne Gurt. Gerechnet wird in
`core.strecke.StreckenRechner` (10-m-Schritt, Auto-Pause, Splits), die HRV je
Kilometer in `core.hrv_training`. Diese Ansicht verbindet nur:

- Das Training läuft **als Einheit** (Ben, 17.10.2026; ``docs/plan_einheit.md``,
  Stufe 2): Sein Teil ist `devices.strecke_baustein.StreckeBaustein` — GPS jede
  Sekunde, Kilometer zur Split-Zeit auf eigener Spur. **Training starten** startet
  sofort, zusammen mit allem, was in der Startleiste wartet (Timer für Intervalle);
  **Bereitstellen** legt es dorthin, das GPS sucht schon Empfang. Ist ein Gurt
  verbunden, läuft die **HRV-Aufnahme** mit; lief sie schon, bekommt sie Marken
  und läuft danach weiter.
- An jedem Kilometer ein Ton, eine Vibration und die Notiz „km 3" in der Messung
  (`ui.einheit`). Die Notiz trägt **nie einen Ort**.
- Unter den großen Zahlen zwei Tabellen (Skizze 6, `core.intervalle`): **Intervalle**
  (je Abschnitt des Timers Strecke, Tempo, Ø HF — der laufende fett) und **Kilometer**
  (je vollem Split Zeit, Tempo, Ø HF). Die Auswertung zeigt die Intervalle aus der
  Zeitleiste der Einheit, mit DFA α1 beim EKG-Gurt.
- Nach dem Ende: Strecke (Datei unter ``Strecken/``, Zeile `strecke` mit ihrer
  Einheit), HRV-Aufnahme (wie sonst unter ``Messungen/``) und ein
  **Tagebucheintrag** bei der gewählten Übung (`ui.training.training_eintragen`).

**GPS-Daten werden nie geteilt** (`docs/plan_gps.md`, Abschnitt 0): Die
Ortungen bleiben in ``Strecken/``; hinaus gehen sie nur über „GPX
exportieren", das die Person selbst antippt. HRV-Datei, Notizen,
Tagebucheintrag und Benachrichtigung bleiben ortsfrei.

**DFA α1 ohne Empfehlung** (Abschnitt 6): Verlauf, Zeit je Wertebereich und
Werte je Kilometer, neutral beschriftet — nur mit EKG-Gurt; keine Zonen.

Die Einheit lebt im `AppState` und übersteht Ansichtswechsel; bei ausgeschaltetem
Display hält sie der Vordergrunddienst (Typ ``location``).
"""

from __future__ import annotations

import asyncio
import contextlib
import math
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any, Final

import flet as ft
from hrv_core import herzfrequenz as hz
from hrv_core.korrektur import (
    Korrigiert,
    korr_zeiten,
)
from hrv_core.ppi import schlagzeiten
from hrv_core.recording import Recording
from hrv_core.trends import aktuell, reihe

from trainingsapp.config import datenverzeichnis, streckenverzeichnis
from trainingsapp.core import atem_auswertung as aa
from trainingsapp.core.experimentell import DFA, DFA_KURZ, DFA_LANG, KURZ, mit_hinweis
from trainingsapp.core.forschung import TEMPO_SCHRITT_S, tempo_reihe
from trainingsapp.core.gps_wahl import NIVEAU_NAMEN, GpsWahl
from trainingsapp.core.hf_einstellungen import HfEinstellungen
from trainingsapp.core.hf_profil import HfProfil, bereiche_fuer, grenzen_bpm, wirksames_modell
from trainingsapp.core.hrv_training import (
    dfa_verlauf,
    erholung_in_pause,
    herz_aus_messung,
    hf_reihe,
    werte_zwischen,
    zeit_je_bereich,
)
from trainingsapp.core.intervalle import (
    HerzQuelle,
    HfReihe,
    intervalle,
    strecke_auf_achse,
)
from trainingsapp.core.models import Exercise, HrvRecording, Strecke
from trainingsapp.core.strecke import (
    GEHEN,
    LAUFEN,
    RAD,
    SPORT_NAMEN,
    STILLSTAND_S,
    Punkt,
    Split,
    StreckenRechner,
    rechnen,
    split_laenge_m,
)
from trainingsapp.core.strecke_auswertung import (
    HF_BREITE_BPM,
    PAUSE_MIN_S,
    RUNDE_RADIUS_M,
    Bestwert,
    Pause,
    Runde,
    bestwerte,
    hf_verteilung,
    hoehenprofil,
    pausen,
    runden_erkennen,
    zeit_je_grenze,
    zeit_je_stufe,
)
from trainingsapp.core.strecke_farbe import (
    gestuft,
    gestuft_fest,
    spanne,
    stuecke,
    tempo_s_pro_km,
)
from trainingsapp.core.training_einstellungen import (
    FAERBUNG_HF,
    FAERBUNG_TEMPO,
    HF_BPM,
    HF_WIE_PROFIL,
    KURVE_STRECKE,
    KURVE_ZEIT,
    SPALTEN,
    TEMPO_FEST,
    TEMPO_RELATIV,
    TrainingEinstellungen,
)
from trainingsapp.data.repositories import SettingRepo
from trainingsapp.data.strecken import gpx, jsonl_lesen, kopf_lesen
from trainingsapp.devices.base import Verbindung
from trainingsapp.devices.einheit import Einheitslauf
from trainingsapp.devices.gps import GpsQuelle
from trainingsapp.devices.messlauf import ZWISCHEN_ZUSATZ
from trainingsapp.devices.strecke_baustein import StreckeBaustein
from trainingsapp.ui import einheit as einheit_ui
from trainingsapp.ui import tutorial as tutorial_ui
from trainingsapp.ui.ausrichtung import querformat
from trainingsapp.ui.components.abfahren import Abfahrkurve, Strich
from trainingsapp.ui.components.dialoge import Erledigt, Nachher, reste_dialog, schliessen
from trainingsapp.ui.components.forschung import forschung_fragen
from trainingsapp.ui.components.hf_sicht import stufenfarbe
from trainingsapp.ui.components.karte import hinweis, info_knopf, karte, titel
from trainingsapp.ui.components.karte_strecke import (
    Faerbung,
    GanzeStrecke,
    StreckenKarte,
    faerbung_aus,
    legende,
)
from trainingsapp.ui.components.kuerzen import kuerzen_blatt
from trainingsapp.ui.components.kurve import ACHSE_PX, Reihe, Skala, kurve
from trainingsapp.ui.components.layout import sicher
from trainingsapp.ui.components.tabellen import (
    intervall_tabelle,
    km_tabelle_live,
    km_text,
    live_tabellen,
    tempo_text,
    zahl_text,
    zeit_text,
)
from trainingsapp.ui.components.weg_zeit import Ablesung, weg_zeit_reihen
from trainingsapp.ui.components.weitergeben import weitergeben
from trainingsapp.ui.farben import FARBEN, PAUSE_FARBE, TEMPO_SKALEN
from trainingsapp.ui.state import AppState
from trainingsapp.ui.training import (
    HrvBezug,
    gps_uebung,
    gps_uebungen,
    herz_je_ortung,
    hrv_bezug,
    hrv_laden,
    mit_schlaf,
    nachlauf_der_strecke,
    ortung_zu_wand,
    strecke_gps,
    strecke_name,
    uebung_aendern,
    verwaiste_uebernehmen,
    zeitleiste_und_versatz,
)
from trainingsapp.ui.views.timer import timer_knopf

#: Live-DFA α1 so oft neu rechnen (s)
DFA_ALLE_S = 5.0

SPORT_SYMBOLE = {
    GEHEN: ft.Icons.DIRECTIONS_WALK,
    LAUFEN: ft.Icons.DIRECTIONS_RUN,
    RAD: ft.Icons.DIRECTIONS_BIKE,
}
#: Bis so viele Übungen mit GPS stehen sie als Segmente nebeneinander, darüber als Liste
SEGMENTE_MAX = 3
KEINE_GPS_UEBUNG = (
    "Keine Übung mit GPS. Einschalten: Übung öffnen, Stift, Reiter „Sensor“, Karte „GPS“."
)


def uebung_dialog(
    page: ft.Page,
    uebungen: Sequence[Exercise],
    aktuell: str | None,
    waehlen: Callable[[Exercise], object],
) -> None:
    """Die Übung wechseln — ein Tipp auf das Symbol im Lauf oder in der Auswertung (Ben,
    26.10.2026: als „Laufen“ gestartet, aber Rad gefahren; seit „GPS je Übung“, 13.11.2026,
    stehen hier alle Übungen mit GPS). Die gewählte hat einen Haken; eine andere ruft
    ``waehlen`` und schließt."""
    dialog: ft.AlertDialog

    def wahl(uebung: Exercise) -> Callable[[], None]:
        def handler() -> None:
            schliessen(dialog)
            if uebung.id != aktuell:
                waehlen(uebung)

        return handler

    zeilen: list[ft.Control] = [
        ft.ListTile(
            leading=ft.Icon(SPORT_SYMBOLE.get(u.gps.art, ft.Icons.DIRECTIONS_RUN)),
            title=ft.Text(u.name),
            trailing=ft.Icon(ft.Icons.CHECK) if u.id == aktuell else None,
            on_click=wahl(u),
            data=f"gps_uebung:{u.id}",
        )
        for u in uebungen
    ]
    dialog = ft.AlertDialog(
        title=ft.Text("Übung"),
        content=ft.Column(
            tight=True,
            spacing=0,
            scroll=ft.ScrollMode.AUTO,
            controls=zeilen or [ft.Text(KEINE_GPS_UEBUNG, size=13)],
        ),
        actions=[ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog))],
    )
    page.show_dialog(dialog)


def uebung_knopf(
    page: ft.Page,
    state: AppState,
    sportart: str,
    aktuell: str | None,
    waehlen: Callable[[Exercise], object],
) -> ft.Control:
    """Das Symbol der Rechenart als Knopf, der `uebung_dialog` öffnet."""
    return ft.IconButton(
        SPORT_SYMBOLE.get(sportart, ft.Icons.DIRECTIONS_RUN),
        tooltip="Übung ändern",
        visual_density=ft.VisualDensity.COMPACT,
        on_click=lambda: uebung_dialog(page, gps_uebungen(state), aktuell, waehlen),
    )


# ---------------------------------------------------------------------------
# Verwaiste Streckendateien — Training, das Android mitten im Lauf beendet hat
# ---------------------------------------------------------------------------


def verwaiste_dialog(page: ft.Page, state: AppState) -> ft.AlertDialog:
    """Beim Start: je verwaister Datei „Übernehmen" oder „Löschen" (keine Koordinaten).

    Der Ablauf steckt in `components.dialoge.reste_dialog`, wie bei den
    Crash-Backups der HRV-Aufnahme (`views.messung.backup_dialog`).
    """

    def beschriftung(pfad: Path) -> str:
        kopf = kopf_lesen(pfad) or {}
        art = str(kopf.get("sportart") or "")
        uebung = gps_uebung(state, str(kopf.get("uebung") or ""), art)
        sport = uebung.name if uebung is not None else SPORT_NAMEN.get(art, "Training")
        try:
            wann = datetime.fromisoformat(str(kopf["started_at"])).astimezone()
            return f"{sport} vom {wann:%d.%m.%Y %H:%M}"
        except (KeyError, ValueError):
            return f"{sport} ({pfad.name})"

    def weg(pfad: Path) -> None:
        state.verwaiste_strecken = [p for p in state.verwaiste_strecken if p != pfad]

    async def uebernehmen(pfad: Path) -> Erledigt:
        if not pfad.exists():  # schon erledigt — kein Fehler, nur nichts mehr zu tun
            weg(pfad)
            return Erledigt("Die Strecke war schon weg.")
        strecke = verwaiste_uebernehmen(state, pfad)
        return Erledigt(
            "Training nachgetragen — auch im Tagebuch." if strecke else "Datei war leer."
        )

    def loeschen(pfad: Path) -> Erledigt:
        pfad.unlink(missing_ok=True)
        weg(pfad)
        return Erledigt("Strecke gelöscht.")

    return reste_dialog(
        page,
        titel="Unvollständiges Training gefunden",
        text="Die App wurde während eines Trainings beendet. Die Strecke liegt noch "
        "auf dem Handy — nachtragen (Strecke, Zeit, Tagebuch) oder löschen?",
        offen=lambda: list(state.verwaiste_strecken),
        beschriftung=beschriftung,
        knopf="Übernehmen",
        uebernehmen=uebernehmen,
        loeschen=loeschen,
    )


def _verbunden(state: AppState) -> bool:
    lauf = state.messlauf
    return lauf is not None and lauf.status.verbindung == Verbindung.VERBUNDEN


# ---------------------------------------------------------------------------
# Live
# ---------------------------------------------------------------------------


def _gross(name: str, wert: str, *, einheit: str = "", farbe: str | None = None) -> ft.Control:
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(horizontal=12, vertical=10),
        border_radius=12,
        bgcolor=ft.Colors.with_opacity(0.05, ft.Colors.ON_SURFACE),
        content=ft.Column(
            spacing=0,
            tight=True,
            controls=[
                ft.Text(name, size=12, opacity=0.7),
                ft.Row(
                    spacing=4,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                    controls=[
                        ft.Text(wert, size=28, weight=ft.FontWeight.W_600, color=farbe),
                        ft.Text(einheit, size=12, opacity=0.7),
                    ],
                ),
            ],
        ),
    )


def _training(state: AppState) -> tuple[Einheitslauf, StreckeBaustein] | None:
    """Das laufende Training — Teil ``gps`` der laufenden Einheit."""
    e = einheit_ui.laeuft(state)
    teil = e.teil("gps") if e is not None else None
    if e is None or not isinstance(teil, StreckeBaustein):
        return None
    return e, teil


def training_laeuft(state: AppState) -> bool:
    """Läuft gerade ein Training (Teil ``gps`` der laufenden Einheit)?"""
    return _training(state) is not None


#: Ab so vielen Bytes liest und rechnet die Auswertung die Streckendatei in einem Thread
#: (H80) — etwa eine halbe Stunde Ortungen; darunter gleich beim Aufbau
STRECKE_IM_THREAD = 250_000
#: Die Auswertung des laufenden Trainings: ``/ausdauer/unterwegs`` (A21, Ben 10.11.2026)
UNTERWEGS = "unterwegs"


async def hrv_zwischenstand(state: AppState) -> HrvRecording | None:
    """Die laufende HRV-Aufnahme bis hier als Zwischenstand speichern und eintragen
    (`Messlauf.aufnahme_zwischenstand_async`) — ``None`` ohne Aufnahme.

    Raises:
        OSError: Die Datei ließ sich nicht schreiben.
    """
    from trainingsapp.ui.views.messung import aufnahme_eintragen  # Kreis: messung → ausdauer

    lauf = state.messlauf
    if lauf is None or lauf.aufnahme is None:
        return None
    ergebnis = await lauf.aufnahme_zwischenstand_async(datenverzeichnis())
    if ergebnis is None:
        return None
    return aufnahme_eintragen(state, ergebnis, lauf.subject_id)


async def unterwegs_oeffnen(page: ft.Page, state: AppState) -> None:
    """„Bis hier auswerten“ (Ben, 10.11.2026, A21): das **laufende** Training in der
    Auswertung — Karte, Kilometer, Herzfrequenz und Tempo bis jetzt —, ohne es zu beenden.

    Gespeichert wird vom Training nichts: Die Auswertung liest die Streckendatei, die ohnehin
    mitgeschrieben wird, und eine `Strecke`, die in keiner Tabelle steht
    (`AppState.strecke_unterwegs`). Läuft eine HRV-Aufnahme, entsteht ihr Zwischenstand —
    den ersetzt später die ganze Messdatei."""
    jetzt = _training(state)
    if jetzt is None:
        return
    e, teil = jetzt
    eintrag: HrvRecording | None = None
    try:
        eintrag = await hrv_zwischenstand(state)
    except OSError as fehler:
        page.show_dialog(ft.SnackBar(ft.Text(f"Zwischenstand nicht gespeichert: {fehler}")))
    r = teil.rechner
    datei = ""
    pfad = getattr(teil.ablage, "pfad", None)
    if pfad is not None and pfad.exists():
        with contextlib.suppress(ValueError):
            datei = pfad.relative_to(streckenverzeichnis()).as_posix()
    dauer_s = max(e.dauer_s(), 0.0)
    ende = datetime.now().astimezone()
    start = e.zeitbasis.utc(0.0) if e.zeitbasis is not None else ende - timedelta(seconds=dauer_s)
    state.strecke_unterwegs = Strecke(
        id=UNTERWEGS,
        subject_id=e.subject_id or state.profil.id,
        sportart=teil.sportart,
        exercise_id=teil.uebung_id or None,
        started_at=start,
        ended_at=ende,
        file_path=datei,
        distanz_m=r.distanz_m,
        dauer_s=max(dauer_s, r.dauer_s),
        bewegt_s=r.bewegt_s,
        hoehe_auf_m=r.hoehe_auf_m,
        hoehe_ab_m=r.hoehe_ab_m,
        hrv_recording_id=eintrag.id if eintrag is not None else None,
    )
    if page.route == f"/ausdauer/{UNTERWEGS}":
        state.neu_zeichnen()  # „Neu laden“ in der Auswertung selbst
    else:
        await page.push_route(f"/ausdauer/{UNTERWEGS}")


def _hf(e: Einheitslauf) -> int | None:
    hrv = e.hrv
    if hrv is None:
        return None
    with contextlib.suppress(Exception):
        return hrv.messlauf.live.kennzahlen().hf_bpm
    return None


def _ekg(e: Einheitslauf) -> bool:
    hrv = e.hrv
    profil = hrv.messlauf.profil if hrv is not None else None
    return bool(profil and profil.intervall_quelle == "ekg_rr")


def _beenden_text(e: Einheitslauf, teil: StreckeBaustein) -> str:
    """Was beim Beenden geschieht — die HRV-Messung endet nur, wenn sie mitbegann."""
    saetze = [
        "Strecke und Zeit werden gespeichert." if teil.mit_gps else "Die Zeit wird gespeichert."
    ]
    if e.hrv is not None:
        if e.stoppt_am_ende("hrv"):
            saetze.append("Die HRV-Messung endet und wird gespeichert.")
        else:
            saetze.append("Die HRV-Messung läuft weiter.")
    if (t := e.timer) is not None and not t.lauf.fertig:
        saetze.append("Der Timer endet mit.")
    return " ".join(saetze)


def ausdauer_inhalt(page: ft.Page, state: AppState, *, eingebettet: bool = False) -> ft.Control:
    """Training vorbereiten und starten — läuft eines, die großen Zahlen und die Karte.

    ``eingebettet``: im Reiter „Messung → GPS“ (ohne eigene Titelleiste — der Timer-Knopf
    steht dann in der Karte, und das Ende des Trainings ersetzt keine Route).
    """
    nummer = state.ausdauer_ansicht = state.ausdauer_ansicht + 1
    inhalt = ft.Column(spacing=14)
    zahlen = ft.Column(spacing=8)
    karte_platz = ft.Container()
    pause_text = ft.Text("Auto-Pause", size=13, color=ft.Colors.AMBER_800, visible=False)
    warnung = ft.Text(size=13, color=ft.Colors.ERROR, visible=False)
    strecken_karte: StreckenKarte | None = None
    legende_platz = ft.Container(visible=False)
    legende_stand: dict[str, Any] = {"grenzen": None}
    einst_box: dict[str, TrainingEinstellungen] = {"e": state.training_einstellungen()}
    gross = {"an": False}
    dfa: dict[str, Any] = {"wert": None, "zuletzt": None}
    intervall_platz = ft.Container(visible=False)
    km_platz = ft.Container(visible=False)
    hf_reihe = HfReihe()
    tabellen_stand: dict[str, Any] = {"schluessel": None}

    # -- Bereitstellen und Starten ---------------------------------------------------

    async def quelle_fuer_start() -> tuple[bool, GpsQuelle | None]:
        """Die Ortungsquelle — ``(False, None)``, wenn es so nicht geht (Meldung steht da)."""
        from trainingsapp.ui.views.gps_test import quelle_holen

        if state.gps_test is not None and not state.gps_test.fertig:
            page.show_dialog(ft.SnackBar(ft.Text("Erst den GPS-Test beenden.")))
            return False, None
        if not state.ausdauer_gps:
            return True, None
        quelle = quelle_holen(page, state)
        berechtigung = getattr(quelle, "berechtigung", None)
        if berechtigung is not None and (status := await berechtigung()) != "erteilt":
            page.show_dialog(
                ft.SnackBar(
                    ft.Text(
                        f"Standort {status} — in den Einstellungen des Handys erlauben, "
                        "oder ohne GPS trainieren."
                    )
                )
            )
            return False, None
        return True, quelle

    def gewaehlte_uebung() -> Exercise | None:
        """Die Übung für das nächste Training: die zuletzt gewählte, solange sie GPS hat —
        sonst die erste der Liste (Gehen, Laufen, Rad, darin nach Namen)."""
        uebungen = gps_uebungen(state)
        gewaehlt = next((u for u in uebungen if u.id == state.ausdauer_uebung_id), None)
        gewaehlt = gewaehlt or next(iter(uebungen), None)
        state.ausdauer_uebung_id = gewaehlt.id if gewaehlt is not None else ""
        return gewaehlt

    async def bereitstellen() -> bool:
        """Das Training in die Startleiste — ``True``, wenn es dort steht."""
        if not einheit_ui.platz_frei(state):
            page.show_dialog(
                ft.SnackBar(ft.Text("Es läuft schon eine Einheit — erst oben mit ⏹ beenden."))
            )
            return False
        uebung = gewaehlte_uebung()
        if uebung is None:
            page.show_dialog(ft.SnackBar(ft.Text(KEINE_GPS_UEBUNG)))
            return False
        ok, quelle = await quelle_fuer_start()
        if not ok:
            return False
        try:
            einheit_ui.ausdauer_bereitstellen(page, state, uebung, quelle)
        except Exception as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Training nicht bereitgestellt: {fehler}")))
            return False
        return True

    async def bereitstellen_umschalten() -> None:
        """„Bereitstellen“ — steht es schon bereit, wieder heraus."""
        if einheit_ui.bereitgestellt(state, "gps"):
            einheit_ui.zuruecknehmen(page, state, "gps")
        else:
            await bereitstellen()

    async def neu_bereitstellen() -> None:
        """Übung oder GPS geändert, während das Training bereitsteht: neu hinein."""
        if einheit_ui.bereitgestellt(state, "gps"):
            einheit_ui.zuruecknehmen(page, state, "gps")
            await bereitstellen()

    async def starten() -> None:
        """Sofort los — zusammen mit allem, was in der Startleiste wartet."""
        if not einheit_ui.bereitgestellt(state, "gps") and not await bereitstellen():
            return
        e = einheit_ui.alle_starten(page, state, 0.0)
        if e is not None and state.ausdauer_gps and state.ausdauer_karte:
            karten_hinweis_einmal()

    def karten_hinweis_einmal() -> None:
        """Einmal (nicht je Aufzeichnung, Ben 15.10.2026): Die Karte holt Kacheln online."""
        if state.einstellungen.lesen(SettingRepo.HINWEIS_KARTE, "0") == "1":
            return
        dialog: ft.AlertDialog

        def verstanden() -> None:
            state.einstellungen.setzen(SettingRepo.HINWEIS_KARTE, "1")
            schliessen(dialog)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Karte während des Trainings"),
            content=ft.Text(
                "Die Karte lädt ihre Kacheln von OpenStreetMap. Dabei gehen grobe "
                "Kachelkoordinaten (einige hundert Meter) an deren Server — die Strecke "
                "selbst bleibt auf dem Handy. Wer das nicht will, schaltet „Karte zeigen“ "
                "aus; dann wird nichts geladen."
            ),
            actions=[ft.FilledButton("Verstanden", on_click=verstanden)],
        )
        page.show_dialog(dialog)

    def karte_gewaehlt(e: ft.Event[ft.Switch]) -> None:
        state.ausdauer_karte = bool(e.control.value)

    def beenden_fragen() -> None:
        jetzt = _training(state)
        if jetzt is None:
            return
        e, teil = jetzt
        dialog: ft.AlertDialog

        async def beenden() -> None:
            schliessen(dialog)
            einheit_ui.alle_beenden(state)
            strecke = None
            for _ in range(150):  # gespeichert wird im Takt der Einheit (`ui.einheit`)
                strecke = state.strecken.zur_einheit(e.id)
                if strecke is not None or (state.einheit is not e and e.warnung):
                    break
                await asyncio.sleep(0.1)
            if strecke is None:
                page.show_dialog(ft.SnackBar(ft.Text(e.warnung or "Training nicht gespeichert.")))
                return
            page.show_dialog(ft.SnackBar(ft.Text("Training gespeichert — auch im Tagebuch.")))
            ziel = f"/ausdauer/{strecke.id}"
            if not eingebettet:
                # Die Auswertung tritt an die Stelle des Trainings — Zurück führt nicht
                # wieder auf „Training starten“ (`ui/navigation.py`); im Reiter kommt sie
                # dazu, Zurück führt in den Reiter
                state.ersetzen_bei = ziel
            await page.push_route(ziel)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Training beenden?"),
            content=ft.Text(_beenden_text(e, teil)),
            actions=[
                ft.TextButton("Weiter trainieren", on_click=lambda: schliessen(dialog)),
                ft.FilledButton("Beenden", icon=ft.Icons.STOP, on_click=beenden),
            ],
        )
        page.show_dialog(dialog)

    def kartenhoehe() -> float:
        """Quer: die Karte füllt die Höhe neben den Zahlen; hochkant klein oder groß."""
        if querformat(page):
            return max(220.0, float(page.height or 480) - 120)
        return 460.0 if gross["an"] else 220.0

    def karte_umschalten() -> None:
        gross["an"] = not gross["an"]
        if strecken_karte is not None:
            strecken_karte.karte.height = kartenhoehe()
            with contextlib.suppress(Exception):
                strecken_karte.karte.update()

    def umbauen() -> None:
        """Gedreht (``page.on_resize``): Zahlen und Karte neu anordnen, Karte in neuer Höhe."""
        if state.ausdauer_ansicht != nummer or _training(state) is None:
            return
        zeichnen()
        with contextlib.suppress(Exception):
            page.update()

    # -- Live-Werte ----------------------------------------------------------------

    def dfa_auffrischen(e: Einheitslauf) -> None:
        """Live-DFA α1 alle `DFA_ALLE_S` — nur mit EKG-Gurt, ein Schätzwert ohne Zonen."""
        hrv = e.hrv
        if hrv is None or not _ekg(e):
            dfa["wert"] = None
            return
        jetzt = time.monotonic()
        if dfa["zuletzt"] is not None and jetzt - dfa["zuletzt"] < DFA_ALLE_S:
            return
        dfa["zuletzt"] = jetzt
        with contextlib.suppress(Exception):
            t, rr, naht = hrv.messlauf.live.verlaufsreihe()
            dfa["wert"] = (
                aktuell(t, rr, naht, "dfa_alpha1", 120.0, ende=float(t[-1])) if len(t) else None
            )

    def werte(e: Einheitslauf, teil: StreckeBaustein) -> None:
        r = teil.rechner
        aktuell_ms = r.aktuelles_tempo_ms()
        aktuell_s = 1000.0 / aktuell_ms if aktuell_ms else None
        reihen: list[ft.Control] = [
            ft.Row(
                spacing=8,
                controls=[
                    _gross("Zeit", zeit_text(max(e.dauer_s(), 0.0))),
                    _gross("Strecke", km_text(r.distanz_m).removesuffix(" km"), einheit="km")
                    if teil.mit_gps
                    else _gross("Strecke", "–"),
                ],
            )
        ]
        if teil.mit_gps:
            reihen.append(
                ft.Row(
                    spacing=8,
                    controls=[
                        _gross("Tempo", tempo_text(teil.sportart, aktuell_s)),
                        _gross(
                            "Ø Tempo",
                            tempo_text(
                                teil.sportart, _oe_tempo(r, einst_box["e"].tempo_mit_pausen)
                            ),
                        ),
                    ],
                )
            )
        if e.hrv is not None:
            hf_zeile: list[ft.Control] = [
                _gross("Herzfrequenz", zahl_text(_hf(e)), einheit="bpm", farbe=ft.Colors.RED_400)
            ]
            if _ekg(e):
                hf_zeile.append(_gross(f"{DFA} ({KURZ}, Schätzwert)", zahl_text(dfa["wert"], 2)))
            reihen.append(ft.Row(spacing=8, controls=hf_zeile))
        zahlen.controls = reihen
        pause_text.visible = teil.mit_gps and r.pausiert and r.distanz_m > 0
        meldung = teil.warnung or e.warnung
        if meldung is None and teil.quelle is not None and teil.quelle.meldung:
            meldung = f"GPS: {teil.quelle.meldung}"
        warnung.value = meldung or ""
        warnung.visible = bool(meldung)
        tabellen(e, teil)

    def tabellen(e: Einheitslauf, teil: StreckeBaustein) -> None:
        """„Intervalle (vom Timer)“ und „Kilometer (vom GPS)“ — neu gebaut nur, wenn sich
        eine angezeigte Zahl ändert."""
        stand = live_tabellen(e, hf_reihe, mit_pausen=einst_box["e"].tempo_mit_pausen)
        runden, km = stand.runden, stand.km
        schluessel = stand.schluessel()
        if schluessel == tabellen_stand["schluessel"]:
            return
        tabellen_stand["schluessel"] = schluessel
        intervall_platz.content = (
            karte(
                titel("Intervalle (vom Timer)"),
                intervall_tabelle(runden, teil.sportart, strecke=stand.strecke, hf=stand.herz),
            )
            if runden
            else None
        )
        intervall_platz.visible = bool(runden)
        km_platz.content = (
            karte(
                titel("Kilometer (vom GPS)" if teil.sportart != RAD else "Je 5 Kilometer (GPS)"),
                km_tabelle_live(km, teil.sportart, hf=stand.herz),
            )
            if km
            else None
        )
        km_platz.visible = bool(km)

    def faerben(teil: StreckeBaustein) -> None:
        """Die Live-Linie in Tempofarbe und die Legende darunter — nur nach Tempo (die
        Herzfrequenz kommt in der Auswertung dazu); einfarbig, wenn ausgeschaltet."""
        if strecken_karte is None:
            return
        e_t = einst_box["e"]
        if e_t.faerbung != FAERBUNG_TEMPO or not teil.rechner.teilstuecke:
            strecken_karte.faerben(None)
            legende_platz.visible = False
            legende_stand["grenzen"] = None
            return
        faerbung, grenzen = _tempo_faerbung(teil.rechner.teilstuecke, e_t)
        strecken_karte.faerben(faerbung)
        gerundet = tuple(round(g, 2) for g in grenzen) if grenzen is not None else None
        if gerundet != legende_stand["grenzen"]:
            legende_stand["grenzen"] = gerundet
            legende_platz.content = _tempo_legende(e_t, teil.sportart, grenzen)
            legende_platz.visible = legende_platz.content is not None

    def uebung_wechseln(uebung: Exercise) -> None:
        """Mitten im Lauf (Ben, 26.10.2026; seit „GPS je Übung“ die Übung statt der
        Sportart) — Baustein, Benachrichtigung, Karte."""
        jetzt = _training(state)
        if jetzt is None:
            return
        jetzt[1].uebung_setzen(uebung.id, uebung.name, uebung.gps.art)
        state.ausdauer_uebung_id = uebung.id
        einheit_ui.melden(state)
        zeichnen()
        page.update()

    def zeichnen() -> None:
        nonlocal strecken_karte
        einst_box["e"] = state.training_einstellungen()
        jetzt = _training(state)
        if jetzt is not None:
            e, teil = jetzt
            werte(e, teil)
            strecken_karte = None
            karte_platz.content = None
            zahlen_karte = karte(
                ft.Row(
                    controls=[
                        uebung_knopf(
                            page, state, teil.sportart, teil.uebung_id or None, uebung_wechseln
                        ),
                        titel(f"{teil.name} läuft"),
                        pause_text,
                    ],
                ),
                zahlen,
                warnung,
                ft.Row(
                    spacing=8,
                    wrap=True,
                    controls=[
                        ft.FilledButton("Beenden", icon=ft.Icons.STOP, on_click=beenden_fragen),
                        ft.TextButton(
                            "Bis hier auswerten",
                            icon=ft.Icons.INSIGHTS,
                            tooltip="Karte, Kilometer, Herzfrequenz und Tempo bis jetzt — "
                            "das Training läuft weiter",
                            on_click=lambda: page.run_task(unterwegs_oeffnen, page, state),
                            data="bis_hier",
                        ),
                    ],
                ),
                ft.Switch(
                    label="Karte zeigen (Kacheln von OpenStreetMap)",
                    value=state.ausdauer_karte,
                    on_change=karte_gewaehlt,
                )
                if teil.mit_gps
                else ft.Container(),
                hinweis(
                    "Display darf aus sein — die Benachrichtigung zeigt Strecke, Zeit und "
                    "Herzfrequenz. An jedem Kilometer ein Ton. Was mitläuft (Timer, HRV), "
                    "steht oben in der Leiste; Runden und Kilometer stehen unten in "
                    "Tabellen und als Marken in der HRV-Messung."
                ),
            )
            if querformat(page) and teil.mit_gps and state.ausdauer_karte:
                # Quer (Ben, 15.10.2026): Zahlen und Tabellen links, die Karte rechts in
                # voller Höhe
                inhalt.controls = [
                    ft.Row(
                        spacing=14,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            ft.Container(
                                width=min(360.0, float(page.width or 900) * 0.42),
                                content=ft.Column(
                                    spacing=12, controls=[zahlen_karte, intervall_platz, km_platz]
                                ),
                            ),
                            ft.Container(expand=True, content=karte_platz),
                        ],
                    )
                ]
            else:
                inhalt.controls = [zahlen_karte, intervall_platz, km_platz, karte_platz]
            return
        bereit = einheit_ui.bereitgestellt(state, "gps")
        # Eine Einheit ohne Training läuft schon — eine für sich laufende Messung blockiert
        # nicht, sie kommt mit (`platz_machen`)
        andere = None if einheit_ui.platz_frei(state) else einheit_ui.laeuft(state)
        vorbereitet = einheit_ui.in_vorbereitung(state)
        uebungen = gps_uebungen(state)
        gewaehlt = gewaehlte_uebung()
        sportwahl: ft.Control
        if gewaehlt is None:
            sportwahl = hinweis(KEINE_GPS_UEBUNG)
        elif len(uebungen) <= SEGMENTE_MAX:
            sportwahl = ft.SegmentedButton(
                selected=[gewaehlt.id],
                show_selected_icon=False,
                segments=[
                    ft.Segment(
                        value=u.id,
                        label=ft.Text(u.name),
                        icon=ft.Icon(SPORT_SYMBOLE.get(u.gps.art, ft.Icons.DIRECTIONS_RUN)),
                    )
                    for u in uebungen
                ],
                on_change=sport_gewaehlt,
                data="gps_uebung",
            )
        else:  # mehr, als nebeneinander passen: ein Knopf mit dem Namen, dahinter die Liste
            sportwahl = ft.OutlinedButton(
                gewaehlt.name,
                icon=SPORT_SYMBOLE.get(gewaehlt.gps.art, ft.Icons.DIRECTIONS_RUN),
                tooltip="Übung wählen",
                on_click=lambda: uebung_dialog(page, uebungen, gewaehlt.id, uebung_gewaehlt),
                data="gps_uebung",
            )
        gps_schalter = ft.Switch(
            label="Mit GPS (aus: Laufband, Halle)",
            value=state.ausdauer_gps,
            on_change=gps_gewaehlt,
        )
        karte_schalter = ft.Switch(
            label="Karte zeigen (Kacheln von OpenStreetMap)",
            value=state.ausdauer_karte,
            on_change=karte_gewaehlt,
            visible=state.ausdauer_gps,
        )
        knoepfe = ft.Row(
            spacing=8,
            controls=[
                ft.FilledButton(
                    "Training starten",
                    icon=ft.Icons.PLAY_ARROW,
                    on_click=starten,
                    disabled=andere is not None or gewaehlt is None,
                    expand=True,
                ),
                ft.FilledTonalButton(
                    "Bereitgestellt", icon=ft.Icons.CHECK, on_click=bereitstellen_umschalten
                )
                if bereit
                else ft.OutlinedButton(
                    "Bereitstellen",
                    icon=ft.Icons.HOURGLASS_TOP,
                    on_click=bereitstellen_umschalten,
                    disabled=andere is not None or gewaehlt is None,
                ),
            ],
        )
        if andere is not None:
            dazu = "Es läuft schon eine Einheit — erst oben mit ⏹ beenden."
        elif vorbereitet is not None and any(t.art != "gps" for t in vorbereitet.teile):
            dazu = "„Training starten“ startet alles aus der Startleiste mit."
        else:
            dazu = (
                "Noch etwas dazu? Über ⏱ den Timer öffnen und dort „Bereitstellen“ tippen — "
                "er kommt in die Startleiste, und alles startet gemeinsam."
            )
        inhalt.controls = [
            tutorial_ui.anker(
                state,
                "gps.training",
                karte(
                    titel(
                        "Training", *([timer_knopf(page, state, "ausdauer")] if eingebettet else [])
                    ),
                    sportwahl,
                    gps_schalter,
                    karte_schalter,
                    geraet_zeile(),
                    knoepfe,
                    hinweis(dazu),
                ),
                radius=16,
            ),
            tutorial_ui.anker(
                state,
                "gps.hinweis",
                hinweis(
                    "Die Strecke bleibt auf dem Handy (Ordner „Strecken“) — nicht im "
                    "Messungs-Export, nie in einer Synchronisation. Hinaus geht sie nur, "
                    "wenn du in der Auswertung „GPX exportieren“ tippst. Nur die Karte holt "
                    "ihre Kacheln online (abschaltbar)."
                ),
                radius=8,
            ),
        ]

    def geraet_zeile() -> ft.Control:
        lauf = state.messlauf
        if not _verbunden(state):
            return hinweis(
                "Ohne Gurt: Strecke und Zeit. Im Reiter „Messung“ unter „Live“ einen Gurt "
                "verbinden, dann laufen Herzfrequenz und HRV mit."
            )
        name = lauf.geraet_name if lauf is not None else ""
        optisch = bool(lauf and lauf.profil and lauf.profil.intervall_quelle != "ekg_rr")
        if optisch:
            return hinweis(
                f"{name}: Herzfrequenz und HRV laufen mit. Achtung — optisch steht die "
                "Herzfrequenz bei Bewegung oft still (Polar), und HRV gibt es nur in Ruhe. "
                "Für das Training besser den Brustgurt (H10)."
            )
        if lauf is not None and lauf.aufnahme is not None:
            return hinweis(
                f"{name}: Die HRV-Messung läuft schon — sie bekommt Marken je km und "
                "läuft nach dem Training weiter."
            )
        return hinweis(f"{name}: Herzfrequenz, HRV und {DFA_LANG} laufen mit.")

    def sport_gewaehlt(e: ft.Event[ft.SegmentedButton]) -> None:
        if e.control.selected:
            state.ausdauer_uebung_id = str(e.control.selected[0])
            page.run_task(neu_bereitstellen)

    def uebung_gewaehlt(uebung: Exercise) -> None:
        """Aus der Liste (mehr als `SEGMENTE_MAX` Übungen mit GPS)."""
        state.ausdauer_uebung_id = uebung.id
        page.run_task(neu_bereitstellen)
        zeichnen()
        with contextlib.suppress(Exception):
            page.update()

    def gps_gewaehlt(e: ft.Event[ft.Switch]) -> None:
        state.ausdauer_gps = bool(e.control.value)
        page.run_task(neu_bereitstellen)
        zeichnen()
        with contextlib.suppress(Exception):
            page.update()

    # -- Takt der Anzeige ------------------------------------------------------------

    async def ticker() -> None:
        nonlocal strecken_karte
        route = state.route_nummer  # die Ansicht verlassen → nicht mehr für sie zeichnen (H35)
        while state.ausdauer_ansicht == nummer and state.route_nummer == route:
            jetzt = _training(state)
            if jetzt is None:
                return
            e, teil = jetzt
            if state.im_vordergrund:
                dfa_auffrischen(e)
                werte(e, teil)
                punkte = teil.rechner.punkte
                if not state.ausdauer_karte and strecken_karte is not None:
                    strecken_karte = None
                    karte_platz.content = None
                if punkte and strecken_karte is None and state.ausdauer_karte:
                    strecken_karte = StreckenKarte(punkte[-1], hoehe=kartenhoehe())
                    karte_platz.content = karte(
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                titel("Karte"),
                                ft.IconButton(
                                    ft.Icons.OPEN_IN_FULL,
                                    tooltip="Karte groß oder klein",
                                    on_click=lambda: karte_umschalten(),
                                    visible=not querformat(page),  # quer ist sie schon groß
                                ),
                            ],
                        ),
                        strecken_karte.karte,
                        legende_platz,
                    )
                folgen = strecken_karte.nachziehen(punkte) if strecken_karte else False
                if folgen:
                    faerben(teil)
                with contextlib.suppress(Exception):
                    page.update()
                if folgen and strecken_karte is not None:
                    with contextlib.suppress(Exception):
                        await strecken_karte.folgen(punkte[-1])
            await asyncio.sleep(1.0)

    zeichnen()
    state.groesse_beobachter["ausdauer"] = umbauen
    if _training(state) is not None:
        page.run_task(ticker)
    return inhalt


def ausdauer_view(page: ft.Page, state: AppState) -> ft.View:
    """Das Training als eigene Seite — Ziel der Startleiste und von „Öffnen“."""
    inhalt = ausdauer_inhalt(page, state)
    jetzt = _training(state)
    return ft.View(
        route="/ausdauer",
        appbar=ft.AppBar(
            title=ft.Text(jetzt[1].name if jetzt is not None else "Ausdauer"),
            actions=[timer_knopf(page, state, "ausdauer_seite")],
        ),
        scroll=ft.ScrollMode.AUTO,
        padding=16,
        controls=[sicher(inhalt, expand=False)],
    )


# ---------------------------------------------------------------------------
# Auswertung
# ---------------------------------------------------------------------------


def _oe_tempo(r: StreckenRechner | None, mit_pausen: bool) -> float | None:
    """Ø Tempo (s/km) über die Bewegungszeit oder die Echtzeit mit Pausen."""
    if r is None or r.distanz_m < 10:
        return None
    return (r.dauer_s if mit_pausen else r.bewegt_s) / (r.distanz_m / 1000.0)


def _tempo_faerbung(
    teilstuecke: Sequence[Sequence[Punkt]], e: TrainingEinstellungen
) -> tuple[Faerbung, tuple[float, float] | None]:
    """Die Linie in Stücken nach Tempo (`core.strecke_farbe`) in den Farben der Skala."""
    st = stuecke(teilstuecke, lambda p: p.tempo_ms)
    grenzen = spanne(st)
    return faerbung_aus(st, e.skala, grenzen), grenzen


def _hf_faerbung(
    teilstuecke: Sequence[Sequence[Punkt]], herz: Mapping[float, int], e: TrainingEinstellungen
) -> tuple[Faerbung, tuple[float, float] | None]:
    """Dasselbe nach Herzfrequenz — ``herz``: Ortungszeit → Schläge/min."""
    st = stuecke(teilstuecke, lambda p: herz.get(p.t), stand=None)
    grenzen = spanne(st)
    return faerbung_aus(st, e.skala, grenzen), grenzen


def _tempo_legende(
    e: TrainingEinstellungen, sportart: str, grenzen: tuple[float, float] | None
) -> ft.Control | None:
    if grenzen is None:
        return None
    langsam, schnell = grenzen
    return legende(
        e.skala,
        f"langsam {tempo_text(sportart, tempo_s_pro_km(langsam))}",
        f"schnell {tempo_text(sportart, tempo_s_pro_km(schnell))}",
    )


def _hf_legende(e: TrainingEinstellungen, grenzen: tuple[float, float] | None) -> ft.Control | None:
    if grenzen is None:
        return None
    return legende(e.skala, f"{grenzen[0]:.0f}", f"{grenzen[1]:.0f} bpm", titel="Herzfrequenz")


#: Spaltenköpfe der Tabelle „Je Kilometer“ — Tempo je Sportart
_SPALTEN_KOPF = {
    "zeit": "Zeit",
    "hf": "Ø HF",
    "dfa": DFA_KURZ,
    "hoehe_auf": "↑ m",
    "hoehe_ab": "↓ m",
    "pause": "Pause",
}


#: Was aus einer geladenen HRV-Aufnahme schon gerechnet ist — je Aufnahme (ihr `Korrigiert`)
#: ein Merkzettel. DFA-Verlauf und die Werte je Kilometer kosten bei langen Messungen Sekunden
#: (1 h: 2,4 s, 3 h: 11 s am Rechner); sie werden im Thread vorgerechnet (`hrv_vorrechnen`)
#: und beim Zeichnen nur noch nachgeschlagen — auch nach „mit/ohne Pausen“ (H67).
_GERECHNET: dict[int, tuple[Any, dict[Any, Any]]] = {}


def _merkzettel(korr: Korrigiert) -> dict[Any, Any]:
    eintrag = _GERECHNET.get(id(korr))
    if eintrag is None or eintrag[0] is not korr:
        while len(_GERECHNET) >= 3:  # die letzten Auswertungen reichen
            _GERECHNET.pop(next(iter(_GERECHNET)))
        eintrag = (korr, {})
        _GERECHNET[id(korr)] = eintrag
    return eintrag[1]


def _km_werte(
    rec: Recording, korr: Korrigiert, von: float, bis: float, dfa: bool
) -> dict[str, Any]:
    zettel = _merkzettel(korr)
    schluessel = ("km", round(von, 3), round(bis, 3), bool(dfa))
    if schluessel not in zettel:
        zettel[schluessel] = werte_zwischen(rec, korr, von, bis, dfa=dfa)
    werte: dict[str, Any] = zettel[schluessel]
    return werte


def _dfa_punkte(rec: Recording, korr: Korrigiert) -> Any:
    zettel = _merkzettel(korr)
    if "dfa" not in zettel:
        zeiten = korr_zeiten(korr, schlagzeiten(rec))
        t, rr, naht = reihe(zeiten, korr.rr_ms, korr.breaks)
        korrigiert = [z for z, f in zip(zeiten, korr.flag, strict=True) if f != "orig"]
        zettel["dfa"] = dfa_verlauf(t, rr, naht, korrigiert)
    return zettel["dfa"]


def hrv_vorrechnen(
    hrv: tuple[Recording, Korrigiert] | None,
    splits: Sequence[Split],
    bezug: HrvBezug | None,
    ekg: bool,
) -> None:
    """DFA-Verlauf und Werte je Kilometer vorab — **im Thread** nach dem Laden (H67), damit
    `fuellen` nur noch zeichnet. Ohne EKG-Gurt gibt es keinen DFA-Teil."""
    if hrv is None:
        return
    rec, korr = hrv
    if ekg:
        _dfa_punkte(rec, korr)
    for sp in splits:
        von, bis = ortung_zu_wand(bezug, rec, sp.t_start), ortung_zu_wand(bezug, rec, sp.t_ende)
        if von is not None and bis is not None:
            _km_werte(rec, korr, von, bis, ekg)
            if ekg:
                _km_werte(rec, korr, von, bis, False)


def _km_tabelle(
    strecke: Strecke,
    splits: Sequence[Split],
    hrv: tuple[Recording, Korrigiert] | None,
    ekg: bool,
    bezug: HrvBezug | None = None,
    einst: TrainingEinstellungen | None = None,
) -> ft.Control:
    """„Je Kilometer“ (Ben, 26.10.2026): Zeit = Gesamtzeit am Ende des Kilometers, Tempo
    ohne oder mit Pausen (`TrainingEinstellungen.tempo_mit_pausen`), Spalten wählbar;
    DFA α1 nur mit EKG-Gurt."""
    e = einst if einst is not None else TrainingEinstellungen()
    spalten = [s for s in SPALTEN if e.zeigt(s) and (s != "dfa" or ekg)]
    tempo_kopf = "km/h" if strecke.sportart == RAD else "/km"
    kopf = ["km"] + [tempo_kopf if s == "tempo" else _SPALTEN_KOPF[s] for s in spalten]
    zeilen = [kopf]
    bisher = 0.0
    anfang = splits[0].t_start if splits else 0.0
    for sp in splits:
        bisher += sp.distanz_m
        voll = abs(sp.distanz_m - split_laenge_m(strecke.sportart)) < 1
        hf = alpha = None
        if hrv is not None and ("hf" in spalten or "dfa" in spalten):
            rec, korr = hrv
            von, bis = ortung_zu_wand(bezug, rec, sp.t_start), ortung_zu_wand(bezug, rec, sp.t_ende)
            if von is not None and bis is not None:
                w = _km_werte(rec, korr, von, bis, ekg and "dfa" in spalten)
                hf, alpha = w["mean_bpm"], w["dfa_alpha1"]
        werte = {
            "zeit": zeit_text(sp.t_ende - anfang),
            "tempo": _tempo_kurz(strecke.sportart, sp.tempo(mit_pausen=e.tempo_mit_pausen)),
            "hf": zahl_text(hf),
            "dfa": zahl_text(alpha, 2),
            "hoehe_auf": zahl_text(sp.hoehe_auf_m),
            "hoehe_ab": zahl_text(sp.hoehe_ab_m),
            "pause": zeit_text(sp.pause_s) if sp.pause_s >= 1 else "–",
        }
        zeilen.append([zahl_text(bisher / 1000, 0 if voll else 2)] + [werte[s] for s in spalten])
    return ft.Column(
        spacing=2,
        controls=[
            ft.Row(
                spacing=4,
                controls=[
                    ft.Text(
                        zelle,
                        expand=1,
                        size=12 if i == 0 else 13,
                        weight=ft.FontWeight.W_600 if i == 0 else None,
                        opacity=0.7 if i == 0 else 1.0,
                        text_align=ft.TextAlign.RIGHT if j else ft.TextAlign.LEFT,
                    )
                    for j, zelle in enumerate(zeile)
                ],
            )
            for i, zeile in enumerate(zeilen)
        ],
    )


def _tempo_kurz(sportart: str, s_pro_km: float | None) -> str:
    """Tempo ohne Einheit — die steht im Kopf."""
    return tempo_text(sportart, s_pro_km).removesuffix(" /km").removesuffix(" km/h")


#: Nach Strecke: weniger Weg (m) in ± so vielen Sekunden heißt „steht“
STAND_FENSTER_S: Final[float] = 5.0
STAND_WEG_M: Final[float] = 3.0
#: Weiter (s) liegen die Uhr des Handys und die des Empfängers nicht auseinander — sonst
#: zählt die Zeitachse ab der ersten Ortung
UHREN_ABSTAND_MAX_S: Final[float] = 3600.0

#: Wahl der Karte „Zeit je Herzfrequenz“: Modell des Profils → Beschriftung des Knopfs
HF_WAHL: Final[dict[str, str]] = {
    hz.MODELL_DREI: "3",
    hz.MODELL_ACSM: "5",
    hz.MODELL_CLUSTER: "10",
    HF_BPM: "bpm",
}
HF_OHNE_PROFIL = (
    "Für Bereiche fehlen Ruhe-HF oder HFmax (Einstellungen → Herzfrequenz) — bis dahin "
    "Schritte von zehn Schlägen."
)

WEG_ZEIT_INFO = (
    "Die zurückgelegte Strecke über die Zeit: Je steiler, desto schneller; eine Pause ist "
    "ein waagrechtes Stück. Anders als auf der Karte liegt hier nie etwas übereinander — "
    "auch nicht bei mehreren Runden.\n\n"
    "- **Farben** wie auf der Karte (Tempo oder Herzfrequenz, Einstellungen → Training).\n"
    "- **Tippen oder ziehen** setzt einen Strich — in dieser Kurve, in „Herzfrequenz und "
    "Tempo“ und im Höhenprofil derselbe. Darunter stehen Zeit, Strecke, Tempo, "
    "Herzfrequenz und Höhe an dieser Stelle, auf der Karte zeigt ein Marker den Ort.\n"
    "- **Bestwerte, Runden und Pausen** setzen den Strich per Tipp an ihren Anfang.\n"
    "- **Die Schere** oben kürzt das Training am Strich (ohne Strich: an der letzten "
    "Bewegung)."
)


def _reihe_mit_naehten(punkte: Sequence[tuple[float, float] | None], farbe: str) -> Reihe:
    """Eine Linie, die an ``None`` abreißt (Lücke, Pause)."""
    werte: list[tuple[float, float]] = []
    naehte: list[int] = []
    offen = False
    for p in punkte:
        if p is None:
            offen = bool(werte)
            continue
        if offen and werte:
            naehte.append(len(werte))
            offen = False
        werte.append(p)
    return Reihe(werte, farbe=farbe, naehte=naehte)


@dataclass(frozen=True, slots=True)
class _Kurve:
    """Eine Kurve der Auswertung, die sich abfahren lässt (`components.abfahren`)."""

    #: baut die Kurve; bekommt die zusätzlichen Reihen (den Strich)
    bauen: Callable[[list[Reihe]], ft.Control]
    x_von: float
    x_bis: float
    #: x der Kurve → Ortungszeit (UTC-Sekunden) und zurück
    t_aus_x: Callable[[float], float | None]
    x_aus_t: Callable[[float], float | None]
    #: rechts steht eine zweite Werteachse
    rechts: bool = False


def _hf_tempo_teil(
    hrv: tuple[Recording, Korrigiert] | None,
    r: StreckenRechner | None,
    bezug: HrvBezug | None,
    strecke: Strecke,
    e: TrainingEinstellungen,
) -> _Kurve | None:
    """Die Kurve „Herzfrequenz und Tempo“ (Ben, 26.10.2026): links Herzfrequenz, rechts
    Tempo, x = Minuten seit Start oder Kilometer (`TrainingEinstellungen.kurve_x`). Kein
    RR — dafür der Knopf zur HRV-Auswertung. **Ohne HRV-Aufnahme** das Tempo allein (Ben,
    12.11.2026: „Zeit-Geschwindigkeit-Kurve auch“)."""
    herz: list[tuple[float, float]] = []
    rec: Recording | None = None
    if hrv is not None:
        rec, korr = hrv
        herz = hf_reihe(rec, korr, 5.0)
    if not herz and (r is None or r.erste is None):
        return None
    start_utc = strecke.started_at.timestamp()
    if bezug is not None and bezug.beginn_s is not None:
        beginn = bezug.beginn_s
    elif rec is not None and rec.start_utc:
        beginn = (strecke.started_at - rec.start_utc).total_seconds()
    else:
        beginn = 0.0
    nach_strecke = e.kurve_x == KURVE_STRECKE and r is not None
    # Beide Kurven decken genau das Training ab (Ben, 26.10.2026: die HRV lief vorher
    # und nachher weiter — nach Zeit endete das Tempo weit vor dem rechten Rand, nach
    # Strecke stapelte sich die Herzfrequenz davor bei 0 km und danach beim letzten km,
    # weil `stand_bei` außerhalb der Ortungen den Rand meldet).
    dauer_s = max(
        (strecke.ended_at - strecke.started_at).total_seconds()
        if strecke.ended_at is not None
        else 0.0,
        strecke.dauer_s,
    )
    ende_min = dauer_s / 60.0 if dauer_s > 0 else None
    ortung_von = r.erste.t if r is not None and r.erste is not None else None
    ortung_bis = r.letzter.t if r is not None and r.letzter is not None else None
    # Der Nullpunkt der Zeitachse auf der Uhr der Ortungen: der Start des Trainings — geht
    # die Uhr des Handys weit neben der des Empfängers, die erste Ortung (sonst läge alles
    # außerhalb der Achse)
    null_t = start_utc
    if ortung_von is not None and abs(ortung_von - start_utc) > UHREN_ABSTAND_MAX_S:
        null_t = ortung_von
    if nach_strecke and r is not None:
        x_ende: float | None = max(r.distanz_m, strecke.distanz_m) / 1000.0 or None
    else:
        x_ende = ende_min

    def x_ortung(t: float) -> float | None:
        """Ortungszeit (UTC) → x: Minuten seit Start oder km; außerhalb des Trainings
        ``None``."""
        if not nach_strecke:
            x = (t - null_t) / 60.0
            return x if x >= 0 and (ende_min is None or x <= ende_min) else None
        if ortung_von is None or ortung_bis is None or not ortung_von <= t <= ortung_bis:
            return None
        stand = r.stand_bei(t) if r is not None else None
        return stand[0] / 1000.0 if stand is not None else None

    def t_aus_x(x: float) -> float | None:
        """Die Umkehrung für den Strich: über der Strecke die erste Zeit an dieser Stelle."""
        if not nach_strecke:
            return null_t + x * 60.0
        return r.zeit_bei(x * 1000.0) if r is not None else None

    def steht(t: float) -> bool:
        """Nach Strecke: In einer Pause kommt kein Weg dazu — alle Werte lägen auf einer
        Stelle übereinander (Ben, 12.11.2026). Die Kurve reißt dort ab."""
        vor = r.stand_bei(t - STAND_FENSTER_S) if r is not None else None
        nach = r.stand_bei(t + STAND_FENSTER_S) if r is not None else None
        return vor is not None and nach is not None and nach[0] - vor[0] < STAND_WEG_M

    def x_wand(w: float) -> float | None:
        # Dieselbe Uhr wie das Tempo: die der Ortungen, mit dem Tiefschlaf des Handys
        # (`HrvBezug.schlaf`) — vorher lief die Herzfrequenz auf der App-Uhr und driftete
        if (
            not nach_strecke
            and bezug is not None
            and bezug.verschiebung_s is None
            and bezug.beginn_s is not None
        ):
            return (w - beginn) / 60.0  # Einheit ohne Versatz der Ortungen: wie bisher
        start = rec.start_utc if rec is not None else None
        t = bezug.wand_zu_ortung(w, start) if bezug is not None else None
        if t is None and start is not None:
            t = w + start.timestamp()
        if t is None:
            return None if nach_strecke else (w - beginn) / 60.0
        if not nach_strecke and (bezug is None or bezug.verschiebung_s is None):
            # Über die Startzeiten: Das ist die Uhr des Handys, nicht die des Empfängers
            x = (t - start_utc) / 60.0
            return x if x >= 0 and (ende_min is None or x <= ende_min) else None
        if nach_strecke and steht(t):
            return None
        return x_ortung(t)

    hf_punkte: list[tuple[float, float] | None] = []
    letzte = None
    for w, bpm in herz:
        if letzte is not None and w - letzte > 15:
            hf_punkte.append(None)
        letzte = w
        x = x_wand(w)
        if x is not None:
            hf_punkte.append((x, bpm))
        elif nach_strecke:
            hf_punkte.append(None)  # Pause oder außerhalb: Naht statt Verbindungslinie
    tempo_punkte: list[tuple[float, float] | None] = []
    tempo_einheit = "km/h" if strecke.sportart == RAD else "min/km"
    if r is not None and r.erste is not None:
        t0 = r.erste.t
        for t_s, v in tempo_reihe(r.punkte, -t0):
            if v is None or v < 0.3:
                tempo_punkte.append(None)
                continue
            # Fenstermitte, wie die Herzfrequenz (`hf_reihe`) — nicht der Fensteranfang
            x = x_ortung(t0 + t_s + TEMPO_SCHRITT_S / 2)
            if x is None:
                continue
            y = v * 3.6 if strecke.sportart == RAD else 1000.0 / v / 60.0
            tempo_punkte.append((x, y))
    tempo_linie = _reihe_mit_naehten(tempo_punkte, FARBEN["reihe_2"])
    mit_hf = any(p is not None for p in hf_punkte)
    if not mit_hf and not tempo_linie.punkte:
        return None
    rechts: Skala | None = None
    if mit_hf and r is not None and r.erste is not None:
        rechts = Skala(
            reihen=[tempo_linie],
            einheit=tempo_einheit,
            farbe=FARBEN["reihe_2"],
            spanne_min=2.0,
            schritt_min=0.5,
        )
    x_schritte = (0.5, 1, 2, 5, 10) if nach_strecke else (1, 2, 5, 10, 15, 30, 60)

    def bauen(marken: list[Reihe]) -> ft.Control:
        if mit_hf:
            return kurve(
                [_reihe_mit_naehten(hf_punkte, FARBEN["hf_rr"]), *marken],
                einheit="bpm",
                hoehe=180,
                y_spanne_min=20,
                y_schritt_min=5,
                rechts=rechts,
                x_von=0.0,
                x_bis=x_ende,
                x_text=lambda x: f"{x:g}".replace(".", ","),
                x_schritte=x_schritte,
            )
        return kurve(
            [tempo_linie, *marken],
            einheit=tempo_einheit,
            hoehe=180,
            y_spanne_min=2.0,
            y_schritt_min=0.5,
            farbe=FARBEN["reihe_2"],
            x_von=0.0,
            x_bis=x_ende,
            x_text=lambda x: f"{x:g}".replace(".", ","),
            x_schritte=x_schritte,
        )

    return _Kurve(bauen, 0.0, x_ende or 1.0, t_aus_x, x_ortung, rechts=rechts is not None)


def _hoehen_teil(r: StreckenRechner, punkte: Sequence[Punkt]) -> _Kurve | None:
    """Das Höhenprofil über die Strecke (Ben, 12.11.2026: „hier geht x-Achse, weil
    eindeutige Zuordnung“) — `core.strecke_auswertung.hoehenprofil`."""
    profil = hoehenprofil(punkte, lambda t: (r.stand_bei(t) or (0.0, 0.0))[0])
    if len(profil) < 2:
        return None
    x_bis = max(r.distanz_m / 1000.0, profil[-1][0], 0.01)

    def bauen(marken: list[Reihe]) -> ft.Control:
        return kurve(
            [
                Reihe(
                    profil,
                    farbe=FARBEN["reihe_3"],
                    flaeche=ft.Colors.with_opacity(0.18, FARBEN["reihe_3"]),
                ),
                *marken,
            ],
            einheit="m",
            hoehe=160,
            y_spanne_min=20,
            y_schritt_min=5,
            x_von=0.0,
            x_bis=x_bis,
            x_text=lambda x: f"{x:g}".replace(".", ","),
            x_schritte=(0.1, 0.2, 0.5, 1, 2, 5, 10),
        )

    def x_aus_t(t: float) -> float | None:
        stand = r.stand_bei(t)
        return stand[0] / 1000.0 if stand is not None else None

    return _Kurve(bauen, 0.0, x_bis, lambda x: r.zeit_bei(x * 1000.0), x_aus_t)


def _zeile_antippbar(zellen: Sequence[str], tipp: Callable[[], None] | None) -> ft.Control:
    """Eine Tabellenzeile wie in „Je Kilometer“ — antippbar setzt sie den Strich."""
    return ft.Container(
        on_click=(lambda _e=None: tipp()) if tipp is not None else None,
        border_radius=6,
        padding=ft.Padding.symmetric(vertical=3),
        content=ft.Row(
            spacing=4,
            controls=[
                ft.Text(
                    zelle,
                    expand=1,
                    size=13 if tipp is not None else 12,
                    weight=None if tipp is not None else ft.FontWeight.W_600,
                    opacity=1.0 if tipp is not None else 0.7,
                    text_align=ft.TextAlign.RIGHT if j else ft.TextAlign.LEFT,
                )
                for j, zelle in enumerate(zellen)
            ],
        ),
    )


def _bestwerte_teil(
    werte: Sequence[Bestwert], sportart: str, zeigen: Callable[[float], None]
) -> ft.Control:
    """Kacheln: schnellster Kilometer, weiteste fünf Minuten, längstes Stück ohne Pause —
    ein Tipp setzt den Strich an den Anfang."""

    def kachel(b: Bestwert) -> ft.Control:
        if b.art == "strecke":
            name = "Schnellster km" if b.mass == 1000 else f"Schnellste {b.mass / 1000:g} km"
            wert, einheit = zeit_text(b.wert), ""
            dazu = "" if b.mass == 1000 else tempo_text(sportart, b.wert / (b.mass / 1000.0))
        elif b.art == "zeit":
            name = f"Weiteste {b.mass / 60:g} min"
            wert, einheit = km_text(b.wert).removesuffix(" km"), "km"
            dazu = tempo_text(sportart, b.mass / (b.wert / 1000.0)) if b.wert >= 10 else ""
        else:
            name = "Ohne Pause"
            wert, einheit = km_text(b.wert).removesuffix(" km"), "km"
            dazu = zeit_text(b.t_bis - b.t_von)
        return ft.Container(
            expand=True,
            padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            border_radius=12,
            bgcolor=ft.Colors.with_opacity(0.05, ft.Colors.ON_SURFACE),
            ink=True,
            data="bestwert",
            tooltip="Antippen: die Stelle in Kurven und Karte zeigen",
            on_click=lambda _e=None, b=b: zeigen(b.t_von),
            content=ft.Column(
                spacing=0,
                tight=True,
                controls=[
                    ft.Text(name, size=12, opacity=0.7),
                    ft.Row(
                        spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.END,
                        controls=[
                            ft.Text(wert, size=20, weight=ft.FontWeight.W_600),
                            ft.Text(einheit, size=12, opacity=0.7),
                        ],
                    ),
                    ft.Text(dazu, size=12, opacity=0.7),
                ],
            ),
        )

    return ft.Row(
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[kachel(b) for b in werte],
    )


def _runden_teil(
    runden_: Sequence[Runde],
    strecke: Strecke,
    hrv: tuple[Recording, Korrigiert] | None,
    bezug: HrvBezug | None,
    zeigen: Callable[[float], None],
) -> ft.Control:
    """Die Runden als Tabelle — Zeit, Strecke, Tempo, Ø HF; ein Tipp zeigt ihren Anfang."""
    tempo_kopf = "km/h" if strecke.sportart == RAD else "/km"
    kopf = ["Runde", "Zeit", "km", tempo_kopf] + (["Ø HF"] if hrv is not None else [])
    zeilen: list[ft.Control] = [_zeile_antippbar(kopf, None)]
    for x in runden_:
        zellen = [
            f"{x.nummer}" + (" (Rest)" if x.rest else ""),
            zeit_text(x.dauer_s),
            zahl_text(x.distanz_m / 1000, 2),
            _tempo_kurz(strecke.sportart, x.tempo_s_pro_km),
        ]
        if hrv is not None:
            rec, korr = hrv
            von, bis = ortung_zu_wand(bezug, rec, x.t_start), ortung_zu_wand(bezug, rec, x.t_ende)
            hf = _km_werte(rec, korr, von, bis, False)["mean_bpm"] if von and bis else None
            zellen.append(zahl_text(hf))
        zeilen.append(_zeile_antippbar(zellen, partial(zeigen, x.t_start)))
    return ft.Column(spacing=0, controls=zeilen)


def _pausen_teil(
    pausen_: Sequence[Pause],
    t0: float,
    hrv: tuple[Recording, Korrigiert] | None,
    bezug: HrvBezug | None,
    ekg: bool,
    zeigen: Callable[[float], None],
) -> ft.Control:
    """Die Pausen: wann, wo, wie lang — mit HRV-Aufnahme die Herzfrequenz von der Spitze
    bis zum Ende der Pause und (ab einer Minute, EKG-Gurt) der RMSSD. Zahlen, keine Wertung."""
    zeilen: list[ft.Control] = []
    for p in pausen_:
        kopf = (
            f"bei {zeit_text(p.t_von - t0)} · {km_text(p.distanz_m)} · {zeit_text(p.dauer_s)} Pause"
        )
        dazu: list[str] = []
        if hrv is not None:
            rec, korr = hrv
            von, bis = ortung_zu_wand(bezug, rec, p.t_von), ortung_zu_wand(bezug, rec, p.t_bis)
            if von is not None and bis is not None:
                w = _pause_werte(rec, korr, von, bis, ekg)
                if w["hf_von"] is not None and w["hf_bis"] is not None:
                    text = f"HF {round(w['hf_von'])} → {round(w['hf_bis'])} bpm"
                    ueber_s = w["x_s"] or 0.0
                    if w["hrr"] is not None and ueber_s >= 10.0:
                        text += f" (−{round(w['hrr'])} in {zeit_text(ueber_s)})"
                    dazu.append(text)
                if w["rmssd"] is not None:
                    dazu.append(f"RMSSD {zahl_text(w['rmssd'])} ms")
        zeilen.append(
            ft.Container(
                on_click=lambda _e=None, t=p.t_von: zeigen(t),
                border_radius=6,
                padding=ft.Padding.symmetric(vertical=4),
                data="pause",
                content=ft.Column(
                    spacing=0,
                    tight=True,
                    controls=[
                        ft.Text(kopf, size=13),
                        *([ft.Text(" · ".join(dazu), size=12, opacity=0.75)] if dazu else []),
                    ],
                ),
            )
        )
    return ft.Column(spacing=0, controls=zeilen)


def _pause_werte(
    rec: Recording, korr: Korrigiert, von: float, bis: float, ekg: bool
) -> dict[str, float | None]:
    zettel = _merkzettel(korr)
    schluessel = ("pause", round(von, 3), round(bis, 3), bool(ekg))
    if schluessel not in zettel:
        zettel[schluessel] = erholung_in_pause(rec, korr, von, bis, hrv=ekg)
    werte: dict[str, float | None] = zettel[schluessel]
    return werte


def _balken(zeilen: Sequence[tuple[str, float, str]], *, name_px: int = 108) -> ft.Control:
    """Waagrechte Balken „Name · Balken · Minuten“ — die Länge nach dem größten Wert."""
    groesster = max((s for _, s, _ in zeilen), default=0.0) or 1.0
    aus: list[ft.Control] = []
    for name, sekunden, farbe in zeilen:
        voll = max(round(1000 * sekunden / groesster), 0)
        aus.append(
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(name, size=12, width=name_px, opacity=0.85),
                    ft.Row(
                        expand=True,
                        spacing=0,
                        controls=[
                            *(
                                [
                                    ft.Container(
                                        expand=voll, height=12, bgcolor=farbe, border_radius=3
                                    )
                                ]
                                if voll
                                else []
                            ),
                            *([ft.Container(expand=1000 - voll)] if voll < 1000 else []),
                        ],
                    ),
                    ft.Text(zeit_text(sekunden), size=12, width=52, text_align=ft.TextAlign.RIGHT),
                ],
            )
        )
    return ft.Column(spacing=4, controls=aus)


def _tempo_verteilung(
    teilstuecke: Sequence[Sequence[Punkt]],
    e: TrainingEinstellungen,
    sportart: str,
    wahl: GpsWahl | None = None,
) -> ft.Control | None:
    """Zeit je Tempo-Stufe, dazu der Stand. Die Stufen richten sich nach diesem Training
    (dieselben wie auf der Karte) oder nach den **festen Grenzen** der Übung (``wahl``,
    `core.gps_wahl.GpsWahl.grenzen_kmh` — ohne sie die Vorgabe „mittel“ der Rechenart) —
    nur die festen lassen zwei Trainings vergleichen."""
    st = stuecke(teilstuecke, lambda p: p.tempo_ms)
    farben = TEMPO_SKALEN.get(e.skala) or TEMPO_SKALEN["tempo"]
    n = len(farben)
    if e.tempo_stufen == TEMPO_FEST:
        if not any(not x.pause and x.wert is not None for x in st):
            return None
        fest = (wahl or GpsWahl(art=sportart)).grenzen_kmh()
        grenzen = [kmh / 3.6 for kmh in fest]
        sekunden, pause = zeit_je_stufe(gestuft_fest(st, grenzen), n)
    else:
        spanne_ = spanne(st)
        if spanne_ is None:
            return None
        unten, oben = spanne_
        grenzen = [unten + k * (oben - unten) / n for k in range(1, n)]
        sekunden, pause = zeit_je_stufe(gestuft(st, n, spanne_), n)

    def tempo(ms: float) -> str:
        return _tempo_kurz(sportart, tempo_s_pro_km(ms))

    zeilen: list[tuple[str, float, str]] = []
    for k in reversed(range(n)):  # schnell oben
        if k == n - 1:
            name = f"schneller als {tempo(grenzen[-1])}"
        elif k == 0:
            name = f"langsamer als {tempo(grenzen[0])}"
        elif sportart == RAD:
            name = f"{tempo(grenzen[k - 1])}–{tempo(grenzen[k])}"
        else:
            name = f"{tempo(grenzen[k])}–{tempo(grenzen[k - 1])}"
        zeilen.append((name, sekunden[k], farben[k]))
    if pause >= 1:
        zeilen.append(("Stand", pause, PAUSE_FARBE))
    return _balken(zeilen)


def _tempo_stufen_text(
    e: TrainingEinstellungen, sportart: str, wahl: GpsWahl | None = None, name: str = ""
) -> str:
    """Was unter den Balken steht: wonach die Stufen gerade teilen."""
    if e.tempo_stufen != TEMPO_FEST:
        return (
            "Stufen nach diesem Training (wie die Farben der Karte). Zum Vergleichen mit "
            "anderen Trainings: „Fest“."
        )
    wahl = wahl or GpsWahl(art=sportart)
    grenzen = " · ".join(zahl_text(g, 1).removesuffix(",0") for g in wahl.grenzen_kmh())
    return (
        f"Feste Stufen „{name or SPORT_NAMEN.get(sportart, sportart)} · "
        f"{NIVEAU_NAMEN[wahl.niveau()]}“: Grenzen bei {grenzen} km/h — zu ändern in der "
        "Übung: Stift, Reiter „Sensor“, Karte „GPS“."
    )


def _hf_bereiche(
    e: TrainingEinstellungen, profil: HfProfil, einst: HfEinstellungen
) -> list[hz.Bereich]:
    """Die Bereiche, nach denen „Zeit je Herzfrequenz“ teilt — leer heißt: Schritte von zehn
    Schlägen (so gewählt, oder dem Profil fehlen Ruhe-HF oder HFmax)."""
    if e.hf_bereiche == HF_BPM:
        return []
    if e.hf_bereiche != HF_WIE_PROFIL:
        einst = replace(einst, modell=e.hf_bereiche)
    return bereiche_fuer(profil, einst)


def _hf_verteilung_teil(
    hrv: tuple[Recording, Korrigiert],
    bezug: HrvBezug | None,
    r: StreckenRechner,
    bereiche: Sequence[hz.Bereich] = (),
) -> ft.Control | None:
    """Zeit je Herzfrequenz-Bereich — nur die Zeit des Trainings. Mit ``bereiche`` nach den
    Bereichen des Profils (Farben wie in der Herzfrequenz-Sicht: eine Farbe in Stufen),
    sonst in Schritten von zehn Schlägen."""
    rec, korr = hrv
    if r.erste is None or r.letzter is None:
        return None
    von, bis = ortung_zu_wand(bezug, rec, r.erste.t), ortung_zu_wand(bezug, rec, r.letzter.t)
    if von is None or bis is None:
        return None
    reihe_ = [(w, bpm) for w, bpm in hf_reihe(rec, korr, 5.0) if von <= w <= bis]
    if not reihe_:
        return None
    if bereiche:
        n = len(bereiche)
        sekunden = zeit_je_grenze(reihe_, 5.0, grenzen_bpm(list(bereiche)))
        zeilen: list[tuple[str, float, str]] = []
        for i in reversed(range(n)):  # hoch oben
            b = bereiche[i]
            if i == n - 1:
                spanne_ = f"ab {round(b.von_bpm)}"
            elif i == 0:
                spanne_ = f"unter {round(b.bis_bpm)}"
            else:
                spanne_ = f"{round(b.von_bpm)}–{round(b.bis_bpm) - 1}"
            zeilen.append((f"{b.name} · {spanne_}", sekunden[i], stufenfarbe(i, n)))
        return _balken(zeilen, name_px=148)
    return _balken(
        [
            (f"{k}–{k + HF_BREITE_BPM - 1} bpm", sekunden_, FARBEN["hf_rr"])
            for k, sekunden_ in reversed(hf_verteilung(reihe_, 5.0))
        ]
    )


def _dfa_teil(
    hrv: tuple[Recording, Korrigiert], start_utc: datetime, beginn_s: float | None = None
) -> ft.Control | None:
    """DFA-α1-Überblick: Verlauf, Zeit je Wertebereich — beschreibend, ohne Empfehlung.

    ``beginn_s``: ``t_wall_s`` der Messdatei beim Start des Trainings (Einheit); sonst
    aus den Startzeiten. Die **Atemlage** (B2b, `core.atem_auswertung.atemlage_der_messung`:
    Atmung aus RR im Modus des Protokollfelds) steht als Einordnung darunter, wenn sie nicht
    spontan ab 9/min ist — Wertebereiche vergleicht man nur innerhalb derselben Lage."""
    rec, korr = hrv
    punkte = _dfa_punkte(rec, korr)
    if not punkte or all(w is None for _, w, _ in punkte):
        return None
    if beginn_s is not None:
        versatz = beginn_s
    else:
        versatz = (start_utc - rec.start_utc).total_seconds() if rec.start_utc else 0.0
    linien: list[list[tuple[float, float]]] = [[]]
    for te, wert, _ in punkte:
        if wert is None:
            if linien[-1]:
                linien.append([])
            continue
        linien[-1].append(((te - versatz) / 60.0, wert))
    reihen = [Reihe(teil, farbe=ft.Colors.PURPLE_400) for teil in linien if teil]
    bereiche = zeit_je_bereich(punkte)
    lage = aa.dfa_lage_hinweis(aa.atemlage_der_messung(rec))
    return ft.Column(
        spacing=8,
        controls=[
            kurve(
                reihen,
                einheit=DFA_KURZ,
                hoehe=180,
                y_spanne_min=0.5,
                y_schritt_min=0.1,
                x_text=lambda x: f"{x:g}".replace(".", ","),
                x_schritte=(1, 2, 5, 10, 15, 30, 60),
            ),
            ft.Text("Minuten je Wertebereich", size=12, opacity=0.7),
            ft.Row(
                wrap=True,
                spacing=14,
                controls=[
                    ft.Text(f"{name}: {zahl_text(minuten, 1)} min", size=13)
                    for name, minuten in bereiche
                ],
            ),
            *([ft.Text(lage, size=12, color=FARBEN["atemfrequenz"])] if lage else []),
            hinweis(
                mit_hinweis(
                    "DFA α1 beschreibt, wie gleichmäßig sich die Herzschlag-Abstände verändern — "
                    "ein Schätzwert, nur mit EKG-Gurt. Fenster mit 3 % oder mehr korrigierten "
                    "Schlägen bleiben leer. Die App gibt keine Zonen oder Empfehlungen; x-Achse: "
                    "Minuten seit dem Start."
                )
            ),
        ],
    )


def ausdauer_detail_view(
    page: ft.Page, state: AppState, strecke: Strecke, *, unterwegs: bool = False
) -> ft.View:
    """Die Auswertung eines Trainings. ``unterwegs`` (A21, Ben 10.11.2026): das **laufende**
    Training bis hier (`unterwegs_oeffnen`) — die `Strecke` steht in keiner Tabelle, darum
    ohne Kürzen, Löschen, Sportartwechsel und Forschungsexport; „Neu laden“ holt den Stand
    von jetzt. Läuft die HRV-Messung eines **gespeicherten** Trainings noch, zeigt die
    Auswertung ihren jüngsten Zwischenstand (`hrv_bezug`) und bietet an, einen zu speichern."""
    route = f"/ausdauer/{strecke.id}"
    punkte: list[Punkt] = []
    r: StreckenRechner | None = None
    strecken_pfad = streckenverzeichnis() / strecke.file_path if strecke.file_path else None
    if strecken_pfad is not None and not strecken_pfad.exists():
        strecken_pfad = None
    einst_box: dict[str, TrainingEinstellungen] = {"e": state.training_einstellungen()}
    #: Die Stelle, die Kurven, Karte und Schere teilen (`components.abfahren`)
    strich = Strich()
    stillstand_s = STILLSTAND_S if einst_box["e"].auto_pause else math.inf
    bezug = hrv_bezug(state, strecke)

    def strecke_lesen() -> tuple[list[Punkt], StreckenRechner | None]:
        """Die Ortungen und ihr Rechner — nur Datei und Rechnen, darf in einen Thread."""
        nonlocal bezug
        if strecken_pfad is None:
            return [], None
        gelesen = jsonl_lesen(strecken_pfad)
        if not gelesen:
            return [], None
        # Herzschläge und Ortungen laufen auf zwei Uhren — der Tiefschlaf des Handys
        # zwischen ihnen steht in den Ortungen (`core.uhrendrift`, Ben 12.11.2026)
        bezug = mit_schlaf(bezug, gelesen)
        return gelesen, rechnen(gelesen, strecke.sportart, stillstand_s=stillstand_s)

    # Eine lange Strecke liest und rechnet ein Thread (H80: 5 h sind am Handy spürbar) —
    # zusammen mit der Messdatei, wenn es eine gibt; eine kurze ohne Messung gleich hier
    hrv_da = bezug is not None and bezug.pfad.exists()
    try:
        lang = strecken_pfad is not None and strecken_pfad.stat().st_size > STRECKE_IM_THREAD
    except OSError:
        lang = False
    im_thread = hrv_da or lang
    if not im_thread:
        punkte, r = strecke_lesen()
    vorgabe = state.korrekturregeln()  # Datenbank: im Loop, nicht im Thread (H39)
    #: Die HRV-Aufnahme, sobald gelesen — `fuellen` setzt sie, `gpx_export` liest sie
    geladen: list[tuple[Recording, Korrigiert] | None] = [None]
    eintrag = bezug.aufnahme if bezug is not None else None
    ekg = bool(eintrag and eintrag.intervall_quelle == "ekg_rr")
    zeitleiste, versatz_gps = zeitleiste_und_versatz(state, strecke)
    lokal = strecke.started_at.astimezone()

    async def gpx_export() -> None:
        if not punkte:
            return
        herz: dict[float, int] = {}
        if (hrv := geladen[0]) is not None:
            herz = herz_je_ortung(punkte, bezug, hrv[0])
        daten = gpx(
            punkte,
            name=f"{strecke_name(state, strecke)} {lokal:%d.%m.%Y %H:%M}",
            sportart=strecke.sportart,
            herzfrequenz=herz or None,
        )
        await weitergeben(
            page, f"{lokal:%Y-%m-%d_%H%M}_{strecke.sportart}.gpx", daten, "application/gpx+xml"
        )

    def loeschen_fragen() -> None:
        nachher = Nachher()  # Routenwechsel erst, wenn der Dialog zu ist (N19)
        dialog: ft.AlertDialog

        def loeschen() -> None:
            state.strecken.loeschen(strecke.id)
            nachher.danach(
                lambda: page.show_dialog(
                    ft.SnackBar(ft.Text("Aus der Liste entfernt — die Datei bleibt."))
                )
            )
            nachher.danach(lambda: page.push_route("/"))
            schliessen(dialog)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Training entfernen?"),
            content=ft.Text(
                "Es verschwindet aus der Liste. Die Strecke bleibt im Ordner „Strecken“, "
                "HRV-Aufnahme und Tagebucheintrag bleiben."
            ),
            actions=[
                ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog)),
                ft.FilledButton("Entfernen", on_click=loeschen),
            ],
            on_dismiss=nachher.bei_schliessen,
        )
        page.show_dialog(dialog)

    schere = ft.IconButton(
        ft.Icons.CONTENT_CUT,
        tooltip="Ende kürzen",
        visible=(bool(punkte) or (im_thread and strecken_pfad is not None)) and not unterwegs,
    )

    async def hrv_oeffnen() -> None:
        if eintrag is not None:
            await page.push_route(f"/messung/{eintrag.id}")

    gpx_knopf = ft.IconButton(
        ft.Icons.IOS_SHARE,
        tooltip="GPX exportieren",
        on_click=gpx_export,
        disabled=not punkte and not (im_thread and strecken_pfad is not None),
    )

    async def ende_kuerzen(_e: object = None) -> None:
        """„Ende kürzen“ (Ben, 28.10.2026): dasselbe Blatt wie beim Speichern — hier immer,
        vorgeschlagen ist die letzte Bewegung. Lesen und Rechnen im Thread (H80). Steht in
        den Kurven ein Strich, steht seine Zeit im Feld (Ben, 12.11.2026: der Schnitt über
        die Schere, nicht an der Kurve)."""
        ende_s = strich.s
        try:
            n = await asyncio.to_thread(nachlauf_der_strecke, strecke, mindestens_s=0.0)
        except (OSError, ValueError):
            n = None
        if n is None:
            page.show_dialog(
                ft.SnackBar(ft.Text("Keine Bewegung in der Aufzeichnung — nichts zu kürzen."))
            )
            return
        page.show_dialog(
            kuerzen_blatt(
                page,
                state,
                strecke,
                n,
                lauf=state.messlauf,
                beim_speichern=False,
                danach=state.neu_zeichnen,
                ende_s=ende_s,
            )
        )

    def ueberblick(e: TrainingEinstellungen) -> ft.Control:
        # Zwei feste Zeilen — Kacheln mit expand in einer umbrechenden Zeile zeigt Flet
        # nur als grauen Fehlerkasten
        return ft.Column(
            spacing=8,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        _gross(
                            "Strecke", km_text(strecke.distanz_m).removesuffix(" km"), einheit="km"
                        )
                        if strecke.file_path
                        else _gross("Strecke", "–"),
                        _gross("Zeit", zeit_text(strecke.dauer_s)),
                    ],
                ),
                ft.Row(
                    spacing=8,
                    controls=[
                        _gross("in Bewegung", zeit_text(strecke.bewegt_s)),
                        _gross(
                            "Ø Tempo" + (" mit Pausen" if e.tempo_mit_pausen else ""),
                            tempo_text(strecke.sportart, _oe_tempo(r, e.tempo_mit_pausen)),
                        ),
                    ],
                ),
            ],
        )

    def einstellung_aendern(**werte: Any) -> None:
        """Chip oder Achse umgestellt: merken (Einstellung) und die Ansicht neu füllen."""
        einst_box["e"] = replace(einst_box["e"], **werte)
        state.training_einstellungen_setzen(einst_box["e"])
        fuellen(geladen[0])
        with contextlib.suppress(Exception):
            page.update()

    def pausen_chip(e: TrainingEinstellungen) -> ft.Control:
        return ft.Chip(
            label=ft.Text("mit Pausen" if e.tempo_mit_pausen else "ohne Pausen", size=12),
            leading=ft.Icon(ft.Icons.PAUSE_CIRCLE_OUTLINE, size=16),
            tooltip="Tempo über die Echtzeit mit Pausen oder über die Bewegungszeit — gilt "
            "auch live, bei den Intervallen und beim Ø Tempo",
            on_click=lambda: einstellung_aendern(tempo_mit_pausen=not e.tempo_mit_pausen),
        )

    def achsenwahl(e: TrainingEinstellungen) -> ft.Control:
        def gewaehlt(ev: ft.Event[ft.SegmentedButton]) -> None:
            wahl = next(iter(ev.control.selected or []), None)
            if wahl in (KURVE_ZEIT, KURVE_STRECKE) and wahl != einst_box["e"].kurve_x:
                einstellung_aendern(kurve_x=wahl)

        return ft.SegmentedButton(
            selected=[e.kurve_x],
            show_selected_icon=False,
            segments=[
                ft.Segment(value=KURVE_ZEIT, label=ft.Text("Zeit", size=12)),
                ft.Segment(value=KURVE_STRECKE, label=ft.Text("Strecke", size=12)),
            ],
            on_change=gewaehlt,
        )

    def tempo_stufenwahl(e: TrainingEinstellungen) -> ft.Control:
        def gewaehlt(ev: ft.Event[ft.SegmentedButton]) -> None:
            wahl = next(iter(ev.control.selected or []), None)
            if wahl in (TEMPO_RELATIV, TEMPO_FEST) and wahl != einst_box["e"].tempo_stufen:
                einstellung_aendern(tempo_stufen=wahl)

        return ft.SegmentedButton(
            selected=[e.tempo_stufen],
            show_selected_icon=False,
            segments=[
                ft.Segment(value=TEMPO_RELATIV, label=ft.Text("Training", size=12)),
                ft.Segment(value=TEMPO_FEST, label=ft.Text("Fest", size=12)),
            ],
            on_change=gewaehlt,
            data="tempo_stufen",
        )

    def hf_bereichswahl(e: TrainingEinstellungen, gezeigt: str) -> ft.Control:
        """3 · 5 · 10 Bereiche des Profils oder Schritte von zehn Schlägen — ``gezeigt`` ist,
        was die Karte gerade zeigt (leer bei eigenen Bereichen des Profils)."""

        def gewaehlt(ev: ft.Event[ft.SegmentedButton]) -> None:
            wahl = next(iter(ev.control.selected or []), None)
            if wahl in HF_WAHL and wahl != einst_box["e"].hf_bereiche:
                einstellung_aendern(hf_bereiche=wahl)

        return ft.SegmentedButton(
            selected=[gezeigt] if gezeigt in HF_WAHL else [],
            allow_empty_selection=True,
            show_selected_icon=False,
            segments=[ft.Segment(value=k, label=ft.Text(v, size=12)) for k, v in HF_WAHL.items()],
            on_change=gewaehlt,
            data="hf_bereiche",
        )

    inhalt = ft.Column(spacing=12)
    view = ft.View(
        route=route,
        appbar=ft.AppBar(
            title=ft.Text(
                f"{strecke_name(state, strecke)} {lokal:%d.%m. %H:%M}"
                + (" · bis hier" if unterwegs else "")
            ),
            actions=[
                ft.IconButton(
                    ft.Icons.REFRESH,
                    tooltip="Neu laden: der Stand von jetzt",
                    on_click=lambda: page.run_task(unterwegs_oeffnen, page, state),
                    visible=unterwegs,
                    data="unterwegs_neu",
                ),
                gpx_knopf,
                schere,
                ft.IconButton(
                    ft.Icons.SCIENCE_OUTLINED,
                    tooltip="Für die Auswertung exportieren (ohne Ort)",
                    on_click=lambda: forschung_fragen(page, state, [strecke.einheit_id or ""]),
                    visible=bool(strecke.einheit_id) and not unterwegs,
                ),
                ft.IconButton(
                    ft.Icons.DELETE_OUTLINE,
                    tooltip="Aus der Liste entfernen",
                    on_click=loeschen_fragen,
                    visible=not unterwegs,
                ),
            ],
        ),
        scroll=ft.ScrollMode.AUTO,
        padding=12,
        controls=[sicher(inhalt, expand=False)],
    )

    #: Die Messdatei gibt es noch nicht — gezeigt wird ein Zwischenstand der laufenden Messung
    zwischen_stand = bezug is not None and ZWISCHEN_ZUSATZ in bezug.pfad.stem

    def zwischenstand_knopf(text: str) -> list[ft.Control]:
        """Der Knopf, solange eine Aufnahme läuft — sonst nichts (die Messung ist dann schon
        gespeichert oder verworfen)."""
        lauf = state.messlauf
        if lauf is None or lauf.aufnahme is None:
            return []

        async def speichern() -> None:
            try:
                neu = await hrv_zwischenstand(state)
            except OSError as fehler:
                page.show_dialog(ft.SnackBar(ft.Text(f"Zwischenstand nicht gespeichert: {fehler}")))
                return
            if neu is not None:
                state.neu_zeichnen()

        return [
            ft.FilledTonalButton(
                text, icon=ft.Icons.SAVE_OUTLINED, on_click=speichern, data="zwischenstand"
            )
        ]

    def uebung_wechseln(uebung: Exercise) -> None:
        """Nachträglich (Ben, 26.10.2026; seit „GPS je Übung“ die Übung): Zeile und
        Tagebucheintrag, dann die Ansicht neu — Kilometer, Tempo und Kurve rechnen mit der
        Rechenart der neuen Übung."""
        uebung_aendern(state, strecke, uebung)
        state.neu_zeichnen()

    def fuellen(hrv: tuple[Recording, Korrigiert] | None, fehler: str | None = None) -> None:
        """Der Inhalt der Ansicht — mit der gelesenen HRV-Aufnahme oder ohne sie."""
        geladen[0] = hrv
        e = einst_box["e"]
        faerbung: Faerbung | None = None
        legende_teil: ft.Control | None = None
        #: Ortungszeit → Schläge/min: für die Färbung und die Ablesezeile der Weg-Zeit-Kurve
        herz_ort = herz_je_ortung(punkte, bezug, hrv[0]) if hrv is not None and punkte else {}
        if r is not None and e.faerbung == FAERBUNG_TEMPO:
            faerbung, grenzen = _tempo_faerbung(r.teilstuecke, e)
            legende_teil = _tempo_legende(e, strecke.sportart, grenzen)
        elif r is not None and e.faerbung == FAERBUNG_HF and hrv is not None:
            faerbung, grenzen = _hf_faerbung(r.teilstuecke, herz_ort, e)
            legende_teil = _hf_legende(e, grenzen)
        strecken_karte = GanzeStrecke(r.teilstuecke if r is not None else [], faerbung=faerbung)
        teile: list[ft.Control] = [
            karte(
                ft.Row(
                    controls=[
                        *(
                            []
                            if unterwegs
                            else [
                                uebung_knopf(
                                    page,
                                    state,
                                    strecke.sportart,
                                    strecke.exercise_id,
                                    uebung_wechseln,
                                )
                            ]
                        ),
                        titel(strecke_name(state, strecke)),
                    ]
                ),
                *(
                    [
                        hinweis(
                            "Das Training läuft weiter — das ist der Stand von "
                            f"{(strecke.ended_at or strecke.started_at).astimezone():%H:%M:%S}. "
                            "„Neu laden“ oben holt den von jetzt."
                        )
                    ]
                    if unterwegs
                    else []
                ),
                ueberblick(e),
                ft.Text(
                    f"Höhe: {zahl_text(strecke.hoehe_auf_m)} m hinauf, "
                    f"{zahl_text(strecke.hoehe_ab_m)} m hinab (nur in Bewegung, ab 5 m)",
                    size=12,
                    opacity=0.7,
                ),
            ),
            karte(
                titel("Strecke"),
                strecken_karte.control,
                *([legende_teil] if legende_teil is not None else []),
            ),
        ]
        strich.vergessen()  # die Kurven des letzten Aufbaus gibt es nicht mehr
        ablesung: Ablesung | None = None
        if r is not None and r.erste is not None and r.letzter is not None and len(punkte) > 1:
            ablesung = Ablesung(r, punkte, sportart=strecke.sportart, herz=herz_ort)
            if strich.s is not None and strich.s > ablesung.dauer_s:
                strich.s = None  # gekürzt: die Stelle gibt es nicht mehr
            # Weg über die Zeit (Ben, 12.11.2026): Pausen waagrecht, Runden nebeneinander
            # statt übereinander, Farben der Karte; der Strich bewegt den Marker der Karte
            weg_reihen = weg_zeit_reihen(r, faerbung)
            dauer_min = max(ablesung.dauer_s / 60.0, 0.1)
            weg_kurve = Abfahrkurve(
                strich,
                lambda marken: kurve(
                    [*weg_reihen, *marken],
                    einheit="km",
                    hoehe=180,
                    x_von=0.0,
                    x_bis=dauer_min,
                    y_von=0.0,
                    y_spanne_min=0.2,
                    y_schritt_min=0.1,
                    x_text=lambda x: f"{x:g}".replace(".", ","),
                    x_schritte=(1, 2, 5, 10, 15, 30, 60),
                ),
                x_von=0.0,
                x_bis=dauer_min,
                s_aus_x=lambda x: x * 60.0,
                x_aus_s=lambda sek: sek / 60.0,
                text=lambda: ablesung.text(strich.s) if ablesung is not None else "",
            )
            teile.append(
                karte(
                    titel(
                        "Weg über die Zeit",
                        info_knopf(page, "Weg über die Zeit", WEG_ZEIT_INFO),
                    ),
                    weg_kurve.control,
                )
            )

            def marker_setzen() -> None:
                stelle = strich.s
                strecken_karte.zeiger(
                    ablesung.ortung(stelle) if ablesung is not None and stelle is not None else None
                )

            strich.hoeren(marker_setzen)
            marker_setzen()

        def zeigen(t: float) -> None:
            """Bestwert, Runde oder Pause angetippt: der Strich an ihren Anfang."""
            if ablesung is not None:
                strich.setzen(round(max(t - ablesung.t0, 0.0), 1))

        def abfahrbar(k: _Kurve) -> ft.Control:
            """Eine Kurve mit dem gemeinsamen Strich — ohne Ortungen (Laufband) nur die Kurve."""
            if ablesung is None:
                return k.bauen([])
            a = ablesung

            def s_aus_x(x: float) -> float | None:
                t = k.t_aus_x(x)
                return None if t is None else min(max(t - a.t0, 0.0), a.dauer_s)

            return Abfahrkurve(
                strich,
                k.bauen,
                x_von=k.x_von,
                x_bis=k.x_bis,
                s_aus_x=s_aus_x,
                x_aus_s=lambda sek: k.x_aus_t(a.t0 + sek),
                text=lambda: a.text(strich.s),
                rechts_px=ACHSE_PX if k.rechts else 0.0,
            ).control

        weg_liste = r.weg() if r is not None else []
        beste = bestwerte(weg_liste, split_m=split_laenge_m(strecke.sportart))
        if beste and ablesung is not None:
            teile.append(
                karte(titel("Bestwerte"), _bestwerte_teil(beste, strecke.sportart, zeigen))
            )
        rechner = r
        runden_ = (
            runden_erkennen(punkte, lambda t: (rechner.stand_bei(t) or (0.0, 0.0))[0])
            if rechner is not None
            else []
        )
        if sum(1 for x in runden_ if not x.rest) >= 2:
            teile.append(
                karte(
                    titel("Runden"),
                    _runden_teil(runden_, strecke, hrv, bezug, zeigen),
                    hinweis(
                        "Eine Runde endet, wo die Strecke wieder am Start vorbeiführt "
                        f"(näher als {RUNDE_RADIUS_M:.0f} m)."
                    ),
                )
            )
        # Die Abschnitte des Timers, der mitlief (Skizze 6) — aus der Zeitleiste der Einheit
        herz: HerzQuelle | None = None
        if hrv is not None and bezug is not None and bezug.beginn_s is not None:
            herz = herz_aus_messung(*hrv, bezug.beginn_s, dfa=ekg)
        weg = None
        if r is not None and versatz_gps is not None:
            weg = strecke_auf_achse(r, versatz_gps)
        runden = intervalle(zeitleiste, strecke=weg, herz=herz, mit_pausen=e.tempo_mit_pausen)
        if runden:
            teile.append(
                karte(
                    titel("Intervalle (vom Timer)"),
                    intervall_tabelle(
                        runden,
                        strecke.sportart,
                        strecke=weg is not None,
                        hf=herz is not None,
                        dfa=herz is not None and ekg,
                    ),
                )
            )
        if r is not None and r.splits_mit_rest():
            teile.append(
                karte(
                    titel(
                        "Je Kilometer" if strecke.sportart != RAD else "Je 5 Kilometer",
                        pausen_chip(e),
                    ),
                    _km_tabelle(strecke, r.splits_mit_rest(), hrv, ekg, bezug, e),
                )
            )
        hf_teil = _hf_tempo_teil(hrv, r, bezug, strecke, e)
        if hf_teil is not None:
            teile.append(
                karte(
                    titel(
                        "Herzfrequenz und Tempo" if hf_teil.rechts else "Tempo",
                        achsenwahl(e),
                    ),
                    abfahrbar(hf_teil),
                    hinweis(
                        "Herzfrequenz als 5-s-Mittel, Tempo aus dem GPS. RR-Intervalle "
                        "und Analysefenster: „HRV-Auswertung öffnen“ unten."
                        if hrv is not None
                        else "Tempo aus dem GPS als 5-s-Mittel; im Stand reißt die Kurve ab."
                    ),
                )
            )
        hoehen = _hoehen_teil(r, punkte) if r is not None else None
        if hoehen is not None:
            teile.append(karte(titel("Höhenprofil"), abfahrbar(hoehen)))
        gps_wahl = strecke_gps(state, strecke)
        tempo_balken = (
            _tempo_verteilung(r.teilstuecke, e, strecke.sportart, gps_wahl)
            if r is not None
            else None
        )
        if tempo_balken is not None:
            teile.append(
                karte(
                    titel("Zeit je Tempo", tempo_stufenwahl(e)),
                    tempo_balken,
                    hinweis(
                        _tempo_stufen_text(
                            e, strecke.sportart, gps_wahl, strecke_name(state, strecke)
                        )
                    ),
                )
            )
        if hrv is not None and r is not None:
            hf_profil_, hf_einst = state.hf_profil(), state.hf_einstellungen()
            bereiche = _hf_bereiche(e, hf_profil_, hf_einst)
            hf_balken = _hf_verteilung_teil(hrv, bezug, r, bereiche)
            if hf_balken is not None:
                if e.hf_bereiche == HF_BPM:
                    gezeigt, text = HF_BPM, "Schritte von zehn Schlägen."
                elif not bereiche:
                    gezeigt, text = HF_BPM, HF_OHNE_PROFIL
                else:
                    gezeigt = e.hf_bereiche or wirksames_modell(hf_profil_, hf_einst)
                    text = (
                        f"Bereiche aus Ruhe-HF {round(hf_profil_.ruhe_bpm or 0)} und HFmax "
                        f"{round(hf_profil_.hfmax_bpm or 0)} bpm (Einstellungen → Herzfrequenz)."
                    )
                teile.append(
                    karte(
                        titel("Zeit je Herzfrequenz"),
                        ft.Row(
                            alignment=ft.MainAxisAlignment.END,
                            controls=[hf_bereichswahl(e, gezeigt)],
                        ),
                        hf_balken,
                        hinweis(text),
                    )
                )
        pausen_ = pausen(weg_liste)
        if pausen_ and ablesung is not None:
            teile.append(
                karte(
                    titel(f"Pausen · {len(pausen_)}"),
                    _pausen_teil(pausen_, ablesung.t0, hrv, bezug, ekg, zeigen),
                    hinweis(
                        f"Ab {PAUSE_MIN_S:.0f} s ohne Weg. Mit HRV-Aufnahme: Herzfrequenz von "
                        "der Spitze bis zum Ende der Pause (5-s-Mittel), ab einer Minute mit "
                        "EKG-Gurt der RMSSD der Pause."
                        if hrv is not None
                        else f"Ab {PAUSE_MIN_S:.0f} s ohne Weg."
                    ),
                )
            )
        if hrv is not None and ekg:
            dfa = _dfa_teil(hrv, strecke.started_at, bezug.beginn_s if bezug else None)
            if dfa is not None:
                teile.append(karte(titel(f"{DFA_LANG} — Überblick"), dfa))
        if zwischen_stand and not unterwegs:
            # Die Messung läuft noch, gezeigt wird ihr Zwischenstand (A21)
            teile.append(
                karte(
                    titel("HRV-Messung läuft noch"),
                    hinweis(
                        "Herzfrequenz und DFA α1 stammen aus dem Zwischenstand von "
                        f"{datetime.fromtimestamp(bezug.pfad.stat().st_mtime):%H:%M}. Die ganze "
                        "Messung ersetzt ihn, sobald sie gespeichert ist."
                        if bezug is not None and bezug.pfad.exists()
                        else "Die ganze Messung ersetzt den Zwischenstand, sobald sie "
                        "gespeichert ist."
                    ),
                    *zwischenstand_knopf("Neuen Zwischenstand speichern"),
                )
            )
        if eintrag is not None:  # nicht nur die ID — die Aufnahme kann gelöscht sein
            teile.append(
                karte(
                    titel("HRV"),
                    hinweis("Die Herzfrequenz-Aufnahme dieses Trainings, mit Abschnitten je km."),
                    ft.FilledTonalButton(
                        "HRV-Auswertung öffnen", icon=ft.Icons.MONITOR_HEART, on_click=hrv_oeffnen
                    ),
                )
            )
        elif bezug is not None and not bezug.pfad.exists():
            # Die HRV-Messung lief schon vor dem Training und läuft noch (eine Einheit)
            teile.append(
                karte(
                    titel("HRV"),
                    hinweis(
                        "Die HRV-Messung läuft noch. Herzfrequenz und DFA α1 je Kilometer "
                        "erscheinen hier, sobald sie gespeichert ist — oder jetzt schon mit "
                        "einem Zwischenstand: Die Messung läuft dabei weiter."
                    ),
                    *zwischenstand_knopf("Zwischenstand speichern"),
                )
            )
        teile.append(
            hinweis(
                "Die Strecke bleibt auf dem Handy. „GPX exportieren“ (oben) gibt sie ausdrücklich "
                "heraus — Strava, Komoot, Garmin Connect und OsmAnd lesen GPX. Der Export der "
                "Messungen enthält vom Training nur Abstand, Tempo und Höhe je Sekunde, nie den "
                "Ort. Die Strecke mit Koordinaten gibst du nur hier heraus, in eigener "
                "Verantwortung."
            )
        )
        if fehler:
            teile.append(
                karte(titel("HRV"), hinweis(f"Die HRV-Aufnahme ließ sich nicht lesen: {fehler}"))
            )
        inhalt.controls = teile

    schere.on_click = ende_kuerzen
    if not im_thread:
        fuellen(None)  # keine Messdatei zu lesen (auch: die Messung läuft noch) — sofort
    else:
        # Messdatei und Sidecar liest ein Thread (H39), eine lange Strecke mit (H80); danach
        # füllt sich die Ansicht, sofern sie noch die aktuelle ist (wie der Ticker oben, H35)
        ansicht_nummer = state.route_nummer
        inhalt.controls = [
            ft.Row(
                spacing=10,
                controls=[
                    ft.ProgressRing(width=20, height=20, stroke_width=2),
                    ft.Text(
                        "HRV-Aufnahme wird gelesen …" if hrv_da else "Strecke wird gelesen …",
                        opacity=0.7,
                    ),
                ],
            )
        ]

        def laden_und_rechnen() -> tuple[
            list[Punkt], StreckenRechner | None, tuple[Recording, Korrigiert] | None, str | None
        ]:
            gelesen, rechner = strecke_lesen()
            try:
                geladen_ = hrv_laden(bezug, vorgabe) if hrv_da else None
            except (OSError, ValueError) as f:  # die Strecke zeigt sich trotzdem
                return gelesen, rechner, None, str(f)
            with contextlib.suppress(Exception):  # Vorrechnen ist nur Vorarbeit
                hrv_vorrechnen(
                    geladen_, rechner.splits_mit_rest() if rechner is not None else [], bezug, ekg
                )
            return gelesen, rechner, geladen_, None

        async def laden_async() -> None:
            nonlocal punkte, r
            fehler: str | None = None
            hrv: tuple[Recording, Korrigiert] | None = None
            try:
                punkte, r, hrv, fehler = await asyncio.to_thread(laden_und_rechnen)
            except (OSError, ValueError) as f:
                fehler = str(f)
            if state.route_nummer != ansicht_nummer:
                return  # die Ansicht ist schon verlassen
            gpx_knopf.disabled = not punkte
            schere.visible = bool(punkte) and not unterwegs
            fuellen(hrv, fehler)
            with contextlib.suppress(Exception):
                page.update()

        page.run_task(laden_async)
    return view


# ---------------------------------------------------------------------------
# Für den Reiter „Messung → Aufzeichnungen"
# ---------------------------------------------------------------------------


def strecken_zeilen(page: ft.Page, state: AppState) -> list[ft.Control]:
    """Die Trainings des Profils für die Liste der Aufzeichnungen — neueste zuerst."""

    def oeffner(strecke_id: str) -> Callable[[], Any]:
        async def handler() -> None:
            await page.push_route(f"/ausdauer/{strecke_id}")

        return handler

    zeilen: list[ft.Control] = []
    strecken = state.strecken.alle(state.profil.id)
    # „mit HRV“ über die Einheit: eine Abfrage für alle Zeilen statt `hrv_bezug` je Zeile (H79)
    hrv_einheiten: set[str] = set()
    if getattr(state, "einheiten", None) is not None:
        with contextlib.suppress(Exception):
            hrv_einheiten = state.einheiten.mit_hrv(
                [s.einheit_id for s in strecken if s.einheit_id and not s.hrv_recording_id]
            )
    for s in strecken:
        lokal = s.started_at.astimezone()
        teile = [strecke_name(state, s)]
        if s.file_path:
            teile.append(km_text(s.distanz_m))
        teile.append(zeit_text(s.dauer_s))
        mit_hrv = bool(s.hrv_recording_id) or s.einheit_id in hrv_einheiten
        # Tipp = Auswertung; Zielsymbol oder Gedrückthalten: Auswertung · Tag (28.10.2026)
        from trainingsapp.data.hf_profil import RechenAusnahmeRepo
        from trainingsapp.ui import ziele_liste

        def ausnahme_umschalter(strecke_id: str) -> Callable[[], None]:
            def handler() -> None:
                jetzt_aus = state.ausnahmen.umschalten(
                    state.profil.id, RechenAusnahmeRepo.STRECKE, strecke_id
                )
                page.show_dialog(
                    ft.SnackBar(
                        ft.Text(
                            "Strecke zählt nicht mehr für Mittelwerte."
                            if jetzt_aus
                            else "Strecke zählt wieder mit."
                        )
                    )
                )

            return handler

        haupt, blatt = ziele_liste.auswertung_und_tag(
            page,
            " · ".join(teile),
            oeffner(s.id),
            lokal.date(),
            ausnahme=(
                state.ausnahmen.ist(state.profil.id, RechenAusnahmeRepo.STRECKE, s.id),
                ausnahme_umschalter(s.id),
            ),
        )
        zeilen.append(
            ft.ListTile(
                leading=ft.Icon(SPORT_SYMBOLE.get(s.sportart, ft.Icons.DIRECTIONS_RUN)),
                title=ft.Text(" · ".join(teile)),
                subtitle=ft.Text(
                    f"{lokal:%d.%m.%Y  %H:%M}" + ("  ·  mit HRV" if mit_hrv else ""),
                    size=12,
                ),
                trailing=ziele_liste.symbol(haupt, blatt),
                on_click=oeffner(s.id),
                on_long_press=blatt,
            )
        )
    return zeilen


__all__ = [
    "ausdauer_detail_view",
    "ausdauer_inhalt",
    "ausdauer_view",
    "km_text",
    "strecken_zeilen",
    "tempo_text",
    "verwaiste_dialog",
    "zeit_text",
]

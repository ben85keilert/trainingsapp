"""Reiter „Messung": oben „Live", „GPS" und „Aufzeichnungen" (Symbol neben dem Text,
damit die Zeile flach bleibt — Ben, 21.10.2026).

**Live.** Ohne Verbindung: Gerät suchen (oder den Simulator nehmen). Mit
Verbindung, von oben nach unten:

1. Status — Gerät, Akku und der Aufnahmeknopf, damit man nicht erst scrollen muss;
   darunter Titel und Beschreibung, schon vor dem Start (Ben, 17.10.2026).
2. Kacheln — welche, stellt man unter Einstellungen → HRV-Messung ein.
3. Eine Karte für die Kurven (Ben, 21.10.2026: Hauptkurve und Verlaufskurven dicht
   beieinander; Sortierung nach der Skizze vom 30.10.2026): Titelzeile mit „korrigiert“
   als Symbol, dann die Zeilen mit Überschrift — Zeitachse (Breiten, Uhrzeit), Abschnitte
   —, die Hauptkurve (RR- bzw. PPI-Tachogramm), direkt darunter die Notizen (Griff
   darunter zieht die Liste höher oder niedriger), dann Spektrum bzw. Poincaré und die
   Verlaufskurven (`components.analyse`, eingebettet). Bereich Zeit ↔ Frequenz ↔
   Nichtlinear und die Chips stehen seit dem 10.11.2026 im Blatt „Fenster & Darstellung“
   (A21).
   Sendet das Gerät nur die Herzfrequenz (Uhren im Übertragungsmodus — im Geräteprofil
   hinterlegt, sonst erkannt), ist die Hauptkurve der Puls in bpm (`nur_puls`, 17.10.2026).

**Knöpfe an der Kurve wie in der Aufzeichnung** (Ben, 21.10.2026): Ablesen, Vollbild,
Fenster & Darstellung (Zeitachse eintippen, feste Werteachsen) und das Menü ⋮ mit
Info („So liest du die Kurven“), automatischer Korrektur und den Ansichten. Ablesen
hält die Kurve an wie im Vollbild; „Live“ läuft wieder mit und beendet es.

Das Verbindungsprotokoll (Diagnose) öffnet ein Knopf in der Gerätezeile oben.

Die laufende Messung liegt im `AppState` (`state.messlauf`), nicht in dieser
Ansicht — sonst risse sie bei jedem Reiterwechsel ab (L03). Die Ansicht
schaut nur zu: `Messlauf` meldet neue Werte über einen Beobachter, und die
Ansicht frischt Kacheln und Kurven auf (höchstens zweimal je Sekunde).

Live wird nichts an den Rohdaten verändert. Artefakte werden markiert (rote
Punkte), die korrigierte Kurve ist eine Anzeige; gespeichert werden immer
die Rohwerte. Korrigiert wird nachträglich in der Aufzeichnung.

**GPS.** Das Ausdauertraining selbst (`views.ausdauer.ausdauer_inhalt`): Sportart,
GPS an/aus, „Training starten“ — und läuft eines, seine Zahlen und die Karte. Bis
26.10.2026 stand hier nur ein Knopf, der erst zur Seite `/ausdauer` führte (Ben: „Diesen
Zwischenschritt nimm bitte heraus“). Der Bereich wird noch umgebaut (Katalog A17: Tempo
entlang der Strecke, eingefärbte Kurvenabschnitte, Kurve Strecke/Zeit gegen HF).

**Aufzeichnungen.** Zwei Unterreiter: „Strecken" (die Trainings, `strecken_zeilen`) und
„HRV" (die gespeicherten Messungen des Profils, neueste zuerst, „Alle exportieren").
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import flet as ft
from hrv_core import herzfrequenz as hz
from hrv_core.aufnahme import backup_entfernen, backup_lesen
from hrv_core.ausschnitte import FARBEN as ABSCHNITT_FARBEN
from hrv_core.regeln import Korrekturregeln
from hrv_core.trends import KENNZAHLEN

from trainingsapp import config
from trainingsapp.config import datenverzeichnis, messungenverzeichnis
from trainingsapp.core import tutorial as tu
from trainingsapp.core.hf_training import BEZUG_AUFNAHME, BEZUG_NAMEN
from trainingsapp.core.hf_ziel import wertebereich, ziel_grenzen
from trainingsapp.core.hrv_ansicht import HF_SPANNE_MIN_BPM, ROH, ROH_MAX_MS, ROH_MIN_MS
from trainingsapp.core.hrv_einstellungen import (
    HF_MITTEL_S,
    SICHT_HF,
    SICHT_HRV,
    HrvEinstellungen,
)
from trainingsapp.core.hrv_export import adresse_maskieren, export_zip, zugehoerige_dateien
from trainingsapp.core.laufend import minuten
from trainingsapp.core.models import HrvRecording
from trainingsapp.core.models import jetzt as utc_jetzt
from trainingsapp.core.timer import (
    MESSDAUERN_MIN,
    TimerLauf,
    TimerProfil,
    dauer_text,
    ende_frage,
    messdauer,
)
from trainingsapp.core.zeitangabe import DAUER, UHR
from trainingsapp.data.hf_profil import RechenAusnahmeRepo
from trainingsapp.devices.base import DeviceInfo, Verbindung
from trainingsapp.devices.einheit import Einheitslauf, HrvBaustein, TimerBaustein
from trainingsapp.devices.gatt import adapter_warnung
from trainingsapp.devices.messlauf import NUR_PULS_NACH as NUR_PULS_NACH  # Re-Export (H40)
from trainingsapp.devices.messlauf import (
    ZWISCHEN_ZUSATZ,
    Gespeichert,
    Messlauf,
    backup_wiederherstellen,
    teile_zusammenfuegen,
)
from trainingsapp.devices.profiles import geraeteart, reifegrad_text
from trainingsapp.devices.simulated import (
    SIM_PPI,
    SIM_PREFIX,
    SIM_PULS,
    SIM_SYNTH,
    SimulatedSource,
)
from trainingsapp.ui import einheit as einheit_ui
from trainingsapp.ui import gurt_leerlauf, ziele_liste
from trainingsapp.ui import tutorial as tutorial_ui
from trainingsapp.ui.components import zaehl_stand
from trainingsapp.ui.components.analyse import Analyse
from trainingsapp.ui.components.atem_live import einatem_schatten
from trainingsapp.ui.components.dialoge import Erledigt, reste_dialog, schliessen
from trainingsapp.ui.components.hf_sicht import (
    EINSTELLUNGEN as HF_EINSTELLUNGEN,
)
from trainingsapp.ui.components.hf_sicht import (
    HF_INFO,
    ZIEL_FARBE,
    alarm_text,
    bezug_wahl,
    erholung_block,
    erholung_gruppe,
    hf_baender,
    hf_kacheln,
    hf_kopf,
    sicht_wahl,
    skala,
    wertebereich_gruppe,
    zeit_je_bereich,
    ziel_blatt,
    ziel_seite,
    ziel_zeile,
)
from trainingsapp.ui.components.kacheln import (
    HF_KACHELN,
    anzeige,
    kachel_werte,
)
from trainingsapp.ui.components.karte import gruppe, info_eintrag, karte
from trainingsapp.ui.components.karte import titel as kartentitel
from trainingsapp.ui.components.korrektur_blatt import korrektur_blatt, regler_eintrag
from trainingsapp.ui.components.kurve import RR_SPANNE_MIN_MS, Reihe, kurve, y_grenzen
from trainingsapp.ui.components.live_abschnitte import LiveAbschnitte
from trainingsapp.ui.components.notizen import (
    Notizfeld,
    senkrechte,
    uebungs_katalog,
    uebungsquellen,
)
from trainingsapp.ui.components.scroll import scroll_merken
from trainingsapp.ui.components.sensorblatt import diagnosemodus_knopf
from trainingsapp.ui.components.strecken_export import strecken_export_fragen
from trainingsapp.ui.components.titel import (
    geuebte_plaene,
    titel_blatt,
    titel_kopf,
    titel_vorschlaege,
)
from trainingsapp.ui.components.verlauf import (
    ECKIG_RADIUS,
    FARBEN,
    Werteachse,
    Zeitachse,
    darstellung_blatt,
    darstellung_knopf,
    kurvengruppen,
)
from trainingsapp.ui.components.vollbild import (
    Ablesewert,
    ablese_karte,
    geraet_wert,
    intervall_werte,
    kennzahl_werte,
    markieren,
    werteachsen,
)
from trainingsapp.ui.components.vollbild import achse as werteachse
from trainingsapp.ui.components.weitergeben import weitergeben, zeitstempel
from trainingsapp.ui.components.zeit_stellen import zeit_blatt
from trainingsapp.ui.components.zeitachse import achse, achsen_knopf
from trainingsapp.ui.components.zeitfenster import (
    BreitenSatz,
    Fenster,
    breiten_auswahl,
    breiten_nachziehen,
    breiten_wahl,
    wischbar,
)
from trainingsapp.ui.hf_live import HfLive, stumm_knoepfe_zeiten
from trainingsapp.ui.state import AppState
from trainingsapp.ui.training import bewegung_packen, bewegung_vorbereiten


def _protokoll(lauf: Messlauf, zeilen: int = 20) -> list[str]:
    """Die letzten Diagnosezeilen der Quelle (PolarQuelle führt sie mit)."""
    return list(getattr(lauf.quelle, "protokoll", []))[-zeilen:]


def diagnose_blatt(page: ft.Page, lauf: Messlauf) -> ft.BottomSheet:
    """Das Verbindungsprotokoll — die letzten Zeilen zum Ansehen, das ganze zum Teilen.

    Ein Blatt hinter einem Knopf in der Gerätezeile (Ben, 17.10.2026: stand vorher als
    Klappfeld ganz unten in der Ansicht).
    """
    zeilen = _protokoll(lauf, 40)

    async def teilen() -> None:
        # Verlässt das Gerät — darum ohne Bluetooth-Adresse, wie die Exportkopie (S10)
        text = adresse_maskieren(lauf.diagnose())
        if not text:
            page.show_dialog(ft.SnackBar(ft.Text("Noch keine Einträge im Protokoll.")))
            return
        await weitergeben(page, f"diagnose_{zeitstempel()}.txt", text.encode("utf-8"), "text/plain")

    return ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        content=ft.Container(
            padding=ft.Padding.only(left=16, right=16, bottom=20),
            content=ft.Column(
                tight=True,
                spacing=8,
                controls=[
                    ft.Text("Diagnose", size=17, weight=ft.FontWeight.W_600),
                    ft.Text(
                        f"{lauf.geraet_name or 'Gerät'} — die letzten Zeilen des "
                        "Verbindungsprotokolls. Teilen schickt das ganze Protokoll.",
                        size=12,
                        opacity=0.7,
                    ),
                    ft.Text(
                        "\n".join(zeilen) or "noch keine Einträge",
                        size=11,
                        selectable=True,
                        font_family="monospace",
                    ),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.END,
                        controls=[
                            ft.TextButton("Protokoll teilen", icon=ft.Icons.SHARE, on_click=teilen)
                        ],
                    ),
                ],
            ),
        ),
    )


def diagnose_knopf(page: ft.Page, lauf: Messlauf) -> ft.Control:
    """Unauffälliger Knopf zum Verbindungsprotokoll — der Simulator führt keines."""
    return ft.IconButton(
        ft.Icons.RECEIPT_LONG_OUTLINED,
        icon_size=20,
        tooltip="Diagnose: Verbindungsprotokoll",
        visible=not lauf.simulation,
        on_click=lambda: page.show_dialog(diagnose_blatt(page, lauf)),
    )


async def _hintergrund(state: AppState, lauf: Messlauf, an: bool, text: str = "") -> None:
    """Vordergrunddienst an/aus — nur in der Android-App (über `FletBleTransport`).

    Solange er läuft, misst und zeichnet die App auch bei ausgeschaltetem
    Display oder in einer anderen App weiter. Ein Fehler stoppt die Messung
    nicht; er landet im Diagnoseprotokoll.
    """
    transport = state.ble_transport
    if transport is None or not hasattr(transport, "hintergrund"):
        return
    fehler = await transport.hintergrund(an, "HRV-Messung läuft", text)
    protokoll = getattr(lauf.quelle, "protokoll", None)
    if protokoll is not None:
        zeile = f"Hintergrunddienst {'gestartet' if an else 'beendet'}"
        protokoll.append(
            f"{time.strftime('%H:%M:%S')} " + (f"{zeile} — FEHLER: {fehler}" if fehler else zeile)
        )


#: Eine Schreibweise für alle Zeiten (N26)
_uhr = minuten


def tachogramm(
    lauf: Messlauf,
    x_von: float,
    x_bis: float,
    *,
    korrigiert: bool,
    verity: bool,
    marken: list[Reihe] = (),  # type: ignore[assignment]
    hoehe: int = 180,
    x_text: Callable[[float], str] | None = None,
    x_null: float = 0.0,
    y_fest: tuple[float, float] | None = None,
) -> ft.Control:
    """Die Live-Hauptkurve: Rohwerte grau, gewertet farbig, Artefakte rot, dazu ``marken``.
    ``x_text``/``x_null``: Beschriftung der Zeitachse (`kurve`); ``y_fest``: feste
    Werteachse (`Ansicht.y_achsen`)."""
    return kurve(
        [*tachogramm_reihen(lauf, x_von, x_bis, korrigiert=korrigiert), *marken],
        einheit="PPI ms" if verity else "RR ms",
        hoehe=hoehe,
        x_von=x_von,
        x_bis=x_bis,
        y_spanne_min=RR_SPANNE_MIN_MS,
        x_text=x_text,
        x_null=x_null,
        y_fest=y_fest,
    )


def tachogramm_reihen(
    lauf: Messlauf, x_von: float, x_bis: float, *, korrigiert: bool
) -> list[Reihe]:
    """Die Reihen des Live-Tachogramms im Ausschnitt — auch fürs Vollbild (`live_vollbild`)."""
    punkte = [p for p in lauf.live.punkte(seit_s=x_von) if p.t_s <= x_bis]
    mit_rr = [p for p in punkte if p.rr_ms > 0]
    # Grau: alles, was der Sensor geliefert hat — auch vom Gerät verworfene
    # Intervalle; so bleibt die Kurve durchgehend (Verity Sense).
    grau: list[tuple[float, float]] = []
    grau_naehte: list[int] = []
    rr_linie: list[tuple[float, float]] = []
    rr_naehte: list[int] = []  # davor verworfen oder Lücke: Linie reißt ab
    offen = False
    for p in mit_rr:
        if p.naht_davor and grau:
            grau_naehte.append(len(grau))
        if ROH_MIN_MS < p.rr_ms < ROH_MAX_MS:
            grau.append((p.t_s, float(p.rr_ms)))
        wert = p.rr_korr if korrigiert else float(p.rr_ms)
        if p.verworfen or wert is None:
            offen = True
            continue
        if (offen or p.naht_davor) and rr_linie:
            rr_naehte.append(len(rr_linie))
        offen = False
        rr_linie.append((p.t_s, wert))
    artefakte = [
        (p.t_s, float(p.rr_ms)) for p in mit_rr if p.artefakt and ROH_MIN_MS < p.rr_ms < ROH_MAX_MS
    ]
    return [
        Reihe(grau, farbe=ft.Colors.OUTLINE, breite=1, naehte=grau_naehte, skala=False),
        Reihe(rr_linie, farbe=ft.Colors.PRIMARY, naehte=rr_naehte),
        Reihe(artefakte, farbe=FARBEN["rot"], nur_punkte=True, skala=False),
    ]


# -- Ablesen live: hochkant und im Vollbild dasselbe (Ben, 21.10.2026) -------------------


def _schlaege_um(lauf: Messlauf, x: float) -> list[float]:
    return [p.t_s for p in lauf.live.punkte(seit_s=x - 10) if p.rr_ms > 0 and p.t_s <= x + 10]


def schlag_bei_live(lauf: Messlauf, x: float) -> float:
    """Der Schlag, der ``x`` am nächsten liegt — dort steht der Ablesestrich."""
    zeiten = _schlaege_um(lauf, x)
    return min(zeiten, key=lambda t: abs(t - x)) if zeiten else x


def strich_anfang_live(lauf: Messlauf, x_von: float, x_bis: float) -> float:
    """Wo der Strich beim Einschalten steht: mitten in den Daten des Ausschnitts — am
    Anfang einer Messung reicht das Fenster weiter als die Daten."""
    return schlag_bei_live(lauf, (max(x_von, 0.0) + min(x_bis, lauf.jetzt_s())) / 2)


def schlag_weiter_live(lauf: Messlauf, x: float, richtung: int) -> float:
    """Der nächste Schlag vor (``richtung`` 1) bzw. hinter ``x`` — ohne einen: ``x``."""
    weiter = [t for t in _schlaege_um(lauf, x) if (t - x) * richtung > 1e-6]
    return min(weiter, key=lambda t: abs(t - x)) if weiter else x


def ablese_werte_live(
    lauf: Messlauf,
    x: float,
    gesehen: dict[str, tuple[str, list[tuple[float, float]]]],
    *,
    korrigiert: bool,
    verity: bool,
) -> list[Ablesewert]:
    """RR bzw. PPI am Strich (korrigiert, wenn die Kurve es zeigt), HF, HF Gerät und die
    gezeichneten Verlaufskurven (``gesehen``)."""
    punkte = [p for p in lauf.live.punkte(seit_s=x - 3) if p.rr_ms > 0 and p.t_s <= x + 3]
    p = min(punkte, key=lambda q: abs(q.t_s - x), default=None)
    rr = zusatz = None
    if p is not None:
        rr = p.rr_korr if korrigiert and p.rr_korr else float(p.rr_ms)
        zusatz = " (verworfen)" if p.verworfen else " (auffällig)" if p.artefakt else ""
    return (
        intervall_werte(rr, zusatz or "", verity=verity)
        + geraet_wert(lauf.live.hf_reihe(), x)
        # hf_geraet steht schon da, aus dem Gerät
        + kennzahl_werte(gesehen, x, ohne=("hf_geraet",))
    )


def ablese_kopf_live(lauf: Messlauf, x: float) -> str:
    """„2:15 · 14:03:05 Uhr“ — die Stelle des Strichs, mit Uhrzeit, wenn es eine gibt."""
    zb = lauf.notiz_zeitbezug()
    uhr = zb.uhr(zb.anker(x)) if zb is not None else ""
    return _uhr(x) + (f" · {uhr} Uhr" if uhr else "")


def ohne_rr() -> list[str]:
    """Bei einem reinen Pulsgeber lässt sich aus RR nichts rechnen — nur „HF Gerät"."""
    return [k for k in KENNZAHLEN if k != "hf_geraet"]


def nur_puls(lauf: Messlauf) -> bool:
    """Sendet das Gerät nur die Herzfrequenz? Entscheidet der Messlauf (`Messlauf.nur_puls`,
    H40) — die Ansicht fragt nur."""
    return lauf.nur_puls()


def pulskurve(
    lauf: Messlauf,
    x_von: float,
    x_bis: float,
    *,
    marken: list[Reihe] = (),  # type: ignore[assignment]
    hoehe: int = 180,
    x_text: Callable[[float], str] | None = None,
    x_null: float = 0.0,
    y_fest: tuple[float, float] | None = None,
) -> ft.Control:
    """Die Hauptkurve eines reinen Pulsgebers: die Herzfrequenz des Geräts in bpm."""
    punkte = [(t, h) for t, h in lauf.live.hf_reihe() if x_von <= t <= x_bis]
    return kurve(
        [Reihe(punkte, farbe=ft.Colors.PRIMARY), *marken],
        einheit="HF bpm",
        hoehe=hoehe,
        x_von=x_von,
        x_bis=x_bis,
        y_spanne_min=HF_SPANNE_MIN_BPM,
        x_text=x_text,
        x_null=x_null,
        y_fest=y_fest,
    )


#: Hinter dem „i“ im Kartentitel (Ben, 17.10.2026: vorher grauer Text unter den Notizen)
TACHOGRAMM_INFO = """\
- **Grau:** alle Rohwerte, auch vom Sensor verworfene
- **Farbig:** gewertet
- **Rote Punkte:** Artefakte — markiert, nicht verändert
- **Gelb:** Notizen

Waagrecht wischen blättert zurück. Gespeichert werden immer die Rohwerte; korrigiert
wird in der Aufzeichnung.

Titel, Beschreibung und Notizen lassen sich schon vor dem Start eintragen.
„Aufnahme starten“ beginnt die Kurven neu.
"""

PULS_INFO = """\
Dieses Gerät sendet nur die **Herzfrequenz** (bpm), keine Abstände von Schlag zu
Schlag. Darum zeigt die Kurve den Puls, und HRV-Werte gibt es nicht.

Welche Geräte das sind, steht im Geräteprofil — etwa Uhren, die ihre Herzfrequenz
übertragen. Kommt doch ein Intervall an, wird die Kurve zum Tachogramm.

- **Gelb:** Notizen

Waagrecht wischen blättert zurück. Titel, Beschreibung und Notizen lassen sich schon
vor dem Start eintragen; „Aufnahme starten“ beginnt die Kurve neu.
"""


# ---------------------------------------------------------------------------
# Verbinden
# ---------------------------------------------------------------------------


#: Was das „i“ im Menü neben „Stopp & speichern“ erklärt (A21, Ben 10.11.2026)
SPEICHERN_INFO = (
    "**Zwischenstand speichern.** Die Aufnahme bis hier wird eine Aufzeichnung, die du gleich "
    "auswerten kannst — dieselbe Aufnahme läuft weiter. Am Ende steht alles in **einer** "
    "Datei; sie ersetzt den Zwischenstand. Notizen und Abschnitte, die du am Zwischenstand "
    "ergänzt, kommen mit; Zuschnitt und Korrektur nicht.\n\n"
    "**Teil speichern, weiter aufnehmen.** Die Aufnahme wird geteilt: Der Teil bis hier wird "
    "eine eigene Datei, danach beginnt ein neuer Teil bei 0:00. Am Ende hast du mehrere "
    "Dateien."
)


def aufnahme_eintragen(
    state: AppState, ergebnis: Gespeichert, subject_id: str | None = None
) -> HrvRecording:
    """Eine gespeicherte Aufnahme in die Liste eintragen — auch fürs Ausdauertraining.

    ``subject_id``: das Profil beim **Start** der Messung (`Messlauf.subject_id`);
    ohne Angabe das gerade aktive.

    **Zwischenstände** (A21, Ben 10.11.2026): Ein Zwischenstand (`Gespeichert.zwischenstand`)
    steht mit dem Zusatz „(Zwischenstand)“ in der Liste, sein Titel wird nicht gemerkt. Die
    ganze Aufnahme **ersetzt** ihre Zwischenstände (`Gespeichert.ersetzt`): deren Zeilen
    verschwinden, die Dateien samt Beiwerk werden gelöscht."""
    titel = ergebnis.recording.titel
    if ergebnis.zwischenstand:
        titel = f"{titel} (Zwischenstand)" if titel else "Zwischenstand"
    eintrag = HrvRecording(
        subject_id=subject_id or state.profil.id,
        file_path=ergebnis.pfad.relative_to(messungenverzeichnis()).as_posix(),
        sha1=ergebnis.sha1,
        geraet=ergebnis.recording.geraet,
        geraet_profil=ergebnis.recording.geraet_profil or "ble_generic",
        intervall_quelle=ergebnis.recording.intervall_quelle or "ekg_rr",
        datenqualitaet=ergebnis.recording.effektive_qualitaet(),
        started_at=ergebnis.started_at,
        duration_s=ergebnis.dauer_s,
        coverage_pct=ergebnis.abdeckung_pct,
        n_gaps=ergebnis.n_luecken,
        note=ergebnis.recording.notiz,
        title=titel,
    )
    state.hrv.anlegen(eintrag)
    # Erst wenn die ganze Aufnahme in der Liste steht, gehen ihre Zwischenstände (H92):
    # scheitert das Anlegen, bleibt wenigstens der letzte Zwischenstand sichtbar.
    for alt in ergebnis.ersetzt:
        zwischenstand_entfernen(state, alt)
    if not ergebnis.zwischenstand:
        state.hrv.titel_merken(eintrag.subject_id, eintrag.title)
    return eintrag


def zwischenstand_entfernen(state: AppState, pfad: Path) -> None:
    """Ein Zwischenstand ist von der ganzen Aufnahme ersetzt: Zeile aus der Liste, Datei und
    alles, was neben ihr entstand (Abschnitte, Korrektur, Zuschnitt), löschen. Nur Dateien,
    deren Name mit dem des Zwischenstands beginnt — der trägt immer `ZWISCHEN_ZUSATZ`."""
    if ZWISCHEN_ZUSATZ not in pfad.stem:
        return
    with contextlib.suppress(ValueError):
        zeile = state.hrv.zur_datei(pfad.relative_to(messungenverzeichnis()).as_posix())
        if zeile is not None:
            state.hrv.loeschen(zeile.id)
    with contextlib.suppress(OSError):
        # Nur die Datei und ihr Beiwerk — nicht, was mit demselben Anfang eine eigene
        # Aufzeichnung ist (aus Zwischenständen Zusammengefügtes, H88)
        for datei in zugehoerige_dateien(pfad):
            datei.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Liegengebliebene Crash-Backups (Akku leer, Absturz während der Aufnahme)
# ---------------------------------------------------------------------------


def backup_uebernehmen(state: AppState, pfad: Path) -> HrvRecording | None:
    """Ein Crash-Backup als Messung nachtragen (Ben, 15.10.2026: Akku während einer
    4-h-Aufnahme leer, Messung weg). Die Messdatei entsteht neben dem Backup
    (`devices.messlauf.backup_wiederherstellen`), der Eintrag gehört dem Profil beim
    Start, falls es das noch gibt — sonst dem aktiven. ``None``: nichts eingetragen
    (Backup ohne Schlag, oder die Messung stand schon in der Liste)."""
    return backup_eintragen(state, pfad, backup_wiederherstellen(pfad))


def backup_eintragen(
    state: AppState, pfad: Path, ergebnis: Gespeichert | None
) -> HrvRecording | None:
    """Der Datenbankteil von `backup_uebernehmen` — im Thread der Oberfläche (SQLite).

    Das Schreiben der Messdatei (`backup_wiederherstellen`) darf vorher in einem
    eigenen Thread laufen; hier wird nur noch eingetragen.
    """
    state.hrv_backups = [p for p in state.hrv_backups if p != pfad]
    if ergebnis is None:
        return None
    file_path = ergebnis.pfad.relative_to(messungenverzeichnis()).as_posix()
    if file_path in state.hrv.dateipfade():
        return None  # Speichern lief durch, nur das Backup blieb liegen
    subject_id = ergebnis.subject_id
    if not subject_id or state.profile.laden(subject_id) is None:
        subject_id = state.profil.id
    return aufnahme_eintragen(state, ergebnis, subject_id)


def _backup_beschriftung(pfad: Path) -> str:
    """„Polar H10 vom 15.10.2026 08:00, 3 h 58 min" — aus dem Kopf, zur Not aus dem Namen."""
    try:
        rec, _ = backup_lesen(pfad)
    except (OSError, ValueError):
        return pfad.name
    geraet = rec.geraet or "Messung"
    wann = rec.start_utc.astimezone().strftime("%d.%m.%Y %H:%M") if rec.start_utc else "?"
    minuten = int(rec.dauer_s // 60)
    dauer = f"{minuten // 60} h {minuten % 60} min" if minuten >= 60 else f"{minuten} min"
    return f"{geraet} vom {wann}, {dauer}"


def backup_dialog(page: ft.Page, state: AppState) -> ft.AlertDialog:
    """Beim Start: je Backup „Wiederherstellen" oder „Löschen", unten „Später".

    Der Ablauf steckt in `components.dialoge.reste_dialog` (gemeinsam mit
    `views.ausdauer.verwaiste_dialog`). Wiederherstellen schreibt die Messdatei in
    einem eigenen Thread — eine 4-h-Aufnahme braucht am Handy ein paar Sekunden —,
    erst der Eintrag in die Datenbank läuft hier. Nach dem letzten Wiederherstellen
    öffnet sich die Messung, sobald der Dialog zu ist.
    """

    async def wiederherstellen(pfad: Path) -> Erledigt:
        try:
            ergebnis = await asyncio.to_thread(backup_wiederherstellen, pfad)
        except FileNotFoundError:  # schon erledigt — kein Fehler, nur nichts mehr zu tun
            state.hrv_backups = [p for p in state.hrv_backups if p != pfad]
            return Erledigt("Die Sicherung war schon weg.")
        eintrag = backup_eintragen(state, pfad, ergebnis)
        if eintrag is None:
            return Erledigt("Sicherung war leer oder die Messung stand schon in der Liste.")
        return Erledigt("Messung wiederhergestellt.", f"/messung/{eintrag.id}")

    def loeschen(pfad: Path) -> Erledigt:
        # Kopf, Journal der Schläge und alle Journale des Beiwerks (EKG, Mitschnitt) — vorher
        # blieben die Journale liegen (V5, `docs/plan_diagnosemodus.md`)
        backup_entfernen(pfad)
        state.hrv_backups = [p for p in state.hrv_backups if p != pfad]
        return Erledigt("Sicherung gelöscht.")

    return reste_dialog(
        page,
        titel="Unvollständige Messung gefunden",
        text="Die App wurde während einer Messung beendet (Akku leer, Absturz). "
        "Die Sicherung liegt noch auf dem Handy — als Messung wiederherstellen "
        "oder löschen?",
        offen=lambda: list(state.hrv_backups),
        beschriftung=_backup_beschriftung,
        knopf="Wiederherstellen",
        uebernehmen=wiederherstellen,
        loeschen=loeschen,
    )


def _verbinden_teil(page: ft.Page, state: AppState) -> ft.Control:
    ergebnisse = ft.Column(spacing=0, visible=False)
    bekannte = ft.Column(spacing=0)
    hinweis_text = ft.Text("", size=12, opacity=0.7, visible=False)
    ring = ft.ProgressRing(width=18, height=18, stroke_width=2, visible=False)

    def diagnose_angeboten() -> bool:
        return config.ist_aktiv("diagnosemodus") and state.hrv_einstellungen().diagnose_anbieten

    def zeile(info: DeviceInfo) -> ft.Control:
        # Ehrlich: „Brustgurt" nur, wenn Name oder Profil es sicher sagen
        teile = [geraeteart(info.name, info.profil_id)]
        if info.rssi is not None:
            teile.append(f"{info.rssi} dBm")
        knoepfe: list[ft.Control] = []
        if diagnose_angeboten():
            # Diagnosemodus: Reifegrad des Treibers (hrv-core) und Rohmitschnitt ohne Messung —
            # auch für Geräte ohne Herzfrequenz-Dienst (Plan §2.8)
            teile.append(f"Treiber {reifegrad_text(info.profil_id) or 'unbekannt'}")
            knoepfe.append(
                ft.IconButton(
                    ft.Icons.BUG_REPORT_OUTLINED,
                    tooltip="Rohmitschnitt ohne Messung (Geräteprobe)",
                    on_click=probe_oeffner(info),
                )
            )
        if info.profil_id or not diagnose_angeboten():
            knoepfe.append(ft.FilledTonalButton("Verbinden", on_click=verbinder(info)))
        return ft.ListTile(
            leading=ft.Icon(ft.Icons.BLUETOOTH),
            title=ft.Text(info.name or info.id),
            subtitle=ft.Text("  ·  ".join(teile), size=12),
            trailing=ft.Row(tight=True, spacing=4, controls=knoepfe),
        )

    def probe_oeffner(info: DeviceInfo) -> Callable[[], Any]:
        async def handler() -> None:
            if state.messlauf is not None and state.messlauf.verbunden:
                warnen("Erst die Messung trennen — ein Gerät hat nur eine Verbindung.")
                return
            state.probe_ziel = (info.id, info.name)
            if state.geraeteprobe is not None and not state.geraeteprobe.laeuft:
                state.geraeteprobe = None
            await page.push_route("/geraeteprobe")

        return handler

    def bekannte_zeichnen() -> None:
        """„Zuletzt verbunden" — ein Tipp verbindet direkt, ohne Suche."""
        geraete = state.bekannte_geraete()
        bekannte.controls = []
        if geraete:
            bekannte.controls.append(ft.Text("Zuletzt verbunden", size=12, opacity=0.75))
        for g in geraete:
            teile = [geraeteart(g.name, g.profil_id)]
            if g.zuletzt_text():
                teile.append(f"zuletzt {g.zuletzt_text()}")
            bekannte.controls.append(
                ft.ListTile(
                    leading=ft.Icon(ft.Icons.BLUETOOTH_CONNECTED),
                    title=ft.Text(g.name),
                    subtitle=ft.Text("  ·  ".join(teile), size=12),
                    on_click=bekannt_verbinder(g.id, g.name),
                    trailing=ft.IconButton(
                        ft.Icons.CLOSE,
                        tooltip="Aus der Liste nehmen",
                        on_click=vergesser(g.id),
                    ),
                    content_padding=ft.Padding.only(left=0, right=0),
                )
            )

    def bekannt_verbinder(geraet_id: str, name: str) -> Callable[[], Any]:
        async def handler() -> None:
            await verbinden(geraet_id, name)

        return handler

    def vergesser(geraet_id: str) -> Callable[[], None]:
        def handler() -> None:
            state.geraet_vergessen(geraet_id)
            bekannte_zeichnen()
            page.update()

        return handler

    def verbinder(info: DeviceInfo) -> Callable[[], Any]:
        async def handler() -> None:
            await verbinden(info.id, info.name)

        return handler

    async def bluetooth_warnung() -> str | None:
        """Ist der Adapter aus, ohne Berechtigung oder nicht da? Dann die Warnung statt
        einer Suche ins Leere (Ben, 28.10.2026)."""
        pruefen = getattr(state.ble_transport, "adapter_zustand", None)
        if pruefen is None:
            return None
        return adapter_warnung(await pruefen())

    def warnen(text: str) -> None:
        ring.visible = False
        hinweis_text.value = text
        hinweis_text.visible = True
        page.show_dialog(ft.SnackBar(ft.Text(text)))
        page.update()

    async def verbinden(device_id: str, name: str | None) -> None:
        """Einmal: Ein zweiter Tipp (Suchergebnis, „Zuletzt verbunden“, Simulator), während
        der erste Aufbau läuft, legte einen zweiten Messlauf auf denselben Transport (H70)."""
        lauf_jetzt = state.messlauf
        if getattr(state, "verbindet", False) or (
            lauf_jetzt is not None and lauf_jetzt.status.verbindung is Verbindung.VERBINDE
        ):
            return
        if lauf_jetzt is not None and lauf_jetzt.aufnahme is not None:
            # Ein neuer Messlauf ersetzte den alten samt seiner ungespeicherten Aufnahme (H93)
            warnen("Erst die laufende Aufnahme speichern („Stopp & speichern“ unter Live).")
            return
        state.verbindet = True
        try:
            await _verbinden(device_id, name)
        finally:
            state.verbindet = False

    async def _verbinden(device_id: str, name: str | None) -> None:
        hinweis_text.value = f"Verbinde mit {name or device_id} …"
        hinweis_text.visible = True
        ring.visible = True
        page.update()
        ekg = state.hrv_einstellungen().ekg_mitschreiben
        if device_id.startswith(SIM_PREFIX):
            quelle: Any = SimulatedSource(ekg=ekg)
        elif state.ble_transport is not None:
            from trainingsapp.devices.polar import PolarQuelle

            if (warnung := await bluetooth_warnung()) is not None:
                warnen(warnung)
                return
            einst = state.hrv_einstellungen()
            if config.ist_aktiv("diagnosemodus") and einst.diagnose_anbieten:
                # Diagnosemodus angeboten: ein Transport, der mithören kann — ohne
                # angehängten Mitschnitt zählt er nur (`devices.mitschnitt`, Plan §5)
                from trainingsapp.devices.mitschnitt import MitschnittTransport

                transport = MitschnittTransport(state.ble_transport)
                quelle = PolarQuelle(transport, ekg=ekg, protokoll=transport.protokoll)
            else:
                quelle = PolarQuelle(state.ble_transport, ekg=ekg)
        else:
            ring.visible = False
            hinweis_text.value = "Bluetooth gibt es nur in der App auf dem Handy."
            page.update()
            return
        lauf = Messlauf(
            quelle,
            backup_basis=datenverzeichnis(),
            regeln=state.korrekturregeln(),
            subject_id=state.profil.id,
            puffer_s=state.hrv_einstellungen().puffer_s,
        )
        # Das Protokollfeld „Atmung“ der Messdatei aus den Übungen der Aufnahme (Vertrag §5)
        lauf.atmung_protokoll = zaehl_stand.atmung_protokoll(state)
        state.messlauf = lauf
        try:
            await lauf.verbinden(device_id, name)
        except Exception as fehler:  # Gerät weg, Bluetooth aus, Berechtigung fehlt …
            state.messlauf = None
            ring.visible = False
            hinweis_text.value = (
                f"Verbinden fehlgeschlagen: {fehler}. Ist das Gerät an und in der Nähe? "
                "Sonst hilft „Geräte suchen“."
            )
            diagnose.content = ft.TextButton(
                "Diagnose ansehen",
                icon=ft.Icons.RECEIPT_LONG_OUTLINED,
                on_click=lambda: page.show_dialog(diagnose_blatt(page, lauf)),
            )
            diagnose.visible = True
            page.update()
            return
        if not device_id.startswith(SIM_PREFIX):
            state.geraet_merken(device_id, name or device_id, lauf.profil.id if lauf.profil else "")
        await _hintergrund(state, lauf, True, f"Verbunden mit {lauf.geraet_name}")

        async def laufen() -> None:
            try:
                await lauf.laufen()
            finally:
                await _hintergrund(state, lauf, False)

        page.run_task(laufen)
        # Ohne Messung trennt sich der Gurt nach der eingestellten Pause (Ben, 14.12.2026)
        page.run_task(gurt_leerlauf.wachen, page, state, lauf)
        state.neu_zeichnen()

    async def suchen() -> None:
        if state.ble_transport is None:
            hinweis_text.value = (
                "Bluetooth gibt es nur in der App auf dem Handy. "
                "Am Rechner zeigt der Simulator, wie es aussieht."
            )
            hinweis_text.visible = True
            page.update()
            return
        from trainingsapp.devices.polar import PolarQuelle

        if (warnung := await bluetooth_warnung()) is not None:
            warnen(warnung)
            return
        ring.visible = True
        hinweis_text.value = "Suche Geräte (8 s) — Gurt anfeuchten bzw. Sensor einschalten …"
        hinweis_text.visible = True
        ergebnisse.controls = []
        page.update()
        try:
            gefunden = await PolarQuelle(state.ble_transport).scan(8.0)
        except Exception as fehler:
            gefunden = []
            # Android ohne die Berechtigung „Geräte in der Nähe“ (Gerätetest T125, Ben
            # 11.11.2026): sagen, was zu tun ist, statt die Ausnahme der Plattform zu zeigen.
            if "BLUETOOTH_SCAN" in str(fehler) or "BLUETOOTH_CONNECT" in str(fehler):
                hinweis_text.value = (
                    "Die App darf nicht nach Geräten suchen. Erlaube „Geräte in der Nähe“ in "
                    "den Android-Einstellungen der App (App-Info → Berechtigungen) und suche "
                    "noch einmal."
                )
            else:
                hinweis_text.value = f"Suche fehlgeschlagen: {fehler}"
        else:
            hinweis_text.value = (
                f"{len(gefunden)} Gerät(e) gefunden."
                if gefunden
                else "Nichts gefunden. Ist Bluetooth an und der Sensor in der Nähe?"
            )
        ring.visible = False
        ergebnisse.controls = [zeile(i) for i in gefunden]
        ergebnisse.visible = bool(gefunden)
        page.update()

    def simulator(device_id: str, name: str) -> Callable[[], Any]:
        async def handler() -> None:
            await verbinden(device_id, name)

        return handler

    diagnose = ft.Container(visible=False)
    bekannte_zeichnen()

    verbinden_karte = karte(
        ft.Text("Gerät verbinden", size=18, weight=ft.FontWeight.W_600),
        ft.Text(
            "Polar H10 (Brustgurt, RR-Intervalle), Polar Verity Sense "
            "(optisch, Pulsintervalle) oder eine Uhr, die ihren Puls überträgt "
            "(nur Herzfrequenz). Den Gurt vorher anfeuchten.",
            size=12,
            opacity=0.7,
        ),
        bekannte,
        ft.Row(
            spacing=10,
            controls=[
                ft.FilledButton("Geräte suchen", icon=ft.Icons.SEARCH, on_click=suchen),
                ring,
            ],
        ),
        hinweis_text,
        ergebnisse,
        diagnose,
    )
    simulator_karte = karte(
        kartentitel("Ohne Gerät ausprobieren"),
        ft.Row(
            wrap=True,
            spacing=4,
            controls=[
                ft.TextButton(
                    "Simulator wie H10",
                    icon=ft.Icons.SCIENCE,
                    on_click=simulator(SIM_SYNTH, "Simulator H10"),
                ),
                ft.TextButton(
                    "Simulator wie Verity",
                    icon=ft.Icons.SCIENCE_OUTLINED,
                    on_click=simulator(SIM_PPI, "Simulator Verity"),
                ),
                # Wie eine Uhr, die nur den Puls sendet (Ben, 17.10.2026)
                ft.TextButton(
                    "Simulator wie Uhr (nur Puls)",
                    icon=ft.Icons.WATCH_OUTLINED,
                    on_click=simulator(SIM_PULS, "Simulator Uhr"),
                ),
            ],
        ),
    )
    return ft.Column(
        spacing=12,
        controls=[
            # Ankerpunkte der Tutorials (`ui/tutorial.py`)
            tutorial_ui.anker(state, "live.verbinden", verbinden_karte, radius=16),
            tutorial_ui.anker(state, "live.simulator", simulator_karte, radius=16),
        ],
    )


# ---------------------------------------------------------------------------
# Live
# ---------------------------------------------------------------------------


@dataclass
class _LiveReiter:
    """Der Reiter „Live“ oben: Text und Symbol, die der Sichtwechsel umschreibt (Ben,
    30.10.2026: „wenn man daran vorbei scrollt, rutscht der Button in das Live“)."""

    text: ft.Text
    symbol: ft.Icon


def _live_teil(
    page: ft.Page, state: AppState, lauf: Messlauf, reiter: _LiveReiter | None = None
) -> ft.Control:
    meine_nummer = state.live_ansicht
    einst = state.hrv_einstellungen()
    status_box = ft.Container()
    kacheln_box = ft.Container()
    rr_box = ft.Container()
    lage_box = ft.Container()
    letzte = 0.0
    #: Wischen läuft (bis zum Nachrechnen nach dem Loslassen): Spektrum bleibt stehen
    wischt = False
    wisch_auftrag = 0
    fenster = Fenster(einst.fenster_s, state.messung_ende_s)
    verity = bool(lauf.profil and lauf.profil.kann("pmd_ppi"))
    roh_titel = "PPI-Tachogramm" if verity else "RR-Tachogramm"
    #: Ablesen (Ben, 21.10.2026: live wie in der Aufzeichnung): an/aus, Stelle des Strichs
    #: und woraus die Karte zuletzt gebaut wurde
    ablesen: dict[str, Any] = {"an": False, "strich": None, "karte": None}
    ablese_box = ft.Container(visible=False)
    #: Hauptkurve als Puls (bpm) statt als Tachogramm — `nur_puls`, `modus_pruefen`
    modus = {"puls": nur_puls(lauf)}
    # -- Herzfrequenz-Sicht (Ben, 29.10.2026; hrv-research Entscheidung 10): zwei Sichten
    # auf einen Messlauf. Reine Pulsgeber öffnen immer die Herzfrequenz. Die Akkumulatoren
    # (Zeit je Bereich, Ø, Gipfel, TRIMP je Aufnahme und Abschnitt) liegen im Zustand, damit
    # sie den Neuaufbau der Ansicht überleben (`core.hf_training.LiveHf`).
    sicht = {"wert": SICHT_HF if modus["puls"] else state.hrv_sicht()}
    # Werte, Zielbereich-Ton, Erholung und Marken teilt die Ansicht mit dem HF-Vollbild
    # (`ui.hf_live.HfLive`, Ben 10.11.2026, A22)
    hl = HfLive(page, state, lauf)
    hf_profil_ = hl.profil
    hf_bereiche = hl.bereiche
    hf_box = ft.Container(visible=False)

    def anfang() -> float:
        """Ältester Punkt im Live-Puffer — weiter zurück geht es nicht."""
        return max(0.0, lauf.jetzt_s() - lauf.live.max_s)

    def einstellung_merken(**werte: Any) -> None:
        """Fensterbreite und „korrigiert" gelten auch beim nächsten Mal."""
        for name, wert in werte.items():
            setattr(einst, name, wert)
        aktuell_ = state.hrv_einstellungen()
        for name, wert in werte.items():
            setattr(aktuell_, name, wert)
        state.hrv_einstellungen_setzen(aktuell_)

    def breite_waehlen(breite_s: float) -> None:
        """Ein Breitenknopf oder die eingetippte Breite (Fenster & Darstellung) — gilt
        auch beim nächsten Mal. Zurückgeblättert bleibt der linke Rand stehen (Ben,
        26.10.2026); live folgt die Kurve weiter."""
        fenster.breite_links(breite_s, lauf.jetzt_s(), anfang())
        einstellung_merken(fenster_s=round(breite_s))
        breiten_knoepfe.selected = breiten_auswahl(breite_s, einst.breiten())
        aktualisieren(erzwingen=True)

    def zur_gegenwart() -> None:
        fenster.ende_s = None
        ablesen["an"] = False  # „Live" heißt: wieder mitlaufen (wie im Vollbild)
        aktualisieren(erzwingen=True)

    def atemuebung_an() -> None:
        """„Atemübung" in der Übersicht umschalten — langsames Atmen auswerten oder nicht."""
        an = not einst.atemuebung
        einstellung_merken(atemuebung=an)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(
                    "Atemübung: Auch langsames Atmen wird ausgewertet."
                    if an
                    else "Atemübung aus: Atemfrequenz erst ab 8/min."
                )
            )
        )
        aktualisieren(erzwingen=True)

    def gewischt() -> None:
        """Beim Wischen nur Kurve, Lage, Analyse und Ablesewerte — nicht die ganze Spalte."""
        nonlocal wischt
        wischt = True
        state.messung_ende_s = fenster.ende_s
        x_von, x_bis = fenster.bereich(lauf.jetzt_s(), anfang())
        rr_box.content = hauptkurve(x_von, x_bis)
        lage_box.content = lage()
        abschnitte_neu()
        analyse.zeichnen(x_von, x_bis, strich=strich())
        ablesen_zeichnen()
        for c in (rr_box, lage_box, analyse.control, ablese_box):
            with contextlib.suppress(Exception):
                c.update()

    # -- Ablesen: hält die Kurve an; Strich und Werte wie in der Aufzeichnung -----------

    def strich() -> float | None:
        return ablesen["strich"] if ablesen["an"] else None

    def ablesen_umschalten() -> None:
        ablesen["an"] = not ablesen["an"]
        if ablesen["an"]:
            if fenster.ende_s is None:
                fenster.ende_s = lauf.jetzt_s()  # anhalten, damit man ablesen kann
            x_von, x_bis = fenster.bereich(lauf.jetzt_s(), anfang())
            ablesen["strich"] = strich_anfang_live(lauf, x_von, x_bis)
        aktualisieren(erzwingen=True)

    def strich_setzen(x: float, *, zeichnen: bool = True) -> None:
        ablesen["strich"] = schlag_bei_live(lauf, x)
        if zeichnen:
            aktualisieren(erzwingen=True)

    def strich_schritt(richtung: int) -> None:
        """Ein Schlag vor oder zurück; die Kurve rückt mit und bleibt angehalten."""
        jetzt = ablesen["strich"]
        if jetzt is None:
            return
        neu = schlag_weiter_live(lauf, jetzt, richtung)
        ablesen["strich"] = neu
        x_von, x_bis = fenster.bereich(lauf.jetzt_s(), anfang())
        if not x_von <= neu <= x_bis:
            zeigen(neu)
            fenster.ende_s = fenster.ende_s or lauf.jetzt_s()
        aktualisieren(erzwingen=True)

    def ablesen_zeichnen() -> None:
        """Die Werte am Strich unter der Kurve — neu gebaut nur, wenn sich etwas ändert:
        Live frischt zweimal je Sekunde auf, und ein neu gebauter Knopf verlöre den Tipp."""
        x = strich()
        ablese_box.visible = x is not None
        if x is None:
            ablese_box.content, ablesen["karte"] = None, None
            return
        kopf = ablese_kopf_live(lauf, x)
        werte = ablese_werte_live(
            lauf, x, analyse.gesehen, korrigiert=einst.korrigiert, verity=verity
        )
        if (kopf, werte) != ablesen["karte"]:
            ablesen["karte"] = (kopf, werte)
            ablese_box.content = ablese_karte(
                kopf, "", werte, schritt=strich_schritt, schliessen=ablesen_umschalten
            )

    def kurve_tippen(x: float) -> None:
        if live_abschnitte.tippen(x):  # offener Abschnitts-Editor: die Grenze (P193)
            return
        if ablesen["an"]:
            strich_setzen(x)
        else:
            notizfeld.tippen(x)  # „In Kurve": der Tipp setzt die Zeit der Eingabe

    def kurve_greifen(x: float) -> bool:
        """Beim Ablesen folgt der Strich dem Finger; sonst blättert die Geste."""
        if live_abschnitte.greifen(x):
            return True
        if not ablesen["an"]:
            return False
        strich_setzen(x, zeichnen=False)
        return True

    def wisch_ende() -> None:
        """Nach dem Loslassen und der Latenz: Spektrum für den neuen Ausschnitt."""
        nonlocal wisch_auftrag
        wisch_auftrag += 1
        nummer = wisch_auftrag

        async def spaeter() -> None:
            nonlocal wischt
            await asyncio.sleep(state.hrv_einstellungen().nachrechnen_ms / 1000)
            if nummer != wisch_auftrag:
                return
            wischt = False
            analyse.nachrechnen()
            aktualisieren(erzwingen=True)

        page.run_task(spaeter)

    def regeln_oeffnen() -> None:
        def aendern(regeln: Korrekturregeln) -> None:
            state.korrekturregeln_setzen(regeln)  # wirkt sofort auf den Messlauf
            aktualisieren(erzwingen=True)

        blatt = korrektur_blatt(
            state.korrekturregeln(),
            aendern,
            verity=verity,
            schliessen=lambda: schliessen(blatt),  # genau das Blatt, nie eine SnackBar (N18)
        )
        page.show_dialog(blatt)

    def zeigen(x: float) -> None:
        """Die Kurve auf eine Zeit rücken — nahe der Gegenwart folgt sie wieder."""
        fenster.ende_s = None
        fenster.verschieben(x + fenster.breite_s / 2 - lauf.jetzt_s(), lauf.jetzt_s(), anfang())

    def notizen_speichern(liste: list[dict]) -> None:
        # In der Aufnahme: mit Backup und Messdatei. Vorher warten sie auf den Start
        # und stehen dann an seinem Anfang (Ben, 16.10.2026: Notizen schon vorher).
        lauf.ereignisse_setzen(liste)

    def notizen_offen(offen: bool) -> None:
        state.notizen_offen = offen

    def uebungen_merken(offen: bool, quelle: str | None) -> None:
        state.notiz_uebungen_offen, state.notiz_uebungen_quelle = offen, quelle

    notizfeld = Notizfeld(
        zeitbezug=lauf.notiz_zeitbezug,
        ereignisse=lauf.ereignisse,
        speichern=notizen_speichern,
        neu_zeichnen=lambda: aktualisieren(erzwingen=True),
        zeigen=zeigen,
        mitte=lambda: sum(fenster.bereich(lauf.jetzt_s(), anfang())) / 2,
        jetzt=lauf.jetzt_s,
        offen=state.notizen_offen,
        offen_merken=notizen_offen,
        uebungen=(lambda: uebungsquellen(state)) if einst.notiz_uebungen else None,
        uebungen_offen=state.notiz_uebungen_offen,
        quelle=state.notiz_uebungen_quelle,
        uebungen_merken=uebungen_merken,
        katalog=(lambda: uebungs_katalog(state)) if einst.notiz_uebungen else None,
        zeit_modus=UHR if einst.achse_uhrzeit else DAUER,
        dialog=page.show_dialog,
        zeilen=lambda: state.hrv_einstellungen().notizen_zeilen,
        hoehe=lambda: state.hrv_einstellungen().notizen_hoehe_px,
        hoehe_merken=lambda px: einstellung_merken(notizen_hoehe_px=px),
    )

    def timer_notizen() -> None:
        """Der Timer hat Abschnitte als Notizen in die Aufnahme geschrieben."""
        notizfeld.auffrischen()
        aktualisieren(erzwingen=True)

    # -- Abschnitte (Ben, 27.10.2026): Start/Ende, Chips, Liste — `docs/plan_abschnitte.md`;
    # dasselbe Feld steht quer als Seitenleiste (`components.live_abschnitte`)
    live_abschnitte = LiveAbschnitte(
        page,
        state,
        lauf,
        fenster=fenster,
        anfang=anfang,
        breite_gesetzt=lambda b: setattr(
            breiten_knoepfe, "selected", breiten_auswahl(b, einst.breiten())
        ),
        notizen_auffrischen=lambda: notizfeld.auffrischen(),
        danach=lambda: aktualisieren(erzwingen=True),
    )
    abschnitte_neu = live_abschnitte.neu

    state.notiz_beobachter["live"] = timer_notizen

    def ohne() -> list[str]:
        return [] if lauf.live.kennzahlen().rr_ms else ohne_rr()

    def menue_oben() -> list[ft.PopupMenuItem]:
        """Info und automatische Korrektur — vorher Knöpfe in der Titelzeile (Ben, 21.10.).
        Speichern während der Aufnahme steht bei „Stopp & speichern“ (`speichern_menue`)."""
        eintraege = [info_eintrag(page, "So liest du die Kurven", lambda: kurven_info())]
        if not modus["puls"]:
            eintraege.append(regler_eintrag(regeln_oeffnen))
        return eintraege

    analyse = Analyse(
        page,
        state,
        bereiche=einst.bereiche(optisch=verity),
        reihe=lauf.live.verlaufsreihe,
        hf_geraet=lauf.live.hf_reihe,
        ohne=ohne,
        neu_zeichnen=lambda: aktualisieren(erzwingen=True),
        wischen=lambda c: wischbar(
            c,
            fenster,
            lauf.jetzt_s,
            gewischt,
            anfang=anfang,
            tippen=lambda x: strich_setzen(x) if ablesen["an"] else None,
            greifen=kurve_greifen,
            losgelassen=wisch_ende,
        ),
        optisch=verity,
        warten=lambda: wischt,
        live_intervall_s=lambda: float(state.hrv_einstellungen().live_spektrum_s),
        eingebettet=True,
        menue_oben=menue_oben,
    )

    async def aufnahme_starten() -> None:
        """Start mit leeren Kurven (Ben, 16.10.2026): Der Messlauf leert das Live-Fenster
        und beginnt die Achse bei 0; die Ansicht baut sich neu auf, damit auch Analyse
        und Fenster von vorn beginnen. Eine Notiz, die gerade getippt wird, kommt mit."""
        if notizfeld.bearbeite is not None:
            notizfeld.uebernehmen()  # mit Text gespeichert — sonst ginge er beim Neuaufbau verloren
        profil = dauer_profil()
        if profil is not None:
            # Mit Dauer oder Ablauf (Ben, 17.10.2026): als Einheit — Aufnahme und Timer auf
            # einer Achse, mit allem, was schon in der Startleiste wartet
            if einheit_ui.laeuft(state) is not None:
                page.show_dialog(
                    ft.SnackBar(ft.Text("Es läuft schon eine Einheit — erst oben mit ⏹ beenden."))
                )
                return
            dauer_bereitstellen(profil)
            state.messung_ende_s = None
            einheit_ui.alle_starten(page, state, 0.0)
            return
        # Für sich gestartet — trotzdem in die Leiste und in den Reiter „Einheit“ (Ben,
        # 18.10.2026): als eigene Einheit oder in der, die schon läuft; sonst allein
        hrv = HrvBaustein(lauf, basis=datenverzeichnis())
        if einheit_ui.einzeln_starten(page, state, hrv) is None:
            lauf.aufnahme_starten()
        state.messung_ende_s = None
        await _hintergrund(state, lauf, True, f"Aufnahme läuft · {lauf.geraet_name}")
        state.neu_zeichnen()

    def dauer_profil() -> TimerProfil | None:
        """Der Timer zur gewählten Dauer — ``None`` bei „offen“ (Katalog A11)."""
        wahl = state.messung_dauer
        if wahl == "ablauf":
            profile = state.timer_profile()
            gewaehlt = next((p for p in profile if p.id == state.messung_ablauf), None)
            return gewaehlt or (profile[0] if profile else None)
        return messdauer(int(wahl)) if wahl.isdigit() else None

    def dauer_bereitstellen(profil: TimerProfil | None) -> None:
        """Die Messung in die Startleiste — mit Dauer oder Ablauf samt Timer, der die
        Einheit beendet; die Aufnahme endet dann oder läuft weiter (Wahl)."""
        einheit_ui.hrv_bereitstellen(page, state)
        if profil is None:
            return
        einheit_ui.timer_bereitstellen(page, state, TimerLauf(profil))
        e = einheit_ui.in_vorbereitung(state)
        if e is not None:
            e.ende_mit_timer = True
            e.am_ende_stoppen["hrv"] = state.messung_ende_beenden

    def bereitstellen_umschalten() -> None:
        """„Bereitstellen“ — steht die Messung schon bereit, wieder heraus."""
        if einheit_ui.bereitgestellt(state, "hrv"):
            einheit_ui.zuruecknehmen(page, state, "hrv")
            if einheit_ui.bereitgestellt(state, "timer") and dauer_profil() is not None:
                einheit_ui.zuruecknehmen(page, state, "timer")
        elif einheit_ui.laeuft(state) is None:
            dauer_bereitstellen(dauer_profil())
        state.neu_zeichnen()

    def dauer_waehlen(e: ft.Event[ft.SegmentedButton]) -> None:
        if not e.control.selected:
            return
        wahl = str(e.control.selected[0])
        if wahl == "andere":
            # Eine andere Dauer über das Zeit-Blatt (Räder, Schnellzeiten) — in Minuten
            def gestellt(sekunden: int) -> None:
                state.messung_dauer = str(max(1, round(sekunden / 60)))
                aktualisieren(erzwingen=True)

            vorher = int(state.messung_dauer) * 60 if state.messung_dauer.isdigit() else 300
            page.show_dialog(
                zeit_blatt(
                    vorher,
                    starten=gestellt,
                    titel="Dauer der Messung",
                    untertitel="volle Minuten",
                    start_text="Übernehmen",
                    schnell=state.schnellzeiten(),
                )
            )
            return
        state.messung_dauer = wahl
        aktualisieren(erzwingen=True)

    def ablauf_waehlen(e: Any) -> None:
        state.messung_ablauf = e.control.value
        aktualisieren(erzwingen=True)

    def ende_waehlen(e: ft.Event[ft.SegmentedButton]) -> None:
        if e.control.selected:
            state.messung_ende_beenden = e.control.selected[0] == "beenden"
            aktualisieren(erzwingen=True)

    def dauer_block() -> ft.Control:
        """„Dauer der Messung“: offen · 5 · 10 · 15 min · Ablauf (Skizzen 1–2, Ben 17.10.2026).

        Mit Dauer oder Ablauf startet die Aufnahme als Einheit mit einem Timer; seine
        Abschnitte werden Abschnitte der Messung."""
        wahl = state.messung_dauer
        zeilen: list[ft.Control] = [
            ft.Text("Dauer der Messung", size=12, weight=ft.FontWeight.W_600, opacity=0.8),
            ft.SegmentedButton(
                selected=[wahl],
                show_selected_icon=False,
                segments=[
                    ft.Segment(value="offen", label=ft.Text("offen")),
                    *(ft.Segment(value=str(m), label=ft.Text(f"{m} min")) for m in MESSDAUERN_MIN),
                    *(
                        [ft.Segment(value=wahl, label=ft.Text(f"{wahl} min"))]
                        if wahl.isdigit() and int(wahl) not in MESSDAUERN_MIN
                        else []
                    ),
                    ft.Segment(value="andere", label=ft.Text("andere …")),
                    ft.Segment(value="ablauf", label=ft.Text("Timer")),
                ],
                on_change=dauer_waehlen,
            ),
        ]
        profil = dauer_profil()
        if wahl == "ablauf":
            profile = state.timer_profile()
            if not profile or profil is None:
                zeilen.append(ft.Text("Im Timer eine Vorlage anlegen.", size=12, opacity=0.7))
                return ft.Column(spacing=8, controls=zeilen)
            zeilen.append(
                ft.Dropdown(
                    label="Timer",
                    value=profil.id,
                    options=[ft.DropdownOption(key=p.id, text=p.name) for p in profile],
                    on_select=ablauf_waehlen,
                    dense=True,
                )
            )
            farbe_von: dict[str, str] = {}
            reihen: list[ft.Control] = []
            for teil in profil.alle_teile():
                for a in teil.abschnitte:
                    farbe = farbe_von.setdefault(
                        a.name, ABSCHNITT_FARBEN[len(farbe_von) % len(ABSCHNITT_FARBEN)]
                    )
                    reihen.append(
                        ft.Row(
                            spacing=8,
                            controls=[
                                ft.Container(width=10, height=10, border_radius=5, bgcolor=farbe),
                                ft.Text(a.name, size=13, expand=True),
                                ft.Text(
                                    dauer_text(a.dauer_s)
                                    + (f" × {teil.runden}" if teil.runden > 1 else ""),
                                    size=13,
                                    opacity=0.75,
                                ),
                            ],
                        )
                    )
            reihen.append(
                ft.Text(
                    f"Gesamt {dauer_text(profil.gesamt_s())}", size=13, weight=ft.FontWeight.W_600
                )
            )
            zeilen.append(ft.Column(spacing=4, controls=reihen))
        if profil is not None:
            zeilen += [
                ft.Text(ende_frage(profil), size=12, weight=ft.FontWeight.W_600, opacity=0.8),
                ft.SegmentedButton(
                    selected=["beenden" if state.messung_ende_beenden else "weiter"],
                    show_selected_icon=False,
                    segments=[
                        ft.Segment(value="beenden", label=ft.Text("Messung beenden")),
                        ft.Segment(value="weiter", label=ft.Text("Weiterlaufen")),
                    ],
                    on_change=ende_waehlen,
                ),
                ft.Text(
                    "Die Restzeit steht oben in der Leiste und in der Benachrichtigung; "
                    + (
                        "die Abschnitte des Timers werden Abschnitte der Messung. Die "
                        "Vorlagen legst du im Timer an."
                        if wahl == "ablauf"
                        else f"die {wahl} min werden ein Abschnitt der Messung."
                    ),
                    size=12,
                    opacity=0.7,
                ),
            ]
        return ft.Column(spacing=8, controls=zeilen)

    def messeinheit() -> tuple[Einheitslauf, TimerLauf] | None:
        """Die laufende Einheit dieser Aufnahme mit Dauer oder Ablauf — nur HRV und Timer,
        und der Timer ist noch nicht fertig. Mit Training oder Plan entscheidet die
        Übersicht im Reiter „Einheit“."""
        e = einheit_ui.laeuft(state)
        if e is None or e.hrv is None or e.hrv.messlauf is not lauf:
            return None
        t = e.teil("timer")
        if not {x.art for x in e.teile} <= {"hrv", "timer"} or not isinstance(t, TimerBaustein):
            return None
        return None if t.lauf.fertig else (e, t.lauf)

    def ende_im_lauf(e: Einheitslauf, timer: TimerLauf) -> ft.Control:
        """„Wenn die 15 min um sind: Messung beenden | Weiterlaufen“ — auch im Lauf noch
        änderbar (Ben, 17.10.2026); beides wirkt erst, wenn der Timer fertig ist."""

        def waehlen(ev: ft.Event[ft.SegmentedButton]) -> None:
            if not ev.control.selected:
                return
            beenden = ev.control.selected[0] == "beenden"
            state.messung_ende_beenden = beenden
            e.am_ende_stoppen["hrv"] = beenden
            e.ende_mit_timer = True  # die Einheit endet mit dem Timer, die Messung nach Wahl
            einheit_ui.melden(state)
            aktualisieren(erzwingen=True)

        wahl = "beenden" if e.ende_mit_timer and e.stoppt_am_ende("hrv") else "weiter"
        return ft.Column(
            spacing=4,
            tight=True,
            controls=[
                ft.Text(
                    f"{ende_frage(timer.profil)} – auch jetzt noch änderbar",
                    size=12,
                    weight=ft.FontWeight.W_600,
                    opacity=0.8,
                ),
                ft.SegmentedButton(
                    selected=[wahl],
                    show_selected_icon=False,
                    segments=[
                        ft.Segment(value="beenden", label=ft.Text("Messung beenden")),
                        ft.Segment(value="weiter", label=ft.Text("Weiterlaufen")),
                    ],
                    on_change=waehlen,
                ),
            ],
        )

    #: „Stopp & speichern“ läuft — ein zweiter Tipp, während die Datei geschrieben wird,
    #: tut nichts
    stoppt = [False]

    async def aufnahme_stoppen() -> None:
        if stoppt[0]:
            return
        e = einheit_ui.laeuft(state)
        # Eine Messung mit Dauer oder Ablauf: „Stopp“ beendet auch ihren Timer — eine
        # Einheit mit Training oder Plan läuft weiter (die HRV verlässt sie nur)
        nur_messung = (
            e is not None
            and e.hrv is not None
            and e.hrv.messlauf is lauf
            and {t.art for t in e.teile} <= {"hrv", "timer"}
        )
        stoppt[0] = True
        try:
            # Die Messdatei schreibt ein Thread (H39: eine 4-h-Datei hielt die Oberfläche
            # an); bis dahin bleibt die Aufnahme im Lauf, nimmt aber nichts mehr auf
            ergebnis = await lauf.aufnahme_stoppen_async(datenverzeichnis())
        except OSError as fehler:
            # Speicher voll, Ordner nicht beschreibbar: Die Aufnahme bleibt im Lauf (H24) —
            # das muss die Person erfahren, sonst sieht der Tipp wirkungslos aus (H63)
            page.show_dialog(
                ft.SnackBar(
                    ft.Text(
                        f"Nicht gespeichert: {fehler}. Die Aufnahme läuft weiter — noch einmal."
                    )
                )
            )
            return
        finally:
            stoppt[0] = False
        if nur_messung and e is not None and not e.ende_wenn_alles_fertig:
            einheit_ui.alle_beenden(state)
        # Aus Einzelstarts: Die Einheit endet von selbst, sobald nichts mehr läuft — ein
        # Timer, der dazukam, läuft weiter (Ben, 18.10.2026)
        await _hintergrund(state, lauf, True, f"Verbunden mit {lauf.geraet_name}")
        if ergebnis is None:
            aktualisieren(erzwingen=True)
            return
        eintrag = aufnahme_eintragen(state, ergebnis, lauf.subject_id)
        page.show_dialog(ft.SnackBar(ft.Text(f"Gespeichert: {ergebnis.pfad.name}")))
        await page.push_route(f"/messung/{eintrag.id}")

    async def zwischenstand_speichern() -> None:
        """„Zwischenstand speichern“ (Ben, 10.11.2026, A21): die Aufnahme bis hier wird eine
        Aufzeichnung zum Auswerten, **dieselbe Aufnahme läuft weiter**; am Ende ersetzt die
        ganze Messdatei den Zwischenstand (`aufnahme_eintragen`)."""
        if stoppt[0]:
            return
        stoppt[0] = True
        try:
            ergebnis = await lauf.aufnahme_zwischenstand_async(datenverzeichnis())
        except OSError as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Zwischenstand nicht gespeichert: {fehler}")))
            return
        finally:
            stoppt[0] = False
        if ergebnis is None:
            return
        eintrag = aufnahme_eintragen(state, ergebnis, lauf.subject_id)

        async def oeffnen(_e: object = None) -> None:
            await page.push_route(f"/messung/{eintrag.id}")

        page.show_dialog(
            ft.SnackBar(
                ft.Text("Zwischenstand gespeichert — die Aufnahme läuft weiter."),
                action="Ansehen",
                on_action=oeffnen,
            )
        )

    def speichern_menue() -> ft.Control:
        """Neben „Stopp & speichern“ (Ben, 10.11.2026: „wo es hingehört, gerne in einem Menü“):
        speichern, ohne die Aufnahme zu beenden — als Zwischenstand oder als Teil."""
        return ft.PopupMenuButton(
            icon=ft.Icons.SAVE_AS_OUTLINED,
            tooltip="Speichern, ohne zu beenden",
            data="speichern_menue",
            items=[
                ft.PopupMenuItem(
                    content="Zwischenstand speichern",
                    icon=ft.Icons.SAVE_OUTLINED,
                    on_click=lambda _=None: page.run_task(zwischenstand_speichern),
                ),
                ft.PopupMenuItem(
                    content="Teil speichern, weiter aufnehmen",
                    icon=ft.Icons.CONTENT_CUT,
                    on_click=lambda _=None: page.run_task(aufnahme_teilen),
                ),
                ft.PopupMenuItem(),
                info_eintrag(page, "Speichern, ohne zu beenden", lambda: SPEICHERN_INFO),
            ],
        )

    async def aufnahme_teilen() -> None:
        """Lange Aufnahmen in Teilen (Ben, 28.10.2026): Teil 1 wird Messdatei und Eintrag,
        die Aufnahme läuft ohne Lücke weiter; zusammenfügen am Rechner mit
        `hrv_core.zusammenfuegen`."""
        if stoppt[0]:
            return
        stoppt[0] = True
        try:
            ergebnis = await lauf.aufnahme_teilen_async(datenverzeichnis())
        except OSError as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Teil nicht gespeichert: {fehler}")))
            return
        finally:
            stoppt[0] = False
        if ergebnis is None:
            return
        aufnahme_eintragen(state, ergebnis, lauf.subject_id)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(f"Teil gespeichert: {ergebnis.pfad.name} — die Aufnahme läuft weiter.")
            )
        )
        abschnitte_neu(erzwingen=True)
        notizfeld.auffrischen()
        aktualisieren(erzwingen=True)

    def titel_bearbeiten() -> None:
        """Titel und Beschreibung — schon vor der Aufnahme (Ben, 17.10.2026), dann übernimmt
        sie der Start; während der Aufnahme landen sie mit Backup und Messdatei."""
        start = lauf.aufnahme.start_utc if lauf.aufnahme is not None else utc_jetzt()
        titel, beschreibung = lauf.titel_notiz()

        def speichern(titel: str, text: str) -> None:
            lauf.titel_notiz_setzen(titel, text)
            # Vergeben heißt gemerkt — auch vor dem Start (Ben, 26.10.2026)
            state.hrv.titel_merken(lauf.subject_id or state.profil.id, titel)
            aktualisieren(erzwingen=True)

        plaene = geuebte_plaene(state, start, utc_jetzt())
        profil_id = lauf.subject_id or state.profil.id
        page.show_dialog(
            titel_blatt(
                titel,
                beschreibung,
                titel_vorschlaege(state, start, utc_jetzt(), lauf.ereignisse()),
                speichern,
                vorgabe=plaene[0] if plaene else "",
                gespeicherte=state.hrv.titel_liste(profil_id),
                merken=lambda name: state.hrv.titel_merken(profil_id, name, verwendet=False),
                entfernen=lambda t: state.hrv.titel_entfernen(t.id),
            )
        )

    async def trennen() -> None:
        if lauf.aufnahme is not None:
            page.show_dialog(
                ft.SnackBar(ft.Text("Erst die Aufnahme stoppen — sonst geht sie verloren."))
            )
            return
        await lauf.trennen()
        state.messlauf = None
        state.neu_zeichnen()

    #: Statuskarte: woraus sie zuletzt gebaut wurde, ihre Laufzeit-Anzeige und ob die
    #: Beschreibung aufgeklappt ist
    status_stand: dict[str, Any] = {"schluessel": None, "dauer": None, "offen": False}

    def beschreibung_umklappen() -> None:
        status_stand["offen"] = not status_stand["offen"]
        aktualisieren(erzwingen=True)

    def status_auffrischen() -> None:
        """Die Statuskarte nur neu bauen, wenn sich an ihr etwas ändert — sonst nur die
        Laufzeit. Neu gebaute Knöpfe verlören einen Tipp, der gerade läuft (bis zu 2×/s
        kam eine neue Karte; Ben, 17.10.2026: „Titel hinzufügen“ reagierte erst beim
        zweiten Mal)."""
        s = lauf.status
        schluessel = (
            s.verbindung,
            s.batterie_prozent,
            s.hautkontakt,
            s.meldung,
            lauf.warnung,
            lauf.geraet_name,
            lauf.aufnahme is not None,
            lauf.titel_notiz(),
            status_stand["offen"],
            state.messung_dauer,
            state.messung_ablauf,
            state.messung_ende_beenden,
            einheit_ui.bereitgestellt(state, "hrv"),
            einheit_ui.laeuft(state) is not None,
            (m[0].ende_mit_timer, m[0].stoppt_am_ende("hrv")) if (m := messeinheit()) else None,
        )
        dauer = status_stand["dauer"]
        if schluessel != status_stand["schluessel"]:
            status_stand["schluessel"] = schluessel
            status_box.content = status_karte()
        elif isinstance(dauer, ft.Text):
            dauer.value = f"Aufnahme {_uhr(lauf.aufnahme_dauer_s())}"

    # -- Herzfrequenz-Sicht: Werte, Kurve, Erholung ---------------------------------------

    async def zu_hf_einstellungen() -> None:
        await page.push_route(HF_EINSTELLUNGEN)

    def hf_einstellungen_oeffnen() -> None:
        page.run_task(zu_hf_einstellungen)

    # -- Ton außerhalb des Zielbereichs (Ben, 30.10.2026, P90; 10.11.2026, A22): zwei Linien,
    # darüber ein anderer Klang als darunter, die Tonfolge dichter mit dem Abstand, stumm für
    # eine Zeit — Regel in `core.hf_ziel`, Zustand und Spielen in `ui.hf_live.HfLive`.
    def alarm_einst() -> Any:
        return hl.einst()

    def alarm_an() -> bool:
        return bool(alarm_text(hl.einst()))

    def alarm_pruefen(hf: float | None) -> None:
        hl.ton_pruefen(hf)

    def sicht_waehlen(neu: str) -> None:
        if (neu == SICHT_HRV and modus["puls"]) or neu == sicht["wert"]:
            return
        # Scrollposition je Sicht merken und die der anderen ansteuern (Ben, 30.10.2026)
        state.live_scroll_lage[sicht["wert"]] = state.scroll_offsets.get("messung_live", 0.0)
        sicht["wert"] = neu
        state.hrv_sicht_setzen(neu)
        sicht_knopf.selected = [neu]
        with contextlib.suppress(Exception):
            sicht_knopf.update()
        aktualisieren(erzwingen=True)
        reiter_nachziehen()
        ziel = state.live_scroll_lage.get(neu, 0.0)
        state.scroll_offsets["messung_live"] = ziel

        async def zur_lage() -> None:
            flaeche = state.live_flaeche
            if flaeche is not None:
                with contextlib.suppress(Exception):
                    await flaeche.scroll_to(offset=ziel, duration=150)

        page.run_task(zur_lage)

    def bezug_waehlen(bezug: str) -> None:
        state.hf_bezug = bezug
        aktualisieren(erzwingen=True)

    def hf_jetzt() -> float | None:
        return hl.hf_jetzt()

    def hf_live_werte() -> tuple[float | None, dict[str, Any] | None, str, bool]:
        """``(HF, Zusammenfassung des Bezugs, Name des Bezugs, Abschnitt läuft?)``."""
        return hl.live_werte()

    def hf_kurve(
        x_von: float,
        x_bis: float,
        *,
        marken: list[Reihe],
        x_text: Callable[[float], str] | None,
        x_null: float,
    ) -> ft.Control:
        """HF aus RR als Mittel über `hf_mittel_s` (bpm-Rückfall) mit den Bereichen als
        Bändern und dem Zielbereich als zwei Linien. Der Wertebereich gilt je Seite für sich
        (Automatik · Profilwert · fest, `core.hf_ziel.wertebereich`) — derselbe wie im
        Vollbild."""
        punkte = hl.kurvenpunkte(x_von, x_bis, float(einst.hf_mittel_s))
        # Das Einatmen der letzten 60 s hinter der Kurve, solange die Atmung erfasst wird
        # (Plan Beschleunigung §7.3, `components.atem_live`)
        haupt = Reihe(punkte, farbe=ft.Colors.PRIMARY)
        reihen = [*einatem_schatten(state, lauf.jetzt_s(), x_von, x_bis), haupt]
        e = hl.einst()
        y_von, y_bis = wertebereich(
            e, hf_profil_.ruhe_bpm, hf_profil_.hfmax_bpm, [w for _, w in punkte]
        )
        grenzen = y_grenzen([haupt], y_von=y_von, y_bis=y_bis, y_spanne_min=HF_SPANNE_MIN_BPM)
        if grenzen is not None:
            for linie in ziel_grenzen(e):
                if linie is not None and grenzen[0] < linie < grenzen[1]:
                    reihen.append(
                        Reihe(
                            [(x_von, linie), (x_bis, linie)],
                            farbe=ZIEL_FARBE,
                            breite=1.5,
                            gestrichelt=True,
                            skala=False,
                        )
                    )
        return kurve(
            [*reihen, *marken],
            einheit="HF bpm",
            hoehe=180,
            x_von=x_von,
            x_bis=x_bis,
            y_von=y_von,
            y_bis=y_bis,
            y_spanne_min=HF_SPANNE_MIN_BPM,
            x_text=x_text,
            x_null=x_null,
            baender=hf_baender(hf_bereiche),  # Belastungszonen hinter der Kurve
        )

    def erholung_live() -> tuple[hz.Erholung | None, dict[int, float]]:
        return hl.erholung_live()

    def erholung_starten() -> None:
        hl.erholung_starten()
        notizfeld.auffrischen()
        aktualisieren(erzwingen=True)

    def erholung_beenden() -> None:
        hl.erholung_beenden()
        aktualisieren(erzwingen=True)

    def talk_marke() -> None:
        """Talk-Test (Entscheidung 18): „Sprechen wird schwer“ — die HF der 30 s davor wird in
        der Auswertung als Schwelle 1 (Talk-Test) angeboten."""
        if not hl.talk_marke():
            page.show_dialog(ft.SnackBar(ft.Text("Erst eine Aufnahme starten.")))
            return
        notizfeld.auffrischen()
        page.show_dialog(
            ft.SnackBar(
                ft.Text("Marke gesetzt — die Auswertung bietet die HF davor als Schwelle 1 an.")
            )
        )
        aktualisieren(erzwingen=True)

    def erholung_kontext(k: str) -> None:
        hl.erholung_setzen(kontext=k)
        aktualisieren(erzwingen=True)

    def erholung_haltung(h: str) -> None:
        hl.erholung_setzen(haltung=h)
        aktualisieren(erzwingen=True)

    def fruehere_erholungen() -> list[hz.Erholung]:
        return hl.fruehere_erholungen()

    def ziel_oeffnen() -> None:
        """„Zielbereich und Ton“ als Blatt — hochkant ist keine Seitenleiste."""
        page.show_dialog(
            ziel_blatt(hl, lambda: aktualisieren(erzwingen=True), stumm_knoepfe_zeiten())
        )

    #: Die Stücke der Herzfrequenz-Sicht: je Stück sein Schlüssel und sein Behälter. Gebaut
    #: wird die Spalte **einmal**; ein Stück entsteht nur neu, wenn sich an ihm etwas ändert.
    #: Vorher kam zweimal je Sekunde eine neue Spalte samt Knöpfen, Bezugswahl und Dropdown —
    #: ein Tipp, der gerade lief, ging verloren, ein offenes Dropdown klappte zu (H69, wie
    #: `status_auffrischen`).
    hf_stuecke: dict[str, tuple[Any, ft.Container]] = {}

    def hf_stueck(name: str, schluessel: Any, bauen: Callable[[], ft.Control]) -> ft.Container:
        alt = hf_stuecke.get(name)
        behaelter = alt[1] if alt is not None else ft.Container()
        if alt is None or alt[0] != schluessel:
            behaelter.content = bauen()
            hf_stuecke[name] = (schluessel, behaelter)
        return behaelter

    def hf_teil(
        hf: float | None, zus: dict[str, Any] | None, bezug_name: str, abschnitt_laeuft: bool
    ) -> ft.Control:
        erg, rest = erholung_live()
        grund = (id(hf_profil_), id(hf_bereiche))  # andere Bereiche: alles neu
        hf_rund = None if hf is None else round(hf)
        einst = hl.einst()
        stumm = hl.stumm()
        laeuft = state.hf_erholung is not None
        kontext = (state.hf_erholung or {}).get("kontext", "dauer")
        haltung = (state.hf_erholung or {}).get("haltung", "steht")
        fruehere = fruehere_erholungen()
        sekunden = (zus or {}).get("sekunden_je_bereich") if hf_bereiche else None
        bezug = state.hf_bezug if state.hf_bezug in BEZUG_NAMEN else BEZUG_AUFNAHME
        stuecke: list[ft.Control] = [
            hf_stueck(
                "kopf",
                (grund, hf_rund),
                lambda: hf_kopf(
                    hf, hf_profil_, hf_bereiche, einstellungen=hf_einstellungen_oeffnen
                ),
            ),
            hf_stueck("skala", (grund, hf_rund), lambda: skala(hf_bereiche, hf_profil_, hf)),
            hf_stueck(
                "ziel",
                (
                    grund,
                    getattr(einst, "alarm_an", None),
                    getattr(einst, "alarm_bpm", None),
                    getattr(einst, "ziel_unten_bpm", None),
                    stumm.text(time.monotonic()) if stumm is not None else None,
                ),
                lambda: ziel_zeile(hl, lambda: aktualisieren(erzwingen=True), ziel_oeffnen),
            ),
            hf_stueck(
                "bezug",
                (grund, bezug_name, bezug, abschnitt_laeuft),
                lambda: ft.Row(
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            f"ZEIT JE BEREICH · {bezug_name.upper()}",
                            size=11,
                            weight=ft.FontWeight.BOLD,
                            opacity=0.6,
                            expand=True,
                        ),
                        bezug_wahl(bezug, bezug_waehlen, abschnitt_laeuft=abschnitt_laeuft),
                        ft.IconButton(
                            ft.Icons.TUNE,
                            tooltip="Einstellungen → Herzfrequenz",
                            icon_size=20,
                            on_click=lambda _=None: hf_einstellungen_oeffnen(),
                        ),
                    ],
                ),
            ),
            hf_stueck(
                "zeit",
                (grund, None if sekunden is None else tuple(round(x) for x in sekunden)),
                lambda: zeit_je_bereich(sekunden, hf_bereiche),
            ),
            hf_stueck(
                "erholung",
                (
                    grund,
                    laeuft,
                    kontext,
                    haltung,
                    repr(erg),
                    tuple(sorted((k, round(v)) for k, v in rest.items())),
                    repr(fruehere),
                ),
                lambda: erholung_block(
                    erg,
                    rest,
                    laeuft=laeuft,
                    kontext=kontext,
                    haltung=haltung,
                    starten=erholung_starten,
                    beenden=erholung_beenden,
                    kontext_setzen=erholung_kontext,
                    haltung_setzen=erholung_haltung,
                    fruehere=fruehere,
                    knopf=False,
                ),
            ),
            hf_stueck(
                "knoepfe",
                (laeuft,),
                lambda: ft.Row(
                    spacing=8,
                    controls=[
                        ft.FilledTonalButton(
                            "Sprechen wird schwer",
                            tooltip="Talk-Test: Marke für Schwelle 1 setzen",
                            expand=True,
                            on_click=lambda _=None: talk_marke(),
                        ),
                        ft.FilledTonalButton(
                            "Erholung beenden" if laeuft else "Belastung endet jetzt",
                            tooltip="Erholung messen: HF jetzt und in den Fenstern danach",
                            expand=True,
                            on_click=lambda _=None: (
                                erholung_beenden()
                                if state.hf_erholung is not None
                                else erholung_starten()
                            ),
                        ),
                    ],
                ),
            ),
        ]
        if "spalte" not in hf_stuecke:
            spalte = ft.Container(content=ft.Column(spacing=10, tight=True, controls=stuecke))
            hf_stuecke["spalte"] = (None, spalte)
        return hf_stuecke["spalte"][1]

    def status_karte() -> ft.Control:
        s = lauf.status
        status_stand["dauer"] = None
        farbe = {
            Verbindung.VERBUNDEN: ft.Colors.GREEN_400,
            Verbindung.VERBINDE: ft.Colors.AMBER_400,
            Verbindung.FEHLER: FARBEN["rot"],
        }.get(s.verbindung, ft.Colors.OUTLINE)
        teile = [lauf.geraet_name or "Gerät"]
        if s.batterie_prozent is not None:
            teile.append(f"Akku {s.batterie_prozent} %")
        if s.hautkontakt is False:
            teile.append("kein Hautkontakt")
        if lauf.aufnahme is None:
            titel, beschreibung = lauf.titel_notiz()
            aktion: ft.Control = ft.Column(
                spacing=4,
                tight=True,
                controls=[
                    dauer_block(),
                    ft.Row(
                        spacing=8,
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.FilledButton(
                                "Aufnahme starten",
                                icon=ft.Icons.FIBER_MANUAL_RECORD,
                                on_click=aufnahme_starten,
                            ),
                            ft.FilledTonalButton(
                                "Bereitgestellt",
                                icon=ft.Icons.CHECK,
                                on_click=bereitstellen_umschalten,
                            )
                            if einheit_ui.bereitgestellt(state, "hrv")
                            else ft.OutlinedButton(
                                "Bereitstellen",
                                icon=ft.Icons.HOURGLASS_TOP,
                                on_click=bereitstellen_umschalten,
                                disabled=einheit_ui.laeuft(state) is not None,
                            ),
                            ft.TextButton(
                                "Trennen", icon=ft.Icons.BLUETOOTH_DISABLED, on_click=trennen
                            ),
                            # Diagnosemodus (Ben, 4.11.2026): nur wenn angeboten — öffnet
                            # das Sensorblatt (`components.sensorblatt`)
                            diagnosemodus_knopf(
                                page, state, lauf, aufnahme_starten=aufnahme_starten
                            ),
                        ],
                    ),
                    # Schon vor dem Start (Ben, 17.10.2026) — der Start übernimmt beides
                    titel_kopf(
                        titel,
                        beschreibung,
                        titel_bearbeiten,
                        klein=True,
                        offen=status_stand["offen"],
                        umklappen=beschreibung_umklappen,
                    ),
                ],
            )
        else:
            dauer = ft.Text(
                f"Aufnahme {_uhr(lauf.aufnahme_dauer_s())}", size=15, weight=ft.FontWeight.W_600
            )
            status_stand["dauer"] = dauer
            m = messeinheit()
            aktion = ft.Column(
                spacing=4,
                tight=True,
                controls=[
                    ft.Row(
                        spacing=10,
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.FIBER_MANUAL_RECORD, color=FARBEN["rot"], size=16),
                            dauer,
                            ft.FilledButton(
                                "Stopp & speichern", icon=ft.Icons.STOP, on_click=aufnahme_stoppen
                            ),
                            speichern_menue(),
                            diagnosemodus_knopf(
                                page, state, lauf, aufnahme_starten=aufnahme_starten
                            ),
                        ],
                    ),
                    *([ende_im_lauf(*m)] if m is not None else []),
                    titel_kopf(
                        lauf.aufnahme.titel,
                        lauf.aufnahme.notiz,
                        titel_bearbeiten,
                        klein=True,
                        offen=status_stand["offen"],
                        umklappen=beschreibung_umklappen,
                    ),
                ],
            )
        return karte(
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.CIRCLE, size=12, color=farbe),
                    ft.Text("  ·  ".join(teile), size=13, expand=True),
                    # Das Verbindungsprotokoll — vorher ein Klappfeld ganz unten (Ben, 17.10.)
                    diagnose_knopf(page, lauf),
                ],
            ),
            ft.Text(s.meldung, size=12, opacity=0.7, visible=bool(s.meldung)),
            ft.Text(
                lauf.warnung or "",
                size=12,
                color=FARBEN["rot"],
                weight=ft.FontWeight.W_600,
                visible=bool(lauf.warnung),
            ),
            aktion,
            abstand=8,
        )

    def hauptkurve(x_von: float, x_bis: float) -> ft.Control:
        x_text, x_null = achse(lauf.achse_utc, x_von, x_bis, uhrzeit=einst.achse_uhrzeit)
        marken = [*notizfeld.marken(x_von, x_bis), *live_abschnitte.reihen(x_von, x_bis)]
        x = strich()
        if x is not None and x_von <= x <= x_bis:
            marken.append(senkrechte([x], ft.Colors.ON_SURFACE, 1.2, gestrichelt=False))
        ansicht_ = state.ansicht()
        if sicht["wert"] == SICHT_HF and not modus["puls"]:
            return hf_kurve(x_von, x_bis, marken=marken, x_text=x_text, x_null=x_null)
        if modus["puls"]:
            return pulskurve(
                lauf,
                x_von,
                x_bis,
                marken=marken,
                x_text=x_text,
                x_null=x_null,
                y_fest=ansicht_.y_bereich(werteachse("hf_geraet")),
            )
        return tachogramm(
            lauf,
            x_von,
            x_bis,
            korrigiert=einst.korrigiert,
            verity=verity,
            marken=marken,
            x_text=x_text,
            x_null=x_null,
            y_fest=ansicht_.y_bereich(werteachse(ROH)),
        )

    def achse_umschalten() -> None:
        """Zeitachse: Uhrzeit statt Dauer — gilt auch in der Aufzeichnung (Ben, 20.10.2026)."""
        einstellung_merken(achse_uhrzeit=not einst.achse_uhrzeit)
        aktualisieren(erzwingen=True)

    def uhrzeit_im_blatt() -> None:
        """Dasselbe aus dem Blatt „Fenster & Darstellung“ — der Knopf an der Kurve tönt mit."""
        achse_umschalten()
        markieren(uhr_knopf, einst.achse_uhrzeit)
        with contextlib.suppress(Exception):
            uhr_knopf.update()

    def kurven_titel() -> str:
        if modus["puls"] or sicht["wert"] == SICHT_HF:
            return "HERZFREQUENZ"
        return "PPI-TACHOGRAMM" if verity else "RR-TACHOGRAMM"

    def modus_pruefen() -> None:
        """Puls oder Tachogramm (`nur_puls`) — wechselt, sobald sich zeigt, was das Gerät sendet."""
        puls = nur_puls(lauf)
        if puls == modus["puls"]:
            return
        modus["puls"] = puls
        if puls:
            sicht["wert"] = SICHT_HF  # ohne Intervalle gibt es keine HRV-Sicht
        kurven_titel_text.value = kurven_titel()
        korrigiert_knopf.visible = not puls
        sicht_knopf.segments[1].disabled = puls
        analyse.aufbauen()  # das Menü: automatische Korrektur nur mit Intervallen

    async def vollbild() -> None:
        """Die Kurven allein, quer, ohne Leisten (`views.live_vollbild`)."""
        await page.push_route("/live")

    def hf_gruppen() -> list[tuple[str, list[ft.Control]]]:
        """Die Gruppe „Herzfrequenz“ des Blatts (Ben, 30.10.2026: „In HF braucht es
        Fenstereinstellungen für HF“) — seit dem 10.11.2026 (A22) steht statt „Bereiche im
        Bild | alle“ der Wertebereich je Seite davor (`hf_sicht.wertebereich_gruppe`)."""

        def mittel_gewaehlt(e: ft.Event[ft.Dropdown]) -> None:
            if e.control.value is not None:
                einstellung_merken(hf_mittel_s=int(e.control.value))
                aktualisieren(erzwingen=True)

        return [
            (
                "Herzfrequenz",
                [
                    ft.Dropdown(
                        label="Kurve als Mittel über",
                        value=str(einst.hf_mittel_s),
                        options=[ft.DropdownOption(key=str(x), text=f"{x} s") for x in HF_MITTEL_S],
                        on_select=mittel_gewaehlt,
                        dense=True,
                        border=ft.OutlineInputBorder(border_radius=ECKIG_RADIUS),
                    ),
                ],
            )
        ]

    def darstellung() -> None:
        """Fenster & Darstellung (Ben, 21.10.2026: eigener Knopf): Breite der Zeitachse
        eintippen, Werteachsen der Haupt- und der Verlaufskurven, Fenster je Kurve. In der
        Herzfrequenz-Sicht (Ben, 30.10.2026) stattdessen Mittel, Bereiche, HF-Achse und das
        Signal an der Grenze — Verlaufskurven gibt es dort nicht."""
        zeit = Zeitachse(
            fenster.breite_s,
            breite_waehlen,
            max_s=lauf.live.max_s,
            satz=breiten_satz().control,
            uhrzeit=einst.achse_uhrzeit,
            uhrzeit_setzen=uhrzeit_im_blatt,
            puffer_s=einst.puffer_s,
            puffer_setzen=lambda s: einstellung_merken(puffer_s=s),
        )
        if sicht["wert"] == SICHT_HF or modus["puls"]:

            def hf_geaendert() -> None:
                aktualisieren(erzwingen=True)

            # Reine Pulsgeber zeichnen die Kurve des Geräts (`pulskurve`) mit der festen
            # Werteachse der Ansicht; sonst gilt der Wertebereich je Seite
            page.show_dialog(
                darstellung_blatt(
                    page,
                    state,
                    hf_geaendert,
                    achsen=[Werteachse(werteachse("hf_geraet") or "bpm", "Herzfrequenz", "bpm")]
                    if modus["puls"]
                    else [],
                    zeitachse=zeit,
                    kurven_teil=False,
                    gruppen_vor=[
                        *([] if modus["puls"] else [wertebereich_gruppe(hl, hf_geaendert)]),
                        *hf_gruppen(),
                    ],
                    gruppen_nach=[
                        (
                            "Zielbereich und Ton",
                            [ziel_seite(hl, hf_geaendert, stumm_knoepfe=stumm_knoepfe_zeiten())],
                        ),
                        erholung_gruppe(hl, hf_geaendert),
                    ],
                )
            )
            return
        haupt = ["hf_geraet"] if modus["puls"] else [ROH]

        def achsen_jetzt() -> list[Werteachse]:
            """Die Werteachsen dessen, was gerade als Kurve eingeschaltet ist (A21)."""
            jetzt = state.ansicht()
            gezeigt = [k for g in kurvengruppen(jetzt, analyse.bereich, ohne()) for k in g]
            return werteachsen(jetzt, [*haupt, *gezeigt], roh_titel)

        page.show_dialog(
            darstellung_blatt(
                page,
                state,
                analyse.geaendert,
                zeitachse=zeit,
                wahl=analyse.kurvenwahl(achsen_jetzt),
            )
        )

    kurven_titel_text = ft.Text(
        kurven_titel(), size=11, weight=ft.FontWeight.BOLD, opacity=0.6, expand=True
    )
    # „korrigiert“ als Symbol in der Titelzeile (Ben, 30.10.2026: Zustände als Symbol,
    # Auswahlen als Knopfreihe) — getönt, solange die korrigierte Kurve gezeigt wird
    korrigiert_knopf = ft.IconButton(
        ft.Icons.AUTO_FIX_HIGH, tooltip="korrigiert: Artefakte überbrückt (nur Anzeige)"
    )

    def korrigiert_umschalten() -> None:
        einstellung_merken(korrigiert=not einst.korrigiert)
        markieren(korrigiert_knopf, einst.korrigiert)
        with contextlib.suppress(Exception):
            korrigiert_knopf.update()
        aktualisieren(erzwingen=True)

    korrigiert_knopf.on_click = lambda: korrigiert_umschalten()
    markieren(korrigiert_knopf, einst.korrigiert)
    korrigiert_knopf.visible = not modus["puls"]
    sicht_knopf = sicht_wahl(sicht["wert"], sicht_waehlen, hrv_moeglich=not modus["puls"])
    uhr_knopf = achsen_knopf(lambda: einst.achse_uhrzeit, achse_umschalten)

    # Der Sichtwechsel wandert in den Reiter „Live“ (Ben, 30.10.2026): Scrollt die
    # Sichtwahl unter dem Status aus dem Bild, zeigt der Reiter ⇄ und die aktuelle Sicht
    # („Live-HRV“, Ben 2.12.2026; vorher die andere Sicht), und ein
    # Tipp auf den schon gewählten Reiter wechselt sie (`messung`: `TabBar.on_click`). Die
    # Scrollfläche meldet die Lage über `state.scroll_beobachter`; die Position je Sicht
    # merkt `state.live_scroll_lage`.
    REITER_AB_PX = 140.0
    reiter_stand = {"wechsel": False}

    def andere_sicht() -> str:
        return SICHT_HRV if sicht["wert"] == SICHT_HF else SICHT_HF

    def reiter_nachziehen() -> None:
        if reiter is None:
            return
        px = state.scroll_offsets.get("messung_live", 0.0)
        wechsel = px > REITER_AB_PX and not modus["puls"]
        reiter_stand["wechsel"] = wechsel
        if wechsel:
            # Ein Doppelpfeil vorn, dahinter die Sicht, in der man ist (Ben, 2.12.2026)
            reiter.text.value = "Live-" + ("HRV" if sicht["wert"] == SICHT_HRV else "HF")
            reiter.symbol.icon = ft.Icons.SWAP_HORIZ
        else:
            reiter.text.value = "Live"
            reiter.symbol.icon = ft.Icons.SENSORS
        for c in (reiter.text, reiter.symbol):
            with contextlib.suppress(Exception):
                c.update()

    def bei_scroll(px: float) -> None:
        if (px > REITER_AB_PX and not modus["puls"]) != reiter_stand["wechsel"]:
            reiter_nachziehen()

    def sicht_wechseln() -> None:
        """Der Reiter „Live“, schon gewählt: zur anderen Sicht — wo man dort zuletzt war."""
        if not modus["puls"]:
            sicht_waehlen(andere_sicht())

    state.live_sicht_wechsel = sicht_wechseln
    state.scroll_beobachter["messung_live"] = bei_scroll
    reiter_nachziehen()
    ablesen_knopf = ft.TextButton(
        "Ablesen",
        icon=ft.Icons.ADS_CLICK,
        tooltip="Werte an einer Stelle der Kurven ablesen — hält die Kurve an",
        on_click=lambda: ablesen_umschalten(),
    )
    breiten_knoepfe = breiten_wahl(fenster.breite_s, breite_waehlen, breiten=einst.breiten())

    def breiten_satz() -> BreitenSatz:
        """Kurz · Lang · Eigene im Blatt (Ben, 30.10.2026) — die Knöpfe folgen sofort."""

        def geaendert(neu: HrvEinstellungen) -> None:
            einst.breiten_satz, einst.breiten_eigen = neu.breiten_satz, list(neu.breiten_eigen)
            breiten_nachziehen(breiten_knoepfe, neu.breiten(), fenster.breite_s)

        return BreitenSatz(state.hrv_einstellungen, state.hrv_einstellungen_setzen, geaendert)

    def lage() -> ft.Control:
        """Zurückgeblättert: wie weit, und zurück zur Gegenwart."""
        if fenster.ende_s is None:
            return ft.Container()
        zurueck = lauf.jetzt_s() - fenster.bereich(lauf.jetzt_s(), anfang())[1]
        return ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(f"−{_uhr(zurueck)} zurück", size=12, opacity=0.7),
                ft.TextButton("Live", icon=ft.Icons.SKIP_NEXT, on_click=zur_gegenwart),
            ],
        )

    def fuellen() -> None:
        state.messung_ende_s = fenster.ende_s
        # Ein Zeitpunkt für alle Kurven — sonst rückte jede ein Stück weiter.
        x_von, x_bis = fenster.bereich(lauf.jetzt_s(), anfang())
        status_auffrischen()
        modus_pruefen()
        hf_sicht = sicht["wert"] == SICHT_HF
        if hf_sicht:
            hf, zus, bezug_name, abschnitt_laeuft = hf_live_werte()
            werte = hf_kacheln(hf, hf_profil_, hf_bereiche, zus, bezug_name)
            hf_box.content = hf_teil(hf, zus, bezug_name, abschnitt_laeuft)
            alarm_pruefen(hf)
        else:
            if alarm_an():
                alarm_pruefen(hf_jetzt())
            hf_tupel = None
            if any(k in HF_KACHELN for k in einst.kacheln):
                _, zus, _, _ = hf_live_werte()
                hf_tupel = (hf_profil_, hf_bereiche, zus)
            werte = kachel_werte(
                lauf,
                einst,
                state.ansicht(),
                verity,
                atemuebung_an,
                puls_allein=modus["puls"],
                herz=hf_tupel,
            )
        hf_box.visible = hf_sicht
        korrigiert_knopf.visible = not modus["puls"] and not hf_sicht
        analyse.control.visible = not hf_sicht
        kurven_titel_text.value = kurven_titel()
        kacheln_box.content = anzeige(werte, einst.darstellung)
        rr_box.content = hauptkurve(x_von, x_bis)
        lage_box.content = lage()
        abschnitte_neu()
        analyse.zeichnen(x_von, x_bis, strich=strich())
        ablesen_zeichnen()  # nach `zeichnen`: liest die eben gezeichneten Verlaufskurven
        markieren(ablesen_knopf, ablesen["an"])

    def aktualisieren(erzwingen: bool = False) -> None:
        """Vom Messlauf nach neuen Werten gerufen — höchstens zweimal je Sekunde."""
        nonlocal letzte
        if state.live_ansicht != meine_nummer:
            return  # nicht mehr zu sehen (anderer Reiter) — nichts rechnen
        jetzt = time.monotonic()
        if not erzwingen and jetzt - letzte < 0.5:
            return
        letzte = jetzt
        fuellen()
        notizfeld.tick()
        # Ansicht nicht (mehr) auf der Seite — beim nächsten Aufbau geht es weiter.
        with contextlib.suppress(Exception):
            spalte.update()

    def beobachten(layout: bool) -> None:
        if layout and lauf.status.verbindung == Verbindung.GETRENNT:
            state.neu_zeichnen()
        else:
            aktualisieren(erzwingen=layout)

    def kurven_info() -> str:
        """Hauptkurve und Verlaufskurven hinter einem „i“ (Ben, 21.10.2026: ein Knopf)."""
        if sicht["wert"] == SICHT_HF and not modus["puls"]:
            return HF_INFO
        haupt = PULS_INFO if modus["puls"] else TACHOGRAMM_INFO
        return f"{haupt}\n**Verlaufskurven.** {analyse.info_text()}"

    # Eine Karte für alles (Ben, 21.10.2026: Hauptkurve und Verlaufskurven näher
    # zusammen): Bereich und Chips über der Hauptkurve, die Notizen direkt darunter —
    # dort trifft man die Zeit am genauesten —, dann Spektrum bzw. Poincaré und die
    # Verlaufskurven. Titelzeile wie in der Aufzeichnung: Ablesen, Vollbild, Fenster &
    # Darstellung (zweiter von rechts), Menü ⋮ mit Info und Korrektur (Ben, 21.10.2026).
    # Sortierung nach der Skizze vom 30.10.2026 (Ben: „Deine Vorschläge sind gut“): jedes
    # Bedienelement bei dem, was es verändert — Zeitachse und Abschnitte über der Hauptkurve;
    # „korrigiert“ als Symbol in der Titelzeile; jede Zeile mit kleiner Überschrift (`gruppe`).
    # Bereich und Chips der Verlaufskurven stehen seit dem 10.11.2026 im Blatt „Fenster &
    # Darstellung“ (A21) — die Verlaufskurven folgen direkt auf die Notizen.
    haupt_karte = karte(
        hf_box,
        ft.Row(
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                kurven_titel_text,
                korrigiert_knopf,
                ablesen_knopf,
                ft.IconButton(
                    ft.Icons.FULLSCREEN,
                    tooltip="Kurven im Vollbild (quer)",
                    on_click=vollbild,
                ),
                darstellung_knopf(darstellung),
                analyse.menue,
            ],
        ),
        gruppe("Zeitachse", ft.Row(spacing=4, controls=[breiten_knoepfe, uhr_knopf])),
        gruppe("Abschnitte", live_abschnitte.control),
        lage_box,
        wischbar(
            rr_box,
            fenster,
            lauf.jetzt_s,
            gewischt,
            anfang=anfang,
            tippen=kurve_tippen,
            greifen=kurve_greifen,
            losgelassen=wisch_ende,
        ),
        ablese_box,
        notizfeld.control,
        analyse.control,
    )
    # Die Sichtwahl direkt unter Gerät und Aufnahme (Ben, 30.10.2026) — scrollt sie weg,
    # übernimmt der Reiter „Live“ (`reiter_nachziehen`)
    spalte = ft.Column(
        spacing=12,
        controls=[status_box, sicht_knopf, kacheln_box, haupt_karte],
    )
    # Erstbefüllung ohne update() — die Spalte hängt noch nicht an der Seite.
    fuellen()
    lauf.beobachter = beobachten
    return spalte


# ---------------------------------------------------------------------------
# Aufzeichnungen
# ---------------------------------------------------------------------------


def _reiter(text: str, icon: ft.IconData) -> ft.Tab:
    """Ein Reiter mit dem Symbol **neben** dem Text — mit ``icon`` stünde es darüber,
    und die Zeile wäre doppelt so hoch (Ben, 21.10.2026)."""
    return ft.Tab(
        label=ft.Row(
            tight=True, spacing=6, controls=[ft.Icon(icon, size=18), ft.Text(text, size=14)]
        )
    )


def _leer(text: str) -> ft.Control:
    return ft.Container(padding=24, content=ft.Text(text, opacity=0.7))


#: Was der Messungs-Export enthält — am Knopf und in der Hilfe (Ben, 26.10.2026)
EXPORT_HINWEIS = (
    "Messdateien mit Korrekturen und Notizen, ohne Bluetooth-Adresse. Zu jedem Training "
    "Abstand, Tempo und Höhe je Sekunde — ohne Ort."
)


def _strecken_liste(page: ft.Page, state: AppState, trainings: list[ft.Control]) -> ft.Control:
    """Unterreiter „Strecken": die Trainings — Zeilen aus `views.ausdauer.strecken_zeilen` —
    und „Alle exportieren“ (GPX mit Koordinaten, nach Rückfrage: Eigenverantwortung)."""
    if not trainings:
        return _leer("Noch kein Training. Unter „GPS“ ein Ausdauertraining starten.")
    kopf = ft.Container(
        padding=ft.Padding.only(left=16, right=8, top=8),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Text(
                    f"{len(trainings)} {'Strecke' if len(trainings) == 1 else 'Strecken'}",
                    size=12,
                    opacity=0.7,
                ),
                ft.TextButton(
                    "Alle exportieren",
                    icon=ft.Icons.SHARE,
                    tooltip="Alle Strecken als GPX — mit Koordinaten, in eigener Verantwortung",
                    on_click=lambda: strecken_export_fragen(page, state),
                ),
            ],
        ),
    )
    liste = ft.ListView(
        expand=True, padding=ft.Padding.only(bottom=24), controls=[kopf, *trainings]
    )
    return scroll_merken(page, state, "messung_strecken", liste)


#: So viele Aufzeichnungen bietet „Zusammenfügen …“ an (die neuesten)
ZUSAMMEN_MAX = 40


async def aufzeichnungen_zusammenfuegen(
    state: AppState, teile: Sequence[HrvRecording], *, teile_entfernen: bool = False
) -> HrvRecording:
    """Die gewählten Aufzeichnungen zu einer zusammenfügen und eintragen (Ben, 10.11.2026,
    A21) — `devices.messlauf.teile_zusammenfuegen` im Thread. ``teile_entfernen``: die Teile
    verschwinden danach aus der Liste (ihre Dateien bleiben liegen, wie beim Löschen).

    Raises:
        ValueError, OSError: siehe `teile_zusammenfuegen`.
    """
    geordnet = sorted(teile, key=lambda a: a.started_at)
    pfade = [messungenverzeichnis() / a.file_path for a in geordnet]
    ergebnis = await asyncio.to_thread(teile_zusammenfuegen, pfade)
    eintrag = aufnahme_eintragen(state, ergebnis, geordnet[0].subject_id)
    if teile_entfernen:
        for a in geordnet:
            state.hrv.loeschen(a.id)
    return eintrag


def zusammenfuegen_dialog(
    page: ft.Page, state: AppState, eintraege: Sequence[HrvRecording]
) -> ft.AlertDialog:
    """„Zusammenfügen …“ über der Liste: Teile ankreuzen, eine Aufzeichnung daraus machen."""
    gewaehlt: set[str] = set()
    stand = {"entfernen": False, "laeuft": False}
    dialog: ft.AlertDialog
    knopf = ft.FilledButton("Zusammenfügen", disabled=True)
    meldung = ft.Text(size=12, color=ft.Colors.ERROR, visible=False)

    def umschalten(a: HrvRecording) -> Callable[[ft.Event[ft.Checkbox]], None]:
        def handler(e: ft.Event[ft.Checkbox]) -> None:
            if e.control.value:
                gewaehlt.add(a.id)
            else:
                gewaehlt.discard(a.id)
            knopf.disabled = len(gewaehlt) < 2 or stand["laeuft"]
            knopf.content = (
                f"{len(gewaehlt)} zusammenfügen" if len(gewaehlt) >= 2 else "Zusammenfügen"
            )
            with contextlib.suppress(Exception):
                knopf.update()

        return handler

    def entfernen_gesetzt(e: ft.Event[ft.Switch]) -> None:
        stand["entfernen"] = bool(e.control.value)

    async def ausfuehren() -> None:
        if stand["laeuft"] or len(gewaehlt) < 2:
            return
        stand["laeuft"] = True
        knopf.disabled = True
        with contextlib.suppress(Exception):
            knopf.update()
        teile = [a for a in eintraege if a.id in gewaehlt]
        try:
            eintrag = await aufzeichnungen_zusammenfuegen(
                state, teile, teile_entfernen=stand["entfernen"]
            )
        except (ValueError, OSError) as fehler:
            stand["laeuft"] = False
            knopf.disabled = False
            meldung.value, meldung.visible = str(fehler), True
            with contextlib.suppress(Exception):
                dialog.update()
            return
        schliessen(dialog)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(
                    f"{len(teile)} Teile zusammengefügt: {_uhr(eintrag.duration_s)} "
                    "in einer Aufzeichnung."
                )
            )
        )
        state.neu_zeichnen()

    knopf.on_click = ausfuehren
    zeilen: list[ft.Control] = []
    for a in list(eintraege)[:ZUSAMMEN_MAX]:
        lokal = a.started_at.astimezone()
        zeilen.append(
            ft.Checkbox(
                label=f"{lokal:%d.%m. %H:%M} · {_uhr(a.duration_s)}"
                + (f" · {a.title}" if a.title else ""),
                on_change=umschalten(a),
                data=("teil", a.id),
            )
        )
    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Aufzeichnungen zusammenfügen"),
        content=ft.Column(
            tight=True,
            spacing=6,
            width=420,
            controls=[
                ft.Text(
                    "Aus den angekreuzten Teilen entsteht eine neue Aufzeichnung, der Reihe nach "
                    "ab dem frühesten. Eine Pause zwischen zwei Teilen bleibt als Lücke "
                    "sichtbar; Notizen und Abschnitte kommen mit. EKG-Mitschrift, Atem-Spur, "
                    "Korrektur und Zuschnitt der Teile nicht.",
                    size=12,
                    opacity=0.75,
                ),
                ft.Column(
                    spacing=0,
                    tight=True,
                    height=min(len(zeilen), 7) * 44,
                    scroll=ft.ScrollMode.AUTO,
                    controls=zeilen,
                ),
                ft.Switch(
                    label="Teile danach aus der Liste nehmen (Dateien bleiben)",
                    value=False,
                    on_change=entfernen_gesetzt,
                    data="teile_entfernen",
                ),
                meldung,
            ],
        ),
        actions=[ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog)), knopf],
    )
    return dialog


def _hrv_liste(page: ft.Page, state: AppState, eintraege: list[Any]) -> ft.Control:
    """Unterreiter „HRV": die Messungen des Profils und „Alle exportieren"."""

    def oeffner(recording_id: str) -> Callable[[], Any]:
        async def handler() -> None:
            await page.push_route(f"/messung/{recording_id}")

        return handler

    async def alle_exportieren() -> None:
        """Alle Aufzeichnungen dieses Profils samt Beiwerk als ein ZIP — ohne
        Bluetooth-Adressen (`core.hrv_export.exportkopie`, S10); zu jedem Training die
        Rohspur ohne Ort (`core.bewegung`, Ben 26.10.2026)."""
        basis = messungenverzeichnis()
        dateien = [d for a in eintraege for d in zugehoerige_dateien(basis / a.file_path)]
        if not dateien:
            page.show_dialog(ft.SnackBar(ft.Text("Keine Messdateien gefunden.")))
            return
        auftraege = bewegung_vorbereiten(state, eintraege)  # Datenbank: im Loop (H39)

        def packen() -> bytes:
            return export_zip(dateien, datenverzeichnis(), zusatz=bewegung_packen(auftraege))

        daten = await asyncio.to_thread(packen)
        await weitergeben(page, f"messungen_{zeitstempel()}.zip", daten, "application/zip")

    if not eintraege:
        return _leer(
            "Noch keine Aufzeichnung. Unter „Live“ ein Gerät verbinden und "
            "„Aufnahme starten“ tippen."
        )
    zeilen: list[ft.Control] = [
        ft.Container(
            padding=ft.Padding.only(left=16, right=8, top=8),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(f"{len(eintraege)} Aufzeichnungen", size=12, opacity=0.7, expand=True),
                    ft.TextButton(
                        "Zusammenfügen …",
                        icon=ft.Icons.MERGE,
                        tooltip="Teile einer langen Aufnahme zu einer Aufzeichnung zusammenfügen",
                        on_click=lambda: page.show_dialog(
                            zusammenfuegen_dialog(page, state, eintraege)
                        ),
                        visible=len(eintraege) >= 2,
                        data="zusammenfuegen",
                    ),
                    ft.TextButton(
                        "Alle exportieren",
                        icon=ft.Icons.SHARE,
                        tooltip=EXPORT_HINWEIS,
                        on_click=alle_exportieren,
                    ),
                ],
            ),
        )
    ]

    def ausnahme_umschalter(a: Any) -> Callable[[], None]:
        def handler() -> None:
            jetzt_aus = state.ausnahmen.umschalten(
                state.profil.id, RechenAusnahmeRepo.MESSUNG, a.id
            )
            page.show_dialog(
                ft.SnackBar(
                    ft.Text(
                        "Messung zählt nicht mehr für Mittelwerte, Baseline und Feldmaximum."
                        if jetzt_aus
                        else "Messung zählt wieder mit."
                    )
                )
            )

        return handler

    for a in eintraege:
        lokal = a.started_at.astimezone()
        datum = f"{lokal:%d.%m.%Y  %H:%M}  ·  {_uhr(a.duration_s)}"
        unten = [a.geraet or a.geraet_profil]
        if a.title:
            unten.insert(0, datum)
        if a.note:
            unten.append(a.note[:40])
        # Tipp = Auswertung; Zielsymbol oder Gedrückthalten: Auswertung · Tag (28.10.2026)
        haupt, blatt = ziele_liste.auswertung_und_tag(
            page,
            a.title or datum,
            oeffner(a.id),
            lokal.date(),
            ausnahme=(
                state.ausnahmen.ist(state.profil.id, RechenAusnahmeRepo.MESSUNG, a.id),
                ausnahme_umschalter(a),
            ),
        )
        zeilen.append(
            tutorial_ui.anker(
                state,
                f"aufzeichnungen.zeile.{a.id}",
                ft.ListTile(
                    leading=ft.Icon(ft.Icons.MONITOR_HEART_OUTLINED),
                    title=ft.Text(a.title or datum, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    subtitle=ft.Text("  ·  ".join(unten), size=12, max_lines=2),
                    trailing=ziele_liste.symbol(haupt, blatt),
                    on_click=oeffner(a.id),
                    on_long_press=blatt,
                ),
                # „aufzeichnungen.titel.…“: links — dort öffnet der Tipp die Auswertung
                teile={f"aufzeichnungen.titel.{a.id}": (0.0, 0.0, 0.8, 1.0)},
            )
        )
    liste = ft.ListView(expand=True, padding=ft.Padding.only(bottom=24), controls=zeilen)
    return scroll_merken(page, state, "messung_hrv", liste)


def _aufzeichnungen(page: ft.Page, state: AppState, eintraege: list[Any]) -> ft.Control:
    """Reiter „Aufzeichnungen": Unterreiter „Strecken" (bis 26.10.2026 „Laufen" — er zeigt
    Gehen, Laufen und Rad) und „Messungen" (bis 29.10.2026 „HRV" — dort liegen auch reine
    HF-Aufnahmen; Ben, 21./29.10.2026)."""
    from trainingsapp.ui.views.ausdauer import strecken_zeilen

    trainings = strecken_zeilen(page, state)
    if state.aufzeichnungen_tab is None:
        # Erstes Öffnen: dort anfangen, wo etwas liegt
        state.aufzeichnungen_tab = 1 if eintraege and not trainings else 0

    def wechseln(e: ft.Event[ft.Tabs]) -> None:
        state.aufzeichnungen_tab = e.control.selected_index or 0
        state.neu_zeichnen()

    def zahl(text: str, n: int) -> str:
        return f"{text} ({n})" if n else text

    inhalt = (
        _hrv_liste(page, state, eintraege)
        if state.aufzeichnungen_tab == 1
        else _strecken_liste(page, state, trainings)
    )
    return ft.Tabs(
        length=2,
        selected_index=state.aufzeichnungen_tab,
        on_change=wechseln,
        expand=True,
        content=ft.Column(
            expand=True,
            spacing=0,
            controls=[
                tutorial_ui.anker(
                    state,
                    "aufzeichnungen.reiter",
                    ft.TabBar(
                        secondary=True,
                        scrollable=False,
                        tabs=[
                            _reiter(zahl("Strecken", len(trainings)), ft.Icons.ROUTE),
                            _reiter(
                                zahl("Messungen", len(eintraege)),
                                ft.Icons.MONITOR_HEART_OUTLINED,
                            ),
                        ],
                    ),
                    radius=0,
                ),
                ft.Container(expand=True, content=inhalt),
            ],
        ),
    )


def messung(page: ft.Page, state: AppState) -> ft.Control:
    """Reiter oben: „Live", „GPS" und „Aufzeichnungen" — umschalten baut nur den Inhalt neu."""
    lauf = state.messlauf
    state.live_ansicht += 1  # eine ältere Live-Ansicht hört auf zu rechnen
    verbunden = lauf is not None and lauf.status.verbindung != Verbindung.GETRENNT
    eintraege = state.hrv.alle(state.profil.id)  # einmal je Aufbau (N28)
    state.live_sicht_wechsel = None  # setzt `_live_teil`, wenn es ihn gibt
    live_reiter = _LiveReiter(
        ft.Text("Live", size=14),
        ft.Icon(ft.Icons.SENSORS if verbunden else ft.Icons.BLUETOOTH_SEARCHING, size=18),
    )

    def wechseln(e: ft.Event[ft.Tabs]) -> None:
        state.messung_tab = e.control.selected_index or 0
        state.neu_zeichnen()

    def reiter_getippt(e: ft.Event[ft.TabBar]) -> None:
        """Der schon gewählte Reiter „Live“ wechselt zwischen Herzfrequenz und HRV (Ben,
        30.10.2026: „Wenn man dort ist und nochmal Live klickt, wechselt HF ↔ HRV“)."""
        try:
            index = int(e.data)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return
        if index == 0 and state.messung_tab == 0 and state.live_sicht_wechsel is not None:
            state.live_sicht_wechsel()

    def liste(schluessel: str, *teile: ft.Control) -> ft.Control:
        # Die Position bleibt über Reiterwechsel und Übungsseiten hinweg (Ben, 27.10.2026:
        # „Schaue ich mir die Kurve an, gehe weg, komme wieder …“) — `components/scroll.py`
        flaeche = ft.ListView(
            expand=True,
            padding=ft.Padding.only(left=12, right=12, top=12, bottom=24),
            spacing=12,
            controls=list(teile),
        )
        if schluessel == "messung_live":
            state.live_flaeche = flaeche  # der Sichtwechsel steuert die gemerkte Lage an
        return scroll_merken(page, state, schluessel, flaeche)

    inhalt: ft.Control
    if state.messung_tab == 0:
        inhalt = liste(
            "messung_live",
            # Auch ohne Verbindung, solange eine Aufnahme ungespeichert ist (H93: der Strom
            # endete mitten in der Aufnahme) — sonst gäbe es kein „Stopp & speichern“
            _live_teil(page, state, lauf, live_reiter)
            if lauf is not None and (verbunden or lauf.aufnahme is not None)
            else _verbinden_teil(page, state),
        )
    else:
        if lauf is not None:
            # GPS und Listen brauchen keine Live-Werte; nur ein Abriss baut neu.
            lauf.beobachter = lambda layout: state.neu_zeichnen() if layout else None
        if state.messung_tab == 1:
            from trainingsapp.ui.views.ausdauer import ausdauer_inhalt

            inhalt = liste("messung_gps", ausdauer_inhalt(page, state, eingebettet=True))
        else:
            inhalt = _aufzeichnungen(page, state, eintraege)
    return ft.Tabs(
        length=3,
        selected_index=state.messung_tab,
        on_change=wechseln,
        expand=True,
        content=ft.Column(
            expand=True,
            spacing=0,
            controls=[
                # Gleich breit über die ganze Zeile, wie unter „Übungen" (Ben, 16.10.2026)
                tutorial_ui.anker(
                    state,
                    "messung.reiter",
                    ft.TabBar(
                        scrollable=False,
                        on_click=reiter_getippt,
                        tabs=[
                            ft.Tab(
                                label=ft.Row(
                                    tight=True,
                                    spacing=6,
                                    controls=[live_reiter.symbol, live_reiter.text],
                                )
                            ),
                            _reiter("GPS", ft.Icons.GPS_FIXED),
                            _reiter("Aufzeichnungen", ft.Icons.FOLDER_OPEN_OUTLINED),
                        ],
                    ),
                    radius=0,
                    # je Unterreiter ein eigener Ankerpunkt: „messung.reiter.gps“ …
                    teile={
                        f"messung.reiter.{name}": (i / 3, 0.0, 1 / 3, 1.0)
                        for i, name in enumerate(tu.TABS["messung"])
                    },
                ),
                ft.Container(expand=True, content=inhalt),
            ],
        ),
    )


__all__ = ["aufnahme_eintragen", "kachel_werte", "messung", "ohne_rr", "tachogramm_reihen"]

"""Einstiegspunkt der Oberfläche.

Start:  ``uv run flet run src/trainingsapp/ui/app.py``

Hier liegt nur das Gerüst: Zustand anlegen, Routen auf Ansichten abbilden,
Navigationsleiste. Die Ansichten selbst stehen in `views/`.

Routen:

    /                               Hauptansicht mit vier Reitern
    /plan/<id>                      Plan üben (von „Heute" aus)
    /plan/<id>/info/<item_id>       i-Symbol: die Übungsseite mit Karte „In diesem Plan“ (P79)
    /plan/<id>/eintrag/<id>[/korrigieren]   Eintrag von heute aus dem Plan heraus
    /plan/<id>/bearbeiten[/…]       Plan bearbeiten, aus dem Üben heraus
    /plaene/<id>                    Plan bearbeiten (aus „Übungen" → „Pläne")
    /kurse/<id>[/<kapitel_id>]      Ein Kurs mit seinen Kapiteln; ein Kapitel (Text, Pläne, Weiter)
    /kurse/<id>/<kapitel_id>/test/<block>/<übung>   Der Testlauf: ein Test mit Vorgabe, mit der Uhr
    /messung/<id>                   Eine HRV-Aufzeichnung: Kurven, Kennzahlen, Korrektur
    /training/<übung>[/info|/eintrag/<id>]   Eine einzelne Übung üben — ohne Plan (Katalog)
    <bearbeiten>/ziel/<item_id>     Im Plan einstellen: Parameter, Chips, Uhr, Ziel (P79)
    <bearbeiten>/info/<item_id>     die Übungsseite aus dem Plan-Editor
    <bearbeiten>/hinzufuegen[/neu]  Übungen in den Plan aufnehmen — oder neu anlegen
    /tag/<YYYY-MM-DD>               Tagesansicht eines beliebigen Tages
    [/tag/<datum>]/leistungen/<übung>   Alle Einträge einer Übung an diesem Tag (ohne: heute)
    [/tag/<datum>]/nachtragen/<übung>[/<plan>|/ohne]   Nachtragen: Wann, Plan, Trainingsblock
    /eintrag/<id>                   Ein Eintrag: ansehen, löschen
    /eintrag/<id>/korrigieren       Korrektur als neuer Eintrag
    /uebung/neu, /uebung/<id>, /uebung/<id>/bearbeiten   Katalog
    /einstellungen                  Einstellungen: das Menü (views/einstellungen.py)
    /einstellungen/darstellung      Hell/Dunkel, Farbprofil, Verlauf des Profils
    /einstellungen/uebungen         Übungen: offener Eintrag, Fokus, Typen und Regionen
    /einstellungen/uhr              Timer und Takt: Timer, Signale, Schnellzeiten, Vibration
    /einstellungen/daten            Daten und Sicherung: Geräte-Backup, Papierkorb, Archiv
    /einstellungen/hilfe            Hilfe und Über: Hilfethemen, Edition, Version
    /archiv, /papierkorb            Archivierte und gelöschte Übungen (und Pläne)
    /verlauf/<kachel_id>            Kurve der Tagessummen einer Übung (je Variante eine Linie)
    /einstellungen/hrv              Einstellungen der HRV-Messung
    /einstellungen/herzfrequenz     Herzfrequenz: Profilwerte mit Herkunft, Bereiche, Sicht
    /einstellungen/hrv/ueberschriften   Gespeicherte Überschriften der Messungen (Migration 030)
    /einstellungen/hrv/abschnittsnamen  Gemerkte Abschnittsnamen (Migration 072)
    /einstellungen/training         Training: Karte einfärben, Tempo mit Pausen, Spalten je km
    /einstellungen/profile          Profile wählen, anlegen, umbenennen, löschen
    /einstellungen/tags             Typen und Regionen der Übungen: anlegen, umbenennen, löschen
    /einstellungen/notiz-tags       Tags der Notizen zum Tag (docs/plan_tagesnotizen.md)
    /einstellungen/tagesfelder[/<id>|/neu]   Tagesfelder: Liste, Formular (docs/plan_tagesfelder.md)
    /verlauf/tagesfeld/<id>         Ein Tagesfeld im Verlauf: Säulen bzw. Linien je Variante
    /verlauf/herzfrequenz           Ruhe-/Nacht-HF mit Baseline, Wochenlast, Tests (29.10.2026)
    /pakete[/<id>|/export[/<id>]]   Paketmanager: Pakete, ein Paket, Export (auch /einstellungen/…)
    /einstellungen/gps-test         GPS-Vorabtest: Strecke und Dauertest (docs/plan_gps.md)
    /ausdauer                       Ausdauertraining mit GPS: starten, live
    /ausdauer/<id>                  Auswertung eines Trainings: Karte, km, DFA α1
    <jede Route>/timer[/bearbeiten[/<id>]]   Timer über der aktuellen Ansicht
    <jede Route>/timer/signale      Signale des Timers (Ton, Vibration …)

Der Routen-Handler baut bei jedem Wechsel den **ganzen** Stapel neu auf
(L03) — seit 18.10.2026 aber nach dem **Weg**, den man ging, nicht allein nach
der Route (`ui/navigation.py`, Ben: „Man klickt wo rein, geht zurück und landet
ganz wo anders“): Je Route im gemerkten Weg (`AppState.navigation`) entsteht nur
deren oberste Ansicht, Zurück führt so dorthin, woher man kam. Nur der erste
Aufbau (Start auf einer tiefen Route) folgt der Route allein — dann funktioniert
der Zurück-Knopf auch nach einem Neustart. Unbekannte IDs enden beim letzten
gültigen Element bzw. fallen aus dem Weg.

Auf der Hauptansicht minimiert Zurück die App nicht: Ein anderer Reiter geht
zu „Heute“, auf „Heute“ bleibt alles, wie es ist (Ben, 18.10.2026).

**Übungsseiten behalten die Leiste unten** (Ben, 27.10.2026: „Ich möchte zwischen den
Übungen und der Messung hin und her wechseln können“): Plan, Einzelübung, ihr Timer und
der Ablauf (`navigation.uebungsseite`) zeigen Heute · Übungen · Messung · Verlauf wie die
Hauptansicht; ein Tipp führt in diesen Reiter (`uebungsseiten_leiste`). **„Heute“ hält die
Übungsseite** (Ben: „Man startet eine Übung, die zieht dann einfach zu Heute um als oberste
View, bzw. der ganze Plan, wenn man von dort aus gestartet ist“): Wer sie über die Leiste
verlässt, bekommt sie mit „Heute“ zurück (`AppState.heute_haelt`) — auch mit Zurück auf
einem anderen Reiter —, bis er auf ihr Zurück geht; dann ist „Heute“ wieder der Tag. Jeder
Reiter merkt sich seine Scrollposition (`components/scroll.py`).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from contextlib import suppress
from datetime import date
from typing import Any, cast

import flet as ft

from trainingsapp.config import datenverzeichnis
from trainingsapp.core import varianten
from trainingsapp.core.anhaenge import AUDIO, DOKUMENT, Ziel, ziel_lesen
from trainingsapp.core.darstellung import Darstellung
from trainingsapp.core.models import Exercise, Plan, PlanItem, SessionEntry, lokaler_tag
from trainingsapp.core.paketquelle import ordner_aus_route
from trainingsapp.core.plan_durchlauf import startet_als_workout
from trainingsapp.core.result_spec import ResultSpec
from trainingsapp.core.timer import EINMAL
from trainingsapp.ui import app_update, ausrichtung, navigation
from trainingsapp.ui import einheit as einheit_ui
from trainingsapp.ui import plan_ablauf as plan_ablauf_ui
from trainingsapp.ui import tutorial as tutorial_ui
from trainingsapp.ui.browserspeicher import Browserspeicher, PyodideZugang
from trainingsapp.ui.components import diagnose_punkt, marken_leiste
from trainingsapp.ui.components.dialoge import dialog_offen
from trainingsapp.ui.components.dialoge import schliessen as dialog_schliessen
from trainingsapp.ui.components.fokus import FOKUS_ANSICHT
from trainingsapp.ui.components.paket_link import seitenlink_oeffnen
from trainingsapp.ui.components.startleiste import (
    leiste_auffrischen,
    leiste_einsetzen,
    startleiste,
)
from trainingsapp.ui.components.zaehlen import meldung_zeigen as zaehlen_meldung_zeigen
from trainingsapp.ui.components.zurueck import formular_geaendert
from trainingsapp.ui.flet_absicherung import (
    methodenantworten_absichern,
    msgpack_absichern,
    snackbars_absichern,
)
from trainingsapp.ui.laufend import takt as laufend_takt
from trainingsapp.ui.state import AppState
from trainingsapp.ui.theme import anwenden, hintergrund_setzen
from trainingsapp.ui.views.ablauf import ablauf_view
from trainingsapp.ui.views.alle_timer import alle_timer_view
from trainingsapp.ui.views.anhang import anhang_view
from trainingsapp.ui.views.anhang_aufnahme import ARTEN, anhang_aufnahme_view, aufnahme_route
from trainingsapp.ui.views.anhang_hochladen import (
    HOCHLADEN,
    anhang_hochladen_view,
    hochladen_route,
)
from trainingsapp.ui.views.anhang_hochladen import reste_raeumen as hochladen_reste_raeumen
from trainingsapp.ui.views.anhang_ton import anhang_ton_view
from trainingsapp.ui.views.ausdauer import (
    UNTERWEGS,
    ausdauer_detail_view,
    ausdauer_view,
    training_laeuft,
    verwaiste_dialog,
)
from trainingsapp.ui.views.eigene_pakete import SEGMENT as EIGEN_SEGMENT
from trainingsapp.ui.views.eigene_pakete import eigenes_paket_view
from trainingsapp.ui.views.einstellungen import einstellungen
from trainingsapp.ui.views.einstellungen_anhaenge import einstellungen_anhaenge
from trainingsapp.ui.views.einstellungen_darstellung import einstellungen_darstellung
from trainingsapp.ui.views.einstellungen_herzfrequenz import einstellungen_herzfrequenz
from trainingsapp.ui.views.einstellungen_hrv import einstellungen_hrv
from trainingsapp.ui.views.einstellungen_hrv_titel import (
    einstellungen_hrv_abschnittsnamen,
    einstellungen_hrv_titel,
)
from trainingsapp.ui.views.einstellungen_notiz_tags import einstellungen_notiz_tags_view
from trainingsapp.ui.views.einstellungen_seiten import (
    einstellungen_daten,
    einstellungen_hilfe,
    einstellungen_uebungen,
    einstellungen_uhr,
)
from trainingsapp.ui.views.einstellungen_tags import einstellungen_tags_view
from trainingsapp.ui.views.einstellungen_training import einstellungen_training
from trainingsapp.ui.views.eintrag import eintrag_view
from trainingsapp.ui.views.eintrag_formular import eintrag_formular
from trainingsapp.ui.views.geraeteprobe import ROUTE as PROBE_ROUTE
from trainingsapp.ui.views.geraeteprobe import geraeteprobe_view
from trainingsapp.ui.views.gps_test import gps_test_view
from trainingsapp.ui.views.heute import heute
from trainingsapp.ui.views.kurs_bearbeiten import kapitel_bearbeiten, kurs_bearbeiten
from trainingsapp.ui.views.kurs_testlauf import SEGMENT as KURS_TEST_SEGMENT
from trainingsapp.ui.views.kurs_testlauf import aus_route as kurs_test_aus_route
from trainingsapp.ui.views.kurs_testlauf import kurs_test_view
from trainingsapp.ui.views.kurse import kapitel_view, kurs_view
from trainingsapp.ui.views.leistungen import leistungen_view
from trainingsapp.ui.views.live_vollbild import live_vollbild_view
from trainingsapp.ui.views.messung import backup_dialog, messung
from trainingsapp.ui.views.messung_detail import messung_detail_view
from trainingsapp.ui.views.nachtragen import nachtragen_knopf, nachtragen_route, nachtragen_view
from trainingsapp.ui.views.pakete import (
    entfallene_dialog,
    paket_export_view,
    paket_view,
    pakete_view,
)
from trainingsapp.ui.views.paketmedium import paketmedium_view
from trainingsapp.ui.views.papierkorb import archiv_view, papierkorb_view
from trainingsapp.ui.views.plan import einzel_plan, plan_view
from trainingsapp.ui.views.plan_einstellen import plan_einstellen
from trainingsapp.ui.views.plan_hinzufuegen import plan_hinzufuegen_view
from trainingsapp.ui.views.plan_medien import plan_medien_view
from trainingsapp.ui.views.plan_uhren import plan_uhren_view
from trainingsapp.ui.views.profile import profile_view
from trainingsapp.ui.views.tag import tag_view
from trainingsapp.ui.views.tagesfelder import tagesfeld_formular_view, tagesfelder_view
from trainingsapp.ui.views.timer import (
    timer_bearbeiten_view,
    timer_knopf,
    timer_signale_view,
    timer_view,
    toene_laden,
)
from trainingsapp.ui.views.timer_zuordnen import timer_zuordnen_view
from trainingsapp.ui.views.tutorials import tutorials_view
from trainingsapp.ui.views.uebung_bearbeiten import uebung_bearbeiten
from trainingsapp.ui.views.uebung_detail import uebung_detail
from trainingsapp.ui.views.uebung_timer import (
    formular_profilziel,
    jetzt_profilziel,
    uebung_profilziel,
    uebung_timer_view,
)
from trainingsapp.ui.views.uebungen import neuen_plan_anlegen, uebungen
from trainingsapp.ui.views.updates import ROUTE as UPDATES_ROUTE
from trainingsapp.ui.views.updates import beim_start as updates_beim_start
from trainingsapp.ui.views.updates import updates_view
from trainingsapp.ui.views.verkleinern import SEGMENT as VERKLEINERN_SEGMENT
from trainingsapp.ui.views.verkleinern import (
    anhang_geht,
    anhang_verkleinern_view,
    verkleinern_view,
)
from trainingsapp.ui.views.verlauf import verlauf
from trainingsapp.ui.views.verlauf_herzfrequenz import verlauf_herzfrequenz_view
from trainingsapp.ui.views.verlauf_kachel import verlauf_kachel_view
from trainingsapp.ui.views.verlauf_tagesfeld import verlauf_tagesfeld_view
from trainingsapp.ui.views.workout import workout_view
from trainingsapp.ui.views.workout_eintrag import (
    durchlauf_laden,
    workout_alle_view,
    workout_eintrag_view,
)

#: Reiter der Navigationsleiste: Schlüssel, Beschriftung, Symbol
REITER = [
    ("heute", "Heute", ft.Icons.TODAY),
    ("uebungen", "Übungen", ft.Icons.FITNESS_CENTER),
    ("messung", "Messung", ft.Icons.MONITOR_HEART),
    ("verlauf", "Verlauf", ft.Icons.SHOW_CHART),
]


def sichtbare_reiter(state: AppState) -> list[tuple[str, str, ft.IconData]]:
    """Ohne Gerät lässt sich „Messung" ausblenden (Einstellungen → HRV-Messung).

    Läuft gerade eine Messung, bleibt der Reiter — sonst wäre sie unerreichbar.
    """
    zeigen = state.hrv_einstellungen().messung_anzeigen or state.messlauf is not None
    return [r for r in REITER if r[0] != "messung" or zeigen]


async def heute_zeigen(page: ft.Page, state: AppState, zeichnen: Callable[[], None]) -> None:
    """„Heute“ öffnen: die gehaltene Übungsseite (`AppState.heute_haelt`), sonst der Tag."""
    state.reiter = "heute"
    if state.heute_haelt is None:
        zeichnen()
        return
    await page.push_route(state.heute_haelt)
    if len(page.views) <= 1:  # die Seite gibt es nicht mehr (Plan gelöscht)
        state.heute_haelt = None
        zeichnen()


def uebungsseiten_leiste(page: ft.Page, state: AppState, route: str) -> ft.NavigationBar:
    """Die Leiste unten auf einer Übungsseite (`navigation.uebungsseite`): dieselben Reiter
    wie die Hauptansicht, markiert ist der Reiter darunter (`state.reiter`). Ein Tipp —
    auch auf den markierten — geht in die Hauptansicht in diesen Reiter; „Heute“ hält
    von da an diese Seite (Moduldocstring), ihre Scrollposition bleibt für die Rückkehr
    (`zurueck` räumt beides erst beim Zurück)."""
    reiter = sichtbare_reiter(state)
    schluessel = [r[0] for r in reiter]

    async def wechseln(e: ft.Event[ft.NavigationBar]) -> None:
        state.reiter = schluessel[e.control.selected_index]
        if state.reiter == "heute":
            state.heute_haelt = route  # „Heute“ ist diese Seite — hier bleiben
            return
        state.heute_haelt = route
        await page.push_route("/")

    return ft.NavigationBar(
        selected_index=schluessel.index(state.reiter) if state.reiter in schluessel else 0,
        on_change=wechseln,
        destinations=[
            ft.NavigationBarDestination(label=label, icon=icon) for _, label, icon in reiter
        ],
    )


def not_ansicht(page: ft.Page, fehler: BaseException) -> ft.View:
    """Wenn selbst die Hauptansicht nicht entsteht (N103): sagen, was war, und den Weg zu den
    Einstellungen lassen — dort liegen Export und Sicherung."""

    async def einstellungen(_e: object = None) -> None:
        await page.push_route("/einstellungen")

    return ft.View(
        route="/",
        appbar=ft.AppBar(title=ft.Text("Trainingsapp")),
        controls=[
            ft.Container(
                padding=20,
                content=ft.Column(
                    spacing=12,
                    controls=[
                        ft.Text("Die Startseite ließ sich nicht aufbauen.", size=18),
                        ft.Text(
                            "Deine Daten sind noch da. Unter Einstellungen kannst du sie "
                            "exportieren.",
                            opacity=0.8,
                        ),
                        ft.Text(f"{type(fehler).__name__}: {fehler}", size=12, opacity=0.6),
                        ft.FilledButton(
                            "Einstellungen", icon=ft.Icons.SETTINGS, on_click=einstellungen
                        ),
                    ],
                ),
            )
        ],
    )


def hauptansicht(page: ft.Page, state: AppState) -> ft.View:
    """Die Ansicht hinter `/`: Leiste, Inhalt des aktiven Reiters, Navigation."""
    reiter = sichtbare_reiter(state)
    schluessel = [r[0] for r in reiter]
    if state.reiter not in schluessel:
        state.reiter = "heute"

    def inhalt() -> ft.Control:
        if state.reiter != "messung":
            state.live_ansicht += 1  # eine Live-Ansicht im Hintergrund rechnet nicht weiter
        if state.reiter == "heute":
            return heute(page, state)
        if state.reiter == "uebungen":
            return uebungen(page, state)
        if state.reiter == "messung":
            return messung(page, state)
        return verlauf(page, state)

    def reiter_zeigen(reiter: str) -> None:
        state.reiter = reiter
        if state.tutorial is not None:
            # Im Tutorial zeichnet jeder Wechsel des Orts ganz neu: Anker, Rahmen und die
            # Frage, ob ein geführter Schritt angekommen ist (`ui/tutorial.vor_dem_bauen`)
            state.neu_zeichnen()
            return
        koerper.content = inhalt()
        hauptansicht_aktualisieren()
        leiste_auffrischen(state)  # auf „Heute“ steht die Einheit im eigenen Reiter
        page.update()

    async def wechseln(e: ft.Event[ft.NavigationBar]) -> None:
        gewaehlt = schluessel[e.control.selected_index]
        if gewaehlt == "heute" and state.heute_haelt is not None:
            await heute_zeigen(page, state, lambda: reiter_zeigen("heute"))
        else:
            reiter_zeigen(gewaehlt)

    async def zurueck_auf_der_startseite(_e: object = None) -> None:
        """Die Zurück-Taste auf der Startseite minimiert die App nicht (Ben, 18.10.2026:
        „soll die Anwendung einfach offen bleiben“): Auf einem anderen Reiter geht es zu
        „Heute“, auf „Heute“ bleibt alles, wie es ist — nur wer dort gerade die Notiz zum
        Tag schreibt, beendet das (gespeichert ist schon; Ben, 22.10.2026: „Zurück macht
        Autosave“). Flutter fragt vor jedem Zurück (``can_pop=False``,
        `components/zurueck.py`) — die Antwort ist immer nein."""
        await ansicht.confirm_pop(False)
        if state.reiter == "heute" and state.schreiben_beenden is not None:
            await state.schreiben_beenden()
        elif state.reiter != "heute":
            leiste.selected_index = schluessel.index("heute")
            await heute_zeigen(page, state, lambda: reiter_zeigen("heute"))

    async def zu_einstellungen() -> None:
        await page.push_route("/einstellungen")

    async def neue_uebung() -> None:
        await page.push_route("/uebung/neu")

    koerper = ft.Container(expand=True, content=inhalt())
    leiste = ft.NavigationBar(
        selected_index=schluessel.index(state.reiter),
        on_change=wechseln,
        destinations=[
            ft.NavigationBarDestination(label=label, icon=icon) for _, label, icon in reiter
        ],
    )

    async def zu_updates() -> None:
        await page.push_route(UPDATES_ROUTE)

    # Label unter dem Zahnrad (Ben, 16.10.2026): „Updates verfügbar: 2 Pakete, App“ — einmal
    # je Stand, bis die Seite „Updates“ geöffnet wurde (`AppState.updates_label`).
    label_text = state.updates_label()
    label: list[ft.Control] = (
        [
            ft.Container(
                alignment=ft.Alignment.CENTER_RIGHT,
                padding=ft.Padding.only(right=8),
                content=ft.TextButton(
                    label_text,
                    icon=ft.Icons.SYSTEM_UPDATE,
                    style=ft.ButtonStyle(text_style=ft.TextStyle(size=12)),
                    on_click=zu_updates,
                ),
            )
        ]
        if label_text
        else []
    )
    ansicht = ft.View(
        route="/",
        padding=0,
        appbar=ft.AppBar(
            title=ft.Text("Trainingsassistent"),
            center_title=False,
            actions=[
                tutorial_ui.anker(
                    state, "haupt.timer", timer_knopf(page, state, "leiste"), radius=20
                ),
                ft.Container(
                    padding=ft.Padding.only(left=4, right=4),
                    content=ft.Text(state.profil.name, size=13, opacity=0.8),
                ),
                tutorial_ui.anker(
                    state,
                    "haupt.einstellungen",
                    ft.IconButton(
                        ft.Icons.SETTINGS_OUTLINED,
                        tooltip="Einstellungen",
                        on_click=zu_einstellungen,
                    ),
                    radius=20,
                ),
            ],
        ),
        # Die Leiste gehört der View, nicht dem Inhalt: So setzt Flutter den
        # runden Knopf darüber und hält beides aus der Android-Systemleiste.
        # Tutorial: mit dem Rahmen kommt ein Stack um die Leiste zurück, sonst sie selbst
        navigation_bar=cast(
            Any,
            tutorial_ui.anker(
                state,
                "haupt.navigation",
                leiste,
                radius=0,
                # je Reiter ein eigener Ankerpunkt: „haupt.nav.uebungen“ …
                teile={
                    f"haupt.nav.{name}": (i / len(schluessel), 0.0, 1 / len(schluessel), 1.0)
                    for i, name in enumerate(schluessel)
                },
            ),
        ),
        controls=[*label, koerper],
        can_pop=False,
        on_confirm_pop=zurueck_auf_der_startseite,
    )

    def hauptansicht_aktualisieren() -> None:
        # Der runde Knopf hängt am Reiter: Katalog → neue Übung, Pläne → neuer Plan,
        # Kurse → keiner (sie kommen über Pakete; ein Editor ist Zukunft).
        if state.reiter == "uebungen" and state.uebungen_tab == 0:
            ansicht.floating_action_button = cast(
                Any,
                tutorial_ui.anker(
                    state,
                    "haupt.neu",
                    ft.FloatingActionButton(
                        icon=ft.Icons.ADD, tooltip="Neue Übung", on_click=neue_uebung
                    ),
                    radius=18,
                ),
            )
        elif state.reiter == "uebungen" and state.uebungen_tab == 1:
            ansicht.floating_action_button = cast(
                Any,
                tutorial_ui.anker(
                    state,
                    "haupt.neu",
                    ft.FloatingActionButton(
                        icon=ft.Icons.ADD,
                        tooltip="Neuer Plan",
                        on_click=neuen_plan_anlegen(page, state),
                    ),
                    radius=18,
                ),
            )
        elif state.reiter == "heute" and (
            not einheit_ui.zu_zeigen(state)
            or einheit_ui.heute_reiter(state) != einheit_ui.REITER_EINHEIT
        ):
            # Nachtragen (Ben, 18.10.2026) — nur im Tag, nicht über der Einheit
            ansicht.floating_action_button = cast(
                Any,
                tutorial_ui.anker(
                    state, "haupt.nachtragen", nachtragen_knopf(page, state, None, ""), radius=18
                ),
            )
        else:
            ansicht.floating_action_button = None

    hauptansicht_aktualisieren()
    return ansicht


# ---------------------------------------------------------------------------
# Die drei Rollen des Formulars
# ---------------------------------------------------------------------------


def formular_korrektur(
    page: ft.Page, state: AppState, eintrag: SessionEntry, basis: str = ""
) -> ft.View:
    """``basis`` wie bei `eintrag_view`: der Plan darunter, leer = der Tag."""
    uebung = state.uebungen.laden(eintrag.exercise_id, mit_geloeschten=True)
    tag = lokaler_tag(eintrag.started_at) if eintrag.started_at else state.heute()
    # Ohne Kopie der Notation (ältere Einträge, D8): die der Übung — wie `views/leistungen.py`;
    # dazu die heutigen Varianten der Übung, damit sie sich nachträglich setzen lassen
    heutige = uebung.result_spec if uebung is not None else ResultSpec()
    spec = varianten.zum_bearbeiten(eintrag.spec_snapshot, heutige, varianten.von(eintrag.result))

    async def speichern(ergebnis: dict[str, Any], notiz: str) -> None:
        mit = spec if varianten.feld(spec) is not None else None
        state.sitzungen.eintrag_korrigieren(eintrag.id, ergebnis, notiz, spec=mit)
        page.show_dialog(ft.SnackBar(ft.Text("Korrigiert")))
        await page.push_route(basis or f"/tag/{tag.isoformat()}")

    async def abbrechen() -> None:
        await page.push_route(f"{basis}/eintrag/{eintrag.id}")

    return eintrag_formular(
        page,
        route=f"{basis}/eintrag/{eintrag.id}/korrigieren",
        titel=f"Korrigieren: {uebung.name if uebung else 'Eintrag'}",
        spec=spec,  # die Notation von damals, nicht die heutige
        werte=dict(eintrag.result),
        notiz=eintrag.note,
        on_speichern=speichern,
        on_abbrechen=abbrechen,
    )


# ---------------------------------------------------------------------------
# Start
# ---------------------------------------------------------------------------


def schreibende_sichern(state: AppState) -> None:
    """Speichern, was gerade geschrieben wird (`AppState.vor_dem_verlassen`) — vor dem Neubau
    und vor dem Hintergrund. Ein Fehler hält den Aufbau nicht auf, steht aber im Protokoll:
    Sonst verschwände der Text ohne jede Spur (N101)."""
    for schluessel, sichern in list(state.vor_dem_verlassen.items()):
        try:
            sichern()
        except Exception:
            logging.getLogger(__name__).exception("Speichern vor dem Verlassen: %s", schluessel)


def einstieg() -> Callable[[ft.Page], Any]:
    """Was `ft.run` bekommt: `main` — in der Web-Fassung davor das Holen der Daten aus dem
    Browser (`ui/browserspeicher.py`), denn darauf muss das Öffnen der Datenbank warten.

    Flet ruft ein synchrones `main` auf jeder Plattform in der Ereignisschleife auf; die
    Hülle hier tut dasselbe, nur einen Schritt später. Erkannt an Pyodide selbst: Als
    Flet-Web-Server am Rechner (TRAININGSAPP_WEB=1) liegen die Daten in einem echten Ordner.
    """
    if sys.platform != "emscripten":
        return main

    async def im_browser(page: ft.Page) -> None:
        speicher = Browserspeicher(datenverzeichnis(), PyodideZugang())
        await speicher.starten()
        try:
            main(page, speicher)
        except Exception as fehler:
            # Nur wenn Gespeichertes da war: Dann liegt es wohl an ihm, und ohne Ausweg
            # käme die Person nie wieder in die App.
            if not speicher.vorhanden:
                raise
            logging.getLogger(__name__).exception("Start mit gespeicherten Daten")
            notausgang(page, speicher, fehler)

    return im_browser


def nicht_gespeichert_dialog(speicher: Browserspeicher) -> ft.AlertDialog:
    """Der Hinweis beim Start, wenn dieser Besuch nichts speichert (`Browserspeicher.text`)."""
    dialog: ft.AlertDialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Hier wird nicht gespeichert"),
        content=ft.Text(speicher.text),
        actions=[ft.TextButton("Verstanden", on_click=lambda: dialog_schliessen(dialog))],
    )
    return dialog


def notausgang(page: ft.Page, speicher: Browserspeicher, fehler: Exception) -> None:
    """Die App startet mit den im Browser gespeicherten Daten nicht: sagen, was los ist, und
    das Löschen anbieten — sonst bliebe die Seite auf diesem Gerät für immer kaputt."""

    async def loeschen() -> None:
        try:
            await speicher.loeschen()
        except Exception as grund:
            hinweis.value = f"Löschen ging nicht: {grund}"
        else:
            hinweis.value = "Gelöscht. Lade die Seite jetzt neu."
            knopf.disabled = True
        page.update()

    hinweis = ft.Text("")
    knopf = ft.FilledButton(
        "Gespeichertes löschen", icon=ft.Icons.DELETE_OUTLINE, on_click=loeschen
    )
    page.views.clear()
    page.views.append(
        ft.View(
            route="/",
            padding=24,
            controls=[
                ft.Text("Die gespeicherten Daten lassen sich nicht öffnen", size=20),
                ft.Text(
                    "Der Trainingsassistent hat in diesem Browser Daten von einem früheren "
                    "Besuch gefunden und kann damit nicht starten. Du kannst sie löschen und "
                    "neu beginnen. Deine Einträge von früher sind dann weg."
                ),
                ft.Text(f"Meldung: {fehler}", size=12, selectable=True),
                knopf,
                hinweis,
            ],
        )
    )
    page.update()


# Schon beim Laden, nicht erst in `main`: Die erste Nachricht der Flutter-Seite kommt an,
# bevor `main` läuft (msgpack vor 1.2.3, `ui/flet_absicherung.py`)
msgpack_absichern()


def main(page: ft.Page, browserspeicher: Browserspeicher | None = None) -> None:
    # Antworten für ersetzte Controls beenden sonst die Empfangsschleife (Web, Socket)
    methodenantworten_absichern()
    # Meldungen unten gehen nach 5 s von selbst — auch mit „Rückgängig“ (Ben, 22.10.2026)
    snackbars_absichern()
    page.title = "Trainingsassistent"
    page.padding = 0
    # Flutters eigene Texte (Räder „Min./Sek.“, Zurück, Kopieren …) deutsch — ohne Angabe
    # nimmt Flet nur en_US, egal was das Handy spricht
    deutsch = ft.Locale("de", "DE")
    page.locale_configuration = ft.LocaleConfiguration(
        supported_locales=[deutsch], current_locale=deutsch
    )

    # Was ein abgebrochenes Tutorial liegen ließ (Beispieldaten im Cache), ist weg
    tutorial_ui.aufraeumen()
    state = AppState.starten()
    # Web-Fassung: Das Datenverzeichnis liegt im Browser (`ui/browserspeicher.py`); geholt ist
    # es schon (`einstieg`), hier beginnt das Schreiben — nur wenn sich etwas geändert hat
    # und in der Datenbank keine Transaktion offen ist.
    state.browserspeicher = browserspeicher
    if browserspeicher is not None:
        page.run_task(browserspeicher.takt, lambda: not state.con.in_transaction)
    # Farbprofil des aktiven Profils (`core.darstellung`); gesetzt wird es bei
    # jedem Routenwechsel, denn ein Profilwechsel bringt ein anderes mit.
    angewandt: tuple[object, ...] | None = None

    def darstellung_anwenden() -> Darstellung:
        nonlocal angewandt
        d = state.darstellung()
        if (d, page.platform_brightness) != angewandt:
            anwenden(page, d)
            angewandt = (d, page.platform_brightness)
        return d

    # Bluetooth nur in der App auf Android — am Rechner gibt es die Erweiterung
    # nicht (flet run nutzt einen fertigen Client ohne eigene Erweiterungen).
    # Auch in der gebauten Web-Fassung (Web Bluetooth über dieselbe Erweiterung,
    # `docs/plan_web.md`), dort auf jedem Betriebssystem — ob der Browser es kann, sagt
    # die Suche. Erkannt daran, dass Python selbst im Browser läuft: Als Flet-Web-Server
    # (Skill web-fotos) hat die App einen fertigen Client ohne die eigenen Erweiterungen.
    im_browser = sys.platform == "emscripten"
    if page.platform == ft.PagePlatform.ANDROID or im_browser:
        try:
            from trainingsapp.ui.geraete.flet_ble_transport import FletBleTransport

            state.ble_transport = FletBleTransport(page)
        except ImportError:
            state.ble_transport = None
    # GPS nur in der App: Im Browser sperrt der Server die Ortung (Permissions-Policy),
    # und Kartenkacheln wären Anfragen an fremde Server.
    if page.platform == ft.PagePlatform.ANDROID and not im_browser:
        try:
            from trainingsapp.ui.geraete.flet_gps import FletGpsQuelle

            state.gps_quelle = FletGpsQuelle(page)
        except ImportError:
            state.gps_quelle = None

    def lebenszyklus(e: ft.AppLifecycleStateChangeEvent) -> None:
        """Display aus oder andere App: Live-Ansichten sparen sich das Zeichnen."""
        vorn = e.state not in (
            ft.AppLifecycleState.HIDE,
            ft.AppLifecycleState.PAUSE,
            ft.AppLifecycleState.DETACH,
        )
        if vorn == state.im_vordergrund:
            return
        state.im_vordergrund = vorn
        if state.gps_test is not None and not state.gps_test.fertig:
            state.gps_test.lebenszeichen(vorn)
        # In den Hintergrund: sofort sichern — beendet Android die App gleich
        # darauf (oder der Akku ist leer), fehlen sonst bis zu 15 s.
        if not vorn and state.messlauf is not None:
            state.messlauf.backup_jetzt()
        # Ebenso, was gerade geschrieben wird (Notiz zum Tag: sonst bis zu 1 s)
        if not vorn:
            schreibende_sichern(state)
        # Web-Fassung: Der Tab geht nach hinten — vielleicht wird er gleich geschlossen
        if not vorn and browserspeicher is not None and not state.con.in_transaction:
            page.run_task(browserspeicher.sichern)
        # Das App-Update (A8): zurück von „Unbekannte Apps installieren“ geht es von selbst
        # weiter; in den Hintergrund stellt die Automatik den Wecker, zurück nimmt sie ihn
        if state.installieren is not None:
            page.run_task(app_update.lebenszyklus, page, state, vorn)

    page.on_app_lifecycle_state_change = lebenszyklus
    # Dienste sind Controls ohne Darstellung; sie müssen an der Seite hängen.
    browser = ft.UrlLauncher()
    page.services.append(browser)
    state.browser = browser
    haptik = ft.HapticFeedback()  # Vibration beim Abschnittswechsel des Timers
    page.services.append(haptik)
    state.haptik = haptik
    wach = ft.Wakelock()  # Bildschirm an, solange der Timer läuft
    page.services.append(wach)
    state.wach = wach
    # Signaltöne nur in der gebauten App — flet run kennt die Erweiterung nicht
    try:
        from flet_ton import FletTon
        from flet_ton import verfuegbar as ton_verfuegbar
    except ImportError:
        ton_verfuegbar = None
    if ton_verfuegbar is not None and ton_verfuegbar(page):
        state.ton = FletTon()
        page.services.append(state.ton)
        page.run_task(toene_laden, state)
    # Hochladen aus der Fotoauswahl (P74) ebenso — der Fortschritt geht an die Seite, die
    # gerade zusieht (`AppState.hochladen_beobachter`)
    with suppress(Exception):  # eine liegen gebliebene Kopie mit Ort (N132)
        hochladen_reste_raeumen(state.einstellungen)
    try:
        from flet_hochladen import FletHochladen
        from flet_hochladen import verfuegbar as hochladen_verfuegbar
    except ImportError:
        hochladen_verfuegbar = None
    if hochladen_verfuegbar is not None and hochladen_verfuegbar(page):

        def fortschritt(e: Any) -> None:
            if state.hochladen_beobachter is not None:
                state.hochladen_beobachter(float(e.anteil))

        state.hochladen = FletHochladen(on_fortschritt=fortschritt)
        page.services.append(state.hochladen)
    # Das eigene Update installieren (Katalog A8 Stufe 2, Ben 9.11.2026) ebenso — das
    # Ergebnis von Android geht an `ui.app_update`
    try:
        from flet_installieren import FletInstallieren
        from flet_installieren import verfuegbar as installieren_verfuegbar
    except ImportError:
        installieren_verfuegbar = None
    if installieren_verfuegbar is not None and installieren_verfuegbar(page):

        def install_ergebnis(e: Any) -> None:
            app_update.ergebnis(state, int(e.status), e.meldung)

        state.installieren = FletInstallieren(on_ergebnis=install_ergebnis)
        page.services.append(state.installieren)
        app_update.aufraeumen()
    # Lage eines Controls messen (Tutorials, Lichtkegel — `ui/tutorial.py`) ebenso; ohne die
    # Erweiterung zeichnet das Tutorial den Rahmen
    try:
        from flet_lage import FletLage
        from flet_lage import verfuegbar as lage_verfuegbar
    except ImportError:
        lage_verfuegbar = None
    if lage_verfuegbar is not None and lage_verfuegbar(page):
        state.lage = FletLage()
        page.services.append(state.lage)
    # Uhr am Handgelenk über die Mediensteuerung (hrv-watch `flet_medien`, Ben 26.10.2026):
    # Seiten aus `core.uhr_seiten`, Tasten des Bands blättern und setzen Marken
    try:
        from trainingsapp.ui.geraete.flet_medien_kanal import anlegen as uhr_anlegen

        state.uhr = uhr_anlegen(page, state)
    except ImportError:
        state.uhr = None

    #: Die Bauer der Ansichten, die `stapel` und seine Helfer für eine Route ablegen
    ablage: list[Callable[[], ft.View]] = []

    def ablegen(bauer: Callable[[], ft.View]) -> None:
        ablage.append(bauer)

    def planuebung(teile: list[str], index: int) -> tuple[PlanItem, Exercise] | None:
        if len(teile) <= index:
            return None
        item = state.plaene.item_laden(teile[index])
        uebung = state.uebungen.laden(item.exercise_id) if item else None
        return (item, uebung) if item is not None and uebung is not None else None

    def uebungsseite_im_plan(plan: Plan, basis: str, einstellen: str, paar: Any) -> None:
        """Die Übungsseite unter dem Plan — das i beim Üben und beim Bearbeiten (P79)."""
        item, uebung = paar
        route = f"{basis}/info/{item.id}"
        ablegen(
            lambda: uebung_detail(
                page, state, uebung, browser, item, plan=plan, route=route, einstellen=einstellen
            )
        )

    def bearbeiten_routen(plan: Plan, basis: str, fertig: str, rest: list[str]) -> None:
        """Bearbeiten eines Plans — unter `/plaene/<id>` oder `/plan/<id>/bearbeiten`."""
        ablegen(lambda: plan_view(page, state, plan, bearbeiten=True, basis=basis, fertig=fertig))
        if rest[:1] == ["hinzufuegen"]:
            ablegen(lambda: plan_hinzufuegen_view(page, state, plan, basis=basis))
            if rest[1:2] == ["neu"]:  # „Neue Übung anlegen“ — danach steht sie im Plan (P79)
                ablegen(lambda: uebung_bearbeiten(page, state, None, plan=plan, basis=basis))
        elif rest[:1] == ["ziel"] and (paar := planuebung(rest, 1)) is not None:
            einstellen_item, einstellen_uebung = paar
            ablegen(
                lambda: plan_einstellen(
                    page, state, plan, einstellen_item, einstellen_uebung, basis=basis
                )
            )
        elif rest[:1] == ["info"] and (info := planuebung(rest, 1)) is not None:
            uebungsseite_im_plan(plan, basis, f"{basis}/ziel/{info[0].id}", info)
        elif rest[:1] == ["uhren"]:  # der Uhrenplan (K3, `docs/plan_uhren.md` §4.6)
            ablegen(lambda: plan_uhren_view(page, state, plan, basis))
        elif rest[:1] == ["medien"]:  # die Übersicht „Medien“ (`docs/plan_medien_reiter.md` §3)
            ablegen(lambda: plan_medien_view(page, state, plan, basis))
        elif rest[:1] == ["ablauf"]:  # der Reiter „Ablauf“ (G3, `docs/plan_verzweigungen.md` §8)
            ablegen(lambda: ablauf_view(page, state, plan, basis))
            # „+“ im Ablauf (Ben, 9.11.2026): Hinzufügen liegt darüber — Zurück und „Fertig“
            # führen in den Ablauf, nicht in den Reiter „Plan“
            if rest[1:2] == ["hinzufuegen"]:
                im_ablauf = f"{basis}/ablauf"
                ablegen(lambda: plan_hinzufuegen_view(page, state, plan, basis=im_ablauf))
                if rest[2:3] == ["neu"]:
                    ablegen(
                        lambda: uebung_bearbeiten(page, state, None, plan=plan, basis=im_ablauf)
                    )

    def plan_routen(teile: list[str]) -> None:
        plan = state.plaene.laden(teile[1])
        if plan is None:
            return
        if teile[0] == "plaene":  # aus der Planverwaltung: nur bearbeiten
            bearbeiten_routen(plan, f"/plaene/{plan.id}", "/", teile[2:])
            return
        # Üben — ein Workout-Plan öffnet mit dem Start-Bild, bis „Als Plan üben“ (7.11.2026,
        # `docs/plan_workout.md`); `…/workout` legt das Workout über den Plan. Läuft sein
        # Workout, steht darunter der Plan (Ben, 9.11.2026: „mit dem Pfeil zurück im regulären
        # Übungsmodus landen, die Uhr läuft weiter“)
        laeuft_workout = plan_ablauf_ui.laufender(state, plan.id) is not None
        if (
            startet_als_workout(plan)  # Schalter „Workout“ oder ein Ablauf (P169)
            and plan.id not in state.plan_als_plan
            and len(teile) == 2
            and not laeuft_workout
        ):
            ablegen(
                lambda: workout_view(page, state, plan, route=f"/plan/{plan.id}", browser=browser)
            )
            return
        ablegen(lambda: plan_view(page, state, plan))  # üben
        if teile[2:3] == ["workout"]:
            ablegen(
                lambda: workout_view(
                    page, state, plan, route=f"/plan/{plan.id}/workout", browser=browser
                )
            )
        elif teile[2:3] == ["bearbeiten"]:
            basis = f"/plan/{plan.id}/bearbeiten"
            bearbeiten_routen(plan, basis, f"/plan/{plan.id}", teile[3:])
        elif teile[2:3] == ["info"] and (paar := planuebung(teile, 3)) is not None:
            einstellen = f"/plan/{plan.id}/bearbeiten/ziel/{paar[0].id}"
            uebungsseite_im_plan(plan, f"/plan/{plan.id}", einstellen, paar)
        elif teile[2:3] == ["eintrag"]:
            eintrag_unter(f"/plan/{plan.id}", teile[3:])
        elif teile[2:3] == ["leistungen"]:
            leistungen_unter(f"/plan/{plan.id}", teile[3:])

    def leistungen_unter(
        basis: str, rest: list[str], tag: date | None = None, vom_tag: bool = False
    ) -> None:
        """Alle Einträge einer Übung über dem Plan oder dem Tag (`views/leistungen.py`)."""
        uebung = state.uebungen.laden(rest[0], mit_geloeschten=True) if rest else None
        if uebung is not None:
            route = f"{basis}/leistungen/{uebung.id}"
            nachtragen = nachtragen_route(basis, uebung.id) if vom_tag else None
            ablegen(lambda: leistungen_view(page, state, route, uebung, tag, nachtragen))

    def nachtragen_unter(basis: str, tag: date, rest: list[str]) -> None:
        """Nachtragen über dem Tag (`views/nachtragen.py`) — nicht für die Zukunft."""
        uebung = state.uebungen.laden(rest[0]) if rest else None
        if uebung is None or tag > state.heute():
            return
        plan_id = rest[1] if len(rest) > 1 else None
        route = nachtragen_route(basis, uebung.id, plan_id)
        ablegen(lambda: nachtragen_view(page, state, route, tag, uebung, plan_id))

    def eintrag_unter(basis: str, rest: list[str]) -> None:
        """Ein Eintrag über einer Übungsansicht — Zurück führt wieder dorthin."""
        eintrag = state.sitzungen.eintrag_laden(rest[0]) if rest else None
        if eintrag is None:
            return
        ablegen(lambda: eintrag_view(page, state, eintrag, basis))
        if rest[1:2] == ["korrigieren"]:
            ablegen(lambda: formular_korrektur(page, state, eintrag, basis))

    def anhang_ziel(teile: list[str]) -> tuple[Ziel, list[str]] | None:
        """Das Ziel einer Aufnahme vorn in ``teile`` — ein Eintrag, den es gibt, oder eine
        Notiz zum Tag des aktiven Profils (22.10.2026 am Tag, seit 2.11.2026 an der Notiz —
        die Route nennt nur ihre ID, den Tag trägt die Notiz)."""
        gelesen = ziel_lesen(teile, state.profil.id)
        if gelesen is None:
            return None
        ziel, rest = gelesen
        if ziel.uebung_id is not None or ziel.bewegung_id is not None:
            # Das Bild einer Übung (2.11.2026) oder das Bild der Bewegung (5.11.2026; bis
            # 9.11.2026 fiel es hier durch) — nur Fotos, und nur an einer, die es gibt
            if rest[:1] not in (["foto"], []) and rest:
                return None
            uebung_id = ziel.uebung_id or ziel.bewegung_id or ""
            return gelesen if state.uebungen.laden(uebung_id) is not None else None
        if ziel.ist_paketdatei:
            # Eine Datei fürs Paket (U4, 9.11.2026): Foto, Video oder Ton (seit 19.11.2026), an
            # einer Übung, Planübung oder einem Plan, die es gibt — oder in die Ablage, für die
            # Ansicht, die geschickt hat (`Ziel.ablage`)
            if rest[:1] not in (["foto"], ["video"], ["audio"], []) and rest:
                return None
            if ziel.ablage is not None:
                return gelesen
            if ziel.paket_uebung_id is not None:
                da = state.uebungen.laden(ziel.paket_uebung_id) is not None
            elif ziel.paket_plan_id is not None:
                da = state.plaene.laden(ziel.paket_plan_id) is not None
            else:
                da = state.plaene.item_laden(ziel.paket_item_id or "") is not None
            return gelesen if da else None
        if ziel.notiz_id is not None:
            notiz = state.tagesnotizen.laden(ziel.notiz_id)
            if notiz is None or notiz.subject_id != state.profil.id:
                return None
            return Ziel.fuer_notiz(state.profil.id, notiz.date, notiz.id), rest
        eintrag = state.sitzungen.eintrag_laden(ziel.eintrag_id or "")
        return gelesen if eintrag is not None else None

    def anhang_routen(basis: str, rest: list[str]) -> None:
        """Fotos, Videos und Audioaufnahmen über jeder Ansicht (Ben, 19.10.2026; Audio und
        der Tag als Ziel seit 22.10.2026; `views/anhang*.py`):
        ``…/anhang/aufnehmen/<ziel>/<foto|video|audio>`` nimmt auf,
        ``…/anhang/hochladen/<ziel>`` nimmt eins aus der Fotoauswahl (P74), ``…/anhang/<id>``
        zeigt. ``<ziel>``: die ID eines Eintrags oder ``tag/<datum>``."""
        if rest[:1] == [HOCHLADEN]:
            if (gelesen := anhang_ziel(rest[1:])) is not None:
                ziel = gelesen[0]
                route = hochladen_route(basis, ziel)
                ablegen(lambda: anhang_hochladen_view(page, state, route, ziel))
        elif rest[:1] == ["aufnehmen"]:
            gelesen = anhang_ziel(rest[1:])
            if gelesen is None or not gelesen[1]:
                return
            ziel, art = gelesen[0], ARTEN.get(gelesen[1][0])
            if art is None:
                return
            if art == DOKUMENT and (ziel.eintrag_id is None and ziel.notiz_id is None):
                return  # ein Dokument hängt an einem Eintrag oder einer Notiz, nie an einer Übung
            route = aufnahme_route(basis, ziel, art)
            if art == AUDIO:
                ablegen(lambda: anhang_ton_view(page, state, route, ziel))
            else:
                ablegen(lambda: anhang_aufnahme_view(page, state, route, ziel, art))
        elif rest and (anhang := state.anhaenge.laden(rest[0])) is not None:
            ablegen(lambda: anhang_view(page, state, basis, anhang))

    def uebung_timer_routen(basis: str, rest: list[str]) -> None:
        """Der Timer einer Übung (Ben, 17.10.2026) — ``…/timer/uebung/<Übung>[/<Planübung>]``
        über dem Plan, der Übung oder dem Training (`views/uebung_timer.py`)."""
        uebung = state.uebungen.laden(rest[0]) if rest else None
        if uebung is None:
            return
        bearbeiten = rest.index("bearbeiten") if "bearbeiten" in rest else len(rest)
        item = state.plaene.item_laden(rest[1]) if bearbeiten > 1 else None
        plan = state.plaene.laden(item.plan_id) if item is not None else None
        ablegen(lambda: uebung_timer_view(page, state, basis, uebung, plan, item))
        if bearbeiten < len(rest):  # …/bearbeiten[/<Profil>]: der Editor, gespeichert dort
            profil_id = rest[bearbeiten + 1] if len(rest) > bearbeiten + 1 else None
            # …/bearbeiten/einmal: die Uhr für jetzt mit Abschnitten (Ben, 9.11.2026, G2)
            ziel = (
                jetzt_profilziel(state, basis, uebung, plan, item)
                if profil_id == EINMAL
                else uebung_profilziel(state, basis, uebung, plan, item)
            )
            ablegen(lambda: timer_bearbeiten_view(page, state, profil_id, basis, ziel))

    def formular_profil(basis: str, unten: list[str], rest: list[str]) -> None:
        """Der Profil-Editor über dem Übungsformular (Ben, 17.10.2026) —
        ``/uebung/<Übung>/bearbeiten/timer/profil[/<Profil>]``: gespeichert in die Übung,
        Zurück ins Formular (`views/uebung_timer.formular_profilziel`)."""
        if unten[:1] != ["uebung"] or unten[2:3] != ["bearbeiten"]:
            return
        uebung = state.uebungen.laden(unten[1])
        if uebung is None:
            return
        profil_id = rest[0] if rest else None
        ablegen(
            lambda: timer_bearbeiten_view(
                page, state, profil_id, basis, formular_profilziel(state, basis, uebung)
            )
        )

    def paket_routen(basis: str, rest: list[str]) -> None:
        """Der Paketmanager — aus dem Katalog (`/pakete`) oder den Einstellungen."""
        ablegen(lambda: pakete_view(page, state, basis))
        if rest[:1] == ["export"]:
            auswahl = rest[1] if len(rest) > 1 else None
            ablegen(lambda: paket_export_view(page, state, basis, auswahl))
        elif rest[:1] == [EIGEN_SEGMENT] and len(rest) > 1:  # ein eigenes Paket (U4)
            eigen_id = rest[1]
            ablegen(lambda: eigenes_paket_view(page, state, basis, eigen_id))
        elif rest and (paket := state.pakete.laden(rest[0])) is not None and not paket.entfernt:
            ablegen(lambda: paket_view(page, state, basis, paket))  # auch deaktivierte

    def eintrag_routen(teile: list[str]) -> None:
        eintrag = state.sitzungen.eintrag_laden(teile[1])
        if eintrag is None:
            return
        tag = lokaler_tag(eintrag.started_at) if eintrag.started_at else state.heute()
        ablegen(lambda: tag_view(page, state, tag))
        ablegen(lambda: eintrag_view(page, state, eintrag))
        if teile[2:3] == ["korrigieren"]:
            ablegen(lambda: formular_korrektur(page, state, eintrag))

    def ebenen(route: str) -> list[Callable[[], ft.View]]:
        """Die Ansichten über der Hauptansicht, die ``route`` allein ergibt (hierarchisch:
        ``/plan/x/timer/ablauf`` = Plan, Timer, Ablauf) — als Bauer, damit nur entsteht,
        was der Stapel braucht. Unbekannte IDs enden beim letzten gültigen Element."""
        ablage.clear()
        teile = navigation.teile(route)  # "/plan/abc" → ["plan", "abc"]
        # In der Adresse eines Kurs-Tests (``/kurse/<kurs>/<kapitel>/test/<block>/<übung>``)
        # stehen frei gewählte IDs: Ein Block namens „timer“ ist kein Timer (Befund
        # 16.11.2026 — der Tipp auf „Test starten“ tat dann nichts). Die Wörter „paketmedium“,
        # „anhang“ und „timer“ zählen dort erst hinter den IDs
        fest = 6 if teile[:1] == ["kurse"] and teile[3:4] == [KURS_TEST_SEGMENT] else 0

        def wo(wort: str) -> int | None:
            return teile.index(wort, fest) if wort in teile[fest:] else None

        # Dateien aus Paketen (U3) legen sich wie Anhänge über jede Ansicht
        if (i := wo("paketmedium")) is not None:
            stapel(teile[:i])
            if len(teile) > i + 1:
                medium_basis, medium_name = "/" + "/".join(teile[:i]), teile[i + 1]
                ablegen(lambda: paketmedium_view(page, state, medium_basis, medium_name))
        # Ein Video verkleinern (P225 Stufe 3) legt sich genauso über die Ansicht, aus der es kam
        elif (i := wo(VERKLEINERN_SEGMENT)) is not None:
            if i >= 2 and teile[i - 2] == "anhang":
                # Ein Anhang (``…/anhang/<id>/verkleinern``): erst seine Ansicht, darüber diese
                stapel(teile[: i - 2])
                anhang_basis = "/" + "/".join(teile[: i - 2])
                anhang_routen(anhang_basis, teile[i - 1 : i])
                klein_anhang = state.anhaenge.laden(teile[i - 1])
                if klein_anhang is not None and anhang_geht(klein_anhang):
                    ablegen(
                        lambda: anhang_verkleinern_view(page, state, anhang_basis, klein_anhang)
                    )
            else:
                stapel(teile[:i])
                if len(teile) > i + 1:
                    klein_basis, klein_name = "/" + "/".join(teile[:i]), teile[i + 1]
                    ablegen(lambda: verkleinern_view(page, state, klein_basis, klein_name))
        # Anhänge (Foto, Video) legen sich wie der Timer über jede Ansicht
        elif (i := wo("anhang")) is not None:
            stapel(teile[:i])
            anhang_routen("/" + "/".join(teile[:i]), teile[i + 1 :])
        # Der Timer legt sich über jede Ansicht: erst deren Stapel, dann er.
        elif (i := wo("timer")) is not None:
            stapel(teile[:i])
            basis = "/" + "/".join(teile[:i])
            if teile[i + 1 : i + 2] == ["uebung"]:
                uebung_timer_routen(basis, teile[i + 2 :])
            elif teile[i + 1 : i + 2] == ["profil"]:
                formular_profil(basis, teile[:i], teile[i + 2 :])
            else:
                ablegen(lambda: timer_view(page, state, basis))
                if teile[i + 1 : i + 2] == ["bearbeiten"]:
                    profil_id = teile[i + 2] if len(teile) > i + 2 else None
                    ablegen(lambda: timer_bearbeiten_view(page, state, profil_id, basis))
                elif teile[i + 1 : i + 2] == ["signale"]:
                    ablegen(lambda: timer_signale_view(page, state, basis))
                elif teile[i + 1 : i + 2] == ["alle"]:  # alle Timer (`docs/plan_uhr_fokus.md` §5)
                    ablegen(lambda: alle_timer_view(page, state, basis))
                    if teile[i + 2 : i + 3] == ["zuordnen"] and len(teile) > i + 3:
                        gemeinsam = next(
                            (p for p in state.timer_profile() if p.id == teile[i + 3]), None
                        )
                        if gemeinsam is not None:
                            ablegen(lambda: timer_zuordnen_view(page, state, basis, gemeinsam))
                elif (
                    teile[i + 1 : i + 2] == ["ablauf"]
                    and teile[:1] == ["plan"]
                    and i == 2
                    # Die alte Ablauf-Route (bis 8.11.2026) zeigt das Workout — ein Motor, ein
                    # Einstieg (K4, `docs/plan_uhren.md` §4.7)
                    and (plan := state.plaene.laden(teile[1])) is not None
                ):
                    ablegen(
                        lambda: workout_view(
                            page, state, plan, route=f"{basis}/timer/ablauf", browser=browser
                        )
                    )
        else:
            stapel(teile)
        return list(ablage)

    def ansichten_bauen(erster: bool) -> list[ft.View]:
        """Die Ansichten über der Hauptansicht (Ben, 18.10.2026: Zurück führt dorthin, woher
        man kam — `ui/navigation.py`). Beim ersten Aufbau aus der Route allein, damit Zurück
        auch nach einem Start auf einer tiefen Route geht; danach je Route des gemerkten
        Wegs (`AppState.navigation`) nur deren oberste Ansicht."""
        route = navigation.normal(page.route)
        if erster:
            ansichten = [bauen() for bauen in ebenen(route)]
            if ansichten and not navigation.ist_nachfahre(
                route, navigation.normal(str(ansichten[-1].route))
            ):
                ansichten[-1].route = route
            state.navigation = [str(v.route) for v in ansichten]
            return ansichten
        oben = state.navigation[-1] if state.navigation else "/"
        ersetzen = state.ersetzen_bei is not None and navigation.normal(state.ersetzen_bei) == route
        if ersetzen or route != oben:
            state.ersetzen_bei = None  # gilt nur für den nächsten Wechsel
        ansichten = []
        weg: list[str] = []
        for r in navigation.naechster_stapel(state.navigation, route, ersetzen=ersetzen):
            bauer = ebenen(r)
            if not bauer:
                continue  # unbekannte ID (gelöscht) — die Route fällt aus dem Weg
            ansicht = bauer[-1]()
            if navigation.ist_nachfahre(r, navigation.normal(str(ansicht.route))):
                continue  # nur ein Vorfahr ließ sich bauen (das Blatt ist weg) — ebenso
            ansicht.route = r  # Zurück (`zurueck`, `zurueck_ziel`) liest die Route der Ansicht
            ansichten.append(ansicht)
            weg.append(r)
        state.navigation = weg
        return ansichten

    #: Route des zuletzt gebauten Stapels; ob ein aufgeschobener Neuaufbau wartet
    gebaut: dict[str, Any] = {"route": None, "nachholen": False}

    async def nachholen() -> None:
        """Den aufgeschobenen Neuaufbau, sobald kein Dialog mehr offen ist und oben kein
        Formular mit ungespeicherten Eingaben steht (N78) — außer der Stapel ist inzwischen
        ohnehin neu entstanden (Routenwechsel)."""
        nummer = state.route_nummer
        while dialog_offen(page) or (state.route_nummer == nummer and formular_geaendert(page)):
            await asyncio.sleep(0.2)
        await asyncio.sleep(0.3)  # Flutter schließt den Dialog erst im nächsten Bild
        gebaut["nachholen"] = False
        if state.route_nummer == nummer:
            zeige_route()

    def von_aussen(_e: object = None) -> None:
        """Neu zeichnen, ohne dass die Person es ausgelöst hat: nicht unter einem Formular
        mit ungespeicherten Eingaben — es stünde danach wieder auf dem gespeicherten Stand."""
        if gebaut["route"] == page.route and formular_geaendert(page):
            if not gebaut["nachholen"]:
                gebaut["nachholen"] = True
                page.run_task(nachholen)
            return
        zeige_route()

    def zeige_route() -> None:
        """Baut den Ansichtsstapel passend zu `page.route` auf.

        Ohne Routenwechsel nicht, solange ein Dialog offen ist — er ließe sich danach
        nicht mehr schließen (`components/dialoge.py`, Ben 16.10.2026: Backup-Dialog
        beim Start). `nachholen` baut dann neu auf, sobald er zu ist.
        """
        if gebaut["route"] == page.route and dialog_offen(page):
            if not gebaut["nachholen"]:
                gebaut["nachholen"] = True
                page.run_task(nachholen)
            return
        # Web-Fassung: mit dem Link auf ein privates Paket geöffnet (`#/paket/p/<ordner>`) —
        # laden, nach dem Code fragen; die Route wechselt dabei auf den Paketmanager
        if (ordner := ordner_aus_route(page.route)) is not None and gebaut["route"] != page.route:
            page.run_task(seitenlink_oeffnen, page, state, ordner)
        erster = gebaut["route"] is None
        gebaut["route"] = page.route
        state.route_nummer += 1
        # Was gerade geschrieben wird (Notiz zum Tag), ist gespeichert, bevor die Ansicht
        # neu entsteht — Zurück speichert (Ben, 22.10.2026); die Schreibenden entstehen neu
        schreibende_sichern(state)
        state.vor_dem_verlassen.clear()
        state.schreiben_beenden = None
        # Alle Beobachter gehören Ansichten, Leiste oder Komponenten, die gleich neu
        # entstehen und sich neu eintragen — was bliebe, zöge im Takt an verwaisten
        # Controls (N21: „uhr_in_der_uebung“, „ablauf“, „uebung“, „ausdauer“ liefen weiter)
        for beobachter in (
            state.timer_beobachter,
            state.einheit_beobachter,
            state.groesse_beobachter,
            state.notiz_beobachter,
        ):
            beobachter.clear()
        state.zaehl_anzeigen.clear()  # die Zählzeilen melden sich beim Bauen neu an
        # Tutorial: Die Ankerpunkte melden sich neu an; wer am Ziel eines Schritts angekommen
        # ist, steht im nächsten (`ui/tutorial.py`)
        tutorial_ui.vor_dem_bauen(page, state)
        state.nach_fokus_oeffner.clear()  # ebenso, wer das Blatt nach dem Fokus zeigt
        # Was läuft, zeigt dieser Aufbau — `einheit_ui.anzeige_takt` zeichnet neu, wenn sich
        # das ändert (vor dem Bauen gesetzt: ein Fehler beim Bauen soll nicht jede Sekunde
        # einen neuen Versuch auslösen)
        state.laufend_gezeigt = einheit_ui.zu_zeigen(state)
        # Thema und Kurvenfarben zuerst — die Ansichten lesen sie beim Bauen
        darstellung = darstellung_anwenden()
        vorher = list(page.views)
        page.views.clear()
        try:
            page.views.append(hauptansicht(page, state))
            page.views.extend(ansichten_bauen(erster))
        except Exception as fehler:
            # Ein Bauer wirft (kaputte Daten, Fehler in einer Ansicht): nicht mit leerem
            # Stapel dastehen — die alten Ansichten bleiben, der Fehler steht unten (N17)
            logging.getLogger(__name__).exception("Ansicht %s nicht gebaut", page.route)
            page.views.clear()
            if vorher:
                page.views.extend(vorher)
            else:
                # Erster Aufbau: Wirft auch die Hauptansicht (kaputte Daten von heute), stünde
                # die App ohne Ansicht da und käme nie zu den Einstellungen (N103)
                try:
                    page.views.append(hauptansicht(page, state))
                except Exception as zweiter:
                    logging.getLogger(__name__).exception("Hauptansicht nicht gebaut")
                    page.views.append(not_ansicht(page, zweiter))
            gebaut["route"] = page.views[-1].route if page.views else None
            page.update()
            with suppress(Exception):
                page.show_dialog(ft.SnackBar(ft.Text(f"Ansicht nicht geöffnet: {fehler}")))
            return
        # Info- bzw. Laufleiste einer Einheit unter der Titelleiste der obersten Ansicht
        # (Ben, 17.10.2026), mit allem, was außerhalb läuft (22.10.2026) — läuft nichts,
        # bleibt jede Ansicht, wie sie ist; auf „Heute“ steht es im Reiter „Einheit“
        haupt = len(page.views) == 1
        live = str(page.views[-1].route) == "/live" if page.views else False
        # Im Fokus nicht (Ben, 8.11.2026 spät): Er zeigt, was jetzt wichtig ist — die Leiste kommt
        # danach wieder (`components.fokus.FOKUS_ANSICHT`)
        im_fokus = bool(page.views) and getattr(page.views[-1], "data", None) == FOKUS_ANSICHT
        if (
            page.views
            and not im_fokus
            and (leiste := startleiste(page, state, haupt=haupt, live=live)) is not None
        ):
            leiste_einsetzen(page.views[-1], leiste)
        # Übungsseiten behalten die Leiste unten (Ben, 27.10.2026, Moduldocstring)
        if not haupt and navigation.uebungsseite(oben := str(page.views[-1].route)):
            page.views[-1].navigation_bar = uebungsseiten_leiste(page, state, oben)
        hintergrund_setzen(page, darstellung)
        # Der rote Punkt des Diagnosemodus liegt im Overlay — der Neuaufbau lässt ihn stehen,
        # hier kommt er hinzu oder geht (`components.diagnose_punkt`)
        with suppress(Exception):
            diagnose_punkt.aktualisieren(page, state)
            # Die Marken-Leiste liegt ebenso im Overlay; die Ansicht bekommt unten Platz
            marken_leiste.platz_einsetzen(page, state)
            marken_leiste.aktualisieren(page, state)
        # Tutorial: Band oder Lichtkegel liegen ebenso im Overlay
        with suppress(Exception):
            tutorial_ui.nach_dem_bauen(page, state)
        page.update()
        # Beendete ein Start eben ein Zählen einer anderen Übung: „Kniebeuge · 12 Wdh. nicht
        # eingetragen“ mit „Eintragen“ — erst jetzt, auf der fertigen Ansicht, nie über einem
        # Dialog (`components.zaehlen.meldung_zeigen`)
        with suppress(Exception):
            zaehlen_meldung_zeigen(page, state)
        # Hochkant ist die Regel; Karten, Kurven und das Live-Vollbild dürfen quer
        ausrichtung.anwenden(page, state, ausrichtung.modus_fuer_route(page.route))

    def groesse_geaendert(e: ft.PageResizeEvent) -> None:
        """Drehen oder Fenster ziehen: Ansichten bauen ihr Layout um — kein Neubau des Stapels."""
        ausrichtung.wach_pruefen(page, state)  # quer: Bildschirm an (Ben, 28.10.2026)
        for beobachter in list(state.groesse_beobachter.values()):
            with suppress(Exception):
                beobachter()

    page.on_resize = groesse_geaendert

    def stapel(teile: list[str]) -> None:
        """Legt die Bauer der Ansichten über der Hauptansicht für die Routenteile ab."""
        if teile[:1] == ["einstellungen"]:
            ablegen(lambda: einstellungen(page, state, browser))
            if teile[1:2] == ["hrv"]:
                ablegen(lambda: einstellungen_hrv(page, state))
                if teile[2:3] == ["ueberschriften"]:
                    ablegen(lambda: einstellungen_hrv_titel(page, state))
                elif teile[2:3] == ["abschnittsnamen"]:
                    ablegen(lambda: einstellungen_hrv_abschnittsnamen(page, state))
            elif teile[1:2] == ["training"]:
                ablegen(lambda: einstellungen_training(page, state))
            # Die Menüseiten der Einstellungen (Ben, 11.11.2026)
            elif teile[1:2] == ["darstellung"]:
                ablegen(lambda: einstellungen_darstellung(page, state))
            elif teile[1:2] == ["uebungen"]:
                ablegen(lambda: einstellungen_uebungen(page, state))
            elif teile[1:2] == ["uhr"]:
                ablegen(lambda: einstellungen_uhr(page, state))
            elif teile[1:2] == ["daten"]:
                ablegen(lambda: einstellungen_daten(page, state))
            elif teile[1:2] == ["hilfe"]:
                ablegen(lambda: einstellungen_hilfe(page, state))
            elif teile[1:2] == ["tutorials"]:
                ablegen(lambda: tutorials_view(page, state))
            elif teile[1:2] == ["herzfrequenz"]:
                ablegen(lambda: einstellungen_herzfrequenz(page, state))
            elif teile[1:2] == ["profile"]:
                ablegen(lambda: profile_view(page, state))
            elif teile[1:2] == ["tags"]:
                ablegen(lambda: einstellungen_tags_view(page, state))
            elif teile[1:2] == ["notiz-tags"]:
                ablegen(lambda: einstellungen_notiz_tags_view(page, state))
            elif teile[1:2] == ["pakete"]:
                paket_routen("/einstellungen/pakete", teile[2:])
            elif teile[1:2] == ["gps-test"]:
                ablegen(lambda: gps_test_view(page, state))
            elif teile[1:2] == ["updates"]:
                ablegen(lambda: updates_view(page, state, browser))
            elif teile[1:2] == ["anhaenge"]:
                ablegen(lambda: einstellungen_anhaenge(page, state))
            elif teile[1:2] == ["tagesfelder"]:
                ablegen(lambda: tagesfelder_view(page, state))
                if len(teile) >= 3:
                    feld_id = None if teile[2] == "neu" else teile[2]
                    ablegen(lambda: tagesfeld_formular_view(page, state, feld_id))
        elif teile[:1] == ["pakete"]:
            paket_routen("/pakete", teile[1:])
        elif teile[:1] == ["archiv"]:
            ablegen(lambda: archiv_view(page, state))
        elif teile[:1] == ["papierkorb"]:
            ablegen(lambda: papierkorb_view(page, state))
        elif teile[:2] == ["verlauf", "tagesfeld"] and len(teile) >= 3:
            ablegen(lambda: verlauf_tagesfeld_view(page, state, teile[2]))
        elif teile[:2] == ["verlauf", "herzfrequenz"]:
            ablegen(lambda: verlauf_herzfrequenz_view(page, state))
        elif teile[:1] == ["verlauf"] and len(teile) >= 2:
            ablegen(lambda: verlauf_kachel_view(page, state, teile[1]))
        elif teile[:1] == ["uebung"] and len(teile) >= 2:
            if teile[1] == "neu":
                ablegen(lambda: uebung_bearbeiten(page, state, None))
            # Auch aus Archiv und Papierkorb (P79: die Zeilen dort öffnen die Übung)
            elif (uebung := state.uebungen.laden(teile[1], mit_geloeschten=True)) is not None:
                gefunden = uebung  # fest für die Bauer (mypy verengt nicht in Lambdas)
                ablegen(lambda: uebung_detail(page, state, gefunden, browser))
                if teile[2:] == ["bearbeiten"]:
                    ablegen(lambda: uebung_bearbeiten(page, state, gefunden))
        elif teile[:1] in (["plan"], ["plaene"]) and len(teile) >= 2:
            plan_routen(teile)
        elif teile[:1] == ["kurse"] and len(teile) >= 2:
            if (kurs := state.kurse.laden(teile[1])) is not None:
                ablegen(lambda: kurs_view(page, state, kurs))
                eigen = kurs.package_id is None  # nur eigene Kurse lassen sich bearbeiten
                if teile[2:] == ["bearbeiten"] and eigen:
                    ablegen(lambda: kurs_bearbeiten(page, state, kurs))
                elif len(teile) >= 3 and (kapitel := kurs.kapitel_mit(teile[2])) is not None:
                    if teile[3:] == ["bearbeiten"] and eigen:
                        ablegen(lambda: kurs_bearbeiten(page, state, kurs))
                        ablegen(lambda: kapitel_bearbeiten(page, state, kurs, kapitel))
                    else:
                        ablegen(lambda: kapitel_view(page, state, kurs, kapitel, browser))
                        # Der Testlauf (Ben, 16.11.2026): ein Test mit Vorgabe läuft mit der Uhr
                        # — über dem Kapitel, Zurück führt dorthin (`views/kurs_testlauf.py`)
                        test = kurs_test_aus_route(state, kurs, kapitel, teile[3:])
                        if test is not None:
                            test_block, test_uebung = test
                            ablegen(
                                lambda: kurs_test_view(
                                    page, state, kurs, kapitel, test_block, test_uebung
                                )
                            )
        elif teile[:1] == ["live"]:
            ablegen(lambda: live_vollbild_view(page, state))
        elif teile[:1] == [PROBE_ROUTE.strip("/")]:
            ablegen(lambda: geraeteprobe_view(page, state))
        elif teile[:1] == ["ausdauer"]:
            if len(teile) == 1:
                ablegen(lambda: ausdauer_view(page, state))
            elif teile[1] == UNTERWEGS:
                if not training_laeuft(state):
                    # Das Training ist zu Ende: Die Seite „läuft weiter“ gilt nicht mehr (H85)
                    state.strecke_unterwegs = None
                if (unterwegs := state.strecke_unterwegs) is not None:
                    ablegen(lambda: ausdauer_detail_view(page, state, unterwegs, unterwegs=True))
            elif (strecke := state.strecken.laden(teile[1])) is not None:
                ablegen(lambda: ausdauer_detail_view(page, state, strecke))
        elif teile[:1] == ["messung"] and len(teile) >= 2:
            if (aufzeichnung := state.hrv.laden(teile[1])) is not None:
                ablegen(lambda: messung_detail_view(page, state, aufzeichnung))
        elif teile[:1] == ["training"] and len(teile) >= 2:
            if (uebung := state.uebungen.laden(teile[1])) is not None:
                einzel = einzel_plan(uebung)
                ablegen(lambda: plan_view(page, state, einzel, einzel=True))
                basis = f"/training/{uebung.id}"
                if teile[2:3] == ["info"]:
                    route = f"{basis}/info"
                    ablegen(lambda: uebung_detail(page, state, uebung, browser, route=route))
                elif teile[2:3] == ["eintrag"]:
                    eintrag_unter(basis, teile[3:])
                elif teile[2:3] == ["leistungen"]:
                    leistungen_unter(basis, teile[3:])
        elif teile[:1] == ["workout"] and len(teile) >= 2:
            # Der Workout-Eintrag (Ben, 10.11.2026): ein Durchlauf — darüber die Einträge einer
            # seiner Übungen, Zurück führt wieder in den Eintrag
            if (lauf := durchlauf_laden(state, teile[1])) is not None:
                einheit_id = lauf.einheit_id
                ablegen(lambda: workout_eintrag_view(page, state, einheit_id))
                if teile[2:3] == ["leistungen"]:
                    leistungen_unter(f"/workout/{einheit_id}", teile[3:], lokaler_tag(lauf.beginn))
                elif teile[2:3] == ["alle"]:
                    ablegen(lambda: workout_alle_view(page, state, einheit_id))
        elif teile[:1] == ["tag"] and len(teile) >= 2:
            with suppress(ValueError):  # kein Datum → Hauptansicht
                tag = date.fromisoformat(teile[1])
                ablegen(lambda: tag_view(page, state, tag))
                basis = f"/tag/{tag.isoformat()}"
                if teile[2:3] == ["leistungen"]:
                    leistungen_unter(basis, teile[3:], tag, vom_tag=True)
                elif teile[2:3] == ["nachtragen"]:
                    nachtragen_unter(basis, tag, teile[3:])
        elif teile[:1] == ["leistungen"]:
            leistungen_unter("", teile[1:], vom_tag=True)
        elif teile[:1] == ["nachtragen"]:
            nachtragen_unter("", state.heute(), teile[1:])
        elif teile[:1] == ["eintrag"] and len(teile) >= 2:
            eintrag_routen(teile)

    async def zurueck() -> None:
        if not page.views:  # nach einem gescheiterten Aufbau (N17)
            await page.push_route("/")
            return
        # Wer eine Ansicht verlässt, beginnt beim nächsten Öffnen wieder oben.
        state.scroll_offsets.pop(page.views[-1].route, None)
        if navigation.normal(str(page.views[-1].route)) == state.heute_haelt:
            state.heute_haelt = None  # Zurück auf der gehaltenen Übungsseite: „Heute“ ist der Tag
        if len(page.views) > 1:
            page.views.pop()
        await page.push_route(page.views[-1].route)

    state.neu_zeichnen = zeige_route
    state.neu_zeichnen_von_aussen = von_aussen
    page.on_route_change = zeige_route
    page.on_view_pop = zurueck
    # Bei „System“ wechseln Thema, Verlauf und Kurvenfarben mit dem Telefon
    page.on_platform_brightness_change = von_aussen
    zeige_route()  # beim Start ist die Route schon gesetzt — der Handler feuert nicht von selbst
    # Dialoge stapeln sich (`show_dialog`): der zuletzt gezeigte liegt oben,
    # „Später" legt den darunter frei.
    if state.verwaiste_strecken:  # Training, das Android mitten im Lauf beendet hat
        page.show_dialog(verwaiste_dialog(page, state))
    if state.hrv_backups:  # Aufnahme, die mit Akku oder App zu Ende ging
        page.show_dialog(backup_dialog(page, state))
    for paket, offene_uebungen, offene_kurse in state.entfallene:  # aus dem Paket gefallen
        page.show_dialog(entfallene_dialog(page, state, paket, offene_uebungen, offene_kurse))
    # Updates im Hintergrund (Paketquellen, App-Release) — blockiert das Zeichnen nicht
    page.run_task(updates_beim_start, page, state)
    # Web-Fassung: Wird hier nicht gespeichert (zweiter Tab, Browser lässt es nicht zu), muss
    # die Person es gleich wissen — nicht erst unter „Daten und Sicherung“.
    if browserspeicher is not None and not browserspeicher.aktiv:
        page.show_dialog(nicht_gespeichert_dialog(browserspeicher))
    # Was läuft (HRV, Training, Timer), steht jede Sekunde in der Benachrichtigung —
    # nur in der Android-App (Ben, 16.10.2026, `ui.laufend`)
    page.run_task(laufend_takt, state)
    if state.uhr is not None:
        page.run_task(state.uhr.takt)
    # … und in der App selbst, oben in der Leiste und im Reiter „Einheit“ — auch was in
    # keiner Einheit steckt (Ben, 22.10.2026)
    page.run_task(einheit_ui.anzeige_takt, state)


if __name__ == "__main__":
    ft.run(einstieg())

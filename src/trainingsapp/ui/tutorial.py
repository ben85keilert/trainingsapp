"""Tutorials spielen: Beispieldaten, Ankerpunkte, Sperre mit Blase, Rahmen mit Textband.

Vertrag: `docs/plan_tutorials.md` §3–§8 (Ben, 21./22.12.2026). Was ein Tutorial sagt, steht in
seiner Datei (`core/tutorial.py`); hier steht, wie es über der laufenden App liegt.

**Beispieldaten in einer eigenen Datenbank** (`starten`, `beenden`). Die App spielt das
Tutorial selbst — mit einem zweiten `AppState` auf einer frischen Datenbank im Cache
(`config.tutorialverzeichnis`), das Datenverzeichnis ist solange umgelenkt
(`config.datenverzeichnis_umleiten`). Getauscht wird der **Inhalt** des Zustands, nicht das
Objekt: Jede Stelle der App hält `state` fest (Ansichten, Dienste, laufende Aufgaben), und alle
sehen danach die Beispieldaten. Was zur Hülle gehört (`BEHALTEN`: Dienste, Overlay, Zähler),
bleibt stehen. Am Ende kommt der Zustand der Person unverändert zurück, der Ordner wird
gelöscht. Gestartet wird nur, wenn nichts läuft (`laeuft_etwas`) — eine laufende Messung
schriebe sonst in den umgelenkten Ordner.

**Ankerpunkte** (`anker`). Eine Ansicht meldet beim Bauen die Controls an, auf die ein
Schritt zeigen darf: ``anker(state, "heute.kopf", control)`` — auch Teile eines Controls
(``teile``: die vier Reiter der Navigationsleiste). Ohne Tutorial kostet das einen Eintrag im
Wörterbuch; die Namen prüft `tests/test_ui_tutorial.py` gegen die Dateien.

**Der Ort** (`app_ort`, `core.tutorial.Ort`): Route, Reiter und Unterreiter. Jeder Schritt
steht an einem Ort. Ist die App woanders (Zurück-Taste, ein Tipp beim Ausprobieren), zeigt
das Band den **Rückweg** („Zurück zum Schritt“) statt des Schritts — niemand geht verloren.
Kommt die App bei einem geführten Schritt dort an, wo der nächste steht, gilt der nächste
(`vor_dem_bauen`); ein eigenes Tipp-Ereignis braucht es dafür nicht.

**Zwei Zeichnungen** (`nach_dem_bauen`):

- *Sperre und Blase* (Schritte „kegel“ und „ziel“) — die Erweiterung `flet_lage` legt eine
  Abdunklung über die **ganze** App (`AppState.lage.sperren`, Dart: ``sperrschicht.dart``):
  ein Loch um das Ziel, eines an der Stelle der Blase; Tipps kommen nur an der Blase an, beim
  geführten Schritt auch am Ziel. Die Blase selbst ist reines Flet und liegt in
  ``page.overlay``. Das liegt im **Körper** der obersten Ansicht (Flet 1.0.5, ``view.dart``),
  also unter Titelleiste, Navigationsleiste und rundem Knopf — darum zeichnet Dart die
  Abdunklung, und die Blase hält Abstand zum runden Knopf (`KNOPF_PX`). Ohne Blase sperrt die
  Schicht nichts, und sie nimmt sich nach drei Sekunden ohne Blase selbst weg: Die Knöpfe des
  Tutorials stehen in der Blase.
- *Rahmen und Textband* (Schritte „frei“ — und jeder Schritt, wenn die Sperre nicht geht:
  Desktop-Vorschau, Flet-Web-Server, keine Antwort der Erweiterung) — reines Flet: `anker`
  legt den Rahmen als `Stack` über das Control, das Band liegt in ``page.overlay``. Die App
  bleibt bedienbar.

Wechselt nur das Ziel auf derselben Ansicht, bleibt die Blase stehen und bekommt neuen Inhalt
und Platz; sonst zeichnet ein Schrittwechsel die Ansicht neu (`AppState.neu_zeichnen`), die
Anker melden sich dabei neu an.

**Am Ende** (`ende_karte`): Die Person ist wieder bei ihren Daten, eine Karte zeigt den Weg
durch alle Tutorials und bietet das nächste an — erst, wenn die Ansicht wieder steht. Läuft im
Tutorial noch etwas, das die Person im freien Schritt gestartet hat (`_anhalten`), wartet das
Ende: Es schriebe nach dem Tausch in ihre Daten.

**Spät gefüllte Ansichten** (`nachgemeldet`): Die Auswertung einer Messung baut ihren Inhalt
erst nach dem Lesen der Datei; sie meldet ihre Ankerpunkte nach, dann liegt die Sperre neu.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import flet as ft

from trainingsapp import config
from trainingsapp.core import tutorial as tu
from trainingsapp.core.einheit import Zustand
from trainingsapp.ui import navigation
from trainingsapp.ui.components.dialoge import Nachher, dialog_offen, meldung, schliessen
from trainingsapp.ui.state import AppState
from trainingsapp.ui.tutorial_daten import einspielen

#: Farbe des Rahmens — auf jedem Farbprofil sichtbar (derselbe Ton wie der Ring der Sperre)
RAHMENFARBE = "#e8710a"
#: Woran Tests das Overlay und seine Teile erkennen (``data``)
BAND = "tutorial_band"
BLASE = "tutorial_blase"
RAHMEN = "tutorial_rahmen"
RUECKWEG = "tutorial_rueckweg"
ENDE = "tutorial_ende"
LAEUFT = "tutorial_laeuft"
#: So weit stehen Band und Blase über dem unteren Rand, wenn die Ansicht einen runden Knopf
#: hat (px): Der Knopf (56 + 16 Rand) wandert über eine Meldung unten (rund 50) — beides
#: bleibt frei
KNOPF_PX = 128.0
#: Abstand von Band und Blase zum Rand des Körpers (px)
RAND_PX = 8.0
#: So lange braucht Flutter, bis ein Dialog steht bzw. weg ist (s)
DIALOG_S = 0.3
VERLAUFEN = "Du bist woanders gelandet. Das macht nichts, es sind Beispieldaten."

#: Felder des Zustands, die zur Hülle gehören und beim Tausch stehen bleiben: Dienste an der
#: Seite, Controls im Overlay, Rückrufe und Zähler der App-Hülle. Alles andere (Datenbank,
#: Repositories, Profil, was eine Ansicht sich merkt) gehört zu den Daten und wird getauscht.
BEHALTEN: tuple[str, ...] = (
    "neu_zeichnen",
    "neu_zeichnen_von_aussen",
    "browser",
    "haptik",
    "wach",
    "wach_gruende",
    "ton",
    "toene_geladen",
    "hochladen",
    "hochladen_beobachter",
    "lage",
    "diagnose_punkt",
    "diagnose_leiste",
    "diagnose_leiste_control",
    "diagnose_leiste_offen",
    "browserspeicher",
    "im_vordergrund",
    "ausrichtung",
    "route_nummer",
    "schreib_gesten",
    "tutorial",
    "tutorial_anker",
    "tutorial_overlay",
    "tutorial_ende",
)

Rechteck = tu.Rechteck


@dataclass(frozen=True, slots=True)
class Ankerpunkt:
    """Worauf ein Schritt zeigt: ein Control oder ein Teil davon."""

    control: Any
    anteil: tu.Anteil = tu.GANZ
    #: Rundung von Rahmen und Loch (px)
    radius: float = 12.0


def _marke(*, oben: bool) -> ft.Control:
    """Eine Linie ohne Höhe am Rand des Körpers — gemessen sagt sie, wo der Körper liegt."""
    return ft.Container(
        left=0,
        right=0,
        height=0,
        top=0 if oben else None,
        bottom=None if oben else 0,
        ignore_interactions=True,
    )


@dataclass
class Tutoriallauf:
    """Das laufende Tutorial — `AppState.tutorial`."""

    lauf: tu.Lauf
    #: Der Zustand der Person (alle Felder), bis `beenden` ihn zurücklegt
    echt: dict[str, Any]
    #: Der zweite Zustand — nur noch, um seine Datenbank zu schließen
    demo: AppState
    ordner: Path
    platzhalter: dict[str, str]
    #: Wohin „Beenden“ führt
    zurueck: str
    #: Zählt jede Zeichnung — eine Messung, deren Nummer nicht mehr stimmt, ist überholt
    zeichnung: int = 0
    #: Wo das Band gerade steht (kann der Messung folgen)
    band: str = tu.UNTEN
    #: Steht die App dort, wo der Schritt steht? (`vor_dem_bauen`)
    am_ort: bool = True
    #: Die Blase des gesperrten Schritts im Overlay — und der Schritt (Index), den sie zeigt
    blase: Any = None
    blase_schritt: int | None = None
    #: Die Sperre ist bestellt (oder liegt) — beim Verlassen wird sie abbestellt
    gesperrt: bool = False
    #: Schritt (Index), bei dem die Sperre nicht ging — er wird als Rahmen mit Band gezeichnet
    ohne_sperre: int | None = None
    #: Die Erweiterung antwortet nicht: für den Rest des Laufs Rahmen und Band
    sperre_aus: bool = False
    #: Oberer und unterer Rand des Körpers, zum Messen
    oben: Any = field(default_factory=lambda: _marke(oben=True))
    unten: Any = field(default_factory=lambda: _marke(oben=False))

    def sperrt(self, lage_da: bool) -> bool:
        """Wird der Schritt mit Sperre und Blase gezeichnet? Nur mit der Erweiterung."""
        return (
            self.lauf.schritt.art in (tu.KEGEL, tu.ZIEL)
            and lage_da
            and not self.sperre_aus
            and self.ohne_sperre != self.lauf.index
        )

    def ort(self) -> tu.Ort:
        return self.lauf.tutorial.ort(self.lauf.index, self.platzhalter)

    def anker_name(self) -> str:
        """Der Ankerpunkt des Schritts — Platzhalter gefüllt (``plaene.zeile.{kraftrunde}``)."""
        return tu.einsetzen(self.lauf.schritt.anker, self.platzhalter)


def app_ort(page: Any, state: AppState) -> tu.Ort:
    """Wo die App gerade ist: Route, auf ``/`` der Reiter und sein Unterreiter."""
    route = navigation.normal(page.route)
    if route != "/":
        return tu.Ort(route)
    reiter = state.reiter
    tabs = tu.TABS.get(reiter, ())
    if not tabs:
        return tu.Ort("/", reiter)
    index = getattr(state, f"{reiter}_tab", 0) or 0
    return tu.Ort("/", reiter, tabs[min(max(int(index), 0), len(tabs) - 1)])


def _ort_setzen(state: AppState, ort: tu.Ort) -> None:
    """Reiter und Unterreiter so stellen, wie der Schritt sie nennt (die Route setzt, wer ruft)."""
    if not ort.reiter:
        return
    state.reiter = ort.reiter
    if ort.tab:
        setattr(state, f"{ort.reiter}_tab", tu.TABS[ort.reiter].index(ort.tab))


def _am_ort(page: Any, state: AppState, t: Tutoriallauf) -> bool:
    hier = app_ort(page, state)
    return t.ort().passt(hier) or tu.erreicht(t.lauf.schritt.auch, hier.route, t.platzhalter)


# ---------------------------------------------------------------------------
# Start und Ende
# ---------------------------------------------------------------------------


def _laufendes(state: AppState) -> str | None:
    """Was gerade läuft („eine Messung“) — ``None``: nichts."""
    einheit = state.einheit
    return next(
        (
            name
            for name, ist in (
                ("eine Messung", state.messlauf is not None),
                ("ein Training", state.ausdauer is not None),
                ("eine Uhr", state.timer is not None),
                ("eine Einheit", einheit is not None and einheit.zustand is not Zustand.BEENDET),
                ("eine Geräteprobe", state.geraeteprobe is not None),
                ("der GPS-Test", state.gps_test is not None),
                ("ein Testlauf im Kurs", state.kurs_test is not None),
            )
            if ist
        ),
        None,
    )


def laeuft_etwas(state: AppState) -> str | None:
    """Warum ein Tutorial jetzt nicht starten darf — ``None``: es darf."""
    if state.tutorial is not None or config.datenverzeichnis_umgeleitet():
        # das zweite: eine andere Sitzung desselben Prozesses (nur am Flet-Web-Server)
        return "Es läuft schon ein Tutorial."
    if (was := _laufendes(state)) is None:
        return None
    return (
        f"Gerade läuft {was}. Das Tutorial wechselt auf Beispieldaten — erst beenden, dann starten."
    )


async def _anhalten(state: AppState) -> str | None:
    """Vor dem Ende: Was im Tutorial gestartet wurde und noch läuft, schriebe nach dem Tausch
    in die Daten der Person. Eine Verbindung ohne Aufnahme (der Simulator) wird getrennt wie
    mit „Trennen“; alles andere beendet die Person selbst — zurück kommt, was noch läuft."""
    lauf = state.messlauf
    if lauf is not None and getattr(lauf, "aufnahme", None) is None:
        try:
            await lauf.trennen()
        except Exception:
            logging.getLogger(__name__).exception("Tutorial: Verbindung nicht getrennt")
        state.messlauf = None
    return _laufendes(state)


def aufraeumen() -> None:
    """Beim Start der App: Was ein abgebrochenes Tutorial liegen ließ, wegräumen — nicht,
    solange in diesem Prozess eines läuft (Flet-Web-Server: eine zweite Sitzung)."""
    if config.datenverzeichnis_umgeleitet():
        return
    with contextlib.suppress(OSError):
        shutil.rmtree(config.tutorialverzeichnis(), ignore_errors=True)


def _sichern(state: AppState) -> None:
    """Was gerade geschrieben wird, speichern — vor jedem Tausch (wie `app.schreibende_sichern`)."""
    for schluessel, sichern in list(state.vor_dem_verlassen.items()):
        try:
            sichern()
        except Exception:
            logging.getLogger(__name__).exception("Speichern vor dem Tutorial: %s", schluessel)
    state.vor_dem_verlassen.clear()
    state.schreiben_beenden = None


async def starten(page: Any, state: AppState, tutorial: tu.Tutorial) -> str | None:
    """Wechselt auf die Beispieldaten und zeigt Schritt 1 — oder sagt, warum nicht."""
    if (grund := laeuft_etwas(state)) is not None:
        return grund
    _sichern(state)
    darstellung = state.darstellung()
    zurueck = navigation.normal(page.route)
    ordner = config.tutorialverzeichnis()
    shutil.rmtree(ordner, ignore_errors=True)
    ordner.mkdir(parents=True, exist_ok=True)
    config.datenverzeichnis_umleiten(ordner)
    demo: AppState | None = None
    try:
        demo = AppState.starten()
        platzhalter = einspielen(demo)
        demo.darstellung_setzen(darstellung)  # die App sieht aus wie eben noch
        # In den Beispieldaten kein Block „Neuigkeiten“ — er führte ins Tutorial im Tutorial
        demo.tutorials_startseite_setzen(False)
        demo.benachrichtigung_setzen("aus")
        # Jede Route der Datei muss sich mit den Beispieldaten füllen lassen
        for i in range(len(tutorial.schritte)):
            tutorial.ort(i, platzhalter)
    except Exception:
        config.datenverzeichnis_umleiten(None)
        if demo is not None:
            with contextlib.suppress(Exception):
                demo.schliessen()
        shutil.rmtree(ordner, ignore_errors=True)
        logging.getLogger(__name__).exception("Tutorial %s nicht gestartet", tutorial.id)
        return "Die Beispieldaten ließen sich nicht anlegen."
    echt = dict(state.__dict__)
    for name, wert in demo.__dict__.items():
        if name not in BEHALTEN:
            state.__dict__[name] = wert
    state.tutorial = Tutoriallauf(
        lauf=tu.Lauf(tutorial),
        echt=echt,
        demo=demo,
        ordner=ordner,
        platzhalter=platzhalter,
        zurueck=zurueck,
    )
    await zum_schritt(page, state)
    return None


async def beenden(page: Any, state: AppState, *, fertig: bool) -> None:
    """Legt den Zustand der Person zurück, löscht die Beispieldaten und geht dorthin, wo das
    Tutorial gestartet wurde. ``fertig``: bis zum letzten Schritt durchgegangen — dann kommt
    die Karte mit dem Weg durch alle Tutorials, sobald die Ansicht wieder steht."""
    t = state.tutorial
    if t is None:
        return
    await _entsperren(state, t)
    if (was := await _anhalten(state)) is not None:
        # Der Dialog liegt unter der Sperre — darum erst nach dem Entsperren; ist er zu,
        # zeichnet die App neu und die Sperre liegt wieder
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Im Tutorial läuft noch etwas"),
                content=ft.Text(
                    f"Gerade läuft {was}. Beende das zuerst — die Leiste oben zeigt, was "
                    "läuft. Danach geht es zurück zu deinen eigenen Daten."
                ),
                on_dismiss=lambda _e: state.neu_zeichnen(),
                data=LAEUFT,
            )
        )
        return
    _sichern(state)
    echt = t.echt
    for name in BEHALTEN:
        if name in state.__dict__:
            echt[name] = state.__dict__[name]
    echt["tutorial"] = None
    state.__dict__.clear()
    state.__dict__.update(echt)
    with contextlib.suppress(Exception):
        t.demo.schliessen()
    config.datenverzeichnis_umleiten(None)
    shutil.rmtree(t.ordner, ignore_errors=True)
    if fertig:
        state.tutorial_gesehen_merken(t.lauf.tutorial.id)
        state.tutorial_ende = t.lauf.tutorial.id  # `nach_dem_bauen` zeigt die Karte
    if navigation.normal(page.route) != t.zurueck:
        await page.push_route(t.zurueck)
    else:
        state.neu_zeichnen()


async def zum_schritt(page: Any, state: AppState) -> None:
    """Die App dorthin bringen, wo der aktuelle Schritt steht, und neu zeichnen."""
    t = state.tutorial
    if t is None:
        return
    ort = t.ort()
    _ort_setzen(state, ort)
    t.band = t.lauf.schritt.band
    if navigation.normal(page.route) != ort.route:
        await page.push_route(ort.route)
    else:
        state.neu_zeichnen()


async def _wechseln(page: Any, state: AppState, t: Tutoriallauf, vorher: tu.Ort) -> None:
    """Nach einem Schrittwechsel: Bleibt die Ansicht dieselbe und die Blase stehen, bekommt
    sie nur neuen Inhalt und die Sperre ein neues Loch — sonst wird neu gezeichnet."""
    if (
        t.blase is not None
        and t.ort() == vorher
        and _am_ort(page, state, t)
        and t.sperrt(state.lage is not None)
    ):
        t.zeichnung += 1
        await _sperre_zeichnen(page, state, t, t.zeichnung)
        return
    await zum_schritt(page, state)


async def weiter(page: Any, state: AppState) -> None:
    t = state.tutorial
    if t is None:
        return
    vorher = t.ort()
    if not t.lauf.weiter():
        await beenden(page, state, fertig=True)
        return
    await _wechseln(page, state, t, vorher)


async def zurueck(page: Any, state: AppState) -> None:
    t = state.tutorial
    if t is None:
        return
    vorher = t.ort()
    if t.lauf.zurueck():
        await _wechseln(page, state, t, vorher)


# ---------------------------------------------------------------------------
# Ankerpunkte
# ---------------------------------------------------------------------------


def anker(
    state: AppState,
    name: str,
    control: ft.Control,
    *,
    radius: float = 12,
    teile: Mapping[str, tu.Anteil] | None = None,
) -> ft.Control:
    """Meldet ``control`` als Ankerpunkt ``name`` an und gibt zurück, was die Ansicht einsetzt.

    ``teile`` meldet dazu Teile desselben Controls an (Name → Anteil ``(links, oben, breite,
    hoehe)``, je 0–1): die Reiter einer Leiste, die als Ganzes ein Control ist.

    Fast immer kommt ``control`` selbst zurück. Zeigt der aktuelle Schritt mit dem Rahmen
    darauf, kommt ein `Stack`, der den Rahmen darüberlegt — ohne das Layout zu verschieben
    (der Rahmen ist positioniert und nimmt keine Tipps).
    """
    punkte = {name: tu.GANZ, **(teile or {})}
    for n, stueck in punkte.items():
        state.tutorial_anker[n] = Ankerpunkt(control, stueck, radius)
    t = state.tutorial
    if t is None or not t.am_ort or t.sperrt(state.lage is not None):
        return control
    anteil = punkte.get(t.anker_name())
    if anteil is None:
        return control
    rahmen: ft.Control
    kante = ft.Container(
        border=ft.Border.all(3, RAHMENFARBE),
        border_radius=radius,
        ignore_interactions=True,
        data=RAHMEN,
    )
    if anteil == tu.GANZ:
        kante.left = kante.top = kante.right = kante.bottom = -3
        rahmen = kante
    else:
        # Ein Teil in der Breite (ein Reiter): drei Stücke teilen sich die Zeile
        links = round(anteil[0] * 1000)
        mitte = max(1, round(anteil[2] * 1000))
        rechts = max(0, 1000 - links - mitte)
        kante.expand = mitte
        rahmen = ft.Row(
            left=0,
            top=0,
            right=0,
            bottom=0,
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                *([ft.Container(expand=links, ignore_interactions=True)] if links else []),
                kante,
                *([ft.Container(expand=rechts, ignore_interactions=True)] if rechts else []),
            ],
        )
    return ft.Stack(
        clip_behavior=ft.ClipBehavior.NONE,
        # Was der Platz dem Control vorgibt (volle Breite in einer Spalte), gilt weiter
        fit=ft.StackFit.PASS_THROUGH,
        expand=getattr(control, "expand", None),
        controls=[control, rahmen],
    )


# ---------------------------------------------------------------------------
# Zeichnen
# ---------------------------------------------------------------------------


def vor_dem_bauen(page: Any, state: AppState) -> None:
    """Von `app.zeige_route`, bevor die Ansichten entstehen: Die Anker melden sich neu an;
    und ist die Person dort angekommen, wohin der Schritt sie schickt, gilt der nächste."""
    state.tutorial_anker.clear()
    t = state.tutorial
    if t is None:
        return
    s = t.lauf.schritt
    hier = app_ort(page, state)
    if not t.lauf.letzter:
        danach = t.lauf.tutorial.ort(t.lauf.index + 1, t.platzhalter)
        jetzt = t.ort()
        # Im anderen Reiter angekommen, nur sein Unterreiter steht noch vom letzten Besuch:
        # Das Ziel ist erreicht, der Unterreiter des nächsten Schritts wird gestellt
        reiter_da = (
            hier.route == "/"
            and danach.route == "/"
            and bool(danach.reiter)
            and danach.reiter == hier.reiter
            and danach.reiter != jetzt.reiter
        )
        gefuehrt = s.art == tu.ZIEL and not jetzt.passt(hier) and (danach.passt(hier) or reiter_da)
        if gefuehrt or tu.erreicht(s.weiter, hier.route, t.platzhalter):
            if gefuehrt:
                _ort_setzen(state, danach)
            t.lauf.weiter()
            t.band = t.lauf.schritt.band
    t.am_ort = _am_ort(page, state, t)


def _overlay_setzen(page: Any, state: AppState, *neu: ft.Control) -> None:
    alt = list(state.tutorial_overlay or [])
    if alt:
        page.overlay[:] = [c for c in page.overlay if all(c is not a for a in alt)]
    state.tutorial_overlay = list(neu)
    page.overlay.extend(neu)


def nach_dem_bauen(page: Any, state: AppState) -> None:
    """Von `app.zeige_route`, wenn die Ansichten stehen (vor ``page.update()``): Blase und
    Sperre bestellen oder das Band ins Overlay legen — oder alles wegnehmen, wenn kein
    Tutorial läuft."""
    t = state.tutorial
    if t is None:
        _overlay_setzen(page, state)
        if state.tutorial_ende is not None:
            fertig, state.tutorial_ende = state.tutorial_ende, None
            page.run_task(_ende_zeigen, page, state, fertig)
        return
    t.zeichnung += 1
    s = t.lauf.schritt
    lage_da = state.lage is not None
    if t.am_ort and t.sperrt(lage_da):
        # Dieselbe Blase bleibt über den Neuaufbau stehen, wenn sie diesen Schritt schon zeigt
        if t.blase is not None and t.blase_schritt == t.lauf.index:
            _overlay_setzen(page, state, t.oben, t.unten, t.blase)
        else:
            t.blase, t.blase_schritt = None, None
            _overlay_setzen(page, state, t.oben, t.unten)
        t.gesperrt = True
        page.run_task(_sperre_zeichnen, page, state, t, t.zeichnung)
        return
    t.blase, t.blase_schritt = None, None
    if t.gesperrt and lage_da:
        page.run_task(_entsperren, state, t)
    _overlay_setzen(page, state, band(page, state, t))
    punkt = state.tutorial_anker.get(t.anker_name()) if s.anker and t.am_ort else None
    if punkt is not None and lage_da and not t.sperre_aus:
        page.run_task(_band_nachziehen, page, state, t, t.zeichnung, punkt)


def nachgemeldet(page: Any, state: AppState) -> None:
    """Eine Ansicht hat ihren Inhalt erst nach dem Aufbau gefüllt (die Auswertung einer Messung
    liest ihre Datei in einem Thread): Ihre Ankerpunkte stehen erst jetzt — Sperre bzw. Band
    noch einmal legen."""
    t = state.tutorial
    if t is None or not t.am_ort:
        return
    lage_da = state.lage is not None
    t.zeichnung += 1
    if t.sperrt(lage_da):
        page.run_task(_sperre_zeichnen, page, state, t, t.zeichnung)
        return
    punkt = state.tutorial_anker.get(t.anker_name()) if t.lauf.schritt.anker else None
    if punkt is not None and lage_da and not t.sperre_aus:
        page.run_task(_band_nachziehen, page, state, t, t.zeichnung, punkt)


async def _entsperren(state: AppState, t: Tutoriallauf) -> None:
    """Die Sperre abbestellen — antwortet die Erweiterung nicht, gibt die Schicht nach drei
    Sekunden ohne Blase selbst auf."""
    t.blase, t.blase_schritt = None, None
    if not t.gesperrt or state.lage is None:
        return
    t.gesperrt = False
    try:
        await state.lage.entsperren()
    except Exception:
        logging.getLogger(__name__).exception("Tutorial: Sperre nicht abbestellt")


def _ohne_sperre(state: AppState, t: Tutoriallauf, *, ganz: bool) -> None:
    """Die Sperre geht nicht — für diesen Schritt (das Ziel ließ sich nicht messen) oder für
    den ganzen Lauf (die Erweiterung antwortet nicht): Rahmen und Band, die App bleibt
    bedienbar."""
    t.ohne_sperre = t.lauf.index
    t.sperre_aus = t.sperre_aus or ganz
    t.blase, t.blase_schritt = None, None
    state.neu_zeichnen()


async def _sperre_zeichnen(page: Any, state: AppState, t: Tutoriallauf, nummer: int) -> None:
    """Blase neben das Ziel legen und die Sperre bestellen (oder umziehen)."""

    def ueberholt() -> bool:
        return state.tutorial is not t or t.zeichnung != nummer

    if ueberholt() or state.lage is None:
        return
    s = t.lauf.schritt
    punkt: Ankerpunkt | None = state.tutorial_anker.get(t.anker_name()) if s.anker else None
    ziel = punkt.control if punkt is not None else None
    try:
        lagen = await state.lage.messen(
            [c for c in (ziel, t.oben, t.unten) if c is not None], zeigen=ziel is not None
        )
    except Exception:
        logging.getLogger(__name__).exception("Tutorial: Lage nicht gemessen")
        if not ueberholt():
            _ohne_sperre(state, t, ganz=True)
        return
    if ueberholt():
        return
    gemessen: list[Rechteck | None] = [*([None] if ziel is None else []), *lagen]
    gemessen += [None, None, None]
    oben, unten = gemessen[1], gemessen[2]
    if oben is None or unten is None:
        _ohne_sperre(state, t, ganz=False)  # das Overlay steht (noch) nicht
        return
    koerper = (oben[0], oben[1], oben[2], unten[1] - oben[1])
    lage = gemessen[0]
    if lage is not None and punkt is not None:
        lage = tu.teil(lage, punkt.anteil)
    platz_oben, platz_unten = tu.blase_lage(lage, koerper, rand=RAND_PX, unten_frei=_unten(page))
    neu = t.blase is None
    if neu:
        t.blase = ft.Container(
            left=12,
            right=12,
            bgcolor=ft.Colors.SURFACE,
            border_radius=16,  # dieselbe Rundung schneidet die Sperre aus (``blasenRadius``)
            padding=ft.Padding.only(left=16, right=12, top=12, bottom=8),
            data=BLASE,
        )
    t.blase.content = _inhalt(page, state, t, hell=True)
    t.blase.top, t.blase.bottom = platz_oben, platz_unten
    t.blase_schritt = t.lauf.index
    if neu:
        _overlay_setzen(page, state, t.oben, t.unten, t.blase)
    with contextlib.suppress(Exception):
        page.update()
    try:
        steht = await state.lage.sperren(
            ziel,
            t.blase,
            anteil=punkt.anteil if punkt is not None else tu.GANZ,
            durchlass=s.art == tu.ZIEL,
            radius=(punkt.radius if punkt is not None else 12.0) + 2,
        )
    except Exception:
        logging.getLogger(__name__).exception("Tutorial: Sperre nicht bestellt")
        if not ueberholt():
            _ohne_sperre(state, t, ganz=True)
        return
    if not steht and not ueberholt():
        _ohne_sperre(state, t, ganz=False)


async def _band_nachziehen(
    page: Any, state: AppState, t: Tutoriallauf, nummer: int, punkt: Ankerpunkt
) -> None:
    """Rahmen: Das Ziel in den Blick rollen; liegt es dort, wo das Band steht, wechselt das
    Band die Seite."""
    if state.lage is None:
        return
    try:
        (lage,) = await state.lage.messen([punkt.control], zeigen=True)
    except Exception:
        logging.getLogger(__name__).exception("Tutorial: Lage nicht gemessen")
        t.sperre_aus = True  # nicht bei jedem Aufbau wieder drei Sekunden warten
        return
    hoehe = getattr(page, "height", None)
    if lage is None or not isinstance(hoehe, int | float) or hoehe <= 0:
        return
    if state.tutorial is not t or t.zeichnung != nummer:
        return
    mitte = lage[1] + lage[3] / 2
    seite = tu.OBEN if mitte > hoehe / 2 else tu.UNTEN
    if seite != t.band:
        t.band = seite
        _overlay_setzen(page, state, band(page, state, t))
        with contextlib.suppress(Exception):
            page.update()


def _unten(page: Any) -> float:
    """Abstand von Band und Blase zum unteren Rand des Körpers — über dem runden Knopf, wenn
    die oberste Ansicht einen hat."""
    oben = page.views[-1] if getattr(page, "views", None) else None
    knopf = getattr(oben, "floating_action_button", None) is not None
    return KNOPF_PX if knopf else RAND_PX


def _farben(hell: bool) -> tuple[str, str, str]:
    """``(Schrift, Akzent, Schrift auf Akzent)`` — auf der hellen Blase oder dem dunklen Band."""
    if hell:
        return ft.Colors.ON_SURFACE, ft.Colors.PRIMARY, ft.Colors.ON_PRIMARY
    return ft.Colors.ON_INVERSE_SURFACE, ft.Colors.INVERSE_PRIMARY, ft.Colors.INVERSE_SURFACE


def _kopf(t: Tutoriallauf, *, hell: bool, ort: bool = True) -> list[ft.Control]:
    """Was über jedem Schritt steht — die Orientierung: welches Tutorial, wie weit, und wo
    in der App man gerade ist."""
    schrift, akzent, _ = _farben(hell)
    lauf = t.lauf

    def klein(text: str, **mehr: Any) -> ft.Text:
        return ft.Text(
            text, size=10, weight=ft.FontWeight.W_600, color=schrift, opacity=0.7, **mehr
        )

    teile: list[ft.Control] = [
        ft.Row(
            spacing=8,
            controls=[
                klein(
                    f"Tutorial · {lauf.tutorial.titel}".upper(),
                    expand=True,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                klein(f"{lauf.nummer} von {lauf.anzahl}"),
            ],
        ),
        ft.ProgressBar(
            value=lauf.nummer / lauf.anzahl,
            height=3,
            border_radius=2,
            color=akzent,
            bgcolor=ft.Colors.with_opacity(0.25, schrift),
        ),
    ]
    if ort and lauf.ortszeile:
        teile.append(
            ft.Row(
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.PLACE_OUTLINED, size=14, color=akzent),
                    ft.Text(
                        lauf.ortszeile,
                        size=12,
                        weight=ft.FontWeight.W_600,
                        color=schrift,
                        expand=True,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text("Beispieldaten", size=10, color=schrift, opacity=0.6),
                ],
            )
        )
    return teile


def _knoepfe(page: Any, state: AppState, t: Tutoriallauf, *, hell: bool) -> ft.Control:
    """Beenden · Zurück · Weiter — beim geführten Schritt „Für mich tippen“, nach dem Verlaufen
    nur der Rückweg."""

    def tun(aktion: Callable[..., Any], **mehr: Any) -> Callable[[], Any]:
        async def handler() -> None:
            await aktion(page, state, **mehr)

        return handler

    schrift, akzent, auf_akzent = _farben(hell)
    voll = ft.ButtonStyle(bgcolor=akzent, color=auf_akzent)
    umriss = ft.ButtonStyle(color=schrift, side=ft.BorderSide(1, schrift))
    rechts: list[ft.Control] = []
    if not t.am_ort:
        rechts.append(
            ft.FilledButton(
                "Zurück zum Schritt",
                icon=ft.Icons.UNDO,
                on_click=tun(zum_schritt),
                style=voll,
                data="tutorial_zum_schritt",
            )
        )
    else:
        if not t.lauf.erster:
            rechts.append(
                ft.OutlinedButton(
                    "Zurück", on_click=tun(zurueck), style=umriss, data="tutorial_zurueck"
                )
            )
        if t.lauf.schritt.art == tu.ZIEL:
            # Hier tippt die Person selbst — der Knopf ist nur der Ausweg
            rechts.append(
                ft.OutlinedButton(
                    "Für mich tippen", on_click=tun(weiter), style=umriss, data="tutorial_weiter"
                )
            )
        else:
            rechts.append(
                ft.FilledButton(
                    "Fertig" if t.lauf.letzter else "Weiter",
                    on_click=tun(weiter),
                    style=voll,
                    data="tutorial_weiter",
                )
            )
    return ft.Row(
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.TextButton(
                "Beenden",
                on_click=tun(beenden, fertig=False),
                style=ft.ButtonStyle(color=akzent, padding=ft.Padding.symmetric(horizontal=8)),
                data="tutorial_beenden",
            ),
            ft.Container(expand=True),
            *rechts,
        ],
    )


def _inhalt(page: Any, state: AppState, t: Tutoriallauf, *, hell: bool) -> ft.Control:
    """Kopf, Text und Knöpfe eines Schritts — oder der Rückweg, wenn die App woanders ist."""
    schrift, _, _ = _farben(hell)
    if t.am_ort:
        mitte: list[ft.Control] = [
            *_kopf(t, hell=hell),
            ft.Text(t.lauf.schritt.text, size=14, color=schrift),
        ]
    else:
        ortszeile = t.lauf.ortszeile
        mitte = [
            *_kopf(t, hell=hell, ort=False),
            ft.Text(VERLAUFEN, size=14, color=schrift),
            *(
                [
                    ft.Text(
                        f"Schritt {t.lauf.nummer} steht unter: {ortszeile}",
                        size=12,
                        weight=ft.FontWeight.W_600,
                        color=schrift,
                        data=RUECKWEG,
                    )
                ]
                if ortszeile
                else []
            ),
        ]
    return ft.Column(spacing=6, tight=True, controls=[*mitte, _knoepfe(page, state, t, hell=hell)])


def band(page: Any, state: AppState, t: Tutoriallauf) -> ft.Control:
    """Das Textband — unten über der Navigationsleiste oder oben unter der Titelleiste."""
    inhalt = ft.Container(
        bgcolor=ft.Colors.INVERSE_SURFACE,
        border_radius=16,
        padding=ft.Padding.only(left=16, right=12, top=12, bottom=8),
        shadow=ft.BoxShadow(blur_radius=12, color="#55000000", offset=ft.Offset(0, 3)),
        data=BAND,
        content=_inhalt(page, state, t, hell=False),
    )
    # Der Körper endet an Titel- und Navigationsleiste; fehlt eine, hält die SafeArea die
    # Systemleisten frei (wie `components/marken_leiste`)
    oben = page.views[-1] if getattr(page, "views", None) else None
    if t.band == tu.OBEN and t.am_ort:
        return ft.SafeArea(
            left=RAND_PX,
            right=RAND_PX,
            top=RAND_PX,
            avoid_intrusions_top=getattr(oben, "appbar", None) is None,
            avoid_intrusions_bottom=False,
            content=inhalt,
        )
    return ft.SafeArea(
        left=RAND_PX,
        right=RAND_PX,
        bottom=_unten(page),
        avoid_intrusions_top=False,
        avoid_intrusions_bottom=getattr(oben, "navigation_bar", None) is None,
        content=inhalt,
    )


# ---------------------------------------------------------------------------
# Am Ende: der Weg durch alle Tutorials
# ---------------------------------------------------------------------------


async def _ende_zeigen(page: Any, state: AppState, fertig: str) -> None:
    """Die Karte nach dem letzten Schritt — erst, wenn die Ansicht der Person wieder steht,
    und nie über einem anderen Dialog."""
    await asyncio.sleep(DIALOG_S)
    if state.tutorial is not None or dialog_offen(page):
        return
    try:
        tutorials = tu.laden()
    except ValueError:
        logging.getLogger(__name__).exception("Tutorials nicht gelesen")
        return
    page.show_dialog(ende_karte(page, state, tutorials, fertig))


def weg_zeilen(
    tutorials: list[tu.Tutorial], gesehen: set[str], dran: tu.Tutorial | None
) -> list[ft.Control]:
    """Der Weg durch alle Tutorials: Nummer oder Haken, Titel, Dauer — „als Nächstes“ am
    ersten offenen. Für die Karte am Ende und die Seite „Tutorials“."""
    zeilen: list[ft.Control] = []
    for nr, tutorial in enumerate(tutorials, start=1):
        durch = tutorial.id in gesehen
        ist_dran = dran is not None and tutorial.id == dran.id
        marke: ft.Control
        if durch:
            marke = ft.Icon(ft.Icons.CHECK_CIRCLE, size=22, color=ft.Colors.PRIMARY)
        else:
            marke = ft.Container(
                width=22,
                height=22,
                border_radius=11,
                alignment=ft.Alignment.CENTER,
                bgcolor=ft.Colors.PRIMARY if ist_dran else None,
                border=None if ist_dran else ft.Border.all(1.5, ft.Colors.OUTLINE),
                content=ft.Text(
                    str(nr),
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.ON_PRIMARY if ist_dran else ft.Colors.ON_SURFACE_VARIANT,
                ),
            )
        angabe = "durchgegangen" if durch else f"etwa {tutorial.minuten} min"
        if ist_dran:
            angabe = f"als Nächstes · {angabe}"
        zeilen.append(
            ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    marke,
                    ft.Text(
                        tutorial.titel,
                        size=14,
                        weight=ft.FontWeight.W_600 if ist_dran else None,
                        opacity=0.6 if durch else 1,
                        expand=True,
                    ),
                    ft.Text(
                        angabe,
                        size=11,
                        opacity=0.7,
                        color=ft.Colors.PRIMARY if ist_dran else None,
                    ),
                ],
            )
        )
    return zeilen


def ende_karte(
    page: Any, state: AppState, tutorials: list[tu.Tutorial], fertig: str
) -> ft.AlertDialog:
    """„Geschafft“ mit dem Weg durch alle Tutorials — „Weiter mit …“ startet das nächste."""
    gesehen = state.tutorials_gesehen()
    dran = tu.naechstes(tutorials, gesehen, fertig)
    titel = next((t.titel for t in tutorials if t.id == fertig), "Tutorial")
    nachher = Nachher()  # das nächste startet erst, wenn die Karte zu ist

    async def naechstes_starten() -> None:
        if dran is None:
            return
        grund = await starten(page, state, dran)
        if grund is not None:
            page.show_dialog(meldung(grund))

    def spaeter() -> None:
        schliessen(karte)

    def weitermachen() -> None:
        nachher.danach(naechstes_starten)
        schliessen(karte)

    if dran is None:
        text = "Du bist wieder bei deinen eigenen Daten. Das waren alle Tutorials."
    else:
        text = (
            "Du bist wieder bei deinen eigenen Daten. So geht es weiter, wenn du magst — du "
            "findest alle Tutorials auch in den Einstellungen ganz oben."
        )
    knoepfe: list[ft.Control] = [ft.TextButton("Später" if dran else "Schließen", on_click=spaeter)]
    if dran is not None:
        nummer = tutorials.index(dran) + 1
        knoepfe.append(
            ft.FilledButton(
                f"Weiter mit {nummer}", on_click=weitermachen, data="tutorial_naechstes"
            )
        )
    karte = ft.AlertDialog(
        modal=True,
        title=ft.Text(f"{titel}: geschafft"),
        content=ft.Column(
            tight=True,  # ohne ``scroll``: eine scrollbare Spalte füllte den ganzen Dialog
            spacing=12,
            controls=[ft.Text(text, size=13), *weg_zeilen(tutorials, gesehen, dran)],
        ),
        actions=knoepfe,
        on_dismiss=nachher.bei_schliessen,
        data=ENDE,
    )
    return karte


__all__ = [
    "BAND",
    "BEHALTEN",
    "BLASE",
    "ENDE",
    "LAEUFT",
    "RAHMEN",
    "RUECKWEG",
    "Ankerpunkt",
    "Tutoriallauf",
    "anker",
    "app_ort",
    "aufraeumen",
    "band",
    "beenden",
    "ende_karte",
    "laeuft_etwas",
    "nach_dem_bauen",
    "nachgemeldet",
    "starten",
    "vor_dem_bauen",
    "weg_zeilen",
    "weiter",
    "zum_schritt",
    "zurueck",
]

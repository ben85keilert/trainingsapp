"""Tutorials spielen: Beispieldaten, Ankerpunkte, Rahmen, Textband, Lichtkegel.

Vertrag: `docs/plan_tutorials.md` §3–§6 (Ben, 21.12.2026). Was ein Tutorial sagt, steht in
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
Schritt zeigen darf: ``anker(state, "heute.kopf", control)``. Ohne Tutorial kostet das einen
Eintrag im Wörterbuch; die Namen prüft `tests/test_ui_tutorial.py` gegen die Dateien.

**Zwei Zeichnungen** (`nach_dem_bauen`):

- *Rahmen und Textband* — reines Flet: `anker` legt den Rahmen als `Stack` über das Control,
  das Band liegt in ``page.overlay``. Die App bleibt bedienbar. ``page.overlay`` liegt im
  **Körper** der obersten Ansicht (Flet 1.0.5, ``view.dart``), also unter Titelleiste,
  Navigationsleiste und rundem Knopf: Das Band hält darum Abstand zum runden Knopf — auch zu
  dem Platz, an den ihn eine Meldung unten kurz hochschiebt (`KNOPF_PX`).
- *Lichtkegel und Blase* — ein **Dialog über den ganzen Bildschirm** (durchsichtig, modal):
  Nur er liegt über der Titel- und der Navigationsleiste. Darin die Abdunklung mit Loch um das
  Ziel und die Blase. Dafür braucht es die Lage des Ziels; Flet meldet sie nicht, die
  Erweiterung `flet_lage` misst sie (`AppState.lage`, nur in der gebauten App und der gebauten
  Web-Fassung). Fehlt sie oder antwortet sie nicht, wird aus dem Lichtkegel der Rahmen bzw.
  das Band allein. Solange der Dialog offen ist, baut die App nichts neu
  (`components/dialoge.py`) — vor jedem Schrittwechsel, der neu zeichnet, geht er darum erst
  zu; wechselt nur das Ziel auf derselben Ansicht, bleibt er offen und bekommt ein neues Loch.

Die Schritte selbst bauen nichts um: Ein Schrittwechsel zeichnet die Ansicht neu
(`AppState.neu_zeichnen`), die Anker melden sich dabei neu an.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import flet as ft
import flet.canvas as cv

from trainingsapp import config
from trainingsapp.core import tutorial as tu
from trainingsapp.core.einheit import Zustand
from trainingsapp.ui import navigation
from trainingsapp.ui.components.dialoge import schliessen
from trainingsapp.ui.state import AppState
from trainingsapp.ui.tutorial_daten import einspielen

#: Farbe des Rahmens — auf jedem Farbprofil sichtbar
RAHMENFARBE = "#e8710a"
#: Abdunklung um den Lichtkegel
SCHLEIER = "#c2061411"
#: Woran Tests das Overlay und seine Teile erkennen (``data``)
BAND = "tutorial_band"
KEGEL = "tutorial_kegel"
LOCH = "tutorial_loch"
RAHMEN = "tutorial_rahmen"
#: So weit steht das Band über dem unteren Rand, wenn die Ansicht einen runden Knopf hat (px):
#: Der Knopf (56 + 16 Rand) wandert über eine Meldung unten (rund 50) — das Band bleibt frei
KNOPF_PX = 128.0
#: Rundung der Ecken des Lochs (px)
LOCH_RADIUS = 14.0
#: Abstand des Bands zum Rand des Körpers (px)
RAND_PX = 8.0
#: So lange braucht Flutter, bis ein Dialog steht bzw. weg ist (s)
DIALOG_S = 0.3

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
)

Rechteck = tu.Rechteck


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
    #: Der offene Dialog des Lichtkegels und die Fläche darin, die Loch und Blase trägt
    dialog: Any = None
    flaeche: Any = None
    #: Wir schließen den Dialog gerade selbst (sonst war es die Zurück-Taste)
    schliesst: bool = False
    #: Schritt (Index), bei dem der Lichtkegel nicht ging oder weggedrückt wurde — er wird
    #: als Rahmen mit Band gezeichnet
    ohne_kegel: int | None = None

    def zeichnet(self, lage_da: bool) -> str:
        """Wie der Schritt jetzt gezeichnet wird — der Lichtkegel nur mit der Erweiterung."""
        s = self.lauf.schritt
        kegel = s.art == tu.KEGEL and lage_da and self.ohne_kegel != self.lauf.index
        return tu.KEGEL if kegel else tu.RAHMEN

    def ort(self) -> tuple[str, str]:
        return self.lauf.tutorial.ort(self.lauf.index, self.platzhalter)


# ---------------------------------------------------------------------------
# Start und Ende
# ---------------------------------------------------------------------------


def laeuft_etwas(state: AppState) -> str | None:
    """Warum ein Tutorial jetzt nicht starten darf — ``None``: es darf."""
    if state.tutorial is not None or config.datenverzeichnis_umgeleitet():
        # das zweite: eine andere Sitzung desselben Prozesses (nur am Flet-Web-Server)
        return "Es läuft schon ein Tutorial."
    einheit = state.einheit
    laufend = [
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
    ]
    if not laufend:
        return None
    return (
        f"Gerade läuft {laufend[0]}. Das Tutorial wechselt auf Beispieldaten — erst beenden, "
        "dann starten."
    )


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
    Tutorial gestartet wurde. ``fertig``: bis zum letzten Schritt durchgegangen."""
    t = state.tutorial
    if t is None:
        return
    await _dialog_schliessen(t)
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
    if navigation.normal(page.route) != t.zurueck:
        await page.push_route(t.zurueck)
    else:
        state.neu_zeichnen()


async def zum_schritt(page: Any, state: AppState) -> None:
    """Die App dorthin bringen, wo der aktuelle Schritt steht, und neu zeichnen."""
    t = state.tutorial
    if t is None:
        return
    await _dialog_schliessen(t)
    route, reiter = t.ort()
    if reiter:
        state.reiter = reiter
    t.band = t.lauf.schritt.band
    if navigation.normal(page.route) != route:
        await page.push_route(route)
    else:
        state.neu_zeichnen()


async def _wechseln(page: Any, state: AppState, t: Tutoriallauf, vorher: tuple[str, str]) -> None:
    """Nach einem Schrittwechsel: Bleibt die Ansicht dieselbe und der Lichtkegel offen,
    wandert nur das Loch — sonst wird neu gezeichnet."""
    if (
        t.dialog is not None
        and t.ort() == vorher
        and t.zeichnet(state.lage is not None) == tu.KEGEL
    ):
        t.zeichnung += 1
        await _kegel_fuellen(page, state, t, t.zeichnung)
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


def anker(state: AppState, name: str, control: ft.Control, *, radius: float = 12) -> ft.Control:
    """Meldet ``control`` als Ankerpunkt ``name`` an und gibt zurück, was die Ansicht einsetzt.

    Fast immer ``control`` selbst. Zeigt der aktuelle Schritt mit dem Rahmen darauf, kommt ein
    `Stack` zurück, der den Rahmen darüberlegt — ohne das Layout zu verschieben (der Rahmen ist
    positioniert und nimmt keine Tipps).
    """
    state.tutorial_anker[name] = control
    t = state.tutorial
    if t is None or t.lauf.schritt.anker != name or t.zeichnet(state.lage is not None) != tu.RAHMEN:
        return control
    rahmen = ft.Container(
        left=-3,
        top=-3,
        right=-3,
        bottom=-3,
        border=ft.Border.all(3, RAHMENFARBE),
        border_radius=radius,
        ignore_interactions=True,
        data=RAHMEN,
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
    route = navigation.normal(page.route)
    if tu.erreicht(t.lauf.schritt.weiter, route, t.platzhalter) and t.lauf.weiter():
        t.band = t.lauf.schritt.band


def _overlay_setzen(page: Any, state: AppState, neu: ft.Control | None) -> None:
    alt = state.tutorial_overlay
    if alt is not None:
        page.overlay[:] = [c for c in page.overlay if c is not alt]
    state.tutorial_overlay = neu
    if neu is not None:
        page.overlay.append(neu)


def nach_dem_bauen(page: Any, state: AppState) -> None:
    """Von `app.zeige_route`, wenn die Ansichten stehen (vor ``page.update()``): das Band ins
    Overlay oder den Lichtkegel öffnen — oder alles wegnehmen, wenn kein Tutorial läuft."""
    t = state.tutorial
    if t is None:
        _overlay_setzen(page, state, None)
        return
    t.zeichnung += 1
    s = t.lauf.schritt
    route, reiter = t.ort()
    am_ort = navigation.normal(page.route) == route and (not reiter or state.reiter == reiter)
    if t.zeichnet(state.lage is not None) == tu.KEGEL and am_ort:
        _overlay_setzen(page, state, None)
        page.run_task(_kegel_oeffnen, page, state, t, t.zeichnung)
        return
    _overlay_setzen(page, state, band(page, state, t))
    ziel = state.tutorial_anker.get(s.anker) if s.anker and am_ort else None
    if ziel is not None and state.lage is not None:
        page.run_task(_band_nachziehen, page, state, t, t.zeichnung, ziel)


async def _messen(
    state: AppState, ziel: ft.Control | None, flaeche: ft.Control | None
) -> tuple[Rechteck | None, Rechteck | None]:
    """Lage des Ziels und der Fläche des Lichtkegels — ``None``, wo nichts zu messen war."""
    controls = [c for c in (ziel, flaeche) if c is not None]
    if state.lage is None or not controls:
        return None, None
    try:
        lagen = await state.lage.messen(controls, zeigen=ziel is not None)
    except Exception:
        logging.getLogger(__name__).exception("Tutorial: Lage nicht gemessen")
        return None, None
    lagen = [*lagen, None, None]
    if ziel is None:
        return None, lagen[0]
    return lagen[0], (lagen[1] if flaeche is not None else None)


async def _dialog_schliessen(t: Tutoriallauf) -> None:
    """Den Lichtkegel schließen und warten, bis Flutter ihn weggenommen hat — erst dann darf
    die App neu zeichnen (`components/dialoge.py`)."""
    dialog, t.dialog, t.flaeche = t.dialog, None, None
    if dialog is None:
        return
    t.schliesst = True
    try:
        schliessen(dialog)
        await asyncio.sleep(DIALOG_S)
    finally:
        t.schliesst = False


async def _ohne_kegel(page: Any, state: AppState, t: Tutoriallauf) -> None:
    """Der Lichtkegel geht für diesen Schritt nicht (keine Antwort der Erweiterung, oder die
    Person hat ihn mit der Zurück-Taste weggedrückt): Rahmen und Band, die App bleibt bedienbar."""
    await _dialog_schliessen(t)
    t.ohne_kegel = t.lauf.index
    state.neu_zeichnen()


async def _kegel_oeffnen(page: Any, state: AppState, t: Tutoriallauf, nummer: int) -> None:
    if state.tutorial is not t or t.zeichnung != nummer:
        return
    if t.dialog is None:
        breite, hoehe = getattr(page, "width", None), getattr(page, "height", None)
        flaeche = ft.Container(
            width=breite if isinstance(breite, int | float) and breite > 0 else 4000,
            height=hoehe if isinstance(hoehe, int | float) and hoehe > 0 else 4000,
            bgcolor=SCHLEIER,  # bis die Lage gemessen ist: alles abgedunkelt
            data=KEGEL,
        )

        async def weggedrueckt(_e: object = None) -> None:
            if state.tutorial is t and t.dialog is dialog and not t.schliesst:
                t.dialog, t.flaeche = None, None
                await asyncio.sleep(DIALOG_S)
                await _ohne_kegel(page, state, t)

        dialog = ft.AlertDialog(
            modal=True,
            bgcolor=ft.Colors.TRANSPARENT,
            barrier_color=ft.Colors.TRANSPARENT,
            shadow_color=ft.Colors.TRANSPARENT,
            elevation=0,
            inset_padding=0,
            content_padding=0,
            shape=ft.RoundedRectangleBorder(radius=0),
            content=flaeche,
            on_dismiss=weggedrueckt,
        )
        t.dialog, t.flaeche = dialog, flaeche
        page.show_dialog(dialog)
        await asyncio.sleep(DIALOG_S)  # erst wenn er steht, lässt sich seine Fläche messen
    await _kegel_fuellen(page, state, t, nummer)


async def _kegel_fuellen(page: Any, state: AppState, t: Tutoriallauf, nummer: int) -> None:
    """Loch und Blase für den aktuellen Schritt in den offenen Dialog."""
    s = t.lauf.schritt
    ziel = state.tutorial_anker.get(s.anker) if s.anker else None
    lage, raum = await _messen(state, ziel, t.flaeche)
    if raum is None and state.tutorial is t and t.zeichnung == nummer:
        await asyncio.sleep(DIALOG_S)  # der Dialog stand noch nicht: ein zweiter Versuch
        lage, raum = await _messen(state, ziel, t.flaeche)
    if state.tutorial is not t or t.zeichnung != nummer or t.flaeche is None:
        return  # inzwischen neu gezeichnet
    if raum is None:
        await _ohne_kegel(page, state, t)
        return
    t.flaeche.bgcolor = None
    t.flaeche.content = kegel(page, state, t, lage, raum)
    with contextlib.suppress(Exception):
        t.flaeche.update()


async def _band_nachziehen(
    page: Any, state: AppState, t: Tutoriallauf, nummer: int, ziel: Any
) -> None:
    """Rahmen: Das Ziel in den Blick rollen; liegt es dort, wo das Band steht, wechselt das
    Band die Seite."""
    lage, _ = await _messen(state, ziel, None)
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
    """Abstand des Bands zum unteren Rand des Körpers — über dem runden Knopf, wenn die
    oberste Ansicht einen hat."""
    oben = page.views[-1] if getattr(page, "views", None) else None
    knopf = getattr(oben, "floating_action_button", None) is not None
    return KNOPF_PX if knopf else RAND_PX


def _knoepfe(page: Any, state: AppState, t: Tutoriallauf, *, hell: bool) -> ft.Control:
    """Beenden · Zurück · Weiter — ``hell``: auf der hellen Blase, sonst auf dem dunklen Band."""

    def tun(aktion: Callable[..., Any], **mehr: Any) -> Callable[[], Any]:
        async def handler() -> None:
            await aktion(page, state, **mehr)

        return handler

    akzent = ft.Colors.PRIMARY if hell else ft.Colors.INVERSE_PRIMARY
    auf_akzent = ft.Colors.ON_PRIMARY if hell else ft.Colors.INVERSE_SURFACE
    schrift = ft.Colors.ON_SURFACE if hell else ft.Colors.ON_INVERSE_SURFACE
    rechts: list[ft.Control] = []
    if not t.lauf.erster:
        rechts.append(
            ft.OutlinedButton(
                "Zurück",
                on_click=tun(zurueck),
                style=ft.ButtonStyle(color=schrift, side=ft.BorderSide(1, schrift)),
                data="tutorial_zurueck",
            )
        )
    rechts.append(
        ft.FilledButton(
            "Fertig" if t.lauf.letzter else "Weiter",
            on_click=tun(weiter),
            style=ft.ButtonStyle(bgcolor=akzent, color=auf_akzent),
            data="tutorial_weiter",
        )
    )
    return ft.Row(
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.TextButton(
                "Beenden",
                on_click=tun(beenden, fertig=False),
                style=ft.ButtonStyle(color=akzent),
                data="tutorial_beenden",
            ),
            ft.Container(expand=True),
            *rechts,
        ],
    )


def _text(t: Tutoriallauf, *, hell: bool) -> list[ft.Control]:
    schrift = ft.Colors.ON_SURFACE if hell else ft.Colors.ON_INVERSE_SURFACE
    return [
        ft.Text(
            t.lauf.kopf().upper(), size=10, weight=ft.FontWeight.W_600, color=schrift, opacity=0.7
        ),
        ft.Text(t.lauf.schritt.text, size=14, color=schrift),
    ]


def band(page: Any, state: AppState, t: Tutoriallauf) -> ft.Control:
    """Das Textband — unten über der Navigationsleiste oder oben unter der Titelleiste."""
    inhalt = ft.Container(
        bgcolor=ft.Colors.INVERSE_SURFACE,
        border_radius=16,
        padding=ft.Padding.only(left=16, right=12, top=12, bottom=8),
        shadow=ft.BoxShadow(blur_radius=12, color="#55000000", offset=ft.Offset(0, 3)),
        data=BAND,
        content=ft.Column(
            spacing=6,
            tight=True,
            controls=[*_text(t, hell=False), _knoepfe(page, state, t, hell=False)],
        ),
    )
    # Der Körper endet an Titel- und Navigationsleiste; fehlt eine, hält die SafeArea die
    # Systemleisten frei (wie `components/marken_leiste`)
    oben = page.views[-1] if getattr(page, "views", None) else None
    if t.band == tu.OBEN:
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


def _schleier(breite: float, hoehe: float, loch: Rechteck | None) -> ft.Control:
    """Die Abdunklung als eine Fläche mit ausgespartem Loch (runde Ecken): außen im
    Uhrzeigersinn, das Loch dagegen — so bleibt es beim Füllen frei. Die Fläche reicht über
    den Rand hinaus: Lässt der Dialog die Systemleisten frei, sind auch sie abgedunkelt.

    (Ein Schatten mit ``BlurStyle.OUTER`` um das Loch ginge kürzer, zeichnet im Browser aber
    je nach Unschärfe alles oder nichts.)
    """
    ueber = 400.0
    elemente: list[cv.Path.PathElement] = [
        cv.Path.MoveTo(-ueber, -ueber),
        cv.Path.LineTo(breite + ueber, -ueber),
        cv.Path.LineTo(breite + ueber, hoehe + ueber),
        cv.Path.LineTo(-ueber, hoehe + ueber),
        cv.Path.Close(),
    ]
    if loch is not None:
        x, y, b, h = loch
        r = min(LOCH_RADIUS, b / 2, h / 2)
        elemente += [
            cv.Path.MoveTo(x + r, y),
            cv.Path.QuadraticTo(x, y, x, y + r),
            cv.Path.LineTo(x, y + h - r),
            cv.Path.QuadraticTo(x, y + h, x + r, y + h),
            cv.Path.LineTo(x + b - r, y + h),
            cv.Path.QuadraticTo(x + b, y + h, x + b, y + h - r),
            cv.Path.LineTo(x + b, y + r),
            cv.Path.QuadraticTo(x + b, y, x + b - r, y),
            cv.Path.Close(),
        ]
    return cv.Canvas(
        left=0,
        top=0,
        width=breite,
        height=hoehe,
        shapes=[cv.Path(elemente, paint=ft.Paint(color=SCHLEIER, style=ft.PaintingStyle.FILL))],
        data=LOCH,
    )


def kegel(
    page: Any, state: AppState, t: Tutoriallauf, lage: Rechteck | None, raum: Rechteck
) -> ft.Control:
    """Abdunklung mit Loch um das Ziel, darunter oder darüber die Blase mit Spitze."""
    loch, darunter, spitze_x = tu.kegel_lage(lage, raum)
    hoehe = raum[3]
    teile: list[ft.Control] = []
    blase = ft.Container(
        bgcolor=ft.Colors.SURFACE,
        border_radius=16,
        padding=ft.Padding.only(left=16, right=12, top=12, bottom=8),
        left=12,
        right=12,
        data=BAND,
        content=ft.Column(
            spacing=6,
            tight=True,
            controls=[*_text(t, hell=True), _knoepfe(page, state, t, hell=True)],
        ),
    )
    teile.append(_schleier(raum[2], hoehe, loch))
    if loch is None:
        blase.top = hoehe * 0.3
    else:
        _x, y, _b, h = loch
        abstand = 14.0
        spitze = ft.Container(
            width=16,
            height=16,
            left=spitze_x - 8,
            bgcolor=ft.Colors.SURFACE,
            rotate=ft.Rotate(0.7853981633974483),
        )
        if darunter:
            blase.top = y + h + abstand
            spitze.top = y + h + abstand - 7
        else:
            blase.bottom = hoehe - y + abstand
            spitze.bottom = hoehe - y + abstand - 7
        teile.append(spitze)
    teile.append(blase)
    return ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE, controls=teile)


__all__ = [
    "BAND",
    "BEHALTEN",
    "KEGEL",
    "LOCH",
    "RAHMEN",
    "Tutoriallauf",
    "anker",
    "aufraeumen",
    "band",
    "beenden",
    "kegel",
    "laeuft_etwas",
    "nach_dem_bauen",
    "starten",
    "vor_dem_bauen",
    "weiter",
    "zum_schritt",
    "zurueck",
]

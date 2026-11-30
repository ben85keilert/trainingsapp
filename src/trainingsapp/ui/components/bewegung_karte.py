"""Die Karte „Bewegung“ im Reiter Uhr von „Übung bearbeiten“ und ihr Blatt (Ben, 30.11.2026,
P236, `docs/plan_bewegung_uhr.md` §2.3/§2.4; Skizzen S1–S4).

Ben: „Es wäre gut, wenn man die Animation/Bildfolge … in der Übung selbst einstellen könnte, dass
das transparent von außen nachvollziehbar ist, wie und woher das Bild kommt.“ Die Karte zeigt
**alles, was der Fokus als Bewegung spielt**: je Bewegung eine Zeile mit kleinem Bild, Titel,
**Herkunft** (aus dem Paket, Datei der Übung, eigenes Bild, mitgeliefert zur Sensor-Vorlage) und
**Laufart** (`core.bewegungsbild.laufart_text`); die Vorgabe ist markiert. Ein Tipp öffnet das
Blatt: Vorschau im Takt der Übung, die Vorgabe wählen oder „Keine Bewegung“, am eigenen Bild die
Laufart (hin und zurück · Umlauf mit Wendepunkt), eine Bilddatei aus dem Material als Bewegung
nehmen oder eine Bewegung zurück ins Material geben, „Eigenes Bild …“ (die Ablage
``Medien/Bewegung/``, `components.bewegungsbild.bewegungsbild_blatt`).

Im Datenmodell bleibt jede Bewegung ein Medium (``rolle = "bewegung"`` bzw. das eigene Bild mit
``source = local``); die Vorgabe steht in `Exercise.bewegung` (Migration 075). Die Karte hält
keine eigenen Werte: Sie liest und schreibt `BewegungStand` und die Paketdateien des Formulars
über die Funktionen, die es ihr gibt.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import flet as ft

from trainingsapp.core.bewegungsbild import (
    EINGEBAUT,
    KEINE,
    der_uebung,
    laufart_text,
    wendebild,
)
from trainingsapp.core.models import (
    BEWEGUNG,
    LAUF_KREIS,
    SYMBOL,
    Media,
    MediaKind,
    MediaSource,
)
from trainingsapp.core.takt import Takt, TaktLauf
from trainingsapp.ui.components.bewegungsbild import (
    ASSETS,
    Bildfolge,
    Folge,
    bilder_der_datei,
    medium_datei,
)
from trainingsapp.ui.components.bildquelle import bildquelle
from trainingsapp.ui.components.blatt import blatt_spalte
from trainingsapp.ui.components.dialoge import schliessen
from trainingsapp.ui.components.hilfe import hilfe_knopf

#: Kantenlänge der kleinen Bilder in der Karte und der Vorschau im Blatt
KLEIN = 40
VORSCHAU = 150
#: So oft zieht die Vorschau nach (s)
VORSCHAU_S = 0.1


@dataclass(slots=True)
class BewegungStand:
    """Was das Formular über die Bewegungen hält: das eigene Bild (Pfad in der Ablage) mit
    seiner Laufart und die Vorgabe (`Exercise.bewegung`)."""

    bild: str | None = None
    lauf: str = ""
    wende: int = 0
    vorgabe: str = ""


@dataclass(slots=True)
class Eintrag:
    """Eine Bewegung, wie die Karte sie zeigt."""

    #: Adresse des Mediums (das eigene Bild: sein Pfad in der Ablage); leer = mitgeliefert
    uri: str
    titel: str
    herkunft: str
    datei: Path | None
    bilder: int
    lauf: str = ""
    wende: int = 0
    eigen: bool = False
    paket: bool = False

    @property
    def ist_gif(self) -> bool:
        return self.datei is not None and self.datei.suffix.lower() == ".gif"

    def laufart(self) -> str:
        if self.datei is None:
            return "Datei fehlt auf diesem Gerät"
        if self.ist_gif:
            return "Schleife (GIF), eigenes Tempo"
        return laufart_text(self.bilder, self.lauf, self.wende)

    def zeile(self) -> str:
        return f"{self.herkunft} · {self.laufart()}"


def kleines_bild(eintrag: Eintrag, kante: float = KLEIN) -> ft.Control:
    """Das erste Bild einer Bildfolge (bzw. das Bild, das GIF) als Kachel."""
    if eintrag.datei is None:
        return ft.Container(
            width=kante,
            height=kante,
            border_radius=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.BROKEN_IMAGE_OUTLINED, size=18, opacity=0.6),
        )
    if eintrag.bilder >= 2:
        return Bildfolge(
            str(eintrag.datei),
            eintrag.bilder,
            hoehe=kante,
            lauf=eintrag.lauf,
            wende=eintrag.wende,
        ).control
    return ft.Container(
        width=kante,
        height=kante,
        border_radius=8,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Image(src=bildquelle(str(eintrag.datei)), width=kante, height=kante),
    )


class BewegungKarte:
    """Die Karte im Reiter Uhr. ``medien()``: die Paketdateien des Formulars, wie sie gerade
    stehen (mit ihrer Rolle); ``rolle_setzen(uri, rolle)``: eine davon wird Bewegung bzw.
    wieder Erklärung im Material; ``takt()``: der Takt der Übung, wie er gerade eingestellt ist;
    ``eigenes_waehlen()``: die Ablage der eigenen Bilder öffnen; ``vorlage()``: die
    Sensor-Vorlage (für die mitgelieferte Folge); ``paket_name``: woher die Übung kommt (leer =
    eigene Übung); ``geaendert()``: nach jeder Änderung."""

    def __init__(
        self,
        page: Any,
        state: Any,
        stand: BewegungStand,
        *,
        medien: Callable[[], list[Media]],
        rolle_setzen: Callable[[str, str], None],
        takt: Callable[[], Takt | None],
        eigenes_waehlen: Callable[[], Any],
        vorlage: Callable[[], str] = lambda: "",
        paket_name: str = "",
        geaendert: Callable[[], None] = lambda: None,
    ) -> None:
        self.page, self.state, self.stand = page, state, stand
        self.medien, self.rolle_setzen, self.takt = medien, rolle_setzen, takt
        self.eigenes_waehlen, self.vorlage = eigenes_waehlen, vorlage
        self.paket_name, self.geaendert = paket_name, geaendert
        self.inhalt = ft.Column(spacing=8, tight=True)
        self.control = ft.Container(
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            border_radius=14,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            ink=True,
            on_click=lambda _e=None: self.blatt_oeffnen(),
            tooltip="Bewegung wählen",
            data="bewegung_karte",
            content=self.inhalt,
        )
        # Gezeichnet wird mit `zeichnen`, sobald der Aufrufer Takt und Vorlage bereit hat

    # -- Was es gibt -------------------------------------------------------------------------

    def _medien_der_uebung(self) -> list[Media]:
        """Die Bewegungen des Formulars als Medien: das eigene Bild, dann die Paketdateien."""
        eigen: list[Media] = []
        if self.stand.bild:
            eigen = [
                Media(
                    kind=MediaKind.IMAGE,
                    source=MediaSource.LOCAL,
                    uri=self.stand.bild,
                    title="Eigenes Bild",
                    lauf=self.stand.lauf,
                    wende=self.stand.wende,
                )
            ]
        return [*eigen, *self.medien()]

    def _eintrag(self, m: Media) -> Eintrag:
        eigen = m.source == MediaSource.LOCAL
        datei = medium_datei(self.state, m)
        if eigen:
            herkunft = "Eigenes Bild, nur auf diesem Gerät"
        elif self.paket_name:
            herkunft = f"Paket {self.paket_name}"
        else:
            herkunft = "Datei der Übung"
        return Eintrag(
            uri=m.uri,
            titel=m.title or ("Eigenes Bild" if eigen else "Bewegung"),
            herkunft=herkunft,
            datei=datei,
            bilder=bilder_der_datei(datei) if datei is not None else 1,
            lauf=m.lauf,
            wende=m.wende,
            eigen=eigen,
            paket=not eigen,
        )

    def eintraege(self, *, ohne_keine: bool = False) -> list[Eintrag]:
        """Die Bewegungen der Übung in der Reihenfolge des Fokus (die Vorgabe vorn) — ohne
        welche die mitgelieferte Folge zur Sensor-Vorlage, wenn es eine gibt. ``ohne_keine``:
        auch bei „Keine Bewegung“ alle, die es gibt (für die Wahl im Blatt)."""
        vorgabe = self.stand.vorgabe
        if ohne_keine and vorgabe == KEINE:
            vorgabe = ""
        alle = [self._eintrag(m) for m in der_uebung(self._medien_der_uebung(), vorgabe)]
        if alle or vorgabe == KEINE:
            return alle
        datei = EINGEBAUT.get(self.vorlage())
        if datei is None or not (ASSETS / datei).is_file():
            return []
        pfad = ASSETS / datei
        return [
            Eintrag(
                uri="",
                titel="Kniebeuge" if self.vorlage() == "kniebeuge" else "Bewegung",
                herkunft=f"Mitgeliefert zur Vorlage {self.vorlage().capitalize()}",
                datei=pfad,
                bilder=bilder_der_datei(pfad),
            )
        ]

    def vorgabe_folge(self) -> Folge | None:
        """Die Vorgabe als Bildfolge (für die Vorschau im Takt-Blatt) — ``None``, wenn sie
        keine ist (GIF, Standbild, fehlt) oder es keine gibt."""
        eintraege = self.eintraege()
        if not eintraege or eintraege[0].datei is None or eintraege[0].bilder < 2:
            return None
        e = eintraege[0]
        return Folge(str(e.datei), e.lauf, e.wende)

    def takt_text(self) -> str:
        """Wie die Bewegung läuft — die Zeile unter „Bewegung“ in der Karte."""
        t = self.takt()
        if t is None or t.leer:
            return "Ohne Takt: 1,5 s je Weg"
        return f"Im Takt „{t.name or t.kurztext()}“"

    def aus_dem_material(self) -> list[Media]:
        """Bilddateien der Übung, die (noch) keine Bewegung sind — sie können eine werden."""
        return [
            m
            for m in self.medien()
            if m.kind == MediaKind.IMAGE and m.rolle not in (BEWEGUNG, SYMBOL)
        ]

    # -- Karte -------------------------------------------------------------------------------

    def zeichnen(self) -> None:
        eintraege = self.eintraege()
        zeilen: list[ft.Control] = [
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.DIRECTIONS_RUN, size=20),
                    ft.Column(
                        spacing=0,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text("Bewegung", size=15, weight=ft.FontWeight.W_600),
                            ft.Text(self.takt_text(), size=12, opacity=0.7),
                        ],
                    ),
                    ft.Icon(ft.Icons.EDIT_OUTLINED, size=18, opacity=0.7),
                ],
            )
        ]
        if self.stand.vorgabe == KEINE:
            zeilen.append(ft.Text("Keine Bewegung — der Fokus zeigt keine.", size=13, opacity=0.7))
        elif not eintraege:
            zeilen.append(
                ft.Text(
                    "Keine Bewegung. Antippen: eigenes Bild oder eine Bilddatei der Übung.",
                    size=13,
                    opacity=0.7,
                )
            )
        for i, e in enumerate(eintraege):
            zeilen.append(
                ft.Row(
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        kleines_bild(e),
                        ft.Column(
                            spacing=0,
                            tight=True,
                            expand=True,
                            controls=[
                                ft.Text(e.titel, size=14),
                                ft.Text(e.zeile(), size=12, opacity=0.7),
                            ],
                        ),
                        *([_chip("Vorgabe")] if i == 0 else []),
                    ],
                )
            )
        self.inhalt.controls = zeilen

    def auffrischen(self) -> None:
        self.zeichnen()
        with contextlib.suppress(Exception):  # vor dem ersten Anzeigen
            self.control.update()

    # -- Blatt -------------------------------------------------------------------------------

    def blatt_oeffnen(self) -> None:
        self.page.show_dialog(self.blatt())

    def blatt(self) -> ft.BottomSheet:
        """Das Blatt „Bewegung“ (Skizze S2)."""
        blatt: ft.BottomSheet
        lauf: dict[str, Any] = {"an": True, "t0": time.monotonic()}
        vorschau_platz = ft.Container(
            height=VORSCHAU,
            alignment=ft.Alignment.CENTER,
            border_radius=14,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            data="bewegung_vorschau",
        )
        vorschau: dict[str, Bildfolge | None] = {"folge": None}
        takt_text = ft.Text(size=12, opacity=0.7)
        liste = ft.Column(spacing=4, tight=True)

        def vorschau_bauen() -> None:
            eintraege = self.eintraege()
            vorschau["folge"] = None
            if not eintraege:
                vorschau_platz.content = ft.Text("Keine Bewegung", size=13, opacity=0.6)
            elif eintraege[0].datei is not None and eintraege[0].bilder >= 2:
                e = eintraege[0]
                folge = Bildfolge(
                    str(e.datei), e.bilder, hoehe=VORSCHAU - 10, lauf=e.lauf, wende=e.wende
                )
                vorschau["folge"] = folge
                vorschau_platz.content = folge.control
            else:
                vorschau_platz.content = kleines_bild(eintraege[0], VORSCHAU - 10)
            t = self.takt()
            takt_text.value = self.takt_text()
            lauf["takt"] = TaktLauf(t) if t is not None and not t.leer else None
            vorschau_ziehen()

        def vorschau_ziehen() -> None:
            folge = vorschau["folge"]
            if folge is None:
                return
            t_s = time.monotonic() - lauf["t0"]
            tl = lauf.get("takt")
            if tl is not None:
                folge.nachziehen(tl.effektiv, tl.lage(t_s), t_s)
            else:
                folge.nachziehen(None, None, t_s)

        async def ticken() -> None:
            while lauf["an"]:
                vorschau_ziehen()
                await asyncio.sleep(VORSCHAU_S)

        def neu() -> None:
            """Nach jeder Wahl: Karte, Liste und Vorschau neu, das Formular weiß Bescheid."""
            self.geaendert()
            self.auffrischen()
            liste_zeichnen()
            vorschau_bauen()
            with contextlib.suppress(Exception):
                blatt.update()

        def vorgabe_setzen(uri: str) -> Callable[[Any], None]:
            def handler(_e: Any = None) -> None:
                self.stand.vorgabe = uri
                neu()

            return handler

        def ins_material(uri: str) -> Callable[[Any], None]:
            def handler(_e: Any = None) -> None:
                self.rolle_setzen(uri, "")
                if self.stand.vorgabe == uri:
                    self.stand.vorgabe = ""
                neu()

            return handler

        def als_bewegung(uri: str) -> Callable[[Any], None]:
            def handler(_e: Any = None) -> None:
                self.rolle_setzen(uri, BEWEGUNG)
                neu()

            return handler

        def lauf_gewaehlt(e: ft.Event[ft.SegmentedButton]) -> None:
            if e.control.selected:
                self.stand.lauf = LAUF_KREIS if e.control.selected[0] == LAUF_KREIS else ""
                if not self.stand.lauf:
                    self.stand.wende = 0
                neu()

        def wende_gezogen(e: ft.Event[ft.Slider]) -> None:
            self.stand.wende = round(float(e.control.value or 0))
            neu()

        def laufart_regler(e: Eintrag) -> list[ft.Control]:
            """Am eigenen Bild: hin und zurück · Umlauf, beim Umlauf der Wendepunkt."""
            if e.bilder < 3 or e.ist_gif:
                return []
            regler: list[ft.Control] = [
                ft.SegmentedButton(
                    selected=[LAUF_KREIS if self.stand.lauf == LAUF_KREIS else "hin"],
                    show_selected_icon=False,
                    segments=[
                        ft.Segment(value="hin", label=ft.Text("hin und zurück")),
                        ft.Segment(value=LAUF_KREIS, label=ft.Text("Umlauf")),
                    ],
                    on_change=lauf_gewaehlt,
                    data="bewegung_lauf",
                )
            ]
            if self.stand.lauf == LAUF_KREIS:
                wende = wendebild(e.bilder, LAUF_KREIS, self.stand.wende) + 1
                regler.append(
                    ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text("Wendepunkt", size=13),
                            ft.Slider(
                                min=2,
                                max=e.bilder,
                                divisions=e.bilder - 2,
                                value=wende,
                                label="Bild {value}",
                                expand=True,
                                on_change_end=wende_gezogen,
                                data="bewegung_wende",
                            ),
                            ft.Text(f"Bild {wende} von {e.bilder}", size=12),
                        ],
                    )
                )
            return regler

        def zeile(e: Eintrag | None, gewaehlt: bool) -> ft.Control:
            uri = KEINE if e is None else e.uri
            knoepfe: list[ft.Control] = []
            if e is not None and e.paket:
                knoepfe.append(
                    ft.IconButton(
                        ft.Icons.MOVE_UP,
                        icon_size=18,
                        tooltip="Keine Bewegung mehr — als Erklärung ins Material",
                        on_click=ins_material(e.uri),
                        data=("bewegung_ins_material", e.uri),
                    )
                )
            return ft.Container(
                border_radius=10,
                padding=ft.Padding.symmetric(horizontal=6, vertical=4),
                ink=True,
                on_click=vorgabe_setzen("" if e is not None and e.uri == "" else uri),
                data=("bewegung_vorgabe", uri),
                content=ft.Row(
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(
                            ft.Icons.RADIO_BUTTON_CHECKED
                            if gewaehlt
                            else ft.Icons.RADIO_BUTTON_UNCHECKED,
                            size=20,
                            color=ft.Colors.PRIMARY if gewaehlt else None,
                        ),
                        *([kleines_bild(e, 36)] if e is not None else []),
                        ft.Column(
                            spacing=0,
                            tight=True,
                            expand=True,
                            controls=[
                                ft.Text("Keine Bewegung zeigen" if e is None else e.titel, size=14),
                                ft.Text(
                                    "Der Fokus zeigt keine Bewegung dieser Übung"
                                    if e is None
                                    else e.zeile(),
                                    size=12,
                                    opacity=0.7,
                                ),
                            ],
                        ),
                        *([_chip("Vorgabe")] if gewaehlt and e is not None else []),
                        *knoepfe,
                    ],
                ),
            )

        def liste_zeichnen() -> None:
            keine = self.stand.vorgabe == KEINE
            moeglich = self.eintraege(ohne_keine=True)
            controls: list[ft.Control] = []
            for i, e in enumerate(moeglich):
                controls.append(zeile(e, not keine and i == 0))
                if e.eigen:
                    controls.extend(laufart_regler(e))
            if moeglich or keine:
                controls.append(zeile(None, keine))
            material = self.aus_dem_material()
            if material:
                controls.append(
                    ft.Text("AUS DEM MATERIAL", size=11, weight=ft.FontWeight.BOLD, opacity=0.6)
                )
                for m in material:
                    controls.append(
                        ft.Row(
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(ft.Icons.IMAGE_OUTLINED, size=20, opacity=0.7),
                                ft.Text(m.title or m.uri, size=13, expand=True),
                                ft.TextButton(
                                    "Als Bewegung",
                                    on_click=als_bewegung(m.uri),
                                    data=("bewegung_aus_material", m.uri),
                                ),
                            ],
                        )
                    )
            liste.controls = controls

        def eigenes(_e: Any = None) -> None:
            lauf["an"] = False
            schliessen(blatt)
            self.eigenes_waehlen()

        def fertig(_e: Any = None) -> None:
            lauf["an"] = False
            schliessen(blatt)

        def zu(_e: Any = None) -> None:
            lauf["an"] = False

        liste_zeichnen()
        vorschau_bauen()
        blatt = ft.BottomSheet(
            show_drag_handle=True,
            scrollable=True,
            on_dismiss=zu,
            content=blatt_spalte(
                [
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text("Bewegung", size=18, weight=ft.FontWeight.W_600),
                            hilfe_knopf(self.page, thema="takt"),
                        ],
                    ),
                    vorschau_platz,
                    takt_text,
                    ft.Text(
                        "Steht im Fokus rechts neben der Zeit. Eine Bildfolge läuft im Takt, ein "
                        "GIF als Schleife. Die Vorgabe zeigt der Fokus zuerst.",
                        size=12,
                        opacity=0.7,
                    ),
                    liste,
                ],
                [
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.OutlinedButton(
                                "Eigenes Bild …",
                                icon=ft.Icons.ADD_PHOTO_ALTERNATE_OUTLINED,
                                on_click=eigenes,
                            ),
                            ft.FilledTonalButton("Fertig", on_click=fertig),
                        ],
                    )
                ],
                geschaetzt=560,
            ),
        )
        with contextlib.suppress(Exception):  # ohne Seite (Tests): die Vorschau steht
            self.page.run_task(ticken)
        return blatt


def _chip(text: str) -> ft.Control:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
        border_radius=10,
        bgcolor=ft.Colors.PRIMARY,
        content=ft.Text(text, size=11, color=ft.Colors.ON_PRIMARY, weight=ft.FontWeight.W_500),
    )


__all__ = [
    "KLEIN",
    "VORSCHAU",
    "BewegungKarte",
    "BewegungStand",
    "Eintrag",
    "kleines_bild",
]

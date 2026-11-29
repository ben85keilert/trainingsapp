"""Übung wählen mit Suche und Filter (Ben, 29.11.2026, P234; `docs/plan_kurs_editor_steigern.md`
§2.3, Skizze A3).

„Übungsauswahl mit Filter. Es gibt bereits einen Übungssuchfilter, stelle diesen hier wieder
bereit.“ Im Kurs-Editor stand die Übung in einem Auswahlfeld mit Tippfilter. Jetzt ist sie eine
Zeile wie eine Kachel (`Uebungsfeld`: Bild, Name, Typ · Region, „ändern ›“); der Tipp öffnet ein
Blatt mit **derselben Suchzeile und Filterleiste** wie Katalog und „Übung hinzufügen“
(`components/uebungsfilter.FilterLeiste`: Knopf in der Suchzeile, Labels, Blatt Typ · Region ·
Paket). Darüber, wo es sie gibt, **„Aus einer Auswahl“** — „die gewählte aus …“. Ein Tipp wählt
und schließt das Blatt; „Abbrechen“ und der Tipp daneben wählen nichts.

Die Schlüssel bleiben, wie sie im Auswahlfeld waren (die Übungs-ID, ``aus:<Block-ID>``, in den
Bausteinen ``u:<ID>``): Der Aufrufer gibt die Optionen als `Wahl` und bekommt den Schlüssel
zurück. Die Wahl des Filters liegt im `AppState` (``kurs_uebung_filter``) und übersteht so das
Schließen des Blatts.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import flet as ft

from trainingsapp.core.models import Exercise
from trainingsapp.core.uebungsfilter import Uebungsfilter, paket_wahl
from trainingsapp.ui.components.blatt import blatt_spalte
from trainingsapp.ui.components.dialoge import schliessen
from trainingsapp.ui.components.uebungsbild import uebungsbild
from trainingsapp.ui.components.uebungsfilter import FilterLeiste

#: Die Kopfzeile des Abschnitts mit „die gewählte aus …“
AUS_AUSWAHL = "AUS EINER AUSWAHL"
#: … und der mit den Übungen des Katalogs
UEBUNGEN = "ÜBUNGEN"
#: Was die Kachel ohne Wahl sagt
OHNE = "Übung wählen"


@dataclass(frozen=True)
class Wahl:
    """Eine Option: ``key`` geht an den Aufrufer zurück, ``uebung`` ist die Übung dahinter —
    ``None`` bei „die gewählte aus …“ (eine Auswahl, keine feste Übung); ``unter`` die blasse
    zweite Zeile (ohne: Typ · Region der Übung). ``im_blatt=False``: steht nur im Feld, wenn
    sie schon gewählt ist (eine archivierte Übung, eine Auswahl, die es hier nicht mehr gibt)
    — neu wählen lässt sie sich nicht."""

    key: str
    text: str
    uebung: Exercise | None = None
    unter: str = ""
    im_blatt: bool = True


def einordnung(u: Exercise) -> str:
    """„Kräftigung · Rumpf“ — Typ und Region, damit man sieht, warum der Filter passt."""
    return " · ".join(t for t in (", ".join(u.typen), ", ".join(u.regionen)) if t)


def aus_katalog(
    uebungen: Sequence[Exercise],
    auswahlen: Sequence[tuple[str, str]] = (),
    *,
    praefix: str = "",
    aus_praefix: str = "aus:",
) -> list[Wahl]:
    """Die Optionen wie im Auswahlfeld von bisher: zuerst „die gewählte aus „…““ je Auswahl
    (``(Block-ID, Titel)``), dann die Übungen (Schlüssel ``praefix + ID``)."""
    return [
        *(
            Wahl(f"{aus_praefix}{k}", f"die gewählte aus „{n}“", None, "Block „Auswahl“")
            for k, n in auswahlen
        ),
        *(Wahl(f"{praefix}{u.id}", u.name, u) for u in uebungen),
    ]


def _passt(wahl: Wahl, text: str) -> bool:
    """Name oder Beschreibung enthält den Suchtext (ohne Groß und klein) — wie die Suche des
    Katalogs, nur ohne die Datenbank (die Optionen kommen vom Aufrufer)."""
    t = text.strip().casefold()
    if not t:
        return True
    return t in wahl.text.casefold() or (
        wahl.uebung is not None and t in (wahl.uebung.description or "").casefold()
    )


def blatt_oeffnen(
    page: Any,
    state: Any,
    optionen: Sequence[Wahl],
    *,
    on_wahl: Callable[[str], Any],
    gewaehlt: str | None = None,
    titel: str = OHNE,
    untertitel: str = "",
    filter_: Uebungsfilter | None = None,
) -> ft.BottomSheet:
    """Das Blatt „Übung wählen“ (Skizze A3): Suchzeile mit Filterknopf, Labels der wirkenden
    Filter, „Aus einer Auswahl“, die Übungen. Ein Tipp schließt das Blatt und ruft
    ``on_wahl(key)`` — erst danach, damit ein Neuaufbau nie unter einem offenen Blatt läuft."""
    filter_ = filter_ if filter_ is not None else state.kurs_uebung_filter
    such: dict[str, str] = {"text": ""}
    auswahl_spalte = ft.Column(spacing=0, tight=True, data="uebung_waehlen_aus")
    liste = ft.Column(spacing=0, tight=True, data="uebung_waehlen_liste")
    zahl = ft.Text("", size=12, opacity=0.75)

    def treffer() -> list[Wahl]:
        return [
            w
            for w in optionen
            if w.im_blatt
            and w.uebung is not None
            and _passt(w, such["text"])
            and filter_.passt(w.uebung)
        ]

    def zeile(w: Wahl) -> ft.Control:
        an = w.key == gewaehlt
        bild: ft.Control = (
            uebungsbild(state, w.uebung.icon_key, w.uebung.image_path, medien=w.uebung.media)
            if w.uebung is not None
            else ft.Icon(ft.Icons.CHECKLIST, color=ft.Colors.PRIMARY)
        )
        unter = w.unter or (einordnung(w.uebung) if w.uebung is not None else "")
        return ft.ListTile(
            leading=bild,
            title=ft.Text(w.text, weight=ft.FontWeight.W_500 if an else None),
            subtitle=ft.Text(unter, size=12) if unter else None,
            trailing=ft.Icon(ft.Icons.CHECK, color=ft.Colors.PRIMARY) if an else None,
            selected=an,
            content_padding=ft.Padding.symmetric(horizontal=4),
            on_click=lambda _e=None, k=w.key: tippen(k),
            data=("uebung_waehlen", w.key),
        )

    def zeichnen() -> None:
        aus = [w for w in optionen if w.im_blatt and w.uebung is None and _passt(w, such["text"])]
        auswahl_spalte.visible = bool(aus)
        auswahl_spalte.controls = [
            ft.Text(AUS_AUSWAHL, size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
            *(zeile(w) for w in aus),
        ]
        passend = treffer()
        zahl.value = f"{len(passend)} passen" if len(passend) != 1 else "1 passt"
        liste.controls = [zeile(w) for w in passend] or [
            ft.Container(
                padding=24,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("Keine Übung passt zu Suche und Filter.", opacity=0.6),
            )
        ]

    def neu_zeigen() -> None:
        zeichnen()
        for c in (auswahl_spalte, liste, zahl):
            with contextlib.suppress(Exception):  # Blatt schon zu
                c.update()

    def suchen(e: Any) -> None:
        such["text"] = str(getattr(e.control, "value", "") or "")
        neu_zeigen()

    def tippen(key: str) -> None:
        schliessen(blatt)
        on_wahl(key)

    def abbrechen(_e: Any = None) -> None:
        schliessen(blatt)

    leiste = FilterLeiste(
        page,
        filter_,
        state.uebungen.typen(),
        state.uebungen.regionen(),
        paket_wahl(state.uebungen.alle(), [p for p, _ in state.pakete.alle()]),
        on_change=neu_zeigen,
        zaehlen=lambda: len(treffer()),
    )
    zeichnen()
    kopf = ft.Row(
        vertical_alignment=ft.CrossAxisAlignment.END,
        controls=[
            ft.Text(titel, size=20, weight=ft.FontWeight.W_500, expand=True),
            *([ft.Text(untertitel, size=12, opacity=0.7)] if untertitel else []),
        ],
    )
    suchfeld = ft.TextField(
        hint_text="Übung suchen",
        prefix_icon=ft.Icons.SEARCH,
        border=ft.OutlineInputBorder(border_radius=12),
        on_change=suchen,
        data="uebung_waehlen_suche",
    )
    blatt = ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        content=blatt_spalte(
            [
                kopf,
                leiste.suchzeile(suchfeld),
                leiste.labels,
                auswahl_spalte,
                ft.Row(
                    controls=[
                        ft.Text(UEBUNGEN, size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
                        ft.Container(expand=True),
                        zahl,
                    ]
                ),
                liste,
            ],
            [
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[ft.TextButton("Abbrechen", on_click=abbrechen)],
                )
            ],
            abstand=8,
            geschaetzt=560,
        ),
        data="uebung_waehlen_blatt",
    )
    page.show_dialog(blatt)
    return blatt


class Uebungsfeld(ft.Container):
    """Die gewählte Übung als Zeile wie eine Kachel (Skizze A1): Bild, Name, Typ · Region,
    rechts „ändern ›“; ohne Wahl „Übung wählen ›“. Der Tipp öffnet `blatt_oeffnen`.

    Wie ein Auswahlfeld: ``value`` ist der gewählte Schlüssel (``None``: keiner), ``options``
    die Optionen, ``on_select`` läuft nach einer Wahl. `waehlen` setzt eine Wahl wie ein Tipp
    im Blatt (auch für Tests)."""

    def __init__(
        self,
        page: Any,
        state: Any,
        optionen: Sequence[Wahl],
        wert: str | None,
        *,
        label: str = "Übung",
        titel: str = OHNE,
        untertitel: str = "",
        on_select: Callable[..., Any] | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(data=data)
        self._seite, self._state = page, state
        self.label = label
        self.titel, self.untertitel = titel, untertitel
        self.options: list[Wahl] = list(optionen)
        self.value: str | None = wert if wert in {w.key for w in self.options} else None
        self.on_select = on_select
        self.border = ft.Border.all(1, ft.Colors.OUTLINE)
        self.border_radius = 10
        self.padding = ft.Padding.symmetric(horizontal=12, vertical=8)
        self.ink = True
        self.on_click = self.oeffnen
        self._zeichnen()

    def gewaehlte(self) -> Wahl | None:
        return next((w for w in self.options if w.key == self.value), None)

    def _zeichnen(self) -> None:
        w = self.gewaehlte()
        bild: ft.Control
        if w is not None and w.uebung is not None:
            bild = uebungsbild(
                self._state,
                w.uebung.icon_key,
                w.uebung.image_path,
                groesse=32,
                medien=w.uebung.media,
            )
        else:
            bild = ft.Icon(
                ft.Icons.CHECKLIST if w is not None else ft.Icons.FITNESS_CENTER,
                color=ft.Colors.PRIMARY,
            )
        unter = (
            (w.unter or (einordnung(w.uebung) if w.uebung is not None else ""))
            if w is not None
            else ""
        )
        self.content = ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                bild,
                ft.Column(
                    spacing=0,
                    tight=True,
                    expand=True,
                    controls=[
                        ft.Text(self.label, size=12, opacity=0.7),
                        ft.Text(
                            w.text if w is not None else OHNE,
                            size=16,
                            weight=ft.FontWeight.W_500,
                            opacity=1.0 if w is not None else 0.7,
                        ),
                        *([ft.Text(unter, size=12, opacity=0.7)] if unter else []),
                    ],
                ),
                ft.Text(
                    "ändern ›" if w is not None else "wählen ›",
                    color=ft.Colors.PRIMARY,
                    weight=ft.FontWeight.W_500,
                ),
            ],
        )

    def oeffnen(self, _e: Any = None) -> None:
        blatt_oeffnen(
            self._seite,
            self._state,
            self.options,
            on_wahl=self.waehlen,
            gewaehlt=self.value,
            titel=self.titel,
            untertitel=self.untertitel,
        )

    def waehlen(self, key: str) -> None:
        """Die Wahl ``key`` — wie ein Tipp im Blatt: zeichnen, dann ``on_select``."""
        if key not in {w.key for w in self.options}:
            return
        self.value = key
        self._zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            self.update()
        if self.on_select is not None:
            self.on_select(None)


__all__ = [
    "AUS_AUSWAHL",
    "OHNE",
    "UEBUNGEN",
    "Uebungsfeld",
    "Wahl",
    "aus_katalog",
    "blatt_oeffnen",
    "einordnung",
]

"""Der Block „Neuigkeiten“ unter „Heute“ (Ben, 21.12.2026; `docs/plan_tutorials.md` §2).

Eine Karte, je Neuigkeit eine Zeile: Symbol der Quelle, Titel, Text, rechts der Haken. Der
Haken nimmt die Zeile weg (`AppState.neuigkeit_weg`) und meldet es mit „Rückgängig“; ein Tipp
auf die Zeile führt dorthin, wo mehr steht (Tutorials, Paket, Updates). Was die Zeilen sagen,
kommt aus `core/neuigkeiten.py` — hier steht kein Inhalt.

Bleibt nur der Verweis auf die Tutorials, entfällt die Überschrift.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from trainingsapp.core import neuigkeiten as nk
from trainingsapp.ui.components.dialoge import meldung
from trainingsapp.ui.components.uebungszeile import abschnitt
from trainingsapp.ui.state import AppState

#: Woran Tests und Tutorials den Block, eine Zeile und ihren Haken erkennen (``data``)
BLOCK = "neuigkeiten"
ZEILE = "neuigkeit:"
HAKEN = "neuigkeit_weg:"

SYMBOLE: dict[str, ft.IconData] = {
    nk.TUTORIAL: ft.Icons.SCHOOL_OUTLINED,
    nk.MITTEILUNG: ft.Icons.CHAT_BUBBLE_OUTLINE,
    nk.PAKET: ft.Icons.INVENTORY_2_OUTLINED,
    nk.NEU: ft.Icons.DOWNLOAD_OUTLINED,
    nk.APP: ft.Icons.SYSTEM_UPDATE,
}

#: Was unten steht, wenn eine Zeile weg ist
WEG_TUTORIAL = "Die Tutorials stehen in den Einstellungen ganz oben."
WEG_SONST = "Als gelesen abgelegt."


def neuigkeiten_block(
    page: Any, state: AppState, auffrischen: Callable[[], None]
) -> list[ft.Control]:
    """Überschrift und Karte — leer, wenn es nichts zu zeigen gibt.

    ``auffrischen`` baut die Ansicht neu, nachdem eine Zeile weggeklickt oder zurückgeholt ist.
    """
    zeilen = state.neuigkeiten()
    if not zeilen:
        return []

    def oeffner(route: str) -> Callable[[], Any]:
        async def oeffnen() -> None:
            await page.push_route(route)

        return oeffnen

    def weg(n: nk.Neuigkeit) -> Callable[[], None]:
        def zurueck(_e: object = None) -> None:
            state.neuigkeit_zurueck(n.schluessel)
            auffrischen()

        def handler() -> None:
            state.neuigkeit_weg(n.schluessel)
            auffrischen()
            page.show_dialog(meldung(WEG_TUTORIAL if n.art == nk.TUTORIAL else WEG_SONST, zurueck))

        return handler

    def zeile(n: nk.Neuigkeit, oben: bool) -> ft.Control:
        return ft.Container(
            padding=ft.Padding.only(left=12, right=4, top=8, bottom=8),
            border=None
            if oben
            else ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            ink=n.ziel is not None,
            on_click=oeffner(n.ziel) if n.ziel is not None else None,
            data=ZEILE + n.schluessel,
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=36,
                        height=36,
                        border_radius=18,
                        bgcolor=ft.Colors.SECONDARY_CONTAINER,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Icon(
                            SYMBOLE.get(n.art, ft.Icons.INFO_OUTLINE),
                            size=20,
                            color=ft.Colors.ON_SECONDARY_CONTAINER,
                        ),
                    ),
                    ft.Column(
                        spacing=1,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text(n.titel, size=14, weight=ft.FontWeight.W_600),
                            ft.Text(
                                n.text,
                                size=12,
                                opacity=0.75,
                                max_lines=4,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                    ),
                    ft.IconButton(
                        ft.Icons.CHECK_CIRCLE_OUTLINE,
                        tooltip="Nicht mehr zeigen" if n.art == nk.TUTORIAL else "Gelesen",
                        on_click=weg(n),
                        data=HAKEN + n.schluessel,
                    ),
                ],
            ),
        )

    karte = ft.Container(
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        border_radius=14,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        data=BLOCK,
        content=ft.Column(
            spacing=0, tight=True, controls=[zeile(n, i == 0) for i, n in enumerate(zeilen)]
        ),
    )
    nur_verweis = all(n.art == nk.TUTORIAL for n in zeilen)
    return [karte] if nur_verweis else [abschnitt("Neuigkeiten"), karte]


__all__ = ["BLOCK", "HAKEN", "ZEILE", "neuigkeiten_block"]

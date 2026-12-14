"""Die Griffleiste unter dem Plan beim Üben (Ben, 14.12.2026, Skizze D): „Morgenrunde · 2 von 6“
fest über der Navigationsleiste — tippen oder nach oben ziehen holt den Gesamtplan
(`components/planblatt.py`).

Ben: Das Blatt mit den Übungen „ist gut, muss aber einfacher herzuholen sein … Blatt von unten
hoch ziehen; das beißt sich evtl. mit der unteren Leiste“. Darum liegt der Griff **über** der
Leiste, am Daumen. Das Blatt folgt dem Finger nicht: Es geht auf, wenn der Zug nach oben endet
(wie das Wischen zwischen den Übungen, `views/plan.py`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

#: Kennung der Leiste (``data``) — Tests und Ansichten finden sie daran
GRIFF = "plangriff"
#: Ab dieser Geschwindigkeit nach oben (px/s, Ende der Bewegung) zählt der Zug
ZUG_SCHWELLE = 150
#: … oder ab diesem Weg nach oben (px), wenn der Finger am Ende stillhält
ZUG_WEG = 24


def griffleiste(titel: str, stand: str, oeffnen: Callable[[], Any]) -> ft.Control:
    """Die Leiste: Griff, Listen-Symbol, ``titel`` („Morgenrunde · 2 von 6“), rechts ``stand``
    („1 erledigt“). ``oeffnen`` läuft beim Tipp und nach einem Zug nach oben."""

    #: wo der Zug begann (y, in der Leiste) — das Ende vergleicht damit
    anfang: list[float] = []

    def begonnen(e: Any) -> None:
        ort = getattr(e, "local_position", None)
        anfang[:] = [float(ort.y)] if ort is not None else []

    def gezogen(e: Any) -> None:
        """Ende der Bewegung: schnell nach oben (ein Wisch) oder weit genug nach oben gezogen
        und dort losgelassen (dann ist die Geschwindigkeit am Ende null)."""
        ort = getattr(e, "local_position", None)
        weg = float(ort.y) - anfang[0] if ort is not None and anfang else 0.0
        anfang.clear()
        if (getattr(e, "primary_velocity", None) or 0) < -ZUG_SCHWELLE or weg < -ZUG_WEG:
            oeffnen()

    flaeche = ft.Container(
        padding=ft.Padding.only(left=16, right=12, top=6, bottom=8),
        border_radius=ft.BorderRadius.only(top_left=20, top_right=20),
        bgcolor=ft.Colors.SECONDARY_CONTAINER,
        ink=True,
        tooltip="Gesamtplan — tippen oder hochziehen",
        on_click=oeffnen,
        content=ft.Column(
            spacing=4,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=36, height=4, border_radius=2, bgcolor=ft.Colors.ON_SURFACE_VARIANT
                ),
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.FORMAT_LIST_BULLETED, size=20),
                        ft.Text(
                            titel,
                            weight=ft.FontWeight.W_600,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            expand=True,
                        ),
                        ft.Text(stand, size=12, opacity=0.75),
                        ft.Icon(ft.Icons.KEYBOARD_ARROW_UP, size=20),
                    ],
                ),
            ],
        ),
    )
    return ft.GestureDetector(
        on_vertical_drag_start=begonnen, on_vertical_drag_end=gezogen, content=flaeche, data=GRIFF
    )


def halter() -> ft.Container:
    """Der feste Platz der Leiste unter der Liste — erst unsichtbar, die Ansicht füllt ihn."""
    return ft.Container(visible=False)


__all__ = ["GRIFF", "ZUG_SCHWELLE", "ZUG_WEG", "griffleiste", "halter"]

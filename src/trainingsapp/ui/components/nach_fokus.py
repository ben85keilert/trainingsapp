"""Das kurze Blatt nach dem Fokus (Ben, 14.12.2026, `docs/plan_uhr_fokus.md` §11, Skizze P1).

Ben: „Nach einer Übung im Fokusmodus kommt ein Fenster mit einer Zusammenfassung: Das Fenster ist
ziemlich überladen, dafür dass nur gezeigt wird, was gemacht wurde … man kommt nicht recht
zurück. … Wie wäre ein Popup, das sich einfach wegklicken lässt, wo man die Einträge nachholen
kann und Notizen setzen kann. Ein ‚schnelles Ding‘.“

Nach „Fertig“ (oder „Abbrechen“) steht man wieder im Plan bei der Übung bzw. in der
Einzelübung, darüber dieses Blatt:

1. **Kopf:** „<Übung> gemacht · eingetragen um 09:10“ — oder „abgebrochen · nichts eingetragen“
   — und ✕;
2. **was eingetragen wurde**, je Eintrag eine Kachel (`ergebnis_kachel`);
3. **Noch eintragen:** nur die Felder der Übung, die im Fokus leer blieben — dieselben Zeilen
   wie im Block des Plans (Knöpfe „+10“, Skala als Linie), jeder Tipp schreibt sofort;
4. **Notiz** — die Notiz der Übung von heute, gespeichert beim Schließen;
5. fest darunter „Noch einmal“ und „Weiter: <nächste Übung>“.

Tippen daneben, ✕ oder Herunterziehen schließt; eingetragen ist dann schon alles. Hier steht
nur das Zeichnen — was die Zeilen tun und wann sich das Blatt neu füllt, weiß die Ansicht
darunter (`views/plan.py`: `nach_fokus_zeigen`). Das Notizfeld bleibt über jedes Neufüllen
dasselbe Control (ein umgehängtes Textfeld nähme keine Eingaben mehr an).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import flet as ft

from trainingsapp.ui.components.blatt import blatt_spalte

#: Kennungen (``data``) der Teile — die Tests lesen daran, was das Blatt zeigt
KOPF = "nach_fokus:kopf"
ERGEBNIS = "nach_fokus:ergebnis"
FEHLEND = "nach_fokus:fehlend"
NOTIZ = "nach_fokus:notiz"
NOCHMAL = "nach_fokus:nochmal"
WEITER = "nach_fokus:weiter"
DOCH = "nach_fokus:doch_eintragen"

#: Überschrift über den Feldern, die im Fokus leer blieben
NOCH_EINTRAGEN = "NOCH EINTRAGEN"


def kopf(
    titel: str, unterzeile: str, *, gemacht: bool, schliessen: Callable[[], Any]
) -> ft.Control:
    """Haken (oder Kreuz), „<Übung> gemacht“, darunter die Zeile mit der Uhrzeit, rechts ✕."""
    return ft.Row(
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        data=KOPF,
        controls=[
            ft.Icon(
                ft.Icons.CHECK_CIRCLE if gemacht else ft.Icons.CANCEL_OUTLINED,
                size=28,
                color=ft.Colors.PRIMARY if gemacht else ft.Colors.ON_SURFACE_VARIANT,
            ),
            ft.Column(
                spacing=0,
                tight=True,
                expand=True,
                controls=[
                    ft.Text(titel, size=18, weight=ft.FontWeight.W_700),
                    ft.Text(unterzeile, size=13, opacity=0.75),
                ],
            ),
            ft.IconButton(ft.Icons.CLOSE, tooltip="Schließen", on_click=schliessen),
        ],
    )


def abschnitt(text: str) -> ft.Control:
    """Eine kleine Überschrift in Großbuchstaben, wie „EINTRAGEN“ im Block."""
    return ft.Text(text, size=11, weight=ft.FontWeight.BOLD, opacity=0.65)


def ergebnis_kachel(werte: ft.Control, *, oben: str = "", notiz: str = "") -> ft.Control:
    """Ein Eintrag des Laufs: die Ausführung klein darüber, die Werte groß, die Notiz kursiv."""
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        border_radius=12,
        bgcolor=ft.Colors.PRIMARY_CONTAINER,
        data=ERGEBNIS,
        content=ft.Column(
            spacing=4,
            tight=True,
            controls=[
                *([ft.Text(oben, size=12, opacity=0.75)] if oben else []),
                werte,
                *([ft.Text(f"„{notiz}“", size=12, italic=True, opacity=0.75)] if notiz else []),
            ],
        ),
    )


def notizfeld(text: str) -> ft.TextField:
    """Das Feld der Notiz — ein Satz zur Übung; gespeichert wird beim Schließen des Blatts."""
    return ft.TextField(
        value=text,
        label="Notiz",
        hint_text="Ein Satz zur Übung …",
        multiline=True,
        min_lines=1,
        max_lines=4,
        dense=True,
        data=NOTIZ,
    )


def fuss(
    *,
    nochmal: Callable[[], Any] | None,
    weiter: Callable[[], Any] | None,
    weiter_name: str = "",
    schliessen: Callable[[], Any],
) -> list[ft.Control]:
    """Die Knöpfe fest unter dem Blatt: „Noch einmal“ und „Weiter: …“ — ohne nächste Übung
    (Einzelübung, letzte im Plan) steht dort „Schließen“."""
    links: list[ft.Control] = (
        [
            ft.OutlinedButton(
                "Noch einmal", icon=ft.Icons.REPLAY, on_click=nochmal, expand=True, data=NOCHMAL
            )
        ]
        if nochmal is not None
        else []
    )
    rechts: ft.Control = (
        ft.FilledButton(
            content=ft.Row(
                tight=True,
                spacing=4,
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    ft.Text(
                        f"Weiter: {weiter_name}",
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        expand=True,
                        expand_loose=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=20),
                ],
            ),
            on_click=weiter,
            expand=True,
            data=WEITER,
        )
        if weiter is not None
        else ft.TextButton("Schließen", on_click=schliessen, expand=bool(links))
    )
    return [ft.Row(spacing=8, controls=[*links, rechts])]


def nach_fokus_blatt(
    inhalt: ft.Column, knoepfe: Sequence[ft.Control], *, on_dismiss: Callable[[Any], Any]
) -> ft.BottomSheet:
    """Das Blatt: ``inhalt`` scrollt (die Ansicht füllt die Spalte selbst neu), ``knoepfe``
    stehen fest darunter (`components/blatt.py`)."""
    return ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        draggable=True,
        on_dismiss=on_dismiss,
        content=blatt_spalte(inhalt, fuss=list(knoepfe), geschaetzt=300.0),
    )


__all__ = [
    "DOCH",
    "ERGEBNIS",
    "FEHLEND",
    "KOPF",
    "NOCHMAL",
    "NOCH_EINTRAGEN",
    "NOTIZ",
    "WEITER",
    "abschnitt",
    "ergebnis_kachel",
    "fuss",
    "kopf",
    "nach_fokus_blatt",
    "notizfeld",
]

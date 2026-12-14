"""Das Blatt nach dem Fokus (Ben, 14.12.2026, `docs/plan_uhr_fokus.md` §11 und §12, Skizzen
Q1–Q4).

Ben: „Nach einer Übung im Fokusmodus kommt ein Fenster mit einer Zusammenfassung: Das Fenster ist
ziemlich überladen … Wie wäre ein Popup, das sich einfach wegklicken lässt, wo man die Einträge
nachholen kann und Notizen setzen kann. Ein ‚schnelles Ding‘.“ — und am Nachmittag: „Mach am
besten einfach das Blatt dort rein, das es jetzt schon gibt, um Einträge nachzubearbeiten in
Heute nur etwas modifiziert. Zusammen mit den Medien und co. Einzig die Einträge von davor
müssen wir anders verstauen, vielleicht gesammelt darstellen, was insgesamt geleistet wurde und
die Einträge ohne Edit einfach nur darstellen.“

Nach „Fertig“ (oder „Abbrechen“) steht man wieder im Plan bei der Übung bzw. in der
Einzelübung, darüber dieses Blatt:

1. **Kopf:** „<Übung> gemacht · 09:10 · Plan „…“ · Lauf 2:15“ — oder „abgebrochen · nichts
   eingetragen“ — und ✕;
2. **der Eintrag dieses Laufs** als Karte wie im Blatt „Heute“ (`views/leistungen.lauf_karten`):
   Werte, Notiz, löschen, Foto · Video · Audio · Dokument — nach „Abbrechen“ stattdessen „Doch
   eintragen“;
3. **Heute insgesamt** (`insgesamt`), wenn es heute schon Einträge der Übung gab: die Summe des
   Tages, darunter die Einträge von davor **zum Lesen** (`alt_zeile`: Uhrzeit, Werte, Notiz,
   Büroklammer) — die zwei jüngsten, der Rest auf Tipp; „Bearbeiten“ öffnet das volle Blatt
   „Heute“;
4. fest darunter „Noch einmal“ und „Weiter: <nächste Übung>“.

Tippen daneben, ✕ oder Herunterziehen schließt und speichert, was in der Karte geändert wurde.
Hier steht nur das Zeichnen — was die Knöpfe tun und wann sich das Blatt neu füllt, weiß die
Ansicht darunter (`views/plan.py`: `nach_fokus_zeigen`).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import flet as ft

from trainingsapp.ui.components.blatt import blatt_spalte

#: Kennungen (``data``) der Teile — die Tests lesen daran, was das Blatt zeigt
KOPF = "nach_fokus:kopf"
INSGESAMT = "nach_fokus:insgesamt"
SUMME = "nach_fokus:summe"
ALT_ZEILE = "nach_fokus:alt"
MEHR = "nach_fokus:mehr"
BEARBEITEN = "nach_fokus:bearbeiten"
NOCHMAL = "nach_fokus:nochmal"
WEITER = "nach_fokus:weiter"
DOCH = "nach_fokus:doch_eintragen"

#: Routenteil der Seiten rund um einen Anhang (`views/anhang*.py`: ``<basis>/anhang/…``) — wer
#: aus dem Blatt dorthin geht, kommt danach wieder ins Blatt
ANHANG = "anhang"
#: Überschrift über der Summe des Tages und den Einträgen von davor
HEUTE_INSGESAMT = "HEUTE INSGESAMT"
#: So viele Einträge von davor stehen gleich da — der Rest klappt auf Tipp auf
SICHTBAR = 2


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


def alt_zeile(zeit: str, werte: str, *, notiz: str = "", anhaenge: int = 0) -> ft.Control:
    """Ein Eintrag von davor, nur zum Lesen: links die Uhrzeit, die Werte, in der zweiten Zeile
    die Notiz kursiv (eine Zeile, gekürzt), rechts die Büroklammer mit der Zahl der Anhänge."""
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=6),
        border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
        data=ALT_ZEILE,
        content=ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(zeit, size=12, opacity=0.7, width=40),
                ft.Column(
                    spacing=0,
                    tight=True,
                    expand=True,
                    controls=[
                        ft.Text(werte, weight=ft.FontWeight.W_500),
                        *(
                            [
                                ft.Text(
                                    notiz,
                                    size=12,
                                    italic=True,
                                    opacity=0.7,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                )
                            ]
                            if notiz
                            else []
                        ),
                    ],
                ),
                *(
                    [
                        ft.Icon(ft.Icons.ATTACH_FILE, size=14, opacity=0.7),
                        ft.Text(str(anhaenge), size=12, opacity=0.7),
                    ]
                    if anhaenge
                    else []
                ),
            ],
        ),
    )


def insgesamt(
    summe: str,
    zeilen: Sequence[ft.Control],
    *,
    bearbeiten: Callable[[], Any] | None = None,
    sichtbar: int = SICHTBAR,
) -> ft.Control:
    """„Heute insgesamt“: die Summe des Tages, darunter die Einträge von davor (``zeilen``,
    jüngster zuerst) — ``sichtbar`` davon gleich, der Rest hinter „n weitere von heute“.
    „Bearbeiten“ öffnet das volle Blatt „Heute“ mit allen Karten."""
    vorn, rest = list(zeilen[:sichtbar]), list(zeilen[sichtbar:])
    for z in rest:
        z.visible = False
    spalte: ft.Column

    def aufklappen() -> None:
        for z in rest:
            z.visible = True
        mehr.visible = False
        spalte.update()

    mehr = ft.TextButton(
        f"{len(rest)} weitere von heute",
        icon=ft.Icons.EXPAND_MORE,
        on_click=aufklappen,
        visible=bool(rest),
        data=MEHR,
    )
    spalte = ft.Column(
        spacing=0,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        data=INSGESAMT,
        controls=[
            ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(content=abschnitt(HEUTE_INSGESAMT), expand=True),
                    *(
                        [
                            ft.TextButton(
                                "Bearbeiten",
                                icon=ft.Icons.EDIT_OUTLINED,
                                tooltip="Alle Einträge von heute bearbeiten",
                                on_click=bearbeiten,
                                data=BEARBEITEN,
                            )
                        ]
                        if bearbeiten is not None
                        else []
                    ),
                ],
            ),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                margin=ft.Margin.only(bottom=4),
                border_radius=12,
                bgcolor=ft.Colors.PRIMARY_CONTAINER,
                content=ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.FUNCTIONS, size=18),
                        ft.Text(
                            summe, size=16, weight=ft.FontWeight.W_700, expand=True, data=SUMME
                        ),
                    ],
                ),
            ),
            *vorn,
            *rest,
            ft.Row(controls=[mehr]),
        ],
    )
    return spalte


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
    inhalt: ft.Column,
    knoepfe: Sequence[ft.Control],
    *,
    on_dismiss: Callable[[Any], Any],
    geschaetzt: float = 300.0,
) -> ft.BottomSheet:
    """Das Blatt: ``inhalt`` scrollt (die Ansicht füllt die Spalte selbst neu), ``knoepfe``
    stehen fest darunter (`components/blatt.py`)."""
    return ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        draggable=True,
        on_dismiss=on_dismiss,
        content=blatt_spalte(inhalt, fuss=list(knoepfe), geschaetzt=geschaetzt),
    )


__all__ = [
    "ALT_ZEILE",
    "ANHANG",
    "BEARBEITEN",
    "DOCH",
    "HEUTE_INSGESAMT",
    "INSGESAMT",
    "KOPF",
    "MEHR",
    "NOCHMAL",
    "SICHTBAR",
    "SUMME",
    "WEITER",
    "abschnitt",
    "alt_zeile",
    "fuss",
    "insgesamt",
    "kopf",
    "nach_fokus_blatt",
]

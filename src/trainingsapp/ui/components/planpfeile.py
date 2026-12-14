"""Die Pfeilzeile „‹ vorige · k/n ▾ · nächste ›“ — eine Komponente für das Üben im Plan
(`views/plan.py`) und den Fokus (`views/uebung_timer.py`, `docs/plan_uhr_fokus.md` §6).

Die Pfeile heißen wie die Nachbarn (Ben, 7.11.2026: „Der Übungsname wird in der Übung an sich
angezeigt“), in der Mitte „k/n ▾“ für den Gesamtplan; nach einer erledigten Übung ist der
nächste Pfeil betont. Seit 8.11.2026 steht die Zeile **fest** über der Liste — Plan und Fokus
legen sie in einen Halter mit ``data="pfeile"`` außerhalb des scrollenden Inhalts.

Darunter der **Streifen** (Ben, 14.12.2026: die Gesamtliste „muss einfacher herzuholen sein“,
Skizze B): ein Stück je Planübung — gefüllt = heute erledigt, dick = die gezeigte. Ein Tipp auf
ein Stück springt hin, das Listen-Symbol rechts öffnet den Gesamtplan. Ab `SPRUNG_BIS` + 1
Übungen sind die Stücke zu schmal zum Treffen: dann öffnet der ganze Streifen den Gesamtplan.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from typing import Any

import flet as ft

from trainingsapp.core.models import PlanItem

#: Kennung des Halters — Tests und Ansichten finden die Zeile daran
PFEILE = "pfeile"
#: Kennung des Streifens und seiner Stücke (``data``; das Stück: ``("stueck", Item-ID)``)
STREIFEN = "pfeile:streifen"
STUECK = "stueck"
#: Bis zu so vielen Übungen springt ein Tipp auf ein Stück zu seiner Übung; darüber sind die
#: Stücke schmaler als ein Finger, der Streifen öffnet dann als Ganzes den Gesamtplan
SPRUNG_BIS = 12
#: Höhe des Streifens (px) — die Stücke nehmen sie ganz als Tippfläche
STREIFEN_HOEHE = 40


def _knopf_inhalt(text: str, symbol: ft.IconData, *, links: bool) -> ft.Control:
    # Der Name gibt nach, wenn der Platz bis zur Mitte nicht reicht (Ben, 10.11.2026: ein
    # langer Name lag über „4/4“) — ohne ``expand_loose`` nähme er im Knopf immer alles
    name = ft.Text(
        text,
        size=13,
        max_lines=1,
        no_wrap=True,
        overflow=ft.TextOverflow.ELLIPSIS,
        expand=True,
        expand_loose=True,
    )
    pfeil = ft.Icon(symbol, size=22)
    return ft.Row(tight=True, spacing=2, controls=[pfeil, name] if links else [name, pfeil])


def streifen(
    items: Sequence[PlanItem],
    index: int,
    *,
    erledigt: Collection[str],
    name_von: Callable[[PlanItem], str],
    wechsler: Callable[[PlanItem], Callable[[], Any]],
    gesamtplan: Callable[[], Any],
) -> ft.Control:
    """Der Streifen unter den Pfeilen: ein Stück je Planübung, rechts das Listen-Symbol.

    Gefüllt ist, was heute erledigt ist; die gezeigte Übung ist dicker (auch ohne Farbe zu
    erkennen). Bis `SPRUNG_BIS` Übungen springt ein Tipp auf ein Stück hin — die gezeigte
    öffnet den Gesamtplan —, darüber öffnet jeder Tipp den Gesamtplan."""
    springt = len(items) <= SPRUNG_BIS

    def stueck(i: int, item: PlanItem) -> ft.Control:
        hier = i == index
        fertig = item.id in erledigt
        farbe = (
            ft.Colors.PRIMARY
            if fertig
            else ft.Colors.ON_SURFACE
            if hier
            else ft.Colors.OUTLINE_VARIANT
        )
        name = name_von(item)
        return ft.Container(
            expand=True,
            height=STREIFEN_HOEHE,
            alignment=ft.Alignment.CENTER,
            data=(STUECK, item.id),
            tooltip=f"{i + 1} · {name}" + (" — erledigt" if fertig else ""),
            on_click=wechsler(item) if springt and not hier else gesamtplan,
            content=ft.Container(height=10 if hier else 6, border_radius=5, bgcolor=farbe),
        )

    return ft.Row(
        spacing=4 if len(items) <= SPRUNG_BIS else 2,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        data=STREIFEN,
        controls=[
            *(stueck(i, item) for i, item in enumerate(items)),
            ft.IconButton(
                ft.Icons.FORMAT_LIST_BULLETED,
                tooltip="Gesamtplan",
                icon_color=ft.Colors.PRIMARY,
                on_click=gesamtplan,
            ),
        ],
    )


def pfeilzeile(
    items: Sequence[PlanItem],
    index: int,
    *,
    name_von: Callable[[PlanItem], str],
    betont: bool,
    wechsler: Callable[[PlanItem], Callable[[], Any]],
    gesamtplan: Callable[[], Any],
    erledigt: Collection[str] | None = None,
) -> ft.Control:
    """Die Zeile zur Planübung ``index`` — ``betont``: › gefüllt (die gezeigte ist erledigt).
    Mit ``erledigt`` (die heute erledigten Planübungen) steht darunter der `streifen`."""
    n = len(items)
    vorige = items[index - 1] if index > 0 else None
    naechste = items[index + 1] if index < n - 1 else None
    links: ft.Control = (
        ft.TextButton(
            content=_knopf_inhalt(name_von(vorige), ft.Icons.CHEVRON_LEFT, links=True),
            tooltip="Vorige Übung",
            on_click=wechsler(vorige),
        )
        if vorige is not None
        else ft.Container()
    )
    rechts: ft.Control = ft.Container()
    if naechste is not None:
        inhalt = _knopf_inhalt(name_von(naechste), ft.Icons.CHEVRON_RIGHT, links=False)
        rechts = (
            ft.FilledTonalButton(
                content=inhalt, tooltip="Nächste Übung", on_click=wechsler(naechste)
            )
            if betont
            else ft.TextButton(content=inhalt, tooltip="Nächste Übung", on_click=wechsler(naechste))
        )
    # In der Mitte „2/6 ▾“ — der Tipp öffnet den Gesamtplan (Ben, 7.11.2026: „1 von 6 in die
    # Mitte der links/rechts-Buttons … 2/6, das müsste reichen“)
    mitte = ft.TextButton(
        content=ft.Row(
            tight=True,
            spacing=2,
            controls=[
                ft.Text(f"{index + 1}/{n}", size=13, weight=ft.FontWeight.W_600),
                ft.Icon(ft.Icons.EXPAND_MORE, size=16, opacity=0.7),
            ],
        ),
        tooltip="Gesamtplan",
        on_click=gesamtplan,
    )
    zeile = ft.Row(
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(content=links, expand=True, alignment=ft.Alignment.CENTER_LEFT),
            mitte,
            ft.Container(content=rechts, expand=True, alignment=ft.Alignment.CENTER_RIGHT),
        ],
    )
    if erledigt is None:
        return zeile
    return ft.Column(
        spacing=0,
        tight=True,
        controls=[
            zeile,
            ft.Container(
                padding=ft.Padding.only(left=8),
                content=streifen(
                    items,
                    index,
                    erledigt=erledigt,
                    name_von=name_von,
                    wechsler=wechsler,
                    gesamtplan=gesamtplan,
                ),
            ),
        ],
    )


def halter() -> ft.Container:
    """Der feste Platz der Zeile über der Liste — erst unsichtbar, die Ansicht füllt ihn."""
    return ft.Container(data=PFEILE, visible=False, padding=ft.Padding.only(left=8, right=8, top=4))


__all__ = [
    "PFEILE",
    "SPRUNG_BIS",
    "STREIFEN",
    "STUECK",
    "halter",
    "pfeilzeile",
    "streifen",
]

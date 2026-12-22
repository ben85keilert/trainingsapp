"""Tutorials — Route `/einstellungen/tutorials` (Ben, 21.12.2026; `docs/plan_tutorials.md` §5).

Die Rundgänge als Weg: je Tutorial eine Zeile mit Nummer oder Haken (Titel, was es zeigt,
Dauer, „durchgegangen“ oder „als Nächstes“) und „Starten“. Starten wechselt auf die
Beispieldaten (`ui/tutorial.starten`) — die Daten der Person bleiben unberührt, das steht
über der Liste. Läuft gerade etwas (Messung, Uhr, Einheit), startet nichts; die Zeile sagt,
warum.

`tutorial_karte` ist die Karte ganz oben im Menü der Einstellungen: der Verweis hierher und
der Schalter „Auf der Startseite zeigen“ (`AppState.tutorials_startseite`).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any, cast

import flet as ft

from trainingsapp.core import neuigkeiten as nk
from trainingsapp.core import tutorial as tu
from trainingsapp.ui import tutorial as tutorial_ui
from trainingsapp.ui.components.dialoge import meldung
from trainingsapp.ui.components.karte import karte
from trainingsapp.ui.components.layout import sicher
from trainingsapp.ui.state import AppState

ROUTE = nk.TUTORIAL_ROUTE
#: Woran Tests die Zeile und den Startknopf eines Tutorials erkennen (``data``)
START = "tutorial_start:"
SCHALTER = "tutorials_startseite"
HINWEIS = (
    "Ein Tutorial führt Schritt für Schritt durch die App. Es spielt mit Beispieldaten: "
    "Deine eigenen Einträge bleiben unberührt. Die Reihenfolge ist ein Vorschlag — jedes "
    "Tutorial geht auch für sich."
)


def tutorials_lesen() -> tuple[list[tu.Tutorial], str | None]:
    """Die mitgelieferten Tutorials — und der Fehler, wenn eine Datei kaputt ist."""
    try:
        return tu.laden(), None
    except ValueError as fehler:
        logging.getLogger(__name__).exception("Tutorials nicht gelesen")
        return [], str(fehler)


def untertitel(state: AppState) -> str:
    """Die eine Zeile unter „Tutorials“ im Menü der Einstellungen."""
    tutorials, _ = tutorials_lesen()
    if not tutorials:
        return "Rundgänge durch die App, mit Beispieldaten"
    offen = sum(1 for t in tutorials if t.id not in state.tutorials_gesehen())
    anzahl = "1 Rundgang" if len(tutorials) == 1 else f"{len(tutorials)} Rundgänge"
    startseite = "" if state.tutorials_startseite() else " · nicht auf der Startseite"
    return f"{anzahl} mit Beispieldaten" + (f" · {offen} neu" if offen else "") + startseite


def schalter_zeile(state: AppState) -> ft.Control:
    """„Auf der Startseite zeigen“ — derselbe Schalter wie der Haken an der Zeile unter „Heute“."""

    def umgestellt(e: ft.Event[ft.Switch]) -> None:
        state.tutorials_startseite_setzen(bool(e.control.value))

    return ft.ListTile(
        leading=ft.Icon(ft.Icons.HOME_OUTLINED),
        title=ft.Text("Auf der Startseite zeigen"),
        subtitle=ft.Text("Verweis unter „Heute“", size=12),
        trailing=ft.Switch(value=state.tutorials_startseite(), on_change=umgestellt, data=SCHALTER),
        content_padding=ft.Padding.only(left=0, right=0),
        dense=True,
    )


def tutorials_view(page: Any, state: AppState) -> ft.View:
    tutorials, fehler = tutorials_lesen()
    gesehen = state.tutorials_gesehen()

    def starter(t: tu.Tutorial, knopf: ft.FilledTonalButton | ft.FilledButton) -> Callable[[], Any]:
        async def starten() -> None:
            knopf.disabled = True
            knopf.content = "Beispieldaten …"
            page.update()
            await asyncio.sleep(0.05)  # erst zeichnen, dann die Datenbank anlegen
            grund = await tutorial_ui.starten(page, state, t)
            if grund is not None:
                knopf.disabled = False
                knopf.content = "Starten"
                page.update()
                page.show_dialog(meldung(grund))

        return starten

    dran = tu.naechstes(tutorials, gesehen)

    def zeile(t: tu.Tutorial, marke: ft.Control) -> ft.Control:
        knopf: ft.FilledTonalButton | ft.FilledButton
        if dran is not None and t.id == dran.id:
            knopf = ft.FilledButton("Starten", icon=ft.Icons.PLAY_ARROW, data=START + t.id)
        else:
            knopf = ft.FilledTonalButton("Starten", icon=ft.Icons.PLAY_ARROW, data=START + t.id)
        knopf.on_click = starter(t, knopf)
        schritte = len(t.schritte)
        angaben = f"{schritte} Schritte · etwa {t.minuten} min"
        if t.id in gesehen:
            angaben += " · durchgegangen"
        elif dran is not None and t.id == dran.id:
            angaben = f"als Nächstes · {angaben}"
        return ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                marke,
                ft.Column(
                    spacing=1,
                    tight=True,
                    expand=True,
                    controls=[
                        ft.Text(t.titel, size=15, weight=ft.FontWeight.W_600),
                        *([ft.Text(t.text, size=12, opacity=0.75)] if t.text else []),
                        ft.Text(angaben, size=11, opacity=0.6),
                    ],
                ),
                knopf,
            ],
        )

    # Die Marken (Nummer oder Haken) sind dieselben wie auf der Karte am Ende eines Tutorials
    marken = [cast(ft.Row, z).controls[0] for z in tutorial_ui.weg_zeilen(tutorials, gesehen, dran)]

    inhalt: list[ft.Control] = [ft.Text(HINWEIS, size=13, opacity=0.8)]
    if fehler is not None:
        inhalt.append(ft.Text(f"Tutorials nicht gelesen: {fehler}", size=13, color=ft.Colors.ERROR))
    if tutorials:
        inhalt.append(
            karte(*[zeile(t, m) for t, m in zip(tutorials, marken, strict=True)], abstand=14)
        )
    if state.tutorial is None:  # im Tutorial schriebe der Schalter in die Beispieldaten
        inhalt.append(karte(schalter_zeile(state), abstand=0))
    return ft.View(
        route=ROUTE,
        appbar=ft.AppBar(title=ft.Text("Tutorials")),
        scroll=ft.ScrollMode.AUTO,
        padding=16,
        controls=[sicher(ft.Column(spacing=12, controls=inhalt), expand=False)],
    )


__all__ = ["ROUTE", "SCHALTER", "START", "schalter_zeile", "tutorials_view", "untertitel"]

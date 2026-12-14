"""Den Gurt nach einer Pause ohne Messung trennen (Ben, 14.12.2026: „Wenn nicht gemessen wird,
soll nach einer Pause von voreingestellten 10 Minuten der Gurt automatisch getrennt werden, damit
die Batterie geschont wird.“).

`wachen` läuft neben der Empfangsschleife, solange dieser Messlauf verbunden ist, und sieht alle
`PRUEF_TAKT_S` nach. **Gebraucht** wird der Gurt (`in_gebrauch`), wenn

- der Messlauf ihn braucht (`Messlauf.in_gebrauch`: Aufnahme, Beschleunigung angefordert,
  Vorabtest, Diagnosemodus),
- eine Einheit mit Messung oder Zählen läuft oder dafür bereitsteht,
- die Live-Ansicht vor Augen liegt (App sichtbar, oben `/live` oder der Reiter Messung → Live) —
  wer auf die Herzfrequenz schaut, misst, auch ohne Aufnahme.

Ist er die eingestellte Zeit (`HrvEinstellungen.gurt_trennen_min`, Vorgabe 10 min, „nie“
möglich) ununterbrochen ungebraucht, trennt `wachen` ihn wie der Knopf „Trennen“ der
Messansicht; damit endet auch der Vordergrunddienst. Eine Meldung sagt es, wenn kein Dialog
offen ist. Gerechnet wird in `core.gurt_leerlauf`.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from typing import Any, Final

import flet as ft

from trainingsapp.core.gurt_leerlauf import Leerlauf
from trainingsapp.ui import einheit as einheit_ui
from trainingsapp.ui.components.dialoge import dialog_offen

#: So oft sieht der Wächter nach (s) — getrennt wird also bis zu so viel später
PRUEF_TAKT_S: Final[float] = 15.0
#: Teile einer Einheit, die den Gurt brauchen
GURT_TEILE: Final[tuple[str, ...]] = ("hrv", "zaehlen")
#: Routen, in denen man live auf den Gurt schaut
LIVE_ROUTE: Final[str] = "/live"


def live_vor_augen(page: Any, state: Any) -> bool:
    """Liegt die Live-Ansicht sichtbar oben? (Display an, App vorn.)"""
    if not getattr(state, "im_vordergrund", True):
        return False
    ansichten = list(getattr(page, "views", None) or [])
    if not ansichten:
        return False
    oben = str(getattr(ansichten[-1], "route", "") or "")
    if oben == LIVE_ROUTE:
        return True
    # Die Hauptansicht mit dem Reiter „Messung“ → „Live“
    return (
        len(ansichten) == 1
        and getattr(state, "reiter", "") == "messung"
        and getattr(state, "messung_tab", 0) == 0
    )


def in_gebrauch(page: Any, state: Any, lauf: Any) -> bool:
    """Wird der Gurt gerade gebraucht? (Siehe Moduldocstring.)"""
    if getattr(lauf, "in_gebrauch", False):
        return True
    if any(einheit_ui.dabei(state, t) or einheit_ui.bereitgestellt(state, t) for t in GURT_TEILE):
        return True
    return live_vor_augen(page, state)


async def trennen(page: Any, state: Any, lauf: Any, minuten: int) -> None:
    """Wie der Knopf „Trennen“ — dazu eine Zeile im Diagnoseprotokoll und eine Meldung."""
    protokoll = getattr(getattr(lauf, "quelle", None), "protokoll", None)
    if protokoll is not None:
        protokoll.append(
            f"{time.strftime('%H:%M:%S')} Getrennt: {minuten} min ohne Messung (Akku schonen)"
        )
    await lauf.trennen()
    if getattr(state, "messlauf", None) is lauf:
        state.messlauf = None
    with contextlib.suppress(Exception):  # die App geht gerade zu
        state.neu_zeichnen()
    if not dialog_offen(page):
        name = getattr(lauf, "geraet_name", "") or "Gurt"
        with contextlib.suppress(Exception):
            page.show_dialog(
                ft.SnackBar(
                    ft.Text(
                        f"{name} getrennt — {minuten} min ohne Messung. Das schont den Akku "
                        "(Einstellungen → HRV-Messung)."
                    )
                )
            )


async def wachen(
    page: Any,
    state: Any,
    lauf: Any,
    *,
    takt_s: float = PRUEF_TAKT_S,
    uhr: Callable[[], float] = time.monotonic,
) -> None:
    """Solange ``lauf`` der verbundene Messlauf ist: nachsehen, ob er gebraucht wird, und nach
    der eingestellten Pause trennen. Die Einstellung wird bei jedem Blick neu gelesen — eine
    Änderung gilt sofort."""
    leerlauf = Leerlauf(grenze_s=0)
    while lauf.verbunden and getattr(state, "messlauf", None) is lauf:
        minuten = state.hrv_einstellungen().gurt_trennen_min
        leerlauf.grenze_s = minuten * 60
        if leerlauf.pruefen(uhr(), in_gebrauch=in_gebrauch(page, state, lauf)):
            await trennen(page, state, lauf, minuten)
            return
        await asyncio.sleep(takt_s)


__all__ = [
    "GURT_TEILE",
    "LIVE_ROUTE",
    "PRUEF_TAKT_S",
    "in_gebrauch",
    "live_vor_augen",
    "trennen",
    "wachen",
]

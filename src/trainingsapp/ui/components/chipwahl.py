"""Eine Wahl aus wenigen Möglichkeiten als Chips in einer Reihe — wie ein Auswahlfeld, nur
sichtbar auf einen Blick (Ben, 29.11.2026, P234: „Wert“ im Block „Übung machen“, Skizze A1).

``value`` ist der gewählte Schlüssel, ``options`` die Möglichkeiten (`ft.DropdownOption`, damit
Aufrufer und Tests sie wie bei einem Auswahlfeld lesen), ``on_select`` läuft nach einem Tipp.
``dazu``: Chips, die der Aufrufer selbst führt und die hinten in derselben Reihe stehen (etwa
„nur machen“). ``ruht``: Solange es ``True`` sagt, ist kein Chip der Wahl markiert — die Wahl
bleibt aber stehen und gilt wieder, sobald es ``False`` sagt.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from typing import Any

import flet as ft


class Chipwahl(ft.Row):
    """Chips in einer umbrechenden Reihe; genau einer ist gewählt (oder keiner)."""

    def __init__(
        self,
        *,
        label: str = "",
        data: Any = None,
        dazu: Sequence[ft.Control] = (),
        ruht: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(wrap=True, spacing=6, run_spacing=6, data=data)
        self.label = label
        self.options: list[ft.DropdownOption] = []
        self.value: str | None = None
        self.on_select: Callable[..., Any] | None = None
        self.dazu = list(dazu)
        self.ruht = ruht

    def zeichnen(self) -> None:
        """Die Chips aus ``options`` und ``value`` — nach jeder Änderung von außen rufen."""
        still = self.ruht() if self.ruht is not None else False
        self.controls = [
            *(
                ft.Chip(
                    label=ft.Text(str(o.text)),
                    selected=o.key == self.value and not still,
                    show_checkmark=True,
                    on_select=lambda _e=None, k=o.key: self.tippen(k),
                    data=(self.data, o.key),
                )
                for o in self.options
            ),
            *self.dazu,
        ]

    def tippen(self, key: Any) -> None:
        """Wie ein Tipp auf den Chip ``key``: wählen, zeichnen, ``on_select``."""
        self.value = None if key is None else str(key)
        self.zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            self.update()
        if self.on_select is not None:
            self.on_select(None)


__all__ = ["Chipwahl"]

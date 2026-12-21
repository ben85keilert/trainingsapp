"""Lage eines Controls auf dem Bildschirm als Flet-Service (nur in der gebauten App).

Flet meldet die Größe eines Controls, nicht seine Lage. Die Dart-Seite sucht das Widget, das
Flet für ein Control gebaut hat, und gibt sein Rechteck in Fensterkoordinaten zurück — für den
Lichtkegel der Tutorials (`docs/plan_tutorials.md` §6).

Regeln für Aufrufer (wie flet_ton):

- **Innerhalb von ``main(page)`` anlegen**, an ``page.services`` hängen und eine
  **starke Referenz halten** — Flet entfernt Dienste, auf die niemand mehr zeigt.
- **Fehler:** Wirft die Dart-Seite, kommt ein ``RuntimeError`` an; läuft die
  Python-Frist ab, ``TimeoutError``. Wer misst, fängt beides und zeichnet ohne Lage.
"""

import sys
from collections.abc import Sequence

import flet as ft

#: Frist (s) auf der Python-Seite — Rollen dauert auf der Dart-Seite bis 0,25 s
_FRIST = 3.0

Rechteck = tuple[float, float, float, float]


@ft.control("FletLage")
class FletLage(ft.Service):
    """Misst, wo Controls auf dem Bildschirm liegen."""

    async def messen(
        self, controls: Sequence[ft.Control], *, zeigen: bool = False
    ) -> list[Rechteck | None]:
        """Je Control ``(x, y, breite, hoehe)`` in logischen Pixeln des Fensters — ``None``
        für eines, das gerade nicht gebaut ist. ``zeigen`` rollt das erste Control vorher in
        den sichtbaren Bereich."""
        antwort = await self._invoke_method(
            "messen",
            {"ids": [c._i for c in controls], "zeigen": bool(zeigen)},
            timeout=_FRIST,
        )
        lagen: list[Rechteck | None] = []
        for roh in antwort if isinstance(antwort, list) else []:
            if isinstance(roh, list | tuple) and len(roh) == 4:
                lagen.append((float(roh[0]), float(roh[1]), float(roh[2]), float(roh[3])))
            else:
                lagen.append(None)
        lagen += [None] * (len(controls) - len(lagen))
        return lagen[: len(controls)]


def verfuegbar(page: ft.Page) -> bool:
    """Nur die gebaute App und die gebaute Web-Fassung enthalten den Dart-Teil.

    Gebaute Web-Fassung: Python läuft selbst im Browser (Pyodide). Als Flet-Web-Server und in
    der Desktop-Vorschau hat die App einen fertigen Client ohne eigene Erweiterungen. Auch
    ``flet run --android`` (Flet-App am Handy) meldet Android, hat die Erweiterung aber nicht
    — dort läuft die Frist ab, und der Aufrufer zeichnet ohne Lage.
    """
    if sys.platform == "emscripten":
        return True
    return page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS) and not page.web

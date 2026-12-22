"""Lage eines Controls auf dem Bildschirm und die Sperrschicht der Tutorials als
Flet-Service (nur in der gebauten App).

Flet meldet die Größe eines Controls, nicht seine Lage. Die Dart-Seite sucht das Widget, das
Flet für ein Control gebaut hat, und gibt sein Rechteck in Fensterkoordinaten zurück. Dazu
legt sie auf Wunsch eine Abdunklung über die **ganze** App, die Tipps nur an zwei Stellen
durchlässt (`sperren`) — Flets ``page.overlay`` liegt im Körper der Ansicht und erreicht
Titelleiste, Navigationsleiste und runden Knopf nicht (`docs/plan_tutorials.md` §6).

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

    async def sperren(
        self,
        ziel: ft.Control | None,
        blase: ft.Control,
        *,
        anteil: Sequence[float] = (0.0, 0.0, 1.0, 1.0),
        durchlass: bool = False,
        radius: float = 14.0,
    ) -> bool:
        """Legt die Sperrschicht über die ganze App: abgedunkelt bis auf ein Loch um ``ziel``
        (``anteil``: ein Teil davon, je 0–1) und die Stelle von ``blase``. Tipps kommen nur
        an der Blase an — mit ``durchlass`` auch am Ziel. Ein neuer Aufruf zieht die Schicht
        um. ``True``, wenn sie steht und die Blase gefunden ist; sonst sperrt sie nichts."""
        antwort = await self._invoke_method(
            "sperren",
            {
                "ziel": ziel._i if ziel is not None else None,
                "blase": blase._i,
                "anteil": [float(a) for a in anteil],
                "durchlass": bool(durchlass),
                "radius": float(radius),
            },
            timeout=_FRIST,
        )
        return antwort is True

    async def entsperren(self) -> None:
        """Nimmt die Sperrschicht weg (nichts passiert, wenn keine steht)."""
        await self._invoke_method("entsperren", {}, timeout=_FRIST)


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

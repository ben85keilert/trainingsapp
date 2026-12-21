"""Tutorials — Rundgänge durch die laufende App, als Daten (Ben, 21.12.2026).

Vertrag: `docs/plan_tutorials.md`. Ein Tutorial ist eine TOML-Datei unter `data/tutorials/`:
Kopf (``id``, ``titel``, ``text``, ``minuten``) und eine Folge von Schritten. Ein Schritt sagt,
**wo** er steht (Route, Reiter), **worauf** er zeigt (ein Ankerpunkt, den die Ansicht beim Bauen
anmeldet), **wie** (Lichtkegel oder Rahmen) und **was** er sagt. Je Schritt steht kein Code:
Ein neues Tutorial ist eine neue Datei; nur ein neuer Ankerpunkt ist eine Zeile in der Ansicht.

Die zwei Arten (Ben: „je Schritt“):

- `KEGEL` — alles außer dem Ziel ist abgedunkelt, eine Blase zeigt darauf; die App darunter
  nimmt keine Tipps an. Für Schritte, die nur erklären.
- `RAHMEN` — ein Rahmen um das Ziel und ein Textband; die App bleibt bedienbar. Für Schritte
  zum Selbst-Ausprobieren. Mit ``weiter`` (eine Route) geht der Schritt von selbst weiter,
  sobald die Person dort angekommen ist.

Gespielt wird mit Beispieldaten in einer eigenen Datenbank (`data/tutorial_daten.py`,
`ui/tutorial.py`) — die Daten der Person bleiben unberührt. Routen dürfen Platzhalter tragen
(``/plan/{morgenrunde}``), die Beispieldaten nennen die IDs dazu.

Nichts wird still eingesetzt: Eine Datei mit unbekannter Art, fehlendem Text oder unbekanntem
Schlüssel ist ein Fehler (`lesen` wirft `ValueError` mit der Stelle).
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

KEGEL = "kegel"
RAHMEN = "rahmen"
ARTEN = (KEGEL, RAHMEN)
OBEN = "oben"
UNTEN = "unten"
LAGEN = (OBEN, UNTEN)
#: Die Reiter der Hauptansicht, die ein Schritt nennen darf (`ui/app.py`)
REITER = ("heute", "uebungen", "messung", "verlauf")

TUTORIAL_ORDNER = Path(__file__).parent.parent / "data" / "tutorials"

_SCHRITT_FELDER = {"text", "anker", "art", "route", "reiter", "band", "weiter"}
_KOPF_FELDER = {"id", "titel", "text", "minuten", "schritt"}


@dataclass(frozen=True, slots=True)
class Schritt:
    """Ein Schritt eines Tutorials."""

    text: str
    #: Name des Ankerpunkts — leer: der Schritt zeigt auf nichts (nur Text)
    anker: str = ""
    art: str = KEGEL
    #: Route, auf der der Schritt steht — leer: wie der Schritt davor
    route: str = ""
    #: Reiter der Hauptansicht (nur auf ``/``) — leer: wie der Schritt davor
    reiter: str = ""
    #: Wo Band oder Blase stehen, solange die Lage des Ziels nicht gemessen ist
    band: str = UNTEN
    #: Route, bei deren Erreichen der Schritt von selbst weitergeht (nur `RAHMEN`)
    weiter: str = ""


@dataclass(frozen=True, slots=True)
class Tutorial:
    id: str
    titel: str
    #: Eine Zeile für die Liste in den Einstellungen
    text: str
    #: Ungefähre Dauer in Minuten, für die Liste
    minuten: int
    schritte: tuple[Schritt, ...]

    def ort(self, index: int, platzhalter: Mapping[str, str] | None = None) -> tuple[str, str]:
        """``(Route, Reiter)``, auf denen Schritt ``index`` steht.

        Die Route gilt weiter, bis ein Schritt eine andere nennt; der Reiter gilt nur auf
        ``/`` und fällt mit jeder anderen Route weg. Ohne Angabe: ``/`` und „heute“.

        >>> t = Tutorial("x", "X", "", 1, (Schritt("a"), Schritt("b", route="/plan/{p}"),
        ...     Schritt("c"), Schritt("d", route="/", reiter="uebungen"), Schritt("e")))
        >>> [t.ort(i, {"p": "7"}) for i in range(5)]
        [('/', 'heute'), ('/plan/7', ''), ('/plan/7', ''), ('/', 'uebungen'), ('/', 'uebungen')]
        """
        route, reiter = "/", "heute"
        for s in self.schritte[: index + 1]:
            if s.route and s.route != route:
                route, reiter = s.route, "heute" if s.route == "/" else ""
            if s.reiter and route == "/":
                reiter = s.reiter
        return einsetzen(route, platzhalter), reiter


def einsetzen(route: str, platzhalter: Mapping[str, str] | None) -> str:
    """Platzhalter einer Route füllen — ein unbekannter ist ein Fehler.

    >>> einsetzen("/plan/{morgenrunde}", {"morgenrunde": "abc"})
    '/plan/abc'
    """
    if "{" not in route:
        return route
    try:
        return route.format_map(dict(platzhalter or {}))
    except KeyError as fehler:
        raise ValueError(f"Route {route!r}: Platzhalter {fehler} unbekannt") from fehler


def erreicht(ziel: str, route: str, platzhalter: Mapping[str, str] | None = None) -> bool:
    """Ist ``route`` das Ziel eines Schritts mit ``weiter``? Ein ``*`` am Ende lässt alles
    darunter gelten.

    >>> erreicht("/plan/{p}", "/plan/7", {"p": "7"}), erreicht("/plan/*", "/plan/7/x")
    (True, True)
    >>> erreicht("", "/"), erreicht("/plan/7", "/plan/8")
    (False, False)
    """
    if not ziel:
        return False
    ziel = einsetzen(ziel, platzhalter)
    ist = route.rstrip("/") or "/"
    if ziel.endswith("*"):
        return ist.startswith(ziel[:-1])
    return ist == (ziel.rstrip("/") or "/")


def lesen(roh: Mapping[str, Any], quelle: str = "") -> Tutorial:
    """Ein Tutorial aus den Daten einer TOML-Datei — oder `ValueError` mit der Stelle.

    >>> t = lesen({"id": "a", "titel": "A", "text": "kurz", "minuten": 2,
    ...     "schritt": [{"text": "Hallo", "anker": "heute.kopf"}]})
    >>> t.schritte[0].art, t.schritte[0].band
    ('kegel', 'unten')
    >>> lesen({"id": "a", "titel": "A", "text": "", "minuten": 1, "schritt": [{"art": "x"}]})
    Traceback (most recent call last):
        ...
    ValueError: a, Schritt 1: „text“ fehlt
    """
    wo = quelle or str(roh.get("id") or "Tutorial")
    if fremd := set(roh) - _KOPF_FELDER:
        raise ValueError(f"{wo}: unbekannte Angabe {sorted(fremd)[0]!r}")
    for feld in ("id", "titel"):
        if not isinstance(roh.get(feld), str) or not roh[feld].strip():
            raise ValueError(f"{wo}: „{feld}“ fehlt")
    wo = quelle or roh["id"]
    minuten = roh.get("minuten")
    if not isinstance(minuten, int) or isinstance(minuten, bool) or minuten < 1:
        raise ValueError(f"{wo}: „minuten“ fehlt (ganze Zahl ab 1)")
    schritte_roh = roh.get("schritt")
    if not isinstance(schritte_roh, list) or not schritte_roh:
        raise ValueError(f"{wo}: kein Schritt")
    schritte: list[Schritt] = []
    for nr, s in enumerate(schritte_roh, start=1):
        hier = f"{wo}, Schritt {nr}"
        if not isinstance(s, Mapping):
            raise ValueError(f"{hier}: kein Schritt")
        if fremd := set(s) - _SCHRITT_FELDER:
            raise ValueError(f"{hier}: unbekannte Angabe {sorted(fremd)[0]!r}")
        for feld, wert in s.items():
            if not isinstance(wert, str):
                raise ValueError(f"{hier}: „{feld}“ ist kein Text")
        text = " ".join(s.get("text", "").split())
        if not text:
            raise ValueError(f"{hier}: „text“ fehlt")
        art = s.get("art", KEGEL)
        if art not in ARTEN:
            raise ValueError(f"{hier}: Art {art!r} gibt es nicht ({', '.join(ARTEN)})")
        band = s.get("band", UNTEN)
        if band not in LAGEN:
            raise ValueError(f"{hier}: Band {band!r} gibt es nicht ({', '.join(LAGEN)})")
        reiter = s.get("reiter", "")
        if reiter and reiter not in REITER:
            raise ValueError(f"{hier}: Reiter {reiter!r} gibt es nicht ({', '.join(REITER)})")
        weiter = s.get("weiter", "")
        if weiter and art != RAHMEN:
            raise ValueError(f"{hier}: „weiter“ geht nur mit dem Rahmen — der Lichtkegel sperrt")
        if weiter and nr == len(schritte_roh):
            raise ValueError(f"{hier}: „weiter“ am letzten Schritt führt nirgends hin")
        for feld in ("route", "weiter"):
            if s.get(feld) and not s[feld].startswith("/"):
                raise ValueError(f"{hier}: „{feld}“ beginnt nicht mit „/“")
        schritte.append(
            Schritt(
                text=text,
                anker=s.get("anker", "").strip(),
                art=art,
                route=s.get("route", "").strip(),
                reiter=reiter,
                band=band,
                weiter=weiter.strip(),
            )
        )
    return Tutorial(
        id=roh["id"].strip(),
        titel=roh["titel"].strip(),
        text=" ".join(str(roh.get("text") or "").split()),
        minuten=minuten,
        schritte=tuple(schritte),
    )


def laden(ordner: Path = TUTORIAL_ORDNER) -> list[Tutorial]:
    """Alle Tutorials des Ordners, in der Reihenfolge der Dateinamen (``01_….toml``).

    Wirft bei einer kaputten Datei — die mitgelieferten prüft `tests/test_tutorial.py`; wer
    zur Laufzeit lädt (`ui/views/tutorials.py`), fängt den Fehler und zeigt ihn.
    """
    tutorials: list[Tutorial] = []
    ids: set[str] = set()
    for datei in sorted(ordner.glob("*.toml")):
        try:
            roh = tomllib.loads(datei.read_text(encoding="utf-8"))
        except (OSError, ValueError) as fehler:
            raise ValueError(f"{datei.name}: {fehler}") from fehler
        t = lesen(roh, datei.name)
        if t.id in ids:
            raise ValueError(f"{datei.name}: die ID {t.id!r} gibt es schon")
        ids.add(t.id)
        tutorials.append(t)
    return tutorials


@dataclass(slots=True)
class Lauf:
    """Wo die Person in einem Tutorial steht."""

    tutorial: Tutorial
    index: int = 0

    @property
    def schritt(self) -> Schritt:
        return self.tutorial.schritte[self.index]

    @property
    def erster(self) -> bool:
        return self.index == 0

    @property
    def letzter(self) -> bool:
        return self.index == len(self.tutorial.schritte) - 1

    def kopf(self) -> str:
        """Die Zeile über dem Text.

        >>> Lauf(Tutorial("x", "X", "", 1, (Schritt("a"), Schritt("b")))).kopf()
        'Tutorial · Schritt 1 von 2 · Beispieldaten'
        """
        return (
            f"Tutorial · Schritt {self.index + 1} von {len(self.tutorial.schritte)} · Beispieldaten"
        )

    def weiter(self) -> bool:
        """Zum nächsten Schritt — ``False`` am Ende (dann ist das Tutorial durch)."""
        if self.letzter:
            return False
        self.index += 1
        return True

    def zurueck(self) -> bool:
        if self.erster:
            return False
        self.index -= 1
        return True


Rechteck = tuple[float, float, float, float]


def kegel_lage(lage: Rechteck | None, raum: Rechteck) -> tuple[Rechteck | None, bool, float]:
    """Rechnet für den Lichtkegel: das Loch im Raum des Overlays (etwas größer als das Ziel,
    auf den Raum beschnitten), ob die Blase **unter** dem Loch steht, und wo ihre Spitze sitzt
    (x im Raum).

    >>> kegel_lage((100, 50, 80, 40), (0, 0, 400, 800))
    ((94, 44, 92, 52), True, 140.0)
    >>> kegel_lage((300, 700, 80, 60), (0, 0, 400, 800))[1:]
    (False, 340.0)
    >>> kegel_lage(None, (0, 0, 400, 800))
    (None, True, 200.0)
    >>> kegel_lage((0, 900, 50, 50), (0, 0, 400, 800))[0] is None
    True
    """
    breite, hoehe = raum[2], raum[3]
    if lage is None:
        return None, True, breite / 2
    luft = 6.0
    links = max(0.0, lage[0] - raum[0] - luft)
    oben = max(0.0, lage[1] - raum[1] - luft)
    rechts = min(breite, lage[0] - raum[0] + lage[2] + luft)
    unten = min(hoehe, lage[1] - raum[1] + lage[3] + luft)
    if rechts - links < 8 or unten - oben < 8:
        return None, True, breite / 2  # das Ziel liegt außerhalb des Bildschirms
    loch = (links, oben, rechts - links, unten - oben)
    mitte_x = min(max(links + (rechts - links) / 2, 36.0), breite - 36.0)
    return _ganz(loch), oben + (unten - oben) / 2 < hoehe / 2, mitte_x


def _ganz(r: Rechteck) -> Rechteck:
    """Ganze Zahlen bleiben ganze Zahlen (für lesbare Doctests und scharfe Kanten)."""
    return tuple(int(v) if float(v).is_integer() else v for v in r)  # type: ignore[return-value]


__all__ = [
    "ARTEN",
    "KEGEL",
    "LAGEN",
    "OBEN",
    "RAHMEN",
    "REITER",
    "TUTORIAL_ORDNER",
    "UNTEN",
    "Lauf",
    "Rechteck",
    "Schritt",
    "Tutorial",
    "einsetzen",
    "erreicht",
    "kegel_lage",
    "laden",
    "lesen",
]

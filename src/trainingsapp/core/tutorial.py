"""Tutorials — Rundgänge durch die laufende App, als Daten (Ben, 21./22.12.2026).

Vertrag: `docs/plan_tutorials.md`. Ein Tutorial ist eine TOML-Datei unter `data/tutorials/`:
Kopf (``id``, ``titel``, ``text``, ``minuten``) und eine Folge von Schritten. Ein Schritt sagt,
**wo** er steht (Route, Reiter, Unterreiter — und wie dieser Ort für die Person heißt),
**worauf** er zeigt (ein Ankerpunkt, den die Ansicht beim Bauen anmeldet), **wie gesperrt** die
App dabei ist und **was** er sagt. Je Schritt steht kein Code: Ein neues Tutorial ist eine neue
Datei; nur ein neuer Ankerpunkt ist eine Zeile in der Ansicht.

Drei Arten, drei Stufen der Sperre (Ben, 22.12.2026: „ermögliche das Blockieren der View wo
nötig. Die Orientierung muss erhalten bleiben“):

- `KEGEL` — alles gesperrt. Abgedunkelt bis auf das Ziel, eine Blase erklärt es. Zum Lesen.
- `ZIEL` — geführt: abgedunkelt wie der Lichtkegel, aber **das Ziel lässt den Tipp durch**,
  sonst reagiert nichts. Für jeden Wechsel des Orts: Die Person tippt selbst und weiß danach,
  wie sie hingekommen ist. Der Schritt geht weiter, sobald die App dort ist, wo der nächste
  Schritt steht; „Für mich tippen“ bringt sie hin.
- `FREI` — ein Rahmen um das Ziel und ein Textband, die App bleibt ganz bedienbar. Nur, wo
  man etwas eingeben oder ausprobieren soll. Verlässt die Person dabei den Ort des Schritts,
  bietet das Band den Rückweg an (``auch`` nennt Routen, die noch dazugehören). Mit ``weiter``
  (eine Route) geht der Schritt von selbst weiter, sobald die Person dort angekommen ist.

Gespielt wird mit Beispieldaten in einer eigenen Datenbank (`ui/tutorial_daten.py`,
`ui/tutorial.py`) — die Daten der Person bleiben unberührt. Routen dürfen Platzhalter tragen
(``/plan/{morgenrunde}``), die Beispieldaten nennen die IDs dazu.

Nichts wird still eingesetzt: Eine Datei mit unbekannter Art, fehlendem Text oder unbekanntem
Schlüssel ist ein Fehler (`lesen` wirft `ValueError` mit der Stelle).
"""

from __future__ import annotations

import tomllib
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

KEGEL = "kegel"
ZIEL = "ziel"
FREI = "frei"
ARTEN = (KEGEL, ZIEL, FREI)
OBEN = "oben"
UNTEN = "unten"
LAGEN = (OBEN, UNTEN)
#: Die Reiter der Hauptansicht, die ein Schritt nennen darf (`ui/app.py`)
REITER = ("heute", "uebungen", "messung", "verlauf")
#: Die Unterreiter je Reiter, in der Reihenfolge der Oberfläche — der Platz in der Liste ist
#: der Wert von ``AppState.<reiter>_tab`` (`views/uebungen.py`, `messung.py`, `verlauf.py`)
TABS: dict[str, tuple[str, ...]] = {
    "uebungen": ("katalog", "plaene", "kurse"),
    "messung": ("live", "gps", "aufzeichnungen"),
    "verlauf": ("tage", "uebungen", "zum_tag", "notizen"),
}

TUTORIAL_ORDNER = Path(__file__).parent.parent / "data" / "tutorials"

_SCHRITT_FELDER = {
    "text", "anker", "art", "route", "reiter", "tab", "ort", "band", "weiter", "auch"
}  # fmt: skip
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
    #: Unterreiter des Reiters (`TABS`) — leer: wie der Schritt davor
    tab: str = ""
    #: Wie der Ort für die Person heißt („Übungen › Pläne“) — leer: wie der Schritt davor
    ort: str = ""
    #: Wo Band oder Blase stehen, solange die Lage des Ziels nicht gemessen ist
    band: str = UNTEN
    #: Route, bei deren Erreichen der Schritt von selbst weitergeht (nur `FREI`)
    weiter: str = ""
    #: Route (``*`` am Ende erlaubt), die beim freien Ausprobieren noch zum Schritt gehört
    auch: str = ""


class Ort(NamedTuple):
    """Wo ein Schritt steht — und wo die App gerade ist (`ui/tutorial.py`)."""

    route: str
    #: nur auf ``/``, sonst leer
    reiter: str = ""
    #: nur, wenn der Schritt einen nennt (oder geerbt hat), sonst leer = gleichgültig
    tab: str = ""

    def passt(self, app: Ort) -> bool:
        """Steht die App (``app``) dort, wo dieser Schritt steht?

        >>> Ort("/", "uebungen").passt(Ort("/", "uebungen", "plaene"))
        True
        >>> Ort("/", "uebungen", "kurse").passt(Ort("/", "uebungen", "plaene"))
        False
        >>> Ort("/plan/7").passt(Ort("/plan/7/")), Ort("/", "heute").passt(Ort("/einstellungen"))
        (True, False)
        """
        if (self.route.rstrip("/") or "/") != (app.route.rstrip("/") or "/"):
            return False
        if self.reiter and self.reiter != app.reiter:
            return False
        return not self.tab or self.tab == app.tab


@dataclass(frozen=True, slots=True)
class Tutorial:
    id: str
    titel: str
    #: Eine Zeile für die Liste in den Einstellungen
    text: str
    #: Ungefähre Dauer in Minuten, für die Liste
    minuten: int
    schritte: tuple[Schritt, ...]

    def ort(self, index: int, platzhalter: Mapping[str, str] | None = None) -> Ort:
        """Wo Schritt ``index`` steht.

        Die Route gilt weiter, bis ein Schritt eine andere nennt; der Reiter gilt nur auf
        ``/`` und fällt mit jeder anderen Route weg, der Unterreiter fällt mit jedem anderen
        Reiter weg. Ohne Angabe: ``/`` und „heute“.

        >>> t = Tutorial("x", "X", "", 1, (Schritt("a"), Schritt("b", route="/plan/{p}"),
        ...     Schritt("c"), Schritt("d", route="/", reiter="uebungen", tab="plaene"),
        ...     Schritt("e"), Schritt("f", reiter="messung")))
        >>> [tuple(t.ort(i, {"p": "7"})) for i in range(3)]
        [('/', 'heute', ''), ('/plan/7', '', ''), ('/plan/7', '', '')]
        >>> [tuple(t.ort(i)) for i in range(3, 6)]
        [('/', 'uebungen', 'plaene'), ('/', 'uebungen', 'plaene'), ('/', 'messung', '')]
        """
        roh = self._ort_roh(index)
        return Ort(einsetzen(roh.route, platzhalter), roh.reiter, roh.tab)

    def _ort_roh(self, index: int) -> Ort:
        route, reiter, tab = "/", "heute", ""
        for s in self.schritte[: index + 1]:
            if s.route and s.route != route:
                route, reiter, tab = s.route, "heute" if s.route == "/" else "", ""
            if s.reiter and route == "/" and s.reiter != reiter:
                reiter, tab = s.reiter, ""
            if s.tab and route == "/":
                tab = s.tab
        return Ort(route, reiter, tab)

    def ortszeile(self, index: int) -> str:
        """Wie der Ort von Schritt ``index`` für die Person heißt — der letzte genannte.

        >>> t = Tutorial("x", "X", "", 1, (Schritt("a", ort="Heute"), Schritt("b"),
        ...     Schritt("c", ort="Übungen › Pläne")))
        >>> [t.ortszeile(i) for i in range(3)]
        ['Heute', 'Heute', 'Übungen › Pläne']
        """
        return next((s.ort for s in reversed(self.schritte[: index + 1]) if s.ort), "")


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
    ...     "schritt": [{"text": "Hallo", "anker": "heute.kopf", "ort": "Heute"}]})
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
    route_bisher, reiter_bisher = "/", "heute"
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
        for feld in ("weiter", "auch"):
            if s.get(feld) and art != FREI:
                raise ValueError(f"{hier}: „{feld}“ geht nur mit „frei“ — sonst ist gesperrt")
        if weiter and nr == len(schritte_roh):
            raise ValueError(f"{hier}: „weiter“ am letzten Schritt führt nirgends hin")
        for feld in ("route", "weiter", "auch"):
            if s.get(feld) and not s[feld].startswith("/"):
                raise ValueError(f"{hier}: „{feld}“ beginnt nicht mit „/“")
        if art == ZIEL and not s.get("anker", "").strip():
            raise ValueError(f"{hier}: ein geführter Schritt braucht ein Ziel („anker“)")
        if nr == 1 and not s.get("ort", "").strip():
            raise ValueError(f"{hier}: „ort“ fehlt — der erste Schritt sagt, wo man ist")
        # der Ort bis hierher, für die Prüfung des Unterreiters
        if s.get("route") and s["route"] != route_bisher:
            route_bisher, reiter_bisher = s["route"], "heute" if s["route"] == "/" else ""
        if reiter and route_bisher == "/":
            reiter_bisher = reiter
        if reiter and route_bisher != "/":
            raise ValueError(f"{hier}: einen Reiter gibt es nur auf der Route „/“")
        tab = s.get("tab", "")
        if tab and tab not in TABS.get(reiter_bisher, ()):
            moeglich = ", ".join(TABS.get(reiter_bisher, ())) or "keine"
            raise ValueError(
                f"{hier}: Unterreiter {tab!r} gibt es unter {reiter_bisher or route_bisher!r} "
                f"nicht ({moeglich})"
            )
        schritte.append(
            Schritt(
                text=text,
                anker=s.get("anker", "").strip(),
                art=art,
                route=s.get("route", "").strip(),
                reiter=reiter,
                tab=tab,
                ort=" ".join(s.get("ort", "").split()),
                band=band,
                weiter=weiter.strip(),
                auch=s.get("auch", "").strip(),
            )
        )
    tutorial = Tutorial(
        id=roh["id"].strip(),
        titel=roh["titel"].strip(),
        text=" ".join(str(roh.get("text") or "").split()),
        minuten=minuten,
        schritte=tuple(schritte),
    )
    for nr, s in enumerate(schritte, start=1):
        if s.art != ZIEL:
            continue
        hier = f"{wo}, Schritt {nr}"
        if nr == len(schritte):
            raise ValueError(f"{hier}: ein geführter Schritt am Ende führt nirgends hin")
        # ohne Platzhalter verglichen: Die Beispieldaten kennt erst die Oberfläche
        von, nach = tutorial._ort_roh(nr - 1), tutorial._ort_roh(nr)
        if (von.route, von.reiter) != (nach.route, nach.reiter):
            continue
        if not von.tab or von.tab == nach.tab:
            raise ValueError(
                f"{hier}: ein geführter Schritt führt an einen anderen Ort — Schritt {nr + 1} "
                "steht am selben (anderes „route“, „reiter“ oder „tab“; führt er zu einem "
                "Unterreiter, nennt auch dieser Schritt seinen)"
            )
    return tutorial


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

    @property
    def nummer(self) -> int:
        """Der Schritt, ab 1."""
        return self.index + 1

    @property
    def anzahl(self) -> int:
        return len(self.tutorial.schritte)

    @property
    def ortszeile(self) -> str:
        return self.tutorial.ortszeile(self.index)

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
#: Ein Teil eines Ankers: Anteile ``(links, oben, breite, hoehe)`` seines Rechtecks, je 0–1
Anteil = tuple[float, float, float, float]
GANZ: Anteil = (0.0, 0.0, 1.0, 1.0)
#: So viel Luft lässt das Loch um das Ziel (px) — dieselbe Zahl steht in der Dart-Seite
LUFT = 6.0


def teil(lage: Rechteck, anteil: Anteil) -> Rechteck:
    """Der Teil eines gemessenen Rechtecks — ein Reiter einer Leiste, die als Ganzes ein
    Control ist.

    >>> teil((0, 780, 412, 80), (0.25, 0, 0.25, 1))
    (103.0, 780.0, 103.0, 80.0)
    """
    x, y, b, h = lage
    return (
        float(x + b * anteil[0]),
        float(y + h * anteil[1]),
        float(b * anteil[2]),
        float(h * anteil[3]),
    )


def blase_lage(
    ziel: Rechteck | None,
    koerper: Rechteck,
    *,
    blase: float = 210.0,
    rand: float = 8.0,
    unten_frei: float = 8.0,
) -> tuple[float | None, float | None]:
    """Wo die Blase im Körper der Ansicht steht: ``(oben, unten)`` — genau eines ist gesetzt,
    der Abstand zum oberen bzw. unteren Rand des Körpers.

    Sie steht unter dem Ziel oder darüber, wo mehr Platz ist; ein Ziel außerhalb des Körpers
    (Titelleiste, Navigationsleiste) schiebt sie an dessen Rand. Sie bleibt immer im Körper:
    Ist das Ziel so groß, dass daneben kein Platz für sie ist (``blase``: ihre ungefähre
    Höhe), liegt sie über seinem Rand. ``unten_frei``: so viel bleibt unten mindestens frei
    (der runde Knopf). Ohne Ziel steht sie im oberen Drittel.

    >>> blase_lage((12, 120, 388, 40), (0, 64, 412, 716))      # Ziel oben → darunter
    (116.0, None)
    >>> blase_lage((12, 600, 388, 60), (0, 64, 412, 716))      # Ziel unten → darüber
    (None, 200.0)
    >>> blase_lage((103, 780, 103, 80), (0, 64, 412, 716), unten_frei=96)   # Navigation
    (None, 96.0)
    >>> blase_lage((372, 8, 40, 40), (0, 64, 412, 716))        # Zahnrad in der Titelleiste
    (8.0, None)
    >>> blase_lage((12, 100, 388, 600), (0, 64, 412, 716))     # sehr groß → über seinem Rand
    (498.0, None)
    >>> blase_lage(None, (0, 64, 412, 716))
    (215.0, None)
    """
    oben_k, hoehe = koerper[1], koerper[3]
    if ziel is None:
        return float(round(hoehe * 0.3)), None
    abstand = LUFT + 14.0
    unter_ziel = ziel[1] + ziel[3] + abstand - oben_k  # dort begänne die Blase darunter
    ueber_ziel = oben_k + hoehe - (ziel[1] - abstand)  # so weit vom unteren Rand darüber
    platz_unten = hoehe - unten_frei - unter_ziel
    platz_oben = hoehe - rand - ueber_ziel
    if platz_unten >= platz_oben:
        return float(max(rand, min(unter_ziel, hoehe - unten_frei - blase))), None
    return None, float(max(unten_frei, min(ueber_ziel, hoehe - rand - blase)))


def naechstes(
    tutorials: Sequence[Tutorial], gesehen: Collection[str], nach: str = ""
) -> Tutorial | None:
    """Welches Tutorial als Nächstes dran ist: das erste noch nicht durchgegangene hinter
    ``nach`` (ID), sonst das erste überhaupt — ``None``, wenn alle durch sind.

    >>> ts = [Tutorial(i, i.upper(), "", 1, (Schritt("x"),)) for i in "abc"]
    >>> naechstes(ts, set()).id, naechstes(ts, {"a"}, "a").id, naechstes(ts, {"a", "c"}, "c").id
    ('a', 'b', 'b')
    >>> naechstes(ts, {"a", "b", "c"}, "a") is None
    True
    """
    offen = [t for t in tutorials if t.id not in gesehen]
    ids = [t.id for t in tutorials]
    stelle = ids.index(nach) if nach in ids else -1
    return next((t for t in offen if ids.index(t.id) > stelle), offen[0] if offen else None)


__all__ = [
    "ARTEN",
    "FREI",
    "GANZ",
    "KEGEL",
    "LAGEN",
    "LUFT",
    "OBEN",
    "REITER",
    "TABS",
    "TUTORIAL_ORDNER",
    "UNTEN",
    "ZIEL",
    "Anteil",
    "Lauf",
    "Ort",
    "Rechteck",
    "Schritt",
    "Tutorial",
    "blase_lage",
    "einsetzen",
    "erreicht",
    "laden",
    "lesen",
    "naechstes",
    "teil",
]

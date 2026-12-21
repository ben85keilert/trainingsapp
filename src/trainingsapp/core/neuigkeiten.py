"""Neuigkeiten auf der Startseite — einmal gezeigt, je Zeile wegklickbar (Ben, 21.12.2026).

Vertrag: `docs/plan_tutorials.md` §2. Der Block unter „Heute“ fragt **Quellen**; jede liefert
Einträge mit einem **festen Schlüssel**, der den Stand enthält (Paket und Version, App-Version).
Weggeklickt heißt: Der Schlüssel ist gemerkt (`weg_lesen`, `weg_merken`) — derselbe Stand
erscheint nie wieder, ein neuer (höhere Version) schon. Die App bleibt allgemein: Was eine Zeile
sagt, bringt ihre Quelle mit (das Paket seinen Text, die App ihre Datei `data/neu.toml`), im Code
steht kein Inhalt für eine bestimmte Person.

Die Quellen:

==================  =============================================  =========================
Art                 woher                                          Schlüssel
==================  =============================================  =========================
`TUTORIAL`          der Schalter „Auf der Startseite zeigen“       ``tutorials``
`MITTEILUNG`        `Paket.neuigkeiten` eines privaten Pakets      ``paket:<id>:<version>``
`PAKET`             `Paket.neuigkeiten` eines installierten        ``paket:<id>:<version>``
`NEU`               Pakete der Quellen, die nicht installiert sind  ``neu:<id>``
`APP`               `data/neu.toml`, Eintrag der laufenden Version  ``app:<version>``
==================  =============================================  =========================

Der Verweis auf die Tutorials ist die Ausnahme: Er bleibt, solange der Schalter an ist; sein
Haken stellt den Schalter aus (die Oberfläche, nicht dieses Modul).

Keine neue Netzverbindung: `NEU` liest, was die Prüfung der Paketquellen beim Start schon
geholt hat (`core/paketquelle.Pruefung`). Der Text eines Pakets ist der Text seiner Autorin —
die App zeigt ihn, sie deutet und ergänzt nichts (`docs/recht/00_zweckbestimmung.md`).
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from trainingsapp.core.paketversion import version_text

TUTORIAL = "tutorial"
MITTEILUNG = "mitteilung"
PAKET = "paket"
NEU = "neu"
APP = "app"

#: Schlüssel des Verweises auf die Tutorials — er hat keinen Stand
TUTORIAL_SCHLUESSEL = "tutorials"
#: Wohin der Verweis führt (`ui/views/tutorials.py`)
TUTORIAL_ROUTE = "/einstellungen/tutorials"
#: So viele weggeklickte Schlüssel bleiben gemerkt (die jüngsten)
WEG_GRENZE = 300
#: Was die App zu ihren Versionen sagt — eine Zeile je Version, von Hand gepflegt
NEU_DATEI = Path(__file__).parent.parent / "data" / "neu.toml"


@dataclass(frozen=True, slots=True)
class Neuigkeit:
    """Eine Zeile des Blocks."""

    schluessel: str
    art: str
    titel: str
    text: str
    #: Route, zu der ein Tipp auf die Zeile führt — ``None``: die Zeile führt nirgends hin
    ziel: str | None = None


def _kurz(text: str, laenge: int = 280) -> str:
    """Ein Text in einer Zeile Fließtext, höchstens ``laenge`` Zeichen.

    >>> _kurz("  Neu:\\n Kurs  A ")
    'Neu: Kurs A'
    >>> len(_kurz("x" * 400))
    280
    """
    glatt = " ".join(str(text).split())
    return glatt if len(glatt) <= laenge else glatt[: laenge - 1].rstrip() + "…"


def tutorial_hinweis(an: bool) -> list[Neuigkeit]:
    """Der Verweis auf die Tutorials — solange der Schalter an ist.

    >>> [n.schluessel for n in tutorial_hinweis(True)], tutorial_hinweis(False)
    (['tutorials'], [])
    """
    if not an:
        return []
    return [
        Neuigkeit(
            TUTORIAL_SCHLUESSEL,
            TUTORIAL,
            "Tutorials",
            "So funktioniert die App, zum Durchtippen",
            TUTORIAL_ROUTE,
        )
    ]


def aus_paketen(pakete: Iterable[Any], basis: str = "/einstellungen/pakete") -> list[Neuigkeit]:
    """Was installierte Pakete zu ihrer Version sagen (`Paket.neuigkeiten`).

    Private Pakete zuerst — ihr Text ist an die Person geschrieben. Entfernte, deaktivierte
    und Pakete ohne Text oder Version liefern nichts.
    """
    zeilen: list[tuple[bool, str, Neuigkeit]] = []
    for p in pakete:
        text = _kurz(getattr(p, "neuigkeiten", "") or "")
        if not text or p.version is None or p.entfernt is not None or p.deaktiviert is not None:
            continue
        zeilen.append(
            (
                not p.privat,
                p.name.casefold(),
                Neuigkeit(
                    f"paket:{p.id}:{p.version}",
                    MITTEILUNG if p.privat else PAKET,
                    f"{p.name} · Version {version_text(p.version)}",
                    text,
                    f"{basis}/{p.id}",
                ),
            )
        )
    return [n for _, _, n in sorted(zeilen, key=lambda z: z[:2])]


def neue_pakete(eintraege: Iterable[Any], ziel: str = "/einstellungen/updates") -> list[Neuigkeit]:
    """Pakete der Quellen, die hier nicht installiert sind (`Pruefung.neue`)."""
    out: list[Neuigkeit] = []
    for e in eintraege:
        inhalt = []
        if getattr(e, "kurse", 0):
            inhalt.append("1 Kurs" if e.kurse == 1 else f"{e.kurse} Kurse")
        if getattr(e, "uebungen", 0):
            inhalt.append("1 Übung" if e.uebungen == 1 else f"{e.uebungen} Übungen")
        text = _kurz(e.beschreibung or e.neuigkeiten or "") or " · ".join(inhalt)
        out.append(Neuigkeit(f"neu:{e.id}", NEU, f"{e.name} · neu zum Laden", text, ziel))
    return sorted(out, key=lambda n: n.titel.casefold())


def app_texte(datei: Path = NEU_DATEI) -> dict[str, str]:
    """Version → Text aus `data/neu.toml`. Fehlt die Datei oder ist sie kaputt: leer — eine
    Neuigkeit kostet nie den Start."""
    try:
        roh = tomllib.loads(datei.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}
    for e in roh.get("version", []) if isinstance(roh.get("version"), list) else []:
        if isinstance(e, dict) and isinstance(e.get("version"), str) and e.get("text"):
            out[e["version"].strip()] = _kurz(str(e["text"]))
    return out


def zur_app(version: str, texte: dict[str, str] | None = None) -> list[Neuigkeit]:
    """Was in der laufenden Version neu ist — nur, wenn die Datei zu ihr etwas sagt.

    >>> zur_app("1.2.3", {"1.2.3": "Neu: A"})[0].titel
    'App 1.2.3'
    >>> zur_app("1.2.4", {"1.2.3": "Neu: A"})
    []
    """
    texte = app_texte() if texte is None else texte
    if version not in texte:
        return []
    return [Neuigkeit(f"app:{version}", APP, f"App {version}", texte[version])]


def offene(neuigkeiten: Iterable[Neuigkeit], weg: Iterable[str]) -> list[Neuigkeit]:
    """Die Zeilen, die noch nicht weggeklickt sind — jede höchstens einmal, in der
    Reihenfolge der Quellen. Der Verweis auf die Tutorials hängt am Schalter, nicht hieran.

    >>> a = Neuigkeit("paket:x:2", PAKET, "X", "neu")
    >>> offene([a, a], [])
    [Neuigkeit(schluessel='paket:x:2', art='paket', titel='X', text='neu', ziel=None)]
    >>> offene([a], ["paket:x:2"])
    []
    """
    gesehen = set(weg)
    out: list[Neuigkeit] = []
    for n in neuigkeiten:
        if n.schluessel in gesehen and n.art != TUTORIAL:
            continue
        gesehen.add(n.schluessel)
        out.append(n)
    return out


def weg_lesen(roh: str | None) -> list[str]:
    """Die gemerkten Schlüssel aus der Einstellung (JSON-Liste) — bei Unsinn leer.

    >>> weg_lesen('["a", 3, "b"]'), weg_lesen("kaputt"), weg_lesen(None)
    (['a', 'b'], [], [])
    """
    try:
        daten = json.loads(roh or "[]")
    except ValueError:
        return []
    return [s for s in daten if isinstance(s, str)] if isinstance(daten, list) else []


def weg_merken(weg: Iterable[str], schluessel: Iterable[str]) -> str:
    """Die Einstellung mit weiteren Schlüsseln — die jüngsten `WEG_GRENZE` bleiben.

    >>> weg_merken(["a"], ["b", "a"])
    '["a", "b"]'
    """
    liste = list(dict.fromkeys(weg))
    for s in schluessel:
        if s not in liste:
            liste.append(s)
    return json.dumps(liste[-WEG_GRENZE:], ensure_ascii=False)


__all__ = [
    "APP",
    "MITTEILUNG",
    "NEU",
    "PAKET",
    "TUTORIAL",
    "TUTORIAL_ROUTE",
    "TUTORIAL_SCHLUESSEL",
    "Neuigkeit",
    "app_texte",
    "aus_paketen",
    "neue_pakete",
    "offene",
    "tutorial_hinweis",
    "weg_lesen",
    "weg_merken",
    "zur_app",
]

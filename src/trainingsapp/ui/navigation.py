"""Der Ansichtsstapel folgt dem Weg, den man ging (Ben, 18.10.2026) — ohne flet.

Bis 18.10. baute `app.zeige_route` den Stapel allein aus der Route: ``/tag/2026-10-17``
lag immer direkt über der Hauptansicht, ``/plan/x/timer/ablauf`` immer über Plan und Timer.
Ben: „Man klickt wo rein, geht zurück und landet ganz wo anders, z. B. bei Verlauf-Tage,
klickt auf Übung → Tag → zurück → Übung“ — und vom „Start“ auf „Heute“ in den Ablauf
brauchte es dreimal Zurück (Timer, Plan, Menü), wo man nur einmal hineingetippt hatte.

Jetzt merkt sich die App die Routen über der Hauptansicht in der Reihenfolge, in der man
sie öffnete (`AppState.navigation`), und baut je Route nur deren **oberste** Ansicht.
Zurück führt so immer dorthin, woher man kam. Nur beim ersten Aufbau (Start auf einer
tiefen Route, Neuladen im Browser) gilt die Route allein — wie früher, damit Zurück auch
dann funktioniert.

Regeln für den nächsten Stapel (`naechster_stapel`):

- ``/`` — die Hauptansicht, der Stapel ist leer.
- Eine Route, die schon im Stapel liegt — zurück dorthin, alles darüber fällt weg
  (Zurück, „Speichern“ mit Rückkehr, Browser-Zurück).
- Eine Route über der obersten (die oberste ist ihr Nachfahre) — nach oben: was unter ihr
  hängt, fällt weg, sie selbst kommt dazu.
- Ein Geschwister der obersten (gleicher Elternpfad, ab zwei Ebenen: Tag ‹ ›, nächstes
  Kapitel) oder ein ausdrückliches „ersetzen“ — die oberste wird ersetzt.
- Sonst kommt die Route oben dazu; höchstens `MAX_STAPEL` Routen.
"""

from __future__ import annotations

from collections.abc import Sequence

#: So viele Routen liegen höchstens über der Hauptansicht — jede wird bei jedem Wechsel
#: neu gebaut, auch die verdeckten
MAX_STAPEL = 8

#: Erster Teil der Routen der Einstellungen — ihre Seiten ersetzen einander nicht
EINSTELLUNGEN = "einstellungen"


def teile(route: str) -> list[str]:
    """Die Teile einer Route — ``"/plan/abc"`` → ``["plan", "abc"]``.

    >>> teile("/plan/abc/"), teile("/")
    (['plan', 'abc'], [])
    """
    return [t for t in route.split("/") if t]


def normal(route: str) -> str:
    """Eine Route ohne doppelte und abschließende Schrägstriche.

    >>> normal("/plan//abc/"), normal(""), normal("/")
    ('/plan/abc', '/', '/')
    """
    return "/" + "/".join(teile(route))


def ist_nachfahre(route: str, vorfahr: str) -> bool:
    """Liegt ``route`` unter ``vorfahr``?

    >>> ist_nachfahre("/plan/x/timer", "/plan/x"), ist_nachfahre("/plan/xy", "/plan/x")
    (True, False)
    >>> ist_nachfahre("/tag/d", "/")
    True
    """
    a, b = teile(route), teile(vorfahr)
    return len(a) > len(b) and a[: len(b)] == b


def geschwister(a: str, b: str) -> bool:
    """Gleicher Elternpfad und gleiche Tiefe — erst ab zwei Ebenen: ``/tag/d1`` und
    ``/tag/d2`` ja, ``/ausdauer`` und ``/timer`` nicht (das sind verschiedene Bereiche).

    >>> geschwister("/tag/2026-10-17", "/tag/2026-10-16")
    True
    >>> geschwister("/kurse/k/a", "/kurse/k/b"), geschwister("/ausdauer", "/timer")
    (True, False)
    >>> geschwister("/plan/x/timer/uebung/u1", "/plan/x/timer/uebung/u2")
    True
    >>> geschwister("/tag/d", "/tag/d")
    False

    Die Seiten der Einstellungen sind Bereiche, keine Geschwister (Ben, 11.11.2026: Menüs):
    Von „Übungen“ zu „Typen und Regionen“, von „Training“ zum GPS-Test — Zurück führt
    dorthin, woher man kam, nicht eine Ebene höher. Darunter gilt die Regel weiter.

    >>> geschwister("/einstellungen/uebungen", "/einstellungen/tags")
    False
    >>> geschwister("/einstellungen/tagesfelder/a", "/einstellungen/tagesfelder/b")
    True
    """
    ta, tb = teile(a), teile(b)
    if len(ta) == 2 and ta[0] == EINSTELLUNGEN:
        return False
    return ta != tb and len(ta) == len(tb) >= 2 and ta[:-1] == tb[:-1]


def naechster_stapel(stapel: Sequence[str], route: str, *, ersetzen: bool = False) -> list[str]:
    """Die Routen über der Hauptansicht nach dem Wechsel zu ``route`` (Moduldocstring).

    ``ersetzen``: Die neue Route tritt an die Stelle der obersten — wenn das Alte nicht mehr
    gilt (Training beendet → Auswertung, die nächste Übung im Timer).

    Aus dem Verlauf in eine Übung, von dort in einen Tag — Zurück führt zur Übung:

    >>> naechster_stapel(["/verlauf/k"], "/tag/2026-10-17")
    ['/verlauf/k', '/tag/2026-10-17']
    >>> naechster_stapel(["/verlauf/k", "/tag/2026-10-17"], "/verlauf/k")
    ['/verlauf/k']

    „Start“ auf „Heute“ öffnet den Ablauf direkt — ein Zurück, nicht drei:

    >>> naechster_stapel([], "/plan/x/timer/ablauf")
    ['/plan/x/timer/ablauf']
    >>> naechster_stapel(["/plan/x/timer/ablauf"], "/")
    []

    Tiefer, nach oben, Geschwister, ersetzen:

    >>> naechster_stapel(["/plan/x"], "/plan/x/timer")
    ['/plan/x', '/plan/x/timer']
    >>> naechster_stapel(["/plan/x/timer/ablauf"], "/plan/x")
    ['/plan/x']
    >>> naechster_stapel(["/tag/2026-10-17"], "/tag/2026-10-16")
    ['/tag/2026-10-16']
    >>> naechster_stapel(["/ausdauer"], "/ausdauer/s1", ersetzen=True)
    ['/ausdauer/s1']
    >>> naechster_stapel(["/ausdauer"], "/timer")
    ['/ausdauer', '/timer']
    >>> naechster_stapel(["/plan/x"], "/plan/x")
    ['/plan/x']
    >>> len(naechster_stapel([f"/a{i}" for i in range(MAX_STAPEL)], "/b"))
    8

    Aus einem Menü der Einstellungen in eine Seite daneben und zurück:

    >>> naechster_stapel(["/einstellungen", "/einstellungen/uebungen"], "/einstellungen/tags")
    ['/einstellungen', '/einstellungen/uebungen', '/einstellungen/tags']
    >>> naechster_stapel(_, "/einstellungen/uebungen")
    ['/einstellungen', '/einstellungen/uebungen']
    """
    route = normal(route)
    if route == "/":
        return []
    stapel = [normal(r) for r in stapel]
    if route in stapel:
        return stapel[: stapel.index(route) + 1]
    if stapel and ist_nachfahre(stapel[-1], route):
        while stapel and ist_nachfahre(stapel[-1], route):
            stapel.pop()
        return [*stapel, route]
    if stapel and (ersetzen or geschwister(stapel[-1], route)):
        return [*stapel[:-1], route]
    return [*stapel, route][-MAX_STAPEL:]


def unter_dem_fokus(route: str, uebung_id: str) -> str | None:
    """Die Ansicht, über der der Fokus dieser Übung liegt — wenn es der Plan beim Üben oder die
    Einzelübung ist (Ben, 14.12.2026: nach dem Fokus landet man im Plan, darüber das kurze
    Blatt). Sonst ``None``: eine andere Übung, kein Fokus, oder er liegt über der Übungsseite
    — dort bleibt die Seite „Timer · Übung“.

    >>> unter_dem_fokus("/plan/p1/timer/uebung/u1/i1", "u1")
    '/plan/p1'
    >>> unter_dem_fokus("/training/u1/timer/uebung/u1", "u1")
    '/training/u1'
    >>> unter_dem_fokus("/plan/p1/timer/uebung/u1/i1/bearbeiten/einmal", "u1") is None
    True
    >>> unter_dem_fokus("/plan/p1/timer/uebung/u2/i1", "u1") is None
    True
    >>> unter_dem_fokus("/uebung/u1/timer/uebung/u1", "u1") is None
    True
    >>> unter_dem_fokus("/plan/p1/info/i1/timer/uebung/u1", "u1") is None
    True
    """
    basis, trenner, rest = normal(route).partition("/timer/uebung/")
    hinten = teile(rest)
    if not trenner or not hinten or hinten[0] != uebung_id or len(hinten) > 2:
        return None
    vorn = teile(basis)
    if len(vorn) == 2 and vorn[0] in ("plan", "training"):
        return basis
    return None


def uebungsseite(route: str) -> bool:
    """Eine Seite, auf der geübt wird — sie behält die Leiste unten (Heute · Übungen ·
    Messung · Verlauf), damit man zwischen Übung und Messung hin- und herwechseln kann
    (Ben, 27.10.2026): der Plan bzw. die Einzelübung, ihr Timer, der Plan-Ablauf und der
    Timer einer Übung. Formulare darunter (bearbeiten, einstellen, Eintrag, Leistungen)
    nicht — dort gilt „Zurück speichert“, die Leiste liefe daran vorbei.

    >>> uebungsseite("/plan/p1"), uebungsseite("/training/u1"), uebungsseite("/plaene/p1")
    (True, True, False)
    >>> uebungsseite("/plan/p1/timer"), uebungsseite("/plan/p1/timer/ablauf")
    (True, True)
    >>> uebungsseite("/plan/p1/timer/uebung/u1/i1"), uebungsseite("/training/u1/timer/uebung/u1")
    (True, True)
    >>> uebungsseite("/plan/p1/timer/uebung/u1/i1/bearbeiten")
    True
    >>> uebungsseite("/plan/p1/timer/bearbeiten"), uebungsseite("/plan/p1/timer/signale")
    (True, True)
    >>> uebungsseite("/plan/p1/bearbeiten"), uebungsseite("/plan/p1/eintrag/e1"), uebungsseite("/")
    (False, False, False)
    >>> uebungsseite("/plan/p1/info/i1"), uebungsseite("/training/u1/info")
    (False, False)
    >>> uebungsseite("/uebung/u1"), uebungsseite("/timer"), uebungsseite("/timer/signale")
    (False, True, True)
    >>> uebungsseite("/plan/p1/workout"), uebungsseite("/plan/p1/bearbeiten/uhren")
    (True, False)
    """
    t = teile(route)
    # Die Timer-Seite, ihr Editor und die Signale behalten die Leiste (P102, Ben 8.11.2026)
    if t[:1] == ["timer"]:
        return True
    if t[:1] not in (["plan"], ["training"]) or len(t) < 2:
        return False
    rest = t[2:]
    if not rest or rest == ["workout"]:
        return True
    if rest[:1] != ["timer"]:
        return False
    uhr = rest[1:]
    if uhr in ([], ["ablauf"], ["signale"]) or uhr[:1] == ["bearbeiten"]:
        return True
    return uhr[:1] == ["uebung"] and 2 <= len(uhr) <= 5


__all__ = [
    "MAX_STAPEL",
    "geschwister",
    "ist_nachfahre",
    "naechster_stapel",
    "normal",
    "teile",
    "uebungsseite",
]

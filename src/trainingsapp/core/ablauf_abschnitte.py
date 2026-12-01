"""Alle Abschnitte einer Messung aus ihren Notizen — auch die eines Ablaufs (Ben, 1.12.2026).

Ben: „die Abschnitte sollen eine Sonderfunktion der Notizen sein, d.h. die Abschnitte ergeben
sich aus den Notizen. Abschnitte sind eine handlichere Umgebung um diese Notizen zu
bearbeiten.“ Was `core.abschnitte` für eigene Abschnitte festlegt (der Text ist die Wahrheit),
gilt hier für die **Ketten** eines Ablaufs — Timer, Übung, Einheit, Workout, km und die Kette
aus „Aus Notizen …“: Live, beim Speichern und in der Aufzeichnung rechnet dieselbe Funktion
(`stuecke`); eine Grenze ohne Notiz gibt es nicht mehr. Vertrag: `docs/plan_abschnitte.md` §9.

- Je **Spur** der Marke eine Kette; jede Notiz, die einen Abschnitt beginnt, beendet den
  vorigen, eine Ende-Notiz beendet nur. Der Name kommt aus dem Text: „Planke: Start“ →
  „Planke“, „Timer „H“: Halten (Runde 1/3)“ → „Halten (Runde 1/3)“.
- **Eine Notiz je Augenblick** (Variante A): „Planke: Start · Halten (Runde 1/3)“ beginnt die
  Übung **und** den ersten Abschnitt ihrer Uhr. Die Uhr endet ohne eigene Notiz — jede
  Ende-Notiz derselben Einheit („Planke: Ende“) beendet sie.
- **km:** der erste beginnt an der Start-Notiz der Einheit (sonst am Anfang der Messung),
  jeder heißt nach seinem Ende („km 1“ beginnt „km 2“), der letzte endet mit der Einheit.
- **Leistungen:** Der erste Satz einer Einheit ohne „‹Übung›: Start“ beginnt den Abschnitt der
  Übung, „‹Übung›: fertig“ beendet ihn.

Bearbeiten heißt Notizen bearbeiten: `verschieben`, `umbenennen`, `entfernen`. Messungen von
früher bekommen beim Öffnen einmal, was ihnen fehlt (`nachziehen`). Ohne flet.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hrv_core.ausschnitte import (
    GESAMT_ID,
    KENNUNG_PRAEFIX,
    MIN_ABSCHNITT_S,
    Abschnitt,
    achsen_umrechnung,
    farben_nach_namen,
    grundname,
    zusatz_speichern,
)
from hrv_core.ereignisse import Zeitbezug, notiz
from hrv_core.ppi import schlagzeiten
from hrv_core.recording import Recording

from trainingsapp.core import abschnitte as eigene
from trainingsapp.core.timer import ENDE_MARKE, name_aus_notiz

#: Spuren, deren Notizen Ketten bilden (`core.einheit.SPUR_*`, dazu „Aus Notizen …“)
SPUR_EINHEIT = "einheit"
SPUR_TIMER = "timer"
SPUR_UEBUNG = "uebung"
SPUR_KM = "km"
SPUR_WORKOUT = "workout"
SPUR_KETTE = "kette"
KETTEN = frozenset({SPUR_EINHEIT, SPUR_TIMER, SPUR_UEBUNG, SPUR_KM, SPUR_WORKOUT, SPUR_KETTE})
#: „Aus Notizen …“: eine Notiz der Person, die eine Kette teilt (Vertrag §4)
KETTE_MARKE: dict[str, str] = {"quelle": "person", "art": "kette", "spur": SPUR_KETTE}
#: Zwischen Name und Zusatz einer Start-Notiz: „Planke: Start · Halten (Runde 1/3)“
ZUSATZ_TRENNER = " · "
#: So nah müssen zwei Stellen liegen, um als derselbe Augenblick zu gelten (s)
RAST_S = eigene.RAST_S

_BEGINNT = frozenset(
    {
        ("einheit", "start"),
        ("plan", "uebung_start"),
        ("plan", "start"),
        ("plan", "pause"),
    }
)
_ENDET = frozenset(
    {
        ("einheit", "ende"),
        ("plan", "uebung_ende"),
        ("plan", "ende"),
        ("timer", "ende"),
        ("timer", "pause"),
        ("person", "abschluss"),
    }
)
#: Ende-Notizen, die zugleich die Uhr derselben Einheit beenden (ihr Ende ist still)
_SCHLIESST_UHR = frozenset(
    {("einheit", "ende"), ("plan", "uebung_ende"), ("plan", "ende"), ("person", "abschluss")}
)
_START_TEXT = re.compile(r"^(.*?\S)\s*:\s*start\b\s*(?:·\s*(.*\S))?\s*$", re.IGNORECASE | re.DOTALL)
_ENDE_TEXT = re.compile(r"^(.*?\S)\s*:\s*(?:ende|fertig)\s*$", re.IGNORECASE | re.DOTALL)
_KM_TEXT = re.compile(r"km\s*(\d+)", re.IGNORECASE)


def _marke(e: Mapping[str, Any]) -> Mapping[str, Any]:
    m = e.get("marke")
    return m if isinstance(m, Mapping) else {}


def _art(e: Mapping[str, Any]) -> tuple[str, str]:
    m = _marke(e)
    return str(m.get("quelle") or ""), str(m.get("art") or "")


def _einheit(e: Mapping[str, Any]) -> str:
    return str(_marke(e).get("einheit") or "")


def _spur(e: Mapping[str, Any]) -> str:
    """Die Kette, die die Notiz teilt — leer für Notizen ohne Kette (auch eigene Abschnitte)."""
    spur = str(_marke(e).get("spur") or "")
    return spur if spur in KETTEN else ""


def start_teilen(text: str) -> tuple[str, str] | None:
    """``(Name, Zusatz)`` einer Start-Notiz — ``None``, wenn der Text keine ist.

    >>> start_teilen("Planke: Start"), start_teilen("Planke: Start · Halten (Runde 1/3)")
    (('Planke', ''), ('Planke', 'Halten (Runde 1/3)'))
    >>> start_teilen("Workout Beine: Start"), start_teilen("frei") is None
    (('Workout Beine', ''), True)
    """
    m = _START_TEXT.match(text.strip())
    return (m.group(1).strip(), (m.group(2) or "").strip()) if m else None


def start_text(name: str, zusatz: str = "") -> str:
    """Der Text einer Start-Notiz, mit dem ersten Abschnitt der Uhr dahinter.

    >>> start_text("Planke", "Halten (Runde 1/3)"), start_text("Planke")
    ('Planke: Start · Halten (Runde 1/3)', 'Planke: Start')
    """
    return f"{name}: Start{ZUSATZ_TRENNER}{zusatz}" if zusatz else f"{name}: Start"


def kennung(spur: str, nummer: int) -> str:
    """Die Kennung des ``nummer``-ten Abschnitts einer Kette — immer gleich gerechnet, damit
    live, gespeichert und geöffnet dieselbe gilt (Sidecar-``id``).

    >>> kennung("timer", 0) == kennung("timer", 0) != kennung("timer", 1)
    True
    >>> kennung("uebung", 3).startswith("seg-"), len(kennung("uebung", 3))
    (True, 12)
    """
    return KENNUNG_PRAEFIX + hashlib.sha1(f"{spur}|{nummer}".encode()).hexdigest()[:8]


@dataclass(slots=True)
class Stueck:
    """Ein Abschnitt und die Notizen, die ihn begrenzen.

    ``start``/``ende``: Stellen in der Notizliste — die Notiz, die ihn beginnt, und die, die
    ihn beendet (oder den nächsten der Kette beginnt). ``None``: gerechnet, ohne eigene Notiz
    (der erste km ab dem Anfang der Messung; einer, der bis zum Ende läuft). ``zusatz``: Er
    beginnt mit dem Teil hinter „·“ einer Start-Notiz. ``eigen``: ein eigener Abschnitt der
    Person (`core.abschnitte`, bearbeitet über seine Kennung).
    """

    abschnitt: Abschnitt
    spur: str
    start: int | None = None
    ende: int | None = None
    zusatz: bool = False
    eigen: bool = False
    umbenennbar: bool = True
    #: Die Notiz am Ende begrenzt noch eine andere Kette („Planke: Ende“ beendet die Uhr mit)
    ende_geteilt: bool = False
    #: Die wievielte der Kette (`kennung`)
    nummer: int = 0


@dataclass(slots=True)
class _Offen:
    name: str
    x: float
    start: int | None
    zusatz: bool
    einheit: str
    umbenennbar: bool
    kopf_s: float = 0.0
    endteil_s: float = 0.0


def _zahl(v: Any) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _km(text: str) -> int | None:
    m = _KM_TEXT.search(text)
    return int(m.group(1)) if m else None


def _start_name(e: Mapping[str, Any]) -> tuple[str, str]:
    """Name und Zusatz einer Notiz, die einen Abschnitt beginnt (Übung, Einheit, Workout)."""
    text = str(e.get("text") or "").strip()
    geteilt = start_teilen(text)
    if geteilt is not None:
        return geteilt
    return (text or str(_marke(e).get("name") or "") or "Abschnitt"), ""


def stuecke(
    ereignisse: Sequence[Mapping[str, Any]],
    x_von: Callable[[dict], float | None],
    ende_x: float,
    *,
    laufend: bool = False,
    mit_eigenen: bool = True,
) -> list[Stueck]:
    """Alle Abschnitte, die die Notizen ergeben, nach ihrem Anfang geordnet.

    ``x_von`` wie `Zeitbezug.x`, ``ende_x`` das Ende der Messung (live: jetzt). ``laufend``:
    ein eigener Abschnitt ohne Ende läuft (live, `core.abschnitte.paare`).

    >>> def n(x, text, quelle, art, spur, **m):
    ...     m = {"quelle": quelle, "art": art, "spur": spur, **m}
    ...     return {"text": text, "x": x, "marke": m}
    >>> liste = [
    ...     n(100, "Planke: Start · Halten (Runde 1/2)", "plan", "uebung_start", "uebung",
    ...       einheit="e1"),
    ...     n(130, "Pause (Runde 1/2)", "timer", "abschnitt", "timer", einheit="e1"),
    ...     n(160, "Halten (Runde 2/2)", "timer", "abschnitt", "timer", einheit="e1"),
    ...     n(200, "Planke: Ende", "plan", "uebung_ende", "uebung", einheit="e1"),
    ...     {"text": "frei", "x": 210}]
    >>> x = lambda e: e.get("x")
    >>> [(s.abschnitt.name, s.abschnitt.von_s, s.abschnitt.bis_s, s.start, s.ende, s.zusatz)
    ...  for s in stuecke(liste, x, 300)]  # doctest: +NORMALIZE_WHITESPACE
    [('Halten (Runde 1/2)', 100, 130, 0, 1, True), ('Planke', 100, 200, 0, 3, False),
     ('Pause (Runde 1/2)', 130, 160, 1, 2, False), ('Halten (Runde 2/2)', 160, 200, 2, 3, False)]

    Eine Strecke ohne Notiz am Anfang, eine Kette aus „Aus Notizen …“:

    >>> km = [n(400, "km 1", "gps", "km", "km"), n(800, "km 2", "gps", "km", "km"),
    ...       {"text": "Aufwärmen", "x": 50, "marke": dict(KETTE_MARKE)},
    ...       {"text": "Timer fertig", "x": 90, "marke": dict(KETTE_MARKE)}]
    >>> [(s.abschnitt.name, s.abschnitt.von_s, s.abschnitt.bis_s, s.start, s.umbenennbar)
    ...  for s in stuecke(km, x, 1000)]  # doctest: +NORMALIZE_WHITESPACE
    [('km 1', 0.0, 400, None, False), ('Aufwärmen', 50, 90, 2, True),
     ('km 2', 400, 800, 0, False), ('km 3', 800, 1000, 1, False)]
    """
    reihe = sorted(
        (
            (x, i)
            for i, e in enumerate(ereignisse)
            if _spur(e) or _art(e) == ("person", "leistung")
            if (x := x_von(dict(e))) is not None
        ),
        key=lambda p: (p[0], p[1]),
    )
    # Erster Satz je Einheit ohne Start der Übung (Leistungen beginnen dann den Abschnitt)
    mit_start = {_einheit(ereignisse[i]) for _, i in reihe if _art(ereignisse[i]) == _UEBUNG_START}
    erste_leistung: dict[str, int] = {}
    for _, i in reihe:
        if _art(ereignisse[i]) == ("person", "leistung"):
            erste_leistung.setdefault(_einheit(ereignisse[i]), i)
    # km: Schrittweite je Einheit aus den ersten beiden Notizen
    km_zahlen: dict[str, list[int]] = {}
    for _, i in reihe:
        if _art(ereignisse[i]) == ("gps", "km"):
            k = _km(str(ereignisse[i].get("text") or ""))
            if k is not None:
                km_zahlen.setdefault(_einheit(ereignisse[i]), []).append(k)
    schritt = {e: (z[1] - z[0] if len(z) > 1 and z[1] > z[0] else 1) for e, z in km_zahlen.items()}

    offen: dict[str, _Offen] = {}
    angehalten: dict[str, str] = {}
    einheit_start: dict[str, float] = {}
    zaehler: dict[str, int] = {}
    out: list[Stueck] = []

    def schliessen(spur: str, x: float, ende: int | None, geteilt: bool = False) -> None:
        o = offen.pop(spur, None)
        if o is None:
            return
        nummer = zaehler.get(spur, 0)
        zaehler[spur] = nummer + 1
        if x - o.x < MIN_ABSCHNITT_S:
            return
        a = Abschnitt(
            o.name.strip() or "Abschnitt",
            o.x,
            x,
            id=kennung(spur, nummer),
            kopf_s=o.kopf_s,
            endteil_s=o.endteil_s,
        )
        out.append(
            Stueck(
                a,
                spur,
                o.start,
                ende,
                zusatz=o.zusatz,
                umbenennbar=o.umbenennbar,
                ende_geteilt=geteilt,
                nummer=nummer,
            )
        )

    def beginnen(spur: str, o: _Offen, i: int | None) -> None:
        schliessen(spur, o.x, i)
        offen[spur] = o

    for x, i in reihe:
        e = ereignisse[i]
        art = _art(e)
        spur = _spur(e)
        einheit = _einheit(e)
        m = _marke(e)
        kopf, endteil = _zahl(m.get("kopf_s")), _zahl(m.get("endteil_s"))
        if art == ("person", "leistung"):
            if einheit not in mit_start and erste_leistung.get(einheit) == i:
                name = str(m.get("name") or e.get("text") or "Übung")
                beginnen(SPUR_UEBUNG, _Offen(name, x, i, False, einheit, False, kopf, endteil), i)
            continue
        if art == ("gps", "km"):
            k = _km(str(e.get("text") or ""))
            s = schritt.get(einheit, 1)
            if SPUR_KM not in offen and k is not None:
                # Der erste Kilometer beginnt mit der Einheit — ohne eigene Notiz
                von = einheit_start.get(einheit, 0.0)
                offen[SPUR_KM] = _Offen(f"km {k}", min(von, x), None, False, einheit, False)
            name = f"km {k + s}" if k is not None else str(e.get("text") or "km")
            beginnen(SPUR_KM, _Offen(name, x, i, False, einheit, False, kopf, endteil), i)
            continue
        if art in _ENDET:
            if art == ("person", "abschluss"):
                o = offen.get(SPUR_UEBUNG)
                if o is not None and o.einheit == einheit:
                    schliessen(SPUR_UEBUNG, x, i)
            elif spur:
                if art == ("timer", "pause") and spur in offen:
                    angehalten[spur] = offen[spur].name
                geteilt = False
                if art in _SCHLIESST_UHR:
                    for andere in (SPUR_TIMER, *((SPUR_KM,) if art[0] == "einheit" else ())):
                        o = offen.get(andere)
                        if andere != spur and o is not None and o.einheit == einheit:
                            schliessen(andere, x, i, geteilt=True)
                            geteilt = True
                if geteilt:
                    o = offen.get(spur)
                    if o is not None:
                        schliessen(spur, x, i, geteilt=True)
                else:
                    schliessen(spur, x, i)
            continue
        if not spur:
            continue
        if art == ("timer", "weiter"):
            name = angehalten.pop(spur, "") or name_aus_notiz(str(e.get("text") or ""))
            beginnen(spur, _Offen(name, x, i, False, einheit, False, kopf, endteil), i)
            continue
        if art == ("timer", "abschnitt"):
            name = name_aus_notiz(str(e.get("text") or ""))
            beginnen(spur, _Offen(name, x, i, False, einheit, True, kopf, endteil), i)
            continue
        if spur == SPUR_KETTE:
            text = str(e.get("text") or "").strip()
            if text == ENDE_MARKE:
                schliessen(spur, x, i)
            else:
                name = name_aus_notiz(text)
                beginnen(spur, _Offen(name, x, i, False, einheit, True, kopf, endteil), i)
            continue
        if art in _BEGINNT:
            name, zusatz = _start_name(e)
            if art == ("einheit", "start"):
                einheit_start[einheit] = x
            beginnen(spur, _Offen(name, x, i, False, einheit, True, kopf, endteil), i)
            if zusatz:
                beginnen(SPUR_TIMER, _Offen(zusatz, x, i, True, einheit, True), i)
    for spur in list(offen):
        schliessen(spur, ende_x, None)
    if mit_eigenen:
        for a in eigene.paare(ereignisse, x_von, ende_x, laufend=laufend):
            out.append(Stueck(a, a.id, eigen=True))
    out.sort(key=lambda s: (s.abschnitt.von_s, s.abschnitt.bis_s, s.zusatz))
    farben_nach_namen([s.abschnitt for s in out])
    return out


_UEBUNG_START = ("plan", "uebung_start")


def abschnitte(
    ereignisse: Sequence[Mapping[str, Any]],
    x_von: Callable[[dict], float | None],
    ende_x: float,
    *,
    laufend: bool = False,
) -> list[Abschnitt]:
    """Nur die Abschnitte von `stuecke`."""
    return [s.abschnitt for s in stuecke(ereignisse, x_von, ende_x, laufend=laufend)]


def stueck_von(stuecke_: Sequence[Stueck], kennung_: str) -> Stueck | None:
    """Das Stück mit dieser Kennung."""
    return next((s for s in stuecke_ if s.abschnitt.id == kennung_), None)


def sidecar_schreiben(rec_pfad: Path, rec: Recording) -> list[Abschnitt]:
    """Die Abschnitte, die die Notizen einer frisch gespeicherten Aufnahme ergeben, ins
    Sidecar (für praxis_gui; wie `hrv_core.ausschnitte.spuren_speichern`, aber aus den
    Notizen statt aus mitgeführten Grenzen). Ohne Abschnitte bleibt alles, wie es ist.

    Raises:
        OSError, ValueError: Schreiben scheiterte — die Messdatei bleibt, wie sie ist.
    """
    achse = schlagzeiten(rec)
    if not achse:
        return []
    nach_datei, _ = achsen_umrechnung(achse, [b.t_s for b in rec.beats])
    zb = Zeitbezug(lambda: rec.beats, rec.start_utc, achse=lambda: achse)
    teile = abschnitte(rec.ereignisse or [], zb.x, float(achse[-1]))
    if teile:
        zusatz_speichern(rec_pfad, None, teile, nach_datei)
    return teile


# -- Bearbeiten: Notizen verschieben, umbenennen, entfernen ------------------------------


def _rueck(out: list[dict], i: int, x: float, zb: Zeitbezug, text: str | None = None) -> None:
    out[i] = notiz(
        text if text is not None else str(out[i].get("text") or ""),
        zb.anker(x),
        zb.start_utc,
        alt=out[i],
    )


def verschieben(
    ereignisse: Sequence[Mapping[str, Any]],
    st: Stueck,
    von: float,
    bis: float | None,
    zb: Zeitbezug,
) -> list[dict]:
    """Die Liste, in der der Abschnitt ``st`` von ``von`` bis ``bis`` reicht: Die Notiz, die ihn
    beginnt, rückt auf ``von``, die, die ihn beendet, auf ``bis``. In einer Kette rückt damit
    der Anfang des nächsten mit; eine Notiz, die zwei Abschnitte begrenzt, rückt für beide.
    Gerechnete Grenzen (ohne Notiz) bleiben. ``bis=None``: nur der Anfang (läuft noch).

    Eigene Abschnitte gehen über `core.abschnitte.notizen_aktualisieren`.
    """
    if st.eigen:
        a = Abschnitt(
            st.abschnitt.name,
            von,
            bis if bis is not None else von,
            id=st.abschnitt.id,
            kopf_s=st.abschnitt.kopf_s,
            endteil_s=st.abschnitt.endteil_s,
        )
        return eigene.notizen_aktualisieren(ereignisse, a, zb, laeuft=bis is None)
    out = [dict(e) for e in ereignisse]
    if st.start is not None and abs(von - st.abschnitt.von_s) > 1e-6:
        _rueck(out, st.start, von, zb)
    if bis is not None and st.ende is not None and abs(bis - st.abschnitt.bis_s) > 1e-6:
        _rueck(out, st.ende, bis, zb)
    return out


def _ende_text_neu(text: str, alt: str, neu: str) -> str | None:
    m = _ENDE_TEXT.match(text.strip())
    if m and m.group(1).strip().casefold() == alt.casefold():
        return text.strip()[: m.start(1)] + neu + text.strip()[m.end(1) :]
    return None


def umbenennen(
    ereignisse: Sequence[Mapping[str, Any]], st: Stueck, name: str, zb: Zeitbezug
) -> list[dict]:
    """Die Liste, in der der Abschnitt ``st`` ``name`` heißt — der Text seiner Notizen ändert
    sich: „Planke: Start“ und „Planke: Ende“ zusammen, beim Zusatz nur der Teil hinter „·“,
    beim Timer und in der Kette die Notiz selbst. Nicht umbenennbar: unverändert.

    >>> def n(x, text, art, spur):
    ...     return {"text": text, "x": x, "marke": {"quelle": "plan", "art": art, "spur": spur,
    ...             "name": "Planke"}}
    >>> liste = [n(1, "Planke: Start · Halten", "uebung_start", "uebung"),
    ...          n(99, "Planke: Ende", "uebung_ende", "uebung")]
    >>> s = stuecke(liste, lambda e: e["x"], 100)
    >>> [e["text"] for e in umbenennen(liste, s[0], "Brett", None)]
    ['Brett: Start · Halten', 'Brett: Ende']
    >>> [e["text"] for e in umbenennen(liste, s[1], "Halten lang", None)]
    ['Planke: Start · Halten lang', 'Planke: Ende']
    """
    name = name.strip()
    if st.eigen:
        a = Abschnitt(
            name,
            st.abschnitt.von_s,
            st.abschnitt.bis_s,
            id=st.abschnitt.id,
            kopf_s=st.abschnitt.kopf_s,
            endteil_s=st.abschnitt.endteil_s,
        )
        return eigene.notizen_aktualisieren(ereignisse, a, zb, laeuft=False)
    out = [dict(e) for e in ereignisse]
    if not name or not st.umbenennbar or st.start is None or name == st.abschnitt.name:
        return out
    e = out[st.start]
    text = str(e.get("text") or "")
    geteilt = start_teilen(text)
    if st.zusatz and geteilt is not None:
        e["text"] = start_text(geteilt[0], name)
        return out
    if geteilt is not None:
        alt = geteilt[0]
        e["text"] = start_text(name, geteilt[1])
        if isinstance(e.get("marke"), Mapping) and e["marke"].get("name"):
            e["marke"] = {**e["marke"], "name": name}
        if st.ende is not None:
            neu = _ende_text_neu(str(out[st.ende].get("text") or ""), alt, name)
            if neu is not None:
                out[st.ende]["text"] = neu
        return out
    e["text"] = name
    return out


def entfernen(ereignisse: Sequence[Mapping[str, Any]], st: Stueck) -> list[dict]:
    """Die Liste ohne den Abschnitt ``st`` (Ben, 19.11.2026: „wenn Abschnitte gelöscht werden,
    sollen auch die zugehörigen Notizen mit gelöscht werden“).

    - Der Zusatz-Abschnitt („· Halten …“): nur der Zusatz geht, die Notiz bleibt.
    - Die Notiz am Anfang geht — trägt sie einen Zusatz, bleibt sie als Notiz der Uhr.
    - Die Notiz am Ende geht, wenn sie nur beendet und nichts anderes beendet; beginnt sie
      in der Kette den nächsten, bleibt sie (der Abschnitt fällt mit dem davor zusammen).

    >>> def n(x, text, quelle, art, spur):
    ...     return {"text": text, "x": x, "marke": {"quelle": quelle, "art": art, "spur": spur,
    ...             "einheit": "e1"}}
    >>> liste = [n(1, "Planke: Start · Halten", "plan", "uebung_start", "uebung"),
    ...          n(50, "Pause", "timer", "abschnitt", "timer"),
    ...          n(99, "Planke: Ende", "plan", "uebung_ende", "uebung"), {"text": "frei", "x": 9}]
    >>> s = {s_.abschnitt.name: s_ for s_ in stuecke(liste, lambda e: e["x"], 100)}
    >>> list(s)
    ['Halten', 'Planke', 'Pause']
    >>> [(e["text"], e["marke"]["spur"]) for e in entfernen(liste, s["Planke"]) if "marke" in e]
    [('Halten', 'timer'), ('Pause', 'timer'), ('Timer fertig', 'timer')]
    >>> [e["text"] for e in entfernen(liste, s["Halten"])]
    ['Planke: Start', 'Pause', 'Planke: Ende', 'frei']
    """
    return _entfernen(ereignisse, st)[0]


def geht_mit(ereignisse: Sequence[Mapping[str, Any]], st: Stueck) -> list[int]:
    """Die Stellen der Notizen, die `entfernen` wegnimmt — für die Rückfrage (Ben,
    19.11.2026: sie nennt die Notizen, die mitgehen). Eigene Abschnitte: leer (dort heißt es
    „mit seinen Grenz-Notizen“).

    >>> liste = [{"text": "Planke: Start", "x": 1, "marke": {"quelle": "plan",
    ...           "art": "uebung_start", "spur": "uebung"}},
    ...          {"text": "Planke: Ende", "x": 50, "marke": {"quelle": "plan",
    ...           "art": "uebung_ende", "spur": "uebung"}},
    ...          {"text": "Pause", "x": 50, "marke": {"quelle": "plan", "art": "pause",
    ...           "spur": "uebung"}}]
    >>> (planke, _pause) = stuecke(liste, lambda e: e["x"], 100)
    >>> geht_mit(liste, planke)
    [0, 1]
    """
    return _entfernen(ereignisse, st)[1]


def _entfernen(ereignisse: Sequence[Mapping[str, Any]], st: Stueck) -> tuple[list[dict], list[int]]:
    if st.eigen:
        return eigene.notizen_entfernen(ereignisse, st.abschnitt.id), []
    out: list[dict | None] = [dict(e) for e in ereignisse]
    if st.start is not None:
        e = out[st.start]
        assert e is not None
        geteilt = start_teilen(str(e.get("text") or ""))
        if st.zusatz and geteilt is not None:
            e["text"] = start_text(geteilt[0])
            return [x for x in out if x is not None], []
        if geteilt is not None and geteilt[1] and not st.zusatz:
            # Die Uhr behält ihren Anfang: die Notiz wird die ihres ersten Abschnitts
            m = dict(_marke(e))
            e["text"] = geteilt[1]
            e["marke"] = {
                k: v
                for k, v in {
                    "quelle": "timer",
                    "art": "abschnitt",
                    "spur": SPUR_TIMER,
                    "einheit": m.get("einheit"),
                }.items()
                if v
            }
        else:
            out[st.start] = None
    if st.ende is not None:
        e = out[st.ende]
        if e is not None and _art(e) in _ENDET and _spur(e) == st.spur:
            if st.ende_geteilt:
                # „Planke: Ende“ beendet auch die Uhr: es bleibt als ihr Ende
                m = dict(_marke(e))
                e["text"] = ENDE_MARKE
                e["marke"] = {
                    k: v
                    for k, v in {
                        "quelle": "timer",
                        "art": "ende",
                        "spur": SPUR_TIMER,
                        "einheit": m.get("einheit"),
                    }.items()
                    if v
                }
            else:
                out[st.ende] = None
    weg = [i for i, x in enumerate(out) if x is None]
    return [x for x in out if x is not None], weg


def raender_setzen(
    ereignisse: Sequence[Mapping[str, Any]], st: Stueck, kopf_s: float, endteil_s: float
) -> list[dict]:
    """Kopf und Endteil an die Notiz, die den Abschnitt beginnt (ihre Marke; eigene Abschnitte
    im Text, `core.abschnitte`). Ein Zusatz-Abschnitt und einer ohne Notiz am Anfang haben
    keine eigene — unverändert."""
    out = [dict(e) for e in ereignisse]
    if st.start is None or st.zusatz or st.eigen:
        return out
    m = dict(_marke(out[st.start]))
    for k, v in (("kopf_s", kopf_s), ("endteil_s", endteil_s)):
        if v:
            m[k] = round(float(v), 3)
        else:
            m.pop(k, None)
    out[st.start]["marke"] = m
    return out


# -- Messungen von früher -----------------------------------------------------------------


def _gleich(a: float, b: float) -> bool:
    return abs(a - b) <= RAST_S


def nachziehen(
    ereignisse: Sequence[Mapping[str, Any]],
    sidecar: Sequence[Abschnitt],
    x_von: Callable[[dict], float | None],
    zb: Zeitbezug,
    ende_x: float,
) -> tuple[list[dict], list[Abschnitt]]:
    """Was eine Messung von früher braucht, damit die Notizen ihre Abschnitte ergeben (§9):
    ``(Notizliste, nachzutragen)`` — nachzutragen sind Sidecar-Abschnitte, die keiner Notiz
    entsprechen (sie bekommen ihr Notizpaar, `core.abschnitte.grenznotizen`).

    1. Die stille Uhr am Anfang einer Übung: ihr Name kommt als Zusatz an die Start-Notiz;
       die stille Stoppuhr (deckungsgleich mit einem Abschnitt) entfällt.
    2. Ein Segment, dessen Anfang auf einer Notiz ohne Marke mit seinem Namen liegt („Aus
       Notizen …“, Timer ohne Einheit): diese Notizen werden eine Kette.
    3. Ein Abschnitt eines Ablaufs, den man nur im Sidecar verschoben hatte (gleicher Name,
       gleich viele): die Notizen rücken dorthin — nie eine, die noch etwas anderes begrenzt.
    4. Einer, den man im Sidecar gelöscht hatte: seine Notizen bleiben, ergeben aber nichts
       mehr (die Marke verliert ihre Spur).

    >>> def n(x, text, quelle, art, spur):
    ...     return {"text": text, "x": x, "marke": {"quelle": quelle, "art": art, "spur": spur}}
    >>> liste = [n(100, "Planke: Start", "plan", "uebung_start", "uebung"),
    ...          n(130, "Pause (Runde 1/2)", "timer", "abschnitt", "timer"),
    ...          n(200, "Planke: Ende", "plan", "uebung_ende", "uebung"),
    ...          {"text": "Aufwärmen", "x": 10}, {"text": "Timer fertig", "x": 60}]
    >>> alt = [Abschnitt("Planke", 100, 200), Abschnitt("Halten (Runde 1/2)", 100, 130),
    ...        Abschnitt("Pause (Runde 1/2)", 130, 200), Abschnitt("Aufwärmen", 10, 60),
    ...        Abschnitt("Rücken", 300, 400)]
    >>> class Zb:
    ...     start_utc = None
    ...     def anker(self, x): return {"t_s": x}
    >>> neu, rest = nachziehen(liste, alt, lambda e: e.get("x", e.get("t_s")), Zb(), 500)
    >>> [e["text"] for e in neu]  # doctest: +NORMALIZE_WHITESPACE
    ['Planke: Start · Halten (Runde 1/2)', 'Pause (Runde 1/2)', 'Planke: Ende', 'Aufwärmen',
     'Timer fertig']
    >>> neu[3]["marke"] == KETTE_MARKE, [a.name for a in rest]
    (True, ['Rücken'])
    """
    out = [dict(e) for e in ereignisse]
    segmente = [s for s in sidecar if s.id != GESAMT_ID]
    eigene_ids = set(eigene.kennungen(out))
    segmente = [s for s in segmente if s.id not in eigene_ids]
    if not segmente:
        return out, []

    def jetzt() -> list[Stueck]:
        return stuecke(out, x_von, ende_x, mit_eigenen=False)

    def passend(s: Abschnitt, st: Stueck) -> bool:
        a = st.abschnitt
        return _gleich(s.von_s, a.von_s) and _gleich(s.bis_s, a.bis_s)

    # 1. Stille Uhr am Anfang einer Übung → Zusatz an der Start-Notiz
    for s in segmente:
        if any(passend(s, st) for st in jetzt()):
            continue
        for e in out:
            if _art(e) not in _BEGINNT or _art(e) == ("plan", "pause"):
                continue
            x = x_von(dict(e))
            geteilt = start_teilen(str(e.get("text") or ""))
            if x is None or geteilt is None or geteilt[1] or not _gleich(x, s.von_s):
                continue
            if grundname(s.name).casefold() in {geteilt[0].casefold(), "stoppuhr"}:
                continue
            e["text"] = start_text(geteilt[0], s.name)
            break

    # 2. „Aus Notizen …“ und Timer ohne Einheit → Kette
    for s in segmente:
        if any(passend(s, st) for st in jetzt()):
            continue
        for e in out:
            if e.get("marke"):
                continue
            x = x_von(dict(e))
            text = str(e.get("text") or "")
            if x is None or not _gleich(x, s.von_s) or name_aus_notiz(text) != s.name:
                continue
            e["marke"] = dict(KETTE_MARKE)
            for f in out:
                xf = x_von(dict(f))
                if (
                    not f.get("marke")
                    and xf is not None
                    and _gleich(xf, s.bis_s)
                    and str(f.get("text") or "").strip() == ENDE_MARKE
                ):
                    f["marke"] = dict(KETTE_MARKE)
            break

    # 3. Im Sidecar verschoben → die Notizen rücken (gleicher Name, gleich viele)
    stuecke_ = jetzt()
    offen_s = [s for s in segmente if not any(passend(s, st) for st in stuecke_)]
    offen_st = [st for st in stuecke_ if not any(passend(s, st) for s in segmente)]
    for name in {s.name.casefold() for s in offen_s}:
        ss = sorted((s for s in offen_s if s.name.casefold() == name), key=lambda a: a.von_s)
        sts = sorted(
            (st for st in offen_st if st.abschnitt.name.casefold() == name),
            key=lambda st: st.abschnitt.von_s,
        )
        alle_s = [s for s in segmente if s.name.casefold() == name]
        alle_st = [st for st in stuecke_ if st.abschnitt.name.casefold() == name]
        if not ss or len(ss) != len(sts) or len(alle_s) != len(alle_st):
            continue
        for s, st in zip(ss, sts, strict=True):
            if st.start is not None and not st.zusatz and not _gleich(s.von_s, st.abschnitt.von_s):
                _rueck(out, st.start, s.von_s, zb)
            nur_ich = (
                st.ende is not None
                and not st.ende_geteilt
                and _art(out[st.ende]) in _ENDET
                and _spur(out[st.ende]) == st.spur
            )
            if nur_ich and st.ende is not None and not _gleich(s.bis_s, st.abschnitt.bis_s):
                _rueck(out, st.ende, s.bis_s, zb)

    # 3b. Im Sidecar umbenannt (gleiche Lage, eindeutig) → die Notizen heißen so
    stuecke_ = jetzt()
    for st in stuecke_:
        treffer = [s for s in segmente if passend(s, st)]
        if len(treffer) != 1 or not st.umbenennbar or treffer[0].name == st.abschnitt.name:
            continue
        if sum(1 for o in stuecke_ if passend(treffer[0], o)) != 1:
            continue
        out = umbenennen(out, st, treffer[0].name, zb)
        stuecke_ = jetzt()

    # 4. Im Sidecar gelöscht → die Notizen ergeben nichts mehr
    stuecke_ = jetzt()
    for st in stuecke_:
        if any(s.name.casefold() == st.abschnitt.name.casefold() for s in segmente):
            continue
        if any(passend(s, st) for s in segmente):
            continue
        if st.zusatz or st.start is None or _deckt_sich(st, stuecke_):
            continue
        e = out[st.start]
        if _spur(e) == st.spur:
            e["marke"] = {k: v for k, v in _marke(e).items() if k != "spur"}
        if (
            st.ende is not None
            and not st.ende_geteilt
            and _art(out[st.ende]) in _ENDET
            and _spur(out[st.ende]) == st.spur
        ):
            out[st.ende]["marke"] = {k: v for k, v in _marke(out[st.ende]).items() if k != "spur"}

    # Was bleibt: weder abgeleitet noch deckungsgleich (die stille Stoppuhr) → Notizpaar
    stuecke_ = jetzt()
    rest = [
        s
        for s in segmente
        if not any(passend(s, st) for st in stuecke_)
        and not any(
            st.abschnitt.name.casefold() == s.name.casefold()
            and _gleich(s.von_s, st.abschnitt.von_s)
            for st in stuecke_
        )
    ]
    return out, rest


def _deckt_sich(st: Stueck, alle: Sequence[Stueck]) -> bool:
    """Liegt ein anderer Abschnitt genau auf ``st`` (dann ist er nicht verloren)?"""
    return any(
        o is not st
        and _gleich(o.abschnitt.von_s, st.abschnitt.von_s)
        and _gleich(o.abschnitt.bis_s, st.abschnitt.bis_s)
        for o in alle
    )


__all__ = [
    "KETTEN",
    "KETTE_MARKE",
    "SPUR_KETTE",
    "ZUSATZ_TRENNER",
    "Stueck",
    "abschnitte",
    "entfernen",
    "geht_mit",
    "kennung",
    "nachziehen",
    "raender_setzen",
    "sidecar_schreiben",
    "start_teilen",
    "start_text",
    "stueck_von",
    "stuecke",
    "umbenennen",
    "verschieben",
]

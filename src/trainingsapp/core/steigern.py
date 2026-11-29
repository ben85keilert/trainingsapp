"""Ein Ziel **steigern** — um feste Werte oder Prozent (Ben, 29.11.2026, P234,
`docs/plan_kurs_editor_steigern.md` §4).

„Im Kurs/Plan soll das Übungsziel — über Wiederholungen und Abschnitte im Timer oder der
Übungsgesamtzeit — erhöht werden können prozentual oder um feste Werte (Wdh +10),
Timerabschnitt +10 %, Zeit +15 % usw.“

Ein `Schritt` nennt, **was** steigt und **um wie viel**:

- ein Feld des Ziels über seinen Schlüssel — ``reps``, ``hold``, ``duration`` (die Übungszeit),
  ``weight`` …; je Satz für sich, wenn das Ziel je Satz steht;
- ein **Abschnitt des Timers** über seinen Namen: ``timer:Arbeit`` (in jedem Teil) oder
  ``timer:Training/Arbeit`` (nur im Teil „Training“);
- die **Runden** des Timers: ``timer:runden`` (jeder Teil, der sich wiederholt — wiederholt
  sich keiner, der erste) oder ``timer:runden:Training``.

Übungszeit und Timer sind getrennt: Steigt das eine, bleibt das andere.

Gerundet wird kaufmännisch — Wiederholungen, Zeiten (ganze Sekunden), Winkel und Strecken auf
ganze Zahlen, Gewichte und freie Zahlen auf zwei Stellen. Bleibt ein Wert durch das Runden
gleich (10 % von 3 Wiederholungen), sagt `bleibt_text` es — nichts wird still aufgerundet.
**Nur erhöhen** (Ben, 29.11.2026, Frage 5): ``um`` ist immer größer als 0.

Gerechnet wird nur aus dem Ziel und dem Timer, die im Plan stehen — nie aus Messwerten
(`docs/recht/00_zweckbestimmung.md`). Wann ein Schritt gilt, entscheidet `core.kursplan`.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final

from .result_spec import FieldSpec, FieldType
from .timer import MAX_ABSCHNITT_S, TimerProfil, dauer_text

#: ``einheit`` eines Schritts in Prozent — leer: in der Einheit des Feldes (Sekunden beim Timer)
PROZENT: Final = "%"
#: Vorsatz eines Schritts am Timer
TIMER: Final = "timer:"
#: … und das Wort für die Runden (``timer:runden``, ``timer:runden:<Teil>``)
RUNDEN: Final = "runden"
#: Größter Schritt — mehr ist ein Tippfehler
MAX_UM: Final = 1000.0

#: Feldarten mit einer Zahl, die sich steigern lässt. Skala, Text, Auswahl, Ja/Nein und
#: abgelesene Werte nicht
STEIGERBAR: Final[frozenset[FieldType]] = frozenset(
    {
        FieldType.INT,
        FieldType.FLOAT,
        FieldType.SET_LIST,
        FieldType.DURATION,
        FieldType.DEGREES,
        FieldType.WEIGHT,
        FieldType.DISTANCE,
    }
)
#: … und die davon, die auf ganze Zahlen gerundet werden — der Rest auf zwei Stellen
_GANZ: Final[frozenset[FieldType]] = frozenset(
    {FieldType.INT, FieldType.SET_LIST, FieldType.DURATION, FieldType.DEGREES, FieldType.DISTANCE}
)


@dataclass(frozen=True, slots=True)
class Schritt:
    """Was steigt und um wie viel — ein Eintrag in ``steigern`` eines Bausteins „Einstellen“.

    >>> Schritt("hold", 10, PROZENT).prozent, Schritt("reps", 10).am_timer
    (True, False)
    >>> s = Schritt("timer:Training/Arbeit", 10, PROZENT)
    >>> s.am_timer, s.teil, s.abschnitt, s.runden
    (True, 'Training', 'Arbeit', False)
    >>> r = Schritt("timer:runden:Training", 1)
    >>> r.runden, r.teil, r.abschnitt
    (True, 'Training', '')
    >>> Schritt("timer:Arbeit", 5).teil, Schritt("timer:runden", 1).teil
    ('', '')
    """

    #: Feldschlüssel des Ziels — oder ``timer:<Abschnitt>``, ``timer:<Teil>/<Abschnitt>``,
    #: ``timer:runden``, ``timer:runden:<Teil>``
    was: str
    #: um wie viel — immer größer als 0
    um: float
    #: `PROZENT` — leer: in der Einheit des Feldes (Wiederholungen, Sekunden, kg …)
    einheit: str = ""

    @property
    def prozent(self) -> bool:
        return self.einheit == PROZENT

    @property
    def am_timer(self) -> bool:
        return self.was.startswith(TIMER)

    @property
    def _rest(self) -> str:
        return self.was[len(TIMER) :] if self.am_timer else ""

    @property
    def runden(self) -> bool:
        """Steigen die Runden des Timers?"""
        return self.am_timer and self._rest.partition(":")[0] == RUNDEN

    @property
    def teil(self) -> str:
        """Der Teil des Timers, in dem der Schritt gilt — leer: in jedem."""
        if self.runden:
            return self._rest.partition(":")[2]
        return self._rest.rpartition("/")[0] if self.am_timer else ""

    @property
    def abschnitt(self) -> str:
        """Der Name des Abschnitts, der steigt — leer bei den Runden und am Ziel."""
        if not self.am_timer or self.runden:
            return ""
        return self._rest.rpartition("/")[2]

    def als_dict(self) -> dict[str, Any]:
        """Wie im Paket (``steigern = [{ was = "hold", um = 10, einheit = "%" }]``).

        >>> Schritt("hold", 10.0, PROZENT).als_dict()
        {'was': 'hold', 'um': 10, 'einheit': '%'}
        >>> Schritt("weight", 2.5).als_dict()
        {'was': 'weight', 'um': 2.5}
        """
        d: dict[str, Any] = {"was": self.was, "um": _zahl_kurz(self.um)}
        if self.einheit:
            d["einheit"] = self.einheit
        return d

    @classmethod
    def aus_dict(cls, roh: Any) -> Schritt | None:
        """Defensiv — ``None`` ohne ``was`` oder ohne ein ``um`` über 0 (nur erhöhen).

        >>> Schritt.aus_dict({"was": " reps ", "um": "10"})
        Schritt(was='reps', um=10.0, einheit='')
        >>> Schritt.aus_dict({"was": "hold", "um": 10, "einheit": "Prozent"}).einheit
        ''
        >>> [Schritt.aus_dict(x) for x in ({"was": "reps", "um": -5}, {"um": 3}, "kaputt")]
        [None, None, None]
        >>> Schritt.aus_dict({"was": "reps", "um": 1e9}).um
        1000.0
        """
        if not isinstance(roh, Mapping):
            return None
        was = str(roh.get("was") or "").strip()
        try:
            um = float(roh.get("um"))  # type: ignore[arg-type]  # None → TypeError
        except (TypeError, ValueError):
            return None
        if not was or was == TIMER or not math.isfinite(um) or um <= 0:
            return None
        einheit = PROZENT if str(roh.get("einheit") or "").strip() == PROZENT else ""
        return cls(was, min(um, MAX_UM), einheit)


def schritte_lesen(roh: Any) -> list[Schritt]:
    """Die Schritte eines Bausteins aus dem Paket — Unbrauchbares fällt weg, je ``was`` gilt
    der erste.

    >>> [s.was for s in schritte_lesen([{"was": "reps", "um": 10}, {"was": "reps", "um": 5},
    ...                                 {"was": "hold"}, {"was": "timer:Arbeit", "um": 10}])]
    ['reps', 'timer:Arbeit']
    >>> schritte_lesen("kaputt")
    []
    """
    if not isinstance(roh, list):
        return []
    ergebnis: list[Schritt] = []
    for eintrag in roh:
        schritt = Schritt.aus_dict(eintrag)
        if schritt is not None and all(s.was != schritt.was for s in ergebnis):
            ergebnis.append(schritt)
    return ergebnis


def schritte_dict(schritte: Iterable[Schritt]) -> list[dict[str, Any]]:
    """Das Gegenstück zu `schritte_lesen`.

    >>> schritte_dict([Schritt("reps", 10), Schritt("timer:runden", 1)])
    [{'was': 'reps', 'um': 10}, {'was': 'timer:runden', 'um': 1}]
    """
    return [s.als_dict() for s in schritte]


# ---------------------------------------------------------------------------
# Rechnen
# ---------------------------------------------------------------------------


def steigerbar(feld: FieldSpec) -> bool:
    """Lässt sich das Feld steigern — trägt es eine Zahl, die man erhöht?

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> [steigerbar(vorrat_feld(k)) for k in ("reps", "hold", "duration", "weight", "scale")]
    [True, True, True, True, False]
    """
    return feld.type in STEIGERBAR


def ganz(feld: FieldSpec) -> bool:
    """Wird auf ganze Zahlen gerundet? Wiederholungen, Zeiten, Winkel, Strecken — Gewicht und
    freie Zahlen nicht.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> ganz(vorrat_feld("reps")), ganz(vorrat_feld("duration")), ganz(vorrat_feld("weight"))
    (True, True, False)
    """
    return feld.type in _GANZ


def zahl_steigern(alt: float, schritt: Schritt, *, ganz: bool = True) -> float:
    """Eine Zahl um den Schritt erhöht und kaufmännisch gerundet — ganz oder auf zwei Stellen.

    >>> zahl_steigern(48, Schritt("hold", 10, PROZENT)), zahl_steigern(12, Schritt("reps", 10))
    (53.0, 22.0)
    >>> zahl_steigern(5, Schritt("reps", 10, PROZENT)), zahl_steigern(3, Schritt("reps", 10, "%"))
    (6.0, 3.0)
    >>> zahl_steigern(22.5, Schritt("weight", 10, PROZENT), ganz=False)
    24.75
    """
    neu = alt * (1 + schritt.um / 100) if schritt.prozent else alt + schritt.um
    stelle = Decimal("1") if ganz else Decimal("0.01")
    return float(Decimal(repr(neu)).quantize(stelle, rounding=ROUND_HALF_UP))


def _ist_zahl(wert: Any) -> bool:
    return isinstance(wert, int | float) and not isinstance(wert, bool) and math.isfinite(wert)


def wert_steigern(wert: Any, schritt: Schritt, feld: FieldSpec) -> Any:
    """Ein Wert des Ziels nach dem Schritt — eine Zahl oder je Satz eine; was keine Zahl ist,
    bleibt. Ganze Zahlen bleiben ``int``.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> wert_steigern([12, 12, 15], Schritt("reps", 10), vorrat_feld("reps"))
    [22, 22, 25]
    >>> wert_steigern(300, Schritt("duration", 15, PROZENT), vorrat_feld("duration"))
    345
    >>> wert_steigern(20.0, Schritt("weight", 2.5), vorrat_feld("weight"))
    22.5
    >>> wert_steigern("links", Schritt("side", 1), vorrat_feld("side"))
    'links'
    """
    if not steigerbar(feld):
        return wert
    rund = ganz(feld)

    def eins(x: Any) -> Any:
        if not _ist_zahl(x):
            return x
        neu = zahl_steigern(float(x), schritt, ganz=rund)
        return int(neu) if rund or (isinstance(x, int) and neu.is_integer()) else neu

    if isinstance(wert, list):
        return [eins(x) for x in wert]
    return eins(wert)


def ziel_steigern(
    ziel: Mapping[str, Any],
    schritte: Iterable[Schritt],
    feld_von: Callable[[str], FieldSpec],
) -> dict[str, Any]:
    """Das Ziel nach den Schritten am Ziel (die am Timer bleiben außen vor) — eine Kopie.
    Ein Feld, das das Ziel nicht hat, steigt nicht: Es gibt nichts, wovon es ausginge.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> ziel_steigern({"reps": [12, 12], "duration": 300, "side": "links"},
    ...               [Schritt("reps", 10), Schritt("duration", 15, PROZENT),
    ...                Schritt("hold", 10), Schritt("timer:Arbeit", 10)], vorrat_feld)
    {'reps': [22, 22], 'duration': 345, 'side': 'links'}
    """
    neu = copy.deepcopy(dict(ziel))
    for s in schritte:
        if not s.am_timer and s.was in neu:
            neu[s.was] = wert_steigern(neu[s.was], s, feld_von(s.was))
    return neu


def _teile(profil: TimerProfil) -> list[tuple[str, Any]]:
    """Die Teile des Profils mit ihrem Namen — der erste ist das Profil selbst (``abschnitte``,
    ``runden``), die weiteren stehen in ``teile``. Beide haben ``abschnitte`` und ``runden``."""
    return [(profil.teil_name, profil), *((t.name, t) for t in profil.teile)]


def _gleich_name(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def timer_steigern(profil: TimerProfil, schritte: Iterable[Schritt]) -> TimerProfil:
    """Der Timer nach den Schritten am Timer — eine Kopie mit derselben ID und demselben
    Vermerk; ob daraus eine eigene Kopie wird, entscheidet der Aufrufer. Abschnitte werden über
    ihren Namen gefunden (Groß und klein egal), ganze Sekunden, höchstens `MAX_ABSCHNITT_S`.

    >>> from trainingsapp.core.timer import Abschnitt, Teil
    >>> p = TimerProfil(name="Intervalle", abschnitte=[Abschnitt("Arbeit", 30),
    ...                 Abschnitt("Pause", 15)], runden=8)
    >>> neu = timer_steigern(p, [Schritt("timer:arbeit", 10, PROZENT), Schritt("timer:runden", 1),
    ...                          Schritt("reps", 10)])
    >>> neu.kurztext(), neu.gesamt_s(), neu.id == p.id, p.kurztext()  # das alte bleibt
    ('0:33 Arbeit · 0:15 Pause · 9 Runden', 432, True, '0:30 Arbeit · 0:15 Pause · 8 Runden')

    Mit Teilen: ohne Teil steigt der Abschnitt überall; die Runden ohne Teil in jedem, der
    sich wiederholt.

    >>> f = TimerProfil(name="Planke", abschnitte=[Abschnitt("Vorbereitung", 10)],
    ...     teile=[Teil([Abschnitt("Halten", 60), Abschnitt("Pause", 30)], 3, "Training")])
    >>> g = timer_steigern(f, [Schritt("timer:Training/Halten", 5), Schritt("timer:runden", 1)])
    >>> g.kurztext()
    '0:10 Vorbereitung → Training: 4 × (1:05 Halten · 0:30 Pause)'
    >>> timer_steigern(f, [Schritt("timer:Cooldown", 10)]) == f  # nichts zu finden
    True
    """
    neu = TimerProfil.aus_dict(profil.als_dict())
    if neu is None:  # pragma: no cover — ein Profil liest sich immer wieder
        return copy.deepcopy(profil)
    neu.bibliothek_stand = profil.bibliothek_stand
    teile = _teile(neu)
    wiederholt = [t for _, t in teile if t.runden > 1]
    for s in schritte:
        if not s.am_timer:
            continue
        for name, teil in teile:
            if s.teil and not _gleich_name(s.teil, name):
                continue
            if s.runden:
                if not s.teil and not any(teil is t for t in wiederholt or [teile[0][1]]):
                    continue
                teil.runden = max(1, int(zahl_steigern(teil.runden, s)))
                continue
            for a in teil.abschnitte:
                if _gleich_name(a.name, s.abschnitt):
                    a.dauer_s = min(max(1, int(zahl_steigern(a.dauer_s, s))), MAX_ABSCHNITT_S)
    return neu


# ---------------------------------------------------------------------------
# Texte
# ---------------------------------------------------------------------------


def _zahl_kurz(x: float) -> float | int:
    return int(x) if float(x).is_integer() else x


def _komma(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _zeit(feld: FieldSpec) -> bool:
    return feld.unit == "s" or feld.type == FieldType.DURATION


def _zeit_text(sekunden: float) -> str:
    """„48 s“ unter zwei Minuten, sonst „5:45 min“ — wie ein Ziel im Kurs genannt wird."""
    if sekunden < 120:
        return f"{_komma(sekunden)} s"
    ganz_ = round(sekunden)
    return f"{ganz_ // 60} min" if ganz_ % 60 == 0 else f"{ganz_ // 60}:{ganz_ % 60:02d} min"


def wert_text(feld: FieldSpec, wert: Any) -> str:
    """Ein Wert des Ziels, knapp: „48 s“, „3 × 22 Wdh.“, „12/12/15 Wdh.“, „5:45 min“, „22,5 kg“.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> wert_text(vorrat_feld("hold"), [48]), wert_text(vorrat_feld("reps"), [22, 22, 22])
    ('48 s', '3 × 22 Wdh.')
    >>> wert_text(vorrat_feld("reps"), [12, 12, 15]), wert_text(vorrat_feld("duration"), 345)
    ('12/12/15 Wdh.', '5:45 min')
    >>> wert_text(vorrat_feld("weight"), 22.5), wert_text(vorrat_feld("hold"), [30, 30])
    ('22,5 kg', '2 × 30 s')
    """
    werte = wert if isinstance(wert, list) else [wert]
    if not werte or not all(_ist_zahl(x) for x in werte):
        return str(wert)
    zeit = _zeit(feld)
    if len(werte) > 1 and len(set(werte)) == 1:
        einzeln = _zeit_text(werte[0]) if zeit else _komma(werte[0])
        menge = f"{len(werte)} × {einzeln}"
    elif len(werte) > 1:
        menge = "/".join(_komma(x) for x in werte)
        return f"{menge} s" if zeit else f"{menge} {feld.unit}".strip()
    else:
        menge = _zeit_text(werte[0]) if zeit else _komma(werte[0])
    if zeit:
        return menge
    return f"{menge} {feld.unit}".strip() if feld.unit else menge


def um_text(schritt: Schritt, feld: FieldSpec | None = None) -> str:
    """Der Schritt in Worten: „+10 %“, „+10 Wdh.“, „+15 s“, „+2,5 kg“, „+1 Runde“.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> um_text(Schritt("hold", 10, PROZENT)), um_text(Schritt("reps", 10), vorrat_feld("reps"))
    ('+10 %', '+10 Wdh.')
    >>> um_text(Schritt("timer:Arbeit", 5)), um_text(Schritt("timer:runden", 2))
    ('+5 s', '+2 Runden')
    >>> um_text(Schritt("timer:runden", 1)), um_text(Schritt("weight", 2.5), vorrat_feld("weight"))
    ('+1 Runde', '+2,5 kg')
    """
    zahl = _komma(schritt.um)
    if schritt.prozent:
        return f"+{zahl} %"
    if schritt.runden:
        return f"+{zahl} Runde" if schritt.um == 1 else f"+{zahl} Runden"
    if schritt.am_timer or (feld is not None and _zeit(feld)):
        return f"+{zahl} s"
    einheit = feld.unit if feld is not None else ""
    return f"+{zahl} {einheit}".strip()


def bleibt_text(feld: FieldSpec, wert: Any, schritt: Schritt) -> str:
    """Der Satz, wenn das Runden den Schritt verschluckt: „Wiederholungen bleibt 3 Wdh.
    (10 % sind weniger als 1 Wdh.)“.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> bleibt_text(vorrat_feld("reps"), [3], Schritt("reps", 10, PROZENT))
    'Wiederholungen bleibt 3 Wdh. (10 % sind weniger als 1 Wdh.)'
    """
    kleinste = "1" if ganz(feld) else "0,01"
    einheit = "s" if _zeit(feld) else feld.unit
    eins = f"{kleinste} {einheit}".strip()
    return (
        f"{feld.label} bleibt {wert_text(feld, wert)} "
        f"({um_text(schritt, feld).removeprefix('+')} sind weniger als {eins})"
    )


def ziel_text(feld: FieldSpec, alt: Any, neu: Any, schritt: Schritt) -> str:
    """Eine Zeile für Vorschau und Sammelkarte: „Haltezeit von 48 s auf 53 s (+10 %)“ — oder,
    wenn das Runden den Schritt verschluckt, `bleibt_text`. Ohne Pfeil: „→“ kennt die Schrift
    der App nicht (Web-Foto 29.11.2026, wie schon am 26.11.).

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> ziel_text(vorrat_feld("hold"), [48], [53], Schritt("hold", 10, PROZENT))
    'Haltezeit von 48 s auf 53 s (+10 %)'
    >>> ziel_text(vorrat_feld("reps"), [12, 12, 12], [22, 22, 22], Schritt("reps", 10))
    'Wiederholungen von 3 × 12 Wdh. auf 3 × 22 Wdh. (+10 Wdh.)'
    >>> ziel_text(vorrat_feld("duration"), 300, 345, Schritt("duration", 15, PROZENT))
    'Zeit von 5 min auf 5:45 min (+15 %)'
    """
    if alt == neu:
        return bleibt_text(feld, alt, schritt)
    return (
        f"{feld.label} von {wert_text(feld, alt)} auf {wert_text(feld, neu)} "
        f"({um_text(schritt, feld)})"
    )


def timer_text(alt: TimerProfil, neu: TimerProfil, schritte: Iterable[Schritt]) -> str:
    """Was ein Schritt am Timer bewirkt: „Timer „Arbeit“ von 0:30 auf 0:33 (+10 %), Runden von
    8 auf 9 (+1 Runde)“ — je Schritt der erste Abschnitt bzw. Teil, den er trifft; was nichts
    trifft, fehlt. Ohne Wirkung: leer.

    >>> from trainingsapp.core.timer import Abschnitt
    >>> p = TimerProfil(name="Intervalle", abschnitte=[Abschnitt("Arbeit", 30),
    ...                 Abschnitt("Pause", 15)], runden=8)
    >>> s = [Schritt("timer:Arbeit", 10, PROZENT), Schritt("timer:runden", 1),
    ...      Schritt("timer:Cooldown", 5)]
    >>> timer_text(p, timer_steigern(p, s), s)
    'Timer „Arbeit“ von 0:30 auf 0:33 (+10 %), Runden von 8 auf 9 (+1 Runde)'
    >>> timer_text(p, p, s)
    ''
    """
    alt_teile, neu_teile = _teile(alt), _teile(neu)
    stuecke: list[str] = []
    for s in schritte:
        if not s.am_timer:
            continue
        for (name, a), (_, b) in zip(alt_teile, neu_teile, strict=True):
            if s.teil and not _gleich_name(s.teil, name):
                continue
            if s.runden:
                if a.runden != b.runden:
                    stuecke.append(f"Runden von {a.runden} auf {b.runden} ({um_text(s)})")
                    break
                continue
            paar = next(
                (
                    (x, y)
                    for x, y in zip(a.abschnitte, b.abschnitte, strict=True)
                    if _gleich_name(x.name, s.abschnitt) and x.dauer_s != y.dauer_s
                ),
                None,
            )
            if paar is not None:
                x, y = paar
                stuecke.append(
                    f"„{x.name}“ von {dauer_text(x.dauer_s)} auf {dauer_text(y.dauer_s)} "
                    f"({um_text(s)})"
                )
                break
    return f"Timer {', '.join(stuecke)}" if stuecke else ""


def beschreibung(schritte: Sequence[Schritt], feld_von: Callable[[str], FieldSpec]) -> str:
    """Die Schritte eines Bausteins in einer Zeile — für die Liste „Am Plan“:
    „Haltezeit +10 %, „Arbeit“ +10 %, Runden +1 Runde“.

    >>> from trainingsapp.core.result_spec import vorrat_feld
    >>> beschreibung([Schritt("hold", 10, PROZENT), Schritt("timer:Arbeit", 10, PROZENT),
    ...               Schritt("timer:runden", 1)], vorrat_feld)
    'Haltezeit +10 %, „Arbeit“ +10 %, Runden +1 Runde'
    """
    teile: list[str] = []
    for s in schritte:
        if s.runden:
            teile.append(f"Runden {um_text(s)}")
        elif s.am_timer:
            teile.append(f"„{s.abschnitt}“ {um_text(s)}")
        else:
            feld = feld_von(s.was)
            teile.append(f"{feld.label} {um_text(s, feld)}")
    return ", ".join(teile)


__all__ = [
    "MAX_UM",
    "PROZENT",
    "RUNDEN",
    "STEIGERBAR",
    "TIMER",
    "Schritt",
    "beschreibung",
    "bleibt_text",
    "ganz",
    "schritte_dict",
    "schritte_lesen",
    "steigerbar",
    "timer_steigern",
    "timer_text",
    "um_text",
    "wert_steigern",
    "wert_text",
    "zahl_steigern",
    "ziel_steigern",
    "ziel_text",
]

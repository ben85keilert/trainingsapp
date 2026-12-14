"""Den Gurt trennen, wenn er eine Weile nicht gebraucht wird — für den Akku.

Ben, 14.12.2026: „Wenn nicht gemessen wird, soll nach einer Pause von voreingestellten 10
Minuten der Gurt automatisch getrennt werden, damit die Batterie geschont wird.“

Hier steht nur die Uhr: Wer fragt, sagt bei jedem Blick, ob der Gurt gerade gebraucht wird; ist
er es ununterbrochen `grenze_s` lang nicht, heißt die Antwort „trennen“. Was „gebraucht“ heißt,
entscheiden Messlauf (`devices.messlauf.Messlauf.in_gebrauch`) und Oberfläche
(`ui/gurt_leerlauf.py`). Die Zeit ist eine monotone Uhr in Sekunden — keine Wanduhr, die beim
Umstellen springt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: Die Wahl unter Einstellungen → HRV-Messung (Minuten); 0 = nie trennen
TRENNEN_WAHL_MIN: Final[tuple[int, ...]] = (0, 5, 10, 20, 30, 60)
#: Vorgabe (Ben, 14.12.2026: „voreingestellten 10 Minuten“)
TRENNEN_VORGABE_MIN: Final[int] = 10


def wahl_text(minuten: int) -> str:
    """Wie die Wahl in der Liste heißt.

    >>> [wahl_text(m) for m in (0, 10, 60)]
    ['nie', 'nach 10 min', 'nach 60 min']
    """
    return "nie" if minuten <= 0 else f"nach {minuten} min"


@dataclass
class Leerlauf:
    """Wie lange der Gurt schon ungebraucht verbunden ist.

    >>> l = Leerlauf(grenze_s=600)
    >>> l.pruefen(0.0, in_gebrauch=False), l.pruefen(599.0, in_gebrauch=False)
    (False, False)
    >>> l.pruefen(600.0, in_gebrauch=False)
    True

    Jeder Gebrauch beginnt die Pause von vorn:

    >>> l = Leerlauf(grenze_s=600)
    >>> l.pruefen(0.0, in_gebrauch=False), l.pruefen(500.0, in_gebrauch=True)
    (False, False)
    >>> l.pruefen(501.0, in_gebrauch=False), l.pruefen(1100.0, in_gebrauch=False)
    (False, False)
    >>> l.pruefen(1101.0, in_gebrauch=False), l.rest_s(1101.0)
    (True, 0.0)

    Ohne Grenze („nie“) wird nie getrennt; eine kürzere Grenze gilt sofort:

    >>> l = Leerlauf(grenze_s=0)
    >>> l.pruefen(0.0, in_gebrauch=False), l.pruefen(10_000.0, in_gebrauch=False)
    (False, False)
    >>> l.grenze_s = 300
    >>> l.pruefen(10_001.0, in_gebrauch=False), l.rest_s(10_001.0)
    (False, 300.0)
    """

    #: Nach so vielen Sekunden ohne Gebrauch trennen; 0 = nie
    grenze_s: float
    #: Seit wann der Gurt ungebraucht ist (monotone Uhr) — ``None``: er wird gebraucht
    seit: float | None = None

    def pruefen(self, jetzt: float, *, in_gebrauch: bool) -> bool:
        """Ein Blick: ``True``, wenn jetzt getrennt werden soll."""
        if in_gebrauch or self.grenze_s <= 0:
            self.seit = None
            return False
        if self.seit is None:
            self.seit = jetzt
        return jetzt - self.seit >= self.grenze_s

    def rest_s(self, jetzt: float) -> float | None:
        """Wie lange es bis zum Trennen noch dauert — ``None``, solange nichts läuft."""
        if self.seit is None or self.grenze_s <= 0:
            return None
        return max(0.0, self.grenze_s - (jetzt - self.seit))


__all__ = ["TRENNEN_VORGABE_MIN", "TRENNEN_WAHL_MIN", "Leerlauf", "wahl_text"]

"""Die Einheit in der Oberfläche: bereitstellen, Startleiste, alle starten, beenden.

Den Ablauf führt `devices.einheit.Einheitslauf`; hier hängt er am `AppState`
(`state.einheit`) und an der Seite: Jeder Bereich (Messung, Timer, Ausdauer, später
Plan) hat neben „Start“ den Knopf **Bereitstellen** (Ben, 17.10.2026). Er legt
seinen Teil in die Einheit; die **Startleiste** unter der Titelleiste zeigt alles
Bereitgestellte und startet es gemeinsam. Danach ist sie die **Laufleiste**.

**Einzeln gestartet** (Ben, 18.10.2026): Startet man die Messung oder den Timer für sich,
kommt er trotzdem in die Leiste und den Reiter „Einheit“ (`einzeln_starten`) — läuft schon
eine Einheit, tritt er ihr bei, sonst bildet er eine eigene, die endet, wenn nichts in ihr
mehr läuft. Steht eine Einheit nur bereit, startet er allein wie bisher.

Das Ausdauertraining läuft immer als Einheit (Stufe 2): Sein Teil ist
`devices.strecke_baustein.StreckeBaustein` (``state.ausdauer``, solange er
bereitsteht oder läuft); nach dem Ende tragen `ui.training` Strecke und Tagebuch ein.

**Was läuft, steht da — auch außerhalb einer Einheit** (Ben, 22.10.2026: „Wenn eine Messung
läuft, dann ein Timer startet und endet … Man kann diese wegklicken in Einheit, dann läuft
sie weiter, aber wird nicht mehr angezeigt. Sorge dafür, dass der Betrieb der Bereiche
unabhängig ist, wenn etwas läuft soll das aber angezeigt sein … Die laufende Einheit soll
alles erfassen, es gibt Timer - Messung - GPS“). Leiste und Reiter „Einheit“ zeigten nur,
was in der Einheit steckte: Eine Aufnahme, die man aus der bereitgestellten Einheit nahm
(✕, „Leeren“), ein Timer, der neben einer bereitgestellten Einheit startete, oder ein
verbundener Gurt liefen weiter, standen aber nur noch in der Benachrichtigung. Jetzt
sammelt `ausserhalb` diese Bereiche — dieselben Quellen wie die Benachrichtigung
(`ui.laufend`) —, Leiste und Reiter zeigen sie neben der Einheit, `anzeige_takt` zählt sie
jede Sekunde mit und zeichnet neu, wenn etwas erscheint oder verschwindet. Endet eine
Einheit oder wird sie geleert, steht eine weiterlaufende Aufnahme wieder als eigene da
(`_messung_weiter_zeigen`).

**Zählen mit dem Beschleunigungssensor** (Ben, 4.11.2026, ``docs/plan_beschleunigung.md``
§4.3): Ein Zähllauf ist eine Einheit aus Übung und Zählen, dazu die HRV, die schon aufnimmt
(`ui.uebung_lauf.zaehlen_starten`). Steht er für sich (ohne Uhr), macht er Platz wie eine reine
Messung (`platz_machen`): Das Zählen endet mit ``andere_uebung`` — abgebrochen, unter „Läufe
heute“ einzutragen — und `ZaehlMeldung` sagt es 5 s lang. Eine laufende Uhr wird nie still
beendet. Endet das Zählen von selbst (60 s ohne Bewegung, getrennt), sagt es dieselbe Meldung
mit Grund (`_von_selbst_melden`).

Ohne flet-Import (wie ``ui/laufend.py``): ``page`` braucht nur ``run_task``. Die
Timer-Ansicht (Töne) und das Eintragen der Aufnahme kommen erst beim Aufruf dazu.
Vertrag: ``docs/plan_einheit.md``.
"""

from __future__ import annotations

import asyncio
import contextlib
import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from trainingsapp.config import datenverzeichnis
from trainingsapp.core.einheit import Ereignis, Rolle, Zustand
from trainingsapp.core.laufend import uhr
from trainingsapp.core.models import Exercise
from trainingsapp.core.strecke import SPORT_NAMEN, STILLSTAND_S
from trainingsapp.core.timer import TimerLauf, dauer_text
from trainingsapp.core.zaehlen import ENDE_ANDERE_UEBUNG
from trainingsapp.core.zaehlen_eintrag import nicht_eingetragen_text, von_selbst_text
from trainingsapp.devices.base import Verbindung
from trainingsapp.devices.einheit import (
    Abschluss,
    Einheitslauf,
    HrvBaustein,
    TimerBaustein,
    UebungBaustein,
    UebungKontext,
)
from trainingsapp.devices.gps import GpsQuelle
from trainingsapp.devices.plan_ablauf import PAUSE, UEBERZEIT, PlanAblaufBaustein
from trainingsapp.devices.strecke_baustein import StreckeBaustein
from trainingsapp.devices.zaehlen import ZaehlBaustein
from trainingsapp.ui.components import zaehl_stand

#: So oft frischt die Laufleiste ihre Zeiten auf (s)
ANZEIGE_S = 1.0
#: Vorgabe des Countdowns vor „Alle starten“ (s)
COUNTDOWN_S = 3.0


def bis_zur_vollen_sekunde(dauer_s: float) -> float:
    """Wie lange bis zum nächsten Sekundensprung einer laufenden Zeit — die Anzeige
    schlief sonst fest 1 s und übersprang gelegentlich eine Sekunde (N27).

    >>> bis_zur_vollen_sekunde(12.25), bis_zur_vollen_sekunde(12.0), bis_zur_vollen_sekunde(-2.5)
    (0.75, 1.0, 0.5)
    """
    rest = 1.0 - (dauer_s % 1.0)
    return rest if rest > 0.05 else rest + 1.0


#: Einheiten, deren Stand in der Startleiste gerade jede Sekunde aufgefrischt wird
_IM_BLICK: set[str] = set()


def aktuell(state: Any) -> Einheitslauf | None:
    """Die Einheit in Vorbereitung oder im Lauf — eine beendete zählt nicht mehr."""
    e = state.einheit
    if e is None or e.zustand is Zustand.BEENDET:
        return None
    return e


def in_vorbereitung(state: Any) -> Einheitslauf | None:
    e = aktuell(state)
    return e if e is not None and not e.laeuft else None


def laeuft(state: Any) -> Einheitslauf | None:
    e = aktuell(state)
    return e if e is not None and e.laeuft else None


def _nur_messung(e: Einheitslauf) -> bool:
    """Eine Einheit aus Einzelstarts, in der allein die HRV-Messung (noch) läuft — ein
    beigetretener Timer, der durch ist, zählt nicht mehr (H25: er blockierte sonst jeden
    Start, und ⏹ beendete dann die Aufnahme)."""
    aktive = e.aktive_teile()
    return e.ende_wenn_alles_fertig and bool(aktive) and all(t.art == "hrv" for t in aktive)


def nur_zaehlen(e: Einheitslauf) -> bool:
    """Ein Zähllauf für sich: Übung und Zählen, dazu höchstens die HRV, die schon aufnahm —
    ohne Uhr (`Einheitslauf.ende_mit_zaehlen`; tritt die Uhr bei, endet die Einheit mit ihr)."""
    return (
        e.ende_mit_zaehlen
        and e.timer is None
        and isinstance(e.teil("zaehlen"), ZaehlBaustein)
        and all(t.art in ("plan", "zaehlen", "hrv") for t in e.teile)
    )


@dataclass(frozen=True, slots=True)
class ZaehlMeldung:
    """Ein Zähllauf, der für eine andere Übung Platz machte (``andere_uebung``): 5 s lang
    „Kniebeuge · 12 Wdh. nicht eingetragen“ mit „Eintragen“
    (`ui.uebung_lauf.lauf_eintragen` mit ``einheit_id``). Endete das Zählen von selbst und
    bleibt abgebrochen (`_von_selbst_melden`), steht ``warum`` dahinter: „… — 60 s ohne
    Bewegung“."""

    einheit_id: str
    uebung_id: str
    name: str
    #: was gezählt wurde (Sensor plus Korrektur, alle Sätze)
    wdh: int
    #: warum es von selbst endete (`core.zaehlen_eintrag.von_selbst_text`) — leer: eine
    #: andere Übung
    warum: str = ""
    #: nur Atmung (A3): „Box Breathing · Atmung beendet — 2 min kein Atemzug erkannt“; es gibt
    #: nichts einzutragen (P120), darum kein „Eintragen“
    atmung: bool = False

    @property
    def text(self) -> str:
        if self.atmung:
            return f"{self.name} · Atmung beendet — {self.warum}"
        return nicht_eingetragen_text(self.name, self.wdh, self.warum)


def platz_frei(state: Any) -> bool:
    """Kann eine neue Einheit beginnen (Übung, Plan-Ablauf, Training, Bereitstellen)? Ja,
    wenn keine läuft — oder nur eine für sich gestartete HRV-Messung oder ein Zähllauf ohne
    Uhr (`platz_machen`)."""
    e = laeuft(state)
    return e is None or _nur_messung(e) or nur_zaehlen(e)


def platz_machen(state: Any) -> bool:
    """Platz für eine neue Einheit. Läuft nur eine für sich gestartete HRV-Messung als
    Einheit (seit v0.3.4), endet diese Einheit, die **Aufnahme läuft weiter**: Die neue
    nimmt sie als „läuft schon“ auf, wie vor dem 18.10.2026 (in v0.3.4 verweigerten Übung,
    Plan-Ablauf und Training den Start). Endet die neue, steht die Messung wieder für sich
    in der Leiste (`_messung_weiter_zeigen`).

    Ein Zähllauf ohne Uhr (`nur_zaehlen`) macht ebenso Platz: Das Zählen endet mit
    ``andere_uebung`` (abgebrochen, nichts eingetragen), die Aufnahme läuft weiter, und
    ``state.zaehl_meldung`` hält die Meldung, wenn gezählt wurde (`ZaehlMeldung`). Wer das
    Zählen derselben Übung fortsetzen will (ihre Uhr startet), fragt vorher
    (`ui.uebung_lauf.starten`). ``False``: Es läuft etwas anderes."""
    e = laeuft(state)
    if e is None:
        return True
    if nur_zaehlen(e):
        _zaehlen_platz_machen(state, e)
        return True
    if not _nur_messung(e):
        return False
    e.am_ende_stoppen["hrv"] = False
    e.beenden()
    melden(state)
    return True


def _zaehlen_platz_machen(state: Any, e: Einheitslauf) -> None:
    """Der Zähllauf endet für eine andere Übung — ``andere_uebung``, die Aufnahme läuft
    weiter. Eingetragen wird nichts (`ui.uebung_lauf.nach_dem_ende`)."""
    z = e.teil("zaehlen")
    meldung: ZaehlMeldung | None = None
    if isinstance(z, ZaehlBaustein) and z.abbrechen(ENDE_ANDERE_UEBUNG):
        wdh = z.summe if z.wdh else 0
        if wdh > 0:  # nichts gezählt: nichts einzutragen, keine Meldung
            meldung = ZaehlMeldung(e.id, z.kontext.uebung_id, z.name, wdh)
    e.am_ende_stoppen["hrv"] = False
    e.beenden()
    if meldung is not None:
        state.zaehl_meldung = meldung
    melden(state)


def _neue(state: Any, subject_id: str | None = None) -> Einheitslauf:
    """Die Einheit zum Bereitstellen — eine neue, wenn keine vorbereitet wird. ``subject_id``:
    das Profil, dem sie gehört (Vorgabe das aktive)."""
    e = in_vorbereitung(state)
    if e is not None:
        return e
    if not platz_machen(state):
        raise RuntimeError("Es läuft schon eine Einheit — erst beenden")
    e = Einheitslauf(
        uhr=time.monotonic,
        senke=getattr(state, "einheiten", None),
        subject_id=subject_id or state.profil.id,
    )
    signale = getattr(state, "timer_signale", None)
    if callable(signale):  # „Abschnitte in die HRV-Messung“ gilt auch in der Einheit
        e.timer_notizen = lambda: bool(signale().notizen)
    state.einheit = e
    return e


#: Die Reiter auf „Heute“, solange eine Einheit bereitsteht oder läuft (Ben, 17.10.2026)
REITER_EINHEIT, REITER_TAG = 0, 1


#: Stand des Reiters, wenn nur außerhalb einer Einheit etwas läuft (`heute_reiter`)
_NUR_AUSSERHALB = ("ausserhalb", False)


def heute_reiter(state: Any) -> int:
    """Welcher Reiter auf „Heute“ offen ist: Erscheint eine Einheit oder beginnt sie, öffnet
    „Heute“ auf „Einheit“; wer auf den Tag wechselt, bleibt dort bis zur nächsten Änderung.
    Läuft nur etwas außerhalb einer Einheit (`ausserhalb`), bleibt der Tag vorn — die Leiste
    darüber zeigt es, ein Tipp darauf öffnet „Einheit“. Ohne beides gibt es nur den Tag.

    >>> from types import SimpleNamespace
    >>> heute_reiter(SimpleNamespace(einheit=None, heute_tab=0, heute_tab_stand=None))
    1
    """
    e = aktuell(state)
    if e is None:
        if not ausserhalb(state):
            return REITER_TAG
        if state.heute_tab_stand != _NUR_AUSSERHALB:
            state.heute_tab, state.heute_tab_stand = REITER_TAG, _NUR_AUSSERHALB
        return int(state.heute_tab)
    stand = (e.id, e.laeuft)
    if state.heute_tab_stand != stand:
        state.heute_tab, state.heute_tab_stand = REITER_EINHEIT, stand
    return int(state.heute_tab)


def heute_reiter_waehlen(state: Any, reiter: int) -> None:
    """Die Wahl der Person — sie gilt bis zur nächsten Änderung der Einheit."""
    e = aktuell(state)
    state.heute_tab = reiter
    if e is not None:
        state.heute_tab_stand = (e.id, e.laeuft)
    else:
        state.heute_tab_stand = _NUR_AUSSERHALB if ausserhalb(state) else None


def bereitgestellt(state: Any, art: str) -> bool:
    """Ob ein Teil dieser Art auf den gemeinsamen Start wartet."""
    e = in_vorbereitung(state)
    return e is not None and e.teil(art) is not None


def dabei(state: Any, art: str) -> bool:
    """Ob ein Teil dieser Art in der laufenden Einheit ist."""
    e = laeuft(state)
    return e is not None and e.teil(art) is not None


def besitzt_timer(state: Any, lauf: TimerLauf | None) -> bool:
    """Gehört der Timer einer laufenden Einheit? Dann holt sie seine Marken
    (`TimerLauf.neue_marken` hat nur einen Abnehmer) und `lauf_fuer` ersetzt ihn nicht."""
    e = laeuft(state)
    teil = e.timer if e is not None else None
    return teil is not None and lauf is not None and teil.lauf is lauf


def melden(state: Any) -> None:
    """Startleiste und Ansichten auffrischen — Fehler dort stoppen nichts."""
    for beobachter in list(getattr(state, "einheit_beobachter", {}).values()):
        with contextlib.suppress(Exception):
            beobachter()


# ---------------------------------------------------------------------------
# Bereitstellen
# ---------------------------------------------------------------------------


def hrv_bereitstellen(
    page: Any, state: Any, basis: Any = None, *, zeichnen: bool = True
) -> HrvBaustein | None:
    """Die HRV-Messung in die Einheit — mit verbundenem Gurt (oder laufender Aufnahme).

    ``basis``: wohin eine Aufnahme gespeichert wird, die mit der Einheit endet —
    Vorgabe das Datenverzeichnis (wie beim Stopp in der Messung)."""
    lauf = state.messlauf
    if lauf is None:
        return None
    teil = HrvBaustein(lauf, basis=basis if basis is not None else datenverzeichnis())
    _ersetzen(page, state, teil, zeichnen=zeichnen)
    return teil


def einzeln_starten(
    page: Any, state: Any, teil: Any, *, subject_id: str | None = None
) -> Einheitslauf | None:
    """Ein Dienst, der für sich startet (Timer, HRV-Messung), kommt in die Leiste und in den
    Reiter „Einheit“ (Ben, 18.10.2026: „auch wenn die Dienste nicht direkt verbunden
    wurden. Ohne die manuelle Verbindung kann man die ja trotzdem noch verketten“).

    - Läuft eine Einheit ohne einen Teil dieser Art: Er tritt ihr bei (`Einheitslauf.beitreten`)
      und bekommt ihre Achse — Marken in der HRV-Aufnahme, Intervalle zum Training.
    - Läuft keine: Er ist eine eigene Einheit, die endet, wenn nichts in ihr mehr läuft
      (`Einheitslauf.ende_wenn_alles_fertig`) — der Timer mit seinem Ende, die Messung mit
      ihrem Stopp.

    ``None``: Er startet allein wie bisher — eine Einheit steht nur bereit (sie bleibt
    unangetastet), zählt gerade herunter, hat schon einen Teil dieser Art, oder ein
    Plan-Ablauf führt den Timer selbst.
    """
    e = laeuft(state)
    if e is not None:
        if e.zustand is not Zustand.LAEUFT or e.teil(teil.art) is not None:
            return None
        if isinstance(teil, TimerBaustein) and (e.timer is not None or e.teil("plan")):
            return None  # ein Plan-Ablauf oder eine Übung führt ihre Timer selbst
        teil_beitreten(page, state, e, teil)
        return e
    if in_vorbereitung(state) is not None:
        return None
    e = _neue(state, subject_id)
    e.hinzufuegen(teil)
    e.ende_wenn_alles_fertig = True
    return alle_starten(page, state, 0.0)


def teil_beitreten(page: Any, state: Any, e: Einheitslauf, teil: Any) -> None:
    """Ein Teil tritt der laufenden Einheit bei (`Einheitslauf.beitreten`) — ein Timer tickt
    dann in der Oberfläche mit (Töne, Leiste). So treten Uhr und Zählen derselben Übung
    einander bei (`ui.uebung_lauf`).

    Raises:
        RuntimeError: Die Einheit läuft nicht (vorbereitet, im Countdown, beendet).
        ValueError: Ein Teil dieser Art ist schon dabei.
    """
    e.beitreten(teil)
    if isinstance(teil, TimerBaustein):
        _timer_ticken(page, state, e)
    melden(state)
    state.neu_zeichnen()


def timer_bereitstellen(
    page: Any, state: Any, lauf: TimerLauf, *, zeichnen: bool = True
) -> TimerBaustein:
    """Der Timer in die Einheit; eine HRV, die schon aufnimmt, kommt mit (nur Marken) — wie
    bei Übung und Training (H30)."""
    teil = TimerBaustein(lauf)
    _ersetzen(page, state, teil, zeichnen=False)
    e = in_vorbereitung(state)
    messlauf = state.messlauf
    if e is not None and e.hrv is None and messlauf is not None and messlauf.aufnahme is not None:
        hrv_bereitstellen(page, state, zeichnen=False)
    if zeichnen:
        state.neu_zeichnen()
    return teil


def teil_bereitstellen(page: Any, state: Any, teil: Any, *, zeichnen: bool = True) -> Einheitslauf:
    """Einen Teil in die Einheit (eine neue, wenn keine vorbereitet wird) — einer gleicher
    Art wird ersetzt. Gibt die Einheit zurück."""
    _ersetzen(page, state, teil, zeichnen=zeichnen)
    e = in_vorbereitung(state)
    assert e is not None
    return e


def ausdauer_bereitstellen(
    page: Any, state: Any, uebung: Exercise | str, quelle: GpsQuelle | None
) -> StreckeBaustein:
    """Das Training einer Übung mit GPS in die Einheit — mit GPS (es sucht schon Empfang)
    oder ohne (Laufband).

    ``uebung``: die gewählte Übung (GPS je Übung, Ben 13.11.2026) — oder nur eine Rechenart
    (``"gehen"``): dann die erste GPS-Übung dieser Art, ohne eine solche ein Training ohne
    Übung (es heißt nach der Rechenart und bekommt keinen Tagebucheintrag).

    Ist ein Gurt verbunden oder läuft eine Aufnahme, kommt die HRV mit (wie früher beim
    Training); herausnehmen lässt sie sich in der Startleiste.
    """
    from trainingsapp.ui.training import Streckendatei, gps_uebung

    if isinstance(uebung, str):
        sportart = uebung
        gewaehlt = gps_uebung(state, None, sportart)
    else:
        sportart, gewaehlt = uebung.gps.art, uebung
    uebung_id = gewaehlt.id if gewaehlt is not None else ""
    ablage = (
        Streckendatei(sportart, state.profil.id, uebung_id=uebung_id)
        if quelle is not None
        else None
    )
    auto_pause = state.training_einstellungen().auto_pause
    teil = StreckeBaustein(
        quelle,
        sportart,
        ablage=ablage,
        stillstand_s=STILLSTAND_S if auto_pause else math.inf,
        uebung_id=uebung_id,
        name=gewaehlt.name if gewaehlt is not None else "",
    )
    _ersetzen(page, state, teil)
    state.ausdauer = teil
    e = in_vorbereitung(state)
    lauf = state.messlauf
    if (
        e is not None
        and e.hrv is None
        and lauf is not None
        and (lauf.aufnahme is not None or lauf.status.verbindung == Verbindung.VERBUNDEN)
    ):
        hrv_bereitstellen(page, state)
    return teil


def ausdauer_teil(state: Any) -> StreckeBaustein | None:
    """Der Trainingsteil der aktuellen Einheit (bereitgestellt oder laufend)."""
    e = aktuell(state)
    teil = e.teil("gps") if e is not None else None
    return teil if isinstance(teil, StreckeBaustein) else None


def _ersetzen(page: Any, state: Any, teil: Any, *, zeichnen: bool = True) -> None:
    """``zeichnen=False``: Wer mehrere Teile nacheinander bereitstellt, zeichnet einmal am
    Ende — jeder Neuaufbau des Ansichtsstapels kostet und war der Auslöser für
    „not registered“-Antworten an ersetzte Controls (N22)."""
    e = _neue(state)
    if e.teil(teil.art) is not None:
        e.entfernen(teil.art)
    e.hinzufuegen(teil)
    _vorbereiten(page, state, e)
    melden(state)
    if zeichnen:
        state.neu_zeichnen()


def _vorbereiten(page: Any, state: Any, e: Einheitslauf) -> None:
    async def vorbereiten() -> None:
        await e.vorbereiten()
        melden(state)

    with contextlib.suppress(Exception):
        page.run_task(vorbereiten)
    if e.id not in _IM_BLICK:
        _IM_BLICK.add(e.id)
        try:
            page.run_task(_stand_zeigen, state, e)
        except Exception:  # sonst bliebe die Einheit „im Blick“, ohne je aufzufrischen
            _IM_BLICK.discard(e.id)


async def _stand_zeigen(state: Any, e: Einheitslauf) -> None:
    """Solange vorbereitet wird, jede Sekunde der Stand in die Startleiste — die
    Genauigkeit des GPS, „bereit“. Danach zählt die Laufleiste (`_anzeigen`)."""
    try:
        while in_vorbereitung(state) is e:
            melden(state)
            await asyncio.sleep(ANZEIGE_S)
    finally:
        _IM_BLICK.discard(e.id)


def zuruecknehmen(page: Any, state: Any, art: str) -> None:
    """Einen Teil wieder aus der Startleiste — ohne Teile verschwindet sie. Eine Aufnahme,
    die schon lief, läuft weiter: neben der Einheit (`ausserhalb`) bzw., ist keine mehr da,
    wieder als eigene (Ben, 22.10.2026: „dann läuft sie weiter, aber wird nicht mehr
    angezeigt“)."""
    e = in_vorbereitung(state)
    if e is None or e.teil(art) is None:
        return
    teil = e.teil(art)
    e.entfernen(art)
    _aufraeumen(page, teil)
    if state.ausdauer is teil:
        state.ausdauer = None
    if not e.teile:
        state.einheit = None
        if _messung_eigen_zeigen(page, state):
            return  # sie zeichnet selbst (`alle_starten`)
    melden(state)
    state.neu_zeichnen()


def leeren(page: Any, state: Any) -> None:
    """Die Startleiste leeren — nichts startet. Eine Aufnahme, die schon lief, steht danach
    wieder als eigene da (`zuruecknehmen`)."""
    e = in_vorbereitung(state)
    if e is None:
        return
    for teil in list(e.teile):
        _aufraeumen(page, teil)
        if state.ausdauer is teil:
            state.ausdauer = None
    state.einheit = None
    if _messung_eigen_zeigen(page, state):
        return
    melden(state)
    state.neu_zeichnen()


def _messung_eigen_zeigen(page: Any, state: Any) -> bool:
    """Ohne Einheit: Läuft eine Aufnahme, wird sie wieder eine eigene (`_messung_weiter_zeigen`)
    — ``True``, wenn das geschah (dann ist schon neu gezeichnet). Wirft nie."""
    try:
        return _messung_weiter_zeigen(page, state)
    except Exception:
        return False


def _aufraeumen(page: Any, teil: Any) -> None:
    """Ein bereitgestellter Teil, der nicht startet, gibt frei, was er hielt (GPS)."""
    fertig = getattr(teil, "abschliessen_async", None)
    if fertig is None:
        return

    async def aufraeumen() -> None:
        with contextlib.suppress(Exception):
            await fertig(True)

    with contextlib.suppress(Exception):
        page.run_task(aufraeumen)


# ---------------------------------------------------------------------------
# Start, Lauf, Ende
# ---------------------------------------------------------------------------


def titel(e: Einheitslauf) -> str:
    """Ein kurzer Name aus den Teilen — „Laufen · Intervall 4 × 4“, „Planke“, „HRV-Messung“ …"""
    namen: list[str] = []
    if isinstance(u := e.teil("plan"), UebungBaustein | PlanAblaufBaustein) and u.name:
        return u.name
    if isinstance(z := e.teil("zaehlen"), ZaehlBaustein) and z.name:
        return z.name  # Zählen ohne Übung — die App baut das nicht, es bleibt lesbar
    if (g := e.teil("gps")) is not None:
        namen.append(
            getattr(g, "name", "") or SPORT_NAMEN.get(getattr(g, "sportart", ""), "Training")
        )
    if (t := e.timer) is not None:
        namen.append(t.lauf.profil.markenname)  # der Titel wird die Marke „…: Start“
    return " · ".join(namen) or "HRV-Messung"


def alle_starten(
    page: Any,
    state: Any,
    countdown_s: float = 0.0,
    *,
    eintragen: Callable[[Any, Any, str | None], Any] | None = None,
) -> Einheitslauf | None:
    """„Alle starten“ — synchron auf einen Zeitpunkt, dann läuft der Takt.

    ``eintragen(state, gespeichert, subject_id)``: trägt eine HRV-Aufnahme ein, die
    mit der Einheit endete (Vorgabe `ui.views.messung.aufnahme_eintragen`).
    """
    e = in_vorbereitung(state)
    if e is None or not e.teile:
        return None
    hrv = e.hrv
    if hrv is not None and not hrv.bereit:
        # „Trotzdem starten“ ohne Gurt: Die HRV bleibt draußen — sonst liefe eine leere
        # Aufnahme, und die Leiste behauptete „HRV läuft seit …“ (H31)
        e.entfernen("hrv")
        e.warnung = "HRV-Messung nicht dabei — kein Gurt verbunden"
        if not e.teile:
            melden(state)
            return None
    if not e.titel:
        e.titel = titel(e)
    e.beobachter = lambda neu: _ereignisse(page, state, e, neu)
    e.starten(countdown_s)
    if e.zustand is Zustand.LAEUFT:
        _timer_ticken(page, state, e)
    page.run_task(_dienst, state, e, True)
    page.run_task(_laufen, page, state, e, eintragen)
    page.run_task(_anzeigen, state, e)
    melden(state)
    state.neu_zeichnen()
    return e


def _timer_ticken(page: Any, state: Any, e: Einheitslauf) -> None:
    """Der Timer der Einheit tickt in der Oberfläche weiter — für Töne und Leiste."""
    if e.timer is None:
        return
    from trainingsapp.ui.timer_takt import ticker_starten  # flet-frei (CI ohne flet)

    alt = getattr(state, "timer", None)
    if alt is not None and alt is not e.timer.lauf and alt.laeuft:
        # Ein Timer, der während des Countdowns für sich startete, verlöre jetzt seinen
        # Ticker (Töne, Marken) und liefe stumm weiter — lieber beenden und sagen (H29)
        alt.abbrechen()
        e.warnung = "Der für sich gestartete Timer wurde beendet — der Timer der Einheit läuft"
    state.timer = e.timer.lauf
    with contextlib.suppress(Exception):
        ticker_starten(page, state)


def _ereignisse(page: Any, state: Any, e: Einheitslauf, neu: list[Ereignis]) -> None:
    """Nach jedem Takt mit Neuem: Ticker nach dem Countdown, Ton je Kilometer, Notizen
    in der Ansicht."""
    if any((x.quelle, x.art) in (("einheit", "start"), ("plan", "uebung_start")) for x in neu):
        _timer_ticken(page, state, e)  # auch der Timer jeder Übung eines Plan-Ablaufs
    if isinstance(e.teil("plan"), PlanAblaufBaustein):
        from trainingsapp.ui.plan_ablauf import nach_der_uebung, schritt_einrichten

        # Takt und Zählen des laufenden Schritts — auch wenn die Workout-Ansicht zu ist (N62)
        with contextlib.suppress(Exception):
            schritt_einrichten(page, state, e)
        for x in neu:
            if x.quelle == "plan" and x.art == "uebung_ende":
                try:  # je Übung eintragen, sobald sie endet
                    nach_der_uebung(state, e, x)
                except Exception as fehler:
                    e.warnung = f"Übung nicht eingetragen: {fehler}"
    if any(x.quelle == "gps" and x.art == "km" for x in neu):
        with contextlib.suppress(Exception):
            page.run_task(_km_signal, state)
    if e.hrv is not None and any(x.quelle in ("timer", "gps", "plan") for x in neu):
        for beobachter in list(state.notiz_beobachter.values()):
            with contextlib.suppress(Exception):
                beobachter()
    melden(state)
    _von_selbst_melden(state, e, neu)
    if (
        not e.ende_mit_zaehlen
        and any((x.quelle, x.art) == ("zaehlen", "zaehlen_ende") for x in neu)
        and not getattr(e.teil("zaehlen"), "von_aussen", False)
    ):
        # Das Zählen endete von selbst (keine Bewegung, getrennt), die Uhr der Einheit läuft
        # weiter: einmal neu zeichnen, sonst stünden in Uhr und Timer noch −1/+1
        # (`components.zaehlen`). Endete es auf einen Tipp (`uebung_lauf.zaehlen_beenden`:
        # „Fertig“, „Zählen abbrechen“, Abhaken), zeichnet der Handler selbst — erst nach dem
        # Eintragen; ein Neubau hier, mitten im Handler, zeigte den Stand davor
        with contextlib.suppress(Exception):
            state.neu_zeichnen()


def _von_selbst_melden(state: Any, e: Einheitslauf, neu: list[Ereignis]) -> None:
    """Endete das Zählen eben von selbst (`core.zaehlen.KEINE_BEWEGUNG_S` ohne Wiederholung,
    das Gerät getrennt, keine Daten, der Satz zu lang für den Puffer) und bleibt abgebrochen,
    sagt es dieselbe Meldung wie bei einer anderen Übung — mit Grund und „Eintragen“:
    „Kniebeuge · 12 Wdh. nicht eingetragen — 60 s ohne Bewegung“ bzw. „— Sensor getrennt“,
    „— keine Daten vom Sensor“ (`ZaehlMeldung`, `core.zaehlen_eintrag.von_selbst_text`).
    Nichts gezählt: nichts einzutragen, keine Meldung; endete es auf einen Tipp, sieht die
    Person es selbst.

    Sie liegt in ``state.zaehl_meldung``; gezeigt wird sie mit dem nächsten Aufbau der
    Ansicht (`ui.app`: nie über einem Dialog) — ohne Uhr endet die Einheit und zeichnet neu
    (`_laufen`), mit Uhr zeichnet `_ereignisse` neu. Wer sie zeigt, holt sie ab
    (`ui.uebung_lauf.meldung_abholen`) — so kommt sie einmal."""
    if not any((x.quelle, x.art) == ("zaehlen", "zaehlen_ende") for x in neu):
        return
    z = e.teil("zaehlen")
    if not isinstance(z, ZaehlBaustein) or z.von_aussen:
        return
    warum = von_selbst_text(z.grund, getrennt=z.getrennt, ohne_daten=z.ohne_daten)
    if not warum:
        return
    if not z.wdh:
        # Nur Atmung: nichts einzutragen — die Meldung sagt nur, warum es endete
        # („— 2 min kein Atemzug erkannt“, Plan §4.5)
        state.zaehl_meldung = ZaehlMeldung(e.id, z.kontext.uebung_id, z.name, 0, warum, atmung=True)
        return
    if isinstance(e.teil("plan"), PlanAblaufBaustein):
        # Im Workout trägt der Schritt an seinem Ende ein, was gezählt wurde
        # (`ui.plan_ablauf.nach_der_uebung`) — „nicht eingetragen · Eintragen“ trüge dieselben
        # Sätze ein zweites Mal ein (N60)
        return
    wdh = z.summe
    if wdh > 0:
        state.zaehl_meldung = ZaehlMeldung(e.id, z.kontext.uebung_id, z.name, wdh, warum)


async def _km_signal(state: Any) -> None:
    """An jedem Kilometer ein Ton und eine Vibration (wie früher beim Training)."""
    ton = getattr(state, "ton", None)
    if ton is not None and getattr(state, "toene_geladen", False):
        with contextlib.suppress(Exception):
            await ton.spielen("wechsel")
    haptik = getattr(state, "haptik", None)
    if haptik is not None:
        with contextlib.suppress(Exception):
            await haptik.vibrate()


async def _laufen(
    page: Any,
    state: Any,
    e: Einheitslauf,
    eintragen: Callable[[Any, Any, str | None], Any] | None,
) -> None:
    """Takt bis zum Ende, dann abschließen und eintragen, was gespeichert wurde:
    die HRV-Aufnahme (wenn sie mit endete), das Training (Strecke und Tagebuch)."""
    try:
        await e.laufen()
    finally:
        # Der Timer der Einheit endet mit ihr (⏹ hält ihn nur an): Sonst stünde er danach
        # als angehaltener Timer „für sich“ in Leiste, Reiter und Benachrichtigung
        # (`ausserhalb`, `ui.laufend`), und die Timer-Ansicht böte „Weiter“ an
        t = e.timer
        if t is not None and getattr(state, "timer", None) is t.lauf and not t.lauf.fertig:
            state.timer = None
        abschluss: Abschluss | None = None
        strecke: Any = None
        try:
            abschluss = await e.abschliessen()
        except Exception as fehler:  # nichts still verlieren (H55): es steht in der Einheit
            e.warnung = f"Einheit nicht sauber abgeschlossen: {fehler}"
        if abschluss is not None and abschluss.fehler:
            e.warnung = " · ".join(abschluss.fehler)
        aufnahme: Any = None
        if abschluss is not None and abschluss.hrv is not None:
            eintragen_mit = eintragen
            try:
                if eintragen_mit is None:
                    # ohne flet (erste CI-Stufe) scheitert schon der Import — dann wie jeder
                    # andere Fehler beim Eintragen, nicht als Ausnahme im ``finally`` (N130)
                    from trainingsapp.ui.views.messung import aufnahme_eintragen

                    eintragen_mit = aufnahme_eintragen
                aufnahme = eintragen_mit(state, abschluss.hrv, e.subject_id)
            except Exception as fehler:  # die Datei liegt unter Messungen/, nur die DB-Zeile fehlt
                e.warnung = f"Aufnahme gespeichert, aber nicht eingetragen: {fehler}"
        training = abschluss.teile.get("gps") if abschluss is not None else None
        if training is not None:
            from trainingsapp.ui.training import einheit_eintragen

            try:
                strecke = einheit_eintragen(state, e, training, getattr(aufnahme, "id", None))
            except Exception as fehler:  # steht in der Einheit; die Ansicht zeigt es
                e.warnung = f"Training nicht gespeichert: {fehler}"
        uebung = abschluss.teile.get("plan") if abschluss is not None else None
        if uebung is None and abschluss is not None:
            # Zählen ohne Übung (baut die App nicht): sein Kontext nennt die Übung
            uebung = getattr(abschluss.teile.get("zaehlen"), "kontext", None)
        if isinstance(uebung, UebungKontext):
            # Uhr und Zählen: eingetragen wird hier, einmal — was schon eingetragen ist
            # (abgehakt, `ui.uebung_lauf.zaehlen_beenden`), nicht noch einmal
            from trainingsapp.ui.uebung_lauf import nach_dem_ende

            try:
                nach_dem_ende(state, e, uebung)
            except Exception as fehler:
                e.warnung = f"Übung nicht eingetragen: {fehler}"
        if state.ausdauer is not None and state.ausdauer is e.teil("gps"):
            state.ausdauer = None
        # Läuft schon die nächste Einheit (`platz_machen`), braucht sie den Dienst weiter —
        # die Zwecke des Dienstes sind Namen, kein Zähler je Einheit
        naechste = laeuft(state)
        await _dienst(state, e, False)
        if naechste is not None and naechste is not e:
            await _dienst(state, naechste, True)
        if state.einheit is e:
            state.einheit = None
        with contextlib.suppress(Exception):
            _messung_weiter_zeigen(page, state, e.subject_id)
        melden(state)
        # Endete die Übung im Fokus über dem Plan oder der Einzelübung, geht es dorthin zurück,
        # darüber das kurze Blatt (Ben, 14.12.2026) — sonst entsteht die Ansicht neu
        zurueck = False
        with contextlib.suppress(Exception):
            zurueck = _nach_dem_fokus(page, state, e, uebung)
        if not zurueck:
            with contextlib.suppress(Exception):
                state.neu_zeichnen()
        if strecke is not None and strecke.file_path:
            with contextlib.suppress(Exception):
                _nachlauf_fragen(page, state, strecke)
        with contextlib.suppress(Exception):
            _medien_nachher(page, state, e, uebung)


#: Nach dem Fokus: so lange wartet das Blatt auf die Ansicht darunter (s) und so oft sieht es
#: nach (alle `NACH_FOKUS_TAKT_S`) — dann verfällt es
NACH_FOKUS_WARTEN_S = 0.9
NACH_FOKUS_TAKT_S = 0.3
NACH_FOKUS_VERSUCHE = 100


def _nach_dem_fokus(page: Any, state: Any, e: Einheitslauf, uebung: Any) -> bool:
    """Nach einer Übung im Fokus (Ben, 14.12.2026, `docs/plan_uhr_fokus.md` §11): zurück in den
    Plan bzw. zur Einzelübung, darüber das kurze Blatt mit dem Eingetragenen — statt der Seite
    „Timer · Übung“ mit allen Einstellungen der Uhr. ``True``: Die Route wechselt, der Aufbau
    kommt mit ihr.

    Nur, wenn der Fokus dieser Übung gerade oben liegt und darunter Plan oder Einzelübung
    stehen (`ui.navigation.unter_dem_fokus`); lief die Uhr in der Übung (ohne Fokus), über der
    Übungsseite oder in einem Workout, bleibt alles wie bisher. Das Blatt baut die Ansicht
    darunter (`AppState.nach_fokus_oeffner`) — erst, wenn sie steht und kein anderer Dialog
    offen ist (Material „Nach der Übung“ kommt zuerst, `_medien_nachher`), nie beim Aufbau."""
    if not isinstance(uebung, UebungKontext) or not hasattr(page, "run_task"):
        return False
    from trainingsapp.ui import navigation
    from trainingsapp.ui.components.dialoge import dialog_offen
    from trainingsapp.ui.components.fokus import FOKUS_ANSICHT
    from trainingsapp.ui.state import NachFokus

    ansichten = list(getattr(page, "views", None) or [])
    if not ansichten or getattr(ansichten[-1], "data", None) != FOKUS_ANSICHT:
        return False
    fokus_route = navigation.normal(str(ansichten[-1].route))
    ziel = navigation.unter_dem_fokus(fokus_route, uebung.uebung_id)
    if ziel is None:
        return False
    marke = NachFokus(uebung.uebung_id, uebung.item_id, e.id, ziel)
    state.nach_fokus = marke
    if uebung.plan_id and uebung.item_id:
        state.plan_gezeigt[uebung.plan_id] = uebung.item_id  # der Plan zeigt diese Übung

    def oben() -> str:
        jetzt = list(getattr(page, "views", None) or [])
        return navigation.normal(str(jetzt[-1].route)) if jetzt else ""

    async def zeigen() -> None:
        await page.push_route(ziel)
        await asyncio.sleep(NACH_FOKUS_WARTEN_S)
        for _ in range(NACH_FOKUS_VERSUCHE):
            if state.nach_fokus is not marke:
                return  # ein neuer Lauf endete inzwischen — sein Blatt gilt
            wo = oben()
            if wo not in (ziel, fokus_route):
                break  # die Person ist schon woanders: kein Blatt hinterher
            oeffner = state.nach_fokus_oeffner.get(ziel)
            if wo == ziel and oeffner is not None and not dialog_offen(page):
                state.nach_fokus = None
                with contextlib.suppress(Exception):  # die App geht gerade zu
                    oeffner(marke)
                return
            await asyncio.sleep(NACH_FOKUS_TAKT_S)
        if state.nach_fokus is marke:
            state.nach_fokus = None

    page.run_task(zeigen)
    return True


#: So oft sieht `nach_fokus_wieder` nach, ob die Person vom Anhang zurück ist (alle
#: `NACH_FOKUS_TAKT_S`) — eine Aufnahme darf dauern (rund 30 Minuten)
NACH_FOKUS_WIEDER_VERSUCHE = 6000
#: … und so oft, ob sie überhaupt dorthin gegangen ist
NACH_FOKUS_WEG_VERSUCHE = 30


def nach_fokus_wieder(page: Any, state: Any, marke: Any) -> None:
    """Das Blatt nach dem Fokus ging zu, weil die Person von dort zu einem Anhang ging (Foto,
    Video, Audio, Dokument aufnehmen, hochladen, ansehen — Ben, 14.12.2026, Skizze Q3): Kommt
    sie zurück, geht das Blatt wieder auf, mit dem Anhang als Kachel in der Karte.

    Erst abwarten, bis die Seite des Anhangs oben liegt (sonst ginge das Blatt sofort wieder
    auf), dann, bis wieder Plan oder Einzelübung oben liegen. Wer woandershin geht, bekommt
    kein Blatt hinterher. Geöffnet wird wie beim ersten Mal über
    `AppState.nach_fokus_oeffner` — nie beim Aufbau der Ansicht."""
    if not hasattr(page, "run_task"):
        return
    from trainingsapp.ui import navigation
    from trainingsapp.ui.components.dialoge import dialog_offen

    state.nach_fokus = marke
    anhang = f"{marke.ziel}/anhang/"

    def oben() -> str:
        jetzt = list(getattr(page, "views", None) or [])
        return navigation.normal(str(jetzt[-1].route)) if jetzt else ""

    async def warten() -> None:
        for _ in range(NACH_FOKUS_WEG_VERSUCHE):
            if state.nach_fokus is not marke or oben().startswith(anhang):
                break
            await asyncio.sleep(NACH_FOKUS_TAKT_S)
        else:
            if state.nach_fokus is marke:
                state.nach_fokus = None
            return  # die Seite des Anhangs kam nie
        for _ in range(NACH_FOKUS_WIEDER_VERSUCHE):
            if state.nach_fokus is not marke:
                return  # ein neuer Lauf endete inzwischen — sein Blatt gilt
            wo = oben()
            if wo == marke.ziel:
                oeffner = state.nach_fokus_oeffner.get(marke.ziel)
                if oeffner is not None and not dialog_offen(page):
                    state.nach_fokus = None
                    with contextlib.suppress(Exception):  # die App geht gerade zu
                        oeffner(marke)
                    return
            elif not wo.startswith(anhang):
                break  # die Person ist woanders: kein Blatt hinterher
            await asyncio.sleep(NACH_FOKUS_TAKT_S)
        if state.nach_fokus is marke:
            state.nach_fokus = None

    page.run_task(warten)


def _medien_nachher(page: Any, state: Any, e: Einheitslauf, uebung: Any) -> None:
    """Medien für **nachher** (Ben, 18.11.2026: „am Anfang des Planes, am Ende“;
    `docs/plan_medien_zeitpunkte.md` §2) — nach dem Ende der Einheit, wenn die Ansicht neu steht
    und kein anderer Dialog offen ist: nach einer Übung ihr Blatt „Nach der Übung“; war sie die
    letzte ihrer Liste oder endete ein Workout, das Blatt „Zum Abschluss“ des Plans. Nicht nach
    einem Abbruch. Was von selbst kommt, sagt das Stück (`Media.oft`, „gesehen“)."""
    from trainingsapp.devices.plan_ablauf import PlanAblaufBaustein
    from trainingsapp.ui.components import material
    from trainingsapp.ui.components.dialoge import dialog_offen

    timer = e.timer
    if timer is not None and getattr(timer.lauf, "abgebrochen", False):
        return
    workout = e.teil("plan")
    if not isinstance(uebung, UebungKontext) and not isinstance(workout, PlanAblaufBaustein):
        return

    async def zeigen() -> None:
        await asyncio.sleep(0.4)  # die Ansicht entsteht gerade neu — erst danach ein Blatt
        for _ in range(100):  # nach jedem Dialog, der offen ist (Reste, Rückfragen), nie darüber
            if not dialog_offen(page):
                break
            await asyncio.sleep(0.3)
        else:
            return
        with contextlib.suppress(Exception):  # die App geht gerade zu, die Datenbank ist weg
            oeffnen()

    def oeffnen() -> None:
        if isinstance(uebung, UebungKontext):
            u = state.uebungen.laden(uebung.uebung_id)
            item = state.plaene.item_laden(uebung.item_id) if uebung.item_id else None
            if u is not None and material.nachher_zeigen(page, state, u, item):
                return
            plan = state.plaene.laden(uebung.plan_id) if uebung.plan_id else None
            if plan is not None and plan.items and plan.items[-1].id == uebung.item_id:
                material.plan_nachher_zeigen(page, state, plan)
        elif isinstance(workout, PlanAblaufBaustein):
            plan = state.plaene.laden(workout.plan_id)
            if plan is not None:
                material.plan_nachher_zeigen(page, state, plan)

    page.run_task(zeigen)


def _nachlauf_fragen(page: Any, state: Any, strecke: Any) -> None:
    """Stand die Person am Ende länger still (`core.nachlauf.NACHLAUF_MIN_S`), fragt das
    Blatt „Ende der Strecke kürzen“ — nach jedem Dialog, der gerade offen ist (Reste,
    Rückfragen), nie darüber (Ben, 28.10.2026)."""
    from trainingsapp.ui.components.dialoge import dialog_offen
    from trainingsapp.ui.components.kuerzen import kuerzen_blatt
    from trainingsapp.ui.training import nachlauf_der_strecke

    async def zeigen() -> None:
        # Streckendatei lesen und rechnen: im Thread (H80 — bei 5 h spürbar)
        try:
            n = await asyncio.to_thread(nachlauf_der_strecke, strecke)
        except (OSError, ValueError):
            return
        if n is None:
            return
        for _ in range(120):
            if not dialog_offen(page):
                break
            await asyncio.sleep(0.5)
        with contextlib.suppress(Exception):
            page.show_dialog(
                kuerzen_blatt(page, state, strecke, n, lauf=state.messlauf, beim_speichern=True)
            )

    page.run_task(zeigen)


def _messung_weiter_zeigen(page: Any, state: Any, subject_id: str | None = None) -> bool:
    """Läuft die HRV-Aufnahme nach dem Ende einer Einheit weiter (sie lief schon vorher,
    oder „Weiterlaufen“), steht sie wieder für sich in Leiste und Reiter „Einheit“ — wie
    eine einzeln gestartete Messung (Ben, 18.10.2026). ⏹ beendet und speichert sie dann.
    ``subject_id``: das Profil der beendeten Einheit — die Aufnahme gehört weiter ihm, auch
    wenn inzwischen ein anderes aktiv ist (15.10.2026: Training und Messung gehören dem Profil
    beim Start). ``True``, wenn sie dafür eine eigene Einheit bekam (die ist dann schon
    gezeichnet)."""
    lauf = getattr(state, "messlauf", None)
    if lauf is None or lauf.aufnahme is None:
        return False
    if (e := aktuell(state)) is not None:
        if not e.laeuft and e.hrv is None:
            hrv_bereitstellen(page, state)  # steht etwas bereit, kommt die Messung dorthin (H30)
        return False
    e = einzeln_starten(
        page, state, HrvBaustein(lauf, basis=datenverzeichnis()), subject_id=subject_id
    )
    if e is None:
        return False
    e.am_ende_stoppen["hrv"] = True
    return True


async def _dienst(state: Any, e: Einheitslauf, an: bool) -> None:
    """Der Vordergrunddienst für die Einheit: Zweck ``einheit`` (Typ ``health`` — nur
    Timer oder Plan, P26), mit GPS zusätzlich ``gps`` (Typ ``location``, sonst gibt es
    bei Display aus keine Ortung). Den Gurt hält die Messung selbst (``messung``).
    Ohne Android (kein Zugang) nichts — wirft nie."""
    transport = getattr(state, "ble_transport", None)
    if transport is None or not hasattr(transport, "hintergrund"):
        return
    titel = f"{e.titel} läuft" if e.titel else ""
    zwecke = ["einheit"]
    if getattr(e.teil("gps"), "quelle", None) is not None:
        zwecke.append("gps")
    for zweck in zwecke:
        with contextlib.suppress(Exception):
            await transport.hintergrund(an, titel, "", zweck=zweck)


async def _anzeigen(state: Any, e: Einheitslauf) -> None:
    """Die Laufleiste zählt mit — einmal je Sekunde, solange die Einheit läuft."""
    while e.laeuft:
        melden(state)
        await asyncio.sleep(bis_zur_vollen_sekunde(e.anzeige_dauer_s()))


def alle_beenden(state: Any) -> None:
    """⏹ in der Laufleiste: Die Einheit endet; was mit ihr begann, endet mit
    (`Einheitslauf.am_ende_stoppen`) — gespeichert wird im Takt danach."""
    e = laeuft(state)
    if e is not None:
        e.beenden()
        melden(state)


def anhalten_oder_weiter(page: Any, state: Any) -> None:
    """⏸ in der Laufleiste: den Timer anhalten bzw. fortsetzen. Die HRV pausiert nie —
    die Pause wird ein Abschnitt (Vertrag §2)."""
    e = laeuft(state)
    if e is None:
        return
    if (teil := e.timer) is None:
        # Ohne Uhr: das Zählen der Übung hält an (Ben, 12.11.2026, P189)
        if isinstance(z := e.teil("zaehlen"), ZaehlBaustein) and z.anhalten_umschalten():
            melden(state)
        return
    if teil.lauf.laeuft:
        teil.lauf.pause()
    elif not teil.lauf.fertig:
        teil.lauf.fortsetzen()
        _timer_ticken(page, state, e)
    melden(state)


def _uhr_der_uebung(e: Einheitslauf, uebung_id: str, item_id: str | None) -> bool:
    """Gehört die Uhr der Einheit zu dieser Übung — als Übung für sich, als Planübung oder als
    laufender Schritt eines Workouts?"""
    teil = e.teil("plan")
    if isinstance(teil, UebungBaustein):
        k = teil.kontext
        return k.uebung_id == uebung_id and (item_id is None or k.item_id in (None, item_id))
    if isinstance(teil, PlanAblaufBaustein):
        s = teil.schritt
        return s.uebung_id == uebung_id and (item_id is None or s.item_id == item_id)
    return False


def _beobachter_rufen(state: Any) -> None:
    for beobachter in list(getattr(state, "timer_beobachter", {}).values()):
        with contextlib.suppress(Exception):
            beobachter()


def uhr_fuer_material_anhalten(state: Any, uebung_id: str, item_id: str | None) -> TimerLauf | None:
    """Material ansehen (U2, Ben 9.11.2026, F6: „solange das Material angesehen wird, pausiert
    die Uhr“): Läuft die Uhr dieser Übung, hält sie an — der Lauf, wenn sie lief, sonst
    ``None``. Die HRV läuft weiter (wie bei ⏸)."""
    e = laeuft(state)
    if e is None or (teil := e.timer) is None or not teil.lauf.laeuft:
        return None
    if not _uhr_der_uebung(e, uebung_id, item_id):
        return None
    teil.lauf.pause()
    melden(state)
    _beobachter_rufen(state)
    return teil.lauf


def uhr_fortsetzen(page: Any, state: Any, lauf: TimerLauf) -> bool:
    """Die für das Material angehaltene Uhr läuft weiter — nur derselbe Lauf, nur wenn er noch
    steht (nicht fertig, nicht abgebrochen, nicht schon wieder gestartet)."""
    e = laeuft(state)
    if e is None or (teil := e.timer) is None or teil.lauf is not lauf:
        return False
    if lauf.laeuft or lauf.fertig or lauf.abgebrochen:
        return False
    lauf.fortsetzen()
    _timer_ticken(page, state, e)
    melden(state)
    _beobachter_rufen(state)
    return True


# ---------------------------------------------------------------------------
# Wohin ein Tipp auf einen Teil führt
# ---------------------------------------------------------------------------


def kurs_lauf_route(state: Any, uebung_id: str = "") -> str | None:
    """Die Route des **Kurs-Laufs**, der gerade läuft (`AppState.kurs_test`,
    `views/kurs_testlauf.py`) — ``None``, wenn keiner läuft, er zu einer anderen Einheit gehört
    oder (mit ``uebung_id``) eine andere Übung macht.

    Ben, 27.11.2026: „Wenn man die Reiter/Views/Stacks wechselt und per Heute in die aktuelle
    Übung geht, kommt die Übung ohne die entsprechenden begleitenden Videos.“ — der Weg führte
    in den Timer der Übung; der kennt die Medien des Kurses nicht.

    >>> from types import SimpleNamespace as NS
    >>> lauf = NS(kurs_id="k", kapitel_id="c", block=NS(id="b"), uebung_id="u", einheit_id="e1")
    >>> state = NS(kurs_test=lauf, einheit=NS(id="e1", beendet=False))
    >>> kurs_lauf_route(state), kurs_lauf_route(state, "anders")
    ('/kurse/k/c/test/b/u', None)
    >>> kurs_lauf_route(NS(kurs_test=None, einheit=None)) is None
    True
    >>> kurs_lauf_route(NS(kurs_test=lauf, einheit=NS(id="e2", beendet=False))) is None
    True
    """
    lauf = getattr(state, "kurs_test", None)
    e = getattr(state, "einheit", None)
    if lauf is None or e is None or getattr(e, "beendet", False):
        return None
    if getattr(e, "id", None) != getattr(lauf, "einheit_id", ""):
        return None
    if uebung_id and uebung_id != lauf.uebung_id:
        return None
    return f"/kurse/{lauf.kurs_id}/{lauf.kapitel_id}/test/{lauf.block.id}/{lauf.uebung_id}"


def teil_route(teil: Any, state: Any = None) -> str | None:
    """Wo man einen Teil bedient — ``None`` für die HRV: Sie hat den Reiter „Messung“.
    ``state``: Läuft die Übung als **Lauf eines Kurses**, führt der Weg dorthin zurück
    (`kurs_lauf_route`) — mit den Medien und Fragen des Kurses.

    Ben, 18.10.2026: „Klick auf den Plan öffnet aber nicht das entsprechende Menü“ — im
    Reiter „Einheit“ führt jede Zeile dorthin, wo ihr Teil gestartet wird: der Plan ins
    Workout, eine Übung in ihren Timer, das Training nach „Ausdauer“.

    >>> from trainingsapp.core.plan_durchlauf import Schritt
    >>> teil_route(PlanAblaufBaustein("p1", "Kräftigung", [Schritt("i1", "u1", "Planke")]))
    '/plan/p1/workout'
    >>> from trainingsapp.devices.einheit import UebungKontext
    >>> teil_route(UebungBaustein(UebungKontext("u1", "Planke", "p1", "i1")))
    '/plan/p1/timer/uebung/u1/i1'
    >>> teil_route(UebungBaustein(UebungKontext("u1", "Planke")))
    '/training/u1/timer/uebung/u1'
    >>> teil_route(StreckeBaustein(None, "laufen"))
    '/ausdauer'

    Das Zählen führt zur Übung zurück (§4.2), dorthin, wo seine Zählzeile steht — die Karte
    „Eintragen“ im Plan (die Liste beginnt dann bei der Übung, `ziel_merken`) bzw. die
    Übungsseite:

    >>> from types import SimpleNamespace as NS
    >>> lauf = NS(profil=None, uhr=lambda: 0.0)
    >>> teil_route(ZaehlBaustein(lauf, UebungKontext("u1", "Kniebeuge", "p1", "i1")))
    '/plan/p1'
    >>> teil_route(ZaehlBaustein(lauf, UebungKontext("u1", "Kniebeuge")))
    '/training/u1'
    """
    if isinstance(teil, ZaehlBaustein):
        k = teil.kontext
        return f"/plan/{k.plan_id}" if k.plan_id else f"/training/{k.uebung_id}"
    if isinstance(teil, PlanAblaufBaustein):
        # Seit K4 (8.11.2026) gibt es nur das Workout — die Ablauf-Ansicht ist weg
        return f"/plan/{teil.plan_id}/workout"
    if isinstance(teil, UebungBaustein):
        k = teil.kontext
        if state is not None and (im_kurs := kurs_lauf_route(state, k.uebung_id)) is not None:
            return im_kurs
        if k.plan_id and k.item_id:
            return f"/plan/{k.plan_id}/timer/uebung/{k.uebung_id}/{k.item_id}"
        return f"/training/{k.uebung_id}/timer/uebung/{k.uebung_id}"
    if isinstance(teil, StreckeBaustein):
        return "/ausdauer"
    if isinstance(teil, TimerBaustein):
        return "/timer"
    return None


def ziel_merken(state: Any, teil: Any) -> None:
    """Vor dem Weg nach `teil_route`: Führt er in einen Plan (das Zählen einer Planübung,
    ``/plan/<id>``), zeigt der Plan diese Übung — wie „Weiter mit …“ auf „Heute“
    (`AppState.plan_ziel`). Die Uhr einer Planübung braucht das
    nicht, ihre Route nennt die Planübung (der Timer liegt über dem Plan). Erst beim Tipp
    aufrufen: Das Ziel gilt für den nächsten Aufbau des Plans, einmal.

    >>> from types import SimpleNamespace as NS
    >>> from trainingsapp.devices.einheit import UebungKontext
    >>> state, lauf = NS(plan_ziel=None), NS(profil=None, uhr=lambda: 0.0)
    >>> ziel_merken(state, ZaehlBaustein(lauf, UebungKontext("u1", "Kniebeuge", "p1", "i1")))
    >>> state.plan_ziel
    'i1'
    >>> state = NS(plan_ziel=None)
    >>> ziel_merken(state, ZaehlBaustein(lauf, UebungKontext("u1", "Kniebeuge")))
    >>> state.plan_ziel is None
    True
    """
    if isinstance(teil, ZaehlBaustein) and teil.kontext.plan_id and teil.kontext.item_id:
        state.plan_ziel = teil.kontext.item_id


def timer_route(e: Einheitslauf, state: Any = None) -> str:
    """Wohin ein Tipp auf den Timer der Einheit führt: Gehört er zu einer Übung oder zum
    Plan-Ablauf, dorthin (`teil_route`) — sonst zum Timer selbst. ``state``: ein Lauf im Kurs
    führt in den Kurs zurück."""
    return teil_route(e.teil("plan"), state) or "/timer"


# ---------------------------------------------------------------------------
# Was die Leisten zeigen
# ---------------------------------------------------------------------------


def stopp_vorgabe(e: Einheitslauf, art: str) -> bool:
    """Endet der Teil mit der Einheit — für die Häkchen „Wenn der Timer fertig ist“."""
    return e.stoppt_am_ende(art)


def laufzeilen(e: Einheitslauf) -> tuple[str, str]:
    """Zwei Zeilen der Laufleiste: Zeit und Abschnitt, darunter die Teile.

    >>> e = Einheitslauf(uhr=lambda: 0.0)
    >>> laufzeilen(e)
    ('0:00', '')
    """
    if e.zustand is Zustand.COUNTDOWN:
        rest = max(0, math.ceil(-e.dauer_s()))
        return f"Start in {rest} …", _teile_text(e)
    oben = [uhr(max(e.anzeige_dauer_s(), 0.0))]
    if isinstance(ablauf := e.teil("plan"), PlanAblaufBaustein):
        if ablauf.phase == PAUSE and (n := ablauf.naechster) is not None:
            oben.append(f"Pause — dann {ablauf.schritte[n].name}")
        elif ablauf.phase == UEBERZEIT:
            # Weicher Übergang im Workout: der Timer ist ab, die Übung läuft weiter
            oben.append(f"{ablauf.schritt.name} · über der Zeit — „Weiter“ wenn fertig")
        elif ablauf.phase != PAUSE:
            oben.append(ablauf.schritt.name)
    if timer := timer_text(e):
        oben.append(timer)
    elif isinstance(z := e.teil("zaehlen"), ZaehlBaustein):
        oben.append(zaehl_stand.kurz_text(z))  # ohne Uhr: die Zahl (auch in der Benachrichtigung)
    return " · ".join(oben), _teile_text(e)


def timer_text(e: Einheitslauf) -> str:
    """Der laufende Abschnitt des Timers — „Belastung · noch 0:30“, leer ohne Timer."""
    return timer_lauf_text(e.timer.lauf) if e.timer is not None else ""


def timer_lauf_text(lauf: TimerLauf) -> str:
    """Der laufende Abschnitt eines Timers, „angehalten“ dahinter — die Stoppuhr mit ihrer
    Zeit; für den Timer der Einheit wie für einen, der für sich läuft (`ausserhalb`).

    >>> from trainingsapp.core.timer import Abschnitt, TimerProfil
    >>> t = [0.0]
    >>> lauf = TimerLauf(TimerProfil(abschnitte=[Abschnitt("Belastung", 30)]), uhr=lambda: t[0])
    >>> lauf.start(); t[0] = 12.5; timer_lauf_text(lauf)
    'Belastung · noch 0:18'
    >>> lauf.pause(); timer_lauf_text(lauf)
    'Belastung · noch 0:18 · angehalten'
    """
    stand = lauf.stand()
    if stand.fertig:
        return f"{lauf.profil.anzeigename} fertig" if lauf.vorwaerts else "Timer fertig"
    if lauf.vorwaerts:  # die Stoppuhr zählt vorwärts (18.10.2026)
        teile = [lauf.profil.anzeigename, lauf.anzeige()]
    else:
        teile = [lauf.abschnittsname(stand.nummer), f"noch {dauer_text(math.ceil(stand.rest_s))}"]
    if not stand.laeuft and lauf.begonnen:
        teile.append("angehalten")
    return " · ".join(teile)


def _teile_text(e: Einheitslauf) -> str:
    teile: list[str] = []
    if isinstance(ablauf := e.teil("plan"), PlanAblaufBaustein):
        teile.append(f"Übung {ablauf.k + 1} von {len(ablauf.schritte)}")
    if isinstance(z := e.teil("zaehlen"), ZaehlBaustein):
        teile.append(zaehl_stand.leisten_text(z))
    if e.timer is not None and (lage := e.timer.lauf.takt_lage()) is not None:
        teile.append(f"Takt: {lage.phase.name}")  # wo der Takt gerade steht (P189)
    if (h := e.hrv) is not None:
        lauf = h.messlauf
        if lauf.aufnahme is not None:
            teile.append(f"HRV {uhr(lauf.aufnahme_dauer_s())}")
            with contextlib.suppress(Exception):
                if hf := lauf.live.kennzahlen().hf_bpm:
                    teile.append(f"HF {hf}")
            if h.rolle is Rolle.LAEUFT_SCHON or not e.stoppt_am_ende("hrv"):
                teile.append("läuft danach weiter")
    if (g := e.teil("gps")) is not None and getattr(g, "quelle", None) is not None:
        rechner = getattr(g, "rechner", None)
        if rechner is not None:
            teile.append(f"{rechner.distanz_m / 1000:.2f} km".replace(".", ","))
    if e.warnung:
        teile.append(e.warnung)
    return " · ".join(teile)


# ---------------------------------------------------------------------------
# Was außerhalb der Einheit läuft (Ben, 22.10.2026; Moduldocstring)
# ---------------------------------------------------------------------------

#: Wo der GPS-Test läuft
GPS_TEST = "/einstellungen/gps-test"


@dataclass(frozen=True, slots=True)
class Bereich:
    """Ein Bereich, der läuft, ohne in der aktuellen Einheit zu stecken."""

    #: ``"timer"``, ``"hrv"`` oder ``"gps"``
    art: str
    #: „Timer · Dehnen“, „Stoppuhr“, „HRV-Messung“, „GPS-Test“
    titel: str
    #: Der Live-Wert — „Belastung · noch 0:30“, „Aufnahme 12:34 · HF 70 · Polar H10“
    wert: str
    #: Für die eine Zeile der Leiste — „Timer 0:12“, „HRV 12:34“
    kurz: str
    #: Läuft wirklich (Aufnahme, Timer, GPS-Test) — ``False``: nur verbunden oder angehalten
    aktiv: bool = True
    #: Wo man ihn bedient — ``None`` für die HRV: Sie hat den Reiter „Messung“
    route: str | None = None


def _timer_ausserhalb(state: Any) -> Bereich | None:
    """Ein Timer, der für sich läuft (auch angehalten) — etwa neben einer bereitgestellten
    Einheit gestartet, oder als zweiter neben dem der Einheit."""
    t = getattr(state, "timer", None)
    if t is None or not t.begonnen or t.fertig or t.abgebrochen:
        return None
    # Auch der Timer einer eben beendeten Einheit (⏹ hält ihn an) gehört ihr — `_laufen`
    # räumt ihn gleich ab; er läuft nicht „für sich“
    e = getattr(state, "einheit", None)
    if e is not None and e.timer is not None and e.timer.lauf is t:
        return None  # die Einheit zeigt ihn
    kurz = f"{t.profil.anzeigename if t.vorwaerts else 'Timer'} {t.anzeige()}"
    return Bereich(
        "timer", timer_titel(t), timer_lauf_text(t), kurz, aktiv=t.laeuft, route="/timer"
    )


def timer_titel(lauf: TimerLauf) -> str:
    """„Timer · Dehnen“ — ohne Namen „Timer“, die Stoppuhr mit ihrem Namen (vorher stand beim
    Einmal-Timer „Timer · “).

    >>> from trainingsapp.core.timer import einmal_timer, stoppuhr
    >>> [timer_titel(TimerLauf(p)) for p in (einmal_timer(60), einmal_timer(60, "Dehnen"))]
    ['Timer', 'Timer · Dehnen']
    >>> timer_titel(TimerLauf(stoppuhr()))
    'Stoppuhr'
    """
    p = lauf.profil
    return p.anzeigename if lauf.vorwaerts or not p.name else f"Timer · {p.name}"


def _hrv_ausserhalb(state: Any) -> Bereich | None:
    """Die HRV-Messung außerhalb der Einheit: eine Aufnahme (auch während sie neu verbindet)
    oder ein verbundener Gurt ohne Aufnahme — wie in der Benachrichtigung (`ui.laufend`)."""
    lauf = getattr(state, "messlauf", None)
    if lauf is None:
        return None
    e = aktuell(state)
    if e is not None and e.hrv is not None and e.hrv.messlauf is lauf:
        return None  # die Einheit zeigt sie
    verbunden = lauf.status.verbindung == Verbindung.VERBUNDEN
    geraet = lauf.geraet_name or "Gurt"
    hf = ""
    with contextlib.suppress(Exception):
        if wert := lauf.live.kennzahlen().hf_bpm:
            hf = f"HF {wert}"
    if lauf.aufnahme is not None:
        dauer = uhr(lauf.aufnahme_dauer_s())
        teile = [f"Aufnahme {dauer}", hf, geraet if verbunden else "verbindet neu …"]
        return Bereich("hrv", "HRV-Messung", " · ".join(t for t in teile if t), f"HRV {dauer}")
    if not verbunden:
        return None
    wert = " · ".join(t for t in (f"verbunden mit {geraet}", "keine Aufnahme", hf) if t)
    return Bereich("hrv", "HRV-Messung", wert, "HRV verbunden", aktiv=False)


def _gps_ausserhalb(state: Any) -> Bereich | None:
    """Der GPS-Test (Einstellungen) — ein Training läuft immer als Einheit."""
    g = getattr(state, "gps_test", None)
    if g is None or g.fertig:
        return None
    seit = uhr((datetime.now() - g.gestartet).total_seconds())
    zeile = getattr(g, "meldung", "") or "läuft"
    return Bereich("gps", "GPS-Test", f"{zeile} · {seit}", f"GPS-Test {seit}", route=GPS_TEST)


def ausserhalb(state: Any) -> list[Bereich]:
    """Was läuft, ohne in der aktuellen Einheit (bereitgestellt oder im Lauf) zu stecken —
    in Bens Reihenfolge Timer, Messung, GPS. Was in ihr steckt, zeigt die Einheit selbst.

    >>> from types import SimpleNamespace
    >>> ausserhalb(SimpleNamespace(einheit=None, timer=None, messlauf=None, gps_test=None))
    []
    """
    bereiche: list[Bereich] = []
    for quelle in (_timer_ausserhalb, _hrv_ausserhalb, _gps_ausserhalb):
        with contextlib.suppress(Exception):  # ein Fehler hier darf nichts anhalten
            if (b := quelle(state)) is not None:
                bereiche.append(b)
    return bereiche


def ausserhalb_schluessel(state: Any) -> tuple[tuple[str, bool], ...]:
    """Was sich ändern muss, damit Leiste und Reiter ihre Knöpfe neu bauen."""
    return tuple((b.art, b.aktiv) for b in ausserhalb(state))


def zu_zeigen(state: Any) -> bool:
    """Gibt es etwas für Leiste und Reiter „Einheit“ — eine Einheit oder einen Bereich, der
    außerhalb läuft?"""
    return aktuell(state) is not None or bool(ausserhalb(state))


async def anzeige_takt(state: Any) -> None:
    """Jede Sekunde, solange die App lebt (`app.main`): Läuft nur etwas außerhalb einer
    Einheit, zählen Leiste und Reiter mit (`melden` — für Einheiten tun das ihre eigenen
    Takte). Erscheint oder verschwindet etwas, das die Ansichten noch nicht zeigen
    (`AppState.laufend_gezeigt`), wird neu gezeichnet — erst, wenn es zwei Takte so bleibt:
    Ein Gurt, der kurz abreißt, baut nichts neu."""
    kandidat: bool | None = None
    while True:
        await asyncio.sleep(bis_zur_vollen_sekunde(time.monotonic()))
        try:
            jetzt = zu_zeigen(state)
            if jetzt != getattr(state, "laufend_gezeigt", False):
                if kandidat is jetzt:
                    kandidat = None
                    (getattr(state, "neu_zeichnen_von_aussen", None) or state.neu_zeichnen)()
                else:
                    kandidat = jetzt
                continue
            kandidat = None
            if aktuell(state) is None and ausserhalb(state):
                melden(state)
        except Exception:  # der Takt darf nie enden
            kandidat = None


__all__ = [
    "ANZEIGE_S",
    "COUNTDOWN_S",
    "GPS_TEST",
    "REITER_EINHEIT",
    "REITER_TAG",
    "Bereich",
    "ZaehlMeldung",
    "aktuell",
    "alle_beenden",
    "alle_starten",
    "anhalten_oder_weiter",
    "anzeige_takt",
    "ausdauer_bereitstellen",
    "ausdauer_teil",
    "ausserhalb",
    "ausserhalb_schluessel",
    "bereitgestellt",
    "besitzt_timer",
    "dabei",
    "einzeln_starten",
    "heute_reiter",
    "heute_reiter_waehlen",
    "hrv_bereitstellen",
    "in_vorbereitung",
    "laeuft",
    "laufzeilen",
    "leeren",
    "melden",
    "nach_fokus_wieder",
    "nur_zaehlen",
    "platz_frei",
    "platz_machen",
    "stopp_vorgabe",
    "teil_beitreten",
    "teil_bereitstellen",
    "teil_route",
    "timer_bereitstellen",
    "timer_lauf_text",
    "timer_route",
    "timer_text",
    "timer_titel",
    "titel",
    "ziel_merken",
    "zu_zeigen",
    "zuruecknehmen",
]

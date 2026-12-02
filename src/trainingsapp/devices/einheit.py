"""Der Ablauf einer Einheit: Teile bereitstellen, gemeinsam starten, im Takt sammeln.

Datenmodell und Regeln stehen in `trainingsapp.core.einheit` (Vertrag
``docs/plan_einheit.md``); hier läuft es ab:

1. `Einheitslauf.hinzufuegen` — HRV (`HrvBaustein`), Timer (`TimerBaustein`),
   GPS (``devices.strecke_baustein``) …
2. `Einheitslauf.vorbereiten` (async, alle zugleich) — bis jeder Teil ``bereit``
   ist. Ein Fehler gehört dem Teil, nicht der Einheit (`fehler`).
3. `Einheitslauf.starten` (synchron) — eine Uhrzeit für alle. Mit Countdown nimmt
   eine mitstartende HRV-Aufnahme schon ab jetzt auf (Vorlauf); die übrigen Teile
   starten, sobald der Takt das Ende des Countdowns erreicht — mit genau diesem t0.
4. `Einheitslauf.takt` (`laufen` ruft ihn alle `TICK_S`) — sammelt die Ereignisse der
   Teile, schreibt sie in die Zeitleiste (`Senke`), projiziert sie in die laufende
   HRV-Aufnahme (Marke + Spur, 5-s-Regel) und meldet sie dem `beobachter`.
5. `Einheitslauf.beenden` und `abschliessen` — Ende je Teil nach `am_ende_stoppen`
   (Vorgabe: was ich nicht gestartet habe, stoppe ich nicht).

**Einzeln gestartet** (Ben, 18.10.2026: „Wenn aber Dienste einzeln gestartet werden, sollten
diese auch in die Leiste und zu Heute-Einheit … Ohne die manuelle Verbindung kann man die
ja trotzdem noch verketten“): Ein Teil kann einer laufenden Einheit beitreten
(`Einheitslauf.beitreten`) — er beginnt dann auf ihrer Achse. Eine Einheit, die nur aus
solchen Einzelstarts entstand, endet von selbst, wenn nichts in ihr mehr läuft
(`ende_wenn_alles_fertig`, `aktiv` je Teil).

**Zählen** (Ben, 4.11.2026, ``docs/plan_beschleunigung.md`` §5.2): Der Teil ``zaehlen``
(`devices.zaehlen.ZaehlBaustein`) zählt Wiederholungen mit dem Beschleunigungssensor. Ein
Zähllauf ist eine Einheit aus Übung und Zählen (und der HRV, die schon aufnimmt) und endet mit
dem Zählen (`Einheitslauf.ende_mit_zaehlen`); läuft schon die Uhr derselben Übung, tritt er ihr
bei. Satzgrenzen eines Timers sieht er über ``beobachten`` (die Ereignisse der Einheit).

Die Teile kennen einander nicht. Kein flet: Speichern in die Datenbank und das
Eintragen einer Aufnahme bleiben beim Aufrufer (UI), wie bei `Messlauf`.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..core.einheit import (
    AUSFUEHRUNG_SCHLUESSEL,
    MIN_MARKE_S,
    Baustein,
    Beteiligung,
    Ereignis,
    Projektion,
    Rolle,
    Senke,
    Zeitbasis,
    Zustand,
    daten_pruefen,
    in_klammer,
    in_uebung,
    projektion,
    uebung_ende_text,
    uebung_start_text,
)
from ..core.laufend import uhr as uhr_text
from ..core.limits import TICK_S
from ..core.models import new_id
from ..core.takt import Takt
from ..core.timer import Marke, TimerLauf
from ..core.zaehlen_eintrag import lauf_abgebrochen
from .base import Verbindung
from .messlauf import Gespeichert, Messlauf
from .takt_lauf import TaktNeu, TaktVerfolger, in_die_messung

#: So viel Tiefschlaf (s) zwischen zwei Takten wird ein Ereignis ``einheit/schlaf``
SCHLAF_AB_S = 2.0


def _schlafversatz() -> float | None:
    """Wie weit die Bootuhr der monotonen voraus ist — wächst er, lag die CPU im Tiefschlaf.

    ``time.monotonic`` steht im Tiefschlaf (CLOCK_MONOTONIC), ``CLOCK_BOOTTIME`` nicht
    (Linux, Android). Anderswo ``None``.
    """
    boot = getattr(time, "CLOCK_BOOTTIME", None)
    if boot is None:
        return None
    try:
        return time.clock_gettime(boot) - time.monotonic()
    except OSError:
        return None


# ---------------------------------------------------------------------------
# Teile
# ---------------------------------------------------------------------------


class TimerBaustein:
    """Der Timer als Teil einer Einheit — er meldet Abschnitte, Pause, Weiter und Ende.

    Die Einheit ist dann der **einzige** Abnehmer von `TimerLauf.neue_marken` (die
    Oberfläche spielt nur noch die Töne). Gestartet wird immer von vorn, auf t0.
    """

    art = "timer"

    def __init__(self, lauf: TimerLauf, *, uhr: Callable[[], float] | None = None) -> None:
        self.lauf = lauf
        if uhr is not None:
            lauf.uhr_setzen(uhr)
        self._t0: float | None = None
        self._lief = False
        self._abgebrochen_gemeldet = False
        #: Der Abschnitt, für den ``timer/takt`` zuletzt geschrieben wurde (`_takt_melden`)
        self._takt_gemeldet: int | None = None
        #: die Daten des zuletzt geschriebenen ``timer/takt`` — ein Regler-Zug, der an der
        #: Klemme nichts ändert, schreibt kein zweites mit demselben Inhalt (N65)
        self._takt_daten: dict[str, Any] | None = None
        #: Der Takt Tick für Tick (Teil 2, `devices.takt_lauf`): Takt-Läufe, Soll-Phasen und
        #: volle Runden — die Einheit holt sie ab (`takt_abholen`) und bringt sie zur HRV
        #: (Beiwerk, Marken) und zum Zähl-Teil („Takt zählt“), nicht über die Zeitleiste
        self.verfolger = TaktVerfolger(lauf)
        self._takt_neu: TaktNeu | None = None

    def uhr_uebernehmen(self, uhr: Callable[[], float]) -> None:
        """Die Uhr der Einheit — beim HRV-Simulator läuft sie schneller (`Einheitslauf`)."""
        self.lauf.uhr_setzen(uhr)

    @property
    def bereit(self) -> bool:
        return bool(self.lauf.profil.abschnitte)

    @property
    def aktiv(self) -> bool:
        """Läuft noch etwas? Angehalten ja — fertig oder abgebrochen nicht."""
        return self._t0 is not None and not (self.lauf.fertig or self.lauf.abgebrochen)

    def status(self) -> str:
        p = self.lauf.profil
        return p.kurztext() if p.abschnitte else "ohne Abschnitte"

    async def vorbereiten(self) -> None:
        return None

    def starten(self, t0: float, bei: float | None = None) -> Beteiligung:
        """Von vorn, auf t0 — oder ``bei`` (Uhr der Einheit) mit t0 als Bezug: so startet
        ein Plan-Ablauf den Timer jeder Übung später, auf derselben Achse."""
        self._t0 = t0
        self.lauf.zuruecksetzen()
        self.lauf.start(bei=t0 if bei is None else bei)
        self._lief = True
        return Beteiligung("timer", Rolle.MITSTARTEN, daten={"profil": self.lauf.profil.markenname})

    def takt(self, jetzt: float) -> list[Ereignis]:
        if self._t0 is None:
            return []
        t0 = self._t0
        out: list[Ereignis] = []
        marken = self.lauf.neue_marken()
        laeuft = self.lauf.laeuft
        start = self.lauf.start_uhr
        if self.lauf.abgebrochen:
            # Abgebrochen (Ben, 17.10.2026): das Ende des Timers, nicht eine Pause —
            # eingetragen wird daraus nichts (`core.timer_eintrag`)
            if not self._abgebrochen_gemeldet:
                self._abgebrochen_gemeldet = True
                halt = self.lauf.angehalten_bei if self.lauf.angehalten_bei is not None else jetzt
                out.append(
                    Ereignis(
                        halt - t0, "timer", "ende", "Timer abgebrochen", {"grund": "abgebrochen"}
                    )
                )
                # Ein offener Takt-Lauf endet mit dem Abbruch — nicht erst mit der Einheit
                # (Prüfrunde 1, Befund 11: ein Training lief sonst mit „Takt“ bis zum Schluss)
                self._takt_sammeln(self.verfolger.beenden(halt))
            self._lief = False
            return out
        if self._lief and not laeuft and not self.lauf.fertig:
            halt = self.lauf.angehalten_bei if self.lauf.angehalten_bei is not None else jetzt
            out.append(Ereignis(halt - t0, "timer", "pause", "Timer angehalten"))
        elif (
            not self._lief
            and laeuft
            and start is not None
            # Geht es im selben Abschnitt weiter, meldet `neue_marken` nichts — dann ist es
            # ein „weiter“; ein übersprungener Abschnitt beginnt mit seiner eigenen Marke.
            and not any(m.bei is not None and m.bei >= start - 1e-6 for m in marken)
        ):
            nummer = self.lauf.stand().nummer
            name, runde, von = self.lauf.angaben(nummer)
            abschnitt = self.lauf.abschnittsname(nummer)
            weiter = {"abschnitt": abschnitt, "name": name, "runde": runde, "von": von}
            weiter.update(self._ablauf(self.lauf.abschnitt(nummer)))
            out.append(Ereignis(start - t0, "timer", "weiter", f"weiter: {abschnitt}", weiter))
        self._lief = laeuft
        for m in marken:
            t = (m.bei if m.bei is not None else jetzt - m.vor_s) - t0
            if m.ende:
                out.append(Ereignis(t, "timer", "ende", m.text))
                continue
            daten: dict[str, Any] = {
                "abschnitt": m.abschnitt,
                "name": m.name,
                "runde": m.runde,
                "von": m.von,
                "profil": self.lauf.profil.markenname,
                "profil_id": self.lauf.profil.id,
            }
            if self.lauf.profil.einfach:  # ein Abschnitt, eine Runde: nennt sich nicht (P237)
                daten["einzig"] = True
            if m.soll_s:
                daten["soll_s"] = m.soll_s
            if not m.zaehlt:
                daten["zaehlt"] = False
            # Die Ausführung dieser Runde (`docs/plan_uhr_fokus.md` §3) — flach wie an der
            # Beteiligung (`kontext_daten`), die Zeitleiste nimmt nur einfache Werte
            daten.update({k: v for k, v in m.ausfuehrung if k in AUSFUEHRUNG_SCHLUESSEL})
            out.append(Ereignis(t, "timer", "abschnitt", m.text, daten))
        out.extend(self._takt_melden(jetzt, marken))
        self._takt_sammeln(self.verfolger.nachziehen(jetzt))
        return out

    def _takt_sammeln(self, neu: TaktNeu) -> None:
        """Was der Verfolger meldet, bis zum Abholen aufheben (zwei Takte ohne Abholen:
        zusammenlegen — Ende und Beginn des späteren gelten, Phasen und Runden beide). Endet
        im späteren nur der Lauf, der im früheren begann (⏹ im Tick eines Abschnittsbeginns),
        bleibt die Reihenfolge Ende · Beginn · Ende (``ende_danach``, Prüfrunde 1, Befund 13)."""
        if neu.leer:
            return
        alt = self._takt_neu
        if alt is None or alt.leer:
            self._takt_neu = neu
            return
        if alt.beginn is not None and neu.beginn is None and neu.ende is not None:
            self._takt_neu = TaktNeu(
                ende=alt.ende,
                beginn=alt.beginn,
                phasen=[*alt.phasen, *neu.phasen],
                runden=[*alt.runden, *neu.runden],
                ende_danach=neu.ende,
            )
            return
        self._takt_neu = TaktNeu(
            ende=neu.ende if neu.ende is not None else alt.ende,
            beginn=neu.beginn if neu.beginn is not None else alt.beginn,
            phasen=[*alt.phasen, *neu.phasen],
            runden=[*alt.runden, *neu.runden],
            ende_danach=neu.ende_danach if neu.beginn is not None else alt.ende_danach,
        )

    def takt_abholen(self) -> TaktNeu | None:
        """Was der Takt seit dem letzten Abholen tat — ``None``, wenn nichts."""
        neu, self._takt_neu = self._takt_neu, None
        return neu

    def _takt_melden(self, jetzt: float, marken: list[Marke]) -> list[Ereignis]:
        """``timer/takt`` (`docs/plan_einheit.md` §4, Taktgeber §3): einmal am Beginn eines
        Abschnitts, in dem ein Takt gilt — zur Zeit seiner Marke —, und noch einmal bei jeder
        Tempoänderung mit dem Regler. Rundenenden und Phasen nie (zu viele)."""
        assert self._t0 is not None
        t0 = self._t0
        out: list[Ereignis] = []
        stand = self.lauf.stand()
        if stand.fertig:
            self.lauf.tempo_aenderungen.clear()
            return out
        if stand.nummer != self._takt_gemeldet and (stand.laeuft or marken):
            self._takt_gemeldet = stand.nummer
            takt = self.lauf.takt_aktuell(stand.nummer)
            if takt is not None:
                anfaenge = [m.bei for m in marken if not m.ende and m.bei is not None]
                bei = anfaenge[-1] if anfaenge else jetzt
                out.append(self._takt_ereignis(bei - t0, takt, self.lauf.tempo_faktor))
                self._takt_daten = out[-1].daten
        for bei in self.lauf.tempo_aenderungen:
            takt = self.lauf.takt_aktuell(stand.nummer)
            if takt is not None:
                ereignis = self._takt_ereignis(bei - t0, takt, self.lauf.tempo_faktor)
                if ereignis.daten == self._takt_daten:
                    continue  # Takt-Tempo × Regler ist begrenzt: wirksam hat sich nichts geändert
                self._takt_daten = ereignis.daten
                out.append(ereignis)
        self.lauf.tempo_aenderungen.clear()
        return out

    @staticmethod
    def _takt_ereignis(t: float, takt: Takt, faktor: float) -> Ereignis:
        eff = takt.mit_tempo(takt.tempo * faktor)
        return Ereignis(
            t,
            "timer",
            "takt",
            f"Takt {eff.anzeigename}",
            {
                "name": eff.anzeigename,
                "wert": round(eff.rate_pro_min, 3),
                "soll_s": eff.rundendauer_s,
                "tempo": round(eff.tempo, 3),
                "phasen_s": [eff.dauer_s(k) for k in range(len(eff.phasen))],
                "arten": "/".join(p.art for p in eff.phasen),
            },
        )

    def _ablauf(self, abschnitt: Any) -> dict[str, Any]:
        """Welcher Ablauf und wie lang geplant (P54): ``profil_id``, ``soll_s`` (nicht bei
        der Stoppuhr)."""
        d: dict[str, Any] = {"profil_id": self.lauf.profil.id}
        if abschnitt is not None and not self.lauf.vorwaerts:
            d["soll_s"] = float(abschnitt.dauer_s)
        return d

    def beenden(self, jetzt: float) -> list[Ereignis]:
        out = self.takt(jetzt)
        if self._t0 is not None and not self.lauf.fertig and not self._abgebrochen_gemeldet:
            self.lauf.pause()
            out.append(
                Ereignis(jetzt - self._t0, "timer", "ende", "Timer beendet", {"grund": "beendet"})
            )
        self._takt_sammeln(self.verfolger.beenden(jetzt))  # ein offener Takt-Lauf endet mit
        return out


def uhr_angaben(lauf: TimerLauf) -> dict[str, Any]:
    """Was die Uhr einer Übung vorhat — für die Startnotiz der Übung (Ben, 26.10.2026: der
    Anfang der Uhr bekommt keine eigene Notiz, „der Tag Timer wird bei der Übung vermerkt“):
    ``profil`` (Name in den Marken), ``profil_id``, ``soll_s`` des ersten Abschnitts (nicht
    bei der Stoppuhr)."""
    d: dict[str, Any] = {"profil": lauf.profil.markenname, "profil_id": lauf.profil.id}
    erster = lauf.abschnitt(0)
    if erster is not None and not lauf.vorwaerts:
        d["soll_s"] = float(erster.dauer_s)
    return d


class HrvBaustein:
    """Die HRV-Messung als Teil einer Einheit.

    Läuft schon eine Aufnahme, tritt sie bei (`Rolle.LAEUFT_SCHON`) und läuft danach
    weiter; sonst beginnt die Einheit eine (`aufnahme_beginnen`, beim Countdown schon
    vorher). Verbinden bleibt Sache der Messansicht — bereit ist der Teil, wenn der
    Gurt verbunden ist. Endet die Aufnahme mitten in der Einheit oder beginnt eine
    neue, meldet der Takt das (``hrv/verlassen``, ``hrv/beigetreten``).
    """

    art = "hrv"

    def __init__(self, messlauf: Messlauf, *, basis: Path | None = None) -> None:
        self.messlauf = messlauf
        #: Datenverzeichnis zum Speichern, wenn die Aufnahme mit der Einheit endet
        self.basis = basis
        self.rolle = Rolle.LAEUFT_SCHON if messlauf.aufnahme is not None else Rolle.MITSTARTEN
        self._aufnahme: Any = None
        self._t0: float | None = None
        self.beteiligung: Beteiligung | None = None

    @property
    def bereit(self) -> bool:
        lauf = self.messlauf
        return lauf.aufnahme is not None or lauf.status.verbindung == Verbindung.VERBUNDEN

    @property
    def aktiv(self) -> bool:
        """Läuft eine Aufnahme?"""
        return self.messlauf.aufnahme is not None

    def status(self) -> str:
        lauf = self.messlauf
        if lauf.aufnahme is not None:
            return f"läuft seit {uhr_text(lauf.aufnahme_dauer_s())} · bekommt eine Marke"
        if lauf.status.verbindung == Verbindung.VERBUNDEN:
            return f"{lauf.geraet_name or 'Gurt'} verbunden · startet mit"
        return "nicht verbunden"

    async def vorbereiten(self) -> None:
        return None

    def aufnahme_beginnen(self, start_mono: float, start_utc: datetime) -> None:
        """Die Aufnahme mit der Einheit beginnen — auf den vorgegebenen Nullpunkt."""
        if self.messlauf.aufnahme is None:
            self.messlauf.aufnahme_starten(start_mono=start_mono, start_utc=start_utc)
            self.rolle = Rolle.MITSTARTEN

    def starten(self, t0: float) -> Beteiligung:
        self._t0 = t0
        self._aufnahme = self.messlauf.aufnahme
        self.beteiligung = self._beteiligung(self.rolle, von_s=0.0)
        return self.beteiligung

    def _beteiligung(self, rolle: Rolle, *, von_s: float) -> Beteiligung:
        lauf = self.messlauf
        aufnahme = lauf.aufnahme
        versatz = None
        if aufnahme is not None and self._t0 is not None:
            versatz = round(aufnahme.start_mono - self._t0, 6)
        return Beteiligung(
            "hrv",
            rolle,
            datei=lauf.datei_relativ() or "",
            versatz_s=versatz,
            von_s=von_s,
            daten={"teil": lauf.geraet_name},
        )

    def takt(self, jetzt: float) -> list[Ereignis]:
        lauf = self.messlauf
        if self._t0 is None or lauf.aufnahme is self._aufnahme:
            return []
        t0 = self._t0
        out: list[Ereignis] = []
        if self._aufnahme is not None and self.beteiligung is not None:
            out.append(
                Ereignis(jetzt - t0, "hrv", "verlassen", daten={"datei": self.beteiligung.datei})
            )
        self._aufnahme = lauf.aufnahme
        if lauf.aufnahme is not None:
            von = lauf.aufnahme.start_mono - t0
            self.beteiligung = self._beteiligung(Rolle.MITSTARTEN, von_s=max(von, 0.0))
            out.append(
                Ereignis(
                    max(von, 0.0),
                    "hrv",
                    "beigetreten",
                    daten={
                        "datei": self.beteiligung.datei,
                        "versatz_s": self.beteiligung.versatz_s,
                        "teil": lauf.geraet_name,
                    },
                )
            )
        return out

    def beenden(self, jetzt: float) -> list[Ereignis]:
        return self.takt(jetzt)

    def projizieren(self, p: Projektion, bei: float) -> bool:
        """Eine Projektion als Notiz und Grenze in die laufende Aufnahme — wenn es sie gibt."""
        lauf = self.messlauf
        if lauf.aufnahme is None or lauf.aufnahme is not self._aufnahme:
            return False
        if not p.grenze:
            return (
                lauf.notiz_hinzufuegen(p.text, bei=bei, marke=p.marke, uebungen=p.uebungen)
                is not None
            )
        eintrag = lauf.abschnitt_markieren(
            p.text,
            name=p.name,
            ende=p.ende,
            spur=p.spur,
            bei=bei,
            marke=p.marke,
            als_notiz=p.als_notiz,
            uebungen=p.uebungen,
            zusatz=p.zusatz,
        )
        return eintrag is not None

    def abschliessen(self) -> Gespeichert | None:
        """Die Aufnahme beenden und speichern — nur mit Datenverzeichnis."""
        if self.basis is None or self.messlauf.aufnahme is None:
            return None
        return self.messlauf.aufnahme_stoppen(self.basis)

    async def aufnahme_speichern_async(self) -> Gespeichert | None:
        """Wie `abschliessen`, aber über `Messlauf.aufnahme_stoppen_async` (H54): Messdatei,
        Abschnitte und Prüfsumme schreibt ein Thread — eine Nachtmessung hielte die App beim
        Ende sonst an —, und nur dieser Weg gibt die Ströme des Diagnosemodus zurück."""
        if self.basis is None or self.messlauf.aufnahme is None:
            return None
        return await self.messlauf.aufnahme_stoppen_async(self.basis)


@dataclass
class UebungKontext:
    """Wozu eine Übung lief — der Aufrufer trägt damit ins Tagebuch ein (``ui``)."""

    uebung_id: str
    name: str
    plan_id: str | None = None
    item_id: str | None = None
    #: Welches Feld die Zeit bekommt (``hold``/``duration``) — ``None``: nur „gemacht“
    zeitfeld: str | None = None
    #: Die Ausführung beim Start — Variante, Gewicht, Seite … (Ben, 21.10.2026: „Ablauf und
    #: Uhr tragen sie ein“); sie kommt in den Eintrag
    auspraegung: dict[str, Any] = field(default_factory=dict)


def kontext_daten(k: UebungKontext) -> dict[str, Any]:
    """Was die Zeitleiste über die Übung festhält — genug, um einen abgebrochenen Lauf später
    doch einzutragen („Läufe heute“). Übung und Zählen schreiben es an ihre Beteiligung.

    >>> kontext_daten(UebungKontext("u1", "Planke", item_id="i1", auspraegung={"side": "links"}))
    {'uebung': 'u1', 'name': 'Planke', 'planuebung': 'i1', 'side': 'links'}
    """
    daten: dict[str, Any] = {"uebung": k.uebung_id, "name": k.name}
    if k.plan_id:
        daten["plan"] = k.plan_id
    if k.item_id:
        daten["planuebung"] = k.item_id
    if k.zeitfeld:
        daten["zeitfeld"] = k.zeitfeld
    # Flach, wie im Eintrag — die Zeitleiste nimmt nur einfache Werte (`daten_pruefen`)
    daten.update({s: k.auspraegung[s] for s in AUSFUEHRUNG_SCHLUESSEL if s in k.auspraegung})
    return daten


class UebungBaustein:
    """Eine Übung als Teil einer Einheit (Ben, 17.10.2026): Anfang und Ende in der
    Zeitleiste (``plan/uebung_start``, ``plan/uebung_ende``) — in einer laufenden
    HRV-Aufnahme ein Abschnitt auf der Spur „uebung“ mit den Marken „Planke: Start“
    und „Planke: Ende“. Ins Tagebuch trägt der Aufrufer aus der Zeitleiste ein
    (`core.timer_eintrag`); dafür gibt `abschliessen_async` den `UebungKontext`.
    """

    art = "plan"

    def __init__(self, kontext: UebungKontext) -> None:
        self.kontext = kontext
        self._t0: float | None = None
        self._gemeldet = False
        self._ende_gemeldet = False
        self._beteiligung: Beteiligung | None = None

    @property
    def name(self) -> str:
        return self.kontext.name

    @property
    def bereit(self) -> bool:
        return True

    def status(self) -> str:
        return "trägt die Zeit ein" if self.kontext.zeitfeld else "trägt „gemacht“ ein"

    async def vorbereiten(self) -> None:
        return None

    def _daten(self) -> dict[str, Any]:
        return kontext_daten(self.kontext)

    def kontext_setzen(self, kontext: UebungKontext) -> None:
        """Ein neuer Kontext mitten im Lauf: Die Uhr tritt einem Zähllauf derselben Übung bei
        und bringt ihre Wahl mit (Zeitfeld, Ausführung — ``ui.uebung_lauf.starten``). Die
        Beteiligung schreibt die Einheit gleich neu (`Einheitslauf.fortschreiben`, ruft der
        Aufrufer) und mit ihrem Ende noch einmal (`Einheitslauf.beenden`)."""
        self.kontext = kontext
        if self._beteiligung is not None:
            self._beteiligung.daten = daten_pruefen(self._daten())

    def starten(self, t0: float) -> Beteiligung:
        self._t0 = t0
        self._beteiligung = Beteiligung("plan", Rolle.MITSTARTEN, daten=self._daten())
        return self._beteiligung

    def takt(self, jetzt: float) -> list[Ereignis]:
        if self._t0 is None or self._gemeldet:
            return []
        self._gemeldet = True
        return [Ereignis(0.0, "plan", "uebung_start", uebung_start_text(self.name), self._daten())]

    def beenden(self, jetzt: float) -> list[Ereignis]:
        out = self.takt(jetzt)
        if self._t0 is not None and not self._ende_gemeldet:
            self._ende_gemeldet = True
            out.append(
                Ereignis(
                    jetzt - self._t0,
                    "plan",
                    "uebung_ende",
                    uebung_ende_text(self.name),
                    self._daten(),
                )
            )
        return out

    async def abschliessen_async(self, stoppen: bool = True) -> UebungKontext:
        return self.kontext


# ---------------------------------------------------------------------------
# Die Einheit
# ---------------------------------------------------------------------------


def _loop_laeuft() -> bool:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


@dataclass
class Abschluss:
    """Was nach dem Ende übrig ist und der Aufrufer eintragen muss."""

    #: die gespeicherte HRV-Aufnahme, wenn sie mit der Einheit endete
    hrv: Gespeichert | None = None
    #: je weiterem Teil, was er hinterlässt (``devices.strecke_baustein``: die Strecke)
    teile: dict[str, Any] = field(default_factory=dict)
    #: was beim Aufräumen scheiterte (H55) — je Zeile ein Satz für die Person. Die übrigen
    #: Teile sind trotzdem abgeschlossen; eine nicht gespeicherte Aufnahme läuft im Messlauf
    #: weiter und lässt sich in der Messansicht noch einmal speichern (H24)
    fehler: list[str] = field(default_factory=list)


class Einheitslauf:
    """Klammer um HRV, Timer, GPS … — gemeinsam vorbereitet, gemeinsam gestartet."""

    def __init__(
        self,
        *,
        uhr: Callable[[], float] = time.monotonic,
        jetzt_utc: Callable[[], datetime] = lambda: datetime.now(UTC),
        senke: Senke | None = None,
        subject_id: str | None = None,
        titel: str = "",
    ) -> None:
        self.id = new_id()
        #: Uhr der Einheit — mit HRV die des `Messlauf` (`Messlauf.uhr`)
        self.uhr = uhr
        #: Läuft die Uhr in echter Zeit? Nur dann ist ein Sprung der Boot-Uhr Tiefschlaf
        #: (Simulator und Attrappen laufen schneller oder stehen — H26)
        self.echtzeit = uhr is time.monotonic
        self._jetzt_utc = jetzt_utc
        self.senke = senke
        self.subject_id = subject_id
        self.titel = titel
        self.teile: list[Baustein] = []
        self.zustand = Zustand.VORBEREITUNG
        self.zeitbasis: Zeitbasis | None = None
        #: Uhr der Einheit bei t_s = 0
        self.t0: float | None = None
        self.countdown_s = 0.0
        #: Ende der Einheit, wenn der Timer fertig ist („Dauer 15 min“, Ablauf)
        self.ende_mit_timer = False
        #: Ende der Einheit, wenn ein Plan-Ablauf durch ist (``plan/ende``)
        self.ende_mit_plan = False
        #: Ende der Einheit, wenn das Zählen endet (``zaehlen/zaehlen_ende``) — ein Zähllauf
        #: ist eine Einheit aus Übung und Zählen (Plan Beschleunigung, Leitentscheidung 1)
        self.ende_mit_zaehlen = False
        #: Ende, sobald kein Teil mehr läuft (`aktiv`) — für Einheiten aus Einzelstarts
        #: (Ben, 18.10.2026): der Timer allein endet mit ihm, eine Messung mit ihrem Stopp
        self.ende_wenn_alles_fertig = False
        #: je Teil (``"hrv"``, ``"gps"``): beim Ende stoppen? Fehlt er, gilt die Vorgabe —
        #: stoppen, was mit der Einheit begann, weiterlaufen lassen, was schon lief
        self.am_ende_stoppen: dict[str, bool] = {}
        #: alle Ereignisse in der Reihenfolge der Zeitleiste
        self.ereignisse: list[Ereignis] = []
        #: Fehler beim Vorbereiten je Teil
        self.fehler: dict[str, str] = {}
        #: Was nicht klappte, aber nichts anhält (Zeitleiste nicht geschrieben …)
        self.warnung: str | None = None
        #: Wird nach jedem Takt mit den neuen Ereignissen gerufen; Fehler stoppen nichts
        self.beobachter: Callable[[list[Ereignis]], None] | None = None
        #: Schalter „Abschnitte in die HRV-Messung“ der Timer-Signale (`TimerSignale.notizen`)
        #: — aus: Timer und Takt schreiben keine Notizen und Abschnitte in die Messung, wie
        #: ohne Einheit (`ui.timer_takt._in_messung`); die Oberfläche setzt ihn (Ben,
        #: 19.11.2026: eine Marke für die Uhr nur, wenn der Schalter an ist)
        self.timer_notizen: Callable[[], bool] = lambda: True
        self._beteiligungen: dict[int, Beteiligung] = {}
        self._gestartet: set[int] = set()
        self._nr = 0
        self._zurueck: dict[str, tuple[Ereignis, Projektion]] = {}
        #: Spuren, auf denen schon ein Anfang in der Messung steht (ein Ende ohne ihn fällt weg)
        self._begonnen: set[str] = set()
        #: Ob die Einheit eine eigene Klammer bekam — am Start entschieden, für das Ende gemerkt
        self._einheit_klammer: bool | None = None
        self._schlaf: float | None = None
        self._kopf_geschrieben = False

    # -- Aufbau -------------------------------------------------------------------

    def hinzufuegen(self, teil: Baustein) -> None:
        """Einen Teil dazunehmen — nur vor dem Start, jede Art einmal."""
        if self.zustand not in (Zustand.VORBEREITUNG, Zustand.BEREIT):
            raise RuntimeError("Teile kommen vor dem Start dazu")
        if any(t.art == teil.art for t in self.teile):
            raise ValueError(f"{teil.art} ist schon dabei")
        from .zaehlen import ZaehlBaustein  # spät: das Zählen baut auf dieser Datei auf

        self.teile.append(teil)
        if isinstance(teil, HrvBaustein) or (
            isinstance(teil, ZaehlBaustein) and self.hrv is None and not teil.ohne_geraet
        ):
            # Mit HRV (oder dem Zählen, das ihren Puffer liest) gilt die Uhr der Quelle
            # (Simulator!)
            self.uhr = teil.messlauf.uhr
            self.echtzeit = bool(getattr(teil.messlauf.quelle, "echtzeit", True))
        self._uhr_weitergeben()
        self.zustand = Zustand.VORBEREITUNG

    def _uhr_weitergeben(self) -> None:
        """Alle Teile auf die Uhr der Einheit — vor dem Start, solange es geht."""
        for t in self.teile:
            uebernehmen = getattr(t, "uhr_uebernehmen", None)
            if callable(uebernehmen):
                uebernehmen(self.uhr)

    def entfernen(self, art: str) -> None:
        if self.zustand not in (Zustand.VORBEREITUNG, Zustand.BEREIT):
            raise RuntimeError("Teile gehen nur vor dem Start")
        self.teile = [t for t in self.teile if t.art != art]

    def entlassen(self, teil: Baustein) -> bool:
        """Einen **beendeten** Teil aus der laufenden Einheit nehmen, damit ein neuer seiner Art
        beitreten kann — das Zählen je Schritt eines Workouts (P99 Teil 2, 8.11.2026). Seine
        Ereignisse bleiben in der Zeitleiste. ``False``, wenn er noch läuft oder nicht dabei ist."""
        if teil not in self.teile or self._aktiv(teil):
            return False
        self.teile = [t for t in self.teile if t is not teil]
        self._gestartet.discard(id(teil))
        # Seine Beteiligung endet jetzt — nicht erst mit der Einheit, und nicht unter einer
        # Kennung, die der nächste Teil erben kann (Durchsicht 11.11.2026)
        b = self._beteiligungen.pop(id(teil), None)
        if b is not None and b.bis_s is None and self.t0 is not None:
            b.bis_s = round(max(self.uhr() - self.t0, 0.0), 3)
            if self.senke is not None and self._kopf_geschrieben:
                try:
                    self.senke.beteiligung(self.id, b)
                except Exception as fehler:
                    self.warnung = f"Zeitleiste nicht gespeichert: {fehler}"
        return True

    def beitreten(self, teil: Baustein) -> None:
        """Ein einzeln gestarteter Teil kommt in die laufende Einheit — er beginnt jetzt, auf
        ihrer Achse: der Timer von vorn, die HRV mit einer neuen Aufnahme (läuft schon eine,
        tritt sie nur bei). Was so dazukam, hat die Einheit nicht gestartet: Eine
        HRV-Aufnahme läuft nach ihrem Ende weiter (`am_ende_stoppen`), ein Timer endet mit.

        Das Zählen beginnt jetzt (rückwirkend wird nichts gezählt) und sieht danach einmal
        alle bisherigen Ereignisse (``beobachten``): Läuft gerade eine Pause des Timers, wartet
        es auf den nächsten zählenden Abschnitt.

        Raises:
            RuntimeError: Die Einheit läuft nicht (vorbereitet, im Countdown, beendet).
            ValueError: Ein Teil dieser Art ist schon dabei.
        """
        from .zaehlen import ZaehlBaustein  # spät: das Zählen baut auf dieser Datei auf

        if self.zustand is not Zustand.LAEUFT or self.t0 is None or self.zeitbasis is None:
            raise RuntimeError("Beitreten geht nur, solange die Einheit läuft")
        if any(t.art == teil.art for t in self.teile):
            raise ValueError(f"{teil.art} ist schon dabei")
        jetzt = self.uhr()
        t = max(jetzt - self.t0, 0.0)
        # War die Einheit bis eben nur eine Messung, gehört sie ihr: ⏹ beendet weiter alles
        # (die Vorgabe „Messung läuft weiter“ gilt für Einheiten, die mit mehr begannen)
        nur_messung = bool(self.teile) and all(x.art == "hrv" for x in self.teile)
        if nur_messung and not isinstance(teil, HrvBaustein):
            self.am_ende_stoppen.setdefault("hrv", True)
        uebernehmen = getattr(teil, "uhr_uebernehmen", None)
        if callable(uebernehmen):
            uebernehmen(self.uhr)
        if isinstance(teil, HrvBaustein):
            neu = teil.messlauf.aufnahme is None
            teil.aufnahme_beginnen(jetzt, self.zeitbasis.utc(t))
            b = teil.starten(self.t0)
            if neu:
                self.am_ende_stoppen.setdefault("hrv", False)
        elif isinstance(teil, TimerBaustein | ZaehlBaustein):
            b = teil.starten(self.t0, bei=jetzt)
        else:
            b = teil.starten(self.t0)
        b.von_s = round(t, 3)
        self.teile.append(teil)
        self._beteiligungen[id(teil)] = b
        self._gestartet.add(id(teil))
        if self.senke is not None and self._kopf_geschrieben:
            try:
                self.senke.beteiligung(self.id, b)
            except Exception as fehler:
                self.warnung = f"Zeitleiste nicht gespeichert: {fehler}"
        daten: dict[str, Any] = {"teil": teil.art}
        if isinstance(teil, HrvBaustein):
            daten.update({"datei": b.datei, "versatz_s": b.versatz_s})
        elif isinstance(teil, TimerBaustein):
            daten["profil"] = teil.lauf.profil.markenname
        elif isinstance(teil, ZaehlBaustein):
            daten.update({"uebung": teil.kontext.uebung_id, "name": teil.name})
        self._aufnehmen([Ereignis(t, teil.art, "beigetreten", "", daten)], jetzt)
        # Was bisher geschah (läuft der Timer, zählt sein Abschnitt?) — nur dem Neuen
        self._beobachten([teil], list(self.ereignisse))

    def fortschreiben(self, teil: Baustein) -> None:
        """Die Beteiligung eines Teils jetzt neu in die Zeitleiste — wenn sich mitten im Lauf
        sein Kontext änderte (`UebungBaustein.kontext_setzen`: die Uhr tritt bei, abgehakt
        anderswo). Sonst stünde bis zum Ende der alte da, und stirbt die App vorher, trüge
        „Läufe heute“ mit ihm ein (anderer Plan, altes Zeitfeld)."""
        b = self._beteiligungen.get(id(teil))
        if b is None or self.senke is None or not self._kopf_geschrieben:
            return
        try:
            self.senke.beteiligung(self.id, b)
        except Exception as fehler:  # die Einheit läuft trotzdem
            self.warnung = f"Zeitleiste nicht gespeichert: {fehler}"

    def teil(self, art: str) -> Baustein | None:
        return next((t for t in self.teile if t.art == art), None)

    @property
    def hrv(self) -> HrvBaustein | None:
        teil = self.teil("hrv")
        return teil if isinstance(teil, HrvBaustein) else None

    @property
    def timer(self) -> TimerBaustein | None:
        """Der laufende Timer — der Teil ``timer`` oder der der Übung, die ein Plan-Ablauf
        gerade führt (`devices.plan_ablauf`). Laufleiste, ⏸ und Töne folgen ihm."""
        teil = self.teil("timer")
        if isinstance(teil, TimerBaustein):
            return teil
        innen = getattr(self.teil("plan"), "timer", None)
        return innen if isinstance(innen, TimerBaustein) else None

    @property
    def bereit(self) -> bool:
        return bool(self.teile) and all(t.bereit for t in self.teile)

    @property
    def laeuft(self) -> bool:
        return self.zustand in (Zustand.COUNTDOWN, Zustand.LAEUFT)

    def dauer_s(self) -> float:
        """Sekunden seit dem Start (im Countdown negativ) — 0 vor dem Start."""
        if self.t0 is None:
            return 0.0
        return self.uhr() - self.t0

    def aktive_teile(self) -> list[Baustein]:
        """Die Teile, die noch laufen (ein fertiger Timer zählt nicht mehr)."""
        return [t for t in self.teile if self._aktiv(t)]

    def _nur_huelle_der_aufnahme(self) -> Messlauf | None:
        """Ist die Einheit nur die Hülle einer HRV-Aufnahme, die schon vor ihr lief?

        So steht eine Messung nach dem Ende einer Übung wieder für sich in der Leiste
        (`ui.einheit._messung_weiter_zeigen`). Ihre Zeit ist dann die der Aufnahme —
        nicht die der neuen Hülle, die bei 0:00 begänne (Ben, 19.10.2026).
        """
        hrv = self.hrv
        if (
            hrv is None
            or hrv.rolle is not Rolle.LAEUFT_SCHON
            or hrv.messlauf.aufnahme is None
            or any(t.art != "hrv" for t in self.teile)
        ):
            return None
        return hrv.messlauf

    def anzeige_dauer_s(self) -> float:
        """Die Zeit in Leiste und Benachrichtigung: die der Einheit — oder die der Aufnahme,
        wenn die Einheit nur deren Hülle ist (`_nur_huelle_der_aufnahme`)."""
        lauf = self._nur_huelle_der_aufnahme()
        if lauf is not None and self.zustand is not Zustand.COUNTDOWN:
            return lauf.jetzt_s()  # seit dem Aufnahmestart, auch ohne Schläge
        return self.dauer_s()

    def anzeige_seit_utc(self) -> datetime | None:
        """Der Anfang, den Leiste und Benachrichtigung nennen (siehe `anzeige_dauer_s`)."""
        lauf = self._nur_huelle_der_aufnahme()
        if lauf is not None and lauf.aufnahme is not None:
            return lauf.aufnahme.start_utc
        return self.zeitbasis.anker_utc if self.zeitbasis is not None else None

    # -- Vorbereiten und Starten -----------------------------------------------------

    async def vorbereiten(self) -> dict[str, str]:
        """Alle Teile zugleich vorbereiten — ein Fehler bleibt bei seinem Teil.

        Wer schon startete, während noch vorbereitet wurde („Trotzdem starten“),
        behält seinen Zustand — erst ein Ergebnis in der Vorbereitung macht ``BEREIT``.
        """
        teile = list(self.teile)
        ergebnisse = await asyncio.gather(*(t.vorbereiten() for t in teile), return_exceptions=True)
        self.fehler = {
            t.art: str(e) or type(e).__name__
            for t, e in zip(teile, ergebnisse, strict=True)
            if isinstance(e, BaseException)
        }
        if self.zustand is Zustand.VORBEREITUNG and self.bereit and not self.fehler:
            self.zustand = Zustand.BEREIT
        return self.fehler

    def starten(self, countdown_s: float = 0.0) -> float:
        """Alle Teile auf einen Zeitpunkt — synchron, ohne ``await`` (Vertrag §2).

        Gibt t0 zurück (Uhr der Einheit). Mit Countdown liegt t0 in der Zukunft; eine
        mitstartende HRV-Aufnahme beginnt schon jetzt (Vorlauf), die übrigen Teile
        startet der erste Takt nach t0 — mit genau diesem t0.
        """
        if self.zustand not in (Zustand.VORBEREITUNG, Zustand.BEREIT):
            raise RuntimeError("Die Einheit läuft schon")
        if not self.teile:
            raise RuntimeError("Eine Einheit ohne Teile")
        jetzt = self.uhr()
        self.countdown_s = max(countdown_s, 0.0)
        t0 = jetzt + self.countdown_s
        self.t0 = t0
        self.zeitbasis = Zeitbasis(t0, self._jetzt_utc() + timedelta(seconds=self.countdown_s))
        hrv = self.hrv
        if hrv is not None and hrv.messlauf.aufnahme is None:
            hrv.aufnahme_beginnen(jetzt, self.zeitbasis.utc(jetzt - t0))
        if self.countdown_s > 0:
            # Nur die HRV nimmt schon auf (Vorlauf); der Rest startet nach dem Countdown
            self.zustand = Zustand.COUNTDOWN
            if hrv is not None:
                self._teil_starten(hrv, t0)
            self._kopf_schreiben()
        else:
            # Erst alle Teile in einer Schleife ohne ``await``, geschrieben wird danach
            self._rest_starten(t0)
            self._kopf_schreiben()
            self._start_melden(t0)
        return t0

    def _teil_starten(self, teil: Baustein, t0: float) -> None:
        b = teil.starten(t0)
        self._beteiligungen[id(teil)] = b
        self._gestartet.add(id(teil))

    def _rest_starten(self, t0: float) -> list[Baustein]:
        """Die Teile, die noch nicht laufen — synchron, ohne zu schreiben."""
        neu = [t for t in self.teile if id(t) not in self._gestartet]
        for teil in neu:
            self._teil_starten(teil, t0)
        self.zustand = Zustand.LAEUFT
        return neu

    def _start_melden(self, t0: float) -> list[Ereignis]:
        daten: dict[str, Any] = {"countdown_s": self.countdown_s} if self.countdown_s else {}
        start = Ereignis(0.0, "einheit", "start", self.titel, daten)
        self._aufnehmen([start], t0)
        return [start]

    def _kopf_schreiben(self) -> None:
        """Kopf der Einheit und die Beteiligungen der gestarteten Teile."""
        if self.senke is None or self.zeitbasis is None:
            return
        try:
            self.senke.einheit_beginnen(
                self.id, self.subject_id, self.zeitbasis.utc(0.0), self.titel
            )
            self._kopf_geschrieben = True
            for b in self._beteiligungen.values():
                self.senke.beteiligung(self.id, b)
        except Exception as fehler:  # die Einheit läuft trotzdem
            self.warnung = f"Zeitleiste nicht gespeichert: {fehler}"

    def _beteiligungen_schreiben(self, teile: Sequence[Baustein]) -> None:
        if self.senke is None or not self._kopf_geschrieben:
            return
        try:
            for teil in teile:
                self.senke.beteiligung(self.id, self._beteiligungen[id(teil)])
        except Exception as fehler:
            self.warnung = f"Zeitleiste nicht gespeichert: {fehler}"

    # -- Takt -----------------------------------------------------------------------

    @property
    def _einheit_spur(self) -> bool:
        """Eine eigene Spur für die Einheit lohnt nur, wenn die HRV-Aufnahme schon lief —
        und nicht, wenn die Einheit eine Übung mit ihrem Timer ist (Ben, 19.10.2026):
        „Planke: Start“ und „Planke: Ende“ klammern sie schon, „Planke: Start“ und
        „Planke: Ende“ der Einheit wären dieselben Stellen noch einmal. Auch ein Plan-Ablauf
        bekommt keine Klammer (Ben, 26.10.2026: „Auch bei Plänen wird oft nur eine Übung
        gemacht und später dann der Rest“ — Start und Ende lohnen erst bei Workouts, die
        von vorn bis hinten durchlaufen). Bleibt: Training und Timer mit laufender Messung."""
        hrv = self.hrv
        if hrv is None or hrv.rolle is not Rolle.LAEUFT_SCHON:
            return False
        if all(t.art == "hrv" for t in self.teile):
            # Nur die Messung, die schon lief (Einzelstarts, `ui.einheit.platz_machen`):
            # nichts, was eine Klammer bräuchte (Ben, 26.10.2026: „Start: HRV-Messung“ weg)
            return False
        if all(t.art in ("hrv", "timer") for t in self.teile) and not self.timer_notizen():
            # Ein Timer allein, ohne „Abschnitte in die HRV-Messung“: Die Klammer trüge
            # seinen Namen — keine Marke für die Uhr (Ben, 19.11.2026)
            return False
        # Auch das Zählen nicht: es gehört zu einer Übung, deren Start und Ende klammern
        return self.teil("plan") is None and self.teil("zaehlen") is None

    def takt(self) -> list[Ereignis]:
        """Ereignisse aller Teile seit dem letzten Takt sammeln, schreiben, projizieren."""
        if not self.laeuft or self.t0 is None:
            return []
        jetzt = self.uhr()
        neu: list[Ereignis] = []
        if self.zustand is Zustand.COUNTDOWN:
            if jetzt < self.t0:
                return []
            self._beteiligungen_schreiben(self._rest_starten(self.t0))
            neu.extend(self._start_melden(self.t0))
        gesammelt: list[Ereignis] = []
        for teil in self.teile:
            if id(teil) in self._gestartet:
                gesammelt.extend(self._sicher(teil, teil.takt, jetzt))
        gesammelt.extend(self._schlaf_pruefen(jetzt))
        gesammelt.sort(key=lambda e: e.t_s)
        gesammelt = self._mit_uebung(gesammelt)
        self._beobachten(self.teile, gesammelt)
        self._takt_verteilen()
        self._aufnehmen(gesammelt, jetzt)
        neu.extend(gesammelt)
        if neu and self.beobachter is not None:
            with contextlib.suppress(Exception):
                self.beobachter(neu)
        if self._zu_ende(neu):
            self.beenden()
        return neu

    def _takt_verteilen(self) -> None:
        """Taktgeber Teil 2: was der Timer-Teil im Takt sah (`TimerBaustein.takt_abholen`),
        an die HRV — Soll-Phasen und Takt-Läufe ins Beiwerk ``atem-v1``, das Paar Notizen
        `timer/takt` … `timer/ende` auf der Spur ``atemtakt`` (`devices.takt_lauf.in_die_messung`,
        Vertrag §4 und §15; nur Atemtakte) — und die vollen Runden an den Zähl-Teil („Takt
        zählt“, P138, `ZaehlBaustein.takt_runden`; Zeiten auf der Achse der Einheit). Nicht
        über die Zeitleiste: Phasen und Runden wären zu viele (`plan_einheit` §4)."""
        timer = self.timer
        if timer is None or self.t0 is None:
            return
        neu = timer.takt_abholen()
        if neu is None or neu.leer:
            return
        hrv = self.hrv
        if hrv is not None and id(hrv) in self._gestartet and self.timer_notizen():
            in_die_messung(hrv.messlauf, neu, profil=timer.lauf.profil.markenname)
        z = self.teil("zaehlen")
        runden = getattr(z, "takt_runden", None)
        if z is not None and callable(runden) and neu.runden and id(z) in self._gestartet:
            t0 = self.t0
            with contextlib.suppress(Exception):  # der Zähl-Teil darf den Takt nie stoppen
                runden([(round(t - t0, 3), runde, zaehlt) for t, runde, zaehlt in neu.runden])

    def _zu_ende(self, neu: Sequence[Ereignis]) -> bool:
        """Endet die Einheit jetzt? Mit dem Timer bzw. dem Plan-Ablauf, wenn so eingestellt —
        aus Einzelstarts, sobald nichts mehr läuft."""
        if self.ende_mit_timer and any(e.quelle == "timer" and e.art == "ende" for e in neu):
            return True
        if self.ende_mit_plan and any(e.quelle == "plan" and e.art == "ende" for e in neu):
            return True
        if self.ende_mit_zaehlen and any(
            e.quelle == "zaehlen" and e.art == "zaehlen_ende" for e in neu
        ):
            return True
        return self.ende_wenn_alles_fertig and not any(self._aktiv(t) for t in self.teile)

    def _mit_uebung(self, liste: list[Ereignis], ende_t_s: float | None = None) -> list[Ereignis]:
        """Läuft eine Übung mit ihrem Timer (Uhr der Übung), nennen die Timer-Ereignisse sie
        (`core.einheit.in_uebung`, P54). Der Plan-Ablauf macht das selbst je Übung.

        Ohne diesen Teil, aber mit einem Training, dessen Übung die Klammer nennt („Gehen:
        Start“ … „Gehen: Ende“, `_einheit_spur`): Was die Uhr im Augenblick der Klammer
        meldet, wird still (`core.einheit.in_klammer`, Ben 13.11.2026: „Die zusätzliche Notiz
        für die Uhr ist störend, wenn ohnehin schon die Übung markiert wird“) — ihr Anfang
        mit dem Start der Einheit und ihr Ende, wenn die Einheit dort endet (``ende_t_s``,
        oder weil sie mit dem Timer endet). Seit 19.11.2026 auch bei einem **Timer allein**
        (Ben: „Wenn ein Ereignis startet/endet und damit 2 Markierungen gesetzt werden, muss
        dafür gesorgt sein, dass die 2. nicht entsteht“): Die Klammer trägt dort seinen Namen
        („Dehnen: Start“), sein erster Abschnitt bleibt als Grenze auf der Timer-Spur."""
        teil = self.teil("plan")
        if not isinstance(teil, UebungBaustein):
            if not self._einheit_klammer:
                return liste
            return [
                in_klammer(e, ende_t_s=e.t_s if self.ende_mit_timer else ende_t_s) for e in liste
            ]
        # Der Anfang der Uhr fällt mit „Wadenheben: Start“ zusammen und wird still (Ben,
        # 26.10.2026); was die Uhr vorhat, trägt dafür die Startnotiz der Übung. Tritt die Uhr
        # später bei (erst „Wdh. zählen“, dann ▶), ist ihr Anfang der Augenblick des Beitritts
        # — auch dann keine zweite Marke: Der Name der Übung hat Vorrang (Ben, 19.11.2026)
        timer = self.timer
        beteiligung = self._beteiligungen.get(id(timer)) if timer is not None else None
        uhr_start = beteiligung.von_s if beteiligung is not None else 0.0
        out = []
        for e in liste:
            x = in_uebung(e, teil.kontext.uebung_id, teil.name, start_t_s=uhr_start)
            if timer is not None and (x.quelle, x.art) == ("plan", "uebung_start"):
                x = replace(x, daten={**x.daten, **uhr_angaben(timer.lauf)})
            out.append(x)
        return out

    def _beobachten(self, teile: Sequence[Baustein], ereignisse: Sequence[Ereignis]) -> None:
        """Die Ereignisse der Einheit an die Teile, die zusehen wollen (``beobachten``,
        freiwillig) — ein Fehler darin stoppt nichts."""
        if not ereignisse:
            return
        for teil in teile:
            sehen = getattr(teil, "beobachten", None)
            if callable(sehen) and id(teil) in self._gestartet:
                with contextlib.suppress(Exception):
                    sehen(ereignisse)

    def _aktiv(self, teil: Baustein) -> bool:
        """Läuft der Teil noch? Ohne Angabe (`aktiv`) gilt er als laufend."""
        return id(teil) in self._gestartet and bool(getattr(teil, "aktiv", True))

    def nachtragen(self, ereignis: Ereignis) -> None:
        """Ein Ereignis von außen in die Zeitleiste — etwa ``person/eintrag``, wenn eine
        Übung eines Plan-Ablaufs eingetragen wurde (fortlaufende Nummer wie alle)."""
        if self.t0 is not None:
            self._aufnehmen([ereignis], self.uhr())

    def _sicher(
        self, teil: Baustein, aufruf: Callable[[float], list[Ereignis]], jetzt: float
    ) -> list[Ereignis]:
        """Ein Fehler gehört dem Teil, nicht der Einheit: Er steht in `warnung`, der Takt
        läuft für die anderen weiter (ein kaputter Rechner hielte sonst auch die HRV an)."""
        try:
            return aufruf(jetzt)
        except Exception as fehler:
            self.warnung = f"{teil.art}: {fehler or type(fehler).__name__}"
            return []

    def _schlaf_pruefen(self, jetzt: float) -> list[Ereignis]:
        """Tiefschlaf zwischen zwei Takten wird ein Ereignis (Datenqualität)."""
        if not self.echtzeit or self.t0 is None:
            return []
        versatz = _schlafversatz()
        if versatz is None:
            return []
        alt, self._schlaf = self._schlaf, versatz
        if alt is None or versatz - alt < SCHLAF_AB_S:
            return []
        return [
            Ereignis(
                jetzt - self.t0, "einheit", "schlaf", daten={"schlaf_s": round(versatz - alt, 1)}
            )
        ]

    def _aufnehmen(self, neu: Sequence[Ereignis], jetzt: float) -> None:
        """Nummerieren, in die Zeitleiste schreiben, projizieren — auch ohne Neues prüft
        das wartende Anfangsmarken (5-s-Regel)."""
        if not neu:
            self._projizieren(neu, jetzt)
            return
        liste: list[tuple[int, Ereignis]] = []
        for e in neu:
            liste.append((self._nr, e))
            self._nr += 1
            self.ereignisse.append(e)
            if e.quelle == "hrv" and e.art == "beigetreten":
                self._beigetreten()
        if self.senke is not None and self._kopf_geschrieben:
            try:
                self.senke.ereignisse_schreiben(self.id, liste)
            except Exception as fehler:  # die Einheit läuft trotzdem
                self.warnung = f"Zeitleiste nicht gespeichert: {fehler}"
        self._projizieren(neu, jetzt)

    def _beigetreten(self) -> None:
        """Eine neue HRV-Aufnahme mitten in der Einheit: eine weitere Beteiligung."""
        hrv = self.hrv
        if hrv is None or hrv.beteiligung is None:
            return
        self._beteiligungen[id(hrv)] = hrv.beteiligung
        if self.senke is not None and self._kopf_geschrieben:
            with contextlib.suppress(Exception):
                self.senke.beteiligung(self.id, hrv.beteiligung)

    def _projizieren(self, neu: Sequence[Ereignis], jetzt: float) -> None:
        """In die HRV-Aufnahme — Anfänge warten `MIN_MARKE_S` (5-s-Regel), Enden nicht."""
        hrv = self.hrv
        if hrv is None or self.t0 is None:
            return
        t0 = self.t0
        timer_notizen: bool | None = None
        for e in neu:
            if e.quelle == "timer":
                # „Abschnitte in die HRV-Messung“ aus: nichts vom Timer in die Messung, wie
                # ohne Einheit (`ui.timer_takt._in_messung`) — einmal je Takt gefragt
                if timer_notizen is None:
                    timer_notizen = bool(self.timer_notizen())
                if not timer_notizen:
                    continue
            if (e.quelle, e.art) == ("einheit", "start"):
                # Ob die Einheit eine Klammer bekommt, entscheidet sich am Anfang — das Ende
                # folgt dem, auch wenn inzwischen ein Teil beitrat
                self._einheit_klammer = self._einheit_spur
            klammer = self._einheit_klammer
            mit_klammer = klammer if klammer is not None else self._einheit_spur
            p = projektion(e, self.id, einheit_spur=mit_klammer)
            if p is None:
                continue
            if not p.grenze:
                # Nur eine Notiz mit Marke (Leistung der Person): sofort, ohne 5-s-Regel —
                # zwei Sätze in drei Sekunden sind zwei Sätze
                hrv.projizieren(p, t0 + e.t_s)
                continue
            offen = self._zurueck.pop(p.spur, None)
            if offen is not None and e.t_s - offen[0].t_s >= MIN_MARKE_S:
                hrv.projizieren(offen[1], t0 + offen[0].t_s)
                self._begonnen.add(p.spur)
            if p.ende:
                # Ein Ende ohne Anfang auf dieser Spur (alles kürzer als 5 s) bliebe eine
                # Notiz „… Ende“ im Leeren — weg damit (Ben, 26.10.2026)
                if p.spur in self._begonnen:
                    hrv.projizieren(p, t0 + e.t_s)
            else:
                self._zurueck[p.spur] = (e, p)
        t = jetzt - t0
        for spur, (e, p) in list(self._zurueck.items()):
            if t - e.t_s >= MIN_MARKE_S:
                hrv.projizieren(p, t0 + e.t_s)
                self._begonnen.add(spur)
                del self._zurueck[spur]

    async def laufen(self, takt_s: float = TICK_S) -> None:
        """Takt für Takt, bis die Einheit endet — über `page.run_task` starten."""
        while self.zustand is not Zustand.BEENDET:
            self.takt()
            await asyncio.sleep(takt_s)

    # -- Ende -----------------------------------------------------------------------

    def stoppt_am_ende(self, art: str) -> bool:
        """Endet der Teil mit der Einheit? Vorgabe: was mit ihr begann — die **Messung** aber
        läuft nach Timer, Übung, Workout und Training weiter (Ben, 8.11.2026 spät: „Messung läuft
        weiter überall standardmäßig“; 9.11.2026: „GPS-Training soll die Messung auch
        weiterlaufen lassen“ — die Strecke findet ihre Aufnahme dann über die Einheit). Sie endet
        mit, wenn sie die ganze Einheit ist (⏹ beendet eben die Messung). Eine Wahl
        (`am_ende_stoppen`) geht vor.

        >>> e = Einheitslauf(uhr=lambda: 0.0)
        >>> e.stoppt_am_ende("timer"), e.stoppt_am_ende("hrv")
        (True, False)
        """
        if art in self.am_ende_stoppen:
            return self.am_ende_stoppen[art]
        if art == "hrv":
            hrv = self.hrv
            if hrv is None or hrv.rolle is not Rolle.MITSTARTEN:
                return False
            return all(t.art == "hrv" for t in self.teile)
        return True

    def beenden(self) -> list[Ereignis]:
        """Alle Teile beenden — die letzten Ereignisse schreiben und projizieren (synchron)."""
        if self.zustand is Zustand.BEENDET:
            return []
        jetzt = self.uhr()
        if self.t0 is None:  # nie gestartet
            self.zustand = Zustand.BEENDET
            return []
        t = jetzt - self.t0
        gesammelt: list[Ereignis] = []
        for teil in self.teile:
            if id(teil) in self._gestartet:
                gesammelt.extend(self._sicher(teil, teil.beenden, jetzt))
        grund = "abgebrochen" if self.zustand is Zustand.COUNTDOWN else ""
        gesammelt.sort(key=lambda e: e.t_s)
        gesammelt = self._mit_uebung(gesammelt, ende_t_s=max(t, 0.0))
        self._beobachten(self.teile, gesammelt)
        self._takt_verteilen()
        ende = Ereignis(
            max(t, 0.0), "einheit", "ende", self.titel, {"grund": grund} if grund else {}
        )
        self._aufnehmen([*gesammelt, ende], jetzt)
        # Was jetzt noch wartet, lief kürzer als 5 s — keine Marke (5-s-Regel)
        self._zurueck.clear()
        self._marken_zuruecknehmen()
        self.zustand = Zustand.BEENDET
        if self.senke is not None and self._kopf_geschrieben and self.zeitbasis is not None:
            try:
                for b in self._beteiligungen.values():
                    if b.bis_s is None:
                        b.bis_s = round(max(t, 0.0), 3)
                    self.senke.beteiligung(self.id, b)
                self.senke.einheit_beenden(self.id, self.zeitbasis.utc(max(t, 0.0)))
            except Exception as fehler:
                self.warnung = f"Zeitleiste nicht abgeschlossen: {fehler}"
        if self.beobachter is not None:
            with contextlib.suppress(Exception):
                self.beobachter([*gesammelt, ende])
        return [*gesammelt, ende]

    def _marken_zuruecknehmen(self) -> None:
        """Hat die Person den Lauf abgebrochen (`core.zaehlen_eintrag.lauf_abgebrochen`),
        nimmt er seine Notizen und Grenzen aus der laufenden Messung wieder mit (Ben,
        1.12.2026: keine Notizleiche „Planke: Start“) — bei einer Übung, ihrer Uhr, ihrem
        Zählen und einem Timer oder einer Stoppuhr für sich. Ein Plan-Ablauf (Workout) und ein
        Training mit Strecke behalten ihre Marken: Dort steht der Abbruch eines Teils neben
        dem, was schon gemacht ist."""
        hrv = self.hrv
        if hrv is None or self.teil("gps") is not None:
            return
        plan = self.teil("plan")
        if plan is not None and not isinstance(plan, UebungBaustein):
            return
        if not lauf_abgebrochen(self.ereignisse):
            return
        with contextlib.suppress(Exception):  # die Einheit endet trotzdem
            hrv.messlauf.einheit_entfernen(self.id)

    async def abschliessen(self) -> Abschluss:
        """Nach `beenden`: Teile aufräumen, die HRV-Aufnahme speichern, wenn sie mit endet."""
        if self.zustand is not Zustand.BEENDET:
            self.beenden()
        abschluss = Abschluss()
        for teil in self.teile:
            fertig = getattr(teil, "abschliessen_async", None)
            if fertig is None:
                continue
            # Auch ein Teil, der im Countdown nie startete, gibt frei, was er hält (GPS)
            try:
                ergebnis = await fertig(self.stoppt_am_ende(teil.art))
            except Exception as fehler:  # ein Teil, der scheitert, nimmt die anderen nicht mit
                abschluss.fehler.append(f"{teil.art}: {fehler}")
                continue
            if id(teil) in self._gestartet:
                abschluss.teile[teil.art] = ergebnis
        hrv = self.hrv
        if hrv is not None and self.stoppt_am_ende("hrv"):
            try:
                asynchron = getattr(hrv, "aufnahme_speichern_async", None)
                # Ohne laufenden Loop (die Aufgabe wird beim Beenden der App nur noch
                # aufgeräumt) gibt es keinen Thread — dann speichert der synchrone Weg
                if asynchron is not None and _loop_laeuft():
                    abschluss.hrv = await asynchron()
                else:
                    abschluss.hrv = hrv.abschliessen()
            except Exception as fehler:  # Speicher voll: Training und Übung trotzdem eintragen
                abschluss.fehler.append(
                    f"Aufnahme nicht gespeichert ({fehler}) — sie läuft weiter; in der "
                    "Messansicht noch einmal „Stopp & speichern“."
                )
        return abschluss


__all__ = [
    "SCHLAF_AB_S",
    "Abschluss",
    "Einheitslauf",
    "HrvBaustein",
    "TimerBaustein",
    "UebungBaustein",
    "UebungKontext",
    "kontext_daten",
    "uhr_angaben",
]

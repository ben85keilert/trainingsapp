"""Welcher Timer für eine Übung gilt — an der Übung, am Plan, an der Planübung.

Ben, 17.10.2026: Ein Timer hängt an der Katalogübung — mehrere Profile, jedes ein
Einzeltimer oder eine Folge (Vorbereitung, Training, Cooldown) — oder an der
Planübung, dazu am Plan als „Timer für alle Übungen“. **Vorrang:** Wahl der
Planübung > Timer des Plans > erstes Profil der Übung > keiner.

- `profile_der_uebung` — die Profile der Übung. Hat sie keine, aber eine Timer-Regel
  im ``limit_spec`` (Paket „Standard“: Atemübungen 5 min), gilt die als Einzeltimer.
- `TimerWahl` — was die Planübung festhält (Migration 020): ein Profil der Übung (ID)
  oder eine eigene Kopie, das gemerkte Zeitfeld, ob die Zeit eingetragen wird.
- `timer_fuer` — der Timer, der gilt; `profile_zur_wahl` — die Chips im Timer.
- `uhr_an`, `zaehlt_als` — die Uhr in der Übung (Ben, 18.10.2026, `docs/plan_stoppuhr.md`):
  an oder aus (Planübung > Übung), und wohin ihre Zeit kommt — bietet die Übung Haltezeit an,
  nach Wahl Haltezeit oder Zeit, sonst immer Zeit, auch ohne den Parameter Zeit.
- `zeitfeld_der_uebung`, `zeit_zusammenlegen` — „Zeit“ ist das Zeitfeld, das die Übung schon
  hat, auch unter anderem Schlüssel (Vorlage „Zeit als Benchmark“: ``seconds``); erst ohne
  eins kommt ``duration`` dazu (Ben, 27.10.2026: Stoppuhrzeit und Parameterzeit sind eine Zeile).

Rein: Die Profile liegen als JSON an Übung, Plan und Planübung (``core.models``);
hier werden sie gelesen und gewählt.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from .einheit import AUSFUEHRUNG_SCHLUESSEL
from .models import Exercise, Plan, PlanItem
from .parameter import kontextfelder
from .result_spec import FieldSpec, FieldType, ResultSpec, basis_key, vorrat_feld, wert_text
from .takt import Takt, takt_waehlen
from .timer import MAX_ABSCHNITT_S, STOPPUHR, Abschnitt, TimerProfil, stoppuhr
from .timer_eintrag import ZEITFELDER


def profile_der_uebung(uebung: Exercise) -> list[TimerProfil]:
    """Die Timer-Profile einer Übung — eigene, sonst aus einer Timer-Regel ein Einzeltimer.

    >>> regel = {"rules": [{"type": "timer", "seconds": 300}]}
    >>> u = Exercise(id="u1", name="4-7-8-Atmung", limit_spec=regel)
    >>> [(p.id, p.name, p.kurztext()) for p in profile_der_uebung(u)]
    [('u1-regel', '4-7-8-Atmung', '5:00 4-7-8-Atmung')]
    >>> profile_der_uebung(Exercise(name="Kniebeuge"))
    []

    IDs stehen in Routen (``…/bearbeiten/<Profil>``) — ein Schrägstrich wird ein Strich.
    """
    profile = [p for d in uebung.timer if (p := TimerProfil.aus_dict(d)) is not None]
    for p in profile:
        p.id = p.id.replace("/", "-")
    if profile:
        return profile
    sekunden = _regel_sekunden(uebung.limit_spec)
    if not sekunden:
        return []
    name = uebung.name or "Timer"
    return [TimerProfil(id=f"{uebung.id}-regel", name=name, abschnitte=[Abschnitt(name, sekunden)])]


def _regel_sekunden(limit_spec: Any) -> int:
    """Die Dauer der ersten Timer-Regel (`core.limits`) — 0 ohne brauchbare.

    >>> _regel_sekunden({"rules": [{"type": "counter"}, {"type": "timer", "seconds": "90"}]})
    90
    >>> _regel_sekunden({"rules": [{"type": "timer", "seconds": "x"}]}), _regel_sekunden(None)
    (0, 0)
    """
    regeln = limit_spec.get("rules") if isinstance(limit_spec, dict) else None
    for r in regeln if isinstance(regeln, list) else []:
        if not isinstance(r, dict) or r.get("type") != "timer":
            continue
        try:
            sekunden = int(float(r.get("seconds") or 0))
        except (TypeError, ValueError):
            continue
        if 0 < sekunden <= MAX_ABSCHNITT_S:
            return sekunden
    return 0


@dataclass
class TimerWahl:
    """Was eine Planübung über ihren Timer festhält (``PlanItem.timer``): ein anderer Timer
    und die Uhr — nur hier (P79). Ob und als was die Zeit zählt, legt seit 22.10.2026 die
    Übung fest (D2); alte Werte dazu (``zeitfeld``, ``zeit_eintragen``) werden überlesen.

    >>> w = TimerWahl(profil_id="p1", uhr=False)
    >>> TimerWahl.aus_dict(w.als_dict()) == w
    True
    >>> TimerWahl().als_dict(), TimerWahl.aus_dict("kaputt") == TimerWahl()
    ({}, True)
    >>> TimerWahl.aus_dict({"zeitfeld": "duration", "zeit_eintragen": False}).als_dict()
    {}
    """

    #: ein Profil der Übung — leer: wie der Plan, sonst das erste der Übung
    profil_id: str = ""
    #: im Plan geändert: eine eigene Kopie (geht vor ``profil_id``)
    eigen: TimerProfil | None = None
    #: Die Uhr in dieser Planübung — ``None``: wie die Übung (`uhr_an`)
    uhr: bool | None = None
    #: „Zeit der Uhr zählt“ in dieser Planübung (P104, 8.11.2026) — ``None``: wie die Übung
    #: (`zeit_zaehlt_fuer`); hebt D2 („nur für jetzt“) für die Planübung auf
    zaehlt: bool | None = None

    def als_dict(self) -> dict[str, Any]:
        """Nur, was von der Vorgabe abweicht — eine Planübung ohne Wahl bleibt ``{}``."""
        d: dict[str, Any] = {}
        if self.profil_id:
            d["profil"] = self.profil_id
        if self.eigen is not None:
            d["eigen"] = self.eigen.als_dict()
        if self.uhr is not None:
            d["uhr"] = self.uhr
        if self.zaehlt is not None:
            d["zaehlt"] = self.zaehlt
        return d

    @classmethod
    def aus_dict(cls, d: Any) -> TimerWahl:
        """Defensiv: Unbrauchbares gilt als „keine Wahl“."""
        if not isinstance(d, dict):
            return cls()
        return cls(
            profil_id=str(d.get("profil") or ""),
            eigen=TimerProfil.aus_dict(d.get("eigen")) if d.get("eigen") else None,
            uhr=d["uhr"] if isinstance(d.get("uhr"), bool) else None,
            zaehlt=d["zaehlt"] if isinstance(d.get("zaehlt"), bool) else None,
        )


def plan_timer(plan: Plan | None) -> TimerProfil | None:
    """„Timer für alle Übungen“ des Plans — ``None`` ohne."""
    if plan is None or not plan.timer:
        return None
    return TimerProfil.aus_dict(plan.timer)


def timer_fuer(
    uebung: Exercise, plan: Plan | None = None, item: PlanItem | None = None
) -> TimerProfil | None:
    """Der Timer, der gilt — Planübung > Plan > erstes Profil der Übung > keiner.

    >>> halten = TimerProfil(id="h", name="Halten", abschnitte=[Abschnitt("Halten", 60)])
    >>> folge = TimerProfil(id="f", name="Folge", abschnitte=[Abschnitt("Vorbereitung", 10)])
    >>> u = Exercise(name="Planke", timer=[halten.als_dict(), folge.als_dict()])
    >>> timer_fuer(u).name
    'Halten'
    >>> alle = TimerProfil(id="a", name="Für alle", abschnitte=[Abschnitt("Übung", 45)])
    >>> plan = Plan(timer=alle.als_dict())
    >>> timer_fuer(u, plan, PlanItem()).name
    'Für alle'
    >>> timer_fuer(u, plan, PlanItem(timer={"profil": "f"})).name
    'Folge'
    >>> timer_fuer(u, plan, PlanItem(timer={"profil": "weg"})).name  # gelöscht: weiter oben
    'Für alle'
    >>> timer_fuer(Exercise(name="Kniebeuge")) is None
    True
    """
    profile = profile_der_uebung(uebung)
    wahl = TimerWahl.aus_dict(item.timer) if item is not None else TimerWahl()
    if wahl.eigen is not None:
        return wahl.eigen
    if wahl.profil_id == STOPPUHR:  # an der Planübung die Stoppuhr gewählt
        return stoppuhr()
    if wahl.profil_id:
        gewaehlt = next((p for p in profile if p.id == wahl.profil_id), None)
        if gewaehlt is not None:
            return gewaehlt
    if (fuer_alle := plan_timer(plan)) is not None:
        return fuer_alle
    return profile[0] if profile else None


def profile_zur_wahl(
    uebung: Exercise,
    plan: Plan | None = None,
    item: PlanItem | None = None,
    *,
    mit_stoppuhr: bool = False,
) -> list[TimerProfil]:
    """Was der Timer einer Übung zur Wahl stellt: eine eigene Kopie der Planübung, die
    Profile der Übung und den Timer des Plans — jedes einmal; ``mit_stoppuhr``: vorne die
    Stoppuhr (die Uhr-Zeile in der Übung, Ben 18.10.2026)."""
    wahl = TimerWahl.aus_dict(item.timer) if item is not None else TimerWahl()
    vorne = [stoppuhr()] if mit_stoppuhr else []
    auswahl = [p for p in (*vorne, wahl.eigen, *profile_der_uebung(uebung), plan_timer(plan)) if p]
    eindeutig: list[TimerProfil] = []
    for p in auswahl:
        if all(p.id != q.id for q in eindeutig):
            eindeutig.append(p)
    return eindeutig


def zeit_zaehlt_fuer(uebung: Exercise, item: PlanItem | None = None) -> bool:
    """Zählt die Zeit der Uhr (Vorgabe, bevor die Zeile „für jetzt“ umschaltet)? Planübung
    (P104) > Übung.

    >>> zeit_zaehlt_fuer(Exercise()), zeit_zaehlt_fuer(Exercise(zeit_zaehlt=False))
    (True, False)
    >>> zeit_zaehlt_fuer(Exercise(zeit_zaehlt=False), PlanItem(timer={"zaehlt": True}))
    True
    """
    wahl = TimerWahl.aus_dict(item.timer) if item is not None else TimerWahl()
    return uebung.zeit_zaehlt if wahl.zaehlt is None else wahl.zaehlt


def uhr_an(uebung: Exercise, item: PlanItem | None = None) -> bool:
    """Stehen Stoppuhr und Timer in der Übung bereit? Planübung > Übung (Vorgabe: an).

    >>> uhr_an(Exercise()), uhr_an(Exercise(uhr=False))
    (True, False)
    >>> uhr_an(Exercise(uhr=False), PlanItem(timer={"uhr": True}))
    True
    """
    wahl = TimerWahl.aus_dict(item.timer) if item is not None else TimerWahl()
    return uebung.uhr if wahl.uhr is None else wahl.uhr


def zaehlt_als(felder: Sequence[str], uebung: Exercise) -> str:
    """Wohin die Zeit von Stoppuhr und Timer kommt (Ben, 18.10.2026): Bietet die Übung hier
    Haltezeit an, nach ihrer Wahl — Vorgabe Haltezeit; sonst **immer Zeit**, auch wenn der
    Parameter Zeit nicht aktiviert ist („Ist die Uhr ein, hat man automatisch Zeit mit
    dabei“). Die Planübung hat dazu seit 22.10.2026 nichts mehr (P79 D2).

    Seit 2.11.2026 (P106) ist „zählt als“ ein **Zeitfeld der Übung** — auch ``hold_2`` oder
    ``duration_2``; ohne Haltezeit zählt die Uhr als Zeit (``duration``, auch ohne Parameter).

    >>> zaehlt_als(["reps"], Exercise()), zaehlt_als(["hold"], Exercise())
    ('duration', 'hold')
    >>> zaehlt_als(["hold", "duration"], Exercise(zaehlt_als="duration"))
    'duration'
    >>> zaehlt_als(["hold", "hold_2"], Exercise(zaehlt_als="hold_2"))
    'hold_2'
    >>> zaehlt_als(["hold_2"], Exercise(zaehlt_als="hold_3"))
    'hold_2'
    """
    halten = [f for f in felder if basis_key(f) == "hold"]
    gewaehlt = uebung.zaehlt_als
    if (
        gewaehlt
        and basis_key(gewaehlt) in ZEITFELDER
        and (gewaehlt in felder or gewaehlt == "duration")
    ):
        return gewaehlt
    if not halten:
        return "duration"
    return halten[0]


def takt_der_uebung(
    uebung: Exercise | None, item: PlanItem | None = None, plan: Plan | None = None
) -> Takt | None:
    """Der Takt, den die Übung vorgibt — in einer Planübung ihrer, wenn sie einen eigenen hat
    (``PlanItem.takt``, A6: die Planübung folgt der Übung, P79; ein leerer Takt heißt dort
    ausdrücklich keiner), sonst der des Plans („Takt für alle“, P105, 8.11.2026), sonst der der
    Übung. Das ist die Stufe „Übung“ in `takt_fuer` und `TimerLauf.takt_uebung`.

    >>> from trainingsapp.core.takt import VORLAGEN as V
    >>> takt_der_uebung(Exercise(), PlanItem(), Plan(takt=V["metronom_1"])).name
    'Metronom 1 s'
    >>> takt_der_uebung(Exercise(takt=V["box_4"]), PlanItem(), Plan(takt=V["metronom_1"])).name
    'Metronom 1 s'

    >>> from trainingsapp.core.takt import AUS, VORLAGEN
    >>> u = Exercise(name="Atmen", takt=VORLAGEN["atmung_4_6"])
    >>> takt_der_uebung(u).name, takt_der_uebung(u, PlanItem()).name
    ('Atmung 4-6', 'Atmung 4-6')
    >>> takt_der_uebung(u, PlanItem(takt=VORLAGEN["box_4"])).name
    'Box 4-4-4-4'
    >>> takt_der_uebung(u, PlanItem(takt=AUS)) is None, takt_der_uebung(None) is None
    (True, True)
    """
    if uebung is None:
        return None
    if item is not None and item.takt is not None:
        return None if item.takt.leer else item.takt
    if plan is not None and plan.takt is not None and not plan.takt.leer:
        return plan.takt
    return uebung.takt


def takt_fuer(
    uebung: Exercise | None,
    abschnitt: Abschnitt | None = None,
    wahl: Takt | None = None,
    item: PlanItem | None = None,
    plan: Plan | None = None,
) -> Takt | None:
    """Welcher Takt gilt (`docs/plan_taktgeber.md` §2): Uhr für jetzt (``wahl``; `takt.AUS` =
    keiner) > Abschnitt des Timers > Planübung (``item``, A6) > Plan (P105) > Übung > keiner.
    **Nur für die Stoppuhr und Timer mit einem Abschnitt** — bei mehreren gilt je Abschnitt
    allein sein Takt (`core.takt.takt_im_abschnitt`; Übersicht mit der Uhr: `takt_stand`).

    >>> from trainingsapp.core.takt import AUS, VORLAGEN
    >>> u = Exercise(name="Atmen", takt=VORLAGEN["atmung_4_6"])
    >>> takt_fuer(u).name, takt_fuer(Exercise()) is None
    ('Atmung 4-6', True)
    >>> takt_fuer(u, Abschnitt("Box", 60, takt=VORLAGEN["box_4"])).name
    'Box 4-4-4-4'
    >>> takt_fuer(u, None, VORLAGEN["metronom_1"]).name, takt_fuer(u, None, AUS)
    ('Metronom 1 s', None)
    >>> im_plan = PlanItem(takt=VORLAGEN["metronom_1"])
    >>> takt_fuer(u, item=im_plan).name, takt_fuer(u, item=PlanItem(takt=AUS))
    ('Metronom 1 s', None)
    >>> takt_fuer(u, Abschnitt("Box", 60, takt=VORLAGEN["box_4"]), item=im_plan).name
    'Box 4-4-4-4'
    """
    return takt_waehlen(
        wahl, abschnitt.takt if abschnitt is not None else None, takt_der_uebung(uebung, item, plan)
    )


#: Woher der Takt eines Laufs kommt (`TaktStand.quelle`, `takt_quelle`) → Wort für die Anzeige
QUELLE_JETZT = "jetzt"
QUELLE_TIMER = "timer"
QUELLE_PLANUEBUNG = "planuebung"
QUELLE_PLAN = "plan"
QUELLE_UEBUNG = "uebung"
QUELLE_KURS = "kurs"
QUELLEN: dict[str, str] = {
    QUELLE_JETZT: "für jetzt",
    QUELLE_TIMER: "aus dem Timer",
    QUELLE_PLANUEBUNG: "in diesem Plan",
    QUELLE_PLAN: "für alle im Plan",
    QUELLE_UEBUNG: "der Übung",
    QUELLE_KURS: "aus dem Kurs",
}


def takt_quelle(
    uebung: Exercise | None, item: PlanItem | None = None, plan: Plan | None = None
) -> str:
    """Welche Stufe `takt_der_uebung` liefert — Planübung, Plan oder Übung; leer ohne Takt.

    >>> from trainingsapp.core.takt import AUS, VORLAGEN as V
    >>> u = Exercise(takt=V["atmung_4_6"])
    >>> takt_quelle(u), takt_quelle(u, PlanItem(takt=V["box_4"])), takt_quelle(Exercise())
    ('uebung', 'planuebung', '')
    >>> takt_quelle(u, PlanItem(), Plan(takt=V["metronom_1"])), takt_quelle(u, PlanItem(takt=AUS))
    ('plan', '')
    """
    if takt_der_uebung(uebung, item, plan) is None:
        return ""
    if item is not None and item.takt is not None:
        return QUELLE_PLANUEBUNG
    if plan is not None and plan.takt is not None and not plan.takt.leer:
        return QUELLE_PLAN
    return QUELLE_UEBUNG


@dataclass(frozen=True)
class TaktStand:
    """Welcher Takt mit einer Uhr läuft — für die Anzeige (Ben, 14.12.2026, P245: „Es muss
    ersichtlich sein, wie der Takt eingestellt ist“). Gerechnet in `takt_stand`."""

    #: Der Timer hat mehrere Abschnitte: Es gilt je Abschnitt nur sein eigener Takt (`zeilen`)
    je_abschnitt: bool = False
    #: je Abschnitt (Name, Takt oder ``None`` = still) — nur mit `je_abschnitt`
    zeilen: tuple[tuple[str, Takt | None], ...] = ()
    #: der eine Takt des Laufs — ohne `je_abschnitt`; ``None`` = keiner
    takt: Takt | None = None
    #: woher `takt` kommt (`QUELLEN`); leer ohne Takt
    quelle: str = ""

    @property
    def still(self) -> bool:
        """Es läuft nirgends ein Takt."""
        if self.je_abschnitt:
            return all(t is None for _, t in self.zeilen)
        return self.takt is None

    def kurz(self) -> str:
        """Eine Zeile für Uhr-Zeile und Listen.

        >>> from trainingsapp.core.takt import VORLAGEN as V
        >>> TaktStand(takt=V["atmung_4_6"], quelle=QUELLE_UEBUNG).kurz()
        'Takt: Atmung 4-6 · der Übung'
        >>> TaktStand().kurz(), TaktStand(je_abschnitt=True, zeilen=(("A", None),)).kurz()
        ('kein Takt', 'kein Takt · der Timer hat in keinem Abschnitt einen')
        >>> TaktStand(je_abschnitt=True,
        ...           zeilen=(("mit Takt", V["atmung_4_6"]), ("ohne Takt", None))).kurz()
        'Takt je Abschnitt · mit Takt: Atmung 4-6 · ohne Takt: —'
        """
        if self.je_abschnitt:
            if self.still:
                return "kein Takt · der Timer hat in keinem Abschnitt einen"
            teile = [
                f"{name or f'Abschnitt {n}'}: {t.anzeigename if t is not None else '—'}"
                for n, (name, t) in enumerate(self.zeilen, start=1)
            ]
            return "Takt je Abschnitt · " + " · ".join(teile)
        woher = QUELLEN.get(self.quelle, "")
        kopf = "kein Takt" if self.takt is None else f"Takt: {self.takt.anzeigename}"
        return kopf + (f" · {woher}" if woher else "")


def takt_stand(
    profil: TimerProfil | None,
    wahl: Takt | None = None,
    vorgabe: Takt | None = None,
    vorgabe_quelle: str = "",
) -> TaktStand:
    """Welcher Takt mit dieser Uhr läuft (`core.takt.takt_im_abschnitt`) — dieselbe Regel wie
    `TimerLauf.takt_aktuell`, als Übersicht vor dem Start und für die Anzeige.

    ``wahl``: die Wahl für jetzt (`AppState.uhr_takt`), ``vorgabe``: `takt_der_uebung` (oder
    der Takt eines Kurs-Laufs) mit ihrer Herkunft ``vorgabe_quelle`` (`takt_quelle`).

    >>> from trainingsapp.core.takt import AUS, VORLAGEN as V
    >>> a, m = V["atmung_4_6"], V["metronom_1"]
    >>> zwei = TimerProfil(abschnitte=[Abschnitt("mit", 180, takt=a), Abschnitt("ohne", 420)])
    >>> s = takt_stand(zwei, wahl=m, vorgabe=m, vorgabe_quelle=QUELLE_UEBUNG)
    >>> s.je_abschnitt, [(n, t.name if t else None) for n, t in s.zeilen]
    (True, [('mit', 'Atmung 4-6'), ('ohne', None)])
    >>> eins = TimerProfil(abschnitte=[Abschnitt("Atmen", 300)], runden=3)
    >>> s = takt_stand(eins, vorgabe=a, vorgabe_quelle=QUELLE_PLAN); s.takt.name, s.quelle
    ('Atmung 4-6', 'plan')
    >>> s = takt_stand(eins, wahl=m, vorgabe=a, vorgabe_quelle=QUELLE_PLAN); s.takt.name, s.quelle
    ('Metronom 1 s', 'jetzt')
    >>> takt_stand(eins, wahl=AUS, vorgabe=a).kurz(), takt_stand(None, vorgabe=a).takt.name
    ('kein Takt · für jetzt', 'Atmung 4-6')
    >>> mit = TimerProfil(abschnitte=[Abschnitt("Atmen", 300, takt=m)])
    >>> s = takt_stand(mit, vorgabe=a, vorgabe_quelle=QUELLE_UEBUNG); s.takt.name, s.quelle
    ('Metronom 1 s', 'timer')
    """
    abschnitte = profil.alle_abschnitte() if profil is not None else []
    if len(abschnitte) > 1:
        return TaktStand(
            je_abschnitt=True,
            zeilen=tuple(
                (a.name, a.takt if a.takt is not None and not a.takt.leer else None)
                for a in abschnitte
            ),
        )
    eigener = abschnitte[0].takt if abschnitte else None
    takt = takt_waehlen(wahl, eigener, vorgabe)
    if wahl is not None:
        return TaktStand(takt=takt, quelle=QUELLE_JETZT)
    if takt is None:
        return TaktStand()
    if eigener is not None and not eigener.leer:
        return TaktStand(takt=takt, quelle=QUELLE_TIMER)
    return TaktStand(takt=takt, quelle=vorgabe_quelle)


def zeitfeld_der_uebung(uebung: Exercise) -> str:
    """In welches Feld „Zeit“ der Uhr kommt: ``duration`` — oder, hat die Übung keins unter
    diesem Schlüssel, ihr erstes Feld vom Typ Zeit (Ben, 27.10.2026: „Luft anhalten“ aus der
    Vorlage „Zeit als Benchmark“ führt seine Zeit als ``seconds``; die Uhr darf daneben keine
    zweite Zeile aufmachen).

    >>> from trainingsapp.core.result_spec import SPEC_BENCHMARK_ZEIT, ResultSpec
    >>> zeitfeld_der_uebung(Exercise(result_spec=SPEC_BENCHMARK_ZEIT))
    'seconds'
    >>> zeitfeld_der_uebung(Exercise()), zeitfeld_der_uebung(Exercise(result_spec=ResultSpec(
    ...     fields=[vorrat_feld("hold"), vorrat_feld("duration")])))
    ('duration', 'duration')
    """
    felder = uebung.result_spec.fields
    if any(f.key == "duration" for f in felder):
        return "duration"
    return next((f.key for f in felder if f.type == FieldType.DURATION), "duration")


def zeit_zusammenlegen(uebung: Exercise, werte: Mapping[str, Any]) -> dict[str, Any]:
    """Die Werte der Uhr, wie sie in den Eintrag kommen: „Zeit“ (``duration``) landet im
    Zeitfeld der Übung (`zeitfeld_der_uebung`) — hat sie eins unter anderem Schlüssel, wird
    umgeschrieben, sonst bleibt alles, wie es ist.

    >>> from trainingsapp.core.result_spec import SPEC_BENCHMARK_ZEIT
    >>> zeit_zusammenlegen(Exercise(result_spec=SPEC_BENCHMARK_ZEIT), {"duration": 62})
    {'seconds': 62}
    >>> zeit_zusammenlegen(Exercise(), {"duration": 62, "weight": 5})
    {'duration': 62, 'weight': 5}
    """
    feld = zeitfeld_der_uebung(uebung)
    if feld == "duration" or "duration" not in werte:
        return dict(werte)
    return {(feld if k == "duration" else k): v for k, v in werte.items()}


def zeit_werte(uebung: Exercise, werte: Mapping[str, Any]) -> list[Any]:
    """Die Zahlen, die die Uhr eintrug — Haltezeiten je Satz oder die eine Zeit (für die
    Zeitleiste der Einheit, „Läufe heute“ liest sie zurück).

    >>> from trainingsapp.core.result_spec import SPEC_BENCHMARK_ZEIT
    >>> zeit_werte(Exercise(result_spec=SPEC_BENCHMARK_ZEIT), {"seconds": 62})
    [62]
    >>> zeit_werte(Exercise(), {"hold": [30, 30]}), zeit_werte(Exercise(), {"weight": 5})
    ([30, 30], [])
    """
    halten = next(
        (v for k, v in werte.items() if basis_key(k) == "hold" and isinstance(v, list) and v),
        None,
    )
    if halten:
        return list(halten)
    feld = zeitfeld_der_uebung(uebung)
    return [werte[feld]] if feld in werte else []


def mit_zeitfeldern(uebung: Exercise, werte: Mapping[str, Any]) -> Exercise:
    """Die Übung samt den Zeitfeldern, die ``werte`` füllt, ihre Eingabe aber nicht anbietet —
    so zeigt die Kopie im Eintrag die Zeit (die Uhr trägt sie auch ohne den Parameter ein).
    Das Feld wird auch Kennzahl, sonst fehlte die Timerzeit in der Kurve (Ben, 22.10.2026,
    P79 D5: „Timer zählt als getippt“).

    >>> u = mit_zeitfeldern(Exercise(name="Dehnen"), {"duration": 90})
    >>> [(f.key, f.label) for f in u.result_spec.fields]
    [('duration', 'Zeit')]
    >>> mit_zeitfeldern(u, {"duration": 30}) is u
    True
    >>> from trainingsapp.core.result_spec import ResultSpec
    >>> mit_reps = Exercise(result_spec=ResultSpec(fields=[vorrat_feld("reps")],
    ...                                            chart_metrics=["reps"]))
    >>> mit_zeitfeldern(mit_reps, {"duration": 30}).result_spec.chart_metrics
    ['reps', 'duration']
    """
    da = {f.key for f in uebung.result_spec.fields}
    neu = [
        FieldSpec.from_dict(f.to_dict())  # eine Kopie, nicht das Feld des Vorrats
        for k in werte
        if basis_key(k) in ZEITFELDER and k not in da and (f := vorrat_feld(k)) is not None
    ]
    if not neu:
        return uebung
    alt = uebung.result_spec
    kennzahlen = [*alt.chart_metrics, *(f.key for f in neu)] if alt.chart_metrics else []
    spec = replace(alt, fields=[*alt.fields, *neu], chart_metrics=kennzahlen)
    return replace(uebung, result_spec=spec)


def ausfuehrungsfelder(spec: ResultSpec) -> list[FieldSpec]:
    """Was eine Runde des Timers festlegen kann (Ben, 8.11.2026, `docs/plan_uhr_fokus.md` §3):
    die Ausprägungen, die man im Block vor dem Eintragen wählt (`core.parameter.kontextfelder`
    — Variante, Gewicht, Winkel, Seite), soweit die Zeitleiste sie trägt
    (`core.einheit.AUSFUEHRUNG_SCHLUESSEL`). ``spec``: die der Planübung, wenn es eine gibt.

    >>> from trainingsapp.core.varianten import Variante, mit_varianten
    >>> basis = ResultSpec(fields=[vorrat_feld(k) for k in ("hold", "weight", "weight_2")])
    >>> [f.key for f in ausfuehrungsfelder(mit_varianten(basis, [Variante("links")]))]
    ['variant', 'weight']
    """
    return [f for f in kontextfelder(spec) if f.key in AUSFUEHRUNG_SCHLUESSEL]


def ausfuehrung_text(aus: Mapping[str, Any], felder: Sequence[FieldSpec] = ()) -> str:
    """„Rechts · 10 kg“ — die Ausführung einer Runde, in der Folge der Felder; leer = wie im
    Block gewählt.

    >>> ausfuehrung_text({"weight": 10, "variant": "rechts"}, [vorrat_feld("weight")])
    'rechts · 10 kg'
    """
    nach_feld = {f.key: f for f in felder}
    reihe = sorted(
        aus, key=lambda k: (k != "variant", list(nach_feld).index(k) if k in nach_feld else 99)
    )
    teile = [
        wert_text(nach_feld[k], aus[k]) if k in nach_feld else str(aus[k])
        for k in reihe
        if aus.get(k) not in (None, "")
    ]
    return " · ".join(t for t in teile if t)


def ausfuehrungs_vorschau(profil: TimerProfil) -> list[tuple[dict[str, Any], int]]:
    """Was der Timer je Ausführung einträgt: die zählende Zeit je Ausführung, in der Folge
    ihres ersten Auftretens — leer, wenn keine Runde eine Ausführung hat (dann ein Eintrag wie
    bisher).

    >>> p = TimerProfil(abschnitte=[Abschnitt("L", 60, ausfuehrung={"side": "links"}),
    ...     Abschnitt("P", 15, zaehlt=False), Abschnitt("R", 120, ausfuehrung={"side": "rechts"})],
    ...     runden=2)
    >>> ausfuehrungs_vorschau(p)
    [({'side': 'links'}, 120), ({'side': 'rechts'}, 240)]
    """
    folge = [a for *_, a in profil.folge()]
    if not any(a.ausfuehrung for a in folge):
        return []
    summen: dict[tuple[tuple[str, Any], ...], int] = {}
    for a in folge:
        if a.zaehlt:
            schluessel = tuple(sorted(a.ausfuehrung.items()))
            summen[schluessel] = summen.get(schluessel, 0) + a.dauer_s
    return [(dict(k), v) for k, v in summen.items()]


#: Wo ein Timer liegt — für die Übersicht „Alle Timer“ (`docs/plan_uhr_fokus.md` §5)
VORLAGE, AN_UEBUNG, IN_PLANUEBUNG, IM_PLAN = "vorlage", "uebung", "planuebung", "plan"


@dataclass(frozen=True)
class TimerOrt:
    """Ein Timer und sein Ort: Vorlage, an einer Übung, nur in einer Planübung (eigene Kopie)
    oder „für alle Übungen“ eines Plans — mit den Plänen, in denen er tatsächlich gilt."""

    art: str
    profil: TimerProfil
    uebung_id: str = ""
    uebung_name: str = ""
    plan_id: str = ""
    plan_name: str = ""
    item_id: str = ""
    #: die Pläne, in denen er gilt (`timer_fuer` ergibt ihn) — Namen, ohne Doppelte
    benutzt: tuple[str, ...] = ()
    #: Bibliothek: wo er zugeordnet ist (`stellen`)
    stellen: tuple[Stelle, ...] = ()


def alle_timer(
    vorlagen: Sequence[TimerProfil], uebungen: Sequence[Exercise], plaene: Sequence[Plan]
) -> list[TimerOrt]:
    """Alle Timer an einem Ort (Ben, 8.11.2026: „Letztendlich entwickelt man sich eine Handvoll
    Timer, das muss leicht editierbar sein“): die Vorlagen, die Timer der Übungen (ohne die aus
    einer Timer-Regel — die stehen nicht in der Übung), die eigenen Kopien der Planübungen und
    die Timer „für alle Übungen“. ``benutzt``: wo `timer_fuer` ihn ergibt.

    >>> h = TimerProfil(id="h", name="Halten", abschnitte=[Abschnitt("Halten", 30)])
    >>> u = Exercise(id="u", name="Planke", timer=[h.als_dict()])
    >>> plan = Plan(id="p", name="Rumpf", items=[PlanItem(id="i", exercise_id="u")])
    >>> eigen = TimerProfil(id="k", name="Kopie", abschnitte=[Abschnitt("H", 20)])
    >>> plan2 = Plan(id="q", name="Rücken", items=[PlanItem(id="j", exercise_id="u",
    ...     timer=TimerWahl("", eigen).als_dict())])
    >>> [(o.art, o.profil.name, o.benutzt) for o in alle_timer([], [u], [plan, plan2])]
    [('uebung', 'Halten', ('Rumpf',)), ('planuebung', 'Kopie', ('Rücken',))]
    """
    nach_id = {u.id: u for u in uebungen}
    out: list[TimerOrt] = [
        TimerOrt(VORLAGE, v, stellen=tuple(stellen(v.id, uebungen, plaene))) for v in vorlagen
    ]
    for u in uebungen:
        for p in profile_der_uebung(u):
            # aus einer Timer-Regel — nicht in der Übung gespeichert; zugeordnet — steht
            # schon in der Bibliothek
            if not u.timer or p.bibliothek:
                continue
            benutzt = tuple(
                dict.fromkeys(
                    plan.name
                    for plan in plaene
                    for item in plan.items
                    if item.exercise_id == u.id
                    and (wirksam := timer_fuer(u, plan, item)) is not None
                    and wirksam.id == p.id
                )
            )
            out.append(TimerOrt(AN_UEBUNG, p, u.id, u.name, benutzt=benutzt))
    for plan in plaene:
        for item in plan.items:
            eigen = TimerWahl.aus_dict(item.timer).eigen
            if eigen is None or eigen.bibliothek:
                continue
            zu = nach_id.get(item.exercise_id)
            out.append(
                TimerOrt(
                    IN_PLANUEBUNG,
                    eigen,
                    item.exercise_id,
                    zu.name if zu is not None else "",
                    plan.id,
                    plan.name,
                    item.id,
                    (plan.name,),
                )
            )
        if (fuer_alle := plan_timer(plan)) is not None and not fuer_alle.bibliothek:
            out.append(
                TimerOrt(
                    IM_PLAN, fuer_alle, plan_id=plan.id, plan_name=plan.name, benutzt=(plan.name,)
                )
            )
    return out


@dataclass(frozen=True)
class Stelle:
    """Eine Stelle, an der ein Timer der Bibliothek gilt (`stellen`)."""

    #: `AN_UEBUNG`, `IM_PLAN` („für alle Übungen“) oder `IN_PLANUEBUNG`
    art: str
    #: so steht sie in Listen: „Planke“, „Plan „Morgens“ (für alle Übungen)“
    name: str
    uebung_id: str = ""
    plan_id: str = ""
    item_id: str = ""


def stellen(timer_id: str, uebungen: Sequence[Exercise], plaene: Sequence[Plan]) -> list[Stelle]:
    """Wo ein Timer der Bibliothek **zugeordnet** ist (Ben, 10.11.2026,
    `docs/plan_timer_zuordnen.md` §4): an Übungen, an Plänen „für alle Übungen“ und an
    einzelnen Planübungen. Gerechnet aus den Verweisen — es gibt keine Zuordnungstabelle.

    >>> h = TimerProfil(id="h", name="Halten", abschnitte=[Abschnitt("H", 30)], bibliothek="h")
    >>> u = Exercise(id="u", name="Planke", timer=[h.als_dict()])
    >>> v = Exercise(id="v", name="Brücke")
    >>> plan = Plan(id="p", name="Morgens", timer=h.als_dict(), items=[
    ...     PlanItem(id="i", exercise_id="v", timer=TimerWahl("", h).als_dict())])
    >>> for s in stellen("h", [u, v], [plan]):
    ...     print(s.art, s.name)
    uebung Planke
    plan Plan „Morgens“ (für alle Übungen)
    planuebung Brücke in „Morgens“
    >>> stellen("x", [u, v], [plan])
    []
    """
    if not timer_id:
        return []
    nach_id = {u.id: u for u in uebungen}
    out = [
        Stelle(AN_UEBUNG, u.name, uebung_id=u.id)
        for u in uebungen
        if any(isinstance(d, dict) and d.get("bibliothek") == timer_id for d in u.timer)
    ]
    for plan in plaene:
        if plan.timer and plan.timer.get("bibliothek") == timer_id:
            out.append(Stelle(IM_PLAN, f"Plan „{plan.name}“ (für alle Übungen)", plan_id=plan.id))
        for item in plan.items:
            eigen = TimerWahl.aus_dict(item.timer).eigen
            if eigen is not None and eigen.bibliothek == timer_id:
                zu = nach_id.get(item.exercise_id)
                name = zu.name if zu is not None else "Planübung"
                out.append(
                    Stelle(
                        IN_PLANUEBUNG,
                        f"{name} in „{plan.name}“",
                        uebung_id=item.exercise_id,
                        plan_id=plan.id,
                        item_id=item.id,
                    )
                )
    return out


def timer_im_plan(plan: Plan, ausser: str = "") -> list[tuple[PlanItem, TimerProfil]]:
    """Die Timer, die **andere Planübungen dieses Plans** für sich festhalten — eine eigene
    Kopie („nur hier“) oder ein zugeordneter Timer der Bibliothek —, jeder einmal, mit der
    Planübung, an der er zuerst steht (Ben, 17.11.2026: „Wenn man einen Timer setzt im Bereich
    ‚In Plan‘, wird dieser Timer den anderen Übungen im Timereditor des Plans nicht zur
    Verfügung gestellt“). Das Uhr-Blatt bietet sie unter „In Plan“ an; gewählt wird **zugeordnet,
    nicht kopiert** — eine eigene Kopie kommt dafür in die Bibliothek. Ohne die Planübung
    ``ausser`` und ohne Timer, die eine Ausführung tragen: Die gehört zur Übung (P174).

    >>> h = TimerProfil(id="h", name="Halten", abschnitte=[Abschnitt("H", 30)])
    >>> links = Abschnitt("L", 30, ausfuehrung={"variant": "l"})
    >>> s = TimerProfil(id="s", name="Seiten", abschnitte=[links])
    >>> plan = Plan(id="p", items=[
    ...     PlanItem(id="a", exercise_id="u", timer=TimerWahl("", h).als_dict()),
    ...     PlanItem(id="b", exercise_id="v"),
    ...     PlanItem(id="c", exercise_id="w", timer=TimerWahl("", h).als_dict()),
    ...     PlanItem(id="d", exercise_id="x", timer=TimerWahl("", s).als_dict())])
    >>> [(it.id, t.name) for it, t in timer_im_plan(plan, ausser="b")]
    [('a', 'Halten')]
    >>> [(it.id, t.name) for it, t in timer_im_plan(plan, ausser="a")]  # die eigene zählt nicht
    [('c', 'Halten')]
    """
    out: list[tuple[PlanItem, TimerProfil]] = []
    for item in plan.items:
        eigen = TimerWahl.aus_dict(item.timer).eigen
        if item.id == ausser or eigen is None or hat_ausfuehrung(eigen):
            continue
        if all(eigen.id != t.id for _, t in out):
            out.append((item, eigen))
    return out


def stellen_text(orte: Sequence[Stelle]) -> str:
    """„gilt in 3 Übungen, 1 Plan“ — leer: „nicht zugeordnet“.

    >>> a = [Stelle(AN_UEBUNG, "Planke"), Stelle(IM_PLAN, "x"), Stelle(IN_PLANUEBUNG, "y")]
    >>> stellen_text(a), stellen_text(a[:1]), stellen_text([])
    ('gilt in 1 Übung, 2 Plänen', 'gilt in 1 Übung', 'nicht zugeordnet')
    """
    u = sum(1 for s in orte if s.art == AN_UEBUNG)
    p = len({s.plan_id or s.name for s in orte if s.art != AN_UEBUNG})
    teile = []
    if u:
        teile.append("1 Übung" if u == 1 else f"{u} Übungen")
    if p:
        teile.append("1 Plan" if p == 1 else f"{p} Plänen")
    return "gilt in " + ", ".join(teile) if teile else "nicht zugeordnet"


def hat_ausfuehrung(profil: TimerProfil) -> bool:
    """Trägt ein Abschnitt eine Ausführung? Die gehört zur Übung — so ein Timer wird nicht
    gemeinsam (P174).

    >>> hat_ausfuehrung(TimerProfil(abschnitte=[Abschnitt("L", 30, ausfuehrung={"variant": "l"})]))
    True
    """
    return any(a.ausfuehrung for a in profil.alle_abschnitte())


def uebung_zuordnen(uebung: Exercise, profil: TimerProfil) -> bool:
    """Hängt einen Timer der Bibliothek (``profil.bibliothek`` gesetzt) an die Übung — hinter
    ihre Timer; hat sie keinen, ist er ihre Vorgabe. ``False``: war schon zugeordnet.

    >>> h = TimerProfil(id="h", name="Halten", abschnitte=[Abschnitt("H", 30)], bibliothek="h")
    >>> u = Exercise(name="Planke")
    >>> uebung_zuordnen(u, h), uebung_zuordnen(u, h), [d["bibliothek"] for d in u.timer]
    (True, False, ['h'])
    >>> uebung_loesen(u, "h"), u.timer
    (True, [])
    """
    if any(
        isinstance(d, dict) and d.get("bibliothek") == profil.bibliothek for d in u_timer(uebung)
    ):
        return False
    uebung.timer = [*u_timer(uebung), profil.als_dict()]
    return True


def u_timer(uebung: Exercise) -> list[dict[str, Any]]:
    """Die gespeicherten Timer der Übung (nur Tabellen)."""
    return [d for d in uebung.timer if isinstance(d, dict)]


def uebung_loesen(uebung: Exercise, timer_id: str) -> bool:
    """Nimmt die Zuordnung zurück — ``False``: war nicht zugeordnet."""
    bleibt = [d for d in u_timer(uebung) if d.get("bibliothek") != timer_id]
    geaendert = len(bleibt) != len(u_timer(uebung))
    uebung.timer = bleibt
    return geaendert


def inhalt(profil: TimerProfil) -> str:
    """Der Inhalt eines Timers ohne ID und Vermerk — zwei Timer mit demselben `inhalt` sind
    gleich („Gleiche zusammenlegen …“, P173).

    >>> a = TimerProfil(id="a", name="Halten", abschnitte=[Abschnitt("H", 30)])
    >>> b = TimerProfil(id="b", name="Halten", abschnitte=[Abschnitt("H", 30)], bibliothek="b")
    >>> inhalt(a) == inhalt(b), inhalt(a) == inhalt(replace(a, runden=2))
    (True, False)
    """
    d = profil.als_dict()
    d.pop("id", None)
    d.pop("bibliothek", None)
    return json.dumps(d, sort_keys=True, ensure_ascii=False)


def gleiche(orte: Sequence[TimerOrt]) -> list[list[TimerOrt]]:
    """Gruppen inhaltsgleicher Timer aus der Bibliothek und von Übungen (ab zwei, ohne
    Ausführungen) — der Vorschlag für „Gleiche zusammenlegen …“. Ein Timer der Bibliothek steht
    in seiner Gruppe vorn.

    >>> h = TimerProfil(id="h", name="Halten", abschnitte=[Abschnitt("H", 30)])
    >>> k = replace(h, id="k")
    >>> orte = [TimerOrt(AN_UEBUNG, h, "u", "Planke"), TimerOrt(AN_UEBUNG, k, "v", "Brücke"),
    ...         TimerOrt(VORLAGE, replace(h, id="b", name="Anders"))]
    >>> [[o.uebung_name for o in g] for g in gleiche(orte)]
    [['Planke', 'Brücke']]
    """
    gruppen: dict[str, list[TimerOrt]] = {}
    for o in orte:
        if o.art not in (VORLAGE, AN_UEBUNG) or hat_ausfuehrung(o.profil) or o.profil.ist_stoppuhr:
            continue
        gruppen.setdefault(inhalt(o.profil), []).append(o)
    return [
        sorted(g, key=lambda o: o.art != VORLAGE)
        for g in gruppen.values()
        if len(g) > 1 and sum(1 for o in g if o.art == VORLAGE) <= 1
    ]


__all__ = [
    "AN_UEBUNG",
    "IM_PLAN",
    "IN_PLANUEBUNG",
    "QUELLEN",
    "QUELLE_JETZT",
    "QUELLE_KURS",
    "QUELLE_PLAN",
    "QUELLE_PLANUEBUNG",
    "QUELLE_TIMER",
    "QUELLE_UEBUNG",
    "VORLAGE",
    "Stelle",
    "TaktStand",
    "TimerOrt",
    "TimerWahl",
    "alle_timer",
    "ausfuehrung_text",
    "ausfuehrungs_vorschau",
    "ausfuehrungsfelder",
    "gleiche",
    "hat_ausfuehrung",
    "inhalt",
    "mit_zeitfeldern",
    "plan_timer",
    "profile_der_uebung",
    "profile_zur_wahl",
    "stellen",
    "stellen_text",
    "takt_der_uebung",
    "takt_fuer",
    "takt_quelle",
    "takt_stand",
    "timer_fuer",
    "timer_im_plan",
    "uebung_loesen",
    "uebung_zuordnen",
    "uhr_an",
    "zaehlt_als",
    "zeit_werte",
    "zeit_zaehlt_fuer",
    "zeit_zusammenlegen",
    "zeitfeld_der_uebung",
]

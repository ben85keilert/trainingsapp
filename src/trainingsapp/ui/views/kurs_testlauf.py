"""Der **Testlauf** eines Kurses — ein Test mit Vorgabe läuft mit der Uhr (Ben, 16.11.2026,
`docs/plan_kurs_ablauf.md` §3.3, Skizzen T1–T4), ein **gestalteter** Test auch ohne (Ben,
16.11.2026: „Der Test muss flexibel gestaltet werden können“, Skizzen F2–F4; `Block.laeuft`).
Route ``/kurse/<Kurs>/<Kapitel>/test/<Block>/<Übung>``, über Kurs und Kapitel gelegt: Zurück
führt ins Kapitel.

Eine Ansicht, drei Zustände:

- **bereit** (F2) — es läuft kein Testlauf: Vorgabe, Anleitung, der Hinweis des Kurses, die
  Ausführung (vorgegeben nur zum Lesen, frei zum Wählen), Timer und Takt, „Start“;
- **läuft** — **der Fokus-Bildschirm** wie beim Üben (Ben, 25.11.2026,
  `docs/plan_kurs_uebungen.md` §13; `components/fokus.Fokus`): fest oben Takt · Zeit ·
  Ebenen, der Balken der Abschnitte und die Steuerzeile (⏸ · der Knopf, der den Lauf beendet,
  `core.kurstest.knopf_text` · ✕); darunter die Vorgabe, „Vorher aufgehört …“, die Ebenen,
  die Karte „Eintragen“ (Sätze und Skala — sie stehen dann im Ergebnis) und die Sätze;
- **Ergebnis** (T3, F4) — was vorgegeben war, was die Uhr gemessen hat, was die Person
  dazusagt (die Runden des Takts stehen als Vorschlag in den Wiederholungen), die Ausführung;
  „Eintragen und zurück zum Kapitel“, „Nochmal“, „Verwerfen“.

Was gezeigt und gefragt wird, sagt `core/kurstest.py`; hier wird gezeichnet und der Lauf
geführt.

**Womit der Test läuft** (`core.kurstest.uhr_fuer`): mit der Stoppuhr — oder mit einem Timer
(dem eigenen des Tests, sonst „wie die Übung“ ihrem). Der Timer ist dann der Timer der
Einheit, wie beim Üben: Abschnitte, Klänge, Marken und Benachrichtigung kommen von dort. Nur
endet die Einheit nicht mit ihm (`Einheitslauf.ende_mit_timer` aus): Ist er durch, wartet das
Ergebnis — sonst trüge das Ende der Einheit die Zeit selbst ein, bevor Wiederholungen und
Skala gefragt sind. Beendet wird die Einheit von `eintragen` und `verwerfen`.

**Der Takt** (`core.kurstest.takt_fuer`) läuft am Timer der Einheit mit wie im Fokus der Übung
(Anzeige, Klang, Vibration, ``timer/takt``; in einer Aufnahme der Atemtakt). **Er führt nur:**
Ein Zähl-Teil mit Quelle „Takt“ tritt nie an (kein `uebung_lauf.takt_zaehlen_anbringen`), der
Lauf endet nie mit ihm; seine Runden rechnet `core.kurstest.takt_runden` aus der Uhr.

**Der Lauf ist ein echter Lauf der Übung** — Übung und Uhr als Einheit
(`ui.uebung_lauf.starten`), damit Benachrichtigung, Wachhalten und die Marken einer laufenden
HRV-Aufnahme stimmen:

- **Gestartet** wird nur in einem Handler (`starten`: „Test starten“ im Kapitel, „Start“
  hier) — nie beim Aufbau der Ansicht, die bei jedem Routen-Aufbau neu entsteht. Was läuft,
  hält `AppState.kurs_test` (`Kurstestlauf`). Ein gestalteter Test zeigt vor dem Start, wie
  er läuft: „Test starten“ im Kapitel öffnet ihn **bereit**, gestartet wird mit „Start“
  (`starter`).
- **Angehalten** (`anhalten`: der große Knopf, „Vorher aufgehört …“, von selbst) hält die
  Stoppuhr an — die Zeit steht fest, in der Zeitleiste und in der Aufnahme „…: Pause“ an
  dieser Stelle. Die Einheit läuft weiter, bis eingetragen oder verworfen ist: „…: Ende“ der
  Übung steht darum erst dort, nicht beim Tipp, der die Uhr anhält.
- **Zurück** (die Systemtaste) beendet nichts — wie überall wechselt nur die Ansicht. Die
  Testkarte im Kapitel führt mit „Zum Test“ wieder her (`laeuft_fuer`).
- **Eingetragen** (`eintragen`) wird ein **eigener, abgeschlossener Eintrag**
  (`core.kurstest.eintrag`, `SessionRepo.eintrag_anlegen` mit Anfang und Ende) — nicht über
  den offenen Eintrag der Uhr: Dort gingen nur Wiederholungen und Zeit mit, und frühere Sätze
  des Tages stünden im selben Eintrag. Danach steht ``person/eintrag`` mit ``teil`` „uhr“
  (zählte jemand mit, auch „zaehlen“) in der Zeitleiste, dann endet die Uhr als fertig: Das
  Ende der Einheit (`ui.uebung_lauf.nach_dem_ende`) trägt so nichts ein zweites Mal ein, und
  „Läufe heute“ zeigt den Lauf als eingetragen.
- **Verworfen** (`verwerfen`: ✕, „Verwerfen“, „Nochmal“) bricht die Uhr ab — nichts wird
  eingetragen; der Lauf bleibt wie jeder abgebrochene unter „Läufe heute“.
- **Vorgabe Zeit:** dieselbe Stoppuhr; ein Wächter (`pruefen`, solange der Test läuft) hält
  sie bei n Sekunden an und spielt Countdown und Endsignal des Timers. Läuft der Test mit
  einem Timer, gilt eine Vorgabe „Zeit“ nicht — der Timer ist die Zeit
  (`core.kurstest.vorgabe_fuer`); derselbe Wächter sieht, wann er durch ist (seine Klänge
  spielt der Ticker des Timers selbst).
- **Ein Timer, der durchlief, lässt sich nicht mehr abbrechen** (`TimerLauf.abbrechen`):
  `verwerfen` vermerkt ihn darum selbst als abgebrochen, bevor die Einheit endet — sonst
  trüge ihr Ende seine Zeit doch ein.
- **Zählen:** Zählt bei dieser Übung schon der Sensor (die Uhr tritt seinem Zähllauf bei,
  `ui.uebung_lauf.starten`), steht statt „Du zählst selbst“ die Zahl da, und eine Menge als
  Vorgabe endet von selbst. Einen eigenen Weg, das Zählen zu starten, gibt es hier nicht. Ein
  Takt zählt im Test nie (oben).
- **Die Ausführung** (`core.kurstest.ausfuehrung_fuer`): Was die Person vor dem Start wählt,
  hält die Sitzung je Test und Übung (`_wahl`); mit dem Start steht sie am Lauf, in der
  Beteiligung der Übung und am Ende im Eintrag.

Die Skala ist Selbstauskunft: Die Ansicht nennt die Regel des Kurses und deutet keine Zahl
(`docs/recht/00_zweckbestimmung.md`).
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Any

import flet as ft

from trainingsapp.core import kurstest
from trainingsapp.core.einheit import AUSFUEHRUNG_SCHLUESSEL, Ereignis
from trainingsapp.core.kursbloecke import (
    AUSWAHL,
    BRAUCHT,
    BRAUCHT_BEWEGUNG,
    BRAUCHT_MESSUNG,
    HAND,
    MEDIUM,
    MENGE,
    SKALA,
    TEST,
    ZEIT,
    Block,
    Gegeben,
    Planwert,
    Vorgabe,
    anteil_vorgabe,
    antwort_name,
    folgen_im_ergebnis,
    gemacht_name,
    ist_vorgabe,
    planwert,
    wert_im_test,
    wert_schluessel,
    wert_wird_ziel,
)
from trainingsapp.core.kurse import Kapitel, Kurs
from trainingsapp.core.models import (
    BEGLEITUNG,
    BEI,
    NACHHER,
    Exercise,
    Media,
    PlanItem,
    SessionEntry,
    lokaler_tag,
)
from trainingsapp.core.result_spec import FieldSpec, vorrat_feld, wert_text
from trainingsapp.core.tagesbilanz import menge_text
from trainingsapp.core.takt import Takt
from trainingsapp.core.timer import (
    COUNTDOWN,
    ENDE,
    TimerProfil,
    TimerStand,
    dauer_text,
    signal,
    stoppuhr,
)
from trainingsapp.core.timer_eintrag import eingaben, gelaufene_zeiten
from trainingsapp.core.uebung_timer import QUELLE_KURS, TaktStand, takt_stand, zeit_werte
from trainingsapp.core.zaehlen import QUELLE_TAKT, quelle_name
from trainingsapp.devices.base import Verbindung
from trainingsapp.devices.einheit import Einheitslauf
from trainingsapp.ui import einheit as einheit_ui
from trainingsapp.ui import uebung_lauf
from trainingsapp.ui.components import material as material_ui
from trainingsapp.ui.components import zaehl_stand, zaehlen
from trainingsapp.ui.components.dialoge import meldung
from trainingsapp.ui.components.fokus import FOKUS_ANSICHT, Fokus, steuerzeile
from trainingsapp.ui.components.fokus import OBEN as FOKUS_OBEN
from trainingsapp.ui.components.fokus_eintragen import EintragenKarte, auspraegung_zeilen
from trainingsapp.ui.components.karte import hinweis, karte, titel
from trainingsapp.ui.components.kursblock import feld_von
from trainingsapp.ui.components.kursfrage import frage_karte
from trainingsapp.ui.components.layout import sicher
from trainingsapp.ui.components.medienkarte import medienkarte
from trainingsapp.ui.components.planwert import planwert_karte
from trainingsapp.ui.components.skala_linie import SkalaLinie, skala_feld
from trainingsapp.ui.components.uebungsbild import uebungsbild
from trainingsapp.ui.state import AppState
from trainingsapp.ui.timer_takt import TICK_S, ton_spielen

#: Das Routenstück zwischen Kapitel und Block
SEGMENT = "test"
#: Die Zustände eines Testlaufs — „bereit“ ist: es gibt keinen
LAEUFT = "laeuft"
ERGEBNIS = "ergebnis"
#: Unter diesem Namen frischt der Ticker die laufende Ansicht auf (`AppState.timer_beobachter`)
BEOBACHTER = "kurs_test"
#: Der Balken der Anstrengung hat die Stufen 1 bis hier
STUFEN = 10
#: Unter diesem Namen hält die Sitzung, was vor dem Start gewählt ist (`_wahl`)
_WAHL = "kurs_test_wahl"
#: … und was auf die Fragen **vor** dem Start geantwortet ist (`_antworten`)
_ANTWORTEN = "kurs_test_antworten"


@dataclass
class Kurstestlauf:
    """Der Testlauf, der gerade läuft oder auf sein Ergebnis wartet (`AppState.kurs_test`) —
    am Zustand gehalten, weil die Ansicht bei jedem Aufbau neu entsteht."""

    kurs_id: str
    kapitel_id: str
    block: Block
    uebung_id: str
    #: die Einheit aus Übung und Uhr — endet sie anderswo, gibt es den Testlauf nicht mehr
    einheit_id: str
    #: die Vorgabe, die in diesem Lauf gilt (`core.kurstest.vorgabe_fuer`) — ``None``: ein
    #: gestalteter Test ohne Vorgabe, oder sie war eine Zeit und der Lauf hat einen Timer
    vorgabe: Vorgabe | None
    felder: kurstest.Felder
    #: womit der Lauf läuft (`core.kurstest.uhr_fuer`): die Stoppuhr oder ein Timer
    profil: TimerProfil = field(default_factory=stoppuhr)
    #: der Takt, der mitläuft (`core.kurstest.takt_fuer`) — er führt nur, er zählt nicht
    takt: Takt | None = None
    #: die Ausführung (`core.kurstest.Ausfuehrung.werte`: vorgegeben und vor dem Start
    #: gewählt) und wie sie dasteht („auf Knien · beide · 10 kg“)
    ausfuehrung: dict[str, Any] = field(default_factory=dict)
    ausfuehrung_text: str = ""
    phase: str = LAEUFT
    #: ab dem Anhalten: wo die Uhr hielt (Achse der Einheit) — das Ende des Eintrags
    ende_t_s: float = 0.0
    #: ab dem Anhalten: was feststeht und was die Person dazusagt (`core.kurstest.am_ende`)
    sekunden: float = 0.0
    wdh: int | None = None
    skala: int | None = None
    #: die Vorgabe ist nicht erreicht — „Vorher aufgehört …“, oder der Timer war eher durch
    vorher: bool = False
    #: der Sensor zählte: Die Wiederholungen werden nicht gefragt
    gezaehlt: bool = False
    #: der Timer des Laufs lief durch
    durch: bool = False
    #: die Runden des Takts, wenn sie als Vorschlag in den Wiederholungen stehen
    #: (`core.kurstest.VOM_TAKT`) — ``None``: kein Vorschlag
    takt_runden: int | None = None
    #: der **Wert für den Plan**, wie er in der Karte des Ergebnisses gewählt ist (W3, Ben
    #: 17.11.2026) — ``None``: die Vorgabe des Kurses, nichts zu merken. „Eintragen“ rechnet
    #: ihn gegen den Wert, der dann gilt (`eintragen`)
    planwahl: Planwert | None = None
    #: die Antworten auf die Fragen am Lauf (Frage-ID → Antwort; Ben, 23.11.2026) — vor dem
    #: Start gegeben oder im Ergebnis. Gespeichert werden sie mit „Eintragen“ (`eintragen`)
    antworten: dict[str, Gegeben] = field(default_factory=dict)
    #: steht in ``planwahl`` ein Ziel, das eine Antwort vorgewählt hat: der Satz dazu
    ziel_grund: str = ""

    @property
    def timer(self) -> TimerProfil | None:
        """Der Timer, mit dem der Lauf läuft — ``None`` bei der Stoppuhr."""
        return None if self.profil.ist_stoppuhr else self.profil


def route_zum_test(kurs_id: str, kapitel_id: str, block_id: str, uebung_id: str) -> str:
    """Die Route des Testlaufs.

    >>> route_zum_test("k", "c", "b", "u")
    '/kurse/k/c/test/b/u'
    """
    return f"/kurse/{kurs_id}/{kapitel_id}/{SEGMENT}/{block_id}/{uebung_id}"


def aus_route(
    state: AppState, kurs: Kurs, kapitel: Kapitel, rest: Sequence[str]
) -> tuple[Block, Exercise] | None:
    """Block und Übung zu ``test/<Block>/<Übung>`` hinter dem Kapitel — ``None``, wenn es den
    Test nicht gibt, er kein Lauf ist (ohne Vorgabe und nicht gestaltet, `Block.laeuft`) oder
    die Übung nicht zu ihm gehört (die feste, bei einem Test „der gewählten“ eine aus seiner
    Auswahl)."""
    if len(rest) < 3 or rest[0] != SEGMENT:
        return None
    block = next(
        (b for b in kapitel.bloecke if b.id == rest[1] and b.art == TEST and b.laeuft), None
    )
    if block is None:
        return None
    if block.aus:
        auswahl = next(
            (b for k in kurs.kapitel for b in k.bloecke if b.id == block.aus and b.art == AUSWAHL),
            None,
        )
        erlaubt = list(auswahl.uebungen) if auswahl is not None else []
    else:
        erlaubt = [block.uebung]
    uebung = state.uebungen.laden(rest[2]) if rest[2] in erlaubt else None
    return (block, uebung) if uebung is not None else None


# ---------------------------------------------------------------------------
# Der Lauf
# ---------------------------------------------------------------------------


def laufender(state: Any) -> tuple[Kurstestlauf, Einheitslauf] | None:
    """Der Testlauf und seine Einheit — ``None``, wenn keiner läuft. Endete die Einheit
    anderswo (⏹ in der Laufleiste, „Fertig“ im Timer der Übung), ist der Testlauf vorbei."""
    stand = getattr(state, "kurs_test", None)
    if not isinstance(stand, Kurstestlauf):
        return None
    e = einheit_ui.laeuft(state)
    if e is None or e.id != stand.einheit_id or e.timer is None:
        state.kurs_test = None
        return None
    return stand, e


def laeuft_fuer(state: Any) -> tuple[str, str] | None:
    """Block und Übung des laufenden Testlaufs — für die Testkarte im Kapitel („Zum Test“)."""
    gefunden = laufender(state)
    return (gefunden[0].block.id, gefunden[0].uebung_id) if gefunden is not None else None


def _melden(page: Any, text: str) -> None:
    with contextlib.suppress(Exception):
        page.show_dialog(meldung(text))


def _gezaehlt(state: Any, stand: Kurstestlauf) -> tuple[int, str] | None:
    """Was der Sensor in diesem Lauf zählte und wer zählt („Sensor“) — ``None``: Niemand zählt
    Wiederholungen. Gezählt wird, was die Einheit am Ende eintrüge: alle Sätze des Zähl-Teils
    (`ZaehlBaustein.summe`). Ein Zähl-Teil mit Quelle „Takt“ ist keine Messung: Im Test führt
    der Takt nur, seine Runden sind ein Vorschlag (`core.kurstest.takt_runden`)."""
    z = zaehl_stand.zaehl_teil(state, stand.uebung_id)
    if z is None or not z.wdh or z.quelle == QUELLE_TAKT:
        return None
    return z.summe, quelle_name(z.quelle)


def _wahl(state: Any, block: Block, uebung: Exercise, aus: kurstest.Ausfuehrung) -> dict[str, Any]:
    """Was die Person vor dem Start in den freien Feldern der Ausführung gewählt hat — je Test
    und Übung, für die Sitzung (wie `ui.uebung_lauf.feld_jetzt`: keine Einstellung). Beim
    ersten Mal die Vorbelegung, der Standard der Übung; danach gilt nur noch die Wahl. Sie
    gehört zu den Feldern, die frei sind: Ändert der Kurs sie, beginnt die Wahl neu."""
    alle = getattr(state, _WAHL, None)
    if not isinstance(alle, dict):
        alle = {}
        with contextlib.suppress(Exception):
            setattr(state, _WAHL, alle)
    schluessel = (block.id, uebung.id, tuple(f.key for f in aus.frei))
    wahl: dict[str, Any] = alle.setdefault(schluessel, dict(aus.vorbelegt))
    return wahl


def _antworten(state: Any, block: Block, uebung: Exercise) -> dict[str, Gegeben]:
    """Was die Person auf die Fragen **vor** dem Start geantwortet hat — je Test und Übung,
    für die Sitzung (wie `_wahl`). Mit dem Start gehen sie an den Lauf, gespeichert werden
    sie erst mit seinem Eintrag."""
    alle = getattr(state, _ANTWORTEN, None)
    if not isinstance(alle, dict):
        alle = {}
        with contextlib.suppress(Exception):
            setattr(state, _ANTWORTEN, alle)
    antworten: dict[str, Gegeben] = alle.setdefault((block.id, uebung.id), {})
    return antworten


def sensor_fehlt(state: Any, block: Block) -> list[str]:
    """Die Sensoren, die der Lauf **braucht** und die nicht da sind (`Block.braucht`; Ben,
    23.11.2026: „Ein Sensor soll auch als notwendige Startbedingung gesetzt werden können“)
    — leer: Er kann starten. Geprüft wird nur, **dass** der Sensor verbunden ist; aus seinen
    Werten rechnet der Kurs nie (`docs/recht/00_zweckbestimmung.md`)."""
    fehlt: list[str] = []
    messlauf = getattr(state, "messlauf", None)
    if BRAUCHT_MESSUNG in block.braucht and not getattr(messlauf, "verbunden", False):
        fehlt.append(BRAUCHT[BRAUCHT_MESSUNG])
    if BRAUCHT_BEWEGUNG in block.braucht and not zaehl_stand.geraet_kann_zaehlen(messlauf):
        fehlt.append(BRAUCHT[BRAUCHT_BEWEGUNG])
    return fehlt


def sensor_hinweis(state: Any, block: Block) -> str:
    """Der Lauf braucht den Bewegungssensor, und **das verbundene Gerät bietet keinen** (Ben,
    25.11.2026: „Wenn das verbundene Gerät keinen Bewegungssensor bietet, soll eine
    Hinweismeldung das angeben“) — der Satz dazu, sonst ``""``. Ohne verbundenes Gerät sagt
    schon „Es fehlt noch …“, was zu tun ist."""
    messlauf = getattr(state, "messlauf", None)
    if BRAUCHT_BEWEGUNG not in block.braucht or zaehl_stand.geraet_kann_zaehlen(messlauf):
        return ""
    status = getattr(messlauf, "status", None)
    if status is None or status.verbindung != Verbindung.VERBUNDEN:
        return ""
    name = str(getattr(getattr(messlauf, "profil", None), "name", "") or "")
    geraet = f"Dein verbundenes Gerät ({name})" if name else "Dein verbundenes Gerät"
    return (
        f"{geraet} hat keinen Bewegungssensor — damit lässt sich dieser Lauf nicht starten. "
        "Verbinde unter „Messung“ ein Gerät, das Wiederholungen zählen kann."
    )


def material_item(block: Block, uebung: Exercise) -> PlanItem | None:
    """Die Medien am Lauf als die einer gedachten Planübung — so kommen sie zu denen der
    Übung dazu wie die einer Planübung (`core.material.material_von`). ``None`` ohne."""
    # Nur „dabei“ und „bei …“ (Ben, 27.11.2026: „Video danach auch erst nach der Übung
    # anbieten“) — vorher und nachher stehen an ihrer Stufe, nicht im Material des Laufs
    im_lauf = [m for m in block.medien if m.rolle == BEGLEITUNG or m.wann == BEI]
    if not im_lauf:
        return None
    return PlanItem(exercise_id=uebung.id, media=im_lauf)


def medien_an(block: Block, stelle: str) -> list[Media]:
    """Die Medien des Blocks an einer Stelle des Laufs: ``""`` = vorher (Erklärung),
    `NACHHER` = im Ergebnis. Begleitung („dabei“) und „bei …“ zeigt der Fokus im Lauf."""
    return [
        m
        for m in block.medien
        if m.wann == stelle and m.rolle != BEGLEITUNG and (stelle or m.wann != BEI)
    ]


def starten(
    page: Any, state: Any, kurs: Kurs, kapitel: Kapitel, block: Block, uebung: Exercise
) -> Kurstestlauf | None:
    """Den Testlauf starten — nur aus einem Handler. Läuft dieser Test schon (oder wartet er
    auf sein Ergebnis), bleibt es bei ihm. ``None``: Der Test ist kein Lauf (`Block.laeuft`),
    oder es läuft etwas anderes — die Meldung steht unten (wie im Timer der Übung).

    Womit er läuft, welcher Takt mitläuft und welche Vorgabe gilt, sagt `core/kurstest.py`
    (`uhr_fuer`, `takt_fuer`, `vorgabe_fuer`); die Ausführung ist die vorgegebene und, was vor
    dem Start gewählt wurde (`_wahl`)."""
    gefunden = laufender(state)
    if gefunden is not None and (gefunden[0].block.id, gefunden[0].uebung_id) == (
        block.id,
        uebung.id,
    ):
        return gefunden[0]
    if not block.laeuft:
        return None
    if fehlt := sensor_fehlt(state, block):
        hinweis_text = sensor_hinweis(state, block)
        _melden(page, hinweis_text or f"Dafür brauchst du: {', '.join(fehlt)}.")
        return None
    profil = kurstest.uhr_fuer(block, uebung)
    v = kurstest.vorgabe_fuer(block, profil)
    aus = kurstest.ausfuehrung_fuer(block, uebung)
    wahl = _wahl(state, block, uebung, aus)
    wie = aus.werte(wahl)
    f = kurstest.felder(block, uebung)
    # Die Zeit zählt immer (sie ist Vorgabe oder Messwert), in das Feld, das der Eintrag nimmt
    kontext = uebung_lauf.kontext_fuer(uebung, zeit_eintragen=True, feld=f.zeit, auspraegung=wie)
    try:
        e = uebung_lauf.starten(page, state, kontext, profil)
    except RuntimeError as fehler:
        _melden(page, str(fehler))
        return None
    stand = Kurstestlauf(
        kurs.id,
        kapitel.id,
        block,
        uebung.id,
        e.id,
        v,
        f,
        profil=profil,
        takt=kurstest.takt_fuer(block, uebung),
        ausfuehrung=wie,
        ausfuehrung_text=aus.text(wahl),
        # die Antworten von vor dem Start gehen mit in den Lauf
        antworten=dict(_antworten(state, block, uebung)),
    )
    if e.timer is not None:
        # Der Takt des Tests auf der Stufe „Übung“ (ein Abschnitt des Timers mit eigenem
        # Takt behält ihn) — nur er, nicht der Takt „für jetzt“ der Sitzung. Er führt, er
        # zählt nicht: kein `uebung_lauf.takt_zaehlen_anbringen`
        e.timer.lauf.takt_uebung = stand.takt
    if stand.timer is not None:
        # Ist der Timer durch, wartet das Ergebnis — die Einheit endet erst mit „Eintragen“
        # oder „Verwerfen“ (sonst trüge ihr Ende die Zeit selbst ein)
        e.ende_mit_timer = False
    state.kurs_test = stand
    state.uebung_laeufe[uebung.id] = e.id
    zaehlen.meldung_zeigen(page, state)  # ein Zählen einer anderen Übung endete
    # Von selbst endet eine Menge (mit Sensor), eine Zeit und ein Timer — eine Skala nie
    if stand.timer is not None or (v is not None and v.art in (MENGE, ZEIT)):
        with contextlib.suppress(Exception):
            page.run_task(_wachen, page, state, stand)
    return stand


def anhalten(page: Any, state: Any, *, vorher: bool = False) -> bool:
    """Der Lauf ist zu Ende gelaufen: Die Uhr hält, die Zeit steht fest, das Ergebnis wartet
    (`core.kurstest.am_ende`). ``vorher``: „Vorher aufgehört …“. Die Einheit läuft weiter, bis
    eingetragen (`eintragen`) oder verworfen (`verwerfen`) ist.

    Lief der Timer des Laufs durch, hält nichts mehr an — er steht auf seinem Ende; war er
    eher durch als die Vorgabe (Menge, Anstrengung), gilt sie als nicht erreicht. Lief ein
    Takt mit und zählte niemand, stehen seine Runden als Vorschlag in den Wiederholungen."""
    gefunden = laufender(state)
    if gefunden is None or gefunden[0].phase != LAEUFT:
        return False
    stand, e = gefunden
    assert e.timer is not None  # `laufender`
    lauf = e.timer.lauf
    v = stand.vorgabe
    durch = stand.timer is not None and lauf.fertig
    # so lange ist der Timer schon durch — der Wächter sieht es einen Augenblick später
    ueber_s = lauf.ueber_s() if durch else 0.0
    if lauf.laeuft:  # in der Laufleiste schon angehalten: dabei bleibt es
        einheit_ui.anhalten_oder_weiter(page, state)
    gelaufen_s = lauf.vergangen_s()
    gezaehlt = _gezaehlt(state, stand)
    zahl = gezaehlt[0] if gezaehlt is not None else None
    stand.durch = durch
    stand.vorher = kurstest.verfehlt(v, vorher=vorher, durch=durch, wdh=zahl, gelaufen_s=gelaufen_s)
    # der Tempo-Regler des Fokus gilt auch hier — die Runden folgen seinem Faktor
    tempo = float(getattr(lauf, "tempo_faktor", 1.0) or 1.0)
    runden = kurstest.takt_runden(stand.profil, stand.takt, gelaufen_s, tempo)
    stand.wdh, stand.sekunden, stand.skala = kurstest.am_ende(
        v,
        stand.felder,
        gelaufen_s=kurstest.gezaehlte_zeit(stand.profil, gelaufen_s),
        vorher=stand.vorher,
        gezaehlt=zahl,
        takt_runden=runden,
    )
    stand.gezaehlt = gezaehlt is not None
    woher = kurstest.woher_wdh(
        v, stand.felder, vorher=stand.vorher, gezaehlt=stand.gezaehlt, takt=runden > 0
    )
    stand.takt_runden = runden if woher == kurstest.VOM_TAKT else None
    # Was die Person im Lauf in der Karte „Eintragen“ getippt hat (wie im Fokus der Übung:
    # ``person/wdh``, ``person/skala``) — es steht im Ergebnis schon da, wo sonst gefragt
    # würde. Was der Sensor zählte oder die Vorgabe festlegt, geht vor
    zeiten = gelaufene_zeiten(e.ereignisse, min_s=0.0, jetzt_s=max(e.dauer_s(), 0.0))
    getippt = eingaben(e.ereignisse, zeiten)
    von_hand = sum(getippt.saetze(stand.felder.wdh)) if stand.felder.wdh else 0
    if von_hand > 0 and woher in (kurstest.GEFRAGT, kurstest.VOM_TAKT):
        stand.wdh, stand.takt_runden = von_hand, None
    skalen = getippt.skala.get(stand.felder.skala, {})
    if stand.skala is None and skalen:
        with contextlib.suppress(TypeError, ValueError):
            stand.skala = int(skalen[max(skalen)])
    stand.ende_t_s = max(e.dauer_s() - ueber_s, 0.0)
    stand.phase = ERGEBNIS
    e.takt()  # die Pause steht gleich in der Zeitleiste und in der Aufnahme
    einheit_ui.melden(state)
    return True


def wert_pflicht(state: Any, stand: Kurstestlauf) -> bool:
    """Braucht der Kurs den Wert dieses Laufs (ein Baustein oder der Kapitelplan nimmt sein
    Ziel daraus, `core.kursbloecke.wert_wird_ziel`)? Nur dann muss etwas eingetragen sein.
    Gibt es den Kurs nicht mehr: ja — wie bisher."""
    kurs = state.kurse.laden(stand.kurs_id)
    kapitel = kurs.kapitel_mit(stand.kapitel_id) if kurs is not None else None
    if kurs is None or kapitel is None:
        return True
    return wert_wird_ziel(
        stand.block, [b for k in kurs.kapitel for b in k.bloecke], bool(kapitel.plaene)
    )


def eintragen(page: Any, state: Any) -> SessionEntry | None:
    """„Eintragen“: ein eigener, abgeschlossener Eintrag bei der Übung — dann ``person/eintrag``
    in die Zeitleiste und die Uhr fertig (Moduldocstring). ``None``: Es wartet kein Ergebnis,
    oder dem Eintrag fehlt noch der Wert des Tests (`core.kurstest.fehlt`)."""
    gefunden = laufender(state)
    if gefunden is None or gefunden[0].phase != ERGEBNIS:
        return None
    stand, e = gefunden
    uebung = state.uebungen.laden(stand.uebung_id, mit_geloeschten=True)
    if uebung is None or e.zeitbasis is None or e.timer is None:
        return None
    wdh, sekunden, skala = stand.wdh, stand.sekunden, stand.skala
    # Ein Wert ist nur Pflicht, wo der Kurs ihn braucht (Ben, 27.11.2026: „Ein Test muss
    # keinen Eintrag haben müssen … Um Übungen einfach auszuprobieren und abzuhaken ist das
    # hinderlich“) — sonst trägt der Lauf ein, was da ist, und sei es nur der Haken
    pflicht = wert_pflicht(state, stand)
    if pflicht and kurstest.fehlt(stand.block, uebung, wdh=wdh, sekunden=sekunden, skala=skala):
        return None
    if stand.block.nur_machen and not pflicht:
        # „nichts messen, nur machen“: ein Eintrag ohne Werte — die Übung ist abgehakt
        mit = uebung
        werte: dict[str, Any] = {}
    else:
        mit, werte = kurstest.eintrag(
            stand.block,
            uebung,
            wdh=wdh,
            sekunden=sekunden,
            skala=skala,
            ausfuehrung=stand.ausfuehrung,
        )
    anker = e.zeitbasis.anker_utc
    sitzung = state.sitzungen.session_fuer(
        e.subject_id or state.profil.id, None, lokaler_tag(anker)
    )
    eintrag: SessionEntry = state.sitzungen.eintrag_anlegen(
        sitzung,
        mit,
        werte,
        started_at=anker,
        ended_at=anker + timedelta(seconds=stand.ende_t_s),
    )
    # Der Test hinterlässt seinen Wert als Variable des Kurses (Ben, 16.11.2026: „Testwert
    # wird als Variable gespeichert“) — ein späterer gewöhnlicher Eintrag ändert ihn nicht
    # mehr, „Nochmal“ überschreibt ihn (P214 a)
    wert = wert_im_test(eintrag.result, stand.block.feld)
    profil_id = e.subject_id or state.profil.id
    name = wert_schluessel(stand.block, uebung.id)
    if wert is not None and wert > 0:
        state.kurse.variable_setzen(stand.kurs_id, profil_id, name, wert, eintrag.id)
        # … und alles andere, was eingegeben wurde, je Feld (Ben, 23.11.2026, Migration 074)
        state.kurse.feldwerte_setzen(stand.kurs_id, profil_id, name, eintrag.result, eintrag.id)
        # Der Wert für den Plan, wie die Person ihn in der Karte gewählt hat (W3) — gegen den
        # Wert gerechnet, der jetzt eingetragen ist. Ohne Wahl gilt die Vorgabe des Kurses:
        # `variable_setzen` hat sie eben wiederhergestellt
        if (w := stand.planwahl) is not None:
            state.kurse.planwert_setzen(
                stand.kurs_id,
                profil_id,
                name,
                planwert(
                    w.wie,
                    wert,
                    anteil=w.anteil if w.anteil is not None else 1.0,
                    hand=w.wert if w.wie == HAND else None,
                ),
                test_wert=wert,
                eintrag_id=eintrag.id,
            )
    # Dass der Lauf gemacht ist, merkt der Kurs für sich — auch ohne Wert (nur auf dem Gerät)
    state.kurse.antwort_setzen(
        stand.kurs_id,
        profil_id,
        gemacht_name(name),
        wert=1.0,
        text="gemacht",
        eintrag_id=eintrag.id,
    )
    # Die Antworten auf die Fragen am Lauf: Selbstauskunft, nur auf dem Gerät — was an ihnen
    # hängt (``wenn`` an einem Block), zeigt das Kapitel
    for frage in stand.block.fragen:
        gegeben = stand.antworten.get(frage.id)
        if gegeben is not None:
            state.kurse.antwort_setzen(
                stand.kurs_id,
                profil_id,
                antwort_name(name, frage.id),
                wert=gegeben.wert,
                text=gegeben.text,
                eintrag_id=eintrag.id,
            )
    _antworten(state, stand.block, uebung).clear()
    # In die Zeitleiste, was eingetragen wurde — nichts kommt zweimal hinein (``teil``)
    jetzt_s = max(e.dauer_s(), 0.0)
    f = stand.felder
    e.nachtragen(
        Ereignis(
            jetzt_s,
            "person",
            "eintrag",
            uebung.name,
            {
                "eintrag": eintrag.id,
                "werte": zeit_werte(mit, werte),
                "teil": uebung_lauf.TEIL_UHR,
                "zeitfeld": f.zeit,
                # die Ausführung, soweit die Zeitleiste sie trägt — wie beim Üben
                # (`ui.uebung_lauf._eintragen`); „Läufe heute“ nennt sie dann beim Lauf
                **{k: w for k, w in stand.ausfuehrung.items() if k in AUSFUEHRUNG_SCHLUESSEL},
            },
        )
    )
    if e.teil("zaehlen") is not None:
        # Zählte jemand mit, trüge das Ende der Einheit seine Wiederholungen in den offenen
        # Eintrag — sie stehen schon in diesem
        e.nachtragen(
            Ereignis(
                jetzt_s,
                "person",
                "eintrag",
                uebung.name,
                {
                    "eintrag": eintrag.id,
                    "werte": [stand.wdh] if stand.wdh else [],
                    "feld": f.wdh or "",
                    "teil": uebung_lauf.TEIL_ZAEHLEN,
                },
            )
        )
    _einheit_beenden(e)  # die Einheit endet mit der Uhr — eingetragen ist schon
    state.kurs_test = None
    einheit_ui.melden(state)
    return eintrag


def _einheit_beenden(e: Einheitslauf, *, abgebrochen: bool = False) -> None:
    """Die Einheit des Testlaufs endet mit ihrer Uhr — fertig (eingetragen ist dann schon)
    oder ``abgebrochen`` (nichts wird eingetragen).

    Mit der Stoppuhr wie immer: „Fertig“ bzw. „Abbrechen“ an der Uhr, ihr Ende beendet die
    Einheit. Ein **Timer** des Tests beendet die Einheit sonst nicht (`starten`); hier gilt es
    wieder. Lief er schon durch, kommt von ihm kein Ende mehr: Dann endet die Einheit direkt
    — und beim Verwerfen gilt er als abgebrochen, obwohl `TimerLauf.abbrechen` einen fertigen
    Lauf stehen lässt (sonst trüge `ui.uebung_lauf.nach_dem_ende` seine Zeit ein)."""
    assert e.timer is not None  # `laufender`
    lauf = e.timer.lauf
    if abgebrochen:
        if not lauf.begonnen:
            lauf.fortsetzen()  # bei 0:00 angehalten gälte er als nie gestartet — und liefe weiter
        lauf.abbrechen()
        lauf.abgebrochen = True  # auch der Timer, der durchlief
    elif not lauf.fertig:
        lauf.fertig_machen()
    e.ende_mit_timer = True
    e.takt()  # das Ende der Uhr in die Zeitleiste — damit endet die Einheit
    if e.laeuft:  # der Timer war schon durch: Sein Ende steht längst da
        e.beenden()


def verwerfen(page: Any, state: Any) -> bool:
    """Den Testlauf abbrechen — ✕, „Verwerfen“, „Nochmal“: Die Uhr bricht ab, nichts wird
    eingetragen. ``False``: Es lief keiner."""
    gefunden = laufender(state)
    state.kurs_test = None
    if gefunden is None:
        return False
    _einheit_beenden(gefunden[1], abgebrochen=True)  # die Einheit endet mit der Uhr, abgebrochen
    einheit_ui.melden(state)
    return True


def pruefen(page: Any, state: Any) -> bool:
    """Endet der Lauf von selbst? Eine Zeit, sobald sie ab ist; eine Menge, sobald der Sensor
    sie gezählt hat; ein Timer, sobald er durch ist (`core.kurstest.erreicht`) — dann hält die
    Uhr an. Ein Takt beendet nichts. ``True``: eben angehalten."""
    gefunden = laufender(state)
    if gefunden is None or gefunden[0].phase != LAEUFT:
        return False
    stand, e = gefunden
    assert e.timer is not None  # `laufender`
    lauf = e.timer.lauf
    gezaehlt = _gezaehlt(state, stand)
    if not kurstest.erreicht(
        stand.vorgabe,
        wdh=gezaehlt[0] if gezaehlt is not None else None,
        gelaufen_s=lauf.vergangen_s(),
        durch=stand.timer is not None and lauf.fertig,
    ):
        return False
    return anhalten(page, state)


def _zeitstand(stand: Kurstestlauf, e: Einheitslauf) -> TimerStand | None:
    """Die Vorgabe Zeit, wie ein Einmal-Timer sie zeigte — für Countdown und Endsignal
    (`core.timer.signal`). ``None``: Die Vorgabe ist keine Zeit."""
    if stand.vorgabe is None or stand.vorgabe.art != ZEIT or e.timer is None:
        return None
    lauf = e.timer.lauf
    rest = max(stand.vorgabe.n - lauf.vergangen_s(), 0.0)
    return TimerStand(1, 0, "", stand.vorgabe.n, rest, rest, lauf.laeuft, rest <= 0)


async def _signal(state: Any, art: str) -> None:
    """Ton und Vibration wie beim Timer (`ui.timer_takt`): der Countdown 3-2-1, wenn
    eingestellt, und das Endsignal mit zweimal Vibrieren."""
    signale = state.timer_signale()
    if art == COUNTDOWN and not signale.countdown:
        return
    if signale.ton:
        await ton_spielen(state, art, signale)  # die Klänge heißen wie die Signale
    haptik = getattr(state, "haptik", None)
    if signale.vibration and haptik is not None and art != COUNTDOWN:
        with contextlib.suppress(Exception):
            await haptik.vibrate()
            await asyncio.sleep(0.35)
            await haptik.vibrate()


async def _wachen(page: Any, state: Any, stand: Kurstestlauf) -> None:
    """Solange dieser Testlauf läuft: Countdown der Vorgabe Zeit, und das Ende von selbst
    (`pruefen`) mit dem Endsignal — unabhängig davon, welche Ansicht offen ist. Ist ein Timer
    durch, hat sein Ticker das Ende schon gespielt (`ui.timer_takt`): kein zweites Signal."""
    alt: TimerStand | None = None
    while getattr(state, "kurs_test", None) is stand and stand.phase == LAEUFT:
        gefunden = laufender(state)
        if gefunden is None:
            return
        neu = _zeitstand(stand, gefunden[1])
        art = signal(alt, neu) if alt is not None and neu is not None else None
        alt = neu
        if pruefen(page, state):
            if not stand.durch:
                await _signal(state, ENDE)
            # nicht über ein Formular mit ungespeicherten Eingaben hinweg (N78)
            zeichnen = getattr(state, "neu_zeichnen_von_aussen", None) or state.neu_zeichnen
            with contextlib.suppress(Exception):
                zeichnen()
            return
        if art == COUNTDOWN:
            await _signal(state, COUNTDOWN)
        await asyncio.sleep(TICK_S)


def starter(
    page: Any, state: Any, kurs: Kurs, kapitel: Kapitel, block: Block, uebung: Exercise
) -> Callable[..., Awaitable[None]]:
    """Der Handler „Test starten“ / „Nochmal“ der Testkarte im Kapitel: starten, dann in den
    Testlauf. Ein **gestalteter** Test (`Block.gestaltet`) startet hier nicht: Er öffnet sich
    bereit — dort steht, wie er läuft (Hinweis, Timer, Takt), die Ausführung wird gewählt, und
    „Start“ startet die Uhr (Skizze F2). Läuft er schon, führt der Knopf zu ihm („Zum Test“)."""

    async def handler(_e: Any = None) -> None:
        laeuft = laeuft_fuer(state) == (block.id, uebung.id)
        if (laeuft or not block.gestaltet) and (
            starten(page, state, kurs, kapitel, block, uebung) is None
        ):
            return
        await page.push_route(route_zum_test(kurs.id, kapitel.id, block.id, uebung.id))

    return handler


# ---------------------------------------------------------------------------
# Die Ansicht
# ---------------------------------------------------------------------------

_GROSS = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=32),
    text_style=ft.TextStyle(size=18, weight=ft.FontWeight.W_700),
)
_MITTEL = ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=24))


def _seite(oben: Sequence[ft.Control], unten: Sequence[ft.Control]) -> ft.Control:
    """Der Inhalt rollt, die Knöpfe stehen fest am unteren Rand."""
    return sicher(
        ft.Column(
            expand=True,
            spacing=0,
            controls=[
                ft.Column(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        ft.Container(
                            padding=16,
                            content=ft.Column(
                                spacing=16,
                                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                                controls=list(oben),
                            ),
                        )
                    ],
                ),
                ft.Container(
                    padding=ft.Padding.only(left=16, right=16, top=8, bottom=16),
                    content=ft.Column(
                        spacing=10,
                        tight=True,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        controls=list(unten),
                    ),
                ),
            ],
        )
    )


def _kopf(
    v: Vorgabe | None,
    f: kurstest.Felder,
    timer: TimerProfil | None,
    *,
    ausfuehrung: str = "",
    gebraucht: bool = True,
    name: str = "",
) -> ft.Control:
    """„VORGABE“, die Vorgabe groß, darunter der Satz der Anleitung — ohne Vorgabe der Timer
    bzw. die Aufforderung (`core.kurstest.kopf`). ``ausfuehrung``: im Lauf steht statt der
    Anleitung, wie der Test gemacht wird („auf Knien · beide · 10 kg“, Skizze F3)."""
    klein, gross = kurstest.kopf(v, timer, f.skala_name)
    if klein.casefold() == "test":
        # Ohne Vorgabe und ohne Timer steht da, was gemacht wird — der Titel des Blocks bzw.
        # die Übung. Keine automatischen Sätze („Probier es aus“, „Die App misst …“): Was die
        # Person lesen soll, schreibt der Kurs (Ben, 27.11.2026: „doppelt gemoppelt“)
        klein, gross = ("Test" if gebraucht else "Übung"), (name or "Übung")
    return ft.Column(
        spacing=4,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            titel(klein),
            ft.Text(gross, size=24, weight=ft.FontWeight.W_700, data="test_vorgabe"),
            *(
                [ft.Text(ausfuehrung, size=15, weight=ft.FontWeight.W_600, data="test_ausfuehrung")]
                if ausfuehrung
                else []
            ),
        ],
    )


def _mit_symbol(symbol: Any, *zeilen: ft.Control) -> ft.Control:
    """Eine Karte mit Symbol links und Text daneben — Hinweis, Timer, Takt vor dem Start."""
    return karte(
        ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Icon(symbol, size=22, opacity=0.8),
                ft.Column(spacing=2, tight=True, expand=True, controls=list(zeilen)),
            ],
        ),
        padding=12,
    )


def _timer_karte(profil: TimerProfil, *, im_kopf: bool) -> ft.Control:
    """Vor dem Start: womit der Test läuft — der Timer, seine Zeit, seine Abschnitte.
    ``im_kopf``: Name und Zeit stehen schon groß darüber (ein Test ohne Vorgabe) — dann nur
    die Abschnitte."""
    return _mit_symbol(
        ft.Icons.TIMER_OUTLINED,
        ft.Text(
            "Abschnitte" if im_kopf else f"Timer: {kurstest.timer_text(profil)}",
            size=15,
            weight=ft.FontWeight.W_600,
            data="test_timer",
        ),
        ft.Text(profil.kurztext(), size=12, opacity=0.65, data="test_abschnitte"),
    )


def _takt_karte(stand: TaktStand) -> ft.Control:
    """Vor dem Start: Ein Takt läuft mit (Skizze F2) — er führt, gezählt wird damit nicht.
    Hat die Uhr mehrere Abschnitte, steht je Abschnitt, welcher Takt dort läuft oder dass er
    still ist (Ben, 14.12.2026, P245: Dort gilt nur der Takt des Abschnitts)."""
    if stand.je_abschnitt:
        zeilen: list[ft.Control] = [
            ft.Text(
                f"{name or 'Abschnitt'}: "
                + (kurstest.takt_text(t) if t is not None else "ohne Takt"),
                size=12,
                opacity=0.65,
                data="test_takt",
            )
            for name, t in stand.zeilen
        ]
        titel = "Takt je Abschnitt"
    else:
        assert stand.takt is not None
        zeilen = [ft.Text(kurstest.takt_text(stand.takt), size=12, opacity=0.65, data="test_takt")]
        titel = "Takt läuft mit"
    return _mit_symbol(
        ft.Icons.GRAPHIC_EQ,
        ft.Text(titel, size=15, weight=ft.FontWeight.W_600),
        *zeilen,
        ft.Text("Er führt nur — gezählt wird damit nicht.", size=12, opacity=0.65),
    )


def _fest_zeile(feld: FieldSpec, wert: Any) -> ft.Control:
    """Ein vorgegebenes Feld der Ausführung — nur zum Lesen, in der Form der wählbaren Zeilen
    (`components.fokus_eintragen.auspraegung_zeilen`)."""
    return ft.Row(
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Text(feld.label, size=13, width=96),
            ft.Text(
                wert_text(feld, wert) or str(wert),
                size=16,
                weight=ft.FontWeight.W_600,
                data=("test_fest", feld.key),
            ),
            ft.Text("vorgegeben", size=12, opacity=0.6),
        ],
    )


def _balken(m: kurstest.Marke) -> ft.Control:
    """Der Balken 1–10 der Anstrengung mit der Marke des Kurses (T2)."""

    def stufe(k: int) -> ft.Control:
        in_marke = m.von <= k <= m.bis
        farbe = (
            ft.Colors.PRIMARY
            if in_marke
            else ft.Colors.OUTLINE
            if k < m.von
            else ft.Colors.OUTLINE_VARIANT
        )
        return ft.Container(expand=1, height=18 if in_marke else 10, border_radius=3, bgcolor=farbe)

    return ft.Column(
        spacing=6,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Row(
                spacing=4,
                height=18,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[stufe(k) for k in range(1, STUFEN + 1)],
                data="test_balken",
            ),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("1 · leicht", size=12, opacity=0.65),
                    ft.Text(m.text, size=12, weight=ft.FontWeight.W_600),
                    ft.Text(str(STUFEN), size=12, opacity=0.65),
                ],
            ),
        ],
    )


def _skala_karte(v: Vorgabe | None, f: kurstest.Felder) -> ft.Control | None:
    m = kurstest.marke(v)
    if m is None:
        return None
    return karte(
        titel(f.skala_name),
        _balken(m),
        hinweis("Die Marke ist die Regel des Kurses. Wie es sich anfühlt, weißt nur du."),
        abstand=10,
    )


def kurs_test_view(
    page: Any, state: AppState, kurs: Kurs, kapitel: Kapitel, block: Block, uebung: Exercise
) -> ft.View:
    """Der Testlauf zu ``block`` bei ``uebung`` — bereit, läuft oder Ergebnis (Moduldocstring).
    Der Aufbau startet nichts."""
    route = route_zum_test(kurs.id, kapitel.id, block.id, uebung.id)
    zum_kapitel = f"/kurse/{kurs.id}/{kapitel.id}"
    f = kurstest.felder(block, uebung)
    gefunden = laufender(state)
    if gefunden is not None and (gefunden[0].block.id, gefunden[0].uebung_id) != (
        block.id,
        uebung.id,
    ):
        gefunden = None  # ein anderer Test läuft — dieser ist bereit, „Start“ sagt, warum nicht
    stand = gefunden[0] if gefunden is not None else None
    # Womit der Test läuft, welcher Takt mitläuft, welche Vorgabe gilt: im Lauf, was beim
    # Start galt — sonst, was jetzt gälte (`core/kurstest.py`)
    profil = stand.profil if stand is not None else kurstest.uhr_fuer(block, uebung)
    timer = None if profil.ist_stoppuhr else profil
    v = stand.vorgabe if stand is not None else kurstest.vorgabe_fuer(block, profil)
    takt = stand.takt if stand is not None else kurstest.takt_fuer(block, uebung)
    #: Welcher Takt mit dieser Uhr läuft — bei mehreren Abschnitten nur ihre eigenen (P245)
    takt_vorher = takt_stand(profil, None, takt, QUELLE_KURS)
    aus = kurstest.ausfuehrung_fuer(block, uebung)
    #: Wird aus dem Wert ein Ziel im Plan? Dann ist es ein Test — sonst „nur ausprobieren“
    #: (Ben, 23.11.2026, `docs/plan_kurs_uebungen.md` §10.1): derselbe Lauf, andere Worte
    gebraucht = wert_wird_ziel(
        block, [b for k in kurs.kapitel for b in k.bloecke], bool(kapitel.plaene)
    )

    #: Der Wert des Laufs, wenn er in diesem Durchlauf schon gemacht ist — sonst ``None``.
    #: Daran hängt, ob die Vorseite alles zeigt oder nur, was vor dem ersten Mal dran ist
    letzter: float | None = None
    with contextlib.suppress(Exception):
        erreicht = state.kurse.staende(state.profil.id, kurs.id).get(kapitel.id)
        if erreicht is not None:
            letzter = state.kurse.testwerte(kapitel, state.profil.id, erreicht.erreicht).get(
                wert_schluessel(block, uebung.id)
            )
    #: … oder er ist gemacht, ohne etwas einzutragen (`gemacht_name`)
    gemacht = letzter is not None
    with contextlib.suppress(Exception):
        gemacht = gemacht or gemacht_name(wert_schluessel(block, uebung.id)) in (
            state.kurse.antworten(kurs.id, state.profil.id)
        )
    #: was das Profil schon angesehen hat (nur auf dem Gerät)
    schon_gesehen: set[str] = material_ui.gesehen(state)

    def neu_zeichnen() -> None:
        with contextlib.suppress(Exception):
            state.neu_zeichnen()

    #: Material-Knopf und Ebenen-Menü des Fokus in der Titelleiste (P235) — `laeuft` füllt sie
    fokus_leiste: list[ft.Control] = []

    async def zurueck() -> None:
        await page.push_route(zum_kapitel)

    async def abbrechen(_e: Any = None) -> None:
        """✕ und „Verwerfen“: nichts wird eingetragen, zurück ins Kapitel."""
        verwerfen(page, state)
        await zurueck()

    def start(_e: Any = None) -> None:
        if starten(page, state, kurs, kapitel, block, uebung) is not None:
            neu_zeichnen()

    def nochmal(_e: Any = None) -> None:
        """Verwerfen und wieder bereit — gestartet wird mit dem nächsten Tipp."""
        verwerfen(page, state)
        neu_zeichnen()

    kreuz = ft.IconButton(
        ft.Icons.CLOSE,
        tooltip=("Test abbrechen" if gebraucht else "Abbrechen")
        if stand is None or stand.phase == LAEUFT
        else ("Test verwerfen" if gebraucht else "Verwerfen"),
        on_click=abbrechen,
        data="test_abbrechen",
    )

    # -- bereit ---------------------------------------------------------------------------------

    def ausfuehrung_karte() -> ft.Control:
        """„So machst du den Test“ (F2): das Vorgegebene zum Lesen, das Freie zum Wählen —
        Variante und Seite als Chips, Gewicht und Winkel mit −/+, wie im Fokus der Übung."""
        wahl = _wahl(state, block, uebung, aus)
        spalte = ft.Column(
            spacing=6, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH
        )

        def setzen(key: str, wert: Any) -> Callable[..., None]:
            def handler(_e: Any = None) -> None:
                if wert is None:
                    wahl.pop(key, None)  # noch einmal getippt: ohne
                else:
                    wahl[key] = wert
                spalte.controls = zeilen()
                with contextlib.suppress(Exception):
                    spalte.update()

            return handler

        def zeilen() -> list[ft.Control]:
            return [
                *(_fest_zeile(feld, wert) for feld, wert in aus.fest),
                *auspraegung_zeilen(aus.frei, wahl, {}, setzen),
            ]

        spalte.controls = zeilen()
        wie = "So machst du den Test" if gebraucht else "So machst du die Übung"
        return karte(titel(wie), spalte, abstand=8)

    def medien_karte(stelle: str, ueberschrift: str) -> list[ft.Control]:
        """Die Medien des Laufs an einer Stelle (vorher · nachher) als Medienkarten —
        nie von selbst beim Aufbau der Ansicht (Geister-Dialog)."""
        stuecke = medien_an(block, stelle)
        if not stuecke:
            return []
        return [karte(titel(ueberschrift), *(medium_mit_haken(m) for m in stuecke), abstand=12)]

    def medium_mit_haken(m: Media, darunter: str = "") -> ft.Control:
        """Die Medienkarte eines Stücks — sie merkt, dass es angesehen wurde
        (`components.material.gesehen_setzen`, nur auf dem Gerät), und sagt es beim nächsten
        Mal. ``darunter``: wann es im Lauf kommt („nach 10 Sekunden“)."""
        haken = ft.Text(
            "✓ gesehen" + (f" · {darunter}" if darunter else ""),
            size=12,
            opacity=0.7,
            data=("medium_gesehen", m.uri),
        )
        haken.visible = m.uri in schon_gesehen
        # an einem gemachten Lauf sagt die Karte, was noch aussteht (Ben, 27.11.2026) — nicht
        # bei dem, was „dabei“ mitläuft: Das wird nicht abgehakt
        aus = "noch nicht angesehen" if gemacht and m.rolle != BEGLEITUNG else ""
        offen_text = " · ".join(t for t in (darunter, aus) if t)
        wann = ft.Text(
            offen_text,
            size=12,
            opacity=0.7,
            color=ft.Colors.TERTIARY if aus else None,
            visible=bool(offen_text) and not haken.visible,
            data=("medium_offen", m.uri),
        )

        def geoeffnet() -> None:
            material_ui.gesehen_setzen(state, m.uri, True)
            schon_gesehen.add(m.uri)
            haken.visible, wann.visible = True, False
            for c in (haken, wann):
                with contextlib.suppress(Exception):
                    c.update()

        return ft.Column(
            spacing=4,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                medienkarte(page, state, m, einzug=64, beim_oeffnen=geoeffnet),
                wann,
                haken,
            ],
        )

    def uebung_karte() -> list[ft.Control]:
        """Die Übung in der Mitte (Ben, 27.11.2026): Symbol und Name — und, **wenn der Lauf
        schon einmal gemacht ist**, sein Ergebnis und darin, was beim ersten Mal erst im Lauf
        kam: die Medien „dabei“ und die zu einem Ereignis, mit ihrer Bedingung. Beim ersten
        Durcharbeiten kommen sie an ihrer Stufe und stehen hier noch nicht."""
        kopfzeile = ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                uebungsbild(
                    state, uebung.icon_key, uebung.image_path, groesse=36, medien=uebung.media
                ),
                ft.Column(
                    spacing=0,
                    tight=True,
                    expand=True,
                    controls=[
                        ft.Text(uebung.name, size=16, weight=ft.FontWeight.W_600),
                        *(
                            [
                                ft.Text(
                                    f"Zuletzt: {menge_text(feld_von(uebung, block.feld), letzter)}",
                                    size=13,
                                    opacity=0.75,
                                    data="test_zuletzt",
                                )
                            ]
                            if letzter is not None
                            else []
                        ),
                    ],
                ),
            ],
        )
        im_lauf: list[ft.Control] = []
        if gemacht:
            for m in block.medien:
                if m.rolle == BEGLEITUNG:
                    im_lauf.append(medium_mit_haken(m, "läuft dabei mit"))
                elif m.wann == BEI and m.bei is not None:
                    im_lauf.append(medium_mit_haken(m, m.bei.text()))
        return [karte(kopfzeile, *im_lauf, abstand=12)]

    def fragen_karten(wann_vorher: bool, antworten: dict[str, Gegeben]) -> list[ft.Control]:
        """Die Fragen am Lauf — vor dem Start oder im Ergebnis (`Block.fragen_vorher`). Die
        Antwort steht sofort in ``antworten``; gespeichert wird sie mit dem Eintrag."""
        karten: list[ft.Control] = []
        for frage in block.fragen:
            if (frage.id in block.fragen_vorher) != wann_vorher:
                continue

            def geantwortet(antwort: Gegeben, frage_id: str = frage.id) -> None:
                vorher = [b.id for b, _ in folgen(antworten)]
                antworten[frage_id] = antwort
                if bei_antwort(frage_id, antwort):
                    return  # hat schon neu gezeichnet
                if not wann_vorher and [b.id for b, _ in folgen(antworten)] != vorher:
                    neu_zeichnen()  # ein Text oder Medium „bei der Antwort“ kommt oder geht

            karten.append(
                frage_karte(frage, antworten.get(frage.id), geantwortet, kennung=f"lauf:{frage.id}")
            )
        return karten

    def folgen(antworten: dict[str, Gegeben]) -> list[tuple[Block, str]]:
        """Texte und Medien des Kapitels, die bei den gerade gewählten Antworten dieses Laufs
        gelten (`core.kursbloecke.folgen_im_ergebnis`) — nur im Ergebnis."""
        if stand is None or stand.phase != ERGEBNIS:
            return []
        gespeichert = state.kurse.antworten(kurs.id, state.profil.id)
        return folgen_im_ergebnis(block, kapitel.bloecke, antworten, gespeichert)

    def folgen_karten(antworten: dict[str, Gegeben]) -> list[ft.Control]:
        """„Bei der Antwort …“ (Skizze B4, Ben 26.11.2026): Was der Kurs an eine Antwort
        dieses Laufs hängt, steht gleich im Ergebnis — mit dem Grund als Überschrift, ohne
        Wertung. Im Kapitel steht es danach weiter. Nichts öffnet sich von selbst."""
        karten: list[ft.Control] = []
        for b, grund in folgen(antworten):
            if b.art == MEDIUM and b.medium is not None:
                inhalt: list[ft.Control] = [medienkarte(page, state, b.medium, einzug=64)]
            else:
                inhalt = [
                    *([ft.Text(b.titel, size=15, weight=ft.FontWeight.W_600)] if b.titel else []),
                    *([ft.Markdown(b.text)] if b.text else []),
                ]
            if inhalt:
                karten.append(
                    ft.Container(
                        data=("test_folge", b.id),
                        content=karte(titel(grund[:1].upper() + grund[1:]), *inhalt, abstand=4),
                    )
                )
        return karten

    def bei_antwort(frage_id: str, antwort: Gegeben) -> bool:
        """Eine Antwort **schlägt ein festes Ziel vor** (`Block.ziele`; Ben, 23.11.2026: „eine
        Antwort soll ein festes Ziel setzen können, aber manuell“): Sie wählt in „Wert für
        den Plan“ nur vor — „Von Hand“ mit dieser Zahl; die Person sieht sie und kann sie
        ändern. Am Plan ändert sich damit nichts."""
        if stand is None or stand.phase != ERGEBNIS or not gebraucht:
            return False
        feste = block.ziele.get(frage_id, {})
        ziel = next((feste[a] for a in antwort.gewaehlt if a in feste), None)
        if ziel is None:
            return False
        stand.planwahl = planwert(HAND, ziel, hand=ziel)
        stand.ziel_grund = (
            f"Vorgewählt, weil du „{antwort.gewaehlt[0]}“ geantwortet hast — so steht es im "
            "Kurs. Du kannst die Zahl ändern."
        )
        neu_zeichnen()
        return True

    def bereit() -> ft.Control:
        skala = _skala_karte(v, f)
        fehlt = sensor_fehlt(state, block)
        geraet_ohne = sensor_hinweis(state, block)
        return _seite(
            [
                _kopf(v, f, timer, gebraucht=gebraucht, name=block.titel or uebung.name),
                # der Hinweis des Kurses vor dem Start (`Block.text`)
                *(
                    [
                        _mit_symbol(
                            ft.Icons.INFO_OUTLINE,
                            ft.Text(block.text, size=14, data="test_hinweis"),
                        )
                    ]
                    if block.text
                    else []
                ),
                # Vorher (Ben, 23.11.2026): erst die Medien, dann die Fragen, dann „Start“
                *medien_karte("", "Vorher ansehen"),
                *uebung_karte(),
                *fragen_karten(True, _antworten(state, block, uebung)),
                *([] if aus.leer else [ausfuehrung_karte()]),
                *([_timer_karte(timer, im_kopf=v is None)] if timer is not None else []),
                *([] if takt_vorher.still else [_takt_karte(takt_vorher)]),
                *([skala] if skala is not None else []),
                *(
                    [
                        _mit_symbol(
                            ft.Icons.SENSORS,
                            ft.Text(
                                "Dafür brauchst du: "
                                + ", ".join(BRAUCHT[s] for s in block.braucht)
                                + ".",
                                size=14,
                                data="test_braucht",
                            ),
                        )
                    ]
                    if block.braucht
                    else []
                ),
                # „Danach“ steht hier erst, wenn der Lauf schon einmal gemacht ist — beim
                # ersten Mal kommt es im Ergebnis (Ben, 27.11.2026)
                *(medien_karte(NACHHER, "Danach ansehen") if gemacht else []),
            ],
            [
                *(
                    [
                        ft.Text(
                            geraet_ohne,
                            size=13,
                            color=ft.Colors.ERROR,
                            text_align=ft.TextAlign.CENTER,
                            data="test_sensor_hinweis",
                        )
                    ]
                    if geraet_ohne
                    else []
                ),
                ft.FilledButton(
                    "Nochmal" if gemacht else "Start",
                    icon=ft.Icons.REPLAY if gemacht else ft.Icons.PLAY_ARROW,
                    height=64,
                    style=_GROSS,
                    on_click=start,
                    disabled=bool(fehlt),
                    data="test_start",
                ),
                ft.Text(
                    f"Es fehlt noch: {', '.join(fehlt)}. Verbinde den Sensor unter „Messung“."
                    if fehlt
                    else "",
                    size=12,
                    opacity=0.65,
                    text_align=ft.TextAlign.CENTER,
                    visible=bool(fehlt),
                ),
            ],
        )

    # -- läuft (T1, T2, F3) ---------------------------------------------------------------------

    def laeuft(e: Einheitslauf, s: Kurstestlauf) -> ft.Control:
        """Der Lauf **ist der Fokus** (Ben, 25.11.2026, `docs/plan_kurs_uebungen.md` §13):
        derselbe Bildschirm wie beim Üben — Takt · Zeit · Bewegung in einer Zeile, der Balken
        der Abschnitte und die Steuerzeile stehen fest oben; darunter rollt, was der Kurs
        dazugibt (Vorgabe, Marke der Anstrengung), die Ebenen, „Eintragen“ und die Sätze."""
        assert e.timer is not None  # `laufender`
        lauf = e.timer.lauf
        fest = ft.Container(
            padding=ft.Padding.only(left=16, right=16, top=8, bottom=8), data="test_fest_oben"
        )
        rest = ft.Column(
            spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, data="test_ebenen"
        )

        def frisch() -> None:
            for teil in (fest, rest):
                with contextlib.suppress(Exception):
                    teil.update()

        fokus = Fokus(
            page,
            state,
            uebung=uebung,
            item=None,
            key=uebung.id,
            neu_zeichnen=frisch,
            material_item=material_item(block, uebung),
            # was dieser Lauf will, unter der Uhr (Ben, 9.12.2026) — `Block.text` steht nur
            # vor dem Start
            kurzziel=block.kurzziel,
        )
        fokus.zeit_text.data = "test_zeit"
        fokus.stand_text.data = "test_abschnitt"
        fokus.balken_platz.data = "test_leiste"

        # „Eintragen“ wie im Fokus der Übung — nur, was der Lauf nicht schon festlegt: Die
        # Ausführung steht mit dem Start, eine Menge als Vorgabe sind die Wiederholungen,
        # eine Anstrengung als Vorgabe ist das Ende des Laufs
        eintragen_karte = EintragenKarte(page, state, uebung=uebung, item=None)
        eintragen_karte.felder = []
        eintragen_karte.wdh_feld = None if v is not None and v.art == MENGE else f.wdh
        vorrat = vorrat_feld("scale")
        # die Skala fragt der Lauf immer (auch bei einer Übung ohne eigene): dieselbe hier —
        # außer bei „nichts messen, nur machen“ (Ben, 9.12.2026: in den Atemübungen des Kurses
        # stand unten „Anstrengung“): Der Eintrag ist dort ein Haken, der getippte Wert fiele
        # weg (`eintragen`). Was der Kurs wissen will, fragt er selbst (`Block.fragen`)
        eintragen_karte.skala = (
            None
            if (v is not None and v.art == SKALA) or (block.nur_machen and not gebraucht)
            else next(
                (x for x in eintragen_karte.u.result_spec.fields if x.key == f.skala),
                replace(vorrat, key=f.skala, label=f.skala_name) if vorrat else None,
            )
        )
        eintragen_karte.control.visible = not eintragen_karte.leer

        zahl = ft.Text(size=28, weight=ft.FontWeight.W_700, data="test_zahl")
        wer_zaehlt = ft.Text(size=15, weight=ft.FontWeight.W_600)
        dazu = ft.Text(size=12, opacity=0.65)
        symbol = ft.Icon(ft.Icons.PERSON_OUTLINE, size=26)
        # Mit einem Timer: was danach kommt und wie weit er ist — Abschnitt und Leiste zeigt
        # der Kopf des Fokus
        danach = ft.Text(size=12, opacity=0.65, expand=True)
        gesamt = ft.Text(size=12, opacity=0.65, data="test_gesamt")
        mit_takt = kurstest.fuehrt_ein_takt(s.profil, s.takt)
        takt_zeile = ft.Text(size=13, data="test_takt")

        def zaehlen_zeigen() -> None:
            gezaehlt = _gezaehlt(state, s)
            wer_zaehlt.value, dazu.value = kurstest.zaehl_text(
                v, gezaehlt[1] if gezaehlt is not None else ""
            )
            dazu.visible = bool(dazu.value)
            zahl.value = str(gezaehlt[0]) if gezaehlt is not None else ""
            zahl.visible = gezaehlt is not None
            symbol.icon = ft.Icons.SENSORS if gezaehlt is not None else ft.Icons.PERSON_OUTLINE

        def uhr_zeigen() -> None:
            """Zeit und Zeile darunter in den Worten des Laufs: mit der Stoppuhr, was
            gelaufen ist (Vorgabe Zeit: der Rest), mit einem Timer sein Abschnitt."""
            steht = lauf.begonnen and not lauf.laeuft and not lauf.fertig
            if timer is None:
                fokus.zeit_text.value = kurstest.zeit_anzeige(v, lauf.vergangen_s())
                zeile = kurstest.zeit_zeile(v, timer=None)
            else:
                stand_jetzt = lauf.stand()
                zeile = kurstest.abschnitt_text(stand_jetzt)
                danach.value = kurstest.danach_text(timer, stand_jetzt.nummer)
                gesamt.value = lauf.fortschritt_text()[1]
            fokus.stand_text.value = f"{zeile} · angehalten" if steht else zeile
            if mit_takt:
                lage = lauf.takt_lage()
                # ohne Lage (vor dem Start, angehalten am Rand): der Takt des Laufs — außer
                # die Uhr hat mehrere Abschnitte, dort gilt er nicht (P245)
                ersatz = None if s.profil.mehrere_abschnitte else s.takt
                genannt = (lauf.takt_effektiv() if lage else None) or ersatz
                takt_zeile.value = kurstest.takt_text(genannt) if genannt is not None else ""

        def auffrischen() -> None:
            """Jeder Tick der Uhr: Der Fokus zieht nach, der Lauf setzt seine Worte."""
            with contextlib.suppress(Exception):
                fokus.nachziehen(e, lauf)
            uhr_zeigen()
            zaehlen_zeigen()
            with contextlib.suppress(Exception):
                eintragen_karte.nachziehen(e)
            frisch()

        def pause(_e: Any = None) -> None:
            einheit_ui.anhalten_oder_weiter(page, state)
            auffrischen()

        def fertig(_e: Any = None) -> None:
            if anhalten(page, state):
                neu_zeichnen()

        def vorher_aufgehoert(_e: Any = None) -> None:
            if anhalten(page, state, vorher=True):
                neu_zeichnen()

        fokus.halt_knopf.on_click = pause
        teile = fokus.bauen(e, lauf)
        fokus_leiste[:] = fokus.kopf_knoepfe()
        # Was `Fokus.bauen` hinter dem Kopf liefert: Hinweise „bei …“, der Tempo-Regler (Ben,
        # 25.11.2026: „sollte immer dabei sein“ — die Runden des Takts folgen ihm, `anhalten`),
        # die Reihe Video · Bewegung · Herzfrequenz, Kurven, die Zählzeile des Sensors (mit ±1)
        ebenen = teile[FOKUS_OBEN:]
        uhr_zeigen()
        zaehlen_zeigen()
        knopf = kurstest.knopf_text(v, timer=timer)
        mit_vorher = kurstest.vorher_knopf(v, timer=timer)  # ohne Ende kein „vorher“
        vorher_knopf = (
            ft.OutlinedButton(
                "Vorher aufgehört …",
                on_click=vorher_aufgehoert,
                expand=not knopf,
                data="test_vorher",
            )
            if mit_vorher
            else None
        )
        steuer = steuerzeile(
            fokus.halt_knopf,
            ft.FilledButton(
                knopf, icon=ft.Icons.CHECK, on_click=fertig, expand=True, data="test_fertig"
            )
            if knopf  # eine Zeit und ein Timer enden von selbst
            else None,
            # neben „Fertig“ ist kein Platz: Dann steht „Vorher aufgehört …“ als Erstes darunter
            None if knopf else vorher_knopf,
            None if knopf or vorher_knopf is not None else ft.Container(expand=True),
            ft.IconButton(
                ft.Icons.CLOSE,
                icon_color=ft.Colors.ERROR,
                tooltip="Abbrechen — beenden ohne Eintrag",
                on_click=abbrechen,
                data="test_abbrechen",
            ),
        )
        fest.content = ft.Column(spacing=8, controls=[*teile[:FOKUS_OBEN], steuer])
        # Wiederholungen: wer zählt — nur bei einer Übung, die welche hat
        wdh_karte = karte(
            titel(kurstest.GROESSEN[kurstest.WDH]),
            ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    symbol,
                    ft.Column(spacing=2, tight=True, expand=True, controls=[wer_zaehlt, dazu]),
                    zahl,
                ],
            ),
            abstand=10,
        )
        # Der Takt führt — er zählt nicht (F3); seine Anzeige steht links neben der Zeit
        takt_karte = karte(
            titel("Takt"),
            takt_zeile,
            ft.Text("Der Takt führt — gezählt hat damit noch niemand.", size=12, opacity=0.65),
            abstand=6,
        )
        skala = _skala_karte(v, f)
        zaehlt_jemand = _gezaehlt(state, s) is not None
        # „Du zählst selbst“ steht nicht neben der Marke der Anstrengung, nicht neben dem Takt
        # (seine Karte sagt es) und nicht neben „Eintragen“ (dort tippt man die Sätze) —
        # zählt der Sensor, steht seine Zahl immer da
        zeigt_wdh = f.wdh is not None and (
            zaehlt_jemand or (skala is None and not mit_takt and eintragen_karte.wdh_feld is None)
        )
        rest.controls = [
            *([vorher_knopf] if knopf and vorher_knopf is not None else []),
            _kopf(v, f, timer, ausfuehrung=s.ausfuehrung_text, gebraucht=gebraucht),
            *(
                [
                    ft.Row(spacing=8, controls=[danach, gesamt]),
                    ft.Text(kurstest.zeit_zeile(v, timer=timer), size=12, opacity=0.65),
                ]
                if timer is not None
                else []
            ),
            *([takt_karte] if mit_takt else []),
            *([skala] if skala is not None else []),
            *([wdh_karte] if zeigt_wdh else []),
            *ebenen,
            *([] if eintragen_karte.leer else [eintragen_karte.bauen(e)]),
            # der Überblick über die Sätze steht unter „Eintragen“ — nur ein Timer hat welche
            *([fokus.saetze_karte] if timer is not None else []),
            ft.Text(
                kurstest.unten_text(v, timer=timer, takt=mit_takt),
                size=12,
                opacity=0.65,
                text_align=ft.TextAlign.CENTER,
            ),
        ]
        state.timer_beobachter[BEOBACHTER] = auffrischen
        return sicher(
            ft.Column(
                expand=True,
                spacing=0,
                controls=[
                    fest,
                    ft.Column(
                        expand=True,
                        scroll=ft.ScrollMode.AUTO,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        controls=[ft.Container(padding=16, content=rest)],
                    ),
                ],
            )
        )

    # -- Ergebnis (T3, F4) ----------------------------------------------------------------------

    def ergebnis(s: Kurstestlauf) -> ft.Control:
        fehlt_text = ft.Text(size=12, color=ft.Colors.ERROR, data="test_fehlt")
        #: „nichts messen, nur machen“ (`Block.nur_machen`) — nicht, wo der Wert gebraucht wird
        nur_machen = block.nur_machen and not gebraucht
        eintragen_knopf = ft.FilledButton(
            "Fertig — zurück zum Kapitel" if nur_machen else "Eintragen und zurück zum Kapitel",
            icon=ft.Icons.CHECK,
            height=56,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=28),
                text_style=ft.TextStyle(size=16, weight=ft.FontWeight.W_700),
            ),
            data="test_eintragen",
        )

        # -- Wert für den Plan (W3, Ben 17.11.2026: „Die Werteintragung kommt normal direkt
        # nach einem Test“) — nur, wo aus dem Wert ein Ziel wird; vorgewählt ist, was der
        # Kurs sagt. Gemerkt wird die Wahl mit „Eintragen“ (`eintragen`)
        alle_bloecke = [b for k in kurs.kapitel for b in k.bloecke]
        anteil_kurs = anteil_vorgabe(block, alle_bloecke)

        def wert_des_tests() -> float | None:
            return kurstest.wert_jetzt(block, uebung, wdh=s.wdh, sekunden=s.sekunden, skala=s.skala)

        def wahl_merken(wahl: Planwert) -> None:
            wert = wert_des_tests()
            vorgabe = wert is not None and ist_vorgabe(wahl, wert, anteil_kurs)
            s.planwahl = None if vorgabe else wahl
            s.ziel_grund = ""  # die Person hat selbst gewählt — der Satz zur Antwort entfällt

        plan_karte = (
            planwert_karte(
                page,
                feld=feld_von(uebung, block.feld),
                test_wert=wert_des_tests(),
                vorgabe=anteil_kurs,
                gewaehlt=s.planwahl,
                bei_wahl=wahl_merken,
            )
            if wert_wird_ziel(block, alle_bloecke, bool(kapitel.plaene))
            else None
        )

        def stand_zeigen(aktualisieren: bool = True) -> None:
            """„Eintragen“ geht erst, wenn das Feld des Tests einen Wert hat."""
            # nur ein Lauf, dessen Wert der Kurs braucht, verlangt ihn
            fehlt = (
                kurstest.fehlt(block, uebung, wdh=s.wdh, sekunden=s.sekunden, skala=s.skala)
                if gebraucht
                else ""
            )
            eintragen_knopf.disabled = bool(fehlt)
            fehlt_text.value = f"Es fehlt noch: {fehlt}." if fehlt else ""
            fehlt_text.visible = bool(fehlt)
            if plan_karte is not None:  # die Karte folgt dem Wert, der eingetragen würde
                plan_karte.wert_setzen(wert_des_tests())
            if aktualisieren:
                for teil in (eintragen_knopf, fehlt_text):
                    with contextlib.suppress(Exception):
                        teil.update()

        async def eintragen_klick(_e: Any = None) -> None:
            eintrag = eintragen(page, state)
            if eintrag is None:
                stand_zeigen()
                return
            await zurueck()
            _melden(page, f"{uebung.name}: {eintrag.shorthand() or 'gemacht'}")

        eintragen_knopf.on_click = eintragen_klick

        def zeile(name: str, darunter: str, rechts: ft.Control | None = None) -> ft.Control:
            """Eine Zeile des Ergebnisses: links der Name und darunter klein, woher der Wert
            kommt — rechts der Wert (oder das Feld dafür)."""
            return ft.Container(
                padding=ft.Padding.symmetric(vertical=8),
                content=ft.Row(
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            spacing=2,
                            tight=True,
                            expand=True,
                            controls=[
                                ft.Text(name, size=15, weight=ft.FontWeight.W_600),
                                ft.Text(darunter, size=12, opacity=0.65),
                            ],
                        ),
                        *([rechts] if rechts is not None else []),
                    ],
                ),
            )

        def gross(text: str, data: str) -> ft.Control:
            return ft.Text(text, size=24, weight=ft.FontWeight.W_700, data=data)

        def trenner() -> ft.Control:
            return ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT)

        def wdh_geaendert(e: Any) -> None:
            roh = str(getattr(e.control, "value", "") or "").strip()
            s.wdh = int(roh) if roh.isdigit() and int(roh) > 0 else None
            stand_zeigen()

        zeilen: list[ft.Control] = []
        woher_wdh = kurstest.woher_wdh(
            v, f, vorher=s.vorher, gezaehlt=s.gezaehlt, takt=s.takt_runden is not None
        )
        vom_takt = woher_wdh == kurstest.VOM_TAKT
        if woher_wdh in (kurstest.GEFRAGT, kurstest.VOM_TAKT):
            # Niemand hat gezählt: Die Person sagt, wie viele es waren. Lief ein Takt mit,
            # stehen seine Runden als Vorschlag im Feld (F4) — „Eintragen“ bestätigt sie, das
            # Feld und −/+ ändern sie
            feld = ft.TextField(
                value=str(s.wdh) if s.wdh else "",
                hint_text="Anzahl",
                width=72 if vom_takt else 110,
                dense=True,
                border=ft.OutlineInputBorder(border_radius=8),
                keyboard_type=ft.KeyboardType.NUMBER,
                input_filter=ft.InputFilter(regex_string=r"^[0-9]{0,4}$", allow=True),
                text_align=ft.TextAlign.CENTER if vom_takt else ft.TextAlign.RIGHT,
                on_change=wdh_geaendert,
                data="test_wdh",
            )

            def schritt(um: int) -> Callable[..., None]:
                def handler(_e: Any = None) -> None:
                    s.wdh = min(max((s.wdh or 0) + um, 0), 9999) or None
                    feld.value = str(s.wdh) if s.wdh else ""
                    with contextlib.suppress(Exception):
                        feld.update()
                    stand_zeigen()

                return handler

            rechts: ft.Control = feld
            if vom_takt:
                rechts = ft.Row(
                    spacing=2,
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.IconButton(
                            ft.Icons.REMOVE,
                            tooltip="Eine weniger",
                            on_click=schritt(-1),
                            data="test_wdh_minus",
                        ),
                        feld,
                        ft.IconButton(
                            ft.Icons.ADD,
                            tooltip="Eine mehr",
                            on_click=schritt(1),
                            data="test_wdh_plus",
                        ),
                    ],
                )
            darunter = (
                kurstest.takt_frage(s.takt_runden)
                if vom_takt and s.takt_runden is not None
                else kurstest.WOHER[woher_wdh]
            )
            zeilen.append(zeile(kurstest.GROESSEN[kurstest.WDH], darunter, rechts))
        elif woher_wdh is not None:
            zeilen.append(
                zeile(
                    kurstest.GROESSEN[kurstest.WDH],
                    kurstest.WOHER[woher_wdh],
                    gross(str(s.wdh or 0), "wdh"),
                )
            )
        if zeilen:
            zeilen.append(trenner())
        zeilen.append(
            zeile(
                kurstest.GROESSEN[kurstest.DAUER],
                kurstest.WOHER[kurstest.woher_zeit(v, vorher=s.vorher, timer=timer)],
                gross(dauer_text(s.sekunden), "zeit"),
            )
        )
        if s.ausfuehrung_text:
            # Wie der Test gemacht wurde (F4) — steht fest, sobald er läuft
            zeilen.append(trenner())
            zeilen.append(
                ft.Container(
                    padding=ft.Padding.symmetric(vertical=8),
                    content=ft.Column(
                        spacing=2,
                        tight=True,
                        controls=[
                            ft.Text("Ausführung", size=12, opacity=0.65),
                            ft.Text(
                                s.ausfuehrung_text,
                                size=15,
                                weight=ft.FontWeight.W_600,
                                data="ausfuehrung",
                            ),
                            ft.Text(
                                "wie vor dem Start gewählt" if aus.frei else "vorgegeben",
                                size=12,
                                opacity=0.65,
                            ),
                        ],
                    ),
                )
            )

        # Die Skala: Linie mit Wertefenster (`components/skala_linie.py`, Ben, 28.11.2026 —
        # vorher ein Raster aus Zellen); das Fenster leeren nimmt den Wert zurück
        stufen = kurstest.skala_stufen(uebung.result_spec)
        frage, unterzeile = kurstest.skala_frage(f.skala_name, stufen)

        def skala_gesetzt(x: float | int | None) -> None:
            s.skala = None if x is None else int(x)
            stand_zeigen()

        raster = SkalaLinie(
            skala_feld(stufen.start, stufen.stop - 1),
            s.skala,
            skala_gesetzt,
            data="test_skala",
        ).control

        stand_zeigen(aktualisieren=False)
        return _seite(
            [
                ft.Column(
                    spacing=2,
                    tight=True,
                    controls=[
                        ft.Text(
                            "Dein Test" if gebraucht else "Dein Lauf",
                            size=22,
                            weight=ft.FontWeight.W_700,
                        ),
                        # wie er endete: „Bei 7 angekommen“, „Der Timer ist durch“ …
                        ft.Text(
                            kurstest.ende_text(v, vorher=s.vorher, durch=s.durch),
                            size=14,
                            opacity=0.85,
                            data="test_ende",
                        ),
                    ],
                ),
                # Gemessenes und die Frage nach der Anstrengung — nicht bei „nur machen“: Dort
                # fragt das Ergebnis nur, was der Kurs fragt
                *(
                    []
                    if nur_machen
                    else [
                        karte(*zeilen, padding=14, abstand=0),
                        karte(
                            ft.Column(
                                spacing=2,
                                tight=True,
                                controls=[
                                    ft.Text(frage, size=15, weight=ft.FontWeight.W_600),
                                    ft.Text(unterzeile, size=12, opacity=0.65),
                                ],
                            ),
                            raster,
                            abstand=10,
                        ),
                    ]
                ),
                # Nachher (Ben, 23.11.2026): die Fragen am Lauf, dann der Wert für den Plan —
                # eine Antwort kann dort ein Ziel vorwählen —, dann die Medien „nachher“
                *fragen_karten(False, s.antworten),
                *folgen_karten(s.antworten),
                *([plan_karte.control] if plan_karte is not None else []),
                *(
                    [ft.Text(s.ziel_grund, size=12, opacity=0.8, data="test_ziel_grund")]
                    if s.ziel_grund and plan_karte is not None and s.planwahl is not None
                    else []
                ),
                *medien_karte(NACHHER, "Danach ansehen"),
            ],
            [
                fehlt_text,
                eintragen_knopf,
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.FilledTonalButton(
                            "Nochmal",
                            icon=ft.Icons.PLAY_ARROW,
                            height=48,
                            expand=True,
                            style=_MITTEL,
                            on_click=nochmal,
                            data="test_nochmal",
                        ),
                        ft.TextButton(
                            "Verwerfen",
                            height=48,
                            expand=True,
                            style=_MITTEL,
                            on_click=abbrechen,
                            data="test_verwerfen",
                        ),
                    ],
                ),
            ],
        )

    # -- Zusammensetzen ---------------------------------------------------------------------------

    state.timer_beobachter.pop(BEOBACHTER, None)
    if gefunden is None or stand is None:
        inhalt = bereit()
    elif stand.phase == LAEUFT:
        inhalt = laeuft(gefunden[1], stand)
    else:
        inhalt = ergebnis(stand)
    return ft.View(
        route=route,
        # Im Lauf und im Ergebnis ein Fokus: keine Laufleiste (`components.fokus`)
        data=FOKUS_ANSICHT if stand is not None else None,
        appbar=ft.AppBar(
            title=ft.Text(f"{'Test' if gebraucht else 'Ausprobieren'} · {uebung.name}"),
            # bereit und im Lauf: der Pfeil zurück ins Kapitel (der Lauf läuft weiter; sein ✕
            # steht in der Steuerzeile, wie im Fokus der Übung). Im Ergebnis: ✕ verwirft
            leading=kreuz if stand is not None and stand.phase == ERGEBNIS else None,
            automatically_imply_leading=stand is None or stand.phase == LAEUFT,
            actions=list(fokus_leiste),
        ),
        padding=0,
        controls=[inhalt],
    )


__all__ = [
    "ERGEBNIS",
    "LAEUFT",
    "Kurstestlauf",
    "anhalten",
    "aus_route",
    "eintragen",
    "kurs_test_view",
    "laeuft_fuer",
    "laufender",
    "pruefen",
    "route_zum_test",
    "starten",
    "starter",
    "verwerfen",
]

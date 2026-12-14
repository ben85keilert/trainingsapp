"""Takt bei Timern mit mehreren Abschnitten (Ben, 14.12.2026, P245, `docs/plan_taktgeber.md` §12):
Dort gilt je Abschnitt nur sein eigener Takt — die Wahl „für jetzt“ an der Uhr-Zeile und der
Takt der Übung gelten bei Stoppuhr und Timern mit einem Abschnitt. Und: Es ist zu sehen, welcher
Takt gilt — an der Uhr-Zeile, am Takt-Knopf, im Fokus und im Reiter „Uhren“.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from trainingsapp.core.models import Exercise, Plan, PlanItem  # noqa: E402
from trainingsapp.core.result_spec import Layout, ResultSpec, vorrat_feld  # noqa: E402
from trainingsapp.core.takt import AUS, VORLAGEN  # noqa: E402
from trainingsapp.core.timer import Abschnitt, TimerLauf, TimerProfil  # noqa: E402
from trainingsapp.ui.components import takt_blatt, uhr  # noqa: E402
from trainingsapp.ui.components.fokus import takt_teil  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402
from trainingsapp.ui.views import plan_uhren  # noqa: E402
from trainingsapp.ui.views.plan import einzel_plan, plan_view  # noqa: E402

ATMUNG = VORLAGEN["atmung_4_6"]
METRONOM = VORLAGEN["metronom_1"]


@pytest.fixture
def state(tmp_path):
    state = AppState.starten(tmp_path / "app.db")
    state.neu_zeichnen = lambda: None
    yield state
    state.schliessen()


@pytest.fixture
def page():
    dialoge: list = []

    async def push_route(route: str) -> None:
        pass

    return SimpleNamespace(
        route="/",
        views=[],
        width=390,
        dialoge=dialoge,
        update=lambda: None,
        show_dialog=dialoge.append,
        pop_dialog=lambda: None,
        push_route=push_route,
        run_task=lambda f, *a: None,
    )


def _alle(c):
    yield c
    for name in ("content", "controls", "label", "leading", "appbar", "actions", "title"):
        kind = getattr(c, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.Control):
                yield from _alle(k)


def _texte(c) -> list[str]:
    return [x.value for x in _alle(c) if isinstance(x, ft.Text) and isinstance(x.value, str)]


def _daten(c, data):
    return [x for x in _alle(c) if getattr(x, "data", None) == data]


def _zwei() -> TimerProfil:
    return TimerProfil(
        id="zwei",
        name="3 Minuten mit Takt, 7 ohne",
        abschnitte=[Abschnitt("mit Takt", 180, takt=ATMUNG), Abschnitt("ohne Takt", 420)],
    )


def _uebung(state, *, timer: TimerProfil | None, takt=None) -> Exercise:
    uebung = Exercise(
        name="Atmen",
        result_spec=ResultSpec(layout=Layout.SINGLE, fields=[vorrat_feld("duration")]),
        timer=[timer.als_dict()] if timer is not None else [],
        takt=takt,
        uhr=True,
    )
    state.uebungen.speichern(uebung)
    geladen = state.uebungen.laden(uebung.id)
    assert geladen is not None
    return geladen


# -- Der Lauf: die Regel -----------------------------------------------------------------------


def test_im_lauf_gilt_bei_mehreren_abschnitten_nur_der_takt_des_abschnitts() -> None:
    lauf = TimerLauf(_zwei(), uhr=lambda: 0.0)
    lauf.takt_uebung = METRONOM
    lauf.takt_jetzt = METRONOM
    assert lauf.takt_aktuell(0) == ATMUNG and lauf.takt_aktuell(1) is None
    lauf.takt_jetzt = AUS
    assert lauf.takt_aktuell(0) == ATMUNG  # auch „kein Takt für jetzt“ greift dort nicht
    # ein Abschnitt in drei Runden bleibt „ein Abschnitt“: die Zeile bestimmt
    runden = TimerLauf(TimerProfil(abschnitte=[Abschnitt("Atmen", 60)], runden=3), uhr=lambda: 0.0)
    runden.takt_uebung = ATMUNG
    assert runden.takt_aktuell(2) == ATMUNG
    runden.takt_jetzt = METRONOM
    assert runden.takt_aktuell(2) == METRONOM


# -- Die Uhr-Zeile -----------------------------------------------------------------------------


def test_uhr_zeile_mit_mehreren_abschnitten_zeigt_die_uebersicht(page, state) -> None:
    """Der Takt-Knopf setzt nichts: Er zeigt je Abschnitt, was läuft. Unter der Zeile steht es
    in einem Satz — auch wenn „für jetzt“ noch von vorher gewählt ist."""
    uebung = _uebung(state, timer=_zwei(), takt=METRONOM)
    state.uhr_takt[uhr.schluessel(uebung, None)] = METRONOM  # aus einer früheren Wahl
    ansicht = plan_view(page, state, einzel_plan(uebung), einzel=True)
    (zeile,) = _daten(ansicht, uhr.TAKT_STAND)
    assert zeile.value == "Takt je Abschnitt · mit Takt: Atmung 4-6 · ohne Takt: —"
    (knopf,) = _daten(ansicht, takt_blatt.JE_ABSCHNITT)
    assert isinstance(knopf, ft.IconButton) and knopf.tooltip.startswith("Takt je Abschnitt")
    knopf.on_click()
    (blatt,) = page.dialoge
    assert isinstance(blatt, ft.BottomSheet) and blatt.data == takt_blatt.JE_ABSCHNITT
    texte = _texte(blatt)
    assert takt_blatt.JE_ABSCHNITT_TEXT in texte
    assert "mit Takt · 3:00" in texte and "ohne Takt · 7:00" in texte
    assert "Atmung 4-6 · 4-6 · 6,0/min" in texte and "ohne Takt" in texte
    # kein „Für jetzt“, kein „Takt starten“ — nur der Weg zur Uhr
    assert not {"Für jetzt", "Takt starten", "Übernehmen"} & set(texte)
    assert any(
        isinstance(x, ft.OutlinedButton) and x.content == "Uhr einstellen …" for x in _alle(blatt)
    )
    # die Wahl von vorher bleibt liegen, sie wirkt nur nicht
    assert state.uhr_takt[uhr.schluessel(uebung, None)] == METRONOM


def test_uhr_zeile_ohne_takt_im_timer_sagt_dass_der_uebungstakt_nicht_laeuft(page, state) -> None:
    saetze = TimerProfil(
        id="s", name="Sätze", abschnitte=[Abschnitt("Satz", 30), Abschnitt("Pause", 15)], runden=3
    )
    uebung = _uebung(state, timer=saetze, takt=METRONOM)
    ansicht = plan_view(page, state, einzel_plan(uebung), einzel=True)
    (zeile,) = _daten(ansicht, uhr.TAKT_STAND)
    assert zeile.value == "kein Takt · der Timer hat in keinem Abschnitt einen"
    (knopf,) = _daten(ansicht, takt_blatt.JE_ABSCHNITT)
    assert knopf.tooltip == "Kein Takt im Timer"
    # ohne Takt an Übung und Zeile: nichts zu sagen
    still = _uebung(state, timer=saetze)
    assert not _daten(plan_view(page, state, einzel_plan(still), einzel=True), uhr.TAKT_STAND)


def test_uhr_zeile_mit_einem_abschnitt_nennt_takt_und_herkunft(page, state) -> None:
    """Stoppuhr und ein Abschnitt: Der Knopf bleibt der Ort für den Takt — die Zeile nennt ihn
    und woher er kommt."""
    einer = TimerProfil(id="e", name="5 Minuten", abschnitte=[Abschnitt("atmen", 300)])
    uebung = _uebung(state, timer=einer, takt=ATMUNG)
    key = uhr.schluessel(uebung, None)
    ansicht = plan_view(page, state, einzel_plan(uebung), einzel=True)
    assert [z.value for z in _daten(ansicht, uhr.TAKT_STAND)] == ["Takt: Atmung 4-6 · der Übung"]
    assert not _daten(ansicht, takt_blatt.JE_ABSCHNITT)  # der gewohnte Takt-Knopf
    state.uhr_takt[key] = METRONOM
    ansicht = plan_view(page, state, einzel_plan(uebung), einzel=True)
    assert [z.value for z in _daten(ansicht, uhr.TAKT_STAND)] == ["Takt: Metronom 1 s · für jetzt"]
    state.uhr_takt[key] = AUS
    ansicht = plan_view(page, state, einzel_plan(uebung), einzel=True)
    assert [z.value for z in _daten(ansicht, uhr.TAKT_STAND)] == ["kein Takt · für jetzt"]
    # ohne Takt, ohne Wahl: keine Zeile — die Uhr-Zeile bleibt, wie sie war
    state.uhr_takt.pop(key)
    ohne = _uebung(state, timer=einer)
    assert not _daten(plan_view(page, state, einzel_plan(ohne), einzel=True), uhr.TAKT_STAND)


def test_takt_im_plan_nennt_die_stufe(page, state) -> None:
    einer = TimerProfil(id="e", name="5 Minuten", abschnitte=[Abschnitt("atmen", 300)])
    uebung = _uebung(state, timer=einer, takt=ATMUNG)
    andere = Exercise(name="Dehnen")
    state.uebungen.speichern(andere)
    plan = Plan(
        name="Abend",
        subject_id=state.profil.id,
        items=[PlanItem(exercise_id=uebung.id, takt=METRONOM), PlanItem(exercise_id=andere.id)],
    )
    state.plaene.speichern(plan)
    geladen = state.plaene.laden(plan.id)
    assert geladen is not None
    ansicht = plan_view(page, state, geladen)
    assert [z.value for z in _daten(ansicht, uhr.TAKT_STAND)] == [
        "Takt: Metronom 1 s · in diesem Plan"
    ]


# -- Fokus und Reiter „Uhren“ ------------------------------------------------------------------


def test_fokus_zeile_nennt_den_laufenden_takt() -> None:
    lauf = TimerLauf(_zwei(), uhr=lambda: 0.0)
    assert takt_teil(lauf, 0) == ["Takt Atmung 4-6"] and takt_teil(lauf, 1) == ["ohne Takt"]
    # ein Timer ganz ohne Takt und die Stoppuhr ohne Takt: nichts
    still = TimerLauf(
        TimerProfil(abschnitte=[Abschnitt("Satz", 30), Abschnitt("Pause", 15)]), uhr=lambda: 0.0
    )
    still.takt_uebung = METRONOM
    assert takt_teil(still, 0) == [] and takt_teil(still, 1) == []
    einer = TimerLauf(TimerProfil(abschnitte=[Abschnitt("atmen", 300)]), uhr=lambda: 0.0)
    assert takt_teil(einer, 0) == []
    einer.takt_uebung = ATMUNG
    assert takt_teil(einer, 0) == ["Takt Atmung 4-6"]


def test_reiter_uhren_rechnet_den_takt_mit_der_uhr(state) -> None:
    mit = _uebung(state, timer=_zwei(), takt=METRONOM)
    einer = _uebung(
        state,
        timer=TimerProfil(id="e", name="5 Minuten", abschnitte=[Abschnitt("atmen", 300)]),
        takt=METRONOM,
    )
    plan = Plan(
        name="Abend",
        subject_id=state.profil.id,
        items=[PlanItem(exercise_id=mit.id), PlanItem(exercise_id=einer.id)],
    )
    state.plaene.speichern(plan)
    geladen = state.plaene.laden(plan.id)
    assert geladen is not None
    erste, zweite = geladen.items
    assert "Takt je Abschnitt" in plan_uhren._zeile_text(mit, erste, geladen)
    assert "Takt Metronom 1 s" in plan_uhren._zeile_text(einer, zweite, geladen)

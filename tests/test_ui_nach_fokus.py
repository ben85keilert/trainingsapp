"""Nach dem Fokus und die Gesamtliste (Ben, 14.12.2026, `docs/plan_uhr_fokus.md` §11):

- Endet eine Übung im Fokus über dem Plan oder der Einzelübung, geht es dorthin zurück, darüber
  das kurze Blatt (`components/nach_fokus.py`): was eingetragen wurde, was leer blieb, die
  Notiz, „Noch einmal“ und „Weiter“ — statt der Seite „Timer · Übung“.
- Unter den Pfeilen der Streifen je Übung (`components/planpfeile.py`), unter der Liste die
  Griffleiste (`components/plangriff.py`) — beide holen den Gesamtplan.
"""

from __future__ import annotations

import asyncio
import inspect
from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from attrappen import Gurt, Seite, Uhr, ruhe, vorbei  # noqa: E402
from trainingsapp.core.models import Exercise, Plan, PlanItem  # noqa: E402
from trainingsapp.core.result_spec import Layout, ResultSpec, vorrat_feld  # noqa: E402
from trainingsapp.core.timer import Abschnitt, TimerProfil  # noqa: E402
from trainingsapp.devices.einheit import UebungKontext  # noqa: E402
from trainingsapp.devices.messlauf import Messlauf  # noqa: E402
from trainingsapp.ui import einheit as einheit_ui  # noqa: E402
from trainingsapp.ui import navigation  # noqa: E402
from trainingsapp.ui.components import nach_fokus as nf  # noqa: E402
from trainingsapp.ui.components import plangriff, planpfeile  # noqa: E402
from trainingsapp.ui.components.fokus import FOKUS_ANSICHT  # noqa: E402
from trainingsapp.ui.state import AppState, NachFokus  # noqa: E402
from trainingsapp.ui.views.plan import einzel_plan, plan_view  # noqa: E402
from trainingsapp.ui.views.uebung_timer import uebung_timer_view  # noqa: E402


@pytest.fixture
async def umgebung(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAININGSAPP_DATA_DIR", str(tmp_path))
    # Das Blatt wartet auf die Ansicht darunter — im Test ohne die Wartezeit der App
    monkeypatch.setattr(einheit_ui, "NACH_FOKUS_WARTEN_S", 0.0)
    monkeypatch.setattr(einheit_ui, "NACH_FOKUS_TAKT_S", 0.01)
    state = AppState.starten(tmp_path / "app.db")
    state.neu_zeichnen = lambda: None
    uhr = Uhr()
    gurt = Gurt(uhr)
    lauf = Messlauf(gurt, jetzt_utc=uhr.utc, backup_basis=tmp_path, subject_id=state.profil.id)
    await lauf.verbinden("gurt", "Polar H10 TEST")
    lesen = asyncio.create_task(lauf.laufen())
    state.messlauf = lauf
    lauf.aufnahme_starten()
    yield state, uhr, gurt
    await lauf.trennen()
    await asyncio.wait_for(lesen, 5)
    state.schliessen()


@pytest.fixture
def state(tmp_path):
    state = AppState.starten(tmp_path / "app.db")
    state.neu_zeichnen = lambda: None
    yield state
    state.schliessen()


def _alle(c):
    yield c
    for name in (
        "content",
        "controls",
        "label",
        "leading",
        "appbar",
        "actions",
        "title",
        "subtitle",
        "items",
    ):
        kind = getattr(c, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.Control):
                yield from _alle(k)


def _texte(c) -> list[str]:
    return [x.value for x in _alle(c) if isinstance(x, ft.Text) and isinstance(x.value, str)]


def _daten(c, data):
    return [x for x in _alle(c) if getattr(x, "data", None) == data]


def _knopf(c, text: str):
    """Der Knopf mit dieser Beschriftung — auch, wenn sie als Zeile aus Symbol und Text steht."""
    knoepfe = ft.FilledButton | ft.OutlinedButton | ft.FilledTonalButton | ft.TextButton
    for x in _alle(c):
        if isinstance(x, knoepfe) and (x.content == text or text in _texte(x)):
            return x
    raise AssertionError(f"kein Knopf {text!r}")


async def _aklick(handler, *args) -> None:
    ergebnis = handler(*args)
    if inspect.isawaitable(ergebnis):
        await ergebnis


async def _ticken(state, uhr, gurt, sekunden: int) -> None:
    for _ in range(sekunden):
        uhr.t += 1
        gurt.schlag(1000)
        await ruhe()
        if state.einheit is not None and not vorbei(state):
            state.einheit.takt()


async def _bis_zum_ende(state, uhr, gurt, sekunden: int = 120) -> None:
    for _ in range(sekunden):
        await _ticken(state, uhr, gurt, 1)
        if vorbei(state):
            return
    for _ in range(200):
        if vorbei(state):
            return
        await asyncio.sleep(0.01)
    raise AssertionError("Die Einheit endete nicht")


def _halten(state, name: str = "Planke") -> Exercise:
    """Haltezeit und Wiederholungen, ein Timer von 10 s — die Uhr trägt die Haltezeit ein, die
    Wiederholungen bleiben im Fokus leer."""
    spec = ResultSpec(
        layout=Layout.SINGLE, fields=[f for k in ("hold", "reps") if (f := vorrat_feld(k))]
    )
    timer = TimerProfil(id="halten", name="Halten 10 s", abschnitte=[Abschnitt("Halten", 10)])
    uebung = Exercise(name=name, result_spec=spec, timer=[timer.als_dict()], uhr=True)
    state.uebungen.speichern(uebung)
    return uebung


def _plan(state, *uebungen: Exercise) -> Plan:
    plan = Plan(
        name="Rumpf",
        subject_id=state.profil.id,
        items=[PlanItem(exercise_id=u.id) for u in uebungen],
    )
    state.plaene.speichern(plan)
    geladen = state.plaene.laden(plan.id)
    assert geladen is not None
    return geladen


async def _blatt(seite, anzahl: int = 1) -> ft.BottomSheet:
    """Wartet, bis das ``anzahl``-te Blatt nach dem Fokus aufgegangen ist."""
    for _ in range(300):
        blaetter = [d for d in seite.dialoge if isinstance(d, ft.BottomSheet)]
        if len(blaetter) >= anzahl:
            return blaetter[-1]
        await asyncio.sleep(0.01)
    raise AssertionError("Das Blatt nach dem Fokus ging nicht auf")


async def _im_fokus(seite, state, uhr, gurt, basis, u, plan, item):
    """Die Uhr der Übung starten, der Fokus liegt oben — wie nach ▶ im Plan."""
    vorher = uebung_timer_view(seite, state, basis, u, plan, item)
    _knopf(vorher, "Starten").on_click()
    await _ticken(state, uhr, gurt, 2)
    fokus = uebung_timer_view(seite, state, basis, u, plan, item)
    assert fokus.data == FOKUS_ANSICHT
    seite.views = [fokus]
    return fokus


def _eintraege(state) -> list:
    return [e for e, _ in state.sitzungen.eintraege_am_tag(state.profil.id, state.heute())]


# -- Die Route unter dem Fokus -----------------------------------------------------------------


def test_unter_dem_fokus_nur_plan_und_einzeluebung() -> None:
    f = navigation.unter_dem_fokus
    assert f("/plan/p/timer/uebung/u/i", "u") == "/plan/p"
    assert f("/training/u/timer/uebung/u", "u") == "/training/u"
    # eine andere Übung, der Editor über dem Timer, die Übungsseite: dort bleibt es, wie es war
    assert f("/plan/p/timer/uebung/x/i", "u") is None
    assert f("/plan/p/timer/uebung/u/i/bearbeiten/einmal", "u") is None
    assert f("/uebung/u/timer/uebung/u", "u") is None
    assert f("/plan/p", "u") is None


async def test_ohne_fokus_oben_bleibt_alles_wie_bisher(state) -> None:
    """Lief die Uhr in der Übung (kein Fokus oben), über der Übungsseite oder ist die Ansicht
    oben gar kein Fokus, gibt es weder Routenwechsel noch Blatt."""
    seite = Seite()
    kontext = UebungKontext(uebung_id="u", name="Planke", plan_id="p", item_id="i")
    einheit = SimpleNamespace(id="e1")
    assert einheit_ui._nach_dem_fokus(seite, state, einheit, kontext) is False  # keine Ansicht
    seite.views = [SimpleNamespace(route="/plan/p", data=None)]
    assert einheit_ui._nach_dem_fokus(seite, state, einheit, kontext) is False  # kein Fokus
    seite.views = [SimpleNamespace(route="/uebung/u/timer/uebung/u", data=FOKUS_ANSICHT)]
    assert einheit_ui._nach_dem_fokus(seite, state, einheit, kontext) is False  # Übungsseite
    assert einheit_ui._nach_dem_fokus(seite, state, einheit, object()) is False  # kein Kontext
    assert state.nach_fokus is None and seite.route == "/" and not seite.aufgaben


# -- Das Blatt ---------------------------------------------------------------------------------


async def test_nach_fertig_zurueck_in_den_plan_mit_blatt(umgebung) -> None:
    """Nach dem Lauf im Fokus: Route = Plan, darüber das Blatt mit dem Eingetragenen, der
    leeren Menge (Wiederholungen) zum Nachtragen, der Notiz, „Noch einmal“ und „Weiter“."""
    state, uhr, gurt = umgebung
    u, andere = _halten(state), _halten(state, "Brücke")
    plan = _plan(state, u, andere)
    item, zweite = plan.items
    basis = f"/plan/{plan.id}"
    seite = Seite()
    await _im_fokus(seite, state, uhr, gurt, basis, u, plan, item)
    await _bis_zum_ende(state, uhr, gurt)
    # Die Marke steht, bis das Blatt aufgeht; die Route ist der Plan, er zeigt die Übung
    for _ in range(100):
        if seite.route == basis:
            break
        await asyncio.sleep(0.01)
    assert seite.route == basis and state.plan_gezeigt[plan.id] == item.id
    assert isinstance(state.nach_fokus, NachFokus) and state.nach_fokus.ziel == basis
    assert not [d for d in seite.dialoge if isinstance(d, ft.BottomSheet)]  # noch steht der Fokus
    # Die App baut den Plan neu auf — erst dann, nie beim Aufbau selbst, geht das Blatt auf
    ansicht = plan_view(seite, state, plan)
    assert not [d for d in seite.dialoge if isinstance(d, ft.BottomSheet)]
    seite.views = [ansicht]
    blatt = await _blatt(seite)
    assert state.nach_fokus is None
    texte = _texte(blatt)
    assert "Planke gemacht" in texte and any(t.startswith("eingetragen um ") for t in texte)
    assert len(_daten(blatt, nf.ERGEBNIS)) == 1 and nf.NOCH_EINTRAGEN in texte
    # Nachzutragen ist nur, was leer blieb: die Wiederholungen — nicht die Haltezeit der Uhr
    fehlend = _daten(blatt, nf.FEHLEND)[0]
    assert "Wdh." in _texte(fehlend) and "Haltezeit" not in _texte(fehlend)
    # Keine Einstellungen der Uhr, keine „Läufe heute“
    assert not {"Starten", "Bereitstellen", "LÄUFE HEUTE", "Timer dieser Übung"} & set(texte)
    assert _texte(_daten(blatt, nf.WEITER)[0]) == ["Weiter: Brücke"]

    # Ein Tipp schreibt sofort in den Eintrag des Laufs — ohne Meldung, die Kachel zeigt es;
    # die Zeile bleibt stehen (ein zweiter Satz)
    meldungen = len([d for d in seite.dialoge if isinstance(d, ft.SnackBar)])
    _knopf(blatt, "+10").on_click()
    assert [e.result for e in _eintraege(state)] == [{"hold": [10], "reps": [10]}]
    assert len([d for d in seite.dialoge if isinstance(d, ft.SnackBar)]) == meldungen
    assert "Wdh." in _texte(_daten(blatt, nf.FEHLEND)[0])
    _knopf(blatt, "+10").on_click()
    assert [e.result for e in _eintraege(state)] == [{"hold": [10], "reps": [10, 10]}]

    # Die Notiz wird beim Schließen gespeichert — dasselbe Feld über jedes Neufüllen
    feld = _daten(blatt, nf.NOTIZ)[0]
    assert isinstance(feld, ft.TextField) and feld.visible
    feld.value = "ging gut"
    await _aklick(_daten(blatt, nf.WEITER)[0].on_click)
    assert blatt.open is False
    await _aklick(blatt.on_dismiss, None)
    assert [e.note for e in _eintraege(state)] == ["ging gut"]
    assert state.plan_gezeigt[plan.id] == zweite.id  # „Weiter“ wechselt den Block


async def test_nach_abbrechen_doch_eintragen_und_noch_einmal(umgebung) -> None:
    """Abgebrochen: das Blatt sagt es, „Doch eintragen“ nimmt die gelaufene Zeit — danach ist es
    das Blatt von „gemacht“; „Noch einmal“ startet die Uhr wieder."""
    state, uhr, gurt = umgebung
    u = _halten(state)
    plan = _plan(state, u, _halten(state, "Brücke"))
    item = plan.items[0]
    basis = f"/plan/{plan.id}"
    seite = Seite()
    await _im_fokus(seite, state, uhr, gurt, basis, u, plan, item)
    await _ticken(state, uhr, gurt, 4)
    assert state.einheit is not None and state.einheit.timer is not None
    state.einheit.timer.lauf.abbrechen()
    await _bis_zum_ende(state, uhr, gurt)
    assert _eintraege(state) == []
    seite.views = [plan_view(seite, state, plan)]
    blatt = await _blatt(seite)
    texte = _texte(blatt)
    assert "Planke abgebrochen" in texte
    assert any(t.startswith("nichts eingetragen · gelaufen ") for t in texte)
    assert not _daten(blatt, nf.ERGEBNIS) and not _daten(blatt, nf.FEHLEND)
    assert _daten(blatt, nf.NOTIZ)[0].visible is False  # ohne Eintrag hinge sie an nichts
    _daten(blatt, nf.DOCH)[0].on_click()
    eintraege = _eintraege(state)
    assert len(eintraege) == 1 and eintraege[0].result["hold"]
    texte = _texte(blatt)
    assert "Planke gemacht" in texte and len(_daten(blatt, nf.ERGEBNIS)) == 1
    assert not _daten(blatt, nf.DOCH) and _daten(blatt, nf.NOTIZ)[0].visible is True
    # „Noch einmal“: erst schließt das Blatt, dann startet die Uhr der Übung wieder
    assert vorbei(state)
    await _aklick(_daten(blatt, nf.NOCHMAL)[0].on_click)
    assert vorbei(state)
    await _aklick(blatt.on_dismiss, None)
    await ruhe()
    assert state.einheit is not None and state.einheit.timer is not None
    assert state.uebung_laeufe[u.id] == state.einheit.id
    state.einheit.timer.lauf.abbrechen()
    await _bis_zum_ende(state, uhr, gurt)


async def test_einzeluebung_bekommt_das_blatt_ohne_weiter(umgebung) -> None:
    state, uhr, gurt = umgebung
    u = _halten(state)
    plan = einzel_plan(u)
    basis = f"/training/{u.id}"
    seite = Seite()
    await _im_fokus(seite, state, uhr, gurt, basis, u, None, None)
    await _bis_zum_ende(state, uhr, gurt)
    ansicht = plan_view(seite, state, plan, einzel=True)
    assert navigation.normal(ansicht.route) == basis
    seite.views = [ansicht]
    blatt = await _blatt(seite)
    assert "Planke gemacht" in _texte(blatt) and not _daten(blatt, nf.WEITER)
    assert _daten(blatt, nf.NOCHMAL) and _knopf(blatt, "Schließen")


async def test_wer_schon_woanders_ist_bekommt_kein_blatt(umgebung) -> None:
    state, uhr, gurt = umgebung
    u = _halten(state)
    plan = _plan(state, u, _halten(state, "Brücke"))
    seite = Seite()
    await _im_fokus(seite, state, uhr, gurt, f"/plan/{plan.id}", u, plan, plan.items[0])
    await _bis_zum_ende(state, uhr, gurt)
    plan_view(seite, state, plan)
    seite.views = [SimpleNamespace(route="/verlauf", data=None)]
    for _ in range(100):
        if state.nach_fokus is None:
            break
        await asyncio.sleep(0.01)
    assert state.nach_fokus is None
    assert not [d for d in seite.dialoge if isinstance(d, ft.BottomSheet)]


# -- Streifen und Griffleiste ------------------------------------------------------------------


@pytest.fixture
def page():
    dialoge: list = []
    aufgaben: list = []

    async def push_route(route: str) -> None:
        pass

    return SimpleNamespace(
        route="/",
        views=[],
        width=390,
        dialoge=dialoge,
        aufgaben=aufgaben,
        update=lambda: None,
        show_dialog=dialoge.append,
        pop_dialog=lambda: None,
        push_route=push_route,
        run_task=lambda f, *a: aufgaben.append(f),
    )


def _uebungen(state, anzahl: int) -> list[Exercise]:
    uebungen = [Exercise(name=f"Übung {n + 1}") for n in range(anzahl)]
    for u in uebungen:
        state.uebungen.speichern(u)
    return uebungen


def test_streifen_je_uebung_springt_und_holt_den_gesamtplan(page, state) -> None:
    plan = _plan(state, *_uebungen(state, 3))
    ansicht = plan_view(page, state, plan)
    streifen = _daten(ansicht, planpfeile.STREIFEN)[0]
    stuecke = [x for x in _alle(streifen) if isinstance(x.data, tuple)]
    assert [x.data for x in stuecke] == [(planpfeile.STUECK, it.id) for it in plan.items]
    # die gezeigte ist dicker, nichts ist erledigt
    assert [x.content.height for x in stuecke] == [10, 6, 6]
    assert stuecke[0].tooltip == "1 · Übung 1"
    # Tipp auf ein anderes Stück springt hin, ohne Blatt
    stuecke[2].on_click()
    assert state.plan_gezeigt[plan.id] == plan.items[2].id and not page.dialoge
    streifen = _daten(ansicht, planpfeile.STREIFEN)[0]
    stuecke = [x for x in _alle(streifen) if isinstance(x.data, tuple)]
    assert [x.content.height for x in stuecke] == [6, 6, 10]
    # Tipp auf die gezeigte und auf das Listen-Symbol: der Gesamtplan
    stuecke[2].on_click()
    next(x for x in _alle(streifen) if isinstance(x, ft.IconButton)).on_click()
    assert len(page.dialoge) == 2 and all(isinstance(d, ft.BottomSheet) for d in page.dialoge)
    # Erledigtes ist gefüllt
    session = state.sitzungen.session_fuer(state.profil.id, plan.id, state.heute())
    state.sitzungen.eintrag_fertig(session, state.uebungen.laden(plan.items[0].exercise_id), {})
    ansicht = plan_view(page, state, plan)
    stuecke = [
        x for x in _alle(_daten(ansicht, planpfeile.STREIFEN)[0]) if isinstance(x.data, tuple)
    ]
    assert stuecke[0].content.bgcolor == ft.Colors.PRIMARY
    assert stuecke[0].tooltip == "1 · Übung 1 — erledigt"
    assert stuecke[1].content.bgcolor == ft.Colors.OUTLINE_VARIANT


def test_streifen_mit_vielen_uebungen_oeffnet_nur_den_gesamtplan(page, state) -> None:
    plan = _plan(state, *_uebungen(state, planpfeile.SPRUNG_BIS + 1))
    ansicht = plan_view(page, state, plan)
    stuecke = [
        x for x in _alle(_daten(ansicht, planpfeile.STREIFEN)[0]) if isinstance(x.data, tuple)
    ]
    assert len(stuecke) == planpfeile.SPRUNG_BIS + 1
    gezeigt = state.plan_gezeigt[plan.id]
    stuecke[5].on_click()
    assert state.plan_gezeigt[plan.id] == gezeigt
    assert len(page.dialoge) == 1 and isinstance(page.dialoge[0], ft.BottomSheet)


def test_griffleiste_unten_tippen_und_hochziehen(page, state) -> None:
    plan = _plan(state, *_uebungen(state, 3))
    ansicht = plan_view(page, state, plan)
    griff = _daten(ansicht, plangriff.GRIFF)[0]
    assert isinstance(griff, ft.GestureDetector)
    assert {"Rumpf · 1 von 3", "0 erledigt"} <= set(_texte(griff))
    # die Leiste liegt unter der Liste, als Letztes der Ansicht
    spalte = next(
        x
        for x in _alle(ansicht)
        if isinstance(x, ft.Column) and any(isinstance(k, ft.ListView) for k in x.controls)
    )
    assert griff in list(_alle(spalte.controls[-1])) and spalte.controls[-1].visible
    griff.content.on_click()
    assert len(page.dialoge) == 1 and isinstance(page.dialoge[0], ft.BottomSheet)
    # schnell nach oben gewischt
    griff.on_vertical_drag_end(SimpleNamespace(primary_velocity=-400, local_position=None))
    assert len(page.dialoge) == 2
    # langsam hochgezogen und losgelassen: der Weg zählt
    griff.on_vertical_drag_start(SimpleNamespace(local_position=SimpleNamespace(y=30.0)))
    griff.on_vertical_drag_end(
        SimpleNamespace(primary_velocity=0, local_position=SimpleNamespace(y=-10.0))
    )
    assert len(page.dialoge) == 3
    # nach unten oder kaum bewegt: nichts
    griff.on_vertical_drag_start(SimpleNamespace(local_position=SimpleNamespace(y=30.0)))
    griff.on_vertical_drag_end(
        SimpleNamespace(primary_velocity=200, local_position=SimpleNamespace(y=40.0))
    )
    griff.on_vertical_drag_start(SimpleNamespace(local_position=SimpleNamespace(y=30.0)))
    griff.on_vertical_drag_end(
        SimpleNamespace(primary_velocity=0, local_position=SimpleNamespace(y=20.0))
    )
    assert len(page.dialoge) == 3
    # Nach dem Wechsel nennt sie die neue Stelle
    stuecke = [
        x for x in _alle(_daten(ansicht, planpfeile.STREIFEN)[0]) if isinstance(x.data, tuple)
    ]
    stuecke[1].on_click()
    assert "Rumpf · 2 von 3" in _texte(_daten(ansicht, plangriff.GRIFF)[0])


def test_griffleiste_nur_beim_ueben_mit_mehreren_uebungen(page, state) -> None:
    uebungen = _uebungen(state, 3)
    plan = _plan(state, *uebungen)
    assert not _daten(plan_view(page, state, plan, bearbeiten=True), plangriff.GRIFF)
    einzel = plan_view(page, state, einzel_plan(uebungen[0]), einzel=True)
    assert not _daten(einzel, plangriff.GRIFF) and not _daten(einzel, planpfeile.STREIFEN)
    allein = _plan(state, uebungen[0])
    ansicht = plan_view(page, state, allein)
    assert not _daten(ansicht, plangriff.GRIFF) and not _daten(ansicht, planpfeile.STREIFEN)

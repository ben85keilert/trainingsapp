"""Der Block „Neuigkeiten“ unter „Heute“ (`ui/components/neuigkeiten.py`,
`docs/plan_tutorials.md` §2): Zeilen je Quelle, der Haken legt eine Zeile ab, „Rückgängig“
holt sie zurück; an einem anderen Tag steht der Block nicht. Nur mit flet."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from trainingsapp.core import neuigkeiten as nk  # noqa: E402
from trainingsapp.core.pakete import paket_lesen  # noqa: E402
from trainingsapp.ui.components.neuigkeiten import BLOCK, HAKEN, ZEILE  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402
from trainingsapp.ui.views.tag import tagesansicht  # noqa: E402


@pytest.fixture
def state(tmp_path):
    s = AppState.starten(tmp_path / "app.db")
    yield s
    s.schliessen()


@pytest.fixture
def page():
    p = SimpleNamespace(route="/", views=[], routen=[], dialoge=[])

    async def push_route(route: str) -> None:
        p.routen.append(route)

    p.update = lambda: None
    p.show_dialog = p.dialoge.append
    p.pop_dialog = lambda: None
    p.push_route = push_route
    p.run_task = lambda *_a: None
    return p


def alle(wurzel):
    yield wurzel
    for name in ("content", "controls", "trailing", "leading", "title", "subtitle"):
        kind = getattr(wurzel, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.BaseControl):
                yield from alle(k)


def mit(ansicht, anfang: str) -> list:
    return [c for c in alle(ansicht) if str(getattr(c, "data", "")).startswith(anfang)]


def texte(ansicht) -> list[str]:
    return [str(c.value) for c in alle(ansicht) if isinstance(c, ft.Text) and c.value]


def test_frische_app_zeigt_nur_den_verweis_ohne_ueberschrift(page, state) -> None:
    ansicht = tagesansicht(page, state, state.heute())
    assert len(mit(ansicht, BLOCK)) == 1
    zeilen = [c.data for c in mit(ansicht, ZEILE)]
    assert zeilen[0] == ZEILE + nk.TUTORIAL_SCHLUESSEL
    if len(zeilen) == 1:  # solange `data/neu.toml` zur laufenden Version nichts sagt
        assert "NEUIGKEITEN" not in [t.upper() for t in texte(ansicht)]
    (zeile,) = mit(ansicht, ZEILE + nk.TUTORIAL_SCHLUESSEL)
    asyncio.run(zeile.on_click())
    assert page.routen == [nk.TUTORIAL_ROUTE]


def test_haken_legt_ab_und_rueckgaengig_holt_zurueck(page, state) -> None:
    state.neuigkeiten()  # erster Start: Stand gemerkt
    kopf = {"name": "Qigong", "version": 2, "neuigkeiten": "Neu: Stehen wie ein Baum"}
    inhalt = paket_lesen({"paket": kopf, "exercises": [{"key": "baum", "name": "Baum"}]})
    state.pakete.importieren(inhalt)
    schluessel = f"paket:{inhalt.paket.id}:2"

    ansicht = tagesansicht(page, state, state.heute())
    assert "NEUIGKEITEN" in [t.upper() for t in texte(ansicht)]
    assert "Neu: Stehen wie ein Baum" in texte(ansicht)
    (haken,) = mit(ansicht, HAKEN + schluessel)
    haken.on_click()
    # die Ansicht frischt sich selbst auf: die Zeile ist weg, ohne Neuaufbau von außen
    assert not mit(ansicht, HAKEN + schluessel)
    assert schluessel not in [n.schluessel for n in state.neuigkeiten()]
    meldung = page.dialoge[-1]
    assert isinstance(meldung, ft.SnackBar) and meldung.action.label == "Rückgängig"
    meldung.action.on_click(None)
    assert len(mit(ansicht, HAKEN + schluessel)) == 1
    assert schluessel in [n.schluessel for n in state.neuigkeiten()]


def test_anderer_tag_ohne_block(page, state) -> None:
    gestern = state.heute() - timedelta(days=1)
    ansicht = tagesansicht(page, state, gestern, basis="/tag/x", mit_datum=False)
    assert not mit(ansicht, BLOCK)

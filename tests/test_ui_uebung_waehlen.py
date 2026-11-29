"""Blatt „Übung wählen“ mit Suche und Filter (P234, `components/uebung_waehlen.py`)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from trainingsapp.ui.components import uebung_waehlen as uw  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402


@pytest.fixture
def state(tmp_path):
    s = AppState.starten(tmp_path / "app.db")
    s.neu_zeichnen = lambda: None
    yield s
    s.schliessen()


@pytest.fixture
def page():
    p = SimpleNamespace(route="/", views=[], update=lambda: None, dialoge=[])
    p.show_dialog = p.dialoge.append
    return p


def _alle(c):
    yield c
    for name in ("content", "controls", "title", "subtitle", "leading", "trailing"):
        kind = getattr(c, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.BaseControl):
                yield from _alle(k)


def _schluessel(blatt) -> list[str]:
    """Die Schlüssel der Zeilen im Blatt, in ihrer Reihenfolge."""
    return [
        x.data[1]
        for x in _alle(blatt)
        if isinstance(getattr(x, "data", None), tuple) and x.data[0] == "uebung_waehlen"
    ]


def _daten(c, wert):
    return next(x for x in _alle(c) if getattr(x, "data", None) == wert)


def test_blatt_zeigt_auswahl_zuerst_und_dann_die_uebungen(page, state) -> None:
    uebungen = state.uebungen.alle()
    optionen = uw.aus_katalog(uebungen, [("w", "Was möchtest du halten?")])
    gewaehlt: list[str] = []
    blatt = uw.blatt_oeffnen(page, state, optionen, on_wahl=gewaehlt.append)
    assert page.dialoge == [blatt]
    keys = _schluessel(blatt)
    assert keys[0] == "aus:w"
    assert keys[1:] == [u.id for u in uebungen]
    # Ein Tipp wählt — und gibt den Schlüssel zurück
    _daten(blatt, ("uebung_waehlen", uebungen[2].id)).on_click()
    assert gewaehlt == [uebungen[2].id]


def test_suche_und_filter_schraenken_die_liste_ein(page, state) -> None:
    uebungen = state.uebungen.alle()
    planke = next(u for u in uebungen if u.name.startswith("Planke"))
    blatt = uw.blatt_oeffnen(page, state, uw.aus_katalog(uebungen), on_wahl=lambda _k: None)
    suche = _daten(blatt, "uebung_waehlen_suche")
    suche.value = "plank"
    suche.on_change(SimpleNamespace(control=suche))
    assert planke.id in _schluessel(blatt)
    assert len(_schluessel(blatt)) < len(uebungen)
    # Der Filter des Blatts liegt im AppState: Region, die die Planke nicht hat — nichts passt
    suche.value = ""
    suche.on_change(SimpleNamespace(control=suche))
    andere = next(r for r in state.uebungen.regionen() if r not in planke.regionen)
    state.kurs_uebung_filter.regionen.add(andere)
    blatt2 = uw.blatt_oeffnen(page, state, uw.aus_katalog(uebungen), on_wahl=lambda _k: None)
    assert planke.id not in _schluessel(blatt2)
    assert all(andere in u.regionen for u in uebungen if u.id in _schluessel(blatt2))


def test_feld_wie_ein_auswahlfeld(page, state) -> None:
    uebungen = state.uebungen.alle()
    optionen = [
        *uw.aus_katalog(uebungen),
        uw.Wahl("alt", "Alte Übung (archiviert)", im_blatt=False),
    ]
    feld = uw.Uebungsfeld(page, state, optionen, "alt", label="Übung", data="x")
    assert feld.value == "alt" and "Alte Übung (archiviert)" in [
        str(x.value) for x in _alle(feld) if isinstance(x, ft.Text)
    ]
    gemeldet: list[object] = []
    feld.on_select = gemeldet.append
    feld.oeffnen()
    blatt = page.dialoge[-1]
    assert "alt" not in _schluessel(blatt)  # nur im Feld, nicht zum Wählen
    _daten(blatt, ("uebung_waehlen", uebungen[0].id)).on_click()
    assert feld.value == uebungen[0].id and gemeldet == [None]
    # Ein unbekannter Schlüssel ändert nichts
    feld.waehlen("gibt-es-nicht")
    assert feld.value == uebungen[0].id

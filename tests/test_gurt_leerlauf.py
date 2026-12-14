"""Den Gurt nach einer Pause ohne Messung trennen (Ben, 14.12.2026: „Wenn nicht gemessen wird,
soll nach einer Pause von voreingestellten 10 Minuten der Gurt automatisch getrennt werden, damit
die Batterie geschont wird.“) — `core/gurt_leerlauf.py`, `Messlauf.in_gebrauch`,
`ui/gurt_leerlauf.py`, die Wahl unter Einstellungen → HRV-Messung."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from attrappen import Gurt, Uhr
from trainingsapp.devices.messlauf import Messlauf

ft = pytest.importorskip("flet")

from trainingsapp.ui import gurt_leerlauf as gl  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402


@pytest.fixture
def state(tmp_path):
    state = AppState.starten(tmp_path / "app.db")
    state.neu_zeichnen = lambda: None
    yield state
    state.schliessen()


class _Lauf:
    """Ein verbundener Messlauf, den niemand braucht — bis man ``in_gebrauch`` setzt."""

    def __init__(self) -> None:
        self.verbunden = True
        self.in_gebrauch = False
        self.geraet_name = "Polar H10 TEST"
        self.quelle = SimpleNamespace(protokoll=[])
        self.getrennt = 0

    async def trennen(self) -> None:
        self.getrennt += 1
        self.verbunden = False


class _Seite:
    def __init__(self, route: str = "/") -> None:
        self.views = [SimpleNamespace(route=route)]
        self.dialoge: list = []
        self._dialogs = SimpleNamespace(controls=[])

    def show_dialog(self, d) -> None:
        self.dialoge.append(d)


def _uhr(schritt_s: float, nach: int | None = None, stopp=None):
    """Eine Uhr, die bei jedem Blick ``schritt_s`` weiterspringt; nach ``nach`` Blicken
    ruft sie ``stopp`` (damit ein Wächter ohne Trennen endet)."""
    stand = {"t": 0.0, "n": 0}

    def jetzt() -> float:
        stand["n"] += 1
        if nach is not None and stand["n"] > nach and stopp is not None:
            stopp()
        stand["t"] += schritt_s
        return stand["t"]

    return jetzt


async def test_nach_zehn_minuten_ohne_messung_getrennt(state) -> None:
    lauf = _Lauf()
    state.messlauf = lauf
    seite = _Seite("/verlauf")
    assert state.hrv_einstellungen().gurt_trennen_min == 10  # die Vorgabe
    await asyncio.wait_for(gl.wachen(seite, state, lauf, takt_s=0, uhr=_uhr(60.0)), 5)
    assert lauf.getrennt == 1 and state.messlauf is None
    (meldung,) = seite.dialoge
    assert isinstance(meldung, ft.SnackBar) and "10 min ohne Messung" in meldung.content.value
    assert any("ohne Messung" in z for z in lauf.quelle.protokoll)


async def test_eine_messung_haelt_die_verbindung(state) -> None:
    """Aufnahme, Zählen, Vorabtest (am Messlauf) — die Pause beginnt nie."""
    lauf = _Lauf()
    lauf.in_gebrauch = True
    state.messlauf = lauf
    stopp = lambda: setattr(state, "messlauf", None)  # noqa: E731
    uhr = _uhr(600.0, nach=20, stopp=stopp)
    await asyncio.wait_for(gl.wachen(_Seite("/verlauf"), state, lauf, takt_s=0, uhr=uhr), 5)
    assert lauf.getrennt == 0


async def test_jeder_gebrauch_beginnt_die_pause_von_vorn(state) -> None:
    lauf = _Lauf()
    state.messlauf = lauf
    blicke = {"n": 0}

    def uhr() -> float:
        blicke["n"] += 1
        lauf.in_gebrauch = blicke["n"] == 8  # nach 7 min einmal gebraucht
        return blicke["n"] * 60.0

    await asyncio.wait_for(gl.wachen(_Seite("/verlauf"), state, lauf, takt_s=0, uhr=uhr), 5)
    # Pause ab Blick 9 (9 min), getrennt bei 19 min — nicht schon bei 10
    assert lauf.getrennt == 1 and blicke["n"] == 19


async def test_live_ansicht_vor_augen_zaehlt_als_messen(state) -> None:
    lauf = _Lauf()
    state.messlauf = lauf
    stopp = lambda: setattr(state, "messlauf", None)  # noqa: E731
    await asyncio.wait_for(
        gl.wachen(_Seite("/live"), state, lauf, takt_s=0, uhr=_uhr(600.0, 20, stopp)), 5
    )
    assert lauf.getrennt == 0
    # Der Reiter „Messung“ → „Live“ der Hauptansicht ebenso; Display aus: nicht mehr
    seite = _Seite("/")
    state.reiter, state.messung_tab = "messung", 0
    assert gl.live_vor_augen(seite, state)
    state.messung_tab = 2  # Aufzeichnungen
    assert not gl.live_vor_augen(seite, state)
    state.messung_tab = 0
    state.im_vordergrund = False
    assert not gl.live_vor_augen(seite, state)
    assert not gl.live_vor_augen(_Seite("/live"), state)


async def test_nie_trennt_nie_und_eine_aenderung_gilt_sofort(state) -> None:
    lauf = _Lauf()
    state.messlauf = lauf
    e = state.hrv_einstellungen()
    e.gurt_trennen_min = 0
    state.hrv_einstellungen_setzen(e)
    blicke = {"n": 0}

    def uhr() -> float:
        blicke["n"] += 1
        if blicke["n"] == 30:  # nach einer halben Stunde auf 5 min gestellt
            e.gurt_trennen_min = 5
            state.hrv_einstellungen_setzen(e)
        return blicke["n"] * 60.0

    await asyncio.wait_for(gl.wachen(_Seite("/verlauf"), state, lauf, takt_s=0, uhr=uhr), 5)
    assert lauf.getrennt == 1 and blicke["n"] == 36  # 5 min nach dem ersten Blick mit Grenze


async def test_ohne_meldung_bei_offenem_dialog_und_endet_mit_der_verbindung(state) -> None:
    lauf = _Lauf()
    state.messlauf = lauf
    seite = _Seite("/verlauf")
    seite._dialogs.controls.append(SimpleNamespace(open=True))  # ein Blatt ist offen
    await asyncio.wait_for(gl.wachen(seite, state, lauf, takt_s=0, uhr=_uhr(60.0)), 5)
    assert lauf.getrennt == 1 and seite.dialoge == []
    # Von Hand getrennt oder ein anderer Messlauf: der Wächter geht still
    anderer = _Lauf()
    anderer.verbunden = False
    state.messlauf = anderer
    await asyncio.wait_for(gl.wachen(seite, state, anderer, takt_s=0, uhr=_uhr(60.0)), 5)
    assert anderer.getrennt == 0


async def test_messlauf_weiss_ob_er_gebraucht_wird(tmp_path) -> None:
    uhr = Uhr()
    gurt = Gurt(uhr)
    lauf = Messlauf(gurt, jetzt_utc=uhr.utc, backup_basis=tmp_path, subject_id="p")
    await lauf.verbinden("gurt", "Polar H10 TEST")
    lesen = asyncio.create_task(lauf.laufen())
    try:
        assert lauf.verbunden and not lauf.in_gebrauch  # verbunden, aber niemand misst
        lauf.acc_anfordern("zaehlen", 50, 8)
        assert lauf.in_gebrauch
        lauf.acc_freigeben("zaehlen")
        assert not lauf.in_gebrauch
        lauf.aufnahme_starten()
        assert lauf.in_gebrauch
    finally:
        await lauf.trennen()
        await asyncio.wait_for(lesen, 5)


def test_wahl_in_den_einstellungen(tmp_path) -> None:
    from trainingsapp.ui.views.einstellungen_hrv import einstellungen_hrv

    state = AppState.starten(tmp_path / "app.db")
    seite = SimpleNamespace(
        route="/einstellungen/hrv",
        update=lambda: None,
        show_dialog=lambda *_: None,
        pop_dialog=lambda: None,
    )
    try:
        ansicht = einstellungen_hrv(seite, state)

        def alle(x, gesehen=None):
            gesehen = gesehen if gesehen is not None else set()
            if not isinstance(x, ft.Control) or id(x) in gesehen:
                return []
            gesehen.add(id(x))
            out = [x]
            for name in ("controls", "content"):
                wert = getattr(x, name, None)
                for k in wert if isinstance(wert, list) else [wert]:
                    out += alle(k, gesehen)
            return out

        (wahl,) = [c for c in alle(ansicht) if getattr(c, "data", None) == "gurt_trennen"]
        assert wahl.value == "10"
        assert [o.text for o in wahl.options] == [
            "nie",
            "nach 5 min",
            "nach 10 min",
            "nach 20 min",
            "nach 30 min",
            "nach 60 min",
        ]
        wahl.on_select(SimpleNamespace(control=SimpleNamespace(value="30")))
        assert state.hrv_einstellungen().gurt_trennen_min == 30
    finally:
        state.schliessen()

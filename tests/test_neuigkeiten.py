"""Neuigkeiten auf der Startseite (`core/neuigkeiten.py`, `docs/plan_tutorials.md` §2): die
Quellen, das Wegklicken je Schlüssel und was der Zustand daraus macht. Ohne flet."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from trainingsapp.config import app_version
from trainingsapp.core import neuigkeiten as nk
from trainingsapp.core.pakete import paket_lesen
from trainingsapp.data.repositories import SettingRepo
from trainingsapp.ui.state import AppState


def paket(pid: str, name: str, version: int | None, text: str, **mehr) -> SimpleNamespace:
    werte = {"entfernt": None, "deaktiviert": None, "privat": False}
    return SimpleNamespace(id=pid, name=name, version=version, neuigkeiten=text, **(werte | mehr))


def test_pakete_private_zuerst_und_nur_mit_text_und_version() -> None:
    zeilen = nk.aus_paketen(
        [
            paket("a", "Standard", 900, "Neu: Kurs „Atem“"),
            paket("b", "Mein Programm", 4, "Brücke jetzt mit Halten.", privat=True),
            paket("c", "Ohne Text", 3, ""),
            paket("d", "Ohne Version", None, "x"),
            paket("e", "Entfernt", 2, "x", entfernt=object()),
            paket("f", "Aus", 2, "x", deaktiviert=object()),
        ]
    )
    assert [(n.art, n.schluessel) for n in zeilen] == [
        (nk.MITTEILUNG, "paket:b:4"),
        (nk.PAKET, "paket:a:900"),
    ]
    assert zeilen[0].titel == "Mein Programm · Version 0.0.4"
    assert zeilen[1].ziel == "/einstellungen/pakete/a"


def test_neue_pakete_nennen_inhalt_wenn_die_beschreibung_fehlt() -> None:
    e = SimpleNamespace(
        id="x", name="Rücken", beschreibung="", neuigkeiten="", kurse=1, uebungen=12
    )
    (zeile,) = nk.neue_pakete([e])
    assert (zeile.schluessel, zeile.text) == ("neu:x", "1 Kurs · 12 Übungen")
    assert zeile.ziel == "/einstellungen/updates"


def test_wegklicken_gilt_je_stand() -> None:
    alt = nk.Neuigkeit("paket:a:1", nk.PAKET, "A", "alt")
    neu = nk.Neuigkeit("paket:a:2", nk.PAKET, "A", "neu")
    weg = nk.weg_lesen(nk.weg_merken([], ["paket:a:1"]))
    assert nk.offene([alt], weg) == []
    assert nk.offene([neu], weg) == [neu]  # die höhere Version erscheint wieder


def test_weg_merken_behaelt_nur_die_juengsten() -> None:
    viele = [f"k{i}" for i in range(nk.WEG_GRENZE + 5)]
    gemerkt = nk.weg_lesen(nk.weg_merken([], viele))
    assert len(gemerkt) == nk.WEG_GRENZE and gemerkt[-1] == viele[-1] and "k0" not in gemerkt


def test_datei_der_app_versionen_ist_lesbar_und_eindeutig() -> None:
    roh = nk.NEU_DATEI.read_text(encoding="utf-8")
    versionen = re.findall(r'^version = "([^"]+)"', roh, flags=re.M)
    assert versionen and len(versionen) == len(set(versionen))
    texte = nk.app_texte()
    assert set(texte) == set(versionen) and all(texte.values())


def test_kaputte_datei_kostet_nichts(tmp_path: Path) -> None:
    datei = tmp_path / "neu.toml"
    datei.write_text("[[version]\n", encoding="utf-8")
    assert nk.app_texte(datei) == {} and nk.app_texte(tmp_path / "fehlt.toml") == {}


def _paket(version: int, text: str) -> dict:
    kopf = {"name": "Qigong", "version": version, "neuigkeiten": text}
    return {"paket": kopf, "exercises": [{"key": "baum", "name": "Stehen wie ein Baum"}]}


@pytest.fixture
def state(tmp_path):
    s = AppState.starten(tmp_path / "app.db")
    yield s
    s.schliessen()


def test_erster_start_zeigt_den_verweis_aber_keine_alten_pakettexte(state) -> None:
    """„Standard“ bringt Neuigkeiten zu seiner Version mit — eine frische Installation
    beginnt trotzdem nur mit dem Verweis auf die Tutorials (und der Zeile der App, wenn die
    Datei zur laufenden Version etwas sagt)."""
    assert state.einstellungen.lesen(SettingRepo.NEUIGKEITEN_WEG) is None
    arten = [n.art for n in state.neuigkeiten()]
    assert arten[0] == nk.TUTORIAL and nk.PAKET not in arten
    assert set(arten) <= {nk.TUTORIAL, nk.APP}
    assert state.einstellungen.lesen(SettingRepo.NEUIGKEITEN_WEG) is not None


def test_paket_mit_neuer_version_erscheint_und_laesst_sich_wegklicken(state) -> None:
    state.neuigkeiten()  # der erste Start merkt den Stand
    state.pakete.importieren(paket_lesen(_paket(2, "Neu: Kurs X")))
    (zeile,) = [n for n in state.neuigkeiten() if n.art == nk.PAKET]
    assert zeile.text == "Neu: Kurs X"
    state.neuigkeit_weg(zeile.schluessel)
    assert not [n for n in state.neuigkeiten() if n.art == nk.PAKET]
    state.neuigkeit_zurueck(zeile.schluessel)
    assert [n.schluessel for n in state.neuigkeiten() if n.art == nk.PAKET] == [zeile.schluessel]


def test_text_gehoert_zur_version_und_ueberlebt_das_einspielen(state) -> None:
    """Migration 076: Bis dahin war der Text nach dem Einspielen weg — die Startseite hätte
    nie eine Paketzeile gezeigt."""
    state.neuigkeiten()
    inhalt = paket_lesen(_paket(1, "Erste Fassung"))
    state.pakete.importieren(inhalt)
    pid = inhalt.paket.id
    assert [n.text for n in state.neuigkeiten() if n.art == nk.PAKET] == ["Erste Fassung"]
    state.neuigkeit_weg(f"paket:{pid}:1")
    state.pakete.importieren(paket_lesen(_paket(2, "")))  # eine Version ohne Text
    assert not [n for n in state.neuigkeiten() if n.art == nk.PAKET]
    state.pakete.importieren(paket_lesen(_paket(3, "Dritte Fassung")))
    assert [n.schluessel for n in state.neuigkeiten() if n.art == nk.PAKET] == [f"paket:{pid}:3"]


def test_haken_am_verweis_stellt_den_schalter_aus(state) -> None:
    assert state.tutorials_startseite()
    state.neuigkeit_weg(nk.TUTORIAL_SCHLUESSEL)
    assert not state.tutorials_startseite()
    assert nk.TUTORIAL not in [n.art for n in state.neuigkeiten()]
    state.neuigkeit_zurueck(nk.TUTORIAL_SCHLUESSEL)
    assert state.neuigkeiten()[0].art == nk.TUTORIAL


def test_benachrichtigung_aus_laesst_nur_den_verweis(state) -> None:
    state.neuigkeiten()
    state.pakete.importieren(paket_lesen(_paket(1, "Neu")))
    assert nk.PAKET in [n.art for n in state.neuigkeiten()]
    state.benachrichtigung_setzen("aus")
    assert [n.art for n in state.neuigkeiten()] == [nk.TUTORIAL]


def test_neue_pakete_der_quellen_nur_mit_alles(state) -> None:
    eintrag = SimpleNamespace(
        id="neu1", name="Rücken", beschreibung="Zwölf Übungen", neuigkeiten="", kurse=0, uebungen=12
    )
    state.updates = SimpleNamespace(pruefung=SimpleNamespace(neue=[eintrag]))
    assert nk.NEU not in [n.art for n in state.neuigkeiten()]  # Vorgabe „Nur Updates“
    state.benachrichtigung_setzen("alles")
    assert [n.schluessel for n in state.neuigkeiten() if n.art == nk.NEU] == ["neu:neu1"]


def test_zeile_der_app_nur_wenn_die_datei_die_version_kennt(state) -> None:
    version = app_version()[0]
    erwartet = [f"app:{version}"] if version in nk.app_texte() else []
    assert [n.schluessel for n in state.neuigkeiten() if n.art == nk.APP] == erwartet

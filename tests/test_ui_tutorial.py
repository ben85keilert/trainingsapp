"""Tutorials in der laufenden App (`ui/tutorial.py`, `docs/plan_tutorials.md` §4–§6): Start und
Ende tauschen den Zustand und lassen die Daten der Person unberührt; jeder Ankerpunkt der
mitgelieferten Dateien meldet sich an seinem Ort an; Rahmen, Band und Lichtkegel. Nur mit flet."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from trainingsapp import config  # noqa: E402
from trainingsapp.core import tutorial as tu  # noqa: E402
from trainingsapp.core.models import DayNote  # noqa: E402
from trainingsapp.data.repositories import SettingRepo  # noqa: E402
from trainingsapp.ui import tutorial as tutorial_ui  # noqa: E402
from trainingsapp.ui.app import hauptansicht  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402
from trainingsapp.ui.tutorial_daten import PROFILNAME  # noqa: E402
from trainingsapp.ui.views.einstellungen import MENUE, einstellungen  # noqa: E402
from trainingsapp.ui.views.tutorials import (  # noqa: E402
    ROUTE,
    SCHALTER,
    START,
    tutorials_view,
)

#: Wer baut die Ansicht einer Route? Ein Tutorial an einem neuen Ort trägt seinen Bauer hier ein
#: — sonst prüft niemand, ob seine Ankerpunkte dort wirklich angemeldet werden.
ORTE = {"/": hauptansicht}


@pytest.fixture(autouse=True)
def eigener_cache(tmp_path, monkeypatch):
    """Die Beispieldaten in den Ordner des Tests — parallel laufende Tests teilten sonst einen."""
    monkeypatch.setenv("FLET_APP_STORAGE_TEMP", str(tmp_path / "cache"))
    monkeypatch.setattr(tutorial_ui, "DIALOG_S", 0)
    yield
    config.datenverzeichnis_umleiten(None)


@pytest.fixture
def state(tmp_path):
    s = AppState.starten(tmp_path / "app.db")
    yield s
    with_tutorial = s.tutorial
    if with_tutorial is not None:
        with_tutorial.demo.schliessen()
        s.__dict__.update(with_tutorial.echt)
    s.schliessen()


@pytest.fixture
def page(state):
    """Stellvertreter mit dem Ablauf von `app.zeige_route`: vor dem Bauen, bauen, danach."""
    p = SimpleNamespace(
        route="/", views=[], overlay=[], dialoge=[], aufgaben=[], width=412, height=860
    )
    p.update = lambda: None
    p.show_dialog = lambda d: (p.dialoge.append(d), setattr(d, "open", True))
    p.pop_dialog = lambda: None
    p.run_task = lambda f, *a: p.aufgaben.append(f(*a))

    def zeichnen() -> None:
        tutorial_ui.vor_dem_bauen(p, state)
        p.views = [ORTE[p.route](p, state)] if p.route in ORTE else [ft.View(route=p.route)]
        tutorial_ui.nach_dem_bauen(p, state)

    async def push_route(route: str) -> None:
        p.route = route
        zeichnen()

    p.push_route = push_route
    p.zeichnen = zeichnen
    state.neu_zeichnen = zeichnen
    yield p
    for aufgabe in p.aufgaben:  # was ein Test nicht abgeholt hat
        aufgabe.close()


def alle(wurzel):
    yield wurzel
    for name in (
        "content",
        "controls",
        "trailing",
        "leading",
        "appbar",
        "title",
        "subtitle",
        "actions",
        "navigation_bar",
        "floating_action_button",
    ):
        kind = getattr(wurzel, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.BaseControl):
                yield from alle(k)


def marken(page, marke: str) -> list:
    wurzeln = [*page.views, *page.overlay, *page.dialoge]
    return [c for w in wurzeln for c in alle(w) if getattr(c, "data", None) == marke]


def texte(wurzel) -> str:
    """Alle Texte, klein geschrieben — der Kopf des Bands steht in Großbuchstaben."""
    return " | ".join(
        str(c.value).lower() for c in alle(wurzel) if isinstance(c, ft.Text) and c.value is not None
    )


def knopf(wurzel, name: str):
    for c in alle(wurzel):
        arten = ft.Button | ft.FilledButton | ft.OutlinedButton | ft.TextButton
        if isinstance(c, arten) and c.content == name:
            return c
    raise AssertionError(f"Knopf „{name}“ fehlt in: {texte(wurzel)}")


def lauf(coro):
    return asyncio.run(coro)


def _anzahl(state, tabelle: str) -> int:
    assert tabelle in ("session_entry", "day_note")
    return state.con.execute(f"SELECT COUNT(*) FROM {tabelle}").fetchone()[0]


def startseite() -> tu.Tutorial:
    return next(t for t in tu.laden() if t.id == "startseite")


# ---------------------------------------------------------------------------
# Start und Ende
# ---------------------------------------------------------------------------


def test_start_wechselt_auf_beispieldaten_und_ende_stellt_alles_wieder_her(page, state) -> None:
    eigene_db = state.con
    eigenes_profil = state.profil.id
    vorher = (_anzahl(state, "session_entry"), _anzahl(state, "day_note"))
    page.route = "/einstellungen/tutorials"

    assert lauf(tutorial_ui.starten(page, state, startseite())) is None
    t = state.tutorial
    assert t is not None and state.con is not eigene_db
    assert state.profil.name == PROFILNAME and page.route == "/"
    assert config.datenverzeichnis() == t.ordner and (t.ordner / "trainingsapp.db").exists()
    assert _anzahl(state, "session_entry") > 0, "Beispieldaten fehlen"
    assert not state.neuigkeiten(), "kein Block „Neuigkeiten“ in den Beispieldaten"

    # was die Person im Tutorial anlegt, landet in den Beispieldaten
    state.tagesnotizen.speichern(
        DayNote(subject_id=state.profil.id, date=state.heute(), text="nur zum Ausprobieren")
    )
    lauf(tutorial_ui.beenden(page, state, fertig=False))

    assert state.tutorial is None and state.con is eigene_db
    assert state.profil.id == eigenes_profil and page.route == "/einstellungen/tutorials"
    assert not config.datenverzeichnis_umgeleitet() and not t.ordner.exists()
    assert (_anzahl(state, "session_entry"), _anzahl(state, "day_note")) == vorher
    assert not page.overlay and state.tutorials_gesehen() == set()


def test_durchgehen_bis_fertig_merkt_das_tutorial(page, state) -> None:
    tutorial = startseite()
    lauf(tutorial_ui.starten(page, state, tutorial))
    for i in range(len(tutorial.schritte)):
        (band,) = marken(page, tutorial_ui.BAND)
        assert f"schritt {i + 1} von {len(tutorial.schritte)}" in texte(band)
        letzter = i == len(tutorial.schritte) - 1
        lauf(knopf(band, "Fertig" if letzter else "Weiter").on_click())
    assert state.tutorial is None and state.tutorials_gesehen() == {"startseite"}
    assert state.einstellungen.lesen(SettingRepo.TUTORIALS_GESEHEN)


def test_kein_start_solange_etwas_laeuft(page, state) -> None:
    state.timer = object()
    grund = lauf(tutorial_ui.starten(page, state, startseite()))
    state.timer = None
    assert grund is not None and "eine Uhr" in grund
    assert state.tutorial is None and not config.datenverzeichnis_umgeleitet()


def test_reste_eines_abgebrochenen_tutorials_gehen_beim_start_der_app(page, state) -> None:
    ordner = config.tutorialverzeichnis()
    (ordner / "Messungen").mkdir(parents=True)
    tutorial_ui.aufraeumen()
    assert not ordner.exists()
    # … aber nie, solange in diesem Prozess eines läuft
    lauf(tutorial_ui.starten(page, state, startseite()))
    tutorial_ui.aufraeumen()
    assert state.tutorial.ordner.exists()


def test_tutorialordner_liegt_nie_im_datenverzeichnis(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("FLET_APP_STORAGE_TEMP")
    monkeypatch.setenv("TRAININGSAPP_DATA_DIR", str(tmp_path / "a"))
    a = config.tutorialverzeichnis()
    monkeypatch.setenv("TRAININGSAPP_DATA_DIR", str(tmp_path / "b"))
    assert a != config.tutorialverzeichnis()  # zwei Apps räumen einander nichts weg
    assert tmp_path not in a.parents


# ---------------------------------------------------------------------------
# Ankerpunkte, Rahmen, Band
# ---------------------------------------------------------------------------


def test_jeder_ankerpunkt_der_dateien_meldet_sich_an_seinem_ort(page, state) -> None:
    for tutorial in tu.laden():
        lauf(tutorial_ui.starten(page, state, tutorial))
        for i, schritt in enumerate(tutorial.schritte):
            stelle = f"{tutorial.id}, Schritt {i + 1}"
            assert page.route in ORTE, f"{stelle}: für {page.route} fehlt der Bauer in ORTE"
            if schritt.anker:
                assert schritt.anker in state.tutorial_anker, f"{stelle}: {schritt.anker} fehlt"
                # ohne die Erweiterung flet_lage: immer der Rahmen um das Ziel
                (rahmen,) = marken(page, tutorial_ui.RAHMEN)
                assert rahmen.ignore_interactions, stelle
            assert len(marken(page, tutorial_ui.BAND)) == 1, stelle
            lauf(tutorial_ui.weiter(page, state))
        assert state.tutorial is None


def test_rahmen_verschwindet_mit_dem_tutorial(page, state) -> None:
    page.zeichnen()
    assert not marken(page, tutorial_ui.RAHMEN) and "heute.kopf" in state.tutorial_anker
    lauf(tutorial_ui.starten(page, state, startseite()))
    assert marken(page, tutorial_ui.RAHMEN)
    lauf(tutorial_ui.beenden(page, state, fertig=False))
    page.route = "/"
    page.zeichnen()
    assert not marken(page, tutorial_ui.RAHMEN) and not marken(page, tutorial_ui.BAND)


def test_band_haelt_abstand_zum_runden_knopf(page, state) -> None:
    """`page.overlay` liegt im Körper der Ansicht, der runde Knopf darüber — und eine Meldung
    unten schiebt ihn hoch (Web-Foto 21.12.2026: „Weiter“ lag unter „Nachtragen“)."""
    lauf(tutorial_ui.starten(page, state, startseite()))
    assert page.views[-1].floating_action_button is not None
    (overlay,) = page.overlay
    assert overlay.bottom == tutorial_ui.KNOPF_PX >= 56 + 16 + 48
    state.tutorial.band = tu.OBEN
    page.zeichnen()
    (overlay,) = page.overlay
    assert overlay.top == tutorial_ui.RAND_PX and overlay.bottom is None


def test_schritt_mit_weiter_geht_von_selbst_wenn_die_person_ankommt(page, state) -> None:
    roh = {
        "id": "x",
        "titel": "X",
        "minuten": 1,
        "schritt": [
            {"text": "Öffne die Einstellungen", "art": "rahmen", "weiter": "/einstellungen"},
            {"text": "Da bist du", "route": "/einstellungen"},
        ],
    }
    lauf(tutorial_ui.starten(page, state, tu.lesen(roh)))
    assert state.tutorial.lauf.index == 0
    lauf(page.push_route("/einstellungen"))  # die Person tippt auf das Zahnrad
    assert state.tutorial.lauf.index == 1
    assert "schritt 2 von 2" in texte(marken(page, tutorial_ui.BAND)[0])


# ---------------------------------------------------------------------------
# Lichtkegel (mit der Erweiterung flet_lage)
# ---------------------------------------------------------------------------


class Lage:
    """Statt der Erweiterung: jedes Ziel an derselben Stelle, die Fläche ist der Bildschirm."""

    def __init__(self, antwortet: bool = True) -> None:
        self.antwortet = antwortet
        self.gefragt: list[int] = []

    async def messen(self, controls, *, zeigen=False):
        self.gefragt.append(len(controls))
        if not self.antwortet:
            raise TimeoutError
        return [
            (0.0, 0.0, 412.0, 860.0)
            if getattr(c, "data", None) == tutorial_ui.KEGEL
            else (12.0, 60.0, 388.0, 46.0)
            for c in controls
        ]


async def _aufgaben(page) -> None:
    while page.aufgaben:
        await page.aufgaben.pop(0)


def test_lichtkegel_ist_ein_dialog_ueber_alles_mit_loch_und_blase(page, state) -> None:
    state.lage = Lage()

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await _aufgaben(page)
        (dialog,) = page.dialoge
        assert isinstance(dialog, ft.AlertDialog) and dialog.modal and dialog.open
        assert dialog.inset_padding == 0 and dialog.bgcolor == ft.Colors.TRANSPARENT
        # kein Rahmen, kein Band im Körper: die App ist gesperrt, die Blase trägt die Knöpfe
        assert not page.overlay and not marken(page, tutorial_ui.RAHMEN)
        assert len(marken(page, tutorial_ui.LOCH)) == 1
        (blase,) = marken(page, tutorial_ui.BAND)
        assert "schritt 1 von 10" in texte(blase)

        # Schritt 2 liegt auf derselben Ansicht: derselbe Dialog, neues Loch — nichts baut neu
        ansicht = page.views[-1]
        await knopf(blase, "Weiter").on_click()
        await _aufgaben(page)
        assert page.dialoge == [dialog] and dialog.open and page.views[-1] is ansicht
        assert "schritt 2 von 10" in texte(marken(page, tutorial_ui.BAND)[0])

        # Schritt 4 ist zum Ausprobieren: der Dialog geht zu, Rahmen und Band kommen
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        assert state.tutorial.lauf.schritt.art == tu.RAHMEN
        assert not dialog.open and len(page.overlay) == 1 and marken(page, tutorial_ui.RAHMEN)

        await tutorial_ui.beenden(page, state, fertig=False)
        assert all(not d.open for d in page.dialoge)

    lauf(ablauf())


def test_antwortet_die_erweiterung_nicht_bleibt_die_app_bedienbar(page, state) -> None:
    state.lage = Lage(antwortet=False)

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await _aufgaben(page)
        assert all(not d.open for d in page.dialoge), "ein leerer Schleier sperrte die App"
        assert len(page.overlay) == 1 and marken(page, tutorial_ui.RAHMEN)
        assert state.lage.gefragt[:2] == [2, 2]  # ein zweiter Versuch, dann der Rahmen
        # der nächste Lichtkegel-Schritt versucht es wieder
        await tutorial_ui.weiter(page, state)
        assert state.tutorial.zeichnet(True) == tu.KEGEL
        await _aufgaben(page)
        assert state.tutorial.zeichnet(True) == tu.RAHMEN and len(page.overlay) == 1

    lauf(ablauf())


def test_weggedrueckter_lichtkegel_wird_zum_rahmen(page, state) -> None:
    """Die Zurück-Taste schließt einen Dialog — das Tutorial stünde sonst ohne Knöpfe da."""
    state.lage = Lage()

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await _aufgaben(page)
        (dialog,) = page.dialoge
        dialog.open = False  # Flutter hat ihn geschlossen
        await dialog.on_dismiss(None)
        await _aufgaben(page)
        assert state.tutorial is not None and state.tutorial.dialog is None
        assert len(page.overlay) == 1 and marken(page, tutorial_ui.RAHMEN)
        assert page.dialoge == [dialog]

    lauf(ablauf())


# ---------------------------------------------------------------------------
# Einstellungen und Seite „Tutorials“
# ---------------------------------------------------------------------------


def test_einstellungen_zeigen_die_tutorials_ganz_oben(page, state) -> None:
    assert MENUE[0].route == ROUTE == "/einstellungen/tutorials"
    page.route = "/einstellungen"
    erste = next(
        c for c in alle(einstellungen(page, state, ft.UrlLauncher())) if isinstance(c, ft.ListTile)
    )
    assert erste.data == ROUTE and "1 rundgang" in texte(erste) and "1 neu" in texte(erste)
    state.tutorial_gesehen_merken("startseite")
    state.tutorials_startseite_setzen(False)
    assert MENUE[0].untertitel(state) == "1 Rundgang mit Beispieldaten · nicht auf der Startseite"


def test_schalter_auf_der_seite_stellt_den_verweis_der_startseite(page, state) -> None:
    page.route = ROUTE
    (schalter,) = [
        c for c in alle(tutorials_view(page, state)) if getattr(c, "data", None) == SCHALTER
    ]
    assert schalter.value is True
    schalter.value = False
    schalter.on_change(SimpleNamespace(control=schalter))
    assert not state.tutorials_startseite()
    assert "tutorials" not in [n.schluessel for n in state.neuigkeiten()]
    # im Tutorial schriebe er in die Beispieldaten: dort fehlt er
    lauf(tutorial_ui.starten(page, state, startseite()))
    assert not [
        c for c in alle(tutorials_view(page, state)) if getattr(c, "data", None) == SCHALTER
    ]


def test_browserspeicher_bleibt_beim_tausch_und_beispieldaten_liegen_ausserhalb(
    page, state
) -> None:
    """Web-Fassung (`docs/web_abzweigungen.toml`): Der Speicher im Browser gleicht das
    Datenverzeichnis mit der IndexedDB ab — er gehört der Sitzung, nicht den Beispieldaten,
    und die Beispieldaten liegen nicht in dem Ordner, den er abgleicht."""
    speicher = object()
    eigener_ordner = config.datenverzeichnis()
    state.browserspeicher = speicher
    lauf(tutorial_ui.starten(page, state, startseite()))
    assert state.browserspeicher is speicher
    assert eigener_ordner not in state.tutorial.ordner.parents
    lauf(tutorial_ui.beenden(page, state, fertig=False))
    assert state.browserspeicher is speicher


def test_seite_tutorials_startet_und_nennt_den_grund_wenn_nicht(page, state) -> None:
    page.route = "/einstellungen/tutorials"
    ansicht = tutorials_view(page, state)
    assert "beispieldaten" in texte(ansicht)
    (start,) = [c for c in alle(ansicht) if getattr(c, "data", None) == START + "startseite"]
    state.timer = object()
    lauf(start.on_click())
    assert state.tutorial is None and isinstance(page.dialoge[-1], ft.SnackBar)
    assert not start.disabled
    state.timer = None
    lauf(start.on_click())
    assert state.tutorial is not None and Path(state.tutorial.ordner).exists()

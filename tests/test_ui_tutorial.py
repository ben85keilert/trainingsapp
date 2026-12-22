"""Tutorials in der laufenden App (`ui/tutorial.py`, `docs/plan_tutorials.md` §4–§6): Start und
Ende tauschen den Zustand und lassen die Daten der Person unberührt; jeder Ankerpunkt der
mitgelieferten Dateien meldet sich an seinem Ort an; Rahmen und Band, Sperre und Blase, der
Rückweg nach dem Verlaufen und die Karte am Ende. Nur mit flet."""

from __future__ import annotations

import asyncio
import re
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
from trainingsapp.ui.views.ablauf import ablauf_view  # noqa: E402
from trainingsapp.ui.views.einstellungen import MENUE, einstellungen  # noqa: E402
from trainingsapp.ui.views.messung_detail import messung_detail_view  # noqa: E402
from trainingsapp.ui.views.plan import plan_view  # noqa: E402
from trainingsapp.ui.views.tutorials import (  # noqa: E402
    ROUTE,
    SCHALTER,
    START,
    tutorials_view,
)

#: Wer baut die Ansicht einer Route (Muster → Bauer mit ``(page, state, *gruppen)``)? Ein
#: Tutorial an einem neuen Ort trägt seinen Bauer hier ein — sonst prüft niemand, ob seine
#: Ankerpunkte dort wirklich angemeldet werden.
ORTE = {
    r"/": hauptansicht,
    r"/einstellungen": lambda p, s: einstellungen(p, s, ft.UrlLauncher()),
    r"/plan/([^/]+)": lambda p, s, plan_id: plan_view(p, s, s.plaene.laden(plan_id)),
    r"/plaene/([^/]+)": lambda p, s, plan_id: plan_view(
        p, s, s.plaene.laden(plan_id), bearbeiten=True
    ),
    r"/plaene/([^/]+)/ablauf": lambda p, s, plan_id: ablauf_view(
        p, s, s.plaene.laden(plan_id), f"/plaene/{plan_id}"
    ),
    r"/messung/([^/]+)": lambda p, s, messung_id: messung_detail_view(
        p, s, s.hrv.laden(messung_id)
    ),
}


def ansicht_bauen(page, state):
    """Die Ansicht zur Route der Seite — ``None``, wenn `ORTE` sie nicht kennt."""
    for muster, bauer in ORTE.items():
        if (treffer := re.fullmatch(muster, page.route)) is not None:
            return bauer(page, state, *treffer.groups())
    return None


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
        p.views = [ansicht_bauen(p, state) or ft.View(route=p.route)]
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
        "header",  # Kopf und Fuß der ziehbaren Liste (Plan-Editor)
        "footer",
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


def abholen(page) -> None:
    """Was eine Ansicht nach dem Aufbau nachreicht — die Auswertung einer Messung liest ihre
    Datei in einem Thread und füllt sich erst dann."""
    while page.aufgaben:
        aufgaben = list(page.aufgaben)
        page.aufgaben.clear()
        for aufgabe in aufgaben:
            lauf(aufgabe)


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
        assert f"{i + 1} von {len(tutorial.schritte)}" in texte(band)
        assert "tutorial · die startseite" in texte(band) and "heute" in texte(band)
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


def test_gefuehrt_in_einen_reiter_stellt_dessen_unterreiter(page, state) -> None:
    """Der Unterreiter steht noch vom letzten Besuch woanders — angekommen ist man trotzdem."""
    tutorial = next(t for t in tu.laden() if t.id == "uebungen_plaene_kurse")
    lauf(tutorial_ui.starten(page, state, tutorial))
    state.uebungen_tab = 2  # zuletzt bei den Kursen gewesen
    state.reiter = "uebungen"  # der Tipp auf „Übungen“ in der Navigationsleiste
    state.neu_zeichnen()
    assert state.tutorial.lauf.index == 1 and state.tutorial.am_ort
    assert state.uebungen_tab == 0
    lauf(tutorial_ui.beenden(page, state, fertig=False))


def test_ende_wartet_solange_im_tutorial_etwas_laeuft(page, state) -> None:
    """Was im Tutorial gestartet wurde, schriebe nach dem Tausch in die Daten der Person."""
    eigene_db = state.con
    lauf(tutorial_ui.starten(page, state, startseite()))
    state.timer = object()  # beim Ausprobieren eine Stoppuhr gestartet
    lauf(tutorial_ui.beenden(page, state, fertig=False))
    assert state.tutorial is not None and state.con is not eigene_db
    assert page.dialoge[-1].data == tutorial_ui.LAEUFT and "eine uhr" in texte(page.dialoge[-1])
    state.timer = None

    # eine Verbindung ohne Aufnahme (der Simulator) trennt das Tutorial selbst
    getrennt = []

    class Verbindung:
        aufnahme = None

        async def trennen(self) -> None:
            getrennt.append(True)

    state.messlauf = Verbindung()
    lauf(tutorial_ui.beenden(page, state, fertig=False))
    assert getrennt == [True] and state.tutorial is None and state.con is eigene_db
    assert state.messlauf is None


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
            assert ansicht_bauen(page, state), f"{stelle}: für {page.route} fehlt der Bauer in ORTE"
            abholen(page)
            assert state.tutorial.am_ort, f"{stelle}: die App steht woanders"
            if schritt.anker:
                name = state.tutorial.anker_name()
                assert name in state.tutorial_anker, f"{stelle}: Ankerpunkt {name} fehlt"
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
            {
                "text": "Öffne die Einstellungen",
                "ort": "Heute",
                "art": "frei",
                "weiter": "/einstellungen",
            },
            {"text": "Da bist du", "route": "/einstellungen", "ort": "Einstellungen"},
        ],
    }
    lauf(tutorial_ui.starten(page, state, tu.lesen(roh)))
    assert state.tutorial.lauf.index == 0
    lauf(page.push_route("/einstellungen"))  # die Person tippt auf das Zahnrad
    assert state.tutorial.lauf.index == 1
    band = texte(marken(page, tutorial_ui.BAND)[0])
    assert "2 von 2" in band and "einstellungen" in band


# ---------------------------------------------------------------------------
# Der Ort: geführte Schritte, Verlaufen, Rückweg
# ---------------------------------------------------------------------------

#: Vier Schritte über drei Orte: Heute → Übungen › Katalog → Übungen › Pläne → Einstellungen
RUNDE = {
    "id": "runde",
    "titel": "Runde",
    "minuten": 1,
    "schritt": [
        {"text": "Tippe unten auf Übungen", "ort": "Heute", "art": "ziel",
         "anker": "haupt.nav.uebungen"},
        {"text": "Tippe auf Pläne", "reiter": "uebungen", "tab": "katalog",
         "ort": "Übungen › Katalog", "art": "ziel", "anker": "haupt.nav.uebungen"},
        {"text": "Tippe auf das Zahnrad", "tab": "plaene", "ort": "Übungen › Pläne",
         "art": "ziel", "anker": "haupt.einstellungen"},
        {"text": "Da bist du", "route": "/einstellungen", "ort": "Einstellungen"},
    ],
}  # fmt: skip


def test_gefuehrter_schritt_geht_weiter_sobald_die_app_am_naechsten_ort_ist(page, state) -> None:
    lauf(tutorial_ui.starten(page, state, tu.lesen(RUNDE)))
    t = state.tutorial
    assert t.lauf.index == 0 and tutorial_ui.app_ort(page, state) == tu.Ort("/", "heute")
    # ohne Erweiterung: Rahmen um den einen Reiter der Leiste, die App bleibt bedienbar
    (rahmen,) = marken(page, tutorial_ui.RAHMEN)
    assert rahmen.expand == 250 and rahmen.ignore_interactions
    assert knopf(marken(page, tutorial_ui.BAND)[0], "Für mich tippen")

    state.reiter = "uebungen"  # die Person tippt unten auf „Übungen“ …
    page.zeichnen()
    assert t.lauf.index == 1 and "übungen › katalog" in texte(marken(page, tutorial_ui.BAND)[0])
    state.uebungen_tab = 1  # … dann auf den Reiter „Pläne“
    page.zeichnen()
    assert t.lauf.index == 2
    lauf(page.push_route("/einstellungen"))  # … dann auf das Zahnrad
    assert t.lauf.index == 3 and t.am_ort


def test_fuer_mich_tippen_bringt_die_app_an_den_naechsten_ort(page, state) -> None:
    lauf(tutorial_ui.starten(page, state, tu.lesen(RUNDE)))
    for ort in (
        tu.Ort("/", "uebungen", "katalog"),
        tu.Ort("/", "uebungen", "plaene"),
        tu.Ort("/einstellungen"),
    ):
        lauf(knopf(marken(page, tutorial_ui.BAND)[0], "Für mich tippen").on_click())
        assert tutorial_ui.app_ort(page, state) == ort and state.tutorial.am_ort
    # und „Zurück“ bringt sie wieder an den Ort des Schritts davor
    lauf(knopf(marken(page, tutorial_ui.BAND)[0], "Zurück").on_click())
    assert tutorial_ui.app_ort(page, state) == tu.Ort("/", "uebungen", "plaene")
    assert state.tutorial.lauf.index == 2


def test_wer_sich_verlaeuft_bekommt_den_rueckweg(page, state) -> None:
    """Ben, 22.12.2026: „gerade beim ersten mal soll man nicht verloren gehen“."""
    lauf(tutorial_ui.starten(page, state, startseite()))
    for _ in range(3):
        lauf(tutorial_ui.weiter(page, state))
    t = state.tutorial
    assert t.lauf.schritt.art == tu.FREI and marken(page, tutorial_ui.RAHMEN)

    state.reiter = "verlauf"  # beim Ausprobieren unten auf „Verlauf“ getippt
    page.zeichnen()
    (band,) = marken(page, tutorial_ui.BAND)
    assert not t.am_ort and tutorial_ui.VERLAUFEN.lower() in texte(band)
    (zeile,) = marken(page, tutorial_ui.RUECKWEG)
    assert zeile.value == "Schritt 4 steht unter: Heute"
    assert not marken(page, tutorial_ui.RAHMEN), "kein Rahmen um etwas, das hier nicht gemeint ist"
    with pytest.raises(AssertionError):
        knopf(band, "Weiter")  # erst zurück, dann weiter

    lauf(knopf(band, "Zurück zum Schritt").on_click())
    assert t.am_ort and state.reiter == "heute" and t.lauf.index == 3
    assert marken(page, tutorial_ui.RAHMEN) and not marken(page, tutorial_ui.RUECKWEG)

    # auch eine andere Route (Zahnrad, Zurück-Taste) ist „woanders“
    lauf(page.push_route("/einstellungen"))
    assert not t.am_ort and marken(page, tutorial_ui.RUECKWEG)
    lauf(knopf(marken(page, tutorial_ui.BAND)[0], "Zurück zum Schritt").on_click())
    assert page.route == "/" and t.am_ort


def test_auch_laesst_beim_ausprobieren_weitere_routen_gelten(page, state) -> None:
    roh = {
        "id": "x",
        "titel": "X",
        "minuten": 1,
        "schritt": [
            {"text": "Sieh dich um", "ort": "Heute", "art": "frei", "auch": "/einstellungen*"},
            {"text": "Ende"},
        ],
    }
    lauf(tutorial_ui.starten(page, state, tu.lesen(roh)))
    lauf(page.push_route("/einstellungen/tutorials"))
    assert state.tutorial.am_ort and not marken(page, tutorial_ui.RUECKWEG)
    lauf(page.push_route("/pakete"))
    assert not state.tutorial.am_ort and marken(page, tutorial_ui.RUECKWEG)


# ---------------------------------------------------------------------------
# Sperre und Blase (mit der Erweiterung flet_lage)
# ---------------------------------------------------------------------------


class Lage:
    """Statt der Erweiterung: der Körper zwischen Titel- und Navigationsleiste, jedes Ziel an
    derselben Stelle. Merkt sich, was gesperrt wurde."""

    def __init__(self, antwortet: bool = True, steht: bool = True) -> None:
        self.antwortet = antwortet
        self.steht = steht
        self.gefragt = 0
        self.gesperrt: list[SimpleNamespace] = []
        self.entsperrt = 0

    async def messen(self, controls, *, zeigen=False):
        self.gefragt += 1
        if not self.antwortet:
            raise TimeoutError
        lagen = []
        for c in controls:
            if getattr(c, "height", None) == 0:  # die Marken am Rand des Körpers
                lagen.append((0.0, 64.0 if c.top == 0 else 780.0, 412.0, 0.0))
            else:
                leiste = isinstance(c, ft.NavigationBar)  # sie liegt unter dem Körper
                lagen.append((0.0, 780.0, 412.0, 80.0) if leiste else self.ziel)
        return lagen

    #: Wo ein Ziel im Körper liegt
    ziel = (12.0, 120.0, 388.0, 46.0)

    async def sperren(self, ziel, blase, *, anteil, durchlass, radius):
        if not self.antwortet:
            raise TimeoutError
        self.gesperrt.append(
            SimpleNamespace(ziel=ziel, blase=blase, anteil=tuple(anteil), durchlass=durchlass)
        )
        return self.steht

    async def entsperren(self):
        self.entsperrt += 1


async def _aufgaben(page) -> None:
    while page.aufgaben:
        await page.aufgaben.pop(0)


def test_sperre_mit_blase_neben_dem_ziel(page, state) -> None:
    state.lage = Lage()

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await _aufgaben(page)
        t = state.tutorial
        # kein Rahmen, kein Band: Die App ist gesperrt, die Blase trägt Text und Knöpfe
        assert not marken(page, tutorial_ui.RAHMEN) and not marken(page, tutorial_ui.BAND)
        (blase,) = marken(page, tutorial_ui.BLASE)
        assert page.overlay == [t.oben, t.unten, blase]
        assert "1 von 10" in texte(blase) and "beispieldaten" in texte(blase)
        # das Ziel liegt oben im Körper (120 − 64): die Blase steht darunter
        assert blase.top == 120 + 46 + tu.LUFT + 14 - 64 and blase.bottom is None
        (auftrag,) = state.lage.gesperrt
        assert auftrag.ziel is state.tutorial_anker["heute.kopf"].control
        assert auftrag.blase is blase and not auftrag.durchlass and auftrag.anteil == tu.GANZ

        # Schritt 2 liegt auf derselben Ansicht: dieselbe Blase, neues Loch — nichts baut neu
        ansicht = page.views[-1]
        await knopf(blase, "Weiter").on_click()
        await _aufgaben(page)
        assert page.views[-1] is ansicht and marken(page, tutorial_ui.BLASE) == [blase]
        assert "2 von 10" in texte(blase)
        assert state.lage.gesperrt[-1].ziel is state.tutorial_anker["heute.darstellung"].control

        # baut die App von sich aus neu, bleibt die Blase stehen und die Sperre zieht nach
        page.zeichnen()
        await _aufgaben(page)
        assert marken(page, tutorial_ui.BLASE) == [blase] and len(state.lage.gesperrt) == 3
        assert state.lage.gesperrt[-1].ziel is state.tutorial_anker["heute.darstellung"].control

        # Schritt 4 ist zum Ausprobieren: Die Sperre geht, Rahmen und Band kommen
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        assert t.lauf.schritt.art == tu.FREI and state.lage.entsperrt == 1
        assert not marken(page, tutorial_ui.BLASE)
        assert marken(page, tutorial_ui.BAND) and marken(page, tutorial_ui.RAHMEN)

        # und mit dem nächsten Schritt liegt sie wieder
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        assert marken(page, tutorial_ui.BLASE) and not marken(page, tutorial_ui.BAND)

        await tutorial_ui.beenden(page, state, fertig=False)
        assert state.lage.entsperrt == 2 and not page.overlay

    lauf(ablauf())


def test_gefuehrter_schritt_laesst_nur_das_ziel_durch(page, state) -> None:
    state.lage = Lage()

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, tu.lesen(RUNDE))
        await _aufgaben(page)
        (auftrag,) = state.lage.gesperrt
        # nur der Reiter „Übungen“ der Leiste: ein Viertel, das zweite
        assert auftrag.durchlass
        assert auftrag.ziel is state.tutorial_anker["haupt.navigation"].control
        assert auftrag.anteil == (0.25, 0.0, 0.25, 1.0)
        (blase,) = marken(page, tutorial_ui.BLASE)
        # die Leiste liegt unter dem Körper: die Blase steht an seinem unteren Rand, über
        # dem runden Knopf
        assert blase.top is None and blase.bottom == tutorial_ui.KNOPF_PX
        assert knopf(blase, "Für mich tippen")
        with pytest.raises(AssertionError):
            knopf(blase, "Weiter")

        state.reiter = "uebungen"  # der Tipp kommt durch das Loch bei der App an
        page.zeichnen()
        await _aufgaben(page)
        assert state.tutorial.lauf.index == 1
        assert "übungen › katalog" in texte(marken(page, tutorial_ui.BLASE)[0])

    lauf(ablauf())


def test_verlaufen_hebt_die_sperre_auf(page, state) -> None:
    """Die Zurück-Taste des Geräts geht an der Sperre vorbei — danach ist die App woanders."""
    state.lage = Lage()

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, tu.lesen(RUNDE))
        for _ in range(3):
            await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        assert page.route == "/einstellungen" and marken(page, tutorial_ui.BLASE)
        vorher = state.lage.entsperrt
        await page.push_route("/")  # Zurück-Taste
        await _aufgaben(page)
        assert state.lage.entsperrt == vorher + 1 and not marken(page, tutorial_ui.BLASE)
        (band,) = marken(page, tutorial_ui.BAND)
        assert "schritt 4 steht unter: einstellungen" in texte(band)
        await knopf(band, "Zurück zum Schritt").on_click()
        await _aufgaben(page)
        assert page.route == "/einstellungen" and marken(page, tutorial_ui.BLASE)

    lauf(ablauf())


def test_antwortet_die_erweiterung_nicht_bleibt_die_app_bedienbar(page, state) -> None:
    state.lage = Lage(antwortet=False)

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await _aufgaben(page)
        assert not marken(page, tutorial_ui.BLASE)
        assert marken(page, tutorial_ui.BAND) and marken(page, tutorial_ui.RAHMEN)
        # gefragt wird einmal — nicht bei jedem Schritt wieder drei Sekunden lang
        assert state.lage.gefragt == 1 and state.tutorial.sperre_aus
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        assert state.lage.gefragt == 1 and marken(page, tutorial_ui.BAND)

    lauf(ablauf())


def test_steht_die_sperre_nicht_wird_der_schritt_zum_rahmen(page, state) -> None:
    """`sperren` meldet, ob die Schicht liegt **und** die Blase gefunden ist — sonst stünde
    die Blase ohne Abdunklung da (oder gar nicht)."""
    state.lage = Lage(steht=False)

    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await _aufgaben(page)
        t = state.tutorial
        assert t.ohne_sperre == 0 and not t.sperre_aus
        assert not marken(page, tutorial_ui.BLASE)
        assert marken(page, tutorial_ui.BAND) and marken(page, tutorial_ui.RAHMEN)
        # der nächste Schritt versucht es wieder
        state.lage.steht = True
        await tutorial_ui.weiter(page, state)
        await _aufgaben(page)
        assert marken(page, tutorial_ui.BLASE) and not marken(page, tutorial_ui.BAND)

    lauf(ablauf())


# ---------------------------------------------------------------------------
# Am Ende: der Weg durch alle Tutorials
# ---------------------------------------------------------------------------


def test_karte_am_ende_zeigt_den_weg_und_startet_das_naechste(page, state) -> None:
    tutorials = tu.laden()

    async def ablauf() -> None:
        page.route = "/einstellungen/tutorials"
        await tutorial_ui.starten(page, state, tutorials[0])
        for _ in tutorials[0].schritte:
            await tutorial_ui.weiter(page, state)
        # die Person ist zurück bei ihren Daten — erst dann kommt die Karte
        assert state.tutorial is None and page.route == "/einstellungen/tutorials"
        assert not page.dialoge
        await _aufgaben(page)
        (karte,) = page.dialoge
        assert karte.data == tutorial_ui.ENDE and karte.modal
        inhalt = texte(karte)
        assert f"{tutorials[0].titel.lower()}: geschafft" in inhalt
        assert "wieder bei deinen eigenen daten" in inhalt
        for tutorial in tutorials:
            assert tutorial.titel.lower() in inhalt
        if len(tutorials) == 1:
            assert "das waren alle tutorials" in inhalt
            return
        assert "als nächstes" in inhalt
        await_knopf = knopf(karte, "Weiter mit 2")
        await_knopf.on_click()
        assert not karte.open and state.tutorial is None  # erst, wenn die Karte zu ist
        await karte.on_dismiss(None)
        assert state.tutorial.lauf.tutorial.id == tutorials[1].id
        assert state.tutorial.zurueck == "/einstellungen/tutorials"

    lauf(ablauf())


def test_beenden_vor_dem_ende_zeigt_keine_karte(page, state) -> None:
    async def ablauf() -> None:
        await tutorial_ui.starten(page, state, startseite())
        await tutorial_ui.beenden(page, state, fertig=False)
        await _aufgaben(page)
        assert not page.dialoge and state.tutorials_gesehen() == set()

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
    anzahl = len(tu.laden())
    assert erste.data == ROUTE and f"{anzahl} rundgänge" in texte(erste)
    assert f"{anzahl} neu" in texte(erste)
    for tutorial in tu.laden():
        state.tutorial_gesehen_merken(tutorial.id)
    state.tutorials_startseite_setzen(False)
    assert MENUE[0].untertitel(state) == (
        f"{anzahl} Rundgänge mit Beispieldaten · nicht auf der Startseite"
    )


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

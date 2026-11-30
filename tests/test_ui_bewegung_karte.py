"""Die Karte „Bewegung“ im Reiter Uhr (Ben, 30.11.2026, P236, `docs/plan_bewegung_uhr.md`
§2.3): sie nennt Herkunft und Laufart jeder Bewegung, die Vorgabe lässt sich wählen (auch
„Keine“), eine Bilddatei wechselt zwischen Material und Bewegung, das eigene Bild bekommt seine
Laufart — und der Reiter Material zeigt nur noch einen Hinweis."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

ft = pytest.importorskip("flet")

from test_medienrollen import paket_mit_dateien, png  # noqa: E402
from trainingsapp.core.bewegungsbild import KEINE, mit_bewegungsbild  # noqa: E402
from trainingsapp.core.models import BEWEGUNG, LAUF_KREIS, MediaSource  # noqa: E402
from trainingsapp.core.pakete import stand  # noqa: E402
from trainingsapp.paket_werkzeug import bauen  # noqa: E402
from trainingsapp.ui.components.bewegungsbild import bewegung_im_fokus  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402
from trainingsapp.ui.views.uebung_bearbeiten import uebung_bearbeiten  # noqa: E402


@pytest.fixture
def state(tmp_path, monkeypatch):
    bauen(paket_mit_dateien(tmp_path / "pakete"), tmp_path / "dist")
    monkeypatch.setenv("TRAININGSAPP_DATA_DIR", str(tmp_path / "daten"))
    monkeypatch.setenv("TRAININGSAPP_PAKETE", str(tmp_path / "dist"))
    s = AppState.starten(tmp_path / "daten" / "app.db")
    s.neu_zeichnen = lambda: None
    yield s
    s.schliessen()


@pytest.fixture
def page():
    p = SimpleNamespace(route="/", views=[], overlay=[], platform=None, dialoge=[], web=False)
    p.update = lambda: None
    p.show_dialog = p.dialoge.append
    p.pop_dialog = lambda: p.dialoge.pop() if p.dialoge else None
    p.height, p.width = 412, 915

    def run_task(f, *a):
        return asyncio.get_running_loop().create_task(f(*a))

    async def push_route(route: str) -> None:
        p.route = route

    p.run_task = run_task
    p.push_route = push_route
    return p


def alle(wurzel):
    yield wurzel
    for name in (
        "content",
        "controls",
        "trailing",
        "leading",
        "title",
        "label",
        "actions",
        "appbar",
    ):
        kind = getattr(wurzel, name, None)
        if isinstance(kind, list):
            for k in kind:
                yield from alle(k)
        elif isinstance(kind, ft.Control):
            yield from alle(kind)


def texte(wurzel) -> list[str]:
    return [str(c.value) for c in alle(wurzel) if isinstance(c, ft.Text) and c.value]


def mit_daten(wurzel, daten):
    return next(c for c in alle(wurzel) if getattr(c, "data", None) == daten)


def _hocke(state):
    return next(u for u in state.uebungen.alle() if u.name == "Hocke aus dem Design")


def _blatt(page, ansicht):
    mit_daten(ansicht, "bewegung_karte").on_click()
    return page.dialoge[-1]


def _speichern(ansicht) -> None:
    knoepfe = ft.FilledButton | ft.TextButton | ft.OutlinedButton | ft.FilledTonalButton
    for c in alle(ansicht):
        inhalt = getattr(c, "content", None)
        if isinstance(c, knoepfe) and (
            inhalt == "Speichern"
            or (isinstance(inhalt, ft.Control) and "Speichern" in texte(inhalt))
        ):
            asyncio.run(c.on_click())
            return
    raise AssertionError("kein Knopf „Speichern“")


def test_karte_nennt_herkunft_laufart_und_vorgabe(page, state) -> None:
    ansicht = uebung_bearbeiten(page, state, _hocke(state))
    karte = texte(mit_daten(ansicht, "bewegung_karte"))
    assert karte[0] == "Bewegung" and "Vorgabe" in karte
    assert "Seite" in karte and "Schleife" in karte
    assert "Paket Design · hin und zurück · 4 Bilder" in karte
    assert "Paket Design · Schleife (GIF), eigenes Tempo" in karte
    # Im Reiter Material stehen die Bewegungen nicht mehr — nur der Hinweis
    hinweis = texte(mit_daten(ansicht, "bewegungen_im_reiter_uhr"))
    assert hinweis == ["2 Bewegungen — im Reiter Uhr"]
    titelfelder = [c.value for c in alle(ansicht) if isinstance(c, ft.TextField)]
    assert "Seite" not in titelfelder and "Schleife" not in titelfelder


def test_vorgabe_waehlen_und_keine(page, state) -> None:
    u = _hocke(state)
    gif = next(m.uri for m in u.media if m.title == "Schleife")
    ansicht = uebung_bearbeiten(page, state, u)
    blatt = _blatt(page, ansicht)
    mit_daten(blatt, ("bewegung_vorgabe", gif)).on_click()
    assert texte(mit_daten(ansicht, "bewegung_karte"))[2] == "Schleife"  # die Karte folgt
    _speichern(ansicht)
    u = state.uebungen.laden(u.id)
    assert u.bewegung == gif and stand(u)["bewegung"] == 2
    paar = bewegung_im_fokus(state, u)
    assert paar is not None and paar[1].pfade[0].endswith(".gif")
    # „Keine Bewegung zeigen“: der Fokus zeigt keine, das Paket sagt false
    ansicht = uebung_bearbeiten(page, state, u)
    blatt = _blatt(page, ansicht)
    mit_daten(blatt, ("bewegung_vorgabe", KEINE)).on_click()
    _speichern(ansicht)
    u = state.uebungen.laden(u.id)
    assert u.bewegung == KEINE and stand(u)["bewegung"] is False
    assert bewegung_im_fokus(state, u) is None
    # Wieder die erste: gespeichert wird „wie die Reihenfolge“
    ansicht = uebung_bearbeiten(page, state, u)
    seite = next(m.uri for m in u.media if m.title == "Seite")
    mit_daten(_blatt(page, ansicht), ("bewegung_vorgabe", seite)).on_click()
    _speichern(ansicht)
    u = state.uebungen.laden(u.id)
    assert u.bewegung == "" and "bewegung" not in stand(u)


def test_bilddatei_wechselt_zwischen_material_und_bewegung(page, state) -> None:
    u = _hocke(state)
    gif = next(m.uri for m in u.media if m.title == "Schleife")
    ansicht = uebung_bearbeiten(page, state, u)
    mit_daten(_blatt(page, ansicht), ("bewegung_ins_material", gif)).on_click()
    assert texte(mit_daten(ansicht, "bewegungen_im_reiter_uhr")) == ["1 Bewegung — im Reiter Uhr"]
    _speichern(ansicht)
    u = state.uebungen.laden(u.id)
    assert next(m.rolle for m in u.media if m.uri == gif) == ""
    # … und aus dem Material wieder zurück
    ansicht = uebung_bearbeiten(page, state, u)
    blatt = _blatt(page, ansicht)
    assert "AUS DEM MATERIAL" in texte(blatt)
    mit_daten(blatt, ("bewegung_aus_material", gif)).on_click()
    _speichern(ansicht)
    u = state.uebungen.laden(u.id)
    assert next(m.rolle for m in u.media if m.uri == gif) == BEWEGUNG


def test_laufart_am_eigenen_bild(page, state) -> None:
    u = _hocke(state)
    rel = state.bewegungsbilder.schreiben(png(32 * 8, 32))
    u.media = mit_bewegungsbild(u.media, rel)
    state.uebungen.speichern(u)
    ansicht = uebung_bearbeiten(page, state, u)
    karte = texte(mit_daten(ansicht, "bewegung_karte"))
    assert "Eigenes Bild, nur auf diesem Gerät · hin und zurück · 8 Bilder" in karte
    blatt = _blatt(page, ansicht)
    lauf = mit_daten(blatt, "bewegung_lauf")
    lauf.on_change(SimpleNamespace(control=SimpleNamespace(selected=[LAUF_KREIS])))
    blatt = page.dialoge[-1]  # gleiches Blatt, neu gefüllt
    wende = mit_daten(blatt, "bewegung_wende")
    assert wende.value == 5  # ohne Angabe die Mitte: Bild 5 von 8
    wende.on_change_end(SimpleNamespace(control=SimpleNamespace(value=6)))
    karte = texte(mit_daten(ansicht, "bewegung_karte"))
    assert "Eigenes Bild, nur auf diesem Gerät · Umlauf · Wende bei Bild 6 · 8 Bilder" in karte
    _speichern(ansicht)
    eigen = next(m for m in state.uebungen.laden(u.id).media if m.source == MediaSource.LOCAL)
    assert (eigen.lauf, eigen.wende) == (LAUF_KREIS, 6)


def test_medien_ohne_link_zeigen_dateien_und_hinweis(page, state) -> None:
    """Web-Foto 30.11.2026: Ohne Link blieb der Reiter Medien leer — die Liste wurde erst beim
    ersten Link gezeichnet."""
    u = _hocke(state)
    u.media = [m for m in u.media if m.source != MediaSource.URL]
    state.uebungen.speichern(u)
    ansicht = uebung_bearbeiten(page, state, u)
    assert texte(mit_daten(ansicht, "bewegungen_im_reiter_uhr")) == ["2 Bewegungen — im Reiter Uhr"]


def test_takt_und_bewegung_zeigen_sich_gegenseitig(page, state) -> None:
    """Stufe B3 (`docs/plan_bewegung_uhr.md` §2.4): Die Karte nennt den Takt, das Takt-Blatt
    zeigt die Vorgabe-Bewegung neben der Takt-Anzeige; ein neuer Takt erreicht die Karte."""
    from trainingsapp.core.takt import VORLAGEN

    u = _hocke(state)
    ansicht = uebung_bearbeiten(page, state, u)
    assert "Ohne Takt: 1,5 s je Weg" in texte(mit_daten(ansicht, "bewegung_karte"))
    stift = next(
        c
        for c in alle(ansicht)
        if isinstance(c, ft.IconButton) and c.tooltip == "Takt einstellen: Phasen, Tempo, Klang"
    )
    stift.on_click()
    takt = page.dialoge[-1]
    seite = next(m for m in u.media if m.title == "Seite")
    datei = state.pakete.ablage.pfad(seite.uri)
    bilder = [c for c in alle(takt) if isinstance(c, ft.Image)]
    assert any(str(b.src).endswith(datei.name) for b in bilder)  # die Figur läuft mit
    # „Übernehmen“ in die Übung: die Karte nennt den Takt
    knopf = next(
        c
        for c in alle(takt)
        if isinstance(c, ft.FilledTonalButton) and getattr(c, "content", None) == "Übernehmen"
    )
    knopf.on_click()
    asyncio.run(takt.on_dismiss(None))  # „Übernehmen“ wirkt nach dem Schließen (`Nachher`)
    zeilen = texte(mit_daten(ansicht, "bewegung_karte"))
    erste = next(iter(VORLAGEN.values()))  # ohne Takt beginnt das Blatt mit der ersten Vorlage
    assert f"Im Takt „{erste.name}“" in zeilen, zeilen

"""Die Medienkarte im Kurs (`ui/components/medienkarte.py`, `docs/plan_kurs_medien_ansicht.md`
§2 und §3): Fläche mit Art, Dauer und Aufschrift; Video spielt in der Karte, es spielt immer
nur eines; Ton als schmale Karte; Link und PDF tun, was die Zeile tat."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

# die erste Stufe der CI läuft ohne flet (Importregel) — dort fällt die Datei aus
ft = pytest.importorskip("flet")
pytest.importorskip("flet_video")

from trainingsapp.core.models import Media, MediaKind, MediaSource  # noqa: E402
from trainingsapp.ui.components import medienkarte as mk  # noqa: E402
from trainingsapp.ui.state import AppState  # noqa: E402


@pytest.fixture
def state(tmp_path):
    s = AppState.starten(tmp_path / "app.db")
    yield s
    s.schliessen()


@pytest.fixture
def page():
    p = SimpleNamespace(route="/kurse/k/c", views=[], update=lambda: None, dialoge=[], width=412)

    async def push_route(route: str) -> None:
        p.route = route

    p.push_route = push_route
    p.show_dialog = p.dialoge.append
    p.run_task = lambda f, *a: None
    return p


def alle(wurzel):
    yield wurzel
    for name in ("content", "controls"):
        kind = getattr(wurzel, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.BaseControl):
                yield from alle(k)


def texte(c) -> list[str]:
    return [str(x.value) for x in alle(c) if isinstance(x, ft.Text)]


def teil(c, kennung: str):
    return next(
        x for x in alle(c) if isinstance(getattr(x, "data", None), tuple) and x.data[0] == kennung
    )


def datei(state: AppState, zeichen: str, endung: str, art: MediaKind, **mehr) -> Media:
    """Ein Medium mit einer (leeren) Datei in der Ablage."""
    name = zeichen * 64 + "." + endung
    state.pakete.ablage.ordner.mkdir(parents=True, exist_ok=True)
    (state.pakete.ablage.ordner / name).write_bytes(b"x" * 2_000_000)
    return Media(kind=art, source=MediaSource.PAKET, uri="medien/" + name, **mehr)


def test_video_ohne_bild_zeigt_die_titelkarte_und_spielt_in_der_karte(page, state) -> None:
    film = datei(state, "a", "mp4", MediaKind.VIDEO, title="So geht der Seitstütz", text="Hüfte!")
    karte = mk.medienkarte(page, state, film)
    halter = teil(karte, "medienkarte_halter")
    # Titelkarte: die Aufschrift ist der Titel; oben links die Art
    assert teil(halter, "medienkarte_aufschrift").value == "So geht der Seitstütz"
    assert "VIDEO" in texte(halter)
    # der Titel steht auf der Fläche — darunter nur noch die Beschriftung
    assert texte(karte)[-1] == "Hüfte!" and texte(karte).count("So geht der Seitstütz") == 1
    assert halter.aspect_ratio == 16 / 9  # die Fläche hält ihr Format selbst

    gesehen: list[int] = []
    karte = mk.medienkarte(page, state, film, beim_oeffnen=lambda: gesehen.append(1))
    halter = teil(karte, "medienkarte_halter")
    halter.on_click()
    # der Spieler steht in der Karte; „gesehen“ ist gemeldet
    assert getattr(halter.content, "data", None) == "videospieler" and gesehen == [1]
    assert state.medienkarte_aktiv is not None

    # Es spielt immer nur eines: Ein zweites Video macht das erste wieder zum Bild
    zweiter = datei(state, "b", "mp4", MediaKind.VIDEO, title="Zweites")
    halter2 = teil(mk.medienkarte(page, state, zweiter), "medienkarte_halter")
    halter2.on_click()
    assert getattr(halter.content, "data", None) == ("medienkarte_flaeche",)
    assert getattr(halter2.content, "data", None) == "videospieler"
    # ✕ am Spieler: wieder das Bild
    next(x for x in alle(halter2) if getattr(x, "data", None) == "video_schliessen").on_click()
    assert getattr(halter2.content, "data", None) == ("medienkarte_flaeche",)
    assert state.medienkarte_aktiv is None


def test_titelbild_gewaehlt_automatisch_und_nur_text(page, state) -> None:
    film = datei(state, "a", "mp4", MediaKind.VIDEO, title="Seitstütz")
    # automatisch: das Bild, das beim Hinzufügen entstand
    assert mk.titelbild_pfad(state, film) is None
    auto = state.titelbilder.schreiben(film.uri, b"jpeg")
    assert mk.titelbild_pfad(state, film) == auto
    halter = teil(mk.medienkarte(page, state, film), "medienkarte_halter")
    assert teil(halter, "medienkarte_bild") is not None
    # mit Bild steht keine Aufschrift da — außer der eigenen
    assert not [
        x for x in alle(halter) if getattr(x, "data", None) == ("medienkarte_aufschrift", film.uri)
    ]
    film.titelbild_text = "Hüfte hoch"
    halter = teil(mk.medienkarte(page, state, film), "medienkarte_halter")
    assert teil(halter, "medienkarte_aufschrift").value == "Hüfte hoch"

    # gewählt: ein Bild aus der Ablage geht vor
    eigenes = datei(state, "c", "jpg", MediaKind.IMAGE)
    film.titelbild = eigenes.uri
    assert mk.titelbild_pfad(state, film) == state.pakete.ablage.pfad(eigenes.uri)
    # nur Text: kein Bild, auch wenn eines da wäre
    film.titelbild = "text"
    assert mk.titelbild_pfad(state, film) is None
    # die Wahl reist mit
    assert film.als_dict()["titelbild"] == "text"
    assert film.als_dict()["titelbild_text"] == "Hüfte hoch"


def test_ton_ist_eine_schmale_karte(page, state) -> None:
    ton = datei(state, "d", "m4a", MediaKind.AUDIO, title="Atmung dabei")
    karte = mk.medienkarte(page, state, ton)
    assert any(t.startswith("Atmung dabei · Ton") for t in texte(karte))
    assert not [x for x in alle(karte) if getattr(x, "data", None) == ("medienkarte_flaeche",)]
    assert teil(karte, "medienkarte_ton") is not None


def test_link_und_fehlende_datei(page, state) -> None:
    link = Media(uri="https://example.org/seite", title="Übersicht")
    karte = mk.medienkarte(page, state, link)
    halter = teil(karte, "medienkarte_halter")
    assert {"LINK", "example.org", "Übersicht"} <= set(texte(halter))
    assert halter.on_click is not None
    # nichts aus dem Netz: Ein Link hat nie ein Bild, außer ein gewähltes
    assert mk.titelbild_pfad(state, link) is None

    fehlt = Media(kind=MediaKind.VIDEO, source=MediaSource.PAKET, uri="medien/" + "e" * 64 + ".mp4")
    karte = mk.medienkarte(page, state, fehlt)
    assert "Datei fehlt — das Paket neu importieren." in texte(karte)
    assert teil(karte, "medienkarte_halter").on_click is None


def test_miniatur_und_eckdaten(page, state) -> None:
    film = datei(state, "a", "mp4", MediaKind.VIDEO, title="Seitstütz")
    assert mk.eckdaten_von(state, film)[0] == "Video · 2 MB"
    klein = mk.miniatur(state, film)
    assert (klein.width, klein.height) == (64, 36)


# -- Das Blatt „Titelbild“ (`components/titelbild_blatt.py`) -----------------------------------


def _blatt(page):
    return page.dialoge[-1]


def _d(c, wert):
    return next(x for x in alle_blatt(c) if getattr(x, "data", None) == wert)


def alle_blatt(wurzel):
    yield wurzel
    for name in ("content", "controls"):
        kind = getattr(wurzel, name, None)
        for k in kind if isinstance(kind, list) else [kind] if kind is not None else []:
            if isinstance(k, ft.BaseControl):
                yield from alle_blatt(k)


def test_titelbild_blatt_bild_aus_dem_video_text_und_nur_text(page, state, monkeypatch) -> None:
    """Ben, 27.11.2026: „Man fährt durch und klickt ein Bild, kann einen Text dazusetzen.“"""
    import asyncio

    from trainingsapp.ui import standbild
    from trainingsapp.ui.components import titelbild_blatt

    film = datei(state, "a", "mp4", MediaKind.VIDEO, title="Seitstütz")
    gefragt: list[float] = []

    async def aus_video(_state, _pfad, sekunden):
        gefragt.append(sekunden)
        return b"\xff\xd8bild-an-der-stelle\xff\xd9"

    async def ablegen(_state, daten, endung):
        assert endung == "jpg" and daten.startswith(b"\xff\xd8")
        return "medien/" + "9" * 64 + ".jpg"

    monkeypatch.setattr(standbild, "aus_video", aus_video)
    monkeypatch.setattr(standbild, "moeglich", lambda _s: True)
    monkeypatch.setattr(titelbild_blatt.paketdatei, "ablegen", ablegen)

    ergebnis: list[tuple[str, str]] = []
    titelbild_blatt.oeffnen(page, state, film, lambda b, t, _lage: ergebnis.append((b, t)))
    blatt = _blatt(page)
    assert _d(blatt, "titelbild_nehmen") is not None  # der Spieler mit dem Knopf steht da
    asyncio.run(_d(blatt, "titelbild_nehmen").on_click())
    assert gefragt == [0.0]  # der Spieler antwortet im Test nicht — dann der Anfang
    _d(blatt, "titelbild_text").value = "Hüfte hoch"
    asyncio.run(_d(blatt, "titelbild_fertig").on_click())
    assert ergebnis == [("medien/" + "9" * 64 + ".jpg", "Hüfte hoch")]
    # das neue Bild ist bis zum Speichern vorgemerkt — das Aufräumen lässt es liegen
    assert "medien/" + "9" * 64 + ".jpg" in state.pakete.ablage._entwuerfe

    # „Nur Text“ nimmt das Bild weg, „Automatisch“ stellt zurück
    film.titelbild = ergebnis[0][0]
    titelbild_blatt.oeffnen(page, state, film, lambda b, t, _lage: ergebnis.append((b, t)))
    blatt = _blatt(page)
    schalter = _d(blatt, "titelbild_nur_text")
    schalter.value = True
    schalter.on_change()
    asyncio.run(_d(blatt, "titelbild_fertig").on_click())
    assert ergebnis[-1] == ("text", "")
    titelbild_blatt.oeffnen(page, state, film, lambda b, t, _lage: ergebnis.append((b, t)))
    _d(_blatt(page), "titelbild_auto").on_click()
    asyncio.run(_d(_blatt(page), "titelbild_fertig").on_click())
    assert ergebnis[-1] == ("", "")
    assert titelbild_blatt.stand_text("text") == "nur Text"


def test_titelbild_reist_im_paket_mit_und_bleibt_beim_aufraeumen(state) -> None:
    from trainingsapp.core.models import Exercise
    from trainingsapp.core.pakete import paketmedien_in

    bild = datei(state, "c", "jpg", MediaKind.IMAGE)
    film = datei(state, "a", "mp4", MediaKind.VIDEO, title="Seitstütz", titelbild=bild.uri)
    film.titelbild_text = "Hüfte hoch"
    uebung = Exercise(name="Seitstütz", media=[film])
    assert paketmedien_in([uebung], [], []) == {film.uri, bild.uri}
    state.uebungen.speichern(uebung)
    geladen = state.uebungen.laden(uebung.id).media[0]
    assert (geladen.titelbild, geladen.titelbild_text) == (bild.uri, "Hüfte hoch")
    # das Titelbild nennt nur der Zusatz des Stücks — das Aufräumen findet es dort
    state.pakete.ablage.aufraeumen()
    assert state.pakete.ablage.pfad(bild.uri).is_file()


def test_titelbild_ausschnitt_wird_gemerkt_und_von_der_karte_gezeigt(page, state) -> None:
    """Ben, 27.11.2026: „für das Vorschaubild den Kasten setzen“ — drei Regler im Blatt (Zoom,
    waagrecht, senkrecht). Gemerkt werden nur die drei Zahlen; die Karte zeigt den Ausschnitt,
    das Bild bleibt ganz."""
    import asyncio

    from trainingsapp.core.models import medium_aus_dict
    from trainingsapp.ui.components import titelbild_blatt
    from trainingsapp.ui.components.material_rolle import gelesen, werte_von

    film = datei(state, "a", "mp4", MediaKind.VIDEO, title="Seitstütz")
    state.titelbilder.schreiben(film.uri, b"jpeg")
    # ohne Ausschnitt: das ganze Bild, mittig, nicht vergrößert
    bild = teil(mk.medienkarte(page, state, film), "medienkarte_bild")
    assert bild.scale is None and (bild.image.alignment.x, bild.image.alignment.y) == (0, 0)
    assert "titelbild_lage" not in film.als_dict()

    ergebnis: list[tuple] = []
    titelbild_blatt.oeffnen(page, state, film, lambda b, t, lage: ergebnis.append((b, t, lage)))
    blatt = _blatt(page)
    assert _d(blatt, "titelbild_ausschnitt").visible is True
    for kennung, wert in (("zoom", 2.5), ("x", -1.0), ("y", 0.4)):
        regler = _d(blatt, ("titelbild_lage", kennung))
        regler.value = wert
        regler.on_change()
    # die Vorschau im Blatt folgt sofort
    vorschau = teil(_d(blatt, "titelbild_vorschau"), "medienkarte_bild")
    assert vorschau.scale.scale == 2.5 and vorschau.scale.alignment.x == -1.0
    asyncio.run(_d(blatt, "titelbild_fertig").on_click())
    assert ergebnis == [("", "", (2.5, -1.0, 0.4))]

    # gemerkt am Medium, im Paket und in den Formularen von Übung und Plan
    film.titelbild_lage = ergebnis[0][2]
    assert film.als_dict()["titelbild_lage"] == [2.5, -1.0, 0.4]
    assert medium_aus_dict(film.als_dict()).titelbild_lage == (2.5, -1.0, 0.4)
    assert gelesen(werte_von(film))["titelbild_lage"] == (2.5, -1.0, 0.4)
    bild = teil(mk.medienkarte(page, state, film), "medienkarte_bild")
    assert bild.scale.scale == 2.5
    assert (bild.image.alignment.x, bild.image.alignment.y) == (-1.0, 0.4)
    # auch die Miniatur im Editor zeigt den Ausschnitt
    assert teil(mk.miniatur(state, film), "medienkarte_bild").scale.scale == 2.5

    # „Ganzes Bild“ stellt zurück; ein anderes Bild beginnt mit dem ganzen Bild
    titelbild_blatt.oeffnen(page, state, film, lambda b, t, lage: ergebnis.append((b, t, lage)))
    _d(_blatt(page), "titelbild_ganz").on_click()
    asyncio.run(_d(_blatt(page), "titelbild_fertig").on_click())
    assert ergebnis[-1][2] == (1.0, 0.0, 0.0)
    # nur Text: kein Bild, also auch kein Ausschnitt
    film.titelbild = "text"
    titelbild_blatt.oeffnen(page, state, film, lambda b, t, lage: None)
    assert _d(_blatt(page), "titelbild_ausschnitt").visible is False


def png(breite: int, hoehe: int) -> bytes:
    """Der Kopf einer PNG-Datei mit diesen Maßen — mehr liest die Karte nicht."""
    import struct
    import zlib

    kopf = struct.pack(">IIBBBBB", breite, hoehe, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", len(kopf))
        + b"IHDR"
        + kopf
        + struct.pack(">I", zlib.crc32(b"IHDR" + kopf))
    )


def bilddatei(state: AppState, zeichen: str, breite: int, hoehe: int, **mehr) -> Media:
    name = zeichen * 64 + ".png"
    state.pakete.ablage.ordner.mkdir(parents=True, exist_ok=True)
    (state.pakete.ablage.ordner / name).write_bytes(png(breite, hoehe))
    return Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/" + name, **mehr)


def test_bild_steht_ganz_in_der_karte_hochkant_wie_quer(page, state) -> None:
    """Ben, 7.12.2026: „Hochkantbilder und Querformatsbilder. Wenn möglich das ganze Bild
    darstellen.“ Die Fläche nimmt das Format des Bildes an, das Bild steht ganz darin
    (nicht beschnitten), und kein Etikett liegt darüber."""
    for zeichen, (breite, hoehe), erwartet in (
        ("a", (800, 600), 800 / 600),  # quer
        ("b", (600, 800), 600 / 800),  # hochkant
        ("c", (824, 180), 824 / 180),  # ein Streifen
        ("d", (824, 2136), 1 / 2),  # sehr hoch: begrenzt, mit Rand — weiter ganz
    ):
        bild = bilddatei(state, zeichen, breite, hoehe, title="Reiter")
        karte = mk.medienkarte(page, state, bild)
        halter = teil(karte, "medienkarte_halter")
        assert halter.aspect_ratio == pytest.approx(erwartet)
        flaeche = teil(karte, "medienkarte_bild")
        assert flaeche.image.fit == ft.BoxFit.CONTAIN and flaeche.scale is None
        assert "BILD" not in texte(karte)
        # ein einzelner Tipp tut nichts — groß öffnet erst der Doppeltipp (Ben, 9.12.2026)
        assert halter.on_click is None
        assert teil(karte, "medienkarte_doppeltipp").on_double_tap is not None

    # ein gesetzter Ausschnitt gilt wie bisher: 4:3, das Bild füllt die Fläche
    schnitt = bilddatei(state, "e", 600, 800, titelbild_lage=(2.0, 0.0, -1.0))
    karte = mk.medienkarte(page, state, schnitt)
    assert teil(karte, "medienkarte_halter").aspect_ratio == pytest.approx(4 / 3)
    flaeche = teil(karte, "medienkarte_bild")
    assert flaeche.image.fit == ft.BoxFit.COVER and flaeche.scale.scale == 2.0
    assert "BILD" in texte(karte)

    # Maße nicht lesbar: 4:3, das Bild steht mit Rand darin
    kaputt = datei(state, "f", "png", MediaKind.IMAGE)
    karte = mk.medienkarte(page, state, kaputt)
    assert teil(karte, "medienkarte_halter").aspect_ratio == pytest.approx(4 / 3)
    assert teil(karte, "medienkarte_bild").image.fit == ft.BoxFit.CONTAIN

    # die Miniatur der Editor-Zeile füllt weiter; ein Video bleibt 16:9 und beschnitten
    assert teil(mk.miniatur(state, bild), "medienkarte_bild").image.fit == ft.BoxFit.COVER
    film = datei(state, "0", "mp4", MediaKind.VIDEO)
    state.titelbilder.schreiben(film.uri, png(600, 800))
    karte = mk.medienkarte(page, state, film)
    assert teil(karte, "medienkarte_halter").aspect_ratio == 16 / 9
    assert teil(karte, "medienkarte_bild").image.fit == ft.BoxFit.COVER


def rahmen_in(karte) -> list:
    """Die Rahmen, die ein Bild in der Höhe an den Bildschirm anpassen."""
    return [
        x
        for x in alle(karte)
        if isinstance(getattr(x, "data", None), tuple) and x.data[0] == "medienkarte_rahmen"
    ]


def test_bild_oeffnet_erst_der_doppeltipp_gross(page, state) -> None:
    """Ben, 9.12.2026: „wer sie größer will, muss doppelklicken“ — der Doppeltipp geht in die
    große Ansicht und meldet „geöffnet“; die Fläche selbst hat keinen Tipp mehr. PDF und Link
    öffnet weiter der einfache Tipp."""
    import asyncio

    gesehen: list[int] = []
    bild = bilddatei(state, "a", 800, 600, title="Reiter")
    karte = mk.medienkarte(page, state, bild, beim_oeffnen=lambda: gesehen.append(1))
    halter = teil(karte, "medienkarte_halter")
    assert halter.on_click is None and not halter.ink
    fang = teil(karte, "medienkarte_doppeltipp")
    assert fang.content is halter and "Doppeltipp" in fang.tooltip
    asyncio.run(fang.on_double_tap(None))
    assert gesehen == [1] and page.route.startswith("/kurse/k/c/paketmedium/")

    # auch mit gesetztem Ausschnitt: eine Geste für jedes Bild
    schnitt = bilddatei(state, "b", 600, 800, titelbild_lage=(2.0, 0.0, -1.0))
    karte = mk.medienkarte(page, state, schnitt)
    assert teil(karte, "medienkarte_halter").on_click is None
    assert teil(karte, "medienkarte_doppeltipp").on_double_tap is not None

    link = Media(uri="https://example.org/seite", title="Übersicht")
    karte = mk.medienkarte(page, state, link)
    assert teil(karte, "medienkarte_halter").on_click is not None
    assert not [x for x in alle(karte) if isinstance(x, ft.GestureDetector)]


def test_bild_passt_in_der_hoehe_auf_den_bildschirm(page, state) -> None:
    """Ben, 9.12.2026: „in voller Breite/Höhe dargestellt … angepasst an den Screen des
    Telefons“ — um die Fläche steht ein Rahmen mit der Breite, bei der das Bild gerade noch
    ganz auf den Bildschirm passt; ist weniger Platz, gilt der Platz (volle Breite). Die Fläche
    hält ihr Format selbst, das Bild steht mittig."""
    from trainingsapp.core import titelbild as tb

    page.height = 860
    platz = 860 - tb.BILD_DRUMHERUM
    for zeichen, (breite, hoehe), erwartet in (
        ("a", (824, 2136), platz * 0.5),  # sehr hoch: schmaler als die Seite (412)
        ("b", (864, 1486), platz * 864 / 1486),  # hoch: mehr als die Seite hergibt — volle Breite
        ("c", (824, 180), platz * 824 / 180),  # ein Streifen: volle Breite
    ):
        karte = mk.medienkarte(page, state, bilddatei(state, zeichen, breite, hoehe))
        rahmen = teil(karte, "medienkarte_rahmen")
        assert rahmen.alignment == ft.Alignment.CENTER and rahmen.width is None
        assert rahmen.content.width == pytest.approx(erwartet)
        assert rahmen.content.height is None  # die Höhe folgt aus Breite und Format
        halter = teil(rahmen, "medienkarte_halter")
        assert halter.width is None and halter.height is None
    assert teil(karte, "medienkarte_halter").aspect_ratio == pytest.approx(824 / 180)

    # ein niedriges Fenster: nie niedriger als die Mindesthöhe
    page.height = 300
    karte = mk.medienkarte(page, state, bilddatei(state, "d", 600, 1200))
    assert teil(karte, "medienkarte_rahmen").content.width == pytest.approx(
        tb.BILD_MINDESTHOEHE * 0.5
    )

    # die Höhe der Seite ist nicht bekannt: kein Rahmen — volle Breite wie bisher
    for unbekannt in (None, 0):
        page.height = unbekannt
        bild = bilddatei(state, "e", 600, 1200)
        karte = mk.medienkarte(page, state, bild)
        assert not rahmen_in(karte)
        assert teil(karte, "medienkarte_halter").aspect_ratio == pytest.approx(0.5)

    # Video, PDF und Link bekommen keinen Rahmen
    page.height = 860
    film = datei(state, "0", "mp4", MediaKind.VIDEO)
    assert not rahmen_in(mk.medienkarte(page, state, film))


def test_titelbild_blatt_zeigt_ein_bild_im_format_der_karte(page, state) -> None:
    """Die Vorschau im Blatt „Titelbild“ folgt der Karte: ein Bild ganz in seinem Format
    (höchstens quadratisch), mit Ausschnitt 4:3."""
    from trainingsapp.ui.components import titelbild_blatt

    bild = bilddatei(state, "a", 800, 400)
    titelbild_blatt.oeffnen(page, state, bild, lambda b, t, lage: None)
    blatt = _blatt(page)
    vorschau = _d(blatt, "titelbild_vorschau")
    breite = vorschau.height * 2
    assert teil(vorschau, "medienkarte_bild").image.fit == ft.BoxFit.CONTAIN
    regler = _d(blatt, ("titelbild_lage", "zoom"))
    regler.value = 2.0
    regler.on_change()
    assert vorschau.height == round(breite * 3 / 4)
    assert teil(vorschau, "medienkarte_bild").image.fit == ft.BoxFit.COVER

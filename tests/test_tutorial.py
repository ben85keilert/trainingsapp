"""Tutorials als Daten (`core/tutorial.py`, `docs/plan_tutorials.md` §3): das Format, seine
Fehlermeldungen, der Lauf — und dass die mitgelieferten Dateien gültig sind. Ohne flet."""

from __future__ import annotations

from pathlib import Path

import pytest

from trainingsapp.core import tutorial as tu
from trainingsapp.ui.tutorial_daten import PLATZHALTER

GUT = {
    "id": "a",
    "titel": "A",
    "text": "kurz",
    "minuten": 2,
    "schritt": [{"text": "Hallo", "anker": "heute.kopf", "ort": "Heute"}, {"text": "Ende"}],
}


def mit(*danach: dict, **schritt) -> dict:
    """`GUT` mit einem anderen ersten Schritt — und, wenn genannt, anderen Schritten danach."""
    rest = list(danach) or [{"text": "Ende"}]
    return GUT | {"schritt": [{"text": "Hallo", "ort": "Heute"} | schritt, *rest]}


@pytest.mark.parametrize(
    ("roh", "meldung"),
    [
        (GUT | {"extra": 1}, "unbekannte Angabe 'extra'"),
        ({k: v for k, v in GUT.items() if k != "titel"}, "„titel“ fehlt"),
        (GUT | {"minuten": 0}, "„minuten“ fehlt"),
        (GUT | {"schritt": []}, "kein Schritt"),
        (mit(art="blase"), "Art 'blase' gibt es nicht"),
        (mit(art="rahmen"), "Art 'rahmen' gibt es nicht"),  # hieß bis 0.3.116 so: jetzt „frei“
        (mit(band="mitte"), "Band 'mitte' gibt es nicht"),
        (mit(reiter="kurse"), "Reiter 'kurse' gibt es nicht"),
        (mit(wohin="/"), "unbekannte Angabe 'wohin'"),
        (mit(route="plan"), "beginnt nicht mit „/“"),
        (mit(weiter="/plan/x"), "„weiter“ geht nur mit „frei“"),
        (mit(auch="/plan/x"), "„auch“ geht nur mit „frei“"),
        (
            GUT | {"schritt": [{"text": "x", "ort": "Heute", "art": "frei", "weiter": "/"}]},
            "führt nirgends hin",
        ),
        (mit(text="   "), "„text“ fehlt"),
        (mit(anker=3), "ist kein Text"),
        (mit(ort=""), "„ort“ fehlt"),
        # Unterreiter: nur, wo es sie gibt
        (mit(tab="plaene"), "Unterreiter 'plaene' gibt es unter 'heute' nicht"),
        (mit(reiter="uebungen", tab="gps"), "Unterreiter 'gps' gibt es unter 'uebungen' nicht"),
        (mit(route="/einstellungen", reiter="heute"), "einen Reiter gibt es nur auf der Route „/“"),
        # geführt: braucht ein Ziel und führt an einen anderen Ort
        (mit(art="ziel"), "braucht ein Ziel"),
        (mit(art="ziel", anker="haupt.nav.uebungen"), "führt an einen anderen Ort"),
        (
            mit({"text": "x", "art": "ziel", "anker": "haupt.einstellungen"}),
            "am Ende führt nirgends hin",
        ),
        (
            # zu einem Unterreiter: der geführte Schritt nennt seinen eigenen
            mit(
                {"text": "x", "tab": "plaene"},
                art="ziel",
                anker="uebungen.reiter.plaene",
                reiter="uebungen",
            ),
            "nennt auch dieser Schritt seinen",
        ),
    ],
)
def test_nichts_wird_still_eingesetzt(roh: dict, meldung: str) -> None:
    with pytest.raises(ValueError, match=meldung):
        tu.lesen(roh)


def test_gefuehrte_schritte_zu_reiter_unterreiter_und_route() -> None:
    t = tu.lesen(
        mit(
            {"text": "b", "reiter": "uebungen", "tab": "katalog", "ort": "Übungen › Katalog",
             "art": "ziel", "anker": "uebungen.reiter.plaene"},
            {"text": "c", "tab": "plaene", "ort": "Übungen › Pläne",
             "art": "ziel", "anker": "haupt.einstellungen"},
            {"text": "d", "route": "/einstellungen", "ort": "Einstellungen"},
            art="ziel",
            anker="haupt.nav.uebungen",
        )
    )  # fmt: skip
    assert [tuple(t.ort(i)) for i in range(4)] == [
        ("/", "heute", ""),
        ("/", "uebungen", "katalog"),
        ("/", "uebungen", "plaene"),
        ("/einstellungen", "", ""),
    ]
    assert [t.ortszeile(i) for i in range(4)] == [
        "Heute",
        "Übungen › Katalog",
        "Übungen › Pläne",
        "Einstellungen",
    ]
    # die App steht unter „Übungen › Pläne“: dort steht Schritt 3, nicht Schritt 2
    app = tu.Ort("/", "uebungen", "plaene")
    assert t.ort(2).passt(app) and not t.ort(1).passt(app)


def test_lauf_vor_und_zurueck() -> None:
    lauf = tu.Lauf(tu.lesen(GUT))
    assert lauf.erster and not lauf.zurueck()
    assert lauf.weiter() and lauf.letzter and (lauf.nummer, lauf.anzahl) == (2, 2)
    assert lauf.ortszeile == "Heute"
    assert not lauf.weiter() and lauf.zurueck() and lauf.index == 0


def test_ordner_mit_doppelter_id_und_kaputter_datei(tmp_path: Path) -> None:
    kopf = 'id = "a"\ntitel = "A"\nminuten = 1\n[[schritt]]\ntext = "x"\nort = "Heute"\n'
    (tmp_path / "01.toml").write_text(kopf, encoding="utf-8")
    assert [t.id for t in tu.laden(tmp_path)] == ["a"]
    (tmp_path / "02.toml").write_text(kopf, encoding="utf-8")
    with pytest.raises(ValueError, match=r"02.toml: die ID 'a' gibt es schon"):
        tu.laden(tmp_path)
    (tmp_path / "02.toml").write_text("id = ", encoding="utf-8")
    with pytest.raises(ValueError, match=r"02\.toml"):
        tu.laden(tmp_path)


def test_mitgelieferte_tutorials_sind_gueltig() -> None:
    tutorials = tu.laden()
    assert tutorials, "kein Tutorial unter data/tutorials/"
    for t in tutorials:
        assert t.text and len(t.schritte) >= 2, t.id
        for i, s in enumerate(t.schritte):
            stelle = f"{t.id}, Schritt {i + 1}"
            # jede Route lässt sich mit den Beispieldaten füllen
            ort = t.ort(i, PLATZHALTER)
            assert ort.route.startswith("/") and "{" not in ort.route, stelle
            assert ort.reiter in ("", *tu.REITER), stelle
            for route in (s.weiter, s.auch):
                assert "{" not in tu.einsetzen(route, PLATZHALTER), stelle
            assert t.ortszeile(i), f"{stelle}: niemand sagt, wo man ist"
            # ein Schritt, der auf nichts zeigt, ist ein Versehen — außer er sagt nur etwas
            assert s.anker or s.art == tu.KEGEL, stelle
            assert len(s.text) <= 220, f"{stelle}: zu lang für die Blase"


def test_jeder_wechsel_des_orts_ist_gefuehrt() -> None:
    """Orientierung (Ben, 22.12.2026): Niemand wird an einen anderen Ort gesetzt — wer dort
    ankommt, hat selbst getippt (oder „Für mich tippen“ gewählt)."""
    for t in tu.laden():
        for i in range(1, len(t.schritte)):
            if t.ort(i - 1, PLATZHALTER) != t.ort(i, PLATZHALTER):
                davor = t.schritte[i - 1]
                assert davor.art == tu.ZIEL or davor.weiter, (
                    f"{t.id}: Schritt {i + 1} steht woanders als Schritt {i} — Schritt {i} "
                    "ist nicht geführt („ziel“)"
                )

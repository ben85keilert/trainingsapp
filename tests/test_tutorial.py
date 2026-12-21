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
    "schritt": [{"text": "Hallo", "anker": "heute.kopf"}, {"text": "Ende"}],
}


def mit(**schritt) -> dict:
    return GUT | {"schritt": [{"text": "Hallo"} | schritt, {"text": "Ende"}]}


@pytest.mark.parametrize(
    ("roh", "meldung"),
    [
        (GUT | {"extra": 1}, "unbekannte Angabe 'extra'"),
        ({k: v for k, v in GUT.items() if k != "titel"}, "„titel“ fehlt"),
        (GUT | {"minuten": 0}, "„minuten“ fehlt"),
        (GUT | {"schritt": []}, "kein Schritt"),
        (mit(art="blase"), "Art 'blase' gibt es nicht"),
        (mit(band="mitte"), "Band 'mitte' gibt es nicht"),
        (mit(reiter="kurse"), "Reiter 'kurse' gibt es nicht"),
        (mit(wohin="/"), "unbekannte Angabe 'wohin'"),
        (mit(route="plan"), "beginnt nicht mit „/“"),
        (mit(weiter="/plan/x"), "geht nur mit dem Rahmen"),
        (GUT | {"schritt": [{"text": "x", "art": "rahmen", "weiter": "/"}]}, "führt nirgends hin"),
        (mit(text="   "), "„text“ fehlt"),
        (mit(anker=3), "ist kein Text"),
    ],
)
def test_nichts_wird_still_eingesetzt(roh: dict, meldung: str) -> None:
    with pytest.raises(ValueError, match=meldung):
        tu.lesen(roh)


def test_lauf_vor_und_zurueck() -> None:
    lauf = tu.Lauf(tu.lesen(GUT))
    assert lauf.erster and not lauf.zurueck()
    assert lauf.weiter() and lauf.letzter and lauf.kopf().startswith("Tutorial · Schritt 2 von 2")
    assert not lauf.weiter() and lauf.zurueck() and lauf.index == 0


def test_ordner_mit_doppelter_id_und_kaputter_datei(tmp_path: Path) -> None:
    kopf = 'id = "a"\ntitel = "A"\nminuten = 1\n[[schritt]]\ntext = "x"\n'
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
            # jede Route lässt sich mit den Beispieldaten füllen
            route, reiter = t.ort(i, PLATZHALTER)
            assert route.startswith("/") and "{" not in route, (t.id, i)
            assert reiter in ("", *tu.REITER)
            if s.weiter:
                assert "{" not in tu.einsetzen(s.weiter, PLATZHALTER)
            # ein Schritt, der auf nichts zeigt, ist ein Versehen — außer er sagt nur etwas
            assert s.anker or s.art == tu.KEGEL, (t.id, i)
            assert len(s.text) <= 220, f"{t.id}, Schritt {i + 1}: zu lang für die Blase"

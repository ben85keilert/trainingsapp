"""Ziel steigern im Kursplan (Ben, 29.11.2026, P234, `docs/plan_kurs_editor_steigern.md` §4).

Die Rechnung selbst prüfen die Doctests in `core/steigern.py`; hier geht es um das
Zusammenspiel mit dem Kursplan (`core.kursplan`): Ausgang ist der Wert im Plan der Person,
ein Schritt gilt einmal, mehrere Kapitel steigern nacheinander, ein Timer aus der Bibliothek
oder der Übung wird zur eigenen Kopie — und um Paket und Editor-Vorschau.
"""

from __future__ import annotations

from trainingsapp.core import kursplan as kp
from trainingsapp.core.kursbau import Kurssicht
from trainingsapp.core.kursbloecke import PLAN_EINSTELLEN, PLAN_UEBUNG, Block, Wenn
from trainingsapp.core.kurse import Kapitel, Kurs, Kursplan
from trainingsapp.core.models import Exercise, Plan, PlanItem
from trainingsapp.core.pakete import FORMAT_VERSION, Paket, paket_bauen, paket_lesen
from trainingsapp.core.result_spec import vorrat_feld
from trainingsapp.core.steigern import PROZENT, Schritt
from trainingsapp.core.timer import Abschnitt, TimerProfil

NAMEN = {"p": "Planke", "h": "Hampelmann"}


def _plan(*items: PlanItem) -> tuple[Plan, kp.KursStand]:
    plan = Plan(items=list(items))
    return plan, kp.grundstand(plan)


def _einstellen(*schritte: Schritt, an: str = "m", id_: str = "s", **mehr: object) -> Block:
    return Block(PLAN_EINSTELLEN, id=id_, an=an, steigern=list(schritte), **mehr)  # type: ignore[arg-type]


def test_vom_wert_der_person_einmal() -> None:
    plan, stand = _plan(PlanItem(exercise_id="p", kurs_marke="m", target={"hold": [60]}))
    plan.items[0].target = {"hold": [70]}  # die Person hat selbst erhöht
    b = [_einstellen(Schritt("hold", 10, PROZENT))]
    (z,) = kp.aenderungen(plan, b, {}, {}, stand, NAMEN)
    assert (z.id, z.stand, z.art) == ("s#steigern.hold", kp.NEU, kp.ZIEL)
    assert z.titel == "Planke: Haltezeit von 70 s auf 77 s (+10 %)"
    neu, neu_stand = kp.anwenden(plan, b, {}, {}, {z.id}, (), stand)
    assert neu.items[0].target == {"hold": [77]}
    # einmal: kein zweites Aufschlagen, auch nicht nach einem Neuaufbau
    (wieder,) = kp.aenderungen(neu, b, {}, {}, neu_stand, NAMEN)
    assert wieder.stand == kp.UEBERNOMMEN
    assert kp.anwenden(neu, b, {}, {}, {z.id}, (), neu_stand)[0].items[0].target == {"hold": [77]}
    # der Kurs-Stand kennt den neuen Wert: Ein späteres festes Ziel weicht nicht ab
    fest = [Block(PLAN_EINSTELLEN, id="f", an="m", ziel={"hold": [90]})]
    (fz,) = kp.aenderungen(neu, fest, {}, {}, neu_stand, NAMEN)
    assert fz.stand == kp.NEU


def test_mehrere_kapitel_nacheinander_und_saetze() -> None:
    plan, stand = _plan(PlanItem(exercise_id="h", kurs_marke="m", target={"reps": [12, 12, 15]}))
    k2 = [_einstellen(Schritt("reps", 10), id_="k2")]
    k3 = [_einstellen(Schritt("reps", 10, PROZENT), id_="k3")]
    plan, stand = kp.anwenden(plan, k2, {}, {}, {"k2#steigern.reps"}, (), stand)
    assert plan.items[0].target == {"reps": [22, 22, 25]}
    (z,) = kp.aenderungen(plan, k3, {}, {}, stand, NAMEN)
    assert z.titel == "Hampelmann: Wiederholungen von 22/22/25 Wdh. auf 24/24/28 Wdh. (+10 %)"


def test_runden_verschluckt_den_schritt_und_fehlendes_feld() -> None:
    plan, stand = _plan(PlanItem(exercise_id="h", kurs_marke="m", target={"reps": [3]}))
    b = [_einstellen(Schritt("reps", 10, PROZENT), Schritt("weight", 2.5))]
    zeilen = kp.aenderungen(plan, b, {}, {}, stand, NAMEN)
    assert [(z.id, z.stand) for z in zeilen] == [
        ("s#steigern.reps", kp.ENTFAELLT),
        ("s#steigern.weight", kp.ENTFAELLT),
    ]
    assert zeilen[0].titel == (
        "Hampelmann: Wiederholungen bleibt 3 Wdh. (10 % sind weniger als 1 Wdh.)"
    )
    assert zeilen[1].unter == "Im Plan steht dafür kein Ziel — nichts zu steigern."
    assert not any(z.anwendbar for z in zeilen)


def test_folgt_der_uebung_dann_deren_ziel() -> None:
    plan, stand = _plan(PlanItem(exercise_id="p", kurs_marke="m"))  # target None
    uebung = Exercise(id="p", name="Planke", default_target={"hold": 30, "side": "links"})
    b = [_einstellen(Schritt("hold", 5))]
    ohne = kp.aenderungen(plan, b, {}, {}, stand, NAMEN)
    assert ohne[0].stand == kp.ENTFAELLT  # ohne die Übung weiß der Kurs nichts
    (z,) = kp.aenderungen(plan, b, {}, {}, stand, NAMEN, uebung_von={"p": uebung}.get)
    assert z.titel == "Planke: Haltezeit von 30 s auf 35 s (+5 s)"
    neu, _ = kp.anwenden(plan, b, {}, {}, {z.id}, (), stand, uebung_von={"p": uebung}.get)
    assert neu.items[0].target == {"hold": 35, "side": "links"}


def _intervalle(**mehr: object) -> TimerProfil:
    return TimerProfil(
        id="iv",
        name="Intervalle",
        abschnitte=[Abschnitt("Arbeit", 30), Abschnitt("Pause", 15)],
        runden=8,
        **mehr,  # type: ignore[arg-type]
    )


def test_timer_aus_der_bibliothek_wird_eigene_kopie() -> None:
    bib = _intervalle(bibliothek="iv")
    item = PlanItem(exercise_id="h", kurs_marke="m", timer={"eigen": bib.als_dict()})
    plan, stand = _plan(item)
    b = [_einstellen(Schritt("timer:Arbeit", 10, PROZENT), Schritt("timer:runden", 1))]
    (z,) = kp.aenderungen(plan, b, {}, {}, stand, NAMEN)
    assert (z.id, z.art, z.stand) == ("s#steigern.timer", kp.TIMER, kp.NEU)
    assert z.titel == (
        "Hampelmann: Timer „Arbeit“ von 0:30 auf 0:33 (+10 %), Runden von 8 auf 9 (+1 Runde)"
    )
    assert z.unter == "eigener Timer für diesen Plan"
    neu, neu_stand = kp.anwenden(plan, b, {}, {}, {z.id}, (), stand, NAMEN)
    eigen = TimerProfil.aus_dict(neu.items[0].timer["eigen"])
    assert eigen is not None
    assert (eigen.bibliothek, eigen.id != "iv", eigen.name) == ("", True, "Intervalle (Hampelmann)")
    assert (eigen.gesamt_s(), bib.gesamt_s()) == (432, 360)  # die Vorlage bleibt
    assert kp.aenderungen(neu, b, {}, {}, neu_stand, NAMEN)[0].stand == kp.UEBERNOMMEN


def test_eigener_timer_steigt_an_ort_und_stelle() -> None:
    eigen = _intervalle()
    item = PlanItem(exercise_id="h", kurs_marke="m", timer={"eigen": eigen.als_dict()})
    plan, stand = _plan(item)
    b = [_einstellen(Schritt("timer:Pause", 5))]
    (z,) = kp.aenderungen(plan, b, {}, {}, stand, NAMEN)
    assert z.unter == "aus dem Kurs"
    neu, _ = kp.anwenden(plan, b, {}, {}, {z.id}, (), stand)
    profil = TimerProfil.aus_dict(neu.items[0].timer["eigen"])
    assert (
        profil is not None
        and profil.id == "iv"
        and profil.kurztext() == ("0:30 Arbeit · 0:20 Pause · 8 Runden")
    )


def test_timer_der_uebung_und_ohne_timer() -> None:
    plan, stand = _plan(PlanItem(exercise_id="h", kurs_marke="m"))
    b = [_einstellen(Schritt("timer:Arbeit", 10, PROZENT))]
    uebung = Exercise(id="h", name="Hampelmann", timer=[_intervalle().als_dict()])
    (z,) = kp.aenderungen(plan, b, {}, {}, stand, NAMEN, uebung_von={"h": uebung}.get)
    assert z.stand == kp.NEU and z.unter == "eigener Timer für diesen Plan"
    (ohne,) = kp.aenderungen(plan, b, {}, {}, stand, NAMEN)
    assert ohne.stand == kp.ENTFAELLT
    falsch = [_einstellen(Schritt("timer:Cooldown", 10))]
    (nichts,) = kp.aenderungen(plan, falsch, {}, {}, stand, NAMEN, uebung_von={"h": uebung}.get)
    assert nichts.stand == kp.ENTFAELLT and "Abschnitt" in nichts.unter


def test_frisch_und_wenn() -> None:
    """Kommt die Planübung erst mit dieser Karte, braucht der Schritt ihre Zeile; ``wenn``
    nennt den Grund."""
    bloecke = [
        Block(PLAN_UEBUNG, id="m", uebung="p", ziel={"hold": [48]}),
        _einstellen(Schritt("hold", 10, PROZENT), wenn=[Wenn("t.f:q", ("leicht",))]),
    ]
    from trainingsapp.core.kursbloecke import Gegeben

    zeilen = kp.aenderungen(
        Plan(), bloecke, {}, {}, {}, NAMEN, antworten={"t.f:q": Gegeben(text="leicht")}
    )
    schritt = next(z for z in zeilen if z.id == "s#steigern.hold")
    assert schritt.titel == "Planke: Haltezeit von 48 s auf 53 s (+10 %)"
    assert schritt.braucht == "m"
    assert schritt.unter.endswith("weil du „leicht“ geantwortet hast")


def test_paket_rundweg_formatversion_10() -> None:
    schritte = [Schritt("hold", 10, PROZENT), Schritt("timer:Training/Arbeit", 5)]
    kurs = Kurs(
        name="K",
        kursplan=Kursplan("P"),
        kapitel=[
            Kapitel(
                titel="A",
                bloecke=[
                    Block(PLAN_UEBUNG, id="m", uebung="p"),
                    _einstellen(*schritte),
                ],
            )
        ],
    )
    roh = paket_bauen(Paket(id="x", name="X"), [Exercise(id="p", name="Planke")], kurse=[kurs])
    assert roh["version"] == 10 == FORMAT_VERSION
    (gelesen,) = paket_lesen(roh).kurse
    block = gelesen.kapitel[0].bloecke[1]
    assert block.steigern == schritte


def test_editor_vorschau_und_kurztext() -> None:
    """Der Baustein im Kurs-Editor: die Zeile der Liste „Am Plan“ und die Vorschau auf dem
    Beispielplan — mit dem Wert, den der Plan nach den Kapiteln davor hat."""
    eins = Kapitel(
        id="k1", titel="Eins", bloecke=[Block(PLAN_UEBUNG, id="m", uebung="p", ziel={"hold": [48]})]
    )
    zwei_bloecke = [_einstellen(Schritt("hold", 10, PROZENT))]
    zwei = Kapitel(id="k2", titel="Zwei", bloecke=zwei_bloecke)
    kurs = Kurs(name="K", kursplan=Kursplan("P"), kapitel=[eins, zwei])
    katalog = {"p": Exercise(id="p", name="Planke")}
    sicht = Kurssicht(kurs, "k2", zwei_bloecke, katalog)
    assert sicht.kurz(zwei_bloecke[0]) == "Planke: steigern: Haltezeit +10 %"
    (z,) = [z for z in sicht.vorschau().zeilen if z.block_id == "s"]
    assert z.titel == "Planke: Haltezeit von 48 s auf 53 s (+10 %)"
    assert vorrat_feld("hold") is not None

"""Übungspakete: Format (`core/pakete.py`), Import-Regeln (`data/pakete.py`), Seed.

Die Regeln stammen von Ben (14.10.2026): Ein Import aktualisiert die Übungen
desselben Pakets — eigene Änderungen daran gehen verloren, das ist gewollt.
Eigene Übungen ändert er nie; Übungen anderer Pakete und endgültig gelöschte
bleiben, wie sie sind.
"""

from __future__ import annotations

import json
import re
import tomllib
import uuid

import pytest

from trainingsapp.core.abgleich import Hinweis
from trainingsapp.core.models import (
    TAG_REGION,
    TAG_TYP,
    Exercise,
    Media,
    MediaKind,
    MediaSource,
    Plan,
    PlanItem,
)
from trainingsapp.core.pakete import (
    GRUNDAUSSTATTUNG,
    NAMENSRAUM,
    Paket,
    PaketFehler,
    paket_bauen,
    paket_id,
    paket_json,
    paket_lesen,
)
from trainingsapp.core.paketversion import version_zahl
from trainingsapp.core.result_spec import SPEC_WINKEL
from trainingsapp.data.db import oeffnen
from trainingsapp.data.kurse import KursRepo
from trainingsapp.data.pakete import PaketRepo, Status
from trainingsapp.data.repositories import ExerciseRepo, PlanRepo, TagRepo
from trainingsapp.data.seed import SEED_DATEI, seed_einspielen, seed_id, seed_inhalt


@pytest.fixture
def con(tmp_path):
    verbindung = oeffnen(tmp_path / "test.db")
    seed_einspielen(verbindung)
    yield verbindung
    verbindung.close()


def qigong(**aenderungen: object) -> dict:
    """Ein von Hand geschriebenes Paket: Schlüssel statt IDs, Tags in eigener Schreibweise."""
    uebungen = [
        {
            "key": "baum",
            "name": "Stehen wie ein Baum",
            "description": "Knie weich, Scheitel nach oben.",
            "typen": ["Qigong", "dehnung"],  # „dehnung“ gibt es schon als „Dehnung“
            "regionen": ["Meridiane"],
            "spec": "halten",
        },
        {
            "key": "baum_tief",
            "name": "Stehen wie ein Baum, tief",
            "typen": ["Qigong"],
            "spec": "halten",
        },
    ]
    roh = {"paket": {"name": "Qigong", "version": 1}, "exercises": uebungen}
    roh["paket"].update(aenderungen)
    return roh


# ---------------------------------------------------------------------------
# Format
# ---------------------------------------------------------------------------


def test_grundausstattung_behaelt_die_ids_von_vor_den_paketen() -> None:
    """Sonst stünde jede mitgelieferte Übung nach dem Update doppelt da.

    Das Paket heißt seit 14.10.2026 „Standard“; ID und Übungs-IDs sind die von
    „Grundausstattung“ geblieben.
    """
    roh = tomllib.loads(SEED_DATEI.read_text(encoding="utf-8"))
    inhalt = seed_inhalt()
    assert inhalt.paket.id == GRUNDAUSSTATTUNG == paket_id("Grundausstattung")
    assert inhalt.paket.name == "Standard"
    erwartet = [str(uuid.uuid5(NAMENSRAUM, e["key"])) for e in roh["exercises"]]
    assert [u.id for u in inhalt.uebungen] == erwartet
    assert all(u.package_id == GRUNDAUSSTATTUNG and u.is_builtin for u in inhalt.uebungen)


#: Typen und Regionen, die das Standardpaket verwenden darf — ein Tippfehler
#: („Kraeftigung“) legte sonst auf jedem Gerät einen neuen Tag an. Neuer Tag
#: gewollt? Hier ergänzen und in der Kopfzeile von standard.toml.
STANDARD_TYPEN = {
    "Atmung", "Entspannung", "HRV", "Mobilisation", "Dehnung", "Kräftigung",
    "Isometrie", "Gleichgewicht", "Ausdauer", "Benchmark", "Messung",
}  # fmt: skip
STANDARD_REGIONEN = {"Nacken", "Schulter", "Arm", "Hand", "Rumpf", "Rücken", "Hüfte", "Bein", "Fuß"}


def test_standardpaket_ist_sauber_gepflegt() -> None:
    """Die Paketdatei wird von Hand gepflegt — hier fallen Tippfehler auf."""
    eintraege = tomllib.loads(SEED_DATEI.read_text(encoding="utf-8"))["exercises"]
    keys = [e.get("key", "") for e in eintraege]
    assert all(re.fullmatch(r"[a-z0-9_]+", k) for k in keys), "key fehlt oder hat Umlaute"
    assert len(keys) == len(set(keys)), "key doppelt"
    # Vorlagen der Bewegung (A5): nur, was die App anbietet — Kniebeuge und Liegestützen
    # tragen ihre; der Rest zählt automatisch
    from trainingsapp.core.zaehlen import VORLAGEN_ANGEBOT

    vorlagen = {e["key"]: e.get("beschleunigung", {}).get("vorlage") for e in eintraege}
    assert all(v is None or v in VORLAGEN_ANGEBOT for v in vorlagen.values())
    assert vorlagen["kniebeuge"] == "kniebeuge" and vorlagen["liegestuetzen"] == "liegestuetz"
    for e in eintraege:
        wo = f"Übung „{e['name']}“"
        assert e.get("description"), f"{wo}: Beschreibung fehlt"
        assert set(e.get("typen", [])) <= STANDARD_TYPEN, f"{wo}: unbekannter Typ"
        assert set(e.get("regionen", [])) <= STANDARD_REGIONEN, f"{wo}: unbekannte Region"
        assert "variante_von" not in e, f"{wo}: variante_von ist seit 26.10.2026 ausgebaut"
    assert len(seed_inhalt().uebungen) == len(eintraege)  # liest sich auch fehlerfrei


def test_standardpaket_symbole_sind_bekannt() -> None:
    """Jedes ``icon_key`` steht in der kuratierten Auswahl — braucht flet (nicht in der CI)."""
    pytest.importorskip("flet")
    from trainingsapp.ui.components.icons import AUSWAHL

    eintraege = tomllib.loads(SEED_DATEI.read_text(encoding="utf-8"))["exercises"]
    for e in eintraege:
        assert e.get("icon_key") in AUSWAHL, (
            f"Übung „{e['name']}“: Symbol {e.get('icon_key')!r} unbekannt"
        )


def test_tippfehler_im_toml_nennt_die_zeile(tmp_path) -> None:
    datei = tmp_path / "kaputt.toml"
    datei.write_text('[paket]\nname = "X"\n\n[[exercises]]\nname = "A\n', encoding="utf-8")
    with pytest.raises(PaketFehler, match=r"kaputt\.toml: .*line 5"):
        seed_inhalt(datei)


def test_schluessel_werden_zu_ids() -> None:
    inhalt = paket_lesen(qigong())
    baum, tief = inhalt.uebungen
    assert inhalt.paket.id == paket_id("Qigong")
    assert baum.id != seed_id("baum")  # eigener Namensraum je Paket
    assert tief.id != baum.id
    assert baum.result_spec.fields[0].key == "hold"


@pytest.mark.parametrize(
    ("daten", "meldung"),
    [
        (b"kein json", "kein JSON"),
        (b"[]", "keine Paketdatei"),
        (b'{"format": "raw-v1", "exercises": []}', "keine Paketdatei"),
        (b'{"version": 99, "paket": {"name": "X"}, "exercises": [{"name": "A"}]}', "neuer"),
        (b'{"paket": {"name": "X"}, "exercises": []}', "keine Übungen"),
        (b'{"paket": {"name": "X"}, "exercises": [{"description": "ohne Namen"}]}', "Name"),
        (b'{"paket": {"name": "X"}, "exercises": [{"name": "A", "spec": "?"}]}', "Eingabe"),
        (b'{"paket": {"name": "Eigene"}, "exercises": [{"name": "A"}]}', "kein Paketname"),
        (b'{"paket": {"name": "X"}, "exercises": [{"name": "A"}, {"name": "A"}]}', "doppelt"),
    ],
)
def test_kaputte_dateien_melden_sich_verstaendlich(daten: bytes, meldung: str) -> None:
    with pytest.raises(PaketFehler, match=meldung):
        paket_lesen(daten)


def test_name_aus_dem_dateinamen_wenn_der_kopf_fehlt() -> None:
    inhalt = paket_lesen(b'{"exercises": [{"name": "A"}]}', name_vorgabe="yoga_morgens")
    assert inhalt.paket.name == "yoga_morgens"


# ---------------------------------------------------------------------------
# Seed = Paket „Standard“
# ---------------------------------------------------------------------------


def test_seed_installiert_die_grundausstattung(con) -> None:
    pakete = PaketRepo(con).alle()
    assert [(p.name, n) for p, n in pakete] == [("Standard", len(seed_inhalt().uebungen))]
    assert all(u.package_id == GRUNDAUSSTATTUNG for u in ExerciseRepo(con).alle())


def test_herkunft_wird_fuer_alte_datenbanken_nachgetragen(con) -> None:
    """Stand vor Migration 014: Übungen ohne Paket — Änderungen daran bleiben."""
    repo = ExerciseRepo(con)
    u = repo.laden(seed_id("wadenheben"))
    u.description = "Meine Fassung"
    repo.speichern(u)
    con.execute("UPDATE exercise SET package_id = NULL")
    con.execute("DELETE FROM course")  # Kurse gab es damals auch nicht
    con.execute("DELETE FROM package")

    assert seed_einspielen(con) == 0
    u = repo.laden(seed_id("wadenheben"))
    assert u.package_id == GRUNDAUSSTATTUNG
    assert u.description == "Meine Fassung"  # erste Registrierung ist kein Update


def test_hoehere_version_aktualisiert_die_grundausstattung(con, tmp_path) -> None:
    """Paket-Update bringt neue Paketfelder, lässt Geändertes stehen — gleiche Version nichts."""
    repo = ExerciseRepo(con)
    pakete = PaketRepo(con)
    u = repo.laden(seed_id("wadenheben"))
    u.description = "Meine Fassung"
    repo.speichern(u)

    roh = tomllib.loads(SEED_DATEI.read_text(encoding="utf-8"))
    datei = tmp_path / "exercises.json"
    datei.write_text(json.dumps(roh), encoding="utf-8")
    seed_einspielen(con, datei)
    assert repo.laden(u.id).description == "Meine Fassung"

    roh["paket"]["version"] = version_zahl(roh["paket"]["version"]) + 1  # im TOML „X.Y.Z“
    wade = next(e for e in roh["exercises"] if e["key"] == "wadenheben")
    wade["description"] = "Neu im Paket"
    wade["name"] = "Wadenheben (neu)"
    datei.write_text(json.dumps(roh), encoding="utf-8")
    seed_einspielen(con, datei)
    u = repo.laden(u.id)
    assert u.description == "Meine Fassung"  # selbst geändert: bleibt
    assert u.name == "Wadenheben (neu)"  # nie angefasst: neuer Paketstand
    assert pakete.standard(u.id)["description"] == "Neu im Paket"  # „Auf Paketstand“ holt es
    assert pakete.abweichungen(u) == ["Beschreibung"]
    assert pakete.laden(GRUNDAUSSTATTUNG).version == roh["paket"]["version"]


def test_seed_laesst_neuere_installation_stehen(con) -> None:
    """K6: „Standard“ kam in höherer Version aus einer Quelle — der Start ändert nichts.

    Sonst setzte er Version und Beschreibung zurück, hielte, was nur die Quelle kennt, für
    entfallen und holte zurück, was dort gestrichen ist; die Quelle spielte es wieder ein.
    """
    pakete = PaketRepo(con)
    roh = tomllib.loads(SEED_DATEI.read_text(encoding="utf-8"))
    roh["paket"]["version"] = version_zahl(roh["paket"]["version"]) + 1  # im TOML „X.Y.Z“
    roh["paket"]["beschreibung"] = "Aus der Quelle"
    roh["exercises"] = [e for e in roh["exercises"] if e["key"] != "wadenheben"]
    roh["exercises"].append({"key": "nur_in_der_quelle", "name": "Nur in der Quelle"})
    pakete.importieren(paket_lesen(roh))
    assert [u.id for u in pakete.entfallene(GRUNDAUSSTATTUNG)] == [seed_id("wadenheben")]

    assert seed_einspielen(con) == 0
    paket = pakete.laden(GRUNDAUSSTATTUNG)
    assert (paket.version, paket.beschreibung) == (roh["paket"]["version"], "Aus der Quelle")
    assert [u.id for u in pakete.entfallene(GRUNDAUSSTATTUNG)] == [seed_id("wadenheben")]


def test_seed_holt_endgueltig_geloeschte_nicht_zurueck(con) -> None:
    repo = ExerciseRepo(con)
    repo.in_papierkorb(seed_id("wadenheben"))
    repo.endgueltig_loeschen(seed_id("wadenheben"))
    assert seed_einspielen(con) == 0
    assert repo.laden(seed_id("wadenheben")) is None


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


def test_import_legt_an_und_ergaenzt_tags(con) -> None:
    pakete = PaketRepo(con)
    inhalt = paket_lesen(qigong())
    vorschau = pakete.vorschau(inhalt)
    assert vorschau.anzahl(Status.NEU) == 2
    assert vorschau.neue_typen == ["Qigong"]
    assert vorschau.neue_regionen == ["Meridiane"]
    assert vorschau.zusammenfassung()[0] == "2 neu"

    pakete.importieren(inhalt)
    baum = ExerciseRepo(con).laden(inhalt.uebungen[0].id)
    assert baum.package_id == inhalt.paket.id
    assert baum.typen == ["Qigong", "Dehnung"]  # vorhandene Schreibweise
    assert baum.regionen == ["Meridiane"]
    assert ExerciseRepo(con).laden(inhalt.uebungen[1].id).package_id == inhalt.paket.id
    assert "Qigong" in TagRepo(con).namen("typ")
    assert ("Qigong", 2) in [(p.name, n) for p, n in pakete.alle()]


def test_erneuter_import_ohne_aenderung_schreibt_nichts(con) -> None:
    pakete = PaketRepo(con)
    pakete.importieren(paket_lesen(qigong()))
    revision = con.execute("SELECT SUM(revision) FROM exercise").fetchone()[0]

    vorschau = pakete.importieren(paket_lesen(qigong()))
    assert vorschau.anzahl(Status.UNVERAENDERT) == 2
    assert not vorschau.zu_tun
    assert con.execute("SELECT SUM(revision) FROM exercise").fetchone()[0] == revision


def test_update_behaelt_aenderungen_und_laesst_den_ort(con) -> None:
    """Drei-Wege-Abgleich (Ben, 16.10.2026): Geändertes bleibt, der Rest kommt aus dem
    Paket; Archiv und Papierkorb bleiben; der Paketstand ist danach der neue."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum, tief = (repo.laden(u.id) for u in inhalt.uebungen)
    baum.description = "Meine Notiz"
    baum.archived = True
    repo.speichern(baum)
    repo.in_papierkorb(tief.id)

    # Gleiches Paket, nur die Version höher: an „baum“ ist nichts Neues → nichts zu schreiben
    vorschau = pakete.importieren(paket_lesen(qigong(version=2)))
    assert vorschau.anzahl(Status.GEAENDERT) == 0
    assert vorschau.anzahl(Status.UNVERAENDERT) == 2
    assert repo.laden(baum.id).description == "Meine Notiz"
    assert pakete.laden(inhalt.paket.id).version == 2

    # Das Paket ändert Beschreibung (von mir geändert → bleibt) und Regionen (nie angefasst → neu)
    roh = qigong(version=3)
    roh["exercises"][0]["description"] = "Neu aus dem Paket"
    roh["exercises"][0]["regionen"] = ["Meridiane", "Rumpf"]
    vorschau = pakete.importieren(paket_lesen(roh))
    assert vorschau.anzahl(Status.GEAENDERT) == 1  # nur „baum“ bekommt etwas
    baum = repo.laden(baum.id)
    assert baum.description == "Meine Notiz"
    assert baum.regionen == ["Meridiane", "Rumpf"]
    assert baum.archived
    assert pakete.abweichungen(baum) == ["Beschreibung"]  # „Auf Paketstand“ holt die neue
    assert pakete.zuruecksetzen([baum.id]) == 1
    assert repo.laden(baum.id).description == "Neu aus dem Paket"
    assert repo.laden(tief.id) is None  # weiter im Papierkorb


def test_eigene_uebungen_aendert_kein_import(con) -> None:
    """Der eigene Export, wieder eingelesen: nichts passiert, kein Paket entsteht."""
    repo = ExerciseRepo(con)
    eigene = Exercise(name="Wandsitz 45°", typen=["Kräftigung"], result_spec=SPEC_WINKEL)
    repo.speichern(eigene)
    datei = paket_json(Paket(id=paket_id("Meins"), name="Meins"), [eigene])
    eigene.description = "seither geändert"
    repo.speichern(eigene)

    pakete = PaketRepo(con)
    vorschau = pakete.importieren(paket_lesen(datei))
    assert vorschau.status == {eigene.id: Status.EIGENE}
    assert repo.laden(eigene.id).description == "seither geändert"
    assert repo.laden(eigene.id).package_id is None
    assert [p.name for p, _ in pakete.alle()] == ["Standard"]


def test_fremde_und_geloeschte_bleiben(con) -> None:
    """Eine Übung aus „Standard“ in einem anderen Paket: gehört weiter ihrem Paket."""
    repo = ExerciseRepo(con)
    wade = repo.laden(seed_id("wadenheben"))
    nacken = repo.laden(seed_id("nacken_dehnung"))
    repo.in_papierkorb(nacken.id)
    repo.endgueltig_loeschen(nacken.id)
    wade.description = "anders"
    roh = paket_bauen(Paket(id="p", name="Auswahl"), [wade, nacken])

    vorschau = PaketRepo(con).importieren(paket_lesen(roh))
    assert vorschau.status == {wade.id: Status.FREMD, nacken.id: Status.GELOESCHT}
    assert repo.laden(wade.id).package_id == GRUNDAUSSTATTUNG
    assert repo.laden(wade.id).description != "anders"
    assert repo.laden(nacken.id) is None


def test_variante_von_wird_ueberlesen(con) -> None:
    """Ein altes Paket mit ``variante_von`` lädt noch — die Angabe hat keine Wirkung mehr."""
    roh = {
        "paket": {"name": "Alt"},
        "exercises": [
            {"key": "a", "name": "A", "variante_von": "b"},
            {"key": "b", "name": "B"},
        ],
    }
    inhalt = paket_lesen(roh)
    PaketRepo(con).importieren(inhalt)
    a, b = (ExerciseRepo(con).laden(u.id) for u in inhalt.uebungen)
    assert a is not None and b is not None
    assert "variante_von" not in paket_json(inhalt.paket, [a, b]).decode()


# ---------------------------------------------------------------------------
# Export → Import auf einem anderen Gerät
# ---------------------------------------------------------------------------


def test_export_und_import_auf_einem_anderen_geraet(con, tmp_path) -> None:
    repo = ExerciseRepo(con)
    original = Exercise(
        name="Wandsitz 90°",
        description="Rücken an der Wand.",
        typen=["Kräftigung", "Isometrie"],
        regionen=["Bein"],
        result_spec=SPEC_WINKEL,
        default_target={"angle": 90},
        media=[Media(uri="https://example.org/wandsitz", title="Video")],
    )
    repo.speichern(original)
    variante = Exercise(name="Wandsitz 45°", typen=["Kräftigung"])
    repo.speichern(variante)
    datei = paket_json(Paket(id=paket_id("Beine"), name="Beine"), [original, variante])

    anderes = oeffnen(tmp_path / "anderes.db")
    seed_einspielen(anderes)
    PaketRepo(anderes).importieren(paket_lesen(datei))
    da = ExerciseRepo(anderes).laden(original.id)
    assert (da.name, da.description, da.typen, da.regionen) == (
        "Wandsitz 90°",
        "Rücken an der Wand.",
        ["Kräftigung", "Isometrie"],
        ["Bein"],
    )
    assert da.result_spec.to_dict() == SPEC_WINKEL.to_dict()
    assert da.default_target == {"angle": 90}
    # „default_felder“ entfällt (P79, C2): kein Feld mehr im Export, ein altes wird überlesen
    assert b"default_felder" not in datei
    assert [(m.uri, m.title) for m in da.media] == [("https://example.org/wandsitz", "Video")]
    assert da.package_id == paket_id("Beine")
    assert ExerciseRepo(anderes).laden(variante.id).package_id == paket_id("Beine")
    # Nur Übungen — keine Einträge, Profile, Messungen oder Strecken
    assert set(json.loads(datei)) == {"format", "version", "paket", "exportiert", "exercises"}
    anderes.close()


# ---------------------------------------------------------------------------
# Paketmanager: Paketstand, Auf Paketstand setzen, Entfernen, Wieder installieren
# ---------------------------------------------------------------------------


def test_import_merkt_sich_den_paketstand(con) -> None:
    pakete = PaketRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum = ExerciseRepo(con).laden(inhalt.uebungen[0].id)
    assert pakete.standard(baum.id)["description"] == "Knie weich, Scheitel nach oben."
    assert pakete.standard(baum.id)["typen"] == ["Qigong", "Dehnung"]  # wie hier geschrieben
    assert pakete.abweichungen(baum) == []
    assert pakete.abweichungen(Exercise(name="eigene")) is None


def test_auf_standard_setzen(con) -> None:
    """Ben: In den Übungen sind die Standardwerte aus dem Paket vorhanden."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    pakete.importieren(paket_lesen(qigong()))
    baum = repo.laden(paket_lesen(qigong()).uebungen[0].id)
    baum.description = "Meine Fassung"
    baum.result_spec.fields[0].quick = [5]
    baum.default_target = {"hold": [60]}
    baum.archived = True
    repo.speichern(baum)
    assert pakete.abweichungen(repo.laden(baum.id)) == ["Beschreibung", "Parameter", "Ziel"]

    assert pakete.zuruecksetzen([baum.id]) == 1
    baum = repo.laden(baum.id)
    assert baum.description == "Knie weich, Scheitel nach oben."
    assert baum.result_spec.fields[0].quick == [15, 30, 45, 60]
    assert baum.default_target == {}
    assert baum.archived  # der Ort bleibt
    assert pakete.abweichungen(baum) == []
    assert pakete.zuruecksetzen([baum.id]) == 0  # nichts mehr zu tun


def test_grundausstattung_hat_ihren_paketstand(con) -> None:
    """Jeder Start frischt ihn auf — auch Datenbanken von vor Migration 015."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    con.execute("UPDATE exercise SET package_standard_json = NULL")
    seed_einspielen(con)
    wade = repo.laden(seed_id("wadenheben"))
    assert pakete.abweichungen(wade) == []
    original = wade.description
    wade.description = "Meine Fassung"
    repo.speichern(wade)
    assert pakete.abweichungen(repo.laden(wade.id)) == ["Beschreibung"]
    assert pakete.zuruecksetzen([wade.id]) == 1
    assert repo.laden(wade.id).description == original


def test_eigene_uebungen_haben_keinen_paketstand(con) -> None:
    pakete = PaketRepo(con)
    eigene = Exercise(name="Meine")
    ExerciseRepo(con).speichern(eigene)
    assert pakete.standard(eigene.id) is None
    assert pakete.zuruecksetzen([eigene.id]) == 0


def test_entfernen_und_wieder_installieren(con) -> None:
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum, tief = inhalt.uebungen

    assert pakete.entfernen(inhalt.paket.id) == 2
    assert [p.name for p, _ in pakete.alle()] == ["Standard"]
    assert [(p.name, n) for p, n in pakete.entfernte()] == [("Qigong", 2)]
    assert repo.laden(baum.id) is None  # im Papierkorb
    assert {u.id for u in repo.papierkorb()} >= {baum.id, tief.id}

    # Ohne Datei: aus dem Paketstand der Übungen
    zurueck = pakete.inhalt(inhalt.paket.id)
    vorschau = pakete.vorschau(zurueck)
    assert vorschau.entfernt is not None and vorschau.installiert is None
    assert vorschau.anzahl(Status.ZURUECK) == 2
    pakete.importieren(zurueck)
    assert repo.laden(baum.id) is not None
    assert repo.laden(tief.id) is not None
    assert [p.name for p, _ in pakete.alle()] == ["Standard", "Qigong"]
    assert pakete.entfernte() == []


def test_entfernen_nimmt_uebungen_aus_plaenen_oder_kopiert_sie(con) -> None:
    """Ben, 15.10.2026: Paket entfernen nimmt die Übungen aus den Plänen; wer sie behalten
    will, kopiert sie — die Kopie ist eine eigene Übung und übernimmt die Planposition."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    plaene = PlanRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum, tief = inhalt.uebungen
    plan = Plan(
        name="Morgens", items=[PlanItem(exercise_id=baum.id), PlanItem(exercise_id=tief.id)]
    )
    plaene.speichern(plan)
    verwendungen = pakete.verwendungen(inhalt.paket.id)
    assert [(p.name, u.id) for p, _i, u in verwendungen] == [
        ("Morgens", baum.id),
        ("Morgens", tief.id),
    ]

    assert pakete.entfernen(inhalt.paket.id, kopieren={baum.id}) == 2
    geladen = plaene.laden(plan.id)
    assert len(geladen.items) == 1  # „tief" ist raus, „baum" lebt als Kopie weiter
    kopie = repo.laden(geladen.items[0].exercise_id)
    assert kopie is not None and kopie.id != baum.id
    assert kopie.name == baum.name and kopie.package_id is None
    assert pakete.standard(kopie.id) is None  # eigene Übung, kein Paketstand
    assert repo.laden(baum.id) is None  # das Original liegt im Papierkorb
    assert pakete.verwendungen(inhalt.paket.id) == []
    # Wieder installieren holt die Übungen zurück, der Plan behält die Kopie
    pakete.importieren(pakete.inhalt(inhalt.paket.id))
    assert repo.laden(baum.id) is not None
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [kopie.id]


def test_tag_umbenennen_und_loeschen_ziehen_den_paketstand_mit(con) -> None:
    """K-F4 (Ben, 15.10.2026): Nach „Qigong → Qi Gong" gilt keine Paketübung als geändert,
    und „Auf Paketstand setzen" legt den alten Namen nicht wieder an — auch nicht der Start."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    tags = TagRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum = inhalt.uebungen[0]
    assert tags.umbenennen(TAG_TYP, "Qigong", "Qi Gong") is None
    assert pakete.abweichungen(repo.laden(baum.id)) == []
    assert pakete.standard(baum.id)["typen"] == ["Qi Gong", "Dehnung"]
    assert pakete.zuruecksetzen([baum.id]) == 0
    assert tags.loeschen(TAG_REGION, "Meridiane") == 1
    assert pakete.abweichungen(repo.laden(baum.id)) == []
    assert pakete.standard(baum.id)["regionen"] == []
    # Zusammenführen auf einen vorhandenen Namen: der Stand trägt dann dessen Schreibweise
    assert tags.umbenennen(TAG_TYP, "Qi Gong", "Dehnung") is None
    assert pakete.standard(baum.id)["typen"] == ["Dehnung"]
    assert pakete.abweichungen(repo.laden(baum.id)) == []
    # Das Standard-Paket beim nächsten Start: der Stand aus dem TOML überschreibt nicht
    nacken = repo.laden(seed_id("nacken_dehnung"))
    assert "Dehnung" in nacken.typen
    assert tags.umbenennen(TAG_TYP, "Dehnung", "Stretching") is None
    seed_einspielen(con)
    nacken = repo.laden(seed_id("nacken_dehnung"))
    assert "Stretching" in nacken.typen and "Dehnung" not in nacken.typen
    assert pakete.abweichungen(nacken) == []
    assert pakete.zuruecksetzen([nacken.id]) == 0


def test_update_und_reset_behalten_eigene_fotos_und_lokale_videos(con) -> None:
    """K-F5 (Ben, 15.10.2026): Das Paket kennt lokale Medien nicht — sie bleiben trotzdem."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    pakete.importieren(paket_lesen(qigong()))
    baum = repo.laden(paket_lesen(qigong()).uebungen[0].id)
    baum.media.append(Media(kind=MediaKind.IMAGE, source=MediaSource.LOCAL, uri="fotos/baum.jpg"))
    baum.image_path = "fotos/baum.jpg"
    repo.speichern(baum)
    assert pakete.abweichungen(repo.laden(baum.id)) == []  # Lokales zählt nicht als Abweichung

    neu = qigong(version=2)
    neu["exercises"][0]["description"] = "Zweite Fassung."
    vorschau = pakete.importieren(paket_lesen(neu))
    assert vorschau.status[baum.id] == Status.GEAENDERT
    baum = repo.laden(baum.id)
    assert baum.description == "Zweite Fassung."
    assert [m.uri for m in baum.media if m.source == MediaSource.LOCAL] == ["fotos/baum.jpg"]
    assert baum.image_path == "fotos/baum.jpg"

    baum.description = "Meine Fassung"
    repo.speichern(baum)
    assert pakete.zuruecksetzen([baum.id]) == 1
    baum = repo.laden(baum.id)
    assert baum.description == "Zweite Fassung."
    assert [m.uri for m in baum.media if m.source == MediaSource.LOCAL] == ["fotos/baum.jpg"]
    assert baum.image_path == "fotos/baum.jpg"


def test_wieder_installieren_holt_auch_endgueltig_geloeschte(con) -> None:
    """Der Papierkorb leert sich nach 30 Tagen — danach muss das Paket trotzdem zurückkommen."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum = inhalt.uebungen[0]
    pakete.entfernen(inhalt.paket.id)
    repo.endgueltig_loeschen(baum.id)
    assert con.execute("SELECT 1 FROM tombstone WHERE entity_id = ?", (baum.id,)).fetchone()

    vorschau = pakete.importieren(paket_lesen(qigong()))  # neuer Import der Datei
    assert vorschau.status[baum.id] == Status.ZURUECK
    assert repo.laden(baum.id).description == "Knie weich, Scheitel nach oben."
    assert not con.execute("SELECT 1 FROM tombstone WHERE entity_id = ?", (baum.id,)).fetchone()


def test_entfernte_grundausstattung_kommt_beim_start_nicht_zurueck(con) -> None:
    pakete = PaketRepo(con)
    n = pakete.entfernen(GRUNDAUSSTATTUNG)
    assert n == len(seed_inhalt().uebungen)
    assert seed_einspielen(con) == 0
    assert ExerciseRepo(con).alle() == []
    assert pakete.alle() == []

    pakete.importieren(pakete.inhalt(GRUNDAUSSTATTUNG))  # „Wieder installieren“
    assert len(ExerciseRepo(con).alle()) == n


# ---------------------------------------------------------------------------
# Migration 017: nicht mehr im Paket, deaktivieren, Größe (Ben, 16.10.2026)
# ---------------------------------------------------------------------------


def test_entfallene_uebung_bleibt_bis_zur_entscheidung(con) -> None:
    """Fällt eine Übung aus dem Paket, wird nichts gelöscht: Markierung, dann übernehmen."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    plaene = PlanRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum, tief = inhalt.uebungen
    plan = Plan(name="Morgens", subject_id=None)
    plaene.speichern(plan)
    plaene.uebung_hinzufuegen(plan.id, tief.id)

    roh = qigong(version=2)
    roh["exercises"] = roh["exercises"][:1]  # „baum_tief“ fehlt
    vorschau = pakete.vorschau(paket_lesen(roh))
    assert vorschau.entfallen == [tief.id]
    assert any("nicht mehr im Paket" in z for z in vorschau.zusammenfassung())
    pakete.importieren(paket_lesen(roh))
    assert [u.id for u in pakete.entfallene(inhalt.paket.id)] == [tief.id]
    assert repo.laden(tief.id) is not None  # nichts gelöscht
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [tief.id]
    assert all(z.entfallen == (z.uebung.id == tief.id) for z in pakete.uebersicht(inhalt.paket.id))
    assert [u.id for u in pakete.inhalt(inhalt.paket.id).uebungen] == [baum.id]  # nicht zurück
    assert [(p.id, [u.id for u in us], ks) for p, us, ks in pakete.entfallene_offen()] == [
        (inhalt.paket.id, [tief.id], [])
    ]

    # Wieder in der Datei: die Markierung fällt
    pakete.importieren(paket_lesen(qigong(version=3)))
    assert pakete.entfallene(inhalt.paket.id) == []
    pakete.importieren(paket_lesen(roh | {"paket": {"name": "Qigong", "version": 4}}))

    # Übernehmen: eigene Übung mit derselben ID — Plan und Verlauf hängen daran
    assert pakete.entfallene_uebernehmen([tief.id]) == 1
    u = repo.laden(tief.id)
    assert u.package_id is None and pakete.standard(tief.id) is None
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [tief.id]
    assert pakete.anzahl_eigene() == 1
    assert pakete.entfallene_uebernehmen([tief.id]) == 0  # nur Markierte


def test_entfallene_uebung_loeschen(con) -> None:
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    plaene = PlanRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum, tief = inhalt.uebungen
    plan = Plan(name="Morgens", subject_id=None)
    plaene.speichern(plan)
    plaene.uebung_hinzufuegen(plan.id, tief.id)
    roh = qigong(version=2)
    roh["exercises"] = roh["exercises"][:1]
    pakete.importieren(paket_lesen(roh))

    assert pakete.entfallene_loeschen([tief.id, baum.id]) == 1  # „baum“ ist nicht entfallen
    assert repo.laden(tief.id) is None and repo.laden(tief.id, mit_geloeschten=True) is not None
    assert plaene.laden(plan.id).items == []
    assert repo.laden(tief.id, mit_geloeschten=True).package_id is None
    assert pakete.entfallene(inhalt.paket.id) == []
    assert [u.id for u in pakete.inhalt(inhalt.paket.id).uebungen] == [baum.id]


def test_entfallener_kurs(con) -> None:
    pakete = PaketRepo(con)
    kurse = KursRepo(con)
    roh = qigong()
    roh["kurse"] = [
        {"key": "k1", "name": "Kurs A", "kapitel": [{"key": "a", "titel": "A", "text": "x"}]},
        {"key": "k2", "name": "Kurs B", "kapitel": [{"key": "b", "titel": "B", "text": "y"}]},
    ]
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt)
    meine = lambda: [k for k in kurse.alle() if k.package_id == inhalt.paket.id]  # noqa: E731
    assert len(meine()) == 2
    roh["kurse"] = roh["kurse"][:1]
    roh["paket"]["version"] = 2
    vorschau = pakete.importieren(paket_lesen(roh))
    kurs_b = inhalt.kurse[1].id
    assert vorschau.kurse_entfallen == [kurs_b]
    assert [k.id for k in pakete.entfallene_kurse(inhalt.paket.id)] == [kurs_b]
    assert len(meine()) == 2  # bleibt sichtbar, bis entschieden ist
    assert pakete.entfallene_uebernehmen(kurse=[kurs_b]) == 1
    assert kurse.laden(kurs_b).package_id is None
    assert pakete.entfallene_loeschen(kurse=[inhalt.kurse[0].id]) == 0  # nicht entfallen


def test_deaktivieren_versteckt_alles_und_haelt_die_daten(con) -> None:
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    plaene = PlanRepo(con)
    kurse = KursRepo(con)
    roh = qigong()
    roh["kurse"] = [
        {"key": "k1", "name": "Kurs A", "kapitel": [{"key": "a", "titel": "A", "text": "x"}]}
    ]
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt)
    baum, _tief = inhalt.uebungen
    plan = Plan(name="Morgens", subject_id=None)
    plaene.speichern(plan)
    plaene.uebung_hinzufuegen(plan.id, baum.id)
    plaene.uebung_hinzufuegen(plan.id, seed_id("wadenheben"))
    vorher = con.execute("SELECT SUM(revision) FROM exercise").fetchone()[0]

    pakete.deaktivieren(inhalt.paket.id)
    assert pakete.laden(inhalt.paket.id).deaktiviert is not None
    assert not pakete.laden(inhalt.paket.id).aktiv
    assert baum.id not in {u.id for u in repo.alle()}
    assert repo.suchen("Baum") == []
    assert "Qigong" not in repo.typen() and "Meridiane" not in repo.regionen()
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [seed_id("wadenheben")]
    # nur die Kurse des Standardpakets
    assert {k.package_id for k in kurse.alle()} == {GRUNDAUSSTATTUNG}
    assert repo.laden(baum.id) is not None  # Daten da
    assert baum.id in {u.id for u in repo.alle(mit_geloeschten=True)}  # der Verlauf sieht alles
    assert [p.name for p, _ in pakete.alle()] == ["Standard", "Qigong"]  # bleibt in der Liste
    assert pakete.importieren(paket_lesen(qigong(version=2))).installiert is not None
    assert pakete.laden(inhalt.paket.id).deaktiviert is not None  # ein Import aktiviert nicht

    pakete.aktivieren(inhalt.paket.id)
    assert baum.id in {u.id for u in repo.alle()}
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [baum.id, seed_id("wadenheben")]
    # der Kurs des Pakets ist wieder da — neben denen des Standardpakets
    assert len([k for k in kurse.alle() if k.package_id != GRUNDAUSSTATTUNG]) == 1
    assert con.execute("SELECT SUM(revision) FROM exercise").fetchone()[0] == vorher


def test_seed_laesst_deaktiviertes_standardpaket_in_ruhe(con) -> None:
    pakete = PaketRepo(con)
    pakete.deaktivieren(GRUNDAUSSTATTUNG)
    con.execute("DELETE FROM exercise WHERE id = ?", (seed_id("wadenheben"),))
    assert seed_einspielen(con) == 0
    assert ExerciseRepo(con).laden(seed_id("wadenheben")) is None


def test_groesse_zaehlt_texte_und_lokale_dateien(con, tmp_path) -> None:
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    texte, dateien = pakete.groesse(inhalt.paket.id, tmp_path)
    assert texte > 100 and dateien == 0
    (tmp_path / "foto.jpg").write_bytes(b"x" * 1000)
    (tmp_path / "clip.mp4").write_bytes(b"y" * 5000)
    baum = repo.laden(inhalt.uebungen[0].id)
    baum.image_path = "foto.jpg"
    baum.media.append(Media(kind=MediaKind.VIDEO, source=MediaSource.LOCAL, uri="clip.mp4"))
    baum.media.append(Media(kind=MediaKind.VIDEO, source=MediaSource.LOCAL, uri="fehlt.mp4"))
    repo.speichern(baum)
    assert pakete.groesse(inhalt.paket.id, tmp_path) == (texte, 6000)


def test_quellenfelder_am_paket(con) -> None:
    pakete = PaketRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    pid = inhalt.paket.id
    assert pakete.laden(pid).verfuegbar is None and pakete.laden(pid).update_modus == "auto"
    pakete.verfuegbar_setzen(pid, 2, "https://x/q.json", "ab", "Neu: Lotus")
    p = pakete.laden(pid)
    assert (p.verfuegbar, p.verfuegbar_url, p.verfuegbar_sha256, p.verfuegbar_neuigkeiten) == (
        2,
        "https://x/q.json",
        "ab",
        "Neu: Lotus",
    )
    assert p.geprueft is not None
    pakete.update_modus_setzen(pid, "manuell")
    assert pakete.laden(pid).update_modus == "manuell"
    with pytest.raises(ValueError):
        pakete.update_modus_setzen(pid, "sofort")
    pakete.quelle_setzen(pid, "https://x/q.json")
    pakete.verfuegbar_loeschen(pid)
    p = pakete.laden(pid)
    assert p.quelle == "https://x/q.json" and p.verfuegbar is None and p.verfuegbar_url is None
    pakete.importieren(paket_lesen(qigong(version=2)))  # ein Import rührt die Felder nicht an
    assert pakete.laden(pid).update_modus == "manuell" and pakete.laden(pid).quelle is not None
    pakete.geprueft_setzen()
    assert all(p.geprueft is not None for p, _ in pakete.alle())


def test_uhr_und_zaehlt_als_reisen_im_paket(con) -> None:
    """Ben, 18.10.2026: Uhr an/aus und „Zählt als“ gehören zur Übung — sie reisen im Paket
    (nur, wenn sie von der Vorgabe abweichen), und wer sie hier ändert, behält sie."""
    from trainingsapp.core.pakete import aus_stand, stand, zusammenfuehren

    u = Exercise(name="Dehnen", uhr=False, zaehlt_als="duration")
    d = stand(u)
    assert d["uhr"] is False and d["zaehlt_als"] == "duration"
    assert "uhr" not in stand(Exercise(name="Planke"))  # die Vorgabe schreibt sich nicht
    zurueck = aus_stand(u.id, "p1", d)
    assert (zurueck.uhr, zurueck.zaehlt_als) == (False, "duration")
    # Drei-Wege-Abgleich: hier eingeschaltet, im Paket unverändert → bleibt eingeschaltet
    hier = {**d, "uhr": True}
    neu = {**d, "description": "Länger halten."}
    gemischt = zusammenfuehren(d, hier, neu)
    assert gemischt.get("uhr", True) is True and gemischt["description"] == "Länger halten."
    # In der Datenbank
    from trainingsapp.data.repositories import ExerciseRepo

    repo = ExerciseRepo(con)
    repo.speichern(u)
    geladen = repo.laden(u.id)
    assert geladen is not None and (geladen.uhr, geladen.zaehlt_als) == (False, "duration")


def test_beschleunigung_reist_im_paket(con, tmp_path) -> None:
    """Ben, 4.11.2026 (`docs/plan_beschleunigung.md` §3.3): Die Karte „Beschleunigungssensor“
    ist ein Paketfeld — nur, wenn sie von der Vorgabe abweicht; Unsinn darin gilt als Vorgabe,
    ohne das Paket abzulehnen; im Drei-Wege-Abgleich ein Feld, und wer sie hier ändert,
    behält sie. Eine neue Formatversion braucht es nicht."""
    from trainingsapp.core.pakete import (
        FELDNAMEN,
        FORMAT_VERSION,
        aus_stand,
        stand,
        zusammenfuehren,
    )
    from trainingsapp.core.zaehlen import SensorWahl

    assert list(FELDNAMEN).index("beschleunigung") == list(FELDNAMEN).index("zaehlt_als") + 1
    assert FELDNAMEN["beschleunigung"] == "Beschleunigungssensor"
    wahl = SensorWahl(wiederholungen=False, atmung=True, vorlage="neigung_zy")
    u = Exercise(name="Kniebeuge", beschleunigung=wahl)
    d = stand(u)
    assert d["beschleunigung"] == {"wiederholungen": False, "atmung": True, "vorlage": "neigung_zy"}
    # Die Vorlage reist im Paket (A5): hin und zurück derselbe Schlüssel
    kb = Exercise(name="Kniebeuge", beschleunigung=SensorWahl(vorlage="kniebeuge"))
    assert stand(kb)["beschleunigung"] == {"vorlage": "kniebeuge"}
    assert aus_stand(kb.id, "p1", stand(kb)).beschleunigung == SensorWahl(vorlage="kniebeuge")
    assert "beschleunigung" not in stand(Exercise(name="Planke"))  # die Vorgabe schreibt sich nicht
    assert aus_stand(u.id, "p1", d).beschleunigung == wahl
    # Drei-Wege-Abgleich: hier geändert, im Paket unverändert → bleibt; hier unverändert, im
    # Paket geändert → kommt
    hier = {**d, "beschleunigung": {"atmung": False}}
    neu = {**d, "description": "Tiefer.", "beschleunigung": {"atmung": True}}
    assert zusammenfuehren(d, hier, neu)["beschleunigung"] == {"atmung": False}
    assert zusammenfuehren(d, d, neu)["beschleunigung"] == {"atmung": True}
    ohne = {k: v for k, v in d.items() if k != "beschleunigung"}  # im Paket zurück zur Vorgabe
    assert "beschleunigung" not in zusammenfuehren(d, d, ohne)

    # Von Hand geschrieben, mit Unsinn: gelesen wird die Vorgabe, das Paket bleibt gültig
    roh = qigong()
    baum, tief = roh["exercises"]
    baum["beschleunigung"] = {"atmung": True}
    tief["beschleunigung"] = {"wiederholungen": "ja", "atmung": 1, "feld": None}
    inhalt = paket_lesen(roh)
    assert [x.beschleunigung for x in inhalt.uebungen] == [SensorWahl(atmung=True), SensorWahl()]
    assert paket_lesen({**roh, "exercises": [{**tief, "beschleunigung": "kaputt"}]}).uebungen
    datei = paket_json(Paket(id=paket_id("Beine"), name="Beine"), [u])
    assert json.loads(datei)["version"] <= FORMAT_VERSION

    # Installiert: Paketstand ohne Abweichung; hier geändert → „geändert“, zurücksetzbar
    pakete, repo = PaketRepo(con), ExerciseRepo(con)
    pakete.importieren(inhalt)
    da = repo.laden(inhalt.uebungen[0].id)
    assert da.beschleunigung == SensorWahl(atmung=True)
    assert pakete.abweichungen(da) == []
    assert pakete.abweichungen(repo.laden(inhalt.uebungen[1].id)) == []
    da.beschleunigung = SensorWahl(atmung=False)
    repo.speichern(da)
    assert pakete.abweichungen(repo.laden(da.id)) == ["Beschleunigungssensor"]
    # Ein Update des Pakets behält die Wahl hier
    baum["description"] = "Knie weich, Scheitel nach oben, länger."
    pakete.importieren(paket_lesen(qigong(version=2) | {"exercises": [baum, tief]}))
    nach_update = repo.laden(da.id)
    assert nach_update.description.endswith("länger.")
    assert nach_update.beschleunigung == SensorWahl(atmung=False)
    assert pakete.zuruecksetzen([da.id]) == 1
    assert repo.laden(da.id).beschleunigung == SensorWahl(atmung=True)

    # Export → Import auf einem anderen Gerät
    repo.speichern(u)
    anderes = oeffnen(tmp_path / "anderes.db")
    seed_einspielen(anderes)
    PaketRepo(anderes).importieren(paket_lesen(paket_json(Paket(id=paket_id("B"), name="B"), [u])))
    assert ExerciseRepo(anderes).laden(u.id).beschleunigung == wahl
    anderes.close()


def test_plan_speichern_behaelt_uebungen_deaktivierter_pakete(con) -> None:
    """D4: `laden` blendet Übungen deaktivierter Pakete aus, `speichern` darf sie nicht
    löschen — Aktivieren stellt den Plan vollständig her (Migration 017)."""
    pakete = PaketRepo(con)
    plaene = PlanRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum, _tief = inhalt.uebungen
    plan = Plan(name="Morgens", subject_id=None)
    plaene.speichern(plan)
    plaene.uebung_hinzufuegen(plan.id, baum.id)
    plaene.uebung_hinzufuegen(plan.id, seed_id("wadenheben"))

    pakete.deaktivieren(inhalt.paket.id)
    geladen = plaene.laden(plan.id)
    assert [i.exercise_id for i in geladen.items] == [seed_id("wadenheben")]
    geladen.name = "Morgens neu"
    plaene.speichern(geladen)

    pakete.aktivieren(inhalt.paket.id)
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [
        baum.id,
        seed_id("wadenheben"),
    ]


def test_entfernen_beendet_plaene_aus_kurskapiteln(con) -> None:
    """K22: Pläne aus Kapiteln eines entfernten Pakets stehen nicht mehr als Tagesplan."""
    from trainingsapp.core.models import Subject
    from trainingsapp.data.repositories import SubjectRepo

    pakete = PaketRepo(con)
    kurse = KursRepo(con)
    plaene = PlanRepo(con)
    ich = Subject(name="Ich")
    SubjectRepo(con).speichern(ich)
    roh = qigong()
    roh["kurse"] = [
        {
            "key": "k1",
            "name": "Kurs A",
            "kapitel": [
                {
                    "key": "a",
                    "titel": "A",
                    "text": "x",
                    "plaene": [{"name": "Täglich", "uebungen": [{"uebung": "baum"}]}],
                }
            ],
        }
    ]
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt)
    kurs = kurse.laden(inhalt.kurse[0].id)
    kurse.starten(kurs, ich.id)
    assert [p.name for p in plaene.alle(ich.id) if p.kurs_kapitel_id] == ["Täglich"]

    pakete.entfernen(inhalt.paket.id)
    assert [p.name for p in plaene.alle(ich.id) if p.kurs_kapitel_id] == []
    zeile = con.execute(
        "SELECT active FROM plan WHERE course_chapter_id = ?", (kurs.kapitel[0].id,)
    ).fetchone()
    assert zeile["active"] == 0


def test_herkunft_nachtragen_installiert_entferntes_paket_nicht(con) -> None:
    """K25: Nur ein Import holt ein entferntes Paket zurück."""
    pakete = PaketRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    pakete.entfernen(inhalt.paket.id)
    assert pakete.laden(inhalt.paket.id).entfernt is not None
    pakete.herkunft_nachtragen(inhalt)
    assert pakete.laden(inhalt.paket.id).entfernt is not None
    pakete.importieren(inhalt)
    assert pakete.laden(inhalt.paket.id).entfernt is None


def test_paket_lesen_faengt_kaputte_felder_statt_abzustuerzen() -> None:
    """K15–K17: Fremddaten enden in `PaketFehler` oder einem Problemtext — nie in
    AttributeError, OverflowError oder einem Absturz beim Anzeigen."""
    faelle = [
        {"result_spec": {"fields": ["abc"]}},
        {"result_spec": {"fields": "x"}},
        {"timer": [{"name": "T", "abschnitte": [{"name": "a", "dauer_s": 1e400}]}]},
        {"timer": [{"name": "T", "abschnitte": [{"name": "a", "dauer_s": 30}], "runden": 1e400}]},
    ]
    for extra in faelle:
        roh = qigong()
        roh["exercises"][0] |= extra
        try:
            paket_lesen(roh)
        except PaketFehler:
            continue
        # gelesen — nur die Rundenzahl wird still auf ihr Maximum gedeckelt
        assert "runden" in extra["timer"][0]


def test_medien_mit_fremdem_schema_fallen_beim_import_weg() -> None:
    """S1: ``intent://``, ``tel:``, ``http://`` öffnet die App nicht — das Medium fällt weg,
    Übung und Kapitel bleiben (keine Fehlermeldung, nur https:// und mailto: zählen)."""
    roh = qigong()
    roh["exercises"][0]["media"] = [
        {"uri": "intent://scan/#Intent;scheme=zxing;end"},
        {"uri": "https://example.org/baum.mp4", "title": "Video"},
        {"uri": "tel:+4912345"},
        {"uri": "http://example.org/unverschluesselt.mp4"},
    ]
    roh["kurse"] = [
        {
            "key": "k",
            "name": "K",
            "kapitel": [
                {
                    "key": "a",
                    "titel": "A",
                    "text": "x",
                    "media": [
                        {"kind": "audio", "uri": "file:///sdcard/a.mp3"},
                        {"kind": "audio", "uri": "mailto:praxis@example.org"},
                        {"kind": "audio", "uri": "HTTPS://example.org/a.mp3"},
                    ],
                }
            ],
        }
    ]
    inhalt = paket_lesen(roh)
    (baum, _) = inhalt.uebungen
    assert [(m.uri, m.title) for m in baum.media] == [("https://example.org/baum.mp4", "Video")]
    (kurs,) = inhalt.kurse
    assert [m.uri for m in kurs.kapitel[0].media] == [
        "mailto:praxis@example.org",
        "HTTPS://example.org/a.mp3",
    ]


def test_ids_aus_paketen_sind_eng_gefasst() -> None:
    """S6: `/`, `?`, Leerzeichen oder Kilobytes in einer ID brächen Routen und Datenbank —
    `^[A-Za-z0-9_-]{1,64}$`, sonst `PaketFehler` mit Hinweis; UUIDs und Schlüssel gehen."""
    kaputt = ["baum/tief", "a b", "x?y=1", "ä", "i" * 65, "<script>"]
    for falsch in kaputt:
        with pytest.raises(PaketFehler, match="ID des Pakets"):
            paket_lesen(qigong(id=falsch))
        roh = qigong()
        roh["exercises"][0]["id"] = falsch
        with pytest.raises(PaketFehler, match="ID der Übung"):
            paket_lesen(roh)
        kurs = {"key": "k", "name": "K", "kapitel": [{"key": "a", "titel": "A", "text": "x"}]}
        roh = qigong()
        roh["kurse"] = [kurs | {"id": falsch}]
        with pytest.raises(PaketFehler, match="ID des Kurses"):
            paket_lesen(roh)
        roh = qigong()
        roh["kurse"] = [kurs | {"kapitel": [kurs["kapitel"][0] | {"id": falsch}]}]
        with pytest.raises(PaketFehler, match="ID von Kapitel 1"):
            paket_lesen(roh)
    # Gültig: UUIDs, Schlüssel, 64 Zeichen; leer = keine ID (dann aus dem Schlüssel)
    roh = qigong(id="2c1194ea-67ba-536d-aa7d-bf74bc3c73d4")
    roh["exercises"][0]["id"] = "i" * 64
    roh["exercises"][1]["id"] = ""
    inhalt = paket_lesen(roh)
    assert inhalt.paket.id == "2c1194ea-67ba-536d-aa7d-bf74bc3c73d4"
    from trainingsapp.core.pakete import uebung_id

    assert [u.id for u in inhalt.uebungen] == ["i" * 64, uebung_id(inhalt.paket.id, "baum_tief")]


def test_kurzform_liest_keine_attribute_und_keine_formatangaben() -> None:
    """S7 (vorher K18): Die Kurzform ersetzt nur ``{feldschlüssel}`` — ``{a.__class__}``,
    ``{reps:d}`` oder ``{reps[0]}`` zeigen nie Internes, sondern lassen die Vorlage
    „nicht passen“; angezeigt werden dann die Felder. Das gilt auch für Vorlagen aus
    `spec_snapshot_json`, darum braucht der Import keine eigene Prüfung mehr."""
    from trainingsapp.core.result_spec import FieldSpec, FieldType, ResultSpec

    for vorlage in ("{a.__class__}", "{a.__class__.__mro__}", "{a:d}", "{a[0]}", "{a!r}"):
        roh = qigong()
        roh["exercises"][0]["result_spec"] = {
            "fields": [{"key": "a", "type": "int", "label": "A"}],
            "shorthand": vorlage,
        }
        (u, _) = paket_lesen(roh).uebungen
        text = u.result_spec.format_shorthand({"a": 12})
        assert text == "12" and "class" not in text, vorlage
    # Gültige Vorlagen wie bisher — auch die Fälle, in denen sie nicht zu den Werten passt
    spec = ResultSpec(
        fields=[
            FieldSpec("sets", FieldType.INT, "Sätze"),
            FieldSpec("reps", FieldType.INT, "Wdh."),
        ],
        shorthand="{sets}x{reps}",
    )
    assert spec.format_shorthand({"sets": 3, "reps": 15}) == "3x15"
    assert spec.format_shorthand({"reps": 15}) == "15"
    assert SPEC_WINKEL.format_shorthand({"angle": 45}) == "45°"


def test_kursbedingung_mit_unendlichem_soll_wird_abgelehnt() -> None:
    """K17: `int(inf)` stürzte beim Anzeigen des Kurses ab."""
    for soll in (1e400, "1e400", float("nan")):
        roh = qigong()
        roh["kurse"] = [
            {
                "key": "k",
                "name": "K",
                "kapitel": [
                    {
                        "key": "a",
                        "titel": "A",
                        "text": "x",
                        "bedingung": {"art": "tage", "soll": soll},
                    }
                ],
            }
        ]
        with pytest.raises(PaketFehler):
            paket_lesen(roh)


def test_kennzahlen_ueberstehen_none_und_text_in_satzliste() -> None:
    """K19: `result={"reps": [15, None]}` stürzte das Speichern jedes Eintrags ab."""
    from trainingsapp.core.result_spec import SPEC_SAETZE_WDH

    assert SPEC_SAETZE_WDH.kennzahlen({"reps": [15, None, "abc", 5]}) == [
        ("reps:sum", 20.0, "Wdh."),
        ("reps:max", 15.0, "Wdh."),
    ]
    assert SPEC_SAETZE_WDH.kennzahlen({"reps": [None]}) == []
    assert SPEC_WINKEL.format_shorthand({"angle": [1, 2]}) != ""  # Vorlage passt nicht → Felder


def test_paketstand_mit_altem_feldnamen_gilt_als_unveraendert() -> None:
    """K20: „Zeit gesamt“ im gespeicherten Paketstand ist dasselbe wie „Zeit“ heute."""
    from trainingsapp.core.pakete import abweichungen, stand, zusammenfuehren
    from trainingsapp.core.result_spec import FieldSpec, FieldType, ResultSpec

    u = Exercise(
        name="Lauf",
        result_spec=ResultSpec(
            fields=[FieldSpec("duration", FieldType.DURATION, "Zeit", unit="s")]
        ),
    )
    alt = stand(u)
    alt["result_spec"]["fields"][0]["label"] = "Zeit gesamt"
    assert abweichungen(u, alt) == []
    soll = stand(u) | {"description": "neu"}
    assert zusammenfuehren(alt, stand(u), soll)["description"] == "neu"


# ---------------------------------------------------------------------------
# Pläne im Paket (Formatversion 3, Ben 28.10.2026)
# ---------------------------------------------------------------------------


def qigong_mit_plan(**aenderungen: object) -> dict:
    roh = qigong(**aenderungen)
    roh["plaene"] = [
        {
            "key": "morgen",
            "name": "Morgenroutine",
            "beschreibung": "Fünf Minuten stehen.",
            "wochentage": [0, 2, 4],
            "uebungen": [{"uebung": "baum", "ziel": {"hold": [300]}}, {"uebung": "baum_tief"}],
        }
    ]
    return roh


def _profil(con, name: str = "Ich"):
    from trainingsapp.core.models import Subject
    from trainingsapp.data.repositories import SubjectRepo

    s = Subject(name=name)
    SubjectRepo(con).speichern(s)
    return s


def test_plaene_im_paket_lesen_bauen_und_platzhalter_ueberlesen() -> None:
    inhalt = paket_lesen(qigong_mit_plan())
    (plan,) = inhalt.plaene
    assert plan.key == "morgen" and plan.vorlage.wochentage == [0, 2, 4]
    assert plan.vorlage.items[0].exercise_id == inhalt.uebungen[0].id  # Schlüssel → ID
    roh = paket_bauen(inhalt.paket, inhalt.uebungen, plaene=inhalt.plaene)
    assert roh["version"] == 3 and roh["plaene"][0]["key"] == "morgen"
    assert paket_lesen(roh).plaene[0].vorlage.items[1].exercise_id == inhalt.uebungen[1].id
    # Platzhalter eines künftigen Kurses (P90) werden überlesen, nicht abgelehnt
    roh2 = qigong_mit_plan()
    roh2["plaene"][0]["uebungen"].append(
        {"uebung": "$auswahl", "ziel": {"duration": "$test.duration"}}
    )
    roh2["plaene"][0]["uebungen"][0]["ziel"]["duration"] = "$test.duration"
    gelesen = paket_lesen(roh2)
    assert [i.exercise_id for i in gelesen.plaene[0].vorlage.items] == [
        inhalt.uebungen[0].id,
        inhalt.uebungen[1].id,
    ]
    assert gelesen.plaene[0].vorlage.items[0].target == {"hold": [300]}
    with pytest.raises(PaketFehler):
        paket_lesen({"paket": {"name": "X"}, "plaene": [{"key": "a"}]})  # ohne Name
    with pytest.raises(PaketFehler):
        paket_lesen({"paket": {"name": "X"}, "plaene": [{"name": "A", "uebungen": []}]})


def test_import_legt_plaene_im_profil_an_und_laesst_geaenderte(con) -> None:
    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich, du = _profil(con, "Ich"), _profil(con, "Du")
    inhalt = paket_lesen(qigong_mit_plan())
    vorschau = pakete.vorschau(inhalt, ich.id)
    assert vorschau.plaene == {"morgen": Status.NEU}
    assert "1 Plan neu — in deinem Profil" in vorschau.zusammenfassung()
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    assert plan.name == "Morgenroutine" and plan.subject_id == ich.id
    assert plan.package_id == inhalt.paket.id and plan.package_key == "morgen"
    assert [i.exercise_id for i in plan.items] == [u.id for u in inhalt.uebungen]
    assert plan.items[0].target == {"hold": [300]} and plan.wochentage == [0, 2, 4]
    assert plan in plaene.alle(ich.id) and plaene.des_pakets(inhalt.paket.id, du.id) == []
    # Das andere Profil bekommt ihn beim Start nachgelegt
    assert [p.name for p in pakete.plaene_nachlegen(du.id)] == ["Morgenroutine"]
    assert pakete.plaene_nachlegen(du.id) == []
    # Unverändert → der Import schreibt nichts; neue Fassung → bekommt den Stand
    assert pakete.vorschau(inhalt, ich.id).plaene == {"morgen": Status.UNVERAENDERT}
    neu = qigong_mit_plan(version=2)
    neu["plaene"][0]["wochentage"] = [1, 3]
    pakete.importieren(paket_lesen(neu), subject_id=ich.id)
    assert plaene.laden(plan.id).wochentage == [1, 3]
    # Von der Person geändert → bleibt
    geaendert = plaene.laden(plan.id)
    geaendert.wochentage = [5]
    plaene.speichern(geaendert)
    neu2 = qigong_mit_plan(version=3)
    neu2["plaene"][0]["wochentage"] = [0]
    vorschau = pakete.vorschau(paket_lesen(neu2), ich.id)
    assert vorschau.plaene == {"morgen": Status.EIGENE}
    pakete.importieren(paket_lesen(neu2), subject_id=ich.id)
    assert plaene.laden(plan.id).wochentage == [5]
    # Im Papierkorb → bleibt dort, auch beim Nachlegen
    plaene.loeschen(plan.id)
    assert pakete.vorschau(paket_lesen(neu2), ich.id).plaene == {"morgen": Status.GELOESCHT}
    assert pakete.plaene_nachlegen(ich.id) == []


def test_import_traegt_sensor_und_takt_je_planuebung_und_plan_bleibt_paketplan(con) -> None:
    """Prüfrunde A6, Befund 1: `beschleunigung`/`takt` je Planübung kommen beim Import in die
    Planübung (Installation, Nachlegen, neue Fassung) — und der Plan stimmt danach mit seinem
    Paketstand überein, sonst gälte er bei der nächsten Fassung als von der Person geändert
    (`Status.EIGENE`) und bekäme kein Update mehr."""
    from trainingsapp.core.pakete import paketplan_aus, plan_stand
    from trainingsapp.core.takt import AUS
    from trainingsapp.core.zaehlen import SensorWahl

    takt = {
        "name": "4-6",
        "phasen": [{"name": "ein", "dauer_s": 4, "art": "ein"}, {"dauer_s": 6, "art": "aus"}],
    }

    def fassung(version: int, wochentage: list[int]) -> dict:
        roh = qigong_mit_plan(version=version)
        roh["plaene"][0]["wochentage"] = wochentage
        roh["plaene"][0]["uebungen"][0]["takt"] = takt
        roh["plaene"][0]["uebungen"][1]["beschleunigung"] = {"atmung": True}
        roh["plaene"][0]["uebungen"][1]["takt"] = {}
        return roh

    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich, du = _profil(con, "Ich"), _profil(con, "Du")
    inhalt = paket_lesen(fassung(1, [0, 2, 4]))
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    baum, tief = plan.items
    assert baum.takt is not None and baum.takt.name == "4-6" and baum.acc is None
    assert tief.acc == SensorWahl(atmung=True) and tief.takt is AUS
    assert plan_stand(paketplan_aus(plan, "morgen")) == plan.package_standard
    # Nachgelegt im anderen Profil: dasselbe
    (nachgelegt,) = pakete.plaene_nachlegen(du.id)
    assert nachgelegt.items[0].takt is not None and nachgelegt.items[0].takt.name == "4-6"
    assert nachgelegt.items[1].acc == SensorWahl(atmung=True) and nachgelegt.items[1].takt is AUS
    # Neue Fassung: der Plan ist nicht von der Person geändert — er bekommt den Stand
    neu = paket_lesen(fassung(2, [1, 3]))
    assert pakete.vorschau(neu, ich.id).plaene == {"morgen": Status.GEAENDERT}
    pakete.importieren(neu, subject_id=ich.id)
    plan = plaene.laden(plan.id)
    assert plan.wochentage == [1, 3] and plan.items[0].takt.name == "4-6"
    assert plan.items[1].acc == SensorWahl(atmung=True) and plan.items[1].takt is AUS


def test_paket_entfernen_nimmt_seine_plaene_und_inhalt_kennt_sie(con) -> None:
    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich = _profil(con)
    inhalt = paket_lesen(qigong_mit_plan())
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    assert [p.key for p in pakete.paketplaene(inhalt.paket.id)] == ["morgen"]
    assert [p.key for p in pakete.inhalt(inhalt.paket.id).plaene] == ["morgen"]
    pakete.deaktivieren(inhalt.paket.id)
    assert plan.id not in [p.id for p in plaene.alle(ich.id)]  # unsichtbar wie die Übungen
    pakete.aktivieren(inhalt.paket.id)
    assert plan.id in [p.id for p in plaene.alle(ich.id)]
    pakete.entfernen(inhalt.paket.id)
    assert plaene.laden(plan.id) is None and plaene.laden(plan.id, mit_geloeschten=True).deleted_at
    assert plan.id in [p.id for p in plaene.papierkorb(ich.id)]


def test_quelle_art_datei(con) -> None:
    pakete = PaketRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    pakete.quelle_setzen(inhalt.paket.id, "https://x/q.json", "datei")
    p = pakete.laden(inhalt.paket.id)
    assert p.quelle == "https://x/q.json" and p.quelle_art == "datei"
    pakete.quelle_setzen(inhalt.paket.id, None)
    assert pakete.laden(inhalt.paket.id).quelle_art == "index"


def test_ablauf_reist_im_paket_mit_positionen_und_kommt_als_graph_zurueck(con) -> None:
    """G4 (`docs/plan_verzweigungen.md` §8): der gezeichnete Ablauf eines Plans steht im Paket
    als ``ablauf`` mit Positionen („#n“, Fragen „?n“) und Beinamen je Planübung; der Import
    macht daraus wieder Kanten mit den IDs der neuen Planübungen, der Plan stimmt mit seinem
    Paketstand überein."""
    from trainingsapp.core import ablauf as ab
    from trainingsapp.core.ablauf import Ablauf, Frage, Kante
    from trainingsapp.core.pakete import paketplan_aus, plan_stand

    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich = _profil(con, "Ich")
    roh = qigong_mit_plan(version=1)
    roh["plaene"][0]["uebungen"][1]["beiname"] = "2. Durchgang"
    roh["plaene"][0]["ablauf"] = {
        "an": True,
        "start": "#1",
        "fragen": [{"id": "?1", "text": "Druck?"}],
        "kanten": [
            {"von": "#1", "nach": "?1", "ausloeser": "zeit"},
            {"von": "?1", "nach": "#2", "ausloeser": "skala", "n": 0, "bis": 6},
            {"von": "?1", "nach": "#1", "ausloeser": "skala", "n": 7, "text": "noch einmal"},
            {"von": "#2", "nach": ab.ENDE},
        ],
    }
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    a, b = plan.items
    assert b.beiname == "2. Durchgang" and plan.ablauf.an and plan.ablauf.start == a.id
    (frage,) = plan.ablauf.fragen
    assert frage.text == "Druck?" and frage.id != "?1"
    assert [(k.von, k.nach) for k in plan.ablauf.kanten] == [
        (a.id, frage.id),
        (frage.id, b.id),
        (frage.id, a.id),
        (b.id, ab.ENDE),
    ]
    assert plan.ablauf.kanten[1].bis == 6 and plan.ablauf.kanten[2].text == "noch einmal"
    assert plan_stand(paketplan_aus(plan, "morgen")) == plan.package_standard
    # Export eines eigenen Plans: Positionen statt IDs
    eigen = plaene.laden(plan.id)
    eigen.ablauf = Ablauf(True, b.id, (Kante(b.id, a.id, ab.WDH, 12),), (Frage("x", "F"),))
    d = paketplan_aus(eigen, "k").to_dict()
    assert d["ablauf"]["start"] == "#2" and d["ablauf"]["kanten"][0] == {
        "von": "#2",
        "nach": "#1",
        "ausloeser": "wdh",
        "n": 12,
    }
    assert d["ablauf"]["fragen"][0]["id"] == "?1" and d["uebungen"][1]["beiname"] == "2. Durchgang"


def test_geleerter_ablauf_uebersteht_die_rundreise_im_paket(con) -> None:
    """Ben, 16.11.2026 (`docs/plan_verzweigungen.md` §8.13): Ein geleerter Ablauf — das Workout
    hat keinen Start, nichts setzt sich von selbst hinein — reist mit seinem Vermerk
    ``ohne_start``: Export → Import kommt wieder leer an, nicht als Kette der Liste."""
    from trainingsapp.core import ablauf as ab
    from trainingsapp.core.ablauf import Ablauf
    from trainingsapp.core.pakete import paketplan_aus

    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich, du = _profil(con, "Ich"), _profil(con, "Du")
    leer = Ablauf(an=True, ohne_start=True)
    inhalt = paket_lesen(qigong_mit_plan(version=1))
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    plaene.ablauf_setzen(plan.id, leer)
    # Export: nur das Zeichen und der Vermerk — keine Kanten, kein Start
    d = paketplan_aus(plaene.laden(plan.id), "morgen").to_dict()
    assert d["ablauf"] == {"an": True, "ohne_start": True}
    assert ab.ablauf_pruefen(d["ablauf"]) == ([], [])  # `trainingsapp-paket pruefen` nimmt ihn
    # Import in ein anderes Profil: leer, kein Knoten im Bild, kein Start
    roh = qigong_mit_plan(version=2)
    roh["plaene"][0] = d
    pakete.importieren(paket_lesen(roh), subject_id=du.id)
    (neu,) = plaene.des_pakets(inhalt.paket.id, du.id)
    ids = [it.id for it in neu.items]
    assert neu.ablauf == leer and len(ids) == 2
    assert ab.im_bild(neu.ablauf, ids) == [] and neu.ablauf.startknoten(ids) is None
    # Ohne den Vermerk (eine ältere App schreibt und liest ihn nicht) folgt der Plan der Liste
    roh["plaene"][0]["ablauf"] = {"an": True}
    roh["paket"]["version"] = 3
    pakete.importieren(paket_lesen(roh), subject_id=du.id)
    (neu,) = plaene.des_pakets(inhalt.paket.id, du.id)
    assert ab.im_bild(neu.ablauf, [it.id for it in neu.items]) == [it.id for it in neu.items]


def test_paketversion_x_y_z_wird_zur_zahl() -> None:
    """Ben, 9.11.2026: Versionen mit Stellen — gespeichert als X·10000 + Y·100 + Z, damit ältere
    Apps weiter vergleichen; eine ganze Zahl bleibt, was sie war (4 = 0.0.4)."""
    roh = {
        "paket": {"name": "Qigong", "version": "0.1.2"},
        "exercises": [{"key": "baum", "name": "Baum", "spec": "halten"}],
    }
    inhalt = paket_lesen(roh)
    assert inhalt.paket.version == 102
    assert paket_bauen(inhalt.paket, inhalt.uebungen)["paket"]["version"] == 102  # die Zahl
    roh["paket"]["version"] = 4
    assert paket_lesen(roh).paket.version == 4
    for falsch in ("1.2", "1.100.0", "eins", 2.5, True):
        roh["paket"]["version"] = falsch
        with pytest.raises(PaketFehler, match=r"X\.Y\.Z"):
            paket_lesen(roh)


def test_update_je_abschnitt_hinweis_und_uebernehmen(con) -> None:
    """U1 (Ben, 9.11.2026, `docs/plan_paketinhalte.md` §6): Ein eigener Abschnitt hält keine
    Korrektur mehr fern; wo beide geändert haben, bleibt die eigene Fassung mit Hinweis —
    „Paketfassung übernehmen“ holt sie je Abschnitt; „Auf Paketstand“ räumt alles auf."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    roh = qigong()
    roh["exercises"][0]["description"] = (
        "Knie weich, Scheitel nach oben.\n## Atmen\nruhig in den Bauch"
    )
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt)
    baum = repo.laden(inhalt.uebungen[0].id)
    # Eigene Fassung: der Atem-Abschnitt geändert, ein eigener Abschnitt dazu
    baum.description = (
        "Knie weich, Scheitel nach oben.\n## Atmen\ntief und langsam\n## Für Ben\nmorgens"
    )
    repo.speichern(baum)

    # Das Paket korrigiert den Anfang und den Atem-Abschnitt und bringt einen neuen
    roh = qigong(version=2)
    roh["exercises"][0]["description"] = (
        "Knie weich, Scheitel zur Decke.\n## Atmen\nruhig in den Bauch, Schultern locker"
        "\n## Wie lange\n5 Minuten"
    )
    vorschau = pakete.importieren(paket_lesen(roh))
    assert vorschau.hinweise[baum.id] == [Hinweis("description", "atmen")]
    baum = repo.laden(baum.id)
    assert baum.description == (
        "Knie weich, Scheitel zur Decke.\n## Atmen\ntief und langsam\n## Wie lange\n5 Minuten"
        "\n## Für Ben\nmorgens"
    )
    assert pakete.hinweise(baum.id) == [Hinweis("description", "atmen")]
    unterschiede = pakete.vergleich(baum.id)
    assert [(u.titel, u.uebernehmbar) for u in unterschiede] == [
        ("Beschreibung › Atmen", True),
        ("Beschreibung › Für Ben", False),
    ]
    # Paketfassung des Abschnitts übernehmen: der eigene Abschnitt bleibt, der Hinweis geht
    assert pakete.paketfassung_uebernehmen(baum.id, "description", "atmen")
    baum = repo.laden(baum.id)
    assert "ruhig in den Bauch, Schultern locker" in baum.description
    assert baum.description.endswith("## Für Ben\nmorgens")
    assert pakete.hinweise(baum.id) == []
    # Auf Paketstand: alles wie im Paket, keine Hinweise
    assert pakete.zuruecksetzen([baum.id]) == 1
    assert pakete.vergleich(baum.id) == []


def test_update_medien_je_eintrag(con) -> None:
    """Ein eigener Link hält keinen neuen Link des Pakets mehr fern (U1)."""
    pakete = PaketRepo(con)
    repo = ExerciseRepo(con)
    roh = qigong()
    roh["exercises"][0]["media"] = [{"kind": "video", "uri": "https://x.org/a", "title": "A"}]
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt)
    baum = repo.laden(inhalt.uebungen[0].id)
    baum.media = [*baum.media, Media(uri="https://x.org/mein", title="Mein Video")]
    repo.speichern(baum)
    roh = qigong(version=2)
    roh["exercises"][0]["media"] = [
        {"kind": "video", "uri": "https://x.org/a", "title": "A"},
        {"kind": "video", "uri": "https://x.org/neu", "title": "Neu"},
    ]
    pakete.importieren(paket_lesen(roh))
    assert [m.uri for m in repo.laden(baum.id).media] == [
        "https://x.org/a",
        "https://x.org/neu",
        "https://x.org/mein",
    ]


def test_paketplan_update_je_planuebung_neu_laden_und_wieder_anlegen(con) -> None:
    """U2 (Ben, 9.11.2026, `docs/plan_paketinhalte.md` §9): Ein Paketplan, den die Person
    geändert hat, bekommt Updates je Planübung — Eigenes und Herausgenommenes bleibt, Neues kommt
    dazu, IDs bleiben. „Plan neu laden“ holt Fehlendes zurück (Eigenes bleibt) oder setzt ganz
    auf den Paketstand; ein gelöschter Paketplan lässt sich wieder anlegen."""
    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich = _profil(con)
    roh = qigong_mit_plan()
    roh["plaene"][0]["uebungen"][0]["beschreibung"] = "## Im Plan\nmorgens am Fenster"
    roh["plaene"][0]["uebungen"][0]["medien"] = [
        {"kind": "video", "uri": "https://x.org/baum", "title": "Baum im Plan"},
        {"kind": "video", "uri": "intent://boese"},  # die App öffnet es nicht — fällt weg
    ]
    inhalt = paket_lesen(roh)
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    baum, tief = plan.items
    assert baum.description == "## Im Plan\nmorgens am Fenster"
    assert [m.uri for m in baum.media] == ["https://x.org/baum"]
    # Eigene Fassung: Ziel des Baums geändert, die tiefe Variante herausgenommen
    baum.target = {"hold": [600]}
    plan.items = [baum]
    plaene.speichern(plan)

    # Neue Fassung: anderer Name, neue Beschreibung des Plans, eine dritte Planübung
    roh = qigong_mit_plan(version=2)
    roh["plaene"][0]["name"] = "Morgenroutine kurz"
    roh["plaene"][0]["uebungen"].append({"uebung": "baum", "ziel": {"hold": [60]}})
    neu = paket_lesen(roh)
    assert pakete.vorschau(neu, ich.id).plaene == {"morgen": Status.GEAENDERT}
    pakete.importieren(neu, subject_id=ich.id)
    plan = plaene.laden(plan.id)
    assert plan.name == "Morgenroutine kurz"
    assert [(i.exercise_id, i.target) for i in plan.items] == [
        (baum.exercise_id, {"hold": [600]}),  # eigenes Ziel bleibt
        (baum.exercise_id, {"hold": [60]}),  # neu aus dem Paket
    ]
    assert plan.items[0].id == baum.id  # dieselbe Planübung
    # „Plan neu laden“: Fehlendes zurückholen — die tiefe Variante kommt wieder, Eigenes bleibt
    zurueck, mehr = pakete.plan_neu_laden_vorschau(plan.id)
    assert zurueck == ["Stehen wie ein Baum, tief"] and mehr
    plan = pakete.plan_neu_laden(plan.id, hart=False)
    assert [i.target for i in plan.items] == [{"hold": [600]}, None, {"hold": [60]}]
    # Auf Paketstand: alles wie im Paket
    plan = pakete.plan_neu_laden(plan.id, hart=True)
    assert [i.target for i in plan.items] == [{"hold": [300]}, None, {"hold": [60]}]
    assert plan.items[0].id == baum.id
    # Gelöscht und wieder angelegt
    plaene.loeschen(plan.id)
    assert [z for _, _, z in pakete.paketplaene_im_profil(inhalt.paket.id, ich.id)] == [
        "papierkorb"
    ]
    plaene.endgueltig_loeschen(plan.id)
    assert [z for _, _, z in pakete.paketplaene_im_profil(inhalt.paket.id, ich.id)] == ["geloescht"]
    wieder = pakete.plan_wieder_anlegen(inhalt.paket.id, "morgen", ich.id)
    assert wieder is not None and wieder.id == plan.id
    assert [i.exercise_id for i in plaene.laden(plan.id).items] == [
        baum.exercise_id,
        tief.exercise_id,
        baum.exercise_id,
    ]
    assert [z for _, _, z in pakete.paketplaene_im_profil(inhalt.paket.id, ich.id)] == ["aktiv"]


def test_export_mit_plannamen_ausserhalb_des_schluessels_bleibt_lesbar():
    """K34: Leerzeichen, Umlaut, Klammer im Plannamen — der Export muss sich einlesen lassen."""
    from trainingsapp.core.models import Plan, PlanItem
    from trainingsapp.core.pakete import (
        Paket,
        paket_json,
        paket_lesen,
        paketplaene_aus,
    )

    u = Exercise(name="Brücke")
    namen = ["Rücken stark", "Plan (neu)", "Plan neu", "Knie-Reha Woche 1", "Morgens"]
    plaene = [Plan(name=n, items=[PlanItem(exercise_id=u.id)]) for n in namen]
    text = paket_json(Paket(id="p1", name="Test"), [u], plaene=paketplaene_aus(plaene))
    inhalt = paket_lesen(text)
    assert [p.vorlage.name for p in inhalt.plaene] == namen
    assert [p.key for p in inhalt.plaene] == [
        "ruecken-stark",
        "plan-neu",
        "plan-neu-2",
        "knie-reha-woche-1",
        "morgens",
    ]


def test_plan_ohne_gueltigen_schluessel_wird_gefaltet_statt_abgelehnt():
    """K34: Dateien aus 0.3.29–0.3.85 tragen den Plannamen als Schlüssel."""
    import json as _json

    from trainingsapp.core.pakete import Paket, paket_json, paket_lesen

    u = Exercise(name="Brücke")
    roh = _json.loads(paket_json(Paket(id="p1", name="Test"), [u]))
    roh["plaene"] = [
        {"key": "rücken stark", "name": "Rücken stark", "uebungen": [{"uebung": u.id}]}
    ]
    inhalt = paket_lesen(_json.dumps(roh))
    assert inhalt.plaene[0].key == "ruecken-stark"


def test_update_eines_paketplans_laesst_was_das_format_nicht_kennt(con) -> None:
    """K35: Timer der Planübung, eigene Chips, Plan-Takt und Workout-Schalter stehen nicht im
    Paketformat — ein Update (auch still im Modus „Alle“) und „Fehlendes zurückholen“ setzen
    sie nicht zurück; „Auf Paketstand“ schon."""
    from trainingsapp.core.takt import Takt

    def fassung(version: int, wochentage: list[int]) -> dict:
        roh = qigong_mit_plan(version=version)
        roh["plaene"][0]["wochentage"] = wochentage
        return roh

    pakete, plaene = PaketRepo(con), PlanRepo(con)
    ich = _profil(con, "Ich")
    inhalt = paket_lesen(fassung(1, [0, 2, 4]))
    pakete.importieren(inhalt, subject_id=ich.id)
    (plan,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    plan.items[0].timer = {"modus": "aus"}
    plan.items[0].quick = {"reps": [8, 10]}
    plan.takt = Takt.aus_dict({"name": "Atmung 4-6", "phasen": [{"dauer_s": 4}, {"dauer_s": 6}]})
    plan.workout = True
    plaene.speichern(plan)
    pakete.importieren(paket_lesen(fassung(2, [1, 3])), subject_id=ich.id)
    (danach,) = plaene.des_pakets(inhalt.paket.id, ich.id)
    assert danach.wochentage == [1, 3]  # das Update kam an
    assert danach.items[0].timer == {"modus": "aus"} and danach.items[0].quick == {"reps": [8, 10]}
    assert danach.takt is not None and danach.takt.name == "Atmung 4-6" and danach.workout
    weich = pakete._neu_geladen(danach, pakete.paketplan_fuer(danach), hart=False)
    assert weich.items[0].timer == {"modus": "aus"} and weich.workout
    hart = pakete._neu_geladen(danach, pakete.paketplan_fuer(danach), hart=True)
    assert hart.items[0].timer == {} and hart.takt is None and not hart.workout


def test_wieder_installieren_behaelt_eigenes_an_den_uebungen(con) -> None:
    """K37: „Paket entfernen“ + „Wieder installieren“ holt die Übungen zurück, wie sie waren —
    eigene Abschnitte der Beschreibung und das eigene Symbolbild bleiben (wie bei Update und
    Reset); „Auf Paketstand“ gibt es weiterhin daneben."""
    pakete, repo = PaketRepo(con), ExerciseRepo(con)
    inhalt = paket_lesen(qigong())
    pakete.importieren(inhalt)
    baum = repo.laden(inhalt.uebungen[0].id)
    baum.description = baum.description + "\n\n## Meins\nLinks beginnen."
    baum.image_path = "Symbole/baum.jpg"
    repo.speichern(baum)
    pakete.entfernen(inhalt.paket.id)
    pakete.importieren(pakete.inhalt(inhalt.paket.id))
    wieder = repo.laden(baum.id)
    assert wieder is not None and "Links beginnen." in wieder.description
    assert wieder.image_path == "Symbole/baum.jpg"
    assert pakete.abweichungen(wieder) != []  # weiter als „geändert“ erkennbar


def test_was_eine_paketdatei_ausloest_ist_ein_paketfehler(con) -> None:
    """K38: Die Oberfläche fängt `PaketFehler` — die Kapitel-ID eines anderen Kurses darf
    nicht als nackter `ValueError` durch den Importdialog und die Update-Prüfung fallen."""
    from trainingsapp.core.pakete import PaketFehler

    def kurs(paket: str, kapitel_id: str) -> dict:
        return {
            "paket": {"name": paket, "version": 1},
            "exercises": [{"key": "a", "name": f"Übung {paket}"}],
            "kurse": [{"name": f"Kurs {paket}", "kapitel": [{"id": kapitel_id, "titel": "Eins"}]}],
        }

    pakete = PaketRepo(con)
    pakete.importieren(paket_lesen(kurs("Erstes", "kap-1")))
    with pytest.raises(PaketFehler, match="gehört schon zum Kurs"):
        pakete.importieren(paket_lesen(kurs("Zweites", "kap-1")))
    assert not con.in_transaction
    assert [p.name for p, _ in pakete.alle()] == ["Standard", "Erstes"]

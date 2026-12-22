"""Beispieldaten der Tutorials (`docs/plan_tutorials.md` §4).

Gefüllt wird die **eigene Datenbank** des Tutorials (`ui/tutorial.py`), nie die der Person:
ein Profil „Beispiel“, der Plan „Morgenrunde“ mit drei Übungen aus dem Paket „Standard“,
Einträge von heute (zwei von drei erledigt) und den Tagen davor, Notizen zum Tag und zwei
Tagesfelder. Dazu der Plan „Kraftrunde“ (steht heute nicht an: die Startseite bleibt, wie
das erste Tutorial sie beschreibt) mit einer Übung je Art der Eingabe — Sätze, Haltezeit,
nur abhaken — und eine kurze Messung, damit unter „Aufzeichnungen“ etwas liegt. Alles hängt
am heutigen Tag — das Tutorial sieht jeden Tag gleich aus.

Die Messung ist **gerechnet**, nicht gemessen (`_beispielmessung`): gleichmäßige Schläge mit
einer Atemwelle. Sie zeigt, wie eine Aufzeichnung aussieht, nicht, wie ein Herz schlägt.

`PLATZHALTER` nennt die festen IDs, auf die Routen der Tutorials zeigen dürfen
(``/plan/{morgenrunde}``, `core/tutorial.einsetzen`).
"""

from __future__ import annotations

import math
import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from hrv_core.recording import Beat, Recording, speichern

from trainingsapp import config
from trainingsapp.core import tagesfelder as tf
from trainingsapp.core.ablauf import Ablauf
from trainingsapp.core.models import DayNote, HrvRecording, Plan, PlanItem
from trainingsapp.data.seed import SPECS, seed_id

PROFILNAME = "Beispiel"
_RAUM = uuid.UUID("5f0a1c3e-7b1d-4e7a-9d53-2a1f6c0e8b11")
#: Feste IDs der Beispieldaten — die Platzhalter der Routen
PLATZHALTER: dict[str, str] = {
    "morgenrunde": str(uuid.uuid5(_RAUM, "plan:morgenrunde")),
    "kraftrunde": str(uuid.uuid5(_RAUM, "plan:kraftrunde")),
    "kniebeuge": seed_id("kniebeuge"),
    "kraft_kniebeuge": str(uuid.uuid5(_RAUM, "planuebung:kraft:kniebeuge")),
    "kraft_planke": str(uuid.uuid5(_RAUM, "planuebung:kraft:planke")),
    "kraft_beckenheben": str(uuid.uuid5(_RAUM, "planuebung:kraft:beckenheben")),
    "zirkel": str(uuid.uuid5(_RAUM, "plan:zirkel")),
    "messung": str(uuid.uuid5(_RAUM, "messung:ruhe")),
}
#: Die Übungen der Morgenrunde (Schlüssel im Paket „Standard“)
UEBUNGEN = ("atem_4_7_8", "aufstehen_stuhl", "beckenheben")
#: Die Übungen der Kraftrunde: Sätze · Haltezeit · nur abhaken
KRAFT = ("kniebeuge", "planke", "beckenheben")
#: Gerät der Beispielmessung — der Name sagt, dass niemand gemessen hat
MESSGERAET = "Beispiel (gerechnet)"


def _um(tag: date, stunde: int, minute: int = 0) -> datetime:
    return datetime.combine(tag, time(stunde, minute)).astimezone()


def _uebung(state: Any, key: str) -> Any:
    uebung = state.uebungen.laden(seed_id(key))
    if uebung is None:
        raise LookupError(f"Beispieldaten: Übung {key!r} fehlt im Paket „Standard“")
    return uebung


def _kraftrunde(state: Any, profil: str, heute: date) -> None:
    """Ein zweiter Plan für die Tutorials „Eine Übung machen“ und „Einen Plan bauen“.

    Die Kniebeuge bekommt hier Sätze mit Wiederholungen und ein Ziel — so, als hätte die
    Person sie unter „Übung bearbeiten“ eingestellt (das Paket liefert sie ohne Felder: nur
    abhaken). Die Planke bringt ihre Haltezeit aus dem Paket mit.
    """
    knie = _uebung(state, "kniebeuge")
    knie.result_spec = SPECS["saetze_wdh"]
    knie.default_target = {"reps": [10, 10, 10]}
    state.uebungen.speichern(knie)
    # an zwei Wochentagen, nie heute: „Heute“ zeigt weiter nur die Morgenrunde
    tage = sorted({(heute.weekday() + 1) % 7, (heute.weekday() + 3) % 7})
    plan = Plan(id=PLATZHALTER["kraftrunde"], name="Kraftrunde", subject_id=profil, wochentage=tage)
    # feste IDs der Planübungen: Die Route des Fokus nennt sie (`/plan/…/timer/uebung/…/<id>`)
    plan.items = [
        PlanItem(id=PLATZHALTER[f"kraft_{key}"], plan_id=plan.id, exercise_id=seed_id(key), order=i)
        for i, key in enumerate(KRAFT)
    ]
    state.plaene.speichern(plan)
    # ein Eintrag von vorgestern: Der Verlauf der Kniebeuge ist nicht leer
    tag = heute - timedelta(days=2)
    session = state.sitzungen.session_fuer(profil, plan.id, tag)
    state.sitzungen.eintrag_anlegen(
        session, knie, {"reps": [10, 10, 8]}, "letzter Satz schwer", started_at=_um(tag, 18)
    )


def _zirkel(state: Any, profil: str, heute: date) -> None:
    """Ein Workout für das Tutorial „Einen Plan bauen“: dieselben drei Übungen, als Ablauf
    (er folgt der Liste) — der Plan-Editor zeigt damit den Reiter „Ablauf“."""
    plan = Plan(
        id=PLATZHALTER["zirkel"],
        name="Zirkel",
        subject_id=profil,
        wochentage=[(heute.weekday() + 5) % 7],  # nie heute
    )
    plan.items = [
        PlanItem(plan_id=plan.id, exercise_id=seed_id(key), order=i) for i, key in enumerate(KRAFT)
    ]
    state.plaene.speichern(plan)
    # wie „Art des Plans → Workout“ (`views/ablauf.ablauf_einschalten`)
    state.plaene.ablauf_setzen(plan.id, Ablauf(an=True))
    state.plaene.workout_setzen(plan.id, True, plan.uebergang_hart)


def _beispielmessung(state: Any, profil: str, heute: date) -> None:
    """Fünf Minuten „Messung“ von gestern Abend: 62 Schläge je Minute mit einer Atemwelle
    (sechs Atemzüge je Minute, ±45 ms) und einer langsamen Welle darunter — gerechnet."""
    beats: list[Beat] = []
    t = 0.0
    while t < 300.0:
        rr = 968.0 + 45.0 * math.sin(2 * math.pi * t / 10.0) + 18.0 * math.sin(t / 23.0)
        t += rr / 1000.0
        beats.append(
            Beat(t_s=round(t, 3), rr_ms=round(rr), hf_bpm=round(60000.0 / rr), t_wall_s=round(t, 3))
        )
    beginn = _um(heute - timedelta(days=1), 21, 30)
    aufnahme = Recording(
        beats=beats,
        geraet=MESSGERAET,
        geraet_profil="polar_h10",
        titel="Ruhe am Abend",
        start_utc=beginn.astimezone(UTC),
        simulation=True,
    )
    ordner = config.messungenverzeichnis()
    pfad = speichern(aufnahme, ordner / "Beispiel")
    state.hrv.anlegen(
        HrvRecording(
            id=PLATZHALTER["messung"],
            subject_id=profil,
            file_path=pfad.relative_to(ordner).as_posix(),
            geraet=MESSGERAET,
            geraet_profil="polar_h10",
            datenqualitaet=aufnahme.effektive_qualitaet(),
            started_at=beginn,
            duration_s=round(beats[-1].t_s, 1),
            title=aufnahme.titel,
        )
    )


def einspielen(state: Any) -> dict[str, str]:
    """Füllt den frisch gestarteten Zustand ``state`` (`AppState` auf der Tutorial-Datenbank)
    und gibt die Platzhalter zurück. Fehlt eine Übung im Seed, wirft es — still weglassen
    hieße, dass ein Schritt später auf nichts zeigt."""
    state.profil.name = PROFILNAME
    state.profile.speichern(state.profil)
    profil, heute = state.profil.id, state.heute()

    uebungen = []
    for key in UEBUNGEN:
        uebung = state.uebungen.laden(seed_id(key))
        if uebung is None:
            raise LookupError(f"Beispieldaten: Übung {key!r} fehlt im Paket „Standard“")
        uebungen.append(uebung)

    plan = Plan(id=PLATZHALTER["morgenrunde"], name="Morgenrunde", subject_id=profil)
    state.plaene.speichern(plan)
    for u in uebungen:
        state.plaene.uebung_hinzufuegen(plan.id, u.id)

    # Heute zwei von drei — so zeigt „Steht an“ etwas Offenes und „Gemacht“ etwas Fertiges
    tage_anzahl_notiz = ((0, 2, "ging leicht"), (1, 3, ""), (2, 3, "links enger"), (4, 3, ""))
    for tage, anzahl, notiz in tage_anzahl_notiz:
        tag = heute - timedelta(days=tage)
        session = state.sitzungen.session_fuer(profil, plan.id, tag)
        for k, u in enumerate(uebungen[:anzahl]):
            state.sitzungen.eintrag_anlegen(
                session, u, {}, notiz if k == 0 else "", started_at=_um(tag, 7, 5 * k)
            )

    tagebuch = next((t for t in state.notiz_tags.alle(profil) if t.fest), None)
    for tage, text, mit_tag in (
        (0, "Gut geschlafen. Knie ruhig, abends spazieren.", True),
        (1, "Müde, Schulter fest.", True),
        (2, "Idee: Dehnen vor dem Frühstück.", False),
    ):
        state.tagesnotizen.speichern(
            DayNote(
                subject_id=profil,
                date=heute - timedelta(days=tage),
                text=text,
                tag_ids=(tagebuch.id,) if mit_tag and tagebuch is not None else (),
            )
        )

    kaffee = tf.Tagesfeld(
        subject_id=profil, name="Kaffee", spec=tf.spec_bauen(tf.ANZAHL, schnell=[1]), mehrmals=True
    )
    essen = tf.Vorschlag("Ernährung", tf.TEXT).feld(profil)
    for feld in (kaffee, essen):
        state.tagesfelder.speichern(feld)
    state.tageswerte.hinzufuegen(kaffee, heute, _um(heute, 8, 15), wert=1)
    state.tageswerte.einmal_setzen(essen, heute, note="Mittags Gemüse")
    _kraftrunde(state, profil, heute)
    _zirkel(state, profil, heute)
    _beispielmessung(state, profil, heute)
    return dict(PLATZHALTER)


__all__ = ["KRAFT", "MESSGERAET", "PLATZHALTER", "PROFILNAME", "UEBUNGEN", "einspielen"]

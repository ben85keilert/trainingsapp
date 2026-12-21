"""Beispieldaten der Tutorials (`docs/plan_tutorials.md` §4).

Gefüllt wird die **eigene Datenbank** des Tutorials (`ui/tutorial.py`), nie die der Person:
ein Profil „Beispiel“, der Plan „Morgenrunde“ mit drei Übungen aus dem Paket „Standard“,
Einträge von heute (zwei von drei erledigt) und den Tagen davor, Notizen zum Tag und zwei
Tagesfelder. Alles hängt am heutigen Tag — das Tutorial sieht jeden Tag gleich aus.

`PLATZHALTER` nennt die festen IDs, auf die Routen der Tutorials zeigen dürfen
(``/plan/{morgenrunde}``, `core/tutorial.einsetzen`).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

from trainingsapp.core import tagesfelder as tf
from trainingsapp.core.models import DayNote, Plan
from trainingsapp.data.seed import seed_id

PROFILNAME = "Beispiel"
_RAUM = uuid.UUID("5f0a1c3e-7b1d-4e7a-9d53-2a1f6c0e8b11")
#: Feste IDs der Beispieldaten — die Platzhalter der Routen
PLATZHALTER: dict[str, str] = {
    "morgenrunde": str(uuid.uuid5(_RAUM, "plan:morgenrunde")),
}
#: Die Übungen der Morgenrunde (Schlüssel im Paket „Standard“)
UEBUNGEN = ("atem_4_7_8", "aufstehen_stuhl", "beckenheben")


def _um(tag: date, stunde: int, minute: int = 0) -> datetime:
    return datetime.combine(tag, time(stunde, minute)).astimezone()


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
    return dict(PLATZHALTER)


__all__ = ["PLATZHALTER", "PROFILNAME", "UEBUNGEN", "einspielen"]

"""Zustand, der so lange lebt wie die App.

Nicht so lange wie eine Ansicht: Ansichten werden bei jedem Wechsel neu
gebaut (L03). Was den Wechsel überleben muss, liegt hier — die
Datenbankverbindung, das aktive Profil, später die laufende HRV-Messung.

Dieses Modul importiert **kein** ``flet``. Der Zustand soll in Tests ohne
Oberfläche funktionieren, und genau das prüft ``tests/test_state.py``.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
import weakref
from collections.abc import Awaitable, Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from hrv_core.aufnahme import backups_finden
from hrv_core.regeln import Korrekturregeln

from trainingsapp.config import (
    anhaengeverzeichnis,
    app_version,
    datenbankpfad,
    datenverzeichnis,
    importverzeichnis,
    medienverzeichnis,
    messungenverzeichnis,
    paketmedienverzeichnis,
    paketordner,
    streckenverzeichnis,
    web_vorgabe,
)
from trainingsapp.core import neuigkeiten as nk
from trainingsapp.core.anhaenge import ZEITRAUM_VORGABE as ANHAENGE_ZEITRAUM_VORGABE
from trainingsapp.core.darstellung import (
    HELLIGKEITEN,
    PALETTEN,
    Darstellung,
    darstellung_lesen,
    darstellung_schreiben,
)
from trainingsapp.core.einheit import Zustand
from trainingsapp.core.eintraege import OFFEN_MIN_VORGABE, OFFEN_WAHL
from trainingsapp.core.hf_einstellungen import HfEinstellungen
from trainingsapp.core.hf_einstellungen import einstellungen_lesen as hf_lesen
from trainingsapp.core.hf_einstellungen import einstellungen_schreiben as hf_schreiben
from trainingsapp.core.hf_profil import (
    TAGESFELD_TAGE,
    HfProfil,
    Profilwert,
    hf_profil,
    tagesfeld_eintraege,
)
from trainingsapp.core.hrv_ansicht import (
    Ansicht,
    ansicht_lesen,
    ansichten_lesen,
    ansichten_schreiben,
)
from trainingsapp.core.hrv_einstellungen import (
    SICHTEN,
    HrvEinstellungen,
    einstellungen_lesen,
    einstellungen_schreiben,
)
from trainingsapp.core.kurse import Kurs
from trainingsapp.core.models import Exercise, Strecke, Subject, jetzt, lokaler_tag
from trainingsapp.core.paketdatei import klartext_aufraeumen
from trainingsapp.core.pakete import Paket
from trainingsapp.core.paketquelle import QUELLE_VORGABE, Pruefung, url_pruefen
from trainingsapp.core.paketversion import AUTO, UPDATE_MODI
from trainingsapp.core.sicherung import Sicherung
from trainingsapp.core.sicherung import setzen as sicherung_setzen
from trainingsapp.core.sicherung import stand as sicherung_stand
from trainingsapp.core.tagebuch import Notizfilter
from trainingsapp.core.tagesfelder import STANDARD_RUHEPULS as TF_RUHEPULS
from trainingsapp.core.tagesfelder import standardfeld as tf_standardfeld
from trainingsapp.core.takt import Takt, takte_lesen, takte_schreiben
from trainingsapp.core.timer import (
    EINMAL,
    STOPPUHR,
    TimerProfil,
    TimerSignale,
    einmaluhren_lesen,
    einmaluhren_schreiben,
    schnellzeiten_lesen,
    schnellzeiten_text,
    standard_profile,
    timer_signale_lesen,
    timer_signale_schreiben,
)
from trainingsapp.core.training_einstellungen import TrainingEinstellungen
from trainingsapp.core.training_einstellungen import einstellungen_lesen as training_lesen
from trainingsapp.core.training_einstellungen import einstellungen_schreiben as training_schreiben
from trainingsapp.core.uebungsfilter import Uebungsfilter
from trainingsapp.core.update import Release
from trainingsapp.core.verlauf import (
    MODUS_ZEIT,
    ZEITRAUM_VORGABE,
    Ansichten,
    Aufteilung,
)
from trainingsapp.core.verlauf import ansichten_lesen as verlauf_ansichten_lesen
from trainingsapp.data.anhaenge import AnhangRepo
from trainingsapp.data.bezuege import BezugRepo
from trainingsapp.data.db import oeffnen
from trainingsapp.data.eigene_pakete import EigenesPaketRepo
from trainingsapp.data.einheiten import EinheitRepo
from trainingsapp.data.hf_cache import HfCacheRepo
from trainingsapp.data.hf_profil import ProfilwertRepo, RechenAusnahmeRepo
from trainingsapp.data.kurse import KursRepo
from trainingsapp.data.pakete import PaketRepo
from trainingsapp.data.paketmedien import Paketablage
from trainingsapp.data.repositories import (
    DayNoteRepo,
    ExerciseRepo,
    HrvRepo,
    NoteTagRepo,
    PlanRepo,
    SessionRepo,
    SettingRepo,
    StreckeRepo,
    SubjectRepo,
    TagRepo,
    TimerRepo,
)
from trainingsapp.data.seed import pakete_aus_ordner, seed_einspielen
from trainingsapp.data.strecken import verwaiste as strecken_verwaiste
from trainingsapp.data.tagesfelder import TagesfeldRepo, TageswertRepo
from trainingsapp.data.titelbilder import Titelbilder
from trainingsapp.data.uebungsbilder import BewegungsbildRepo, UebungsbildRepo
from trainingsapp.data.upgrade import datenformat_aktualisieren
from trainingsapp.devices.bekannte import (
    BekanntesGeraet,
    bekannte_lesen,
    bekannte_schreiben,
    merken,
    vergessen,
)

STANDARD_PROFILNAME = "Ich"


def _darstellung_vorgabe() -> Darstellung:
    """Was gilt, solange ein Profil nichts gewählt hat — in der Web-Fassung hell und blau
    (`config.WEB.vorgaben`), sonst die Vorgabe aus `core/darstellung.py`."""
    d = Darstellung()
    wahl = Darstellung(
        web_vorgabe("palette", d.palette), web_vorgabe("helligkeit", d.helligkeit), d.verlauf
    )
    return wahl if wahl.palette in PALETTEN and wahl.helligkeit in HELLIGKEITEN else d


#: Die Ebenen des Fokus (Trainingsansicht, 7.11.2026): Takt-Animation, Bild der Bewegung,
#: Herzfrequenz — als Chips oben umschaltbar, gemerkt je Gerät
FOKUS_TAKT = "takt"
FOKUS_BEWEGUNG = "bewegung"
FOKUS_HF = "hf"
FOKUS_KURVE = "kurve"
#: Das Begleitvideo im Fokus (Ben, 18.11.2026) — teilt sich die Fläche mit der Bewegung und geht
#: ihr vor; im Menü nur, wenn die Übung eins hat
FOKUS_VIDEO = "video"
#: So steht „Video aus“ in der gespeicherten Liste — eine Liste ohne beides stammt von vor der
#: Ebene, dort ist das Video an
OHNE_VIDEO = "ohne_video"
#: Schlüssel der Einstellung `<das>:<profil-id>`: je Paketübung die gewählte Stellung (JSON)
STELLUNGEN = "stellungen"
#: Schlüssel der Einstellung `<das>:<profil-id>`: je Übung die Ansichten ihres Verlaufs (JSON)
VERLAUF_ANSICHTEN = "verlauf_ansichten"

FOKUS_EBENEN: dict[str, str] = {
    FOKUS_TAKT: "Takt",
    FOKUS_BEWEGUNG: "Bewegung",
    FOKUS_VIDEO: "Video",
    FOKUS_HF: "HF",
    FOKUS_KURVE: "Kurve",
}
#: Die Reihen der Kurven-Einblendung im Fokus (Ben, 7.11.2026: „HF, RR, RMSSD, SDNN,
#: Atemfrequenz, RSA usw.“) — Live-Reihen des Messlaufs, nur Anzeige; Schlüssel wie
#: `hrv_core.trends.KENNZAHLEN` (``hf``/``rr`` sind die Rohreihen). Welche stehen, merkt das
#: Gerät (`AppState.fokus_kurven`); die feinere Regelung ist P96
FOKUS_KURVEN: dict[str, str] = {
    "hf": "HF",
    "rr": "RR",
    "rmssd": "RMSSD",
    "sdnn": "SDNN",
    "atemfrequenz": "Atemfrequenz",
    "rsa": "RSA",
}
FOKUS_KURVEN_VORGABE: tuple[str, ...] = ("hf", "rmssd")


#: Benachrichtigung über Updates (Label unter dem Zahnrad): Schlüssel → Anzeige
BENACHRICHTIGUNGEN: dict[str, str] = {
    "aus": "Aus",
    "updates": "Nur Updates",
    "alles": "Updates und Neuigkeiten",
}


def _offen_min(einstellungen: SettingRepo) -> int:
    """Der gespeicherte Zeitabstand — bei Unsinn die Vorgabe."""
    roh = einstellungen.lesen(SettingRepo.EINTRAG_OFFEN_MIN)
    try:
        wert = int(roh) if roh is not None else OFFEN_MIN_VORGABE
    except ValueError:
        return OFFEN_MIN_VORGABE
    return wert if wert in OFFEN_WAHL else OFFEN_MIN_VORGABE


@dataclass
class UpdateStand:
    """Was die Prüfung beim Start (oder auf „Jetzt prüfen“) ergab — `AppState.updates`."""

    pruefung: Pruefung
    #: Neueres App-Release (nur Android, `core.update`)
    app: Release | None = None
    #: Pakete, die automatisch eingespielt wurden (Modus „auto“): (ID, Name, Version)
    eingespielt: list[tuple[str, str, int | None]] = field(default_factory=list)
    #: Wie groß jedes vorgemerkte Update ist (U6, `core/paketstufe.py`) — Paket-ID → Stufe
    stufen: dict[str, Any] = field(default_factory=dict)

    def schluessel(self) -> dict[str, str]:
        """Je Neuigkeit ein Schlüssel mit Stand — so zeigt das Label jede nur einmal."""
        d: dict[str, str] = {}
        for u in self.pruefung.updates:
            d[f"update:{u.eintrag.id}"] = str(u.eintrag.version)
        for paket_id, _, version in self.eingespielt:
            d[f"eingespielt:{paket_id}"] = str(version)
        if self.app is not None:
            d["app"] = f"{self.app.version}-{self.app.build}"
        for e in self.pruefung.neue:
            d[f"neu:{e.id}"] = str(e.version)
        return d


#: Die Zustände dieses Prozesses mit ihrer Datenbank, bis `AppState.schliessen` — jede
#: Flet-Sitzung ruft `AppState.starten` (Web: ein zweiter Tab), und der zweite Start darf die
#: Einheiten, die im ersten gerade laufen, nicht für abgebrochen halten (D28)
_SITZUNGEN: list[tuple[str, weakref.ReferenceType[AppState]]] = []


def _laufende_einheiten(datenbank: str) -> set[str]:
    """Die Einheiten (IDs), die andere Zustände dieses Prozesses auf derselben Datenbank
    vorbereitet haben oder laufen lassen — beendete zählen nicht."""
    ids: set[str] = set()
    for pfad, ref in list(_SITZUNGEN):
        state = ref()
        if state is None:
            _SITZUNGEN.remove((pfad, ref))
            continue
        e = state.einheit
        if pfad == datenbank and e is not None and e.zustand is not Zustand.BEENDET:
            ids.add(str(e.id))
    return ids


@dataclass(frozen=True)
class NachFokus:
    """Ein Lauf im Fokus, der gerade endete — für das kurze Blatt über dem Plan."""

    uebung_id: str
    #: die Planübung — ``None`` bei der Einzelübung
    item_id: str | None
    einheit_id: str
    #: die Route der Ansicht unter dem Fokus (`ui.navigation.unter_dem_fokus`)
    ziel: str


@dataclass
class AppState:
    """Alles, was die Ansichten gemeinsam brauchen."""

    con: sqlite3.Connection
    uebungen: ExerciseRepo
    profile: SubjectRepo
    einstellungen: SettingRepo
    plaene: PlanRepo
    sitzungen: SessionRepo
    tagesnotizen: DayNoteRepo
    #: Die Tags an den Notizen zum Tag (Migration 036, Ben 2.11.2026)
    notiz_tags: NoteTagRepo
    hrv: HrvRepo
    #: Ausdauertrainings mit GPS (Migration 012) — nie synchronisiert
    strecken: StreckeRepo
    #: Typen und Regionen (Migration 013) — Einstellungen → Typen und Regionen
    tags: TagRepo
    #: Übungspakete (Migration 014) — importieren, exportieren, Herkunft
    pakete: PaketRepo
    #: Kurse (Migration 016) — Kapitel, Fortschritt je Profil, Pläne aus Kapiteln
    kurse: KursRepo
    #: Fotos und Videos an Einträgen (Migration 025, `core/anhaenge.py`) — nie geteilt
    anhaenge: AnhangRepo
    #: Eigene Bilder als Symbol einer Übung (`data/uebungsbilder.py`, Ben 2.11.2026)
    uebungsbilder: UebungsbildRepo
    #: Bilder, die zu einer Paketdatei von selbst entstehen (`data/titelbilder.py`)
    titelbilder: Titelbilder
    #: Das Bild der Bewegung einer Übung (Taktgeber Teil 2 T6, `core/bewegungsbild.py`)
    bewegungsbilder: BewegungsbildRepo
    #: Tagesfelder und ihre Werte (Migration 027, `core/tagesfelder.py`) — je Profil
    tagesfelder: TagesfeldRepo
    #: Herzfrequenz: Profilwerte mit Herkunft und Rechen-Ausnahmen (Migration 034)
    profilwerte: ProfilwertRepo
    ausnahmen: RechenAusnahmeRepo
    hf_cache: HfCacheRepo
    tageswerte: TageswertRepo
    profil: Subject
    #: Welcher Reiter der Navigationsleiste aktiv ist — als Schlüssel, nicht als
    #: Index: der Reiter „Messung" lässt sich ausblenden (`app.REITER`)
    reiter: str = "heute"
    #: Suchtext und Filter des Katalogs (Typ, Region, Paket — `core/uebungsfilter.py`,
    #: Ben 9.11.2026) — überleben den Ansichtswechsel. Innerhalb eines Bereichs genügt ein
    #: Treffer (oder), zwischen den Bereichen müssen alle passen (und). Leer = kein Filter.
    suchtext: str = ""
    katalog_filter: Uebungsfilter = field(default_factory=Uebungsfilter)
    #: „Übung hinzufügen“ im Plan: derselbe Filter, eigene Wahl
    hinzufuegen_filter: Uebungsfilter = field(default_factory=Uebungsfilter)
    #: Filter der Seite „Zuordnen“ eines Timers (`views/timer_zuordnen.py`)
    zuordnen_filter: Uebungsfilter = field(default_factory=Uebungsfilter)
    #: Filter des Blatts „Übung wählen“ im Kurs-Editor (`components/uebung_waehlen.py`)
    kurs_uebung_filter: Uebungsfilter = field(default_factory=Uebungsfilter)
    #: Wie viele Übungen der letzte Start neu angelegt hat (für den Startbildschirm)
    neu_eingespielt: int = field(default=0)
    #: Je Paket, was beim Update aus dem Paket fiel und auf „übernehmen oder löschen“
    #: wartet (`PaketRepo.entfallene_offen`) — Dialog beim Start
    entfallene: list[tuple[Paket, list[Exercise], list[Kurs]]] = field(default_factory=list)
    #: Meldungen des Entwicklungs-Loaders (`TRAININGSAPP_PAKETE`, nur am Rechner) —
    #: Karte auf „Heute“, damit ein Tippfehler in einer Paketdatei auffällt
    paketfehler: list[str] = field(default_factory=list)
    #: Ergebnis der Update-Prüfung (`ui/views/updates.py`), ``None`` = noch nicht geprüft
    updates: UpdateStand | None = None
    #: Übungen, deren Papierkorbfrist abgelaufen ist, die aber einen Verlauf
    #: haben — die Automatik löscht sie nicht, der Papierkorb fragt nach
    papierkorb_offen: int = 0
    #: Reiter „Übungen": 0 = Katalog, 1 = Pläne
    uebungen_tab: int = 0
    #: Darstellung der Tagesansicht (Ben, 18.10.2026): "uebersicht" oder "zeitleiste"
    tag_darstellung: str = "uebersicht"
    #: Verlauf (Ben, 17.10.2026): Reiter (0 = Tage, 1 = Übungen, 2 = Tagebuch), gezeigte Woche (ihr
    #: Montag; None = die aktuelle), gewählter Tag (None = von selbst); Reiter „Übungen“:
    #: Suchtext und Filter wie im Katalog (Ben, 12.11.2026 — vorher Typ-Chips)
    verlauf_tab: int = 0
    verlauf_woche: date | None = None
    verlauf_tag: date | None = None
    verlauf_suche: str = ""
    verlauf_filter: Uebungsfilter = field(default_factory=Uebungsfilter)
    #: Reiter „Notizen“ im Verlauf (Ben, 18.10.2026 als „Tagebuch“; seit 12.11.2026 eine Liste
    #: mit Suche und Filter, `views/tagebuch.py`): Wochenleiste an, wie viele Tage gezeigt
    #: werden, Filter (`core.tagebuch.Notizfilter` — Schnellwahl „Tagebuch“) und Suchtext;
    #: ``tagebuch_sprung``: der Tag, zu dem die Liste beim nächsten Aufbau springt (von „Tage“
    #: her); welche Notiz in der Liste bearbeitet wird (``tag:<id>``, ``plan:<session>``,
    #: ``neu``) und ihr Editor (überlebt den Neubau der Ansicht)
    tagebuch_kalender: bool = True
    tagebuch_anzahl: int = 0
    tagebuch_filter: Notizfilter = field(default_factory=Notizfilter)
    tagebuch_suche: str = ""
    tagebuch_sprung: date | None = None
    tagebuch_bearbeitet: str | None = None
    tagebuch_editor: Any = None
    #: Aufnahmen im Verlauf der Übung (`core.anhaenge.ZEITRAEUME`): gezeigter Zeitraum
    anhaenge_zeitraum: str = ANHAENGE_ZEITRAUM_VORGABE
    #: Kurve einer Übung: Zeitraum, X-Achse, Kennzahl je Kachel; je Kachel die
    #: ausgeblendeten Linien (`core.verlauf.Linie.schluessel`) und ob „Zusammen“ an ist
    verlauf_zeitraum: str = ZEITRAUM_VORGABE
    verlauf_modus: str = MODUS_ZEIT
    verlauf_kennzahlen: dict[str, str] = field(default_factory=dict)
    verlauf_aus: dict[str, set[str]] = field(default_factory=dict)
    verlauf_zusammen: set[str] = field(default_factory=set)
    #: je Übung, wie ihr Verlauf gerade aufteilt und filtert (`core.verlauf.Aufteilung`)
    verlauf_wahl: dict[str, Aufteilung] = field(default_factory=dict)
    #: Tagesfelder: die zuletzt gewählte Variante je Feld — der Schnellknopf unter Heute
    #: trägt sie ein (`ui/components/tagesfeld_blatt.py`)
    tagesfeld_varianten: dict[str, str] = field(default_factory=dict)
    #: Scrollposition je scrollbarer Fläche (Schlüssel meist die Route) — damit
    #: der Neubau nach einem Tipp nicht wieder oben beginnt
    scroll_offsets: dict[str, float] = field(default_factory=dict)
    #: Wer beim Scrollen einer gemerkten Fläche Bescheid will (Schlüssel → Rückruf mit px)
    scroll_beobachter: dict[str, Any] = field(default_factory=dict)
    #: Live (Ben, 30.10.2026): die andere Sicht (HF ↔ HRV) ansteuern — der Reiter „Live“
    #: ruft es, wenn er schon gewählt ist; setzt `views.messung._live_teil`. Dazu die
    #: scrollende Fläche des Reiters und die gemerkte Scrollposition je Sicht
    live_sicht_wechsel: Any = None
    live_flaeche: Any = None
    live_scroll_lage: dict[str, float] = field(default_factory=dict)
    #: Zählt jeden Routenwechsel — verzögerte Rechnungen einer verlassenen Ansicht
    #: erkennen daran, dass sie nicht mehr gebraucht werden
    route_nummer: int = 0
    #: Der Weg über der Hauptansicht — die Routen in der Reihenfolge, in der man sie öffnete
    #: (Ben, 18.10.2026: Zurück führt dorthin, woher man kam; `ui/navigation.py`)
    navigation: list[str] = field(default_factory=list)
    #: Diese Route ersetzt beim nächsten Wechsel die oberste, statt dazuzukommen (Training
    #: beendet → Auswertung, die nächste Übung im Timer) — gilt nur für genau diese Route
    ersetzen_bei: str | None = None
    #: Planansicht: je Planübung die gewählten Ausprägungen ({"angle": 45}) — nur für
    #: diese Sitzung
    auspraegung_wahl: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Planansicht beim Üben (Ben, 7.11.2026: eine Übung je Bild): je Plan-ID die Planübung
    #: (Item-ID), die gerade gezeigt wird — nur für diese Sitzung; überlebt `neu_zeichnen`
    #: (Start der Uhr, Takt der Einheit)
    plan_gezeigt: dict[str, str] = field(default_factory=dict)
    #: Für welchen Workout-Schritt Takt und Zählen schon eingerichtet sind — (Einheit, Schritt,
    #: Durchlauf); `ui.plan_ablauf.schritt_einrichten` (N62)
    workout_eingerichtet: tuple[Any, ...] | None = None
    #: „Weiter“ auf „Heute“ (Ben, 18.10.2026): die Planübung, die der Plan beim nächsten
    #: Öffnen zeigt — einmal
    plan_ziel: str | None = None
    #: Workout (7.11.2026, `docs/plan_workout.md`): je Plan der Übergang für heute
    #: (`devices.plan_ablauf.HART`/`WEICH`, sonst die Vorgabe des Plans) …
    workout_uebergang: dict[str, str] = field(default_factory=dict)
    #: … und Workout-Pläne, die für diese Sitzung „als Plan“ geöffnet werden („Als Plan üben“)
    plan_als_plan: set[str] = field(default_factory=set)
    #: Kurskapitel (Ben, 16.11.2026, P212): die Wahl einer Auswahl, die noch **nicht
    #: übernommen** ist — ``(Profil, Kapitel)`` → ``(Stempel, {Auswahl-Block: Übungen})``.
    #: Nur im Speicher: Sie überlebt das Verlassen des Kapitels (zum Test und zurück), nicht
    #: den Neustart der App; fest wird eine Wahl erst im Plan. Lesen und schreiben nur über
    #: `kurs_wahl_lesen`, `kurs_wahl_merken`, `kurs_wahl_verwerfen`
    kurs_wahl: dict[tuple[str, str], tuple[Hashable, dict[str, list[str]]]] = field(
        default_factory=dict
    )
    #: Der Testlauf eines Kurses, der gerade läuft oder auf sein Ergebnis wartet (Ben,
    #: 16.11.2026, `ui.views.kurs_test.Kurstestlauf`) — am Zustand, weil die Ansicht bei jedem
    #: Aufbau neu entsteht; ``None``: keiner
    kurs_test: Any = None
    #: Kursseite, Karte „Das kommt noch“ (A1, `components/kommt_noch.py`): die Kurse, bei
    #: denen sie zugeklappt ist — nur für die Sitzung; Vorgabe ist aufgeklappt
    kommt_noch_zu: set[str] = field(default_factory=set)
    #: Uhrenplan (K3, `views/plan_uhren.py`): je Plan die aufgeklappten Planübungen
    uhren_offen: dict[str, set[str]] = field(default_factory=dict)
    #: Workout, Bedingung „Skala“: die Selbsteinschätzung je Schritt-Durchlauf
    #: (``(item_id, start_t_s)`` → Wert), `views/workout.py`
    workout_skala: dict[tuple[str, float], float] = field(default_factory=dict)
    #: Ablaufbild (`components/ablaufbild.py`): je Plan die vernebelten Knoten — für diese
    #: Sitzung, im Editor wie im Workout
    ablauf_vernebelt: dict[str, set[str]] = field(default_factory=dict)
    #: Reiter „Ablauf“ (`views/ablauf.py`): je Plan der gewählte Knoten, der gewählte Weg
    #: (von, nach — seine Leiste steht unter dem Bild) und der Knoten, dessen Menü offen ist
    ablauf_wahl: dict[str, str | None] = field(default_factory=dict)
    ablauf_weg: dict[str, tuple[str, str] | None] = field(default_factory=dict)
    ablauf_menue: dict[str, str | None] = field(default_factory=dict)
    #: … und wo die Knoten liegen (`core.ablauf.Lage`) — sie bleiben stehen, bis „Neu anordnen“
    #: (Ben, 8.11.2026: „Ansicht neu ausrichten nur mit dem Button“)
    ablauf_lagen: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Nachtragen als Trainingsblock (P72, `views/nachtragen.py`): je Tag und Übung die Zeit,
    #: um die nachgetragen wird (``None`` = jetzt) — überlebt den Neubau der Ansicht und den
    #: Wechsel des Plans, fällt beim Verlassen weg
    nachtrag_zeit: dict[str, datetime | None] = field(default_factory=dict)
    #: Beim Öffnen einer Aufnahme auf diesen Ausschnitt zoomen: (Aufnahme-ID, von_s, bis_s)
    #: — gesetzt vom Leistungen-Blatt oder der Übung (Plan C/E), einmal gelesen
    messung_zoom: tuple[str, float, float] | None = None
    #: Laufende HRV-Messung — lebt hier, nicht in der Ansicht, damit sie den
    #: Reiterwechsel überlebt (L03). Typ: `devices.messlauf.Messlauf`.
    messlauf: Any = None
    #: Bluetooth-Zugang (nur Android, `ui.geraete.FletBleTransport`); hält den
    #: Flet-Service stark referenziert, sonst räumt Flet ihn ab.
    ble_transport: Any = None
    #: Uhr am Handgelenk über die Mediensteuerung (nur Android,
    #: `ui.geraete.flet_medien_kanal.MedienKanal`); hält den Flet-Service ebenso.
    uhr: Any = None
    #: Reiter „Messung": 0 = Live, 1 = GPS, 2 = Aufzeichnungen
    messung_tab: int = 0
    #: Unterreiter der Aufzeichnungen: 0 = Laufen, 1 = HRV; None = noch nie gewählt
    #: (dann der, in dem etwas liegt)
    aufzeichnungen_tab: int | None = None
    #: Zählt jeden Aufbau der Hauptansicht hoch; eine Live-Ansicht, deren Nummer
    #: nicht mehr stimmt, ist nicht zu sehen und rechnet nichts mehr
    live_ansicht: int = 0
    #: Live-Ansicht zurückgeblättert: rechter Rand in s; None = folgt der Messung
    messung_ende_s: float | None = None
    #: Dauer der nächsten Messung (Ben, 17.10.2026; Katalog A11): „offen“, Minuten
    #: („5“, „10“, „15“) oder „ablauf“ (ein Profil der Timer-Bibliothek)
    messung_dauer: str = "offen"
    messung_ablauf: str | None = None
    #: „Wenn die Messdauer um ist: Messung beenden | Weiterlaufen“ — Vorgabe weiterlaufen (Ben,
    #: 8.11.2026 spät: „Messung läuft weiter überall standardmäßig“)
    messung_ende_beenden: bool = False
    #: Zuletzt gesetzte Bildschirmausrichtung (`ui.ausrichtung`), None = noch keine
    ausrichtung: str | None = None
    #: Wer erfährt, dass sich die Bildschirmgröße geändert hat (Drehen, Fenster);
    #: Ansichten tragen sich beim Bauen ein und ersetzen ihren alten Eintrag
    groesse_beobachter: dict[str, Callable[[], None]] = field(default_factory=dict)
    #: Klappfeld „Notizen" unter der Hauptkurve aufgeklappt
    notizen_offen: bool = False
    #: Aufzeichnung: Klappfeld „Abschnitte" über der Hauptkurve aufgeklappt (Ben, 26.10.2026)
    abschnitte_offen: bool = True
    #: Herzfrequenz-Sicht (Ben, 29.10.2026): die Akkumulatoren der laufenden Aufnahme
    #: (`core.hf_training.LiveHf`) — überleben den Neuaufbau der Ansicht; ihr Schlüssel
    #: (Profil, Ruhe, HFmax, Grenzen) sagt, wann sie neu gebaut werden
    live_hf: Any = None
    live_hf_schluessel: tuple | None = None
    #: Bezug der Zeit je Bereich: aufnahme | abschnitt | fenster
    hf_bezug: str = "aufnahme"
    #: Laufende Erholung: t0 auf der Live-Achse, Kontext, Haltung — None: keine
    hf_erholung: dict[str, Any] | None = None
    #: Zielbereich-Ton (A22, `core.hf_ziel`): die Uhr der Tonfolge — eine für alle Ansichten —
    #: und „stumm“ (für eine Zeit oder bis zum Ende der Messung)
    hf_zielton: Any = None
    hf_stumm: Any = None
    #: HF-Vollbild: das Ablese-Intervall (von, bis, Bezug) — überlebt den Neuaufbau
    hf_intervall: dict[str, Any] | None = None
    #: Das laufende Training „bis hier“ für die Auswertung (`/ausdauer/unterwegs`, A21) —
    #: steht in keiner Tabelle, `views.ausdauer.unterwegs_oeffnen` setzt es
    strecke_unterwegs: Strecke | None = None
    #: Einstellungen → HRV-Messung: Teil „Erweitert" aufgeklappt
    hrv_erweitert_offen: bool = False
    #: Notizen: Übungen zum Antippen eingeblendet, und aus welchem Plan
    #: (Plan-ID; ``None`` = der erste anstehende, „alle" = der ganze Katalog)
    notiz_uebungen_offen: bool = False
    notiz_uebungen_quelle: str | None = None
    #: Laufender Timer (`core.timer.TimerLauf`) — lebt hier, damit er den
    #: Ansichtswechsel überlebt; die Aufgabe, die ihn ticken lässt
    timer: Any = None
    timer_aufgabe: Any = None
    #: Der `TaktVerfolger` des Timers ohne Einheit (`ui.timer_takt`) — er überlebt Anhalten
    #: und Weiter, sonst begänne nach jeder Pause ein neuer Takt-Lauf (Befund 4)
    takt_verfolger: Any = None
    #: Vibration (Flet-Dienst `HapticFeedback`), setzt `app.main()`
    haptik: Any = None
    #: Links öffnen (Flet-Dienst `UrlLauncher`), setzt `app.main()` — für das Material beim
    #: Üben (`components/material.py`), das keine Ansicht mit eigenem Dienst hat
    browser: Any = None
    #: Titel der Paketdateien, die gerade geöffnet werden (Dateiname → Titel) — die Route
    #: ``…/paketmedium/<datei>`` trägt nur den Namen (`views/paketmedium.py`, U3)
    paketmedium_titel: dict[str, str] = field(default_factory=dict)
    #: Neue Stücke aus Kamera, Fotoauswahl oder Rekorder, die auf ihre Ansicht warten (Ben,
    #: 19.11.2026, `core.anhaenge.Ziel.ablage`): Schlüssel → Medium; die Ansicht, die geschickt
    #: hat, holt es beim nächsten Aufbau ab (`ui/paketdatei.abholen`)
    medium_dazu: dict[str, Any] = field(default_factory=dict)
    #: Der Block eines Kapitels, der offen war, als es zu Kamera, Rekorder oder Fotoauswahl
    #: ging (Ben, 23.11.2026): Kapitel-ID → (Block, wie er im Formular stand; neu?) — das
    #: Formular des Kapitels zeigt ihn beim Zurückkommen wieder offen
    #: (`views/kurs_bearbeiten.py`). Er bleibt liegen bis „Fertig“ oder „Abbrechen“
    block_entwurf: dict[str, Any] = field(default_factory=dict)
    #: Was gerade in einer Medienkarte spielt — sein „Anhalten“ (`components/medienkarte.py`:
    #: es spielt immer nur eines)
    medienkarte_aktiv: Callable[[], None] | None = None
    #: Die Uhr, die für das Material angehalten ist, während eine Paketdatei offen ist — sie
    #: läuft weiter, wenn man aus der Ansicht zurückgeht (`components/material.py`)
    material_lauf: Any = None
    #: Diagnosemodus (`docs/plan_diagnosemodus.md`): der rote Punkt in ``page.overlay``
    #: (`components.diagnose_punkt`) und die Marken-Leiste (offen oder zum Knopf eingeklappt)
    diagnose_punkt: Any = None
    diagnose_leiste_offen: bool = True
    #: Stand der Marken-Leiste (`components.marken_stand.LeistenStand`) und ihr Control
    diagnose_leiste: Any = None
    diagnose_leiste_control: Any = None
    #: Geräteprobe (`devices.erkundung.Geraeteprobe`, Rohmitschnitt ohne Messung) und das
    #: gewählte Gerät aus der Suche: (Adresse, Name)
    geraeteprobe: Any = None
    probe_ziel: tuple[str, str] | None = None
    #: Signaltöne (`flet_ton.FletTon`, nur in der gebauten App) und ob sie geladen sind
    ton: Any = None
    toene_geladen: bool = False
    #: Bildschirm anlassen (Flet-Dienst `Wakelock`) und wer ihn gerade hält (`ui.wach`)
    wach: Any = None
    wach_gruende: set[str] = field(default_factory=set)
    #: Hochladen (`flet_hochladen.FletHochladen`, nur in der gebauten App, P74) und wer den
    #: Fortschritt des Verkleinerns gerade sehen will (die Seite „Hochladen“)
    hochladen: Any = None
    hochladen_beobachter: Callable[[float], None] | None = None
    #: Das eigene Update installieren (`flet_installieren.FletInstallieren`, nur in der
    #: gebauten App, Katalog A8 Stufe 2), der Stand von „Laden und installieren“
    #: (`ui.app_update.UpdateLauf`) und wer ihn gerade zeigt (die Seite „Updates“)
    installieren: Any = None
    app_update: Any = None
    app_update_beobachter: Callable[[], None] | None = None
    #: Was gleich gespeichert werden muss, bevor die App in den Hintergrund geht oder die
    #: Ansichten neu entstehen (Zurück, Reiterwechsel) — etwa die Notiz zum Tag, solange
    #: man sie schreibt (`components/tagesnotiz.py`, Ben 22.10.2026: „Zurück macht Autosave“)
    vor_dem_verlassen: dict[str, Callable[[], None]] = field(default_factory=dict)
    #: Zurück auf „Heute“, während man dort schreibt: Schreiben beenden (gespeichert ist
    #: schon) statt nichts zu tun — setzt `components/tagesnotiz.py`
    schreiben_beenden: Callable[[], Awaitable[None]] | None = None
    #: Solange man die Notiz zum Tag schreibt: was der Finger neben dem Feld tut — "scroll"
    #: (die Fläche scrollt, `components/scroll.py`) oder "tipp" (aufgesetzt und abgehoben,
    #: ohne zu ziehen; `views/tag.py`). Setzt `components/tagesnotiz.py` (Ben, 2.11.2026)
    schreib_gesten: Callable[[str], None] | None = None
    #: GPS: Ortungsquelle (`devices.gps.GpsQuelle` — auf Android `FletGpsQuelle`,
    #: in `app.py` angelegt; sonst beim ersten Bedarf ein Simulator) und der
    #: laufende Vorabtest (`ui.views.gps_test.GpsTestLauf`) mit seinen Vorgaben
    gps_quelle: Any = None
    gps_test: Any = None
    gps_test_ansicht: int = 0
    gps_test_intervall: float = 1.0
    #: Dauertest: Takt der zweiten Phase (s) — die erste läuft immer mit 1 s
    gps_test_zweite_s: float = 10.0
    #: Timer einer Übung außerhalb eines Plans (Katalog): Wahl je Übung — Profil-ID,
    #: ``zeit_eintragen``, ``zeitfeld`` (im Plan hält die Planübung sie, Migration 020)
    uebung_timer: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Der letzte Lauf je Übung, der aus ihrem Timer gestartet wurde (Einheit-ID) — für
    #: die Karte „gemacht“ nach dem Ende
    uebung_laeufe: dict[str, str] = field(default_factory=dict)
    #: Nach dem Fokus (Ben, 14.12.2026, `docs/plan_uhr_fokus.md` §11): der Lauf, dessen kurzes
    #: Blatt noch aussteht — gesetzt, wenn eine Übung im Fokus endet (`ui.einheit`), geleert,
    #: sobald das Blatt aufgeht oder verfällt
    nach_fokus: NachFokus | None = None
    #: … und wer es zeigt: je Route die Ansicht darunter (Plan beim Üben, Einzelübung) — sie
    #: trägt sich beim Bauen ein, jeder Neuaufbau leert die Liste (`app.zeige_route`)
    nach_fokus_oeffner: dict[str, Callable[[NachFokus], None]] = field(default_factory=dict)
    #: Wiederholungen zählen mit dem Beschleunigungssensor (Ben, 4.11.2026,
    #: ``docs/plan_beschleunigung.md``): der letzte Zähllauf je Übung (Einheit-ID) — für das
    #: Ergebnis danach (`ui.uebung_lauf.zaehlen_starten`) —, …
    zaehl_laeufe: dict[str, str] = field(default_factory=dict)
    #: … die Meldung „Kniebeuge · 12 Wdh. nicht eingetragen“, wenn ein Start das Zählen einer
    #: anderen Übung beendete (`ui.einheit.ZaehlMeldung`; einmal abgeholt mit
    #: `ui.uebung_lauf.meldung_abholen`) …
    zaehl_meldung: Any = None
    #: … und die Zählzeilen, deren Zahl jeder Takt nachzieht (Name →
    #: `components.zaehl_stand.ZaehlAnzeige`)
    zaehl_anzeigen: dict[str, Any] = field(default_factory=dict)
    #: Uhr in der Übung (Ben, 18.10.2026): je Planübung bzw. Übung die gewählte oder zuletzt
    #: gestartete — nur für diese Sitzung, keine Einstellung (`ui.components.uhr`)
    uhr_wahl: dict[str, str] = field(default_factory=dict)
    #: Zählt die Timerzeit — je Planübung bzw. Übung, nur für diese Sitzung (P79 D2: der Knopf
    #: „zählt“ in der Leiste; fehlt er, gilt `Exercise.zeit_zaehlt`)
    uhr_zaehlt: dict[str, bool] = field(default_factory=dict)
    #: Die Uhr „für jetzt“ — je Planübung bzw. Übung, nur für diese Sitzung: eine schnell
    #: gestellte Zeit (P79 D3/D4, `components/zeit_stellen.py`) oder, seit 9.11.2026, ein
    #: Timer mit Abschnitten aus dem erweiterten Fenster (`docs/plan_timer_editor.md` §1) —
    #: immer mit der ID `core.timer.EINMAL`
    uhr_einmal: dict[str, TimerProfil] = field(default_factory=dict)
    #: Die Zeit, die das Zeit-Blatt zeigte, als „Mit Abschnitten …“ getippt wurde — der erste
    #: Abschnitt im erweiterten Fenster
    uhr_einmal_start: dict[str, int] = field(default_factory=dict)
    #: Taktgeber (`docs/plan_taktgeber.md` §5): der Takt „für jetzt“ je Planübung bzw. Übung
    #: (Takt-Knopf an der Uhr; `core.takt.AUS` = keiner, auch nicht der der Übung; fehlt =
    #: Abschnitt > Übung) und der Tempo-Regler für jetzt (P139) — nur für diese Sitzung;
    #: der Reiter „Timer“ hält seine Wahl unter dem Schlüssel ``timer``
    uhr_takt: dict[str, Takt] = field(default_factory=dict)
    uhr_tempo: dict[str, float] = field(default_factory=dict)
    #: Der letzte Ablauf je Plan (Einheit-ID) — für die Karte „fertig“ danach
    plan_ablaeufe: dict[str, str] = field(default_factory=dict)
    #: … und welche Planübungen in ihm liefen (Ben, 18.10.2026: Erledigtes bleibt draußen)
    plan_ablauf_auswahl: dict[str, list[str]] = field(default_factory=dict)
    #: Ausdauertraining, solange es bereitsteht oder läuft — der Teil ``gps`` der Einheit
    #: (`devices.strecke_baustein.StreckeBaustein`, ``fertig`` danach) — und seine Vorgaben
    ausdauer: Any = None
    ausdauer_ansicht: int = 0
    #: die unter „Messung → GPS“ gewählte Übung (GPS je Übung) — leer: die erste der Liste
    ausdauer_uebung_id: str = ""
    ausdauer_gps: bool = True
    #: Karte im Training zeigen — Kacheln kommen online (einmaliger Hinweis, `HINWEIS_KARTE`)
    ausdauer_karte: bool = True
    #: Streckendateien ohne Zeile `strecke` (Prozess-Tod im Training) — beim Start erkannt
    verwaiste_strecken: list[Path] = field(default_factory=list)
    #: Crash-Backups laufender HRV-Aufnahmen (Akku leer, Absturz) — beim Start erkannt,
    #: `ui.views.messung.backup_dialog` bietet Wiederherstellen an
    hrv_backups: list[Path] = field(default_factory=list)
    gps_test_karte: bool = True
    gps_test_wach: bool = False
    #: App sichtbar? Display aus oder andere App → False (Lebenszyklus in `app.py`)
    im_vordergrund: bool = True
    #: Web-Fassung: der Speicher im Browser (`ui/browserspeicher.py`); in der App ``None``
    browserspeicher: Any = None
    #: Wer erfährt, dass der Timer Notizen in die laufende Messung geschrieben hat
    notiz_beobachter: dict[str, Callable[[], None]] = field(default_factory=dict)
    #: Wer bei jedem Tick des Timers aufgefrischt wird (Name → Funktion);
    #: Ansichten tragen sich beim Bauen ein und ersetzen ihren alten Eintrag
    timer_beobachter: dict[str, Callable[[], None]] = field(default_factory=dict)
    #: Zeitleiste gemeinsamer Abläufe (Migration 018, `data.einheiten.EinheitRepo`)
    einheiten: Any = None
    #: Eintrag ↔ Aufnahme (`data.bezuege.BezugRepo`)
    bezuege: Any = None
    #: Die Einheit in Vorbereitung oder im Lauf (`devices.einheit.Einheitslauf`) — HRV,
    #: Timer, GPS gemeinsam bereitgestellt und gestartet (`ui.einheit`, Ben 17.10.2026)
    einheit: Any = None
    #: Wer erfährt, dass sich an der Einheit etwas geändert hat (Startleiste, Ansichten)
    einheit_beobachter: dict[str, Callable[[], None]] = field(default_factory=dict)
    #: „Alle starten“ mit Countdown 3-2-1
    einheit_countdown: bool = True
    #: Zeigte der letzte Aufbau Leiste und Reiter „Einheit“ (`ui.einheit.zu_zeigen`)? Ändert
    #: sich das, zeichnet `ui.einheit.anzeige_takt` neu (Ben, 22.10.2026)
    laufend_gezeigt: bool = False
    #: Reiter auf „Heute“, solange eine Einheit da ist: 0 = „Einheit“, 1 = der Tag — und
    #: (Einheit, läuft?) bei der letzten Wahl (`ui.einheit.heute_reiter`)
    heute_tab: int = 0
    heute_tab_stand: tuple[str, bool] | None = None
    #: Die Übungsseite, die „Heute“ hält (Ben, 27.10.2026: „Man startet eine Übung, die
    #: zieht dann einfach zu Heute um als oberste View, bzw. der ganze Plan“): Wer eine
    #: Übungsseite über die Leiste unten verlässt, findet sie unter „Heute“ wieder — bis
    #: er dort Zurück geht (`app.uebungsseiten_leiste`, `app.zurueck`)
    heute_haelt: str | None = None
    #: Baut den Ansichtsstapel zur aktuellen Route neu — setzt `app.main()`.
    #: Views rufen es nach Änderungen, die die Route nicht wechseln (ein Tipp
    #: auf „gemacht" bleibt auf derselben Planansicht).
    #: abgeschlossene Erholungen der HF-Sicht, einmal gerechnet (`ui.hf_live`, H76)
    hf_erholung_merk: dict[Any, Any] = field(default_factory=dict)
    #: ein Verbindungsaufbau läuft (`views.messung.verbinden`) — kein zweiter daneben (H70)
    verbindet: bool = False
    #: Tutorials (`ui/tutorial.py`, `docs/plan_tutorials.md`): das laufende
    #: (`ui.tutorial.Tutoriallauf`, ``None`` = keines), die Ankerpunkte der gebauten Ansichten
    #: (Name → `ui.tutorial.Ankerpunkt`; jeder Aufbau meldet sie neu an) und was im Overlay
    #: liegt (Band oder Blase)
    tutorial: Any = None
    tutorial_anker: dict[str, Any] = field(default_factory=dict)
    tutorial_overlay: list[Any] = field(default_factory=list)
    #: Eben durchgegangenes Tutorial (ID) — die Karte am Ende kommt, wenn die Ansicht steht
    tutorial_ende: str | None = None
    #: Lage eines Controls messen (`flet_lage.FletLage`, nur in der gebauten App und der
    #: gebauten Web-Fassung) — ohne sie wird aus dem Lichtkegel der Rahmen
    lage: Any = None
    neu_zeichnen: Callable[[], None] = field(default=lambda: None)
    #: Neu zeichnen, **ohne dass die Person es ausgelöst hat** (Laufendes erscheint oder
    #: verschwindet, Hell/Dunkel wechselt): wartet, solange oben ein Formular ungespeicherte
    #: Eingaben hat (N78). ``None`` = wie `neu_zeichnen` (Tests ohne App-Hülle)
    neu_zeichnen_von_aussen: Callable[[], None] | None = None

    # -- Lebenszyklus --------------------------------------------------------

    @property
    def eigene_pakete(self) -> EigenesPaketRepo:
        """Die eigenen Pakete dieses Geräts (U4, `data/eigene_pakete.py`)."""
        return EigenesPaketRepo(self.con)

    @classmethod
    def starten(cls, db_pfad: Path | str | None = None) -> AppState:
        """Öffnet die Datenbank, spielt den Seed ein und lädt das aktive Profil.

        Alles, was beim Start passieren muss, an einer Stelle — und ohne
        Oberfläche aufrufbar.
        """
        pfad = db_pfad if db_pfad is not None else datenbankpfad()
        datenbank = str(pfad) if str(pfad) == ":memory:" else str(Path(pfad).resolve())
        con = oeffnen(pfad)
        # Dateien aus Paketen (U3) neben der Datenbank — im Betrieb `paketmedienverzeichnis()`;
        # mit eigener Datenbank (Tests, Werkzeug) nie im echten Datenverzeichnis
        ablage = Paketablage(
            con,
            paketmedienverzeichnis()
            if db_pfad is None
            else Path(db_pfad).parent / "Medien" / "Pakete",
        )
        neu = seed_einspielen(con, ablage=ablage)
        # nur mit TRAININGSAPP_PAKETE
        paketfehler = pakete_aus_ordner(con, paketordner(), ablage)
        datenformat_aktualisieren(con)
        profile = SubjectRepo(con)
        einstellungen = SettingRepo(con)
        sitzungen = SessionRepo(con)
        sitzungen.offen_min = _offen_min(einstellungen)
        profil = cls._aktives_profil(profile, einstellungen)
        # Standardfelder (Blutdruck) und Paketpläne je Profil nachlegen — Gelöschtes bleibt
        tagesfelder = TagesfeldRepo(con)
        paketrepo = PaketRepo(con)
        for p in profile.alle():
            tagesfelder.standard_einspielen(p.id)
            with contextlib.suppress(Exception):  # ein kaputter Paketstand kostet nie den Start
                paketrepo.plaene_nachlegen(p.id)
        offen = cls._papierkorb_aufraeumen(con, einstellungen)
        strecken = StreckeRepo(con)
        try:
            verwaist = strecken_verwaiste(streckenverzeichnis(), strecken.dateipfade())
        except OSError:
            verwaist = []
        try:
            backups = backups_finden(messungenverzeichnis())
        except OSError:
            backups = []
        einheiten = EinheitRepo(con)
        with contextlib.suppress(sqlite3.Error):
            # Prozess-Tod in einer Einheit — nicht, was eine andere Sitzung gerade laufen lässt
            einheiten.abgebrochene_schliessen(ausser=_laufende_einheiten(datenbank))
        pakete = PaketRepo(con, ablage)
        vorgabe = einstellungen.lesen(SettingRepo.PAKET_UPDATES, AUTO)
        pakete.update_vorgabe = vorgabe if vorgabe in UPDATE_MODI else AUTO
        with contextlib.suppress(Exception):  # Aufräumen kostet nie den Start
            pakete.aufraeumen()
            # Klartext eines privaten Pakets, falls die App mitten im Import endete (U7)
            klartext_aufraeumen(importverzeichnis())
        state = cls(
            con=con,
            uebungen=ExerciseRepo(con),
            profile=profile,
            einstellungen=einstellungen,
            plaene=PlanRepo(con),
            sitzungen=sitzungen,
            tagesnotizen=DayNoteRepo(con),
            notiz_tags=NoteTagRepo(con),
            hrv=HrvRepo(con),
            strecken=strecken,
            verwaiste_strecken=verwaist,
            hrv_backups=backups,
            einheiten=einheiten,
            bezuege=BezugRepo(con),
            tags=TagRepo(con),
            pakete=pakete,
            kurse=KursRepo(con),
            anhaenge=AnhangRepo(con, anhaengeverzeichnis()),
            uebungsbilder=UebungsbildRepo(con, medienverzeichnis()),
            titelbilder=Titelbilder(ablage.ordner.parent / "Titelbilder"),
            bewegungsbilder=BewegungsbildRepo(con, medienverzeichnis()),
            tagesfelder=TagesfeldRepo(con),
            tageswerte=TageswertRepo(con),
            profilwerte=ProfilwertRepo(con),
            ausnahmen=RechenAusnahmeRepo(con),
            hf_cache=HfCacheRepo(con),
            profil=profil,
            neu_eingespielt=neu,
            entfallene=PaketRepo(con).entfallene_offen(),
            paketfehler=paketfehler,
            papierkorb_offen=offen,
        )
        if datenbank != ":memory:":
            _SITZUNGEN.append((datenbank, weakref.ref(state)))
        return state

    @staticmethod
    def _papierkorb_aufraeumen(con: sqlite3.Connection, einstellungen: SettingRepo) -> int:
        """Beim Start: Fälliges endgültig löschen, sofern eingeschaltet (Vorgabe: an)."""
        if einstellungen.lesen(SettingRepo.PAPIERKORB_AUTO, "1") != "1":
            return 0
        PlanRepo(con).papierkorb_aufraeumen()  # alle Profile, nicht nur das aktive
        _, offen = ExerciseRepo(con).papierkorb_aufraeumen()
        return len(offen)

    @staticmethod
    def heute() -> date:
        """Der lokale Kalendertag — die Bezugsgröße der App."""
        return lokaler_tag(jetzt())

    @staticmethod
    def _aktives_profil(profile: SubjectRepo, einstellungen: SettingRepo) -> Subject:
        """Das zuletzt aktive Profil; fehlt eines, das erste; fehlt alles, ein neues."""
        gemerkt = einstellungen.lesen(SettingRepo.AKTIVES_PROFIL)
        if gemerkt and (profil := profile.laden(gemerkt)) is not None:
            return profil
        vorhandene = profile.alle()
        if vorhandene:
            profil = vorhandene[0]
        else:
            # in der Web-Fassung „Gast“ (`config.WEB.vorgaben`)
            profil = Subject(name=web_vorgabe("profilname", STANDARD_PROFILNAME))
            profile.speichern(profil)
        einstellungen.setzen(SettingRepo.AKTIVES_PROFIL, profil.id)
        return profil

    def schliessen(self) -> None:
        _SITZUNGEN[:] = [(p, r) for p, r in _SITZUNGEN if r() is not None and r() is not self]
        self.con.close()

    # -- Profile -------------------------------------------------------------

    def profil_wechseln(self, profil_id: str) -> Subject:
        profil = self.profile.laden(profil_id)
        if profil is None:
            raise KeyError(profil_id)
        if profil.id != self.profil.id:
            self._sitzung_des_profils_raeumen()
        gewechselt = profil.id != self.profil.id
        self.profil = profil
        self.einstellungen.setzen(SettingRepo.AKTIVES_PROFIL, profil.id)
        if gewechselt:
            # Die Stellungen der Paketübungen gelten je Profil (Ben, 12.11.2026, P188)
            self.pakete.stellungen_angleichen(self._stellungen_des_profils())
        return profil

    def stellung_waehlen(self, uebung_id: str, stellung: str) -> bool:
        """Die Trainingsumgebung einer Paketübung umschalten (`PaketRepo.stellung_waehlen`) —
        und sich die Wahl **für dieses Profil** merken: Ein anderes Profil behält seine."""
        geaendert = self.pakete.stellung_waehlen(uebung_id, stellung)
        wahlen = self._stellungen_des_profils()
        wahlen[uebung_id] = stellung
        self.einstellungen.setzen(
            f"{STELLUNGEN}:{self.profil.id}", json.dumps(wahlen, ensure_ascii=False)
        )
        return geaendert

    def _stellungen_des_profils(self) -> dict[str, str]:
        roh = self.einstellungen.lesen(f"{STELLUNGEN}:{self.profil.id}")
        try:
            daten = json.loads(roh) if roh else {}
        except ValueError:
            return {}
        if not isinstance(daten, dict):
            return {}
        return {str(k): str(v) for k, v in daten.items()}

    def _sitzung_des_profils_raeumen(self) -> None:
        """Vor dem Profilwechsel: was nur zu diesem Profil gehört, bleibt nicht stehen (N81) —
        ein offener Notiz-Editor (erst gesichert: sein Text gehört dem alten Profil; danach
        schriebe das neue in dessen Notiz), der Tag-Filter des Tagebuchs (IDs des alten
        Profils) und der Plan, den „Heute“ hält."""
        for sichern in list(self.vor_dem_verlassen.values()):
            with contextlib.suppress(Exception):
                sichern()
        self.vor_dem_verlassen.clear()
        self.schreiben_beenden = None
        self.tagebuch_bearbeitet = None
        self.tagebuch_editor = None
        self.tagebuch_filter.leeren()
        self.tagebuch_sprung = None
        self.tagebuch_suche = ""
        self.heute_haelt = None
        self.plan_ziel = None
        self.plan_gezeigt.clear()
        self.plan_als_plan.clear()

    # -- Offene Wahl im Kurskapitel (P212) -------------------------------------

    def kurs_wahl_lesen(self, kapitel_id: str, stempel: Hashable) -> dict[str, list[str]]:
        """Was das aktive Profil in diesem Kapitel gewählt, aber noch nicht übernommen hat —
        je Auswahl-Block die Übungen (eine Kopie); leer ohne. ``stempel`` sagt, wofür die
        Wahl gilt (`views/kurse.kapitel_view`: der Stand des Kurses und das Erreichen des
        Kapitels). Passt er nicht mehr — der Kurs begann von vorn, wurde geändert oder
        entfernt und kam wieder —, ist die Wahl verworfen.

        Der Schlüssel trägt das Profil: Ein anderes Profil sieht sie nie, und wer zurück
        wechselt, findet seine wieder."""
        schluessel = (self.profil.id, kapitel_id)
        eintrag = self.kurs_wahl.get(schluessel)
        if eintrag is None:
            return {}
        if eintrag[0] != stempel:
            del self.kurs_wahl[schluessel]
            return {}
        return {block: list(uebungen) for block, uebungen in eintrag[1].items()}

    def kurs_wahl_merken(
        self, kapitel_id: str, stempel: Hashable, wahl: Mapping[str, Sequence[str]]
    ) -> None:
        """Die offene Wahl dieses Kapitels für das aktive Profil halten — nur im Speicher,
        nichts geht in die Datenbank. Ist nichts (mehr) gewählt, gibt es keinen Eintrag."""
        schluessel = (self.profil.id, kapitel_id)
        offen = {block: list(uebungen) for block, uebungen in wahl.items() if uebungen}
        if offen:
            self.kurs_wahl[schluessel] = (stempel, offen)
        else:
            self.kurs_wahl.pop(schluessel, None)

    def kurs_wahl_verwerfen(
        self, kapitel_ids: Iterable[str], *, alle_profile: bool = False
    ) -> None:
        """Die offene Wahl dieser Kapitel verwerfen — für das aktive Profil („Von vorn“, „Plan
        anlegen“) oder für alle (der Kurs ist entfernt: Kurse gelten für alle Profile)."""
        weg = set(kapitel_ids)
        for profil_id, kapitel_id in list(self.kurs_wahl):
            if kapitel_id in weg and (alle_profile or profil_id == self.profil.id):
                del self.kurs_wahl[(profil_id, kapitel_id)]

    def profil_anlegen(self, name: str, birth_year: int | None = None) -> Subject:
        """Legt ein Profil an und macht es zum aktiven."""
        profil = Subject(name=name.strip(), birth_year=birth_year)
        self.profile.speichern(profil)
        self.tagesfelder.standard_einspielen(profil.id)
        self.pakete.plaene_nachlegen(profil.id)
        return self.profil_wechseln(profil.id)

    def profil_loeschen(self, profil_id: str) -> None:
        """Ein Profil ausblenden; war es aktiv, wird das erste übrige aktiv.

        Das letzte Profil bleibt — ohne Profil gäbe es nichts, wem Einträge
        gehören (`ValueError`).
        """
        andere = [p for p in self.profile.alle() if p.id != profil_id]
        if not andere:
            raise ValueError("Das letzte Profil lässt sich nicht löschen.")
        self.profile.loeschen(profil_id)
        if self.profil.id == profil_id:
            self.profil_wechseln(andere[0].id)

    def profil_umbenennen_id(self, profil_id: str, name: str) -> None:
        """Ein beliebiges Profil umbenennen (nicht nur das aktive)."""
        profil = self.profile.laden(profil_id)
        if profil is None or not name.strip():
            return
        profil.name = name.strip()
        self.profile.speichern(profil)
        if self.profil.id == profil_id:
            self.profil = profil

    # -- HRV: Korrekturregeln und Ansichten -----------------------------------

    def korrekturregeln(self) -> Korrekturregeln:
        """Gerätelokale Vorgabe der automatischen Korrektur."""
        return Korrekturregeln.aus_json(self.einstellungen.lesen(SettingRepo.HRV_KORREKTUR))

    def korrekturregeln_setzen(self, regeln: Korrekturregeln) -> None:
        self.einstellungen.setzen(SettingRepo.HRV_KORREKTUR, regeln.als_json())
        if self.messlauf is not None:
            self.messlauf.regeln_setzen(regeln)

    def ansicht(self) -> Ansicht:
        """Die aktuelle Ansicht der Verlaufskurven (live und in der Aufzeichnung)."""
        return ansicht_lesen(self.einstellungen.lesen(SettingRepo.HRV_ANSICHT))

    def ansicht_setzen(self, ansicht: Ansicht) -> None:
        self.einstellungen.setzen(SettingRepo.HRV_ANSICHT, json.dumps(ansicht.als_dict()))

    def ansichten(self) -> list[Ansicht]:
        """Gespeicherte Ansichten, nach Namen."""
        gespeichert = ansichten_lesen(self.einstellungen.lesen(SettingRepo.HRV_ANSICHTEN))
        return sorted(gespeichert, key=lambda a: a.name.casefold())

    def ansicht_speichern(self, ansicht: Ansicht) -> None:
        """Unter ihrem Namen speichern — eine gleichnamige wird ersetzt."""
        andere = [a for a in self.ansichten() if a.name != ansicht.name]
        self.einstellungen.setzen(
            SettingRepo.HRV_ANSICHTEN, ansichten_schreiben([*andere, ansicht])
        )

    def ansicht_loeschen(self, name: str) -> None:
        rest = [a for a in self.ansichten() if a.name != name]
        self.einstellungen.setzen(SettingRepo.HRV_ANSICHTEN, ansichten_schreiben(rest))

    def fokus_auto(self) -> bool:
        """Ob ▶ in den Fokus (Trainingsansicht) wechselt — Vorgabe **an** (Ben, 8.11.2026, P145:
        „wenn man auf Play klickt kommt automatisch das Fokusfenster“); abschaltbar in den
        Einstellungen und mit dem Schalter rechts in der Zeile von „Gemacht“ (7.11.2026: „Der
        Wechsel der Bildfläche ist kein Zwang“)."""
        return self.einstellungen.lesen(SettingRepo.FOKUS_AUTO, "1") == "1"

    def fokus_auto_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.FOKUS_AUTO, "1" if an else "0")

    def fokus_ebenen(self) -> set[str]:
        """Welche Ebenen der Fokus zeigt (`FOKUS_EBENEN`) — die Chips oben, je Gerät."""
        roh = self.einstellungen.lesen(SettingRepo.FOKUS_EBENEN, "")
        if not roh:
            return set(FOKUS_EBENEN)
        teile = roh.split(",")
        ebenen = {e for e in teile if e in FOKUS_EBENEN}
        if OHNE_VIDEO not in teile:  # „Video“ ist an, bis man es abwählt — auch in alten Listen
            ebenen.add(FOKUS_VIDEO)
        return ebenen

    def fokus_ebenen_setzen(self, ebenen: set[str]) -> None:
        teile = [e for e in FOKUS_EBENEN if e in ebenen]
        if FOKUS_VIDEO not in ebenen:
            teile.append(OHNE_VIDEO)
        self.einstellungen.setzen(SettingRepo.FOKUS_EBENEN, ",".join(teile) or "-")

    def video_schleife(self, uebung_id: str) -> bool | None:
        """Läuft das Begleitvideo dieser Übung als Endlosschleife? ``None``, solange die Person
        es nicht gestellt hat — dann entscheidet die Länge (`core.videoinfo.ist_ausschnitt`)."""
        wahl = self._video_schleifen().get(uebung_id)
        return None if wahl is None else bool(wahl)

    def video_schleife_setzen(self, uebung_id: str, an: bool) -> None:
        wahl = self._video_schleifen()
        wahl[uebung_id] = 1 if an else 0
        self.einstellungen.setzen(SettingRepo.VIDEO_SCHLEIFE, json.dumps(wahl))

    def _video_schleifen(self) -> dict[str, Any]:
        try:
            wahl = json.loads(self.einstellungen.lesen(SettingRepo.VIDEO_SCHLEIFE, "") or "{}")
        except ValueError:
            return {}
        return wahl if isinstance(wahl, dict) else {}

    def fokus_kurven(self) -> list[str]:
        """Welche Reihen die Kurven-Einblendung im Fokus zeigt (`FOKUS_KURVEN`), in deren
        Reihenfolge — Vorgabe HF und RMSSD."""
        roh = self.einstellungen.lesen(SettingRepo.FOKUS_KURVEN, "")
        if not roh:
            return list(FOKUS_KURVEN_VORGABE)
        gewaehlt = {k for k in roh.split(",") if k in FOKUS_KURVEN}
        return [k for k in FOKUS_KURVEN if k in gewaehlt]

    def fokus_kurven_setzen(self, kurven: set[str] | list[str]) -> None:
        self.einstellungen.setzen(
            SettingRepo.FOKUS_KURVEN, ",".join(k for k in FOKUS_KURVEN if k in kurven) or "-"
        )

    def eintrag_offen_min(self) -> int:
        """Minuten ohne Satz, nach denen ein Eintrag als geschlossen gilt (`core.eintraege`;
        0 = nur mit „Abschließen“)."""
        return self.sitzungen.offen_min

    def eintrag_offen_min_setzen(self, minuten: int) -> None:
        if minuten in OFFEN_WAHL:
            self.einstellungen.setzen(SettingRepo.EINTRAG_OFFEN_MIN, str(minuten))
            self.sitzungen.offen_min = minuten

    def darstellung(self, profil_id: str | None = None) -> Darstellung:
        """Farbprofil, Hell/Dunkel und Verlauf eines Profils (Vorgabe: das aktive)."""
        schluessel = f"{SettingRepo.DARSTELLUNG}:{profil_id or self.profil.id}"
        return darstellung_lesen(self.einstellungen.lesen(schluessel), _darstellung_vorgabe())

    def darstellung_setzen(self, d: Darstellung) -> None:
        """Gilt für das aktive Profil."""
        schluessel = f"{SettingRepo.DARSTELLUNG}:{self.profil.id}"
        self.einstellungen.setzen(schluessel, darstellung_schreiben(d))

    # -- Paketquellen und Updates (Ben, 16.10.2026) --------------------------

    def paketquellen(self) -> list[str]:
        """Index-Adressen, in Reihenfolge; ohne Einstellung die Vorgabe (wenn es eine gibt)."""
        roh = self.einstellungen.lesen(SettingRepo.PAKETQUELLEN)
        if roh is None:
            return [QUELLE_VORGABE] if QUELLE_VORGABE else []
        try:
            daten = json.loads(roh)
        except ValueError:
            return []
        return [u for u in daten if isinstance(u, str) and url_pruefen(u) is None]

    def paketquellen_setzen(self, urls: list[str]) -> None:
        self.einstellungen.setzen(SettingRepo.PAKETQUELLEN, json.dumps(urls))

    def update_pruefung(self) -> bool:
        """Beim Start Quellen und App-Release prüfen? Vorgabe an; abschaltbar."""
        return self.einstellungen.lesen(SettingRepo.UPDATE_PRUEFUNG, "1") == "1"

    def update_pruefung_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.UPDATE_PRUEFUNG, "1" if an else "0")

    def app_update_auto(self) -> bool:
        """App-Updates von selbst laden und installieren (Katalog A8, Ben 9.11.2026)? Vorgabe
        an — geladen nur im WLAN, installiert, wenn die App eine Minute nicht benutzt wurde
        und nichts läuft (`ui/app_update.py`)."""
        return self.einstellungen.lesen(SettingRepo.APP_UPDATE_AUTO, "1") == "1"

    def app_update_auto_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.APP_UPDATE_AUTO, "1" if an else "0")

    def app_update_hinweis_gesehen(self) -> bool:
        """Wurde der einmalige Hinweis zur Automatik gezeigt (oder sie selbst eingeschaltet)?"""
        return self.einstellungen.lesen(SettingRepo.HINWEIS_APP_UPDATE, "0") == "1"

    def app_update_hinweis_merken(self) -> None:
        self.einstellungen.setzen(SettingRepo.HINWEIS_APP_UPDATE, "1")

    # -- Videos hinter Links (Stufe 7, `ui/components/linkvideo.py`) ------------------------

    def link_server(self) -> list[str]:
        """Die Server, von denen Videos geladen werden dürfen — beim ersten Mal gefragt."""
        try:
            wert = json.loads(self.einstellungen.lesen(SettingRepo.LINK_SERVER, "[]") or "[]")
        except ValueError:
            return []
        return (
            sorted({str(s) for s in wert if isinstance(s, str) and s})
            if isinstance(wert, list)
            else []
        )

    def link_server_erlaubt(self, server: str) -> bool:
        return bool(server) and server in self.link_server()

    def link_server_erlauben(self, server: str) -> None:
        if server:
            liste = sorted({*self.link_server(), server})
            self.einstellungen.setzen(SettingRepo.LINK_SERVER, json.dumps(liste))

    def link_server_entziehen(self, server: str) -> None:
        liste = [s for s in self.link_server() if s != server]
        self.einstellungen.setzen(SettingRepo.LINK_SERVER, json.dumps(liste))

    def link_mobil(self) -> bool:
        """Videos auch über mobile Daten laden? Vorgabe aus — nur im WLAN (Ben, 17.11.2026)."""
        return self.einstellungen.lesen(SettingRepo.LINK_MOBIL, "0") == "1"

    def link_mobil_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.LINK_MOBIL, "1" if an else "0")

    def app_update_auslassen(self) -> str:
        """Tag des Releases, das die Automatik auslässt (es scheiterte von selbst), sonst ``""``."""
        return self.einstellungen.lesen(SettingRepo.APP_UPDATE_AUSLASSEN, "") or ""

    def app_update_auslassen_setzen(self, tag: str) -> None:
        self.einstellungen.setzen(SettingRepo.APP_UPDATE_AUSLASSEN, tag)

    def paket_updates(self) -> str:
        """„Für alle Pakete“ in Updates (Ben, 9.11.2026): ``auto`` (Vorgabe — kleine und
        mittlere Updates von selbst), ``klein`` (nur kleine) oder ``manuell`` — die Stufe aus
        dem Unterschied (`core/paketstufe.py`)."""
        wert = self.einstellungen.lesen(SettingRepo.PAKET_UPDATES, AUTO)
        return wert if wert in UPDATE_MODI else AUTO

    def paket_updates_setzen(self, modus: str) -> None:
        """Für alle installierten Pakete und jedes, das neu dazukommt."""
        self.pakete.alle_update_modus_setzen(modus)
        self.einstellungen.setzen(SettingRepo.PAKET_UPDATES, modus)

    def kapitel_bilder(self) -> bool:
        """Bilder in Kapiteltexten aus dem Netz laden? Vorgabe aus — sie werden Links, die
        erst auf Tipp öffnen (`core.kapiteltext`, Sicherheitsdurchsicht S2)."""
        return self.einstellungen.lesen(SettingRepo.KAPITEL_BILDER, "0") == "1"

    def kapitel_bilder_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.KAPITEL_BILDER, "1" if an else "0")

    @property
    def datenordner(self) -> Path:
        """Der Ordner der geöffneten Datenbank — das Datenverzeichnis der App (in Tests
        der temporäre Ordner, nie das echte)."""
        zeile = self.con.execute("PRAGMA database_list").fetchone()
        pfad = str(zeile[2]) if zeile is not None else ""
        return Path(pfad).parent if pfad else datenverzeichnis()

    def sicherung(self) -> Sicherung:
        """Geräte-Backup: die Marke im Datenverzeichnis ist die Wahrheit (`core.sicherung`)."""
        return sicherung_stand(self.datenordner)

    def sicherung_setzen(self, sicherung: Sicherung) -> None:
        sicherung_setzen(self.datenordner, sicherung)

    def benachrichtigung(self) -> str:
        wert = self.einstellungen.lesen(SettingRepo.BENACHRICHTIGUNG, "updates")
        return wert if wert in BENACHRICHTIGUNGEN else "updates"

    def benachrichtigung_setzen(self, wert: str) -> None:
        if wert in BENACHRICHTIGUNGEN:
            self.einstellungen.setzen(SettingRepo.BENACHRICHTIGUNG, wert)

    def _updates_gesehen(self) -> dict[str, str]:
        try:
            daten = json.loads(self.einstellungen.lesen(SettingRepo.UPDATES_GESEHEN) or "{}")
        except ValueError:
            return {}
        return daten if isinstance(daten, dict) else {}

    # -- Neuigkeiten und Tutorials (`docs/plan_tutorials.md`) -------------------------------

    def tutorials_startseite(self) -> bool:
        """Steht der Verweis auf die Tutorials auf der Startseite? Vorgabe ja."""
        return self.einstellungen.lesen(SettingRepo.TUTORIALS_STARTSEITE, "1") == "1"

    def tutorials_startseite_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.TUTORIALS_STARTSEITE, "1" if an else "0")

    def tutorials_gesehen(self) -> set[str]:
        """Die Tutorials (IDs), die auf diesem Gerät bis zum Ende durchgegangen sind."""
        return set(nk.weg_lesen(self.einstellungen.lesen(SettingRepo.TUTORIALS_GESEHEN)))

    def tutorial_gesehen_merken(self, tutorial_id: str) -> None:
        self.einstellungen.setzen(
            SettingRepo.TUTORIALS_GESEHEN,
            json.dumps(sorted(self.tutorials_gesehen() | {tutorial_id})),
        )

    def neuigkeiten(self) -> list[nk.Neuigkeit]:
        """Die Zeilen des Blocks „Neuigkeiten“ unter „Heute“ — ohne die weggeklickten.

        Der Verweis auf die Tutorials hängt an seinem Schalter. Alles andere folgt der
        Einstellung „Benachrichtigung“ (Einstellungen → Updates): „aus“ zeigt nichts, „Nur
        Updates“ die Texte installierter Pakete und der App, „alles“ auch Pakete der Quellen,
        die hier noch nicht installiert sind. Beim ersten Mal gilt, was öffentliche Pakete
        bis dahin sagten, als bekannt — sonst begänne jede Installation mit alten Texten.
        """
        zeilen = nk.tutorial_hinweis(self.tutorials_startseite())
        stufe = self.benachrichtigung()
        if stufe == "aus":
            return zeilen
        pakete = nk.aus_paketen(p for p, _ in self.pakete.alle())
        roh = self.einstellungen.lesen(SettingRepo.NEUIGKEITEN_WEG)
        if roh is None:
            roh = nk.weg_merken([], [n.schluessel for n in pakete if n.art == nk.PAKET])
            self.einstellungen.setzen(SettingRepo.NEUIGKEITEN_WEG, roh)
        zeilen += pakete
        if stufe == "alles" and self.updates is not None:
            zeilen += nk.neue_pakete(self.updates.pruefung.neue)
        zeilen += nk.zur_app(app_version()[0])
        return nk.offene(zeilen, nk.weg_lesen(roh))

    def neuigkeit_weg(self, schluessel: str) -> None:
        """Eine Zeile wegklicken: Ihr Stand erscheint nicht wieder. Beim Verweis auf die
        Tutorials stellt das den Schalter aus."""
        if schluessel == nk.TUTORIAL_SCHLUESSEL:
            self.tutorials_startseite_setzen(False)
            return
        weg = nk.weg_lesen(self.einstellungen.lesen(SettingRepo.NEUIGKEITEN_WEG))
        self.einstellungen.setzen(SettingRepo.NEUIGKEITEN_WEG, nk.weg_merken(weg, [schluessel]))

    def neuigkeit_zurueck(self, schluessel: str) -> None:
        """„Rückgängig“ nach dem Wegklicken."""
        if schluessel == nk.TUTORIAL_SCHLUESSEL:
            self.tutorials_startseite_setzen(True)
            return
        weg = nk.weg_lesen(self.einstellungen.lesen(SettingRepo.NEUIGKEITEN_WEG))
        self.einstellungen.setzen(
            SettingRepo.NEUIGKEITEN_WEG, nk.weg_merken([s for s in weg if s != schluessel], [])
        )

    def updates_label(self) -> str | None:
        """Text für das Label unter dem Zahnrad — ``None``, wenn es nichts (Neues) zu sagen gibt.

        Jeder Stand wird nur einmal gezeigt: Was `updates_gesehen_markieren` eingetragen
        hat, bleibt still, bis eine höhere Version kommt. „aus“ zeigt nie etwas,
        „updates“ nur Updates (Pakete, App, Eingespieltes), „alles“ auch neue Pakete in
        den Quellen.
        """
        stand = self.updates
        if stand is None or self.benachrichtigung() == "aus":
            return None
        gesehen = self._updates_gesehen()
        offen = {k: v for k, v in stand.schluessel().items() if gesehen.get(k) != v}
        teile: list[str] = []
        pakete = sum(1 for k in offen if k.startswith("update:"))
        if pakete:
            teile.append("1 Paket" if pakete == 1 else f"{pakete} Pakete")
        if "app" in offen:
            teile.append("App")
        eingespielt = [n for pid, n, _ in stand.eingespielt if f"eingespielt:{pid}" in offen]
        if eingespielt:
            teile.append("aktualisiert: " + ", ".join(eingespielt))
        text = "Updates verfügbar: " + ", ".join(teile) if teile else ""
        neue = sum(1 for k in offen if k.startswith("neu:"))
        if neue and self.benachrichtigung() == "alles":
            neu_text = (
                "1 neues Paket in den Quellen"
                if neue == 1
                else f"{neue} neue Pakete in den Quellen"
            )
            text = f"{text} · {neu_text}" if text else neu_text
        return text or None

    def updates_gesehen_markieren(self) -> None:
        """Die Seite „Updates“ wurde geöffnet: der aktuelle Stand gilt als gesehen."""
        if self.updates is None:
            return
        gesehen = self._updates_gesehen() | self.updates.schluessel()
        self.einstellungen.setzen(SettingRepo.UPDATES_GESEHEN, json.dumps(gesehen))

    def hrv_einstellungen(self) -> HrvEinstellungen:
        """Was die Messung zeigt — Kacheln, Fenster, Analysebereiche."""
        return einstellungen_lesen(self.einstellungen.lesen(SettingRepo.HRV_EINSTELLUNGEN))

    def hrv_einstellungen_setzen(self, e: HrvEinstellungen) -> None:
        self.einstellungen.setzen(SettingRepo.HRV_EINSTELLUNGEN, einstellungen_schreiben(e))

    def training_einstellungen(self) -> TrainingEinstellungen:
        """Ausdauertraining: Karte einfärben, Tempo mit Pausen, Spalten, Kurve, Auto-Pause."""
        return training_lesen(self.einstellungen.lesen(SettingRepo.TRAINING_EINSTELLUNGEN))

    def training_einstellungen_setzen(self, e: TrainingEinstellungen) -> None:
        self.einstellungen.setzen(SettingRepo.TRAINING_EINSTELLUNGEN, training_schreiben(e))

    # -- Herzfrequenz (Ben, 29.10.2026) ----------------------------------------------

    def hf_einstellungen(self, profil_id: str | None = None) -> HfEinstellungen:
        """Bereichsmodell und eigene Grenzen — **je Profil** (`core.hf_einstellungen`)."""
        pid = profil_id or self.profil.id
        return hf_lesen(self.einstellungen.lesen(f"{SettingRepo.HF_EINSTELLUNGEN}:{pid}"))

    def hf_einstellungen_setzen(self, e: HfEinstellungen, profil_id: str | None = None) -> None:
        pid = profil_id or self.profil.id
        self.einstellungen.setzen(f"{SettingRepo.HF_EINSTELLUNGEN}:{pid}", hf_schreiben(e))

    def verlauf_ansichten(self, uebung_id: str) -> Ansichten:
        """Die gespeicherten Ansichten des Verlaufs dieser Übung — **je Profil und Übung**
        (Ben, 12.11.2026: in der Übung und im Verlauf einstellbar, `core.verlauf.Ansichten`)."""
        return verlauf_ansichten_lesen(self._verlauf_ansichten().get(uebung_id))

    def verlauf_ansichten_setzen(self, uebung_id: str, ansichten: Ansichten) -> None:
        alle = self._verlauf_ansichten()
        if ansichten == Ansichten():
            alle.pop(uebung_id, None)
        else:
            alle[uebung_id] = ansichten.als_dict()
        self.einstellungen.setzen(
            f"{VERLAUF_ANSICHTEN}:{self.profil.id}", json.dumps(alle, ensure_ascii=False)
        )

    def verlauf_wahl_setzen(self, uebung_id: str, aufteilung: Aufteilung) -> None:
        """Was der Verlauf der Übung gerade zeigt — gilt, bis die App endet; danach wieder
        die Ansicht „beim Öffnen“."""
        self.verlauf_wahl[uebung_id] = aufteilung
        self.verlauf_aus.pop(uebung_id, None)  # andere Linien: die Auswahl beginnt neu

    def _verlauf_ansichten(self) -> dict[str, Any]:
        roh = self.einstellungen.lesen(f"{VERLAUF_ANSICHTEN}:{self.profil.id}")
        try:
            daten = json.loads(roh) if roh else {}
        except ValueError:
            return {}
        return daten if isinstance(daten, dict) else {}

    def hf_eintraege(self, heute: date | None = None) -> list[Profilwert]:
        """Alle Einträge, aus denen das HF-Profil am Stichtag gerechnet wird: die Profilwerte
        plus die Werte des festen Tagesfelds „Ruhepuls“ der letzten 14 Tage (Quelle
        ``tagesfeld``, Rang zuletzt, Kennung ``tagesfeld:<Tageswert>``)."""
        tag = heute or self.heute()
        eintraege = self.profilwerte.alle(self.profil.id)
        feld = tf_standardfeld(self.tagesfelder.alle(self.profil.id), TF_RUHEPULS)
        if feld is not None:
            werte = self.tageswerte.zwischen(
                self.profil.id, tag - timedelta(days=TAGESFELD_TAGE), tag, feld_ids=[feld.id]
            )
            eintraege = [
                *eintraege,
                *tagesfeld_eintraege(
                    self.profil.id, werte, ausgenommen=self.ausnahmen.tage(self.profil.id)
                ),
            ]
        return eintraege

    def hf_profil(self, heute: date | None = None) -> HfProfil:
        """Die geltenden HF-Werte des aktiven Profils (Wertehierarchie, Formel-Startwert)."""
        tag = heute or self.heute()
        return hf_profil(
            self.hf_eintraege(tag), self.profil, tag, formel=self.hf_einstellungen().formel
        )

    def hrv_sicht(self) -> str:
        """Welche Sicht die Hauptkarte öffnet: die gemerkte, sonst die Vorgabe."""
        e = self.hrv_einstellungen()
        if e.sicht_merken:
            gemerkt = self.einstellungen.lesen(SettingRepo.HRV_SICHT)
            if gemerkt in SICHTEN:
                return gemerkt
        return e.standard_sicht

    def hrv_sicht_setzen(self, sicht: str) -> None:
        if sicht in SICHTEN:
            self.einstellungen.setzen(SettingRepo.HRV_SICHT, sicht)

    def profil_speichern(self, profil: Subject) -> None:
        """Jahrgang, Geschlecht, Notiz eines Profils ändern (Name: `profil_umbenennen_id`)."""
        self.profile.speichern(profil)
        if self.profil.id == profil.id:
            self.profil = profil

    def hrv_zuruecksetzen(self) -> None:
        """Einstellungen, aktuelle Ansicht und Korrekturregeln auf die Vorgaben.

        Unter Namen gespeicherte Ansichten bleiben — sie sind Arbeit des Nutzers.
        """
        for schluessel in (
            SettingRepo.HRV_EINSTELLUNGEN,
            SettingRepo.HRV_ANSICHT,
            SettingRepo.HRV_KORREKTUR,
        ):
            self.einstellungen.loeschen(schluessel)
        if self.messlauf is not None:
            self.messlauf.regeln_setzen(Korrekturregeln())

    # -- Timer -------------------------------------------------------------------

    def timer_profile(self) -> list[TimerProfil]:
        """Die Timer-Bibliothek (Tabelle ``timer``, Migration 052); ohne eigene die zwei
        Vorlagen."""
        return TimerRepo(self.con).alle() or standard_profile()

    def timer_profile_setzen(self, profile: list[TimerProfil]) -> None:
        TimerRepo(self.con).setzen(profile)

    def timer_in_bibliothek(self, profil: TimerProfil) -> TimerProfil:
        """Legt ``profil`` in die Bibliothek (oder ändert es dort) und gibt es mit dem Vermerk
        zurück, mit dem Übung, Plan und Planübung darauf **verweisen** statt es zu kopieren
        (Ben, 10.11.2026). Die zwei Beispiel-Vorlagen werden dabei eigene Zeilen."""
        repo = TimerRepo(self.con)
        if not repo.roh():
            repo.setzen(standard_profile())
        kopie = TimerProfil.aus_dict(profil.als_dict())
        assert kopie is not None
        kopie.bibliothek = ""
        repo.speichern(kopie)
        kopie.bibliothek = kopie.id
        return kopie

    def timer_profil(self) -> TimerProfil:
        """Die zuletzt benutzte Uhr: Stoppuhr oder Einmal-Timer (`timer_einmal`) oder ein
        Profil der Bibliothek. Vorgabe ist die Stoppuhr (Ben, 19.10.2026: „Einmaluhren der
        Standard“); ein gelöschtes Profil fällt auf das erste zurück."""
        gemerkt = self.einstellungen.lesen(SettingRepo.TIMER_AKTIV) or STOPPUHR
        if gemerkt in (STOPPUHR, EINMAL):
            return self.timer_einmal(gemerkt)
        profile = self.timer_profile()
        return next((p for p in profile if p.id == gemerkt), profile[0])

    def timer_profil_waehlen(self, profil_id: str) -> None:
        """Merkt die Wahl — ein Profil der Bibliothek auch für den Reiter „Profile“."""
        self.einstellungen.setzen(SettingRepo.TIMER_AKTIV, profil_id)
        if profil_id not in (STOPPUHR, EINMAL):
            self.einstellungen.setzen(SettingRepo.TIMER_BIBLIOTHEK_AKTIV, profil_id)

    def timer_profil_bibliothek(self) -> TimerProfil:
        """Das zuletzt benutzte Profil der Bibliothek — fehlt es, das erste."""
        profile = self.timer_profile()
        gemerkt = self.einstellungen.lesen(SettingRepo.TIMER_BIBLIOTHEK_AKTIV)
        return next((p for p in profile if p.id == gemerkt), profile[0])

    def timer_einmal(self, art: str) -> TimerProfil:
        """Die Einmaluhr ``art`` (`STOPPUHR` oder `EINMAL`), wie sie zuletzt eingestellt war."""
        return einmaluhren_lesen(self.einstellungen.lesen(SettingRepo.TIMER_EINMAL))[art]

    def timer_einmal_setzen(self, profil: TimerProfil) -> None:
        """Merkt eine Einmaluhr (Name, Schalter, Dauer bzw. Abschnitte) — unter ihrer ID."""
        uhren = einmaluhren_lesen(self.einstellungen.lesen(SettingRepo.TIMER_EINMAL))
        uhren[profil.id] = profil
        self.einstellungen.setzen(SettingRepo.TIMER_EINMAL, einmaluhren_schreiben(uhren))

    # -- Taktgeber -------------------------------------------------------------------

    def takt_bibliothek(self) -> list[Takt]:
        """Eigene Takte (Takt-Blatt → „In die Bibliothek“), gerätelokal wie die Timer-Profile."""
        return takte_lesen(self.einstellungen.lesen(SettingRepo.TAKT_BIBLIOTHEK))

    def takt_bibliothek_setzen(self, takte: list[Takt]) -> None:
        self.einstellungen.setzen(SettingRepo.TAKT_BIBLIOTHEK, takte_schreiben(takte))

    def takt_vibration(self) -> bool:
        """Kurze Vibration am Phasenwechsel eines Takts — Vorgabe an (P140 offen, so gebaut)."""
        return self.einstellungen.lesen(SettingRepo.TAKT_VIBRATION, "1") == "1"

    def takt_vibration_setzen(self, an: bool) -> None:
        self.einstellungen.setzen(SettingRepo.TAKT_VIBRATION, "1" if an else "0")

    def schnellzeiten(self) -> tuple[int, ...]:
        """Die Chips unter den Rädern beim Stellen einer Zeit (Einstellungen → Timer und Takt)."""
        return schnellzeiten_lesen(self.einstellungen.lesen(SettingRepo.SCHNELLZEITEN))

    def schnellzeiten_setzen(self, text: str) -> tuple[int, ...]:
        zeiten = schnellzeiten_lesen(text)
        self.einstellungen.setzen(SettingRepo.SCHNELLZEITEN, schnellzeiten_text(zeiten))
        return zeiten

    def timer_signale(self) -> TimerSignale:
        """Ton, Countdown, Vibration, Bildschirm an, Notizen — alles an, wenn nichts gespeichert."""
        return timer_signale_lesen(self.einstellungen.lesen(SettingRepo.TIMER_SIGNALE))

    def timer_signale_setzen(self, signale: TimerSignale) -> None:
        self.einstellungen.setzen(SettingRepo.TIMER_SIGNALE, timer_signale_schreiben(signale))

    # -- Bluetooth: bekannte Geräte ------------------------------------------------

    def bekannte_geraete(self) -> list[BekanntesGeraet]:
        """Zuletzt verbundene Geräte, die neuesten zuerst."""
        return bekannte_lesen(self.einstellungen.lesen(SettingRepo.BEKANNTE_GERAETE))

    def geraet_merken(self, geraet_id: str, name: str, profil_id: str) -> None:
        neu = BekanntesGeraet(geraet_id, name or geraet_id, profil_id, jetzt().isoformat())
        liste = merken(self.bekannte_geraete(), neu)
        self.einstellungen.setzen(SettingRepo.BEKANNTE_GERAETE, bekannte_schreiben(liste))

    def geraet_vergessen(self, geraet_id: str) -> None:
        liste = vergessen(self.bekannte_geraete(), geraet_id)
        self.einstellungen.setzen(SettingRepo.BEKANNTE_GERAETE, bekannte_schreiben(liste))

    def profil_umbenennen(self, name: str) -> None:
        self.profil.name = name.strip()
        self.profile.speichern(self.profil)


__all__ = [
    "FOKUS_BEWEGUNG",
    "FOKUS_EBENEN",
    "FOKUS_HF",
    "FOKUS_KURVE",
    "FOKUS_KURVEN",
    "FOKUS_TAKT",
    "STANDARD_PROFILNAME",
    "AppState",
    "NachFokus",
]

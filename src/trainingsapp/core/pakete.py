"""Übungspakete — das Dateiformat.

Übungen kommen über Pakete (Ben, 14.10.2026): Die mitgelieferten stehen im
Paket „Standard“ (`data/seed/standard.toml`); weitere — Qigong,
Pilates, Yoga, die Sammlung von jemand anderem — kommen per Import dazu, und
ausgewählte Übungen gehen per Export als Datei hinaus. Eine Paketdatei ist JSON::

    {
      "format": "trainingsapp-uebungspaket",
      "version": 1,
      "paket": {"id": "…", "name": "Qigong", "beschreibung": "…", "version": 2},
      "exercises": [{"key": "baum", "name": "Stehen wie ein Baum", …}, …]
    }

Hier steht nur das Format: JSON → `Exercise` und zurück, ohne Datenbank.
Was ein Import mit vorhandenen Übungen macht, entscheidet `data/pakete.py`.
Alle Felder: `docs/uebungspakete.md`.

**IDs.** Eine Übung behält ihre ID auf jedem Gerät — nur so erkennt ein
zweiter Import „dieselbe Übung, neuer Stand“. Exportierte Übungen tragen
ihre ID (``"id"``). Wer ein Paket von Hand schreibt, gibt stattdessen einen
Schlüssel an (``"key"``, sonst zählt der Name); die ID folgt per UUIDv5 aus
Paket und Schlüssel. „Standard“ (früher „Grundausstattung“) behält die IDs von vor den
Paketen (nur aus dem Schlüssel) — sonst stünde jede mitgelieferte Übung nach
dem Update doppelt da.

**Kurse** (Ben, 15.10.2026; `core/kurse.py`) kommen seit Formatversion 2 im
Feld ``kurse`` mit: Kapitel mit Text, Medien, Plan-Vorlagen und Bedingung. Übungen
darin heißen wie im Paket (``key``) oder tragen eine ID. Ein Paket darf auch nur
Kurse enthalten. Baut ein Kurs einen **Kursplan** (``kurse[].kursplan``, Bausteine
``plan_uebung``, ``plan_einstellen``, ``plan_weg`` in den Kapiteln — Ben, 16.11.2026,
`core/kursplan.py`), ist die Datei Formatversion 6 (`noetige_version`): Eine ältere App
lehnt sie ab, statt den Kurs ohne seinen Plan zu zeigen.

**Was nicht hineinkommt:** Einträge, Messungen, Strecken, eigene Pläne, der
Kursfortschritt — ein Paket beschreibt Übungen und Kurse, nicht Training. Eigene
Fotos und Videos (``local``) liegen nur auf dem Gerät und bleiben draußen;
Video-Links kommen mit.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import re
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Final

from . import ablauf as ab
from . import links
from .abgleich import Hinweis, abgleichen, liste_abgleichen
from .bewegungsbild import vorgabe_aus_nummer, vorgabe_nummer
from .ergaenzungen import ERGAENZBAR, Ergaenzung
from .gps_wahl import GpsWahl
from .kursbloecke import MEDIUM, Block, bloecke_lesen
from .kurse import (
    BEDINGUNGEN,
    FREISCHALTUNGEN,
    RUECKFRAGE,
    Bedingung,
    Kapitel,
    Kurs,
    Kursplan,
    PlanVorlage,
    VorlageItem,
    medien_from_list,
    medien_to_list,
    verweise_als_position,
)
from .kursplan import GRUNDLAGE
from .models import Exercise, Media, MediaKind, MediaSource, Plan, jetzt, medien_zusatz
from .paketmedien import Paketmedium, ist_paketmedium, medium_aus_paket
from .paketversion import version_zahl
from .result_spec import VORLAGEN, Layout, ResultSpec, basis_key, vorrat_feld
from .strecke import SPORT_NAMEN, SPORTARTEN
from .takt import Takt
from .timer import TimerProfil, ohne_verweise
from .zaehlen import SensorWahl

#: Kennung im Feld ``format`` — andere JSON-Dateien (Messungen) sind kein Paket
FORMAT = "trainingsapp-uebungspaket"
#: Höchste Formatversion, die diese App liest — 2 seit es Kurse gibt (``kurse``), 3 mit
#: Plänen, 4 mit Dateien (ZIP, U3), 5 mit Ergänzungen (U5), 6 mit Kursplan und Bausteinen
#: (``kurse[].kursplan``, ``plan_*``-Blöcke), 7 mit Fragen, die Antworten zum Antippen haben
#: (``ablauf.fragen[].art``: Ja/Nein, Auswahl — Ben, 17.11.2026), 8 „Übung machen“, 9
#: Bewegungssensor und Ziel neben dem Test, 10 ``steigern`` am Baustein „Einstellen“ (Ben,
#: 29.11.2026, P234). Geschrieben wird immer die kleinste, die der Inhalt braucht
#: (`noetige_version`): eine Datei ohne Kurse weiter als Version 1
FORMAT_VERSION = 10

#: Namensraum der UUIDv5-IDs — derselbe wie für den Seed vor den Paketen.
#: Einmal gewählt, nie ändern, sonst bekäme jede Übung eine neue ID.
NAMENSRAUM = uuid.UUID("6f1c2b3a-7d4e-4a5b-9c8d-1e2f3a4b5c6d")

#: Das Paket der mitgelieferten Übungen, „Standard“ — die ID stammt aus seinem
#: früheren Namen (= ``paket_id("Grundausstattung")``)
GRUNDAUSSTATTUNG = "2c1194ea-67ba-536d-aa7d-bf74bc3c73d4"

#: Eingabe ohne ``spec`` und ``result_spec`` im Paket: keine Felder, die Übung wird nur abgehakt
#: (Ben, 17.12.2026: „Die meisten user brauchen keine Sätze“ — bis dahin galt `saetze_wdh`,
#: 3 × 15). Was ein Plan, ein Kursziel oder das Zählen braucht, bringen sie beim Üben selbst mit
#: (`core.standards.mit_feldern`); feste Parameter setzt das Paket von Hand (`spec = "…"`).
OHNE_SPEC = ResultSpec(layout=Layout.SINGLE)

#: Kein Paket heißt so — eigene Übungen gehören zu keinem Paket (Ben, 14.10.2026)
_EIGENE = {"eigene", "eigene übungen"}


#: Größer ist kein Übungspaket mehr (33 Übungen = 30 kB; 5 MB lassen Platz für Texte)
MAX_PAKET_BYTES = 5_000_000


class PaketFehler(ValueError):
    """Die Datei ist kein lesbares Übungspaket — der Text sagt, warum."""


@dataclass(slots=True, frozen=True)
class Voraussetzung:
    """Ein Paket, auf dessen Übungen dieses verweist (V3, `docs/plan_paketverweise.md`, Ben
    17.11.2026: „Paket sollte in den Referenzen erwähnt sein … wenn eine Übung fehlt, wird diese
    nachgeladen“) — ``paket.braucht`` im Kopf: ID, Name zum Anzeigen, die kleinste Version, die
    die Verweise brauchen, und die Paketdatei, aus der die App es laden kann (leer = unbekannt).
    Das Werkzeug schreibt es beim Bauen (`paket_werkzeug.voraussetzungen`); keine neue
    Formatversion — eine ältere App übergeht das Feld."""

    id: str
    name: str
    version: int | None = None
    quelle: str = ""

    def als_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"id": self.id, "name": self.name}
        if self.version is not None:
            d["version"] = self.version
        if self.quelle:
            d["quelle"] = self.quelle
        return d


def voraussetzungen_lesen(roh: Any) -> list[Voraussetzung]:
    """``paket.braucht`` — Unbrauchbares fällt weg, eine Quelle nur als https.

    >>> [v.name for v in voraussetzungen_lesen([{"id": "a", "name": "A", "version": 3},
    ...     {"name": "ohne ID"}, "x", {"id": "b", "name": "B", "quelle": "http://x"}])]
    ['A', 'B']
    >>> voraussetzungen_lesen([{"id": "b", "name": "B", "quelle": "http://x"}])[0].quelle
    ''
    """
    out: list[Voraussetzung] = []
    for e in roh if isinstance(roh, list) else []:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not e["id"].strip():
            continue
        version = version_zahl(e.get("version")) if e.get("version") is not None else None
        quelle = str(e.get("quelle") or "")
        out.append(
            Voraussetzung(
                id=e["id"].strip(),
                name=" ".join(str(e.get("name") or e["id"]).split())[:80],
                version=version,
                quelle=quelle if quelle.startswith("https://") else "",
            )
        )
    return out


@dataclass(slots=True)
class Paket:
    """Kopf einer Paketdatei bzw. ein installiertes Paket (Tabelle ``package``)."""

    id: str
    name: str
    beschreibung: str = ""
    #: Setzt, wer das Paket schreibt (optional). Ein Export übernimmt die installierte.
    version: int | None = None
    #: Was in dieser Version neu ist — ein kurzer Text für die Seite „Updates“ (optional)
    neuigkeiten: str = ""
    installiert: datetime | None = None
    aktualisiert: datetime | None = None
    #: Im Paketmanager entfernt (Migration 015) — die Übungen liegen im Papierkorb
    entfernt: datetime | None = None
    #: Deaktiviert (Migration 017): nichts davon sichtbar, alles bleibt gespeichert
    deaktiviert: datetime | None = None
    #: ``"auto"`` (Updates aus der Quelle beim Start einspielen) oder ``"manuell"``
    update_modus: str = "auto"
    #: Woher das Paket zuletzt kam (Adresse der Quelle, ihr Index; Migration 026) —
    #: ``None`` = Datei/Seed. Nur diese Quelle darf es aktualisieren (`paketquelle.quelle_passt`)
    quelle: str | None = None
    #: Was die Quelle ist (Migration 033): ``"index"`` (ihr Index) oder ``"datei"`` (ein
    #: direkter Link auf die Paketdatei, beim Start auf eine neuere Version geprüft)
    quelle_art: str = "index"
    #: Was die Paketquelle zuletzt meldete (Migration 017): Version, Datei, Prüfsumme,
    #: Neuigkeiten — ``verfuegbar`` ``None`` = nichts Neueres bekannt
    verfuegbar: int | None = None
    verfuegbar_url: str | None = None
    verfuegbar_sha256: str | None = None
    verfuegbar_neuigkeiten: str = ""
    #: Wann zuletzt eine Quelle gefragt wurde
    geprueft: datetime | None = None
    #: Für wen ein privates Paket ist (U7) — aus dem Paketkopf, nur zum Anzeigen
    fuer: str = ""
    #: Der Code eines privaten Pakets (U7, Migration 050) — ``None`` = öffentlich
    zugangscode: str | None = None
    #: Pakete, auf deren Übungen dieses verweist (V3) — aus der Datei; am installierten Paket
    #: gemerkt (``package.requires_json``, Migration 070, V4)
    braucht: list[Voraussetzung] = field(default_factory=list)

    @property
    def privat(self) -> bool:
        return self.zugangscode is not None

    @property
    def aktiv(self) -> bool:
        """Installiert, nicht entfernt, nicht deaktiviert."""
        return self.entfernt is None and self.deaktiviert is None


@dataclass(slots=True)
class PaketPlan:
    """Ein Plan im Paket (Formatversion 3, Ben 28.10.2026: „Pläne ohne Kurse müssen mit
    importierbar sein“) — dieselbe Vorlage wie in einem Kurskapitel, dazu Beschreibung,
    Timer und die Ablauf-Schalter. Der Import legt ihn je Profil an
    (`plan_id`), `docs/plan_import_links_plaene.md` §3."""

    key: str
    vorlage: PlanVorlage
    beschreibung: str = ""
    timer: dict[str, Any] | None = None
    weiter_automatisch: bool = False
    pause_ohne_timer: bool = True
    #: Medien des Plans selbst (Ben, 17.11.2026, `docs/plan_medien_reiter.md` §4) — wie die
    #: eines Kapitels; ältere Apps übergehen das Feld (keine neue Formatversion)
    medien: list[Media] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Wie im Paket.

        >>> p = PaketPlan("k", PlanVorlage("Knie"), medien=[Media(uri="https://x.org/v")])
        >>> PaketPlan.from_dict(p.to_dict()).medien[0].uri
        'https://x.org/v'
        """
        d: dict[str, Any] = {"key": self.key, **self.vorlage.to_dict()}
        if self.beschreibung:
            d["beschreibung"] = self.beschreibung
        if self.medien:
            d["medien"] = medien_to_list(self.medien)
        if self.timer:
            d["timer"] = dict(self.timer)
        if self.weiter_automatisch:
            d["weiter_automatisch"] = True
        if not self.pause_ohne_timer:
            d["pause_ohne_timer"] = False
        return d

    @classmethod
    def from_dict(cls, roh: Mapping[str, Any]) -> PaketPlan:
        """Liest, was `to_dict` schreibt; ``key`` fehlt → aus dem Namen.

        >>> p = PaketPlan.from_dict({"name": "Atmung", "uebungen": [{"uebung": "a"}]})
        >>> p.key, p.vorlage.items[0].exercise_id, p.pause_ohne_timer
        ('atmung', 'a', True)
        """
        vorlage = PlanVorlage.from_dict(roh)
        key = plan_schluessel(str(roh.get("key") or "").strip() or vorlage.name.strip().casefold())
        timer = roh.get("timer")
        return cls(
            key=key,
            vorlage=vorlage,
            beschreibung=str(roh.get("beschreibung") or "").strip(),
            timer=dict(timer) if isinstance(timer, Mapping) and timer else None,
            weiter_automatisch=bool(roh.get("weiter_automatisch", False)),
            pause_ohne_timer=bool(roh.get("pause_ohne_timer", True)),
            # Eine Begleitung gibt es am Plan nicht (es läuft keine Übung daneben)
            medien=[replace(m, rolle="") for m in medien_from_list(roh.get("medien"))],
        )


_KEY_ERLAUBT = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def plan_schluessel(text: str) -> str:
    """Ein gültiger Schlüssel für einen Paketplan (K34).

    Was schon einer ist (Buchstaben, Ziffern, ``-``, ``_``, höchstens 64), bleibt Zeichen für
    Zeichen — die IDs der Pläne hängen daran; alles andere wird gefaltet, damit die Datei
    lesbar bleibt (ein Planname mit Leerzeichen, Umlaut oder Klammer ließ sich vorher
    exportieren, aber nicht mehr einlesen).

    >>> plan_schluessel("morgens"), plan_schluessel("a_B-1")
    ('morgens', 'a_B-1')
    >>> plan_schluessel("rücken stark"), plan_schluessel("Plan (neu)")
    ('ruecken-stark', 'plan-neu')
    >>> plan_schluessel("knie-reha woche 1")
    'knie-reha-woche-1'
    >>> plan_schluessel("（）").startswith("plan-"), len(plan_schluessel("x y" * 100))
    (True, 64)
    """
    roh = text.strip()
    if _KEY_ERLAUBT.fullmatch(roh):
        return roh
    gefaltet = re.sub(r"[^a-z0-9_]+", "-", roh.casefold().translate(_UMLAUTE))
    gefaltet = gefaltet.strip("-")[:64].strip("-")
    return gefaltet or "plan-" + hashlib.sha1(roh.encode("utf-8")).hexdigest()[:12]


def paketplaene_aus(plaene: Iterable[Plan]) -> list[PaketPlan]:
    """Pläne der App als Paketpläne für den Export, **jeder mit eigenem Schlüssel** — zwei
    Namen, die auf denselben Schlüssel fallen („Plan (neu)“, „Plan neu“), wären beim Einlesen
    „doppelt im Paket“.

    >>> [p.key for p in paketplaene_aus([Plan(name="Plan (neu)"), Plan(name="Plan neu")])]
    ['plan-neu', 'plan-neu-2']
    """
    fertig: list[PaketPlan] = []
    vergeben: set[str] = set()
    for plan in plaene:
        pp = paketplan_aus(plan)
        key, nr = pp.key, 1
        while key in vergeben:
            nr += 1
            key = f"{pp.key[: 64 - len(str(nr)) - 1]}-{nr}"
        pp.key = key
        vergeben.add(key)
        fertig.append(pp)
    return fertig


def plan_id(paket: str, key: str, subject_id: str) -> str:
    """Die ID eines Paketplans in **diesem** Profil — zwei Profile dürfen denselben haben.

    >>> plan_id("p1", "atmung", "s1") != plan_id("p1", "atmung", "s2")
    True
    """
    return str(uuid.uuid5(NAMENSRAUM, f"{paket}/plan:{key}/{subject_id}"))


def plan_stand(p: PaketPlan) -> dict[str, Any]:
    """Der Paketstand eines Plans — womit der Import Geändertes erkennt (wie `kurs_stand`)."""
    return json.loads(json.dumps(p.to_dict(), ensure_ascii=False, sort_keys=True))


#: Felder eines Paketplans, die je Feld abgeglichen werden (U2); die Planübungen gehen je Eintrag
PLANFELDER: tuple[str, ...] = (
    "name",
    "wochentage",
    "beschreibung",
    "timer",
    "weiter_automatisch",
    "pause_ohne_timer",
    "ablauf",
    # die Medien des Plans selbst (Migration 069) — als Ganzes: Hat die Person die Liste
    # geändert, bleibt ihre
    "medien",
)


def planuebungen_mit_schluessel(eintraege: Any) -> list[tuple[str, dict[str, Any]]]:
    """Die Planübungen eines Paketplans mit Schlüssel — die Übung und ihr wievieltes Mal im
    Plan („id#2“): so findet ein Update dieselbe Planübung wieder.

    >>> [k for k, _ in planuebungen_mit_schluessel([{"uebung": "a"}, {"uebung": "a"}])]
    ['a#1', 'a#2']
    """
    gesehen: dict[str, int] = {}
    out: list[tuple[str, dict[str, Any]]] = []
    for e in eintraege if isinstance(eintraege, list) else []:
        if not isinstance(e, Mapping):
            continue
        uebung = str(e.get("uebung") or "")
        n = gesehen.get(uebung, 0) + 1
        gesehen[uebung] = n
        out.append((f"{uebung}#{n}", dict(e)))
    return out


def _verweise(eintraege: Iterable[Mapping[str, Any]]) -> bool:
    """Zeigt eine Planübung auf eine Stelle („#2“ — Zweig einer Bedingung)?"""
    for e in eintraege:
        b = e.get("bedingung")
        if isinstance(b, Mapping) and (b.get("dann") or b.get("sonst")):
            return True
    return False


def plan_abgleichen(
    basis: Mapping[str, Any], nutzer: Mapping[str, Any], soll: Mapping[str, Any]
) -> dict[str, Any]:
    """Ein Paketplan je Feld und **je Planübung** (U2, Ben 9.11.2026, `docs/plan_paketinhalte.md`
    §9) — Stände wie `plan_stand`. Was die Person nicht angefasst hat, bekommt das Update; neue
    Planübungen kommen dazu; was sie geändert oder herausgenommen hat, bleibt so. Mit leerem
    ``basis`` kommt zurück, was fehlt („Plan neu laden“ → „Fehlendes zurückholen“).

    >>> alt = {"name": "Knie", "uebungen": [{"uebung": "a"}, {"uebung": "b"}]}
    >>> mein = {"name": "Mein Knie", "uebungen": [{"uebung": "a", "ziel": {"reps": 12}}]}
    >>> neu = {"name": "Knie 2", "uebungen": [{"uebung": "a"}, {"uebung": "b"}, {"uebung": "c"}]}
    >>> g = plan_abgleichen(alt, mein, neu)
    >>> g["name"], [e["uebung"] for e in g["uebungen"]], g["uebungen"][0]["ziel"]
    ('Mein Knie', ['a', 'c'], {'reps': 12})
    >>> [e["uebung"] for e in plan_abgleichen({}, mein, neu)["uebungen"]]
    ['a', 'b', 'c']

    Zeigt der Plan Stellen an (gezeichneter Ablauf, Zweige) und verschieben sich die
    Planübungen, bleibt die eigene Fassung ganz — sonst zeigten die Wege auf andere Übungen.
    """
    ergebnis: dict[str, Any] = dict(soll)
    for feld in PLANFELDER:
        b, n, s = basis.get(feld), nutzer.get(feld), soll.get(feld)
        wert = n if n != b else s
        if wert is None:
            ergebnis.pop(feld, None)
        else:
            ergebnis[feld] = wert
    teile, _ = liste_abgleichen(
        planuebungen_mit_schluessel(basis.get("uebungen")),
        planuebungen_mit_schluessel(nutzer.get("uebungen")),
        planuebungen_mit_schluessel(soll.get("uebungen")),
        lambda a, b: a == b,
    )
    uebungen = [e for _, e in teile]
    ergebnis["uebungen"] = uebungen
    stellen = bool(ergebnis.get("ablauf")) or _verweise(uebungen)
    if stellen and uebungen not in (nutzer.get("uebungen"), soll.get("uebungen")):
        return dict(nutzer)
    return ergebnis


def paketplan_aus(plan: Plan, key: str | None = None) -> PaketPlan:
    """Ein Plan der App als Paketplan (Export; `paket_werkzeug uebernehmen`): Ziel, Felder,
    Sensor-Karte und Takt nur, wo der Plan eigene hat (sonst folgt die Planübung der Übung,
    P79)."""
    geordnet = sorted(plan.items, key=lambda i: i.order)
    vorlage = PlanVorlage(
        name=plan.name,
        wochentage=list(plan.wochentage),
        items=verweise_als_position(
            [VorlageItem.aus_planitem(i) for i in geordnet], [i.id for i in geordnet]
        ),
        # G4: der gezeichnete Ablauf mit Positionen statt IDs
        anpassung=dict(plan.anpassung) if plan.anpassung else None,
        ablauf=ab.als_position(plan.ablauf, [i.id for i in geordnet]) or None
        if not plan.ablauf.leer
        else None,
    )
    return PaketPlan(
        key=key or plan.package_key or plan_schluessel(plan.name.strip().casefold()),
        vorlage=vorlage,
        beschreibung=plan.description,
        timer=ohne_verweise(dict(plan.timer)) if plan.timer else None,
        weiter_automatisch=plan.weiter_automatisch,
        pause_ohne_timer=plan.pause_ohne_timer,
        medien=[m for m in plan.media if m.uri and m.source != MediaSource.LOCAL],
    )


@dataclass(slots=True)
class Paketinhalt:
    """Eine gelesene Paketdatei.

    Jede Übung trägt ``package_id`` = Paket.
    """

    paket: Paket
    uebungen: list[Exercise] = field(default_factory=list)
    #: Kurse des Pakets (Formatversion 2) — jeder trägt ``package_id`` = Paket
    kurse: list[Kurs] = field(default_factory=list)
    #: Pläne des Pakets (Formatversion 3)
    plaene: list[PaketPlan] = field(default_factory=list)
    #: Dateien der Paketdatei (ZIP, Formatversion 4, U3): Name ``medien/<sha256>.<endung>`` →
    #: Datei — leer bei JSON und TOML (`core/paketdatei.py`)
    medien: dict[str, Paketmedium] = field(default_factory=dict)
    #: Ergänzungen zu Übungen anderer Pakete (Formatversion 5, U5, `core/ergaenzungen.py`)
    ergaenzungen: list[Ergaenzung] = field(default_factory=list)
    #: Der Code, mit dem die Datei entschlüsselt wurde (privates Paket, U7) — die App merkt
    #: ihn sich beim Import
    code: str | None = None
    #: Dateien, aus denen dieser Inhalt liest und die nur dafür angelegt wurden — der Klartext
    #: eines privaten Pakets, ein aus dem Netz geladenes großes Paket (`core/paketdatei.py`,
    #: `core/paketquelle.py`). Wer den Inhalt nicht mehr braucht, ruft `raeumen`.
    arbeitsdateien: list[Path] = field(default_factory=list)

    def raeumen(self) -> None:
        """Die Arbeitsdateien löschen — nach dem Import, nach „Abbrechen“, nach einem Fehler.
        Danach lassen sich die Dateien des Pakets (``medien``) nicht mehr lesen."""
        dateien, self.arbeitsdateien = self.arbeitsdateien, []
        for datei in dateien:
            with contextlib.suppress(OSError):
                datei.unlink(missing_ok=True)

    def medien_namen(self) -> set[str]:
        """Die Paketdateien, die Übungen, Pläne, Kurse und Ergänzungen nennen (U3, U5)."""
        return paketmedien_in(self.uebungen, self.kurse, self.plaene, self.ergaenzungen)


def paket_id(name: str) -> str:
    """Die ID eines Pakets, das nur einen Namen hat — gleicher Name, gleiches Paket.

    Groß/klein und Leerzeichen zählen nicht:

    >>> paket_id("Grundausstattung") == GRUNDAUSSTATTUNG
    True
    >>> paket_id(" qigong ") == paket_id("Qigong")
    True
    """
    return str(uuid.uuid5(NAMENSRAUM, "paket:" + " ".join(name.split()).casefold()))


def uebung_id(paket: str, key: str) -> str:
    """Die ID einer Übung, die im Paket nur einen Schlüssel hat.

    >>> uebung_id("p1", "baum") == uebung_id("p1", "baum")
    True
    >>> uebung_id("p1", "baum") != uebung_id("p2", "baum")
    True
    >>> uebung_id(GRUNDAUSSTATTUNG, "wadenheben") == str(uuid.uuid5(NAMENSRAUM, "wadenheben"))
    True
    """
    if paket == GRUNDAUSSTATTUNG:  # die IDs von vor den Paketen
        return str(uuid.uuid5(NAMENSRAUM, key))
    return str(uuid.uuid5(NAMENSRAUM, f"{paket}/{key}"))


def kurs_id(paket: str, key: str) -> str:
    """Die ID eines Kurses, der im Paket nur einen Schlüssel hat.

    >>> kurs_id("p1", "hrv") != uebung_id("p1", "hrv")
    True
    """
    return str(uuid.uuid5(NAMENSRAUM, f"{paket}/kurs:{key}"))


def kapitel_id(kurs: str, key: str) -> str:
    """Die ID eines Kapitels aus Kurs-ID und Schlüssel (oder Nummer) — der
    Fortschritt hängt daran, darum muss sie auf jedem Gerät gleich sein."""
    return str(uuid.uuid5(NAMENSRAUM, f"{kurs}/kapitel:{key}"))


def name_pruefen(name: str) -> str | None:
    """Fehlertext, wenn ``name`` kein Paketname sein kann — sonst ``None``.

    >>> name_pruefen("Qigong") is None
    True
    >>> name_pruefen("  ")
    'Ein Paket braucht einen Namen.'
    >>> name_pruefen("eigene übungen") is not None
    True
    """
    name = " ".join(name.split())
    if not name:
        return "Ein Paket braucht einen Namen."
    if name.casefold() in _EIGENE:
        return "„Eigene“ ist kein Paketname — eigene Übungen gehören zu keinem Paket."
    return None


# ---------------------------------------------------------------------------
# Lesen
# ---------------------------------------------------------------------------


def paket_lesen(
    daten: bytes | str | dict[str, Any],
    name_vorgabe: str = "",
    pakete: Mapping[str, str] | None = None,
) -> Paketinhalt:
    """Liest eine Paketdatei; wirft `PaketFehler` mit einem Satz für Menschen.

    ``name_vorgabe`` (etwa der Dateiname) gilt, wenn die Datei keinen Paketkopf hat.
    ``pakete`` (Name klein → ID, `paket_namen`): die Pakete, die ein Verweis mit ``paket``
    nennen darf — ohne Eintrag folgt die ID aus dem Namen (`ergaenzung_ziel`).

    >>> inhalt = paket_lesen('{"paket": {"name": "Test"}, "exercises": [{"name": "Baum"}]}')
    >>> inhalt.paket.name, [u.name for u in inhalt.uebungen]
    ('Test', ['Baum'])
    >>> inhalt.uebungen[0].package_id == inhalt.paket.id == paket_id("Test")
    True
    >>> try:
    ...     paket_lesen('{"exercises": []}')
    ... except PaketFehler as fehler:
    ...     print(fehler)
    Das Paket enthält keine Übungen.
    """
    if isinstance(daten, dict):
        roh: Any = daten
    else:
        if len(daten) > MAX_PAKET_BYTES:
            raise PaketFehler(
                f"Die Datei ist zu groß für ein Übungspaket ({len(daten) / 1e6:.0f} MB)."
            )
        try:
            roh = json.loads(daten)
        except (ValueError, RecursionError):  # auch UnicodeDecodeError, tief verschachtelt
            raise PaketFehler("Das ist keine Paketdatei (kein JSON).") from None
    if not isinstance(roh, dict) or roh.get("format", FORMAT) != FORMAT:
        raise PaketFehler("Das ist keine Paketdatei.")
    version = roh.get("version", 1)
    if not _ganzzahl(version):
        raise PaketFehler("Das ist keine Paketdatei (Formatversion unlesbar).")
    if version > FORMAT_VERSION:
        raise PaketFehler("Das Paket ist neuer als diese App — bitte die App aktualisieren.")
    eintraege = roh.get("exercises", [])
    if not isinstance(eintraege, list):
        raise PaketFehler("Das ist keine Paketdatei (keine Übungsliste).")
    kurs_eintraege = roh.get("kurse", [])
    if not isinstance(kurs_eintraege, list):
        raise PaketFehler("Das ist keine Paketdatei (Kursliste unlesbar).")
    plan_eintraege = roh.get("plaene", [])
    if not isinstance(plan_eintraege, list):
        raise PaketFehler("Das ist keine Paketdatei (Planliste unlesbar).")
    ergaenzungs_eintraege = roh.get("ergaenzungen", [])
    if not isinstance(ergaenzungs_eintraege, list):
        raise PaketFehler("Das ist keine Paketdatei (Ergänzungen unlesbar).")
    if not eintraege and not kurs_eintraege and not plan_eintraege and not ergaenzungs_eintraege:
        raise PaketFehler("Das Paket enthält keine Übungen.")
    # V1: Verweise auf Übungen anderer Pakete (`uebung` + `paket`) werden hier zu IDs
    kurs_eintraege = verweise_aufloesen(kurs_eintraege, pakete)
    plan_eintraege = verweise_aufloesen(plan_eintraege, pakete)

    kopf = roh.get("paket", {})
    if not isinstance(kopf, dict):
        raise PaketFehler("Der Paketkopf ist unlesbar.")
    name = " ".join(str(kopf.get("name") or name_vorgabe).split())
    if (fehler := name_pruefen(name)) is not None:
        raise PaketFehler(fehler)
    # „X.Y.Z“ oder die ganze Zahl wie bisher — gespeichert als Zahl (`core/paketversion.py`)
    pversion_roh = kopf.get("version")
    pversion = version_zahl(pversion_roh) if pversion_roh is not None else None
    if pversion_roh is not None and pversion is None:
        raise PaketFehler(
            "Die Paketversion muss eine ganze Zahl oder „X.Y.Z“ sein (Y und Z unter 100)."
        )
    try:
        pid = _id_lesen(kopf.get("id"), "des Pakets")
    except ValueError as grund:
        raise PaketFehler(f"Der Paketkopf ist unlesbar: {grund}.") from None
    paket = Paket(
        id=pid or paket_id(name),
        name=name,
        beschreibung=str(kopf.get("beschreibung") or "").strip(),
        version=pversion,
        neuigkeiten=str(kopf.get("neuigkeiten") or "").strip(),
        fuer=" ".join(str(kopf.get("fuer") or "").split())[:80],
        braucht=voraussetzungen_lesen(kopf.get("braucht")),
    )

    uebungen: list[Exercise] = []
    ids: set[str] = set()
    schluessel: dict[str, str] = {}  # Schlüssel → ID, für die Kurse
    probleme: list[str] = []
    for nr, eintrag in enumerate(eintraege, start=1):
        try:
            uebung, key = _uebung_lesen(eintrag, paket.id)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as grund:
            titel = eintrag.get("name") if isinstance(eintrag, dict) else None
            probleme.append(f"Übung {nr}{f' („{titel}“)' if titel else ''}: {grund}")
            continue
        if uebung.id in ids:
            probleme.append(f"Übung {nr} („{uebung.name}“) steht doppelt im Paket.")
            continue
        ids.add(uebung.id)
        if key:
            schluessel[key] = uebung.id
        uebungen.append(uebung)
    if probleme:
        rest = len(probleme) - 3
        raise PaketFehler("\n".join(probleme[:3]) + (f"\n… und {rest} weitere" if rest > 0 else ""))
    kurse: list[Kurs] = []
    kurs_ids: set[str] = set()
    for nr, eintrag in enumerate(kurs_eintraege, start=1):
        try:
            kurs = _kurs_lesen(eintrag, paket.id, schluessel)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as grund:
            titel = eintrag.get("name") if isinstance(eintrag, dict) else None
            probleme.append(f"Kurs {nr}{f' („{titel}“)' if titel else ''}: {grund}")
            continue
        if kurs.id in kurs_ids:
            probleme.append(f"Kurs {nr} („{kurs.name}“) steht doppelt im Paket.")
            continue
        kurs_ids.add(kurs.id)
        kurse.append(kurs)
    if probleme:
        rest = len(probleme) - 3
        raise PaketFehler("\n".join(probleme[:3]) + (f"\n… und {rest} weitere" if rest > 0 else ""))
    plaene: list[PaketPlan] = []
    plan_keys: set[str] = set()
    for nr, eintrag in enumerate(plan_eintraege, start=1):
        try:
            plan = _plan_lesen(eintrag, schluessel)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as grund:
            titel = eintrag.get("name") if isinstance(eintrag, dict) else None
            probleme.append(f"Plan {nr}{f' („{titel}“)' if titel else ''}: {grund}")
            continue
        if plan.key in plan_keys:
            probleme.append(f"Plan {nr} („{plan.vorlage.name}“) steht doppelt im Paket.")
            continue
        plan_keys.add(plan.key)
        plaene.append(plan)
    ergaenzungen: list[Ergaenzung] = []
    for nr, eintrag in enumerate(ergaenzungs_eintraege, start=1):
        try:
            erg = ergaenzung_lesen(eintrag, paket.id, pakete)
        except (KeyError, TypeError, ValueError, AttributeError) as grund:
            probleme.append(f"Ergänzung {nr}: {grund}")
            continue
        if erg.uebung_id in ids:
            continue  # eine Übung dieses Pakets ergänzt man nicht — man schreibt sie
        if any(e.uebung_id == erg.uebung_id for e in ergaenzungen):
            probleme.append(f"Ergänzung {nr}: dieselbe Übung steht doppelt.")
            continue
        if erg.daten:
            ergaenzungen.append(erg)
    if probleme:
        rest = len(probleme) - 3
        raise PaketFehler("\n".join(probleme[:3]) + (f"\n… und {rest} weitere" if rest > 0 else ""))
    return Paketinhalt(paket, uebungen, kurse, plaene, ergaenzungen=ergaenzungen)


_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def _name_klein(name: str) -> str:
    return " ".join(name.split()).casefold()


def paket_namen(koepfe: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Name (klein) → ID aus Paketköpfen (``[paket]``) — damit ``paket = "Qigong Basis"`` die
    ID findet, die im Kopf steht, und nicht die aus dem Namen gerechnete.

    >>> paket_namen([{"name": "Qigong  Basis", "id": "d9f9b050-7d51-409d-8df7-efffb04543ef"},
    ...              {"name": "Ohne ID"}, "kaputt"])["qigong basis"]
    'd9f9b050-7d51-409d-8df7-efffb04543ef'
    """
    namen: dict[str, str] = {}
    for kopf in koepfe:
        if not isinstance(kopf, Mapping):
            continue
        name = _name_klein(str(kopf.get("name") or ""))
        if not name:
            continue
        roh_id = str(kopf.get("id") or "").strip()
        namen[name] = roh_id.lower() if _UUID.fullmatch(roh_id) else roh_id or paket_id(name)
    return namen


def ergaenzung_ziel(uebung: str, paket: str = "", pakete: Mapping[str, str] | None = None) -> str:
    """Die ID der ergänzten Übung: eine ID, oder ein Schlüssel im Paket ``paket`` (Name oder
    ID; ohne Angabe „Standard“). Steht der Name in ``pakete`` (`paket_namen`), gilt die ID
    von dort — ein Paket mit eigener ``id`` im Kopf hat eine andere als die aus dem Namen.

    >>> ergaenzung_ziel("kniebeuge") == uebung_id(GRUNDAUSSTATTUNG, "kniebeuge")
    True
    >>> ergaenzung_ziel("baum", "Qigong") == uebung_id(paket_id("Qigong"), "baum")
    True
    >>> ergaenzung_ziel("baum", "qigong", {"qigong": "p9"}) == uebung_id("p9", "baum")
    True
    """
    uebung = uebung.strip()
    if _UUID.fullmatch(uebung):
        return uebung.lower()
    return uebung_id(paket_ziel(paket, pakete), uebung)


def paket_ziel(paket: str, pakete: Mapping[str, str] | None = None) -> str:
    """Die ID des Pakets, das ein Verweis nennt (Name oder ID; leer, „Standard“ oder
    „Grundausstattung“ = das Grundpaket; ein Name aus ``pakete`` mit der ID von dort).

    >>> paket_ziel("") == paket_ziel("standard") == GRUNDAUSSTATTUNG, paket_ziel("Q", {"q": "p"})
    (True, 'p')
    """
    paket = paket.strip()
    if not paket or paket.casefold() in ("standard", "grundausstattung"):
        return GRUNDAUSSTATTUNG
    if _UUID.fullmatch(paket):
        return paket.lower()
    if pakete and _name_klein(paket) in pakete:
        return pakete[_name_klein(paket)]
    return paket_id(paket)


#: Felder eines Bausteins, die eine Marke ``<block>:<übung>`` tragen (`core.kursbloecke`)
MARKENFELDER: Final = ("hinter", "an", "von", "zu")


def verweise_aufloesen(roh: Any, pakete: Mapping[str, str] | None = None) -> Any:
    """Verweise auf Übungen **anderer** Pakete (V1, `docs/plan_paketverweise.md`, Ben
    17.11.2026) als IDs: ``uebung = "kniebeuge", paket = "Standard"`` in Plänen, Kapitelplänen,
    Kursplan, Bedingungen und Blöcken; in einer Marke ``<block>:<Paket>/<schlüssel>``
    (``"dazu:Standard/kniebeuge"``). Aufgelöst wie bei Ergänzungen (`ergaenzung_ziel`); die
    gebaute JSON trägt die ID wie bisher — keine neue Formatversion. Alles andere bleibt.

    >>> r = verweise_aufloesen([{"uebungen": [{"uebung": "kniebeuge", "paket": "Standard"},
    ...                                       {"uebung": "baum"}]}])
    >>> r[0]["uebungen"][0] == {"uebung": uebung_id(GRUNDAUSSTATTUNG, "kniebeuge")}
    True
    >>> r[0]["uebungen"][1]
    {'uebung': 'baum'}
    >>> b = verweise_aufloesen({"an": "dazu:Standard/kniebeuge", "von": "g:1", "zu": "dazu:a"})
    >>> b["an"] == "dazu:" + uebung_id(GRUNDAUSSTATTUNG, "kniebeuge"), b["von"], b["zu"]
    (True, 'g:1', 'dazu:a')
    """
    if isinstance(roh, list):
        return [verweise_aufloesen(x, pakete) for x in roh]
    if not isinstance(roh, dict):
        return roh
    neu = {k: verweise_aufloesen(v, pakete) for k, v in roh.items()}
    paket, uebung = neu.get("paket"), neu.get("uebung")
    if isinstance(paket, str) and paket.strip() and isinstance(uebung, str) and uebung.strip():
        del neu["paket"]
        neu["uebung"] = ergaenzung_ziel(uebung, paket, pakete)
    for feld in MARKENFELDER:
        marke = neu.get(feld)
        if isinstance(marke, str) and ":" in marke:
            block, _, rest = marke.partition(":")
            vorn, schraeg, key = rest.rpartition("/")
            if schraeg and vorn.strip() and key.strip():
                neu[feld] = f"{block}:{ergaenzung_ziel(key, vorn, pakete)}"
    return neu


def ergaenzung_lesen(
    eintrag: Any, paket: str, pakete: Mapping[str, str] | None = None
) -> Ergaenzung:
    """Eine Ergänzung aus ``ergaenzungen[]`` (U5): ``uebung`` (ID oder Schlüssel, dazu wahlweise
    ``paket``) und die Felder aus `ERGAENZBAR` — Medien wie an Übungen geprüft (nur https,
    Paketdateien), der Rest wie im Paketstand.

    >>> e = ergaenzung_lesen({"uebung": "kniebeuge", "description": "## Reha\\nLangsam.",
    ...                      "media": [{"uri": "intent://x"}, {"uri": "https://v"}],
    ...                      "name": "geht nicht"}, "p1")
    >>> sorted(e.daten), [m["uri"] for m in e.daten["media"]]
    (['description', 'media'], ['https://v'])
    """
    if not isinstance(eintrag, dict):
        raise ValueError("kein Eintrag mit Feldern")
    ziel = str(eintrag.get("uebung") or "").strip()
    if not ziel:
        raise ValueError("„uebung“ fehlt")
    daten: dict[str, Any] = {}
    for feld in ERGAENZBAR:
        if feld not in eintrag or eintrag[feld] is None:
            continue
        wert = eintrag[feld]
        if feld == "description":
            if not isinstance(wert, str):
                raise ValueError("description ist kein Text")
            if wert.strip():
                daten[feld] = wert.strip()
        elif feld == "media":
            medien = [m for m in (_medium(d) for d in _liste(wert, "media")) if m is not None]
            if medien:
                daten[feld] = [
                    {
                        "kind": str(m.kind),
                        "source": str(m.source),
                        "uri": m.uri,
                        "title": m.title,
                        **({"license": m.license} if m.license else {}),
                        **m.zusatz(),
                    }
                    for m in medien
                ]
        elif feld == "result_spec":
            if not isinstance(wert, dict):
                raise ValueError("result_spec ist keine Tabelle")
            daten[feld] = ResultSpec.from_dict(wert).to_dict()
        elif feld == "timer":
            if not isinstance(wert, list):
                raise ValueError("timer ist keine Liste")
            # In derselben Form wie an der Übung (feste IDs, gerundete Zeiten) — die Rohform
            # stimmte nie mit der gespeicherten Übung überein und hielt den Timer für immer
            # als „von der Person geändert“ fest (K36)
            daten[feld] = _timer_lesen(wert, f"{paket}/ergaenzung/{ziel}")
        elif feld == "takt":
            if not isinstance(wert, dict):
                raise ValueError("takt ist keine Tabelle")
            takt = Takt.aus_dict(wert)
            if takt is not None and not takt.leer:
                daten[feld] = takt.als_dict()  # kanonisch, wie `stand` ihn schreibt (K36)
        else:  # default_target
            if not isinstance(wert, dict):
                raise ValueError(f"{feld} ist keine Tabelle")
            daten[feld] = json.loads(json.dumps(wert, ensure_ascii=False))
    return Ergaenzung(paket, ergaenzung_ziel(ziel, str(eintrag.get("paket") or ""), pakete), daten)


def _plan_lesen(eintrag: Any, schluessel: Mapping[str, str]) -> PaketPlan:
    """Ein Plan aus ``plaene[]`` — Übungsschlüssel des Pakets werden IDs."""
    if not isinstance(eintrag, dict):
        raise ValueError("kein Eintrag mit Feldern")
    if not " ".join(str(eintrag.get("name") or "").split()):
        raise ValueError("der Name fehlt")
    plan = PaketPlan.from_dict(eintrag)
    plan.vorlage = _vorlage_lesen(eintrag, schluessel)
    _werte_pruefen(plan.timer, "timer")
    return plan


def _kurs_lesen(eintrag: Any, paket: str, schluessel: Mapping[str, str]) -> Kurs:
    """Ein Kurs aus der Datei. ``schluessel`` löst Übungsschlüssel des Pakets in IDs auf."""
    if not isinstance(eintrag, dict):
        raise ValueError("kein Eintrag mit Feldern")
    name = " ".join(str(eintrag.get("name") or "").split())
    if not name:
        raise ValueError("der Name fehlt")
    key = str(eintrag.get("key") or "").strip()
    kid = _id_lesen(eintrag.get("id"), "des Kurses") or kurs_id(paket, key or name)
    freischaltung = str(eintrag.get("freischaltung") or RUECKFRAGE)
    if freischaltung not in FREISCHALTUNGEN:
        raise ValueError(f"unbekannte Freischaltung „{freischaltung}“")
    kapitel: list[Kapitel] = []
    ids: set[str] = set()
    for nr, roh in enumerate(_liste(eintrag.get("kapitel", []), "kapitel"), start=1):
        if not isinstance(roh, dict):
            raise ValueError(f"Kapitel {nr} ist kein Eintrag mit Feldern")
        titel = " ".join(str(roh.get("titel") or roh.get("title") or "").split())
        if not titel:
            raise ValueError(f"Kapitel {nr}: der Titel fehlt")
        kkey = str(roh.get("key") or "").strip() or str(nr)
        k = Kapitel(
            id=_id_lesen(roh.get("id"), f"von Kapitel {nr}") or kapitel_id(kid, kkey),
            kurs_id=kid,
            order=nr - 1,
            titel=titel,
            text=str(roh.get("text") or ""),
            media=medien_from_list(_liste(roh.get("media", []), "media")),
            plaene=[_vorlage_lesen(v, schluessel) for v in _liste(roh.get("plaene", []), "plaene")],
            bedingung=_bedingung_lesen(roh.get("bedingung", {}), schluessel),
            bloecke=_bloecke_lesen(_liste(roh.get("bloecke", []), "bloecke"), schluessel),
        )
        if k.id in ids:
            raise ValueError(f"Kapitel {nr} („{titel}“) steht doppelt")
        ids.add(k.id)
        kapitel.append(k)
    if not kapitel:
        raise ValueError("der Kurs hat kein Kapitel")
    return Kurs(
        id=kid,
        name=name,
        beschreibung=str(eintrag.get("beschreibung") or "").strip(),
        freischaltung=freischaltung,
        kapitel=kapitel,
        kursplan=_kursplan_lesen(eintrag.get("kursplan"), schluessel),
        kopie_von=_herkunft_lesen(eintrag.get("kopie_von")),
        package_id=paket,
    )


def _herkunft_lesen(roh: Any) -> dict[str, Any] | None:
    """``kurse[].kopie_von`` — die Herkunft einer Kurs-Kopie (Migration 067): Kurs-ID und die
    Abbildungen neu → alt als Texte; alles andere fällt weg.

    >>> _herkunft_lesen({"kurs": "k", "version": 3, "kapitel": {"n": "a", "x": 1}, "y": 2})
    {'kurs': 'k', 'paket': None, 'version': 3, 'kapitel': {'n': 'a'}, 'bloecke': {}}
    >>> _herkunft_lesen({"kapitel": {}}) is None
    True
    """
    if not isinstance(roh, dict) or not isinstance(roh.get("kurs"), str):
        return None

    def abbildung(x: Any) -> dict[str, str]:
        if not isinstance(x, dict):
            return {}
        return {str(k): v for k, v in x.items() if isinstance(v, str)}

    version = roh.get("version")
    return {
        "kurs": roh["kurs"],
        "paket": roh["paket"] if isinstance(roh.get("paket"), str) else None,
        "version": version if _ganzzahl(version) else None,
        "kapitel": abbildung(roh.get("kapitel")),
        "bloecke": abbildung(roh.get("bloecke")),
    }


def _kursplan_lesen(roh: Any, schluessel: Mapping[str, str]) -> Kursplan | None:
    """``kurse[].kursplan`` (`core.kurse.Kursplan`): Der Kurs baut einen Plan, der über die
    Kapitel wächst — ``None`` ohne das Feld. Die Übungen einer Vorlage darin kommen wie überall
    über ihren Paketschlüssel; eine Vorlage ohne Übung ist keine (der Plan beginnt dann leer)."""
    if roh is None:
        return None
    kursplan = Kursplan.aus_dict(_objekt(roh, "kursplan"))
    assert kursplan is not None  # ein Objekt ergibt immer einen Kursplan
    if kursplan.vorlage is not None:
        vorlage = kursplan.vorlage
        vorlage.items = [i for i in vorlage.items if not i.exercise_id.startswith("$")]
        for item in vorlage.items:
            item.exercise_id = schluessel.get(item.exercise_id, item.exercise_id)
            _werte_pruefen(item.target, "ziel")
        if not vorlage.items:
            kursplan.vorlage = None
    return kursplan


def _vorlage_lesen(roh: Any, schluessel: Mapping[str, str]) -> PlanVorlage:
    """Platzhalter (``$auswahl``, ``$test.…`` — Kurs stellt den Plan aus einer Auswahl
    zusammen, P90, noch nicht gebaut) werden überlesen, nicht abgelehnt: eine ältere App
    legt den Plan ohne sie an."""
    vorlage = PlanVorlage.from_dict(_objekt(roh, "plaene"))
    vorlage.items = [i for i in vorlage.items if not i.exercise_id.startswith("$")]
    if not vorlage.items:
        raise ValueError(f"Plan „{vorlage.name}“ hat keine Übung")
    for item in vorlage.items:
        item.exercise_id = schluessel.get(item.exercise_id, item.exercise_id)
        item.target = {
            k: v for k, v in item.target.items() if not (isinstance(v, str) and v.startswith("$"))
        }
        _werte_pruefen(item.target, "ziel")
    return vorlage


def _bloecke_lesen(roh: list[Any], schluessel: Mapping[str, str]) -> list[Block]:
    """Die Blöcke eines Kapitels (`core/kursbloecke.py`) — Medien darin wie alle Medien des
    Pakets: nur erlaubte Links und Paketdateien, nie eine Datei vom Ursprungsgerät.

    Marken der Bausteine, die eine gewählte Übung meinen (``<block>:<übung>``), nennen die
    Übung wie überall über ihren Paketschlüssel — hier wird er zur ID, mit der die Planübung
    im Kursplan steht (`core.kursplan`):

    >>> roh = [{"art": "plan_einstellen", "id": "e", "an": "dazu:kaefer", "ziel": {"reps": 9}},
    ...        {"art": "plan_weg", "id": "w", "von": "g:1", "zu": "dazu:kaefer"}]
    >>> [(b.an, b.von, b.zu) for b in _bloecke_lesen(roh, {"kaefer": "u1"})]
    [('dazu:u1', '', ''), ('', 'g:1', 'dazu:u1')]
    """
    ergebnis: list[Block] = []
    for block in bloecke_lesen(roh, schluessel):
        if block.art == MEDIUM:
            assert block.medium is not None
            geprueft = medien_from_list([block.medium.als_dict()])
            if not geprueft:
                continue
            block.medium = geprueft[0]
        if block.medien:  # die Medien am Lauf: dieselbe Prüfung (Links, keine lokalen Dateien)
            block.medien = medien_from_list([m.als_dict() for m in block.medien])
        _werte_pruefen(block.ziel, "ziel")  # Baustein am Kursplan (`core.kursbloecke`)
        if block.baustein:
            for feld in ("hinter", "an", "von", "zu"):
                setattr(block, feld, _marke_lesen(getattr(block, feld), schluessel))
        ergebnis.append(block)
    return ergebnis


def _marke_lesen(marke: str, schluessel: Mapping[str, str]) -> str:
    """Eine Marke ``<block>:<übung>`` mit der ID statt dem Paketschlüssel der Übung — alles
    andere (Block-ID, ``g:<n>``, ``ende``, eine ID) bleibt, wie es dasteht.

    >>> s = {"kaefer": "u1"}
    >>> [_marke_lesen(m, s) for m in ("dazu:kaefer", "dazu:u9", "dazu", "g:1", "ende", "")]
    ['dazu:u1', 'dazu:u9', 'dazu', 'g:1', 'ende', '']
    """
    block, trenner, uebung = marke.partition(":")
    if not trenner or marke.startswith(GRUNDLAGE) or uebung not in schluessel:
        return marke
    return f"{block}:{schluessel[uebung]}"


def _bedingung_lesen(roh: Any, schluessel: Mapping[str, str]) -> Bedingung:
    b = Bedingung.from_dict(_objekt(roh, "bedingung"))
    art = str(roh.get("art") or "gelesen") if isinstance(roh, dict) else "gelesen"
    if art not in BEDINGUNGEN:
        raise ValueError(f"unbekannte Bedingung „{art}“")
    if art != "gelesen" and not (math.isfinite(b.soll) and b.soll > 0):
        raise ValueError(f"Bedingung „{art}“ braucht ein Soll größer 0")
    if art == "summe" and not b.exercise_id:
        raise ValueError("Bedingung „summe“ braucht eine Übung")
    b.exercise_id = schluessel.get(b.exercise_id, b.exercise_id)
    return b


def _uebung_lesen(eintrag: Any, paket: str) -> tuple[Exercise, str]:
    """Eine Übung aus der Datei — samt Schlüssel (leer, wenn keiner da ist). Ohne ``spec`` und
    ``result_spec`` hat sie keine Felder (`OHNE_SPEC`).

    >>> u, _ = _uebung_lesen({"name": "Sit-ups"}, "Standard")
    >>> u.result_spec.fields
    []
    >>> u, _ = _uebung_lesen({"name": "Planke", "spec": "halten"}, "Standard")
    >>> [f.key for f in u.result_spec.fields]
    ['hold']
    """
    if not isinstance(eintrag, dict):
        raise ValueError("kein Eintrag mit Feldern")
    name = " ".join(str(eintrag.get("name") or "").split())
    if not name:
        raise ValueError("der Name fehlt")
    key = str(eintrag.get("key") or "").strip()
    if "result_spec" in eintrag:
        try:
            spec = ResultSpec.from_dict(_objekt(eintrag["result_spec"], "result_spec"))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as grund:
            raise ValueError("die Parameter (result_spec) sind unlesbar") from grund
    elif eintrag.get("spec"):
        kurz = str(eintrag["spec"])
        if kurz not in VORLAGEN:
            raise ValueError(f"unbekannte Eingabe „{kurz}“")
        spec = ResultSpec.from_dict(VORLAGEN[kurz][1].to_dict())  # Kopie, nicht die Vorlage
    else:
        spec = ResultSpec.from_dict(OHNE_SPEC.to_dict())  # nur abhaken
    _spec_zahlen_pruefen(spec)
    limit_spec = _objekt(eintrag.get("limit_spec", {}), "limit_spec")
    _werte_pruefen(limit_spec, "limit_spec")
    default_target = _objekt(eintrag.get("default_target", {}), "default_target")
    _werte_pruefen(default_target, "default_target")
    # „default_felder“ (Planparameter) wird überlesen: Was die Übung hat, bieten alle Pläne an
    # (Ben, 22.10.2026, P79 C2) — kein Paket nutzte es. „variante_von“ („Im Verlauf zusammen
    # mit“) ebenso: ausgebaut am 26.10.2026, Verläufe zusammenzuzählen ist nicht geplant.
    uid = _id_lesen(eintrag.get("id"), "der Übung") or uebung_id(paket, key or name)
    medien = [
        m for m in (_medium(d) for d in _liste(eintrag.get("media", []), "media")) if m is not None
    ]
    return (
        Exercise(
            id=uid,
            name=name,
            description=str(eintrag.get("description") or "").strip(),
            icon_key=str(eintrag["icon_key"]) if eintrag.get("icon_key") else None,
            is_builtin=paket == GRUNDAUSSTATTUNG,
            result_spec=spec,
            limit_spec=limit_spec,
            default_target=default_target,
            media=medien,
            typen=_texte(eintrag.get("typen", []), "typen"),
            regionen=_texte(eintrag.get("regionen", []), "regionen"),
            package_id=paket,
            timer=_timer_lesen(eintrag.get("timer", []), uid),
            uhr=eintrag.get("uhr") is not False,
            zaehlt_als=_zaehlt_als_lesen(eintrag.get("zaehlt_als")),
            # Tolerant wie `uhr` und `zaehlt_als`: Unbrauchbares gilt als Vorgabe, das Paket
            # bleibt lesbar (`core.zaehlen.SensorWahl.aus_dict`).
            beschleunigung=SensorWahl.aus_dict(eintrag.get("beschleunigung")),
            # Ebenso tolerant: ohne brauchbare Phase kein Takt (`core.takt.Takt.aus_dict`)
            takt=Takt.aus_dict(eintrag.get("takt")),
            # GPS je Übung: ohne brauchbare Rechenart bleibt GPS aus (`core.gps_wahl`)
            gps=GpsWahl.aus_dict(eintrag.get("gps")),
            # Die Vorgabe unter den Bewegungen (Ben, 30.11.2026, P236): Nummer ab 1 oder
            # ``false``; Unbrauchbares gilt als „wie die Reihenfolge“
            bewegung=vorgabe_aus_nummer(medien, eintrag.get("bewegung")),
        ),
        key,
    )


def _zaehlt_als_lesen(roh: Any) -> str:
    """„Zählt als“ der Übung — ein Zeitfeld (``hold``, ``duration``, auch ``hold_2``), sonst
    leer (die Vorgabe).

    >>> _zaehlt_als_lesen("duration"), _zaehlt_als_lesen("Minuten"), _zaehlt_als_lesen(None)
    ('duration', '', '')
    >>> _zaehlt_als_lesen("hold_2")
    'hold_2'
    """
    return roh if isinstance(roh, str) and basis_key(roh) in ("hold", "duration") else ""


def _timer_lesen(roh: Any, uebung: str) -> list[dict[str, Any]]:
    """Die Timer-Profile einer Übung (Ben, 17.10.2026) — jedes mit fester ID: ohne eigene
    eine aus Übung und Stelle, damit eine Planübung ihr Profil über Updates behält.

    >>> roh = [{"name": "Halten", "abschnitte": [{"name": "Halten", "dauer_s": 60}]}]
    >>> a, b = _timer_lesen(roh, "u1"), _timer_lesen(roh, "u1")
    >>> a == b, a[0]["name"], a[0]["id"] != _timer_lesen(roh, "u2")[0]["id"]
    (True, 'Halten', True)
    >>> _timer_lesen([{"name": "leer", "abschnitte": []}], "u1")
    Traceback (most recent call last):
    ValueError: Timer 1 hat keinen Abschnitt mit Dauer
    """
    profile: list[dict[str, Any]] = []
    for i, d in enumerate(_liste(roh, "timer")):
        p = TimerProfil.aus_dict(d)
        if p is None:
            raise ValueError(f"Timer {i + 1} hat keinen Abschnitt mit Dauer")
        if not (isinstance(d, dict) and d.get("id")):
            p.id = str(uuid.uuid5(NAMENSRAUM, f"{uebung}/timer/{i}"))
        profile.append(p.als_dict())
    return profile


#: Eine ID aus einem Paket: Buchstaben, Ziffern, „-“ und „_“, 1–64 Zeichen — UUIDs erfüllen
#: das; `/`, `?` oder Leerzeichen brächen die Routen (`/uebung/<id>/…`), Leeres oder
#: Kilobytes landeten in der Datenbank (S6)
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _id_lesen(roh: Any, was: str) -> str | None:
    """Die ``id`` eines Pakets, einer Übung, eines Kurses oder Kapitels — ``None``, wenn
    keine dasteht (dann entsteht sie aus dem Schlüssel), sonst geprüft gegen `_ID`.

    >>> _id_lesen("2c1194ea-67ba-536d-aa7d-bf74bc3c73d4", "des Pakets")
    '2c1194ea-67ba-536d-aa7d-bf74bc3c73d4'
    >>> _id_lesen(None, "der Übung") is None, _id_lesen("  ", "der Übung") is None
    (True, True)
    >>> _id_lesen("baum/tief?x=1", "der Übung")  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ValueError: die ID der Übung „baum/tief?x=1“ darf nur Buchstaben, Ziffern, ...
    """
    wert = str(roh or "").strip()
    if not wert:
        return None
    if not _ID.match(wert):
        kurz = wert if len(wert) <= 40 else wert[:40] + "…"
        raise ValueError(
            f"die ID {was} „{kurz}“ darf nur Buchstaben, Ziffern, „-“ und „_“ enthalten "
            "(1–64 Zeichen)"
        )
    return wert


def _ganzzahl(wert: Any) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool)


def _zahl(wert: Any) -> bool:
    return isinstance(wert, int | float) and not isinstance(wert, bool) and math.isfinite(wert)


def _spec_zahlen_pruefen(spec: ResultSpec) -> None:
    """``min``, ``max``, ``step`` sind Zahlen; ``default`` und ``quick`` Zahlen, Texte oder
    Satzlisten — ``"seconds": "abc"`` stürzte sonst erst in der Eingabemaske ab (K8)."""
    for f in spec.fields:
        for name in ("min", "max", "step"):
            wert = getattr(f, name)
            if wert is not None and not _zahl(wert):
                raise ValueError(f"Parameter „{f.key}“: „{name}“ ist keine Zahl")
        for wert in [f.default, *f.quick]:
            if wert is None or isinstance(wert, str | bool) or _zahl(wert):
                continue
            if isinstance(wert, list) and all(_zahl(x) for x in wert):
                continue
            raise ValueError(f"Parameter „{f.key}“: Vorgabe oder Chip „{wert}“ ist keine Zahl")


def _werte_pruefen(obj: Any, feld: str) -> None:
    """Nur JSON-einfache Werte: Zahlen (endlich), Texte, Wahrheitswerte, Listen, Objekte."""
    if obj is None or isinstance(obj, str | bool) or _zahl(obj):
        return
    if isinstance(obj, list):
        for x in obj:
            _werte_pruefen(x, feld)
        return
    if isinstance(obj, dict):
        for x in obj.values():
            _werte_pruefen(x, feld)
        return
    raise ValueError(f"„{feld}“ enthält einen ungültigen Wert: {obj!r}")


def _objekt(wert: Any, feld: str) -> dict[str, Any]:
    if not isinstance(wert, dict):
        raise ValueError(f"„{feld}“ ist kein Objekt")
    return dict(wert)


def _liste(wert: Any, feld: str) -> list[Any]:
    if not isinstance(wert, list):
        raise ValueError(f"„{feld}“ ist keine Liste")
    return wert


def _texte(wert: Any, feld: str) -> list[str]:
    """Eine Liste von Namen — Leerzeichen bereinigt, Leeres raus."""
    return [" ".join(str(t).split()) for t in _liste(wert, feld) if str(t).strip()]


def _medium(roh: Any) -> Media | None:
    """Ein Video-Link. Leere Platzhalter und Dateien vom Ursprungsgerät fallen weg.

    Ebenso ein Link, den die App nicht öffnen darf (`links.erlaubt`: nur ``https://``
    und ``mailto:``) — still, denn `paket_lesen` sammelt nur Fehler, die den Import
    abbrechen, und ein ``intent://`` in einem Medium soll die Übung nicht kosten (S1).
    """
    if not isinstance(roh, dict):
        raise ValueError("ein Medium ist kein Objekt")
    uri = str(roh.get("uri") or "").strip()
    try:
        quelle = MediaSource(roh.get("source", "url"))
        art = MediaKind(roh.get("kind", "video"))
    except ValueError:
        raise ValueError(f"Medium „{uri}“: unbekannte Art oder Quelle") from None
    if quelle == MediaSource.PAKET:  # eine Datei aus dem Paket (U3) — jede Art, auch Ton
        return medium_aus_paket(roh)
    if art == MediaKind.AUDIO:
        raise ValueError(f"Medium „{uri}“: Ton gibt es nur an Kurskapiteln")
    if not uri or quelle == MediaSource.LOCAL or not links.erlaubt(uri):
        return None
    return Media(
        kind=art,
        source=quelle,
        uri=uri,
        title=str(roh.get("title") or ""),
        license=str(roh.get("license") or ""),
        **medien_zusatz(roh),
    )


# ---------------------------------------------------------------------------
# Schreiben
# ---------------------------------------------------------------------------


def stand(u: Exercise) -> dict[str, Any]:
    """Was ein Paket über eine Übung festlegt — ohne ID, Herkunft und Zustand.

    Der Export schreibt genau das; gleicher Stand heißt für den Import
    „unverändert“.

    >>> stand(Exercise(name="Baum", typen=["Qigong"]))["typen"]
    ['Qigong']

    Was der Vorgabe folgt, steht nicht darin — etwa die Karte „Beschleunigungssensor“:

    >>> "beschleunigung" in stand(Exercise(name="Baum"))
    False
    >>> stand(Exercise(name="Baum", beschleunigung=SensorWahl(atmung=True)))["beschleunigung"]
    {'atmung': True}
    >>> from trainingsapp.core.takt import VORLAGEN
    >>> stand(Exercise(name="Atmen", takt=VORLAGEN["atmung_4_6"]))["takt"]["name"]
    'Atmung 4-6'
    """
    d: dict[str, Any] = {"name": u.name}
    if u.description:
        d["description"] = u.description
    if u.icon_key:
        d["icon_key"] = u.icon_key
    d["typen"] = list(u.typen)
    d["regionen"] = list(u.regionen)
    d["result_spec"] = u.result_spec.to_dict()
    if u.limit_spec:
        d["limit_spec"] = u.limit_spec
    if u.timer:
        d["timer"] = ohne_verweise([dict(p) for p in u.timer])
    if not u.uhr:
        d["uhr"] = False
    if u.zaehlt_als:
        d["zaehlt_als"] = u.zaehlt_als
    # Leer fällt weg: sonst gälte jede installierte Paketübung gegen ihren gespeicherten
    # Paketstand als „geändert: Beschleunigungssensor“ (`abweichungen`).
    if beschleunigung := u.beschleunigung.als_dict():
        d["beschleunigung"] = beschleunigung
    if u.takt is not None and not u.takt.leer:
        d["takt"] = u.takt.als_dict()
    if gps := u.gps.als_dict():  # leer fällt weg, wie beim Beschleunigungssensor
        d["gps"] = gps
    if u.default_target:
        d["default_target"] = u.default_target
    medien = [
        {
            "kind": str(m.kind),
            "source": str(m.source),
            "uri": m.uri,
            "title": m.title,
            **({"license": m.license} if m.license else {}),
            **m.zusatz(),
        }
        for m in u.media
        if m.uri and m.source != MediaSource.LOCAL
    ]
    if medien:
        d["media"] = medien
    if (nummer := vorgabe_nummer(u.media, u.bewegung)) is not None:
        d["bewegung"] = nummer
    return d


def aus_stand(uebung_id: str, paket: str, standard: dict[str, Any]) -> Exercise:
    """Die Übung so, wie das Paket sie festlegt — das Gegenstück zu `stand`.

    Für „Auf Paketstand setzen“ und „Wieder installieren“: Der Paketstand liegt je
    Übung in der Datenbank (Migration 015).

    >>> u = Exercise(name="Baum", description="Knie weich.", typen=["Qigong"])
    >>> zurueck = aus_stand(u.id, "p1", stand(u))
    >>> (zurueck.id == u.id, zurueck.description, zurueck.package_id)
    (True, 'Knie weich.', 'p1')
    """
    return _uebung_lesen({**standard, "id": uebung_id}, paket)[0]


#: „Gehen“, „Laufen“, „Radfahren“ im Paket „Standard“: Rechenart → Schlüssel. Bis „GPS je
#: Übung“ (Ben, 13.11.2026) legte die App diese drei beim ersten Training selbst an, als
#: eigene Übungen mit genau der ID, die der Schlüssel ergibt (`uebung_id`).
AUSDAUER_SCHLUESSEL: dict[str, str] = {art: f"ausdauer_{art}" for art in SPORTARTEN}


def ausdauer_urfassungen() -> dict[str, dict[str, Any]]:
    """ID → Paketstand der drei Ausdauer-Übungen, wie die App sie früher selbst anlegte.

    Findet ein Import von „Standard“ eine davon als **eigene** Übung vor, gehört sie von da an
    zum Paket (`data.pakete.PaketRepo`): Diese Urfassung ist dann der Paketstand, gegen den
    der Drei-Wege-Abgleich rechnet — was die Person an ihrer Übung geändert hat, bleibt, alles
    andere (Text, ``gps``) kommt aus dem Paket. Ohne Paketstand gewönne das Paket ganz
    (`zusammenfuehren_mit_hinweisen`).

    >>> u = ausdauer_urfassungen()
    >>> s = u[uebung_id(GRUNDAUSSTATTUNG, "ausdauer_rad")]
    >>> len(u), s["name"], s["typen"], [f["key"] for f in s["result_spec"]["fields"]]
    (3, 'Radfahren', ['Ausdauer'], ['distance', 'duration'])
    >>> "gps" in s
    False
    """
    felder = [f for f in (vorrat_feld("distance"), vorrat_feld("duration")) if f is not None]
    return {
        (uid := uebung_id(GRUNDAUSSTATTUNG, schluessel)): stand(
            Exercise(
                id=uid,
                name=SPORT_NAMEN[art],
                description=(
                    "Ausdauer — mit GPS oder ohne aufgezeichnet (Reiter „Messung“, „Ausdauer“)."
                ),
                result_spec=ResultSpec(layout=Layout.SINGLE, fields=list(felder)),
                typen=["Ausdauer"],
            )
        )
        for art, schluessel in AUSDAUER_SCHLUESSEL.items()
    }


#: Feld im Paketstand → wie es in der App heißt (Reihenfolge = Anzeige)
FELDNAMEN: dict[str, str] = {
    "name": "Name",
    "description": "Beschreibung",
    "icon_key": "Symbol",
    "typen": "Typen",
    "regionen": "Regionen",
    "result_spec": "Parameter",
    "default_target": "Ziel",
    "limit_spec": "Limits",
    "timer": "Timer",
    "uhr": "Uhr",
    "zaehlt_als": "Zählt als",
    "beschleunigung": "Beschleunigungssensor",
    "takt": "Takt",
    "gps": "GPS",
    "media": "Videos",
    "bewegung": "Bewegung",
}


def stand_tag_nachziehen(
    standard: dict[str, Any], feld: str, alt: str, neu: str | None
) -> dict[str, Any] | None:
    """Ein umbenannter (``neu``) oder gelöschter (``None``) Tag im Paketstand.

    ``feld`` ist ``"typen"`` oder ``"regionen"``. Zurück kommt der neue Stand —
    oder ``None``, wenn der Tag dort nicht vorkam. Sonst zeigte jede Paketübung
    nach „Dehnung → Stretching“ dauerhaft „geändert: Typen“, und „Auf Paketstand
    setzen“ legte den alten Namen wieder an (K-F4, Ben 15.10.2026: mitziehen).

    >>> stand_tag_nachziehen({"typen": ["Dehnung", "HRV"]}, "typen", "Dehnung", "Stretching")
    {'typen': ['Stretching', 'HRV']}
    >>> stand_tag_nachziehen({"typen": ["HRV", "Dehnung"]}, "typen", "Dehnung", None)
    {'typen': ['HRV']}
    >>> stand_tag_nachziehen({"typen": ["HRV"]}, "typen", "Dehnung", None) is None
    True
    """
    namen = standard.get(feld)
    if not isinstance(namen, list) or alt not in namen:
        return None
    danach: list[str] = []
    for name in namen:
        ersatz = neu if name == alt else name
        if ersatz is not None and ersatz not in danach:
            danach.append(ersatz)
    return {**standard, feld: danach}


def stand_normieren(standard: dict[str, Any]) -> dict[str, Any]:
    """Ein gespeicherter Paketstand in heutiger Schreibweise.

    `ResultSpec.from_dict` ersetzt alte Feldnamen (``"Zeit gesamt"`` → ``"Zeit"``,
    `result_spec.ALTE_NAMEN`); `stand(u)` liefert darum immer die neue Form. Ein
    Paketstand von vor der Umbenennung verglich sich sonst nie als gleich — jede
    Paketübung mit Zeitfeld galt als „geändert: Parameter“ und bekam kein Update (K20).

    >>> alt = {"result_spec": {"fields": [{"key": "duration", "type": "duration",
    ...                                    "label": "Zeit gesamt"}]}}
    >>> stand_normieren(alt)["result_spec"]["fields"][0]["label"]
    'Zeit'
    """
    spec = standard.get("result_spec")
    if not isinstance(spec, dict):
        return standard
    try:
        return {**standard, "result_spec": ResultSpec.from_dict(spec).to_dict()}
    except (KeyError, TypeError, ValueError, AttributeError):
        return standard


def abweichungen(u: Exercise, standard: dict[str, Any]) -> list[str]:
    """Was an der Übung anders ist als im Paket — in Worten, leer = wie im Paket.

    >>> u = Exercise(name="Baum", description="Knie weich.")
    >>> standard = stand(u)
    >>> u.description = "Meine Fassung"
    >>> abweichungen(u, standard)
    ['Beschreibung']
    """
    jetzt = stand(u)
    standard = stand_normieren(standard)
    return [text for feld, text in FELDNAMEN.items() if jetzt.get(feld) != standard.get(feld)]


def zusammenfuehren(
    basis: dict[str, Any] | None, nutzer: dict[str, Any], soll: dict[str, Any]
) -> dict[str, Any]:
    """Update einer Paketübung, die jemand geändert hat — je Feld (Ben, 16.10.2026).

    ``basis`` ist der gespeicherte Paketstand (die „Signatur“ dessen, was vom
    Paket kam), ``nutzer`` der Stand der Übung hier, ``soll`` der neue
    Paketstand. Ein Feld, das noch so ist wie im alten Paketstand, hat nie
    jemand angefasst — es bekommt den neuen Wert. Ein Feld, das abweicht, hat
    die Person geändert — es bleibt. „Auf Paketstand setzen“ holt ``soll``
    jederzeit ganz. Ohne ``basis`` (Stand unbekannt) gilt ``soll``.

    >>> basis = {"name": "Baum", "description": "Knie weich.", "typen": ["Qigong"]}
    >>> nutzer = {"name": "Baum", "description": "Meine Fassung", "typen": ["Qigong"]}
    >>> soll = {"name": "Baum stehen", "description": "Knie weich, Blick geradeaus.",
    ...         "typen": ["Qigong"], "icon_key": "park"}
    >>> ergebnis = zusammenfuehren(basis, nutzer, soll)
    >>> ergebnis["name"], ergebnis["description"], ergebnis["icon_key"]
    ('Baum stehen', 'Meine Fassung', 'park')
    >>> zusammenfuehren(None, nutzer, soll) == soll
    True

    Seit dem 9.11.2026 die Beschreibung **je Abschnitt** und die Medien **je Eintrag**
    (`core/abgleich.py`, `docs/plan_paketinhalte.md` §6) — ein eigener Abschnitt hält keine
    Korrektur des Pakets mehr fern:

    >>> basis = {"name": "Baum", "description": "Knie weich."}
    >>> nutzer = {"name": "Baum", "description": "Knie weich.\\n## Für mich\\nlangsam"}
    >>> soll = {"name": "Baum", "description": "Knie weich, Blick geradeaus."}
    >>> print(zusammenfuehren(basis, nutzer, soll)["description"])
    Knie weich, Blick geradeaus.
    ## Für mich
    langsam
    """
    return zusammenfuehren_mit_hinweisen(basis, nutzer, soll)[0]


def zusammenfuehren_mit_hinweisen(
    basis: dict[str, Any] | None, nutzer: dict[str, Any], soll: dict[str, Any]
) -> tuple[dict[str, Any], list[Hinweis]]:
    """`zusammenfuehren` und die **Hinweise**: wo das Paket eine neue Fassung hat, die eigene
    aber blieb (je Feld, Abschnitt der Beschreibung oder Medium).

    >>> basis = {"name": "Baum", "description": "Knie weich."}
    >>> nutzer = {"name": "Baum", "description": "Meine Fassung"}
    >>> soll = {"name": "Baum", "description": "Knie weich, Blick geradeaus."}
    >>> zusammenfuehren_mit_hinweisen(basis, nutzer, soll)[1]
    [Hinweis(feld='description', teil='')]
    """
    if basis is None:
        return dict(soll), []
    return abgleichen(stand_normieren(basis), nutzer, soll, FELDNAMEN)


def kurs_stand(k: Kurs) -> dict[str, Any]:
    """Was ein Paket über einen Kurs festlegt — ohne ID, Herkunft und Zustand.

    Kapitel tragen ihre ID: Daran hängt der Fortschritt, sie muss ein Update
    überleben.

    >>> k = Kurs(name="HRV", kapitel=[Kapitel(titel="Was ist das?")])
    >>> kurs_stand(k)["kapitel"][0]["titel"]
    'Was ist das?'
    >>> "kursplan" in kurs_stand(k)
    False
    >>> k.kursplan = Kursplan("Rumpf")
    >>> kurs_stand(k)["kursplan"]
    {'name': 'Rumpf', 'wochentage': [0, 1, 2, 3, 4, 5, 6]}
    """
    d: dict[str, Any] = {"name": k.name}
    if k.beschreibung:
        d["beschreibung"] = k.beschreibung
    d["freischaltung"] = k.freischaltung
    if k.kursplan is not None:
        d["kursplan"] = k.kursplan.als_dict()
    kapitel: list[dict[str, Any]] = []
    for kap in k.kapitel:
        e: dict[str, Any] = {"id": kap.id, "titel": kap.titel}
        if kap.text:
            e["text"] = kap.text
        if medien := medien_to_list(kap.media):
            e["media"] = medien
        if kap.plaene:
            e["plaene"] = [p.to_dict() for p in kap.plaene]
        if kap.bloecke:
            e["bloecke"] = [b.to_dict() for b in kap.bloecke]
        e["bedingung"] = kap.bedingung.to_dict()
        kapitel.append(e)
    d["kapitel"] = kapitel
    return d


def kurs_aus_stand(kurs_id: str, paket: str, standard: dict[str, Any]) -> Kurs:
    """Der Kurs so, wie das Paket ihn festlegt — Gegenstück zu `kurs_stand`.

    >>> k = Kurs(name="HRV", kapitel=[Kapitel(titel="A")])
    >>> zurueck = kurs_aus_stand(k.id, "p1", kurs_stand(k))
    >>> (zurueck.id == k.id, zurueck.kapitel[0].id == k.kapitel[0].id, zurueck.package_id)
    (True, True, 'p1')
    >>> k.kursplan = Kursplan("Rumpf", [0, 2], grundlage="basis")
    >>> kurs_aus_stand(k.id, "p1", kurs_stand(k)).kursplan == k.kursplan
    True
    """
    return _kurs_lesen({**standard, "id": kurs_id}, paket, {})


def paketmedien_in(
    uebungen: Iterable[Exercise],
    kurse: Iterable[Kurs] = (),
    plaene: Iterable[PaketPlan] = (),
    ergaenzungen: Iterable[Ergaenzung] = (),
) -> set[str]:
    """Die Paketdateien (``medien/<sha256>.<endung>``), die Übungen, Kapitel und Planübungen
    nennen — auch die Planübungen in Kapiteln und in der Vorlage eines Kursplans.

    >>> u = Exercise(media=[Media(source=MediaSource.PAKET, uri="medien/" + "a" * 64 + ".mp4")])
    >>> [n[-8:] for n in paketmedien_in([u])]
    ['aaaa.mp4']
    >>> v = PlanVorlage("Basis", items=[VorlageItem("a", medien=list(u.media))])
    >>> k = Kurs(name="K", kapitel=[Kapitel(titel="A")], kursplan=Kursplan(vorlage=v))
    >>> [n[-8:] for n in paketmedien_in([], [k])]
    ['aaaa.mp4']

    Auch die Dateien an den **Wegen** eines Ablaufs (`core.ablauf.wegdateien`):

    >>> stueck = {"uri": "medien/" + "b" * 64 + ".mp4", "source": "paket"}
    >>> weg = {"kanten": [{"von": "x", "nach": "y", "inhalt": {"medien": [stueck]}}]}
    >>> [n[-8:] for n in paketmedien_in([], [], [PaketPlan("p", PlanVorlage("R", ablauf=weg))])]
    ['bbbb.mp4']
    """
    plaene = list(plaene)
    medien: list[Media] = [m for u in uebungen for m in u.media]
    medien.extend(m for p in plaene for m in p.medien)  # die Medien der Pläne selbst
    vorlagen: list[PlanVorlage] = [p.vorlage for p in plaene]
    for k in kurse:
        if k.kursplan is not None and k.kursplan.vorlage is not None:
            vorlagen.append(k.kursplan.vorlage)
        for kap in k.kapitel:
            medien.extend(kap.media)
            medien.extend(b.medium for b in kap.bloecke if b.medium is not None)
            medien.extend(m for b in kap.bloecke for m in b.medien)  # Medien am Lauf
            vorlagen.extend(kap.plaene)
    medien.extend(m for v in vorlagen for item in v.items for m in item.medien)
    namen = {m.uri for m in medien if ist_paketmedium(m)}
    # ein gewähltes Titelbild ist eine Paketdatei und reist mit (27.11.2026, `core/titelbild.py`)
    namen |= {m.titelbild for m in medien if m.titelbild.startswith("medien/")}
    for v in vorlagen:  # Dateien an den Wegen eines Ablaufs (19.11.2026)
        namen |= ab.wegdateien(v.ablauf)
    for e in ergaenzungen:  # Ergänzungen tragen Medien als Wörterbücher (U5)
        for roh in e.daten.get("media") or []:
            if (
                isinstance(roh, dict)
                and roh.get("source") == "paket"
                and (m := medium_aus_paket(roh)) is not None
            ):
                namen.add(m.uri)
    return namen


def nutzt_kursplan(kurs: Kurs) -> bool:
    """Nutzt der Kurs, was es erst seit Formatversion 6 gibt — einen Kursplan
    (``kurse[].kursplan``), einen Baustein (``plan_*``-Block, `core.kursbloecke`), einen
    Test, der „die gewählte“ misst (``test`` mit ``aus`` — eine ältere App ließe ihn fallen),
    einen Test mit Vorgabe (``vorgabe`` — eine ältere App überläse sie und nähme irgendeinen
    Eintrag) oder einen **gestalteten** Test (Timer, Takt, Ausführung, „wie die Übung“ —
    `core.kursbloecke.Block.gestaltet`)?

    >>> nutzt_kursplan(Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[Block("text")])]))
    False
    >>> nutzt_kursplan(Kurs(name="K", kursplan=Kursplan()))
    True
    >>> stein = Block("plan_uebung", id="a", uebung="u1")
    >>> nutzt_kursplan(Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[stein])]))
    True
    >>> test = Block("test", id="t", aus="wahl")
    >>> nutzt_kursplan(Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[test])]))
    True
    >>> from trainingsapp.core.kursbloecke import Vorgabe
    >>> lauf = Block("test", id="t", uebung="u1", vorgabe=Vorgabe("menge", 30))
    >>> nutzt_kursplan(Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[lauf])]))
    True
    >>> frei = Block("test", id="t", uebung="u1", wie_uebung=["uhr"])
    >>> nutzt_kursplan(Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[frei])]))
    True
    """
    return kurs.kursplan is not None or any(
        b.baustein or (b.art == "test" and (bool(b.aus) or b.vorgabe is not None or b.gestaltet))
        for kap in kurs.kapitel
        for b in kap.bloecke
    )


def nutzt_uebung_machen(kurs: Kurs) -> bool:
    """Nutzt der Kurs, was es erst seit Formatversion 8 gibt (Ben, 23.11.2026,
    `docs/plan_kurs_uebungen.md`): Medien, Fragen oder einen Sensor am Lauf, eine Frage im
    Kapitel, deren Antwort gespeichert wird, eine Bedingung (``wenn``), ein Ziel aus einem
    Feld des Laufs (``ziel_aus = "<test>.<feld>"``) oder die Bausteine „herausnehmen“ und
    „tauschen“? Eine ältere App ließe das fallen — sie lehnt die Datei darum ab.

    >>> from trainingsapp.core.kursbloecke import Wenn
    >>> def kurs(block):
    ...     return Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[block])])
    >>> nutzt_uebung_machen(kurs(Block("test", id="t", uebung="u")))
    False
    >>> nutzt_uebung_machen(kurs(Block("test", id="t", uebung="u", braucht=["messung"])))
    True
    >>> nutzt_uebung_machen(kurs(Block("text", id="x", wenn=[Wenn("q", ("ja",))])))
    True
    >>> nutzt_uebung_machen(kurs(Block("plan_uebung", id="b", uebung="u", ziel_aus="t.reps")))
    True
    >>> nutzt_uebung_machen(kurs(Block("plan_entfernen", id="y", an="b")))
    True
    """
    return any(
        bool(b.medien or b.braucht or b.fragen or b.wenn)
        or b.frage is not None
        or "." in b.ziel_aus
        or b.art in ("plan_entfernen", "plan_tauschen")
        for kap in kurs.kapitel
        for b in kap.bloecke
    )


def nutzt_bewegungssensor(kurs: Kurs) -> bool:
    """Verlangt ein Lauf des Kurses den **Bewegungssensor** als Startbedingung (Ben,
    25.11.2026, Formatversion 9)? Eine App mit Formatversion 8 kennt nur „Herzfrequenz“ und
    ließe die Bedingung still fallen — sie lehnt die Datei darum ab.

    >>> def kurs(*braucht):
    ...     block = Block("test", id="t", uebung="u", braucht=list(braucht))
    ...     return Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[block])])
    >>> nutzt_bewegungssensor(kurs("messung")), nutzt_bewegungssensor(kurs("bewegung"))
    (False, True)
    """
    return any("bewegung" in b.braucht for kap in kurs.kapitel for b in kap.bloecke)


def nutzt_ziel_neben_test(kurs: Kurs) -> bool:
    """Setzt ein Baustein neben dem Ziel aus einem Test (``ziel_aus``) auch ein **festes**
    Ziel (``ziel`` — etwa die Variante; Ben, 25.11.2026, Formatversion 9)? Eine App mit
    Formatversion 8 nähme nur das Ziel aus dem Test — sie lehnt die Datei darum ab.

    >>> def kurs(**mehr):
    ...     block = Block("plan_uebung", id="b", uebung="u", **mehr)
    ...     return Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[block])])
    >>> nutzt_ziel_neben_test(kurs(ziel_aus="t")), nutzt_ziel_neben_test(kurs(ziel={"reps": 9}))
    (False, False)
    >>> nutzt_ziel_neben_test(kurs(ziel_aus="t", ziel={"variant": "auf Knien"}))
    True
    """
    return any(bool(b.ziel_aus and b.ziel) for kap in kurs.kapitel for b in kap.bloecke)


def nutzt_steigern(kurs: Kurs) -> bool:
    """Steigert ein Baustein „Einstellen“ ein Ziel oder einen Timer (``steigern``; Ben,
    29.11.2026, P234, Formatversion 10)? Eine App mit Formatversion 9 ließe den Schritt still
    fallen — sie lehnt die Datei darum ab.

    >>> from trainingsapp.core.steigern import Schritt
    >>> def kurs(*schritte):
    ...     block = Block("plan_einstellen", id="s", an="b1", steigern=list(schritte))
    ...     return Kurs(name="K", kapitel=[Kapitel(titel="A", bloecke=[block])])
    >>> nutzt_steigern(kurs()), nutzt_steigern(kurs(Schritt("reps", 10)))
    (False, True)
    """
    return any(b.steigern for kap in kurs.kapitel for b in kap.bloecke)


def nutzt_antworten(kurse: Iterable[Kurs], plaene: Iterable[PaketPlan]) -> bool:
    """Steht in einem Plan des Pakets — oder in einer Plan-Vorlage eines Kurses (Kapitelplan,
    Vorlage des Kursplans) — ein Ablauf mit einer Frage, die Antworten zum Antippen hat
    (`core.ablauf.braucht_antworten`)?"""
    kurse = list(kurse)
    vorlagen = [
        *(p.vorlage for p in plaene),
        *(v for k in kurse for kap in k.kapitel for v in kap.plaene),
        *(k.kursplan.vorlage for k in kurse if k.kursplan is not None and k.kursplan.vorlage),
    ]
    return any(ab.braucht_antworten(v.ablauf) for v in vorlagen)


def noetige_version(
    uebungen: Iterable[Exercise] = (),
    kurse: Iterable[Kurs] = (),
    plaene: Iterable[PaketPlan] = (),
    ergaenzungen: Iterable[Ergaenzung] = (),
) -> int:
    """Die kleinste Formatversion, die dieser Inhalt braucht — mit ihr wird die Datei
    geschrieben, damit ältere Apps alles weiter lesen, was sie verstehen: 1 nur Übungen ·
    2 Kurse · 3 Pläne · 4 Dateien aus dem Paket (ZIP, U3) · 5 Ergänzungen (U5) · 6 ein Kurs
    mit Kursplan oder Bausteinen (`nutzt_kursplan`) · 7 ein Ablauf mit einer Frage, die
    Antworten zum Antippen hat (`nutzt_antworten`) · 8 „Übung machen“ im Kurs: Medien,
    Fragen, Sensor am Lauf, Bedingungen, neue Bausteine (`nutzt_uebung_machen`) · 9 der
    Bewegungssensor als Startbedingung eines Laufs (`nutzt_bewegungssensor`) oder ein festes
    Ziel neben dem Ziel aus einem Test (`nutzt_ziel_neben_test`) · 10 ein Ziel oder Timer
    steigern (`nutzt_steigern`). Das Höchste zählt.

    Version 6 ist mit Absicht eine Schranke: Eine App, die den Kursplan nicht kennt, zeigte
    den Kurs sonst ohne seinen Plan — sie lehnt die Datei ab („… neuer als diese App“,
    `paket_lesen`). Ebenso Version 7: Eine App, die nur die Skala kennt, ginge bei „Ja“ wie
    bei „Nein“ den ersten Weg.

    >>> k = Kurs(name="HRV", kapitel=[Kapitel(titel="A")])
    >>> noetige_version(), noetige_version(kurse=[k])
    (1, 2)
    >>> k.kursplan = Kursplan("Rumpf")
    >>> noetige_version(kurse=[k]), noetige_version(kurse=[k]) <= FORMAT_VERSION
    (6, True)
    >>> frage = {"fragen": [{"id": "?1", "art": "ja_nein"}]}
    >>> plan = PaketPlan("p", PlanVorlage("Runde", ablauf=frage))
    >>> noetige_version(plaene=[plan])
    7
    >>> k.kapitel[0].bloecke = [Block("test", id="t", uebung="u", braucht=["messung"])]
    >>> noetige_version(kurse=[k])
    8
    >>> k.kapitel[0].bloecke[0].braucht = ["messung", "bewegung"]
    >>> noetige_version(kurse=[k])
    9
    >>> from trainingsapp.core.steigern import Schritt
    >>> k.kapitel[0].bloecke.append(Block("plan_einstellen", id="s", an="b1",
    ...                                   steigern=[Schritt("reps", 10)]))
    >>> noetige_version(kurse=[k]) == 10 == FORMAT_VERSION
    True
    """
    kurse, plaene = list(kurse), list(plaene)
    if any(nutzt_steigern(k) for k in kurse):
        return 10
    if any(nutzt_bewegungssensor(k) or nutzt_ziel_neben_test(k) for k in kurse):
        return 9
    if any(nutzt_uebung_machen(k) for k in kurse):
        return 8
    if nutzt_antworten(kurse, plaene):
        return 7
    if any(nutzt_kursplan(k) for k in kurse):
        return 6
    if list(ergaenzungen):
        return 5
    if paketmedien_in(uebungen, kurse, plaene):
        return 4
    return 3 if plaene else 2 if kurse else 1


def paket_bauen(
    paket: Paket,
    uebungen: list[Exercise],
    exportiert: datetime | None = None,
    kurse: list[Kurs] | None = None,
    *,
    mit_zeitstempel: bool = True,
    plaene: list[PaketPlan] | None = None,
    ergaenzungen: list[Ergaenzung] | None = None,
) -> dict[str, Any]:
    """Die Paketdatei als Wörterbuch — `paket_json` macht Bytes daraus.

    Ohne Kurse bleibt die Datei Formatversion 1, ohne Pläne höchstens 2 — ältere Apps
    lesen sie weiter. Mit Dateien aus dem Paket (U3) ist sie Version 4 — sie gehört dann in
    eine ZIP (`core.paketdatei.paket_zip`); mit einem Kursplan-Kurs Version 6
    (`noetige_version`).

    >>> u = Exercise(name="Baum", typen=["Qigong"])
    >>> zurueck = paket_lesen(paket_bauen(Paket(id="p1", name="Qigong"), [u])).uebungen[0]
    >>> (zurueck.id == u.id, zurueck.name, zurueck.typen, zurueck.package_id)
    (True, 'Baum', ['Qigong'], 'p1')
    >>> k = Kurs(name="HRV", kapitel=[Kapitel(titel="A")])
    >>> roh = paket_bauen(Paket(id="p1", name="Qigong"), [u], kurse=[k])
    >>> roh["version"], paket_lesen(roh).kurse[0].name
    (2, 'HRV')
    >>> pp = PaketPlan("atmung", PlanVorlage("Atmung", [0, 2], [VorlageItem(u.id)]))
    >>> roh = paket_bauen(Paket(id="p1", name="Qigong"), [u], plaene=[pp])
    >>> roh["version"], paket_lesen(roh).plaene[0].vorlage.items[0].exercise_id == u.id
    (3, True)
    >>> k.kursplan = Kursplan("Rumpf", grundlage="atmung")
    >>> roh = paket_bauen(Paket(id="p1", name="Qigong"), [u], kurse=[k], plaene=[pp])
    >>> roh["version"], paket_lesen(roh).kurse[0].kursplan == k.kursplan
    (6, True)
    """
    kopf: dict[str, Any] = {"id": paket.id, "name": paket.name}
    if paket.beschreibung:
        kopf["beschreibung"] = paket.beschreibung
    if paket.version is not None:
        kopf["version"] = paket.version
    if paket.neuigkeiten:
        kopf["neuigkeiten"] = paket.neuigkeiten
    if paket.fuer:  # privates Paket (U7): für wen
        kopf["fuer"] = paket.fuer
    if paket.braucht:
        kopf["braucht"] = [v.als_dict() for v in paket.braucht]
    roh: dict[str, Any] = {
        "format": FORMAT,
        "version": noetige_version(uebungen, kurse or [], plaene or [], ergaenzungen or []),
        "paket": kopf,
        "exercises": [{"id": u.id, **stand(u)} for u in uebungen],
    }
    if mit_zeitstempel or exportiert is not None:
        # Das Werkzeug lässt den Stempel weg: Zwei Builds derselben Quelle sind dann
        # byteidentisch, die Prüfsumme im Index bleibt gleich (K28)
        roh["exportiert"] = (exportiert or jetzt()).isoformat(timespec="seconds")
    if kurse:
        # Eine Kopie eines Paketkurses nennt ihr Original (Migration 067) — nicht im Paketstand:
        # Sie ist Herkunft, kein Inhalt, und zählt für kein Update
        roh["kurse"] = [
            {"id": k.id, **kurs_stand(k), **({"kopie_von": k.kopie_von} if k.kopie_von else {})}
            for k in kurse
        ]
    if plaene:
        roh["plaene"] = [p.to_dict() for p in plaene]
    if ergaenzungen:
        roh["ergaenzungen"] = [e.to_dict() for e in ergaenzungen]
    return roh


def paket_json(
    paket: Paket,
    uebungen: list[Exercise],
    kurse: list[Kurs] | None = None,
    *,
    mit_zeitstempel: bool = True,
    plaene: list[PaketPlan] | None = None,
    ergaenzungen: list[Ergaenzung] | None = None,
) -> bytes:
    """Die Datei zum Weitergeben: lesbar eingerückt, Umlaute im Klartext.

    ``mit_zeitstempel=False`` (Werkzeug): ohne ``exportiert`` — reproduzierbar (K28)."""
    roh = paket_bauen(
        paket,
        uebungen,
        kurse=kurse,
        mit_zeitstempel=mit_zeitstempel,
        plaene=plaene,
        ergaenzungen=ergaenzungen,
    )
    return (json.dumps(roh, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


_UMLAUTE = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
)


def dateiname(paket: Paket, endung: str = "json") -> str:
    """Ein Dateiname, den jedes Ziel (Cloud, E-Mail, Dateimanager) verträgt — ``endung``
    ``zip`` für ein Paket mit Dateien (U3).

    >>> dateiname(Paket(id="x", name="Qigong für Anfänger"))
    'uebungspaket_Qigong_fuer_Anfaenger.json'
    >>> dateiname(Paket(id="x", name="Knie"), "zip")
    'uebungspaket_Knie.zip'
    """
    teil = re.sub(r"[^A-Za-z0-9-]+", "_", paket.name.translate(_UMLAUTE)).strip("_")
    return f"uebungspaket_{teil or 'export'}.{endung}"


__all__ = [
    "FELDNAMEN",
    "FORMAT",
    "FORMAT_VERSION",
    "GRUNDAUSSTATTUNG",
    "NAMENSRAUM",
    "PLANFELDER",
    "Paket",
    "PaketFehler",
    "PaketPlan",
    "Paketinhalt",
    "abweichungen",
    "aus_stand",
    "dateiname",
    "kapitel_id",
    "kurs_aus_stand",
    "kurs_id",
    "kurs_stand",
    "name_pruefen",
    "noetige_version",
    "nutzt_antworten",
    "nutzt_bewegungssensor",
    "nutzt_kursplan",
    "nutzt_steigern",
    "nutzt_ziel_neben_test",
    "paket_bauen",
    "paket_id",
    "paket_json",
    "paket_lesen",
    "paketplaene_aus",
    "paketplan_aus",
    "plan_abgleichen",
    "plan_id",
    "plan_schluessel",
    "plan_stand",
    "planuebungen_mit_schluessel",
    "stand",
    "stand_tag_nachziehen",
    "uebung_id",
    "zusammenfuehren",
    "zusammenfuehren_mit_hinweisen",
]

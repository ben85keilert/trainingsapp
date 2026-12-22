"""Planansicht — Route `/plan/<id>`: abhaken oder bearbeiten.

**Beim Üben steht seit 14.12.2026 die Seite der Einzelübung** (`einzel_block`,
`components/einzel_seite.py`; Ben: „Plan passt sich an Übung an“, `docs/plan_planblock.md` A).
Der Block, den das Folgende beschreibt, bleibt für Bearbeiten und Nachtragen; seine Teile
(Ausführung, Eintragen, Heute geleistet) nutzt die Seite der Einzelübung mit.

Jede Übung ist ein Block mit beschrifteten Knöpfen; die Zeile selbst reagiert
nicht auf Tippen, das war auf dem Handy zu unsicher. Von oben nach unten
(„Heute geleistet“ stand bis 14.12.2026 als Erstes im Block — Ben, 14.10.2026: „Betone das
Geleistete oben mehr“; seitdem **unten**, wie in der Einzelübung, siehe letzter Punkt):

- die Knöpfe „Gemacht“ (abhaken) und, wenn ein Ziel gesetzt ist, „Wie geplant“.
  Ohne Parameter bleibt es dabei — nur abhaken.
- Einstellungen und Werte sehen verschieden aus (Ben, 21.10.2026, Skizze C1 in
  `docs/plan_varianten.md`): oben eine getönte Zone **Ausführung** mit Segmenten (gewählt =
  Häkchen, ein Zustand), darunter **Eintragen** mit gefüllten „+“-Knöpfen (jeder Tipp schreibt).
- **Ausführung**: zuerst die **Variante** der Übung (kurz/lang; Segmente, bei vielen nur
  Symbole oder zwei Spalten, `components/varianten.py`), dann Ausprägungen (Winkel, Gewicht,
  Seite) — man wählt sie vorher, sie wandern in jeden Eintrag und trennen ihn (45° ≠ 90°,
  siehe `core/parameter.py`). Je Ausführung ist ein Eintrag offen (`core.eintraege`).
- **Eintragen** — je Parameter ein umrandeter Abschnitt mit Überschrift, was
  die **Parameter der Planübung** anbieten (`PlanItem.felder`, eingestellt
  unter „Einstellen“; Migration 010):

  - Mengen: „+“-Knöpfe (``+10 +15 +20`` hängen einen Satz an) und Zahlenfelder mit
    Zahlentastatur — „Sätze × Wert“ statt der Notation ``3x15``, die auf einer
    Zahlentastatur nicht zu tippen ist. Zeiten nehmen auch ``1:30``.
  - Skala: Regler und Zahlenfeld in einer Zeile, der Name darüber; der Regler
    schreibt ins Feld, abgeschickt wird mit dem Haken. Der Wert landet im
    heutigen Eintrag der Übung (`SitzungRepo.wert_setzen`), nicht in einem eigenen.
  - Ja/Nein und Freitext, wenn man sie hergeholt hat — ebenso in den heutigen
    Eintrag; der Freitext einmal je Tag: Er ersetzt den, der heute schon dasteht
    (`SessionRepo.text_setzen`), statt nach einem neuen Satz einen zweiten anzulegen.

  Alle Mengen stehen untereinander (die drei Darstellungen vom 14.10. — umschalten,
  aufklappen — entfielen am 7.11.2026 mit „eine Übung je Bild“, P1).
- „Notiz“ — ein Satz ins Erfahrungstagebuch: eine Notiz je Übung und Tag, die der
  Knopf immer wieder öffnet (`SessionRepo.notiz_eintrag`) — auch nach einem neuen
  Satz oder „Gemacht“. Daneben das **Etikett-Symbol** ohne Text (Ben, 21.10.2026): die
  Variante des markierten Eintrags setzen oder eine neue anlegen (`varianten_blatt`).
- Das **i-Symbol** öffnet die Übungsseite (Ben, 22.10.2026, P79: „ein Weg zur Info“) —
  oben die Karte „In diesem Plan“; „Im Plan einstellen“ holt dort jeden Parameter heran,
  auch aus dem Feldvorrat, gespeichert in der Planübung (`core.standards.plan_spec`).

Das frühere „Mehr …“ (volles Formular) ist darin aufgegangen (Ben, 14.10.2026):
Notiz → „Notiz“, Ja/Nein und Freitext → herholen, Korrigieren → Tafel.

Als Letztes im Block steht **Heute geleistet** (Ben, 14.12.2026: „gemachte Leistungen der Übung
werden ohne Plan unten angezeigt, mit Plan oben. Vereinheitliche das, die Leistungen sollen
unten angezeigt sein“) — eine eigene Fläche, je Eintrag eine Zeile, der jüngste zuerst, darunter
die Notizen. Antippen (oder „Bearbeiten“) zeigt **alle** Einträge der Übung von heute in einem
Blatt von unten: Werte und Notizen auf einmal korrigieren, einzeln löschen
(`views/leistungen.py`, Ben 17.10.2026; Blatt statt Seite 18.10.).

Bearbeiten (Stift in der Leiste): einstellen, entfernen, hinzufügen,
umbenennen, löschen — und umordnen: am Griff ziehen oder mit den Pfeilen um
eine Stelle. Eine Übung darf mehrmals im Plan stehen (Rumpfbeuge am Anfang und
am Ende); die k-te Stelle ist erledigt, wenn die Übung heute k-mal dran war
(`core.plaene.erledigte`), und ihr erster Eintrag hängt nicht an den der
früheren Stelle an. Der Modus liegt im `AppState`, weil die Ansicht beim
Routenwechsel neu gebaut wird.

**Beim Üben zeigt der Plan eine Übung** (Ben, 7.11.2026: „Die Übungen sollen links-rechts
angeordnet sein“): eine Zeile mit den Pfeilen, benannt nach der vorigen und der nächsten
Übung („‹ Nacken dehnen“, „Kniebeuge ›“), in der Mitte „2/6 ▾“ — ein Tipp öffnet den
**Gesamtplan** als Blatt (`components/planblatt.py`), ein Tipp dort wechselt die Übung —,
darunter der Block; die Legende der Knöpfe steht im „?“ oben (`hilfe.PLAN_MD`). Wischen über
den Block wechselt ebenso
(`ft.GestureDetector`, nur das Ende der waagerechten Bewegung, Schwelle wie im Verlauf). Kein
Umlauf an den Enden; nach „Gemacht“ bleibt der Block stehen — das Tempo bestimmt die Person,
der nächste Pfeil ist nur betont. Welche Übung gezeigt wird, merkt `AppState.plan_gezeigt`
je Plan für die Sitzung (überlebt `neu_zeichnen`); `AppState.plan_ziel` („Weiter mit …“ auf
„Heute“, Ziele, Laufleiste) hat einmal Vorrang, sonst gilt die erste heute offene Übung.
Einzelübung (`einzel`) und Nachtrag haben nur einen Block, ohne Pfeile. **Die Einzelübung
(`/training/<übung>`) hat seit 11.11.2026 eine eigene Anordnung** im Stil des Fokus
(`components/einzel_seite.py`, `einzel_block`): Kopf und Uhr-Zeile fest oben, darunter
Ausführung · Eintragen · Heute geleistet · Verwalten — dieselben Bausteine und Handler wie
der Block, nur anders gestellt.

Ein Eintrag (Gemacht, Chip, Zahlenfeld) baut nur den Block in der bestehenden Liste neu
(`auffrischen`) — so bleibt die Scrollposition. Kommt man aus einem Formular zurück, stellt
`scroll_merken` die Position wieder her; ein Wechsel der Übung rollt nach oben.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from functools import partial
from typing import Any

import flet as ft

from trainingsapp.core import ablauf as ab
from trainingsapp.core import eintraege as offene
from trainingsapp.core import varianten as var
from trainingsapp.core.material import material_von
from trainingsapp.core.models import (
    Exercise,
    Plan,
    PlanItem,
    SessionEntry,
    jetzt,
)
from trainingsapp.core.parameter import BEIWERK, kontextfelder, leistungsfelder, rolle
from trainingsapp.core.plaene import (
    WOCHENTAGE_KURZ,
    anzahl_je_uebung,
    auspraegung_vorgabe,
    einzel_plan,
    erledigte,
    letzter_heute,
    spaetere_stelle_offen,
    stand_im_plan,
    tage_text,
    verschoben,
    vorkommen,
    ziel_ohne_kontext,
)
from trainingsapp.core.plan_durchlauf import startet_als_workout
from trainingsapp.core.result_spec import (
    FieldSpec,
    FieldType,
    basis_label,
    einzelwert_lesen,
    format_wert,
    geordnet,
    ist_leer,
)
from trainingsapp.core.standards import (
    abweichungen,
    aktive_felder,
    chips_fuer,
    mit_feldern,
    mit_plan_spec,
    varianten_an,
    ziel_wirksam,
)
from trainingsapp.core.tagesbilanz import (
    buendeln,
    eintrag_kurz,
    ist_leistung,
    je_variante,
    mengen,
    tagessumme,
)
from trainingsapp.core.timer import dauer_text
from trainingsapp.core.timer_eintrag import vom_timer_text
from trainingsapp.core.uebung_timer import timer_fuer
from trainingsapp.core.units import MAX_SAETZE, parse_anzahl
from trainingsapp.core.zaehlen import ENDE_ABGEHAKT
from trainingsapp.ui import einheit as einheit_ui
from trainingsapp.ui import marken, navigation, uebung_lauf
from trainingsapp.ui import plan_ablauf as plan_ablauf_ui
from trainingsapp.ui import tutorial as tutorial_ui
from trainingsapp.ui.components import einzel_seite, medien_stellen, zaehl_stand
from trainingsapp.ui.components import nach_fokus as nf
from trainingsapp.ui.components.dialoge import Nachher, obersten_schliessen, schliessen
from trainingsapp.ui.components.hilfe import hilfe_knopf
from trainingsapp.ui.components.layout import ohne_auto_update, sicher
from trainingsapp.ui.components.linkvideo import alle_laden, videolinks
from trainingsapp.ui.components.material import material_blatt, material_knopf, plan_knopf
from trainingsapp.ui.components.modus_wahl import LISTE, modus_wahl
from trainingsapp.ui.components.neu_laden import herkunft, neu_laden_blatt
from trainingsapp.ui.components.plan_reiter import REITER, plan_reiter
from trainingsapp.ui.components.planblatt import PlanZeile, gesamtplan_blatt
from trainingsapp.ui.components.plangriff import griffleiste
from trainingsapp.ui.components.plangriff import halter as griff_platz
from trainingsapp.ui.components.planpfeile import halter as pfeile_platz
from trainingsapp.ui.components.planpfeile import pfeilzeile
from trainingsapp.ui.components.planstand import nur_hier, wie_die_uebung
from trainingsapp.ui.components.scroll import scroll_merken
from trainingsapp.ui.components.skala_linie import skala_linie
from trainingsapp.ui.components.uebungsbild import uebungsbild
from trainingsapp.ui.components.uhr import UhrTeile, laufende, uhr_teile, zaehlt_symbol
from trainingsapp.ui.components.uhr_blatt import uhr_blatt
from trainingsapp.ui.components.varianten import Variantenwahl, varianten_blatt, zeilenbreite
from trainingsapp.ui.components.wartet import im_plan as wartet_im_plan
from trainingsapp.ui.components.werte import wert_leiste
from trainingsapp.ui.components.zaehlen import laeuft_hier, zaehl_zeile
from trainingsapp.ui.components.zurueck import zurueck_speichert, zurueck_ziel
from trainingsapp.ui.state import AppState, NachFokus
from trainingsapp.ui.views.ablauf import entfernen_fragen, modus_zeile
from trainingsapp.ui.views.leistungen import lauf_karten, leistungen_blatt
from trainingsapp.ui.views.timer import timer_knopf
from trainingsapp.ui.views.uebung_timer import uebung_timer_route

ECKEN = ft.RoundedRectangleBorder(radius=12)
#: Das Segment „…“ einer Ausprägung: einen eigenen Wert eingeben (52°)
_EIGEN = "…eigen"


@dataclass
class _UebTeile:
    """Die Teile einer Übung beim Üben (`plan_view.uebungs_teile`)."""

    st: offene.Stand
    #: „Gemacht“ bzw. „Abschließen“
    abhaken: ft.Control
    #: „Wie geplant · 3x12“ — ``None`` ohne Ziel oder solange der Sensor zählt
    geplant: ft.Control | None
    uhr: UhrTeile
    zaehl: ft.Control | None


@dataclass
class Nachtrag:
    """Nachtragen als Trainingsblock (Ben, 21.10.2026, P72, Skizze G1; `views/nachtragen.py`):
    derselbe Block wie beim Üben, für ``tag``. Neue Einträge beginnen um ``zeit`` und sammeln
    sich dort; ``None`` = jetzt, wie beim Training. Ohne HRV-Marken und ohne Uhr — die Übung
    ist vorbei. Oben steht ``kopf`` (Wann, Plan).

    ``schliessen`` setzt `plan_view`: Es beendet, was der Nachtrag offen hat („Fertig“,
    Zurück, eine andere Zeit oder ein anderer Plan im Kopf)."""

    tag: date
    zeit: datetime | None
    route: str
    titel: str
    kopf: list[ft.Control] = field(default_factory=list)
    #: Beim Verlassen („Fertig“, Zurück) — setzt `nachtragen_view`
    verlassen: Callable[[], None] = lambda: None
    #: Was um ``zeit`` offen ist, schließen; den Block neu zeigen — setzt `plan_view`
    schliessen: Callable[[], None] = lambda: None
    auffrischen: Callable[[], None] = lambda: None

    def zeit_setzen(self, zeit: datetime | None) -> None:
        """Eine andere Zeit im Kopf: Was um die alte offen ist, ist fertig; die nächsten Tipps
        sammeln sich um die neue."""
        if zeit == self.zeit:
            return
        self.schliessen()
        self.zeit = zeit
        self.auffrischen()

    def hinweis(self) -> str:
        """Der Satz unter dem Block."""
        if self.zeit is None:
            return "Alles hier bekommt die Uhrzeit des Tippens — wie beim Training."
        return (
            f"Alles hier bekommt {self.zeit.astimezone():%H:%M} und sammelt sich im Nachtrag. "
            "„Fertig“ schließt ihn ab."
        )


#: Was ein Tipp auf „Heute geleistet“ öffnet (`views/leistungen.py`)
LEISTUNGEN_TIPP = "Alle Einträge von heute ansehen, korrigieren oder löschen"
#: Ein Tipp auf einen geschlossenen Eintrag (`eintrag_blatt`)
EINTRAG_TIPP = "Wieder öffnen, bearbeiten oder löschen"
#: Statt der Mengenzeile, solange der Sensor in dieses Feld zählt (P122)
#: Titelleiste der Einzelübung — der Name der Übung steht darunter im festen Kopf
EINZEL_TITEL = "Üben"
SENSOR_ZAEHLT = "Der Sensor zählt — korrigieren mit −1/+1"
#: Ein Tipp auf einen offenen Eintrag mit anderer Ausführung: sie wählen
WAEHLEN_TIPP = "Diese Ausführung wählen — die nächsten Tipps gehen hierhin"
#: Das „i“ im Kopf von „Heute geleistet“ (Ben, 19.10.2026: die Erklärung nicht im Block)
OFFEN_ERKLAERUNG = (
    "Ein Tipp (Satz, Skala, Notiz) geht in den **markierten** Eintrag. Ist keiner markiert, "
    "beginnt er einen neuen.\n\n"
    "**Offen** ist ein Eintrag ohne Ende — solange seit dem letzten Satz nicht mehr als die "
    "eingestellte Zeit vergangen ist (Einstellungen → Übungen → „Eintrag bleibt offen“). Je "
    "**Ausführung** (Variante, Gewicht, Seite, Winkel) kann einer offen sein: kurz +30, "
    "lang +15, kurz +30 sind zwei Einträge, kurz 60 und lang 15.\n\n"
    "**Markiert** ist der offene Eintrag, dessen Ausführung zur gewählten passt. Eine andere "
    "Wahl nimmt die Markierung weg: Der nächste Wert beginnt einen neuen Eintrag, der alte "
    "bleibt offen. Zurück zur alten Wahl — oder ein Tipp auf den offenen Eintrag — und es geht "
    "dort weiter.\n\n"
    "**Abschließen** fixiert den markierten Eintrag. Ohne markierten heißt der Knopf "
    "**Gemacht** und legt einen fertigen Eintrag an. Ein Tipp auf einen geschlossenen Eintrag "
    "bietet „Wieder öffnen“.\n\n"
    "Das **Etikett** neben „Notiz“ setzt die Variante des markierten Eintrags — oder legt eine "
    "neue an, die in der Übung bleibt.\n\n"
    "Läuft eine HRV-Aufnahme, bekommt jeder Satz dort eine Marke — zur Tippzeit, also "
    "„geleistet bis hierher“."
)


def ziel_text(uebung: Exercise, target: dict[str, Any]) -> str:
    """„3x15“ oder „7:00s“ — das Ziel in der Notation der Übung."""
    return uebung.result_spec.format_shorthand(target) if target else ""


def hauptfeld(uebung: Exercise) -> FieldSpec | None:
    """Die Größe, die man am ehesten schnell eintippt: die erste Kennzahl, sonst das erste Feld."""
    spec = uebung.result_spec
    for key in spec.chart_metrics:
        if (f := spec.field_by_key(key)) is not None:
            return f
    return spec.fields[0] if spec.fields else None


def chip_text(feld: FieldSpec, wert: Any) -> str:
    """Satzfelder zeigen den rohen Wert („+15"), andere ihre Schreibweise („45°")."""
    return str(wert) if feld.type == FieldType.SET_LIST else format_wert(feld, wert)


def _kleines_feld(feld: FieldSpec) -> ft.TextField:
    """Schmales Feld für einen eigenen Wert neben den Chips."""
    return ft.TextField(
        width=86,
        height=40,
        dense=True,
        hint_text="Wert",
        suffix=ft.Text(feld.unit) if feld.unit in ("°", "kg", "m") else None,
        keyboard_type=ft.KeyboardType.NUMBER,
        border=ft.OutlineInputBorder(border_radius=10),
    )


def _zahlfeld(
    breite: int, label: str = "", hinweis: str = "", zeit: bool = False, wert: str = ""
) -> ft.TextField:
    """Ein Feld nur für Zahlen — mit Zahlentastatur (Ben, 14.10.2026).

    Zeiten bekommen die Tastatur für Uhrzeiten: Ziffern und „:“ — so geht
    ``90`` wie ``1:30``. Die Einheit steht als Beschriftung im Feld; ein
    Suffix zeigt Flutter erst beim Tippen, das leere Feld sagte nichts.
    """
    return ft.TextField(
        width=breite,
        height=44,
        dense=True,
        value=wert,
        label=label or None,
        # klein und mit wenig Rand — sonst bricht „Sätze“ im schmalen Feld um
        label_style=ft.TextStyle(size=12),
        content_padding=ft.Padding.symmetric(horizontal=8, vertical=10),
        hint_text=hinweis or None,
        keyboard_type=ft.KeyboardType.DATETIME if zeit else ft.KeyboardType.NUMBER,
        text_align=ft.TextAlign.CENTER,
        border=ft.OutlineInputBorder(border_radius=12),
    )


#: ``data`` des Kastens mit dem eigenen Wert (Sätze × Wert) unter den Chips einer Menge
EIGENER_WERT = "eigener_wert"


def _mit_linien(zeilen: list[ft.Control]) -> list[ft.Control]:
    """Die Mengen der Karte „Eintragen“, dezent getrennt: zwischen zweien eine feine Linie
    (Ben, 12.11.2026: „Die Bereiche brauchen mehr Trennung, aber dezent“)."""
    mit: list[ft.Control] = []
    for zeile in zeilen:
        if mit:
            mit.append(ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT))
        mit.append(zeile)
    return mit


def _zeigen(control: ft.Control) -> None:
    """Ein Control neu zeichnen — außerhalb einer laufenden App (Tests) ohne Fehler."""
    with contextlib.suppress(RuntimeError):
        control.update()


def _knopf(
    text: str, icon: ft.IconData, on_click: Callable[[], object], betont: bool = False
) -> ft.Control:
    klasse = ft.FilledButton if betont else ft.FilledTonalButton
    return klasse(
        content=ft.Row(tight=True, spacing=6, controls=[ft.Icon(icon, size=18), ft.Text(text)]),
        height=48,
        style=ft.ButtonStyle(shape=ECKEN, padding=ft.Padding.symmetric(horizontal=14)),
        on_click=on_click,
    )


def _umrandet(text: str, icon: ft.IconData, on_click: Callable[[], object]) -> ft.Control:
    """„Abschließen“/„Gemacht“ umrandet (Skizze C1): gefüllt sind nur Knöpfe, die Werte
    schreiben."""
    return ft.OutlinedButton(
        content=ft.Row(tight=True, spacing=6, controls=[ft.Icon(icon, size=18), ft.Text(text)]),
        height=48,
        style=ft.ButtonStyle(
            shape=ECKEN,
            side=ft.BorderSide(1, ft.Colors.PRIMARY),
            padding=ft.Padding.symmetric(horizontal=14),
        ),
        on_click=on_click,
    )


def _vom_timer(state: AppState, eintraege: list[SessionEntry]) -> set[str]:
    """Welche Einträge ein Timer schrieb (Übungs-Timer, Plan-Ablauf) — aus der Zeitleiste,
    einmal für den ganzen Tag statt je Block."""
    if state.einheiten is None or not eintraege:
        return set()
    return state.einheiten.eintraege_vom_timer([e.id for e in eintraege])


def plan_view(
    page: ft.Page,
    state: AppState,
    plan: Plan,
    bearbeiten: bool = False,
    basis: str | None = None,
    fertig: str = "/",
    einzel: bool = False,
    nachtrag: Nachtrag | None = None,
) -> ft.View:
    """Üben (`/plan/<id>`) oder Bearbeiten — oder eine einzelne Übung üben.

    Bearbeitet wird unter ``basis`` — `/plaene/<id>` aus der Planverwaltung,
    `/plan/<id>/bearbeiten` aus der Übungsansicht heraus. ``fertig`` ist das
    Ziel des Hakens oben rechts. Mit ``einzel`` ist ``plan`` ein
    `einzel_plan()`: Route `/training/<übung>`, Einträge ohne Plan. Mit ``nachtrag``
    (`views/nachtragen.py`) ist ``plan`` die eine Planübung — oder ein `einzel_plan` —
    für einen Nachtrag (`Nachtrag`).
    """
    if nachtrag is not None:
        route = nachtrag.route
    elif einzel:
        route = f"/training/{plan.items[0].exercise_id}"
    elif bearbeiten:
        route = basis or f"/plaene/{plan.id}"
    else:
        route = f"/plan/{plan.id}"
    if bearbeiten and not einzel and nachtrag is None and medien_stellen.abholen(state, plan):
        # Ein Stück aus Kamera, Rekorder oder Fotoauswahl hängt jetzt an seiner Stelle (Ben,
        # 19.11.2026) — die Ansicht zeigt den Plan, wie er nun in der Datenbank steht
        plan = state.plaene.laden(plan.id) or plan
    #: In welcher Session die Einträge landen — ``None`` = die planlose des Tages
    sitzungsplan = None if einzel else plan.id
    #: die fertige Ansicht — „Fertig“ fragt, was unter ihr liegt
    ansicht_halter: list[ft.View] = []

    def heute() -> date:
        """Der Tag beim Tippen, nicht beim Aufbau: Über Mitternacht offen gelassen (die
        Engine bleibt im Cache), landete ein Satz sonst im gestrigen Eintrag (D3). Beim
        Nachtragen der gewählte Tag."""
        return nachtrag.tag if nachtrag is not None else state.heute()

    def zur_zeit() -> contextlib.AbstractContextManager[None]:
        """Beim Nachtragen schreibt und fragt alles wie zur gewählten Zeit
        (`SessionRepo.zur_zeit`) — sonst jetzt."""
        return state.sitzungen.zur_zeit(nachtrag.zeit if nachtrag is not None else None)

    def stand_paare() -> list[tuple[SessionEntry, Any]]:
        """Die Einträge, die offen sein können: beim Nachtragen nur die mit dem gewählten
        Anfang — ein Nachtrag hängt sich nie an einen Eintrag von jetzt."""
        if nachtrag is None or nachtrag.zeit is None:
            return tages_paare
        return [(e, s) for e, s in tages_paare if e.started_at == nachtrag.zeit]

    #: Blöcke, die heute einen eigenen Eintrag angelegt haben (spätere Stelle einer
    #: Übung): Weitere Sätze gehen dorthin, nicht in noch einen Eintrag (D7)
    eigene: set[str] = set()
    #: Unter welchen Mengen „…“ den eigenen Wert zugeklappt hat — (Planübung, Feld).
    #: Sätze × Wert steht standardmäßig offen (Ben, 2.11.2026: „Ich brauche die manuellen
    #: Felder standardmäßig offen“); „…“ klappt sie zu und wieder auf
    frei_zu: set[tuple[str, str]] = set()
    #: Solange das Blatt nach dem Fokus offen ist: wie es sich neu füllt (`nach_fokus_zeigen`)
    blatt_fuellen: list[Callable[[], None]] = []
    #: Die Einträge des Tages mit ihrer Session — einmal gelesen; alles Weitere (Anzahl je
    #: Übung, offener Eintrag, Ziel eines Tipps, „vom Timer“) leitet sich daraus ab (N24)
    tages_paare = state.sitzungen.eintraege_am_tag(state.profil.id, heute())
    tages_eintraege = [e for e, _ in tages_paare]
    anzahl = anzahl_je_uebung(tages_eintraege)
    vom_timer = _vom_timer(state, tages_eintraege)
    #: Der letzte Eintrag je Übung, sobald einmal gefragt (`auspraegung_vorgabe`)
    letzte: dict[str, SessionEntry | None] = {}
    #: Was die laufenden Kapitel fragen (Ben, 17.12.2026): beim Üben lässt es sich eintragen,
    #: auch wenn die Übung den Parameter nicht hat (`core.kurse.gefragte_felder`) — die
    #: Übungen hier sind dann erweiterte Kopien, gespeichert wird nie aus ihnen
    gefragt = {} if bearbeiten else state.kurse.gefragte_felder(state.profil.id)
    katalog = {
        u.id: mit_feldern(u, gefragt.get(u.id, ()))
        for u in state.uebungen.alle(mit_archivierten=True)
    }
    #: Die wievielte Stelle ihrer Übung jede Planübung ist — und was heute erledigt ist
    stelle = vorkommen(plan.items)
    fertig_ids = erledigte(plan.items, anzahl)
    gemacht = len(fertig_ids)
    mehrfach = {i.exercise_id for i in plan.items if stelle[i.id] > 1}
    #: Die Nummer einer Planübung = ihre Stelle in der Liste, wie im Ablauf (Frage 5)
    nummern = ab.nummern([it.id for it in plan.items])
    # Mit Ablauf ist in der Liste nur frei, was keine noch nicht erfüllte Pflicht versperrt —
    # wie die Kapitel eines Kurses (Ben, 9.11.2026, P167/P168); Gesperrtes steht nur im
    # Gesamtplan-Blatt, mit Schloss und „frei nach …“
    ueben = not bearbeiten and nachtrag is None and not einzel
    #: Eine Übung für sich üben: eigene Anordnung (`components/einzel_seite.py`) — der
    #: Nachtrag einer Übung ohne Plan behält den Block
    einzeln = einzel and nachtrag is None and not bearbeiten
    #: Beim Üben im Plan dieselbe Seite wie in der Einzelübung (Ben, 14.12.2026: „Plan passt
    #: sich an Übung an“) — nur Bearbeiten und Nachtragen behalten den Block
    wie_einzeln = einzeln or ueben
    #: Kopf, Uhr-Zeile und Zählzeile der Einzelübung — fest über der Liste (`einzel_block`)
    einzel_kopf = ft.Container(
        padding=ft.Padding.only(left=einzel_seite.RAND, right=einzel_seite.RAND, top=8, bottom=8),
        visible=False,
    )
    sperre = plan_ablauf_ui.gesperrt(state, plan) if ueben else {}
    frei_items = [it for it in plan.items if it.id not in sperre]
    # Welche Übung der Block zeigt (7.11.2026): das einmalige Ziel („Weiter mit …“), sonst die
    # zuletzt gezeigte dieses Plans, sonst die erste heute offene, sonst die erste. Einzelübung
    # und Nachtrag haben genau einen Block und lassen die Wahl des Plans in Ruhe.
    ids = [item.id for item in frei_items]
    navigierbar = nachtrag is None and not einzel and not bearbeiten and len(ids) > 1
    if state.plan_ziel in ids and not bearbeiten and nachtrag is None:
        gezeigt_id: str | None = state.plan_ziel
        state.scroll_offsets.pop(route, None)  # die gemerkte Stelle gilt diesmal nicht
    elif navigierbar and state.plan_gezeigt.get(plan.id) in ids:
        gezeigt_id = state.plan_gezeigt[plan.id]
    else:
        gezeigt_id = next((i for i in ids if i not in fertig_ids), ids[0] if ids else None)
    state.plan_ziel = None  # gilt einmal
    if navigierbar and gezeigt_id is not None:
        state.plan_gezeigt[plan.id] = gezeigt_id

    # -- Handler ---------------------------------------------------------------

    def auffrischen() -> None:
        """Stand neu lesen und die Blöcke in derselben Liste ersetzen."""
        nonlocal anzahl, gemacht, tages_paare, tages_eintraege, vom_timer, fertig_ids
        tages_paare = state.sitzungen.eintraege_am_tag(state.profil.id, heute())
        tages_eintraege = [e for e, _ in tages_paare]
        anzahl = anzahl_je_uebung(tages_eintraege)
        vom_timer = _vom_timer(state, tages_eintraege)
        letzte.clear()
        fertig_ids = erledigte(plan.items, anzahl)
        gemacht = len(fertig_ids)
        if blatt_fuellen:
            # Das Blatt nach dem Fokus ist offen: Nur es füllt sich neu — die Liste darunter
            # folgt, wenn es zu ist (kein Umbau unter einem offenen Blatt)
            for fuellen in list(blatt_fuellen):
                fuellen()
            return
        stand.value = stand_text()
        liste.controls = listeninhalt()
        pfeile_auffrischen()
        page.update()

    def melden(uebung: Exercise, eintrag: SessionEntry) -> None:
        if not blatt_fuellen:  # im Blatt nach dem Fokus steht der Wert gleich in der Kachel
            text = eintrag.shorthand() if eintrag.result else "gemacht"
            page.show_dialog(ft.SnackBar(ft.Text(f"{uebung.name}: {text}")))
        auffrischen()

    def uebung_fuer(item: PlanItem) -> Exercise:
        """Die Übung, wie diese Planübung sie sieht — mit hergeholten Zusatzfeldern.

        Einträge bekommen so die erweiterte Spec als Kopie (`core.standards.plan_spec`).
        """
        return mit_plan_spec(item, katalog[item.exercise_id])

    def eigener_eintrag(item: PlanItem) -> bool:
        """Spätere Stelle einer Übung, die heute noch offen ist: neuer Eintrag statt anhängen —
        aber nur einmal je Block (`eigene`, `core.plaene.spaetere_stelle_offen`)."""
        return spaetere_stelle_offen(item, stelle, fertig_ids, eigene)

    def letzter_eintrag(uebung: Exercise) -> SessionEntry | None:
        """„Wie zuletzt“: der jüngste Eintrag der Übung — aus dem Tag, wenn sie heute dran
        war, sonst einmal je Auffrischen aus der Datenbank."""
        if uebung.id not in letzte:
            heutig = letzter_heute(tages_eintraege, uebung.id)
            letzte[uebung.id] = (
                heutig
                if heutig is not None
                else state.sitzungen.letzter_eintrag(state.profil.id, uebung.id)
            )
        return letzte[uebung.id]

    def vorgabe(item: PlanItem, uebung: Exercise) -> dict[str, Any]:
        """Gewählte Ausprägungen, sonst Ziel, sonst wie zuletzt (`core.plaene`)."""
        return auspraegung_vorgabe(
            state.auspraegung_wahl, item, uebung, lambda: letzter_eintrag(uebung)
        )

    def eigenen_gemerkt(item: PlanItem, neu: bool) -> None:
        if neu:
            eigene.add(item.id)

    def teilspec(item: PlanItem, uebung: Exercise) -> Any:
        """Die Spezifikation, beschränkt auf die Parameter, die der Plan anbietet."""
        return replace(uebung.result_spec, fields=aktive_felder(item, uebung))

    def kontext(item: PlanItem, uebung: Exercise) -> dict[str, Any]:
        """Die gewählte Ausführung — beim ersten Aufbau wie der offene Eintrag, wenn es
        einen gibt (die Chips zeigen seinen Zustand), sonst `auspraegung_vorgabe`."""
        if item.id not in state.auspraegung_wahl:
            offen = stand_im_plan(
                stand_paare(), uebung, sitzungsplan, {}, jetzt(), state.sitzungen.offen_min
            ).offen
            if offen is not None:
                felder = kontextfelder(teilspec(item, uebung))
                state.auspraegung_wahl[item.id] = {
                    f.key: offen.result[f.key]
                    for f in felder
                    if not ist_leer(offen.result.get(f.key))
                }
        return vorgabe(item, uebung)

    def stand_fuer(item: PlanItem, uebung: Exercise, frisch: bool = False) -> offene.Stand:
        """Offener Eintrag und ob er markiert ist (`core.eintraege`). Die spätere Stelle einer
        Mehrfachübung beginnt immer neu — dort ist nichts markiert.

        Beim Aufbau aus den gelesenen Einträgen des Tages (`core.plaene.stand_im_plan`);
        wer gleich schreibt, fragt mit ``frisch`` die Datenbank — dieselbe Regel.
        """
        if eigener_eintrag(item):
            return offene.Stand(None, offene.KEINER)
        if frisch:
            with zur_zeit():
                return state.sitzungen.stand(
                    state.profil.id, uebung, heute(), sitzungsplan, kontext(item, uebung)
                )
        return stand_im_plan(
            stand_paare(),
            uebung,
            sitzungsplan,
            kontext(item, uebung),
            jetzt(),
            state.sitzungen.offen_min,
        )

    def kontext_text(uebung: Exercise, werte: dict[str, Any]) -> str:
        """„10 kg · links“ — die Ausprägungen in ``werte``."""
        return " · ".join(
            format_wert(f, werte[f.key])
            for f in kontextfelder(uebung.result_spec)
            if not ist_leer(werte.get(f.key))
        )

    def grenze_frei(item: PlanItem) -> bool:
        """Darf die Leistung den Abschnitt der Übung in der Aufnahme beginnen und beenden?
        Nicht, wenn ihre Uhr läuft — die klammert schon (`ui.marken`)."""
        return laufende(state, katalog[item.exercise_id], None if einzel else item) is None

    def ziel_frei(item: PlanItem) -> dict[str, Any]:
        """Das Ziel ohne Ausprägungen (`core.plaene.ziel_ohne_kontext`)."""
        return ziel_ohne_kontext(item, uebung_fuer(item))

    def noch_offen(item: PlanItem, uebung: Exercise) -> bool:
        """Ist von dieser Übung noch ein Eintrag offen (andere Ausführung)? Dann läuft ihr
        Abschnitt in der Aufnahme weiter — einer je Übung, nicht je Eintrag (21.10.2026)."""
        return bool(stand_fuer(item, uebung, frisch=True).alle_offenen)

    def eintragen(item: PlanItem, result: dict[str, Any]) -> None:
        """„Gemacht“, „Wie geplant“, ein Einzelwert: ein fertiger, geschlossener Eintrag —
        ein noch offener derselben Übung und Ausführung wird dabei geschlossen
        (`eintrag_fertig`)."""
        uebung = uebung_fuer(item)
        session = state.sitzungen.session_fuer(state.profil.id, sitzungsplan, heute())
        with zur_zeit():
            eintrag = state.sitzungen.eintrag_fertig(session, uebung, result, tag=heute())
        if nachtrag is None:  # Ein Nachtrag ist vorbei — keine Marke in einer Aufnahme
            marken.abschluss(
                state,
                uebung,
                eintrag,
                grenze=grenze_frei(item) and not noch_offen(item, uebung),
                auspraegung=kontext_text(uebung, eintrag.result),
            )
        melden(uebung, eintrag)

    def gezaehlt_abhaken(item: PlanItem) -> SessionEntry | None:
        """Zählt der Sensor gerade bei dieser Übung, endet das Zählen jetzt als „abgehakt“:
        Die Wiederholungen stehen dann schon im offenen Eintrag (Leitentscheidung 7,
        `ui.uebung_lauf.zaehlen_beenden`) — das Abhaken schließt ihn, statt einen zweiten
        Stempel „gemacht“ anzulegen. Der Eintrag liegt hier, in diesem Plan (ohne Plan auf der
        Übungsseite), auch wenn das Zählen anderswo begann (``ort``). ``None``: es zählte
        nichts (oder nichts wurde gezählt)."""
        if nachtrag is not None:
            return None
        planuebung = None if einzel else item.id
        return uebung_lauf.zaehlen_beenden(
            state, item.exercise_id, planuebung, ENDE_ABGEHAKT, ort=(sitzungsplan, planuebung)
        )

    def gezaehlt_schliessen(
        item: PlanItem, gezaehlt: SessionEntry, werte: dict[str, Any] | None = None
    ) -> None:
        """Den Eintrag mit den gezählten Wiederholungen schließen — mit Marke wie „Gemacht“;
        ``werte`` (der Wert eines Chips) kommen dabei dazu."""
        uebung = uebung_fuer(item)
        eintrag = state.sitzungen.eintrag_schliessen(gezaehlt.id, werte=werte, uebung=uebung)
        marken.abschluss(
            state,
            uebung,
            eintrag,
            grenze=grenze_frei(item) and not noch_offen(item, uebung),
            auspraegung=kontext_text(uebung, eintrag.result),
        )
        melden(uebung, eintrag)

    def nur_stempel(e: SessionEntry | None) -> bool:
        """Hat der Eintrag nichts außer dem Stempel „gemacht“ (keine Leistung, keine Notiz)?"""
        return e is not None and not ist_leistung(e) and not (e.note or "").strip()

    def abschliesser(item: PlanItem) -> Callable[[], None]:
        """„Abschließen“: der markierte Eintrag bekommt sein Ende — und eine Marke. Für einen
        Eintrag, der nur ein Stempel ist, ist das „Gemacht“ (Ben, 28.10.2026)."""

        def handler() -> None:
            if (gezaehlt := gezaehlt_abhaken(item)) is not None:
                gezaehlt_schliessen(item, gezaehlt)
                return
            uebung = uebung_fuer(item)
            ziel = stand_fuer(item, uebung, frisch=True).ziel
            if ziel is None:
                return
            stempel = nur_stempel(ziel)
            with zur_zeit():
                eintrag = state.sitzungen.eintrag_schliessen(ziel.id)
            if nachtrag is None:
                marken.abschluss(
                    state,
                    uebung,
                    eintrag,
                    grenze=grenze_frei(item) and not noch_offen(item, uebung),
                    auspraegung=kontext_text(uebung, eintrag.result),
                )
            page.show_dialog(
                ft.SnackBar(ft.Text(f"{uebung.name}: {'gemacht' if stempel else 'abgeschlossen'}"))
            )
            auffrischen()

        return handler

    def sensor_zaehlt(item: PlanItem, feld: FieldSpec) -> bool:
        """Zählt der Sensor gerade in dieses Feld? Dann keine Eingabe von Hand (P122, Plan
        §4.4: „die Person korrigiert höchstens mit ±1“; beides zugleich nur im Diagnosemodus,
        `zaehl_stand.zaehlt_der_sensor`)."""
        planuebung = None if einzel else item.id
        return nachtrag is None and zaehl_stand.zaehlt_der_sensor(
            state, item.exercise_id, planuebung, feld.key
        )

    def anhaengen(item: PlanItem, feld: FieldSpec, werte: list[float]) -> None:
        if sensor_zaehlt(item, feld):
            # Ein Knopf von vor dem Tipp auf „Wdh. zählen“ — sonst stünden zwei Werte für
            # einen Satz im Eintrag (der von Hand und der gezählte)
            page.show_dialog(ft.SnackBar(ft.Text(SENSOR_ZAEHLT)))
            return
        planuebung = None if einzel else item.id
        # Diagnosemodus (beide zählen): Sätze davor, die nur der Sensor zählte, kommen zuerst
        # ins Tagebuch — mit der Uhr stünde der Chip sonst vor ihnen
        vorab: list[float] = []
        if nachtrag is None:
            vorab = [
                float(w)
                for w in uebung_lauf.vor_dem_satz_von_hand(
                    state, item.exercise_id, planuebung, feld.key
                )
            ]
        uebung = uebung_fuer(item)
        session = state.sitzungen.session_fuer(state.profil.id, sitzungsplan, heute())
        eintrag = None
        neu = eigener_eintrag(item)
        eigenen_gemerkt(item, neu)
        # Der erste Satz des Eintrags beginnt seinen Abschnitt in der Aufnahme (`ui.marken`) —
        # außer ein anderer Eintrag der Übung ist noch offen: dann läuft der Abschnitt schon
        st = None if neu else stand_fuer(item, uebung, frisch=True)
        ziel = st.ziel if st is not None else None
        erster = (ziel is None or not mengen(ziel.spec_snapshot, ziel.result)) and not (
            st is not None and st.andere
        )
        for i, wert in enumerate([*vorab, *werte]):
            gezaehlt = i < len(vorab)  # ein Satz des Sensors, vor dem Chip eingetragen
            with zur_zeit():
                eintrag = state.sitzungen.satz_anhaengen(
                    session, uebung, feld.key, wert, heute(), kontext(item, uebung), neu=neu
                )
            if nachtrag is None:
                # Seine Zeile ``satz`` und sein Vergleich stehen schon im Mitschnitt
                with zaehl_stand.zaehl_notizen(state) if gezaehlt else contextlib.nullcontext():
                    marken.leistung(
                        state,
                        uebung,
                        eintrag,
                        feld.key,
                        wert,
                        erster=erster,
                        grenze=grenze_frei(item),
                        auspraegung=kontext_text(uebung, eintrag.result),
                    )
                if not gezaehlt:
                    # Diagnosemodus (beide zählen): Der Satz von Hand ist der des Sensors — der
                    # endet hier und kommt am Ende nicht noch einmal hinein (sonst stand jeder
                    # Satz doppelt da). Je Wert: „2 × 6“ sind zwei Sätze, nicht einer
                    zaehl_stand.von_hand_eingetragen(state, item.exercise_id, planuebung, feld.key)
            neu = erster = False
        if eintrag is not None:
            melden(uebung, eintrag)

    def erlediger(item: PlanItem) -> Callable[[], None]:
        def handler() -> None:
            if (gezaehlt := gezaehlt_abhaken(item)) is not None:
                gezaehlt_schliessen(item, gezaehlt)
                return
            eintragen(item, kontext(item, uebung_fuer(item)))

        return handler

    def ziel_erlediger(item: PlanItem) -> Callable[[], None]:
        """„Wie geplant“ — zählte der Sensor, gilt, was er zählte (P122: entweder die Person
        oder der Sensor), nicht noch einmal das Ziel."""

        def handler() -> None:
            if (gezaehlt := gezaehlt_abhaken(item)) is not None:
                gezaehlt_schliessen(item, gezaehlt)
                return
            eintragen(
                item,
                {**ziel_frei(item), **kontext(item, uebung_fuer(item))},
            )

        return handler

    def wert_setzer(item: PlanItem, feld: FieldSpec, wert: Any) -> None:
        """Skala & Co.: in den heutigen Eintrag der Übung, nicht in einen eigenen."""
        uebung = uebung_fuer(item)
        session = state.sitzungen.session_fuer(state.profil.id, sitzungsplan, heute())
        neu = eigener_eintrag(item)
        eigenen_gemerkt(item, neu)
        with zur_zeit():
            eintrag = state.sitzungen.wert_setzen(
                session, uebung, feld.key, wert, heute(), kontext(item, uebung), neu=neu
            )
        melden(uebung, eintrag)

    def chip_erlediger(item: PlanItem, feld: FieldSpec, wert: Any) -> Callable[[], None]:
        """Ein Chip: ein Satz (Satzliste), ein Wert in den Eintrag (Beiwerk) — oder abhaken mit
        diesem Wert (Strecke, Dauer, Auswahl …). Zählt dabei der Sensor, endet das Zählen als
        „abgehakt“ wie bei „Gemacht“; der Wert kommt zu den Wiederholungen in denselben
        Eintrag, der dann schließt (P122: was der Sensor zählte, gilt — nicht noch das Ziel)."""

        def handler() -> None:
            if feld.type == FieldType.SET_LIST:
                anhaengen(item, feld, [float(wert)])
            elif rolle(feld) == BEIWERK:
                wert_setzer(item, feld, wert)
            elif (gezaehlt := gezaehlt_abhaken(item)) is not None:
                gezaehlt_schliessen(item, gezaehlt, {feld.key: wert})
            else:
                zusatz = kontext(item, uebung_fuer(item))
                eintragen(item, {**ziel_frei(item), **zusatz, feld.key: wert})

        return handler

    def auspraegung_setzen(item: PlanItem, key: str, wert: Any) -> None:
        """Eine Ausprägung wählen — ``None`` hebt die Wahl auf."""
        gewaehlt = state.auspraegung_wahl.setdefault(item.id, {})
        if wert is None:
            gewaehlt.pop(key, None)
        else:
            gewaehlt[key] = wert
        auffrischen()

    def variante_waehler(item: PlanItem) -> Callable[[str], None]:
        """Die Variantenzeile: ein Tipp wählt, ein zweiter heißt „ohne“ (Skizze A3).

        Ist ein Eintrag markiert, der **noch keine Variante** hat (Luft anhalten mit
        Stoppuhr-Zeiten, dann fällt einem die Variante ein), nimmt er sie an — wie über das
        Etikett (Ben, 28.10.2026: „nachträglich eine Variante setzen klappt beim Edit in der
        Übung selbst nicht“). Hat er schon eine, beginnt der nächste Wert wie bisher einen
        neuen Eintrag (P57: kurz +30, lang +15 sind zwei Einträge)."""

        def handler(name: str) -> None:
            if name:
                uebung = uebung_fuer(item)
                ziel = stand_fuer(item, uebung, frisch=True).ziel
                if ziel is not None and not var.von(ziel.result):
                    with zur_zeit():
                        state.sitzungen.variante_setzen(ziel.id, katalog[item.exercise_id], name)
            auspraegung_setzen(item, var.VARIANTE, name or None)

        return handler

    def ausfuehrung_waehler(
        item: PlanItem, uebung: Exercise, e: SessionEntry
    ) -> Callable[[], None]:
        """Tipp auf einen offenen Eintrag anderer Ausführung: sie wählen — dann ist er markiert
        und die nächsten Tipps gehen dorthin (Skizze A3: „Tippen wählt lang“)."""

        def handler() -> None:
            felder = [f.key for f in kontextfelder(teilspec(item, uebung))]
            state.auspraegung_wahl[item.id] = offene.ausfuehrung(e, felder)
            auffrischen()

        return handler

    def variante_blatt_oeffner(item: PlanItem) -> Callable[[], None]:
        """Das Etikett-Symbol neben „Notiz“ (Ben, 21.10.2026; Skizzen A1, A2, D5): die Variante
        des markierten Eintrags setzen — ohne markierten die für den nächsten — oder eine neue
        anlegen, die in der Übung gespeichert wird."""

        def handler() -> None:
            uebung = uebung_fuer(item)
            st = stand_fuer(item, uebung, frisch=True)
            ziel = st.ziel
            gewaehlt = (
                var.von(ziel.result)
                if ziel is not None
                else str(kontext(item, uebung).get(var.VARIANTE) or "")
            )
            if ziel is not None:
                von = ziel.started_at.astimezone() if ziel.started_at else None
                werte = ziel.shorthand() if ziel.result else ""
                teile = [t for t in (f"seit {von:%H:%M}" if von else "", werte) if t]
                hinweis = (
                    f"Gilt für den offenen Eintrag ({' · '.join(teile)}) und alles, "
                    "was danach kommt."
                    if teile
                    else "Gilt für den offenen Eintrag und alles, was danach kommt."
                )
            else:
                hinweis = "Gilt für den nächsten Eintrag."

            def waehlen(name: str) -> None:
                aktuell = katalog[item.exercise_id]
                if ziel is not None:
                    with zur_zeit():
                        state.sitzungen.variante_setzen(ziel.id, aktuell, name)
                auspraegung_setzen(item, var.VARIANTE, name or None)

            def neu(name: str) -> None:
                # Aus der Datenbank, nicht aus `katalog`: dort stehen auch die gefragten Felder
                aktuell = state.uebungen.laden(item.exercise_id) or katalog[item.exercise_id]
                liste = [*var.varianten(aktuell.result_spec), var.Variante(name)]
                gespeichert = replace(
                    aktuell, result_spec=var.mit_varianten(aktuell.result_spec, liste)
                )
                state.uebungen.speichern(gespeichert)
                katalog[gespeichert.id] = mit_feldern(gespeichert, gefragt.get(gespeichert.id, ()))
                waehlen(name)
                page.show_dialog(
                    ft.SnackBar(ft.Text(f"{aktuell.name}: Variante „{name}“ angelegt"))
                )

            page.show_dialog(
                varianten_blatt(
                    uebung.name,
                    var.varianten(katalog[item.exercise_id].result_spec),
                    gewaehlt,
                    hinweis=hinweis,
                    auf_wahl=waehlen,
                    auf_neu=neu,
                    # Zur Übungsseite wie das i (P79) — bearbeitet wird von dort aus
                    auf_bearbeiten=oeffner(info_route(item)),
                )
            )

        return handler

    def eigener_wert_fragen(item: PlanItem, feld: FieldSpec) -> None:
        """„…“ in einer Ausprägung (Skizze C1): ein eigener Wert (52°) — gilt wie ein
        angetippter Chip und steht danach als Segment in der Reihe."""
        eingabe = _kleines_feld(feld)
        eingabe.width = 140
        eingabe.autofocus = True
        nachher = Nachher()

        def uebernehmen(_e: object = None) -> None:
            wert = einzelwert_lesen(feld, eingabe.value or "")
            if wert is None:
                eingabe.error = "?"
                _zeigen(eingabe)
                return
            nachher.danach(lambda: auspraegung_setzen(item, feld.key, wert))
            schliessen(dialog)

        def abbrechen(_e: object = None) -> None:
            nachher.danach(auffrischen)  # die Segmente zeigen wieder die alte Wahl
            schliessen(dialog)

        eingabe.on_submit = uebernehmen
        dialog: ft.AlertDialog = ft.AlertDialog(
            title=ft.Text(f"{basis_label(feld)}: eigener Wert"),
            content=eingabe,
            on_dismiss=nachher.bei_schliessen,
            actions=[
                ft.TextButton("Abbrechen", on_click=abbrechen),
                ft.FilledButton("Übernehmen", icon=ft.Icons.CHECK, on_click=uebernehmen),
            ],
        )
        page.show_dialog(dialog)

    def satz_erlediger(
        item: PlanItem, feld: FieldSpec, anzahl_feld: ft.TextField, wert_feld: ft.TextField
    ) -> Callable[[], None]:
        """Sätze × Wert — hängt an den heutigen Eintrag an wie die Chips („+15“).

        Leere Sätze heißen einer. Zeiten nehmen ``45`` wie ``1:30``.
        """

        def handler() -> None:
            text = (wert_feld.value or "").strip()
            wert = einzelwert_lesen(feld, text)
            n_text = (anzahl_feld.value or "").strip()
            anzahl = parse_anzahl(n_text) if n_text else 1
            wert_feld.error = None if wert is not None and wert > 0 else "Wert?"
            anzahl_feld.error = None if anzahl is not None else f"1–{MAX_SAETZE}"
            if wert_feld.error or anzahl_feld.error or wert is None or anzahl is None:
                page.update()
                return
            anhaengen(item, feld, [float(wert)] * anzahl)

        return handler

    def summen_erlediger(
        item: PlanItem, feld: FieldSpec, wert_feld: ft.TextField
    ) -> Callable[[], None]:
        """Ohne Sätze: eine Zahl, die zum heutigen Eintrag dazukommt („+263“)."""

        def handler() -> None:
            wert = einzelwert_lesen(feld, (wert_feld.value or "").strip())
            wert_feld.error = None if wert is not None and wert > 0 else "Wert?"
            if wert_feld.error or wert is None:
                page.update()
                return
            anhaengen(item, feld, [float(wert)])

        return handler

    def wert_erlediger(
        item: PlanItem, feld: FieldSpec, eingabe: ft.TextField
    ) -> Callable[[], None]:
        """Ein Einzelwert (Zeit, Strecke …): ein Eintrag, dazu das übrige Ziel."""

        def handler() -> None:
            wert = einzelwert_lesen(feld, eingabe.value or "")
            if wert is None:
                eingabe.error = "Wert?" if not (eingabe.value or "").strip() else "Ungültig"
                page.update()
                return
            zusatz = kontext(item, uebung_fuer(item))
            eintragen(item, {**ziel_frei(item), **zusatz, feld.key: wert})

        return handler

    def oeffner(pfad: str) -> Callable[[], object]:
        async def handler() -> None:
            await page.push_route(pfad)

        return handler

    def entferner(item: PlanItem) -> Callable[[], None]:
        def handler() -> None:
            jetzt = state.plaene.laden(plan.id)
            if (
                jetzt is not None
                and jetzt.ablauf.an
                and not ab.folgt_der_liste(
                    jetzt.ablauf, [(it.id, it.bedingung) for it in jetzt.items]
                )
            ):
                # Mitten in einer Reihe des eigenen Ablaufs: Lücke schließen oder Nachfolgereihe
                # (Frage 4) — folgt der Ablauf der Liste, schließt er sich von selbst
                entfernen_fragen(page, state, plan.id, item.id, state.neu_zeichnen)
                return
            state.plaene.uebung_entfernen(item.id)
            page.show_dialog(ft.SnackBar(ft.Text("Aus dem Plan entfernt — Einträge bleiben.")))
            state.neu_zeichnen()

        return handler

    def ordnen(item_ids: list[str]) -> None:
        state.plaene.reihenfolge_setzen(plan.id, item_ids)
        state.neu_zeichnen()

    def schieber(index: int, richtung: int) -> Callable[[], None]:
        """Pfeil hoch/runter: eine Stelle weiter — für kurze Wege genauer als Ziehen."""

        def handler() -> None:
            ordnen(verschoben([i.id for i in plan.items], index, index + richtung))

        return handler

    def gezogen(e: ft.OnReorderEvent) -> None:
        if e.old_index is None or e.new_index is None or e.old_index == e.new_index:
            return
        ordnen(verschoben([i.id for i in plan.items], e.old_index, e.new_index))

    async def modus_wechseln() -> None:
        if not bearbeiten:
            await page.push_route(f"/plan/{plan.id}/bearbeiten")
            return
        # „Fertig“: dorthin, woher man kam — aus der Übung oder dem Kurs wieder dorthin,
        # nicht immer auf „Heute“ (`ui/navigation.py`); ohne Stapel (Tests) ``fertig``
        ansicht = ansicht_halter[0] if ansicht_halter else None
        ziel = zurueck_ziel(page, ansicht) if ansicht in page.views else fertig
        await page.push_route(ziel)

    def aktiv_wechseln(e: ft.Event[ft.Switch]) -> None:
        state.plaene.aktiv_setzen(plan.id, bool(e.control.value))
        state.neu_zeichnen()

    def tag_schalter(tag_nr: int) -> Callable[[], None]:
        def handler() -> None:
            state.plaene.wochentage_setzen(plan.id, sorted(set(plan.wochentage) ^ {tag_nr}))
            state.neu_zeichnen()

        return handler

    #: Der getippte, noch nicht gespeicherte Planname — die Systemtaste Zurück mit Fokus im
    #: Feld löst kein ``on_blur`` aus, das die Ansicht noch erreicht (N108): Der Routenaufbau
    #: und der Weg in den Hintergrund speichern ihn über `AppState.vor_dem_verlassen`
    name_getippt: dict[str, str] = {}
    name_schluessel = f"planname:{plan.id}"

    def name_sichern() -> None:
        name = name_getippt.pop("name", "").strip()
        if name and name != plan.name:
            state.plaene.umbenennen(plan.id, name)

    def name_geaendert(e: ft.Event[ft.TextField]) -> None:
        ohne_auto_update()  # nur merken — kein Vergleich der ganzen Seite je Buchstabe
        name_getippt["name"] = e.control.value or ""
        state.vor_dem_verlassen[name_schluessel] = name_sichern

    def umbenennen(e: ft.Event[ft.TextField]) -> None:
        name_getippt.clear()
        if state.vor_dem_verlassen.get(name_schluessel) == name_sichern:
            del state.vor_dem_verlassen[name_schluessel]
        name = (e.control.value or "").strip()
        if name and name != plan.name:
            state.plaene.umbenennen(plan.id, name)
            state.neu_zeichnen()

    def loeschen_fragen() -> None:
        page.show_dialog(dialog)

    def abbrechen() -> None:
        obersten_schliessen(page)

    nachher = Nachher()  # Routenwechsel erst, wenn der Dialog zu ist (`components/dialoge.py`)

    async def zum_papierkorb() -> None:
        await page.push_route("/papierkorb")

    def loeschen() -> None:
        state.plaene.loeschen(plan.id)
        nachher.danach(lambda: page.push_route("/"))
        obersten_schliessen(page)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(f"Plan „{plan.name}“ liegt im Papierkorb — Einträge bleiben."),
                # Ein Weg statt einer Wegbeschreibung (P79)
                action=ft.SnackBarAction("Papierkorb", on_click=zum_papierkorb),
            )
        )

    dialog = ft.AlertDialog(
        modal=True,
        on_dismiss=nachher.bei_schliessen,
        title=ft.Text("Plan löschen?"),
        content=ft.Text(
            "Der Plan kommt in den Papierkorb und lässt sich von dort wiederherstellen. "
            "Alles, was du damit dokumentiert hast, bleibt."
        ),
        actions=[
            ft.TextButton("Abbrechen", on_click=abbrechen),
            ft.FilledButton("Löschen", on_click=loeschen),
        ],
    )

    # -- Blöcke ----------------------------------------------------------------
    # Ein Block (Ben, 14.10.2026): oben betont, was heute geleistet ist; darunter
    # die Knöpfe; dann, abgesetzt unter „EINTRAGEN“, je Parameter ein umrandeter
    # Abschnitt mit Überschrift — man sieht, wo etwas anfängt und aufhört.

    def geleistet_tafel(uebung: Exercise, item: PlanItem, st: offene.Stand) -> ft.Control:
        """Was heute schon da ist — **Einträge statt Bündel** (Ben, 19.10.2026, Skizze A1).

        Jeder Eintrag eine Zeile: Zeit, Ausprägung, die Werte groß, die Notiz kursiv. Der
        **offene** Eintrag ist markiert (Rand, „offen seit 10:07“) — dorthin geht der nächste
        Tipp; passt die gewählte Ausführung nicht, steht er ohne Markierung da. Ein Tipp auf
        einen geschlossenen Eintrag bietet „Wieder öffnen“ (`eintrag_blatt`), auf den offenen
        das Leistungen-Blatt. Das „i“ erklärt die Regel (`OFFEN_ERKLAERUNG`).

        Der jüngste Eintrag steht oben (Ben, 12.11.2026, P190) — im Plan wie in der
        Einzelübung („Plan an Einzelübung angleichen“).
        """
        eigene = sorted(
            (e for e in tages_eintraege if e.exercise_id == uebung.id),
            key=lambda e: (e.started_at is None, e.started_at),
        )
        mit_zeit = [e for e in eigene if e.started_at is not None]
        eigene = [*reversed(mit_zeit), *(e for e in eigene if e.started_at is None)]
        aufnahme = marken.aufnahme_laeuft(state)
        inhalt: list[ft.Control] = [
            eintrag_zeile(e, uebung, item, st, e.id in vom_timer, aufnahme) for e in eigene
        ]
        # Je Variante, was heute zusammenkam (Skizze A3) — getrennt gezählt
        if summen := je_variante(eigene):
            inhalt.insert(
                0,
                ft.Row(
                    wrap=True,
                    spacing=6,
                    run_spacing=4,
                    controls=[
                        ft.Container(
                            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                            border_radius=6,
                            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                            content=ft.Text(
                                spans=[
                                    ft.TextSpan(
                                        text=name, style=ft.TextStyle(weight=ft.FontWeight.W_600)
                                    ),
                                    ft.TextSpan(text=f" {text}"),
                                ],
                                size=12,
                            ),
                        )
                        for name, text in summen
                    ],
                ),
            )
        # Spätere Stelle einer doppelten Übung: Was dasteht, stammt von früher am Tag
        if inhalt and uebung.id in mehrfach and item.id not in fertig_ids:
            titel = f"HEUTE BISHER — DAS {stelle[item.id]}. MAL STEHT NOCH AUS"
        elif heute() != state.heute():  # Nachtrag an einem vergangenen Tag
            titel = (
                f"AM {heute():%d.%m.} GELEISTET"
                if inhalt
                else f"Am {heute():%d.%m.} noch nichts eingetragen"
            )
        else:
            titel = "HEUTE GELEISTET" if inhalt else "Heute noch nichts eingetragen"
        kopf_teile: list[ft.Control] = [
            ft.Text(
                titel,
                size=11,
                weight=ft.FontWeight.BOLD if inhalt else None,
                opacity=0.65 if inhalt else 0.55,
            ),
            ft.IconButton(
                ft.Icons.INFO_OUTLINE,
                icon_size=16,
                tooltip="Wohin geht der nächste Tipp?",
                on_click=erklaerung_zeigen,
            ),
            ft.Container(expand=True),
        ]
        if inhalt:
            kopf_teile.append(
                ft.TextButton(
                    "Bearbeiten",
                    icon=ft.Icons.EDIT_OUTLINED,
                    tooltip=LEISTUNGEN_TIPP,
                    on_click=leistungen_zeigen(uebung),
                )
            )
        kopf = ft.Row(
            spacing=2, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=kopf_teile
        )
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            border_radius=12,
            bgcolor=ft.Colors.SURFACE,
            # Gestreckt: jede Zeile ist auf voller Breite antippbar
            content=ft.Column(
                spacing=6,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[kopf, *inhalt],
            ),
        )

    def erklaerung_zeigen() -> None:
        dialog: ft.AlertDialog = ft.AlertDialog(
            title=ft.Text("Wohin geht der nächste Tipp?"),
            content=ft.Markdown(OFFEN_ERKLAERUNG),
            actions=[ft.TextButton("Verstanden", on_click=lambda: schliessen(dialog))],
        )
        page.show_dialog(dialog)

    def eintrag_zeile(
        e: SessionEntry,
        uebung: Exercise,
        item: PlanItem,
        st: offene.Stand,
        vom_timer: bool,
        aufnahme: bool,
    ) -> ft.Control:
        """Eine Zeile je Eintrag — markiert, offen ohne Markierung (andere Ausführung, ein
        Tipp wählt sie) oder geschlossen."""
        b = buendeln([e])[0]
        zeilen = b.parameter_zeilen()
        offen_ist = any(x.id == e.id for x in st.alle_offenen)
        markiert = (
            offen_ist
            and st.zustand == offene.MARKIERT
            and st.offen is not None
            and st.offen.id == e.id
        )
        von = e.started_at.astimezone() if e.started_at else None
        bis = e.ended_at.astimezone() if e.ended_at else None
        if offen_ist and nachtrag is not None and nachtrag.zeit is not None:
            # Offen ist hier nur, was um die gewählte Zeit nachgetragen wird (Skizze G1)
            zeit = f"{von:%H:%M}" if von else ""
            status = "NACHTRAG" if markiert else "Nachtrag · Tippen wählt"
        elif offen_ist:
            zeit = f"seit {von:%H:%M}" if von else ""
            status = "OFFEN" if markiert else "offen · Tippen wählt"
        else:
            zeit = f"{von:%H:%M}–{bis:%H:%M}" if von and bis else f"{von:%H:%M}" if von else ""
            # „vom Timer, 10:07“ (Ben, 17.10.2026; Skizze 12) — wann der Lauf begann
            status = (
                vom_timer_text([e.started_at] if e.started_at else [])
                if vom_timer
                else "zu"
                if bis
                else "zu · Zeitabstand"
            )
        kopf_text = " · ".join(t for t in (zeit, b.auspraegung_text()) if t)
        kopf: list[ft.Control] = [
            ft.Text(kopf_text, size=12, opacity=0.75, expand=True),
            ft.Text(
                status,
                size=11,
                weight=ft.FontWeight.W_700 if markiert else None,
                opacity=1.0 if markiert else 0.6,
            ),
        ]
        if markiert and aufnahme:
            kopf.append(
                ft.Icon(
                    ft.Icons.FAVORITE,
                    size=14,
                    color=ft.Colors.ERROR,
                    tooltip="Marken gehen in die laufende Aufnahme",
                )
            )
        werte: ft.Control = (
            wert_leiste(zeilen) if zeilen else ft.Text("Abgehakt", size=13, opacity=0.7)
        )
        teile: list[ft.Control] = [
            ft.Row(spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=kopf),
            werte,
        ]
        if e.note:
            teile.append(ft.Text(f"„{e.note}“", size=12, italic=True, opacity=0.75))
        if markiert:
            teile.append(ft.Text("Tipps gehen hierhin", size=11, opacity=0.7))
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            border_radius=10,
            ink=True,
            bgcolor=ft.Colors.PRIMARY_CONTAINER
            if markiert
            else ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border=ft.Border.all(2, ft.Colors.PRIMARY)
            if markiert
            else ft.Border.all(1, ft.Colors.OUTLINE_VARIANT)
            if offen_ist
            else None,
            tooltip=LEISTUNGEN_TIPP if markiert else WAEHLEN_TIPP if offen_ist else EINTRAG_TIPP,
            on_click=leistungen_zeigen(uebung)
            if markiert
            else ausfuehrung_waehler(item, uebung, e)
            if offen_ist
            else eintrag_blatt_oeffner(e, uebung),
            content=ft.Column(spacing=4, controls=teile),
        )

    def eintrag_blatt_oeffner(e: SessionEntry, uebung: Exercise) -> Callable[[], None]:
        """Ein geschlossener Eintrag (Skizze A4): wieder öffnen, bearbeiten, löschen."""

        def handler() -> None:
            page.show_dialog(eintrag_blatt(e, uebung))

        return handler

    def eintrag_blatt(e: SessionEntry, uebung: Exercise) -> ft.BottomSheet:
        b = buendeln([e])[0]
        von = e.started_at.astimezone() if e.started_at else None
        bis = e.ended_at.astimezone() if e.ended_at else None
        zeit = f"{von:%H:%M}–{bis:%H:%M}" if von and bis else f"{von:%H:%M}" if von else ""
        werte = " · ".join(
            t for t in (b.auspraegung_text(), b.leistung_text() or b.einzelwerte_text()) if t
        )
        if e.ended_at is None:
            zuletzt = offene.letzte_aenderung(e)
            vor = int((jetzt() - zuletzt).total_seconds() // 60) if zuletzt else 0
            grund = (
                f"Vor {vor} min zuletzt geändert — länger als {state.eintrag_offen_min()} min "
                "ohne Satz (Zeitabstand, Einstellungen → Übungen)."
            )
        else:
            grund = f"Abgeschlossen um {bis:%H:%M}." if bis else "Abgeschlossen."
        nachher = Nachher()

        def wieder_oeffnen() -> None:
            with zur_zeit():
                state.sitzungen.eintrag_oeffnen(e.id)
            # Die Chips folgen dem wieder offenen Eintrag
            for item in plan.items:
                if item.exercise_id == uebung.id:
                    state.auspraegung_wahl.pop(item.id, None)
            nachher.danach(
                lambda: page.show_dialog(ft.SnackBar(ft.Text(f"{uebung.name}: wieder offen")))
            )
            nachher.danach(auffrischen)
            schliessen(blatt)

        def bearbeiten() -> None:
            nachher.danach(leistungen_zeigen(uebung))
            schliessen(blatt)

        def loeschen_fragen() -> None:
            nachher.danach(loeschen_dialog)
            schliessen(blatt)

        def loeschen_dialog() -> None:
            danach = Nachher()

            def loeschen() -> None:
                state.sitzungen.eintrag_loeschen(e.id)
                danach.danach(auffrischen)
                danach.danach(lambda: page.show_dialog(ft.SnackBar(ft.Text("Eintrag gelöscht"))))
                schliessen(dialog)

            dialog: ft.AlertDialog = ft.AlertDialog(
                modal=True,
                title=ft.Text("Eintrag löschen?"),
                content=ft.Text("Er verschwindet aus Tag, Kalender und Verlauf."),
                actions=[
                    ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog)),
                    ft.FilledButton("Löschen", on_click=loeschen),
                ],
                on_dismiss=danach.bei_schliessen,
            )
            page.show_dialog(dialog)

        blatt: ft.BottomSheet = ft.BottomSheet(
            show_drag_handle=True,
            on_dismiss=nachher.bei_schliessen,
            content=ft.SafeArea(
                avoid_intrusions_top=False,
                content=ft.Container(
                    padding=ft.Padding.only(left=16, right=16, bottom=20),
                    content=ft.Column(
                        tight=True,
                        spacing=12,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        controls=[
                            ft.Text(
                                f"{uebung.name} · {zeit}" if zeit else uebung.name,
                                size=18,
                                weight=ft.FontWeight.W_600,
                            ),
                            ft.Text(werte or "abgehakt", size=13, opacity=0.75),
                            ft.Text(grund, size=13, opacity=0.75),
                            ft.FilledButton(
                                "Wieder öffnen — weitere Sätze hängen hier an",
                                icon=ft.Icons.RESTORE,
                                on_click=wieder_oeffnen,
                            ),
                            ft.Row(
                                spacing=8,
                                controls=[
                                    ft.OutlinedButton(
                                        "Bearbeiten",
                                        icon=ft.Icons.EDIT_OUTLINED,
                                        expand=True,
                                        on_click=bearbeiten,
                                    ),
                                    ft.OutlinedButton(
                                        "Löschen",
                                        icon=ft.Icons.DELETE_OUTLINE,
                                        expand=True,
                                        style=ft.ButtonStyle(color=ft.Colors.ERROR),
                                        on_click=loeschen_fragen,
                                    ),
                                ],
                            ),
                            ft.TextButton("Abbrechen", on_click=lambda: schliessen(blatt)),
                        ],
                    ),
                ),
            ),
        )
        return blatt

    def uhr_blatt_oeffner(uebung: Exercise, item: PlanItem) -> Callable[[], None]:
        """Das ⏱ am Block: das Uhr-Blatt dieser (Plan-)Übung (`components/uhr_blatt.py`)."""

        def handler() -> None:
            page.show_dialog(
                uhr_blatt(
                    page,
                    state,
                    uebung=katalog.get(item.exercise_id, uebung),
                    plan=None if einzel else plan,
                    item=None if einzel else item,
                    basis=route,
                )
            )

        return handler

    def fokus_schalter() -> ft.Control:
        """▶ öffnet den Fokus — an/aus, für alle Übungen (`AppState.fokus_auto`, P145)."""
        an = state.fokus_auto()

        def umschalten() -> None:
            state.fokus_auto_setzen(not an)
            state.neu_zeichnen()

        return ft.IconButton(
            ft.Icons.CENTER_FOCUS_STRONG if an else ft.Icons.CENTER_FOCUS_WEAK,
            selected=an,
            tooltip="▶ öffnet den Fokus — tippen: ▶ bleibt in der Übung"
            if an
            else "▶ bleibt in der Übung — tippen: ▶ öffnet den Fokus",
            on_click=umschalten,
        )

    def kopfzeile(uebung: Exercise, item: PlanItem) -> ft.Control:
        teile = [", ".join(uebung.typen), ", ".join(uebung.regionen)]
        if uebung.id in mehrfach:
            teile.append(f"{stelle[item.id]}. Mal im Plan")
        # Die Uhr neben dem i (Ben, 17.10.2026): der Timer dieser Übung — an der
        # Planübung, am Plan oder an der Übung. Beim Bearbeiten nur der Untertitel; die Uhr
        # der Planübung wird in „Im Plan einstellen“ und im Uhrenplan gewählt (P79, K3).
        mit_plan = None if einzel else plan
        profil = timer_fuer(uebung, mit_plan, None if einzel else item)
        if profil is not None:
            teile.append(f"Timer: {profil.name}")
        # Beim Bearbeiten keine Uhr am Block (P79, Skizze B1): Uhr und Timer der Planübung
        # stehen in „Im Plan einstellen“
        uhr: list[ft.Control] = (
            []
            if bearbeiten
            else [
                ft.IconButton(
                    ft.Icons.TIMER if profil is not None else ft.Icons.TIMER_OUTLINED,
                    # Das Uhr-Blatt (Ben, 8.11.2026, §4): die Uhr direkt einstellen — mit
                    # Geltung und „+ Neuer Timer“ (früher die Timer-Seite)
                    tooltip="Uhr einstellen",
                    on_click=uhr_blatt_oeffner(uebung, item),
                )
            ]
        )
        untertitel = "  ·  ".join(t for t in teile if t)
        # Beim Bearbeiten zieht man am Griff (statt am ganzen Block, der Knöpfe trägt)
        griff: list[ft.Control] = (
            [
                ft.ReorderableDragHandle(
                    content=ft.Icon(ft.Icons.DRAG_HANDLE, size=24, opacity=0.7),
                    mouse_cursor=ft.MouseCursor.GRAB,
                )
            ]
            if bearbeiten
            else []
        )
        # Die Nummer ist die Stelle in der Liste — dieselbe wie im Ablauf (Frage 5)
        nummer: list[ft.Control] = (
            [
                ft.Container(
                    width=22,
                    height=22,
                    border_radius=11,
                    bgcolor=ft.Colors.ON_SURFACE,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        str(nummern.get(item.id, "?")),
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.SURFACE,
                    ),
                )
            ]
            if bearbeiten
            else []
        )
        if bearbeiten and item.beiname:
            untertitel = "  ·  ".join(t for t in (item.beiname, untertitel) if t)
        return ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                *griff,
                *nummer,
                uebungsbild(
                    state,
                    uebung.icon_key,
                    uebung.image_path,
                    groesse=24,
                    opacity=0.8,
                    medien=uebung.media,
                ),
                ft.Column(
                    spacing=0,
                    expand=True,
                    controls=[
                        ft.Text(uebung.name, size=17, weight=ft.FontWeight.W_600),
                        ft.Text(untertitel, size=12, opacity=0.6) if untertitel else ft.Container(),
                    ],
                ),
                *uhr,
                # Beim Bearbeiten: die vier Stellen der Medien als Marken — ein Tipp öffnet
                # „Medien an dieser Stelle“ (Ben, 19.11.2026, `components/medien_stellen.py`)
                *(
                    [
                        medien_stellen.marken_knopf(
                            page,
                            state,
                            plan.id,
                            item,
                            uebung,
                            basis=route,
                            hier=route,
                            neu_zeichnen=state.neu_zeichnen,
                        )
                    ]
                    if bearbeiten
                    else []
                ),
                # Material (U2, F6): Anweisungen der Planübung, Videos — hält die Uhr an
                *(
                    [k]
                    if not bearbeiten
                    and (k := material_knopf(page, state, uebung, item, text=False)) is not None
                    else []
                ),
                ft.IconButton(
                    ft.Icons.INFO_OUTLINE,
                    tooltip="Übung ansehen",
                    on_click=oeffner(info_route(item)),
                ),
            ],
        )

    def einstellungs_zone(
        zeilen: list[ft.Control], untertitel: str = "gilt für jeden Eintrag"
    ) -> ft.Control:
        """Die getönte Zone „Ausführung“ (Skizze C1): was für jeden Eintrag gilt — Variante,
        Gewicht, Seite, Winkel, die Wahl des Parameters. Segmente mit Haken: ein Zustand.
        Darunter, abgesetzt, Ja/Nein, Skala und Freitext für den offenen Eintrag (P71)."""
        farbe = ft.Colors.ON_SECONDARY_CONTAINER
        kopf = ft.Row(
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.TUNE, size=16, color=farbe),
                ft.Text("AUSFÜHRUNG", size=11, weight=ft.FontWeight.BOLD, color=farbe),
                ft.Text(untertitel, size=11, opacity=0.75),
            ],
        )
        return ft.Container(
            padding=ft.Padding.only(left=12, right=10, top=10, bottom=12),
            border_radius=12,
            bgcolor=ft.Colors.with_opacity(0.55, ft.Colors.SECONDARY_CONTAINER),
            content=ft.Column(
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[kopf, *zeilen],
            ),
        )

    def einstellungs_zeile(vorn: ft.Control, auswahl: ft.Control) -> ft.Control:
        return ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[vorn, ft.Container(expand=True, content=auswahl)],
        )

    def trennlinie(text: str) -> ft.Control:
        """Eine dünne Linie mit Text in der Mitte — trennt in der Zone, was für jeden Eintrag
        gilt, von dem, was nur den offenen betrifft."""

        def strich() -> ft.Control:
            return ft.Container(
                expand=True,
                height=1,
                bgcolor=ft.Colors.with_opacity(0.5, ft.Colors.OUTLINE),
            )

        return ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[strich(), ft.Text(text, size=11, opacity=0.75), strich()],
        )

    def eintragen_karte(zeilen: list[ft.Control], hinweis: ft.Control) -> ft.Control:
        """Eine Karte „Eintragen“ für alle Mengen, je Feld eine Zeile (Ben, 21.10.2026, P70 =
        Skizze E2: „Wdh. und Zeit nebeneinander … sonst werden das zu viele Fenster“) — weiß
        auf dem Block, damit die Werte sich von der getönten Ausführung abheben."""
        titel = "EINTRAGEN"
        if nachtrag is not None and nachtrag.zeit is not None:
            titel += f" · mit {nachtrag.zeit.astimezone():%H:%M}"
        kopf = ft.Row(
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.ADD, size=14, opacity=0.6),
                ft.Text(titel, size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
            ],
        )
        return ft.Container(
            padding=ft.Padding.only(left=12, right=10, top=10, bottom=12),
            border_radius=12,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            bgcolor=ft.Colors.SURFACE,
            content=ft.Column(spacing=10, controls=[kopf, *zeilen, hinweis]),
        )

    def varianten_zeile(item: PlanItem, gewaehlt: str) -> ft.Control:
        """Die Variante als erste Zeile der Ausführung (Skizzen A3, D1, D2): Segmente mit
        Namen, bei Platzmangel nur Symbole oder zwei Spalten (`components/varianten.py`)."""
        liste = var.varianten(katalog[item.exercise_id].result_spec)
        wahl = Variantenwahl(
            liste, gewaehlt, breite=zeilenbreite(page), on_change=variante_waehler(item)
        )
        return einstellungs_zeile(
            ft.Icon(ft.Icons.SELL_OUTLINED, size=18, opacity=0.8, tooltip="Variante"),
            wahl.control,
        )

    def auspraegung_auswahl(item: PlanItem, f: FieldSpec, gewaehlt: Any) -> ft.Control:
        """Eine Ausprägung (Gewicht, Seite, Winkel) als Segmente mit Haken (Skizze C1);
        „…“ nimmt einen eigenen Wert. Passen sie nicht in die Zeile: Chips, die umbrechen."""
        optionen = chips_fuer(item, f) or (f.quick if f.type == FieldType.CHOICE else [])
        # Ein eigener Wert (52°) steht wie ein Chip in der Reihe
        if gewaehlt is not None and gewaehlt not in optionen:
            optionen = [*optionen, gewaehlt]
        werte = {str(q): q for q in optionen}
        eigen = f.type != FieldType.CHOICE  # messbar: eigener Wert immer möglich
        breite = sum(len(chip_text(f, q)) * var.ZEICHEN_PX + var.INNEN_PX for q in optionen)
        breite += 44 if eigen else 0
        # Rand: Seite und Block (48), Zone (22), der Name davor (70)
        if breite <= zeilenbreite(page, rand=140):

            def geaendert(e: ft.Event[ft.SegmentedButton]) -> None:
                auswahl = list(e.control.selected or [])
                if not auswahl:
                    auspraegung_setzen(item, f.key, None)
                elif auswahl[0] == _EIGEN:
                    eigener_wert_fragen(item, f)
                else:
                    auspraegung_setzen(item, f.key, werte[auswahl[0]])

            segmente = [ft.Segment(value=str(q), label=ft.Text(chip_text(f, q))) for q in optionen]
            if eigen:
                segmente.append(
                    ft.Segment(value=_EIGEN, label=ft.Text("…"), tooltip="Eigener Wert")
                )
            return ft.SegmentedButton(
                segments=segmente,
                selected=[str(gewaehlt)] if gewaehlt is not None else [],
                allow_empty_selection=True,
                # Kein Haken: Er brach „60°“ in drei Zeilen um (Ben, 7.11.2026) — die Farbe
                # des gewählten Segments reicht
                show_selected_icon=False,
                expand=True,
                on_change=geaendert,
            )

        def tipp(q: Any) -> Callable[[], None]:
            return lambda: auspraegung_setzen(item, f.key, None if gewaehlt == q else q)

        chips: list[ft.Control] = [
            ft.Chip(
                label=ft.Text(chip_text(f, q)),
                selected=gewaehlt == q,
                show_checkmark=True,
                on_click=tipp(q),
            )
            for q in optionen
        ]
        if eigen:
            chips.append(
                ft.Chip(
                    label=ft.Text("…"),
                    tooltip="Eigener Wert",
                    on_click=lambda: eigener_wert_fragen(item, f),
                )
            )
        return ft.Row(wrap=True, spacing=6, run_spacing=6, controls=chips)

    def ausfuehrung_abschnitt(
        item: PlanItem, uebung: Exercise, st: offene.Stand, schalter: ft.Control | None = None
    ) -> ft.Control | None:
        """Die Zone „Ausführung“: zuerst die Variante, dann die Ausprägungen (Winkel, Gewicht,
        Seite) — man wählt sie vorher, sie gelten für jeden Eintrag; ``schalter`` ist die
        Wahl des Parameters (Darstellung „umschalten“). Abgesetzt darunter Ja/Nein, Skala und
        Freitext: Sie gelten nur für den offenen Eintrag und trennen nicht (Ben, 21.10.2026,
        P71)."""
        felder = kontextfelder(teilspec(item, uebung))
        gewaehlt = kontext(item, uebung) if felder else {}
        zeilen: list[ft.Control] = []
        for f in felder:
            if var.ist_variante(f):
                zeilen.append(varianten_zeile(item, str(gewaehlt.get(f.key) or "")))
                continue
            zeilen.append(
                einstellungs_zeile(
                    ft.Text(basis_label(f), size=12, width=62, opacity=0.8),
                    auspraegung_auswahl(item, f, gewaehlt.get(f.key)),
                )
            )
        if schalter is not None:
            zeilen.append(schalter)
        beiwerk = beiwerk_felder(item, uebung)
        if not beiwerk:
            return einstellungs_zone(zeilen) if zeilen else None
        if zeilen:
            zeilen.append(trennlinie("gilt für den offenen Eintrag"))
        zeilen += [beiwerk_zeile(item, uebung, f, st.ziel) for f in beiwerk]
        if len(zeilen) == len(beiwerk):  # nur Beiwerk: kein Strich, der Kopf sagt es
            return einstellungs_zone(zeilen, "gilt für den offenen Eintrag")
        return einstellungs_zone(zeilen)

    def beiwerk_felder(item: PlanItem, uebung: Exercise) -> list[FieldSpec]:
        """Ja/Nein, Skala und Freitext, die diese Planübung anbietet — sie stehen in der
        Ausführung, nicht unter „Eintragen“ (P71)."""
        return [
            f
            # in der Ordnung des Vorrats: Skala, Text, Ja/Nein (Ben, 12.11.2026)
            for f in geordnet(aktive_felder(item, uebung))
            if rolle(f) == BEIWERK and f.type in (FieldType.SCALE, FieldType.BOOL, FieldType.TEXT)
        ]

    def beiwerk_zeile(
        item: PlanItem, uebung: Exercise, f: FieldSpec, ziel: SessionEntry | None
    ) -> ft.Control:
        """Eine Zeile der Ausführung für den offenen Eintrag: zeigt seinen Wert und ändert ihn
        (`SessionRepo.wert_setzen`, `text_setzen`) — wie die Notiz; ohne markierten Eintrag
        beginnt der erste Wert einen. Die Skala ist die Linie mit Wertefenster."""
        wert = ziel.result.get(f.key) if ziel is not None else None
        name = ft.Text(basis_label(f), size=12, width=62, opacity=0.8)
        if f.type == FieldType.SCALE:

            def skala(x: float | int | None) -> None:
                if x is None and ziel is None:
                    return  # ✕ ohne offenen Eintrag: nichts zu löschen
                wert_setzer(item, f, x)

            zahl = float(wert) if isinstance(wert, int | float) else None
            return einstellungs_zeile(name, skala_linie(f, zahl, skala))
        if f.type == FieldType.BOOL:

            def gewaehlt(e: ft.Event[ft.SegmentedButton]) -> None:
                auswahl = list(e.control.selected or [])
                if not auswahl:
                    if ziel is not None:
                        wert_setzer(item, f, None)
                    return
                wert_setzer(item, f, auswahl[0] == "ja")

            return einstellungs_zeile(
                name,
                ft.SegmentedButton(
                    segments=[
                        ft.Segment(value="ja", label=ft.Text("Ja")),
                        ft.Segment(value="nein", label=ft.Text("Nein")),
                    ],
                    selected=["ja"] if wert is True else ["nein"] if wert is False else [],
                    allow_empty_selection=True,
                    show_selected_icon=False,
                    expand=True,
                    on_change=gewaehlt,
                ),
            )
        # Freitext — ersetzt den Text des offenen Eintrags (`SessionRepo.text_setzen`)
        eingabe = ft.TextField(
            value="" if wert is None else str(wert),
            dense=True,
            expand=True,
            multiline=True,
            max_lines=3,
        )

        def absenden() -> None:
            text = (eingabe.value or "").strip()
            if not text:
                return
            session = state.sitzungen.session_fuer(state.profil.id, sitzungsplan, heute())
            neu = eigener_eintrag(item)
            eigenen_gemerkt(item, neu)
            with zur_zeit():
                eintrag = state.sitzungen.text_setzen(
                    session, uebung, f.key, text, heute(), kontext(item, uebung), neu=neu
                )
            melden(uebung, eintrag)

        return einstellungs_zeile(
            name,
            ft.Row(
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    eingabe,
                    ft.IconButton(
                        ft.Icons.CHECK, tooltip=f"{f.label} eintragen", on_click=absenden
                    ),
                ],
            ),
        )

    def kurzname(feld: FieldSpec) -> str:
        """Der Name vor einer Zeile unter „Eintragen“ — kurz genug für die Spalte:
        „Wiederholungen“ wird „Wdh.“ (die Einheit), „Haltezeit“ bleibt."""
        name = basis_label(feld)
        if len(name) > 9 and feld.unit and len(feld.unit) <= 6:
            return feld.unit
        return name

    def zeilen_zusatz(feld: FieldSpec) -> str:
        """Klein unter dem Namen: wie ein Wert zählt — je Satz, zur Summe, mm:ss."""
        liste = feld.type == FieldType.SET_LIST
        zeit = feld.unit == "s" or feld.type == FieldType.DURATION
        if liste and feld.saetze:
            return "s je Satz" if zeit else "je Satz"
        if liste:
            return "zur Summe"
        if feld.type == FieldType.DURATION:
            return "mm:ss"
        return "" if feld.unit == kurzname(feld) else feld.unit or ""

    def zeilen_knopf(text: str, on_click: Callable[[], None], col: int | None = None) -> ft.Control:
        """Ein gefüllter Wert-Knopf in einer Zeile (Skizze E2): Die Knöpfe teilen sich die
        Breite; ab vier stehen sie zu dritt in einer eigenen Reihe (``col``)."""
        return ft.FilledButton(
            content=ft.Text(text, size=15, weight=ft.FontWeight.W_700, no_wrap=True),
            height=44,
            expand=col is None,
            col=col if col is not None else 12,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=22),
                padding=ft.Padding.symmetric(horizontal=4),
            ),
            on_click=on_click,
        )

    def menge_zeile(item: PlanItem, feld: FieldSpec) -> ft.Control:
        """Eine Menge (Wiederholungen, Haltezeit, Strecke …) als Zeile der Karte „Eintragen“
        (Ben, 21.10.2026, P70 = Skizze E2): der Name, die gefüllten „+“-Knöpfe — jeder Tipp
        trägt sofort ein —, darunter der eigene Wert (Sätze × Wert), der offen steht; „…“
        klappt ihn zu und wieder auf. Ohne Chips steht das Zahlenfeld gleich da; ohne Sätze
        (``FieldSpec.saetze``) zählt ein Chip zur Summe des Tages dazu."""
        liste = feld.type == FieldType.SET_LIST
        werte = chips_fuer(item, feld)
        zusatz = zeilen_zusatz(feld)
        name = ft.Column(
            spacing=0,
            tight=True,
            width=64,
            controls=[
                ft.Text(kurzname(feld), size=12, weight=ft.FontWeight.W_600, max_lines=2),
                *([ft.Text(zusatz, size=10, opacity=0.6)] if zusatz else []),
            ],
        )
        # Wohin die Uhr zählt, steht am Feld (Ben, 12.11.2026): das Uhrensymbol hinter
        # Haltezeit bzw. Zeit — nicht im Nachtrag, dort gibt es keine Uhr
        uhr_hier = (
            zaehlt_symbol(
                page,
                state,
                uebung=katalog[item.exercise_id],
                plan=None if einzel else plan,
                item=None if einzel else item,
                feld=feld.key,
                name=basis_label(feld),
            )
            if nachtrag is None
            else None
        )
        uhr_symbol: list[ft.Control] = [uhr_hier] if uhr_hier is not None else []
        if sensor_zaehlt(item, feld):
            # Entweder die Person oder der Sensor (P122): solange er in dieses Feld zählt,
            # weder Chips noch eigener Wert — ±1 steht an der Zahl
            return ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[name, ft.Text(SENSOR_ZAEHLT, size=12, opacity=0.7, expand=True)],
            )
        # Eine Auswahl (Seite) gibt es nur über die Knöpfe
        frei = mengen_eingabe(item, feld) if feld.type != FieldType.CHOICE else None
        if not werte:
            return ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[name, *uhr_symbol, ft.Container(expand=True, content=frei)],
            )
        knoepfe = [
            (("+" if liste else "") + chip_text(feld, q), chip_erlediger(item, feld, q))
            for q in werte
        ]
        schluessel = (item.id, feld.key)
        mehr: list[ft.Control] = []
        frei_box = ft.Container(
            content=frei,
            visible=schluessel not in frei_zu,
            alignment=ft.Alignment.CENTER_RIGHT,
            data=EIGENER_WERT,
        )
        if frei is not None:

            def umschalten() -> None:
                frei_zu.symmetric_difference_update({schluessel})
                frei_box.visible = schluessel not in frei_zu
                _zeigen(frei_box)

            mehr.append(
                ft.TextButton(
                    content=ft.Text("…", size=16, weight=ft.FontWeight.W_700),
                    width=44,
                    height=44,
                    tooltip=(
                        "Eigener Wert (Sätze × Wert) ein-/ausblenden"
                        if liste
                        else "Eigener Wert ein-/ausblenden"
                    ),
                    style=ft.ButtonStyle(padding=ft.Padding.all(0)),
                    on_click=umschalten,
                )
            )
        # Ben, 12.11.2026 (Skizze „Eintragen 1 · Linien“): Name und „…“ in einer Kopfzeile, die
        # Chips darunter immer über die ganze Breite in gleich breiten Spalten (höchstens vier
        # je Reihe), der eigene Wert klein und rechts — im Plan wie in der Einzelübung
        kopfzeile = ft.Row(
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(kurzname(feld), size=13, weight=ft.FontWeight.W_700),
                ft.Text(zusatz, size=11, opacity=0.6),
                *uhr_symbol,
                ft.Container(expand=True),
                *mehr,
            ],
        )
        spalten = {1: 6, 2: 6, 3: 4}.get(len(knoepfe), 3)
        teile: list[ft.Control] = [
            kopfzeile,
            ft.ResponsiveRow(
                spacing=6,
                run_spacing=6,
                controls=[zeilen_knopf(t, h, col=spalten) for t, h in knoepfe],
            ),
        ]
        if frei is not None:
            teile.append(frei_box)
        return ft.Column(spacing=6, controls=teile)

    def mengen_eingabe(item: PlanItem, feld: FieldSpec) -> ft.Control:
        """Nur Zahlen: „Sätze × Wert“ für Satzfelder, sonst ein Feld — dann „Eintragen“."""
        zeit = feld.unit == "s" or feld.type == FieldType.DURATION
        felder: list[ft.Control]
        if feld.type == FieldType.SET_LIST and not feld.saetze:
            # Ohne Sätze (Ben, 18.10.2026): eine Zahl, sie kommt zum Tag dazu
            wert = _zahlfeld(
                120,
                label="Zeit" if zeit else feld.unit or basis_label(feld),
                hinweis="1:30" if zeit else "263",
                zeit=zeit,
            )
            handler = summen_erlediger(item, feld, wert)
            felder = [wert]
        elif feld.type == FieldType.SET_LIST:
            anzahl = _zahlfeld(64, label="Sätze", hinweis="1")
            wert = _zahlfeld(
                100,
                label="Sekunden" if zeit else feld.unit or "Wert",
                hinweis="45 · 1:30" if zeit else "",
                zeit=zeit,
            )
            handler = satz_erlediger(item, feld, anzahl, wert)

            async def weiter(_: ft.Event[ft.TextField]) -> None:
                await wert.focus()  # Enter in „Sätze“ springt zum Wert

            anzahl.on_submit = weiter
            felder = [anzahl, ft.Text("×", size=16, opacity=0.7), wert]
        else:
            wert = _zahlfeld(
                120,
                label="Zeit" if zeit else feld.unit or basis_label(feld),
                hinweis="20:00" if zeit else "",
                zeit=zeit,
            )
            handler = wert_erlediger(item, feld, wert)
            felder = [wert]
        wert.on_submit = lambda _: handler()
        # Klein und ohne Rahmen: Die Chips sind der schnelle Weg, das hier der seltene
        eintragen_knopf = ft.TextButton(
            content=ft.Row(
                tight=True,
                spacing=4,
                controls=[ft.Icon(ft.Icons.ADD, size=16), ft.Text("Eintragen", size=13)],
            ),
            height=44,
            style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8)),
            on_click=handler,
        )
        return ft.Row(
            wrap=True,
            spacing=8,
            run_spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[*felder, eintragen_knopf],
        )

    def parameter_abschnitte(
        item: PlanItem, uebung: Exercise
    ) -> list[tuple[str, str, Callable[[], ft.Control]]]:
        """Je Menge (Schlüssel, Name, Bauer) eine Zeile der Karte „Eintragen“ — Ja/Nein,
        Skala und Freitext stehen seit P71 in der Ausführung (`beiwerk_felder`).

        Gebaut wird erst bei Bedarf — beim Umschalten nur die gewählte.
        """
        return [
            (f.key, basis_label(f), partial(menge_zeile, item, f))
            for f in leistungsfelder(teilspec(item, uebung))
        ]

    def ziel_hinweis(item: PlanItem, uebung: Exercise, st: offene.Stand) -> ft.Control:
        """Unter den Chips (Skizze A1/A2): wohin der nächste Wert geht — ohne Markierung nur
        eine Zeile, die Erklärung hängt am „i“ (Ben, 19.10.2026)."""
        wahl = kontext_text(uebung, kontext(item, uebung))
        if st.zustand == offene.MARKIERT:
            text = (
                f"Kommt zum offenen Eintrag ({wahl}) dazu"
                if wahl
                else "Kommt zum offenen Eintrag dazu"
            )
            punkt: ft.Control = ft.Container(
                width=8, height=8, border_radius=4, bgcolor=ft.Colors.PRIMARY
            )
        else:
            text = (
                f"Beginnt einen neuen Eintrag ({wahl})" if wahl else "Beginnt einen neuen Eintrag"
            )
            punkt = ft.Container(
                width=8, height=8, border_radius=4, border=ft.Border.all(1, ft.Colors.OUTLINE)
            )
        return ft.Row(
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[punkt, ft.Text(text, size=11, opacity=0.75)],
        )

    def eingabe_bereich(
        item: PlanItem, uebung: Exercise, st: offene.Stand, oben: list[ft.Control] | None = None
    ) -> list[ft.Control]:
        """Oben die Zone „Ausführung“ (Einstellungen), darunter „EINTRAGEN“ mit den Werten —
        wie die Darstellung sagt (Skizze C1). Die Uhr-Zeile steht als **erste Zeile unter
        „Eintragen“**, vor Wiederholungen und Zeit: Die Stoppuhr zählt als Zeit, also gehört
        sie zu dem, was gesammelt wird, nicht zu den Einstellungen (Ben, 27.10.2026); direkt
        darunter die Zählzeile des Beschleunigungssensors (4.11.2026). ``oben``: diese Zeilen,
        in dieser Folge. Ohne Mengen stehen sie allein unter der Ausführung — auch bei einer
        Übung nur mit „Atmung“."""
        oben = oben or []
        teile = parameter_abschnitte(item, uebung)
        ausfuehrung = ausfuehrung_abschnitt(item, uebung, st, None)
        if not teile and ausfuehrung is None:
            return list(oben)
        bereich: list[ft.Control] = []
        if ausfuehrung is not None:
            bereich.append(ausfuehrung)
        if teile:
            # Eine Karte für alle Mengen, je Feld eine Zeile (P70 = Skizze E2)
            zeilen = _mit_linien([bauen() for _, _, bauen in teile])
            zeilen[0:0] = oben
            bereich.append(eintragen_karte(zeilen, ziel_hinweis(item, uebung, st)))
        else:  # nur Ausführung (Skala & Co.): wohin der nächste Wert geht
            bereich.extend(oben)
            bereich.append(ziel_hinweis(item, uebung, st))
        return bereich

    def leistungen_zeigen(uebung: Exercise) -> Callable[[], None]:
        """Alle Einträge der Übung von heute — als Blatt über dem Plan (`views/leistungen.py`;
        Ben, 18.10.2026: „So wechselt das Bild nicht immer hin und her“)."""

        def handler() -> None:
            page.show_dialog(leistungen_blatt(page, state, uebung, heute(), danach=auffrischen))

        return handler

    def info_route(item: PlanItem) -> str:
        """Die Übungsseite unter dem Plan — beim Üben wie beim Bearbeiten (Ben, 22.10.2026, P79:
        das i führt überall dorthin); Zurück führt wieder hierher."""
        if nachtrag is not None:
            # Unter „Nachtragen“ gibt es keine Route `…/info` — der Tipp führte ins Leere
            # (Durchsicht 11.11.2026); die Übungsseite legt sich darüber, Zurück führt hierher
            return f"/uebung/{item.exercise_id}"
        return f"{route}/info" if einzel else f"{route}/info/{item.id}"

    def notiz_knopf(item: PlanItem) -> ft.Control:
        return ft.TextButton(
            "Notiz",
            icon=ft.Icons.EDIT_NOTE_OUTLINED,
            tooltip="Ein Satz ins Tagebuch — am offenen Eintrag",
            on_click=notiz_fragen(item),
        )

    def etikett_knopf(item: PlanItem, st: offene.Stand) -> ft.Control:
        """Neben „Notiz“ nur das Etikett-Symbol, ohne Text (Ben, 21.10.2026: „bleib beim
        Symbol“ — was es bedeutet, sagt die Hilfe). Getönt, wenn der markierte Eintrag eine
        Variante trägt."""
        gesetzt = var.von(st.ziel.result) if st.ziel is not None else ""
        return ft.IconButton(
            ft.Icons.SELL if gesetzt else ft.Icons.SELL_OUTLINED,
            tooltip=f"Variante: {gesetzt}" if gesetzt else "Variante",
            icon_color=ft.Colors.PRIMARY,
            style=ft.ButtonStyle(bgcolor=ft.Colors.SECONDARY_CONTAINER) if gesetzt else None,
            on_click=variante_blatt_oeffner(item),
        )

    def notiz_heute(item: PlanItem, uebung: Exercise) -> SessionEntry | None:
        """Der Eintrag mit der Notiz der Übung von heute — auch nach einem neuen Satz
        derselbe; ``None``: noch keine (oder die spätere Stelle beginnt neu)."""
        with zur_zeit():
            return (
                None
                if eigener_eintrag(item)
                else state.sitzungen.notiz_eintrag(
                    state.profil.id, uebung, heute(), sitzungsplan, kontext(item, uebung)
                )
            )

    def notiz_schreiben(
        item: PlanItem, uebung: Exercise, heutig: SessionEntry | None, text: str
    ) -> bool:
        """Die Notiz der Übung von heute setzen — für den Dialog „Notiz“ und das Blatt nach dem
        Fokus. ``heutig``: der Eintrag, dessen Notiz gezeigt wurde (`notiz_heute`). ``False``:
        nichts zu schreiben (leer und vorher keine)."""
        if not text and heutig is None:
            return False
        # Der Eintrag, dessen Notiz der Dialog zeigt, bekommt sie auch — selbst wenn er sich
        # inzwischen geschlossen hat (Dialog lange offen, Timer): sonst stünde der alte Text
        # zweimal da, im alten und in einem neuen (N109)
        gezeigt = state.sitzungen.eintrag_aktuell(heutig.id) if heutig is not None else None
        if gezeigt is not None and not eigener_eintrag(item):
            state.sitzungen.eintrag_korrigieren(gezeigt.id, dict(gezeigt.result), note=text)
            return True
        session = state.sitzungen.session_fuer(state.profil.id, sitzungsplan, heute())
        neu = eigener_eintrag(item)
        eigenen_gemerkt(item, neu)
        with zur_zeit():
            state.sitzungen.eintrag_notiz_setzen(
                session, uebung, text, heute(), neu=neu, kontext=kontext(item, uebung)
            )
        return True

    def notiz_fragen(item: PlanItem) -> Callable[[], None]:
        """Ein Dialog mit Textfeld; die Notiz von heute steht schon drin zum Weiterschreiben."""

        def handler() -> None:
            uebung = uebung_fuer(item)
            heutig = notiz_heute(item, uebung)
            feld = ft.TextField(
                value=heutig.note if heutig is not None else "",
                hint_text="Wie ging es? (Diktat über die Tastatur)",
                multiline=True,
                min_lines=3,
                max_lines=8,
                autofocus=True,
            )

            # Neu zeichnen erst, wenn der Dialog wirklich zu ist (`components/dialoge.py`)
            nachher = Nachher()

            def gespeichert() -> None:
                page.show_dialog(ft.SnackBar(ft.Text(f"{uebung.name}: Notiz gespeichert")))
                auffrischen()

            anfang = (feld.value or "").strip()
            #: Gespeichert oder abgebrochen — das Schließen danach speichert nicht noch einmal
            erledigt: list[bool] = []

            def sichern() -> None:
                if notiz_schreiben(item, uebung, heutig, (feld.value or "").strip()):
                    nachher.danach(gespeichert)

            async def geschlossen(e: object) -> None:
                # Daneben getippt: Geänderter Text gilt als gespeichert (Ben, 16.10.2026,
                # Autosave); nur „Abbrechen" verwirft.
                if not erledigt and (feld.value or "").strip() != anfang:
                    sichern()
                # Eine echte async-Funktion: eine Instanz mit async ``__call__``
                # erkennt Flet nicht als Koroutine und ruft sie nie zu Ende
                await nachher(e)

            def speichern() -> None:
                erledigt.append(True)
                sichern()
                schliessen(dialog)

            def abbrechen() -> None:
                erledigt.append(True)
                schliessen(dialog)

            dialog = ft.AlertDialog(
                on_dismiss=geschlossen,
                title=ft.Text(f"Notiz: {uebung.name}"),
                content=feld,
                actions=[
                    ft.TextButton("Abbrechen", on_click=abbrechen),
                    ft.FilledButton("Speichern", icon=ft.Icons.CHECK, on_click=speichern),
                ],
            )
            page.show_dialog(dialog)

        return handler

    def fokus_route(item: PlanItem) -> str:
        """Der Timer bzw. Fokus dieser Übung über dieser Ansicht (`views/uebung_timer.py`)."""
        return uebung_timer_route(route, katalog[item.exercise_id], None if einzel else item)

    def uhr_fuer(item: PlanItem) -> UhrTeile:
        """Knöpfe, Zeile und ▶ der Uhr dieser Übung (`components/uhr.py`)."""
        return uhr_teile(
            page,
            state,
            uebung=katalog[item.exercise_id],
            plan=None if einzel else plan,
            item=None if einzel else item,
            timer_oeffnen=oeffner(fokus_route(item)),
            basis=route,
        )

    def uebungs_teile(item: PlanItem, uebung: Exercise, ziel: str) -> _UebTeile:
        """Was eine Übung zum Üben braucht — Stand, die Knöpfe zum Abhaken, Uhr und Zählzeile.
        Der Block des Plans und die Einzelübung (`einzel_block`) stellen dieselben Teile nur
        verschieden."""
        st = stand_fuer(item, uebung)
        # „Abschließen“ fixiert den markierten Eintrag; ohne markierten heißt der Knopf
        # „Gemacht“ und legt einen fertigen an (Ben, 19.10.2026, Skizzen A1–A3)
        # Gefüllt sind nur Knöpfe, die Werte schreiben (Skizze C1): „Wie geplant“ und die
        # „+“-Knöpfe; „Abschließen“/„Gemacht“ stehen umrandet daneben
        # Ein markierter Eintrag, der nichts hat außer dem Stempel (keine Menge, keine
        # Notiz), heißt weiter „Gemacht“ — der Knopf schließt ihn, statt einen zweiten
        # Stempel anzulegen (Ben, 28.10.2026)
        abhaken = (
            _umrandet(
                "Gemacht" if nur_stempel(st.ziel) else "Abschließen",
                ft.Icons.CHECK,
                abschliesser(item),
            )
            if st.zustand == offene.MARKIERT
            else _umrandet("Gemacht", ft.Icons.CHECK, erlediger(item))
        )
        # Zählt der Sensor die Wiederholungen, hakte „Wie geplant“ mit seiner Zahl ab, nicht
        # mit dem Ziel (P122) — der Knopf versprach etwas anderes; „Gemacht“ und „Fertig“
        # der Zählzeile tun dasselbe und sagen es
        zaehlt = zaehl_stand.zaehl_teil(
            state, item.exercise_id, None if einzel else item.id, nur_aktiv=True
        )
        geplant = (
            _knopf(f"Wie geplant · {ziel}", ft.Icons.FLAG, ziel_erlediger(item), betont=True)
            if ziel and not (zaehlt is not None and zaehlt.wdh and nachtrag is None)
            else None
        )
        # Stoppuhr und Timer (Ben, 18.10.2026): als Knöpfe zwischen „Gemacht“ und „Notiz“
        # oder als erste Zeile unter „Eintragen“ (27.10.2026) — und, solange sie läuft,
        # ihre Anzeige, auch im zugeklappten Block
        aus_katalog = katalog[item.exercise_id]
        planuebung = None if einzel else item
        # Die Zeile steht immer — „Uhr aus“ heißt „Ohne Uhr“, ▶ öffnet dann nur den Fokus
        # (P146, `docs/plan_uhr_fokus.md` §2)
        uhr = uhr_fuer(item) if nachtrag is None else UhrTeile()
        # Wiederholungen zählen (Ben, 4.11.2026): direkt unter der Zeile der Uhr. Zeigt
        # die Karte die laufende Uhr und zählt der Sensor in ihrer Einheit, steht die Zahl
        # dort — die Zählzeile wiederholt sie nicht
        # (`laufende` nennt auch einen Zähllauf ohne Uhr — die Uhr läuft nur mit Timer)
        einheit = laufende(state, aus_katalog, planuebung) if uhr.zeile is not None else None
        uhr_laeuft = einheit is not None and einheit.timer is not None
        zaehl = zaehl_zeile(
            page,
            state,
            uebung=aus_katalog,
            plan=None if einzel else plan,
            item=planuebung,
            nachtrag=nachtrag,
            neben_uhr=uhr_laeuft,
        )
        return _UebTeile(st, abhaken, geplant, uhr, zaehl)

    def einzel_verwalten(
        item: PlanItem, uebung: Exercise, st: offene.Stand
    ) -> list[einzel_seite.Verwalten]:
        """Die Zeile „Verwalten“ der Einzelübung: Notiz · Variante · Material · Uhr · Verlauf ·
        Info. „Übung bearbeiten“ erreicht man über „Info“ → Stift (P79: nie ein Schritt)."""
        felder = [
            einzel_seite.Verwalten(
                ft.Icons.EDIT_NOTE_OUTLINED,
                "Notiz",
                "Ein Satz ins Tagebuch — am offenen Eintrag",
                notiz_fragen(item),
            )
        ]
        if varianten_an(item):
            gesetzt = var.von(st.ziel.result) if st.ziel is not None else ""
            felder.append(
                einzel_seite.Verwalten(
                    ft.Icons.SELL if gesetzt else ft.Icons.SELL_OUTLINED,
                    "Variante",
                    f"Variante: {gesetzt}" if gesetzt else "Variante",
                    variante_blatt_oeffner(item),
                    betont=bool(gesetzt),
                )
            )
        # Material (U2, F6): Anweisungen, Videos — hält die Uhr an, solange das Blatt offen ist
        material = material_von(uebung, item)
        if not material.leer:
            felder.append(
                einzel_seite.Verwalten(
                    ft.Icons.MENU_BOOK_OUTLINED,
                    "Medien",
                    f"Medien: {material.kurztext()} — die Uhr steht, solange du sie ansiehst",
                    lambda: page.show_dialog(material_blatt(page, state, uebung, item, material)),
                    kennung="material",
                )
            )
        felder += [
            einzel_seite.Verwalten(
                ft.Icons.TIMER_OUTLINED, "Uhr", "Uhr einstellen", uhr_blatt_oeffner(uebung, item)
            ),
            einzel_seite.Verwalten(
                ft.Icons.SHOW_CHART,
                "Verlauf",
                "Im Verlauf ansehen",
                oeffner(f"/verlauf/{uebung.id}"),
            ),
            einzel_seite.Verwalten(
                ft.Icons.INFO_OUTLINE,
                "Info",
                "Übung ansehen — Beschreibung, Medien, Bearbeiten",
                oeffner(info_route(item)),
            ),
        ]
        return felder

    def einzel_block(item: PlanItem, uebung: Exercise, ziel: str) -> ft.Control:
        """Die Einzelübung (Ben, 11.11.2026, `components/einzel_seite.py`): Kopf und Uhr fest
        oben (`einzel_kopf`), in der Liste Ausführung · Eintragen · Heute geleistet ·
        Verwalten. Dieselben Teile und Handler wie der Block — nur anders gestellt."""
        t = uebungs_teile(item, uebung, ziel)
        untertitel = "  ·  ".join(
            x
            for x in (
                ", ".join(uebung.typen),
                ", ".join(uebung.regionen),
                # Im Plan: welche Stelle, wenn die Übung mehrmals darin steht
                f"{stelle[item.id]}. Mal im Plan" if not einzel and uebung.id in mehrfach else "",
            )
            if x
        )
        # Der Schalter „▶ öffnet den Fokus“ steht über dem ▶ der Uhr-Zeile (P145)
        rechts = (
            [tutorial_ui.anker(state, "ueben.fokus", fokus_schalter(), radius=20)]
            if t.uhr.zeile is not None
            else []
        )
        # Ankerpunkte der Tutorials: „ueben.uhr“, „ueben.werkzeuge“, „ueben.eintragen“ …
        uhr_zeile = (
            tutorial_ui.anker(state, "ueben.uhr", t.uhr.zeile) if t.uhr.zeile is not None else None
        )
        einzel_kopf.content = einzel_seite.fester_kopf(
            einzel_seite.kopf(
                uebungsbild(
                    state,
                    uebung.icon_key,
                    uebung.image_path,
                    groesse=32,
                    opacity=0.85,
                    medien=uebung.media,
                ),
                uebung.name,
                untertitel,
                rechts,
            ),
            [z for z in (uhr_zeile, t.zaehl) if z is not None],
        )
        einzel_kopf.visible = True
        mengen_teile = parameter_abschnitte(item, uebung)
        ausfuehrung = ausfuehrung_abschnitt(item, uebung, t.st, None)
        # Die Werkzeugzeile zuerst, direkt unter der festen Uhr (Ben, 12.11.2026, P190)
        karten: list[ft.Control] = [
            tutorial_ui.anker(
                state,
                "ueben.werkzeuge",
                einzel_seite.verwalten_zeile(einzel_verwalten(item, uebung, t.st)),
            )
        ]
        if ausfuehrung is not None:
            karten.append(einzel_seite.bereich(ausfuehrung, einzel_seite.AUSFUEHRUNG))
        karten.append(
            tutorial_ui.anker(
                state,
                "ueben.eintragen",
                einzel_seite.eintragen_karte(
                    "EINTRAGEN",
                    _mit_linien([bauen() for _, _, bauen in mengen_teile]),
                    # Wohin der nächste Wert geht — nur, wo es Werte gibt
                    ziel_hinweis(item, uebung, t.st)
                    if mengen_teile or ausfuehrung is not None
                    else None,
                    tutorial_ui.anker(
                        state,
                        "ueben.abhaken",
                        einzel_seite.aktionszeile(
                            [
                                *([t.geplant] if t.geplant is not None else []),
                                t.abhaken,
                                *t.uhr.knoepfe,
                            ]
                        ),
                    ),
                ),
                radius=14,
            )
        )
        karten.append(
            tutorial_ui.anker(
                state,
                "ueben.geleistet",
                einzel_seite.bereich(geleistet_tafel(uebung, item, t.st), einzel_seite.HEUTE),
            )
        )
        return einzel_seite.spalte(karten, einzel_seite.OHNE_PLAN if einzel else None)

    def block(index: int, item: PlanItem) -> ft.Control:
        # Kein ``key`` an den Blöcken (Ben, 17.10.2026): `auffrischen` setzt neue Blöcke in
        # dieselbe Liste; Flet 1.0 gleicht gleiche Schlüssel verschiedener Objekte wie im
        # deklarativen Modell ab und friert die neuen ein — dann warf jede spätere Änderung
        # (etwa „Wert?“ am Feld) „Frozen controls cannot be updated“. Die ziehbare Liste
        # kommt ohne aus (sie nimmt die ID des Controls).
        if item.exercise_id not in katalog:
            return ft.Container(
                padding=12,
                content=ft.Text("(Übung nicht mehr vorhanden)", opacity=0.5),
            )
        uebung = uebung_fuer(item)
        n = item.id in fertig_ids
        # Ein Zielwert für ein Feld, das die Übung nicht mehr hat, ruht (P188)
        ziel = ziel_text(uebung, ziel_wirksam(item, uebung))
        if wie_einzeln:
            return einzel_block(item, uebung, ziel)
        # Beim Nachtragen steht die Übung schon im Kopf der Seite (Skizze G1)
        inhalt: list[ft.Control] = [kopfzeile(uebung, item)] if nachtrag is None else []

        if bearbeiten:
            aktive = [f for f in aktive_felder(item, uebung) if not var.ist_variante(f)]
            varianten_text = ""
            if var.feld(uebung.result_spec) is not None:
                varianten_text = "  ·  Varianten" if varianten_an(item) else "  ·  Varianten aus"
            # Was nur in diesem Plan gilt, steht mit Schild darunter (P79, Skizze B1)
            eigenes = abweichungen(item, uebung)
            inhalt.append(
                ft.Text(
                    (
                        "Parameter: " + ", ".join(f.label for f in aktive)
                        if aktive
                        else "nur abhaken"
                    )
                    + varianten_text
                    + (f"  ·  Ziel {ziel}" if ziel else "  ·  kein Ziel"),
                    size=12,
                    opacity=0.7,
                )
            )
            inhalt.append(
                ft.Row(
                    spacing=6,
                    wrap=True,
                    controls=[nur_hier(), ft.Text(", ".join(eigenes), size=12)]
                    if eigenes
                    else [wie_die_uebung()],
                )
            )
            # Knöpfe links (dürfen umbrechen), die Pfeile fest rechts — ein dehnbarer
            # Platzhalter in einer umbrechenden Zeile brach das Layout
            inhalt.append(
                ft.Row(
                    spacing=4,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Row(
                            wrap=True,
                            expand=True,
                            spacing=8,
                            run_spacing=6,
                            controls=[
                                _knopf(
                                    "Einstellen",
                                    ft.Icons.TUNE,
                                    oeffner(f"{route}/ziel/{item.id}"),
                                ),
                                ft.TextButton(
                                    "Entfernen",
                                    icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
                                    style=ft.ButtonStyle(color=ft.Colors.ERROR),
                                    on_click=entferner(item),
                                ),
                            ],
                        ),
                        ft.IconButton(
                            ft.Icons.ARROW_UPWARD,
                            tooltip="Eine Stelle nach oben",
                            disabled=index == 0,
                            on_click=schieber(index, -1),
                        ),
                        ft.IconButton(
                            ft.Icons.ARROW_DOWNWARD,
                            tooltip="Eine Stelle nach unten",
                            disabled=index == len(plan.items) - 1,
                            on_click=schieber(index, 1),
                        ),
                    ],
                )
            )
        else:
            t = uebungs_teile(item, uebung, ziel)
            st = t.st
            knoepfe: list[ft.Control] = [
                t.abhaken,
                *([t.geplant] if t.geplant is not None else []),
                *t.uhr.knoepfe,
                notiz_knopf(item),
            ]
            if varianten_an(item):
                knoepfe.append(etikett_knopf(item, st))
            # Ganz rechts in der Zeile von Gemacht · Notiz · Variante: ob ▶ in den Fokus wechselt
            # (Ben, 8.11.2026 — derselbe Schalter wie in den Einstellungen, P145)
            rechts = [fokus_schalter()] if t.uhr.zeile is not None else []
            inhalt.append(
                ft.Row(
                    spacing=4,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Row(wrap=True, spacing=8, run_spacing=6, controls=knoepfe, expand=True),
                        *rechts,
                    ],
                )
            )
            oben = [z for z in (t.uhr.zeile, t.zaehl) if z is not None]
            inhalt.extend(eingabe_bereich(item, uebung, st, oben))
            # „Heute geleistet“ unter der Eingabe, wie in der Einzelübung (Ben, 14.12.2026:
            # „Vereinheitliche das, die Leistungen sollen unten angezeigt sein“) — die Eingabe
            # bleibt stehen, während man Satz um Satz sammelt
            inhalt.append(geleistet_tafel(uebung, item, st))

        return ft.Container(
            padding=ft.Padding.only(left=14, right=10, top=12, bottom=12),
            margin=ft.Margin.only(left=12, right=12, bottom=12),
            border_radius=14,
            bgcolor=ft.Colors.PRIMARY_CONTAINER
            if n and not bearbeiten
            else ft.Colors.SURFACE_CONTAINER_HIGHEST,
            # Gestreckt: Tafel und Abschnitte so breit wie der Block
            content=ft.Column(
                spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=inhalt
            ),
        )

    # -- Aufbau ----------------------------------------------------------------

    def stand_text() -> str:
        return f"{gemacht} von {len(plan.items)} heute" if plan.items else "Noch keine Übungen"

    stand = ft.Text(stand_text(), size=13, opacity=0.7)

    # -- Eine Übung je Bild (7.11.2026): gezeigte Übung, Wechseln, Gesamtplan ---------------

    def gezeigt() -> tuple[int, PlanItem] | None:
        """Die gezeigte Planübung mit ihrem Index unter den freien — ``None`` ohne Übungen."""
        if not frei_items:
            return None
        gesucht = state.plan_gezeigt.get(plan.id) if navigierbar else gezeigt_id
        for i, item in enumerate(frei_items):
            if item.id == gesucht:
                return i, item
        return 0, frei_items[0]

    def wechseln(item_id: str) -> None:
        """Zu dieser Planübung — der Block wird in derselben Liste ersetzt, die Beobachter
        der alten Uhr- und Zählzeile verfallen, die Liste rollt nach oben."""
        if item_id not in ids or item_id == state.plan_gezeigt.get(plan.id):
            return
        state.plan_gezeigt[plan.id] = item_id
        state.timer_beobachter.pop("uhr_in_der_uebung", None)
        state.scroll_offsets.pop(route, None)
        auffrischen()
        if hasattr(page, "run_task"):

            async def nach_oben() -> None:
                await asyncio.sleep(0.05)  # erst nach dem Aufbau hängt die Liste in Flutter
                with contextlib.suppress(Exception):
                    await liste.scroll_to(offset=0, duration=0)

            page.run_task(nach_oben)

    def wechsler(item_id: str) -> Callable[[], None]:
        return lambda: wechseln(item_id)

    def gewischt(e: Any) -> None:
        """Waagerecht gewischt (Ende der Bewegung): nach links = nächste, nach rechts =
        vorige — Schwelle wie im Verlauf; am Rand passiert nichts."""
        paar = gezeigt()
        if paar is None:
            return
        v = getattr(e, "primary_velocity", None) or 0
        i = paar[0]
        if v < -WISCH_SCHWELLE and i < len(ids) - 1:
            wechseln(ids[i + 1])
        elif v > WISCH_SCHWELLE and i > 0:
            wechseln(ids[i - 1])

    def name_von(item: PlanItem) -> str:
        u = katalog.get(item.exercise_id)
        return u.name if u is not None else "(Übung nicht mehr vorhanden)"

    def navigation_zeile(index: int) -> ft.Control:
        """‹ vorige · k/n · nächste › (`components/planpfeile.py`) — nach einer erledigten
        Übung ist der nächste Pfeil betont."""
        naechste_da = index < len(frei_items) - 1
        return pfeilzeile(
            frei_items,
            index,
            name_von=name_von,
            betont=frei_items[index].id in fertig_ids and naechste_da,
            wechsler=lambda it: wechsler(it.id),
            gesamtplan=gesamtplan_zeigen,
            # der Streifen je Übung unter den Pfeilen (Ben, 14.12.2026, Skizze B)
            erledigt=fertig_ids,
        )

    # Die Pfeile stehen fest über der Liste (Ben, 8.11.2026: „Die Pfeile links-rechts scrollen
    # mit, so dass man von überall aus durch die Übungen kommt“) — nur der Block scrollt
    pfeile_halter = pfeile_platz()
    # Die Griffleiste unter der Liste, über der Navigationsleiste (Ben, 14.12.2026, Skizze D):
    # tippen oder hochziehen holt den Gesamtplan — beim Üben, sobald der Plan mehr als eine
    # Übung hat
    griff_halter = griff_platz()

    def herkunft_zeile() -> list[ft.Control]:
        """Paket- und Kapitelpläne: woher sie kommen und „Neu laden …“ (U2, Ben 9.11.2026:
        „kann man den Plan/Kurs neu laden und es wäre wieder da, wenn die Quelle existiert“)."""
        quelle = herkunft(state, plan)
        if quelle is None:
            return []

        def oeffnen(_e: Any = None) -> None:
            blatt = neu_laden_blatt(page, state, plan, danach=state.neu_zeichnen)
            if blatt is None:
                page.show_dialog(ft.SnackBar(ft.Text("Die Quelle des Plans gibt es nicht mehr.")))
                return
            page.show_dialog(blatt)

        return [
            ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.INVENTORY_2_OUTLINED, size=16, opacity=0.7),
                    ft.Text(f"Aus {quelle}", size=12, opacity=0.75, expand=True),
                    # ein Plan aus einem früheren Durchlauf lädt nicht mehr aus dem Kapitel
                    *(
                        []
                        if plan.kurs_durchlauf_beendet is not None
                        else [
                            ft.TextButton(
                                "Neu laden …",
                                icon=ft.Icons.RESTORE,
                                on_click=oeffnen,
                                data="neu_laden",
                            )
                        ]
                    ),
                ],
            ),
            *wartet_im_plan(page, state, plan),  # V4: was auf sein Paket wartet
        ]

    def workout_hinweis() -> ft.Control:
        """Läuft das Workout dieses Plans, steht oben, wo es gerade ist — und ein Knopf zurück in
        den Fokus (Ben, 9.11.2026: „mit dem Pfeil zurück im regulären Übungsmodus landen, die Uhr
        läuft weiter und auch einfach wieder in den Fokusmodus kommen“)."""
        paar = plan_ablauf_ui.laufender(state, plan.id) if not bearbeiten else None
        if paar is None:
            return ft.Container(visible=False)
        _, teil = paar
        schritt = teil.schritt

        async def zum_fokus() -> None:
            await page.push_route(f"/plan/{plan.id}/workout")

        return ft.Container(
            margin=ft.Margin.only(left=12, right=12, top=6),
            padding=ft.Padding.only(left=12, right=4, top=4, bottom=4),
            border_radius=14,
            bgcolor=ft.Colors.TERTIARY_CONTAINER,
            data="workout_laeuft",
            on_click=zum_fokus,
            content=ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.PLAYLIST_PLAY, color=ft.Colors.ON_TERTIARY_CONTAINER),
                    ft.Text(
                        f"Workout läuft · {schritt.anzeigename}",
                        size=13,
                        weight=ft.FontWeight.W_600,
                        expand=True,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        color=ft.Colors.ON_TERTIARY_CONTAINER,
                    ),
                    ft.FilledTonalButton(
                        "Fokus", icon=ft.Icons.CENTER_FOCUS_STRONG, on_click=zum_fokus
                    ),
                ],
            ),
        )

    def pfeile_auffrischen() -> None:
        """Die feste Pfeilzeile zur gezeigten Übung — neu bei jedem Wechsel und Eintrag (der
        nächste Pfeil wird nach einer erledigten Übung betont)."""
        paar = gezeigt() if navigierbar else None
        pfeile_halter.visible = paar is not None
        pfeile_halter.content = navigation_zeile(paar[0]) if paar is not None else None
        griff_auffrischen()

    def griff_auffrischen() -> None:
        """Die Griffleiste zur gezeigten Übung: „Plan · k von n“, rechts, was heute erledigt
        ist — nur beim Üben in der Liste mit mehr als einer Übung."""
        paar = gezeigt() if navigierbar else None
        griff_halter.visible = paar is not None
        griff_halter.content = (
            griffleiste(
                f"{plan.name} · {paar[0] + 1} von {len(frei_items)}",
                f"{gemacht} erledigt",
                gesamtplan_zeigen,
            )
            if paar is not None
            else None
        )

    def uebungsteil() -> ft.Control:
        """Der eine Block beim Üben — mit Wischen, wenn der Plan mehrere hat; die Pfeile
        stehen fest darüber (`pfeile_halter`)."""
        paar = gezeigt()
        if paar is None:
            return ft.Container()
        index, item = paar
        spalte = ft.Column(
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[block(index, item)],
        )
        if not navigierbar:
            # Ohne Handler zeigt Flutter statt des Blocks „GestureDetector should have at least
            # one event handler defined“ (Ben, 7.11.2026) — also nur mit Wischen ein Mantel
            return spalte
        return ft.GestureDetector(on_horizontal_drag_end=gewischt, content=spalte)

    def gesamtplan_zeigen() -> None:
        """Der Tipp auf „x von n heute“: alle Übungen als Blatt, ein Tipp wechselt."""
        paar = gezeigt()
        zeilen: list[PlanZeile] = []
        for item in plan.items:
            u = katalog.get(item.exercise_id)
            if u is None:
                zeilen.append(PlanZeile(item.id, "(Übung nicht mehr vorhanden)", fehlt=True))
                continue
            if item.id in sperre:
                zeilen.append(
                    PlanZeile(
                        item.id,
                        u.name,
                        gesperrt=plan_ablauf_ui.frei_nach(plan, sperre[item.id], namen_im_plan()),
                        bild=uebungsbild(
                            state, u.icon_key, u.image_path, groesse=28, medien=u.media
                        ),
                    )
                )
                continue
            mit_spec = uebung_fuer(item)
            e = laufende(state, u, item)
            zeilen.append(
                PlanZeile(
                    item.id,
                    u.name,
                    ziel_text(mit_spec, ziel_wirksam(item, mit_spec)),
                    f"{stelle[item.id]}. Mal im Plan" if u.id in mehrfach else "",
                    erledigt=item.id in fertig_ids,
                    uhr_laeuft=e is not None and e.timer is not None,
                    zaehlt=laeuft_hier(state, u, item),
                    bild=uebungsbild(state, u.icon_key, u.image_path, groesse=28, medien=u.media),
                )
            )
        page.show_dialog(
            gesamtplan_blatt(
                plan.name,
                stand_text(),
                zeilen,
                paar[1].id if paar is not None else None,
                wechseln,
                workout=zum_workout if navigierbar else None,
            )
        )

    # -- Nach dem Fokus: das kurze Blatt (Ben, 14.12.2026, `components/nach_fokus.py`) --------

    def noch_einmal(item: PlanItem) -> None:
        """„Noch einmal“ im Blatt nach dem Fokus: die Uhr der Übung starten wie ▶ — und in den
        Fokus, auch wenn ▶ ihn sonst nicht öffnet (man kommt von dort)."""
        starten = uhr_fuer(item).starten
        if starten is None:
            return
        starten()
        laeuft = laufende(state, katalog[item.exercise_id], None if einzel else item)
        if laeuft is not None and not state.fokus_auto() and hasattr(page, "run_task"):

            async def gehen() -> None:
                await page.push_route(fokus_route(item))

            page.run_task(gehen)

    def nach_fokus_zeigen(marke: NachFokus) -> None:
        """Das Blatt nach einer Übung im Fokus (`docs/plan_uhr_fokus.md` §11, §12; Ben,
        14.12.2026: „das Blatt …, das es jetzt schon gibt, um Einträge nachzubearbeiten in
        Heute nur etwas modifiziert“): der Eintrag des Laufs als Karte wie im Blatt „Heute“
        (`views/leistungen.lauf_karten` — Werte, Notiz, löschen, Foto · Video · Audio ·
        Dokument), darunter „Heute insgesamt“ mit den Einträgen von davor zum Lesen, fest
        darunter „Noch einmal“ und „Weiter“.

        Schließen speichert, was in der Karte geändert ist (Korrektur, wie in „Heute“);
        Unlesbares bleibt und wird gemeldet. Die Karten entstehen einmal — ein Neufüllen
        (`blatt_fuellen`, nach „Doch eintragen“ oder dem Löschen) baut sie nur neu, wenn der
        Lauf andere Einträge hat, sonst gingen Eingaben verloren; Kopf und „Heute insgesamt“
        füllen sich jedes Mal. Die Liste darunter folgt erst, wenn das Blatt zu ist. Ein
        Anhang führt zur Aufnahme und danach wieder hierher (`einheit_ui.nach_fokus_wieder`).
        `ui.einheit._nach_dem_fokus` ruft das, sobald diese Ansicht steht — nie beim Aufbau."""
        if einzel:
            item = plan.items[0] if plan.items else None
        else:
            item = next((it for it in plan.items if it.id == marke.item_id), None)
        if item is None or item.exercise_id != marke.uebung_id or item.exercise_id not in katalog:
            return
        if blatt_fuellen:
            return  # es steht schon eines
        uebung = uebung_fuer(item)
        name = katalog[item.exercise_id].name
        # Kopf · Karten (oder „Doch eintragen“) · Heute insgesamt — drei Plätze, die Karten
        # bleiben dieselben Controls, solange der Lauf dieselben Einträge hat
        kopf_platz = ft.Container()
        karten_platz = ft.Container()
        summe_platz = ft.Container()
        fehler = ft.Text("", size=12, color=ft.Colors.ERROR, visible=False)
        spalte = ft.Column(
            spacing=12,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[kopf_platz, karten_platz, summe_platz, fehler],
        )
        nachher = Nachher()
        karten: list[Any] = []  # die Karten des Laufs (`lauf_karten`), höchstens ein Stand
        blatt: ft.BottomSheet

        def zu() -> None:
            schliessen(blatt)

        def lauf_lesen() -> uebung_lauf.Lauf | None:
            laeufe = uebung_lauf.laeufe_heute(state, marke.uebung_id, heute())
            return next((x for x in laeufe if x.einheit_id == marke.einheit_id), None)

        def eintraege_lesen(lauf: uebung_lauf.Lauf | None) -> list[SessionEntry]:
            """Was der Lauf eintrug (gültiger Stand) — und was danach am selben Lauf einen
            eigenen Eintrag begann."""
            heutige = {e.id: e for e in tages_eintraege if e.exercise_id == uebung.id}
            gefunden: dict[str, SessionEntry] = {}
            for alt_id in uebung_lauf.eintraege_des_laufs(state, marke.einheit_id):
                aktuell = state.sitzungen.eintrag_aktuell(alt_id)
                if aktuell is not None and aktuell.id in heutige:
                    gefunden[aktuell.id] = heutige[aktuell.id]
            if gefunden and lauf is not None:
                for e in heutige.values():
                    if e.started_at is not None and e.started_at >= lauf.beginn:
                        gefunden.setdefault(e.id, e)
            return sorted(gefunden.values(), key=lambda e: (e.started_at is None, e.started_at))

        def doch_eintragen() -> None:
            uebung_lauf.lauf_eintragen(state, marke.einheit_id)
            auffrischen()

        def fehler_zeigen(grund: str) -> None:
            with contextlib.suppress(Exception):  # schon zu
                fehler.value = grund
                fehler.visible = True
                fehler.update()

        def weiter_nach(ziel: str) -> Callable[[], None]:
            """Aus der Karte hinaus (Aufnahme, Anhang ansehen, HRV-Aufnahme): erst Geändertes
            speichern, dann das Blatt schließen und gehen. Von einem Anhang kommt man wieder
            in dieses Blatt zurück."""

            def handler() -> None:
                if karten and (grund := karten[0].vor_dem_weiter()) is not None:
                    fehler_zeigen(grund)
                    return
                nachher.danach(lambda: page.push_route(ziel))
                if navigation.normal(ziel).startswith(f"{marke.ziel}/{nf.ANHANG}/"):
                    nachher.danach(lambda: einheit_ui.nach_fokus_wieder(page, state, marke))
                zu()

            return handler

        def alle_bearbeiten() -> None:
            """„Bearbeiten“ an „Heute insgesamt“: das volle Blatt „Heute“ mit allen Karten."""
            nachher.danach(leistungen_zeigen(uebung))
            zu()

        def fuellen() -> None:
            lauf = lauf_lesen()
            eintraege = eintraege_lesen(lauf)
            lauf_ids = {e.id for e in eintraege}
            if not karten or {k.eintrag.id for k in karten[0].karten} != lauf_ids:
                neue = lauf_karten(page, state, uebung, lauf_ids, heute())
                neue.weiter = weiter_nach
                neue.gezeichnet = auffrischen  # nach dem Löschen: Kopf und Summe neu
                karten[:] = [neue]
                karten_platz.content = neue.liste
            stand = karten[0]
            if stand.karten:
                ende = lauf.ende.astimezone() if lauf is not None and lauf.ende else None
                unter = [
                    f"{ende:%H:%M}" if ende else "eingetragen",
                    "" if einzel else f"Plan „{plan.name}“",
                    f"Lauf {dauer_text(lauf.dauer_s)}" if lauf is not None and lauf.dauer_s else "",
                ]
                kopf_platz.content = nf.kopf(
                    f"{name} gemacht",
                    " · ".join(t for t in unter if t),
                    gemacht=True,
                    schliessen=zu,
                )
            else:
                abgebrochen = lauf is None or lauf.abgebrochen
                unter_text = "nichts eingetragen"
                if lauf is not None and lauf.dauer_s:
                    unter_text += f" · gelaufen {dauer_text(lauf.dauer_s)}"
                if lauf is not None and lauf.wdh:
                    unter_text += f" · {sum(lauf.wdh)} Wdh."
                kopf_platz.content = nf.kopf(
                    f"{name} abgebrochen" if abgebrochen else name,
                    unter_text,
                    gemacht=False,
                    schliessen=zu,
                )
                karten_platz.content = (
                    ft.FilledTonalButton(
                        "Doch eintragen", icon=ft.Icons.CHECK, on_click=doch_eintragen, data=nf.DOCH
                    )
                    if lauf is not None and lauf.nachtragbar
                    else None
                )
            # Heute insgesamt: nur, wenn es Einträge von davor gibt — die Summe zählt alle
            davor = sorted(
                stand.uebrige,
                key=lambda e: (e.started_at is not None, e.started_at),
                reverse=True,
            )
            if davor:
                eigene = [e for e in tages_eintraege if e.exercise_id == uebung.id]
                summe_platz.content = nf.insgesamt(
                    tagessumme(eigene),
                    [
                        nf.alt_zeile(
                            f"{e.started_at.astimezone():%H:%M}" if e.started_at else "",
                            eintrag_kurz(e),
                            notiz=e.note.strip(),
                            anhaenge=stand.uebrige_anhaenge.get(e.id, 0),
                        )
                        for e in davor
                    ],
                    bearbeiten=alle_bearbeiten,
                )
            else:
                summe_platz.content = None
            for platz in (karten_platz, summe_platz):
                platz.visible = platz.content is not None
            with contextlib.suppress(Exception):  # vor dem Zeigen hängt die Spalte noch nicht
                spalte.update()

        async def geschlossen(e: object) -> None:
            blatt_fuellen.clear()
            # Daneben getippt, ✕, heruntergezogen: Geändertes gilt als gespeichert (wie im
            # Blatt „Heute“) — was unlesbar ist, bleibt, wie es war
            if (
                karten
                and karten[0].geaendert()
                and (nicht := karten[0].sichern_was_geht()) is not None
            ):
                text = f"Nicht gespeichert, unlesbar: {nicht}."
                nachher.danach(lambda: page.show_dialog(ft.SnackBar(ft.Text(text))))
            auffrischen()  # jetzt auch die Liste darunter
            await nachher.bei_schliessen(e)

        def nochmal() -> None:
            nachher.danach(lambda: noch_einmal(item))
            zu()

        naechste = (
            frei_items[ids.index(item.id) + 1]
            if navigierbar and item.id in ids and ids.index(item.id) < len(ids) - 1
            else None
        )

        def weiter() -> None:
            if naechste is not None:
                ziel_id = naechste.id
                nachher.danach(lambda: wechseln(ziel_id))
            zu()

        blatt = nf.nach_fokus_blatt(
            spalte,
            nf.fuss(
                nochmal=nochmal,
                weiter=weiter if naechste is not None else None,
                weiter_name=name_von(naechste) if naechste is not None else "",
                schliessen=zu,
            ),
            on_dismiss=geschlossen,
            geschaetzt=360.0,
        )
        blatt_fuellen.append(fuellen)
        auffrischen()  # liest den Tag frisch und füllt das Blatt
        page.show_dialog(blatt)

    def zum_workout() -> None:
        """„Workout“ (7.11.2026, `docs/plan_workout.md`; seit P169 der Umschalter oben): der Plan
        läuft von vorn bis hinten — für heute, auch ohne den Schalter am Plan. Öffnet der Plan
        ohnehin als Workout, kommt das Start-Bild an diese Stelle statt darüber."""
        state.plan_als_plan.discard(plan.id)
        if startet_als_workout(plan) and route == f"/plan/{plan.id}":
            state.neu_zeichnen()
        else:
            page.run_task(page.push_route, f"/plan/{plan.id}/workout")

    def namen_im_plan() -> dict[str, str]:
        return {it.id: name_von(it) for it in plan.items}

    def uebmodus_zeile() -> ft.Control:
        """Workout · Liste oben (P169) — nicht, solange das Workout läuft (dann steht dort, wo es
        ist, mit dem Weg zurück in den Fokus)."""
        if not ueben or not plan.items or plan_ablauf_ui.laufender(state, plan.id) is not None:
            return ft.Container(visible=False)
        return modus_wahl(LISTE, zur_liste=lambda: None, zum_workout=zum_workout)

    kopf: list[ft.Control]
    if bearbeiten:
        tage = ft.Row(
            wrap=True,
            spacing=4,
            run_spacing=4,
            controls=[
                ft.Chip(
                    label=ft.Text(kurz),
                    selected=nr in plan.wochentage,
                    show_checkmark=False,
                    on_click=tag_schalter(nr),
                )
                for nr, kurz in enumerate(WOCHENTAGE_KURZ)
            ],
        )
        kopf = [
            # Reiter Plan · Uhren (· Ablauf) — immer da, nicht nur in den Unteransichten (Ben,
            # 8.11.2026: „Geht man zurück, sind die Reiter weg“)
            tutorial_ui.anker(
                state,
                "planedit.reiter",
                plan_reiter(page, route, "", ablauf_an=plan.ablauf.an),
                radius=0,
                # je Reiter ein eigener Ankerpunkt: „planedit.reiter.ablauf“ …
                teile={
                    f"planedit.reiter.{schluessel or 'plan'}": (
                        i / len(REITER),
                        0.0,
                        1 / len(REITER),
                        1.0,
                    )
                    for i, (schluessel, _text) in enumerate(REITER)
                },
            ),
            ft.TextField(
                label="Name des Plans",
                value=plan.name,
                on_change=name_geaendert,
                on_blur=umbenennen,
            ),
            *herkunft_zeile(),
            ft.Switch(
                label="Aktiv — erscheint auf „Heute“" if plan.aktiv else "Deaktiviert",
                value=plan.aktiv,
                on_change=aktiv_wechseln,
            ),
            tutorial_ui.anker(state, "planedit.tage", tage),
            ft.Text(
                f"Steht an: {tage_text(plan.wochentage)}. An anderen Tagen erscheint er nicht "
                "auf „Heute“, lässt sich aber über „Heute trainieren“ aufnehmen.",
                size=12,
                opacity=0.7,
            ),
            # Liste oder Workout — „Workout“ bringt den Reiter „Ablauf“ (10.11.2026)
            tutorial_ui.anker(state, "planedit.art", modus_zeile(page, state, plan)),
            ft.Text(
                "„Einstellen“ legt Ziel und Eingabe je Übung fest. Reihenfolge: am Griff ziehen "
                "oder mit den Pfeilen. Eine Übung darf mehrmals im Plan stehen.",
                size=12,
                opacity=0.7,
            ),
        ]
    elif nachtrag is not None:
        kopf = list(nachtrag.kopf)
    elif einzel:
        # Der Satz „Ohne Plan — …“ steht unter den Karten (`einzel_seite.spalte`)
        kopf = []
    else:
        # Kein Kopf mehr (Ben, 7.11.2026): „2/6“ in der Mitte der Pfeile öffnet den
        # Gesamtplan, die Legende der Knöpfe steht im „?“ oben (`hilfe.PLAN_MD`)
        kopf = []

    fuss: list[ft.Control] = []
    if bearbeiten:
        fuss = [
            ft.FilledButton(
                "Übung hinzufügen",
                icon=ft.Icons.ADD,
                on_click=oeffner(f"{route}/hinzufuegen"),
            ),
            ft.TextButton("Plan löschen", icon=ft.Icons.DELETE_OUTLINE, on_click=loeschen_fragen),
        ]
    elif not plan.items:
        fuss = [ft.FilledButton("Übungen hinzufügen", icon=ft.Icons.EDIT, on_click=modus_wechseln)]

    # Kopf (Name, aktiv, Tage …) und Fuß scrollen mit den Übungen — nur die
    # Leiste oben bleibt stehen. Fest stehend nahm der Kopf beim Bearbeiten den
    # halben Bildschirm, für die Übungen blieb kaum Platz (Ben, 14.10.).
    kopf_box = ft.Container(
        padding=ft.Padding.only(left=16, right=16, top=12, bottom=8),
        content=ft.Column(spacing=6, controls=kopf),
    )
    fuss_box = ft.Container(padding=16, content=ft.Row(spacing=8, wrap=True, controls=fuss))

    def listeninhalt() -> list[ft.Control]:
        if bearbeiten:
            # Kopf und Fuß sind Kopf- und Fußzeile der ziehbaren Liste — alle Blöcke
            alle = [block(i, item) for i, item in enumerate(plan.items)]
            if alle:  # Tutorial: der erste Block steht für alle
                alle[0] = tutorial_ui.anker(state, "planedit.uebung", alle[0], radius=14)
            return alle
        bloecke = [uebungsteil()] if plan.items else []
        # Unter der festen Pfeilzeile reicht ein kleiner Abstand
        oben = [kopf_box] if kopf else [ft.Container(height=4 if navigierbar else 8)]
        if nachtrag is not None:  # unter dem Block, wohin die Tipps gehen (Skizze G1)
            hinweis = ft.Text(nachtrag.hinweis(), size=12, opacity=0.7)
            return [
                *oben,
                *bloecke,
                ft.Container(
                    padding=ft.Padding.only(left=20, right=20, top=4, bottom=24), content=hinweis
                ),
            ]
        return [*oben, *bloecke, *([fuss_box] if fuss else [])]

    liste: ft.ListView
    if bearbeiten:
        liste = ft.ReorderableListView(
            expand=True,
            header=kopf_box,
            footer=fuss_box,
            show_default_drag_handles=False,
            on_reorder=gezogen,
            controls=listeninhalt(),
        )
    else:
        liste = ft.ListView(expand=True, controls=listeninhalt())
    liste = scroll_merken(page, state, route, liste)
    pfeile_auffrischen()

    # -- Nachtrag: „Fertig“ und Zurück schließen, was hier offen ist ------------------

    def nachtrag_offene() -> list[SessionEntry]:
        """Die Einträge, die der Nachtrag offen hat — um die gewählte Zeit; jetzt
        Eingetragenes bleibt offen wie beim Training."""
        if nachtrag is None or nachtrag.zeit is None:
            return []
        return [
            e
            for item in plan.items
            if item.exercise_id in katalog
            for e in stand_fuer(item, uebung_fuer(item), frisch=True).alle_offenen
        ]

    def nachtrag_schliessen() -> None:
        with zur_zeit():
            for e in nachtrag_offene():
                state.sitzungen.eintrag_schliessen(e.id)

    def nachtrag_beenden() -> None:
        nachtrag_schliessen()
        if nachtrag is not None:
            nachtrag.verlassen()

    async def nachtrag_fertig() -> None:
        nachtrag_beenden()
        ansicht = ansicht_halter[0] if ansicht_halter else None
        await page.push_route(zurueck_ziel(page, ansicht) if ansicht in page.views else fertig)

    aktionen: list[ft.Control]
    if nachtrag is not None:
        nachtrag.schliessen = nachtrag_schliessen
        nachtrag.auffrischen = auffrischen
        aktionen = [hilfe_knopf(page), ft.TextButton("Fertig", on_click=nachtrag_fertig)]
    elif einzel:
        aktionen = [timer_knopf(page, state, "plan"), hilfe_knopf(page, thema="plan")]
    else:
        # „Als Workout“ ist der Umschalter Workout · Liste oben geworden (P169)
        aktionen = [
            timer_knopf(page, state, "plan"),
            hilfe_knopf(page, thema="notation" if bearbeiten else "plan"),
            ft.IconButton(
                ft.Icons.CHECK if bearbeiten else ft.Icons.EDIT_OUTLINED,
                tooltip="Fertig" if bearbeiten else "Plan bearbeiten",
                on_click=modus_wechseln,
            ),
        ]
        # Videos hinter Links im ganzen Plan (Stufe 7, Ben 17.11.2026: „Kurse/Pläne sollen als
        # Ganzes gedownloadet werden können“) — Planübungen und ihre Übungen
        videos = videolinks(
            list(plan.media)  # die Medien des Plans selbst (Migration 069)
            + [m for i in plan.items for m in i.media]
            + [m for i in plan.items if (u := katalog.get(i.exercise_id)) for m in u.media]
        )
        if videos and not bearbeiten:
            aktionen.insert(
                0,
                ft.IconButton(
                    ft.Icons.DOWNLOAD_OUTLINED,
                    tooltip="Videos laden",
                    on_click=lambda _e=None: alle_laden(page, state, videos),
                    data="videos_laden",
                ),
            )
        # Medien des Plans selbst, dezent am Kopf (Ben, 17.11.2026, `docs/plan_medien_reiter.md`
        # §4) — nur beim Üben; bearbeitet wird im Reiter „Medien“
        if not bearbeiten and (knopf := plan_knopf(page, state, plan)) is not None:
            aktionen.insert(0, knopf)

    if ueben or einzeln:
        # Wer das Blatt nach dem Fokus zeigt, wenn eine Übung dieser Ansicht dort endet
        state.nach_fokus_oeffner[navigation.normal(route)] = nach_fokus_zeigen

    ansicht = ft.View(
        route=route,
        appbar=ft.AppBar(
            title=ft.Text(
                nachtrag.titel
                if nachtrag is not None
                # Der Name steht im festen Kopf, ungekürzt (`einzel_block`)
                else EINZEL_TITEL
                if einzeln
                else plan.name
            ),
            actions=aktionen,
        ),
        padding=0,
        controls=[
            sicher(
                ft.Column(
                    expand=True,
                    spacing=0,
                    controls=[
                        workout_hinweis(),
                        tutorial_ui.anker(state, "ueben.art", uebmodus_zeile(), radius=20),
                        tutorial_ui.anker(state, "ueben.wechsel", pfeile_halter),
                        einzel_kopf,
                        liste,
                        griff_halter,
                    ],
                )
            )
        ],
    )
    ansicht_halter.append(ansicht)
    if nachtrag is not None:
        # Zurück wie „Fertig“: Was offen ist, wird geschlossen (`components/zurueck.py`)
        return zurueck_speichert(
            page, ansicht, geaendert=lambda: True, speichern=nachtrag_beenden, meldung=""
        )
    return ansicht


#: `einzel_plan` kommt aus `core.plaene` und bleibt hier erreichbar (`app.py`, Tests)
__all__ = ["Nachtrag", "einzel_plan", "hauptfeld", "plan_view", "ziel_text"]


#: Ab dieser Geschwindigkeit (px/s, Ende der waagerechten Bewegung) zählt ein Wisch — wie im
#: Verlauf (`views/verlauf.py`)
WISCH_SCHWELLE = 300

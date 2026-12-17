"""Übung bearbeiten — Route `/uebung/neu` bzw. `/uebung/<id>/bearbeiten`.

Der eine Ort, an dem man die Übung selbst ändert (Ben, 22.10.2026, P79: „Der Zugang von
Übungen → Übung → Bearbeiten ist sinnvoll und gut“) — erreichbar über die Übungsseite, nie
direkt aus dem Üben. Aufgeräumt am 2.11.2026 (`docs/plan_uebung_bearbeiten.md`: „alles dort,
wo es hingehört“), von oben nach unten:

- **Kopf:** das Symbol oder eigene Bild groß (ein Tipp öffnet das Blatt „Symbol oder Bild“,
  `components/symbol_blatt.py`: Ablage, Hochladen, Kamera, Symbole), daneben der Name.
- **Beschreibung** als Karte; ein Tipp öffnet den Editor an Ort und Stelle (↶ ↷ Abbrechen
  Fertig, `components/notizeditor.Textnotiz`) — er schreibt in den Formularstand, gespeichert
  wird mit dem Formular.
- **Parameter** als Knöpfe: ein Chip je Feld des **Feldvorrats** (`core/result_spec.py`), ein
  Tipp schaltet ein oder aus. Darunter je eingeschaltetem Parameter eine **Karte**: eigener
  Name (`FieldSpec.label` gehört der Übung), die Chips (angetippt = angeboten, ein ungenutzter
  trägt ✕, `components/chips_wahl.py`), „Sätze“ bei Satzfeldern, Bereich bei der Skala — und
  das **Ziel** für diesen Parameter (was „Wie geplant“ beim Üben einträgt; es gilt in jedem
  Plan ohne eigenes, C2/P79). Felder, die eine Übung aus früheren Zeiten trägt und die nicht
  im Vorrat stehen, bleiben erhalten.
- **Varianten** (Ben, 21.10.2026): Etiketten innerhalb der Übung, je Variante Name, Symbol
  oder Kürzel und Beschreibung, dazu die Ziel-Variante; wer umbenennt, kann die bisherigen
  Einträge mitnehmen — das geschieht erst beim Speichern (`core.varianten`).
- **Uhr und Timer** (Ben, 17./18.10.2026): Stoppuhr und Timer an/aus, Timerzeit zählt, zählt
  als (Haltezeit oder Zeit); die Profile der Übung — das erste ist die Vorgabe, der Editor
  (Teile, „zählt“ je Abschnitt) ist eine eigene Seite, vor dem Sprung dorthin speichert das
  Formular.
- **Videos und Links**, zuletzt **Ordnen** (Typ und Region: dieselbe Auswahl wie im Katalog,
  `components/tagwahl.py`; der erste Typ ist die Kategorie).

**Seit 12.11.2026 in fünf Reitern** (`components/editor_reiter.py`, `docs/plan_uebung_
bearbeiten.md` „Reiter“): **Übung** (Kopf, Beschreibung, Ordnen, Paket mit „In ein Paket
verschieben / kopieren“), **Parameter** (mit Varianten und Verlauf-Ansichten), **Uhr** (Uhr,
Timer, „Timer hinzufügen“, Takt, Bild der Bewegung), **Sensor**, **Material** (Videos, Links,
Dateien). Ein Formular — die Reiter schalten nur um, was sichtbar ist.

Die Erklärtexte stehen nicht mehr unter den Überschriften, sondern im (i) je Abschnitt
(`components/hilfe.py`: parameter, varianten, uhr, symbol). Aus „Übung hinzufügen“ im
Plan-Editor angelegt (`<bearbeiten>/hinzufuegen/neu`), steht die neue Übung danach gleich im
Plan. Zurück speichert (Ben, 16.10.2026, `components/zurueck.py`); „Abbrechen“ verwirft.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import flet as ft

from trainingsapp.core import varianten as var
from trainingsapp.core.anhaenge import BILD, Ziel
from trainingsapp.core.bereinigen import NichtBereinigbar
from trainingsapp.core.beschreibung import abschnitte as beschreibung_abschnitte
from trainingsapp.core.bewegungsbild import (
    ist_bewegungsbild,
    mit_bewegungsbild,
    vorgabe_normal,
)
from trainingsapp.core.gps_wahl import GpsWahl
from trainingsapp.core.models import (
    BEWEGUNG,
    TAG_REGION,
    TAG_TYP,
    Exercise,
    Media,
    MediaKind,
    MediaSource,
    Plan,
    new_id,
)
from trainingsapp.core.parameter import chips_sortiert
from trainingsapp.core.result_spec import (
    FELDVORRAT,
    FieldSpec,
    FieldType,
    Layout,
    ResultSpec,
    basis_key,
    basis_label,
    instanzen,
    kennzahl_keys,
    naechster_key,
    skala_bereich_text,
    skala_lesen,
    vorrat_feld,
)
from trainingsapp.core.standards import ziel_bereinigen, ziel_spec
from trainingsapp.core.takt import Takt
from trainingsapp.core.timer import TimerProfil
from trainingsapp.core.uebung_timer import inhalt as timer_inhalt
from trainingsapp.core.uebung_timer import profile_der_uebung
from trainingsapp.core.verlauf import Ansichten, dimensionen
from trainingsapp.core.zaehlen import (
    ATEM_BEWEGUNG_VORGABE,
    ATEM_BEWEGUNGEN,
    BEWEGUNGSTYPEN,
    VORLAGE_AUTO,
    VORLAGEN_ANGEBOT,
    WDH_ART,
    SensorWahl,
    atmung_an,
    bewegungstypen_angebot,
    knopf_text,
    vorlagen_angebot,
)
from trainingsapp.ui import paketdatei, systemdialog
from trainingsapp.ui.components import medium_dazu, paketwechsel, stellung, titelbild_blatt
from trainingsapp.ui.components.abschnitt_editor import AbschnittEditor
from trainingsapp.ui.components.bewegung_karte import BewegungKarte, BewegungStand
from trainingsapp.ui.components.bewegungsbild import bewegungsbild_blatt
from trainingsapp.ui.components.chips_wahl import chips_zeile
from trainingsapp.ui.components.dialoge import Nachher, obersten_schliessen, schliessen
from trainingsapp.ui.components.editor_reiter import (
    MATERIAL,
    PARAMETER,
    SENSOR,
    UEBUNG,
    UHR,
    editor_reiter,
    vergessen,
)
from trainingsapp.ui.components.formular import formular_leiste
from trainingsapp.ui.components.gps_karte import GpsKarte
from trainingsapp.ui.components.hilfe import hilfe_knopf
from trainingsapp.ui.components.icons import AUSWAHL
from trainingsapp.ui.components.layout import sicher
from trainingsapp.ui.components.material_rolle import gelesen, rollen_zeile, werte_von
from trainingsapp.ui.components.medienliste import SYMBOLE as MEDIEN_SYMBOLE
from trainingsapp.ui.components.spec_form import SpecForm
from trainingsapp.ui.components.symbol_blatt import symbol_blatt
from trainingsapp.ui.components.tagwahl import TagWahl
from trainingsapp.ui.components.takt_blatt import takt_blatt, takt_zeile
from trainingsapp.ui.components.uebungsbild import fuellt_kachel, uebungsbild
from trainingsapp.ui.components.varianten import plakette
from trainingsapp.ui.components.varianten import symbol as varianten_symbol
from trainingsapp.ui.components.verlauf_aufteilung import ansichten_karte
from trainingsapp.ui.components.zurueck import zurueck_speichert, zurueck_ziel
from trainingsapp.ui.state import AppState
from trainingsapp.ui.views.anhang_aufnahme import aufnahme_route
from trainingsapp.ui.views.anhang_hochladen import hochladen_route
from trainingsapp.ui.views.uebung_timer import formular_profil_route
from trainingsapp.ui.views.verkleinern import paketdatei_geht, verkleinern_route

#: Die Karte eines Parameters und die Beschreibung
KARTE = ft.Colors.SURFACE_CONTAINER_LOWEST
#: Kantenlänge des Symbols im Kopf (px)
SYMBOL_GROESSE = 72
#: Kennung einer Vorlage im Dialog „Timer hinzufügen“, die die Übung schon hat (``data``)
SCHON_DABEI = "timer_schon_dabei"


def _saetze_knopf(
    key: str, saetze_an: dict[str, bool], sichtbar: bool, danach: Callable[[], None]
) -> ft.Chip:
    """„Sätze“ (Ben, 18.10.2026): ausgegraut = aus, eine Zahl je Eintrag („263“);
    angetippt = an, Eingabe je Satz („3 × 15“). ``danach`` läuft nach jedem Umschalten."""
    text = ft.Text("Sätze", opacity=1.0 if saetze_an[key] else 0.55)

    def umschalten() -> None:
        saetze_an[key] = not saetze_an[key]
        knopf.selected = saetze_an[key]
        text.opacity = 1.0 if saetze_an[key] else 0.55
        with contextlib.suppress(Exception):
            knopf.update()
        danach()

    knopf = ft.Chip(
        label=text,
        selected=saetze_an[key],
        show_checkmark=True,
        on_select=umschalten,
        visible=sichtbar,
        tooltip="An: Eingabe je Satz (3 × 15) · aus: eine Zahl je Eintrag (263)",
    )
    return knopf


def spec_bauen(felder: list[FieldSpec]) -> ResultSpec:
    """Aus den eingeschalteten Feldern die Spezifikation — Kennzahlen automatisch."""
    keys = [f.key for f in felder]
    layout = Layout.SETS if "reps" in keys else Layout.TIMED if "hold" in keys else Layout.SINGLE
    return ResultSpec(
        layout=layout,
        fields=felder,
        chart_metrics=kennzahl_keys(felder),
    )


def parameter_name(vorlage: FieldSpec) -> str:
    """So heißt der Knopf eines Vorratsfelds: der Name ohne Bereich („Skala“)."""
    return "Skala" if vorlage.type == FieldType.SCALE else vorlage.label


def uebung_bearbeiten(
    page: ft.Page,
    state: AppState,
    uebung: Exercise | None,
    *,
    plan: Plan | None = None,
    basis: str | None = None,
) -> ft.View:
    """``plan``/``basis``: neu angelegt aus „Übung hinzufügen“ im Plan-Editor (P79) — beim
    ersten Speichern kommt die Übung in den Plan, danach geht es zurück dorthin."""
    neu = uebung is None
    im_plan = plan is not None and basis is not None and neu
    if im_plan:
        route = f"{basis}/hinzufuegen/neu"
    else:
        route = "/uebung/neu" if uebung is None else f"/uebung/{uebung.id}/bearbeiten"
    vorhanden = {f.key: f for f in (uebung.result_spec.fields if uebung else [])}
    #: Die ID nach dem ersten Speichern — eine neue Übung hat erst dann eine
    gespeichert: dict[str, str] = {}

    # -- Kopf: Symbol oder Bild, Name ----------------------------------------------------

    bild_stand: dict[str, Any] = {
        "key": uebung.icon_key if uebung and uebung.icon_key else AUSWAHL[0],
        "bild": uebung.image_path if uebung else None,
    }
    symbol_kachel = ft.Container(
        width=SYMBOL_GROESSE,
        height=SYMBOL_GROESSE,
        border_radius=18,
        bgcolor=ft.Colors.SECONDARY_CONTAINER,
        alignment=ft.Alignment.CENTER,
        ink=True,
        tooltip="Symbol oder Bild wählen",
    )

    def symbol_zeichnen() -> None:
        mit_bild = bool(bild_stand["bild"])
        symbol_kachel.content = uebungsbild(
            state,
            bild_stand["key"],
            bild_stand["bild"],
            groesse=SYMBOL_GROESSE
            if fuellt_kachel(state, bild_stand["bild"], uebung.media if uebung else ())
            else 40,
            medien=uebung.media if uebung else (),
        )
        symbol_kachel.bgcolor = None if mit_bild else ft.Colors.SECONDARY_CONTAINER
        with contextlib.suppress(Exception):
            symbol_kachel.update()

    def gewaehlt_setzen(key: str, bild: str | None) -> None:
        bild_stand["key"], bild_stand["bild"] = key, bild
        symbol_zeichnen()

    async def foto_hochladen() -> None:
        """Am Handy die Fotoauswahl (verkleinert, ohne Ort — `views/anhang_hochladen.py`),
        am Rechner der Dateidialog; die Übung wird vorher gespeichert (sie braucht eine ID)."""
        if state.hochladen is not None:
            await wechseln(
                lambda formular: hochladen_route(formular, Ziel.fuer_uebung(gespeichert["id"]))
            )
            return
        try:
            dateien = await systemdialog.mit(
                ft.FilePicker().pick_files(
                    dialog_title="Bild als Symbol", allowed_extensions=["jpg", "jpeg", "png"]
                )
            )
        except Exception as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Auswahl: {fehler}")))
            return
        pfad = next((d.path for d in dateien or [] if getattr(d, "path", None)), None)
        if not pfad:
            return
        try:
            rel = state.uebungsbilder.schreiben(Path(pfad).read_bytes())
        except (NichtBereinigbar, OSError) as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Nicht gespeichert: {fehler}")))
            return
        gewaehlt_setzen(bild_stand["key"], rel)

    async def foto_aufnehmen() -> None:
        await wechseln(
            lambda formular: aufnahme_route(formular, Ziel.fuer_uebung(gespeichert["id"]), BILD)
        )

    def symbol_waehlen() -> None:
        page.show_dialog(
            symbol_blatt(
                page,
                state,
                uebung_id=uebung.id if uebung is not None else None,
                icon_key=bild_stand["key"],
                bild=bild_stand["bild"],
                waehlen=gewaehlt_setzen,
                hochladen=foto_hochladen,
                aufnehmen=foto_aufnehmen,
            )
        )

    symbol_kachel.on_click = symbol_waehlen
    symbol_zeichnen()

    # -- Bewegung (P236, Ben 30.11.2026, `components/bewegung_karte.py`): was der Fokus spielt —
    # das eigene Bild (Ablage Medien/Bewegung/, T6), die Bewegungen aus dem Paket, die Vorgabe.
    # Die Karte steht im Reiter Uhr; sie entsteht unten, wenn die Paketdateien bereit sind.
    eigenes_medium = next(
        (m for m in (uebung.media if uebung else []) if ist_bewegungsbild(m)), None
    )
    bewegung_stand = BewegungStand(
        bild=eigenes_medium.uri if eigenes_medium is not None else None,
        lauf=eigenes_medium.lauf if eigenes_medium is not None else "",
        wende=eigenes_medium.wende if eigenes_medium is not None else 0,
        vorgabe=uebung.bewegung if uebung is not None else "",
    )
    bewegung_platz = ft.Container()
    bewegung_karte: dict[str, BewegungKarte] = {}

    def bewegung_auffrischen() -> None:
        if (karte := bewegung_karte.get("karte")) is not None:
            karte.auffrischen()

    def bewegung_setzen(bild: str | None) -> None:
        """Das eigene Bild aus der Ablage gewählt (oder „Kein Bild“): es wird die Vorgabe."""
        alt = bewegung_stand.bild
        if bild != alt:
            bewegung_stand.lauf, bewegung_stand.wende = "", 0
        bewegung_stand.bild = bild
        if bild:
            bewegung_stand.vorgabe = bild
        elif bewegung_stand.vorgabe == alt:
            bewegung_stand.vorgabe = ""
        bewegung_auffrischen()

    async def bewegung_hochladen() -> None:
        """Wie `foto_hochladen`, nur in die Ablage der Bewegung — am Rechner auch ein GIF."""
        if state.hochladen is not None:
            await wechseln(
                lambda formular: hochladen_route(formular, Ziel.fuer_bewegung(gespeichert["id"]))
            )
            return
        try:
            dateien = await systemdialog.mit(
                ft.FilePicker().pick_files(
                    dialog_title="Bild der Bewegung",
                    allowed_extensions=["jpg", "jpeg", "png", "gif"],
                )
            )
        except Exception as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Auswahl: {fehler}")))
            return
        pfad = next((d.path for d in dateien or [] if getattr(d, "path", None)), None)
        if not pfad:
            return
        try:
            rel = state.bewegungsbilder.schreiben(Path(pfad).read_bytes())
        except (NichtBereinigbar, OSError) as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Nicht gespeichert: {fehler}")))
            return
        bewegung_setzen(rel)

    async def bewegung_aufnehmen() -> None:
        await wechseln(
            lambda formular: aufnahme_route(formular, Ziel.fuer_bewegung(gespeichert["id"]), BILD)
        )

    def bewegung_waehlen() -> None:
        """Die Ablage der eigenen Bilder (aus dem Blatt „Bewegung“ über „Eigenes Bild …“)."""
        page.show_dialog(
            bewegungsbild_blatt(
                page,
                state,
                uebung_id=uebung.id if uebung is not None else None,
                bild=bewegung_stand.bild,
                waehlen=bewegung_setzen,
                hochladen=bewegung_hochladen,
                aufnehmen=bewegung_aufnehmen,
            )
        )

    name = ft.TextField(
        label="Name",
        value=uebung.name if uebung else "",
        autofocus=neu,
        text_size=20,
        expand=True,
        capitalization=ft.TextCapitalization.SENTENCES,
    )

    # -- Beschreibung: Abschnitte (Name + Inhalt), Editor an Ort und Stelle (P108) -------
    # Ben, 2.11.2026: „den Text als ‚Name‘ + ‚Inhalt‘ setzen … Nur die Reihenfolge ist wichtig“
    # — gespeichert bleibt ein Text mit ``## Name``-Zeilen (`core/beschreibung.py`). Der Editor
    # ist seit U2 eine Komponente, die auch „Im Plan einstellen“ nimmt (`abschnitt_editor.py`).

    beschreibung_editor = AbschnittEditor(
        page,
        state,
        uebung.description if uebung else "",
        schluessel=f"uebung:{uebung.id if uebung is not None else 'neu'}",
    )
    beschreibung_spalte = beschreibung_editor.spalte
    beschreibung_text = beschreibung_editor.text

    def abschnitt_namen() -> list[str]:
        """Die Abschnitte der Beschreibung, wie sie gerade dasteht — ihnen lässt sich ein Stück
        zuordnen (Ben, 18.11.2026, `components/material_rolle.py`)."""
        return [a.name for a in beschreibung_abschnitte(beschreibung_text()) if a.name]

    # -- Typen und Regionen ------------------------------------------------
    # Die Tag-Auswahl wie im Katalog: zwei Kästen, Mehrfachauswahl in der
    # Reihenfolge des Antippens — der erste Typ ist die Kategorie. Was die Übung
    # trägt, steht immer zur Wahl (auch Tags, die es in der Liste nicht mehr
    # gibt). Ein neuer Tag wird erst beim Speichern angelegt; wer abbricht,
    # hinterlässt nichts.

    tagwahl = TagWahl(
        [*state.tags.namen(TAG_TYP), *(uebung.typen if uebung else [])],
        [*state.tags.namen(TAG_REGION), *(uebung.regionen if uebung else [])],
        uebung.typen if uebung else [],
        uebung.regionen if uebung else [],
        # Gelesen wird beim Speichern — nur „Atmung“ folgt dem Typ, solange es nicht umgelegt ist
        on_change=lambda _typen, _regionen: acc_neu(),
        neu_anlegen=True,
        page=page,
    )

    def typen_lesen() -> list[str]:
        return list(tagwahl.typen)

    def regionen_lesen() -> list[str]:
        return list(tagwahl.regionen)

    # -- Parameter: Knöpfe oben, je eingeschaltetem eine Karte --------------------------
    # Ein Knopf je **Art** aus dem Feldvorrat; eingeschaltet, wenn die Übung ein Feld dieser
    # Art hat. Seit 2.11.2026 (P106) darf eine Übung mehrere Felder derselben Art tragen —
    # ``hold`` und ``hold_2``, zwei Skalen (`core.result_spec.naechster_key`): „+“ auf der
    # Karte legt das nächste an, ✕ nimmt eins weg. Zur Wahl stehen die Chips der Übung und
    # die des Vorrats; das ✕ an einem ungenutzten Chip nimmt ihn aus der Wahl (Punkt 4): ein
    # eigener Chip ist damit weg, ein Vorschlag des Vorrats steht beim nächsten Öffnen wieder
    # da (Ben, 18.10.2026: „leer heißt leer“ — die Vorschläge bleiben Vorschläge).

    #: Ein Chip je Art — ``selected`` ist der Schalter
    schalter: dict[str, ft.Chip] = {}
    #: Je Art die eingeschalteten Felder (``hold``, ``hold_2`` …) — und was zuletzt an war,
    #: damit ein Aus- und Einschalten der Art sie zurückbringt
    aktiv: dict[str, list[str]] = {v.key: [] for v in FELDVORRAT}
    gemerkt_aktiv: dict[str, list[str]] = {}
    #: Je Feld der eigene Name (`FieldSpec.label`) — Punkt 6: „Einheiten benennen“
    namen: dict[str, ft.TextField] = {}
    #: Je Feld die Chips zur Wahl und die angetippten (P79: antippen statt Kommaliste)
    chips_kandidaten: dict[str, list[Any]] = {}
    chips_wahl: dict[str, list[Any]] = {}
    chips_reihen: dict[str, ft.Container] = {}
    #: Satzlisten: zählen die Sätze? Aus = eine Zahl je Eintrag (Ben, 18.10.2026)
    saetze_an: dict[str, bool] = {}
    saetze_knoepfe: dict[str, ft.Chip] = {}
    #: Skala: eigener Bereich statt fest 0–10 — auch negativ, Kommazahlen als solche
    skala_bereiche: dict[str, ft.TextField] = {}
    #: Das Ziel je Feld — ein kleines Formular je Karte, die Werte gemerkt über ein Aus-
    #: und wieder Einschalten (Punkt 7: Einstellung und Ziel auf einer Karte)
    ziel_formulare: dict[str, SpecForm] = {}
    ziel_gemerkt: dict[str, Any] = dict(uebung.default_target) if uebung else {}
    karten_spalte = ft.Column(spacing=10)

    def instanz_anlegen(key: str) -> None:
        """Der Stand eines Felds (Name, Chips, Sätze, Bereich) — aus der Übung oder, neu, aus
        dem Vorrat."""
        if key in namen:
            return
        vorlage = vorrat_feld(key)
        assert vorlage is not None
        quelle = vorhanden.get(key)
        namen[key] = ft.TextField(
            label="Name",
            value=basis_label(quelle) if quelle is not None else parameter_name(vorlage),
            dense=True,
            expand=True,
            capitalization=ft.TextCapitalization.SENTENCES,
        )
        if vorlage.type == FieldType.SCALE:
            skala_bereiche[key] = ft.TextField(
                label="Bereich",
                value=skala_bereich_text(quelle or vorlage),
                hint_text="0 - 10 · -5 - 5 · 0.0 - 10.0",
                helper="Kommazahlen so: 0.0 - 10.0",
                dense=True,
                width=200,
            )
        elif vorlage.type not in (FieldType.BOOL, FieldType.TEXT):
            # Leer heißt leer (Ben, 18.10.2026): ohne angetippten Chip nur das freie Feld
            chips_kandidaten[key] = chips_sortiert(
                [*vorlage.quick, *(quelle.quick if quelle is not None else [])]
            )
            chips_wahl[key] = chips_sortiert(list((quelle or vorlage).quick))
            chips_reihen[key] = ft.Container()
        if vorlage.type == FieldType.SET_LIST:
            # Neu dazu: „Sätze“ aus (Ben, 8.11.2026) — eine Zahl je Eintrag; an schaltet, wer
            # je Satz eingeben will. Vorhandene Felder behalten ihren Stand.
            saetze_an[key] = quelle.saetze if quelle is not None else False

    # (``basis`` ist der Weg zum Plan — die Art heißt hier ``art``)
    for key in vorhanden:
        art = basis_key(key)
        if art in aktiv and not var.ist_variante(vorhanden[key]):
            instanz_anlegen(key)
            aktiv[art].append(key)
    for art, keys in aktiv.items():
        aktiv[art] = instanzen(art, keys)
    # Eine neue Übung beginnt ohne Parameter — nur abhaken (Ben, 17.12.2026: „Die meisten user
    # brauchen keine Sätze“; bis dahin mit „Wiederholungen“). Wer etwas eintragen will,
    # schaltet es ein.

    def aktive_keys() -> list[str]:
        """Alle eingeschalteten Felder in der Ordnung des Vorrats, je Art nach Nummer."""
        return [k for v in FELDVORRAT for k in aktiv[v.key]]

    def an(basis: str) -> bool:
        return bool(aktiv[basis])

    def chips_zeichnen(key: str) -> None:
        vorlage = vorrat_feld(key)
        assert vorlage is not None

        def umschalten(wert: Any) -> None:
            liste = chips_wahl[key]
            chips_wahl[key] = [w for w in liste if w != wert] if wert in liste else [*liste, wert]
            chips_neu(key)
            ziel_neu()

        def ergaenzen(neue: list[Any]) -> None:
            chips_kandidaten[key] = chips_sortiert([*chips_kandidaten[key], *neue])
            chips_wahl[key] = chips_sortiert([*chips_wahl[key], *neue])
            chips_neu(key)
            ziel_neu()

        def entfernen(wert: Any) -> None:
            chips_kandidaten[key] = [w for w in chips_kandidaten[key] if w != wert]
            chips_wahl[key] = [w for w in chips_wahl[key] if w != wert]
            chips_neu(key)

        dazu: list[ft.Control] = []
        if key in saetze_knoepfe:
            dazu.append(saetze_knoepfe[key])
        chips_reihen[key].content = chips_zeile(
            vorlage,
            chips_sortiert(chips_kandidaten[key]),
            chips_wahl[key],
            umschalten=umschalten,
            ergaenzen=ergaenzen,
            entfernen=entfernen,
            dazu=dazu,
        )

    def chips_neu(key: str) -> None:
        chips_zeichnen(key)
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            chips_reihen[key].update()

    def schalter_zeichnen(basis: str) -> None:
        schalter[basis].selected = an(basis)
        with contextlib.suppress(Exception):
            schalter[basis].update()

    def parameter_umschalter(basis: str) -> Callable[[Any], None]:
        def handler(_e: object = None) -> None:
            if aktiv[basis]:
                gemerkt_aktiv[basis] = list(aktiv[basis])
                aktiv[basis] = []
            else:
                aktiv[basis] = gemerkt_aktiv.get(basis) or [basis]
                for key in aktiv[basis]:
                    instanz_anlegen(key)
            schalter_zeichnen(basis)
            karten_neu()
            uhr_zeichnen()

        return handler

    def noch_eine(basis: str) -> Callable[[], None]:
        """„+“ auf der Karte: ein weiteres Feld dieser Art — gleicher Typ, eigener Name,
        eigene Chips (P106)."""

        def handler() -> None:
            key = naechster_key(basis, aktive_keys())
            instanz_anlegen(key)
            aktiv[basis] = instanzen(basis, [*aktiv[basis], key])
            karten_neu()
            uhr_zeichnen()

        return handler

    def instanz_entferner(key: str) -> Callable[[], None]:
        def handler() -> None:
            basis = basis_key(key)
            aktiv[basis] = [k for k in aktiv[basis] if k != key]
            schalter_zeichnen(basis)
            karten_neu()
            uhr_zeichnen()

        return handler

    for vorlage in FELDVORRAT:
        schalter[vorlage.key] = ft.Chip(
            label=ft.Text(parameter_name(vorlage)),
            selected=an(vorlage.key),
            show_checkmark=True,
            tooltip=f"{vorlage.label}{f' ({vorlage.unit})' if vorlage.unit else ''}",
            on_select=parameter_umschalter(vorlage.key),
        )
    parameter_knoepfe = ft.Row(
        wrap=True, spacing=6, run_spacing=6, controls=list(schalter.values())
    )
    # Felder, die nicht im Vorrat stehen (ältere oder besondere), bleiben erhalten — die
    # Varianten haben ihren eigenen Abschnitt.
    fremde = [
        f for key, f in vorhanden.items() if basis_key(key) not in aktiv and not var.ist_variante(f)
    ]

    def ziel_werte() -> dict[str, Any]:
        """Alles, was in den Zielformularen steht — auch für ausgeschaltete gemerkt."""
        for form in ziel_formulare.values():
            ziel_gemerkt.update(form.werte())
        return dict(ziel_gemerkt)

    def ziel_feld_fuer(key: str) -> FieldSpec | None:
        return next((f for f in ziel_spec(spec_aktuell()).fields if f.key == key), None)

    def karte(key: str) -> ft.Control:
        """Die Karte eines eingeschalteten Felds: Name und Einheit, „+“ für ein weiteres
        dieser Art, ✕ (ab dem zweiten), Chips (mit „Sätze“), Bereich der Skala — und das
        Ziel."""
        vorlage = vorrat_feld(key)
        assert vorlage is not None
        basis = basis_key(key)
        kopf: list[ft.Control] = [namen[key]]
        if vorlage.unit:
            kopf.append(ft.Text(vorlage.unit, size=13, opacity=0.7))
        if vorlage.type not in (FieldType.BOOL, FieldType.TEXT):
            kopf.append(
                ft.IconButton(
                    ft.Icons.ADD,
                    icon_size=20,
                    tooltip=f"Noch ein Feld „{parameter_name(vorlage)}“ — eigener Name und Chips",
                    on_click=noch_eine(basis),
                )
            )
        if len(aktiv[basis]) > 1:
            kopf.append(
                ft.IconButton(
                    ft.Icons.CLOSE,
                    icon_size=18,
                    tooltip="Dieses Feld entfernen",
                    on_click=instanz_entferner(key),
                )
            )
        teile: list[ft.Control] = [
            ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=kopf)
        ]
        if vorlage.type == FieldType.SCALE:
            teile.append(skala_bereiche[key])
        elif key in chips_reihen:
            if key in saetze_an and key not in saetze_knoepfe:
                saetze_knoepfe[key] = _saetze_knopf(key, saetze_an, True, ziel_neu)
            chips_zeichnen(key)
            teile.append(chips_reihen[key])
        elif vorlage.type == FieldType.BOOL:
            teile.append(
                ft.Text("Ein Haken beim Üben — für den offenen Eintrag.", size=12, opacity=0.6)
            )
        elif vorlage.type == FieldType.TEXT:
            teile.append(
                ft.Text("Ein Textfeld beim Üben — für den offenen Eintrag.", size=12, opacity=0.6)
            )
        ziel_feld = ziel_feld_fuer(key)
        if ziel_feld is not None and (
            ziel_gemerkt.get(key) not in (None, "", []) or key in ziel_offen
        ):
            form = SpecForm(
                ResultSpec(fields=[replace(ziel_feld, label="Ziel")]),
                {key: ziel_gemerkt.get(key)},
                page=page,
                vorgaben=False,
            )
            ziel_formulare[key] = form
            teile.append(
                ft.Container(
                    padding=ft.Padding.only(top=4),
                    content=form.control,
                    tooltip="Was „Wie geplant“ beim Üben einträgt — in jedem Plan ohne eigenes",
                )
            )
        elif ziel_feld is not None:
            # Das Ziel ist die Ausnahme (Ben, 8.11.2026): erst ein Tipp öffnet das Feld — so
            # bleibt die Karte übersichtlich
            teile.append(
                ft.Row(
                    controls=[
                        ft.TextButton(
                            "Ziel setzen …",
                            icon=ft.Icons.FLAG_OUTLINED,
                            tooltip="Was „Wie geplant“ beim Üben einträgt — in jedem Plan "
                            "ohne eigenes; ohne Ziel trägt „Wie geplant“ nichts vor",
                            on_click=ziel_oeffner(key),
                        )
                    ]
                )
            )
        return ft.Container(
            bgcolor=KARTE,
            border_radius=14,
            padding=ft.Padding.only(left=12, right=10, top=6, bottom=10),
            content=ft.Column(spacing=8, tight=True, controls=teile),
        )

    #: Karten, auf denen das Zielfeld aufgeklappt ist (ohne Wert bleibt es zu, 8.11.2026)
    ziel_offen: set[str] = set()

    def ziel_oeffner(key: str) -> Callable[[], None]:
        def handler() -> None:
            ziel_offen.add(key)
            karten_neu()

        return handler

    def karten_zeichnen() -> None:
        ziel_werte()  # die Werte der alten Formulare merken, bevor sie ersetzt werden
        ziel_formulare.clear()
        karten: list[ft.Control] = [karte(k) for k in aktive_keys()]
        if fremde:
            karten.append(
                ft.Text(
                    "Weitere Felder dieser Übung bleiben erhalten: "
                    + ", ".join(f.label for f in fremde),
                    size=12,
                    opacity=0.6,
                )
            )
        if not karten:
            karten.append(ft.Text("Kein Parameter — „Gemacht“ hakt nur ab.", size=12, opacity=0.6))
        karten_spalte.controls = karten

    def karten_neu() -> None:
        karten_zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            karten_spalte.update()

    def ziel_neu() -> None:
        """Chips, „Sätze“ oder Varianten haben sich geändert: die Zielformulare folgen."""
        karten_neu()
        ziel_variante_neu()

    # -- Varianten (Ben, 21.10.2026; Skizzen D3, D4) -----------------------------------------
    # Gehalten im Formular — „Abbrechen“ verwirft auch hier. Bisherige Einträge umbenennen
    # (Skizze A5) geschieht erst beim Speichern, sonst passten Übung und Einträge nach einem
    # Abbrechen nicht mehr zusammen.

    varianten_liste: list[var.Variante] = var.varianten(uebung.result_spec) if uebung else []
    #: (alt, neu): bisherige Einträge beim Speichern mitnehmen
    umbenennen: list[tuple[str, str]] = []
    varianten_spalte = ft.Column(spacing=2)
    #: Die Ziel-Variante (das Ziel kann eine Variante vorgeben) — unter den Varianten
    ziel_variante_bereich = ft.Container()

    def varianten_zeichnen() -> None:
        reihen: list[ft.Control] = []
        for k, v in enumerate(varianten_liste):
            texte: list[ft.Control] = [ft.Text(v.name, weight=ft.FontWeight.W_600)]
            if v.text:
                texte.append(ft.Text(v.text, size=12, opacity=0.7))
            reihen.append(
                ft.Container(
                    padding=ft.Padding.only(left=8, top=4, bottom=4),
                    border_radius=12,
                    bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
                    content=ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            plakette(v, 36),
                            ft.Column(spacing=0, expand=True, controls=texte),
                            ft.IconButton(
                                ft.Icons.ARROW_UPWARD,
                                tooltip="Nach oben — die Reihenfolge der Knöpfe beim Eintragen",
                                visible=k > 0,
                                on_click=varianten_schieber(v.name),
                            ),
                            ft.IconButton(
                                ft.Icons.EDIT_OUTLINED,
                                tooltip=f"„{v.name}“ bearbeiten",
                                on_click=varianten_bearbeiter(v.name),
                            ),
                        ],
                    ),
                )
            )
        if not varianten_liste:
            reihen.append(
                ft.Text(
                    "Noch keine. Beim Üben legt das Etikett neben „Notiz“ auch eine an.",
                    size=12,
                    opacity=0.6,
                )
            )
        varianten_spalte.controls = reihen

    def ziel_variante_zeichnen() -> None:
        ziel_werte()
        ziel_formulare.pop(var.VARIANTE, None)
        feld = ziel_feld_fuer(var.VARIANTE)
        if feld is None:
            ziel_variante_bereich.content = None
            ziel_variante_bereich.visible = False
            return
        form = SpecForm(
            ResultSpec(fields=[replace(feld, label="Ziel-Variante")]),
            {var.VARIANTE: ziel_gemerkt.get(var.VARIANTE)},
            page=page,
            vorgaben=False,
        )
        ziel_formulare[var.VARIANTE] = form
        ziel_variante_bereich.visible = True
        ziel_variante_bereich.content = ft.Container(
            padding=ft.Padding.only(top=4),
            content=form.control,
            tooltip="Welche Variante „Wie geplant“ wählt — leer: keine Vorgabe",
        )

    def ziel_variante_neu() -> None:
        ziel_variante_zeichnen()
        with contextlib.suppress(Exception):
            ziel_variante_bereich.update()

    def varianten_neu_zeichnen() -> None:
        varianten_zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            varianten_spalte.update()
        ziel_neu()

    def varianten_schieber(name_: str) -> Callable[[], None]:
        def handler() -> None:
            varianten_liste[:] = var.verschoben(varianten_liste, name_, -1)
            varianten_neu_zeichnen()

        return handler

    def varianten_bearbeiter(name_: str | None) -> Callable[[], None]:
        return lambda: variante_dialog(name_)

    def variante_dialog(bisher: str | None) -> None:
        """Skizze D4: Symbol (oder Kürzel), Name, Beschreibung — und Entfernen."""
        alt = next((v for v in varianten_liste if v.name == bisher), None)
        symbol_wahl = {"key": alt.symbol if alt is not None else ""}
        name_feld = ft.TextField(
            label="Name",
            value=alt.name if alt is not None else "",
            autofocus=alt is None,
            capitalization=ft.TextCapitalization.NONE,
        )
        kuerzel_feld = ft.TextField(
            label="oder Kürzel",
            value=alt.kuerzel if alt is not None else "",
            hint_text="z. B. UA",
            width=130,
            dense=True,
            max_length=var.KUERZEL_MAX,
        )
        text_feld = ft.TextField(
            label="Beschreibung (optional)",
            value=alt.text if alt is not None else "",
            multiline=True,
            min_lines=1,
            max_lines=3,
        )
        bisherige = (
            state.sitzungen.variante_zaehlen(state.profil.id, uebung.id, alt.name)
            if alt is not None and uebung is not None
            else 0
        )
        mitnehmen = ft.Checkbox(
            label=f"Auch die {bisherige} bisherigen Einträge mit „{bisher}“ umbenennen",
            value=True,
            visible=False,
        )

        def name_geaendert(_e: object = None) -> None:
            mitnehmen.visible = bisherige > 0 and (name_feld.value or "").strip() != bisher
            with contextlib.suppress(Exception):
                mitnehmen.update()

        name_feld.on_change = name_geaendert
        kacheln: dict[str, ft.Container] = {}

        def symbol_waehler(key: str) -> Callable[[], None]:
            def handler() -> None:
                symbol_wahl["key"] = key
                for k, kachel in kacheln.items():
                    kachel.bgcolor = ft.Colors.PRIMARY_CONTAINER if k == key else None
                with contextlib.suppress(Exception):
                    page.update()

            return handler

        for key in (*var.SYMBOLE, ""):
            icon = varianten_symbol(key)
            kacheln[key] = ft.Container(
                width=44,
                height=44,
                border_radius=10,
                alignment=ft.Alignment.CENTER,
                ink=True,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                bgcolor=ft.Colors.PRIMARY_CONTAINER if key == symbol_wahl["key"] else None,
                tooltip="Kein Symbol — dann gilt das Kürzel" if not key else None,
                content=ft.Icon(icon) if icon is not None else ft.Text("keins", size=11),
                on_click=symbol_waehler(key),
            )
        nachher = Nachher()

        def uebernehmen(_e: object = None) -> None:
            fehler = False
            try:
                neuer_name = var.name_pruefen(
                    name_feld.value or "", [v.name for v in varianten_liste], bisher=bisher
                )
                name_feld.error = None
            except ValueError as grund:
                name_feld.error, fehler = str(grund), True
            try:
                kuerzel = var.kuerzel_pruefen(kuerzel_feld.value or "")
                kuerzel_feld.error = None
            except ValueError as grund:
                kuerzel_feld.error, fehler = str(grund), True
            try:
                text = var.text_pruefen(text_feld.value or "")
                text_feld.error = None
            except ValueError as grund:
                text_feld.error, fehler = str(grund), True
            if fehler:
                with contextlib.suppress(Exception):
                    page.update()
                return
            neu_ = var.Variante(neuer_name, symbol_wahl["key"], kuerzel, text)
            varianten_liste[:] = var.ersetzen(varianten_liste, bisher, neu_)
            if (
                bisher is not None
                and neuer_name != bisher
                and mitnehmen.visible
                and mitnehmen.value
            ):
                umbenennen.append((bisher, neuer_name))
            nachher.danach(varianten_neu_zeichnen)
            schliessen(dialog)

        def entfernen(_e: object = None) -> None:
            if bisher is not None:
                varianten_liste[:] = var.entfernen(varianten_liste, bisher)
            nachher.danach(varianten_neu_zeichnen)
            schliessen(dialog)

        aktionen: list[ft.Control] = []
        if alt is not None:
            aktionen.append(
                ft.TextButton(
                    "Entfernen",
                    style=ft.ButtonStyle(color=ft.Colors.ERROR),
                    tooltip="Bisherige Einträge behalten ihre Variante",
                    on_click=entfernen,
                )
            )
        aktionen += [
            ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog)),
            ft.FilledButton("Übernehmen", icon=ft.Icons.CHECK, on_click=uebernehmen),
        ]
        dialog: ft.AlertDialog = ft.AlertDialog(
            on_dismiss=nachher.bei_schliessen,
            # Der Dialog scrollt selbst — eine scrollende Spalte darin ließ eine Lücke über
            # den Knöpfen (Web-Foto, 21.10.2026)
            scrollable=True,
            title=ft.Text("Variante bearbeiten" if alt is not None else "Neue Variante"),
            content=ft.Column(
                tight=True,
                spacing=12,
                controls=[
                    ft.Text("SYMBOL", size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
                    ft.Row(wrap=True, spacing=6, run_spacing=6, controls=list(kacheln.values())),
                    ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            kuerzel_feld,
                            ft.Text("gilt ohne Symbol", size=12, opacity=0.6, expand=True),
                        ],
                    ),
                    name_feld,
                    mitnehmen,
                    text_feld,
                ],
            ),
            actions=aktionen,
        )
        page.show_dialog(dialog)

    varianten_zeichnen()

    # -- Videolinks ----------------------------------------------------------

    medien_zeilen: list[tuple[ft.TextField, ft.TextField]] = []
    medien_spalte = ft.Column(spacing=6)
    #: Rolle, „von selbst zeigen“ und „ersetzt“ je Stück (P200) — Links nach ihrem Titelfeld,
    #: Paketdateien nach ihrer Adresse; die Zeilen schreiben hinein (`material_rolle`)
    link_rollen: dict[int, dict[str, Any]] = {}
    paket_rollen: dict[str, dict[str, Any]] = {}

    def paket_rolle(m: Media) -> dict[str, Any]:
        return paket_rollen.setdefault(m.uri, werte_von(m))

    def ersetzbar_ohne(uri: str) -> list[tuple[str, str]]:
        """Die anderen Stücke der Übung — eines davon kann dieses ersetzen (die Erweiterung
        ersetzt das Standard-Video)."""
        alle = [(m.uri, (paket_titelfeld(m).value or "").strip()) for m in paket_medien]
        alle += [((a.value or "").strip(), (t.value or "").strip()) for t, a in medien_zeilen]
        return [(u, t) for u, t in alle if u and u != uri]

    #: Dateien aus dem Paket (U3) — ohne Adressfeld, nur herausnehmen (ein Update bringt sie
    #: dann nicht zurück, U1); das Bild der Bewegung (lokal) hat seine eigene Karte
    paket_medien: list[Media] = [
        m for m in (uebung.media if uebung else []) if m.source == MediaSource.PAKET
    ]
    #: Je Paketdatei ihr Titelfeld — einmal angelegt, wie die Felder der Links
    paket_titel: dict[str, ft.TextField] = {}

    def paket_titelfeld(m: Media) -> ft.TextField:
        if m.uri not in paket_titel:
            paket_titel[m.uri] = ft.TextField(label="Titel", value=m.title, dense=True)
        return paket_titel[m.uri]

    def paket_medien_lesen() -> list[Media]:
        return [
            replace(m, title=(paket_titelfeld(m).value or "").strip(), **gelesen(paket_rolle(m)))
            for m in paket_medien
        ]

    def ist_bewegung_im_formular(m: Media) -> bool:
        return paket_rolle(m).get("rolle") == BEWEGUNG

    def bewegung_rolle_setzen(uri: str, rolle: str) -> None:
        """Aus dem Blatt „Bewegung“: eine Bilddatei der Übung wird Bewegung bzw. wieder
        Erklärung im Material (P236, `docs/plan_bewegung_uhr.md` §2.3)."""
        m = next((x for x in paket_medien if x.uri == uri), None)
        if m is None:
            return
        paket_rolle(m)["rolle"] = rolle
        medien_zeichnen()
        with contextlib.suppress(Exception):
            medien_spalte.update()

    _paket_der_uebung = (
        state.pakete.laden(uebung.package_id) if uebung is not None and uebung.package_id else None
    )
    bewegung_karte["karte"] = BewegungKarte(
        page,
        state,
        bewegung_stand,
        medien=lambda: [m for m in paket_medien_lesen() if m.kind == MediaKind.IMAGE],
        rolle_setzen=bewegung_rolle_setzen,
        takt=lambda: takt_stand["takt"],
        eigenes_waehlen=bewegung_waehlen,
        vorlage=lambda: acc_lesen().vorlage,
        paket_name=_paket_der_uebung.name if _paket_der_uebung is not None else "",
    )
    bewegung_platz.content = bewegung_karte["karte"].control

    async def datei_fuers_paket() -> None:
        """Eine Datei vom Gerät (U4): bereinigt in die Ablage, gespeichert mit dem Formular."""
        pfad = await paketdatei.datei_waehlen(page)
        if pfad is None:
            return
        try:
            name = await paketdatei.ablegen(state, pfad, pfad.suffix)
        except (NichtBereinigbar, OSError) as fehler:
            page.show_dialog(ft.SnackBar(ft.Text(f"Nicht übernommen: {fehler}")))
            return
        if all(m.uri != name for m in paket_medien):
            paket_medien.append(paketdatei.medium_fuer(name, pfad.stem))
        medien_zeichnen()
        page.update()

    async def paketdatei_aufnehmen(art: str) -> None:
        """Kamera (U4): das Formular speichert, die Aufnahme hängt sich an die Übung."""
        await wechseln(
            lambda formular: aufnahme_route(formular, Ziel.fuer_paketdatei(gespeichert["id"]), art)
        )

    async def paketdatei_hochladen() -> None:
        await wechseln(
            lambda formular: hochladen_route(formular, Ziel.fuer_paketdatei(gespeichert["id"]))
        )

    def vorhandenes_dazu(m: Media) -> None:
        """Ein Stück, das es schon gibt (`core/medien_vorrat.py`): dieselbe Datei bzw. Adresse,
        hier mit eigener Rolle und eigenem Zeitpunkt."""
        if m.source == MediaSource.PAKET:
            if all(x.uri != m.uri for x in paket_medien):
                paket_medien.append(m)
            medien_zeichnen()
        else:
            zeile_anlegen(m)
        page.update()

    def schon_da() -> set[str]:
        return {m.uri for m in paket_medien} | {(a.value or "").strip() for _t, a in medien_zeilen}

    def medien_menue() -> ft.Control:
        """„Medium hinzufügen“ — dieselbe Reihe wie überall (`components/medium_dazu.py`)."""
        return medium_dazu.menue(
            page,
            state,
            medium_dazu.Wege(
                link=link_hinzufuegen,
                datei=datei_fuers_paket,
                aufnehmen=paketdatei_aufnehmen,
                fotoauswahl=paketdatei_hochladen,
                vorhandenes=vorhandenes_dazu,
            ),
            vorhandene=lambda: medium_dazu.vorrat_von(state, ohne=schon_da()),
            tooltip="Link, Foto, Video, Ton oder Datei — Dateien reisen mit, wenn du die Übung "
            "als Paket weitergibst; Ortsangaben fallen weg",
        )

    def video_bearbeiten(m: Media) -> Callable[[Any], None]:
        """Zur Ansicht „Verkleinern“ (Größe · Kürzen · Ausschnitt) — das Formular speichert
        vorher, beim Zurückkommen entsteht es aus der Datenbank neu."""

        def handler(_e: Any = None) -> None:
            page.run_task(wechseln, lambda formular: verkleinern_route(formular, m.uri))

        return handler

    def paket_entferner(m: Media) -> Callable[[], None]:
        def handler() -> None:
            paket_medien.remove(m)
            medien_zeichnen()
            page.update()

        return handler

    def entferner(zeile: tuple[ft.TextField, ft.TextField]) -> Callable[[], None]:
        def handler() -> None:
            medien_zeilen.remove(zeile)
            medien_zeichnen()
            page.update()

        return handler

    def zum_reiter_uhr(_e: Any = None) -> None:
        reiter.zeigen(UHR)
        page.update()

    def medien_zeichnen() -> None:
        # Bewegungen stehen im Reiter Uhr (P236 e, Ben 30.11.2026: „dieser Bereich sollte für
        # Inhalte reserviert sein“) — hier nur ein Hinweis mit Sprung dorthin
        bewegungen_hier = [m for m in paket_medien if ist_bewegung_im_formular(m)]
        hinweis: list[ft.Control] = []
        if bewegungen_hier:
            n = len(bewegungen_hier)
            hinweis = [
                ft.Container(
                    border_radius=10,
                    padding=ft.Padding.symmetric(horizontal=8, vertical=6),
                    ink=True,
                    on_click=zum_reiter_uhr,
                    data="bewegungen_im_reiter_uhr",
                    content=ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.DIRECTIONS_RUN, size=20),
                            ft.Text(
                                f"{n} Bewegung{'en' if n > 1 else ''} — im Reiter Uhr",
                                size=13,
                                expand=True,
                            ),
                            ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18),
                        ],
                    ),
                )
            ]
        medien_spalte.controls = [
            *hinweis,
            *(
                ft.Column(
                    spacing=0,
                    tight=True,
                    controls=[
                        ft.Row(
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(MEDIEN_SYMBOLE.get(m.kind, ft.Icons.ATTACH_FILE), size=20),
                                ft.Container(content=paket_titelfeld(m), expand=True),
                                ft.Text("Datei", size=11, opacity=0.6),
                                *(
                                    [
                                        ft.IconButton(
                                            ft.Icons.COMPRESS,
                                            icon_size=18,
                                            tooltip="Verkleinern, kürzen, zuschneiden … "
                                            "(speichert das Formular)",
                                            on_click=video_bearbeiten(m),
                                            data=("medium_bearbeiten", m.uri),
                                        )
                                    ]
                                    if paketdatei_geht(m.uri)
                                    else []
                                ),
                                ft.IconButton(
                                    ft.Icons.CLOSE,
                                    tooltip="Aus der Übung nehmen",
                                    on_click=paket_entferner(m),
                                ),
                            ],
                        ),
                        rollen_zeile(
                            paket_rolle(m),
                            ersetzbar=ersetzbar_ohne(m.uri),
                            kennung=m.uri,
                            abschnitte=abschnitt_namen,
                            titelbild=titelbild_blatt.fuer(
                                page,
                                state,
                                lambda m=m: replace(  # type: ignore[misc]
                                    m, title=(paket_titelfeld(m).value or "").strip()
                                ),
                            ),
                        ),
                    ],
                )
                for m in paket_medien
                if not ist_bewegung_im_formular(m)
            ),
            *(
                ft.Column(
                    spacing=0,
                    tight=True,
                    controls=[
                        ft.Row(
                            spacing=6,
                            controls=[
                                ft.Container(content=titel, expand=2),
                                ft.Container(content=adresse, expand=3),
                                ft.IconButton(
                                    ft.Icons.CLOSE,
                                    tooltip="Entfernen",
                                    on_click=entferner((titel, adresse)),
                                ),
                            ],
                        ),
                        rollen_zeile(
                            link_rollen.setdefault(id(titel), werte_von(None)),
                            ersetzbar=ersetzbar_ohne((adresse.value or "").strip()),
                            kennung=(adresse.value or "").strip(),
                            abschnitte=abschnitt_namen,
                            titelbild=titelbild_blatt.fuer(
                                page,
                                state,
                                lambda titel=titel, adresse=adresse: Media(  # type: ignore[misc]
                                    uri=(adresse.value or "").strip(),
                                    title=(titel.value or "").strip(),
                                ),
                            ),
                        ),
                    ],
                )
                for titel, adresse in medien_zeilen
            ),
        ]

    def zeile_anlegen(medium: Media | None = None) -> None:
        titelfeld = ft.TextField(label="Titel", value=medium.title if medium else "", dense=True)
        link_rollen[id(titelfeld)] = werte_von(medium)
        medien_zeilen.append(
            (
                titelfeld,
                ft.TextField(
                    label="Adresse (https://…)",
                    value=medium.uri if medium else "",
                    dense=True,
                    keyboard_type=ft.KeyboardType.URL,
                ),
            )
        )
        medien_zeichnen()

    def link_hinzufuegen() -> None:
        zeile_anlegen()
        page.update()

    for m in uebung.media if uebung else []:
        if m.source == MediaSource.URL:  # nur Links — nicht das Bild der Bewegung (T6)
            zeile_anlegen(m)
    # Auch ohne Link einmal zeichnen: sonst blieben Paketdateien (und der Hinweis auf die
    # Bewegungen) unsichtbar, bis jemand einen Link anlegt (Web-Foto 30.11.2026, Kniebeuge)
    medien_zeichnen()

    # -- Timer (Ben, 17.10.2026) -------------------------------------------------
    # Die eigenen Profile der Übung, im Formular gehalten: „Abbrechen“ verwirft auch hier.

    timer_liste: list[TimerProfil] = (
        profile_der_uebung(uebung) if uebung is not None and uebung.timer else []
    )
    timer_spalte = ft.Column(spacing=6)

    def regel_profil() -> TimerProfil | None:
        """Ohne eigenes Profil gilt die Timer-Regel der Übung als Einzeltimer (Paket
        „Standard“) — als Hinweis, nicht als Zeile."""
        if uebung is None:
            return None
        return next(iter(profile_der_uebung(replace(uebung, timer=[]))), None)

    def timer_zeichnen() -> None:
        reihen: list[ft.Control] = []
        for k, p in enumerate(timer_liste):
            vorgabe = " · Vorgabe" if k == 0 and len(timer_liste) > 1 else ""
            reihen.append(
                ft.Container(
                    padding=ft.Padding.only(left=12, top=4, bottom=4),
                    border_radius=12,
                    bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
                    content=ft.Row(
                        spacing=4,
                        controls=[
                            ft.Icon(ft.Icons.TIMER, size=20),
                            ft.Column(
                                expand=True,
                                spacing=0,
                                controls=[
                                    ft.Text(
                                        (p.name or "Timer") + vorgabe, weight=ft.FontWeight.W_600
                                    ),
                                    ft.Text(p.kurztext(), size=12, opacity=0.7),
                                ],
                            ),
                            ft.IconButton(
                                ft.Icons.ARROW_UPWARD,
                                tooltip="Nach oben — das erste ist die Vorgabe",
                                on_click=timer_nach_oben(k),
                                visible=k > 0,
                            ),
                            ft.IconButton(
                                ft.Icons.EDIT_OUTLINED,
                                tooltip="Bearbeiten: Teile, Abschnitte, „zählt“",
                                on_click=timer_bearbeiter(p.id),
                            ),
                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                tooltip="Aus der Übung entfernen",
                                on_click=timer_entferner(k),
                            ),
                        ],
                    ),
                )
            )
        if not timer_liste:
            regel = regel_profil()
            reihen.append(
                ft.Text(
                    f"Ohne eigenes Profil gilt die Timer-Regel der Übung: {regel.kurztext()}."
                    if regel is not None
                    else "Noch kein Timer — „Timer hinzufügen“ legt einen an oder übernimmt "
                    "einen aus der Timer-Bibliothek.",
                    size=12,
                    opacity=0.6,
                )
            )
        timer_spalte.controls = reihen

    def timer_neu_zeichnen() -> None:
        timer_zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            timer_spalte.update()

    # -- Takt (Ben, 5.11.2026, `docs/plan_taktgeber.md` §5): die Zeile „Takt: 4-7-8 · 4/min“
    # mit Stift (Takt-Blatt → „In die Übung“) und ✕ — im Formular gehalten, gespeichert mit
    # der Übung; „Abbrechen“ verwirft auch hier ----------------------------------------------
    takt_stand: dict[str, Takt | None] = {"takt": uebung.takt if uebung is not None else None}
    takt_platz = ft.Container()

    def takt_setzen(neu: Takt | None) -> None:
        takt_stand["takt"] = neu if neu is not None and not neu.leer else None
        takt_zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            takt_platz.update()
        bewegung_auffrischen()  # die Karte nennt den Takt (P236)

    def takt_bearbeiten() -> None:
        page.show_dialog(
            takt_blatt(
                page,
                state,
                takt=takt_stand["takt"],
                titel="Takt der Übung",
                in_die_uebung=takt_setzen,
                uebung_name=(name.value or "").strip(),
                bewegung=bewegung_karte["karte"].vorgabe_folge(),
            )
        )

    def takt_zeichnen() -> None:
        takt_platz.content = takt_zeile(
            takt_stand["takt"], bearbeiten=takt_bearbeiten, entfernen=lambda: takt_setzen(None)
        )

    takt_zeichnen()

    def timer_nach_oben(k: int) -> Callable[[], None]:
        def handler() -> None:
            timer_liste.insert(0, timer_liste.pop(k))
            timer_neu_zeichnen()

        return handler

    def timer_entferner(k: int) -> Callable[[], None]:
        def handler() -> None:
            timer_liste.pop(k)
            timer_neu_zeichnen()

        return handler

    # -- Die Uhr in der Übung (Ben, 18.10.2026: „die Uhr kann … separat ein/abgeschalten
    # werden. Ist die Uhr ein, hat man automatisch Zeit mit dabei“) ----------------------
    uhr_vorher = uebung.zaehlt_als if uebung is not None else ""
    uhr_schalter = ft.Switch(
        label="Uhr beim Üben",
        value=uebung.uhr if uebung is not None else True,
        on_change=lambda: uhr_zeichnen(),
    )
    # Ob Timerzeit zählt (Ben, 22.10.2026, P79 D2): hier die Vorgabe, beim Üben in der Leiste
    # für jetzt umschaltbar
    zaehlt_schalter = ft.Switch(
        label="Zeit der Uhr zählt",
        value=uebung.zeit_zaehlt if uebung is not None else True,
        on_change=lambda: uhr_zeichnen(),
    )
    zaehlt_als_wahl = ft.SegmentedButton(
        segments=[ft.Segment(value="hold", label=ft.Text("Haltezeit"))],
        selected=[uhr_vorher or "hold"],
        allow_empty_selection=False,
        show_selected_icon=False,
    )

    def zeitfelder() -> list[str]:
        """Die Zeitfelder der Übung (Haltezeiten, Zeiten) — „Zeit“ immer, auch ohne den
        Parameter (die Uhr trägt sie ein)."""
        keys = [k for k in aktive_keys() if basis_key(k) in ("hold", "duration")]
        return keys if "duration" in keys else [*keys, "duration"]

    def zaehlt_als_zeichnen() -> None:
        """Die Wahl „zählt als“ folgt den Zeitfeldern (P106: je Zeitfeld ein Knopf, mit
        seinem Namen)."""
        keys = zeitfelder()

        def beschriftung(k: str) -> str:
            if k not in namen:
                return "Zeit"
            vorlage = vorrat_feld(k)
            return (namen[k].value or "").strip() or (vorlage.label if vorlage else k)

        zaehlt_als_wahl.segments = [
            ft.Segment(value=k, label=ft.Text(beschriftung(k))) for k in keys
        ]
        gewaehlt = next(iter(zaehlt_als_wahl.selected or []), "")
        if gewaehlt not in keys:
            halten = [k for k in keys if basis_key(k) == "hold"]
            zaehlt_als_wahl.selected = [halten[0] if halten else "duration"]

    zaehlt_als_zeile = ft.Row(
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[ft.Text("Zählt als", weight=ft.FontWeight.W_600), zaehlt_als_wahl],
    )
    uhr_text = ft.Text(size=12, opacity=0.7)
    uhr_spalte = ft.Column(
        spacing=8, controls=[uhr_schalter, zaehlt_schalter, zaehlt_als_zeile, uhr_text]
    )

    def uhr_zeichnen() -> None:
        """„Zählt als“ nur mit Haltezeit — sonst zählt die Uhr immer als Zeit. Der Stand in
        einem Satz; die Erklärung steht im (i)."""
        an_ = bool(uhr_schalter.value)
        zaehlt = bool(zaehlt_schalter.value)
        halten = an("hold")
        zaehlt_als_zeichnen()
        zaehlt_schalter.visible = an_
        zaehlt_als_zeile.visible = an_ and zaehlt and halten
        if not an_:
            uhr_text.value = "Keine Uhr — „Gemacht“ hakt nur ab."
        elif not zaehlt:
            uhr_text.value = "Läufe tragen nur „gemacht“ ein."
        elif halten:
            uhr_text.value = "Jeder Lauf: ein Satz im offenen Eintrag."
        else:
            uhr_text.value = "Jeder Lauf zählt als Zeit im offenen Eintrag."
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            uhr_spalte.update()
        # Die Karte „Beschleunigungssensor“ folgt den Wiederholungsfeldern, die Karte „GPS“
        # den Feldern Strecke und Zeit
        acc_neu()
        gps_karte.neu()

    def zaehlt_als_lesen() -> str:
        """Die Vorgabe (Haltezeit) bleibt leer, solange nie etwas anderes gewählt war — eine
        Paketübung gilt sonst als „geändert: Zählt als“."""
        wahl = str(next(iter(zaehlt_als_wahl.selected or []), "hold"))
        vorgabe = next((k for k in zeitfelder() if basis_key(k) == "hold"), "hold")
        return "" if wahl == vorgabe and not uhr_vorher else wahl

    # -- Beschleunigungssensor (Ben, 4.11.2026, `docs/plan_beschleunigung.md` §3): jede Übung
    # hat die Karte (P117: „da jede Übung eine Atemkomponente haben kann“). Die Schalter
    # bleiben ``None`` (= wie die Übung: Wiederholungen mit einem Feld der Art „reps“, Atmung
    # beim Typ „Atmung“), bis man sie umlegt — wie „Zählt als“: eine Paketübung gälte sonst
    # als „geändert: Beschleunigungssensor“ ------------------------------------------------
    acc_vorher = uebung.beschleunigung if uebung is not None else SensorWahl()
    acc_wahl: dict[str, bool | None] = {
        "wiederholungen": acc_vorher.wiederholungen,
        "atmung": acc_vorher.atmung,
    }

    def wdh_keys() -> list[str]:
        """Die Wiederholungsfelder, wie sie jetzt eingeschaltet sind (``reps``, ``reps_2`` …)."""
        return [k for k in aktive_keys() if basis_key(k) == WDH_ART]

    def acc_vorgabe(schluessel: str) -> bool:
        """Was gilt, solange nichts umgelegt ist — aus den Feldern und Typen von jetzt. Ohne
        Wiederholungsfeld zählt die Übung, wenn eine Bewegung gewählt ist — das Zählen bringt
        sein Feld dann mit (`core.zaehlen.zaehlt_ohne_feld`, Ben 17.12.2026)."""
        if schluessel == "wiederholungen":
            bewegung = str(bewegung_wahl.value or VORLAGE_AUTO)
            return bool(wdh_keys()) or bewegung != VORLAGE_AUTO or bool(typ_wahl.value)
        return atmung_an(Exercise(typen=typen_lesen()))

    def acc_umschalten(schluessel: str, schalter_: ft.Switch) -> None:
        """Umgelegt: eine eigene Wahl — zurück auf die Vorgabe wieder „wie die Übung“."""
        wert = bool(schalter_.value)
        vorher = getattr(acc_vorher, schluessel)
        acc_wahl[schluessel] = None if vorher is None and wert == acc_vorgabe(schluessel) else wert
        acc_neu()

    # Kleine Schalter (§3.1) — „Wiederholungen“ ausgeschrieben, nie „Wdh.“
    wdh_schalter: ft.Switch = ft.Switch(label="Wiederholungen")
    atmung_schalter: ft.Switch = ft.Switch(label="Atmung")
    wdh_schalter.on_change = lambda: acc_umschalten("wiederholungen", wdh_schalter)
    atmung_schalter.on_change = lambda: acc_umschalten("atmung", atmung_schalter)
    # „Bewegung“ (A5, Ben 5.11.2026): die Vorlagen aus hrv-core, die die App anbietet
    # (`core.zaehlen.VORLAGEN_ANGEBOT`: Automatisch, Kniebeuge, Liegestütz), der Hinweis je
    # Vorlage darunter. Ein unbekannter Schlüssel (neueres hrv-core, ein Paket) zeigt
    # „Automatisch“ und bleibt gespeichert, bis man wählt — die Paketübung gälte sonst als
    # geändert
    angebot = vorlagen_angebot()
    vorlage_vorher = acc_vorher.vorlage if acc_vorher.vorlage in VORLAGEN_ANGEBOT else VORLAGE_AUTO
    bewegung_wahl = ft.Dropdown(
        value=vorlage_vorher,
        options=[ft.DropdownOption(key=v.schluessel, text=v.name) for v in angebot],
        dense=True,
        expand=True,
        border=ft.OutlineInputBorder(border_radius=8),
    )
    bewegung_hinweis = ft.Text(size=12, opacity=0.7)
    # **Bewegungstyp** (Ben, 12.11.2026): woran der Sensor die Wiederholung abliest — die
    # Übung bestimmt es vor („Kniebeuge Fokus auf die x-Achse, Liegestütze y-Achse“). Leer =
    # wie die Vorlage; ein gespeicherter Schlüssel, den diese App nicht anbietet, zeigt „wie
    # die Vorlage“ und bleibt, bis man wählt (`core.zaehlen.BEWEGUNGSTYPEN`)
    typ_vorher = acc_vorher.signal if acc_vorher.signal in BEWEGUNGSTYPEN else ""
    typ_wahl = ft.Dropdown(
        value=typ_vorher,
        options=[ft.DropdownOption(key=k, text=n) for k, n in bewegungstypen_angebot()],
        dense=True,
        expand=True,
        border=ft.OutlineInputBorder(border_radius=8),
        data="bewegungstyp",
    )
    typ_hinweis = ft.Text(size=12, opacity=0.7)
    bewegung_zeile = ft.Column(
        spacing=4,
        tight=True,
        controls=[
            ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[ft.Text("Bewegung", weight=ft.FontWeight.W_600), bewegung_wahl],
            ),
            bewegung_hinweis,
            ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[ft.Text("Bewegungstyp", weight=ft.FontWeight.W_600), typ_wahl],
            ),
            typ_hinweis,
        ],
    )
    # Die Atmung hat ihren eigenen Bewegungstyp — bisher nur das Kippen des Gurts; weitere
    # Verfahren kommen mit hrv-core. Mit einer Möglichkeit steht sie als Satz da, ab zweien
    # als Auswahl
    atem_vorher = (
        acc_vorher.atmung_bewegung
        if acc_vorher.atmung_bewegung in ATEM_BEWEGUNGEN
        else ATEM_BEWEGUNG_VORGABE
    )
    atem_wahl = ft.Dropdown(
        value=atem_vorher,
        options=[ft.DropdownOption(key=k, text=n) for k, n in ATEM_BEWEGUNGEN.items()],
        dense=True,
        expand=True,
        border=ft.OutlineInputBorder(border_radius=8),
        visible=len(ATEM_BEWEGUNGEN) > 1,
        data="atem_bewegungstyp",
    )
    atem_zeile = ft.Column(
        spacing=4,
        tight=True,
        controls=[
            ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text("Bewegungstyp", weight=ft.FontWeight.W_600),
                    atem_wahl,
                    ft.Text(
                        ATEM_BEWEGUNGEN[ATEM_BEWEGUNG_VORGABE],
                        visible=len(ATEM_BEWEGUNGEN) == 1,
                    ),
                ],
            ),
            ft.Text(
                "Die Atmung wird am Kippen des Gurts abgelesen — bisher das einzige Verfahren, "
                "geprüft nur am Polar H10.",
                size=12,
                opacity=0.7,
            ),
        ],
    )

    def bewegung_hinweis_setzen() -> None:
        gewaehlt = str(bewegung_wahl.value or VORLAGE_AUTO)
        hinweis = next((v.hinweis for v in angebot if v.schluessel == gewaehlt), "")
        bewegung_hinweis.value = f"Umkehrpunkt oben — {hinweis}" if hinweis else ""
        typ = str(typ_wahl.value or "")
        if not typ:
            typ_hinweis.value = "Der Sensor liest die Wiederholung ab, wie die Vorlage es sagt."
        elif typ in ("hauptachse", "betrag"):
            typ_hinweis.value = "Gerätefrei — gilt an jedem Gerät mit Beschleunigungssensor."
        else:
            typ_hinweis.value = (
                "Meint die Ausrichtung des Brustgurts (Polar H10) — an einem anderen Gerät "
                "zählt „Automatisch“."
            )

    def bewegung_gewaehlt(_e: object = None) -> None:
        bewegung_hinweis_setzen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            bewegung_zeile.update()

    bewegung_wahl.on_select = bewegung_gewaehlt
    typ_wahl.on_select = bewegung_gewaehlt
    bewegung_hinweis_setzen()
    zaehlt_in_wahl = ft.SegmentedButton(
        segments=[ft.Segment(value="reps", label=ft.Text("Wiederholungen"))],
        selected=[acc_vorher.feld or "reps"],
        allow_empty_selection=False,
        show_selected_icon=False,
    )
    zaehlt_in_zeile = ft.Row(
        spacing=12,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[ft.Text("Zählt in", weight=ft.FontWeight.W_600), zaehlt_in_wahl],
    )
    acc_text = ft.Text(size=12, opacity=0.7)
    acc_karte = ft.Container(
        bgcolor=KARTE,
        border_radius=14,
        padding=ft.Padding.only(left=12, right=10, top=6, bottom=10),
        content=ft.Column(
            spacing=8,
            tight=True,
            controls=[
                wdh_schalter,
                bewegung_zeile,
                zaehlt_in_zeile,
                atmung_schalter,
                atem_zeile,
                acc_text,
            ],
        ),
    )

    def zaehlt_in_zeichnen(keys: list[str]) -> None:
        """„Zählt in“ unter den Namen der Karten (P106) — die Wahl bleibt, solange es ihr Feld
        gibt, sonst das erste."""

        def beschriftung(k: str) -> str:
            vorlage = vorrat_feld(k)
            name_ = namen[k].value if k in namen else ""
            return (name_ or "").strip() or (vorlage.label if vorlage else k)

        zaehlt_in_wahl.segments = [
            ft.Segment(value=k, label=ft.Text(beschriftung(k))) for k in keys
        ] or [ft.Segment(value="reps", label=ft.Text("Wiederholungen"))]
        gewaehlt = next(iter(zaehlt_in_wahl.selected or []), "")
        if keys and gewaehlt not in keys:
            zaehlt_in_wahl.selected = [keys[0]]

    def acc_zeichnen() -> None:
        """Schalter, „Bewegung“ und „Zählt in“ nach dem Stand — ohne Feld der Art „reps“ zählt
        der Sensor in „Wiederholungen“, das der Eintrag dazubekommt (Ben, 17.12.2026; bis dahin
        war der Schalter ausgegraut). Der Stand in einem Satz."""
        keys = wdh_keys()
        wdh_gewaehlt = acc_wahl["wiederholungen"]
        wdh_schalter.value = (
            acc_vorgabe("wiederholungen") if wdh_gewaehlt is None else bool(wdh_gewaehlt)
        )
        gewaehlt = acc_wahl["atmung"]
        atmung_schalter.value = acc_vorgabe("atmung") if gewaehlt is None else bool(gewaehlt)
        wdh = bool(wdh_schalter.value)
        zaehlt_in_zeichnen(keys)
        bewegung_zeile.visible = wdh
        atem_zeile.visible = bool(atmung_schalter.value)
        zaehlt_in_zeile.visible = wdh and len(keys) > 1
        knopf = knopf_text(wdh, bool(atmung_schalter.value))
        acc_text.value = (
            f"Beim Üben der Knopf „{knopf}“, wenn ein Gerät mit Beschleunigungssensor "
            "verbunden ist."
            if knopf
            else "Aus — an dieser Übung zählt der Sensor nicht."
        )

    def acc_neu() -> None:
        acc_zeichnen()
        with contextlib.suppress(Exception):  # noch nicht auf der Seite
            acc_karte.update()

    def zaehlt_in_lesen() -> str | None:
        """Das erste Wiederholungsfeld ist die Vorgabe — leer, solange nie anderes gewählt war."""
        keys = wdh_keys()
        if len(keys) < 2:
            return acc_vorher.feld  # nichts zu wählen: wie es war
        wahl = str(next(iter(zaehlt_in_wahl.selected or []), keys[0]))
        return None if wahl == keys[0] and not acc_vorher.feld else wahl

    def vorlage_lesen() -> str:
        """Die gewählte Vorlage — unberührt bleibt, was gespeichert war (auch ein Schlüssel,
        den diese App nicht anbietet)."""
        wahl = str(bewegung_wahl.value or VORLAGE_AUTO)
        return acc_vorher.vorlage if wahl == vorlage_vorher else wahl

    def typ_lesen() -> str:
        """Der Bewegungstyp — wie die Vorlage: unberührt bleibt, was gespeichert war."""
        wahl = str(typ_wahl.value or "")
        return acc_vorher.signal if wahl == typ_vorher else wahl

    def atem_typ_lesen() -> str:
        """Die Vorgabe (Kippen) bleibt leer, solange nie etwas anderes gewählt war."""
        wahl = str(atem_wahl.value or ATEM_BEWEGUNG_VORGABE)
        return acc_vorher.atmung_bewegung if wahl == atem_vorher else wahl

    def acc_lesen() -> SensorWahl:
        return SensorWahl(
            wiederholungen=acc_wahl["wiederholungen"],
            atmung=acc_wahl["atmung"],
            vorlage=vorlage_lesen(),
            feld=zaehlt_in_lesen(),
            signal=typ_lesen(),
            atmung_bewegung=atem_typ_lesen(),
        )

    # -- GPS (Ben, 13.11.2026, `docs/plan_gps.md` §12): mit einer Rechenart steht die Übung
    # unter „Messung → GPS“ zur Wahl, das Training wird bei ihr eingetragen — in die Felder
    # Strecke und Zeit, soweit sie sie hat ---------------------------------------------------
    def gps_felder_fehlen() -> list[str]:
        return [n for art, n in (("distance", "Strecke"), ("duration", "Zeit")) if not an(art)]

    def gps_felder_anlegen() -> None:
        for art in ("distance", "duration"):
            if not an(art):
                parameter_umschalter(art)(None)

    gps_karte = GpsKarte(
        page,
        uebung.gps if uebung is not None else GpsWahl(),
        karte_farbe=KARTE,
        felder_fehlen=gps_felder_fehlen,
        felder_anlegen=gps_felder_anlegen,
    )

    async def wechseln(
        ziel: str | Callable[[str], str] | None = None, profil_id: str | None = None
    ) -> None:
        """Weiter zu ``ziel`` (ein Weg, oder einer aus dem Weg des Formulars; sonst in den
        Profil-Editor) — das Formular speichert vorher (beim Zurückkommen entsteht es aus der
        Datenbank neu). Fehlt etwas (Name), bleibt es hier."""
        if sichern() is not None:
            return
        formular = f"/uebung/{gespeichert['id']}/bearbeiten"
        if uebung is None and state.navigation[-1:] == [route]:
            # Die neue Übung ist jetzt gespeichert: An die Stelle von „Neue Übung“ tritt ihr
            # Formular — Zurück führt dorthin, nicht in ein leeres Formular und nicht an ihm
            # vorbei (`ui/navigation.py`)
            state.navigation[-1] = formular
        if callable(ziel):
            ziel = ziel(formular)
        await page.push_route(ziel or formular_profil_route(formular, profil_id))

    async def timer_editor(profil_id: str | None) -> None:
        await wechseln(profil_id=profil_id)

    def gehe_zu(ziel: str) -> Callable[[], Any]:
        """Ein Link aus dem Formular (P79: Wege statt Wegbeschreibungen) — speichert vorher."""

        async def handler() -> None:
            await wechseln(ziel)

        return handler

    def timer_bearbeiter(profil_id: str) -> Callable[[], Any]:
        async def handler() -> None:
            await timer_editor(profil_id)

        return handler

    def timer_hinzufuegen() -> None:
        """„Timer hinzufügen“: ein neues Profil im Editor oder eine Kopie aus der
        Timer-Bibliothek. Weiter geht es erst, wenn der Dialog zu ist (`Nachher`)."""
        dialog: ft.AlertDialog
        nachher = Nachher()

        def nehmen(vorlage: TimerProfil) -> Callable[[], None]:
            def handler() -> None:
                kopie = TimerProfil.aus_dict(vorlage.als_dict())
                if kopie is not None:
                    kopie.id = new_id()
                    timer_liste.append(kopie)
                nachher.danach(timer_neu_zeichnen)
                schliessen(dialog)

            return handler

        def neues() -> None:
            nachher.danach(lambda: timer_editor(None))
            schliessen(dialog)

        vorhandene = {timer_inhalt(p) for p in timer_liste}

        dialog = ft.AlertDialog(
            on_dismiss=nachher.bei_schliessen,
            title=ft.Text("Timer für diese Übung"),
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.ADD),
                        title=ft.Text("Neuer Timer"),
                        subtitle=ft.Text(
                            "Ein Abschnitt oder Teile mit Runden — speichert vorher die Übung",
                            size=12,
                        ),
                        on_click=neues,
                    ),
                    ft.Text(
                        "Oder eine Vorlage — die Übung bekommt eine eigene Kopie.",
                        size=12,
                        opacity=0.7,
                    ),
                    *(
                        # Was die Übung schon hat, ist ausgegraut (Ben, 12.11.2026: dieselbe
                        # Vorlage ließ sich mehrfach hinzufügen) — gleich heißt: gleicher Inhalt
                        ft.ListTile(
                            title=ft.Text(p.name),
                            subtitle=ft.Text(p.kurztext(), size=12),
                            trailing=ft.Text("schon dabei", size=12) if dabei else None,
                            disabled=dabei,
                            data=SCHON_DABEI if dabei else None,
                            on_click=None if dabei else nehmen(p),
                        )
                        for p, dabei in (
                            (p, timer_inhalt(p) in vorhandene) for p in state.timer_profile()
                        )
                    ),
                ],
            ),
            actions=[ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog))],
        )
        page.show_dialog(dialog)

    timer_zeichnen()
    uhr_zeichnen()

    # -- Speichern -------------------------------------------------------------

    def felder_lesen() -> list[FieldSpec]:
        felder: list[FieldSpec] = []
        for key in aktive_keys():
            vorlage_feld = vorrat_feld(key)
            assert vorlage_feld is not None
            alt = vorhanden.get(key)
            chips = chips_wahl.get(
                key, list((alt or vorlage_feld).quick)
            )  # Skala, Ja/Nein, Freitext: wie sie sind
            label = (namen[key].value or "").strip() or parameter_name(vorlage_feld)
            # Was der Editor nicht anbietet, bleibt, wie die Übung es hat (N107): Einheit,
            # Grenzen, Schrittweite und Pflicht einer Paketübung — nur bei gleicher Art, ein
            # Altbestand mit anderem Typ unter dem Schlüssel bekommt die Vorlage
            basis = alt if alt is not None and alt.type == vorlage_feld.type else vorlage_feld
            feld = replace(
                basis,
                label=label,
                quick=chips_sortiert(chips),
                default=alt.default if alt is not None else vorlage_feld.default,
                saetze=saetze_an.get(key, True),
            )
            if feld.type == FieldType.SCALE:
                bereich = skala_bereiche[key].value or ""
                lo, hi, schritt = skala_lesen(bereich) or (0.0, 10.0, 1.0)
                ganz = float(schritt).is_integer()
                feld = replace(
                    feld,
                    min=int(lo) if ganz else lo,
                    max=int(hi) if ganz else hi,
                    step=int(schritt) if ganz else schritt,
                    default=None,
                )
            felder.append(feld)
        felder.extend(fremde)
        return felder

    def spec_aktuell() -> ResultSpec:
        """Die Spezifikation, wie „Speichern“ sie jetzt schriebe — für das Ziel."""
        return var.mit_varianten(spec_bauen(felder_lesen()), varianten_liste)

    def ziel_lesen(spec: ResultSpec) -> dict[str, Any]:
        """Nur Werte, die es in der neuen Spezifikation noch gibt und die etwas sagen."""
        return ziel_bereinigen(ziel_werte(), spec)

    karten_zeichnen()
    ziel_variante_zeichnen()

    #: Die neue Übung, **einmal** angelegt: zweimal Speichern (Doppeltipp, Speichern und
    #: gleich Zurück) schreibt dieselbe Übung, nicht zwei gleichnamige (N82)
    neue_uebung = Exercise()
    #: Stand beim Öffnen bzw. beim letzten Speichern — „geändert?“ vergleicht dagegen
    ausgang: dict[str, Any] = {}

    def eingelesen() -> Exercise:
        ziel = uebung if uebung is not None else neue_uebung
        ziel.name = (name.value or "").strip()
        ziel.typen = typen_lesen()
        ziel.category = ziel.typen[0] if ziel.typen else ""
        ziel.description = beschreibung_text()
        ziel.icon_key = bild_stand["key"]
        ziel.image_path = bild_stand["bild"]
        ziel.result_spec = var.mit_varianten(spec_bauen(felder_lesen()), varianten_liste)
        ziel.default_target = ziel_lesen(ziel.result_spec)
        ziel.regionen = regionen_lesen()
        ziel.timer = [p.als_dict() for p in timer_liste]
        ziel.uhr = bool(uhr_schalter.value)
        ziel.zeit_zaehlt = bool(zaehlt_schalter.value)
        ziel.zaehlt_als = zaehlt_als_lesen()
        ziel.beschleunigung = acc_lesen()
        ziel.takt = takt_stand["takt"]
        ziel.gps = gps_karte.lesen()
        videos = [
            Media(
                kind=MediaKind.VIDEO,
                source=MediaSource.URL,
                uri=(adresse.value or "").strip(),
                title=(titel.value or "").strip(),
                **gelesen(link_rollen.get(id(titel), werte_von(None))),
            )
            for titel, adresse in medien_zeilen
            if (adresse.value or "").strip()
        ]
        # Das eigene Bild der Bewegung (T6) bleibt als Medium neben den Videos, mit seiner Laufart;
        # die Vorgabe steht an der Übung (P236, Migration 075)
        ziel.media = mit_bewegungsbild(
            [*paket_medien_lesen(), *videos],
            bewegung_stand.bild,
            bewegung_stand.lauf,
            bewegung_stand.wende,
        )
        ziel.bewegung = vorgabe_normal(ziel.media, bewegung_stand.vorgabe)
        return ziel

    def stand() -> tuple[Any, ...]:
        """Alles, was man hier ändern kann — für „Zurück speichert“ (geändert oder nicht)."""
        return (
            name.value or "",
            beschreibung_text(),
            typen_lesen(),
            regionen_lesen(),
            [
                (
                    k,
                    list(chips_wahl.get(k, [])),
                    namen[k].value or "",
                    (skala_bereiche[k].value or "") if k in skala_bereiche else "",
                )
                for k in aktive_keys()
            ],
            sorted(saetze_an.items()),
            ziel_werte(),
            bild_stand["key"],
            bild_stand["bild"],
            [
                (t.value or "", a.value or "", sorted(link_rollen.get(id(t), {}).items()))
                for t, a in medien_zeilen
            ],
            [(m.uri, m.title, sorted(m.zusatz().items())) for m in paket_medien_lesen()],
            [p.als_dict() for p in timer_liste],
            bool(uhr_schalter.value),
            bool(zaehlt_schalter.value),
            zaehlt_als_lesen(),
            acc_lesen().als_dict(),
            gps_karte.lesen().als_dict(),
            takt_stand["takt"].als_dict() if takt_stand["takt"] is not None else None,
            (
                bewegung_stand.bild,
                bewegung_stand.lauf,
                bewegung_stand.wende,
                bewegung_stand.vorgabe,
            ),
            [(v.name, v.symbol, v.kuerzel, v.text) for v in varianten_liste],
            list(umbenennen),
        )

    def sichern() -> str | None:
        """Prüfen und speichern — ``None`` = gespeichert, sonst warum nicht."""
        if not (name.value or "").strip():
            name.error = "Ein Name muss sein."
            reiter.zeigen(UEBUNG)  # der Fehler steht dort
            page.update()
            return "Ein Name muss sein."
        name.error = None
        for key in aktiv["scale"]:
            feld = skala_bereiche[key]
            if skala_lesen(feld.value or "") is None:
                feld.error = "z. B. 0 - 10 oder -5 - 5 oder 0.0 - 10.0"
                reiter.zeigen(PARAMETER)
                page.update()
                return "Der Bereich der Skala ist unlesbar (z. B. 0 - 10)."
            feld.error = None
        ziel = eingelesen()
        state.uebungen.speichern(ziel)
        if im_plan and plan is not None and not gespeichert.get("im_plan"):
            # Aus „Übung hinzufügen“: Sie kommt gleich in den Plan — und folgt der Übung (P79)
            state.plaene.uebung_hinzufuegen(plan.id, ziel.id)
            gespeichert["im_plan"] = plan.id
        gespeichert["id"] = ziel.id
        # Umbenannte Varianten: die bisherigen Einträge erst jetzt mitnehmen (Skizze A5)
        for alt, neu_ in umbenennen:
            state.sitzungen.variante_umbenennen(state.profil.id, ziel.id, alt, neu_)
        umbenennen.clear()
        ausgang["stand"] = (
            stand()
        )  # gespeichert ist der neue Ausgangsstand — Zurück speichert nicht nochmal
        return None

    async def speichern() -> None:
        if sichern() is not None:
            return
        vergessen(state, route)
        if im_plan and plan is not None and basis is not None:
            page.show_dialog(ft.SnackBar(ft.Text(f"Angelegt — steht jetzt in „{plan.name}“")))
            await page.push_route(basis)
            return
        page.show_dialog(ft.SnackBar(ft.Text("Gespeichert")))
        await page.push_route(woher() or f"/uebung/{gespeichert['id']}")

    def woher() -> str | None:
        """Die Ansicht, aus der man ins Formular kam — die Übungsseite unter einem Plan oder
        der Einzelübung (`…/info`), der Timer der Übung: „Speichern“ und „Abbrechen“ führen
        dorthin wie Zurück, statt eine zweite Übungsseite darüberzulegen (Durchsicht
        11.11.2026). ``None``: die Übungsseite `/uebung/<id>` — bei einer neuen Übung, einer
        Kopie (darunter liegt die Seite des Originals) und ohne Stapel."""
        if uebung is None or ansicht not in page.views:
            return None
        ziel = zurueck_ziel(page, ansicht)
        teile = [t for t in ziel.split("/") if t]
        if not teile or (teile[0] == "uebung" and teile[1:2] != [uebung.id]):
            return None
        return ziel

    async def abbrechen() -> None:
        vergessen(state, route)
        if im_plan:
            await page.push_route(f"{basis}/hinzufuegen")
            return
        await page.push_route("/" if uebung is None else woher() or f"/uebung/{uebung.id}")

    def abschnitt(text: str, rechts: ft.Control | None = None) -> ft.Control:
        return ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(text, size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
                rechts or ft.Container(),
            ],
        )

    # -- Paket: „Auf Paketstand zurücksetzen“ (Ben, 7.11.2026: nur hier, die Übungsseite zeigt
    # nur, was abweicht) — setzt die gespeicherte Übung zurück und öffnet ihre Seite
    paket_bereich: list[ft.Control] = []
    paket = (
        state.pakete.laden(uebung.package_id) if uebung is not None and uebung.package_id else None
    )
    geaendert = (
        state.pakete.abweichungen(uebung) if paket is not None and uebung is not None else []
    )
    if paket is not None and uebung is not None and geaendert:
        zurueckgesetzt = Nachher()

        def zuruecksetzen() -> None:
            assert uebung is not None
            try:
                state.pakete.zuruecksetzen([uebung.id])
            except sqlite3.Error as fehler:
                obersten_schliessen(page)
                page.show_dialog(ft.SnackBar(ft.Text(f"Nicht zurückgesetzt: {fehler}")))
                return
            zurueckgesetzt.danach(lambda: page.run_task(page.push_route, f"/uebung/{uebung.id}"))
            obersten_schliessen(page)
            page.show_dialog(ft.SnackBar(ft.Text("Auf den Paketstand gesetzt")))

        def zuruecksetzen_fragen() -> None:
            page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    on_dismiss=zurueckgesetzt.bei_schliessen,
                    title=ft.Text("Auf Paketstand zurücksetzen?"),
                    content=ft.Text(
                        f"„{uebung.name}“ bekommt wieder den Stand aus dem Paket. Verloren geht "
                        f"deine Änderung an: {', '.join(geaendert)} — und was hier noch nicht "
                        "gespeichert ist. Einträge bleiben."
                    ),
                    actions=[
                        ft.TextButton("Abbrechen", on_click=lambda: obersten_schliessen(page)),
                        ft.FilledButton("Zurücksetzen", on_click=zuruecksetzen),
                    ],
                )
            )

        paket_bereich = [
            ft.Text(f"Weicht vom Paket „{paket.name}“ ab: {', '.join(geaendert)}.", size=13),
            ft.TextButton(
                "Auf Paketstand zurücksetzen", icon=ft.Icons.RESTORE, on_click=zuruecksetzen_fragen
            ),
        ]
    if uebung is not None:
        # „In ein Paket [verschieben] [kopieren]“ (Ben, 12.11.2026, `components/paketwechsel.py`)
        paket_bereich = [
            abschnitt("PAKET"),
            *paketwechsel.paket_bereich(
                page,
                state,
                uebung,
                sichern=lambda: sichern(),
                verlassen=lambda: vergessen(state, route),
            ),
            *paket_bereich,
        ]

    # -- Stellung (Ben, 12.11.2026, P188): welche Trainingsumgebung man hier ändert — und
    # „Zurücksetzen“ nur für sie (Beschreibung, Medien und Timer bleiben)
    # Verlauf · Ansichten (Ben, 12.11.2026, P191): dieselben gespeicherten Kombinationen wie
    # über der Kurve. Sie sind Darstellung, kein Feld der Übung — jede Änderung gilt sofort,
    # „Speichern“ und „Abbrechen“ des Formulars berühren sie nicht.
    verlauf_platz = ft.Container()

    def verlauf_zeichnen() -> None:
        if uebung is None:
            return
        eintraege = [
            e
            for _, e in state.sitzungen.eintraege_zwischen(
                state.profil.id, None, state.heute(), exercise_ids=[uebung.id]
            )
        ]
        dims = dimensionen(eintraege, uebung.result_spec)
        if not dims:
            verlauf_platz.content = None
            return

        def geaendert(neue: Ansichten) -> None:
            state.verlauf_ansichten_setzen(uebung.id, neue)
            verlauf_zeichnen()
            with contextlib.suppress(RuntimeError, AssertionError):
                verlauf_platz.update()

        verlauf_platz.content = ft.Column(
            spacing=18,
            controls=[
                abschnitt("VERLAUF"),
                ansichten_karte(
                    page,
                    state.verlauf_ansichten(uebung.id),
                    dims,
                    geaendert,
                    zaehlen=lambda w: (sum(w.passt(e) for e in eintraege), len(eintraege)),
                ),
            ],
        )

    verlauf_zeichnen()

    stellung_bereich: list[ft.Control] = []
    stellungen = (
        state.pakete.stellungen(uebung.id) if paket is not None and uebung is not None else []
    )
    if uebung is not None and (gilt := stellung.aktive(stellungen)) is not None:
        stellung_bereich = [
            ft.Text(stellung.stellung_text(stellungen), size=12, opacity=0.75, data="stellung")
        ]
        if gilt.geaendert:
            stellung_zurueck = Nachher()

            def stellung_zuruecksetzen() -> None:
                assert uebung is not None
                try:
                    state.pakete.stellung_zuruecksetzen(uebung.id)
                except sqlite3.Error as fehler:
                    obersten_schliessen(page)
                    page.show_dialog(ft.SnackBar(ft.Text(f"Nicht zurückgesetzt: {fehler}")))
                    return
                stellung_zurueck.danach(
                    lambda: page.run_task(page.push_route, f"/uebung/{uebung.id}")
                )
                obersten_schliessen(page)
                page.show_dialog(ft.SnackBar(ft.Text(f"„{gilt.name}“ ist wieder wie im Paket")))

            def stellung_fragen() -> None:
                page.show_dialog(
                    ft.AlertDialog(
                        modal=True,
                        on_dismiss=stellung_zurueck.bei_schliessen,
                        title=ft.Text(f"„{gilt.name}“ zurücksetzen?"),
                        content=ft.Text(
                            "Parameter, Varianten, Ziel und Takt dieser Stellung werden wieder "
                            "wie im Paket. Beschreibung, Medien und Timer bleiben — verloren "
                            "geht auch, was hier noch nicht gespeichert ist. Einträge bleiben."
                        ),
                        actions=[
                            ft.TextButton("Abbrechen", on_click=lambda: obersten_schliessen(page)),
                            ft.FilledButton("Zurücksetzen", on_click=stellung_zuruecksetzen),
                        ],
                    )
                )

            stellung_bereich.append(
                ft.TextButton(
                    f"„{gilt.name}“ zurücksetzen",
                    icon=ft.Icons.RESTORE,
                    data="stellung_zurueck",
                    on_click=stellung_fragen,
                )
            )

    bewegung_karte["karte"].zeichnen()  # jetzt sind Takt und Sensor-Vorlage bereit
    # -- Fünf Reiter (Ben, 12.11.2026, `components/editor_reiter.py`): ein Formular, die
    # Reiter schalten nur um, was sichtbar ist ------------------------------------------
    reiter = editor_reiter(
        state,
        route,
        {
            UEBUNG: [
                ft.Row(
                    spacing=14,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[symbol_kachel, name],
                ),
                abschnitt("BESCHREIBUNG"),
                beschreibung_spalte,
                abschnitt("ORDNEN", hilfe_knopf(page, thema="uebungen")),
                tagwahl.control,
                ft.Row(
                    wrap=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            "Der erste Typ ist die Kategorie; neue unten in der Liste.",
                            size=12,
                            opacity=0.6,
                        ),
                        ft.TextButton(
                            "Typen und Regionen verwalten",
                            icon=ft.Icons.CHEVRON_RIGHT,
                            on_click=gehe_zu("/einstellungen/tags"),
                        ),
                    ],
                ),
                *paket_bereich,
            ],
            PARAMETER: [
                abschnitt("PARAMETER", hilfe_knopf(page, thema="parameter")),
                *stellung_bereich,
                parameter_knoepfe,
                karten_spalte,
                abschnitt("VARIANTEN", hilfe_knopf(page, thema="varianten")),
                varianten_spalte,
                ziel_variante_bereich,
                ft.TextButton(
                    "Variante hinzufügen",
                    icon=ft.Icons.SELL_OUTLINED,
                    on_click=varianten_bearbeiter(None),
                ),
                verlauf_platz,
            ],
            UHR: [
                abschnitt("UHR", hilfe_knopf(page, thema="uhr")),
                uhr_spalte,
                timer_spalte,
                # Direkt unter der Liste, über dem Takt (Ben, 12.11.2026)
                ft.TextButton(
                    "Timer hinzufügen", icon=ft.Icons.MORE_TIME, on_click=timer_hinzufuegen
                ),
                ft.Row(
                    spacing=0,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(content=takt_platz, expand=True),
                        hilfe_knopf(page, thema="takt"),
                    ],
                ),
                bewegung_platz,
            ],
            SENSOR: [
                abschnitt(
                    "BESCHLEUNIGUNGSSENSOR",
                    ft.Row(
                        tight=True,
                        spacing=0,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text("Prototyp", size=11, italic=True, opacity=0.7),
                            hilfe_knopf(page, thema="beschleunigung"),
                        ],
                    ),
                ),
                acc_karte,
                abschnitt("GPS", hilfe_knopf(page, thema="gps")),
                gps_karte.control,
            ],
            MATERIAL: [
                abschnitt("VIDEOS, LINKS UND DATEIEN"),
                medien_spalte,
                medien_menue(),
            ],
        },
    )
    ausgang["stand"] = stand()
    ansicht = ft.View(
        route=route,
        appbar=formular_leiste(
            "Neue Übung"
            if neu
            # Der Name statt „Übung bearbeiten“ — der Titel war abgeschnitten (Ben,
            # 12.11.2026); bei mehreren Stellungen steht die geltende dabei (P188)
            else stellung.mit_stellung((uebung.name if uebung else "") or "Übung", stellungen),
            abbrechen=abbrechen,
            speichern=speichern,
        ),
        # Die Ansicht rollt nicht: Die Reiter stehen fest, darunter rollt die Seite
        padding=0,
        controls=[sicher(reiter.control)],
    )
    return zurueck_speichert(
        page, ansicht, geaendert=lambda: stand() != ausgang["stand"], speichern=sichern
    )


__all__ = [
    "KARTE",
    "SCHON_DABEI",
    "SYMBOL_GROESSE",
    "parameter_name",
    "spec_bauen",
    "uebung_bearbeiten",
]

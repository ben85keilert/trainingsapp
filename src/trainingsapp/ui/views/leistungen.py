"""Leistungen eines Tages — als Blatt von unten (`leistungen_blatt`) und als Seite
`<plan>/leistungen/<übung>` (auch unter `/training/<übung>`, `/leistungen/<übung>`,
`/tag/<datum>/leistungen/<übung>`).

Aus der Übungsausführung: Ein Tipp auf „Heute geleistet“ zeigt **alle** Einträge der
Übung von heute (Ben, 17.10.2026: „es wird nicht alles angezeigt, nur das letzte —
zumindest bei den Notizen“). Je Eintrag eine Karte mit Uhrzeit, Plan, den Werten — in der
Notation von damals (`spec_snapshot`, `SpecForm`) — und der Notiz. Aus der Tagesansicht
(Ben, 18.10.2026, Skizze A4) dazu „Nachtragen“ und „Im Verlauf“.

**Blatt statt Seite** (Ben, 18.10.2026: „Kann man hier einfach ein Schiebefenster von unten
herholen … So wechselt das Bild nicht immer hin und her, man hat mehr Orientierung“): Plan
und Tag öffnen die Leistungen als Blatt über der Ansicht; die Seite bleibt für Routen, die
von außen kommen. Schließen speichert, was sich geändert hat (wie Notizdialoge), was
unlesbar ist, bleibt ungespeichert und wird gemeldet; „Abbrechen“ verwirft. Der Inhalt des
Blatts scrollt, „Abbrechen“ und „Speichern“ stehen fest darunter (`components/blatt.py`).

Alles auf einmal bearbeiten: „Speichern“ legt für jeden geänderten Eintrag eine Korrektur
an (der alte Stand bleibt im Verlauf), Zurück speichert ebenso (`components/zurueck.py`),
„Abbrechen“ verwirft. Der Papierkorb an einer Karte löscht diesen einen Eintrag — nach
einer Rückfrage, wie in der Eintragsansicht.

**Fotos und Videos** (Ben, 19.10.2026; `docs/plan_anhaenge.md`): Unter „Nachtragen · Im
Verlauf“ die Knöpfe „Foto“ „Video“ „Audio“ (seit 22.10.2026) und „Hochladen“ — sie hängen
die Aufnahme an den **jüngsten Eintrag** des Tages; die Büroklammer an jeder Karte hängt
sie gezielt an **diesen** Eintrag. Die Frontbilder stehen als Kachelreihe unter der Karte
(`components/anhang_reihe`), ein Tipp öffnet die Ansicht. Ohne Eintrag: erst eintragen, dann
anhängen.

**Nach dem Fokus** (Ben, 14.12.2026, `docs/plan_uhr_fokus.md` §12: „Mach am besten einfach das
Blatt dort rein, das es jetzt schon gibt, um Einträge nachzubearbeiten in Heute nur etwas
modifiziert“): `lauf_karten` baut dieselben Karten nur für die Einträge **eines Laufs** —
betont, „Dieser Eintrag“, Foto · Video · Audio · Dokument in der Karte; die übrigen Einträge
des Tages bleiben als `uebrige` zum Lesen (`components/nach_fokus.py` zeichnet sie). Das Blatt
selbst baut `views/plan.nach_fokus_zeigen`.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import flet as ft

from trainingsapp.core import varianten as var
from trainingsapp.core.anhaenge import AUDIO, BILD, DOKUMENT, VIDEO, Anhang
from trainingsapp.core.aufnahme_bezug import Bezug, zeit_text
from trainingsapp.core.models import Exercise, Session, SessionEntry
from trainingsapp.ui.components.anhang_reihe import anhang_reihe
from trainingsapp.ui.components.blatt import blatt_spalte
from trainingsapp.ui.components.dialoge import Nachher, schliessen
from trainingsapp.ui.components.formular import formular_leiste
from trainingsapp.ui.components.layout import sicher
from trainingsapp.ui.components.medium_dazu import AUFNAHME, FOTOAUSWAHL
from trainingsapp.ui.components.spec_form import SpecForm
from trainingsapp.ui.components.zurueck import zurueck_speichert
from trainingsapp.ui.state import AppState
from trainingsapp.ui.views.anhang import anhang_route
from trainingsapp.ui.views.anhang_aufnahme import aufnahme_route
from trainingsapp.ui.views.anhang_hochladen import hochladen_route
from trainingsapp.ui.views.workout_eintrag import durchlaeufe_am_tag, eintraege_des_schritts

#: Was „Speichern“ bzw. Zurück speichert
HINWEIS = (
    "Speichern legt für jeden geänderten Eintrag eine Korrektur an — der alte Stand bleibt "
    "im Verlauf. Zurück speichert ebenso."
)
#: Geschätzte Höhen im Blatt (px): Kopf, Knöpfe und Hinweis; je Karte; je Feld darin;
#: je Kachelreihe mit Anhängen; die Knöpfe unten — nur bis zur ersten Messung
BLATT_RAHMEN, BLATT_KARTE, BLATT_FELD, BLATT_REIHE = 320.0, 90.0, 112.0, 80.0
BLATT_FUSS = 60.0
#: Dasselbe im Blatt
HINWEIS_BLATT = (
    "Speichern legt für jeden geänderten Eintrag eine Korrektur an — der alte Stand bleibt "
    "im Verlauf. Schließen speichert ebenso."
)


#: Nach dem Fokus: Kopf der Karte des Laufs, Kennungen (``data``) von Karte und Medien-Zeile
DIESER_EINTRAG = "Dieser Eintrag"
LAUF_KARTE = "leistungen:lauf_karte"
LAUF_MEDIEN = "leistungen:lauf_medien"


@dataclass
class _Karte:
    """Ein Eintrag mit seinem Formular — und dem Stand beim Öffnen."""

    eintrag: SessionEntry
    session: Session
    form: SpecForm
    notiz: ft.TextField
    anfang: tuple[dict[str, Any], str]
    #: In welcher HRV-Aufnahme der Eintrag liegt (`data.bezuege`, Plan C) — ``None``: in keiner
    bezug: Bezug | None = None
    #: Fotos und Videos an diesem Eintrag (`data.anhaenge`), älteste zuerst
    anhaenge: list[Anhang] = field(default_factory=list)

    def stand(self) -> tuple[dict[str, Any], str]:
        return self.form.werte(), (self.notiz.value or "").strip()

    def geaendert(self) -> bool:
        return self.stand() != self.anfang


class _Leistungen:
    """Die Karten aller Einträge einer Übung an einem Tag — für Seite und Blatt gleich."""

    def __init__(
        self,
        page: Any,
        state: AppState,
        uebung: Exercise,
        tag: date,
        nur: Collection[str] | None = None,
    ) -> None:
        self.page, self.state, self.uebung, self.tag = page, state, uebung, tag
        self.heute = state.heute()
        self.karten: list[_Karte] = []
        #: Nach dem Fokus (``nur`` = die Einträge des Laufs): Karten nur für sie, betont und
        #: mit den Aufnahme-Knöpfen in der Karte — die übrigen des Tages stehen in `uebrige`
        self.im_lauf = nur is not None
        self.uebrige: list[SessionEntry] = []
        for eintrag, session in state.sitzungen.eintraege_am_tag(state.profil.id, tag):
            if eintrag.exercise_id != uebung.id:
                continue
            if nur is not None and eintrag.id not in nur:
                self.uebrige.append(eintrag)
                continue
            # Die Kopie des Eintrags, dazu die heutigen Varianten der Übung — so lässt sich
            # auch ein Eintrag von vor der ersten Variante nachträglich setzen (Skizze A6)
            spec = var.zum_bearbeiten(
                eintrag.spec_snapshot, uebung.result_spec, var.von(eintrag.result)
            )
            # Nur, was im Eintrag steht — keine Vorgabe „3x15“ in leeren Feldern, die beim
            # Nachtragen der Zeit still mitgespeichert würde (Ben, 26.10.2026)
            form = SpecForm(spec, dict(eintrag.result), page=page, vorgaben=False)
            notiz = ft.TextField(
                label="Notiz",
                value=eintrag.note,
                multiline=True,
                min_lines=1,
                max_lines=6,
                hint_text="Wie ging es?",
            )
            anfang = (form.werte(), eintrag.note.strip())
            bezug = state.bezuege.zu_eintrag(eintrag) if state.bezuege is not None else None
            self.karten.append(_Karte(eintrag, session, form, notiz, anfang, bezug))
        # Nach der Uhr, der jüngste zuletzt (`karten[-1]` bekommt Anhänge ohne Ziel) —
        # gezeichnet wird umgekehrt (`zeichnen`)
        self.karten.sort(key=lambda k: (k.eintrag.started_at is not None, k.eintrag.started_at))
        # Fotos und Videos — eine Abfrage für alle Karten
        je_eintrag = state.anhaenge.je_eintraegen(
            [*(k.eintrag.id for k in self.karten), *(e.id for e in self.uebrige)]
        )
        for k in self.karten:
            k.anhaenge = je_eintrag.get(k.eintrag.id, [])
        #: Wie viele Anhänge an jedem der übrigen Einträge hängen (die Büroklammer der Zeile)
        self.uebrige_anhaenge = {e.id: len(je_eintrag.get(e.id, [])) for e in self.uebrige}
        #: Route der Ansicht darunter — Aufnahme und Ansicht legen sich darüber
        self.basis: str = str(getattr(page, "route", "/") or "/")
        # Was ein Timer eintrug (Übungs-Timer, Plan-Ablauf) — aus der Zeitleiste
        self.vom_timer = (
            state.einheiten.eintraege_vom_timer([k.eintrag.id for k in self.karten])
            if state.einheiten is not None and self.karten
            else set()
        )
        # Herkunft (Ben, 10.11.2026, `docs/plan_workout_eintrag.md`): Entstand der Eintrag in
        # einem Workout, steht das statt „vom Timer“ da — die Werte bleiben bei der Übung
        self.im_workout: dict[str, str] = {}
        if self.karten:
            for lauf in durchlaeufe_am_tag(state, tag):
                for z in lauf.zeilen:
                    wo = f"im Workout {lauf.name} · Schritt {z.stelle}" + (
                        f", {z.mal}. Mal" if z.mal > 1 else ""
                    )
                    for e in eintraege_des_schritts(state, z):
                        self.im_workout[e.id] = wo
        self.liste = ft.Column(spacing=12)
        self.kopf = ft.Text(_kopftext(len(self.karten), tag, self.heute), size=13, opacity=0.75)
        #: nach dem Löschen (das Blatt zeichnet sich dann selbst neu)
        self.gezeichnet: Callable[[], None] = lambda: None
        #: „Ansehen“ an einer Aufnahme: speichert Geändertes und wechselt die Route
        self.weiter: Callable[[str], Callable[[], Any]] = lambda _ziel: lambda: None
        self.zeichnen()

    @property
    def titel(self) -> str:
        if self.tag == self.heute:
            return f"Heute: {self.uebung.name}"
        return f"{self.tag:%d.%m.}: {self.uebung.name}"

    def plan_name(self, session: Session) -> str:
        if session.plan_id is None:
            return "ohne Plan"
        plan = self.state.plaene.laden(session.plan_id)
        return f"Plan „{plan.name}“" if plan is not None else "Plan"

    def karte_bauen(self, nummer: int, k: _Karte) -> ft.Control:
        zeit = f"{k.eintrag.started_at.astimezone():%H:%M} Uhr" if k.eintrag.started_at else ""
        if k.eintrag.id in self.vom_timer and k.eintrag.started_at and k.eintrag.ended_at:
            # Vom Timer (Ben, 17.10.2026): Anfang und Ende des Laufs
            von, bis = k.eintrag.started_at.astimezone(), k.eintrag.ended_at.astimezone()
            zeit = f"{von:%H:%M}–{bis:%H:%M} Uhr · vom Timer"
        if (wo := self.im_workout.get(k.eintrag.id)) is not None:
            zeit = zeit.replace(" · vom Timer", "") + f" · {wo}"
        felder: ft.Control = (
            k.form.control
            if k.form.spec.fields
            else ft.Text("Abgehakt — ohne Werte", size=13, opacity=0.7)
        )
        kopftext = " · ".join(
            t
            for t in (
                zeit,
                # im Workout: der Plan steht schon in der Herkunft
                "" if k.eintrag.id in self.im_workout else self.plan_name(k.session),
            )
            if t
        )
        if self.im_lauf:
            # Uhrzeit und Plan stehen im Kopf des Blatts — mehrere Einträge eines Laufs
            # (je Ausführung einer) unterscheidet ihre Uhrzeit
            kopftext = DIESER_EINTRAG if len(self.karten) == 1 else f"{DIESER_EINTRAG} · {zeit}"
        return ft.Container(
            padding=ft.Padding.only(left=14, right=6, top=8, bottom=8 if self.im_lauf else 14),
            border_radius=14,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if self.im_lauf else None,
            data=(LAUF_KARTE, k.eintrag.id) if self.im_lauf else None,
            content=ft.Column(
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Container(
                                width=28,
                                height=28,
                                border_radius=14,
                                alignment=ft.Alignment.CENTER,
                                bgcolor=ft.Colors.PRIMARY_CONTAINER,
                                content=ft.Text(str(nummer), size=13, weight=ft.FontWeight.W_600),
                            ),
                            ft.Text(kopftext, size=13, opacity=0.75, expand=True),
                            # nach dem Fokus stehen die Aufnahme-Knöpfe unten in der Karte
                            *([] if self.im_lauf else [self.anhang_knopf(k.eintrag.id)]),
                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                tooltip="Diesen Eintrag löschen",
                                on_click=self.loeschen_fragen(k),
                            ),
                        ],
                    ),
                    ft.Container(padding=ft.Padding.only(right=8), content=felder),
                    ft.Container(padding=ft.Padding.only(right=8), content=k.notiz),
                    *([self.aufnahme_zeile(k.bezug)] if k.bezug is not None else []),
                    *([reihe] if (reihe := self.anhang_zeile(k)) is not None else []),
                    *([self.medien_zeile(k)] if self.im_lauf else []),
                ],
            ),
        )

    # -- Fotos und Videos (Ben, 19.10.2026) ----------------------------------------------------

    def medien_zeile(self, k: _Karte) -> ft.Control:
        """Nach dem Fokus: Foto · Video · Audio · Dokument (und „Hochladen“) als Zeile **in**
        der Karte — an diesen Eintrag (Skizze Q1). Das Ziel entsteht erst beim Tipp: Ist die
        Karte inzwischen gespeichert, ist ihr Eintrag eine Korrektur mit neuer ID."""

        def zu(art: str) -> Callable[[], Any]:
            return lambda: self.weiter(self.aufnahme_ziel(art, k.eintrag.id) or self.basis)()

        def hochladen() -> None:
            self.weiter(self.hochladen_ziel(k.eintrag.id) or self.basis)()

        stil = ft.ButtonStyle(
            padding=ft.Padding.symmetric(horizontal=6),
            text_style=ft.TextStyle(size=12),
            color=ft.Colors.ON_SURFACE,
        )
        knoepfe: list[ft.Control] = [
            ft.TextButton(AUFNAHME[art][0], icon=AUFNAHME[art][2], on_click=zu(art), style=stil)
            for art in (BILD, VIDEO, AUDIO, DOKUMENT)
        ]
        if self.state.hochladen is not None:
            knoepfe.append(
                ft.TextButton(FOTOAUSWAHL[0], icon=FOTOAUSWAHL[2], on_click=hochladen, style=stil)
            )
        return ft.Row(
            wrap=True, spacing=0, run_spacing=0, controls=knoepfe, data=(LAUF_MEDIEN, k.eintrag.id)
        )

    def aufnahme_ziel(self, art: str, eintrag_id: str | None = None) -> str | None:
        """Route der Aufnahmeseite — ohne Angabe für den jüngsten Eintrag des Tages;
        ``None`` ohne Eintrag (erst eintragen, dann anhängen)."""
        if eintrag_id is None:
            if not self.karten:
                return None
            eintrag_id = self.karten[-1].eintrag.id
        return aufnahme_route(self.basis, eintrag_id, art)

    def hochladen_ziel(self, eintrag_id: str | None = None) -> str | None:
        """Route von „Hochladen“ (P74) — nur in der App mit der Erweiterung; sonst wie
        `aufnahme_ziel` ``None`` ohne Eintrag."""
        if self.state.hochladen is None:
            return None
        if eintrag_id is None:
            if not self.karten:
                return None
            eintrag_id = self.karten[-1].eintrag.id
        return hochladen_route(self.basis, eintrag_id)

    def _weiter_zu(self, ziel: str) -> Callable[[], Any]:
        """Ein Handler, der `weiter` erst beim Tipp fragt — Ansicht und Blatt setzen es nach
        dem ersten Zeichnen (`weiter` speichert Geändertes und wechselt dann die Route)."""
        return lambda: self.weiter(ziel)()

    def anhang_knopf(self, eintrag_id: str) -> ft.Control:
        """Die Büroklammer an der Karte: Foto, Video oder Audio gezielt an **diesen** Eintrag."""
        # dieselben Namen und Symbole wie überall (`components/medium_dazu.AUFNAHME`)
        eintraege = [
            ft.PopupMenuItem(
                content=ft.Text(AUFNAHME[art][1]),
                icon=AUFNAHME[art][2],
                on_click=self._weiter_zu(self.aufnahme_ziel(art, eintrag_id) or self.basis),
            )
            for art in (BILD, VIDEO, AUDIO, DOKUMENT)
        ]
        if (hoch := self.hochladen_ziel(eintrag_id)) is not None:
            eintraege.append(
                ft.PopupMenuItem(
                    content=ft.Text(FOTOAUSWAHL[1]),
                    icon=FOTOAUSWAHL[2],
                    on_click=self._weiter_zu(hoch),
                )
            )
        return ft.PopupMenuButton(
            icon=ft.Icons.ATTACH_FILE,
            tooltip="Foto, Video, Audio oder Dokument an diesen Eintrag",
            items=eintraege,
        )

    def anhang_zeile(self, k: _Karte) -> ft.Control | None:
        """Die Frontbilder unter der Karte — ein Tipp öffnet die Ansicht (kein Video läuft hier)."""
        reihe = anhang_reihe(
            k.anhaenge,
            self.state.anhaenge.bild,
            lambda a: self._weiter_zu(anhang_route(self.basis, a.id)),
        )
        if reihe is None:
            return None
        return ft.Container(padding=ft.Padding.only(right=8), content=reihe)

    def aufnahme_zeile(self, b: Bezug) -> ft.Control:
        """„♥ Aufnahme 10:02–10:40 · 4 Marken · Ansehen“ (Skizze D2) — „Ansehen“ öffnet die
        Aufnahme, gezoomt auf den Eintrag (`AppState.messung_zoom`)."""
        marken = (
            "zeitlich zugeordnet"
            if b.zeitlich
            else f"{b.marken} Marke{'' if b.marken == 1 else 'n'}"
        )

        def ansehen() -> None:
            self.state.messung_zoom = (b.aufnahme.id, *b.fenster())
            self.weiter(f"/messung/{b.aufnahme.id}")()

        return ft.Container(
            padding=ft.Padding.only(left=10, right=4, top=4, bottom=4),
            margin=ft.Margin.only(right=8),
            border_radius=10,
            bgcolor=ft.Colors.SURFACE,
            content=ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.FAVORITE if not b.zeitlich else ft.Icons.FAVORITE_BORDER,
                        size=16,
                        color=ft.Colors.ERROR if not b.zeitlich else ft.Colors.OUTLINE,
                    ),
                    ft.Text(f"Aufnahme {zeit_text(b.aufnahme)} · {marken}", size=13, expand=True),
                    ft.TextButton("Ansehen", icon=ft.Icons.CHEVRON_RIGHT, on_click=ansehen),
                ],
            ),
        )

    def zeichnen(self) -> None:
        # Nach dem Fokus zählt die Nummer die Einträge davor mit (der dritte des Tages ist „3“)
        # — und ohne Eintrag steht dort nichts: Das Blatt sagt es in seinem Kopf
        erste = len(self.uebrige) + 1 if self.im_lauf else 1
        leer: list[ft.Control] = (
            [] if self.im_lauf else [ft.Text(_kopftext(0, self.tag, self.heute), opacity=0.7)]
        )
        # Neu ist oben, wie „Heute geleistet“ im Plan und in der Übung (Ben, 14.12.2026: „Die
        # Leistungen in der Übung und der Edit der Einträge … sind unterschiedlich sortiert …
        # Neu ist oben“) — die Nummer bleibt die Stelle am Tag, oben steht die höchste
        nummeriert = list(enumerate(self.karten, start=erste))
        self.liste.controls = [self.karte_bauen(i, k) for i, k in reversed(nummeriert)] or leer
        self.kopf.value = _kopftext(len(self.karten), self.tag, self.heute)
        for c in (self.liste, self.kopf):
            with contextlib.suppress(Exception):  # vor dem ersten Anzeigen
                c.update()

    def loeschen_fragen(self, k: _Karte) -> Callable[[], None]:
        nachher = Nachher()
        page = self.page

        def nach_dem_loeschen() -> None:
            self.zeichnen()
            self.gezeichnet()

        def loeschen() -> None:
            self.state.sitzungen.eintrag_loeschen(k.eintrag.id)
            self.karten.remove(k)
            nachher.danach(nach_dem_loeschen)
            nachher.danach(lambda: page.show_dialog(ft.SnackBar(ft.Text("Eintrag gelöscht"))))
            schliessen(dialog)

        dialog: ft.AlertDialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Eintrag löschen?"),
            content=ft.Text(
                "Er verschwindet aus Tag, Kalender und Verlauf. Änderungen an diesem "
                "Eintrag gehen dabei verloren."
            ),
            actions=[
                ft.TextButton("Abbrechen", on_click=lambda: schliessen(dialog)),
                ft.FilledButton("Löschen", on_click=loeschen),
            ],
            on_dismiss=nachher.bei_schliessen,
        )
        return lambda: page.show_dialog(dialog)

    def geaendert(self) -> bool:
        return any(k.geaendert() for k in self.karten)

    def hoehe(self) -> float:
        """Wie hoch der Inhalt des Blatts etwa wird — bis er gemessen ist
        (`components.blatt.blatt_spalte`)."""
        return BLATT_RAHMEN + sum(
            BLATT_KARTE + BLATT_FELD * len(k.form.spec.fields) + (BLATT_REIHE if k.anhaenge else 0)
            for k in self.karten
        )

    def _korrigieren(self, k: _Karte) -> None:
        werte, notiz = k.stand()
        # Was die Maske nicht kennt (ältere Felder), bleibt am Eintrag
        felder = {f.key for f in k.form.spec.fields}
        rest = {key: wert for key, wert in k.eintrag.result.items() if key not in felder}
        # Die Karte gehört danach zur Korrektur — ein zweites Speichern korrigiert sie weiter.
        # Trägt die Maske die Varianten der Übung, bekommt die Kopie sie mit.
        spec = k.form.spec if var.feld(k.form.spec) is not None else None
        k.eintrag = self.state.sitzungen.eintrag_korrigieren(
            k.eintrag.id, {**rest, **werte}, notiz, spec=spec
        )
        k.anfang = k.stand()

    def sichern(self) -> str | None:
        """Jeden geänderten Eintrag korrigieren — ``None`` = gespeichert, sonst warum nicht
        (dann ist nichts gespeichert, die Felder sind markiert)."""
        geaendert = [k for k in self.karten if k.geaendert()]
        probleme = [p for k in geaendert for p in k.form.pruefen()]
        if probleme:
            with contextlib.suppress(Exception):
                self.page.update()
            return "Unlesbar: " + ", ".join(dict.fromkeys(probleme)) + "."
        for k in geaendert:
            self._korrigieren(k)
        return None

    def vor_dem_weiter(self) -> str | None:
        """Erst Geändertes speichern, dann weiter — sonst ginge es verloren.
        Liefert den Grund, wenn das Speichern scheitert (dann nicht weiter)."""
        if not self.geaendert():
            return None
        return self.sichern()

    def sichern_was_geht(self) -> str | None:
        """Beim Schließen des Blatts: jeden lesbaren geänderten Eintrag korrigieren — was
        unlesbar ist, bleibt, wie es war (lieber nichts als ein falscher Wert). ``None`` =
        alles gespeichert, sonst was nicht."""
        probleme: list[str] = []
        for k in self.karten:
            if not k.geaendert():
                continue
            if fehler := k.form.pruefen():
                probleme += fehler
                continue
            self._korrigieren(k)
        return ", ".join(dict.fromkeys(probleme)) if probleme else None


def lauf_karten(
    page: Any, state: AppState, uebung: Exercise, eintraege: Collection[str], tag: date
) -> _Leistungen:
    """Die Karten für das Blatt **nach dem Fokus**: nur die Einträge des Laufs (``eintraege``,
    ihre IDs) zum Bearbeiten — dieselbe Karte wie im Blatt „Heute“, betont, mit den
    Aufnahme-Knöpfen darin; alle anderen Einträge der Übung an ``tag`` in `uebrige`."""
    return _Leistungen(page, state, uebung, tag, nur=set(eintraege))


def _nachtragen_zeile(
    uebung: Exercise,
    nachtragen: str | None,
    weiter_nach: Callable[[str], Any],
    leistungen: _Leistungen | None = None,
) -> list[ft.Control]:
    """„Nachtragen“ und „Im Verlauf ansehen“ — nur, wenn die Tagesansicht eine
    Nachtragen-Route mitgibt (Skizze A4). Ansicht und Blatt teilen sich die Zeile (N28).
    Darunter „Foto“ „Video“ „Audio“ (seit 22.10.2026) und „Hochladen“ an den jüngsten Eintrag
    des Tages (Ben, 19.10.2026) — bis zu drei Knöpfe in einer Zeile, vier am Handy zu zweit
    in zwei Zeilen (sonst bricht „Hochladen“ um), auf breitem Bildschirm in einer."""
    zeilen: list[ft.Control] = []
    if nachtragen is not None:
        zeilen.append(
            ft.Row(
                wrap=True,
                spacing=8,
                controls=[
                    ft.OutlinedButton(
                        "Nachtragen", icon=ft.Icons.ADD, on_click=weiter_nach(nachtragen)
                    ),
                    ft.TextButton(
                        "Im Verlauf ansehen",
                        icon=ft.Icons.SHOW_CHART,
                        on_click=weiter_nach(f"/verlauf/{uebung.id}"),
                    ),
                ],
            )
        )
    if leistungen is not None:
        foto, video = leistungen.aufnahme_ziel(BILD), leistungen.aufnahme_ziel(VIDEO)
        ton = leistungen.aufnahme_ziel(AUDIO)
        dokument = leistungen.aufnahme_ziel(DOKUMENT)
        if foto is None or video is None or ton is None or dokument is None:
            zeilen.append(
                ft.Text(
                    "Foto, Video, Audio oder Dokument: erst eintragen, dann anhängen.",
                    size=12,
                    opacity=0.6,
                )
            )
        else:
            # Hochladen aus der Fotoauswahl (P74, Skizze I1) — nur mit Erweiterung
            hoch = leistungen.hochladen_ziel()
            knoepfe = [
                (AUFNAHME[art][0], AUFNAHME[art][2], ziel)
                for art, ziel in ((BILD, foto), (VIDEO, video), (AUDIO, ton), (DOKUMENT, dokument))
            ]
            if hoch is not None:
                knoepfe.append((FOTOAUSWAHL[0], FOTOAUSWAHL[2], hoch))
            breit = max(12 // len(knoepfe), 2)
            zeilen.append(
                ft.ResponsiveRow(
                    spacing=8,
                    run_spacing=8,
                    controls=[
                        ft.OutlinedButton(
                            text,
                            icon=symbol,
                            on_click=weiter_nach(ziel),
                            col={"xs": 6 if len(knoepfe) > 3 else breit, "sm": breit},
                            style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8)),
                        )
                        for text, symbol, ziel in knoepfe
                    ],
                )
            )
    return zeilen


def leistungen_view(
    page: Any,
    state: AppState,
    route: str,
    uebung: Exercise,
    tag: date | None = None,
    nachtragen: str | None = None,
) -> ft.View:
    """Alle Einträge von ``uebung`` an ``tag`` (ohne: heute) — ansehen, korrigieren, löschen.

    ``route`` ist die eigene Route; die Ansicht darunter (Plan, Einzeltraining oder Tag)
    ist alles davor (`…/leistungen/<übung>`). ``nachtragen``: Route der Nachtragen-Seite
    dieser Übung (aus der Tagesansicht) — dann stehen „Nachtragen“ und „Im Verlauf“ da.
    """
    basis = route.rsplit("/leistungen", 1)[0] or "/"
    leistungen = _Leistungen(page, state, uebung, tag or state.heute())

    async def speichern() -> None:
        if leistungen.sichern() is not None:
            return
        page.show_dialog(ft.SnackBar(ft.Text("Korrigiert")))
        await page.push_route(basis)

    async def abbrechen() -> None:
        await page.push_route(basis)

    def weiter_nach(ziel: str) -> Callable[[], Any]:
        """Erst Geändertes speichern, dann weiter — sonst ginge es verloren."""

        async def handler() -> None:
            if leistungen.vor_dem_weiter() is not None:
                return
            await page.push_route(ziel)

        return handler

    leistungen.weiter = lambda ziel: lambda: page.run_task(weiter_nach(ziel))
    leistungen.basis = route  # Aufnahme und Ansicht legen sich über diese Seite
    mehr = _nachtragen_zeile(uebung, nachtragen, weiter_nach, leistungen)
    ansicht = ft.View(
        route=route,
        appbar=formular_leiste(
            leistungen.titel,
            abbrechen=abbrechen,
            speichern=speichern,
            # Das i führt zur Übungsseite, wie überall (Ben, 22.10.2026, P79) — speichert vorher
            vorher=[
                ft.IconButton(
                    ft.Icons.INFO_OUTLINE,
                    tooltip="Übung ansehen",
                    on_click=weiter_nach(f"/uebung/{uebung.id}"),
                )
            ],
        ),
        scroll=ft.ScrollMode.AUTO,
        padding=16,
        controls=[
            sicher(
                ft.Column(
                    spacing=16,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        leistungen.kopf,
                        leistungen.liste,
                        *mehr,
                        ft.Text(HINWEIS, size=12, opacity=0.6),
                    ],
                ),
                expand=False,
            )
        ],
    )
    return zurueck_speichert(
        page,
        ansicht,
        geaendert=leistungen.geaendert,
        speichern=leistungen.sichern,
        meldung="Korrigiert",
    )


def leistungen_blatt(
    page: Any,
    state: AppState,
    uebung: Exercise,
    tag: date | None = None,
    *,
    nachtragen: str | None = None,
    danach: Callable[[], Any] | None = None,
) -> ft.BottomSheet:
    """Dasselbe als Blatt von unten — die Ansicht darunter bleibt stehen (Ben, 18.10.2026).

    ``nachtragen``: Route der Nachtragen-Seite (aus der Tagesansicht) — dann stehen
    „Nachtragen“ und „Im Verlauf“ da. ``danach`` läuft, wenn das Blatt zu ist (die Ansicht
    darunter frischt sich auf). Schließen speichert, „Abbrechen“ verwirft.
    """
    leistungen = _Leistungen(page, state, uebung, tag or state.heute())
    nachher = Nachher()
    #: „Abbrechen“ oder schon gespeichert — das Schließen speichert dann nicht noch einmal
    erledigt: list[bool] = []

    def melden(text: str) -> None:
        nachher.danach(lambda: page.show_dialog(ft.SnackBar(ft.Text(text))))

    async def geschlossen(e: object = None) -> None:
        # Daneben getippt, nach unten gewischt, Zurück: Geändertes gilt als gespeichert
        # (Ben, 16.10.2026, Autosave) — was unlesbar ist, bleibt, wie es war
        if not erledigt and leistungen.geaendert():
            nicht = leistungen.sichern_was_geht()
            melden(f"Nicht gespeichert, unlesbar: {nicht}." if nicht else "Korrigiert")
        if danach is not None:
            nachher.danach(danach)
        await nachher.bei_schliessen(e)

    def fehler_zeigen(grund: str) -> None:
        with contextlib.suppress(Exception):  # schon zu
            fehler.value = grund
            fehler.visible = True
            fehler.update()

    def speichern() -> None:
        if (grund := leistungen.sichern()) is not None:
            fehler_zeigen(grund)
            return
        erledigt.append(True)
        melden("Korrigiert")
        schliessen(blatt)

    def abbrechen() -> None:
        erledigt.append(True)
        schliessen(blatt)

    def weiter_nach(ziel: str) -> Callable[[], None]:
        """Erst Geändertes speichern, dann weiter, wenn das Blatt zu ist."""

        def handler() -> None:
            if (grund := leistungen.vor_dem_weiter()) is not None:
                fehler_zeigen(grund)
                return
            erledigt.append(True)
            nachher.danach(lambda: page.push_route(ziel))
            schliessen(blatt)

        return handler

    def neu_gezeichnet() -> None:
        with contextlib.suppress(Exception):  # schon zu
            blatt.update()

    leistungen.gezeichnet = neu_gezeichnet
    leistungen.weiter = weiter_nach
    fehler = ft.Text("", size=12, color=ft.Colors.ERROR, visible=False)
    mehr = _nachtragen_zeile(uebung, nachtragen, weiter_nach, leistungen)
    blatt = ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        draggable=True,
        on_dismiss=geschlossen,
        # Der Inhalt scrollt immer und ist so hoch, wie er gemessen wird; „Abbrechen“ und
        # „Speichern“ stehen fest darunter, über der Navigationsleiste (Ben, 19. und
        # 22.10.2026: „wenn das Eingabefenster zu groß ist … hinter die Androidleiste“) —
        # ein kurzes Blatt bleibt kurz (Ben: „man hat mehr Orientierung“)
        content=blatt_spalte(
            [
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text(leistungen.titel, size=20, weight=ft.FontWeight.W_600, expand=True),
                        # Das i führt zur Übungsseite, wie überall (P79) — speichert vorher
                        ft.IconButton(
                            ft.Icons.INFO_OUTLINE,
                            tooltip="Übung ansehen",
                            on_click=weiter_nach(f"/uebung/{uebung.id}"),
                        ),
                    ],
                ),
                leistungen.kopf,
                leistungen.liste,
                *mehr,
                ft.Text(HINWEIS_BLATT, size=12, opacity=0.6),
            ],
            [
                fehler,
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.TextButton("Abbrechen", on_click=abbrechen),
                        ft.FilledButton("Speichern", icon=ft.Icons.CHECK, on_click=speichern),
                    ],
                ),
            ],
            geschaetzt=leistungen.hoehe() - BLATT_FUSS,
        ),
    )
    return blatt


def _kopftext(anzahl: int, tag: date, heute: date) -> str:
    """„3 Einträge von heute — alle auf einmal bearbeiten.“

    >>> h = date(2026, 10, 18)
    >>> _kopftext(1, h, h), _kopftext(0, h, h)
    ('1 Eintrag von heute — Werte und Notiz bearbeiten, löschen.', 'Heute noch kein Eintrag.')
    >>> _kopftext(2, date(2026, 10, 16), h)
    '2 Einträge vom 16.10. — alle auf einmal bearbeiten, einzeln löschen.'
    """
    wann = "von heute" if tag == heute else f"vom {tag:%d.%m.}"
    if anzahl == 0:
        return "Heute noch kein Eintrag." if tag == heute else f"Am {tag:%d.%m.} kein Eintrag."
    if anzahl == 1:
        return f"1 Eintrag {wann} — Werte und Notiz bearbeiten, löschen."
    return f"{anzahl} Einträge {wann} — alle auf einmal bearbeiten, einzeln löschen."


__all__ = [
    "DIESER_EINTRAG",
    "LAUF_KARTE",
    "LAUF_MEDIEN",
    "lauf_karten",
    "leistungen_blatt",
    "leistungen_view",
]

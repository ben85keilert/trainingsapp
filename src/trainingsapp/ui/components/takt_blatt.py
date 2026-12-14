"""Das Takt-Blatt (`docs/plan_taktgeber.md` §5): Vorlagen als Chips, die Phasen des gewählten
Takts als Zeilen (Name, Sekunden, Art, Klang, ✕), „+ Phase“, der Tempo-Regler (0,5×–2× mit Rate
und Rundendauer), die Vorschau (die Animation läuft im Blatt) und die Knöpfe „Für jetzt“ /
„In die Übung“ / „In die Bibliothek“ — je nachdem, von wo es geöffnet wurde.

Von unten (`components/blatt.blatt_spalte`): der Inhalt scrollt, die Knöpfe stehen fest über
der Navigationsleiste. Die Zeilen werden beim Ändern der Phasenliste neu gebaut (nicht je
Tick); die Vorschau tickt in einer eigenen Aufgabe, solange das Blatt offen ist, und setzt nur
Werte (`TaktAnzeige.nachziehen`). Keine Rechenlogik: Lage, Rate, Tempo kommen aus `core.takt`.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

import flet as ft

from trainingsapp.core.klang import KLAENGE
from trainingsapp.core.takt import (
    ANIMATIONEN,
    ARTEN,
    AUS,
    KLANG_VORGABE,
    MAX_PHASEN,
    TEMPO_MAX,
    TEMPO_MIN,
    VORLAGEN,
    Phase,
    Takt,
    TaktLauf,
    dauer_lesen,
    dauer_text,
    faktor_von,
    geschwindigkeit,
    in_bibliothek,
    rate_text,
    tempo_lesen,
    tempo_text,
)
from trainingsapp.core.timer import TimerProfil
from trainingsapp.core.timer import dauer_text as zeit_text
from trainingsapp.ui.components.bewegungsbild import (
    Bildfolge,
    Folge,
    bilder_der_datei,
    erste_bildfolge,
)
from trainingsapp.ui.components.blatt import blatt_spalte
from trainingsapp.ui.components.dialoge import Nachher, schliessen
from trainingsapp.ui.components.layout import ohne_auto_update
from trainingsapp.ui.components.takt_anzeige import TaktAnzeige
from trainingsapp.ui.timer_takt import takt_anbringen

#: Symbol des Taktgebers — Material kennt kein Metronom; der Ausschlag steht für den Takt
SYMBOL = ft.Icons.GRAPHIC_EQ
#: So oft zieht die Vorschau nach (s)
VORSCHAU_S = 0.2
#: Höhe der Figur neben der Takt-Anzeige in der Vorschau
FIGUR = 120


@dataclass
class _Zeile:
    """Eine Phase im Blatt."""

    name: ft.TextField
    dauer: ft.TextField
    art: ft.Dropdown
    klang: ft.Dropdown


def takt_blatt(
    page: Any,
    state: Any,
    *,
    takt: Takt | None,
    titel: str = "Takt",
    fuer_jetzt: Callable[[Takt | None], Any] | None = None,
    in_die_uebung: Callable[[Takt | None], Any] | None = None,
    in_den_abschnitt: Callable[[Takt | None], Any] | None = None,
    in_den_plan: Callable[[Takt | None], Any] | None = None,
    in_die_bibliothek: Callable[[Takt | None], Any] | None = None,
    starten: Callable[[Takt], Any] | None = None,
    zuruecksetzen: Callable[[], Any] | None = None,
    uebung_name: str = "",
    plan_ort: str = "In diesem Plan",
    bewegung: Folge | None = None,
) -> ft.BottomSheet:
    """Das Blatt. ``takt`` ist der Ausgangspunkt (``None`` = die erste Vorlage); jeder Knopf
    bekommt den gebauten Takt — oder ``None`` für „kein Takt“ (✕ „Kein Takt“). ``fuer_jetzt``:
    nur für diese Sitzung (P139); ``in_die_uebung`` / ``in_den_abschnitt`` / ``in_den_plan``
    („Im Plan einstellen“, A6: nur in dieser Planübung): speichern dort; ``starten``: „Takt
    starten“ — eine Uhr mit diesem Takt für jetzt; ``zuruecksetzen``: „Wie eingestellt“ — die
    Wahl für jetzt fällt weg, Abschnitt und Übung gelten wieder.

    **Ein Blatt für alle Orte** (K5, Ben 8.11.2026, `docs/plan_uhren.md` §4.8): Oben steht die
    **Geltung** — Für jetzt · Abschnitt · In diesem Plan · Übung (· Vorlage) —, vorbelegt nach dem
    Ort, der das Blatt öffnete; unten ein einziges „Übernehmen“. ``in_die_bibliothek``: ein
    Eintrag der Takt-Bibliothek (Timer → Vorlagen → Takte), ``None`` = löschen.
    ``plan_ort``: wie der Ort von ``in_den_plan`` heißt — der Test eines Kurses sagt „In
    diesem Test“ (Web-Foto 16.11.2026: dort stand „Gilt: In diesem Plan“). ``bewegung``: die
    Bildfolge der Übung — sie läuft in der Vorschau neben der Takt-Anzeige mit (P236, Ben
    30.11.2026: „Takt und kleine Bildanimation sind doch irgendwie an die Uhr gekoppelt“)."""
    nachher = Nachher()
    blatt: ft.BottomSheet
    zeilen: list[_Zeile] = []
    stand: dict[str, Any] = {
        "name": takt.name if takt is not None else "",
        "tempo": takt.tempo if takt is not None else 1.0,
        "runden": takt.runden if takt is not None else None,
        "animation": takt.animation if takt is not None else "",
        "zaehlt": takt.zaehlt if takt is not None else False,
        "vorlage": "",
        "laeuft": True,
    }
    eigene = state.takt_bibliothek() if hasattr(state, "takt_bibliothek") else []
    name_feld = ft.TextField(label="Name", dense=True, value=stand["name"], hint_text="z. B. 4-7-8")
    phasen_spalte = ft.Column(spacing=6, tight=True)
    tempo_text_ctl = ft.Text(size=13, weight=ft.FontWeight.W_600)
    rate_text_ctl = ft.Text(size=12, opacity=0.75)
    fehler_text = ft.Text(size=12, color=ft.Colors.ERROR, visible=False)
    anzeige = TaktAnzeige(groesse=150)
    figur = (
        Bildfolge(
            bewegung.pfad,
            bilder_der_datei(bewegung.pfad),
            hoehe=FIGUR,
            lauf=bewegung.lauf,
            wende=bewegung.wende,
        )
        if bewegung is not None
        else None
    )

    def phasen_lesen() -> list[Phase] | None:
        """Die Phasen aus den Zeilen — ``None`` (Felder markiert), wenn eine Dauer unlesbar ist."""
        phasen: list[Phase] = []
        fehler = False
        for z in zeilen:
            dauer = dauer_lesen(z.dauer.value or "")
            z.dauer.error = None if dauer is not None else "0,1–600"
            fehler = fehler or dauer is None
            if dauer is not None:
                art = str(z.art.value or "frei")
                klang = str(z.klang.value or "")
                phasen.append(
                    Phase(
                        (z.name.value or "").strip(),
                        dauer,
                        art if art in ARTEN else "frei",
                        klang if klang in KLAENGE else "",
                    )
                )
        return None if fehler or not phasen else phasen

    def bauen() -> Takt | None:
        phasen = phasen_lesen()
        if phasen is None:
            return None
        return Takt(
            tuple(phasen),
            name=(name_feld.value or "").strip(),
            tempo=tempo_lesen(stand["tempo"]),
            runden=stand["runden"],
            animation=stand["animation"],
            zaehlt=bool(stand["zaehlt"]),
        )

    def auffrischen(*ctl: ft.Control) -> None:
        for c in ctl:
            with contextlib.suppress(Exception):  # noch nicht auf der Seite
                c.update()

    def tempo_zeigen() -> None:
        t = bauen()
        tempo_text_ctl.value = f"Tempo {tempo_text(stand['tempo'])}"
        if t is None:
            rate_text_ctl.value = ""
        else:
            rate_text_ctl.value = (
                f"{rate_text(t.rate_pro_min)} · Runde {dauer_text(t.rundendauer_s)} s"
                + (f" · {len(t.phasen)} Phasen" if len(t.phasen) != 1 else " · 1 Phase")
            )

    def geaendert(_e: object = None) -> None:
        """Ein Feld geändert: Rate neu, Vorschau neu — die Zeilen bleiben."""
        stand["vorlage"] = ""
        tempo_zeigen()
        vorschau_neu()
        auffrischen(tempo_text_ctl, rate_text_ctl, vorlagen)

    def art_gewaehlt(z: _Zeile) -> Callable[[Any], None]:
        def handler(_e: object = None) -> None:
            # Der Klang folgt der Art, solange keiner gewählt ist — die Vorgabe steht im Menü
            z.klang.options = _klang_optionen(str(z.art.value or "frei"))
            auffrischen(z.klang)
            geaendert()

        return handler

    def zeile(p: Phase) -> _Zeile:
        art = ft.Dropdown(
            value=p.art,
            options=[ft.DropdownOption(key=k, text=v) for k, v in ARTEN.items()],
            dense=True,
            expand=True,
            border=ft.OutlineInputBorder(border_radius=8),
            text_size=13,
        )
        klang = ft.Dropdown(
            value=p.klang or "",
            options=_klang_optionen(p.art),
            dense=True,
            expand=True,
            border=ft.OutlineInputBorder(border_radius=8),
            text_size=13,
        )
        z = _Zeile(
            ft.TextField(
                label="Phase",
                value=p.name,
                dense=True,
                expand=True,
                hint_text=ARTEN[p.art].lower(),
                on_change=geaendert,
            ),
            ft.TextField(
                label="s",
                value=dauer_text(p.dauer_s),
                dense=True,
                width=64,
                keyboard_type=ft.KeyboardType.NUMBER,
                text_align=ft.TextAlign.END,
                on_change=geaendert,
            ),
            art,
            klang,
        )
        art.on_select = art_gewaehlt(z)
        klang.on_select = geaendert
        return z

    def entferner(i: int) -> Callable[[], None]:
        def handler() -> None:
            if len(zeilen) > 1:
                del zeilen[i]
                zeichnen()
                geaendert()
                auffrischen(phasen_spalte)

        return handler

    def hinzufuegen() -> None:
        if len(zeilen) >= MAX_PHASEN:
            return
        letzte = zeilen[-1] if zeilen else None
        art = str(letzte.art.value) if letzte is not None else "frei"
        folge = {"ein": "aus", "aus": "ein", "ab": "auf", "auf": "ab"}
        zeilen.append(zeile(Phase("", 4, folge.get(art, art))))
        zeichnen()
        geaendert()
        auffrischen(phasen_spalte)

    def zeichnen() -> None:
        phasen_spalte.controls = [
            ft.Column(
                spacing=4,
                tight=True,
                controls=[
                    ft.Row(
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(f"{i + 1}.", size=12, opacity=0.6, width=18),
                            z.name,
                            z.dauer,
                            ft.IconButton(
                                ft.Icons.REMOVE_CIRCLE_OUTLINE,
                                tooltip="Phase entfernen",
                                icon_size=20,
                                on_click=entferner(i),
                                disabled=len(zeilen) <= 1,
                            ),
                        ],
                    ),
                    ft.Row(
                        spacing=6,
                        controls=[ft.Container(width=18), z.art, z.klang],
                    ),
                ],
            )
            for i, z in enumerate(zeilen)
        ]

    def uebernehmen(t: Takt) -> None:
        """Ein Takt (Vorlage, Bibliothek, Ausgangspunkt) in die Felder."""
        zeilen.clear()
        zeilen.extend(zeile(p) for p in t.phasen)
        name_feld.value = t.name
        stand["tempo"] = t.tempo
        stand["runden"] = t.runden
        stand["animation"] = t.animation
        stand["zaehlt"] = t.zaehlt
        zaehlt_schalter.value = t.zaehlt
        regler.value = geschwindigkeit(t.tempo)
        animation_wahl.value = t.animation
        zeichnen()
        tempo_zeigen()
        vorschau_neu()

    def vorlage_waehlen(schluessel: str, t: Takt) -> Callable[[], None]:
        def handler() -> None:
            uebernehmen(t)
            stand["vorlage"] = schluessel
            for chip in vorlagen.controls:
                if isinstance(chip, ft.Chip):
                    chip.selected = chip.data == schluessel
            auffrischen(blatt)

        return handler

    vorlagen = ft.Row(
        wrap=True,
        spacing=6,
        run_spacing=6,
        controls=[
            *(
                ft.Chip(
                    label=ft.Text(t.name, size=12),
                    data=k,
                    show_checkmark=False,
                    on_click=vorlage_waehlen(k, t),
                )
                for k, t in VORLAGEN.items()
            ),
            *(
                ft.Chip(
                    label=ft.Text(t.name or t.phasen_text(), size=12),
                    leading=ft.Icon(ft.Icons.BOOKMARK_OUTLINE, size=16),
                    data=f"eigen:{t.name}",
                    show_checkmark=False,
                    on_click=vorlage_waehlen(f"eigen:{t.name}", t),
                )
                for t in eigene
            ),
        ],
    )

    def tempo_gezogen(e: ft.Event[ft.Slider]) -> None:
        ohne_auto_update()  # beim Ziehen dauernd — nur die Texte nachziehen (V1)
        stand["tempo"] = faktor_von(e.control.value)  # der Regler zeigt die Geschwindigkeit
        tempo_zeigen()
        vorschau_tempo()
        auffrischen(tempo_text_ctl, rate_text_ctl)

    # Der Regler stellt die Geschwindigkeit (rechts = schneller, 2× = halbe Dauern; Ben,
    # 7.11.2026), gespeichert wird der Faktor auf die Dauern (`core.takt.faktor_von`)
    regler = ft.Slider(
        min=TEMPO_MIN,
        max=TEMPO_MAX,
        divisions=int((TEMPO_MAX - TEMPO_MIN) / 0.05),
        value=geschwindigkeit(stand["tempo"]),
        round=2,
        expand=True,
        tooltip="Tempo: links langsamer, rechts schneller",
        on_change=tempo_gezogen,
    )

    def zaehlt_geschaltet(e: ft.Event[ft.Switch]) -> None:
        stand["zaehlt"] = bool(e.control.value)

    # „Takt zählt“ (P138, Teil 2 T5): jede volle Runde eine Wiederholung — ein Zähl-Teil mit
    # Quelle „takt“, auch ohne Sensor; bei Atemtakten erlaubt (Atemzüge in ein
    # Wiederholungsfeld), von Haus aus nur bei den Bewegungs-Vorlagen an
    zaehlt_schalter = ft.Switch(
        label="Takt zählt Wiederholungen",
        value=bool(stand["zaehlt"]),
        label_position=ft.LabelPosition.LEFT,
        tooltip="Jede volle Runde eine Wiederholung — auch ohne Sensor (gekennzeichnet „Takt“)",
        on_change=zaehlt_geschaltet,
    )

    def animation_gewaehlt(e: ft.Event[ft.Dropdown]) -> None:
        wert = str(e.control.value or "")
        stand["animation"] = wert if wert in ANIMATIONEN else ""
        vorschau_neu()

    animation_wahl = ft.Dropdown(
        label="Animation",
        value=stand["animation"],
        options=[
            ft.DropdownOption(key="", text="nach Phasenzahl"),
            *(ft.DropdownOption(key=k, text=v) for k, v in ANIMATIONEN.items()),
        ],
        dense=True,
        expand=True,
        border=ft.OutlineInputBorder(border_radius=8),
        text_size=13,
        on_select=animation_gewaehlt,
    )

    # -- Vorschau: die Animation läuft im Blatt ----------------------------------------------

    vorschau: dict[str, Any] = {"lauf": None, "t0": time.monotonic()}

    def vorschau_neu() -> None:
        t = bauen()
        vorschau["lauf"] = TaktLauf(t) if t is not None else None
        vorschau["t0"] = time.monotonic()
        vorschau_ziehen()

    def vorschau_tempo() -> None:
        """Der Regler wirkt sofort, die Lage springt nicht (wie im Lauf)."""
        lauf = vorschau["lauf"]
        if lauf is None:
            vorschau_neu()
            return
        lauf.takt = replace(lauf.takt, tempo=1.0)
        lauf.tempo_setzen(time.monotonic() - vorschau["t0"], stand["tempo"])

    def vorschau_ziehen() -> None:
        lauf = vorschau["lauf"]
        t_s = time.monotonic() - vorschau["t0"]
        if lauf is None:
            anzeige.nachziehen(None, None)
            if figur is not None:
                figur.nachziehen(None, None, t_s)
            return
        lage = lauf.lage(t_s)
        anzeige.nachziehen(lauf.effektiv, lage)
        if figur is not None:
            figur.nachziehen(lauf.effektiv, lage, t_s)

    async def vorschau_ticken() -> None:
        while stand["laeuft"]:
            vorschau_ziehen()
            auffrischen(anzeige.control)  # die Figur frischt sich selbst auf (`Bildfolge.zeigen`)
            await asyncio.sleep(VORSCHAU_S)

    # -- Knöpfe -------------------------------------------------------------------------------

    def pruefen() -> Takt | None:
        t = bauen()
        fehler_text.visible = t is None
        fehler_text.value = "Eine Dauer ist unlesbar — Sekunden, auch 2,5." if t is None else ""
        auffrischen(fehler_text, phasen_spalte)
        return t

    def weg(aktion: Callable[[], Any]) -> None:
        stand["laeuft"] = False
        nachher.danach(aktion)
        schliessen(blatt)

    def mit_takt(ziel: Callable[[Takt | None], Any]) -> Callable[[], None]:
        def handler() -> None:
            t = pruefen()
            if t is None:
                return
            weg(lambda: ziel(t))

        return handler

    def in_bibliothek_legen() -> None:
        t = pruefen()
        if t is None:
            return
        if not t.name:
            name_feld.error = "Ein Name, bitte."
            auffrischen(name_feld)
            return
        name_feld.error = None
        state.takt_bibliothek_setzen(in_bibliothek(state.takt_bibliothek(), t))
        nachher.danach(
            lambda: page.show_dialog(ft.SnackBar(ft.Text(f"„{t.name}“ als Takt-Vorlage gesichert")))
        )
        stand["laeuft"] = False
        schliessen(blatt)

    def takt_starten() -> None:
        t = pruefen()
        if t is None or starten is None:
            return
        weg(lambda: starten(t))

    # -- Geltung (K5): wo der Takt gilt — ein Segment, vorbelegt nach dem Ort --------------------
    ziele: list[tuple[str, str, Callable[[Takt | None], Any]]] = []
    if fuer_jetzt is not None:
        ziele.append(("jetzt", "Für jetzt", fuer_jetzt))
    if in_den_abschnitt is not None:
        ziele.append(("abschnitt", "Abschnitt", in_den_abschnitt))
    if in_den_plan is not None:
        ziele.append(("plan", plan_ort, in_den_plan))
    if in_die_uebung is not None:
        ziele.append(
            ("uebung", f"Übung{' „' + uebung_name + '“' if uebung_name else ''}", in_die_uebung)
        )
    if in_die_bibliothek is not None:
        ziele.append(("vorlage", "Vorlage", in_die_bibliothek))
    stand["geltung"] = ziele[0][0] if ziele else ""
    GELTUNG_TIPPS = {
        "jetzt": "Gilt für diese Sitzung — Übung und Plan bleiben, wie sie sind",
        "abschnitt": "Gilt in diesem Abschnitt des Timers",
        "plan": "Gilt nur in dieser Planübung — die Übung bleibt, wie sie ist",
        "uebung": "Gilt überall, wo die Übung geübt wird",
        "vorlage": "Ändert den Eintrag der Takt-Bibliothek",
    }

    def geltung_gewaehlt(e: ft.Event[ft.SegmentedButton]) -> None:
        if e.control.selected:
            stand["geltung"] = str(e.control.selected[0])
            geltung_tipp.value = GELTUNG_TIPPS.get(stand["geltung"], "")
            auffrischen(geltung_tipp)

    def ziel_jetzt() -> Callable[[Takt | None], Any] | None:
        return next((z for k, _, z in ziele if k == stand["geltung"]), None)

    def uebernehmen_knopf() -> None:
        ziel = ziel_jetzt()
        if ziel is not None:
            mit_takt(ziel)()

    def kein_takt_knopf() -> None:
        ziel = ziel_jetzt()
        if ziel is not None:
            weg(lambda: ziel(None))

    geltung_tipp = ft.Text(GELTUNG_TIPPS.get(stand["geltung"], ""), size=12, opacity=0.65)
    geltung: list[ft.Control] = []
    if len(ziele) > 1:
        geltung = [
            ft.Text("GILT", size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
            ft.SegmentedButton(
                selected=[stand["geltung"]],
                show_selected_icon=False,
                segments=[ft.Segment(value=k, label=ft.Text(text)) for k, text, _ in ziele],
                on_change=geltung_gewaehlt,
            ),
            geltung_tipp,
        ]
    elif ziele:
        geltung = [ft.Text(f"Gilt: {ziele[0][1]}", size=12, opacity=0.65)]

    knoepfe: list[ft.Control] = []
    if starten is not None:
        knoepfe.append(
            ft.FilledButton("Takt starten", icon=ft.Icons.PLAY_ARROW, on_click=takt_starten)
        )
    if ziele:
        knoepfe.append(
            ft.FilledTonalButton("Übernehmen", icon=ft.Icons.CHECK, on_click=uebernehmen_knopf)
        )
    knoepfe.append(
        ft.OutlinedButton(
            "Als Vorlage sichern",
            icon=ft.Icons.BOOKMARK_ADD_OUTLINED,
            tooltip="In die Takt-Bibliothek (Timer → Vorlagen → Takte)",
            on_click=in_bibliothek_legen,
        )
    )
    if ziele:
        knoepfe.append(
            ft.TextButton(
                "Kein Takt", icon=ft.Icons.CLOSE, on_click=kein_takt_knopf, tooltip="Takt aus"
            )
        )
    if zuruecksetzen is not None:
        knoepfe.append(
            ft.TextButton(
                "Wie eingestellt",
                icon=ft.Icons.UNDO,
                tooltip="Die Wahl für jetzt vergessen — Abschnitt und Übung gelten wieder",
                on_click=lambda: weg(zuruecksetzen),
            )
        )

    async def abgewiesen(e: Any) -> None:
        stand["laeuft"] = False
        await nachher.bei_schliessen(e)

    name_feld.on_change = geaendert
    uebernehmen(takt if takt is not None and not takt.leer else next(iter(VORLAGEN.values())))
    if takt is None or takt.leer:
        stand["vorlage"] = next(iter(VORLAGEN))
    else:  # eine Vorlage (oder ein eigener Takt) unverändert: ihr Chip ist gewählt
        stand["vorlage"] = next(
            (k for k, v in VORLAGEN.items() if v == takt),
            next((f"eigen:{v.name}" for v in eigene if v == takt), ""),
        )
    for chip in vorlagen.controls:
        if isinstance(chip, ft.Chip):
            chip.selected = chip.data == stand["vorlage"]
    blatt = ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        on_dismiss=abgewiesen,
        content=blatt_spalte(
            [
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                    controls=[
                        ft.Icon(SYMBOL, size=22),
                        ft.Text(titel, size=20, weight=ft.FontWeight.W_500),
                        ft.Text("Phasen · Tempo · Klang", size=13, opacity=0.7, expand=True),
                    ],
                ),
                *geltung,
                vorlagen,
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=16,
                    controls=[anzeige.control, *([figur.control] if figur is not None else [])],
                ),
                name_feld,
                phasen_spalte,
                ft.Row(
                    controls=[
                        ft.TextButton("Phase", icon=ft.Icons.ADD, on_click=hinzufuegen),
                        ft.Container(expand=True),
                        animation_wahl,
                    ]
                ),
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[ft.Icon(ft.Icons.SPEED, size=18), tempo_text_ctl, rate_text_ctl],
                ),
                regler,
                ft.Row(alignment=ft.MainAxisAlignment.END, controls=[zaehlt_schalter]),
                fehler_text,
            ],
            [ft.Row(wrap=True, spacing=6, run_spacing=6, controls=knoepfe)],
            geschaetzt=600,
        ),
    )
    with contextlib.suppress(Exception):  # ohne Seite (Tests): die Vorschau steht
        page.run_task(vorschau_ticken)
    return blatt


class TempoRegler:
    """Der Tempo-Regler **während des Laufs** (P139: sofort wirksam, nur für jetzt): setzt
    `TimerLauf.tempo_setzen` und merkt den Faktor für diese Sitzung (`AppState.uhr_tempo`).
    Die Lage springt nicht (`core.takt.TaktLauf`). Einmal gebaut; `nachziehen` zeigt ihn nur,
    solange ein Takt läuft."""

    def __init__(self, state: Any, key: str, lauf: Any) -> None:
        self.state, self.key, self.lauf = state, key, lauf
        self.text = ft.Text(size=12, weight=ft.FontWeight.W_600, width=52)
        # Geschwindigkeit am Regler, Faktor im Lauf (`core.takt.faktor_von`)
        self.regler = ft.Slider(
            min=TEMPO_MIN,
            max=TEMPO_MAX,
            divisions=int((TEMPO_MAX - TEMPO_MIN) / 0.05),
            value=geschwindigkeit(getattr(lauf, "tempo_faktor", 1.0)),
            round=2,
            expand=True,
            on_change=self._gezogen,
            on_change_end=self._losgelassen,
        )
        self.control = ft.Row(
            spacing=4,
            visible=False,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(
                    ft.Icons.SPEED,
                    size=18,
                    opacity=0.8,
                    tooltip="Tempo — für jetzt (rechts schneller, 2× = halbe Dauern)",
                ),
                self.text,
                self.regler,
            ],
        )
        self._zeigen()

    def _zeigen(self, faktor: float | None = None) -> None:
        if faktor is None:
            faktor = faktor_von(self.regler.value or 1.0)
        self.text.value = tempo_text(faktor)

    def _gezogen(self, e: ft.Event[ft.Slider]) -> None:
        """Beim Ziehen (je Teilstrich): nur der Text zieht nach — der Lauf bekommt das Tempo
        erst beim Loslassen (`_losgelassen`), sonst wäre jeder Zwischenwert ein ``timer/takt``,
        ein Takt-Lauf und ein Notizpaar (Prüfrunde 1, Befund 3)."""
        ohne_auto_update()  # beim Ziehen dauernd (V1)
        self._zeigen(faktor_von(e.control.value))
        with contextlib.suppress(Exception):
            self.text.update()

    def _losgelassen(self, e: ft.Event[ft.Slider]) -> None:
        """Losgelassen: eine abgeschlossene Änderung — ein Tempo für den Lauf und die Sitzung."""
        ohne_auto_update()
        faktor = faktor_von(e.control.value)
        self.lauf.tempo_setzen(faktor)
        with contextlib.suppress(Exception):
            self.state.uhr_tempo[self.key] = faktor
        self._zeigen(faktor)
        with contextlib.suppress(Exception):
            self.text.update()

    def nachziehen(self, laeuft_takt: bool) -> None:
        self.control.visible = laeuft_takt


#: Kennungen im Blatt „Takt je Abschnitt“ (Tests)
JE_ABSCHNITT = "takt:je_abschnitt"
JE_ABSCHNITT_ZEILE = "takt:abschnitt"
JE_ABSCHNITT_TEXT = (
    "Dieser Timer hat mehrere Abschnitte. In jedem läuft nur sein eigener Takt — ein "
    "Abschnitt ohne Takt ist still. Ein Takt „für jetzt“ und der Takt der Übung gelten "
    "bei der Stoppuhr und bei Timern mit einem Abschnitt."
)


def takt_abschnitte_blatt(
    profil: TimerProfil,
    *,
    laeuft: int | None = None,
    einstellen: Callable[[], Any] | None = None,
) -> ft.BottomSheet:
    """Der Takt-Knopf bei einem Timer mit **mehreren Abschnitten** (Ben, 14.12.2026, P245):
    kein Takt für alles, sondern die Übersicht — je Abschnitt sein Takt oder „ohne Takt“.
    Geändert wird im Timer (Stift am Abschnitt); ``einstellen`` führt dorthin, wo die Uhr
    eingestellt wird. ``laeuft``: der Abschnitt (Stelle in `alle_abschnitte`), der gerade
    läuft — er ist betont."""
    nachher = Nachher()
    blatt: ft.BottomSheet

    def zu() -> None:
        schliessen(blatt)

    def zum_einstellen() -> None:
        if einstellen is not None:
            nachher.danach(einstellen)
        zu()

    zeilen: list[ft.Control] = []
    for n, a in enumerate(profil.alle_abschnitte()):
        mit = a.takt is not None and not a.takt.leer
        hier = n == laeuft
        zeilen.append(
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.START,
                data=(JE_ABSCHNITT_ZEILE, n),
                controls=[
                    ft.Icon(
                        SYMBOL if mit else ft.Icons.REMOVE,
                        size=18,
                        color=ft.Colors.PRIMARY if mit else None,
                        opacity=1.0 if mit else 0.4,
                    ),
                    ft.Column(
                        spacing=0,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text(
                                f"{a.name or 'Abschnitt'} · {zeit_text(a.dauer_s)}"
                                + (" · läuft" if hier else ""),
                                size=14,
                                weight=ft.FontWeight.W_600 if hier else ft.FontWeight.W_500,
                                color=ft.Colors.PRIMARY if hier else None,
                            ),
                            ft.Text(
                                takt_zeile_text(a.takt).removeprefix("Takt: ")
                                if mit
                                else "ohne Takt",
                                size=13,
                                opacity=0.9 if mit else 0.6,
                            ),
                        ],
                    ),
                ],
            )
        )
    knoepfe: list[ft.Control] = []
    if einstellen is not None:
        knoepfe.append(
            ft.OutlinedButton("Uhr einstellen …", icon=ft.Icons.TUNE, on_click=zum_einstellen)
        )
    knoepfe.append(ft.TextButton("Schließen", on_click=zu))
    blatt = ft.BottomSheet(
        show_drag_handle=True,
        scrollable=True,
        on_dismiss=nachher.bei_schliessen,
        data=JE_ABSCHNITT,
        content=blatt_spalte(
            [
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                    controls=[
                        ft.Icon(SYMBOL, size=22),
                        ft.Text(
                            f"Takt · {profil.anzeigename}",
                            size=20,
                            weight=ft.FontWeight.W_500,
                            expand=True,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                ft.Text(JE_ABSCHNITT_TEXT, size=13, opacity=0.75),
                *zeilen,
            ],
            [ft.Row(alignment=ft.MainAxisAlignment.END, spacing=6, controls=knoepfe)],
            geschaetzt=320,
        ),
    )
    return blatt


def takt_knopf(
    page: Any,
    state: Any,
    *,
    key: str,
    takt: Takt | None,
    lauf: Any = None,
    starten: Callable[[Takt], Any] | None = None,
    titel: str = "Takt",
    klein: bool = False,
    uebung: Any = None,
    item: Any = None,
    profil: TimerProfil | None = None,
    einstellen: Callable[[], Any] | None = None,
) -> ft.Control:
    """Der Takt-Knopf an der Uhr (§5): öffnet das Blatt mit „Für jetzt“ — die Wahl gilt für
    diese Sitzung unter ``key`` und, läuft die Uhr schon, sofort im Lauf (``lauf``). Mit
    ``uebung`` (und ``item``) stehen im Blatt auch die Geltungen „Übung“ und „In diesem Plan“
    (K5) — gespeichert in der Übung bzw. der Planübung.

    ``profil``: die Uhr, zu der der Knopf gehört. Hat sie **mehrere Abschnitte**, gilt je
    Abschnitt nur sein eigener Takt (`core.takt.takt_im_abschnitt`, Ben 14.12.2026) — der
    Knopf setzt dann nichts, er zeigt die Übersicht (`takt_abschnitte_blatt`); ``einstellen``
    führt von dort zur Uhr."""
    if profil is None and lauf is not None:
        profil = getattr(lauf, "profil", None)
    if profil is not None and profil.mehrere_abschnitte:
        uhr = profil
        mit_takt = any(a.takt is not None and not a.takt.leer for a in uhr.alle_abschnitte())

        def uebersicht() -> None:
            laeuft: int | None = None
            if lauf is not None and getattr(lauf, "begonnen", False):
                with contextlib.suppress(Exception):
                    jetzt = lauf.abschnitt(lauf.stand().nummer)
                    laeuft = next(
                        (n for n, a in enumerate(uhr.alle_abschnitte()) if a is jetzt), None
                    )
            page.show_dialog(takt_abschnitte_blatt(uhr, laeuft=laeuft, einstellen=einstellen))

        return ft.IconButton(
            SYMBOL,
            tooltip="Takt je Abschnitt — aus dem Timer" if mit_takt else "Kein Takt im Timer",
            icon_size=20 if klein else 24,
            padding=ft.Padding.all(4) if klein else None,
            size_constraints=ft.BoxConstraints(min_width=36, min_height=36) if klein else None,
            style=ft.ButtonStyle(color=ft.Colors.PRIMARY) if mit_takt else None,
            data=JE_ABSCHNITT,
            on_click=uebersicht,
        )
    gewaehlt = state.uhr_takt.get(key)
    aktiv = gewaehlt if gewaehlt is not None else takt

    def in_die_uebung(neu: Takt | None) -> None:
        frisch = state.uebungen.laden(uebung.id)
        if frisch is None:
            return
        frisch.takt = neu if neu is not None and not neu.leer else None
        state.uebungen.speichern(frisch)
        if lauf is not None:
            lauf.takt_uebung = frisch.takt
        state.neu_zeichnen()

    def in_den_plan(neu: Takt | None) -> None:
        state.plaene.sensor_takt_setzen(item.id, item.acc, AUS if neu is None or neu.leer else neu)
        if lauf is not None and state.uhr_takt.get(key) is None:
            lauf.takt_uebung = None if neu is None or neu.leer else neu
        state.neu_zeichnen()

    def fuer_jetzt(neu: Takt | None) -> None:
        state.uhr_takt[key] = neu if neu is not None else AUS
        if lauf is not None:
            lauf.takt_jetzt = state.uhr_takt[key]
        state.neu_zeichnen()

    def wie_eingestellt() -> None:
        state.uhr_takt.pop(key, None)
        if lauf is not None:
            lauf.takt_jetzt = None
        state.neu_zeichnen()

    def oeffnen() -> None:
        page.show_dialog(
            takt_blatt(
                page,
                state,
                takt=aktiv,
                titel=titel,
                fuer_jetzt=fuer_jetzt,
                in_den_plan=in_den_plan if item is not None else None,
                in_die_uebung=in_die_uebung if uebung is not None else None,
                uebung_name=uebung.name if uebung is not None else "",
                zuruecksetzen=wie_eingestellt if key in state.uhr_takt else None,
                starten=starten,
                bewegung=erste_bildfolge(state, uebung, item),
            )
        )

    tipp = (
        f"Takt: {aktiv.anzeigename} · {aktiv.kurztext()}"
        if aktiv is not None and not aktiv.leer
        else "Takt wählen"
    )
    an = aktiv is not None and not aktiv.leer
    return ft.IconButton(
        SYMBOL,
        tooltip=tipp,
        icon_size=20 if klein else 24,
        padding=ft.Padding.all(4) if klein else None,
        size_constraints=ft.BoxConstraints(min_width=36, min_height=36) if klein else None,
        style=ft.ButtonStyle(color=ft.Colors.PRIMARY) if an else None,
        on_click=oeffnen,
    )


def _klang_optionen(art: str) -> list[ft.DropdownOption]:
    vorgabe = KLAENGE.get(KLANG_VORGABE.get(art, "schale"), "Vorgabe")
    return [
        ft.DropdownOption(key="", text=f"Vorgabe · {vorgabe}"),
        *(ft.DropdownOption(key=k, text=v) for k, v in KLAENGE.items() if k != "ende"),
    ]


def takt_zeile_text(takt: Takt | None) -> str:
    """„Takt: 4-7-8 · 3,2/min“ bzw. „Takt: keiner“ — die Zeile in Formularen.

    >>> takt_zeile_text(None), takt_zeile_text(VORLAGEN["atmung_4_6"])
    ('Takt: keiner', 'Takt: Atmung 4-6 · 4-6 · 6,0/min')
    """
    if takt is None or takt.leer:
        return "Takt: keiner"
    name = f"{takt.name} · " if takt.name else ""
    return f"Takt: {name}{takt.kurztext()}"


def takt_zeile(
    takt: Takt | None, *, bearbeiten: Callable[[], Any], entfernen: Callable[[], Any]
) -> ft.Control:
    """Die Zeile „Takt: 4-7-8 · 4/min“ mit Stift und ✕ (Übung bearbeiten, Timer-Editor)."""
    return ft.Row(
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(SYMBOL, size=18, opacity=0.8),
            ft.Text(takt_zeile_text(takt), expand=True, size=13),
            ft.IconButton(
                ft.Icons.EDIT_OUTLINED,
                tooltip="Takt einstellen: Phasen, Tempo, Klang",
                icon_size=20,
                on_click=bearbeiten,
            ),
            ft.IconButton(
                ft.Icons.CLOSE,
                tooltip="Takt entfernen",
                icon_size=20,
                on_click=entfernen,
                visible=takt is not None and not takt.leer,
            ),
        ],
    )


def takt_fuer_jetzt(state: Any, key: str) -> Takt | None:
    """Die Wahl „für jetzt“ unter ``key`` — ``None``: keine Wahl (Abschnitt > Übung gilt)."""
    return state.uhr_takt.get(key)


def ist_aus(takt: Takt | None) -> bool:
    return takt is not None and takt.leer


__all__ = [
    "AUS",
    "SYMBOL",
    "TempoRegler",
    "ist_aus",
    "takt_anbringen",
    "takt_blatt",
    "takt_fuer_jetzt",
    "takt_knopf",
    "takt_zeile",
    "takt_zeile_text",
]
